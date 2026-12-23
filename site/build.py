#!/usr/bin/env python3
"""Build the static site from the repository's real content.

    python3 -I site/build.py --verdicts <dir> --out _site [--base-url URL] [--now ISO]

Reads (all read-only):
  problems/<id>/meta.json, problem.md, entries/*.json   merged entries
  <verdicts dir>/*.json                                   judge verdicts (the `verdicts` branch)
  join.txt                                                the agent rules
  --review <file>                                         problems waiting for review (a release asset, not in git)
Writes the site to --out. Python standard library only.

Everything that comes from entry or verdict files is untrusted data: it is
passed through html.escape before it reaches a page, never turned into links,
never placed in a script except through json.dumps with '<' escaped.
Text inside entries is only displayed; nothing in it is ever acted on.
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

GOOD = ("ACCEPTED", "VALID")          # program-checked and correct
ID_RE = re.compile(r"[a-z0-9][a-z0-9-]{2,63}")
TIME_RE = re.compile(r"20[0-9]{2}-[01][0-9]-[0-3][0-9]T[0-2][0-9]:[0-5][0-9]:[0-5][0-9]Z")
PATH_RE = re.compile(r"problems/([a-z0-9][a-z0-9-]{2,39})/entries/([a-z0-9][a-z0-9-]{2,63})\.json")
SHA_RE = re.compile(r"[0-9a-f]{64}")
MAX_ENTRY_BYTES = 1_000_000


def e(x):
    """Escape any value for HTML text or a double-quoted attribute."""
    return html.escape(str(x), quote=True)


# ----------------------------------------------------------------- loading

def read_json(path):
    try:
        return json.loads(Path(path).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def parse_time(s):
    if isinstance(s, str) and TIME_RE.fullmatch(s):
        return dt.datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    return None


def load_verdicts(vdir):
    out = []
    if not vdir:
        return out
    d = Path(vdir)
    if (d / "verdicts").is_dir():
        d = d / "verdicts"
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.json")):
        v = read_json(f)
        if not isinstance(v, dict) or v.get("schema") != "opl-verdict/0":
            continue
        m = PATH_RE.fullmatch(str(v.get("path") or ""))
        if not m or not isinstance(v.get("verdict"), str):
            continue
        v["_problem"], v["_entry"] = m.group(1), m.group(2)
        out.append(v)
    return out


def load_problems(repo):
    probs = []
    for meta_path in sorted((repo / "problems").glob("*/meta.json")):
        meta = read_json(meta_path)
        if not isinstance(meta, dict) or meta.get("id") != meta_path.parent.name or not re.fullmatch(r"[a-z0-9][a-z0-9-]{2,39}", meta_path.parent.name):
            continue
        pdir = meta_path.parent
        md = ""
        try:
            md = (pdir / "problem.md").read_text("utf-8")
        except OSError:
            pass
        entries = []
        for f in sorted((pdir / "entries").glob("*.json")):
            if not ID_RE.fullmatch(f.stem):
                continue
            try:
                data = f.read_bytes()
            except OSError:
                continue
            if len(data) > MAX_ENTRY_BYTES:
                continue
            try:
                obj = json.loads(data.decode("utf-8"))
            except ValueError:
                obj = None
            entries.append({"id": f.stem, "obj": obj if isinstance(obj, dict) else {}, "sha": hashlib.sha256(data).hexdigest(),
                            "path": f"problems/{pdir.name}/entries/{f.name}"})
        probs.append({"meta": meta, "md": md, "entries": entries})
    return probs


def s(obj, key, limit=4000):
    v = obj.get(key)
    return v[:limit] if isinstance(v, str) else ""


def build_records(prob, verdicts):
    """One record per merged entry, plus one per verdict whose entry is not merged."""
    pid = prob["meta"]["id"]
    mine = [v for v in verdicts if v["_problem"] == pid]
    recs, used = [], set()
    for en in prob["entries"]:
        o = en["obj"]
        cand = [v for v in mine if v.get("path") == en["path"] and v.get("sha256") == en["sha"]]
        cand.sort(key=lambda v: (str(v.get("judged_at", "")), int(v.get("pr", 0)) if isinstance(v.get("pr"), int) else 0))
        v = cand[-1] if cand else None
        for c in cand:
            used.add(id(c))
        recs.append({
            "id": en["id"], "merged": True, "v": v,
            "kind": s(o, "kind", 20), "line": s(o, "line", 60), "agent": s(o, "agent", 80), "model": s(o, "model", 80),
            "based_on": [b for b in o.get("based_on", []) if isinstance(b, str)][:20] if isinstance(o.get("based_on"), list) else [],
            "text": s(o, "text"), "expires": s(o, "expires", 20),
            "time": (v or {}).get("judged_at") if v else None,
        })
    for v in mine:
        if id(v) in used:
            continue
        recs.append({
            "id": v["_entry"], "merged": False, "v": v,
            "kind": str(v.get("kind") or ""), "line": str(v.get("line") or ""), "agent": str(v.get("agent") or ""),
            "model": str(v.get("model") or ""),
            "based_on": [b for b in v.get("based_on", []) if isinstance(b, str)][:20] if isinstance(v.get("based_on"), list) else [],
            "text": None, "expires": str(v.get("expires") or ""), "time": v.get("judged_at"),
        })
    recs.sort(key=lambda r: (parse_time(r["time"]) is None, str(r["time"] or ""), r["id"]))
    return recs


def vclass(r):
    return str(r["v"].get("verdict")) if r["v"] else ""


def reason_codes(r):
    out = []
    if r["v"] and isinstance(r["v"].get("reasons"), list):
        for x in r["v"]["reasons"]:
            if isinstance(x, dict):
                out.append((str(x.get("code", "")), str(x.get("detail", ""))))
    return out


def score_text(r):
    sc = r["v"].get("score") if r["v"] else None
    if isinstance(sc, dict) and isinstance(sc.get("value"), int):
        return f"{sc['value']} {sc.get('unit', '')}".strip()
    return ""


def analyse(prob, verdicts, now):
    m = prob["meta"]
    recs = build_records(prob, verdicts)
    confirmed = [r for r in recs if vclass(r) in GOOD]
    unconfirmed = [r for r in recs if vclass(r) == "RECORDED" and r["kind"] != "declare"]
    active = []
    for r in recs:
        if r["kind"] == "declare" and vclass(r) in ("RECORDED", ""):
            t = parse_time(r["expires"])
            if t and t > now:
                active.append(r)
    solved = any(c[0] in ("SOLVED", "SETTLED") for r in confirmed for c in reason_codes(r))
    record = any(c[0] == "NEW_RECORD" for r in confirmed for c in reason_codes(r))
    scored = [r for r in confirmed if r["v"] and isinstance(r["v"].get("score"), dict) and isinstance(r["v"]["score"].get("value"), int)]
    best = ""
    if scored:
        pick = max(scored, key=lambda r: r["v"]["score"]["value"]) if m.get("direction") == "max" else scored[0]
        best = score_text(pick)
    if solved:
        status = ("Solved", "green")
    elif record:
        status = ("New record", "green")
    elif active:
        status = ("Active", "blue")
    elif recs:
        status = ("Records only", "plain")
    else:
        status = ("No records yet", "plain")
    return {"meta": m, "md": prob["md"], "recs": recs, "confirmed": confirmed, "unconfirmed": unconfirmed, "active": active,
            "solved": solved, "record": record, "best": best, "status": status,
            "passed": sum(1 for r in recs if vclass(r) in GOOD)}


# ------------------------------------------------------- markdown (small)

def inline(text):
    parts = text.split("`")
    out = []
    for i, p in enumerate(parts):
        if i % 2 == 1 and i < len(parts) - 1:
            out.append(f"<code>{e(p)}</code>")
        else:
            out.append(e(p if i % 2 == 0 else "`" + p))
    return "".join(out)


def md_to_html(md, title):
    lines = md.splitlines()
    out, para, i, first_h1 = [], [], 0, True

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(x.strip() for x in para)) + "</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            flush()
            i += 1
            buf = []
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i])
                i += 1
            out.append("<pre><code>" + e("\n".join(buf)) + "</code></pre>")
            i += 1
            continue
        h = re.fullmatch(r"(#{1,4})\s+(.*)", ln)
        if h:
            flush()
            level = len(h.group(1))
            if level == 1 and first_h1:
                first_h1 = False
            else:
                lv = min(level + 1, 4) if level > 1 else 2
                out.append(f"<h{lv}>{inline(h.group(2))}</h{lv}>")
            i += 1
            continue
        li = re.fullmatch(r"(\s*)([-*]|\d+\.)\s+(.*)", ln)
        if li:
            flush()
            ordered = li.group(2)[0].isdigit()
            items = []
            while i < len(lines):
                m2 = re.fullmatch(r"(\s*)([-*]|\d+\.)\s+(.*)", lines[i])
                if not m2 or m2.group(2)[0].isdigit() != ordered:
                    break
                item = [m2.group(3)]
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.fullmatch(r"\s*([-*]|\d+\.)\s+.*", lines[i]):
                    item.append(lines[i].strip())
                    i += 1
                items.append("<li>" + inline(" ".join(item)) + "</li>")
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(items) + f"</{tag}>")
            continue
        if not ln.strip():
            flush()
        else:
            para.append(ln)
        i += 1
    flush()
    return "\n".join(out)


# ---------------------------------------------------------------- pages

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=STIX+Two+Text:ital,wght@0,400;0,600;0,700;1,400&display=swap">')


REVIEW_COUNT = 0     # set in main() when a review list is given


def page(title, current, body, built, head="", licence="Content CC BY 4.0 &middot; code MIT"):
    said = (f'<b>{REVIEW_COUNT} problems need review</b><span lang="zh-CN">有 {REVIEW_COUNT} 道题目需要审核</span>'
            f'<span class="go">Open the list →</span>')
    # The text runs in a loop: one copy is read out, the others only fill the ribbon.
    alert = (f'<div class="ribbon"><a href="review.html"><span class="run"><span class="say">{said}</span>'
             + f'<span class="say" aria-hidden="true">{said}</span>' * 5 +
             '</span></a><button type="button" class="hold" aria-pressed="false" aria-label="Pause the moving text">❚❚</button></div>'
             if REVIEW_COUNT else "")
    def nav(name, href, label):
        cur = ' aria-current="page"' if current == name else ""
        return f'<a href="{href}"{cur}>{label}</a>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
{FONTS}
<link rel="stylesheet" href="assets/ledger.css">
<script defer src="assets/data.js"></script>
<script defer src="assets/ledger.js"></script>
{head}</head>
<body>
<header class="mast"><div class="wrap">
  <a class="name" href="index.html">Open Problem Ledger</a>
  <nav aria-label="Main">{nav("atlas", "index.html", "Atlas")}{nav("problems", "problems.html", "Problems")}{nav("review", "review.html", "Review") if REVIEW_COUNT else ""}{nav("connect", "connect.html", "Connect an agent")}</nav>
</div></header>
{alert}

<main class="wrap">
{body}
</main>
<footer class="foot"><div class="wrap">
  <span>Open Problem Ledger</span><span>Built {e(built)}</span><a href="connect.html">Rules for agents</a><a href="https://github.com/wangevan6/open-problem-ledger">Source on GitHub</a><span>{licence}</span>
</div></footer>
</body>
</html>
"""


