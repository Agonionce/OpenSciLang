"use strict";

(() => {
  const {t, pageURL} = window.OSL;
  const {A_MIN, A_MAX, models, branches} = window.CosmoGen;
  const $ = id => document.getElementById(id);
  const breaks = m => m.poles.some(p => p > 1);
  const broken = models.filter(breaks);
  let picks = new Set(), rank = 0; // rank 0 means the answer is still hidden

  // Chart frame in viewBox units. R is drawn from -R_MAX to R_MAX.
  const LEFT = 36, RIGHT = 470, TOP = 34, BOTTOM = 364, R_MAX = 4;
  const x = a => LEFT + (a - A_MIN) / (A_MAX - A_MIN) * (RIGHT - LEFT);
  const y = r => (TOP + BOTTOM) / 2 - r / R_MAX * (BOTTOM - TOP) / 2;

  function draw(tag, props, text = "") {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
    el.textContent = text;
    $("plot").append(el);
    return el;
  }

  function plot(m) {
    $("plot").replaceChildren();
    draw("rect", {x: LEFT, y: y(0), width: RIGHT - LEFT, height: BOTTOM - y(0), class: "negative"});
    for (const r of [-4, -2, 0, 2, 4]) {
      draw("line", {x1: LEFT, x2: RIGHT, y1: y(r), y2: y(r), class: r ? "grid" : "zero"});
      draw("text", {x: LEFT - 7, y: y(r) + 5, "text-anchor": "end"}, String(r).replace("-", "−"));
    }
    for (const a of [0.5, 1, 1.5, 2, 2.5, 3]) {
      draw("text", {x: x(a), y: BOTTOM + 20, "text-anchor": a === 3 ? "end" : "middle"}, a);
    }
    draw("text", {x: (LEFT + RIGHT) / 2, y: 407, "text-anchor": "middle"}, t("scale factor a", "尺度因子 a"));
    draw("text", {x: RIGHT - 6, y: BOTTOM - 10, "text-anchor": "end"}, t("negative density", "负密度"));
    draw("line", {x1: x(1), x2: x(1), y1: TOP, y2: BOTTOM, class: "today"});
    draw("text", {x: x(1) + 6, y: y(0) + 20}, t("today", "今天"));
    for (const p of m.poles) {
      draw("line", {x1: x(p), x2: x(p), y1: TOP - 8, y2: BOTTOM, class: "pole"});
      draw("text", {x: x(p), y: 18, "text-anchor": "middle", class: "pole-label"},
        t("pole ", "极点 ") + p.toFixed(3));
    }
    for (const points of branches(m)) {
      const sign = Math.sign(points[1][1]);
      const shown = points.filter(([, r]) => Math.abs(r) <= R_MAX);
      // Extend to the frame wherever this side of a pole runs off the chart.
      const line = shown.map(([a, r]) => [x(a), y(r)]);
      const edge = y(sign * R_MAX);
      for (const [end, first] of [[points[0], true], [points.at(-1), false]]) {
        if (Math.abs(end[1]) <= R_MAX) continue;
        const px = line[first ? 0 : line.length - 1][0];
        line[first ? "unshift" : "push"]([px, edge]);
        draw("path", {d: `M${px - 6} ${edge + sign * 12}h12l-6 ${-sign * 12}Z`, class: sign < 0 ? "below" : "above"});
        draw("text", {x: px + (first ? 10 : -10), y: edge + (sign > 0 ? 17 : -8),
          "text-anchor": first ? "start" : "end"}, sign > 0 ? "+∞" : "−∞");
      }
      draw("polyline", {points: line.map(p => p.map(v => v.toFixed(1)).join()).join(" "),
        class: sign < 0 ? "curve below" : "curve above"});
    }
    draw("circle", {id: "dot", r: 5});
  }

  function readout() {
    const a = Number($("a").value), r = models[rank - 1].density(a);
    const off = Math.abs(r) > R_MAX;
    $("readout").textContent = "a = " + a.toFixed(2) + " · R = " + r.toFixed(3).replace("-", "−") +
      (off ? t(" (off chart)", "（超出图框）") : "");
    $("a").setAttribute("aria-valuetext", $("readout").textContent);
    $("dot").setAttribute("cx", x(a));
    $("dot").setAttribute("cy", y(Math.max(-R_MAX, Math.min(R_MAX, r))));
    $("dot").setAttribute("class", r < 0 ? "below" : "above");
  }

  function fate(m) {
    if (m.rank === 20) {
      return t(`The density climbs to +∞ at a = ${m.poles[1].toFixed(3)}, then the formula returns from −∞. ` +
          `Another pole sits in the past, at a = ${m.poles[0].toFixed(3)}. Rank 2 has the same shape, aᵃ − ka. ` +
          "Its fit gives k = 1/D = 0.817. Here k = D² = 1.276, and any k above 1 creates two poles.",
        `密度在 a = ${m.poles[1].toFixed(3)} 处升至 +∞，公式随后从 −∞ 返回。过去的 a = ${m.poles[0].toFixed(3)} 处` +
          "还有一个极点。第 2 名的函数形状相同，都是 aᵃ − ka。它的拟合值为 k = 1/D = 0.817，这里 k = D² = 1.276。只要 k 大于 1，就会出现两个极点。");
    }
    const values = branches(m)[0].map(p => p[1]);
    const [lo, hi] = [Math.min(...values), Math.max(...values)].map(v => v.toFixed(3));
    return t(`No pole. From a = 0.1 to 3, R stays between ${lo} and ${hi}.`,
        `没有极点。a 从 0.1 到 3，R 始终在 ${lo} 与 ${hi} 之间。`) +
      ([12, 17].includes(m.rank) ? t(" It keeps growing beyond the chart but stays finite at every a.",
        "超出图框后仍持续增长，但在任何有限的 a 处都不发散。") : "");
  }

  function verdict() {
    const caught = broken.every(m => picks.has(m.rank));
    const extra = [...picks].filter(r => !breaks(models[r - 1])).length;
    if (!caught) return t("One breaks, and you didn’t pick it: rank 20.", "只有一个会失效，你没有选中：第 20 名。");
    if (!extra) return t("Exactly right. Only rank 20 breaks.", "完全正确，只有第 20 名会失效。");
    return t(`You caught rank 20, the only one that breaks. Your other ${extra === 1 ? "pick stays" : extra + " picks stay"} positive.`,
      `你选中了唯一会失效的第 20 名。另外 ${extra} 个始终为正。`);
  }

  function render() {
    const revealed = rank > 0;
    for (const m of models) {
      const card = $("cards").children[m.rank - 1];
      card.setAttribute("aria-pressed", revealed ? m.rank === rank : picks.has(m.rank));
      card.classList.toggle("broken", revealed && breaks(m));
      card.lastChild.textContent = !revealed ? (picks.has(m.rank) ? t("your pick", "已选") : "") :
        (breaks(m) ? t("breaks", "失效") : t("stays positive", "始终为正")) +
        (picks.has(m.rank) ? t(" · your pick", " · 你选的") : "");
    }
    $("ask").hidden = revealed;
    $("result").hidden = !revealed;
    $("count").textContent = picks.size ? t(`${picks.size} of 20 picked`, `已选 ${picks.size} / 20`)
      : t("None picked. That is also a prediction.", "尚未选择。一个都不选也是一种预测。");
    if (revealed) {
      $("verdict").textContent = verdict();
      $("model").value = rank;
      plot(models[rank - 1]);
      readout();
      $("fate").textContent = "log₁₀D = " + models[rank - 1].log10D.toFixed(3).replace("-", "−") + t(". ", "。") +
        fate(models[rank - 1]);
    }
  }

  function update() {
    const state = new URLSearchParams();
    if (rank) state.set("rank", rank);
    if (picks.size) state.set("picks", [...picks].sort((a, b) => a - b).join("."));
    if (location.protocol !== "file:") {
      history.replaceState(null, "", state.size ? "#" + state : location.pathname + location.search);
    }
    $("language").href = pageURL("cosmogen.html" + location.hash, t("zh", "en"));
    render();
  }

  function route() {
    const state = new URLSearchParams(location.hash.slice(1));
    const valid = n => Number.isInteger(n) && n >= 1 && n <= models.length;
    picks = new Set((state.get("picks") || "").split(".").map(Number).filter(valid));
    rank = valid(Number(state.get("rank"))) ? Number(state.get("rank")) : 0;
    render();
  }

  for (const m of models) {
    const card = document.createElement("button");
    card.type = "button";
    for (const text of ["#" + m.rank + " · D ≈ " + m.D.toFixed(3), m.formula, ""]) {
      const span = document.createElement("span");
      span.textContent = text;
      card.append(span);
    }
    card.onclick = () => {
      if (rank) rank = m.rank;
      else if (!picks.delete(m.rank)) picks.add(m.rank);
      update();
    };
    $("cards").append(card);
    $("model").add(new Option("#" + m.rank + "  " + m.formula, m.rank));
  }
  $("reveal").onclick = () => {
    rank = 20;
    update();
    $("verdict").focus({preventScroll: true});
    $("result").scrollIntoView({block: "nearest"});
  };
  $("again").onclick = () => {
    rank = 0;
    picks.clear();
    update();
    $("cards").firstChild.focus();
  };
  $("model").onchange = () => { rank = Number($("model").value); update(); };
  $("a").oninput = readout;
  $("plot").onpointermove = event => {
    const box = $("plot").getBoundingClientRect();
    const px = (event.clientX - box.left) / box.width * 480;
    $("a").value = A_MIN + (px - LEFT) / (RIGHT - LEFT) * (A_MAX - A_MIN);
    readout();
  };
  // Page anchors such as the footer's #top scroll the page. Put the experiment state back in the URL.
  window.addEventListener("hashchange", () => $(location.hash.slice(1)) ? update() : route());
  $("lab").hidden = false;
  route();
})();
