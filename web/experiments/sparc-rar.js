(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const M = window.SparcRAR;
  const get = id => document.getElementById(id);

  const rankButtons = [...document.querySelectorAll("[data-rank]")];
  const viewButtons = [...document.querySelectorAll("[data-view]")];
  const presetButtons = [...document.querySelectorAll("[data-preset]")];
  const inputA = get("r2-a");
  const inputB = get("r2-b");
  const inputC = get("r2-c");
  const rank2Inputs = [inputA, inputB, inputC];
  const DEFAULT_RANK2_STRINGS = M.getModel("rank-2").params.map(String);
  const RANK2_LIMIT_VALUES = [
    M.RANK2_PARAM_LIMITS.aMax,
    M.RANK2_PARAM_LIMITS.bMax,
    M.RANK2_PARAM_LIMITS.cMax
  ];
  const baseDescribedBy = new Map(
    rank2Inputs.map(el => [el, el ? el.getAttribute("aria-describedby") : null])
  );
  const copyStateBtn = get("copy-state");
  const saveResultBtn = get("save-result");
  const plot = get("plot");

  function getDefaultInputValue(el, idx) {
    return el && typeof el.defaultValue === "string" ? el.defaultValue : DEFAULT_RANK2_STRINGS[idx];
  }

  function setFieldInvalid(el, invalid) {
    if (!el) return;
    const baseDesc = baseDescribedBy.get(el);
    if (invalid) {
      el.setAttribute("aria-invalid", "true");
      const tokens = baseDesc ? baseDesc.split(/\s+/).filter(Boolean) : [];
      if (!tokens.includes("r2-error")) tokens.push("r2-error");
      el.setAttribute("aria-describedby", tokens.join(" "));
    } else {
      el.removeAttribute("aria-invalid");
      if (baseDesc) {
        el.setAttribute("aria-describedby", baseDesc);
      } else {
        el.removeAttribute("aria-describedby");
      }
    }
  }

  function clearRank2FieldValidity() {
    for (const el of rank2Inputs) setFieldInvalid(el, false);
  }

  let rankId = "rank-1";
  let view = "rar";
  let rank2Params = [...M.getModel("rank-2").params];
  let rank2Preset = "fitted";
  let useCustomRank2 = false;
  let customInputInvalid = false;
  let record = null;
  let comparisonRowRefs = null;

  function setExportDisabled(disabled) {
    customInputInvalid = Boolean(disabled);
    for (const btn of [copyStateBtn, saveResultBtn]) {
      if (!btn) continue;
      btn.disabled = customInputInvalid;
      if (customInputInvalid) {
        btn.setAttribute("aria-disabled", "true");
      } else {
        btn.removeAttribute("aria-disabled");
      }
    }
    if (customInputInvalid) {
      get("feedback").textContent = "";
      get("manual").hidden = true;
    }
  }

  const unitMlsCurve = M.sampleReference("mls-unit", {count: 220});
  const fitMlsCurve = M.sampleReference("mls-fit", {count: 220});

  const minus = s => String(s).replace(/-/g, "−");
  const escapeXml = s => String(s)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
  function fmtNum(v, digits = 4) {
    if (v === null || v === undefined) return "—";
    if (v === Infinity) return "+∞";
    if (v === -Infinity) return "−∞";
    if (v === 0) return "0";
    const abs = Math.abs(v);
    if (abs >= 1e5 || (abs > 0 && abs < 1e-4)) {
      return minus(v.toExponential(2));
    }
    return minus(Number(v.toFixed(digits)));
  }

  function fmtSlope(v) {
    return M.fmtParamExact(v);
  }

  function resetRank2ExplorerState() {
    rank2Params = [...M.getModel("rank-2").params];
    rank2Preset = "fitted";
    useCustomRank2 = false;
    syncRank2Inputs();
  }

  function fmtPower10(exp) {
    const sup = {
      "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
      "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹"
    };
    return "10" + String(exp).split("").map(ch => sup[ch] || ch).join("");
  }

  function buildNiceTicks(lo, hi, narrow) {
    const span = hi - lo;
    const maxTicks = narrow ? 5 : 8;
    const steps = [1, 2, 5, 10, 20, 25, 50, 100];
    let step = 100;
    for (const s of steps) {
      if (span / s <= maxTicks) {
        step = s;
        break;
      }
    }
    const ticks = [];
    const first = Math.ceil(lo / step) * step;
    for (let v = first; v <= hi + 1e-9; v += step) {
      ticks.push(v === 0 ? 0 : v);
    }
    return ticks;
  }

  function makeBadge(text, cls) {
    const span = document.createElement("span");
    span.className = "badge " + cls;
    span.textContent = text;
    return span;
  }

  function currentHash() {
    if (rankId === "rank-2" && useCustomRank2) {
      if (rank2Preset && rank2Preset !== "fitted") {
        return M.formatHash("rank-2", view, rank2Preset);
      }
      return M.formatHash("rank-2", view, rank2Params);
    }
    return M.formatHash(rankId, view);
  }

  function currentCanonicalURL(hash) {
    const base = "https://ephemeral6.github.io/OpenSciLang/" + (lang === "zh" ? "zh/" : "");
    const url = new URL("sparc-rar.html" + hash, base);
    if (lang === "en") url.searchParams.set("lang", "en");
    return url.href;
  }

  function segmentVisibleLength(x0, y0, x1, y1, left, top, right, bottom) {
    let t0 = 0;
    let t1 = 1;
    const dx = x1 - x0;
    const dy = y1 - y0;
    const checks = [
      [-dx, x0 - left],
      [dx, right - x0],
      [-dy, y0 - top],
      [dy, bottom - y0]
    ];
    for (const [p, q] of checks) {
      if (p === 0) {
        if (q < 0) return 0;
      } else {
        const r = q / p;
        if (p < 0) {
          if (r > t1) return 0;
          if (r > t0) t0 = r;
        } else {
          if (r < t0) return 0;
          if (r < t1) t1 = r;
        }
      }
    }
    return Math.hypot((t1 - t0) * dx, (t1 - t0) * dy);
  }

  function buildPath(pts, mapX, mapY, yMin, yMax, valueFn, filterFn, clipRect) {
    const paths = [];
    let d = "";
    let prevInside = false;
    let prevX = 0;
    let prevY = 0;
    let visibleLen = 0;
    for (let i = 0; i < pts.length; i++) {
      const pt = pts[i];
      const val = valueFn(pt);
      const ok = val !== null && Number.isFinite(val) && (!filterFn || filterFn(pt));
      if (!ok) {
        if (d) {
          paths.push(clipRect ? {d, visible: visibleLen >= 0.5, visibleLen} : d);
          d = "";
        }
        prevInside = false;
        visibleLen = 0;
        continue;
      }
      const clamped = Math.max(yMin - 0.15 * (yMax - yMin), Math.min(yMax + 0.15 * (yMax - yMin), val));
      const nx = mapX(Math.log10(pt.x));
      const ny = mapY(clamped);
      const sx = nx.toFixed(2);
      const sy = ny.toFixed(2);
      if (!prevInside) {
        d = "M" + sx + " " + sy;
        prevInside = true;
      } else {
        d += "L" + sx + " " + sy;
        if (clipRect) {
          visibleLen += segmentVisibleLength(prevX, prevY, nx, ny, clipRect.left, clipRect.top, clipRect.right, clipRect.bottom);
        }
      }
      prevX = nx;
      prevY = ny;
    }
    if (d) paths.push(clipRect ? {d, visible: visibleLen >= 0.5, visibleLen} : d);
    return paths;
  }

  function renderChartKey() {
    const custom = rankId === "rank-2" && useCustomRank2;
    const items = [
      ["esr", custom ? t("Custom Rank 2 curve", "自定义 Rank 2 曲线") : t("Selected ESR fit", "当前 ESR 模型")],
      ["mls", t("Unit MLS (g₀ = 1)", "单位 MLS (g₀ = 1)")],
      ["mls-fit", t("Fitted MLS (g₀ = 1.13)", "拟合 MLS (g₀ = 1.13)")],
      ["band", t("SPARC window", "SPARC 观测区")]
    ];
    if (view === "rar" || view === "boost") {
      items.splice(1, 0, ["sub", t("Sub-Newtonian (y < x)", "亚牛顿区 (y < x)")]);
      items.push(["newton", t("Newtonian (y = x)", "牛顿线 (y = x)")]);
    } else {
      items.splice(1, 0, ["sub", t("Negative slope (s < 0)", "负斜率区 (s < 0)")]);
      items.push(["newton", t("Targets s = 0.5, 1", "目标斜率 0.5、1")]);
    }
    get("chart-key").replaceChildren(...items.map(([cls, label]) => {
      const wrap = document.createElement("span");
      wrap.className = "key-item";
      const sw = document.createElement("span");
      sw.className = "swatch " + cls;
      wrap.append(sw, document.createTextNode(label));
      return wrap;
    }));
  }

  function drawPlot() {
    const model = M.getModel(rankId);
    const custom = rankId === "rank-2" && useCustomRank2;
    const r2Info = custom ? M.classifyRank2(rank2Params) : null;
    const segments = custom
      ? M.sampleRank2Curve(rank2Params, {count: 340})
      : M.sampleCurve(rankId, {count: 340});
    const singularity = custom ? r2Info.singularity : model.singularity;
    const poleX = singularity && singularity.type === "pole" && singularity.x !== null &&
      singularity.x >= M.PLOT_DOMAIN.min && singularity.x <= M.PLOT_DOMAIN.max
      ? singularity.x
      : null;

    const width = Math.max(250, Math.round(plot.getBoundingClientRect().width || 480));
    const narrow = width < 380;
    const height = narrow ? 255 : 315;
    const left = narrow ? 46 : 54;
    const right = width - 14;
    const top = 30;
    const bottom = height - 40;

    const logXMin = -3;
    const logXMax = 3;
    const mapX = lx => left + ((lx - logXMin) / (logXMax - logXMin)) * (right - left);

    let yMin, yMax, yTicks, yTickLabel, yTitle, valFn, subFn;
    if (view === "rar") {
      valFn = pt => (pt.y > 0 && Number.isFinite(pt.y)) ? Math.log10(pt.y) : null;
      subFn = pt => pt.y > 0 && Number.isFinite(pt.y) && pt.y < pt.x;
      let minLogY = Infinity;
      let maxLogY = -Infinity;
      let finiteCount = 0;
      let defaultInsideCount = 0;
      for (const seg of segments) {
        for (const pt of seg) {
          const ly = valFn(pt);
          if (ly !== null) {
            if (poleX !== null && Math.abs(pt.x - poleX) < 1e-2 * poleX) continue;
            finiteCount++;
            if (ly < minLogY) minLogY = ly;
            if (ly > maxLogY) maxLogY = ly;
            if (ly >= -3 && ly <= 4) defaultInsideCount++;
          }
        }
      }
      yMin = ((!custom && rankId === "rank-8") || minLogY < -2) ? -3 : -2;
      yMax = 4;
      if (custom && finiteCount > 0) {
        if (defaultInsideCount === 0 && minLogY > yMax) {
          yMax = (maxLogY - minLogY <= 12)
            ? Math.ceil(maxLogY + 0.3)
            : Math.ceil(minLogY + 2.3);
        } else if (maxLogY > yMax && maxLogY <= 12 && defaultInsideCount < 0.5 * finiteCount) {
          yMax = Math.ceil(maxLogY + 0.3);
        }
      }
      if (yMax > 4) {
        yTicks = buildNiceTicks(yMin, yMax, narrow);
      } else {
        yTicks = yMin === -3
          ? (narrow ? [-3, -1, 1, 3] : [-3, -2, -1, 0, 1, 2, 3, 4])
          : (narrow ? [-2, 0, 2, 4] : [-2, -1, 0, 1, 2, 3, 4]);
      }
      yTickLabel = v => fmtPower10(v);
      yTitle = narrow
        ? t("y = g_obs / 10⁻¹⁰", "y = g_obs / 10⁻¹⁰")
        : t("g_obs  (10⁻¹⁰ m s⁻²)", "观测加速度 y（10⁻¹⁰ m s⁻²）");
    } else if (view === "boost") {
      valFn = pt => (pt.boost > 0 && Number.isFinite(pt.boost)) ? Math.log10(pt.boost) : null;
      subFn = pt => pt.boost > 0 && Number.isFinite(pt.boost) && pt.boost < 1;
      yMin = -1.5;
      yMax = 2.5;
      if (custom) {
        let minLogB = Infinity;
        let maxLogB = -Infinity;
        let finiteCount = 0;
        let defaultInsideCount = 0;
        for (const seg of segments) {
          for (const pt of seg) {
            const lb = valFn(pt);
            if (lb !== null) {
              if (poleX !== null && Math.abs(pt.x - poleX) < 1e-2 * poleX) continue;
              finiteCount++;
              if (lb < minLogB) minLogB = lb;
              if (lb > maxLogB) maxLogB = lb;
              if (lb >= yMin && lb <= yMax) defaultInsideCount++;
            }
          }
        }
        if (finiteCount > 0) {
          if (defaultInsideCount === 0 && minLogB > yMax) {
            yMax = (maxLogB - minLogB <= 12)
              ? Math.ceil(maxLogB + 0.3)
              : Math.ceil(minLogB + 2.3);
          } else if (maxLogB > yMax && maxLogB <= 12 && defaultInsideCount < 0.5 * finiteCount) {
            yMax = Math.ceil(maxLogB + 0.3);
          }
        }
      }
      yTicks = yMax > 2.5
        ? buildNiceTicks(-1, yMax, narrow)
        : [-1, 0, 1, 2];
      yTickLabel = v => fmtPower10(v);
      yTitle = narrow
        ? t("Boost y / x", "增强比 y / x")
        : t("Boost  y / x  =  g_obs / g_bar", "增强比 y/x = g_obs / g_bar");
    } else {
      valFn = pt => (pt.slope !== null && Number.isFinite(pt.slope)) ? pt.slope : null;
      const suppressUncertainNegSlope = Boolean(
        custom && r2Info.derivExtremum && r2Info.derivExtremum.dySignUncertain &&
        !r2Info.hasAnalyticalNegSlopeCusp && !r2Info.hasAnalyticalNegSlopePole &&
        r2Info.lowXRegime !== "zero-cancellation-pole"
      );
      subFn = pt => !suppressUncertainNegSlope && pt.slope !== null && Number.isFinite(pt.slope) && pt.slope < 0;
      yMin = -2;
      yMax = 2.5;
      let maxNegSlope = -Infinity;
      let minSlope = Infinity;
      let maxSlope = -Infinity;
      let finiteCount = 0;
      let defaultInsideCount = 0;
      for (const seg of segments) {
        for (const pt of seg) {
          const sv = valFn(pt);
          if (sv !== null) {
            finiteCount++;
            if (sv < minSlope) minSlope = sv;
            if (sv > maxSlope) maxSlope = sv;
            if (sv < 0 && sv > maxNegSlope) maxNegSlope = sv;
            if (sv >= yMin && sv <= yMax) defaultInsideCount++;
          }
        }
      }
      if ((!custom && rankId === "rank-9") || (maxNegSlope > -Infinity && maxNegSlope < -1.8)) {
        yMin = Math.max(-6, Math.min(-4, Math.floor(maxNegSlope) - 1));
      }
      if (custom && finiteCount > 0 && defaultInsideCount === 0) {
        if (minSlope > yMax) {
          yMax = (maxSlope - minSlope <= 20) ? Math.ceil(maxSlope + 0.5) : Math.ceil(minSlope + 4);
        } else if (maxSlope < yMin) {
          yMin = (maxSlope - minSlope <= 20) ? Math.floor(minSlope - 0.5) : Math.floor(maxSlope - 4);
        }
      }
      if (yMax > 2.5 || yMin < -6) {
        yTicks = buildNiceTicks(yMin, yMax, narrow);
      } else if (yMin <= -4) {
        yTicks = narrow
          ? [yMin, -2, 0, 1, 2]
          : (yMin === -4 ? [-4, -3, -2, -1, 0, 0.5, 1, 2] : [yMin, -4, -2, -1, 0, 0.5, 1, 2]);
      } else {
        yTicks = narrow ? [-2, -1, 0, 1, 2] : [-2, -1, 0, 0.5, 1, 2];
      }
      yTickLabel = v => minus(v);
      yTitle = narrow
        ? t("Log slope s(x)", "对数斜率 s(x)")
        : t("Log slope  s(x) = d ln y / d ln x", "对数斜率 s(x) = d ln y / d ln x");
    }

    const mapY = yv => bottom - ((yv - yMin) / (yMax - yMin)) * (bottom - top);
    const xTicks = narrow ? [-3, -1, 1, 3] : [-3, -2, -1, 0, 1, 2, 3];

    const els = [];
    els.push('<defs><clipPath id="sparc-clip"><rect x="' + left + '" y="' + top +
      '" width="' + (right - left) + '" height="' + (bottom - top) + '"/></clipPath></defs>');

    // SPARC shaded band [0.00832, 65.4]
    const bx1 = mapX(Math.log10(M.SPARC_RANGE.min));
    const bx2 = mapX(Math.log10(M.SPARC_RANGE.max));
    els.push('<rect class="sparc-band" x="' + bx1.toFixed(2) + '" y="' + top +
      '" width="' + (bx2 - bx1).toFixed(2) + '" height="' + (bottom - top) + '"/>');

    // Danger shading for sub-Newtonian (boost < 1) or negative slope (s < 0)
    if (view === "boost") {
      const yOne = mapY(0);
      els.push('<rect class="danger-band" x="' + left + '" y="' + yOne.toFixed(2) +
        '" width="' + (right - left) + '" height="' + (bottom - yOne).toFixed(2) + '"/>');
    } else if (view === "slope") {
      const yZero = mapY(0);
      els.push('<rect class="danger-band" x="' + left + '" y="' + yZero.toFixed(2) +
        '" width="' + (right - left) + '" height="' + (bottom - yZero).toFixed(2) + '"/>');
    }

    // Horizontal grid & ticks
    for (const tv of yTicks) {
      const py = mapY(tv);
      els.push('<line class="grid" x1="' + left + '" x2="' + right + '" y1="' + py.toFixed(2) + '" y2="' + py.toFixed(2) + '"/>');
      els.push('<text x="' + (left - 6) + '" y="' + (py + 4).toFixed(2) + '" text-anchor="end">' + yTickLabel(tv) + '</text>');
    }

    // Vertical grid & ticks
    for (const tx of xTicks) {
      const px = mapX(tx);
      els.push('<line class="grid" x1="' + px.toFixed(2) + '" x2="' + px.toFixed(2) + '" y1="' + top + '" y2="' + bottom + '"/>');
      els.push('<text x="' + px.toFixed(2) + '" y="' + (bottom + 16) + '" text-anchor="middle">' + fmtPower10(tx) + '</text>');
    }

    // Axis titles (kept strictly inside viewBox, clear of all tick labels)
    els.push('<text class="axis-title" x="' + left + '" y="14" text-anchor="start">' + yTitle + '</text>');
    els.push('<text x="' + ((left + right) / 2).toFixed(2) + '" y="' + (height - 4) + '" text-anchor="middle">' +
      (narrow
        ? "x = g_bar / 10⁻¹⁰ m s⁻²"
        : t("Baryonic acceleration x = g_bar / 10⁻¹⁰ m s⁻²", "重子加速度 x = g_bar / 10⁻¹⁰ m s⁻²")) + '</text>');

    // Clipped plot curves
    const clipped = [];
    if (view === "rar") {
      // 1:1 Newtonian line y = x (log10 y = log10 x)
      const diagStart = Math.max(logXMin, yMin);
      clipped.push('<line class="ref-line" x1="' + mapX(diagStart).toFixed(2) + '" y1="' + mapY(diagStart).toFixed(2) +
        '" x2="' + mapX(3).toFixed(2) + '" y2="' + mapY(3).toFixed(2) + '"/>');
    } else if (view === "boost") {
      const yOne = mapY(0).toFixed(2);
      clipped.push('<line class="ref-line" x1="' + left + '" x2="' + right + '" y1="' + yOne + '" y2="' + yOne + '"/>');
    } else {
      const yHalf = mapY(0.5).toFixed(2);
      const yOne = mapY(1).toFixed(2);
      const yZero = mapY(0).toFixed(2);
      clipped.push('<line class="target-line" x1="' + left + '" x2="' + right + '" y1="' + yHalf + '" y2="' + yHalf + '"/>');
      clipped.push('<line class="ref-line" x1="' + left + '" x2="' + right + '" y1="' + yOne + '" y2="' + yOne + '"/>');
      clipped.push('<line class="zero-line" x1="' + left + '" x2="' + right + '" y1="' + yZero + '" y2="' + yZero + '"/>');
    }

    // MLS reference curves (draw fitted MLS after unit MLS so dashed stroke stays unobstructed, both beneath ESR)
    for (const d of buildPath(unitMlsCurve, mapX, mapY, yMin, yMax, valFn, null)) {
      clipped.push('<path class="curve-mls" d="' + d + '"/>');
    }
    for (const d of buildPath(fitMlsCurve, mapX, mapY, yMin, yMax, valFn, null)) {
      clipped.push('<path class="curve-mls-fit" d="' + d + '"/>');
    }

    // Active ESR curve segments (base + red dashed sub-Newtonian / negative-slope overlay)
    const clipRect = {left, top, right, bottom};
    const hasAnalyticalNegSlopeCusp = view === "slope" &&
      Boolean(
        (custom ? r2Info.hasAnalyticalNegSlopeCusp : singularity && singularity.type === "cusp") &&
        singularity && singularity.x !== null &&
        singularity.x > M.PLOT_DOMAIN.min && singularity.x <= M.PLOT_DOMAIN.max
      );
    const hasAnalyticalNegSlopePole = view === "slope" &&
      Boolean(
        (custom ? r2Info.hasAnalyticalNegSlopePole : singularity && singularity.type === "pole") &&
        singularity && singularity.x !== null &&
        singularity.x >= M.PLOT_DOMAIN.min && singularity.x < M.PLOT_DOMAIN.max
      );
    const minSubVisibleLen = (hasAnalyticalNegSlopeCusp || hasAnalyticalNegSlopePole) ? 6 : 0.5;
    let hasMathRedRegion = false;
    let hasVisibleRedOverlay = false;
    let hasVisibleCurvePoint = false;
    let maxRedVal = -Infinity;
    let minRedVal = Infinity;
    if (custom && view === "slope" && r2Info.derivExtremum && r2Info.derivExtremum.negativeSlope &&
        r2Info.derivExtremum.x >= M.PLOT_DOMAIN.min && r2Info.derivExtremum.x <= M.PLOT_DOMAIN.max) {
      const starSlope = r2Info.derivExtremum.slope;
      if (starSlope !== null && Number.isFinite(starSlope) && starSlope < 0) {
        hasMathRedRegion = true;
        if (starSlope > maxRedVal) maxRedVal = starSlope;
        if (starSlope < minRedVal) minRedVal = starSlope;
      }
    }
    for (const seg of segments) {
      for (const pt of seg) {
        const v = valFn(pt);
        if (v !== null && Number.isFinite(v)) {
          if (v >= yMin && v <= yMax) hasVisibleCurvePoint = true;
          if (subFn(pt)) {
            hasMathRedRegion = true;
            if (v > maxRedVal) maxRedVal = v;
            if (v < minRedVal) minRedVal = v;
          }
        }
      }
      const plotSeg = (poleX !== null && (view === "rar" || view === "boost") && seg.length > 0)
        ? (() => {
            const ceilingVal = Math.pow(10, yMax + 0.15 * (yMax - yMin));
            let out = seg;
            const first = seg[0];
            const last = seg[seg.length - 1];
            const firstV = valFn(first);
            const lastV = valFn(last);
            if (first.x > poleX && first.x - poleX <= 1e-12 * poleX && firstV !== null && firstV <= yMax) {
              out = [{...first, y: ceilingVal, boost: ceilingVal}, ...out];
            }
            if (last.x < poleX && poleX - last.x <= 1e-12 * poleX && lastV !== null && lastV <= yMax) {
              out = [...out, {...last, y: ceilingVal, boost: ceilingVal}];
            }
            return out;
          })()
        : seg;
      for (const d of buildPath(plotSeg, mapX, mapY, yMin, yMax, valFn, null)) {
        clipped.push('<path class="curve-esr" d="' + d + '"/>');
      }
      for (const entry of buildPath(seg, mapX, mapY, yMin, yMax, valFn, subFn, clipRect)) {
        if (entry.visible && entry.visibleLen >= minSubVisibleLen) {
          hasVisibleRedOverlay = true;
          clipped.push('<path class="curve-sub" stroke-dasharray="6 3" d="' + entry.d + '"/>');
        }
      }
    }

    // Singularity vertical marker (cusp or pole)
    if (singularity && singularity.x !== null && singularity.x >= M.PLOT_DOMAIN.min && singularity.x <= M.PLOT_DOMAIN.max) {
      const sx = mapX(Math.log10(singularity.x));
      const sxStr = singularity.x.toFixed(6);
      const singTitle = M.singularityLabel(singularity.type, lang) + " x" + M.eqOrApprox(singularity.x, sxStr, singularity.xIsExact) + sxStr;
      clipped.push('<line class="sing-line" x1="' + sx.toFixed(2) + '" x2="' + sx.toFixed(2) +
        '" y1="' + top + '" y2="' + bottom + '"/>');
      if (singularity.type !== "pole") {
        const pt = custom
          ? M.evaluateRank2(singularity.x, rank2Params, {atAnalyticalSingularity: true})
          : M.evaluateModel(rankId, singularity.x, {atAnalyticalSingularity: true});
        const yv = valFn(pt);
        if (yv !== null && Number.isFinite(yv) && yv >= yMin && yv <= yMax) {
          clipped.push('<circle class="sing-dot" cx="' + sx.toFixed(2) + '" cy="' + mapY(yv).toFixed(2) +
            '" r="4.5"><title>' + escapeXml(singTitle) + '</title></circle>');
        }
      }
    }

    // Global derivative minimum marker on slope view for Ranks 7 & 10
    if (!custom && view === "slope" && model.derivativeMin) {
      const mx = model.derivativeMin.x;
      const ev = M.evaluateModel(rankId, mx);
      if (ev.slope !== null && ev.slope >= yMin && ev.slope <= yMax) {
        const minTitle = t(
          "min y′ ≈ " + model.derivativeMin.dy.toFixed(6) + " at x ≈ " + mx.toFixed(6),
          "最小导数 y′ ≈ " + model.derivativeMin.dy.toFixed(6) + "（x ≈ " + mx.toFixed(6) + "）"
        );
        clipped.push('<circle class="min-dot" cx="' + mapX(Math.log10(mx)).toFixed(2) +
          '" cy="' + mapY(ev.slope).toFixed(2) + '" r="4.5"><title>' + escapeXml(minTitle) + '</title></circle>');
      }
    }

    els.push('<g clip-path="url(#sparc-clip)">' + clipped.join("") + '</g>');

    // Caption readout below SVG (view-aware and driven by classifyRank2 when custom)
    const caption = get("plot-caption");
    const inRangeNegSample = minRedVal >= yMin ? minRedVal : maxRedVal;
    const inRangeNegLabel = minRedVal >= yMin
      ? t("min s ≈ " + fmtNum(inRangeNegSample), "最小 s ≈ " + fmtNum(inRangeNegSample))
      : ("s ≈ " + fmtNum(inRangeNegSample));
    if (custom) {
      const baseCaption = M.describeRank2(r2Info, lang).caption;
      const cuspXStr = hasAnalyticalNegSlopeCusp ? singularity.x.toFixed(6) : "";
      const cuspXOp = hasAnalyticalNegSlopeCusp ? M.eqOrApprox(singularity.x, cuspXStr, singularity.xIsExact) : "";
      const poleXStr = hasAnalyticalNegSlopePole ? singularity.x.toFixed(6) : "";
      const poleXOp = hasAnalyticalNegSlopePole ? M.eqOrApprox(singularity.x, poleXStr, singularity.xIsExact) : "";
      const slopeSuffix = view === "slope"
        ? (hasVisibleRedOverlay
            ? t(" Red marks negative slope (s < 0, y′ < 0).", "红色线段标出负斜率区（s < 0，即 y′ < 0）。")
            : (hasMathRedRegion && maxRedVal < yMin
                ? t(
                    " Negative-slope region (s < 0, y′ < 0) lies off-scale below the plotted y-axis floor (" + minus(yMin) + ").",
                    "负斜率区（s < 0，即 y′ < 0）位于当前纵轴下界（" + minus(yMin) + "）之外，未在图中显示。"
                  )
                : (hasAnalyticalNegSlopeCusp
                    ? t(
                        " Analytical negative-slope branch (s → −∞, y′ → −∞) occurs immediately left of the cusp x" +
                          cuspXOp + cuspXStr + " within a neighborhood narrower than plot/floating-point resolution.",
                        "紧邻尖点 x" + cuspXOp + cuspXStr +
                          " 左侧存在解析负斜率分支（s → −∞，y′ → −∞），但其区间窄于绘图或浮点采样分辨率，未在图中绘出红色线段。"
                      )
                    : (hasAnalyticalNegSlopePole
                        ? t(
                            " Analytical negative-slope branch (s → −∞, y′ → −∞) occurs immediately right of the pole x" +
                              poleXOp + poleXStr + " within a neighborhood narrower than plot/floating-point resolution.",
                            "紧邻极点 x" + poleXOp + poleXStr +
                              " 右侧存在解析负斜率分支（s → −∞，y′ → −∞），但其区间窄于绘图或浮点采样分辨率，未在图中绘出红色线段。"
                          )
                        : (hasMathRedRegion
                            ? t(
                                " A small negative-slope region (s < 0, y′ < 0; " + inRangeNegLabel + ") lies inside the plotted y-axis range but is too shallow or narrow to resolve visually at this plot scale.",
                                "当前纵轴范围内存在微小的负斜率区（s < 0，即 y′ < 0；" + inRangeNegLabel + "），但因幅度过浅或区间过窄，在当前绘图尺度下无法清晰分辨。"
                              )
                            : "")))))
        : "";
      caption.textContent = baseCaption + slopeSuffix;
    } else if (rankId === "rank-9") {
      const poleStr = model.singularity.x.toFixed(4);
      const asymStr = model.asymptoteHigh.toFixed(2);
      const [subLo, subHi] = model.subNewtonianIntervals[0];
      const highCross = model.subNewtonianIntervals[1][0];
      const subBandStr = "(" + subLo.toFixed(2) + ", " + subHi.toFixed(2) + ")";
      const highCrossStr = highCross.toFixed(2);
      caption.textContent = view === "slope"
        ? t(
            "Infinite pole at x ≈ " + poleStr + "; red highlights negative slope (s < 0, y′ < 0) above the pole as y decreases toward " + asymStr + ".",
            "在 x ≈ " + poleStr + " 处有无穷极点；极点右侧曲线单调下降趋近 " + asymStr + "，红色线段标出负斜率区（s < 0，即 y′ < 0）。"
          )
        : t(
            "Infinite pole at x ≈ " + poleStr + "; approaches y(+∞) ≈ " + asymStr + " from above. Red highlights sub-Newtonian regions (y < x) on " + subBandStr + " and x > " + highCrossStr + ".",
            "在 x ≈ " + poleStr + " 处有无穷极点；随后从上方趋近常数 " + asymStr + "，红色线段标出 " + subBandStr + " 及 x > " + highCrossStr + " 处的亚牛顿区（y < x）。"
          );
    } else if (model.derivativeMin) {
      const bound = rankId === "rank-7" ? "0.8903" : "0.9689";
      caption.textContent = t(
        "Globally strictly monotone: min y′ ≈ " + model.derivativeMin.dy.toFixed(6) +
          " (> " + bound + ") at x ≈ " + model.derivativeMin.x.toFixed(6) +
          "; s₋ = " + fmtSlope(model.fittedLimits.sMinus) + " (≠ 0.5).",
        "全局严格单调：在 x ≈ " + model.derivativeMin.x.toFixed(6) + " 处取得最小导数 y′ ≈ " +
          model.derivativeMin.dy.toFixed(6) + "（y′ > " + bound + "）；低端斜率 s₋ = " +
          fmtSlope(model.fittedLimits.sMinus) + "（≠ 0.5）。"
      );
    } else if (model.singularity.x !== null) {
      const sLbl = M.singularityLabel(model.singularity.type, lang);
      const singXStr = model.singularity.x.toFixed(6);
      const singXOp = M.eqOrApprox(model.singularity.x, singXStr, model.singularity.xIsExact);
      const y0Str = model.fittedLimits.y0.toFixed(4);
      const y0Op = M.eqOrApprox(model.fittedLimits.y0, y0Str);
      const regionText = view === "slope"
        ? (hasVisibleRedOverlay
            ? t("; negative-slope region (s < 0, y′ < 0) highlighted in red.", "；红色线段标出负斜率区（s < 0，即 y′ < 0）。")
            : (hasMathRedRegion && maxRedVal < yMin
                ? t("; negative-slope region (s < 0, y′ < 0) lies off-scale below y = " + minus(yMin) + ".", "；负斜率区（s < 0，即 y′ < 0）位于纵轴下界 y = " + minus(yMin) + " 之外。")
                : (hasAnalyticalNegSlopeCusp
                    ? t("; analytical negative-slope branch (s → −∞, y′ → −∞) occurs immediately left of the cusp within a neighborhood narrower than plot/floating-point resolution.", "；紧邻尖点左侧存在解析负斜率分支（s → −∞，y′ → −∞），但其区间窄于绘图或浮点采样分辨率。")
                    : (hasAnalyticalNegSlopePole
                        ? t("; analytical negative-slope branch (s → −∞, y′ → −∞) occurs immediately right of the pole within a neighborhood narrower than plot/floating-point resolution.", "；紧邻极点右侧存在解析负斜率分支（s → −∞，y′ → −∞），但其区间窄于绘图或浮点采样分辨率。")
                        : (hasMathRedRegion
                            ? t("; a small negative-slope region (s < 0, y′ < 0; " + inRangeNegLabel + ") lies inside the plotted y-axis range but is too shallow or narrow to resolve visually at this plot scale.", "；当前纵轴范围内存在微小的负斜率区（s < 0，即 y′ < 0；" + inRangeNegLabel + "），但因幅度过浅或区间过窄，在当前绘图尺度下无法清晰分辨。")
                            : t("; positive slope across plotted range.", "；绘图区间内斜率为正。"))))))
        : (model.subNewtonianIntervals.length
            ? t("; sub-Newtonian region (y < x) highlighted in red.", "；红色线段标出 y < x 亚牛顿区。")
            : t("; stays super-Newtonian (y ≥ x) globally.", "；全程保持 y ≥ x。"));
      caption.textContent = t(
        "Vertical " + sLbl + " at x" + singXOp + singXStr +
          (model.fittedLimits.y0 > 0 ? " with zero-baryon floor y(0⁺)" + y0Op + y0Str : "") + regionText,
        "竖直" + sLbl + "位于 x" + singXOp + singXStr +
          (model.fittedLimits.y0 > 0 ? "，且存在零重子加速度下的非零极限 y(0⁺)" + y0Op + y0Str : "") + regionText
      );
    } else {
      caption.textContent = "";
    }

    const offScaleNotice = !hasVisibleCurvePoint
      ? (custom && r2Info.degenerate
          ? t(
              "Curve off-scale / undefined: singular (y = +∞) everywhere on x > 0.",
              "曲线超出绘图范围或无定义：在全部 x > 0 上处处奇异（y = +∞）。"
            )
          : t(
              "Curve off-scale in current view: all sampled values lie outside the plotted float64 range.",
              "曲线在当前视图中超出范围：全部采样点均落在可绘制的 float64 范围之外。"
            ))
      : "";

    const banner = get("custom-banner");
    if (custom) {
      const baseBanner = t(
        "Plotting custom Rank 2 parameters: θ = (" + rank2Params.map(M.fmtParamExact).join(", ") + ")",
        "当前绘制自定义排名 2 参数：θ = (" + rank2Params.map(M.fmtParamExact).join(", ") + ")"
      );
      banner.hidden = false;
      banner.textContent = offScaleNotice ? baseBanner + " · " + offScaleNotice : baseBanner;
    } else if (offScaleNotice) {
      banner.hidden = false;
      banner.textContent = offScaleNotice;
    } else {
      banner.hidden = true;
      banner.textContent = "";
    }

    const viewLabel = view === "rar"
      ? t("log-log RAR view", "对数 RAR 视图")
      : view === "boost"
        ? t("boost ratio y/x view", "增强比 y/x 视图")
        : t("logarithmic slope s(x) view", "对数斜率 s(x) 视图");
    const y0CustomEq = custom ? M.formatEqBounded("y(0⁺)", r2Info.y0, r2Info.y0Status, 4, lang, r2Info.y0IsExact) : "";
    const y0FittedEq = M.formatEqBounded("y(0⁺)", model.fittedLimits.y0, "exact", 4, lang);
    const curveDesc = custom
      ? t(
          "Custom Rank 2 curve with θ = (" + rank2Params.map(M.fmtParamExact).join(", ") +
            "), " + y0CustomEq + ", s₋ = " + fmtSlope(r2Info.actualSMinus) +
            ", s₊ = " + fmtSlope(r2Info.actualSPlus),
          "自定义排名 2 曲线，参数 θ = (" + rank2Params.map(M.fmtParamExact).join(", ") +
            ")，" + y0CustomEq + "，s₋ = " + fmtSlope(r2Info.actualSMinus) +
            "，s₊ = " + fmtSlope(r2Info.actualSPlus)
        )
      : t(
          "Table 1 Rank " + model.rank + " (" + model.formula + "), " +
            y0FittedEq + ", s₋ = " + fmtSlope(model.fittedLimits.sMinus) +
            ", s₊ = " + fmtSlope(model.fittedLimits.sPlus),
          "表 1 排名 " + model.rank + "（" + model.formula + "），" +
            y0FittedEq + "，s₋ = " + fmtSlope(model.fittedLimits.sMinus) +
            "，s₊ = " + fmtSlope(model.fittedLimits.sPlus)
        );
    const plotDesc = t(
      viewLabel + ": " + curveDesc +
        ", compared against Unit MLS (g₀ = 1) and Fitted MLS (g₀ = 1.13) over x ∈ [10⁻³, 10³]." +
        (offScaleNotice ? " " + offScaleNotice : ""),
      viewLabel + "：" + curveDesc +
        "，在 x ∈ [10⁻³, 10³] 上与单位 MLS (g₀ = 1) 及拟合 MLS (g₀ = 1.13) 对照。" +
        (offScaleNotice ? " " + offScaleNotice : "")
    );
    els.unshift('<desc id="plot-desc">' + escapeXml(plotDesc) + '</desc>');

    plot.setAttribute("viewBox", "0 0 " + width + " " + height);
    plot.setAttribute("aria-labelledby", "plot-heading");
    plot.setAttribute("aria-describedby", "plot-desc plot-caption");
    plot.removeAttribute("aria-label");
    plot.innerHTML = els.join("");
  }

  function renderRank2Explorer() {
    const info = M.classifyRank2(rank2Params);
    for (const btn of presetButtons) {
      btn.setAttribute("aria-pressed", String(btn.dataset.preset === rank2Preset));
    }
    const blowEl = get("r2-blowup");
    blowEl.textContent = info.degenerate
      ? t("Singular everywhere", "处处奇异")
      : info.blowsUp ? t("Yes (s₊ = +∞)", "是（s₊ = +∞）") : t("No (s₊ = 1)", "否（s₊ = 1）");
    blowEl.className = info.blowsUp || info.degenerate ? "refuted" : "ok";

    get("r2-clnb").textContent = info.cLnB === null
      ? "—"
      : info.cLnBStatus === "underflow"
        ? (info.cLnBSign > 0
            ? t("> 0 (float64 underflow)", "> 0（float64 下溢）")
            : t("< 0 (float64 underflow)", "< 0（float64 下溢）"))
        : fmtNum(info.cLnB, 5);

    const smEl = get("r2-sminus");
    smEl.textContent = fmtSlope(info.actualSMinus) + " / " + fmtSlope(info.printedSMinus) +
      (info.refutesSMinus ? t(" · REFUTED", " · 反驳表 B1") : "");
    smEl.className = info.refutesSMinus ? "refuted" : "ok";

    const spEl = get("r2-splus");
    spEl.textContent = fmtSlope(info.actualSPlus) + " / " + fmtSlope(info.printedSPlus) +
      (info.refutesSPlus ? t(" · REFUTED", " · 反驳表 B1") : "");
    spEl.className = info.refutesSPlus ? "refuted" : "ok";

    get("r2-note").textContent = M.describeRank2(info, lang).note;
  }

  function initComparisonTable() {
    const tbody = get("comparison-rows");
    const rows = [];
    comparisonRowRefs = [];
    for (const m of M.MODELS) {
      const tr = document.createElement("tr");
      const tdName = tr.insertCell();
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "row-pick";
      btn.textContent = t("Rank ", "排名 ") + m.rank;
      btn.setAttribute("aria-pressed", String(m.id === rankId));
      btn.onclick = () => {
        get("hash-warning").hidden = true;
        rankId = m.id;
        resetRank2ExplorerState();
        render();
        const reducedMotion = typeof window.matchMedia === "function" &&
          window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        const panel = get("panel");
        if (panel && typeof panel.scrollIntoView === "function") {
          panel.scrollIntoView({behavior: reducedMotion ? "auto" : "smooth", block: "start"});
        }
        const plotHeading = get("plot-heading");
        if (plotHeading && typeof plotHeading.focus === "function") {
          plotHeading.focus({preventScroll: true});
        }
      };
      tdName.append(btn);
      comparisonRowRefs.push({id: m.id, tr, btn});

      tr.insertCell().textContent = m.fittedLimits.y0 === 0 ? "0" : fmtNum(m.fittedLimits.y0, 4);
      tr.insertCell().textContent = fmtSlope(m.fittedLimits.sMinus);
      tr.insertCell().textContent = fmtSlope(m.fittedLimits.sPlus);
      tr.insertCell().textContent = m.singularity.x === null
        ? t("None", "无")
        : (m.singularity.type === "pole" ? t("Pole ", "极点 ") : t("Cusp ", "尖点 ")) +
          (m.singularity.x > 10 ? m.singularity.x.toFixed(2) : m.singularity.x.toFixed(4));
      tr.insertCell().textContent = m.maxDex.unit.toFixed(4);
      tr.insertCell().textContent = m.maxDex.fit.toFixed(4);
      const tdPhys = tr.insertCell();
      tdPhys.className = m.criteria.physicalPass ? "cell-pass" : "cell-fail";
      tdPhys.textContent = m.criteria.physicalPass ? t("Pass", "通过") : t("Fail", "未通过");
      const tdMond = tr.insertCell();
      tdMond.className = m.criteria.strictMondPass ? "cell-pass" : "cell-fail";
      tdMond.textContent = m.criteria.strictMondPass ? t("Pass", "通过") : t("Fail", "未通过");
      rows.push(tr);
    }

    for (const [label, b] of [
      [t("Unit MLS (g₀ = 1)", "单位 MLS (g₀ = 1)"), M.MLS_UNIT],
      [t("Fitted MLS (g₀ = 1.13)", "拟合 MLS (g₀ = 1.13)"), M.MLS_FIT]
    ]) {
      const tr = document.createElement("tr");
      tr.className = "baseline";
      tr.insertCell().textContent = label;
      tr.insertCell().textContent = "0";
      tr.insertCell().textContent = "0.5";
      tr.insertCell().textContent = "1";
      tr.insertCell().textContent = t("None", "无");
      tr.insertCell().textContent = b.maxDex.unit.toFixed(4);
      tr.insertCell().textContent = b.maxDex.fit.toFixed(4);
      const tdPhys = tr.insertCell();
      tdPhys.className = "cell-pass";
      tdPhys.textContent = t("Baseline", "基准");
      const tdMond = tr.insertCell();
      tdMond.className = "cell-pass";
      tdMond.textContent = t("Baseline", "基准");
      rows.push(tr);
    }
    tbody.replaceChildren(...rows);
  }

  function renderComparisonTable() {
    if (!comparisonRowRefs) initComparisonTable();
    for (const ref of comparisonRowRefs) {
      const active = ref.id === rankId && !useCustomRank2;
      ref.tr.className = active ? "selected" : "";
      ref.btn.setAttribute("aria-pressed", String(active));
    }
  }

  function syncRank2Inputs() {
    inputA.value = String(rank2Params[0]);
    inputB.value = String(rank2Params[1]);
    inputC.value = String(rank2Params[2]);
    get("r2-error").hidden = true;
    clearRank2FieldValidity();
    setExportDisabled(false);
  }

  function render(writeURL = true) {
    const model = M.getModel(rankId);
    const custom = rankId === "rank-2" && useCustomRank2;
    const r2Info = custom ? M.classifyRank2(rank2Params) : null;
    const hash = currentHash();
    const path = "sparc-rar.html" + hash;
    if (writeURL) history.replaceState(null, "", hash);
    get("language").href = String(pageURL(path, lang === "en" ? "zh" : "en"));

    record = M.buildSnapshot({
      rankId,
      view,
      url: currentCanonicalURL(hash),
      rank2Params,
      rank2Preset,
      useCustomRank2: custom
    });

    get("feedback").textContent = "";
    get("manual").hidden = true;

    for (const btn of rankButtons) btn.setAttribute("aria-pressed", String(btn.dataset.rank === rankId));
    for (const btn of viewButtons) btn.setAttribute("aria-pressed", String(btn.dataset.view === view));

    const customSummary = get("custom-card-summary");
    const publishedLabel = get("published-fit-label");
    if (custom) {
      customSummary.hidden = false;
      publishedLabel.hidden = false;
      publishedLabel.textContent = t(
        "Published fit (Table 1) — shown for reference",
        "原论文 Table 1 拟合（参考对照）"
      );
      get("custom-card-title").textContent = t(
        "Custom Rank 2 override (plotted)",
        "自定义排名 2 参数（当前绘图）"
      );
      get("custom-card-tag").textContent = t("Custom", "自定义");
      get("custom-card-params").textContent = model.paramLabels
        .map((lbl, i) => lbl + " = " + M.fmtParamExact(rank2Params[i]))
        .join(", ");
      const customBadges = [];
      if (r2Info.degenerate) {
        customBadges.push(makeBadge(t("Singular everywhere (y = +∞)", "处处奇异（y = +∞）"), "bad"));
      } else {
        if (r2Info.y0 === 0 && r2Info.y0Status === "exact") {
          customBadges.push(makeBadge("y(0⁺) = 0", "ok"));
        } else if (r2Info.y0 === Infinity && r2Info.y0Status === "pole") {
          customBadges.push(makeBadge(t("y(0⁺) = +∞ (pole)", "y(0⁺) = +∞（极点）"), "bad"));
        } else {
          customBadges.push(makeBadge(M.formatEqBounded("y(0⁺)", r2Info.y0, r2Info.y0Status, 4, lang, r2Info.y0IsExact), "warn"));
        }
        customBadges.push(makeBadge(
          "s₋ = " + fmtSlope(r2Info.actualSMinus) + ", s₊ = " + fmtSlope(r2Info.actualSPlus),
          r2Info.blowsUp ? "bad" : (r2Info.actualSPlus === 1 ? "ok" : "warn")
        ));
        if (r2Info.identicalLinear) {
          customBadges.push(makeBadge(t("Exact y = x · smooth & monotone", "恒等 y = x · 光滑单调"), "ok"));
        } else if (r2Info.constantOffset) {
          customBadges.push(makeBadge(t("Smooth & monotone (y′ = 1)", "光滑单调（y′ = 1）"), "ok"));
        } else if (r2Info.singularity.x !== null) {
          const sxStr = fmtNum(r2Info.singularity.x, 4);
          const sxOp = M.eqOrApprox(r2Info.singularity.x, sxStr, r2Info.singularity.xIsExact);
          if (r2Info.singularity.type === "differentiable-correction-zero") {
            customBadges.push(makeBadge(t("Correction zero at x", "修正项零点 x") + sxOp + sxStr, "warn"));
          } else {
            customBadges.push(makeBadge(
              t("Interior ", "内部") + M.singularityLabel(r2Info.singularity.type, lang) +
                " (x" + sxOp + sxStr + ")",
              "bad"
            ));
          }
        } else if (r2Info.lowXRegime === "zero-cancellation-pole") {
          customBadges.push(makeBadge(t("Non-monotone (y′ < 0 at low x)", "非单调（低端 y′ < 0）"), "bad"));
        } else {
          customBadges.push(makeBadge(t("No interior singularity", "无内部奇点"), "ok"));
        }
        if (r2Info.refutesSMinus || r2Info.refutesSPlus) {
          customBadges.push(makeBadge(t("Refutes Table B1", "反驳表 B1"), "warn"));
        }
      }
      get("custom-status-badges").replaceChildren(...customBadges);
    } else {
      customSummary.hidden = true;
      publishedLabel.hidden = true;
      publishedLabel.textContent = "";
    }

    get("model-title").textContent = t("Table 1 · Rank ", "表 1 · 排名 ") + model.rank +
      " · " + t("Comp. ", "复杂度 ") + model.complexity;
    get("model-prob").textContent = "P(f) = " + model.probabilityText;
    get("model-formula").textContent = model.formula;
    get("model-params").textContent = model.paramLabels.map((lbl, i) => lbl + " = " + minus(model.params[i])).join(", ");
    get("model-dl").textContent = t("DL Total ", "描述长度总计 ") + minus(model.dl.total.toFixed(1)) +
      " (" + t("Resid ", "残差 ") + minus(model.dl.resid.toFixed(1)) +
      ", " + t("Func ", "函数 ") + model.dl.func.toFixed(1) +
      ", " + t("Param ", "参数 ") + model.dl.param.toFixed(1) + ")";

    const c = model.criteria;
    const badges = [
      makeBadge(
        c.zeroFloor ? t("y(0⁺) = 0", "零重子归零") : t("Zero-baryon floor", "零重子加速度下的非零极限"),
        c.zeroFloor ? "ok" : "bad"
      ),
      makeBadge(
        c.globallyMonotone
          ? t("Globally monotone", "全局单调")
          : (model.singularity.type === "pole" ? t("Pole at 426.9", "x ≈ 426.9 极点") : t("Cusp / y′ < 0", "尖点 / 负导数")),
        c.globallyMonotone ? "ok" : "bad"
      ),
      makeBadge(
        c.globalSuperNewtonian ? t("y ≥ x everywhere", "全程 y ≥ x") : t("Sub-Newtonian dip", "存在 y < x"),
        c.globalSuperNewtonian ? "ok" : "bad"
      ),
      makeBadge(
        c.newtonianHighLimit ? t("y/x → 1", "高端 y/x → 1") : t("Non-Newtonian tail", "高端偏离牛顿"),
        c.newtonianHighLimit ? "ok" : "bad"
      ),
      makeBadge(
        c.physicalPass ? t("Physical: PASS", "物理条件：通过") : t("Physical: FAIL", "物理条件：未通过"),
        c.physicalPass ? "ok" : "bad"
      ),
      makeBadge(
        c.strictMondPass ? t("Strict MOND: PASS", "严格 MOND：通过") : t("Strict MOND: FAIL", "严格 MOND：未通过"),
        c.strictMondPass ? "ok" : "warn"
      )
    ];
    get("status-badges").replaceChildren(...badges);

    const viewNames = {
      rar: t("Log–log RAR", "对数 RAR"),
      boost: t("Boost y/x", "增强比 y/x"),
      slope: t("Log slope s(x)", "对数斜率 s(x)")
    };
    get("view-badge").textContent = viewNames[view];

    const lim = custom ? {
      y0: r2Info.y0,
      sMinus: r2Info.actualSMinus,
      sPlus: r2Info.actualSPlus
    } : model.fittedLimits;
    get("stat-y0").textContent = custom
      ? M.formatBoundedValue(r2Info.y0, r2Info.y0Status, 4, lang)
      : fmtNum(lim.y0, 4);
    get("stat-sminus").textContent = fmtSlope(lim.sMinus);
    get("stat-splus").textContent = fmtSlope(lim.sPlus);
    get("stat-dex").textContent = custom
      ? t("Custom", "自定义")
      : model.maxDex.unit.toFixed(4) + " / " + model.maxDex.fit.toFixed(4);

    renderChartKey();
    renderRank2Explorer();
    renderComparisonTable();
    drawPlot();
  }

  function restoreFromHash({preserveRestoredInputs = false} = {}) {
    const raw = location.hash;
    const warn = get("hash-warning");
    if (!raw || raw === "#top" || raw === "#main") {
      warn.hidden = true;
      rankId = "rank-1";
      view = "rar";
      useCustomRank2 = false;
      rank2Params = [...M.getModel("rank-2").params];
      rank2Preset = "fitted";
    } else {
      const parsed = M.parseHash(raw);
      if (!parsed) {
        warn.hidden = false;
        rankId = "rank-1";
        view = "rar";
        useCustomRank2 = false;
        rank2Params = [...M.getModel("rank-2").params];
        rank2Preset = "fitted";
      } else {
        warn.hidden = true;
        rankId = parsed.rankId;
        view = parsed.view;
        if (parsed.rankId === "rank-2" && parsed.customParams) {
          rank2Params = [...parsed.customParams];
          rank2Preset = null;
          useCustomRank2 = true;
        } else if (parsed.rankId === "rank-2" && parsed.preset) {
          const presetObj = M.RANK2_PRESETS.find(p => p.id === parsed.preset);
          rank2Params = [...presetObj.params];
          rank2Preset = presetObj.id;
          useCustomRank2 = presetObj.id !== "fitted";
        } else {
          rank2Params = [...M.getModel("rank-2").params];
          rank2Preset = "fitted";
          useCustomRank2 = false;
        }
      }
    }

    const targetStrings = rank2Params.map(String);
    const hasPendingRestoredEdit = preserveRestoredInputs &&
      rank2Inputs.some((el, idx) => el.value !== getDefaultInputValue(el, idx)) &&
      rank2Inputs.some((el, idx) => el.value !== targetStrings[idx]);

    if (hasPendingRestoredEdit) {
      render(false);
      validateCustomRank2Inputs({writeURL: false});
    } else {
      syncRank2Inputs();
      render(false);
    }
  }

  for (const btn of rankButtons) {
    btn.onclick = () => {
      get("hash-warning").hidden = true;
      rankId = btn.dataset.rank;
      resetRank2ExplorerState();
      render();
    };
  }

  for (const btn of viewButtons) {
    btn.onclick = () => {
      get("hash-warning").hidden = true;
      view = btn.dataset.view;
      render();
    };
  }

  for (const btn of presetButtons) {
    btn.onclick = () => {
      const presetObj = M.RANK2_PRESETS.find(p => p.id === btn.dataset.preset);
      if (!presetObj) return;
      get("hash-warning").hidden = true;
      rankId = "rank-2";
      rank2Preset = presetObj.id;
      rank2Params = [...presetObj.params];
      useCustomRank2 = presetObj.id !== "fitted";
      syncRank2Inputs();
      render();
    };
  }

  function isBoundaryRoundedInput(raw) {
    if (typeof raw !== "string") return false;
    const s = raw.trim();
    if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(s)) return false;
    const v = Number(s);
    return (v === 0 || v === 1 || v === -1) && M.parseStrictFinite(s) === null;
  }

  function validateCustomRank2Inputs({writeURL = true} = {}) {
    const rawInputs = [inputA.value, inputB.value, inputC.value];
    const parsed = rawInputs.map(M.parseStrictFinite);
    const fieldInvalid = parsed.map((val, idx) =>
      val === null || Math.abs(val) > RANK2_LIMIT_VALUES[idx]
    );
    const err = get("r2-error");
    if (fieldInvalid.some(Boolean) || !M.isValidRank2CustomParams(parsed)) {
      for (let i = 0; i < rank2Inputs.length; i++) {
        setFieldInvalid(rank2Inputs[i], fieldInvalid[i]);
      }
      err.hidden = false;
      err.textContent = rawInputs.some(isBoundaryRoundedInput)
        ? t(
            "Input rounds onto an exact classification boundary (0, −1, or +1) in binary64; enter an exact boundary value or a value distinguishable in binary64.",
            "输入值在 binary64 双精度下会舍入到精确分类边界（0、−1 或 +1）；请输入精确边界值或在 binary64 下可区分的数值。"
          )
        : t(
            "Enter finite real numbers (|θ₀|, |θ₁| ≤ 10⁶ and |θ₂| ≤ 50; values rounding onto exact classification boundaries 0, −1, or +1 in binary64 are rejected).",
            "请输入有限实数（|θ₀|、|θ₁| ≤ 10⁶ 且 |θ₂| ≤ 50；在 binary64 下舍入到精确分类边界 0、−1 或 +1 的输入将被拒绝）。"
          );
      setExportDisabled(true);
      return false;
    }
    clearRank2FieldValidity();
    err.hidden = true;
    setExportDisabled(false);
    get("hash-warning").hidden = true;
    rankId = "rank-2";
    rank2Preset = null;
    rank2Params = parsed;
    useCustomRank2 = true;
    render(writeURL);
    return true;
  }

  function onCustomParamInput() {
    validateCustomRank2Inputs({writeURL: true});
  }
  inputA.oninput = inputB.oninput = inputC.oninput = onCustomParamInput;

  get("reset").onclick = () => {
    get("hash-warning").hidden = true;
    rankId = "rank-1";
    view = "rar";
    rank2Params = [...M.getModel("rank-2").params];
    rank2Preset = "fitted";
    useCustomRank2 = false;
    syncRank2Inputs();
    render();
  };

  copyStateBtn.onclick = async () => {
    if (customInputInvalid || copyStateBtn.disabled) return;
    const selection = record;
    try {
      await navigator.clipboard.writeText(selection.experiment);
      if (record === selection && !customInputInvalid) get("feedback").textContent = t("Experiment link copied.", "已复制实验链接。");
    } catch {
      if (record !== selection || customInputInvalid) return;
      const link = get("manual");
      link.value = selection.experiment;
      link.hidden = false;
      link.focus();
      link.select();
    }
  };

  saveResultBtn.onclick = () => {
    if (customInputInvalid || saveResultBtn.disabled) return;
    const link = document.createElement("a");
    link.download = "openscilang-sparc-rar-" + rankId + (rankId === "rank-2" && useCustomRank2 ? "-custom" : "") + "-" + view + ".json";
    link.href = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2) + "\n"], {type: "application/json"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  };

  for (const id of ["controls", "panel", "r2-explorer"]) get(id).hidden = false;
  restoreFromHash({preserveRestoredInputs: true});
  addEventListener("hashchange", () => restoreFromHash());
  if (typeof ResizeObserver !== "undefined") {
    new ResizeObserver(() => drawPlot()).observe(plot);
  }
})();