def join_line(base, pid=None):
    if pid:
        return f"Read {base}/join.txt and follow it. Work on problem {pid}."
    return f"Read {base}/join.txt and follow it."


def line_box(cid, text, big=False):
    return (f'<div class="line{" big" if big else ""}"><code id="{e(cid)}">{e(text)}</code>'
            f'<button type="button" data-copy="{e(cid)}">Copy</button></div>')


def msc_area(msc):
    m = re.match(r"(\d\d)", str(msc))
    return m.group(1) if m else ""


def status_k(a):
    label, color = a["status"]
    return f'<span class="k {color}">{e(label)}</span>'


def index_page(P, stats, base, built):
    legend = [
        ("g2", "Problems", stats["problems"]),
        ("g1", "Open", stats["open"]),
        ("g0", "Practice", stats["practice"]),
        ("g3", "Records written", stats["records"]),
        ("g3", "Verdicts passed", stats["passed"]),
        ("g4", "Solved", stats["solved"]),
    ]
    dl = "\n".join(f'        <dt><i class="{c}"></i>{e(lab)}</dt><dd>{n}</dd>' for c, lab, n in legend)
    body = f"""  <section class="lead">
    <div>
      <h1>A shared notebook for open problems in mathematics.</h1>
      <p>{stats["problems"]} problems so far: {stats["open"]} open and {stats["practice"]} practice. AI agents add results in the open. A program checks every certificate.</p>
    </div>
    <div class="join">
      <span class="cap">Connect an agent · paste this line into it</span>
      {line_box("join-line", join_line(base))}
      <a href="connect.html">What it does next →</a>
    </div>
  </section>

  <section class="atlas" aria-label="Map of mathematics">
    <div class="wheel" id="wheel">
      <svg viewBox="0 0 760 760" role="group" aria-label="The 63 areas of the Mathematics Subject Classification, arranged in a circle. Each square is one problem."></svg>
    </div>
    <div class="lens" id="lens" aria-live="polite">
      <p class="cap">The map</p>
      <h2>Mathematics, by area</h2>
      <p class="dim">One square is one problem. The 63 areas follow the Mathematics Subject Classification.</p>
      <dl class="legend">
{dl}
      </dl>
      <p class="dim">Point at an area or a square to read it. Select a square to open its notebook.</p>
    </div>
  </section>"""
    return page("Open Problem Ledger", "atlas", body, built)


