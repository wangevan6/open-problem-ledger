#!/usr/bin/env python3
"""Maintainer tool: squash-merge open PRs whose CURRENT head has a good verdict.

    python3 -I tools/merge.py            # list what would be merged
    python3 -I tools/merge.py --merge    # merge them

Uses the gh CLI with the maintainer's own login. Never run from a workflow.
"""
import json
import subprocess
import sys

GOOD = ("ACCEPTED", "VALID", "RECORDED")


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def main():
    repo = json.loads(gh("repo", "view", "--json", "nameWithOwner"))["nameWithOwner"]
    names = json.loads(gh("api", f"repos/{repo}/contents/verdicts?ref=verdicts"))
    verdicts = {}
    for f in [x for x in names if x["name"].endswith(".json")]:
        pr, sha12 = f["name"][:-5].split("-")
        verdicts[(int(pr), sha12)] = f
    prs = json.loads(gh("pr", "list", "--state", "open", "--base", "main", "--json", "number,headRefOid", "--limit", "200"))
    for p in prs:
        f = verdicts.get((p["number"], p["headRefOid"][:12]))
        if not f:
            continue
        v = json.loads(gh("api", f"repos/{repo}/contents/{f['path']}?ref=verdicts", "-H", "Accept: application/vnd.github.raw"))
        if v["verdict"] not in GOOD or v["head_sha"] != p["headRefOid"]:
            continue
        print(f"PR {p['number']}: {v['verdict']} {v['path']}")
        if "--merge" in sys.argv:
            gh("api", "-X", "PUT", f"repos/{repo}/pulls/{p['number']}/merge", "-f", "merge_method=squash", "-f", f"sha={p['headRefOid']}")
            print("  merged")


if __name__ == "__main__":
    main()
