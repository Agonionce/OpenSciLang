(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const B = window.BNSDisk;
  const get = id => document.getElementById(id);

  const modelSelect = get("model");
  const clampBox = get("clamp");
  const splitButtons = [...document.querySelectorAll("[data-split]")];
  const landmarkButtons = [...document.querySelectorAll("[data-c1]")];
  const cuspViewButtons = [...document.querySelectorAll("[data-cusp-view]")];
  const probeSlider = get("probe-c1");
  const scatterSvg = get("scatter-plot");
  const cuspSvg = get("cusp-plot");

  const SLIDER_STEP = 0.0005;
  const HISTORY_THROTTLE_MS = 120;
  const INSET_X_MIN = 0.172;
  const INSET_X_MAX = 0.202;
  const INSET_Y_MIN = -0.025;
  const INSET_Y_MAX = 0.045;

  let currentModel = "eq-11";
  let currentSplit = "all";
  let currentClamp = false;
  let cuspView = "full";
  let probeC1 = B.EQ11_CUSP.cMin;
  let lastResult = null;
  let currentExperimentUrl = "";
  let stateVersion = 0;
  let scatterPoints = [];
  let activePointPos = 0;
  let activePointIndex = null;
  let lastHistoryWriteAt = -Infinity;
  let pendingHistoryHash = null;
  let historyTimer = null;
  let sliderPointerActive = false;

  const signed = (v, d = 4) => {
    if (!Number.isFinite(v)) return "—";
    const s = v.toFixed(d);
    return s.startsWith("-") ? "−" + s.slice(1) : s;
  };
  const fmtMetric = (v, d = 6) => {
    if (!Number.isFinite(v)) return "—";
    if (Math.abs(v) >= 1000) return (v < 0 ? "−" : "") + Math.abs(v).toFixed(1);
    return signed(v, d);
  };
  const fmtR2 = v => {
    if (!Number.isFinite(v)) return "—";
    if (Math.abs(v) >= 100) return (v < 0 ? "−" : "") + Math.abs(v).toFixed(1);
    return signed(v, 4);
  };
  const fmtBic = v => (Number.isFinite(v) ? signed(v, 2) : "—");
  const fmtMass = v => {
    if (!Number.isFinite(v)) return "—";
    if (v === 0) return "0.0000";
    const abs = Math.abs(v);
    if (abs < 1e-3) {
      const exp = abs.toExponential(2).replace("e+", "e").replace("e-", "e−");
      return (v < 0 ? "−" : "") + exp;
    }
    return signed(v, 4);
  };
  const fmtProbeMass = (v, d = 6) => {
    if (!Number.isFinite(v)) return "—";
    if (v === 0) return (0).toFixed(d);
    const abs = Math.abs(v);
    const thresh = d <= 4 ? 1e-3 : 1e-4;
    if (abs < thresh) {
      const exp = abs.toExponential(d <= 4 ? 2 : 3).replace("e+", "e").replace("e-", "e−");
      return (v < 0 ? "−" : "") + exp;
    }
    return signed(v, d);
  };
  const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

  const SPLIT_LABELS = {
    all: [t("All 119 Nedora21", "全部 119 组模拟"), t("53 q = 1 + 66 q < 1", "53 组 q = 1 + 66 组 q < 1")],
    q1: [t("Equal-mass q = 1 (n = 53)", "等质量 q = 1（53 组）"), t("All working SR negatives lie here", "工作 SR 负预测全在此")],
    qlt1: [t("Unequal-mass q < 1 (n = 66)", "不等质量 q < 1（66 组）"), t("0 negatives for working SR fits", "工作 SR 公式 0 负预测")],
    "split-56-63": [t("56 proxy vs 63 remaining", "56 代理校准 vs 63 剩余"), t("Radice+Kiuchi vs complement", "Radice+Kiuchi 对比其余")],
    "split-48-71": [t("48 LK+Kiuchi vs 71 remaining", "48 组 vs 71 组敏感性"), t("6 shared 4-predictor tuples", "含 6 组重复四变量元组")]
  };

  const EQ_LABELS_ZH = {
    "eq-3": "式 (3)",
    "eq-11": "式 (11)",
    "eq-12": "式 (12)",
    "eq-13": "式 (13)",
    "eq-14": "式 (14)",
    "eq-15": "式 (15) 原文印刷",
    "eq-15+": "式 (15)+ 符号翻转",
    lund25: "式 (10)",
    kruger20: "式 (6)",
    radice18: "式 (4)"
  };
  const eqLabelText = model => (lang === "zh" && EQ_LABELS_ZH[model.id]) ? EQ_LABELS_ZH[model.id] : model.eqLabel;

  function modelBenchmarkNote(model) {
    if (model.id === "eq-15") {
      return t(
        "Printed Appendix B Eq. (15) carries a minus sign on −0.017214041 × 432.73465, predicting ≈ −14.9 M☉ on every row. Compare with Eq. (15)+ to inspect the sign-flip diagnostic.",
        "附录 B 原文印刷的式 (15) 在 −0.017214041 × 432.73465 处为负号，全部 119 组预测约 −14.9 M☉。可切换至式 (15)+ 符号翻转诊断版对照。"
      );
    }
    if (model.id === "eq-15+") {
      return t(
        "Diagnostic only: raw Eq. (15)+ reproduces Table 1’s MSE (0.003156), MAE (0.037854), and R² (0.545986) while differing on BIC_k (−589.688430 vs. printed −589.732988); taking |pred| reproduces printed BIC_k (−589.732988) while shifting MSE (0.003154), MAE (0.037700), and R² (0.546156). No single tested post-processing convention (raw, clamped, or |pred|) simultaneously reproduces all four printed Table 1 entries — the authors’ exact Table 1 computation remains unresolved.",
        "仅作诊断：原式 (15)+ 复现表 1 的 MSE（0.003156）、MAE（0.037854）与 R²（0.545986），但 BIC_k 存在差异（−589.688430 对比刊印值 −589.732988）；取绝对值 |pred| 可复现刊印的 BIC_k（−589.732988），却会使 MSE（0.003154）、MAE（0.037700）与 R²（0.546156）偏离表 1。没有任何单一已检验后处理约定（原式、非负截断或 |pred|）能同时复现表 1 全部四项——作者表 1 的确切计算方式仍待确认。"
      );
    }
    if (model.id === "kruger20") {
      return t(
        "Applies a disclosed real-valued implementation convention max(0, −8.1324 C₁ + 1.4820) before the 1.7784 exponent (affecting 11 rows), supported by Krüger & Foucart (2020) p. 3’s physical no-disk discussion (not explicitly printed inside Eq. 6).",
        "在 1.7784 次幂前施加公开披露的实数实现约定 max(0, −8.1324 C₁ + 1.4820) 内层截断（影响 11 组行），符合 Krüger & Foucart (2020) 第 3 页关于无吸积盘物理区间的讨论（未显式刊印在式 (6) 内）。"
      );
    }
    if (model.id === "eq-11") {
      return t(
        "V-shaped cusp at C₁* = 1126/6026 (≈ 0.1869) dips to −0.0177 M☉ on (1126/6203, 1126/5849), giving 8 negative predictions — all in equal-mass q = 1 runs.",
        "绝对值尖点 C₁* = 1126/6026（≈ 0.1869）下探至 −0.0177 M☉，在 (1126/6203, 1126/5849) 区间内给出 8 组负预测，全部位于等质量 q = 1 行。"
      );
    }
    if (model.id === "eq-3") {
      return t(
        "Periodic nested sine (period 2π/40.896317 ≈ 0.1536) dips to −0.001494 M☉ near C₁ = 0.1920, producing 7 negative equal-mass predictions and 4 rising-branch rebounds; applying |pred| reproduces all four printed Table 1 metrics for Eq. (3).",
        "嵌套正弦周期约 0.1536，在 C₁ ≈ 0.1920 处低至 −0.001494 M☉，给出 7 组等质量负预测，并有 4 组模拟落在上升反弹分支；对预测取绝对值 |pred| 可同时复现表 1 刊印的式 (3) 全部四项指标。"
      );
    }
    if (model.id === "eq-14") {
      return t(
        "Uses (M₁, M₂, Λ̃) without C₁; produces 6 negative predictions — all equal-mass q = 1 rows where 0.1508 / M₂³ exceeds the first term.",
        "仅依赖 (M₁, M₂, Λ̃) 而非 C₁；当 0.1508 / M₂³ 超过首项时给出 6 组负预测，全部为等质量 q = 1 行。"
      );
    }
    if (model.id === "lund25") {
      return t(
        "Literature control: strictly positive and strictly decreasing in C₁, saturating at 10^(−0.71) ≈ 0.1950 M☉ (low C₁) and 10^(−3.25) ≈ 5.62 × 10⁻⁴ M☉ (high C₁).",
        "文献基线：随 C₁ 严格正定且单调递减，低致密端饱和于 ≈ 0.1950 M☉，高致密端趋近 5.62 × 10⁻⁴ M☉。"
      );
    }
    if (model.id === "radice18") {
      return t(
        "Literature control depending solely on reduced tidal deformability Λ̃ with a 10⁻³ M☉ floor; Table 1 printed BIC implies k ≈ 17 rather than listed 12.",
        "仅依赖折合潮汐形变 Λ̃ 且带 10⁻³ M☉ 下限的文献基线；按表 1 刊印值反推其 BIC 复杂度约 17 而非表中所列 12。"
      );
    }
    return t(
      "Strictly positive across all 119 Nedora21 simulations (0 negative predictions in both raw and clamped modes).",
      "在全部 119 组 Nedora21 模拟上均严格为正（原式与截断模式均为 0 负预测）。"
    );
  }

  function modelNoteText(result) {
    const benchmarkPrefix = t("Full 119-row raw benchmark: ", "全集 119 条原始基准：");
    const benchmarkNote = benchmarkPrefix + modelBenchmarkNote(result.model);
    if (result.split === "all" && !result.clamp) return benchmarkNote;

    const mt = result.metrics;
    const modeLabel = result.clamp ? t("clamped", "非负截断") : t("raw", "原始");
    if (result.kind === "paired") {
      const splitName = result.split === "split-56-63"
        ? t("56/63 proxy split", "56/63 代理拆分")
        : t("48/71 sensitivity split", "48/71 敏感性拆分");
      const calNeg = result.calibration.negCount;
      const remNeg = result.remaining.negCount;
      const calRawNeg = result.calibration.rawNegCount;
      const remRawNeg = result.remaining.rawNegCount;
      const activeSummary = result.clamp
        ? t(
            `Active view (${splitName}, ${modeLabel}): 0 negative predictions (${calRawNeg} calibration + ${remRawNeg} remaining raw clamped to 0). `,
            `当前视图（${splitName}，${modeLabel}）：0 条负预测（原式校准集 ${calRawNeg} 条 + 剩余集 ${remRawNeg} 条已截断为 0）。`
          )
        : t(
            `Active view (${splitName}, ${modeLabel}): ${calNeg} calibration + ${remNeg} remaining negative predictions. `,
            `当前视图（${splitName}，${modeLabel}）：校准集 ${calNeg} 条 + 剩余集 ${remNeg} 条负预测。`
          );
      return activeSummary + benchmarkNote;
    }

    const subsetName = result.split === "q1"
      ? t("53 equal-mass rows", "53 条等质量")
      : result.split === "qlt1"
        ? t("66 unequal-mass rows", "66 条不等质量")
        : t("all 119 rows", "全部 119 条");
    const negWord = mt.negCount === 1 ? "negative prediction" : "negative predictions";
    const activeSummary = result.clamp
      ? t(
          `Active view (${subsetName}, ${modeLabel}): 0 negative predictions (${mt.rawNegCount} raw clamped to 0). `,
          `当前视图（${subsetName}，${modeLabel}）：0 条负预测（原式 ${mt.rawNegCount} 条已截断为 0）。`
        )
      : t(
          `Active view (${subsetName}, ${modeLabel}): ${mt.negCount} ${negWord}. `,
          `当前视图（${subsetName}，${modeLabel}）：${mt.negCount} 条负预测。`
        );
    return activeSummary + benchmarkNote;
  }

  function pointColor(pt) {
    if (pt.pred < 0) return "#ff7866";
    if (currentSplit === "split-56-63") return pt.group >= 1 ? "#ffd49e" : "#7fd3be";
    if (currentSplit === "split-48-71") {
      if (pt.group === 2) return "#ffd49e";
      if (pt.group === 1) return "#c7a6ff";
      return "#7fd3be";
    }
    return pt.q === 1 ? "#ffd49e" : "#7fd3be";
  }

  function sourceGroupLabel(pt) {
    if (pt.group === 2) {
      return pt.id.endsWith("_LK")
        ? t("Radice LK (26)", "Radice LK（26 组）")
        : t("Kiuchi (22)", "Kiuchi（22 组）");
    }
    if (pt.group === 1) return t("Radice M0 (8)", "Radice M0（8 组）");
    return t("Other Nedora21 (63)", "其余 Nedora21（63 组）");
  }

  function pointProvenance(pt) {
    const src = sourceGroupLabel(pt);
    const srcTag = t(`source: ${src}`, `来源：${src}`);
    if (currentSplit === "split-56-63") {
      const role = pt.group >= 1
        ? t("Cal 56 proxy", "56 组校准代理")
        : t("Remaining 63", "63 组剩余集");
      return `${role} · ${srcTag}`;
    }
    if (currentSplit === "split-48-71") {
      const role = pt.group === 2
        ? t("Cal 48 proxy", "48 组校准代理")
        : pt.group === 1
          ? t("Remaining 71 (8 overlap rows)", "71 组剩余集（8 组重合行）")
          : t("Remaining 71", "71 组剩余集");
      return `${role} · ${srcTag}`;
    }
    if (currentSplit === "q1") {
      return `${t("q = 1 subset (53)", "等质量 q = 1（53 组）")} · ${srcTag}`;
    }
    if (currentSplit === "qlt1") {
      return `${t("q < 1 subset (66)", "不等质量 q < 1（66 组）")} · ${srcTag}`;
    }
    return `${t("Full 119 benchmark", "全部 119 组基准")} · ${srcTag}`;
  }

  function formatPointReadout(pt) {
    return `${pt.id} · q=${pt.q.toFixed(3)} · C₁=${pt.C1.toFixed(4)} · NR=${fmtMass(pt.M_disk)} M☉ · ` +
      `${t("pred", "预测")}=${fmtMass(pt.pred)} M☉ (${t("raw", "原式")} ${fmtMass(pt.rawPred)}) · ${pointProvenance(pt)}`;
  }

  function renderChartKey() {
    const items = [];
    if (currentSplit === "split-56-63") {
      items.push(["#ffd49e", t("Calibration proxy (56)", "校准代理 (56)")]);
      items.push(["#7fd3be", t("Remaining (63)", "剩余集 (63)")]);
    } else if (currentSplit === "split-48-71") {
      items.push(["#ffd49e", t("LK+Kiuchi (48)", "LK+Kiuchi (48)")]);
      items.push(["#c7a6ff", t("Radice M0 (8)", "Radice M0 (8)")]);
      items.push(["#7fd3be", t("Other Nedora (63)", "其余 Nedora (63)")]);
    } else {
      items.push(["#ffd49e", t("Equal mass q = 1", "等质量 q = 1")]);
      items.push(["#7fd3be", t("Unequal mass q < 1", "不等质量 q < 1")]);
    }
    items.push(["#ff7866", t("Negative pred (< 0)", "负质量预测 (< 0)")]);
    get("chart-key").innerHTML = items.map(([c, lbl]) =>
      `<span class="key-item"><i class="key-swatch" style="background:${c}"></i>${esc(lbl)}</span>`
    ).join("") +
      `<span class="key-item"><i class="key-line" style="background:#ffd49e"></i>y = x</span>` +
      `<span class="key-item"><i class="key-line" style="background:#ff8774"></i>y = 0</span>`;
  }

  function drawScatter(result, preserveSelection = false) {
    const pts = result.metrics.points;
    const width = Math.max(250, Math.round(scatterSvg.getBoundingClientRect().width) || 440);
    const narrow = width < 380;
    const height = narrow ? 245 : 300;
    const left = narrow ? 46 : 52;
    const right = width - 16;
    const top = 22;
    const bottom = height - 38;

    const xMin = 0;
    const xMax = 0.34;
    const extremeNeg = currentModel === "eq-15" && !currentClamp;
    let yMin = extremeNeg ? -16.0 : -0.05;
    let yMax = extremeNeg ? 0.5 : 0.36;
    if (!extremeNeg) {
      const minP = result.metrics.minPred;
      const maxP = result.metrics.maxPred;
      if (minP < yMin + 0.01) yMin = Math.floor((minP - 0.02) * 20) / 20;
      if (maxP > yMax - 0.01) yMax = Math.ceil((maxP + 0.02) * 20) / 20;
    }

    const sx = v => left + ((v - xMin) / (xMax - xMin)) * (right - left);
    const sy = v => bottom - ((v - yMin) / (yMax - yMin)) * (bottom - top);
    const out = [];

    // Negative region highlight band below y = 0
    const y0 = sy(0);
    if (y0 < bottom) {
      out.push(`<rect class="neg-zone" x="${left}" y="${y0.toFixed(1)}" width="${(right - left).toFixed(1)}" height="${(bottom - y0).toFixed(1)}"/>`);
    }

    // Axis title
    out.push(`<text x="${left}" y="13" text-anchor="start">${esc(t("Predicted M_disk (M☉)", "预测吸积盘质量 (M☉)"))}</text>`);

    // Y ticks
    const yTicks = extremeNeg
      ? [-16, -12, -8, -4, 0]
      : (yMin <= -0.06 ? [-0.06, 0, 0.1, 0.2, 0.3] : [-0.04, 0, 0.1, 0.2, 0.3]);
    for (const tv of yTicks) {
      if (tv < yMin - 1e-9 || tv > yMax + 1e-9) continue;
      const py = sy(tv);
      out.push(`<line class="${tv === 0 ? "floor" : "grid"}" x1="${left}" x2="${right}" y1="${py.toFixed(1)}" y2="${py.toFixed(1)}"/>`);
      const lbl = tv === 0 ? "0" : (extremeNeg ? signed(tv, 0) : signed(tv, 2));
      out.push(`<text x="${left - 6}" y="${(py + 3.5).toFixed(1)}" text-anchor="end">${esc(lbl)}</text>`);
    }

    // X ticks
    const xTicks = narrow ? [0, 0.1, 0.2, 0.3] : [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3];
    for (const tv of xTicks) {
      const px = sx(tv);
      out.push(`<line class="grid" x1="${px.toFixed(1)}" x2="${px.toFixed(1)}" y1="${top}" y2="${bottom}"/>`);
      out.push(`<text x="${px.toFixed(1)}" y="${bottom + 15}" text-anchor="middle">${tv === 0 ? "0" : tv.toFixed(2)}</text>`);
    }
    out.push(`<text x="${((left + right) / 2).toFixed(1)}" y="${height - 4}" text-anchor="middle">${esc(t("NR M_disk (M☉)", "数值相对论 M_disk (M☉)"))}</text>`);

    // Identity line y = x (clipped to chart bounds)
    const dMax = Math.min(xMax, yMax);
    const dMin = Math.max(xMin, yMin);
    if (dMax > dMin) {
      out.push(`<line class="diag" x1="${sx(dMin).toFixed(1)}" y1="${sy(dMin).toFixed(1)}" x2="${sx(dMax).toFixed(1)}" y2="${sy(dMax).toFixed(1)}"/>`);
    }

    // Sort points along NR M_disk for deterministic Left/Right keyboard stepping.
    scatterPoints = [...pts].sort((a, b) => (a.M_disk - b.M_disk) || (a.index - b.index));
    const posByIndex = new Map(scatterPoints.map((p, pos) => [p.index, pos]));

    // Default active point: worst negative point if any, else largest absolute residual.
    if (preserveSelection && activePointIndex !== null && posByIndex.has(activePointIndex)) {
      activePointPos = posByIndex.get(activePointIndex);
    } else {
      const highlight = result.metrics.negativeRows.length > 0
        ? result.metrics.negativeRows.reduce((a, b) => (a.rawPred < b.rawPred ? a : b))
        : pts.reduce((a, b) => (Math.abs(a.residual) > Math.abs(b.residual) ? a : b));
      activePointIndex = highlight.index;
      activePointPos = posByIndex.get(highlight.index) ?? 0;
    }

    // Points (draw negatives on top so they are never hidden; no per-point tabindex).
    const ordered = [...scatterPoints].sort((a, b) => Number(a.pred < 0) - Number(b.pred < 0));
    for (const pt of ordered) {
      const pos = posByIndex.get(pt.index);
      const cx = sx(pt.M_disk);
      const cy = sy(pt.pred);
      const isNeg = pt.pred < 0;
      const isActive = pos === activePointPos;
      const r = isActive ? (isNeg ? 5.2 : 4.4) : (isNeg ? 4.4 : 3.4);
      const fill = pointColor(pt);
      const stroke = isActive || isNeg ? "#ffffff" : "#0b2824";
      const sw = isActive ? "2" : (isNeg ? "1.2" : "0.7");
      let roleCls;
      if (currentSplit === "split-56-63") {
        roleCls = pt.group >= 1 ? "pt-cal" : "pt-rem";
      } else if (currentSplit === "split-48-71") {
        roleCls = pt.group === 2 ? "pt-cal" : (pt.group === 1 ? "pt-rem pt-m0" : "pt-rem");
      } else {
        roleCls = pt.q === 1 ? "pt-q1" : "pt-qlt1";
      }
      const cls = `pt ${roleCls}${isNeg ? " pt-neg" : ""}${isActive ? " active" : ""}`;
      const tip = `${pt.id} | q=${pt.q.toFixed(3)} | C1=${pt.C1.toFixed(4)} | NR=${fmtMass(pt.M_disk)} | ${t("pred", "预测")}=${fmtMass(pt.pred)} | ${pointProvenance(pt)}`;
      out.push(
        `<circle class="${cls}" data-pos="${pos}" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"><title>${esc(tip)}</title></circle>`
      );
    }

    scatterSvg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    scatterSvg.innerHTML = out.join("");
    get("point-readout").textContent = formatPointReadout(scatterPoints[activePointPos]);
    get("sim-counter").textContent = `${activePointPos + 1} / ${scatterPoints.length}`;

    scatterSvg.querySelectorAll("circle.pt").forEach(circle => {
      const pos = Number(circle.dataset.pos);
      const show = () => selectScatterPos(pos);
      circle.addEventListener("mouseenter", show);
      circle.addEventListener("click", show);
    });
  }

  function selectScatterPos(pos) {
    if (!scatterPoints.length) return;
    const bounded = ((pos % scatterPoints.length) + scatterPoints.length) % scatterPoints.length;
    activePointPos = bounded;
    const pt = scatterPoints[bounded];
    activePointIndex = pt.index;
    get("point-readout").textContent = formatPointReadout(pt);
    get("sim-counter").textContent = `${bounded + 1} / ${scatterPoints.length}`;
    scatterSvg.querySelectorAll("circle.pt").forEach(circle => {
      const pIdx = Number(circle.dataset.pos);
      const isActive = pIdx === bounded;
      const pItem = scatterPoints[pIdx];
      const isNeg = pItem && pItem.pred < 0;
      if (circle.classList) circle.classList.toggle("active", isActive);
      circle.setAttribute("r", String(isActive ? (isNeg ? 5.2 : 4.4) : (isNeg ? 4.4 : 3.4)));
      circle.setAttribute("stroke", isActive || isNeg ? "#ffffff" : "#0b2824");
      circle.setAttribute("stroke-width", isActive ? "2" : (isNeg ? "1.2" : "0.7"));
    });
  }

  function formatProbeSlope(p) {
    if (p.activeSlope === null) {
      if (!p.clamp) {
        return t(
          `undefined (V-cusp; left ${signed(p.leftSlope, 4)}, right +${p.rightSlope.toFixed(4)})`,
          `未定义（V 形尖点；左斜率 ${signed(p.leftSlope, 4)}，右斜率 +${p.rightSlope.toFixed(4)}）`
        );
      }
      return t(
        `undefined (clamp corner; left ${signed(p.leftSlope, 4)}, right ${signed(p.rightSlope, 4)})`,
        `未定义（截断拐点；左斜率 ${signed(p.leftSlope, 4)}，右斜率 ${signed(p.rightSlope, 4)}）`
      );
    }
    if (p.clamp && p.eq11InNegWindow) {
      if (p.rawSlope === null) {
        return t(
          `0.0000 (clamped flat; raw undefined at V-cusp, ±${B.EQ11_CUSP.slopeMag.toFixed(4)})`,
          `0.0000（截断平段；原式在 V 形尖点未定义，±${B.EQ11_CUSP.slopeMag.toFixed(4)}）`
        );
      }
      return t(
        `0.0000 (clamped flat; raw ${signed(p.rawSlope, 4)})`,
        `0.0000（截断平段；原式 ${signed(p.rawSlope, 4)}）`
      );
    }
    return signed(p.activeSlope, 4);
  }

  function isOnSliderGrid(c1) {
    const steps = Math.round((c1 - B.PROBE_MIN) / SLIDER_STEP);
    return c1 === Number((B.PROBE_MIN + steps * SLIDER_STEP).toFixed(4));
  }

  function exactLandmarkDescriptor(c1) {
    const key = B.matchProbeLandmark(c1);
    if (key === "cusp") {
      const text = t("1126/6026 ≈ 0.186857 (exact V-cusp)", "1126/6026 ≈ 0.186857（精确 V 形尖点）");
      return {key, display: text, aria: text};
    }
    if (key === "zero-lo") {
      const text = t("1126/6203 ≈ 0.181525 (exact left zero)", "1126/6203 ≈ 0.181525（精确左零点）");
      return {key, display: text, aria: text};
    }
    if (key === "zero-hi") {
      const text = t("1126/5849 ≈ 0.192512 (exact right zero)", "1126/5849 ≈ 0.192512（精确右零点）");
      return {key, display: text, aria: text};
    }
    if (key === "buchdahl") {
      const text = t("4/9 ≈ 0.444444 (Buchdahl limit)", "4/9 ≈ 0.444444（Buchdahl 极限）");
      return {key, display: text, aria: text};
    }
    if (key === "schwarzschild") {
      const text = t("1/2 = 0.5000 (Schwarzschild limit)", "1/2 = 0.5000（史瓦西黑洞极限）");
      return {key, display: text, aria: text};
    }
    if (key === "low-c") {
      const text = t("0.0500 (low-C₁ extrapolation)", "0.0500（低致密外推）");
      return {key, display: text, aria: text};
    }
    if (c1 === 0.205) {
      const text = t("0.2050 (LS220_M171171_LK)", "0.2050（LS220_M171171_LK 模拟）");
      return {key: "0.205", display: text, aria: text};
    }
    return null;
  }

  function probeDisplayValue(c1) {
    const desc = exactLandmarkDescriptor(c1);
    if (desc) return desc.display;
    return isOnSliderGrid(c1) ? c1.toFixed(4) : String(c1);
  }

  function probeAriaValueText(c1) {
    const desc = exactLandmarkDescriptor(c1);
    if (desc) return desc.aria;
    return isOnSliderGrid(c1) ? c1.toFixed(4) : String(c1);
  }

  function renderCuspKey() {
    const keyEl = get("cusp-key");
    if (!keyEl) return;
    const eq11Label = currentClamp
      ? t("Eq. (11) clamped", "式 (11) 截断")
      : t("Eq. (11) raw", "式 (11) 原式");
    const items = [
      `<span class="key-item"><i class="key-line" style="background:#ffd49e"></i>${esc(eq11Label)}</span>`
    ];
    if (currentClamp) {
      items.push(
        `<span class="key-item"><i class="key-line" style="background:none;border-top:2px dashed #ff8774;height:0"></i>${esc(t("Raw V-cusp dip", "原式负质量谷"))}</span>`
      );
    }
    items.push(
      `<span class="key-item"><i class="key-line dashed"></i>Lund25</span>`,
      `<span class="key-item"><i class="key-swatch" style="background:#ff7866"></i>${esc(t("Neg. window (C_L, C_R)", "负质量窗 (C_L, C_R)"))}</span>`,
      `<span class="key-item"><i class="key-ring"></i>${esc(t("Probe", "探针"))}</span>`
    );
    keyEl.innerHTML = items.join("");
  }

  function drawCusp() {
    const p = B.probeCompactness(probeC1, currentClamp);
    const displayC1 = probeDisplayValue(probeC1);
    get("probe-c1-value").textContent = `C₁ = ${displayC1}`;
    const landmark = B.matchProbeLandmark(p.c1);
    const atLeft = landmark === "zero-lo";
    const atRight = landmark === "zero-hi";
    const isBelowData = p.c1 < B.DATA_C1_MIN;
    const isAboveData = p.c1 > B.DATA_C1_MAX;
    const status = p.eq11InNegWindow
      ? (currentClamp
        ? t("CLAMPED TO 0 inside negative cusp (1126/6203, 1126/5849)", "负质量尖点区间 (1126/6203, 1126/5849) 内已截断为 0")
        : t("INSIDE NEGATIVE CUSP (1126/6203, 1126/5849)", "位于负质量尖点区间 (1126/6203, 1126/5849)"))
      : atLeft
        ? t("Left zero crossing 1126/6203 (M_disk = 0)", "左零点 1126/6203（M_disk = 0）")
        : atRight
          ? t("Right zero crossing 1126/5849 (M_disk = 0)", "右零点 1126/5849（M_disk = 0）")
          : isBelowData
            ? t("Low-C₁ pole extrapolation (outside Nedora21)", "低致密极点外推（低于 Nedora21 范围）")
            : isAboveData
              ? t("Post-cusp rising extrapolation (above Nedora21 max 0.205)", "尖点右侧上升外推（超出 Nedora21 上限 0.205）")
              : p.eq11PostKink
                ? t("Post-cusp rising rebound branch (dM/dC₁ > 0)", "尖点右侧上升反弹分支 (dM/dC₁ > 0)")
                : t("Decreasing branch (dM/dC₁ < 0)", "单调下降分支 (dM/dC₁ < 0)");
    const statusCls = p.eq11Raw < 0 ? "neg-flag" : (isBelowData || isAboveData ? "extrap-flag" : "");

    const eq11Str = fmtProbeMass(p.eq11, 6);
    const eq11RawStr = fmtProbeMass(p.eq11Raw, 6);
    const lundStr = fmtProbeMass(p.lund25, 6);
    const krugerStr = fmtProbeMass(p.kruger20At14, 6);
    const eq3Str = fmtProbeMass(p.eq3, 6);

    get("probe-readout").innerHTML =
      `<div><strong>${esc(t("Eq. (11)", "式 (11)"))}:</strong> ${esc(eq11Str)} M☉ (${esc(t("raw", "原式"))} ${esc(eq11RawStr)} M☉)</div>` +
      `<div><strong>${esc(t("Slope dM/dC₁", "斜率 dM/dC₁"))}:</strong> ${esc(formatProbeSlope(p))}</div>` +
      `<div><strong>Lund25:</strong> ${esc(lundStr)} M☉ · <strong>Krüger20 (M₁=1.4):</strong> ${esc(krugerStr)} M☉ · <strong>${esc(t("Eq. (3)", "式 (3)"))}:</strong> ${esc(eq3Str)} M☉</div>` +
      `<div class="${statusCls}">${esc(status)}</div>`;

    for (const btn of cuspViewButtons) {
      btn.setAttribute("aria-pressed", String(btn.dataset.cuspView === cuspView));
    }
    renderCuspKey();

    const cuspAriaLabel = currentClamp
      ? t(
          `Eq. (11) clamped compactness curve versus Lund25 (${cuspView === "zoom" ? "magnified V-cusp view" : "full range with magnified V-cusp inset"}): flattened to 0 M☉ on (1126/6203, 1126/5849), probe C₁ = ${displayC1}, Eq. (11) = ${eq11Str} M☉ (raw ${eq11RawStr} M☉).`,
          `式 (11) 非负截断致密性曲线对比 Lund25（${cuspView === "zoom" ? "V 形尖点放大视图" : "全区间含 V 形尖点放大图"}）：在 (1126/6203, 1126/5849) 区间截断为 0 M☉，当前探针 C₁ = ${displayC1}，式 (11) = ${eq11Str} M☉（原式 ${eq11RawStr} M☉）。`
        )
      : t(
          `Eq. (11) raw compactness curve versus Lund25 (${cuspView === "zoom" ? "magnified V-cusp view" : "full range with magnified V-cusp inset"}): dips to −0.0177 M☉ at 1126/6026 on (1126/6203, 1126/5849), probe C₁ = ${displayC1}, Eq. (11) = ${eq11Str} M☉.`,
          `式 (11) 原式致密性曲线对比 Lund25（${cuspView === "zoom" ? "V 形尖点放大视图" : "全区间含 V 形尖点放大图"}）：在 (1126/6203, 1126/5849) 区间下探至 −0.0177 M☉，当前探针 C₁ = ${displayC1}，式 (11) = ${eq11Str} M☉。`
        );
    cuspSvg.setAttribute("aria-label", cuspAriaLabel);

    const cuspDesc = currentClamp
      ? t(
          `Clamped Eq. (11) versus monotone positive Lund25. Inside (1126/6203, 1126/5849) Eq. (11) is clamped flat at 0.0000 M☉ (raw V-cusp minimum −0.0177 M☉ at 1126/6026). Probe C₁ = ${displayC1}: clamped Eq. (11) = ${eq11Str} M☉ (raw ${eq11RawStr} M☉), Lund25 = ${lundStr} M☉.`,
          `非负截断式 (11) 与单调正定 Lund25 对比。在 (1126/6203, 1126/5849) 内式 (11) 截断平直为 0.0000 M☉（原式在 1126/6026 处谷值 −0.0177 M☉）。当前探针 C₁ = ${displayC1}：截断式 (11) = ${eq11Str} M☉（原式 ${eq11RawStr} M☉），Lund25 = ${lundStr} M☉。`
        )
      : t(
          `Raw Eq. (11) versus monotone positive Lund25. On (1126/6203, 1126/5849) Eq. (11) turns strictly negative, reaching −0.0177 M☉ at the V-cusp 1126/6026 before rebounding. Probe C₁ = ${displayC1}: Eq. (11) = ${eq11Str} M☉, Lund25 = ${lundStr} M☉.`,
          `原式 (11) 与单调正定 Lund25 对比。在 (1126/6203, 1126/5849) 内式 (11) 严格为负，在尖点 1126/6026 处达到 −0.0177 M☉ 后反弹上升。当前探针 C₁ = ${displayC1}：式 (11) = ${eq11Str} M☉，Lund25 = ${lundStr} M☉。`
        );

    const width = Math.max(250, Math.round(cuspSvg.getBoundingClientRect().width) || 440);
    const narrow = width < 380;
    const wide = width >= 520;
    const left = narrow ? 48 : 54;
    const right = width - 18;
    const out = [`<desc>${esc(cuspDesc)}</desc>`];

    const cuspTitle = currentClamp
      ? t("C₁* = 1126/6026, 0.0000 M☉ (raw −0.0177)", "C₁* = 1126/6026，0.0000 M☉（原式 −0.0177）")
      : t("C₁* = 1126/6026, M_min = −0.0177 M☉", "C₁* = 1126/6026，原式谷值 = −0.0177 M☉");
    const eq11Tip = fmtProbeMass(p.eq11, 4);
    const eq11RawTip = fmtProbeMass(p.eq11Raw, 4);
    const probeTitle = currentClamp && p.eq11Raw < 0
      ? t(
          `C₁ = ${displayC1}, Eq. (11) = ${eq11Tip} M☉ (raw ${eq11RawTip})`,
          `C₁ = ${displayC1}，式 (11) = ${eq11Tip} M☉（原式 ${eq11RawTip}）`
        )
      : t(
          `C₁ = ${displayC1}, Eq. (11) = ${eq11Tip} M☉`,
          `C₁ = ${displayC1}，式 (11) = ${eq11Tip} M☉`
        );

    const INSET_NOTE_PAD = 14;

    const drawInsetPanel = (boxTop, plotTop, plotBottom, standalone) => {
      const ixMin = INSET_X_MIN;
      const ixMax = INSET_X_MAX;
      const iyMin = INSET_Y_MIN;
      const iyMax = INSET_Y_MAX;
      const frameBottom = plotBottom + INSET_NOTE_PAD;
      const isx = v => left + ((v - ixMin) / (ixMax - ixMin)) * (right - left);
      const isy = v => plotBottom - ((v - iyMin) / (iyMax - iyMin)) * (plotBottom - plotTop);

      if (!standalone) {
        out.push(`<rect class="inset-frame" x="${left}" y="${boxTop}" width="${(right - left).toFixed(1)}" height="${(frameBottom - boxTop).toFixed(1)}" rx="3"/>`);
        const insetLabel = wide
          ? t("Magnified V-cusp · C₁ ∈ [0.172, 0.202], M_disk ∈ [−0.025, 0.045]", "V 形尖点放大 · C₁ ∈ [0.172, 0.202]，M_disk ∈ [−0.025, 0.045]")
          : (width < 320
            ? t("V-cusp [0.172, 0.202]", "V 形尖点放大 [0.172, 0.202]")
            : t("Magnified V-cusp [0.172, 0.202]", "V 形尖点放大 [0.172, 0.202]"));
        out.push(`<text class="inset-title" x="${left + 6}" y="${boxTop + 15}" text-anchor="start">${esc(insetLabel)}</text>`);
      } else {
        const zoomTitle = wide
          ? t("Magnified V-cusp: M_disk(C₁) · M☉ (C₁ ∈ [0.172, 0.202])", "V 形尖点放大：M_disk(C₁) · M☉（C₁ ∈ [0.172, 0.202]）")
          : (width < 320
            ? t("V-cusp [0.172, 0.202] · M☉", "V 形尖点放大 [0.172, 0.202]")
            : t("Magnified V-cusp [0.172, 0.202]", "V 形尖点放大 [0.172, 0.202]"));
        out.push(`<text class="inset-title" x="${left}" y="14" text-anchor="start">${esc(zoomTitle)}</text>`);
      }

      const ibx1 = isx(B.EQ11_CUSP.cLeft);
      const ibx2 = isx(B.EQ11_CUSP.cRight);
      out.push(`<rect class="neg-band" x="${ibx1.toFixed(1)}" y="${plotTop}" width="${(ibx2 - ibx1).toFixed(1)}" height="${(frameBottom - plotTop).toFixed(1)}"/>`);

      for (const tv of [-0.02, 0, 0.02, 0.04]) {
        const py = isy(tv);
        out.push(`<line class="${tv === 0 ? "floor inset-floor" : "grid"}" x1="${left}" x2="${right}" y1="${py.toFixed(1)}" y2="${py.toFixed(1)}"/>`);
        const lbl = tv === 0 ? "0" : signed(tv, 2);
        out.push(`<text x="${left - 6}" y="${(py + 3.5).toFixed(1)}" text-anchor="end">${esc(lbl)}</text>`);
      }

      const ixTicks = narrow ? [0.175, 0.187, 0.200] : [0.175, 0.1815, 0.1869, 0.1925, 0.200];
      for (const tv of ixTicks) {
        const px = isx(tv);
        out.push(`<line class="grid" x1="${px.toFixed(1)}" x2="${px.toFixed(1)}" y1="${plotTop}" y2="${frameBottom}"/>`);
        out.push(`<text x="${px.toFixed(1)}" y="${frameBottom + 14}" text-anchor="middle">${tv.toFixed(narrow ? 3 : 4)}</text>`);
      }
      out.push(`<text x="${((left + right) / 2).toFixed(1)}" y="${frameBottom + 29}" text-anchor="middle">${esc(t("Compactness C₁", "致密性 C₁"))}</text>`);

      const insetXs = [];
      for (let i = 0; i <= 90; i++) insetXs.push(ixMin + ((ixMax - ixMin) * i) / 90);
      insetXs.push(B.EQ11_CUSP.cLeft, B.EQ11_CUSP.cMin, B.EQ11_CUSP.cRight);
      insetXs.sort((a, b) => a - b);

      const insetLund = insetXs.map(c => {
        const y = B.probeCompactness(c, false).lund25;
        return `${isx(c).toFixed(1)},${isy(Math.min(iyMax, Math.max(iyMin, y))).toFixed(1)}`;
      }).join(" ");
      out.push(`<polyline class="curve-lund inset-lund" points="${insetLund}"/>`);

      if (currentClamp) {
        const insetGhost = insetXs.map(c => {
          const y = B.probeCompactness(c, false).eq11;
          return `${isx(c).toFixed(1)},${isy(Math.min(iyMax, Math.max(iyMin, y))).toFixed(1)}`;
        }).join(" ");
        out.push(`<polyline class="curve-eq11-raw-ghost" points="${insetGhost}"/>`);
      }

      const insetEq11 = insetXs.map(c => {
        const y = B.probeCompactness(c, currentClamp).eq11;
        return `${isx(c).toFixed(1)},${isy(Math.min(iyMax, Math.max(iyMin, y))).toFixed(1)}`;
      }).join(" ");
      out.push(`<polyline class="curve-eq11 inset-eq11" points="${insetEq11}"/>`);

      // Zero-crossing markers on y = 0
      const izY = isy(0);
      out.push(`<circle cx="${ibx1.toFixed(1)}" cy="${izY.toFixed(1)}" r="2.4" fill="#ffd49e"><title>${esc(t("Left zero C₁ = 1126/6203", "左零点 C₁ = 1126/6203"))}</title></circle>`);
      out.push(`<circle cx="${ibx2.toFixed(1)}" cy="${izY.toFixed(1)}" r="2.4" fill="#ffd49e"><title>${esc(t("Right zero C₁ = 1126/5849", "右零点 C₁ = 1126/5849"))}</title></circle>`);

      // Inset cusp vertex marker & explicit value annotation (placed clear of the hollow probe ring)
      const imx = isx(B.EQ11_CUSP.cMin);
      const imy = isy(currentClamp ? 0 : B.EQ11_CUSP.minValue);
      out.push(`<circle class="cusp-vertex inset-cusp-vertex" cx="${imx.toFixed(1)}" cy="${imy.toFixed(1)}" r="3.2" fill="#ff7866" stroke="#ffffff" stroke-width="1"><title>${esc(cuspTitle)}</title></circle>`);
      const cuspNoteText = currentClamp ? "0.0000" : "−0.0177";
      const noteY = currentClamp ? (imy - 12) : Math.min(frameBottom - 4, imy + 22);
      out.push(`<text class="cusp-note" x="${imx.toFixed(1)}" y="${noteY.toFixed(1)}" text-anchor="middle">${esc(cuspNoteText)}</text>`);

      // Inset hollow probe ring (never obscures the V-cusp vertex, arms, or cusp annotation)
      if (probeC1 >= ixMin && probeC1 <= ixMax) {
        const ipx = isx(probeC1);
        const ipy = isy(Math.min(iyMax, Math.max(iyMin, p.eq11)));
        out.push(`<line class="probe-line" x1="${ipx.toFixed(1)}" x2="${ipx.toFixed(1)}" y1="${plotTop}" y2="${plotBottom}"/>`);
        out.push(`<circle class="probe-ring-outline" cx="${ipx.toFixed(1)}" cy="${ipy.toFixed(1)}" r="5"/>`);
        out.push(`<circle class="probe-ring" cx="${ipx.toFixed(1)}" cy="${ipy.toFixed(1)}" r="5"><title>${esc(probeTitle)}</title></circle>`);
      } else if (standalone) {
        // Keep the exact value on its own line, even one float beyond the zoom boundary.
        out.push(`<text class="cusp-note" x="${right - 4}" y="${plotTop + 13}" text-anchor="end">C₁ = ${probeC1}</text>`);
        out.push(`<text class="cusp-note" x="${right - 4}" y="${plotTop + 26}" text-anchor="end">${esc(t("Probe outside zoom", "探针在放大窗外"))}</text>`);
      }
    };

    if (cuspView === "zoom") {
      const zTop = 24;
      const zBottom = zTop + (narrow ? 190 : 220);
      const totalHeight = zBottom + INSET_NOTE_PAD + 36;
      drawInsetPanel(0, zTop, zBottom, true);
      cuspSvg.setAttribute("viewBox", `0 0 ${width} ${totalHeight}`);
      cuspSvg.innerHTML = out.join("");
      return;
    }

    // Full range top panel [0.05, 0.50] + magnified V-cusp inset panel below
    const gTop = 22;
    const gBottom = narrow ? 148 : 168;
    const xMin = 0.05;
    const xMax = 0.50;
    const yMin = -0.10;
    const yMax = 1.75;
    const sx = v => left + ((v - xMin) / (xMax - xMin)) * (right - left);
    const sy = v => gBottom - ((v - yMin) / (yMax - yMin)) * (gBottom - gTop);

    const bx1 = sx(B.EQ11_CUSP.cLeft);
    const bx2 = sx(B.EQ11_CUSP.cRight);
    out.push(`<rect class="neg-band" x="${bx1.toFixed(1)}" y="${gTop}" width="${Math.max(2, bx2 - bx1).toFixed(1)}" height="${gBottom - gTop}"/>`);

    // Highlight zoom range [0.172, 0.202] on global panel + dashed zoom callout guides
    const zx1 = sx(INSET_X_MIN);
    const zx2 = sx(INSET_X_MAX);
    const iBoxTop = gBottom + 32;
    const iTop = iBoxTop + 24;
    const iBottom = iTop + (narrow ? 132 : 148);
    const totalHeight = iBottom + INSET_NOTE_PAD + 34;

    out.push(`<rect class="zoom-window" x="${zx1.toFixed(1)}" y="${sy(0.16).toFixed(1)}" width="${Math.max(4, zx2 - zx1).toFixed(1)}" height="${(sy(-0.08) - sy(0.16)).toFixed(1)}"/>`);
    out.push(`<line class="zoom-guide" x1="${zx1.toFixed(1)}" y1="${gBottom}" x2="${left}" y2="${iBoxTop}"/>`);
    out.push(`<line class="zoom-guide" x1="${zx2.toFixed(1)}" y1="${gBottom}" x2="${right}" y2="${iBoxTop}"/>`);

    const globalTitle = width < 320
      ? t("M_disk(C₁) · M☉ (Eq. 11)", "M_disk(C₁) · M☉（式 11）")
      : t("M_disk(C₁) · M☉ (Eq. 11 vs Lund25)", "M_disk(C₁) · M☉（式 11 对比 Lund25）");
    out.push(`<text x="${left}" y="13" text-anchor="start">${esc(globalTitle)}</text>`);
    for (const tv of [0, 0.4, 0.8, 1.2, 1.6]) {
      const py = sy(tv);
      out.push(`<line class="${tv === 0 ? "floor" : "grid"}" x1="${left}" x2="${right}" y1="${py.toFixed(1)}" y2="${py.toFixed(1)}"/>`);
      out.push(`<text x="${left - 6}" y="${(py + 3.5).toFixed(1)}" text-anchor="end">${tv === 0 ? "0" : tv.toFixed(1)}</text>`);
    }
    const xTicks = narrow ? [0.05, 0.19, 0.35, 0.5] : [0.05, 0.15, 0.25, 0.35, 0.45, 0.5];
    for (const tv of xTicks) {
      const px = sx(tv);
      out.push(`<line class="grid" x1="${px.toFixed(1)}" x2="${px.toFixed(1)}" y1="${gTop}" y2="${gBottom}"/>`);
      out.push(`<text x="${px.toFixed(1)}" y="${gBottom + 15}" text-anchor="middle">${tv.toFixed(2)}</text>`);
    }

    const sampleXs = [];
    for (let i = 0; i <= 180; i++) sampleXs.push(xMin + ((xMax - xMin) * i) / 180);
    sampleXs.push(B.EQ11_CUSP.cLeft, B.EQ11_CUSP.cMin, B.EQ11_CUSP.cRight);
    sampleXs.sort((a, b) => a - b);

    const lundPts = sampleXs.map(c => {
      const y = B.probeCompactness(c, false).lund25;
      return `${sx(c).toFixed(1)},${sy(y).toFixed(1)}`;
    }).join(" ");
    out.push(`<polyline class="curve-lund" points="${lundPts}"/>`);

    if (currentClamp) {
      const ghostPts = sampleXs.map(c => {
        const y = B.probeCompactness(c, false).eq11;
        return `${sx(c).toFixed(1)},${sy(Math.min(yMax, Math.max(yMin, y))).toFixed(1)}`;
      }).join(" ");
      out.push(`<polyline class="curve-eq11-raw-ghost" points="${ghostPts}"/>`);
    }

    const eq11Pts = sampleXs.map(c => {
      const y = B.probeCompactness(c, currentClamp).eq11;
      return `${sx(c).toFixed(1)},${sy(Math.min(yMax, Math.max(yMin, y))).toFixed(1)}`;
    }).join(" ");
    out.push(`<polyline class="curve-eq11" points="${eq11Pts}"/>`);

    // Global cusp minimum marker (synchronized with clamp mode)
    const mx = sx(B.EQ11_CUSP.cMin);
    const my = sy(currentClamp ? 0 : B.EQ11_CUSP.minValue);
    out.push(`<circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="3.2" fill="#ff7866" stroke="#ffffff" stroke-width="1"><title>${esc(cuspTitle)}</title></circle>`);

    // Global probe crosshair & hollow ring
    const px = sx(probeC1);
    const py = sy(Math.min(yMax, Math.max(yMin, p.eq11)));
    out.push(`<line class="probe-line" x1="${px.toFixed(1)}" x2="${px.toFixed(1)}" y1="${gTop}" y2="${gBottom}"/>`);
    out.push(`<circle class="probe-ring-outline" cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="4.8"/>`);
    out.push(`<circle class="probe-ring" cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="4.8"><title>${esc(probeTitle)}</title></circle>`);

    // Magnified V-cusp inset panel below
    drawInsetPanel(iBoxTop, iTop, iBottom, false);

    cuspSvg.setAttribute("viewBox", `0 0 ${width} ${totalHeight}`);
    cuspSvg.innerHTML = out.join("");
  }

  function renderTables(result) {
    const paired = result.kind === "paired";
    get("models-table-note").textContent = paired
      ? t(
          "Compares calibration-proxy vs. remaining MSE, jump ratio, Cal R², Rem R², and separated Cal / Rem negative-prediction counts across all 10 models alongside Table 1 printed R² (all 119).",
          "对照全部 10 个模型在当前截断模式下的代理校准集与剩余集 MSE、误差跃升倍数、校准 R²、剩余 R² 与分开统计的校准/其余负值条数，以及论文表 1（119 组）刊印 R²。"
        )
      : t(
          "Computed live across the active subset and clamp mode, paired with Table 1 printed values (119-row pooled benchmark).",
          "在当前子集与截断模式下实时计算，并与论文表 1（119 组汇总基准）刊印值并列对照。"
        );

    const head = get("models-head");
    if (paired) {
      const [cN, rN] = currentSplit === "split-56-63" ? ["56", "63"] : ["48", "71"];
      head.innerHTML = `<tr>
        <th scope="col">${esc(t("Model", "模型"))}</th>
        <th scope="col">k</th>
        <th scope="col">${esc(t(`Cal ${cN} MSE`, `校准 ${cN} MSE`))}</th>
        <th scope="col">${esc(t(`Rem ${rN} MSE`, `剩余 ${rN} MSE`))}</th>
        <th scope="col">${esc(t("Jump", "跃升"))}</th>
        <th scope="col">${esc(t("Cal R²", "校准 R²"))}</th>
        <th scope="col">${esc(t("Rem R²", "剩余 R²"))}</th>
        <th scope="col">${esc(t("Cal / Rem Neg.", "校准/其余负值"))}</th>
        <th scope="col">${esc(t("Table 1 R²", "表 1 R²"))}</th>
      </tr>`;
    } else {
      head.innerHTML = `<tr>
        <th scope="col">${esc(t("Model", "模型"))}</th>
        <th scope="col">k</th>
        <th scope="col">MSE</th>
        <th scope="col">MAE</th>
        <th scope="col">R²</th>
        <th scope="col">BIC_k</th>
        <th scope="col">${esc(t("Neg.", "负值"))}</th>
        <th scope="col">${esc(t("Table 1 R²", "表 1 R²"))}</th>
      </tr>`;
    }

    const tbody = get("models-body");
    tbody.innerHTML = result.allModels.map(entry => {
      const m = entry.model;
      const activeCls = m.id === currentModel ? ' class="active-row"' : "";
      const name = `${eqLabelText(m)} (${m.paperName})`;
      const t1 = m.table1 ? m.table1.r2.toFixed(4) : "—";
      if (paired) {
        const calNeg = entry.calibration.negCount;
        const remNeg = entry.remaining.negCount;
        const calR2Cls = Number.isFinite(entry.calibration.r2) && entry.calibration.r2 < 0 ? ' class="neg-cell"' : "";
        const remR2Cls = Number.isFinite(entry.remaining.r2) && entry.remaining.r2 < 0 ? ' class="neg-cell"' : "";
        const negCls = (calNeg > 0 || remNeg > 0) ? ' class="neg-cell"' : "";
        const ratioTxt = Number.isFinite(entry.mseRatio) ? `${entry.mseRatio.toFixed(2)}×` : "—";
        return `<tr${activeCls}>
          <td>${esc(name)}</td>
          <td>${m.complexity}</td>
          <td>${esc(fmtMetric(entry.calibration.mse, 6))}</td>
          <td>${esc(fmtMetric(entry.remaining.mse, 6))}</td>
          <td>${esc(ratioTxt)}</td>
          <td${calR2Cls}>${esc(fmtR2(entry.calibration.r2))}</td>
          <td${remR2Cls}>${esc(fmtR2(entry.remaining.r2))}</td>
          <td${negCls}>${calNeg} / ${remNeg}</td>
          <td>${esc(t1)}</td>
        </tr>`;
      }
      const mt = entry.metrics;
      return `<tr${activeCls}>
        <td>${esc(name)}</td>
        <td>${m.complexity}</td>
        <td>${esc(fmtMetric(mt.mse, 6))}</td>
        <td>${esc(fmtMetric(mt.mae, 6))}</td>
        <td${Number.isFinite(mt.r2) && mt.r2 < 0 ? ' class="neg-cell"' : ""}>${esc(fmtR2(mt.r2))}</td>
        <td>${esc(fmtBic(mt.bic))}</td>
        <td${mt.negCount > 0 ? ' class="neg-cell"' : ""}>${mt.negCount}</td>
        <td>${esc(t1)}</td>
      </tr>`;
    }).join("");

    // Negative rows table (always inspect raw negative rows so user can compare raw vs clamped!)
    const negRows = result.metrics.negativeRows;
    const activeEqLabel = eqLabelText(result.model);
    get("negatives-summary-label").textContent = t(
      `Negative raw-prediction rows for ${activeEqLabel} (${negRows.length} of ${result.metrics.n})`,
      `${activeEqLabel} 的负预测模拟行（共 ${negRows.length} / ${result.metrics.n} 组）`
    );
    get("negatives-note").textContent = negRows.length === 0
      ? t(
          "This model produces 0 negative predictions on the active subset.",
          "该模型在当前子集上没有产生任何负吸积盘质量预测。"
        )
      : t(
          `Showing all ${negRows.length} rows where the raw formula outputs M_disk < 0 (${negRows.filter(r => r.q === 1).length} equal-mass q = 1, ${negRows.filter(r => r.q < 1).length} unequal-mass q < 1).`,
          `列出全部 ${negRows.length} 组原式输出 M_disk < 0 的模拟行（其中等质量 q = 1 共 ${negRows.filter(r => r.q === 1).length} 组，不等质量 q < 1 共 ${negRows.filter(r => r.q < 1).length} 组）。`
        );

    const negBody = get("negatives-body");
    if (negRows.length === 0) {
      negBody.innerHTML = `<tr><td colspan="9">${esc(t("No negative-mass rows in this selection.", "当前选择下无负质量行。"))}</td></tr>`;
    } else {
      negBody.innerHTML = negRows.map(pt => `<tr>
        <td>${esc(pt.id)}</td>
        <td>${pt.q.toFixed(4)}</td>
        <td>${pt.C1.toFixed(5)}</td>
        <td>${pt.M1.toFixed(3)}</td>
        <td>${pt.M2.toFixed(3)}</td>
        <td>${pt.lambda_tilde.toFixed(1)}</td>
        <td>${pt.M_disk > 0 && pt.M_disk < 1e-4 ? esc(fmtMass(pt.M_disk)) : pt.M_disk.toFixed(5)}</td>
        <td class="neg-cell">${esc(fmtProbeMass(pt.rawPred, 6))}</td>
        <td>${Math.max(0, pt.rawPred).toFixed(6)}</td>
      </tr>`).join("");
    }
  }

  function clearCopyUI() {
    get("feedback").textContent = "";
    const manual = get("manual");
    manual.value = "";
    manual.hidden = true;
  }

  function cancelPendingHistoryWrite() {
    if (historyTimer !== null) {
      if (typeof clearTimeout === "function") clearTimeout(historyTimer);
      historyTimer = null;
    }
    pendingHistoryHash = null;
  }

  function flushHistoryWrite() {
    if (historyTimer !== null) {
      if (typeof clearTimeout === "function") clearTimeout(historyTimer);
      historyTimer = null;
    }
    if (pendingHistoryHash !== null) {
      const hash = pendingHistoryHash;
      pendingHistoryHash = null;
      if (location.hash !== hash) history.replaceState(null, "", hash);
      lastHistoryWriteAt = Date.now();
    }
  }

  function writeHistoryHash(hash, immediate = true) {
    if (immediate) {
      cancelPendingHistoryWrite();
      if (location.hash !== hash) history.replaceState(null, "", hash);
      lastHistoryWriteAt = Date.now();
      return;
    }
    pendingHistoryHash = hash;
    const now = Date.now();
    const elapsed = now - lastHistoryWriteAt;
    if (elapsed >= HISTORY_THROTTLE_MS) {
      flushHistoryWrite();
    } else if (historyTimer === null) {
      historyTimer = setTimeout(flushHistoryWrite, HISTORY_THROTTLE_MS - elapsed);
    }
  }

  function syncUrlState(writeURL = true, immediateHistory = true) {
    stateVersion++;
    const hash = B.formatHash(currentModel, currentSplit, currentClamp, probeC1);
    const path = "bns-disk-cusp.html" + hash;
    if (writeURL) {
      writeHistoryHash(hash, immediateHistory);
    } else {
      cancelPendingHistoryWrite();
    }
    get("language").href = pageURL(path, lang === "en" ? "zh" : "en");
    const canonicalUrl = new URL(path, "https://ephemeral6.github.io/OpenSciLang/" + (lang === "zh" ? "zh/" : ""));
    if (lang === "en") canonicalUrl.searchParams.set("lang", "en");
    currentExperimentUrl = canonicalUrl.href;
  }

  function landmarkValue(token) {
    if (Object.prototype.hasOwnProperty.call(B.PROBE_LANDMARKS, token)) return B.PROBE_LANDMARKS[token];
    if (token === "left") return B.EQ11_CUSP.cLeft;
    if (token === "right") return B.EQ11_CUSP.cRight;
    return Number(token);
  }

  function syncLandmarkUI() {
    const bounded = Math.min(B.PROBE_MAX, Math.max(B.PROBE_MIN, probeC1));
    const nextStep = isOnSliderGrid(bounded) ? String(SLIDER_STEP) : "any";
    probeSlider.step = nextStep;
    probeSlider.setAttribute("step", nextStep);
    probeSlider.value = String(bounded);
    probeSlider.setAttribute("aria-valuetext", probeAriaValueText(bounded));
    for (const btn of landmarkButtons) {
      const target = landmarkValue(btn.dataset.c1);
      btn.setAttribute("aria-pressed", String(Number.isFinite(target) && bounded === target));
    }
  }

  function render(writeURL = true) {
    clearCopyUI();
    const result = B.evaluate(currentModel, currentSplit, currentClamp);
    lastResult = result;
    syncUrlState(writeURL, true);

    modelSelect.value = currentModel;
    clampBox.checked = currentClamp;
    for (const btn of splitButtons) {
      btn.setAttribute("aria-pressed", String(btn.dataset.split === currentSplit));
    }
    syncLandmarkUI();

    get("formula-tag").textContent = `${eqLabelText(result.model)} · ${result.model.paperName} · k = ${result.model.complexity} · ${result.model.dependence}`;
    get("formula-text").textContent = `M_disk = ${result.model.formulaText}`;
    get("model-note").textContent = modelNoteText(result);

    const [scopeMain] = SPLIT_LABELS[currentSplit];
    get("scope").textContent = `${scopeMain} · ${currentClamp ? t("Clamped", "非负截断") : t("Raw", "原式")}`;

    const mt = result.metrics;
    get("stat-mse").textContent = fmtMetric(mt.mse, 6);
    const r2El = get("stat-r2");
    r2El.textContent = fmtR2(mt.r2);
    r2El.className = Number.isFinite(mt.r2) && mt.r2 < 0 ? "warn" : Number.isFinite(mt.r2) && mt.r2 >= 0.55 ? "good" : "";
    get("stat-bic-label").textContent = `BIC (k=${result.model.complexity})`;
    get("stat-bic").textContent = fmtBic(mt.bic);
    const negEl = get("stat-neg");
    negEl.textContent = currentClamp ? `${mt.negCount} (${mt.rawNegCount} ${t("raw", "原")})` : String(mt.negCount);
    negEl.className = mt.negCount > 0 ? "warn" : "good";

    const t1 = result.model.table1;
    get("table1-line").textContent = t1
      ? t(
          `Table 1 printed (119 rows): MSE ${t1.mse.toFixed(6)} · MAE ${t1.mae.toFixed(6)} · R² ${t1.r2.toFixed(6)} · BIC ${signed(t1.bic, 6)} · Comp. ${t1.comp}`,
          `表 1 刊印值（119 组）：MSE ${t1.mse.toFixed(6)} · MAE ${t1.mae.toFixed(6)} · R² ${t1.r2.toFixed(6)} · BIC ${signed(t1.bic, 6)} · 复杂度 ${t1.comp}`
        )
      : "";

    const splitCards = get("split-cards");
    if (result.kind === "paired") {
      splitCards.hidden = false;
      const is56 = currentSplit === "split-56-63";
      get("cal-title").textContent = is56
        ? t("Calibration proxy (56 rows)", "校准代理集（56 组）")
        : t("Radice LK + Kiuchi (48 rows)", "Radice LK + Kiuchi（48 组）");
      get("rem-title").textContent = is56
        ? t("Remaining Nedora21 (63 rows)", "剩余 Nedora21（63 组）")
        : t("Remaining incl. 8 M0 (71 rows)", "含 8 组 M0 剩余集（71 组）");
      get("cal-stats").textContent = `MSE ${fmtMetric(result.calibration.mse, 6)} · R² ${fmtR2(result.calibration.r2)} · ${t("neg", "负")} ${result.calibration.negCount}`;
      get("rem-stats").textContent = `MSE ${fmtMetric(result.remaining.mse, 6)} · R² ${fmtR2(result.remaining.r2)} · ${t("neg", "负")} ${result.remaining.negCount}`;
      const ratioStr = Number.isFinite(result.mseRatio) ? result.mseRatio.toFixed(2) : "—";
      const ov = result.overlap;
      const mov = ov.modelSpecificOverlap;
      const rowWordEn = mov.sharedRowCount === 1 ? "row" : "rows";
      const shareVerbEn = mov.sharedRowCount === 1 ? "shares" : "share";
      const tupleWordEn = mov.uniqueTupleCount === 1 ? "exact tuple" : "exact tuples";
      const idNoteEn = mov.sharedRowCount === 1 ? ` (${mov.sharedIds[0]})` : "";
      const idNoteZh = mov.sharedRowCount === 1 ? `（${mov.sharedIds[0]}）` : "";
      const activeEqLabel = eqLabelText(result.model);
      get("split-summary").textContent = is56
        ? t(
            `Remaining MSE is ${ratioStr}× calibration-proxy MSE (${ov.sharedRowCount} shared 4-predictor tuples; for ${activeEqLabel} predictors (${mov.dependence}), ${mov.sharedRowCount} remaining ${rowWordEn}${idNoteEn} ${shareVerbEn} ${mov.uniqueTupleCount} ${tupleWordEn} with the 56-row proxy).`,
            `剩余集 MSE 为校准代理集的 ${ratioStr} 倍（四变量 (M₁, M₂, C₁, Λ̃) 重合 ${ov.sharedRowCount} 组；按 ${activeEqLabel} 实际输入 (${mov.dependence}) 计，剩余集中有 ${mov.sharedRowCount} 组行${idNoteZh}与 56 组代理集共享 ${mov.uniqueTupleCount} 组精确输入）。`
          )
        : t(
            `Remaining MSE is ${ratioStr}× the 48-row set (${ov.sharedRowCount} Radice(M0) rows share ${ov.uniqueTupleCount} unique 4-predictor (M₁, M₂, C₁, Λ̃) tuples; for ${activeEqLabel} predictors (${mov.dependence}), ${mov.sharedRowCount} remaining ${rowWordEn} ${shareVerbEn} ${mov.uniqueTupleCount} ${tupleWordEn} with the 48-row set).`,
            `剩余集 MSE 为 48 组集的 ${ratioStr} 倍（${ov.sharedRowCount} 组 Radice(M0) 与 48 组集共享 ${ov.uniqueTupleCount} 组唯一四变量 (M₁, M₂, C₁, Λ̃) 元组；按 ${activeEqLabel} 实际输入 (${mov.dependence}) 计，剩余集中共有 ${mov.sharedRowCount} 组行共享 ${mov.uniqueTupleCount} 组精确输入）。`
          );
    } else {
      splitCards.hidden = true;
    }

    renderChartKey();
    drawScatter(result);
    drawCusp();
    renderTables(result);
  }

  function setLandmark(token, writeURL = true) {
    probeC1 = landmarkValue(token);
    clearCopyUI();
    syncLandmarkUI();
    drawCusp();
    syncUrlState(writeURL, true);
  }

  function restore() {
    const parsed = B.parseHash(location.hash);
    currentModel = parsed.model;
    currentSplit = parsed.split;
    currentClamp = parsed.clamp;
    probeC1 = parsed.probeC1;
    render(false);
  }

  modelSelect.addEventListener("change", () => {
    currentModel = modelSelect.value;
    render(true);
  });
  clampBox.addEventListener("change", () => {
    currentClamp = clampBox.checked;
    render(true);
  });
  for (const btn of splitButtons) {
    btn.addEventListener("click", () => {
      if (btn.dataset.split === currentSplit) return;
      currentSplit = btn.dataset.split;
      render(true);
    });
  }
  scatterSvg.addEventListener("keydown", e => {
    if (!scatterPoints.length) return;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      selectScatterPos(activePointPos + 1);
    } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      selectScatterPos(activePointPos - 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      selectScatterPos(0);
    } else if (e.key === "End") {
      e.preventDefault();
      selectScatterPos(scatterPoints.length - 1);
    }
  });
  get("sim-prev").addEventListener("click", () => {
    if (!scatterPoints.length) return;
    selectScatterPos(activePointPos - 1);
  });
  get("sim-next").addEventListener("click", () => {
    if (!scatterPoints.length) return;
    selectScatterPos(activePointPos + 1);
  });
  probeSlider.addEventListener("pointerdown", () => {
    sliderPointerActive = true;
  });
  const endSliderPointer = () => {
    sliderPointerActive = false;
  };
  addEventListener("pointerup", endSliderPointer);
  addEventListener("pointercancel", endSliderPointer);
  probeSlider.addEventListener("input", () => {
    let next = Number(probeSlider.value);
    if (!Number.isFinite(next)) return;
    next = Math.min(B.PROBE_MAX, Math.max(B.PROBE_MIN, next));
    if (sliderPointerActive && !isOnSliderGrid(next)) {
      const snapped = Math.round((next - B.PROBE_MIN) / SLIDER_STEP) * SLIDER_STEP + B.PROBE_MIN;
      next = Math.min(B.PROBE_MAX, Math.max(B.PROBE_MIN, Number(snapped.toFixed(4))));
    }
    probeC1 = next;
    clearCopyUI();
    syncLandmarkUI();
    drawCusp();
    syncUrlState(true, false);
  });
  probeSlider.addEventListener("change", () => {
    flushHistoryWrite();
  });
  probeSlider.addEventListener("keydown", e => {
    let next = null;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") {
      next = Math.min(B.PROBE_MAX, Math.round((probeC1 + SLIDER_STEP - B.PROBE_MIN) / SLIDER_STEP) * SLIDER_STEP + B.PROBE_MIN);
    } else if (e.key === "ArrowLeft" || e.key === "ArrowDown") {
      next = Math.max(B.PROBE_MIN, Math.round((probeC1 - SLIDER_STEP - B.PROBE_MIN) / SLIDER_STEP) * SLIDER_STEP + B.PROBE_MIN);
    } else if (e.key === "PageUp") {
      next = Math.min(B.PROBE_MAX, Math.round((probeC1 + SLIDER_STEP * 10 - B.PROBE_MIN) / SLIDER_STEP) * SLIDER_STEP + B.PROBE_MIN);
    } else if (e.key === "PageDown") {
      next = Math.max(B.PROBE_MIN, Math.round((probeC1 - SLIDER_STEP * 10 - B.PROBE_MIN) / SLIDER_STEP) * SLIDER_STEP + B.PROBE_MIN);
    } else if (e.key === "Home") {
      next = B.PROBE_MIN;
    } else if (e.key === "End") {
      next = B.PROBE_MAX;
    } else {
      return;
    }
    e.preventDefault();
    probeC1 = Number(next.toFixed(4));
    clearCopyUI();
    syncLandmarkUI();
    drawCusp();
    syncUrlState(true, false);
  });
  probeSlider.addEventListener("keyup", e => {
    if (e.key === "ArrowRight" || e.key === "ArrowUp" || e.key === "ArrowLeft" || e.key === "ArrowDown" ||
        e.key === "PageUp" || e.key === "PageDown" || e.key === "Home" || e.key === "End") {
      flushHistoryWrite();
    }
  });
  for (const btn of landmarkButtons) {
    btn.addEventListener("click", () => setLandmark(btn.dataset.c1, true));
  }
  for (const btn of cuspViewButtons) {
    btn.addEventListener("click", () => {
      const nextView = btn.dataset.cuspView;
      if (!nextView || nextView === cuspView) return;
      cuspView = nextView;
      drawCusp();
    });
  }
  const langLink = get("language");
  const flushForLang = event => {
    if (!event || event.target === langLink || (event.target && typeof event.target.closest === "function" && event.target.closest("#language") === langLink)) {
      flushHistoryWrite();
    }
  };
  if (typeof document.addEventListener === "function") {
    document.addEventListener("click", flushForLang, true);
  }
  langLink.addEventListener("click", flushHistoryWrite, true);
  langLink.addEventListener("pointerdown", flushHistoryWrite);
  langLink.addEventListener("mousedown", flushHistoryWrite);
  langLink.addEventListener("keydown", flushHistoryWrite);
  // The shared footer's #top fragment would replace the replay hash and reset the experiment.
  document.querySelector('footer a[href="#top"]')?.addEventListener("click", event => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
        event.shiftKey || event.altKey) return;
    event.preventDefault();
    flushHistoryWrite();
    document.querySelector(".masthead .brand")?.focus({preventScroll: true});
    window.scrollTo({top: 0});
  });
  get("reset").addEventListener("click", () => {
    currentModel = "eq-11";
    currentSplit = "all";
    currentClamp = false;
    cuspView = "full";
    probeC1 = B.EQ11_CUSP.cMin;
    render(true);
  });
  get("copy-state").addEventListener("click", async () => {
    flushHistoryWrite();
    const version = stateVersion;
    const url = currentExperimentUrl;
    try {
      await navigator.clipboard.writeText(url);
      if (stateVersion === version) get("feedback").textContent = t("Experiment link copied.", "已复制实验链接。");
    } catch {
      if (stateVersion !== version) return;
      const field = get("manual");
      field.value = url;
      field.hidden = false;
      field.focus();
      field.select();
    }
  });
  get("save-result").addEventListener("click", () => {
    flushHistoryWrite();
    const snapshot = B.buildSnapshot(currentModel, currentSplit, currentClamp, probeC1, currentExperimentUrl, lastResult);
    const link = document.createElement("a");
    link.download = `openscilang-bns-disk-cusp-${currentModel}-${currentSplit}-${currentClamp ? "clamped" : "raw"}.json`;
    link.href = URL.createObjectURL(new Blob([JSON.stringify(snapshot, null, 2) + "\n"], {type: "application/json"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  });

  for (const id of ["controls", "results", "probe-section", "tables-section"]) get(id).hidden = false;
  scatterSvg.setAttribute("aria-roledescription", t("interactive scatter plot", "交互式散点图"));
  restore();
  addEventListener("hashchange", restore);
  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(() => {
      if (lastResult) drawScatter(lastResult, true);
      drawCusp();
    });
    ro.observe(scatterSvg);
    ro.observe(cuspSvg);
  }
})();