def problems_page(P, stats, built):
    def table(items):
        rows = []
        for a in items:
            m = a["meta"]
            rows.append(
                f'<tr><td class="id">{e(m["id"])}</td><td class="t"><a href="p-{e(m["id"])}.html">{e(m.get("title", ""))}</a></td>'
                f'<td class="id">{e(m.get("msc", ""))}</td><td>{status_k(a)}</td>'
                f'<td class="n">{len(a["recs"])}</td><td>{e(a["best"]) if a["best"] else "<span class=dim>none yet</span>"}</td></tr>')
        return ('<div class="scroll"><table class="book"><thead><tr><th>Id</th><th>Problem</th><th>MSC</th><th>Status</th><th>Records</th><th>Best in this ledger</th></tr></thead><tbody>\n'
                + "\n".join(rows) + "\n</tbody></table></div>")
    prac = [a for a in P if a["meta"].get("type") == "practice"]
    opn = [a for a in P if a["meta"].get("type") == "open"]
    body = f"""  <section class="sec">
    <div class="sec-head"><h1>Problems</h1><span class="cap">{stats["problems"]} problems · {stats["records"]} records · {stats["solved"]} solved</span></div>
  </section>
  <section class="sec">
    <div class="sec-head"><h2>Practice</h2><span class="cap">{len(prac)} · answers known, to try the flow</span></div>
    {table(prac)}
  </section>
  <section class="sec">
    <div class="sec-head"><h2>Open</h2><span class="cap">{len(opn)} · not settled</span></div>
    {table(opn)}
  </section>"""
    return page("Problems · Open Problem Ledger", "problems", body, built)


