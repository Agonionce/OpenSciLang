(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const M = window.CoolingIdentifiability;
  const $ = id => document.getElementById(id);

  const plot = $("plot");
  const slider = $("shift-slider");
  const snapBtn = $("snap-btn");
  const resetShiftBtn = $("reset-shift-btn");
  const presetButtons = [...document.querySelectorAll("#preset-grid button[data-preset]")];

  let presetId = "minimal";
  let currentShift = 0;
  let currentSnapped = false;
  let keyboardRun = null;
  let lastAnalysis = null;
  let currentCanonicalHash = "";

  const URL_THROTTLE_MS = 120;
  let lastURLWriteAt = -Infinity;
  let pendingHash = null;
  let urlWriteTimer = null;
  let urlRetryTimer = null;

  function switchedTargetHref(hash) {
    const nextLang = lang === "en" ? "zh" : "en";
    if (typeof location !== "undefined" && location.href) {
      try {
        const current = new URL(location.href);
        current.searchParams.delete("lang");
        const name = current.pathname.split("/").pop();
        return pageURL((name || "cooling-identifiability.html") + current.search + hash, nextLang).href;
      } catch {
        /* Fall back to canonical experiment URL */
      }
    }
    return pageURL("cooling-identifiability.html" + hash, nextLang).href;
  }

  function cancelPendingHash() {
    if (urlRetryTimer !== null) {
      clearTimeout(urlRetryTimer);
      urlRetryTimer = null;
    }
    if (urlWriteTimer !== null) {
      if (typeof clearTimeout === "function") clearTimeout(urlWriteTimer);
      urlWriteTimer = null;
    }
    pendingHash = null;
  }

  function writeHashNow(hash, allowRetry = true) {
    cancelPendingHash();
    lastURLWriteAt = Date.now();
    try {
      history.replaceState(null, "", hash);
    } catch {
      // Retry only the latest view once after the history quota window.
      if (allowRetry && typeof setTimeout === "function" && typeof clearTimeout === "function") {
        const previous = location.hash;
        urlRetryTimer = setTimeout(() => {
          if (location.hash === previous && currentCanonicalHash === hash) writeHashNow(hash, false);
        }, 10000);
      }
    }
  }

  function scheduleHashWrite(hash, immediate = true) {
    if (immediate) {
      writeHashNow(hash);
      return;
    }
    pendingHash = hash;
    const now = Date.now();
    const elapsed = now - lastURLWriteAt;
    if (elapsed >= URL_THROTTLE_MS) {
      writeHashNow(hash);
      return;
    }
    if (urlWriteTimer === null && typeof setTimeout === "function") {
      urlWriteTimer = setTimeout(() => {
        urlWriteTimer = null;
        if (pendingHash !== null) writeHashNow(pendingHash);
      }, URL_THROTTLE_MS - elapsed);
    }
  }

  function flushPendingHash() {
    if (pendingHash !== null) {
      writeHashNow(pendingHash);
    }
  }

  function fmt(v, digits = 3) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    if (v === 0) return "0";
    const s = Number.isInteger(v) ? String(v) : Number(v.toFixed(digits)).toString();
    return s.replace("-", "−");
  }

  function subRatNumDen(a, b) {
    return {
      num: a.num * b.den - b.num * a.den,
      den: a.den * b.den
    };
  }

  function fourthResidualSign(samples, s) {
    if (!samples || samples.length < 4 || !Number.isFinite(s)) return null;
    const rs = M.float64ToRat(s);
    const a0 = subRatNumDen(M.float64ToRat(samples[0]), rs);
    const a1 = subRatNumDen(M.float64ToRat(samples[1]), rs);
    if (a0.num <= 0n || a1.num <= 0n) return null;
    const a3 = subRatNumDen(M.float64ToRat(samples[3]), rs);
    const lhs = (a1.num * a1.num * a1.num) * a3.den * (a0.den * a0.den);
    const rhs = a3.num * (a0.num * a0.num) * (a1.den * a1.den * a1.den);
    return lhs > rhs ? 1 : lhs < rhs ? -1 : 0;
  }

  function fmtShift(v, digits = 3, analysis = null) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    if (v === 0) return "0";
    const hasFourth = Boolean(
      analysis &&
      analysis.preset &&
      analysis.preset.samples.length >= 4 &&
      analysis.gapD3AtShiftRat
    );
    // Near agreement a rounded shift can preserve the sign but change the gap by orders of magnitude.
    if (hasFourth && Math.abs(analysis.gapAtShiftD3) < 10 ** (-digits)) {
      return String(v).replace("-", "−");
    }
    const trueGapSign = hasFourth
      ? (analysis.gapD3AtShiftRat.num > 0n ? 1 : analysis.gapD3AtShiftRat.num < 0n ? -1 : 0)
      : null;
    const preservesFourthSign = candidate => {
      if (!hasFourth) return true;
      return fourthResidualSign(analysis.preset.samples, candidate) === trueGapSign;
    };

    // Never round a small nonzero shift (e.g. 1e-7) down to "0"
    if (Math.abs(v) < 10 ** (-digits)) {
      const compact = Number(v.toPrecision(4));
      if (preservesFourthSign(compact)) {
        return compact.toString().replace("-", "−");
      }
      return String(v).replace("-", "−");
    }
    // Never round an unsnapped shift onto s* or onto a misleading integer boundary
    const rounded = Number(v.toFixed(digits));
    if (analysis && !analysis.isExactSnap && rounded !== v &&
        analysis.inverse && analysis.inverse.exists &&
        Math.abs(rounded - Number(analysis.inverse.sStar.toFixed(digits))) < 1e-12) {
      return String(v).replace("-", "−");
    }
    // Never round across a fourth-residual sign or zero crossing
    if (hasFourth && !preservesFourthSign(rounded)) {
      for (let d = digits + 1; d <= 15; d++) {
        const candidate = Number(v.toFixed(d));
        if (preservesFourthSign(candidate)) {
          return candidate.toString().replace("-", "−");
        }
      }
      return String(v).replace("-", "−");
    }
    return fmt(v, digits);
  }

  function fmtFixed(v, digits = 3) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    return v.toFixed(digits).replace("-", "−");
  }

  function fmtSigned(v, digits = 2) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    if (Math.abs(v) < 1e-15) return (0).toFixed(digits);
    const prefix = v > 0 ? "+" : v < 0 ? "−" : "";
    return prefix + Math.abs(v).toFixed(digits);
  }

  function fmtResidual(v, digits = 4) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    if (v === 0) return (0).toFixed(digits);
    const mag = Math.abs(v);
    const prefix = v > 0 ? "+" : "−";
    if (mag < 10 ** (-digits)) {
      return prefix + mag.toExponential(2).replace("e-", "e−").replace("e+", "e+");
    }
    return prefix + mag.toFixed(digits);
  }

  function fmtExactDiff(v) {
    if (v === null || v === undefined || !Number.isFinite(v)) return "—";
    if (v === 0) return "0";
    const prefix = v > 0 ? "+" : "−";
    const mag = Math.abs(v);
    if (mag < 1e-3 || mag >= 1e7) {
      return prefix + mag.toExponential(2).replace("e-", "e−").replace("e+", "e+");
    }
    const str = Number.isInteger(mag) ? String(mag) : Number(mag.toFixed(3)).toString();
    return prefix + str;
  }

  function ratEqualsFixed2(rat, val) {
    if (!rat || !Number.isFinite(val)) return false;
    const scaled = Math.round(val * 100);
    if (!Number.isSafeInteger(scaled)) return false;
    return rat.num * 100n === BigInt(scaled) * rat.den;
  }

  function ratTerminatingDecimal(rat) {
    if (!rat || rat.den <= 0n) return null;
    let d = rat.den;
    let twos = 0;
    let fives = 0;
    while (d % 2n === 0n) { d /= 2n; twos++; }
    while (d % 5n === 0n) { d /= 5n; fives++; }
    if (d !== 1n) return null;
    const decDigits = Math.max(twos, fives);
    if (decDigits === 0) return rat.num.toString().replace("-", "−");
    const neg = rat.num < 0n;
    const absNum = neg ? -rat.num : rat.num;
    const scale = (2n ** BigInt(decDigits - twos)) * (5n ** BigInt(decDigits - fives));
    const scaled = absNum * scale;
    const digits = scaled.toString().padStart(decDigits + 1, "0");
    const intPart = digits.slice(0, digits.length - decDigits);
    const fracPart = digits.slice(digits.length - decDigits).replace(/0+$/, "");
    const out = fracPart ? intPart + "." + fracPart : intPart;
    return (neg ? "−" : "") + out;
  }

  function formatRatValue(rat, digits) {
    if (!rat) return null;
    if (rat.den === 1n) return rat.text;
    const term = ratTerminatingDecimal(rat);
    if (term !== null && term.length <= 10) return rat.text + " = " + term;
    return rat.text + " ≈ " + fmtFixed(rat.value, digits);
  }

  function formatShiftDisplay(analysis, unit, includeFloatNote = false) {
    const {shift, inverse, isExactSnap, appliedShiftRat} = analysis;
    if (isExactSnap && inverse && inverse.sStarRat) {
      const rat = inverse.sStarRat;
      if (rat.den === 1n) {
        return "s* = " + rat.text + " " + unit;
      }
      const term = ratTerminatingDecimal(rat);
      if (term !== null) {
        return "s* = " + rat.text + " = " + term + " " + unit +
          (includeFloatNote ? t(" (exact rational)", "（精确有理数）") : "");
      }
      return "s* = " + rat.text + " ≈ " + fmtFixed(rat.value, 3) + " " + unit;
    }
    let out = "s = " + fmtShift(shift, 3, analysis) + " " + unit;
    if (includeFloatNote && inverse && inverse.exists && inverse.sStarRat && appliedShiftRat) {
      const tr = inverse.sStarRat;
      const diffNum = appliedShiftRat.num * tr.den - tr.num * appliedShiftRat.den;
      if (diffNum !== 0n &&
          Math.abs(shift - inverse.sStar) <= 1e-9 * Math.max(1, Math.abs(inverse.sStar))) {
        const diffVal = Math.abs(M.makeRat(diffNum, appliedShiftRat.den * tr.den).value);
        const diffStr = diffVal.toExponential(2).replace("e-", "e−").replace("e+", "e+");
        out += t(
          " (float64 slider — differs from " + tr.text + " by ~" + diffStr + ")",
          "（float64 滑块 — 与精确 " + tr.text + " 相差约 " + diffStr + "）"
        );
      }
    }
    return out;
  }

  function verdictLabel(verdict) {
    if (verdict === "Radiative") return t("Radiative", "辐射超线性");
    if (verdict === "Geometric") return t("Geometric", "精确等比");
    if (verdict === "SubGeometric") return t("SubGeometric", "亚几何");
    if (verdict === "Invalid") return t("Invalid", "越界");
    return t("No 4th sample", "无第 4 样本");
  }

  function verdictClass(verdict) {
    if (verdict === "Radiative") return "verdict-badge is-radiative";
    if (verdict === "Geometric") return "verdict-badge is-geometric";
    if (verdict === "SubGeometric") return "verdict-badge is-subgeometric";
    return "verdict-badge is-none";
  }

  function buildURL(id, shift, snapped = false) {
    const hash = M.formatHash(id, shift, {snapped});
    const link = pageURL("cooling-identifiability.html" + hash);
    return link.href;
  }

  function niceTicks(minVal, maxVal, targetCount) {
    const span = maxVal - minVal;
    if (!(span > 0)) return [minVal];
    const rough = span / Math.max(2, targetCount);
    const mag = 10 ** Math.floor(Math.log10(rough));
    const norm = rough / mag;
    let step = mag;
    if (norm > 5) step = 10 * mag;
    else if (norm > 2) step = 5 * mag;
    else if (norm > 1) step = 2 * mag;
    const start = Math.ceil(minVal / step) * step;
    const ticks = [];
    for (let v = start; v <= maxVal + step * 1e-6; v += step) {
      ticks.push(Math.abs(v) < step * 1e-9 ? 0 : Number(v.toPrecision(10)));
    }
    return ticks;
  }

  function drawPlot(analysis) {
    const {preset, shift, curveStepRatio, predictionsAtShift} = analysis;
    const rect = plot.getBoundingClientRect();
    const width = Math.max(245, Math.round(rect.width || 560));
    const compact = width < 400;
    const height = compact ? 236 : 302;
    const left = compact ? 48 : 56;
    const right = width - 18;
    const top = 26;
    const bottom = height - 42;

    // Determine Y domain across all displayed series
    const yValues = [0, shift, ...preset.samples];
    if (preset.companion) yValues.push(...preset.companion.samples);
    if (preset.fullTrajectory) yValues.push(...preset.fullTrajectory);
    if (predictionsAtShift[3] !== null && predictionsAtShift[3] !== undefined) {
      yValues.push(predictionsAtShift[3]);
    }
    const rawMin = Math.min(...yValues);
    const rawMax = Math.max(...yValues);
    const yPad = Math.max(0.5, (rawMax - rawMin) * 0.08);
    const yMin = rawMin < 0 ? rawMin - yPad : 0;
    const yMax = rawMax + yPad;

    // Determine X domain
    const xTimes = preset.fullTimes || preset.times;
    const xMin = xTimes[0];
    const xMax = xTimes[xTimes.length - 1];
    const xSpan = Math.max(1e-9, xMax - xMin);

    const x = tv => left + ((tv - xMin) / xSpan) * (right - left);
    const y = vv => bottom - ((vv - yMin) / (yMax - yMin)) * (bottom - top);

    const els = [];
    const text = (tx, ty, anchor, content) =>
      els.push('<text x="' + tx.toFixed(1) + '" y="' + ty.toFixed(1) + '" text-anchor="' + anchor + '">' + content + "</text>");
    const line = (x1, y1, x2, y2, cls) =>
      els.push('<line x1="' + x1.toFixed(1) + '" y1="' + y1.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + y2.toFixed(1) + '" class="' + cls + '"/>');

    // Y axis title
    const unitLabel = preset.valueUnit[lang];
    text(left, 14, "start", t("Excess ΔT", "过热量 ΔT") + " (" + unitLabel + ")");

    // Y grid and ticks (ensure minimum vertical separation of 20px so labels never collide)
    const ticks = niceTicks(yMin, yMax, compact ? 3 : 5);
    let lastTickY = Infinity;
    for (const tv of ticks) {
      const py = y(tv);
      if (py < top - 4 || py > bottom + 4) continue;
      if (Math.abs(lastTickY - py) < 20) continue;
      lastTickY = py;
      line(left, py, right, py, tv === 0 ? "zero" : "grid");
      const label = Math.abs(tv) >= 1000 && compact ? (tv / 1000).toFixed(1).replace(/\.0$/, "") + "k" : fmt(tv, 1);
      text(left - 7, py + 4, "end", label);
    }
    if (yMin < 0 && !ticks.includes(0)) {
      line(left, y(0), right, y(0), "zero");
    }

    // X grid and ticks
    const tickTimes = preset.fullTimes || preset.times;
    let lastTickX = -Infinity;
    for (let i = 0; i < tickTimes.length; i++) {
      const tv = tickTimes[i];
      const px = x(tv);
      line(px, top, px, bottom, "grid");
      const anchor = i === 0 ? "start" : i === tickTimes.length - 1 ? "end" : "middle";
      if (px - lastTickX >= 32 || i === tickTimes.length - 1) {
        if (i === tickTimes.length - 1 && px - lastTickX < 28) {
          // Drop previous crowded tick rather than overlapping
        } else {
          text(px, bottom + 17, anchor, fmt(tv, 2));
          lastTickX = px;
        }
      }
    }
    const timeTitle = preset.fullTrajectory
      ? (compact
          ? t("Integration step m (even m = 2k)", "积分步 m（偶步 m = 2k）")
          : t("Integration step m (subsampled obs. k at m = 2k)", "原始积分步 m（子采样序号 k 对应 m = 2k）"))
      : preset.timeUnit[lang] === "Fo"
        ? t("Fourier number Fo", "傅里叶数 Fo")
        : preset.timeUnit[lang] === "s" || preset.timeUnit[lang] === "秒"
          ? t("Elapsed time (s)", "冷却时间（秒）")
          : t("Equal-interval step n", "等间隔步数 n");
    text((left + right) / 2, height - 5, "middle", timeTitle);

    // Assumed ambient line y = s
    if (shift > 0) {
      const py = y(shift);
      if (py >= top && py <= bottom) {
        line(left, py, right, py, "ambient-line");
      }
    }

    // Shifted geometric curve f_s(u) = s + (d0 - s) * r^u where u = (t - t0) / stepDt
    if (curveStepRatio !== null && curveStepRatio > 0) {
      const d0 = preset.samples[0];
      const dtStep = preset.times[1] - preset.times[0];
      const pts = [];
      const steps = 160;
      for (let i = 0; i <= steps; i++) {
        const tv = xMin + (xSpan * i) / steps;
        const u = (tv - preset.times[0]) / dtStep;
        const val = analysis.isExactSnap
          ? shift + (d0 - shift) * (curveStepRatio ** u)
          : M.shiftedCurveValue(d0, preset.samples[1], shift, u);
        if (Number.isFinite(val)) {
          const clampedY = Math.max(top, Math.min(bottom, y(val)));
          pts.push(x(tv).toFixed(2) + "," + clampedY.toFixed(2));
        }
      }
      if (pts.length > 1) {
        els.push('<polyline class="fit-curve" points="' + pts.join(" ") + '"/>');
      }
    }

    // Preset-specific overlays:
    // 1. Oscillatory aliasing full trajectory
    if (preset.fullTrajectory && preset.fullTimes) {
      const pts = preset.fullTrajectory.map((v, i) =>
        x(preset.fullTimes[i]).toFixed(2) + "," + y(v).toFixed(2)
      );
      els.push('<polyline class="aux-curve" points="' + pts.join(" ") + '"/>');
      preset.fullTrajectory.forEach((v, i) => {
        if (i % 2 === 1) {
          els.push('<circle class="neg-dot" cx="' + x(preset.fullTimes[i]).toFixed(2) +
            '" cy="' + y(v).toFixed(2) + '" r="4.5"><title>m=' + preset.fullTimes[i] + " · " + fmt(v, 2) + "</title></circle>");
        }
      });
    }

    // 2. Slab center companion series (Bi = 2)
    if (preset.companion) {
      const pts = preset.companion.samples.map((v, i) =>
        x(preset.times[i]).toFixed(2) + "," + y(v).toFixed(2)
      );
      els.push('<polyline class="aux-curve" style="stroke:#9cdac7" points="' + pts.join(" ") + '"/>');
      preset.companion.samples.forEach((v, i) => {
        const cx = x(preset.times[i]), cy = y(v);
        els.push('<rect class="aux-dot" x="' + (cx - 4.2).toFixed(2) + '" y="' + (cy - 4.2).toFixed(2) +
          '" width="8.4" height="8.4" transform="rotate(45 ' + cx.toFixed(2) + " " + cy.toFixed(2) +
          ')"><title>' + preset.companion.label[lang] + ": " + fmt(v, 2) + "</title></rect>");
      });
    }

    // 3. 4th-sample divergence segment (or agreement)
    let subpixelCalloutMode = null;
    if (preset.samples.length >= 4 && predictionsAtShift[3] !== null) {
      const px = x(preset.times[3]);
      const yObs = y(preset.samples[3]);
      const yPred = y(predictionsAtShift[3]);
      const gapVal = analysis.gapAtShiftD3;
      const pixelGap = Math.abs(yPred - yObs);
      const isNonzeroGap = gapVal !== null && gapVal !== 0;
      if (pixelGap > 1.5) {
        line(px, yObs, px, yPred, "gap-bar");
      }
      els.push('<circle class="pred-dot" cx="' + px.toFixed(2) + '" cy="' + yPred.toFixed(2) +
        '" r="4.4"><title>' + t("Predicted d3: ", "曲线预测 d3：") + fmtFixed(predictionsAtShift[3], 2) + "</title></circle>");
      els.push('<circle class="obs-ring" cx="' + px.toFixed(2) + '" cy="' + yObs.toFixed(2) + '" r="9.5"/>');

      if (isNonzeroGap && pixelGap < 8) {
        const dir = gapVal > 0 ? -1 : 1;
        const gapFrac = analysis.isExactSnap && analysis.drops && analysis.drops.gapD3Rat &&
          analysis.drops.gapD3Rat.den !== 1n
          ? (analysis.drops.gapD3Rat.num > 0n ? "+" : "") + analysis.drops.gapD3Rat.text.replace("-", "−")
          : null;
        const gapDisplay = fmtResidual(gapVal, 3);
        const shortText = "Δd₃ = " + gapDisplay;
        const fullText = !compact && gapFrac ? shortText + " (" + gapFrac + ")" : null;
        const textVariants = fullText ? [fullText, shortText] : [shortText];
        const obstacles = preset.samples.map((v, i) => ({
          cx: x(preset.times[i]),
          cy: y(v),
          r: 5 + 6
        }));
        if (preset.companion) {
          preset.companion.samples.forEach((v, i) => {
            obstacles.push({cx: x(preset.times[i]), cy: y(v), r: 6 + 6});
          });
        }
        obstacles.push({cx: px, cy: yPred, r: 4.4 + 6});
        obstacles.push({cx: px, cy: yObs, r: 9.5 + 3});
        const rectCircleClearance = (rx1, rx2, ry1, ry2, cx, cy, r) => {
          const nx = Math.max(rx1, Math.min(cx, rx2));
          const ny = Math.max(ry1, Math.min(cy, ry2));
          return Math.hypot(cx - nx, cy - ny) - r;
        };

        let chosen = null;
        let detached = false;
        // Phase 1: Try placing BOTH the magnified diamond and text pill strictly on the true-sign side (`dir`).
        for (const offset of [36, 52, 24, 68]) {
          for (const textVal of textVariants) {
            const cy = (dir < 0 ? Math.min(yObs, yPred) : Math.max(yObs, yPred)) + dir * offset;
            const bw = Math.min(right - left - 18, Math.max(84, textVal.length * 6.8 + 14));
            const bx = px - 12 - bw;
            const by = cy - 10;
            if (bx < left + 4 || bx + bw > right - 2 || by < top + 4 || by + 20 > bottom - 4) {
              continue;
            }
            let minClearance = Infinity;
            for (const obs of obstacles) {
              const pillClear = rectCircleClearance(bx, bx + bw, by, by + 20, obs.cx, obs.cy, obs.r);
              const diaClear = rectCircleClearance(px - 5, px + 5, cy - 5, cy + 5, obs.cx, obs.cy, obs.r);
              if (pillClear < minClearance) minClearance = pillClear;
              if (diaClear < minClearance) minClearance = diaClear;
            }
            if (minClearance > 0) {
              chosen = {diamondY: cy, calloutY: cy, pillW: bw, pillX: bx, pillY: by, gapText: textVal};
              break;
            }
          }
          if (chosen) break;
        }

        // Phase 2: If the true-sign side lacks vertical room for a magnified diamond, NEVER flip the diamond
        // to the opposite side of yObs. Keep the diamond strictly on the true-sign side (at yPred, preserving
        // diamondY >= yObs for gapVal < 0 and diamondY <= yObs for gapVal > 0) and detach ONLY the text box
        // with a directional indicator (↓ / ↑) and leader line.
        if (!chosen) {
          detached = true;
          const dirArrow = dir > 0 ? "↓ " : "↑ ";
          const detachedVariants = textVariants.map(tv => dirArrow + tv);
          const detachedDiamondY = dir > 0
            ? Math.max(yObs, Math.min(bottom, yPred))
            : Math.min(yObs, Math.max(top, yPred));
          let bestFallback = null;
          for (const offset of [36, 52, 24, 68]) {
            for (const sideDir of [dir, -dir]) {
              for (const textVal of detachedVariants) {
                const cy = (sideDir < 0 ? Math.min(yObs, yPred) : Math.max(yObs, yPred)) + sideDir * offset;
                const bw = Math.min(right - left - 18, Math.max(84, textVal.length * 6.8 + 14));
                const bx = px - 12 - bw;
                const by = cy - 10;
                if (bx < left + 4 || bx + bw > right - 2 || by < top + 4 || by + 20 > bottom - 4) {
                  continue;
                }
                let minClearance = Infinity;
                for (const obs of obstacles) {
                  const pillClear = rectCircleClearance(bx, bx + bw, by, by + 20, obs.cx, obs.cy, obs.r);
                  if (pillClear < minClearance) minClearance = pillClear;
                }
                const cand = {
                  diamondY: detachedDiamondY,
                  calloutY: cy,
                  pillW: bw,
                  pillX: bx,
                  pillY: by,
                  gapText: textVal,
                  minClearance
                };
                if (minClearance > 0) {
                  chosen = cand;
                  break;
                }
                if (!bestFallback || cand.minClearance > bestFallback.minClearance) {
                  bestFallback = cand;
                }
              }
              if (chosen) break;
            }
            if (chosen) break;
          }
          if (!chosen) {
            if (bestFallback) {
              chosen = bestFallback;
            } else {
              let fallbackY = (dir < 0 ? Math.min(yObs, yPred) : Math.max(yObs, yPred)) + dir * 36;
              if (fallbackY < top + 14) fallbackY = Math.min(bottom - 14, Math.max(yObs, yPred) + 36);
              if (fallbackY > bottom - 14) fallbackY = Math.max(top + 14, Math.min(yObs, yPred) - 36);
              const fallbackText = dirArrow + shortText;
              const fallbackW = Math.min(right - left - 18, Math.max(84, fallbackText.length * 6.8 + 14));
              chosen = {
                diamondY: detachedDiamondY,
                calloutY: fallbackY,
                pillW: fallbackW,
                pillX: Math.max(left + 4, px - 12 - fallbackW),
                pillY: fallbackY - 10,
                gapText: fallbackText
              };
            }
          }
        }

        subpixelCalloutMode = detached ? "detached" : "magnified";
        const {diamondY, calloutY, pillW, pillX, pillY, gapText} = chosen;
        const leaderSvg = detached
          ? '<line class="gap-callout-leader" x1="' + px.toFixed(2) + '" y1="' + diamondY.toFixed(2) +
              '" x2="' + (pillX + pillW).toFixed(1) + '" y2="' + calloutY.toFixed(1) + '"/>'
          : '<line class="gap-callout-leader" x1="' + px.toFixed(2) + '" y1="' + yPred.toFixed(2) +
              '" x2="' + px.toFixed(2) + '" y2="' + (diamondY < yPred ? diamondY + 6 : diamondY - 6).toFixed(2) + '"/>';
        const dPts = [
          px.toFixed(2) + "," + (diamondY - 5).toFixed(2),
          (px + 5).toFixed(2) + "," + diamondY.toFixed(2),
          px.toFixed(2) + "," + (diamondY + 5).toFixed(2),
          (px - 5).toFixed(2) + "," + diamondY.toFixed(2)
        ].join(" ");
        const diamondTitle = detached
          ? t(
              "Nonzero 4th-point discrepancy (prediction " + (dir > 0 ? "below" : "above") + " observation): ",
              "非零第 4 点残差（预测" + (dir > 0 ? "低于" : "高于") + "观测）："
            ) + gapText
          : t("Nonzero 4th-point discrepancy (magnified callout): ", "非零第 4 点残差（放大标注）：") + gapText;
        els.push(
          '<g class="gap-callout" data-subpixel-gap="true"' + (detached ? ' data-detached="true"' : "") + ">" +
            leaderSvg +
            '<polygon class="gap-callout-diamond" points="' + dPts + '"><title>' +
              diamondTitle + "</title></polygon>" +
            '<rect class="gap-callout-bg" x="' + pillX.toFixed(1) + '" y="' + pillY.toFixed(1) +
              '" width="' + pillW.toFixed(1) + '" height="20" rx="3"/>' +
            '<text class="gap-callout-label" x="' + (pillX + pillW - 7).toFixed(1) + '" y="' +
              (calloutY + 4).toFixed(1) + '" text-anchor="end">' + gapText + "</text>" +
          "</g>"
        );
      }
    }

    // Observed primary sample dots
    preset.samples.forEach((v, i) => {
      const cx = x(preset.times[i]), cy = y(v);
      const dotTitle = preset.fullTrajectory
        ? "obs k=" + i + " (m=" + fmt(preset.times[i], 2) + ") · d" + i + "=" + fmt(v, 4)
        : "t=" + fmt(preset.times[i], 2) + " · d" + i + "=" + fmt(v, 4);
      els.push('<circle class="obs-dot" cx="' + cx.toFixed(2) + '" cy="' + cy.toFixed(2) +
        '" r="5"><title>' + dotTitle + "</title></circle>");
    });

    plot.setAttribute("viewBox", "0 0 " + width + " " + height);
    plot.setAttribute("aria-label",
      preset.title[lang] + " · " +
      t("Samples: ", "样本：") + preset.samples.join(", ") + " · " +
      t("Assumed ambient offset ", "假想环境偏移 ") + formatShiftDisplay(analysis, unitLabel, false)
    );
    plot.innerHTML = els.join("");
    return subpixelCalloutMode;
  }

  function updateCaption(analysis, subpixelCalloutMode) {
    const {preset, gapAtShiftD3, companionTriple} = analysis;
    const unit = preset.valueUnit[lang];
    let cap = preset.title[lang] + " · " + formatShiftDisplay(analysis, unit, false);
    if (analysis.curveStepRatio !== null) {
      cap += " · r(s) = " + fmtFixed(analysis.curveStepRatio, 4);
    }
    if (gapAtShiftD3 !== null) {
      cap += " · " + t("d3 residual at current s = ", "当前 s 下第 4 点残差 = ") + fmtResidual(gapAtShiftD3, 3) + " " + unit;
      if (subpixelCalloutMode === "detached") {
        cap += t(
          " (detached callout with directional arrow marks nonzero < 8 px gap)",
          "（带方向箭头的分离标注指示全局尺度 < 8 px 的非零残差）"
        );
      } else if (subpixelCalloutMode === "magnified") {
        cap += t(
          " (hollow diamond callout magnifies nonzero < 8 px gap)",
          "（空心菱形放大标注全局尺度 < 8 px 的非零残差）"
        );
      }
    } else if (companionTriple) {
      cap += " · " + t("Center: SubGeometric", "中心：亚几何");
    } else if (preset.fullTrajectory) {
      cap += " · " + t(
        "x-axis: integration step m = 0..4; observed d₀, d₁, d₂ at even m = 2k (obs. index k = 0, 1, 2)",
        "横轴为原始积分步 m = 0..4；观测 d₀、d₁、d₂ 取自偶步 m = 2k（子采样序号 k = 0, 1, 2）"
      );
    }
    $("plot-caption").textContent = cap;
  }

  function renderTable(analysis) {
    const {preset, shift, predictionsAtShift, residualsAtShift, drops, unroundedInverse, unroundedDrops} = analysis;
    const tbody = $("profile-rows");
    tbody.replaceChildren();
    preset.samples.forEach((v, i) => {
      const tr = tbody.insertRow();
      const pred = predictionsAtShift[i];
      const residual = residualsAtShift[i];
      const drop = i < preset.samples.length - 1 ? v - preset.samples[i + 1] : null;
      const cells = [
        String(i),
        fmt(preset.times[i], 2),
        fmt(v, 4),
        fmt(v - shift, 4),
        pred !== null ? fmtFixed(pred, 4) : "—",
        residual !== null ? fmtResidual(residual, 4) : "—",
        drop !== null ? fmt(drop, 4) : "—"
      ];
      for (const c of cells) tr.insertCell().textContent = c;
    });

    const extra = $("iron-unrounded-note");
    if (preset.unroundedSamples && unroundedInverse && unroundedDrops) {
      extra.hidden = false;
      const u = preset.unroundedSamples;
      const seqEn = preset.samples.length === 4 ? "4-sample sequence" : "triple";
      const seqZh = preset.samples.length === 4 ? "四点序列" : "三元组";
      extra.textContent = t(
        "Unrounded RK4 ODE (constant-property, lumped-capacitance; dt = 0.01 s): (" + u.map(x => x.toFixed(3)).join(", ") + ") K → fake ambient offset s* = +" +
        unroundedInverse.sStar.toFixed(3) + " K (above Ta = 10 °C), r* = " + unroundedInverse.rStar.toFixed(6) +
        ", 600 s prediction = " + unroundedDrops.predictedD3.toFixed(2) + " K vs RK4 value " +
        u[3].toFixed(2) + " K (gap " + fmtSigned(unroundedDrops.gapD3, 2) + " K, refuting the constant-rate shifted single-exponential model). " +
        "Rounded integer u16 " + seqEn + " (990, 472, 324, 244) K gives offset s* = +1324/5 = +264.8 K, r* = 2/7, prediction 1972/7 ≈ 281.71 K (gap 264/7 ≈ +37.71 K).",
        "未舍入 RK4 数值解（常物性集总热容近似，dt = 0.01 s）：(" + u.map(x => x.toFixed(3)).join(", ") + ") K → 虚假环境偏移 s* = +" +
        unroundedInverse.sStar.toFixed(3) + " K（高于 Ta = 10 °C），r* = " + unroundedInverse.rStar.toFixed(6) +
        "，600 秒预测 " + unroundedDrops.predictedD3.toFixed(2) + " K，RK4 模拟值 " +
        u[3].toFixed(2) + " K（高估 " + fmtSigned(unroundedDrops.gapD3, 2) + " K，证伪常速率平移单指数模型）。" +
        "取整 u16 " + seqZh + " (990, 472, 324, 244) K 给出偏移 s* = +1324/5 = +264.8 K，r* = 2/7，预测 1972/7 ≈ 281.71 K（差 264/7 ≈ +37.71 K）。"
      );
    } else if (preset.companion) {
      extra.hidden = false;
      extra.textContent = t(
        "Same Bi = 2 slab at center (x* = 0): (" + preset.companion.samples.join(", ") +
        ") → 3-sample kernel verdict is SubGeometric (9777² = 95,589,729 > 90,030,000 = 10000 × 9003), opposite to the surface!",
        "同一块 Bi = 2 平板中心 (x* = 0)：(" + preset.companion.samples.join(", ") +
        ") → 三点核判别为亚几何（9777² = 95,589,729 > 90,030,000 = 10000 × 9003），与表面完全相反！"
      );
    } else if (preset.fullTrajectory) {
      extra.hidden = false;
      extra.textContent = t(
        "Full 4-step (5-state) trajectory at r = −1/2 (CN z = 6 or EE z = 3/2): (" +
        preset.fullTrajectory.map(v => fmt(v, 0)).join(", ") +
        "). Odd steps go negative (−8, −2), violating positivity, yet even steps (16, 4, 1) pass Geometric exactly.",
        "r = −1/2（CN z = 6 或 EE z = 3/2）的完整 4 步（5 个状态）轨迹：(" +
        preset.fullTrajectory.map(v => fmt(v, 0)).join(", ") +
        ")。奇数步落入负值（−8、−2）违反物理正性，但偶步子采样 (16, 4, 1) 竟精确通过等比判别。"
      );
    } else {
      extra.hidden = true;
    }

    const dropRowNote = $("drop-table-note");
    if (drops) {
      dropRowNote.textContent = t(
        "Consecutive drops (d0−d1, d1−d2, d2−d3) = (" + drops.drops.map(v => fmt(v, 4)).join(", ") +
        ") are identically invariant under any shift s, and classify " + verdictLabel(drops.verdict) + ".",
        "相邻温降 (d0−d1, d1−d2, d2−d3) = (" + drops.drops.map(v => fmt(v, 4)).join(", ") +
        ") 对任意常数偏移 s 严格不变，判别结果为「" + verdictLabel(drops.verdict) + "」。"
      );
    } else {
      dropRowNote.textContent = t(
        "Only three equal-interval samples are shown; no 4th sample exists to run the shift-invariant drop test.",
        "当前预设仅给出三个等间隔样本，尚无第 4 样本可执行平移不变相邻温降检验。"
      );
    }
  }

  function render(writeURL = true, immediateURL = true, keyRun = null) {
    keyboardRun = keyRun;
    const analysis = M.analyzePreset(presetId, currentShift, {snapped: currentSnapped});
    lastAnalysis = analysis;
    const {preset, shift, bounds, shiftedTriple, inverse, drops} = analysis;

    // Prepare URL hash and keep language switch href synchronized
    const hash = M.formatHash(presetId, shift, {snapped: analysis.isExactSnap});
    currentCanonicalHash = hash;
    const langHref = switchedTargetHref(hash);
    const langLink = $("language");
    langLink.href = langHref;
    if (typeof langLink.setAttribute === "function") {
      langLink.setAttribute("href", langHref);
    }

    // Clear share feedback
    $("feedback").textContent = "";
    $("manual-link").hidden = true;

    // Preset buttons state
    for (const btn of presetButtons) {
      btn.setAttribute("aria-pressed", String(btn.dataset.preset === presetId));
    }

    // Slider sync: use the native preset step ONLY when shift sits exactly on the grid,
    // and "any" on snap or off-grid replay. A tiny offset can round onto a grid
    // point mid-excursion, so keep handling the keys until it returns or clamps.
    const nearestGrid = bounds.step > 0
      ? Number((bounds.min + Math.round((shift - bounds.min) / bounds.step) * bounds.step).toPrecision(12))
      : shift;
    const offGrid = analysis.isExactSnap || keyboardRun !== null || (bounds.step > 0 && shift !== nearestGrid);
    slider.min = String(bounds.min);
    slider.max = String(bounds.max);
    slider.step = offGrid ? "any" : String(bounds.step);
    slider.disabled = bounds.max <= bounds.min;
    slider.value = String(shift);
    const pct = bounds.max > bounds.min ? ((shift - bounds.min) / (bounds.max - bounds.min)) * 100 : 0;
    slider.style.setProperty("--pos", pct.toFixed(2) + "%");

    const unit = preset.valueUnit[lang];
    $("shift-readout").textContent = formatShiftDisplay(analysis, unit, true);

    snapBtn.disabled = !(inverse.exists && inverse.inPositiveDomain && inverse.sStar > 0);
    resetShiftBtn.disabled = shift === 0 && !analysis.isExactSnap;

    // 3-sample kernel verdict card: distinguish exact displayed triples from rounded ones
    // so rounded text like "(4, 2, 1)" never contradicts a strict inequality like d1² < d0·d2.
    const v3Badge = $("verdict-3");
    v3Badge.textContent = verdictLabel(shiftedTriple.verdict);
    v3Badge.className = verdictClass(shiftedTriple.verdict);
    const [sd0, sd1, sd2] = shiftedTriple.shifted;
    const isExactDisplay = shiftedTriple.shiftedRat
      ? shiftedTriple.shiftedRat.every((r, idx) => ratEqualsFixed2(r, shiftedTriple.shifted[idx]))
      : [sd0, sd1, sd2].every(v => v === Number(v.toFixed(2)));
    const tripleText = "(" + fmt(sd0, 2) + ", " + fmt(sd1, 2) + ", " + fmt(sd2, 2) + ")";
    if (isExactDisplay) {
      $("verdict-3-detail").textContent =
        tripleText + " · d1² " +
        (shiftedTriple.verdict === "Geometric" ? "=" : shiftedTriple.verdict === "Radiative" ? "<" : ">") +
        " d0·d2";
    } else if (shiftedTriple.verdict === "Geometric") {
      $("verdict-3-detail").textContent =
        "≈ " + tripleText + " · " + t("exact ", "精确 ") + "d1² − d0·d2 = 0";
    } else {
      const signStr = shiftedTriple.verdict === "Radiative" ? "< 0"
        : shiftedTriple.verdict === "SubGeometric" ? "> 0" : "≠ 0";
      const approxStr = fmtExactDiff(-shiftedTriple.margin);
      $("verdict-3-detail").textContent =
        "≈ " + tripleText + " · d1² − d0·d2 " +
        t(
          "exact sign " + signStr + " (≈ " + approxStr + ")",
          "精确符号 " + signStr + "（≈ " + approxStr + "）"
        );
    }

    // 4-sample shift-invariant drop verdict card (strictly about observed 4th sample;
    // full-trajectory diagnostics such as aliasing odd steps < 0 are shown separately).
    const v4Badge = $("verdict-4");
    const trajDiag = $("trajectory-diagnostic");
    if (drops) {
      v4Badge.textContent = verdictLabel(drops.verdict);
      v4Badge.className = verdictClass(drops.verdict);
      const optLabel = preset.unroundedSamples
        ? t("rounded s* gap ", "取整 s* 处差 ")
        : t("at s*, gap ", "s* 处差 ");
      $("verdict-4-detail").textContent =
        "Δ = (" + drops.drops.map(v => fmt(v, 4)).join(", ") + ") · " +
        (drops.refutesShiftedExponential
          ? t("Refutes shifted exponential (", "证伪常速率平移单指数（") + optLabel + fmtSigned(drops.gapD3, 2) + " " + unit + t(")", "）")
          : t("Matches s* = " + fmt(inverse.sStar, 2) + " (gap 0)", "吻合 s* = " + fmt(inverse.sStar, 2) + "（差 0）"));
      trajDiag.hidden = true;
      trajDiag.textContent = "";
    } else if (preset.fullTrajectory) {
      v4Badge.textContent = t("No 4th observed sample (N/A)", "无第 4 个观测样本（不适用）");
      v4Badge.className = verdictClass(null);
      $("verdict-4-detail").textContent = t(
        "Only 3 observed even-step readings (16, 4, 1)",
        "仅观测到 3 个偶步读数 (16, 4, 1)"
      );
      trajDiag.hidden = false;
      trajDiag.textContent = t(
        "Full-trajectory check: odd steps < 0 — full 4-step (5-state) trajectory (16, −8, 4, −2, 1) alternates sign.",
        "完整轨迹诊断：奇数步 < 0 — 完整 4 步（5 个状态）轨迹 (16, −8, 4, −2, 1) 正负交替。"
      );
    } else {
      v4Badge.textContent = verdictLabel(null);
      v4Badge.className = verdictClass(null);
      $("verdict-4-detail").textContent = t(
        "3 readings cannot separate s* from radiation",
        "仅三点无法区分假想环境 s* 与辐射"
      );
      trajDiag.hidden = true;
      trajDiag.textContent = "";
    }

    // Inverse Fake-Ambient Theorem exact readout
    if (inverse.exists && inverse.inPositiveDomain) {
      const sRatText = inverse.sStarRat ? formatRatValue(inverse.sStarRat, 3) : fmtFixed(inverse.sStar, 3);
      const rRatText = inverse.rStarRat ? formatRatValue(inverse.rStarRat, 4) : fmtFixed(inverse.rStar, 4);
      $("s-star-val").textContent = sRatText + " " + unit;
      $("r-star-val").textContent = rRatText;
      $("k-scale-val").textContent = inverse.rescaleFactor !== null
        ? "k = " + inverse.rescaleFactor.toString() + " · " + (inverse.fitsU16 ? t("fits u16", "适用 u16") : t("Nat (> 65535)", "仅 Nat (> 65535)"))
        : "—";
      $("rescaled-triple-val").textContent = inverse.rescaledTriple
        ? "(" + inverse.rescaledTriple.map(x => x.toString()).join(", ") + ")"
        : "—";
    } else {
      $("s-star-val").textContent = "—";
      $("r-star-val").textContent = "—";
      $("k-scale-val").textContent = "—";
      $("rescaled-triple-val").textContent = "—";
    }

    $("preset-summary").textContent = preset.summary[lang];

    // Legend visibility and swatch style for auxiliary series
    const auxKey = $("key-aux");
    auxKey.hidden = !(preset.companion || preset.fullTrajectory);
    auxKey.classList.toggle("is-aliasing", Boolean(preset.fullTrajectory));
    auxKey.textContent = preset.companion
      ? t("Slab center (SubGeometric)", "平板中心（亚几何）")
      : t("Full oscillatory path", "完整振荡轨迹");
    $("key-gap").hidden = preset.samples.length < 4;

    const subpixelCalloutMode = drawPlot(analysis);
    updateCaption(analysis, subpixelCalloutMode);
    renderTable(analysis);

    // Persist URL hash ONLY after DOM & SVG rendering complete, so browser history
    // quotas can never interrupt or desynchronize visible readouts from model state.
    if (writeURL) {
      scheduleHashWrite(hash, immediateURL);
    } else {
      cancelPendingHash();
    }
  }

  function restoreFromHash() {
    const parsed = M.parseHash(location.hash);
    if (parsed) {
      presetId = parsed.presetId;
      currentShift = parsed.shift;
      currentSnapped = Boolean(parsed.snapped);
    } else {
      presetId = "minimal";
      currentShift = 0;
      currentSnapped = false;
    }
    render(false);
  }

  for (const btn of presetButtons) {
    btn.addEventListener("click", () => {
      const next = btn.dataset.preset;
      if (next === presetId) return;
      presetId = next;
      currentShift = M.getPreset(next).defaultShift;
      currentSnapped = false;
      render(true);
    });
  }

  slider.addEventListener("keydown", event => {
    if (slider.step !== "any") return;
    const dir = (event.key === "ArrowRight" || event.key === "ArrowUp") ? 1
      : (event.key === "ArrowLeft" || event.key === "ArrowDown") ? -1 : 0;
    if (!dir) return;
    event.preventDefault();
    const bounds = M.sliderBounds(presetId);
    // Count steps from the replayed value. Even (s + 1) - 1 can lose a tiny s.
    const start = keyboardRun?.start ?? currentShift;
    const steps = (keyboardRun?.steps ?? 0) + dir;
    const next = start + steps * bounds.step;
    const keepRun = !currentSnapped && steps !== 0 && next > bounds.min && next < bounds.max;
    currentShift = Math.min(bounds.max, Math.max(bounds.min, next));
    currentSnapped = false;
    render(true, true, keepRun ? {start, steps} : null);
  });

  slider.addEventListener("input", () => {
    const raw = Number(slider.value);
    if (!Number.isFinite(raw)) return;
    const bounds = M.sliderBounds(presetId);
    currentShift = Math.min(bounds.max, Math.max(bounds.min, raw));
    currentSnapped = false;
    render(true, false);
  });

  slider.addEventListener("change", flushPendingHash);
  slider.addEventListener("keyup", flushPendingHash);

  function handleLanguageClick(event) {
    if (!event || event.defaultPrevented) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const langLink = $("language");
    if (!langLink) return;
    flushPendingHash();
    if (currentCanonicalHash && location.hash !== currentCanonicalHash) {
      writeHashNow(currentCanonicalHash);
    }
    if (currentCanonicalHash && location.hash !== currentCanonicalHash) {
      event.preventDefault();
      if (typeof event.stopImmediatePropagation === "function") event.stopImmediatePropagation();
      if (typeof event.stopPropagation === "function") event.stopPropagation();
      const target = switchedTargetHref(currentCanonicalHash);
      langLink.href = target;
      if (typeof langLink.setAttribute === "function") {
        langLink.setAttribute("href", target);
      }
      try {
        localStorage.setItem("osl-language", lang === "en" ? "zh" : "en");
      } catch { /* Optional. */ }
      if (typeof window !== "undefined" && window.location && typeof window.location.assign === "function") {
        window.location.assign(target);
      } else if (typeof location !== "undefined" && typeof location.assign === "function") {
        location.assign(target);
      } else if (typeof location !== "undefined" && typeof location.replace === "function") {
        location.replace(target);
      }
    }
  }

  // Keep the shared footer's #top navigation from replacing the experiment hash.
  for (const link of document.querySelectorAll('footer a[href="#top"]')) {
    link.addEventListener("click", event => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey ||
          event.shiftKey || event.altKey) return;
      event.preventDefault();
      flushPendingHash();
      document.querySelector(".masthead .brand")?.focus({preventScroll: true});
      window.scrollTo({top: 0});
    });
  }

  const langToggle = $("language");
  if (langToggle) {
    langToggle.addEventListener("pointerdown", flushPendingHash, true);
    langToggle.addEventListener("click", handleLanguageClick, true);
  }
  if (typeof document.addEventListener === "function") {
    document.addEventListener("pointerdown", event => {
      const target = event && event.target;
      if (target && typeof target.closest === "function" && target.closest("#language")) {
        flushPendingHash();
      }
    }, true);
    document.addEventListener("click", event => {
      const target = event && event.target;
      if (target && typeof target.closest === "function" && target.closest("#language")) {
        handleLanguageClick(event);
      }
    }, true);
  }

  snapBtn.addEventListener("click", () => {
    const preset = M.getPreset(presetId);
    const inv = M.inverseFakeAmbient(preset.samples[0], preset.samples[1], preset.samples[2]);
    if (!inv.exists || !inv.inPositiveDomain) return;
    currentShift = inv.sStar;
    currentSnapped = true;
    render(true);
  });

  resetShiftBtn.addEventListener("click", () => {
    currentShift = 0;
    currentSnapped = false;
    render(true);
  });

  $("reset-all").addEventListener("click", () => {
    presetId = "minimal";
    currentShift = 0;
    currentSnapped = false;
    render(true);
  });

  $("copy-link").addEventListener("click", async () => {
    flushPendingHash();
    const shareUrl = buildURL(presetId, currentShift, currentSnapped);
    try {
      await navigator.clipboard.writeText(shareUrl);
      $("feedback").textContent = t("Experiment link copied.", "已复制实验链接。");
    } catch {
      const field = $("manual-link");
      field.value = shareUrl;
      field.hidden = false;
      field.focus();
      field.select();
    }
  });

  $("export-json").addEventListener("click", () => {
    flushPendingHash();
    const shareUrl = buildURL(presetId, currentShift, currentSnapped);
    const snapshot = M.buildSnapshot(presetId, currentShift, {
      snapped: currentSnapped,
      url: shareUrl
    });
    const link = document.createElement("a");
    link.download = "openscilang-cooling-" + presetId + ".json";
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(snapshot, null, 2) + "\n"], {type: "application/json"})
    );
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    $("feedback").textContent = t("Snapshot JSON downloaded.", "已下载未舍入 JSON 快照。");
  });

  $("lab").hidden = false;
  $("lab-actions").hidden = false;
  $("data-details").hidden = false;
  restoreFromHash();
  window.addEventListener("hashchange", restoreFromHash);
  new ResizeObserver(() => {
    if (lastAnalysis) {
      const hasSubpixelCallout = drawPlot(lastAnalysis);
      updateCaption(lastAnalysis, hasSubpixelCallout);
    }
  }).observe(plot);
})();
