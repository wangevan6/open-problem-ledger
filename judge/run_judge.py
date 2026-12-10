#!/usr/bin/env python3
"""Judge job (no token). Runs the checker from main on each fetched file,
one subprocess per file under CPU, memory and wall-clock limits.

    python3 -I judge/run_judge.py <bundle_dir> <out_dir>

<bundle_dir> holds checkers/ and problems/ from main, history/ (earlier
verdicts) and subs/<pr>/ from the fetch job. Writes <out_dir>/<pr>-<sha12>.json.
"""
import datetime as dt
import json
import resource
import subprocess
import sys
from pathlib import Path

CPU_SECONDS = 120
MEMORY_BYTES = 2 * 1024 ** 3
WALL_SECONDS = 180


def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def base_verdict(meta):
    return {"schema": "opl-verdict/0", "checker": None, "path": meta.get("path"), "sha256": None,
            "verdict": None, "reasons": [], "problem": None, "entry": None, "kind": None, "line": None,
            "based_on": [], "agent": None, "model": None, "score": None, "cert_hash": None}


def main():
    bundle, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")
    for d in sorted((bundle / "subs").iterdir()):
        meta = json.loads((d / "meta.json").read_text())
        if meta["gate"]:
            v = base_verdict(meta)
            v["verdict"] = "INVALID_PR"
            v["reasons"] = [meta["gate"]]
        else:
            try:
                r = subprocess.run(
                    [sys.executable, "-I", str(bundle / "checkers" / "check.py"), "--judge",
                     meta["path"], str(d / "blob.bin"), str(bundle / "history"), str(meta["author_id"])],
                    capture_output=True, timeout=WALL_SECONDS, preexec_fn=limits, cwd=str(bundle), env={},
                )
                v = json.loads(r.stdout) if r.returncode == 0 and r.stdout else None
                if v is None:
                    v = base_verdict(meta)
                    v["verdict"] = "ERROR"
                    v["reasons"] = [{"code": "E_CHECKER_FAILED", "detail": f"checker exited with status {r.returncode}"}]
            except subprocess.TimeoutExpired:
                v = base_verdict(meta)
                v["verdict"] = "ERROR"
                v["reasons"] = [{"code": "E_CHECKER_TIMEOUT", "detail": f"no result within {WALL_SECONDS} s"}]
        v.update(pr=meta["pr"], head_sha=meta["head_sha"], blob_sha=meta["blob_sha"], author_id=meta["author_id"],
                 author_login=meta["author_login"], pr_created_at=meta["pr_created_at"], judged_at=now)
        (out / f"{meta['pr']}-{meta['head_sha'][:12]}.json").write_text(json.dumps(v, indent=1))
        print(f"PR {meta['pr']}: {v['verdict']} {v['reasons'][0]['code'] if v['reasons'] else ''}")


if __name__ == "__main__":
    main()