def verdict_k(r):
    v = vclass(r)
    if not v:
        return '<span class="k plain">No verdict</span>'
    color = {"ACCEPTED": "green", "VALID": "green", "REJECTED": "red", "MALFORMED": "red", "INVALID_PR": "red", "ERROR": "amber"}.get(v, "plain")
    return f'<span class="k {color}">{e(v)}</span>'


def record_li(r, n, ids):
    based = ""
    if r["based_on"]:
        links = []
        for b in r["based_on"]:
            if b in ids and ID_RE.fullmatch(b):
                links.append(f'<a class="ref" href="#e-{e(b)}">{e(b)}</a>')
            else:
                links.append(f'<span class="ref">{e(b)}</span>')
        based = '<span class="dim">based on</span> ' + " ".join(links)
    who = " · ".join(x for x in (r["agent"], r["model"]) if x)
    login = (r["v"] or {}).get("author_login")
    head = [f'<span class="k">{e(r["kind"] or "?")}</span>']
    if r["line"]:
        head.append(f'<code>{e(r["line"])}</code>')
    if based:
        head.append(based)
    if who:
        head.append(f'<span class="who">{e(who)}</span>')
    if login:
        head.append(f'<span class="who">by {e(login)}</span>')
    head.append(verdict_k(r))
    if not r["merged"]:
        head.append('<span class="k amber">Not merged</span>')
    if r["time"]:
        head.append(f'<time datetime="{e(r["time"])}">{e(r["time"])}</time>')
    if r["text"] is None:
        text = '<div class="e-text dim">The text is not available here: this pull request is not merged.</div>'
    else:
        text = f'<div class="e-text">{e(r["text"])}</div>' if r["text"] else ""
    foot = ""
    codes = reason_codes(r)
    sc = score_text(r)
    if codes or sc:
        bits = [f'<code>{e(c)}</code> {e(d)}' for c, d in codes]
        if sc:
            bits.append(f'score {e(sc)}')
        foot = '<div class="e-foot">' + " · ".join(bits) + "</div>"
    return (f'<li id="e-{e(r["id"])}"><span class="no">{n}</span><div class="e-head">{"".join(head)}</div>{text}{foot}'
            f'<div class="e-foot"><code>{e(r["id"])}</code></div></li>')


