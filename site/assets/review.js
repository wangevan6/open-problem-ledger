// The review list is untrusted text: it only reaches the page through textContent.
(() => {
  const $ = (id) => document.getElementById(id), f = $("rv-form"), PER = 20;
  const FIELD = { "组合数学": "Combinatorics", "偏微分方程与多尺度建模": "PDE and multiscale modelling", "随机分析与随机动力系统": "Stochastic analysis and dynamics", "机器学习的数学理论": "Mathematics of machine learning" };
  let all = [], page = 1;
  function el(tag, props = {}, ...kids) {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(props)) k in n ? (n[k] = v) : n.setAttribute(k, v);
    n.append(...kids.filter(Boolean));
    return n;
  }
  function topics() {
    const keep = f.b.value, list = [...new Set(all.filter((i) => !f.d.value || i.d === f.d.value).map((i) => i.b))].sort();
    f.b.replaceChildren(el("option", { value: "" }, "All topics"), ...list.map((b) => el("option", { value: b }, b)));
    f.b.value = list.includes(keep) ? keep : "";
  }
  function row(i) {
    const part = i.s === "部分解决";
    const report = "https://github.com/wangevan6/open-problem-ledger/issues/new?title=" + encodeURIComponent("Review: " + i.id);
    return el("article", { className: "rv" }, el("div", { className: "rv-top" },
      el("div", {}, el("span", { className: "ref" }, i.id), el("h2", {}, i.t || el("span", { lang: "zh-CN" }, i.n)), i.t ? el("p", { lang: "zh-CN" }, i.n) : ""),
      el("p", { className: "rv-score", title: "First rating by an AI model, not confirmed by an expert" }, el("b", {}, i.g + "/10"), el("span", {}, "importance"), el("span", { lang: "zh-CN" }, "模型初评"))),
      el("p", { className: "rv-meta" }, el("span", {}, FIELD[i.d] || i.d), el("span", {}, i.b), el("span", { className: "k " + (part ? "amber" : "blue") }, part ? "Partly solved" : "No solution found"),
        i.r ? el("span", { className: "k plain" }, "Our wording") : ""),
      i.x ? el("div", { className: "rv-text" }, i.x.replace(/\s*(\$\$[^$]+\$\$)\s*/g, "$1")) : el("p", { className: "dim" }, "The full statement is being written. Until then, read the question in the paper. ", el("span", { lang: "zh-CN" }, "题面正在写，暂时请看论文。")),
      el("details", { className: "rv-why" }, el("summary", {}, `Why ${i.g}/10?`), el("p", {}, i.w), el("p", { lang: "zh-CN" }, i.wz), el("p", { className: "dim" }, "First rating by an AI model, not confirmed by an expert. 模型初评，未经专家确认。")),
      el("p", { className: "rv-meta" }, el("a", { href: i.u, rel: "noopener nofollow" }, i.x ? "Source" : "Read the paper"), el("a", { href: report, rel: "noopener" }, "Report on GitHub"), i.p ? el("span", { lang: "zh-CN" }, "原文位置：" + i.p) : "", i.l ? el("span", {}, "Licence: " + i.l) : ""));
  }
  function draw() {
    const words = f.q.value.toLowerCase().split(/\s+/).filter(Boolean);
    const hit = all.filter((i) => ["d", "b", "s"].every((k) => !f[k].value || i[k] === f[k].value) && words.every((w) => [i.id, i.t, i.n, i.x].join(" ").toLowerCase().includes(w)));
    if (f.o.value !== "list") hit.sort((a, b) => (f.o.value === "high" ? b.g - a.g : a.g - b.g));
    const pages = Math.max(1, Math.ceil(hit.length / PER));
    page = Math.min(page, pages);
    $("rv-count").textContent = `${hit.length} shown of ${all.length}`;
    const box = $("rv-rows");
    box.replaceChildren(...(hit.length ? hit.slice((page - 1) * PER, page * PER).map(row) : [el("p", {}, "No problems match. Remove a filter.")]));
    if (window.renderMathInElement) renderMathInElement(box, { throwOnError: false, delimiters: [
      { left: "$$", right: "$$", display: true }, { left: "\\[", right: "\\]", display: true }, { left: "$", right: "$", display: false }, { left: "\\(", right: "\\)", display: false }] });
    const btn = (t, d, off) => el("button", { type: "button", disabled: off, onclick: () => { page += d; draw(); scrollTo(0, 0); } }, t);
    $("rv-pager").replaceChildren(btn("Previous", -1, page <= 1), el("span", {}, `Page ${page} of ${pages}`), btn("Next", 1, page >= pages));
  }
  f.addEventListener("input", () => { page = 1; topics(); draw(); });
  f.addEventListener("submit", (e) => e.preventDefault());
  document.addEventListener("DOMContentLoaded", async () => {
    try {
      const r = await fetch("review.json");
      if (!r.ok) throw new Error(r.status);
      all = await r.json();
      f.d.append(...[...new Set(all.map((i) => i.d))].map((d) => el("option", { value: d }, FIELD[d] || d)));
      topics(); draw();
    } catch (e) { console.error(e); $("rv-count").textContent = "The list did not load. Reload the page."; }
  });
})();
