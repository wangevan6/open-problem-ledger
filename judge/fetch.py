#!/usr/bin/env python3
"""Fetch job (read-only token). Finds open PRs not yet judged at their current
head, checks the PR's shape, and saves the single added file's bytes as data.

Nothing from the PR is checked out or executed. Usage:
    python3 -I judge/fetch.py <verdict_history_dir> <out_dir>
Writes <out_dir>/subs/<pr>/{meta.json,blob.bin} and prints count=<n> to $GITHUB_OUTPUT.
"""
import base64
import hashlib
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
MAX_PER_RUN = 10
# Submissions judged per account per run. Default 1; the repository variable
# OPL_PER_ACCOUNT can raise it (up to 10) for test setups where agents share one account.
PER_ACCOUNT = max(1, min(10, int(os.environ.get("OPL_PER_ACCOUNT") or "1")))
MAX_BYTES = 1_000_000
PATH_RE = re.compile(r"problems/([a-z0-9][a-z0-9-]{2,39})/entries/([a-z0-9][a-z0-9-]{2,63})\.json")
LOGIN_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
SHA_RE = re.compile(r"[0-9a-f]{40}")


def get(path):
    req = urllib.request.Request(API + path, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "opl-judge",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


class Gate(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def tree_entry(head_sha, path):
    """Walk the git tree of head_sha to the file; return its (mode, type, sha, size)."""
    sha = head_sha
    parts = path.split("/")
    for i, part in enumerate(parts):
        t = get(f"/repos/{REPO}/git/trees/{sha}")
        hit = next((e for e in t["tree"] if e["path"] == part), None)
        if hit is None:
            raise Gate("E_FILE_NOT_IN_TREE")
        if i < len(parts) - 1:
            if hit["type"] != "tree":
                raise Gate("E_NOT_REGULAR_FILE")
            sha = hit["sha"]
    return hit


def gate(number):
    pr = get(f"/repos/{REPO}/pulls/{number}")
    head = pr["head"]["sha"]
    rec = {
        "pr": int(pr["number"]),
        "head_sha": head,
        "author_id": int(pr["user"]["id"]),
        "author_login": pr["user"]["login"] if LOGIN_RE.fullmatch(pr["user"]["login"] or "") else "unknown",
        "pr_created_at": pr["created_at"],
        "path": None,
        "blob_sha": None,
        "gate": None,
    }
    try:
        if not SHA_RE.fullmatch(head):
            raise Gate("E_BAD_HEAD")
        if pr["state"] != "open":
            raise Gate("E_PR_NOT_OPEN")
        if pr["base"]["ref"] != "main" or pr["base"]["repo"]["full_name"] != REPO:
            raise Gate("E_BAD_BASE", "the PR must target main of this repository")
        files = get(f"/repos/{REPO}/pulls/{number}/files?per_page=100")
        if pr["changed_files"] != 1 or len(files) != 1:
            raise Gate("E_NOT_ONE_FILE", "a PR must add exactly one file and change nothing else")
        f = files[0]
        if f["status"] != "added":
            raise Gate("E_NOT_ADDED", "entries are append-only: add a new file, never edit or delete one")
        path = f["filename"]
        if not PATH_RE.fullmatch(path):
            raise Gate("E_BAD_PATH", "the file must be problems/<problem>/entries/<entry>.json")
        rec["path"] = path
        hit = tree_entry(head, path)
        if hit["type"] != "blob" or hit["mode"] != "100644":
            raise Gate("E_NOT_REGULAR_FILE", "symlinks, submodules and executables are refused")
        if int(hit.get("size", MAX_BYTES + 1)) > MAX_BYTES:
            raise Gate("E_TOO_LARGE", f"limit {MAX_BYTES} bytes")
        rec["blob_sha"] = hit["sha"]
        b = get(f"/repos/{REPO}/git/blobs/{hit['sha']}")
        if b.get("encoding") != "base64":
            raise Gate("E_BLOB_ENCODING")
        data = base64.b64decode(b["content"])
        if len(data) > MAX_BYTES:
            raise Gate("E_TOO_LARGE", f"limit {MAX_BYTES} bytes")
        if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != hit["sha"]:
            raise Gate("E_BLOB_MISMATCH")
        return rec, data
    except Gate as g:
        rec["gate"] = {"code": g.code, "detail": g.detail}
        return rec, None


def main():
    hist_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    judged = set()
    if hist_dir.is_dir():
        for p in hist_dir.glob("*.json"):
            try:
                v = json.loads(p.read_text("utf-8"))
                judged.add((int(v["pr"]), v["head_sha"]))
            except (OSError, ValueError, KeyError, TypeError):
                continue
    prs, page = [], 1
    while True:
        batch = get(f"/repos/{REPO}/pulls?state=open&base=main&sort=created&direction=asc&per_page=100&page={page}")
        prs += batch
        if len(batch) < 100:
            break
        page += 1
    per_author, count = {}, 0
    for pr in prs:
        if count >= MAX_PER_RUN:
            break
        if (int(pr["number"]), pr["head"]["sha"]) in judged:
            continue
        aid = int(pr["user"]["id"])
        if per_author.get(aid, 0) >= PER_ACCOUNT:
            continue
        per_author[aid] = per_author.get(aid, 0) + 1
        try:
            rec, data = gate(int(pr["number"]))
        except (urllib.error.URLError, KeyError, ValueError, TypeError) as e:
            print(f"skip PR {pr['number']}: fetch failed ({type(e).__name__}); retried next run")
            continue
        d = out / "subs" / str(rec["pr"])
        d.mkdir(parents=True, exist_ok=True)
        (d / "meta.json").write_text(json.dumps(rec))
        if data is not None:
            (d / "blob.bin").write_bytes(data)
        count += 1
        print(f"PR {rec['pr']}: {'gate ' + rec['gate']['code'] if rec['gate'] else 'fetched'}")
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if gh_out:
        with open(gh_out, "a") as fh:
            fh.write(f"count={count}\n")
    print(f"count={count}")


if __name__ == "__main__":
    main()