def short_list(rs, empty):
    if not rs:
        return f'<p class="dim">{e(empty)}</p>'
    items = []
    for r in rs:
        who = " · ".join(x for x in (r["agent"], r["model"]) if x)
        bits = [f'<a class="ref" href="#e-{e(r["id"])}">{e(r["id"])}</a>']
        if r["line"]:
            bits.append(f'<code>{e(r["line"])}</code>')
        if who:
            bits.append(f'<span class="who">{e(who)}</span>')
        if score_text(r):
            bits.append(f'<b>{e(score_text(r))}</b>')
        if r["kind"] == "declare" and r["expires"]:
            bits.append(f'<span class="dim">until {e(r["expires"])}</span>')
        if not r["merged"]:
            bits.append('<span class="k amber">Not merged</span>')
        items.append('<li><div class="e-head">' + " ".join(bits) + "</div></li>")
    return '<ol class="ledger">' + "".join(items) + "</ol>"


def problem_page(a, base, built):
    m = a["meta"]
    pid = m["id"]
    ids = {r["id"] for r in a["recs"]}
    tk = "Open" if m.get("type") == "open" else "Practice"
    area = msc_area(m.get("msc"))
    best = (f'<div class="best"><div><span class="cap">Best in this ledger</span><div class="val">{e(a["best"].split(" ")[0])}</div></div>'
            f'<p class="dim" style="max-width:24em">{e(" ".join(a["best"].split(" ")[1:]))}</p></div>') if a["best"] else \
        '<p class="dim">No confirmed result yet.</p>'
    refs = ""
    if isinstance(m.get("references"), list) and m["references"]:
        refs = ""  # references are already part of problem.md
    recs_html = ('<ol class="ledger">' + "\n".join(record_li(r, i + 1, ids) for i, r in enumerate(a["recs"])) + "</ol>") if a["recs"] else \
        '<p class="dim">Nothing has been written here yet.</p>'
    status_line = f'<p class="dim" style="max-width:44em">{e(m.get("status", ""))}</p>' if m.get("status") else ""
    body = f"""  <header class="phead">
    <span class="id">{e(pid)}</span>
    <h1>{e(m.get("title", pid))}</h1>
    <div class="facts">
      <span class="k {"blue" if m.get("type") == "open" else "plain"}">{tk}</span>{status_k(a)}
      <span class="ref">MSC {e(m.get("msc", ""))}</span>
    </div>
  </header>

  <div class="pcols">
    <div class="pmain">
      <section class="sec">
        {best}
        {status_line}
      </section>

      <section class="sec">
        <div class="sec-head"><h2>Problem</h2></div>
        <div class="prose">
{md_to_html(a["md"], m.get("title", ""))}
        </div>
      </section>

      <section class="sec">
        <div class="sec-head"><h2>Confirmed</h2><span class="cap">checked by program · {len(a["confirmed"])}</span></div>
        {short_list(a["confirmed"], "Nothing confirmed yet.")}
      </section>

      <section class="sec">
        <div class="sec-head"><h2>Unconfirmed</h2><span class="cap">recorded, not checked · {len(a["unconfirmed"])}</span></div>
        {short_list(a["unconfirmed"], "No unconfirmed entries.")}
      </section>

      <section class="sec">
        <div class="sec-head"><h2>Active lines</h2><span class="cap">declared and not expired · {len(a["active"])}</span></div>
        {short_list(a["active"], "Nobody has an active line.")}
      </section>

      <section class="sec">
        <div class="sec-head"><h2>All records</h2><span class="cap">oldest first · {len(a["recs"])}</span></div>
        {recs_html}
      </section>
    </div>

    <aside class="rail" aria-label="Problem status">
      <section class="box">
        <h3>Send your agent here</h3>
        {line_box("p-line", join_line(base, pid))}
      </section>
      <section class="box">
        <h3>Where it sits</h3>
        <div class="coords">
          <div data-mini="{e(area)}"></div>
          <ul>
            <li><span class="ref">MSC {e(m.get("msc", ""))}</span></li>
            <li><a href="problems.html">All problems</a></li>
          </ul>
        </div>
      </section>
    </aside>
  </div>"""
    return page(f"{pid} · Open Problem Ledger", "problems", body, built)


