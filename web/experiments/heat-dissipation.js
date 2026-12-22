(() => {
  "use strict";
  const {lang, t, pageURL} = window.OSL;
  const M = window.OSLHeatDissipation;
  const get = id => document.getElementById(id);
  const presetButtons = [...document.querySelectorAll("[data-preset]")];
  const ruleButtons = [...document.querySelectorAll("[data-rule]")];
  const gridSelect = get("grid-size");
  const stepInput = get("step");
  const stepDown = get("step-down");
  const stepUp = get("step-up");
  const chart = get("chart");

  const DEFAULTS = {preset: "parabola", N: 8, rule: "ties-up", step: 16};
  let state = {...DEFAULTS};
  let lastParabolaN = 8;
  let record = null;

  const fmtNum = (v, d = 2) => Number.isInteger(v) ? v.toLocaleString("en-US") : v.toFixed(d);
  const fmtExact = (v, d = 2) => {
    if (v === 0) return (0).toFixed(d);
    if (Math.abs(v) < Math.pow(10, -d)) return v.toExponential(2);
    return v.toFixed(d);
  };
  const fmtTime = v => v === 0 ? "0" : (v < 0.01 ? v.toExponential(3) : v.toFixed(4));
  const fmtPct = p => (p > 0 ? "+" : p < 0 ? "−" : "") + Math.abs(p).toFixed(1) + "%";
  const ruleLabel = r => r === "ties-up" ? t("ties-up (kernel/heat)", "ties-up（kernel/heat）") :
    r === "floor" ? t("floor (truncate)", "floor（向下截断）") :
      t("half-to-even", "half-to-even（银行家舍入）");
  const stateText = res => res.frozen ? t("Frozen", "已冻结") :
    res.decayedToZero ? t("Zero eq.", "零平衡态") : t("Evolving", "演化中");

  function renderChart(res) {
    const W = 480, H = 256;
    const left = 64, right = 468, top = 20, bottom = 216;
    const contSamples = M.continuousSamples(res.preset, res.N, res.step, 96);
    let maxCont = 0;
    for (let i = 0; i < contSamples.length; i++) {
      if (contSamples[i][1] > maxCont) maxCont = contSamples[i][1];
    }
    const discreteMax = Math.max(1, res.maxVal0, res.maxVal);
    const maxY = maxCont > discreteMax ? Math.ceil(maxCont * 5) / 5 : discreteMax;
    const xOf = x => left + x * (right - left);
    const yOf = v => bottom - (v / maxY) * (bottom - top);
    const out = [];

    for (const frac of [0, 0.5, 1]) {
      const val = maxY * frac;
      const y = yOf(val);
      out.push('<line x1="' + left + '" x2="' + right + '" y1="' + y.toFixed(1) +
        '" y2="' + y.toFixed(1) + '" class="' + (frac === 0 ? "axis" : "grid") + '"/>');
      const label = Number.isInteger(val) ? String(val) : val.toFixed(1);
      out.push('<text x="' + (left - 8) + '" y="' + (y + 6).toFixed(1) +
        '" text-anchor="end">' + label + '</text>');
    }
    const xTicks = [[0, "start", "x = 0"], [0.5, "middle", "x = 0.5"], [1, "end", "x = 1"]];
    for (const [xf, anchor, lbl] of xTicks) {
      const x = xOf(xf);
      out.push('<line x1="' + x.toFixed(1) + '" x2="' + x.toFixed(1) + '" y1="' + top +
        '" y2="' + bottom + '" class="grid"/>');
      out.push('<text x="' + x.toFixed(1) + '" y="244" text-anchor="' + anchor + '">' + lbl + '</text>');
    }

    const poly = (pts, cls) => out.push('<polyline class="' + cls + '" points="' + pts.join(" ") + '"/>');
    if (res.step > 0) {
      const u0 = M.initialProfile(res.preset, res.N);
      poly(u0.map((v, j) => xOf(j / res.N).toFixed(1) + "," + yOf(v).toFixed(1)), "line-init");
    }
    poly(contSamples.map(([x, v]) => xOf(x).toFixed(1) + "," + yOf(v).toFixed(1)), "line-cont");
    poly(res.profile.exactDiscrete.map((v, j) => xOf(j / res.N).toFixed(1) + "," + yOf(v).toFixed(1)), "line-exact");
    poly(res.profile.quantized.map((v, j) => xOf(j / res.N).toFixed(1) + "," + yOf(v).toFixed(1)), "line-quant");

    if (res.N <= 32) {
      const r = res.N <= 12 ? 4 : 2.8;
      res.profile.quantized.forEach((v, j) => {
        out.push('<circle class="dot-quant" cx="' + xOf(j / res.N).toFixed(1) +
          '" cy="' + yOf(v).toFixed(1) + '" r="' + r + '"><title>j=' + j +
          ' · u=' + v + ' (' + t("exact ", "精确解 ") + fmtExact(res.profile.exactDiscrete[j], 3) + ')</title></circle>');
      });
    }
    chart.setAttribute("viewBox", "0 0 " + W + " " + H);
    chart.setAttribute("aria-label", t(
      "Spatial profile at N = " + res.N + ", m = " + res.step + " (" + ruleLabel(res.rule) +
        "): quantized max " + res.maxVal + ", sum " + res.sum + ", exact FTCS sum " +
        fmtExact(res.exactSum, 2) + ", max nodal |exact FTCS − continuous| " + fmtExact(res.maxDiscContDiff, 3),
      "空间温度分布（N = " + res.N + "，m = " + res.step + "，" + ruleLabel(res.rule) +
        "）：量化最大值 " + res.maxVal + "、离散和 " + res.sum + "，精确 FTCS 离散和 " +
        fmtExact(res.exactSum, 2) + "，节点最大差 |精确 FTCS − 连续解| = " + fmtExact(res.maxDiscContDiff, 3)));
    chart.innerHTML = out.join("");
  }

  function renderProfileTable(res) {
    get("profile-overlap").textContent = (res.preset === "spikes" && res.step === 0) ?
      t("At m = 0, max nodal |exact FTCS − continuous| = 0.000 (continuous two-mode interpolant peaks at ≈ 1.089 between nodes).",
        "第 m = 0 步，节点最大差 |精确 FTCS − 连续解| = 0.000（连续双模态插值在节点间峰值 ≈ 1.089）。") :
      t("At m = " + res.step + ", max nodal |exact FTCS − continuous| = " + fmtExact(res.maxDiscContDiff, 3),
        "第 m = " + res.step + " 步，节点最大差 |精确 FTCS − 连续解| = " + fmtExact(res.maxDiscContDiff, 3));
    get("profile-caption").textContent = t(
      "Sampled nodes (N = " + res.N + ", m = " + res.step + ", " + ruleLabel(res.rule) + ")",
      "采样节点数值（N = " + res.N + "，m = " + res.step + "，" + ruleLabel(res.rule) + "）");
    const stride = res.N <= 8 ? 1 : (res.N % 8 === 0 ? res.N / 8 : res.N / 6);
    const rows = [];
    for (let j = 0; j <= res.N; j += stride) {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.scope = "row";
      th.textContent = j + " (" + j + "/" + res.N + ")";
      tr.append(th);
      tr.insertCell().textContent = res.profile.quantized[j].toLocaleString("en-US");
      tr.insertCell().textContent = fmtExact(res.profile.exactDiscrete[j], 3);
      tr.insertCell().textContent = fmtExact(res.profile.continuous[j], 3);
      rows.push(tr);
    }
    get("profile-rows").replaceChildren(...rows);
  }

  function renderComparison(res) {
    const shared = {
      preset: res.preset,
      N: res.N,
      step: res.step,
      continuous: res.profile.continuous,
      exactDiscrete: res.profile.exactDiscrete
    };
    const rows = [
      ...M.RULES.map(rule => {
        const r = rule === res.rule ? res : M.simulate(res.preset, res.N, rule, res.step, shared);
        return {
          active: rule === res.rule,
          name: ruleLabel(rule),
          sum: r.sum.toLocaleString("en-US") + " (" + fmtPct(r.sumDeltaPct) + ")",
          sqSum: r.sqSum.toLocaleString("en-US"),
          stepErr: r.maxStepErrUlp.toFixed(2) + (r.halfUlpHolds ? " ✓" : " ✗"),
          stepErrTitle: t(
            "Step " + r.step + ": " + r.lastStepErrUlp.toFixed(2) + " ULP · max over 1..m: " + r.maxStepErrUlp.toFixed(2) + " ULP",
            "第 " + r.step + " 步：" + r.lastStepErrUlp.toFixed(2) + " ULP · 第 1..m 步最大：" + r.maxStepErrUlp.toFixed(2) + " ULP"),
          cumErr: r.maxCumErrUlp.toFixed(3) + " / " + r.boundUlp.toFixed(2),
          state: stateText(r)
        };
      }),
      {
        active: false,
        name: t("Exact FTCS (reference)", "精确 FTCS（参照）"),
        sum: fmtExact(res.exactSum, 2) + " (" + fmtPct(100 * (res.exactSum - res.sum0) / res.sum0) + ")",
        sqSum: fmtExact(res.exactSqSum, 2),
        stepErr: "0.00",
        stepErrTitle: t("Exact discrete reference (0.00 ULP rounding error)", "精确离散参照（0.00 ULP 舍入误差）"),
        cumErr: "0.000",
        state: res.exactSum === 0 ? t("Zero eq.", "零平衡态") : t("Decaying", "持续衰减")
      }
    ];
    get("compare-caption").textContent =
      (res.preset === "spikes" ? t("Spikes [0,1,0,1,0]", "双峰 [0,1,0,1,0]") :
        t("Parabolic arch j(N−j)", "抛物拱 j(N−j)")) +
      " · N = " + res.N + " · m = " + res.step;
    get("compare-rows").replaceChildren(...rows.map(row => {
      const tr = document.createElement("tr");
      if (row.active) tr.className = "active-rule";
      const th = document.createElement("th");
      th.scope = "row";
      th.textContent = row.name;
      tr.append(th);
      const cells = [row.sum, row.sqSum, row.stepErr, row.cumErr, row.state];
      cells.forEach((cell, idx) => {
        const td = tr.insertCell();
        td.textContent = cell;
        if (idx === 2 && row.stepErrTitle) td.setAttribute("title", row.stepErrTitle);
      });
      return tr;
    }));
  }

  function explainText(res) {
    if (res.preset === "spikes" && res.rule === "ties-up") {
      if (res.step === 0) {
        return t("Step 0: two isolated spikes [0,1,0,1,0] with sum 2 and L2² = 2. Advance to step 1 to watch ties-up raise both by +50%.",
          "第 0 步：两个孤立尖峰 [0,1,0,1,0]，离散和与 L2² 均为 2。前进到第 1 步，观察 ties-up 如何让两者同时上升 +50%。");
      }
      if (res.step === 1) {
        return t("Step 1 incurred 0.50 ULP at every interior node while max stayed 1, yet discrete sum and L2² both jumped from 2 to 3 (+50%) and froze permanently.",
          "第 1 步所有内点单步误差均为 0.50 ULP 且最大值仍为 1，但离散和与 L2² 同时从 2 升至 3（+50%）并永久冻结。");
      }
      return t("First-step local error was 0.50 ULP; current-step max local error is " + res.lastStepErrUlp.toFixed(2) +
        " ULP (historical max over 1..m: " + res.maxStepErrUlp.toFixed(2) +
        " ≤ 0.50 ULP). Max stayed 1, yet discrete sum and L2² jumped from 2 to 3 (+50%) at step 1 and remain frozen.",
        "第 1 步局部误差为 0.50 ULP；当前步最大局部误差为 " + res.lastStepErrUlp.toFixed(2) +
        " ULP（第 1..m 步历史最大局部误差 " + res.maxStepErrUlp.toFixed(2) +
        " ≤ 0.50 ULP）。最大值仍为 1，但离散和与 L2² 在第 1 步从 2 升至 3（+50%）并持续冻结。");
    }
    if (res.preset === "parabola" && res.rule === "ties-up") {
      if (res.step === 0) {
        return t("Step 0: parabolic arch u_j = j(N−j) with constant second difference −2. Advance m to watch ties-up stay frozen while exact FTCS cools.",
          "第 0 步：抛物拱 u_j = j(N−j)，各内点二阶差分恒为 −2。推进步数 m，观察 ties-up 彻底冻结而精确 FTCS 持续降温。");
      }
      const tight = res.step <= res.N / 2;
      return tight ?
        t("Every interior node has constant second difference −2, so ties-up freezes the entire arch while cumulative error hits the exact m/2 ULP bound (" +
          res.boundUlp.toFixed(1) + " ULP).",
          "每个内点的二阶差分恒为 −2，ties-up 将整条抛物拱永久冻结，累计误差恰好贴紧 m/2 ULP 上界（" +
          res.boundUlp.toFixed(1) + " ULP）。") :
        t("Ties-up keeps the parabolic arch completely frozen at sum " + res.sum.toLocaleString("en-US") +
          " while exact discrete FTCS decays to " + fmtExact(res.exactSum, 1) + ".",
          "ties-up 将整条抛物拱彻底冻结在离散和 " + res.sum.toLocaleString("en-US") +
          "，而精确离散 FTCS 已衰减至 " + fmtExact(res.exactSum, 1) + "。");
    }
    if (res.rule === "floor") {
      const boundsNote = t("applicable floor bound 3m/4 = " + res.boundUlp.toFixed(2) +
        " ULP, nearest-rounding ref m/2 = " + res.nearestRefBoundUlp.toFixed(1) + " ULP",
        "floor 适用上界 3m/4 = " + res.boundUlp.toFixed(2) +
        " ULP，最近舍入参考阈值 m/2 = " + res.nearestRefBoundUlp.toFixed(1) + " ULP");
      const errDetail = res.step === 0 ? boundsNote :
        t("step " + res.step + ": " + res.lastStepErrUlp.toFixed(2) + " ULP, historical max over 1..m: " +
          res.maxStepErrUlp.toFixed(2) + " ULP; " + boundsNote,
          "第 " + res.step + " 步局部误差 " + res.lastStepErrUlp.toFixed(2) + " ULP，第 1..m 步历史最大 " +
          res.maxStepErrUlp.toFixed(2) + " ULP；" + boundsNote);
      return res.decayedToZero ?
        t("Floor rounding decays the rod all the way to 0, violating the ≤ 0.50 ULP nearest-rounding contract whenever 3/4 remainders occur (" +
          errDetail + ").",
          "向下截断使整根杆衰减到 0，但只要出现 3/4 余数就会突破 ≤ 0.50 ULP 最近舍入契约（" +
          errDetail + "）。") :
        t("Floor rounding forces cooling downward, but breaks the ≤ 0.50 ULP nearest-rounding contract whenever a 3/4 remainder occurs (" +
          errDetail + ").",
          "向下截断强制降温，但只要四分余数为 3/4 就会突破 ≤ 0.50 ULP 最近舍入契约（" +
          errDetail + "）。");
    }
    if (res.decayedToZero) {
      return t("Half-to-even obeys ≤ 0.50 ULP and rounds 1/2 ties toward even 0 here, extinguishing the spikes completely.",
        "银行家舍入满足 ≤ 0.50 ULP，此处将 1/2 舍向偶数 0，使双峰彻底衰减归零。");
    }
    if (res.preset === "spikes") {
      return t("Step 0: on [0,1,0,1,0], every interior node evaluates to 1/2. Half-to-even obeys ≤ 0.50 ULP and rounds 1/2 toward even 0, so step 1 decays to 0 everywhere.",
        "第 0 步：在 [0,1,0,1,0] 上，各内点精确值均为 1/2。银行家舍入满足 ≤ 0.50 ULP 并将 1/2 舍向偶数 0，因此第 1 步全杆直接归零。");
    }
    return res.frozen ?
      t("Even half-to-even (banker's rounding) satisfies ≤ 0.50 ULP yet still freezes at a non-zero plateau (sum " +
        res.sum.toLocaleString("en-US") + " vs exact " + fmtExact(res.exactSum, 1) + ").",
        "即使改用银行家舍入（half-to-even），满足 ≤ 0.50 ULP 仍会冻结在非零平台（离散和 " +
        res.sum.toLocaleString("en-US") + "，精确值 " + fmtExact(res.exactSum, 1) + "）。") :
      t("Half-to-even obeys ≤ 0.50 ULP: every initial interior numerator is 4 u_j − 2 ≡ 2 (mod 4) (a .5 half-tie), so step 1 lowers odd-valued nodes by 1 to the nearest even integer while leaving even-valued nodes unchanged; subsequent steps relax further until reaching a lower frozen plateau.",
        "银行家舍入满足 ≤ 0.50 ULP：初始各内点分子均为 4 u_j − 2 ≡ 2 (mod 4)（.5 半值平局），因此第 1 步将奇数值节点减 1 舍入至最近偶数而偶数值节点不变；后续步继续弛豫直至锁死在更低的冻结平台。");
  }

  function draw(writeURL = true) {
    const res = M.simulate(state.preset, state.N, state.rule, state.step);
    const gap = res.preset === "parabola" && res.rule === "ties-up" ? M.parabolaGap(res.N, res.step) : null;
    const hash = M.formatHash(state);
    const path = "heat-dissipation.html" + hash;
    if (writeURL) history.replaceState(null, "", hash);
    const nextPath = !writeURL && location.hash === "#stationary" ? "heat-dissipation.html#stationary" : path;
    get("language").href = pageURL(nextPath, lang === "en" ? "zh" : "en");
    const url = new URL(path, "https://ephemeral6.github.io/OpenSciLang/" + (lang === "zh" ? "zh/" : ""));
    if (lang === "en") url.searchParams.set("lang", "en");

    record = {
      experiment: url.href,
      kernel: "kernel/heat/src/lib.rt",
      fourier_number: "1/4",
      preset: res.preset,
      N: res.N,
      rule: res.rule,
      step: res.step,
      t: res.t,
      sum: res.sum,
      sum_delta_pct: res.sumDeltaPct,
      exact_sum: res.exactSum,
      sq_sum: res.sqSum,
      sq_sum_delta_pct: res.sqSumDeltaPct,
      exact_sq_sum: res.exactSqSum,
      max_val: res.maxVal,
      last_step_err_ulp: res.lastStepErrUlp,
      max_step_err_ulp: res.maxStepErrUlp,
      max_cum_err_ulp: res.maxCumErrUlp,
      exact_parabola_gap_ulp: gap,
      max_disc_cont_diff: res.maxDiscContDiff,
      rule_step_bound_ulp: res.ruleStepBoundUlp,
      bound_ulp: res.boundUlp,
      nearest_rounding_ref_bound_ulp: res.nearestRefBoundUlp,
      half_ulp_holds: res.halfUlpHolds,
      frozen: res.frozen,
      profile: res.profile
    };

    get("feedback").textContent = "";
    get("manual").hidden = true;
    for (const btn of presetButtons) btn.setAttribute("aria-pressed", String(btn.dataset.preset === state.preset));
    for (const btn of ruleButtons) btn.setAttribute("aria-pressed", String(btn.dataset.rule === state.rule));
    gridSelect.value = String(state.N);
    gridSelect.disabled = state.preset === "spikes";
    stepInput.value = String(state.step);
    stepInput.style.setProperty("--position", (100 * state.step / M.UI_MAX_STEP) + "%");
    stepDown.disabled = state.step <= 0;
    stepUp.disabled = state.step >= M.UI_MAX_STEP;
    get("step-out").textContent = "m = " + res.step + " · t = " + fmtTime(res.t);

    const badge = get("state-badge");
    badge.textContent = stateText(res);
    badge.className = "badge " + (res.frozen ? "warn" : "ok");

    get("m-max").textContent = fmtNum(res.maxVal, 0);
    get("m-max-sub").textContent = t("init ", "初值 ") + fmtNum(res.maxVal0, 0) + t(" (≤ init ✓)", "（≤ 初值 ✓）");
    get("m-sum").textContent = fmtNum(res.sum, 0);
    get("m-sum-sub").textContent = fmtPct(res.sumDeltaPct) + " · " + t("ex ", "精确 ") + fmtExact(res.exactSum, 1);
    get("m-sum-card").classList.toggle("alert", res.sum > res.sum0);
    get("m-sq").textContent = fmtNum(res.sqSum, 0);
    get("m-sq-sub").textContent = fmtPct(res.sqSumDeltaPct) + " · " + t("ex ", "精确 ") + fmtExact(res.exactSqSum, 1);
    get("m-sq-card").classList.toggle("alert", res.sqSum > res.sqSum0);
    const histBadge = res.halfUlpHolds ? "(≤ 0.50 ✓)" : "(> 0.50 ✗)";
    const stepBadge = res.lastStepErrUlp <= 0.5 ? "(≤ 0.50 ✓)" : "(> 0.50 ✗)";
    get("m-step-err").textContent = res.maxStepErrUlp.toFixed(2) + " ULP " + histBadge;
    get("m-step-err-sub").textContent = res.step === 0 ?
      t("step 0: 0.00 (≤ 0.50 ✓)", "第 0 步: 0.00 (≤ 0.50 ✓)") :
      t("step " + res.step + ": " + res.lastStepErrUlp.toFixed(2) + " " + stepBadge,
        "第 " + res.step + " 步: " + res.lastStepErrUlp.toFixed(2) + " " + stepBadge);
    get("m-step-card").classList.toggle("alert", !res.halfUlpHolds);
    get("m-cum-err").textContent = res.maxCumErrUlp.toFixed(3) + " ULP";
    get("m-cum-err-sub").textContent = res.rule === "floor" ?
      t("bound 3m/4 = " + res.boundUlp.toFixed(2) + " (nearest-rounding ref m/2 = " + res.nearestRefBoundUlp.toFixed(1) + ")",
        "上界 3m/4 = " + res.boundUlp.toFixed(2) + "（最近舍入参考 m/2 = " + res.nearestRefBoundUlp.toFixed(1) + "）") :
      t("bound m/2 = " + res.boundUlp.toFixed(2), "上界 m/2 = " + res.boundUlp.toFixed(2));
    if (gap) {
      const strict = gap.numerator !== "0";
      const delta = gap.numerator + "/" + gap.denominator;
      get("m-cum-err-sub").textContent += strict
        ? t(" · Strictly below m/2 by ", " · 严格小于 m/2，差值为 ") + delta + " ULP"
        : t(" · Exact equality", " · 精确取等");
      if (strict && res.maxCumErrUlp.toFixed(3) === res.boundUlp.toFixed(3)) {
        get("m-cum-err").textContent = "< " + res.boundUlp.toFixed(3) + " ULP";
      }
    }
    get("m-cum-card").classList.toggle("alert", res.maxCumErrUlp > res.boundUlp + 1e-12);
    get("m-state").textContent = stateText(res);
    get("m-state-sub").textContent = res.frozen ? t("non-zero fixed point", "非零不动点") :
      res.decayedToZero ? t("all nodes 0", "全节点归零") : t("still changing", "仍在演化");
    get("m-state-card").classList.toggle("alert", res.frozen);

    get("explain").textContent = explainText(res);
    renderChart(res);
    renderProfileTable(res);
    renderComparison(res);
  }

  function restore() {
    const parsed = M.parseHash(location.hash);
    if (parsed) {
      state = parsed;
      if (parsed.preset === "parabola") lastParabolaN = parsed.N;
    } else if (!location.hash || location.hash.startsWith("#h1/")) {
      state = {...DEFAULTS};
    }
    draw(false);
  }

  for (const btn of presetButtons) {
    btn.onclick = () => {
      const next = btn.dataset.preset;
      if (next === state.preset) return;
      if (next === "spikes") {
        lastParabolaN = state.N;
        state = {preset: "spikes", N: 4, rule: state.rule, step: state.step === 0 ? 1 : Math.min(state.step, 10)};
      } else {
        state = {preset: "parabola", N: lastParabolaN, rule: state.rule, step: state.step <= 1 ? 16 : state.step};
      }
      draw();
    };
  }
  for (const btn of ruleButtons) {
    btn.onclick = () => {
      if (btn.dataset.rule === state.rule) return;
      state.rule = btn.dataset.rule;
      draw();
    };
  }
  gridSelect.onchange = () => {
    state.N = Number(gridSelect.value);
    if (state.preset === "parabola") lastParabolaN = state.N;
    draw();
  };
  stepInput.oninput = () => {
    state.step = Number(stepInput.value);
    draw();
  };
  stepDown.onclick = () => {
    if (state.step <= 0) return;
    state.step -= 1;
    draw();
  };
  stepUp.onclick = () => {
    if (state.step >= M.UI_MAX_STEP) return;
    state.step += 1;
    draw();
  };
  get("reset").onclick = () => {
    state = {...DEFAULTS};
    lastParabolaN = DEFAULTS.N;
    draw();
  };
  get("copy-state").onclick = async () => {
    const selection = record;
    try {
      await navigator.clipboard.writeText(selection.experiment);
      if (record === selection) get("feedback").textContent = t("Experiment link copied.", "已复制实验链接。");
    } catch {
      if (record !== selection) return;
      const link = get("manual");
      link.value = selection.experiment;
      link.hidden = false;
      link.focus();
      link.select();
    }
  };
  get("save-result").onclick = () => {
    const link = document.createElement("a");
    link.download = "openscilang-heat-" + state.preset + "-N" + state.N + "-" + state.rule + "-m" + state.step + ".json";
    link.href = URL.createObjectURL(new Blob([JSON.stringify(record, null, 2) + "\n"], {type: "application/json"}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  };

  document.addEventListener?.("click", event => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const toggle = get("language");
    if (!toggle || (event.target !== toggle && !toggle.contains?.(event.target))) return;
    if (location.hash === "#stationary") return;
    const hash = M.formatHash(state);
    if (location.hash !== hash) history.replaceState(null, "", hash);
  }, {capture: true});

  restore();
  addEventListener("hashchange", restore);
  for (const id of ["controls", "results", "ledger"]) get(id).hidden = false;
})();
