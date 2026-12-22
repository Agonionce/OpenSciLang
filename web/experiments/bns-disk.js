"use strict";

(() => {
  const {t, lang, pageURL} = window.OSL;
  const $ = id => document.getElementById(id);
  const rows = JSON.parse($("bns-rows").textContent);
  const controls = ["equation", "mode", "group"];
  const question = "https://ephemeral6.github.io/OpenSciLang/" + t("bns-disk.html?lang=en","zh/bns-disk.html");
  let state, replay;
  const six = n => n.toFixed(6);
  const pair = values => values.map(x => x.toFixed(10)).join(" – ");

  function proof(eq, limits) {
    const {reportedMSE,reportedR2,mse,fromR2,overlap,gap} = limits;
    $("proof-title").textContent = overlap
      ? t("Eq. (3) passes this test.", "式 (3) 的两个区间相交。")
      : t("No. The ranges don’t overlap.", "不可以，两个区间没有交集。");
    $("why").textContent = overlap
      ? t("For a positive control, choose absolute value and all 119 rows below. Both scores round to the printed pair for Eq. (3).",
          "用式 (3) 做对照。在下方选择取绝对值和全部 119 行，两个分数舍入后均与原表相符。")
      : t("For Eq. (11), even the highest MSE allowed by the reported R² falls below the smallest MSE that rounds to 0.003340.",
          "对式 (11)，由 R² 推得的均方误差上限，仍低于能舍入成 0.003340 的最小值。");
    $("range-label").textContent = (eq === 11 ? "PySR_Free_Core" : "PyOperon") +
      t(" · allowed MSE"," · 允许的均方误差");
    $("mse-title").textContent = t("From MSE = ","由 MSE = ") + six(reportedMSE);
    $("r2-title").textContent = t("From R² = ","由 R² = ") + six(reportedR2);
    const left = Math.min(mse[0],fromR2[0]);
    const span = Math.max(mse[1],fromR2[1]) - left;
    for (const [id,range] of [["mse",mse],["r2",fromR2]]) {
      const style = $(id+"-band").style;
      style.left = 3 + 94 * (range[0]-left) / span + "%";
      style.width = 94 * (range[1]-range[0]) / span + "%";
      $(id+"-bound").textContent = pair(range);
    }
    $("gap").textContent = overlap ? t("The ranges overlap.","两个区间有交集。")
      : t("Gap ≈ ","区间间距 ≈ ") + gap.toFixed(10) + " M☉²";
  }

  function plot({points,negative,n}) {
    const g = $("points");
    g.replaceChildren();
    function draw(tag,props,text="") {
      const el = document.createElementNS("http://www.w3.org/2000/svg",tag);
      for (const [k,v] of Object.entries(props)) el.setAttribute(k,v);
      el.textContent = text;
      g.append(el);
      return el;
    }
    const x = c => 55 + (c - .115) * 4800;
    const y = mass => 247 - mass * 680;
    for (const m of [0,.1,.2,.3]) {
      draw("line",{x1:49,x2:524,y1:y(m),y2:y(m),stroke:m === 0 ? "#747b8c" : "#e6e8ee"});
      draw("text",{x:6,y:y(m)+6},m.toFixed(1));
    }
    for (const c of [.12,.14,.16,.18,.20]) {
      draw("text",{x:x(c),y:292,"text-anchor":"middle"},c.toFixed(2));
    }
    for (const p of points) {
      draw("circle",{cx:x(p.c), cy:y(p.y), r:4.5, stroke:"#718396",fill:"none","stroke-width":1.4});
    }
    for (const p of points) {
      const shape = p.raw < 0
        ? draw("path",{d:"M"+x(p.c)+" "+y(p.pred)+" l6 6 -6 6 -6 -6Z",transform:"translate(0 -6)",fill:"#b13b06"})
        : draw("circle",{cx:x(p.c),cy:y(p.pred),r:3.7,fill:"#134cc0"});
      const title = document.createElementNS(g.namespaceURI,"title");
      title.textContent = "#" + p.index + " · C₁ " + p.c + " · " + six(p.pred) + " M☉";
      shape.append(title);
    }
    $("plot-title").textContent = t(n + " disk masses, " + negative + " originally negative predictions",
      n + " 组盘质量，其中 " + negative + " 个预测原值为负");
  }

  function report(eq, result, limits) {
    const label = id => $(id).querySelector('[aria-pressed="true"]').textContent;
    const lines = [
      "# OpenSciLang · " + t("Disk mass","盘质量") + " · " + label("equation"), "",
      "[" + t("Replay this check","复算这一组") + "](" + replay + ")",
      "[Darc et al. · Table 1](https://arxiv.org/pdf/2511.08784v1#page=4) · " +
        "[Eq. (" + eq + ")](https://arxiv.org/pdf/2511.08784v1#page=" + (eq === 3 ? 4 : 8) + ")",
      "", "## " + label("mode") + " · " + label("group"), "",
      $("formula").textContent, "",
      "- n = " + result.n + " · " + t("negative before processing","原始负值数") + " = " + result.negative,
      "- MSE = " + result.mse + " M☉² · R² = " + result.r2,
      "- Var(y) = " + result.variance + " M☉²", "",
      "## " + t("Table 1 check · always all 119 rows","表 1 相容性检验 · 固定全部 119 行"), "",
      t("Same predictions and targets, equal weights, nearest rounding to six decimals with both ties included.",
        "预测和目标相同，样本等权，最近舍入到六位小数，包含两个中点。"),
      "MSE = Var(y) × (1 − R²) · Var(y) ≈ " + BNS.evaluate(rows,eq,"raw","all").variance + " M☉²", "",
      "- MSE " + six(limits.reportedMSE) + " → " + pair(limits.mse) + " M☉²",
      "- R² " + six(limits.reportedR2) + " → " + pair(limits.fromR2) + " M☉²",
      "- " + $("gap").textContent, "",
      t("Bounds are displayed to ten decimals. Scores alone cannot identify the authors’ procedure.",
        "端点显示到小数点后十位。仅凭得分无法推断作者实际采用的流程。"), "",
      "@Monkeypox966 [#318](https://github.com/Ephemeral6/OpenSciLang/pull/318) · " +
        "@GavinNull [#519](https://github.com/Ephemeral6/OpenSciLang/pull/519)", "",
      "## " + t("Reconstructed rows","复算数据"), "",
      "[Nedora et al. · summary_table.csv](https://doi.org/10.5281/zenodo.4283517) · " +
        "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)", "",
      t("Four columns selected, stars ordered by mass. Index within the 119 retained rows. Masses in M☉. Last two columns computed here.",
        "选取四列，按恒星质量排序。序号以保留的 119 行为准，质量单位为 M☉，末两列为本次计算。"), "",
      "| # | C₁ | M₁ | M₂ | y | " + t("Raw | Used","原值 | 处理后") + " |",
      "|---:|---:|---:|---:|---:|---:|---:|",
      ...result.points.map(p => "| " + [p.index,...rows[p.index-1],p.raw,p.pred].join(" | ") + " |")
    ];
    const a = $("download");
    a.href = "data:text/markdown;charset=utf-8," + encodeURIComponent(lines.join("\n") + "\n");
    a.download = ["bns",...state,lang].join("-") + ".md";
  }

  function render(next, save = true) {
    state = next;
    const [id,mode,group] = state;
    const eq = Number(id);
    const hash = "#lab/" + state.join("/");
    replay = question + hash;
    if (save && location.protocol !== "file:") history.replaceState(null,"",hash);
    $("language").href = pageURL("bns-disk.html" + hash, t("zh","en"));
    $("lab").hidden = $("proof").hidden = false;
    $("lab").querySelector(".notice").textContent = "";
    $("lab").querySelector("input").hidden = true;
    controls.forEach((key,i) => {
      for (const button of $(key).querySelectorAll("button"))
        button.setAttribute("aria-pressed",button.value === state[i]);
    });
    const result = BNS.evaluate(rows,eq,mode,group);
    const limits = BNS.intervals(rows,eq);
    $("outcome").textContent = "";
    $("show-proof").textContent = t("Check both scores for Eq. ("+eq+") ↑", "查看式 ("+eq+") 的两项得分检验 ↑");
    proof(eq,limits);
    plot(result);
    $("formula").textContent = eq === 3 ? "ŷ = 0.118824 − 0.142985 sin(sin(40.896317 C₁))"
      : "ŷ = |0.1126 / C₁ − 0.6026| − 0.0177";
    $("negative").textContent = result.negative + " / " + result.n;
    $("mse").textContent = six(result.mse);
    $("r2").textContent = six(result.r2);
    const hits = ["MSE","R²"].filter((_,i) => six([result.mse,result.r2][i]) ===
      six([limits.reportedMSE,limits.reportedR2][i]));
    $("interpret").textContent = group === "unequal"
      ? t("No negative outputs here. All three rules give the same scores on these rows.",
          "这些样本里没有负预测，三种处理的分数相同。")
      : group === "equal" ? t("All negative outputs occur in these 53 equal-mass cases. Compare the scores within this group.",
          "负预测全部出现在这 53 个等质量样本里。可在组内对比不同处理方式的得分。")
      : hits.length === 2 ? t("Both scores match Table 1 to six decimals. Other methods may give the same scores.",
          "两项得分都与表 1 的六位小数相符。其他方法也可能得到相同的分数。")
      : hits.length ? t("Only " + hits[0] + " matches Table 1 to six decimals.",
          "只有 " + hits[0] + " 与表 1 的六位小数相符。")
      : t("Neither score matches Table 1 to six decimals.", "两项得分均与表 1 的六位小数不符。");
    report(eq,result,limits);
  }
  function route() {
    const match = /^#lab\/(3|11)\/(raw|abs|clamp0)\/(all|equal|unequal)$/.exec(location.hash);
    if (match) {
      render(match.slice(1),false);
      $("proof").scrollIntoView({behavior:"instant"});
    } else if (location.hash === "#derivation") {
      $("derivation").open = true;
    } else if (!location.hash) {
      $("lab").hidden = $("proof").hidden = true;
      for (const b of $("vote").children) b.removeAttribute("aria-pressed");
    }
  }

  function showProof() {
    $("proof-title").focus({preventScroll:true});
    $("proof").scrollIntoView({behavior:"instant"});
  }
  $("show-proof").onclick = showProof;
  $("expand").onclick = () => {
    $("derivation").open = true;
    $("derivation").querySelector("summary").focus({preventScroll:true});
    $("derivation").scrollIntoView({behavior:"instant"});
  };
  for (const b of $("vote").children) b.onclick = () => {
    for (const item of $("vote").children) item.setAttribute("aria-pressed",item === b);
    render(["11","raw","all"]);
    if (b.value === "no") $("outcome").textContent = t("Your prediction holds under these assumptions.", "在这些假设下，你的判断成立。");
    if (b.value === "yes") $("outcome").textContent = t("You chose yes. Check how far rounding can move each score.", "你选了可以。看看舍入能让每个分数变化多少。");
    showProof();
  };
  controls.forEach((key,i) => {
    for (const b of $(key).querySelectorAll("button")) b.onclick = () => {
      const next = state.slice();
      next[i] = b.value;
      render(next);
    };
  });
  for (const button of document.querySelectorAll("[data-share]")) {
    button.hidden = false;
    button.onclick = async () => {
      const scope = button.parentElement.parentElement;
      const input = scope.querySelector("input");
      const status = scope.querySelector(".notice");
      const url = () => button.dataset.share === "question" ? question : replay;
      const link = url();
      try {
        await navigator.clipboard.writeText(link);
        if (url() === link) status.textContent = t("Copied","已复制");
      } catch {
        if (url() !== link) return;
        input.value = link;
        input.hidden = false;
        input.select();
        status.textContent = t("Select and copy this link.","请选择并复制链接。");
      }
    };
  }
  $("blind").href = new URL("prompts/bns-disk-" + lang + ".txt",window.OSL.root);
  $("vote").hidden = false;
  window.addEventListener("hashchange",route);
  route();
})();