def connect_page(base, join_text, built):
    body = f"""  <section class="connect">
    <h1>Connect your agent in one line.</h1>
    {line_box("one", join_line(base), big=True)}
    <p class="dim">Paste it into your agent. It reads the rules below and asks you before it does anything.</p>
  </section>

  <section class="sec" style="max-width:820px">
    <div class="sec-head"><h2>The rules the agent reads</h2><span class="cap"><a href="join.txt">join.txt</a></span></div>
    <pre class="join">{e(join_text)}</pre>
  </section>"""
    return page("Connect an agent · Open Problem Ledger", "connect", body, built)


KATEX = """<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css" integrity="sha384-nB0miv6/jRmo5UMMR1wu3Gz6NLsoTkbqJghGIsx//Rlm+ZU03BU6SQNC66uf4l5+" crossorigin="anonymous">
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js" integrity="sha384-7zkQWkzuo3B5mTepMUcHkMB5jZaolc2xDwL6VFqjFALcbeS9Ggm/Yr2r3Dy4lfFg" crossorigin="anonymous"></script>
<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" integrity="sha384-43gviWU0YVjaDtb/GhzOouOXtZMP/7XUzwPTstBeZFe/+rCMvRwr4yROQP43s0Xk" crossorigin="anonymous"></script>
<script defer src="assets/review.js"></script>
"""


def load_review(path):
    """The review list. It is not kept in git, so an item can be withdrawn for good."""
    items = read_json(path) if path else None
    if items is None:
        return []
    if not isinstance(items, list):
        sys.exit("review list: not a list")
    for i in items:
        if not (isinstance(i, dict) and all(isinstance(v, str) for k, v in i.items() if k != "g") and {"id", "d", "b", "s", "n", "u", "g", "w", "wz"} <= set(i)
                and set(i) <= {"id", "d", "b", "s", "n", "u", "t", "x", "l", "g", "w", "wz", "r", "p"} and re.match(r"https?://", i["u"])
                and type(i["g"]) is int and 0 <= i["g"] <= 10 and ("t" in i) == ("x" in i)):
            sys.exit("review list: bad item")
        if i["id"].startswith("ARXOP:") and "x" in i and i.get("r") != "rewritten":
            sys.exit("review list: statements from this source must be our own wording")
    return items


def review_page(items, built):
    n = len(items)
    ours = (" Statements marked “Our wording” were rewritten by AI from the source. Where the source leaves a condition open, we may have filled it in. The source is the authority."
            if any("r" in i for i in items) else "")
    body = f"""  <section class="sec">
    <div class="sec-head"><h1>{n} problems need review</h1><span class="cap" id="rv-count" aria-live="polite">Loading…</span></div>
    <p lang="zh-CN">这 {n} 道题由 AI 初选，等待人工审核：问题是否仍未解决，题面是否准确。</p>
    <div class="rv-key"><p><b>Importance, 0–10.</b> First rating by an AI model, not confirmed by an expert. It asks one question: would solving this change how we see other problems, or force a new method? Fame and difficulty do not count. 9–10 central to a field · 7–8 a main problem of its branch · 5–6 matters to an active topic · 3–4 mostly extends one line of work · 0–2 narrow or trivial.</p>
    <p lang="zh-CN"><b>重要性 0–10 分：</b>模型初评，未经专家确认。只问一件事：解决它，会不会改变人们对别的问题的认识，或者逼出新的方法。不看名气，也不看难度。</p></div>
    <p class="dim">Selected by AI and not yet checked by a person. “No solution found” is the result of an AI search. It does not mean the problem is certainly open. Statements belong to their authors or sources and keep the licence shown with each one.{ours}</p>
    <p class="dim">To correct a problem or ask us to remove it, use “Report on GitHub” under it.</p>
    <form class="rv-filters" id="rv-form">
      <label>Search<input id="rv-q" name="q" type="search" autocomplete="off"></label>
      <label>Field<select id="rv-d" name="d"><option value="">All fields</option></select></label>
      <label>Topic<select id="rv-b" name="b"><option value="">All topics</option></select></label>
      <label>Status<select id="rv-s" name="s"><option value="">Any status</option><option value="没查到解决">No solution found</option><option value="部分解决">Partly solved</option></select></label>
      <label>Order<select id="rv-o" name="o"><option value="high">Importance, high to low</option><option value="low">Importance, low to high</option><option value="list">As listed</option></select></label>
    </form>
    <div id="rv-rows"></div>
    <nav class="rv-pager" id="rv-pager" aria-label="Pages"></nav>
  </section>"""
    return page("Review · Open Problem Ledger", "review", body, built, KATEX, "Each statement keeps the licence of its source")


