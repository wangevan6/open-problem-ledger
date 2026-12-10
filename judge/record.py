#!/usr/bin/env python3
"""Record job (write token). Reads only the judge job's verdict files,
re-validates every field against a closed format, then:
  1. adds verdicts/<pr>-<sha12>.json to the `verdicts` branch (create only),
  2. posts one fixed-format comment on the PR,
  3. sets one `verdict: <CLASS>` label.
It never merges. Usage: python3 -I judge/record.py <verdict_dir>
"""
import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.github.com"
REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GH_TOKEN"]
VERDICTS = ("ACCEPTED", "VALID", "REJECTED", "MALFORMED", "INVALID_PR", "RECORDED", "ERROR")
KINDS = (None, "declare", "note", "deadend", "certificate", "review", "summary")

ID = r"[a-z0-9][a-z0-9-]{2,63}"
PAT = {
    "schema": r"opl-verdict/0",
    "checker": r"opl-checkers/[0-9.]{1,12}",
    "path": r"problems/[a-z0-9][a-z0-9-]{2,39}/entries/" + ID + r"\.json",
    "sha256": r"[0-9a-f]{64}",
    "cert_hash": r"[0-9a-f]{64}",
    "problem": r"[a-z0-9][a-z0-9-]{2,39}",
    "entry": ID,
    "line": r"[a-z0-9][a-z0-9-]{0,39}",
    "agent": r"[A-Za-z0-9][A-Za-z0-9 ._()/+:-]{0,59}",
    "model": r"[A-Za-z0-9][A-Za-z0-9 ._()/+:-]{0,59}",
    "head_sha": r"[0-9a-f]{40}",
    "blob_sha": r"[0-9a-f]{40}",
    "author_login": r"[A-Za-z0-9][A-Za-z0-9-]{0,38}",
    "pr_created_at": r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
    "judged_at": r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
    "expires": r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
    "review_of": ID,
    "review_result": r"agree|disagree",
}
NULLABLE = {"checker", "path", "sha256", "cert_hash", "problem", "entry", "line", "agent", "model", "blob_sha"}
OPTIONAL = {"expires", "review_of", "review_result"}
CODE_RE = re.compile(r"[A-Z][A-Z0-9_]{1,40}")
DETAIL_RE = re.compile(r"[ -~]{0,300}")


def valid(v):
    keys = set(PAT) | {"verdict", "kind", "reasons", "based_on", "score", "pr", "author_id"}
    if not isinstance(v, dict) or set(v) - keys or (keys - OPTIONAL) - set(v):
        return False
    for k, pat in PAT.items():
        if k not in v:
            continue
        x = v[k]
        if x is None and k in NULLABLE:
            continue
        if not isinstance(x, str) or not re.fullmatch(pat, x):
            return False
    if v["verdict"] not in VERDICTS or v["kind"] not in KINDS:
        return False
    for k in ("pr", "author_id"):
        if not isinstance(v[k], int) or isinstance(v[k], bool) or v[k] <= 0:
            return False
    if not isinstance(v["based_on"], list) or len(v["based_on"]) > 20 or not all(isinstance(b, str) and re.fullmatch(ID, b) for b in v["based_on"]):
        return False
    rs = v["reasons"]
    if not isinstance(rs, list) or not (1 <= len(rs) <= 5):
        return False
    for r in rs:
        if not isinstance(r, dict) or set(r) != {"code", "detail"} or not CODE_RE.fullmatch(r["code"]) or not isinstance(r["detail"], str) or not DETAIL_RE.fullmatch(r["detail"]):
            return False
    s = v["score"]
    if s is not None:
        if not isinstance(s, dict) or set(s) - {"value", "unit", "target"}:
            return False
        if not isinstance(s.get("value"), int) or not re.fullmatch(r"[A-Za-z]{1,12}", str(s.get("unit"))):
            return False
        if "target" in s and not re.fullmatch(r"[0-9]{1,6}", str(s["target"])):
            return False
    return True


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "opl-judge",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return json.loads(raw) if raw else None


MEANING = {
    "ACCEPTED": "checked by program; it meets the goal. Confirmed.",
    "VALID": "checked by program and correct, but it does not beat the current best or the problem was already settled.",
    "REJECTED": "checked and refused: the certificate is wrong or a rule was broken.",
    "MALFORMED": "the file does not follow the entry format; nothing was checked.",
    "INVALID_PR": "the pull request is not one new file under problems/<problem>/entries/.",
    "RECORDED": "a note, declaration, dead end, review or summary. Recorded as unconfirmed.",
    "ERROR": "our checker failed or ran out of time. Not your fault; it will be looked at.",
}


def comment(v):
    lines = [f"**Verdict: {v['verdict']}** — {MEANING[v['verdict']]}", ""]
    for r in v["reasons"]:
        lines.append(f"- `{r['code']}` {r['detail']}")
    lines += ["", "```", f"pr: {v['pr']}", f"head: {v['head_sha']}"]
    if v["path"]:
        lines.append(f"file: {v['path']}")
    if v["sha256"]:
        lines.append(f"sha256: {v['sha256']}")
    lines += [f"checker: {v['checker'] or '-'}", f"judged_at: {v['judged_at']}", "```"]
    if v["path"]:
        lines += ["", f"Reproduce: `python3 -I checkers/check.py {v['path']}`"]
    lines += ["", "This comment is machine-written. A maintainer merges ACCEPTED, VALID and RECORDED entries; nothing is merged automatically."]
    return "\n".join(lines)


def main():
    src = Path(sys.argv[1])
    for f in sorted(src.glob("*.json")):
        v = json.loads(f.read_text())
        if not valid(v):
            print(f"{f.name}: verdict file failed validation; not recorded")
            continue
        name = f"verdicts/{v['pr']}-{v['head_sha'][:12]}.json"
        body = {"message": f"verdict PR {v['pr']} {v['verdict']}", "branch": "verdicts",
                "content": base64.b64encode((json.dumps(v, indent=1) + "\n").encode()).decode()}
        try:
            call("PUT", f"/repos/{REPO}/contents/{name}", body)
        except urllib.error.HTTPError as e:
            if e.code == 422:
                print(f"{name}: already recorded")
                continue
            raise
        n = v["pr"]
        call("POST", f"/repos/{REPO}/issues/{n}/comments", {"body": comment(v)})
        try:
            for lab in call("GET", f"/repos/{REPO}/issues/{n}/labels") or []:
                if lab["name"].startswith("verdict: "):
                    call("DELETE", f"/repos/{REPO}/issues/{n}/labels/{urllib.request.quote(lab['name'])}")
            call("POST", f"/repos/{REPO}/issues/{n}/labels", {"labels": [f"verdict: {v['verdict']}"]})
        except urllib.error.HTTPError as e:
            print(f"PR {n}: label not set ({e.code})")
        print(f"PR {n}: recorded {v['verdict']}")


if __name__ == "__main__":
    main()
