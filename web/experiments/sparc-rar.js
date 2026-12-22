"use strict";

(() => {
  const {t, pageURL} = window.OSL;
  const {models, reference, judge, curve, plotted, observed} = window.RAR;
  const $ = id => document.getElementById(id);
  const ends = ["low", "high"];
  const ranks = models.map((_, i) => i + 1);
  let rank, shown, exact;

  // Eight decades on each axis, so a slope of 1 is drawn at 45 degrees.
  const px = x => 60 + (Math.log10(x) + 4) * 60;
  const py = y => 490 - (Math.log10(y) + 3) * 60;

  function draw(tag, props, text = "") {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
    el.textContent = text;
    $("marks").append(el);
  }
  const path = points => "M" + points.map(([x, y]) => px(x).toFixed(1) + " " + py(y).toFixed(1)).join("L");
  const power = n => "10" + String(n).replace("-", "⁻").replace(/\d/, d => "⁰¹²³⁴⁵"[d]);

  function plot(model) {
    $("marks").replaceChildren();
    const [left, right] = observed.map(px);
    draw("rect", {x:left, y:10, width:right - left, height:480, class:"observed"});
    for (let i = 0; i <= 8; i += 2) {
      draw("path", {d:`M${60 + i * 60} 10V490M60 ${490 - i * 60}H540`, class:"grid"});
      draw("text", {x:60 + i * 60, y:514, "text-anchor":"middle"}, power(i - 4));
      draw("text", {x:52, y:496 - i * 60, "text-anchor":"end"}, power(i - 3));
    }
    draw("path", {d:path(curve(reference, plotted)), class:"reference"});
    draw("path", {d:path(curve(model.y, plotted, model.cusp)), class:"fit",
      "clip-path":shown ? "url(#frame)" : "url(#seen)"});
    if (!shown) for (const x of [(60 + left) / 2, (right + 540) / 2])
      draw("text", {x, y:262, "text-anchor":"middle", class:"unknown"}, "?");
    $("plot-title").textContent = t("Formula " + rank + " and the reference curve, observed acceleration against visible matter",
      "公式 " + rank + " 与参考曲线，观测加速度随可见物质加速度的变化");
  }

  const lowText = m => m.low ? "x^" + m.low : t("flat", "持平");
  function highText({slope, factor}) {
    if (slope === Infinity) return t("too fast", "过快");
    if (slope === 0) return t("flat", "持平");
    return slope === 1 ? (factor === 1 ? "x" : factor + "x") : "x^" + slope.toFixed(4);
  }

  function describe(m) {
    if (!shown) return t("Shown only where there are data. The rest appears when you check.",
      "目前只画出有数据的区间，核对后显示其余部分。");
    const {slope, factor} = m.high;
    const low = m.low ? t("Towards zero it falls like ", "趋近零时按 ") + lowText(m) + t(".", " 下降。")
      : t("Towards zero it levels off at y ≈ ", "趋近零时停在 y ≈ ") + m.y(0).toFixed(3) + t(".", "。");
    const high = slope === Infinity ? t(" At the high end it outgrows every power of x.", "高端增长快于 x 的任何次幂。")
      : slope === 0 ? t(` It diverges at x ≈ ${m.pole.toFixed(0)}, then drops towards y ≈ ${factor.toFixed(1)}.`,
        `在 x ≈ ${m.pole.toFixed(0)} 处发散，随后降向 y ≈ ${factor.toFixed(1)}。`)
      : t(" At the high end it approaches ", "高端趋近 ") + highText(m.high) + t(".", "。");
    const cusp = m.cusp ? t(` It has a cusp at x ≈ ${m.cusp.toPrecision(2)}.`, `在 x ≈ ${m.cusp.toPrecision(2)} 处有尖点。`) : "";
    return low + high + cusp;
  }

  function result() {
    const truth = models.map(m => judge(m, exact));
    const boxes = ranks.flatMap(r => ends.map(end => [$(end + "-" + r).checked, truth[r - 1][end]]));
    const right = boxes.filter(([guess, answer]) => guess === answer).length;
    const answer = exact
      ? t("None of the ten. Only formula 6 has slope exactly ½, and it grows too fast at the high end.",
          "一条也没有。只有公式 6 的低端斜率恰为 ½，但它在高端增长过快。")
      : t("Two of the ten, 7 and 10. The paper gives the six top-ranked formulas almost all of the probability, yet each fails at one end or both.",
          "有两条，公式 7 和 10。论文把几乎全部概率给了排名前六的公式，但它们每条都至少在一端不合格。");
    const score = $("predicted").value
      ? t(` You called ${right} of 20 ends correctly.`, `你判断对了 20 处中的 ${right} 处。`) : "";
    return answer + score;
  }

  function render(save = true) {
    const model = models[rank - 1];
    const hash = "#" + rank + (shown ? "/answer" : "") + (shown && exact ? "/exact" : "");
    if (save && location.protocol !== "file:") history.replaceState(null, "", hash);
    $("language").href = pageURL("sparc-rar.html" + hash, t("zh", "en"));
    for (const r of ranks) {
      $("f" + r).setAttribute("aria-pressed", r === rank);
      const m = models[r - 1], truth = judge(m, exact);
      for (const end of ends) {
        const box = $(end + "-" + r), mark = box.nextElementSibling;
        box.disabled = shown;
        mark.className = shown ? (truth[end] ? "pass" : "fail") : "";
        mark.textContent = shown ? (truth[end] ? "✓ " : "✗ ") + (end === "low" ? lowText(m) : highText(m.high)) : "";
      }
    }
    $("check").hidden = shown;
    $("after").hidden = !shown;
    for (const b of $("rule").querySelectorAll("button")) b.setAttribute("aria-pressed", (b.value === "exact") === exact);
    $("outcome").textContent = shown ? result() : "";
    $("caption").textContent = t("Formula ", "公式 ") + rank + t(". ", "。") + describe(model);
    plot(model);
  }

  function route() {
    const match = /^#(10|[1-9])(\/answer(\/exact)?)?$/.exec(location.hash) || [];
    // Skip to content and Back to top also change the hash. Put the current state back.
    if (rank && !match[1]) return render();
    rank = Number(match[1] || 1);
    shown = Boolean(match[2]);
    exact = Boolean(match[3]);
    render(false);
  }

  for (const r of ranks) $("f" + r).onclick = () => { rank = r; render(); };
  $("check").onclick = () => { shown = true; $("predicted").value = "yes"; render(); $("outcome").focus(); };
  $("again").onclick = () => {
    shown = exact = false;
    $("predicted").value = "";
    for (const r of ranks) for (const end of ends) $(end + "-" + r).checked = false;
    render();
    $("f" + rank).focus();
  };
  for (const b of $("rule").querySelectorAll("button")) b.onclick = () => { exact = b.value === "exact"; render(); };
  $("seen-range").setAttribute("x", px(observed[0]));
  $("seen-range").setAttribute("width", px(observed[1]) - px(observed[0]));
  $("lab").hidden = $("view").hidden = false;
  window.addEventListener("hashchange", route);
  route();
})();