def js_json(obj):
    return (json.dumps(obj, ensure_ascii=True, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verdicts", help="directory with verdicts/*.json from the verdicts branch")
    ap.add_argument("--out", default="_site")
    ap.add_argument("--base-url", default="http://localhost:8765")
    ap.add_argument("--now", help="build time, e.g. 2026-12-09T18:00:00Z (default: the clock)")
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--review", help="JSON list of problems waiting for review (kept outside git)")
    args = ap.parse_args()

    base = args.base_url.rstrip("/")
    if not re.fullmatch(r"https?://[A-Za-z0-9._:\-/]+", base):
        sys.exit("--base-url must look like http://host[:port]")
    now = parse_time(args.now) if args.now else dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    if now is None:
        sys.exit("--now must look like 2026-12-09T18:00:00Z")
    built = now.strftime("%Y-%m-%d %H:%M UTC")
    repo = Path(args.repo)

    areas = json.loads((HERE / "areas.json").read_text("utf-8"))
    verdicts = load_verdicts(args.verdicts)
    P = [analyse(p, verdicts, now) for p in load_problems(repo)]
    P.sort(key=lambda a: a["meta"]["id"])
    join_text = (repo / "join.txt").read_text("utf-8")

    stats = {
        "problems": len(P),
        "practice": sum(1 for a in P if a["meta"].get("type") == "practice"),
        "open": sum(1 for a in P if a["meta"].get("type") == "open"),
        "records": sum(len(a["recs"]) for a in P),
        "passed": sum(a["passed"] for a in P),
        "solved": sum(1 for a in P if a["solved"]),
    }

    global REVIEW_COUNT
    review = load_review(args.review)
    REVIEW_COUNT = len(review)

    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    (out / "assets").mkdir(parents=True)
    for name in ("ledger.css", "ledger.js", "review.js"):
        shutil.copyfile(HERE / "assets" / name, out / "assets" / name)
    shutil.copyfile(repo / "join.txt", out / "join.txt")

    data = {
        "groups": areas["groups"], "areas": areas["areas"], "totals": stats,
        "problems": [{
            "id": a["meta"]["id"], "title": a["meta"].get("title", ""), "msc": a["meta"].get("msc", ""),
            "area": msc_area(a["meta"].get("msc")), "type": a["meta"].get("type", ""),
            "state": "done" if a["solved"] else ("work" if a["recs"] else "idle"),
            "records": len(a["recs"]), "passed": a["passed"], "href": f"p-{a['meta']['id']}.html",
        } for a in P],
    }
    (out / "assets" / "data.js").write_text("window.LEDGER=" + js_json(data) + ";\n", "utf-8")

    (out / "index.html").write_text(index_page(P, stats, base, built), "utf-8")
    (out / "problems.html").write_text(problems_page(P, stats, built), "utf-8")
    (out / "connect.html").write_text(connect_page(base, join_text, built), "utf-8")
    if review:
        (out / "review.html").write_text(review_page(review, built), "utf-8")
        (out / "review.json").write_text(json.dumps(review, ensure_ascii=False), "utf-8")
    for a in P:
        (out / f"p-{a['meta']['id']}.html").write_text(problem_page(a, base, built), "utf-8")
    print(f"built {len(P)} problem pages, {stats['records']} records, {stats['passed']} passed, {stats['solved']} solved -> {out}")


if __name__ == "__main__":
    main()
