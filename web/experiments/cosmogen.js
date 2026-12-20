(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const CG = window.CosmoGen;
  const $ = id => document.getElementById(id);

  const plot = $("plot");
  const modelSelect = $("model");
  const slider = $("log10d");
  const snapCritBtn = $("snap-crit");
  const snapCritHiBtn = $("snap-crit-hi");
  const viewButtons = [...document.querySelectorAll("[data-view]")];
  const presetButtons = [...document.querySelectorAll("[data-preset]")];
  const cascadeData = CG.cascade();

  let state = {id: "rank-1", view: "w", log10D: -0.130, stageId: "F5", exactCritical: false, criticalToken: null, exactDegenerate: false};
  let currentRecord = null;
  const stageButtons = new Map();
  const rankButtons = new Map();
  let cascadeHeadingEl = null;
  let cascadeCustomEl = null;
  let cascadeRuleEl = null;

  const minus = s => String(s).replace(/-/g, "−");
  const escXml = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const formatSci = (v, sig = 2) => {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    if (v === Infinity) return "+∞";
    if (v === -Infinity) return "−∞";
    return minus(v.toExponential(sig).replace(/e\+/, "e"));
  };
  const fmt = (v, d = 4) => {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    if (!Number.isFinite(v)) return v > 0 ? "+∞" : "−∞";
    if (v === 0) return (0).toFixed(d);
    const absV = Math.abs(v);
    const minFixed = Math.max(1e-3, Math.pow(10, -d));
    if (absV < 1e-3 || absV >= 1e6) return formatSci(v, 2);
    if (absV < minFixed) return minus(v.toPrecision(3));
    const fixed = v.toFixed(d);
    if (Number(fixed) === 0) return formatSci(v, 2);
    return minus(fixed);
  };
  const fmtSigned = (v, d = 4) => {
    if (v === null || v === undefined || Number.isNaN(v)) return "—";
    if (!Number.isFinite(v)) return v > 0 ? "+∞" : "−∞";
    if (v === 0) return (0).toFixed(d);
    const absV = Math.abs(v);
    const minFixed = Math.max(1e-3, Math.pow(10, -d));
    if (absV < 1e-3 || absV >= 1e6) {
      const s = formatSci(absV, 2);
      return v > 0 ? "+" + s : "−" + s;
    }
    if (absV < minFixed) {
      const s = absV.toPrecision(3);
      return v > 0 ? "+" + s : "−" + s;
    }
    const fixed = absV.toFixed(d);
    if (Number(fixed) === 0) {
      const s = formatSci(absV, 2);
      return v > 0 ? "+" + s : "−" + s;
    }
    return v > 0 ? "+" + fixed : "−" + fixed;
  };
  const fmtLog10D = (v, atFit) => {
    if (atFit) return minus(v.toFixed(3));
    if (v !== 0 && Math.abs(v) < 1e-3) return formatSci(v, 2);
    if (Math.abs(v * 1000 - Math.round(v * 1000)) < 1e-12) {
      return minus(v.toFixed(3));
    }
    return minus(v.toFixed(6).replace(/0+$/, "").replace(/\.$/, ""));
  };
  const SLIDER_STEP = "0.005";
  const isOnSliderGrid = v => {
    if (Number(v.toFixed(3)) !== v) return false;
    return Math.round(v * 1000) % 5 === 0;
  };
  const fmtPoleA = (r, d = 3, sciSig = 2) => {
    if (!Number.isFinite(r.a) || r.a <= 1e-4 || r.a >= 1e4) {
      return "10^" + minus(r.log10a.toFixed(Math.max(1, sciSig - 1)));
    }
    if (r.a > 0 && r.a < 1e-3) {
      return formatSci(r.a, sciSig);
    }
    if (r.x !== 0) {
      const delta = Math.expm1(r.x);
      if (Math.abs(delta) < 1e-3) {
        return delta > 0 ? "1 + " + formatSci(delta, sciSig) : "1 − " + formatSci(-delta, sciSig);
      }
    }
    return r.a.toFixed(d);
  };
  const fmtDistinctPolesA = (poles, minDigits = 6) => {
    let startD = minDigits;
    if (poles.length > 1) {
      let minDiff = Infinity;
      for (let i = 0; i < poles.length; i++) {
        const ai = poles[i].a;
        if (!Number.isFinite(ai) || ai <= 1e-3 || ai >= 1e4 || Math.abs(Math.expm1(poles[i].x)) < 1e-3) continue;
        for (let j = i + 1; j < poles.length; j++) {
          const aj = poles[j].a;
          if (!Number.isFinite(aj) || aj <= 1e-3 || aj >= 1e4 || Math.abs(Math.expm1(poles[j].x)) < 1e-3) continue;
          const diff = Math.abs(aj - ai);
          if (diff > 0 && diff < minDiff) minDiff = diff;
        }
      }
      if (Number.isFinite(minDiff) && minDiff > 0) {
        startD = Math.min(15, Math.max(minDigits, Math.ceil(-Math.log10(minDiff))));
      }
    }
    for (let d = startD; d <= 15; d++) {
      const sciSig = Math.max(2, d - minDigits + 2);
      const labels = poles.map(p => fmtPoleA(p, d, sciSig));
      if (new Set(labels).size === labels.length) return labels;
    }
    return poles.map(p => Number.isFinite(p.a) ? String(p.a) : fmtPoleA(p, 15, 12));
  };
  const fmtWInf = v => {
    if (v === Infinity) return "+∞";
    if (v === -Infinity) return "−∞";
    if (v === 0) return "0";
    if (v === -1 / 3) return "−1/3";
    if (v === -2 / 3) return "−2/3";
    if (v === -1) return "−1";
    const diffThird = v + 1 / 3;
    if (Math.abs(diffThird) < 1e-3) {
      return diffThird > 0 ? "−1/3 + " + formatSci(diffThird, 2) : "−1/3 − " + formatSci(-diffThird, 2);
    }
    return fmtSigned(v, 4);
  };
  const fmtWInfFor = summary => {
    const base = fmtWInf(summary.wInf);
    if (summary.poles.degenerate) return base + t(" (formal)", "（形式）");
    if (summary.poles.future.length > 0) return base + t(" (blocked)", "（受阻）");
    return base;
  };
  const fmtGap = m => {
    if (m.minimaxGap === 0) return "0";
    if (Math.abs(m.minimaxGap - 1 / 3) < 1e-12) return "1/3";
    return (m.minimaxExact ? "" : "≈") + m.minimaxGap.toFixed(4);
  };

  function populateSelect() {
    modelSelect.replaceChildren(...CG.MODELS.map(m => {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = "#" + m.rank + " · " + m.shortExpr;
      return opt;
    }));
  }

  function poleLabel(summary) {
    const p = summary.poles;
    if (p.degenerate) return t("Degenerate f(1)=0", "退化 f(1)=0");
    if (summary.bigRipGyr !== null) return t("Big Rip ", "大撕裂 ") + summary.bigRipGyr.toFixed(2) + " Gyr";
    if (p.past.length && p.future.length) {
      const pastLabels = p.past.length > 1 ? fmtDistinctPolesA(p.past, 3) : [fmtPoleA(p.past[0])];
      const futureLabels = p.future.length > 1 ? fmtDistinctPolesA(p.future, 3) : [fmtPoleA(p.future[0])];
      return t("Past ", "过去 ") + pastLabels.join(", ") + t(" & future ", " / 未来 ") + futureLabels.join(", ");
    }
    if (p.past.length) {
      const dbl = p.past[0].multiplicity === 2;
      const labels = p.past.length > 1 ? fmtDistinctPolesA(p.past, 3) : [fmtPoleA(p.past[0])];
      return (dbl ? t("Double past ", "过去二重极点 ") : t("Past poles ", "过去奇点 ")) +
        labels.join(", ");
    }
    if (p.future.length) {
      const dbl = p.future[0].multiplicity === 2;
      const labels = p.future.length > 1 ? fmtDistinctPolesA(p.future, 3) : [fmtPoleA(p.future[0])];
      return (dbl ? t("Double future ", "未来二重极点 ") : t("Future poles ", "未来奇点 ")) +
        labels.join(", ");
    }
    if (summary.q0 !== null && summary.q0 > 0) return t("Decelerating today", "今日减速 (q₀>0)");
    if (summary.rank === 5 || summary.rank === 11) {
      return t("Pole-free (c_s² pole)", "背景无奇点 (c_s²极点)");
    }
    return t("No pole at this D", "当前 D 无奇点");
  }

  function buildTable() {
    const tbody = $("model-rows");
    tbody.replaceChildren(...cascadeData.models.map(m => {
      const tr = document.createElement("tr");
      tr.dataset.id = m.id;
      const activate = () => {
        state.id = m.id;
        state.log10D = m.log10DFit;
        state.exactCritical = false;
        state.criticalToken = null;
        state.exactDegenerate = false;
        if (state.view === "cascade") state.view = "w";
        render(true);
      };
      const cells = [
        String(m.rank),
        m.expr,
        minus(m.log10DFit.toFixed(3)),
        fmt(m.w0, 4),
        fmt(m.q0, 4),
        fmtWInfFor(m),
        fmtGap(m),
        poleLabel(m),
        m.equivClass ? m.equivClass : "—"
      ];
      cells.forEach((txt, idx) => {
        const td = tr.insertCell();
        if (idx === 1) {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "row-load";
          btn.textContent = txt;
          btn.setAttribute("aria-label", t("Load model #" + m.rank + ": " + m.expr, "加载第 " + m.rank + " 名模型：" + m.expr));
          btn.setAttribute("aria-pressed", "false");
          btn.addEventListener("click", activate);
          td.append(btn);
        } else {
          td.textContent = txt;
        }
        if (idx === 4 && m.q0 > 0) td.className = "bad";
        if (idx === 7 && (m.poles.past.length > 0 || m.bigRipGyr !== null)) td.className = "bad";
        if (idx === 7 && m.checks.F5) td.className = "ok";
      });
      tr.addEventListener("click", e => {
        if (e.target && typeof e.target.closest === "function" && e.target.closest("button")) return;
        activate();
      });
      return tr;
    }));
  }

  function initCascadeDetail() {
    const detail = $("cascade-detail");
    cascadeHeadingEl = document.createElement("p");
    cascadeHeadingEl.className = "cascade-heading";
    cascadeHeadingEl.textContent = t(
      "Table 2 published-fit cascade (fixed at fitted D)",
      "Table 2 发布拟合筛选级联（固定于拟合 D）"
    );

    cascadeCustomEl = document.createElement("p");
    cascadeCustomEl.className = "cascade-custom";
    cascadeCustomEl.hidden = true;

    const chips = document.createElement("div");
    chips.className = "stage-chips";
    for (const item of cascadeData.stages) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.dataset.stageChip = item.id;
      btn.textContent = item.id + ":" + item.count;
      btn.setAttribute("aria-pressed", String(item.id === state.stageId));
      btn.addEventListener("click", () => {
        state.stageId = item.id;
        render(true);
      });
      stageButtons.set(item.id, btn);
      chips.append(btn);
    }

    cascadeRuleEl = document.createElement("p");
    cascadeRuleEl.className = "cascade-rule";

    const ranksBox = document.createElement("div");
    ranksBox.className = "cascade-ranks";
    for (const m of CG.MODELS) {
      const b = document.createElement("button");
      b.type = "button";
      b.dataset.rankChip = String(m.rank);
      b.textContent = "#" + m.rank;
      b.setAttribute("aria-pressed", "false");
      b.addEventListener("click", () => {
        state.id = m.id;
        state.log10D = m.log10D;
        state.exactCritical = false;
        state.criticalToken = null;
        state.exactDegenerate = false;
        render(true);
      });
      rankButtons.set(m.rank, b);
      ranksBox.append(b);
    }

    const note = document.createElement("p");
    note.className = "cascade-note";
    note.textContent = t(
      "Note: F1–F5 are benchmark-defined background criteria evaluated at the fixed Table 2 published fits. Surviving Ranks 5 (a = 1/D) and 11 (a = 1) still have adiabatic c_s² poles, which do not enter the paper's homogeneous-fluid CLASS runs.",
      "说明：F1–F5 为基准自定义的背景判据，固定评估于表 2 发布拟合点。幸存的第 5 名（a = 1/D）与第 11 名（a = 1）在绝热声速 c_s² 中仍有极点，但论文在 CLASS 中将其作为均匀流体处理，未计入微扰。"
    );
    detail.replaceChildren(cascadeHeadingEl, cascadeCustomEl, chips, cascadeRuleEl, ranksBox, note);
  }

  function formatChecksSummary(checks) {
    if (checks.F5) return {en: "passes F1–F5", zh: "通过 F1–F5"};
    if (checks.F4) return {en: "passes F1–F4, fails F5", zh: "通过 F1–F4，未通过 F5"};
    if (checks.F3) return {en: "passes F1–F3, fails F4", zh: "通过 F1–F3，未通过 F4"};
    if (checks.F2) return {en: "passes F1–F2, fails F3", zh: "通过 F1–F2，未通过 F3"};
    if (checks.F1) return {en: "passes F1, fails F2", zh: "通过 F1，未通过 F2"};
    return {en: "fails F1", zh: "未通过 F1"};
  }

  function buildExpandedYTicks(yMin, yMax) {
    const span = yMax - yMin;
    const step = span <= 25 ? 5 : 10;
    const ticks = [];
    const start = Math.ceil(yMin / step) * step;
    for (let v = start; v <= yMax + 1e-9; v += step) {
      ticks.push(Math.round(v));
    }
    if (!ticks.includes(0) && yMin <= 0 && yMax >= 0) ticks.push(0);
    if (yMax >= 5 && !ticks.includes(5) && (5 / span) >= 0.12) ticks.push(5);
    ticks.sort((a, b) => a - b);
    return ticks;
  }

  function renderCurvePlot(summary, isW) {
    const width = Math.max(256, Math.round(plot.getBoundingClientRect().width) || 540);
    const height = width < 380 ? 236 : 292;
    const left = width < 380 ? 44 : 50;
    const right = width - 16;
    const top = 26;
    const bottom = height - 40;
    const aMin = 0.05, aMax = 3.0;
    const sample = CG.sampleCurve(summary.id, summary.log10D, {
      aMin,
      aMax,
      steps: 320,
      exactCritical: state.exactCritical,
      criticalToken: state.criticalToken,
      exactDegenerate: state.exactDegenerate
    });

    let yMin, yMax, yTicks;
    const offScaleBranches = [];
    if (isW) {
      yMin = -2.0;
      yMax = 0.5;
      yTicks = [-2.0, -1.5, -1.0, -0.5, 0.0, 0.5];
    } else {
      let lo = 0, hi = 2.0;
      let needYMin = null;
      let needYMax = null;
      if (!sample.degenerate) {
        for (const seg of sample.segments) {
          let segMin = Infinity, segMax = -Infinity;
          let minPt = null, maxPt = null;
          for (const pt of seg) {
            if (Number.isFinite(pt.R)) {
              const clamped = Math.max(-6, Math.min(6, pt.R));
              if (clamped < lo) lo = clamped;
              if (clamped > hi) hi = clamped;
              if (pt.R < segMin) { segMin = pt.R; minPt = pt; }
              if (pt.R > segMax) { segMax = pt.R; maxPt = pt; }
            }
          }
          if (maxPt && segMax < -6) {
            if (segMax >= -50) {
              needYMin = needYMin === null ? segMax : Math.min(needYMin, segMax);
            } else {
              offScaleBranches.push({
                side: "below",
                a: maxPt.a,
                extVal: segMax,
                lo: seg[0].a,
                hi: seg[seg.length - 1].a
              });
            }
          } else if (minPt && segMin > 6) {
            if (segMin <= 50) {
              needYMax = needYMax === null ? segMin : Math.max(needYMax, segMin);
            } else {
              offScaleBranches.push({
                side: "above",
                a: minPt.a,
                extVal: segMin,
                lo: seg[0].a,
                hi: seg[seg.length - 1].a
              });
            }
          }
        }
      }
      if (needYMin !== null || needYMax !== null) {
        yMin = needYMin !== null
          ? Math.max(-60, -Math.ceil((Math.abs(needYMin) * 1.35) / 5) * 5)
          : (lo < 0 ? Math.max(-6, Math.floor(lo) - 0.5) : 0);
        yMax = needYMax !== null
          ? Math.min(60, Math.ceil((needYMax * 1.35) / 5) * 5)
          : Math.min(6, Math.max(2.5, Math.ceil(hi) + 0.5));
        yTicks = buildExpandedYTicks(yMin, yMax);
      } else if (lo < 0 || offScaleBranches.some(b => b.side === "below")) {
        yMin = lo < -0.1 ? Math.max(-6, Math.floor(lo) - 0.5) : (lo < 0 ? -1.5 : -2);
        yMax = Math.min(6, Math.max(2.5, Math.ceil(hi) + 0.5));
        yTicks = [-5, -3, -1, 0, 1, 3, 5].filter(v => v >= yMin - 0.01 && v <= yMax + 0.01);
        if (!yTicks.includes(0)) yTicks.push(0);
        yTicks.sort((a, b) => a - b);
      } else {
        yMin = 0;
        yMax = hi > 3.5 ? 5.0 : hi > 2.2 ? 3.0 : 2.0;
        yTicks = yMax === 5.0 ? [0, 1, 2, 3, 4, 5] : yMax === 3.0 ? [0, 1, 2, 3] : [0, 0.5, 1, 1.5, 2];
      }
    }

    const xOf = a => left + ((a - aMin) / (aMax - aMin)) * (right - left);
    const yOf = v => bottom - ((v - yMin) / (yMax - yMin)) * (bottom - top);
    const els = [];
    const subResPresent = !sample.degenerate
      ? ((sample.subResolutionBranches || []).find(b => b.containsPresent) || null)
      : null;
    const inWindowPoles = summary.poles.all.filter(p => Number.isFinite(p.a) && p.a >= aMin && p.a <= aMax);
    const poleDesc = sample.degenerate
      ? t("Degenerate normalization f(1; D) = 0 at a = 1; no normalized curve is plotted.", "在 a = 1 处退化 f(1; D) = 0，无法绘制归一化曲线。")
      : inWindowPoles.length > 0
        ? t(
            "Vertical dashed pole asymptotes in window at a = " + (inWindowPoles.length > 1 ? fmtDistinctPolesA(inWindowPoles, 4).join(", ") : fmtPoleA(inWindowPoles[0], 4)) + ".",
            "窗口内奇点渐近线位于 a = " + (inWindowPoles.length > 1 ? fmtDistinctPolesA(inWindowPoles, 4).join("、") : fmtPoleA(inWindowPoles[0], 4)) + "。"
          )
        : t("No poles in plotted window a ∈ [0.05, 3.0].", "绘图窗口 a ∈ [0.05, 3.0] 内无奇点。");
    const todayY = sample.degenerate ? null : (isW ? summary.w0 : 1);
    const todayMarkerVisible = !sample.degenerate &&
      typeof todayY === "number" &&
      Number.isFinite(todayY) &&
      todayY >= yMin &&
      todayY <= yMax;
    const yRangeText = "[" + minus(yMin) + ", " + minus(yMax) + "]";
    const curveDesc = isW
      ? t(
          "Plotted curve: #" + summary.rank + " equation of state w(a) over scale factor a ∈ [0.05, 3.0]" +
            (sample.degenerate
              ? "."
              : todayMarkerVisible
                ? " with present-day marker at a = 1 (w₀ = " + fmt(summary.w0, 4) + ")."
                : "; present-day value w(1) = " + fmt(summary.w0, 4) + " is off-scale (outside plotted y-range " + yRangeText + "), so no present-day dot is drawn.") +
            " Reference lines: w = −1 (ΛCDM), w_DE = −1/3 (DE acceleration threshold), and vertical line at a = 1 (today).",
          "绘制曲线：#" + summary.rank + " 状态方程 w(a)，横轴尺度因子 a ∈ [0.05, 3.0]" +
            (sample.degenerate
              ? "。"
              : todayMarkerVisible
                ? "，含今日标记点 a = 1（w₀ = " + fmt(summary.w0, 4) + "）。"
                : "；今日值 w(1) = " + fmt(summary.w0, 4) + " 超出绘图纵轴范围 " + yRangeText + "，因此未绘制今日圆点。") +
            "参考线：w = −1（ΛCDM）、w_DE = −1/3（暗能量加速界）及今日竖线 a = 1。"
        )
      : t(
          "Plotted curve: #" + summary.rank + " normalized density R(a) = Ω_DE(a)/Ω_DE,0 over scale factor a ∈ [0.05, 3.0]" +
            (sample.degenerate
              ? "."
              : todayMarkerVisible
                ? " with present-day marker at a = 1 (R = 1)."
                : "; present-day value R(1) = 1 is off-scale (outside plotted y-range " + yRangeText + "), so no present-day dot is drawn.") +
            " Reference lines: R = 1 (ΛCDM)" +
            (yMin < 0 ? ", R = 0 (negative density shaded below)" : "") +
            ", and vertical line at a = 1 (today).",
          "绘制曲线：#" + summary.rank + " 归一化密度 R(a) = Ω_DE(a)/Ω_DE,0，横轴尺度因子 a ∈ [0.05, 3.0]" +
            (sample.degenerate
              ? "。"
              : todayMarkerVisible
                ? "，含今日标记点 a = 1（R = 1）。"
                : "；今日值 R(1) = 1 超出绘图纵轴范围 " + yRangeText + "，因此未绘制今日圆点。") +
            "参考线：R = 1（ΛCDM）" +
            (yMin < 0 ? "、R = 0（下方阴影为负密度区）" : "") +
            "及今日竖线 a = 1。"
        );
    const descParts = [curveDesc, poleDesc];
    for (const b of offScaleBranches) {
      descParts.push(b.side === "below"
        ? t(
            "Off-scale negative density branch near a = " + fmt(b.a, 4) + " with sampled peak ≈ " + fmt(b.extVal, 2) + " (below y-axis floor " + minus(yMin) + ").",
            "存在超出纵轴下界（" + minus(yMin) + "）的负密度分支：a ≈ " + fmt(b.a, 4) + "，采样峰值 ≈ " + fmt(b.extVal, 2) + "。"
          )
        : t(
            "Off-scale positive density branch near a = " + fmt(b.a, 4) + " with sampled trough ≈ " + fmt(b.extVal, 2) + " (above y-axis ceiling " + yMax + ").",
            "存在超出纵轴上界（" + yMax + "）的正密度分支：a ≈ " + fmt(b.a, 4) + "，采样极小值 ≈ " + fmt(b.extVal, 2) + "。"
          )
      );
    }
    if (subResPresent) {
      descParts.push(todayMarkerVisible
        ? t(
            "Inner branch around a = 1 (width Δln a ≈ " + formatSci(subResPresent.widthX, 2) + ") is narrower than display resolution; present-day marker at a = 1 is shown separately without connecting outer branches across the poles.",
            "a = 1 附近的内分支（宽度 Δln a ≈ " + formatSci(subResPresent.widthX, 2) + "）窄于显示分辨率；今日 a = 1 标记点单独绘制，外侧分支不会跨越奇点与其相连。"
          )
        : t(
            "Inner branch around a = 1 (width Δln a ≈ " + formatSci(subResPresent.widthX, 2) + ") is narrower than display resolution; outer branches are not connected across the poles and no present-day dot is drawn because the present-day value is off-scale.",
            "a = 1 附近的内分支（宽度 Δln a ≈ " + formatSci(subResPresent.widthX, 2) + "）窄于显示分辨率；外侧分支不会跨越奇点相连，且因今日值超出纵轴范围而未绘制今日圆点。"
          ));
    }
    els.push('<desc id="plot-desc">' + escXml(descParts.join(" ")) + '</desc>');
    const clipId = "cg-clip";
    els.push('<defs><clipPath id="' + clipId + '"><rect x="' + left + '" y="' + top + '" width="' +
      (right - left) + '" height="' + (bottom - top) + '"/></clipPath></defs>');

    // Negative density shading in R(a) view.
    if (!isW && yMin < 0) {
      const y0 = yOf(0);
      els.push('<rect class="neg-zone" x="' + left + '" y="' + y0.toFixed(1) + '" width="' +
        (right - left) + '" height="' + (bottom - y0).toFixed(1) + '"/>');
    }

    // Horizontal grid and ticks.
    for (const v of yTicks) {
      const py = yOf(v);
      els.push('<line class="grid" x1="' + left + '" x2="' + right + '" y1="' + py.toFixed(1) + '" y2="' + py.toFixed(1) + '"/>');
      const txt = Number.isInteger(v) ? minus(v) : minus(v.toFixed(1));
      els.push('<text x="' + (left - 7) + '" y="' + (py + 4).toFixed(1) + '" text-anchor="end">' + txt + '</text>');
    }

    // Vertical grid and x-axis ticks.
    const xTicks = width < 380 ? [0.5, 1, 2, 3] : [0.5, 1, 1.5, 2, 2.5, 3];
    for (const a of xTicks) {
      const px = xOf(a);
      els.push('<line class="' + (a === 1 ? "ref-now" : "grid") + '" x1="' + px.toFixed(1) + '" x2="' + px.toFixed(1) +
        '" y1="' + top + '" y2="' + bottom + '"/>');
      els.push('<text x="' + px.toFixed(1) + '" y="' + (bottom + 17) + '" text-anchor="middle">' + a + '</text>');
    }

    // Reference lines.
    if (isW) {
      const yL = yOf(-1);
      const yA = yOf(-1 / 3);
      els.push('<line class="ref-lcdm" x1="' + left + '" x2="' + right + '" y1="' + yL.toFixed(1) + '" y2="' + yL.toFixed(1) + '"/>');
      els.push('<line class="ref-accel" x1="' + left + '" x2="' + right + '" y1="' + yA.toFixed(1) + '" y2="' + yA.toFixed(1) + '"/>');
    } else {
      const y1 = yOf(1);
      if (y1 >= top && y1 <= bottom) {
        els.push('<line class="ref-lcdm" x1="' + left + '" x2="' + right + '" y1="' + y1.toFixed(1) + '" y2="' + y1.toFixed(1) + '"/>');
      }
      if (yMin < 0) {
        const y0 = yOf(0);
        els.push('<line class="ref-zero" x1="' + left + '" x2="' + right + '" y1="' + y0.toFixed(1) + '" y2="' + y0.toFixed(1) + '"/>');
      }
    }

    // Axis titles strictly inside viewBox.
    const yTitle = isW
      ? t("Equation of state w(a)", "状态方程 w(a)")
      : width < 360
        ? t("Normalized density R(a)", "归一化密度 R(a)")
        : t("Normalized density R(a) = Ω_DE(a)/Ω_DE,0", "归一化密度 R(a) = Ω_DE(a)/Ω_DE,0");
    els.push('<text class="axis-title" x="' + left + '" y="15" text-anchor="start">' + yTitle + '</text>');
    els.push('<text class="axis-title" x="' + ((left + right) / 2).toFixed(1) + '" y="' + (height - 5) +
      '" text-anchor="middle">' + t("Scale factor a (today a = 1)", "尺度因子 a（今日 a = 1）") + '</text>');

    // Pole vertical markers in [aMin, aMax].
    for (const p of summary.poles.all) {
      if (Number.isFinite(p.a) && p.a >= aMin && p.a <= aMax) {
        const px = xOf(p.a);
        els.push('<line class="pole-line" x1="' + px.toFixed(1) + '" x2="' + px.toFixed(1) +
          '" y1="' + top + '" y2="' + bottom + '"/>');
      }
    }

    // Curve segments clipped cleanly to the plot box without truncating steep pole-adjacent branches.
    if (!sample.degenerate) {
      const polyGroup = [];
      const pad = isW ? 3 : Math.max(3, (yMax - yMin) * 0.15);
      const clipLo = yMin - pad;
      const clipHi = yMax + pad;
      const clampVal = v => Math.max(clipLo, Math.min(clipHi, v));
      const clipCross = (a1, v1, a2, v2, bound) => {
        if (!Number.isFinite(v1) || !Number.isFinite(v2) || v2 === v1) return a2;
        const frac = (bound - v1) / (v2 - v1);
        return a1 + Math.max(0, Math.min(1, frac)) * (a2 - a1);
      };
      for (const seg of sample.segments) {
        let current = [];
        let hasVisible = false;
        let prev = null;
        const pushPt = (aVal, yVal) => {
          current.push(xOf(aVal).toFixed(1) + "," + yOf(yVal).toFixed(1));
        };
        const flush = () => {
          if (current.length >= 2 && hasVisible) {
            polyGroup.push('<polyline class="curve" points="' + current.join(" ") + '"/>');
          }
          current = [];
          hasVisible = false;
        };
        for (const pt of seg) {
          const val = isW ? pt.w : pt.R;
          if (Number.isNaN(val)) {
            flush();
            prev = null;
            continue;
          }
          const inClip = Number.isFinite(val) && val >= clipLo && val <= clipHi;
          if (inClip) {
            if (prev !== null && !(Number.isFinite(prev.val) && prev.val >= clipLo && prev.val <= clipHi)) {
              const bound = prev.val > clipHi ? clipHi : clipLo;
              const aEntry = Number.isFinite(prev.val) ? clipCross(prev.a, prev.val, pt.a, val, bound) : prev.a;
              pushPt(aEntry, bound);
            }
            if (val >= yMin && val <= yMax) hasVisible = true;
            pushPt(pt.a, val);
          } else {
            const bound = val > clipHi ? clipHi : clipLo;
            if (prev !== null && Number.isFinite(prev.val) && prev.val >= clipLo && prev.val <= clipHi) {
              const aExit = Number.isFinite(val) ? clipCross(prev.a, prev.val, pt.a, val, bound) : pt.a;
              pushPt(aExit, bound);
              flush();
            } else if (prev !== null && ((prev.val < clipLo && val > clipHi) || (prev.val > clipHi && val < clipLo))) {
              // Continuous segment crosses the entire visible band in a single step.
              const b1 = prev.val < clipLo ? clipLo : clipHi;
              const b2 = val > clipHi ? clipHi : clipLo;
              const a1 = Number.isFinite(prev.val) && Number.isFinite(val) ? clipCross(prev.a, prev.val, pt.a, val, b1) : prev.a;
              const a2 = Number.isFinite(prev.val) && Number.isFinite(val) ? clipCross(prev.a, prev.val, pt.a, val, b2) : pt.a;
              hasVisible = true;
              pushPt(a1, b1);
              pushPt(a2, b2);
              flush();
            } else {
              flush();
            }
          }
          prev = {a: pt.a, val: Number.isFinite(val) ? val : (val > 0 ? Infinity : -Infinity)};
        }
        flush();
      }
      void clampVal;
      els.push('<g clip-path="url(#' + clipId + ')">' + polyGroup.join("") + '</g>');

      // Off-scale branch callout markers for branches still beyond ±50.
      for (const b of offScaleBranches) {
        const px = Math.max(left + 8, Math.min(right - 8, xOf(b.a)));
        const frac = (px - left) / Math.max(1, right - left);
        const anchor = frac < 0.28 ? "start" : frac > 0.72 ? "end" : "middle";
        const tx = anchor === "start" ? Math.max(left + 4, px - 4) : anchor === "end" ? Math.min(right - 4, px + 4) : px;
        const ty = b.side === "below" ? bottom - 7 : top + 14;
        const label = b.side === "below"
          ? t(
              "▼ sampled peak ≈ " + fmt(b.extVal, 2) + (width < 380 ? "" : " (off-scale)"),
              width < 380 ? "▼ 采样峰值 ≈ " + fmt(b.extVal, 2) : "▼ 超界负分支 · 采样峰值 ≈ " + fmt(b.extVal, 2)
            )
          : t(
              "▲ sampled trough ≈ " + fmt(b.extVal, 2) + (width < 380 ? "" : " (off-scale)"),
              width < 380 ? "▲ 采样极小 ≈ " + fmt(b.extVal, 2) : "▲ 超界正分支 · 采样极小 ≈ " + fmt(b.extVal, 2)
            );
        els.push('<text class="offscale-label" data-offscale="' + b.side + '" x="' + tx.toFixed(1) +
          '" y="' + ty.toFixed(1) + '" text-anchor="' + anchor + '">' + label + '</text>');
      }

      // Concise callout when the inner branch around a = 1 is below float64/display resolution.
      if (subResPresent) {
        const subLabel = width < 380
          ? t("a = 1 inner branch < display res.", "a = 1 内分支低于分辨率")
          : t(
              "a = 1 inner branch (Δln a ≈ " + formatSci(subResPresent.widthX, 1) + ") below display res.",
              "a = 1 内分支（Δln a ≈ " + formatSci(subResPresent.widthX, 1) + "）低于显示分辨率"
            );
        els.push('<text class="offscale-label" data-subres="present" x="' + (right - 4).toFixed(1) +
          '" y="' + (top + 14).toFixed(1) + '" text-anchor="end">' + subLabel + '</text>');
      }

      // Present-day marker at a = 1 (gated by the same todayMarkerVisible flag as <desc>).
      if (todayMarkerVisible) {
        const cx = xOf(1).toFixed(1), cy = yOf(todayY).toFixed(1);
        els.push('<circle class="marker-ring" cx="' + cx + '" cy="' + cy + '" r="8"/>');
        els.push('<circle class="marker-dot" cx="' + cx + '" cy="' + cy + '" r="4.2"/>');
      }
    }

    plot.setAttribute("viewBox", "0 0 " + width + " " + height);
    plot.setAttribute("aria-label", "#" + summary.rank + " " + summary.expr + " · " +
      (isW ? "w(a)" : "R(a)") + " · log10(D) = " + fmtLog10D(summary.log10D, summary.atTable2Fit));
    plot.setAttribute("aria-describedby", "plot-desc summary-line");
    plot.innerHTML = els.join("");

    // Legend above SVG.
    const keyItems = isW ? [
      ['#ffd16e', '', '#' + summary.rank + ' w(a)'],
      ['#8ed8be', 'dash', 'w = −1 (ΛCDM)'],
      ['#f7b97e', 'dash', t('w_DE = −1/3 (DE accel)', 'w_DE = −1/3（暗能量加速界）')],
      ['#ff7f62', 'dash', t('Pole', '奇点')]
    ] : [
      ['#ffd16e', '', '#' + summary.rank + ' R(a)'],
      ['#8ed8be', 'dash', 'R = 1 (ΛCDM)'],
      ['#ff8c70', 'dash', t('R = 0 (neg. density below)', 'R = 0（下方负密度）')],
      ['#ff7f62', 'dash', t('Pole', '奇点')]
    ];
    $("chart-key").replaceChildren(...keyItems.map(([color, kind, label]) => {
      const span = document.createElement("span");
      const icon = document.createElement("i");
      icon.className = kind;
      if (kind === "dash") icon.style.color = color;
      else icon.style.background = color;
      span.append(icon, document.createTextNode(label));
      return span;
    }));
  }

  function renderCascadePlot(summary) {
    const width = Math.max(256, Math.round(plot.getBoundingClientRect().width) || 540);
    const rowH = 34;
    const top = 28;
    const left = width < 380 ? 38 : 48;
    const right = width - 42;
    const height = top + cascadeData.stages.length * rowH + 14;
    const maxW = Math.max(40, right - left);
    const els = [];
    const cTitle = width < 360
      ? t("Table 2 fit cascade (fixed D)", "Table 2 拟合级联（固定 D）")
      : t("Table 2 published-fit cascade (fixed at fitted D)", "Table 2 发布拟合筛选级联（固定于拟合 D）");
    const activeStage = cascadeData.stages.find(s => s.id === state.stageId) || cascadeData.stages[5];
    const stageCounts = cascadeData.stages.map(s => s.id + ": " + s.count).join(", ");
    els.push('<desc id="plot-desc">' + escXml(t(
      "Horizontal bar chart of the Table 2 published-fit 5-stage cascade (models passing out of 20): " +
        stageCounts + ". Highlighted selected stage: " + activeStage.id + " (" + activeStage.count + " of 20 passing).",
      "Table 2 发布拟合五级筛选水平条形图（共 20 个模型中通过数）：" +
        stageCounts + "。当前高亮查看阶段：" + activeStage.id + "（20 个中通过 " + activeStage.count + " 个）。"
    )) + '</desc>');
    els.push('<text class="axis-title" x="' + left + '" y="16" text-anchor="start">' + cTitle + '</text>');

    cascadeData.stages.forEach((st, idx) => {
      const y = top + idx * rowH;
      const barW = Math.max(6, (st.count / 20) * maxW);
      const active = st.id === state.stageId;
      els.push('<text class="bar-label" x="' + (left - 7) + '" y="' + (y + 17) + '" text-anchor="end">' + st.id + '</text>');
      els.push('<rect class="bar-bg" x="' + left + '" y="' + (y + 4) + '" width="' + maxW.toFixed(1) + '" height="20" rx="3"/>');
      els.push('<rect class="bar-fill' + (active ? ' active' : '') + '" data-stage="' + st.id + '" x="' + left + '" y="' + (y + 4) +
        '" width="' + barW.toFixed(1) + '" height="20" rx="3"/>');
      els.push('<text class="bar-count" x="' + (right + 8) + '" y="' + (y + 18) + '" text-anchor="start">' + st.count + '</text>');
    });

    plot.setAttribute("viewBox", "0 0 " + width + " " + height);
    plot.setAttribute("aria-label", t(
      "Table 2 published-fit 5-stage background cascade from 20 to 2 models",
      "Table 2 发布拟合五级背景筛选（从 20 个模型到 2 个幸存者）"
    ));
    plot.setAttribute("aria-describedby", "plot-desc summary-line");
    plot.innerHTML = els.join("");
    for (const bar of plot.querySelectorAll("[data-stage]")) {
      bar.addEventListener("click", () => {
        state.stageId = bar.getAttribute("data-stage");
        render(true);
      });
    }

    $("chart-key").replaceChildren(
      ...[['#8ad2ba', t('Table 2 fits passing (of 20)', '表 2 拟合通过数（共 20）')],
          ['#ffd16e', t('Selected stage', '当前查看阶段')]].map(([color, label]) => {
        const span = document.createElement("span");
        const icon = document.createElement("i");
        icon.style.background = color;
        span.append(icon, document.createTextNode(label));
        return span;
      })
    );

    const detail = $("cascade-detail");
    detail.hidden = false;
    if (summary && !summary.atTable2Fit) {
      const dStr = summary.log10D === 0 ? "1" : fmt(summary.D, 4);
      const curOut = formatChecksSummary(summary.checks);
      const t2Row = cascadeData.models.find(r => r.rank === summary.rank);
      const t2Out = formatChecksSummary(t2Row.checks);
      cascadeCustomEl.textContent = t(
        "Custom D = " + dStr + " (#" + summary.rank + "): " + curOut.en +
          " (fixed Table 2 fit at log₁₀D = " + minus(summary.log10DFit.toFixed(3)) + ": " + t2Out.en + ").",
        "自定义 D = " + dStr + "（#" + summary.rank + "）：" + curOut.zh +
          "（固定 Table 2 发布拟合点 log₁₀D = " + minus(summary.log10DFit.toFixed(3)) + "：" + t2Out.zh + "）。"
      );
      cascadeCustomEl.hidden = false;
    } else {
      cascadeCustomEl.textContent = "";
      cascadeCustomEl.hidden = true;
    }

    const st = cascadeData.stages.find(s => s.id === state.stageId) || cascadeData.stages[5];
    // Update existing buttons in place so keyboard focus is never lost on click/Enter.
    for (const [sid, btn] of stageButtons.entries()) {
      btn.setAttribute("aria-pressed", String(sid === st.id));
    }
    cascadeRuleEl.textContent = t(st.labelEn + " — " + st.ruleEn, st.labelZh + " — " + st.ruleZh);

    const survivorSet = new Set(st.survivorRanks);
    const droppedSet = new Set(st.droppedRanks);
    for (const [rank, b] of rankButtons.entries()) {
      const id = "rank-" + rank;
      const isSelected = id === state.id;
      if (survivorSet.has(rank)) {
        b.hidden = false;
        b.classList.remove("dropped");
        b.classList.toggle("selected", isSelected);
        b.textContent = "#" + rank;
        b.removeAttribute("title");
        b.setAttribute("aria-pressed", String(isSelected));
      } else if (droppedSet.has(rank)) {
        b.hidden = false;
        b.classList.add("dropped");
        b.classList.toggle("selected", isSelected);
        b.textContent = "×#" + rank;
        b.title = t("Dropped at " + st.id + " (Table 2 fit)", "表 2 拟合在 " + st.id + " 被排除");
        b.setAttribute("aria-pressed", String(isSelected));
      } else {
        b.hidden = true;
        b.classList.remove("dropped", "selected");
        b.setAttribute("aria-pressed", "false");
      }
    }
  }

  function fmtSampleAInInterval(a, lo, hi, evalFn) {
    const val0 = evalFn(a);
    const accept = (aCand, label) => {
      if (!Number.isFinite(aCand) || !(aCand > lo && aCand < hi)) return null;
      const valCand = evalFn(aCand);
      if (!Number.isFinite(valCand)) return null;
      if (Math.sign(valCand) !== Math.sign(val0)) return null;
      const relErr = Math.abs(valCand - val0) / Math.max(1e-30, Math.abs(val0));
      if (relErr >= 0.01) return null;
      return {label, a: aCand, val: valCand};
    };
    if (Math.abs(a - 0.5) < 1e-12) {
      const res = accept(0.5, "0.5");
      if (res) return res;
    }
    if (Math.abs(a - 0.1) < 1e-12) {
      const res = accept(0.1, "0.1");
      if (res) return res;
    }
    if (a > 0 && a < 1e-3) {
      for (let sig = 2; sig <= 15; sig++) {
        const aCand = Number(a.toExponential(sig));
        const res = accept(aCand, formatSci(a, sig));
        if (res) return res;
      }
    } else if (a !== 1 && Math.abs(a - 1) < 1e-3) {
      const delta = a - 1;
      for (let sig = 2; sig <= 15; sig++) {
        const dCand = Number(Math.abs(delta).toExponential(sig));
        const aCand = delta > 0 ? 1 + dCand : 1 - dCand;
        const label = delta > 0 ? "1 + " + formatSci(delta, sig) : "1 − " + formatSci(-delta, sig);
        const res = accept(aCand, label);
        if (res) return res;
      }
    } else {
      const exp10 = Math.floor(Math.log10(Math.abs(a)));
      const dStart = Math.max(3, 3 - exp10);
      for (let d = dStart; d <= 15; d++) {
        const raw = a.toFixed(d);
        const res = accept(Number(raw), raw);
        if (res) return res;
      }
    }
    return {label: a < 1e-3 ? formatSci(a, 12) : String(a), a, val: val0};
  }

  function fmtIntervalBounds(lo, hi) {
    if (lo > 0 && lo < 1e-3) {
      return [formatSci(lo, 3), hi < 1e-3 ? formatSci(hi, 3) : hi.toFixed(6)];
    }
    const diff = hi - lo;
    const startD = diff > 0 ? Math.min(15, Math.max(6, Math.ceil(-Math.log10(diff)))) : 6;
    for (let d = startD; d <= 15; d++) {
      const sLo = lo.toFixed(d);
      const sHi = hi.toFixed(d);
      if (sLo !== sHi) return [sLo, sHi];
    }
    return [String(lo), String(hi)];
  }

  function diagnosticText(summary) {
    const scopeTagEn = summary.atTable2Fit ? "Table 2 fit" : "Custom D";
    const scopeTagZh = summary.atTable2Fit ? "表 2 拟合点" : "自定义 D";

    if (summary.poles.degenerate) {
      return {
        safe: false,
        text: t(
          "Degenerate normalization f(1; D) = 0 at this D: Eq. (6) cannot fix A at a = 1. Shift log₁₀(D) slightly to inspect neighboring poles.",
          "当前 D 下分母 f(1; D) = 0，式 (6) 无法在今日 a = 1 归一化常数 A。微调 log₁₀(D) 可观察邻近奇点。"
        )
      };
    }

    if (summary.poles.past.length > 0) {
      const past = summary.poles.past;
      const ivs = summary.pastIntervals || [];
      if (past.length === 1 && past[0].multiplicity === 2) {
        const p0 = past[0];
        const cp = summary.matchedCriticalPoint;
        const cpTag = cp ? (cp.token === "crit-hi" ? "D_crit,hi " + cp.label : "D_crit " + cp.label) : "D_crit";
        const allPos = ivs.length > 0 && ivs.every(iv => !iv.negative);
        return {
          safe: false,
          text: t(
            "Double past pole tangency at a₋ = " + fmtPoleA(p0, 4) + " (critical threshold " + cpTag + ")" +
              (allPos ? ": normalized density stays positive on both sides of the double pole." : "."),
            "在临界阈值 " + cpTag + " 处出现过去二重极点相切（a₋ = " + fmtPoleA(p0, 4) + "）" +
              (allPos ? "：极点两侧归一化密度均保持正值。" : "。")
          )
        };
      }
      if (past.length === 1) {
        const p0 = past[0];
        const negIv = ivs.find(iv => iv.negative);
        const zVal = p0.a > 1e-4 ? Math.expm1(-p0.x) : null;
        const zStr = zVal === null ? "" : fmt(zVal, 2);
        const locEn = p0.a > 1e-4
          ? "a₋ = " + fmtPoleA(p0, 4) + " (z = " + zStr + ")"
          : "log₁₀(a₋) = " + minus(p0.log10a.toFixed(2));
        const locZh = p0.a > 1e-4
          ? "a₋ = " + fmtPoleA(p0, 4) + "（z = " + zStr + "）"
          : "log₁₀(a₋) = " + minus(p0.log10a.toFixed(2));
        const evalOpts = {
          exactCritical: Boolean(summary.matchedCriticalPoint),
          criticalToken: summary.matchedCriticalPoint ? summary.matchedCriticalPoint.token : null,
          log10D: summary.log10D
        };
        if (negIv && negIv.lo === 0) {
          const useHalf = 0.5 < p0.a && summary.r05 !== null && summary.r05 < 0;
          const sample = useHalf
            ? {label: "0.5", a: 0.5, val: summary.r05}
            : fmtSampleAInInterval(negIv.aMid, negIv.lo, negIv.hi, aVal => CG.rOfA(summary.id, aVal, summary.D, summary.lnD, evalOpts));
          return {
            safe: false,
            text: t(
              "Past singularity at " + locEn + ": normalized density turns negative for a < a₋ (R(" + sample.label + ") = " + fmt(sample.val, 2) + ").",
              "过去奇点位于 " + locZh + "：在 a < a₋ 区间归一化密度变为负值（R(" + sample.label + ") = " + fmt(sample.val, 2) + "）。"
            )
          };
        }
        return {
          safe: false,
          text: t(
            "Past singularity at " + locEn + " (R(0.5) = " + fmt(summary.r05, 3) + ").",
            "过去奇点位于 " + locZh + "（R(0.5) = " + fmt(summary.r05, 3) + "）。"
          )
        };
      }
      // Multiple past poles: report exact sampled subinterval signs.
      const poleList = fmtDistinctPolesA(past, 6);
      const negIv = ivs.find(iv => iv.negative);
      const belowFirst = ivs.find(iv => iv.lo === 0);
      if (negIv && negIv.lo > 0 && negIv.hi < 1) {
        const evalOpts = {
          exactCritical: Boolean(summary.matchedCriticalPoint),
          criticalToken: summary.matchedCriticalPoint ? summary.matchedCriticalPoint.token : null,
          log10D: summary.log10D
        };
        const evalR = aVal => CG.rOfA(summary.id, aVal, summary.D, summary.lnD, evalOpts);
        const negSample = fmtSampleAInInterval(negIv.aMid, negIv.lo, negIv.hi, evalR);
        const [loStr, hiStr] = fmtIntervalBounds(negIv.lo, negIv.hi);
        const belowSample = (belowFirst && !belowFirst.negative)
          ? fmtSampleAInInterval(belowFirst.aMid, belowFirst.lo, belowFirst.hi, evalR)
          : null;
        const belowNoteEn = belowSample
          ? ", while remaining positive below the first pole (R(" + belowSample.label + ") = " + fmtSigned(belowSample.val, 3) + " > 0)."
          : ".";
        const belowNoteZh = belowSample
          ? "，而在首个奇点下方仍为正（R(" + belowSample.label + ") = " + fmtSigned(belowSample.val, 3) + " > 0）。"
          : "。";
        return {
          safe: false,
          text: t(
            "Two past singularities at a = " + poleList.join(" and ") +
              ": normalized density is negative between the two poles (" + loStr + " < a < " + hiStr +
              ", R(" + negSample.label + ") = " + fmt(negSample.val, 2) + ")" + belowNoteEn,
            "存在两个过去奇点（a = " + poleList.join(" 与 ") +
              "）：归一化密度在两极点之间为负（" + loStr + " < a < " + hiStr +
              "，R(" + negSample.label + ") = " + fmt(negSample.val, 2) + "）" + belowNoteZh
          )
        };
      }
      return {
        safe: false,
        text: t(
          "Multiple past singularities at a = " + poleList.join(", ") + " (R(0.5) = " + fmt(summary.r05, 2) + ").",
          "存在多个过去奇点（a = " + poleList.join("、") + "，R(0.5) = " + fmt(summary.r05, 2) + "）。"
        )
      };
    }

    if (summary.bigRipGyr !== null) {
      return {
        safe: false,
        text: t(
          scopeTagEn + " — phantom exponential blow-up (w∞ = −∞): flat radiation-free Friedmann quadrature reaches a Big Rip in " + summary.bigRipGyr.toFixed(4) + " Gyr.",
          scopeTagZh + " — 幻影指数发散（w∞ = −∞）：平坦无辐射弗里德曼数值积分给出约 " + summary.bigRipGyr.toFixed(4) + " Gyr 后发生大撕裂。"
        )
      };
    }

    if (summary.q0 !== null && summary.q0 >= 0) {
      const qSignEn = summary.q0 > 0 ? fmtSigned(summary.q0, 4) + " > 0" : "0";
      const qSignZh = summary.q0 > 0 ? fmtSigned(summary.q0, 4) + " > 0" : "0";
      if (summary.w0 < -1 / 3) {
        return {
          safe: false,
          text: t(
            "Decelerating today: q₀ = " + qSignEn + " with Ω_m = " + summary.omegaM.toFixed(3) +
              " even though w₀ = " + fmt(summary.w0, 4) + " < −1/3.",
            "今日减速膨胀：在 Ω_m = " + summary.omegaM.toFixed(3) + " 下尽管 w₀ = " + fmt(summary.w0, 4) +
              " < −1/3，总减速因子仍为 q₀ = " + qSignZh + "。"
          )
        };
      }
      const wRel = summary.w0 > -1 / 3 ? "> −1/3" : "= −1/3";
      return {
        safe: false,
        text: t(
          "Decelerating today: q₀ = " + qSignEn + " with Ω_m = " + summary.omegaM.toFixed(3) +
            " because w₀ = " + fmt(summary.w0, 4) + " " + wRel + " (dark energy is non-accelerating at this D).",
          "今日减速膨胀：在 Ω_m = " + summary.omegaM.toFixed(3) + " 下由于 w₀ = " + fmt(summary.w0, 4) + " " + wRel +
            "（当前 D 下暗能量自身不驱动加速），总减速因子为 q₀ = " + qSignZh + "。"
        )
      };
    }

    if (summary.poles.future.length > 0) {
      const future = summary.poles.future;
      const p0 = future[0];
      const dbl = p0.multiplicity === 2;
      const loc = (Number.isFinite(p0.a) && p0.a < 1e4 && p0.a > 1e-4)
        ? "a = " + fmtPoleA(p0, 4)
        : "log₁₀(a) = " + minus(p0.log10a.toFixed(2));
      const cp = summary.matchedCriticalPoint;
      const cpLabel = cp ? (cp.token === "crit-lo" ? "D_crit,lo " + cp.label : "D_crit = " + cp.label) : "D_crit = " + summary.dCritLabel;
      const blockedEn = summary.formalWInfAccel
        ? " Formal w∞ = " + fmtWInf(summary.wInf) + " is blocked by this finite future pole (not a continuous accelerating future)."
        : " Formal w∞ = " + fmtWInf(summary.wInf) + " is blocked by this finite future pole.";
      const blockedZh = summary.formalWInfAccel
        ? " 尽管形式渐近 w∞ = " + fmtWInf(summary.wInf) + " < −1/3，但该有限未来奇点阻断了通往 a → ∞ 的连续加速分支。"
        : " 形式渐近 w∞ = " + fmtWInf(summary.wInf) + " 已被该有限未来奇点阻断。";
      if (dbl) {
        return {
          safe: false,
          text: t(
            "Double future pole tangency at " + loc + " (critical threshold " + cpLabel + ")." + blockedEn,
            "在临界阈值 " + cpLabel + " 处出现未来二重极点相切（" + loc + "）。" + blockedZh
          )
        };
      }
      if (future.length > 1) {
        const futLabels = fmtDistinctPolesA(future, 4);
        return {
          safe: false,
          text: t(
            "Future singularity onset at a = " + futLabels.join(" and ") +
              " (past density on (0, 1] stays positive, R(0.5) = " + fmt(summary.r05, 4) + ")." + blockedEn,
            "未来奇点位于 a = " + futLabels.join(" 与 ") +
              "（过去区间 (0, 1] 密度仍为正，R(0.5) = " + fmt(summary.r05, 4) + "）。" + blockedZh
          )
        };
      }
      return {
        safe: false,
        text: t(
          "Future singularity onset at " + loc + " (past density on (0, 1] stays positive, R(0.5) = " + fmt(summary.r05, 4) + ")." + blockedEn,
          "未来奇点始于 " + loc + "（过去区间 (0, 1] 密度仍为正，R(0.5) = " + fmt(summary.r05, 4) + "）。" + blockedZh
        )
      };
    }

    if (summary.rank === 1 && summary.fMin !== null) {
      return {
        safe: true,
        text: t(
          "Flagship #1 (" + scopeTagEn + "): pole-free at this D with global denominator minimum f_min = " + fmt(summary.fMin, 4) +
            " at a = " + fmt(summary.aMin, 4) + "; future approaches dust (w∞ = 0, failing F3). Minimax gap Δ(w+1) ≈ 0.3603.",
          "第 1 名旗舰（" + scopeTagZh + "）：当前 D 下全局无奇点，分母最小值 f_min = " + fmt(summary.fMin, 4) +
            "（位于 a = " + fmt(summary.aMin, 4) + "）；未来趋于尘埃（w∞ = 0，不满足 F3），极小极大间隙 Δ(w+1) ≈ 0.3603。"
        )
      };
    }

    if (summary.rank === 5 || summary.rank === 11) {
      if (summary.atTable2Fit && summary.checks.F5) {
        return {
          safe: true,
          text: t(
            "Table 2 fit survives all 5 background stages (F1–F5: globally pole-free for every D > 0, finite accelerating future w∞ = " +
              fmtWInf(summary.wInf) + " < −1/3, uniform past w → −1). Caveat: adiabatic c_s² has a pole at " + summary.cs2PoleNote + " (unperturbed in the paper).",
            "表 2 拟合点通过全部五级背景筛选（F1–F5：对任意 D > 0 全局无奇点，未来渐近有限且加速 w∞ = " +
              fmtWInf(summary.wInf) + " < −1/3，过去状态方程可一致逼近 −1）。注：绝热声速 c_s² 在 " + summary.cs2PoleNote + " 有极点（原文关闭微扰）。"
          )
        };
      }
      if (summary.checks.F5) {
        return {
          safe: true,
          text: t(
            "Custom D (Table 2 fit is an F1–F5 survivor): still satisfies F1–F5 at this D (pole-free, q₀ = " +
              fmt(summary.q0, 4) + " < 0, w∞ = " + fmtWInf(summary.wInf) + " < −1/3). Caveat: adiabatic c_s² pole at " + summary.cs2PoleNote + ".",
            "自定义 D（表 2 拟合点为 F1–F5 幸存者）：当前 D 下仍满足 F1–F5（无奇点，q₀ = " +
              fmt(summary.q0, 4) + " < 0，w∞ = " + fmtWInf(summary.wInf) + " < −1/3）。注：绝热声速 c_s² 在 " + summary.cs2PoleNote + " 有极点。"
          )
        };
      }
      if (summary.wInf === -1 / 3) {
        return {
          safe: false,
          text: t(
            "Custom D fails F3 (even though its Table 2 fit survives F1–F5): globally pole-free, but at this D the future asymptote hits the boundary w∞ = −1/3, violating strict F3 (−1 ≤ w∞ < −1/3).",
            "自定义 D 下未通过 F3（尽管其表 2 拟合点通过 F1–F5）：虽然全局无奇点，但当前 D 下未来渐近恰落在边界 w∞ = −1/3，不满足严格判据 F3（−1 ≤ w∞ < −1/3）。"
          )
        };
      }
      const wInfRel = summary.wInf > -1 / 3 ? "> −1/3" : "< −1";
      return {
        safe: false,
        text: t(
          "Custom D fails F3 (even though its Table 2 fit survives F1–F5): globally pole-free, but at this D the future asymptote w∞ = " +
            fmtWInf(summary.wInf) + " " + wInfRel + " violates F3 (−1 ≤ w∞ < −1/3).",
          "自定义 D 下未通过 F3（尽管其表 2 拟合点通过 F1–F5）：虽然全局无奇点，但当前 D 下未来渐近 w∞ = " +
            fmtWInf(summary.wInf) + " " + wInfRel + "，不满足 F3（−1 ≤ w∞ < −1/3）。"
        )
      };
    }

    const f3NoteEn = summary.checks.F3
      ? "finite accelerating future w∞ = " + fmtWInf(summary.wInf) + " < −1/3"
      : "future w∞ = " + fmtWInf(summary.wInf) + " fails F3 (−1 ≤ w∞ < −1/3)";
    const f3NoteZh = summary.checks.F3
      ? "未来渐近有限且加速 w∞ = " + fmtWInf(summary.wInf) + " < −1/3"
      : "未来渐近 w∞ = " + fmtWInf(summary.wInf) + "，不满足 F3（−1 ≤ w∞ < −1/3）";
    return {
      safe: summary.checks.F3,
      text: t(
        scopeTagEn + " — pole-free at this D (R(0.5) = " + fmt(summary.r05, 4) + ", " + f3NoteEn + "). Uniform past w → −1 minimax gap: " + fmtGap(summary) +
          (summary.equivClass ? " · Equivalence class " + summary.equivClass + " (" + CG.EQUIVALENCE_CLASSES[summary.equivClass].canonical + ")." : "."),
        scopeTagZh + " — 当前 D 下无奇点（R(0.5) = " + fmt(summary.r05, 4) + "，" + f3NoteZh + "）。过去状态方程极小极大间隙：" + fmtGap(summary) +
          (summary.equivClass ? " · 等价类 " + summary.equivClass + "（" + CG.EQUIVALENCE_CLASSES[summary.equivClass].canonical + "）。" : "。")
      )
    };
  }

  function render(writeURL = true) {
    const m = CG.getModel(state.id);
    const critOpts = {
      exactCritical: state.exactCritical,
      criticalToken: state.criticalToken,
      exactDegenerate: state.exactDegenerate
    };
    const summary = CG.summarize(state.id, state.log10D, critOpts);
    const hash = CG.formatHash(state.id, state.view, state.log10D, state.stageId, critOpts);
    const path = "cosmogen.html" + hash;
    if (writeURL) history.replaceState(null, "", hash);
    $("language").href = pageURL(path, lang === "en" ? "zh" : "en");
    currentRecord = CG.snapshot(state.id, state.view, state.log10D, lang, state.stageId, cascadeData, critOpts);

    // Sync controls (slider aligned with codec bounds [LOG10_D_MIN, LOG10_D_MAX]).
    modelSelect.value = state.id;
    const clampedSlider = Math.max(CG.LOG10_D_MIN, Math.min(CG.LOG10_D_MAX, state.log10D));
    const needsExactStep = Boolean(summary.matchedCriticalPoint) || !isOnSliderGrid(clampedSlider);
    slider.step = needsExactStep ? "any" : SLIDER_STEP;
    slider.value = needsExactStep ? String(clampedSlider) : clampedSlider.toFixed(3);
    const valStr = fmtLog10D(state.log10D, summary.atTable2Fit);
    let valueText;
    if (summary.matchedCriticalPoint) {
      const cp = summary.matchedCriticalPoint;
      const isDouble = summary.poles.all.some(p => p.multiplicity === 2);
      if (cp.token === "crit-lo" || cp.token === "crit-hi") {
        const cpName = cp.token === "crit-lo" ? "D_crit,lo" : "D_crit,hi";
        valueText = t(
          "log₁₀D = " + valStr + " (exact " + cpName + " double pole)",
          "log₁₀D = " + valStr + "（精确 " + cpName + " 临界双极点）"
        );
      } else {
        valueText = t(
          "log₁₀D = " + valStr + (isDouble
            ? " (exact D_crit double pole)"
            : " (exact D_crit open-boundary threshold: pole onset for D > 1; pole-free at D = 1)"),
          "log₁₀D = " + valStr + (isDouble
            ? "（精确临界双极点）"
            : "（精确临界开边界：D > 1 起出现奇点；D = 1 本身无奇点）")
        );
      }
    } else if (summary.atTable2Fit) {
      valueText = t(
        "log₁₀D = " + valStr + " (Table 2 fit, D = " + fmt(summary.D, 4) + ")",
        "log₁₀D = " + valStr + "（表 2 拟合点，D = " + fmt(summary.D, 4) + "）"
      );
    } else {
      valueText = t(
        "log₁₀D = " + valStr + " (D = " + fmt(summary.D, 4) + ")",
        "log₁₀D = " + valStr + "（D = " + fmt(summary.D, 4) + "）"
      );
    }
    slider.setAttribute("aria-valuetext", valueText);
    slider.style.setProperty("--position", ((clampedSlider - CG.LOG10_D_MIN) / (CG.LOG10_D_MAX - CG.LOG10_D_MIN) * 100).toFixed(1) + "%");
    $("d-readout").textContent = fmtLog10D(state.log10D, summary.atTable2Fit) + "  (D = " + fmt(summary.D, 4) + ")";

    if (summary.atTable2Fit) {
      $("scope-pill").textContent = t("Table 2 fit", "表 2 拟合点");
    } else if (summary.matchedCriticalPoint) {
      const tok = summary.matchedCriticalPoint.token;
      $("scope-pill").textContent = tok === "crit-lo"
        ? t("Critical D_crit,lo", "下临界点 D_crit,lo")
        : tok === "crit-hi"
          ? t("Critical D_crit,hi", "上临界点 D_crit,hi")
          : t("Critical D_crit", "临界点 D_crit");
    } else {
      $("scope-pill").textContent = t("Custom D", "自定义 D");
    }

    if (m.criticalPoints.length === 2) {
      const [cpLo, cpHi] = m.criticalPoints;
      $("d-hint").textContent = t(
        "Table 2 fit: " + minus(m.log10D.toFixed(3)) + " · Critical D_crit,lo " + cpLo.label +
          " (log₁₀ = " + minus(cpLo.log10D.toFixed(3)) + ") & D_crit,hi " + cpHi.label +
          " (log₁₀ = " + minus(cpHi.log10D.toFixed(3)) + ")",
        "表 2 拟合：" + minus(m.log10D.toFixed(3)) + " · 临界下界 D_crit,lo " + cpLo.label +
          "（log₁₀ = " + minus(cpLo.log10D.toFixed(3)) + "）与上界 D_crit,hi " + cpHi.label +
          "（log₁₀ = " + minus(cpHi.log10D.toFixed(3)) + "）"
      );
      snapCritBtn.disabled = false;
      snapCritBtn.textContent = t("Snap D_crit,lo (" + cpLo.label + ")", "吸附下临界 (" + cpLo.label + ")");
      snapCritHiBtn.hidden = false;
      snapCritHiBtn.disabled = false;
      snapCritHiBtn.textContent = t("Snap D_crit,hi (" + cpHi.label + ")", "吸附上临界 (" + cpHi.label + ")");
    } else if (m.criticalPoints.length === 1) {
      const cp = m.criticalPoints[0];
      $("d-hint").textContent = t(
        "Table 2 fit: " + minus(m.log10D.toFixed(3)) + " · Critical D_crit = " + cp.label + " (log₁₀ = " + minus(cp.log10D.toFixed(3)) + ")",
        "表 2 拟合：" + minus(m.log10D.toFixed(3)) + " · 临界 D_crit = " + cp.label + "（log₁₀ = " + minus(cp.log10D.toFixed(3)) + "）"
      );
      snapCritBtn.disabled = false;
      snapCritBtn.textContent = t("Snap to D_crit (" + cp.label + ")", "吸附到 D_crit (" + cp.label + ")");
      snapCritHiBtn.hidden = true;
    } else {
      $("d-hint").textContent = t(
        "Table 2 fit: " + minus(m.log10D.toFixed(3)) + " · Pole-free for every D > 0.",
        "表 2 拟合：" + minus(m.log10D.toFixed(3)) + " · 对任意 D > 0 均无奇点。"
      );
      snapCritBtn.disabled = true;
      snapCritBtn.textContent = t("No D_crit (pole-free)", "无 D_crit（全局无奇点）");
      snapCritHiBtn.hidden = true;
    }

    for (const btn of viewButtons) {
      btn.setAttribute("aria-pressed", String(btn.dataset.view === state.view));
    }
    for (const btn of presetButtons) {
      btn.setAttribute("aria-pressed", String(btn.dataset.preset === state.id));
    }

    // Metrics.
    const w0El = $("m-w0"), q0El = $("m-q0"), winfEl = $("m-winf"), extraEl = $("m-extra");
    w0El.textContent = fmt(summary.w0, 4);
    q0El.textContent = summary.q0 === null ? "—" : fmtSigned(summary.q0, 4);
    q0El.className = summary.q0 !== null && summary.q0 > 0 ? "warn" : "";
    winfEl.textContent = fmtWInfFor(summary);
    winfEl.className = summary.accessibleAccelFuture ? "" : "warn";

    if (summary.bigRipGyr !== null) {
      $("m-extra-label").textContent = t("Big Rip", "大撕裂");
      extraEl.textContent = summary.bigRipGyr.toFixed(2) + " Gyr";
      extraEl.className = "warn";
    } else if (summary.extremumKind === "max" && summary.fMax === 0 && summary.poles.all.some(p => p.multiplicity === 2)) {
      $("m-extra-label").textContent = "f_max";
      extraEl.textContent = "0";
      extraEl.className = "warn";
    } else if ((summary.rank === 1 || summary.rank === 4 || (summary.fMin === 0 && summary.poles.all.some(p => p.multiplicity === 2))) && summary.fMin !== null) {
      $("m-extra-label").textContent = "f_min";
      extraEl.textContent = summary.fMin === 0 ? "0" : fmt(summary.fMin, 4);
      extraEl.className = (summary.fMin <= 0 || summary.poles.all.length > 0) ? "warn" : "good";
    } else {
      $("m-extra-label").textContent = "R(0.5)";
      extraEl.textContent = fmt(summary.r05, 4);
      extraEl.className = summary.r05 !== null && summary.r05 <= 0 ? "warn" : "";
    }

    const diag = diagnosticText(summary);
    const diagBox = $("diag-box");
    diagBox.textContent = diag.text;
    diagBox.classList.toggle("safe", diag.safe);

    // Plot and summary line.
    if (state.view === "cascade") {
      renderCascadePlot(summary);
      if (summary.atTable2Fit) {
        $("summary-line").textContent = t(
          "Selected: #" + m.rank + " · " + m.expr + " · Stage " + state.stageId + " · Table 2 published-fit cascade: 20 → F1:19 → F2:18 → F3:10 → F4:3 → F5:2 (Ranks 5 & 11)",
          "当前选中：#" + m.rank + " · " + m.expr + " · 阶段 " + state.stageId + " · Table 2 发布拟合筛选级联：20 → F1:19 → F2:18 → F3:10 → F4:3 → F5:2（第 5、11 名）"
        );
      } else {
        const dStr = summary.log10D === 0 ? "1" : fmt(summary.D, 4);
        const curOut = formatChecksSummary(summary.checks);
        $("summary-line").textContent = t(
          "Selected: #" + m.rank + " · Custom D = " + dStr + " (" + curOut.en + ") · Stage " + state.stageId + " · Table 2 published-fit cascade (fixed at fitted D): 20 → F1:19 → F2:18 → F3:10 → F4:3 → F5:2",
          "当前选中：#" + m.rank + " · 自定义 D = " + dStr + "（" + curOut.zh + "） · 阶段 " + state.stageId + " · Table 2 发布拟合筛选级联（固定于拟合 D）：20 → F1:19 → F2:18 → F3:10 → F4:3 → F5:2"
        );
      }
    } else {
      $("cascade-detail").hidden = true;
      renderCurvePlot(summary, state.view === "w");
      const scoreTag = summary.atTable2Fit
        ? t("Score ", "表 2 分数 ") + m.score.toFixed(2)
        : t("Table 2 ref. score ", "Table 2 参考分 ") + m.score.toFixed(2);
      $("summary-line").textContent = "#" + m.rank + " · " + m.expr + " · " + scoreTag +
        " · Ω_m = " + m.omegaM.toFixed(3) + " · h = " + m.h.toFixed(3) + " · " + poleLabel(summary);
    }

    // Highlight active row in 20-model table and sync button aria-pressed.
    for (const tr of $("model-rows").children) {
      const active = tr.dataset.id === state.id;
      tr.classList.toggle("active", active);
      const rowBtn = typeof tr.querySelector === "function" ? tr.querySelector(".row-load") : null;
      if (rowBtn) rowBtn.setAttribute("aria-pressed", String(active));
    }

    $("feedback").textContent = "";
    $("manual").hidden = true;
  }

  function restoreFromHash() {
    const parsed = CG.parseHash(location.hash);
    state.id = parsed.id;
    state.view = parsed.view;
    state.log10D = parsed.log10D;
    state.stageId = parsed.stageId;
    state.exactCritical = Boolean(parsed.exactCritical);
    state.criticalToken = parsed.criticalToken || null;
    state.exactDegenerate = Boolean(parsed.exactDegenerate);
    render(false);
  }

  // Event bindings.
  viewButtons.forEach(btn => btn.addEventListener("click", () => {
    state.view = btn.dataset.view;
    render(true);
  }));
  presetButtons.forEach(btn => btn.addEventListener("click", () => {
    const m = CG.getModel(btn.dataset.preset);
    state.id = m.id;
    state.log10D = m.log10D;
    state.exactCritical = false;
    state.criticalToken = null;
    state.exactDegenerate = false;
    if (state.view === "cascade") state.view = "w";
    render(true);
  }));
  modelSelect.addEventListener("change", () => {
    const m = CG.getModel(modelSelect.value);
    state.id = m.id;
    state.log10D = m.log10D;
    state.exactCritical = false;
    state.criticalToken = null;
    state.exactDegenerate = false;
    render(true);
  });
  const restoreSliderStep = () => {
    if (slider.step === "any") slider.step = SLIDER_STEP;
  };
  slider.addEventListener("pointerdown", restoreSliderStep);
  slider.addEventListener("mousedown", restoreSliderStep);
  slider.addEventListener("touchstart", restoreSliderStep, {passive: true});
  slider.addEventListener("keydown", e => {
    if (["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End"].includes(e.key)) {
      restoreSliderStep();
    }
  });
  slider.addEventListener("input", () => {
    state.log10D = Number(slider.value);
    state.exactCritical = false;
    state.criticalToken = null;
    state.exactDegenerate = false;
    render(true);
  });
  $("reset-fit").addEventListener("click", () => {
    state.log10D = CG.getModel(state.id).log10D;
    state.exactCritical = false;
    state.criticalToken = null;
    state.exactDegenerate = false;
    render(true);
  });
  snapCritBtn.addEventListener("click", () => {
    const m = CG.getModel(state.id);
    if (!m.criticalPoints.length) return;
    state.log10D = m.criticalPoints[0].log10D;
    state.exactCritical = true;
    state.criticalToken = m.criticalPoints[0].token;
    state.exactDegenerate = false;
    render(true);
  });
  snapCritHiBtn.addEventListener("click", () => {
    const m = CG.getModel(state.id);
    if (m.criticalPoints.length < 2) return;
    state.log10D = m.criticalPoints[1].log10D;
    state.exactCritical = true;
    state.criticalToken = m.criticalPoints[1].token;
    state.exactDegenerate = false;
    render(true);
  });
  $("reset-all").addEventListener("click", () => {
    state = {id: "rank-1", view: "w", log10D: CG.getModel("rank-1").log10D, stageId: "F5", exactCritical: false, criticalToken: null, exactDegenerate: false};
    render(true);
  });
  $("copy-state").addEventListener("click", async () => {
    const snap = currentRecord;
    try {
      await navigator.clipboard.writeText(snap.experiment);
      if (currentRecord === snap) $("feedback").textContent = t("Experiment link copied.", "已复制实验链接。");
    } catch {
      if (currentRecord !== snap) return;
      const box = $("manual");
      box.value = snap.experiment;
      box.hidden = false;
      box.focus();
      box.select();
    }
  });
  $("save-json").addEventListener("click", () => {
    const link = document.createElement("a");
    link.download = "openscilang-cosmogen-" + state.id + "-" + state.view + ".json";
    link.href = URL.createObjectURL(new Blob([JSON.stringify(currentRecord, null, 2) + "\n"], {type: "application/json"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  });

  slider.min = String(CG.LOG10_D_MIN);
  slider.max = String(CG.LOG10_D_MAX);
  populateSelect();
  buildTable();
  initCascadeDetail();
  $("lab").hidden = false;
  restoreFromHash();
  addEventListener("hashchange", restoreFromHash);
  if (typeof ResizeObserver === "function") {
    new ResizeObserver(() => render(false)).observe(plot);
  }
})();
