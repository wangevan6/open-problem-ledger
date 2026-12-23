/* Open Problem Ledger - page script. No network requests.
   Every number comes from assets/data.js, which build.py computes from the repository. */
(function () {
  "use strict";
  var D = document;
  var NS = "http://www.w3.org/2000/svg";
  var DATA = window.LEDGER || { groups: [], areas: [], problems: [], totals: {} };
  function $(s, r) { return (r || D).querySelector(s); }
  function $$(s, r) { return Array.prototype.slice.call((r || D).querySelectorAll(s)); }
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function el(tag, attrs, parent, text) {
    var e = D.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  var GROUPS = DATA.groups;
  var AREAS = DATA.areas;     /* [code, name, group] */
  var LIVE = DATA.problems;
  var COUNT = {};
  LIVE.forEach(function (p) { COUNT[p.area] = (COUNT[p.area] || 0) + 1; });

  var GAP = 1.6 * Math.PI / 180;
  function sectors() {
    var W = 0, cnt = function (a) { return COUNT[a[0]] || 0; };
    AREAS.forEach(function (a) { W += 2 + Math.sqrt(cnt(a)); });
    var avail = 2 * Math.PI - GROUPS.length * GAP, ang = -Math.PI / 2 + GAP / 2, out = [], g = 0;
    AREAS.forEach(function (a) {
      if (a[2] !== g) { ang += GAP; g = a[2]; }
      var span = (2 + Math.sqrt(cnt(a))) / W * avail;
      out.push({ code: a[0], name: a[1], n: cnt(a), g: a[2], a0: ang, a1: ang + span });
      ang += span;
    });
    return out;
  }
  function pt(c, r, a) { return [c + r * Math.cos(a), c + r * Math.sin(a)]; }
  function wedge(c, r0, r1, a0, a1) {
    var p = pt(c, r1, a0), q = pt(c, r1, a1), s = pt(c, r0, a1), t = pt(c, r0, a0), big = a1 - a0 > Math.PI ? 1 : 0;
    return "M" + p[0].toFixed(1) + "," + p[1].toFixed(1) + " A" + r1 + "," + r1 + " 0 " + big + " 1 " + q[0].toFixed(1) + "," + q[1].toFixed(1) +
      " L" + s[0].toFixed(1) + "," + s[1].toFixed(1) + " A" + r0 + "," + r0 + " 0 " + big + " 0 " + t[0].toFixed(1) + "," + t[1].toFixed(1) + " Z";
  }

  /* ---------- the wheel: the 63 MSC areas, one square per problem ---------- */
  var wheel = $("#wheel");
  if (wheel) {
    var C = 380, SEC = sectors(), svg = $("svg", wheel), lens = $("#lens"), lensHome = lens.innerHTML;
    var R = { hub: 56, live0: 65, mid: 153, outer: 300, grp: 332 };
    [R.hub, R.mid, R.outer].forEach(function (r, i) {
      el("circle", { cx: C, cy: C, r: r, "class": i === 0 || i === 2 ? "ring strong" : "ring" }, svg);
    });
    var prevG = -1;
    SEC.forEach(function (s) {
      var strong = s.g !== prevG; prevG = s.g;
      var a = strong ? s.a0 - GAP / 2 : s.a0, p0 = pt(C, strong ? R.hub : R.mid, a), p1 = pt(C, R.outer + (strong ? 40 : 0), a);
      el("line", { x1: p0[0], y1: p0[1], x2: p1[0], y2: p1[1], "class": strong ? "spoke strong" : "spoke" }, svg);
      var mid = (s.a0 + s.a1) / 2, lp = pt(C, R.outer + 14, mid), deg = mid * 180 / Math.PI, flip = Math.cos(mid) < 0;
      el("text", { x: lp[0], y: lp[1], "class": s.n ? "code" : "code empty", "text-anchor": "middle", "dominant-baseline": "central",
        transform: "rotate(" + (flip ? deg + 180 : deg) + " " + lp[0] + " " + lp[1] + ")" }, svg, s.code);
    });
    GROUPS.forEach(function (name, g) {
      var mine = SEC.filter(function (s) { return s.g === g; });
      if (!mine.length) return;
      var a0 = mine[0].a0, a1 = mine[mine.length - 1].a1, mid = (a0 + a1) / 2;
      var under = Math.sin(mid) > 0, r = under ? R.grp + 9 : R.grp, p = pt(C, r, under ? a1 : a0), q = pt(C, r, under ? a0 : a1);
      el("path", { id: "g" + g, d: "M" + p[0] + "," + p[1] + " A" + r + "," + r + " 0 0 " + (under ? 0 : 1) + " " + q[0] + "," + q[1], fill: "none" }, svg);
      var t = el("text", { "class": "group" }, svg);
      el("textPath", { href: "#g" + g, startOffset: "50%", "text-anchor": "middle" }, t, name.toUpperCase());
    });
    el("text", { x: C, y: C - 4, "class": "hub-n", "text-anchor": "middle" }, svg, String(LIVE.length));
    el("text", { x: C, y: C + 16, "class": "hub-l", "text-anchor": "middle" }, svg, "PROBLEMS");

    var show = function (html) { lens.innerHTML = html; };
    SEC.forEach(function (s) {
      var mine = LIVE.filter(function (l) { return l.area === s.code; });
      var a = el("a", { href: "problems.html", "class": "sec", "aria-label": s.code + " " + s.name }, svg);
      el("path", { d: wedge(C, R.hub, R.outer, s.a0, s.a1) }, a);
      var over = function () {
        show('<p class="cap">Area ' + esc(s.code) + ' · ' + esc(GROUPS[s.g]) + '</p><h2>' + esc(s.name) + '</h2>' +
          '<dl class="counts"><dt>Problems in this area</dt><dd>' + s.n + '</dd>' +
          '<dt>With records</dt><dd>' + mine.filter(function (l) { return l.records > 0; }).length + '</dd>' +
          '<dt>Solved</dt><dd>' + mine.filter(function (l) { return l.state === "done"; }).length + '</dd></dl>' +
          (s.n ? '<p><a href="problems.html">All problems →</a></p>' : '<p class="dim">No problems in this area yet.</p>'));
      };
      a.addEventListener("mouseenter", over); a.addEventListener("focus", over);
    });
    SEC.forEach(function (s) {
      var mine = LIVE.filter(function (l) { return l.area === s.code; }), q = 8.2, rad = R.live0 + 2, span = s.a1 - s.a0 - .014, i = 0;
      while (i < mine.length) {
        var m = Math.max(1, Math.min(mine.length - i, Math.floor(rad * span / q)));
        for (var j = 0; j < m; j++, i++) {
          (function (l, an) {
            var p = pt(C, rad, an), a = el("a", { href: l.href, "class": "live " + l.state, "aria-label": l.id + ", " + l.title }, svg);
            el("rect", { x: p[0] - 4.1, y: p[1] - 4.1, width: 8.2, height: 8.2, "class": "hit" }, a);
            el("rect", { x: p[0] - 3, y: p[1] - 3, width: 6, height: 6 }, a);
            var over = function () {
              show('<p class="cap">' + esc(l.id) + ' · ' + esc(l.msc) + ' · ' + esc(l.type) + '</p><h2>' + esc(l.title) + '</h2>' +
                '<dl class="counts"><dt>Records</dt><dd>' + l.records + '</dd><dt>Verdicts passed</dt><dd>' + l.passed + '</dd></dl>' +
                '<p><a href="' + esc(l.href) + '">Open the notebook →</a></p>');
            };
            a.addEventListener("mouseenter", over); a.addEventListener("focus", over);
          })(mine[i], s.a0 + .007 + (j + .5) * span / m);
        }
        rad += q;
      }
    });
    wheel.addEventListener("mouseleave", function () { show(lensHome); });
  }

  /* small wheel on a problem page: where the problem sits */
  $$("[data-mini]").forEach(function (box) {
    var want = box.getAttribute("data-mini").split(","), C2 = 60, sv = el("svg", { viewBox: "0 0 120 120", role: "img", "aria-label": "Position on the map of mathematics" }, box);
    sectors().forEach(function (s) {
      var i = want.indexOf(s.code);
      el("path", { d: wedge(C2, 30, 54, s.a0, s.a1), "class": i === 0 ? "mini on" : "mini" }, sv);
    });
    el("circle", { cx: C2, cy: C2, r: 3, "class": "mini-hub" }, sv);
  });

  /* ---------- copy buttons ---------- */
  $$("[data-copy]").forEach(function (b) {
    var label = b.textContent;
    b.addEventListener("click", function () {
      var src = D.getElementById(b.getAttribute("data-copy")); if (!src) return;
      var done = function (ok) { b.textContent = ok ? "Copied" : "Select it"; setTimeout(function () { b.textContent = label; }, 1600); };
      var fallback = function () {
        try { var r = D.createRange(); r.selectNodeContents(src); var s = window.getSelection(); s.removeAllRanges(); s.addRange(r); done(D.execCommand && D.execCommand("copy")); } catch (e) { done(false); }
      };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(src.textContent.trim()).then(function () { done(true); }, fallback); else fallback();
    });
  });
})();

// The ribbon's pause button.
document.addEventListener("click", (e) => {
  const b = e.target.closest(".ribbon .hold");
  if (!b) return;
  const held = b.parentElement.classList.toggle("held");
  b.setAttribute("aria-pressed", held);
  b.textContent = held ? "▶" : "❚❚";
  b.setAttribute("aria-label", held ? "Start the moving text" : "Pause the moving text");
});
