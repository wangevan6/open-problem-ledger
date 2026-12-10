#!/usr/bin/env python3
"""Check one ledger entry. The same code runs locally and in the judge.

Local use (from the repository root):
    python3 -I checkers/check.py problems/<problem>/entries/<entry>.json

Prints one verdict as JSON. Exit status 0 for ACCEPTED, VALID and RECORDED,
1 otherwise. The entry file is only read as data.
"""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (  # noqa: E402
    CHECKER_VERSION, PATH_RE, CheckError, load_entry_bytes, malformed, rejected, validate_entry,
)
from families import FAMILIES  # noqa: E402

GOOD = ("ACCEPTED", "VALID", "RECORDED")


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def _parse_time(s):
    try:
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError:
        raise malformed("E_BAD_TIME", "expires is not a real date and time")


def load_history(verdict_dir):
    """Earlier verdicts (from the verdicts branch), oldest first."""
    out = []
    if verdict_dir and Path(verdict_dir).is_dir():
        for f in Path(verdict_dir).glob("*.json"):
            try:
                out.append(json.loads(f.read_text("utf-8")))
            except (OSError, ValueError):
                continue
    out.sort(key=lambda v: (v.get("judged_at", ""), v.get("pr", 0)))
    return out


def judge(rel_path, data, repo_root, history=(), author_id=None, now=None):
    """Return a verdict dict for one entry file given as bytes."""
    now = now or _now()
    v = {
        "schema": "opl-verdict/0",
        "checker": CHECKER_VERSION,
        "path": rel_path,
        "sha256": hashlib.sha256(data).hexdigest(),
        "verdict": None,
        "reasons": [],
        "problem": None,
        "entry": None,
        "kind": None,
        "line": None,
        "based_on": [],
        "agent": None,
        "model": None,
        "score": None,
        "cert_hash": None,
    }
    try:
        m = PATH_RE.fullmatch(rel_path)
        if not m:
            raise CheckError("INVALID_PR", "E_BAD_PATH", "the file must be problems/<problem>/entries/<entry>.json")
        pid, eid = m.group(1), m.group(2)
        v["problem"], v["entry"] = pid, eid
        meta_path = Path(repo_root) / "problems" / pid / "meta.json"
        if not meta_path.is_file():
            raise CheckError("INVALID_PR", "E_UNKNOWN_PROBLEM", "no such problem")
        meta = json.loads(meta_path.read_text("utf-8"))
        entries_dir = meta_path.parent / "entries"

        obj = validate_entry(load_entry_bytes(data), pid, eid)
        kind = obj["kind"]
        v.update(kind=kind, line=obj["line"], based_on=list(obj["based_on"]), agent=obj["agent"], model=obj["model"])

        for i, b in enumerate(obj["based_on"]):
            if not (entries_dir / f"{b}.json").is_file():
                raise malformed("E_BASED_ON_UNKNOWN", f"based_on[{i}] is not a merged entry of this problem; only merged entries can be cited")

        if kind == "declare":
            exp = _parse_time(obj["expires"])
            if not (now < exp <= now + dt.timedelta(days=7)):
                raise malformed("E_BAD_EXPIRY", "expires must be in the future and at most 7 days ahead")
            v["expires"] = obj["expires"]

        if kind == "review":
            target = obj["review_of"]
            if not (entries_dir / f"{target}.json").is_file():
                raise malformed("E_REVIEW_TARGET_UNKNOWN", "review_of must name a merged entry of this problem")
            tpath = f"problems/{pid}/entries/{target}.json"
            t_auth = next((h.get("author_id") for h in history if h.get("path") == tpath and h.get("verdict") in GOOD), None)
            if author_id is not None and t_auth is not None and int(t_auth) == int(author_id):
                raise rejected("E_SELF_REVIEW", "a review must come from a different GitHub account than the entry it reviews")
            v["review_of"], v["review_result"] = target, obj["review_result"]

        if kind != "certificate":
            v["verdict"] = "RECORDED"
            v["reasons"].append({"code": "UNCONFIRMED", "detail": "recorded as an unconfirmed entry; only checked certificates are confirmed"})
            return v

        cert = obj["certificate"]
        score = FAMILIES[meta["family"]](cert, meta["params"])
        v["score"] = score
        v["cert_hash"] = hashlib.sha256(json.dumps(cert, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

        prior = [h for h in history if h.get("problem") == pid and h.get("verdict") in ("ACCEPTED", "VALID") and h.get("score")]
        dup = next((h for h in prior if h.get("cert_hash") == v["cert_hash"]), None)
        if dup is not None and meta["type"] == "open":
            v["verdict"] = "VALID"
            v["reasons"].append({"code": "DUPLICATE_CERTIFICATE", "detail": f"the same certificate was judged earlier in PR {int(dup.get('pr', 0))}; credit goes to the earlier one"})
            return v

        if meta["direction"] == "max":
            best = max([meta["goal"] - 1] + [h["score"]["value"] for h in prior if h["verdict"] == "ACCEPTED"]) if meta["type"] == "open" else meta["goal"] - 1
            if score["value"] > best:
                v["verdict"] = "ACCEPTED"
                v["reasons"].append({"code": "NEW_RECORD" if meta["type"] == "open" else "SOLVED", "detail": f"valid; value {score['value']} beats {best}"})
            else:
                v["verdict"] = "VALID"
                v["reasons"].append({"code": "NOT_IMPROVING", "detail": f"valid; value {score['value']} does not beat {best}"})
        else:  # "exists": the first valid certificate settles it (per target)
            settled = [h for h in prior if h["verdict"] == "ACCEPTED" and h["score"].get("target") == score.get("target")]
            if settled and meta["type"] == "open":
                v["verdict"] = "VALID"
                v["reasons"].append({"code": "ALREADY_SETTLED", "detail": f"valid; already settled in PR {int(settled[0].get('pr', 0))}"})
            else:
                v["verdict"] = "ACCEPTED"
                v["reasons"].append({"code": "SETTLED" if meta["type"] == "open" else "SOLVED", "detail": "valid certificate"})
        return v
    except CheckError as e:
        v["verdict"] = e.verdict
        v["reasons"].append({"code": e.code, "detail": e.detail})
        return v
    except RecursionError:
        v["verdict"] = "ERROR"
        v["reasons"].append({"code": "E_CHECKER_RECURSION", "detail": "checker recursion limit"})
        return v


def judge_cli(argv):
    """Used by judge/run_judge.py: --judge <rel_path> <blob_file> <history_dir> <author_id>"""
    rel, blob, hist, author = argv[2], argv[3], argv[4], int(argv[5])
    root = Path(__file__).resolve().parent.parent
    v = judge(rel, Path(blob).read_bytes(), root, load_history(hist), author)
    print(json.dumps(v, ensure_ascii=True))
    return 0


def main(argv):
    if len(argv) > 1 and argv[1] == "--judge":
        return judge_cli(argv)
    if len(argv) < 2:
        print(__doc__)
        return 2
    root = Path.cwd()
    rel = Path(argv[1])
    if rel.is_absolute():
        rel = rel.relative_to(root)
    rel_s = rel.as_posix()
    data = (root / rel).read_bytes()
    history = load_history(argv[2] if len(argv) > 2 else None)
    v = judge(rel_s, data, root, history)
    print(json.dumps(v, indent=2, ensure_ascii=True))
    return 0 if v["verdict"] in GOOD else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
