"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const M = require("../web/experiments/sparc-rar-model.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

function approx(actual, expected, tol = 1e-6, label = "") {
  assert.ok(
    Number.isFinite(actual) && Math.abs(actual - expected) <= tol,
    `${label}: expected ${expected} ± ${tol}, got ${actual}`
  );
}

// Complex-step derivative verification for smooth real-analytic functions:
// f'(x) = Im(f(x + i*h)) / h with h = 1e-30 (zero subtractive cancellation!).
function complexStepMls(x, g0) {
  const h = 1e-30;
  // sqrt(x + i*h) ≈ sqrt(x) + i * h / (2*sqrt(x))
  const zr = Math.sqrt(x / g0);
  const zi = h / (2 * g0 * zr);
  // exp(-z) = exp(-zr) * (cos(zi) - i*sin(zi))
  const e = Math.exp(-zr);
  const dr = 1 - e * Math.cos(zi); // Re(1 - exp(-z))
  const di = e * Math.sin(zi);     // Im(1 - exp(-z))
  // (x + i*h) / (dr + i*di)
  const denom2 = dr * dr + di * di;
  const yr = (x * dr + h * di) / denom2;
  const yi = (h * dr - x * di) / denom2;
  const dy = yi / h;
  return {y: yr, dy, slope: (x * dy) / yr};
}

test("all 10 Table 1 ESR formulas match independent formulas and analytical derivatives", () => {
  assert.equal(M.MODELS.length, 10);
  const direct = {
    "rank-1": x => 0.84 * (Math.pow(Math.abs(-0.02 + x), 0.38) + x),
    "rank-2": x => Math.pow(Math.abs(Math.pow(0.64, x) - 0.99), 0.36) + x,
    "rank-3": x => Math.pow(140, Math.pow(Math.abs(0.02 - x), 0.14) - 0.89),
    "rank-4": x => Math.pow(Math.abs(0.35 * (-0.02 + x)), 0.34) + x,
    "rank-5": x => Math.pow(Math.abs(-0.30 - Math.pow(Math.abs(0.02 - x), 0.42)), 2.14),
    "rank-6": x => Math.sqrt(x) * Math.exp(0.5 * Math.pow(Math.abs(-0.02 + x), 0.36)),
    "rank-7": x => Math.pow(Math.pow(1.87, x) / x, -0.52) + x,
    "rank-8": x => Math.sqrt(Math.abs(-0.0018 + x)) + 0.72 * x,
    "rank-9": x => Math.pow(Math.abs(-0.22 + Math.pow(x, -0.25)), -2.14),
    "rank-10": x => Math.pow(Math.sqrt(x) + 1 / x, -0.53) + x
  };
  const probes = [0.005, 0.05, 0.5, 2.0, 25.0];
  for (const id of M.RANK_IDS) {
    for (const x of probes) {
      const ev = M.evaluateModel(id, x);
      const refY = direct[id](x);
      approx(ev.y, refY, 1e-11 * Math.max(1, refY), `${id} y(${x})`);
      approx(ev.boost, refY / x, 1e-11 * Math.max(1, refY / x), `${id} boost(${x})`);
      const h = 1e-7 * x;
      const fd = (direct[id](x + h) - direct[id](x - h)) / (2 * h);
      approx(ev.dy, fd, 1e-5 * Math.max(1, Math.abs(fd)), `${id} dy(${x})`);
      approx(ev.slope, (x * ev.dy) / ev.y, 1e-11, `${id} slope(${x})`);
    }
  }
});

test("both MLS curves (g0 = 1 and g0 = 1.13) match complex-step values, derivatives, and slopes", () => {
  const xs = [1e-6, 0.00832, 0.05, 0.5, 1.0, 1.13, 10.0, 65.4, 1e3];
  for (const g0 of [1.0, 1.13]) {
    for (const x of xs) {
      const ref = complexStepMls(x, g0);
      approx(M.mlsValue(x, g0), ref.y, 1e-12 * Math.max(1, ref.y), `MLS(g0=${g0}) y(${x})`);
      approx(M.mlsDerivative(x, g0), ref.dy, 1e-12 * Math.max(1, Math.abs(ref.dy)), `MLS(g0=${g0}) dy(${x})`);
      approx(M.mlsSlope(x, g0), ref.slope, 1e-12, `MLS(g0=${g0}) slope(${x})`);
      assert.ok(M.mlsDerivative(x, g0) > 0, `MLS(g0=${g0}) dy(${x}) must be strictly positive`);
      assert.ok(M.mlsSlope(x, g0) > 0.5 && M.mlsSlope(x, g0) < 1.0, `MLS(g0=${g0}) slope(${x}) in (0.5, 1)`);
    }
  }
  for (const [kind, g0] of [["mls-unit", 1.0], ["mls-fit", 1.13]]) {
    const pts = M.sampleReference(kind, {count: 32});
    assert.equal(pts.length, 32);
    for (const pt of pts) {
      const ref = complexStepMls(pt.x, g0);
      approx(pt.y, ref.y, 1e-11 * Math.max(1, ref.y), `${kind} sample y`);
      approx(pt.dy, ref.dy, 1e-11 * Math.max(1, Math.abs(ref.dy)), `${kind} sample dy`);
      approx(pt.slope, ref.slope, 1e-11, `${kind} sample slope`);
    }
  }
});

test("all 10 Table 1 models + MLS_FIT match exact printed metadata, DL, limits, singularities, and criteria", () => {
  const expectedTable1 = [
    {
      id: "rank-1", rank: 1, complexity: 9, probability: 9.3e-1, probabilityText: "9.3×10⁻¹",
      formula: "y = θ₀(|θ₁ + x|^θ₂ + x)",
      params: [0.84, -0.02, 0.38],
      dl: {resid: -1279.1, func: 14.5, param: 14.0, total: -1250.6},
      tableB1: {sMinus: "0", sPlus: "θ₂ (θ₂ ≥ 1) else 1"},
      y0: 0.84 * Math.pow(0.02, 0.38), sMinus: 0, sPlus: 1, highBoost: 0.84,
      singType: "cusp", singX: 0.02,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-2", rank: 2, complexity: 9, probability: 6.4e-2, probabilityText: "6.4×10⁻²",
      formula: "y = ||θ₁|ˣ + θ₀|^θ₂ + x",
      params: [-0.99, 0.64, 0.36],
      dl: {resid: -1279.9, func: 12.5, param: 19.6, total: -1247.9},
      tableB1: {sMinus: "0", sPlus: "1 if |θ₁| ≤ 1 or (|θ₁| > 1, θ₂ ≤ 0) else ∞"},
      y0: Math.pow(0.01, 0.36), sMinus: 0, sPlus: 1, highBoost: 1,
      singType: "cusp", singX: Math.log(0.99) / Math.log(0.64),
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-3", rank: 3, complexity: 9, probability: 2.0e-3, probabilityText: "2.0×10⁻³",
      formula: "y = |θ₀|^(|θ₁ − x|^θ₂ − θ₃)",
      params: [-140.0, 0.02, 0.14, 0.89],
      dl: {resid: -1276.4, func: 12.5, param: 19.5, total: -1244.4},
      tableB1: {sMinus: "0", sPlus: "∞ (|θ₀| > 1, θ₂ > 0); −∞ (0 < |θ₀| < 1, θ₂ > 0); 0 otherwise"},
      y0: Math.pow(140, Math.pow(0.02, 0.14) - 0.89), sMinus: 0, sPlus: Infinity, highBoost: Infinity,
      singType: "cusp", singX: 0.02,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-4", rank: 4, complexity: 9, probability: 1.4e-4, probabilityText: "1.4×10⁻⁴",
      formula: "y = |θ₀(θ₁ + x)|^θ₂ + x",
      params: [0.35, -0.02, 0.34],
      dl: {resid: -1268.9, func: 14.5, param: 12.7, total: -1241.7},
      tableB1: {sMinus: "0", sPlus: "θ₂ (θ₂ ≥ 1) else 1"},
      y0: Math.pow(0.35 * 0.02, 0.34), sMinus: 0, sPlus: 1, highBoost: 1,
      singType: "cusp", singX: 0.02,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-5", rank: 5, complexity: 9, probability: 1.0e-5, probabilityText: "1.0×10⁻⁵",
      formula: "y = |θ₀ − |θ₁ − x|^θ₂|^θ₃",
      params: [-0.30, 0.02, 0.42, 2.14],
      dl: {resid: -1271.1, func: 12.5, param: 19.5, total: -1239.1},
      tableB1: {sMinus: "0", sPlus: "θ₂θ₃ (θ₂ ≥ 0) else 0"},
      y0: Math.pow(0.30 + Math.pow(0.02, 0.42), 2.14), sMinus: 0, sPlus: 0.42 * 2.14, highBoost: 0,
      singType: "cusp", singX: 0.02,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-6", rank: 6, complexity: 9, probability: 1.5e-9, probabilityText: "1.5×10⁻⁹",
      formula: "y = √x · exp(|θ₀ + x|^θ₁ / 2)",
      params: [-0.02, 0.36],
      dl: {resid: -1257.9, func: 17.5, param: 10.0, total: -1230.3},
      tableB1: {sMinus: "1/2", sPlus: "1/2 (θ₁ ≤ 0) else ∞"},
      y0: 0, sMinus: 0.5, sPlus: Infinity, highBoost: Infinity,
      singType: "cusp", singX: 0.02,
      criteria: {
        zeroFloor: true, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-7", rank: 7, complexity: 9, probability: 2.4e-10, probabilityText: "2.4×10⁻¹⁰",
      formula: "y = (|θ₀|ˣ / x)^θ₁ + x",
      params: [1.87, -0.52],
      dl: {resid: -1250.6, func: 14.5, param: 7.6, total: -1228.5},
      tableB1: {
        sMinus: "−θ₁ (θ₁ ≥ −1) else 1",
        sPlus: "1 ((|θ₀| > 1, θ₁ ≤ 0) or (0 < |θ₀| < 1, θ₁ ≥ 0) or (|θ₀| = 1, θ₁ ≥ −1)); −θ₁ (|θ₀| = 1, θ₁ < −1); 1 + 0^θ₁ θ₁(−∞) (θ₀ = 0); ∞ otherwise"
      },
      y0: 0, sMinus: 0.52, sPlus: 1, highBoost: 1,
      singType: null, singX: null,
      criteria: {
        zeroFloor: true, globallySmooth: true, globallyMonotone: true,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: true, strictMondPass: false
      }
    },
    {
      id: "rank-8", rank: 8, complexity: 8, probability: 1.8e-10, probabilityText: "1.8×10⁻¹⁰",
      formula: "y = √|θ₀ + x| + θ₁x",
      params: [-0.0018, 0.72],
      dl: {resid: -1245.6, func: 12.9, param: 4.5, total: -1228.2},
      tableB1: {sMinus: "0", sPlus: "1"},
      y0: Math.sqrt(0.0018), sMinus: 0, sPlus: 1, highBoost: 0.72,
      singType: "cusp", singX: 0.0018,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-9", rank: 9, complexity: 8, probability: 9.6e-11, probabilityText: "9.6×10⁻¹¹",
      formula: "y = |θ₀ + x^(−1/4)|^θ₁",
      params: [-0.22, -2.14],
      dl: {resid: -1251.1, func: 14.3, param: 9.2, total: -1227.6},
      tableB1: {sMinus: "−θ₁ / 4", sPlus: "0"},
      y0: 0, sMinus: 2.14 / 4, sPlus: 0, highBoost: 0,
      singType: "pole", singX: Math.pow(0.22, -4),
      criteria: {
        zeroFloor: true, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-10", rank: 10, complexity: 9, probability: 8.2e-11, probabilityText: "8.2×10⁻¹¹",
      formula: "y = (√x + 1/x)^θ₀ + x",
      params: [-0.53],
      dl: {resid: -1248.3, func: 16.1, param: 4.8, total: -1227.4},
      tableB1: {sMinus: "−θ₀ (θ₀ ≥ −1) else 1", sPlus: "θ₀/2 (θ₀ ≥ 2) else 1"},
      y0: 0, sMinus: 0.53, sPlus: 1, highBoost: 1,
      singType: null, singX: null,
      criteria: {
        zeroFloor: true, globallySmooth: true, globallyMonotone: true,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: true, strictMondPass: false
      }
    }
  ];

  for (const exp of expectedTable1) {
    const m = M.getModel(exp.id);
    assert.equal(m.rank, exp.rank, exp.id);
    assert.equal(m.formula, exp.formula, `${exp.id} formula`);
    assert.equal(m.complexity, exp.complexity, `${exp.id} complexity`);
    assert.equal(m.probability, exp.probability, `${exp.id} probability`);
    assert.equal(m.probabilityText, exp.probabilityText, `${exp.id} probabilityText`);
    assert.deepEqual([...m.params], exp.params, `${exp.id} params`);
    assert.deepEqual({...m.dl}, exp.dl, `${exp.id} dl`);
    assert.deepEqual({...m.tableB1}, exp.tableB1, `${exp.id} tableB1`);
    approx(m.fittedLimits.y0, exp.y0, 1e-12, `${exp.id} y0`);
    approx(m.fittedLimits.sMinus, exp.sMinus, 1e-12, `${exp.id} sMinus`);
    if (exp.sPlus === Infinity) assert.equal(m.fittedLimits.sPlus, Infinity, `${exp.id} sPlus`);
    else approx(m.fittedLimits.sPlus, exp.sPlus, 1e-12, `${exp.id} sPlus`);
    if (exp.highBoost === Infinity) assert.equal(m.fittedLimits.highBoost, Infinity, `${exp.id} highBoost`);
    else approx(m.fittedLimits.highBoost, exp.highBoost, 1e-12, `${exp.id} highBoost`);
    assert.equal(m.singularity.type, exp.singType, `${exp.id} singularity.type`);
    if (exp.singX === null) assert.equal(m.singularity.x, null, `${exp.id} singularity.x`);
    else approx(m.singularity.x, exp.singX, 1e-12, `${exp.id} singularity.x`);
    assert.deepEqual({...m.criteria}, exp.criteria, `${exp.id} full criteria`);
    // Verify cusp/pole singularity is actually singular under evaluateModel
    if (exp.singX !== null) {
      const nonDyadicSing = exp.id === "rank-2" || exp.id === "rank-9";
      const atSing = nonDyadicSing
        ? M.evaluateModel(exp.id, exp.singX, {atAnalyticalSingularity: true})
        : M.evaluateModel(exp.id, exp.singX);
      assert.equal(atSing.singular, true, `${exp.id} must be singular at ${exp.singX}`);
      assert.equal(atSing.dy, null, `${exp.id} dy must be null at singularity`);
      assert.equal(atSing.slope, null, `${exp.id} slope must be null at singularity`);
      if (exp.id === "rank-2") {
        // Transcendental cusp ln(0.99)/ln(0.64) is never zeroed by its rounded binary64 coordinate
        const finAtCusp = M.evaluateModel("rank-2", exp.singX);
        assert.equal(finAtCusp.singular, false, "Rank 2 float64 approximation of ln(0.99)/ln(0.64) must evaluate finite");
        assert.ok(Number.isFinite(finAtCusp.y) && Number.isFinite(finAtCusp.dy) && Number.isFinite(finAtCusp.slope));
      }
      if (exp.id === "rank-9") {
        // Non-dyadic pole 0.22^-4 = 6250000/14641 is never zeroed by any finite binary64 float
        const finAtPole = M.evaluateModel("rank-9", exp.singX);
        assert.equal(finAtPole.singular, false, "Rank 9 float64 approximation of 0.22^-4 must evaluate finite");
        assert.ok(Number.isFinite(finAtPole.y) && finAtPole.y > 1e39);
      }
    }
  }
  assert.deepEqual({...M.getModel("rank-2").tableB1}, {
    sMinus: "0",
    sPlus: "1 if |θ₁| ≤ 1 or (|θ₁| > 1, θ₂ ≤ 0) else ∞"
  });

  assert.equal(M.MLS_FIT.g0, 1.13);
  assert.equal(M.MLS_FIT.complexity, 9);
  assert.equal(M.MLS_FIT.probability, 6.7e-26);
  assert.deepEqual({...M.MLS_FIT.dl}, {resid: -1212.8, func: 16.1, param: 3.9, total: -1192.7});
});

test("MLS unit and fitted baselines and all 20 SPARC max dex deviations match refined continuous values", () => {
  const expectedDex = {
    "rank-1": [0.955553, 0.980314],
    "rank-2": [0.855896, 0.880550],
    "rank-3": [1.090916, 1.115677],
    "rank-4": [0.879832, 0.904593],
    "rank-5": [0.299823, 0.324583],
    "rank-6": [0.070023, 0.069941],
    "rank-7": [0.044545, 0.046161],
    "rank-8": [0.073970, 0.074052],
    "rank-9": [0.068757, 0.068675],
    "rank-10": [0.044818, 0.064110]
  };
  for (const m of M.MODELS) {
    const [u, f] = expectedDex[m.id];
    approx(m.maxDex.unit, u, 2e-6, `${m.id} maxDex unit`);
    approx(m.maxDex.fit, f, 2e-6, `${m.id} maxDex fit`);
  }
  // Stationary-point dex refinement must find the continuous peak (>= 0.04454548), above the coarse grid.
  assert.ok(
    M.getModel("rank-7").maxDex.unit >= 0.04454548,
    `Rank 7 unit dex must reflect stationary-point refinement (>= 0.04454548), got ${M.getModel("rank-7").maxDex.unit}`
  );
  approx(M.MLS_UNIT.maxDex.fit, 0.025382, 2e-6, "unit vs fit MLS dex");
  approx(M.mlsSlope(1e-8, 1.0), 0.5, 1e-4, "MLS deep-MOND slope");
  approx(M.mlsSlope(1e4, 1.0), 1.0, 1e-6, "MLS Newtonian slope");
  approx(M.mlsValue(1.0, 1.13), 1 / (1 - Math.exp(-Math.sqrt(1 / 1.13))), 1e-12, "Fitted MLS g0=1.13");
});

test("Rank 7 and Rank 10 exact derivative minima prove global strict monotonicity with true conservative lower bounds", () => {
  const r7 = M.getModel("rank-7");
  const r10 = M.getModel("rank-10");
  approx(r7.derivativeMin.x, 3.813075492519386, 1e-9, "Rank 7 deriv min x");
  approx(r7.derivativeMin.dy, 0.890356688751864, 1e-9, "Rank 7 deriv min dy");
  approx(r10.derivativeMin.x, 3.049508598879798, 1e-9, "Rank 10 deriv min x");
  approx(r10.derivativeMin.dy, 0.968966213457257, 1e-9, "Rank 10 deriv min dy");

  // Explicitly verify the conservative lower bounds are true and the old rounded bounds were false
  assert.ok(r7.derivativeMin.dy > 0.8903 && r7.derivativeMin.dy < 0.8904);
  assert.ok(r10.derivativeMin.dy > 0.9689 && r10.derivativeMin.dy < 0.9690);

  // Verify Rank 10 exact quadratic condition 2.53 t^2 - 13.12 t - 1.88 = 0 (t = x^(3/2))
  const t10 = Math.pow(r10.derivativeMin.x, 1.5);
  approx(2.53 * t10 * t10 - 13.12 * t10 - 1.88, 0, 1e-12, "Rank 10 quadratic root residual");

  // Rank 10 extreme-domain derivative stability (x = 1e-200 and x = 1e200)
  const r10Tiny = M.evaluateModel("rank-10", 1e-200);
  assert.equal(r10Tiny.singular, false);
  assert.ok(Number.isFinite(r10Tiny.y) && Number.isFinite(r10Tiny.dy) && Number.isFinite(r10Tiny.slope));
  approx(r10Tiny.dy, 5.3e93, 1e84, "Rank 10 dy(1e-200)");
  approx(r10Tiny.slope, 0.53, 1e-12, "Rank 10 slope(1e-200)");
  const r10Huge = M.evaluateModel("rank-10", 1e200);
  assert.equal(r10Huge.singular, false);
  approx(r10Huge.dy, 1.0, 1e-12, "Rank 10 dy(1e200)");
  approx(r10Huge.slope, 1.0, 1e-12, "Rank 10 slope(1e200)");

  for (const [id, minDy] of [["rank-7", r7.derivativeMin.dy], ["rank-10", r10.derivativeMin.dy]]) {
    for (let e = -6; e <= 6; e += 0.25) {
      const ev = M.evaluateModel(id, Math.pow(10, e));
      assert.ok(ev.dy >= minDy - 1e-12, `${id} derivative below global min at 10^${e}`);
      assert.ok(ev.y >= ev.x, `${id} fell sub-Newtonian at 10^${e}`);
    }
  }
  const summary = M.summaryTable();
  assert.equal(summary.counts.physical_pass, 2);
  assert.equal(summary.counts.strict_mond_pass, 0);
  assert.equal(summary.counts.zero_baryon_floor_models, 6);
  approx(summary.printed_weights.passing_models, 3.22e-10, 1e-14, "passing weight");
  approx(summary.printed_weights.floor_models, 0.99615000018, 1e-12, "floor weight");
});

test("Rank 9 infinite pole at 426.8834 splits curve segments strictly across the pole", () => {
  const r9 = M.getModel("rank-9");
  const xPole = r9.singularity.x;
  approx(xPole, 426.883409603, 1e-6, "Rank 9 pole x");
  assert.equal(r9.singularity.type, "pole");
  approx(r9.asymptoteHigh, 25.539680681, 1e-6, "Rank 9 high asymptote");

  const segs = M.sampleCurve("rank-9", {count: 340});
  assert.equal(segs.length, 2, "Rank 9 must split into exactly 2 segments across its pole");
  assert.ok(segs[0].length > 10 && segs[1].length > 10);
  for (const pt of segs[0]) assert.ok(pt.x < xPole, `left segment point ${pt.x} must be < pole ${xPole}`);
  for (const pt of segs[1]) assert.ok(pt.x > xPole, `right segment point ${pt.x} must be > pole ${xPole}`);
  assert.ok(segs[0][segs[0].length - 1].x < xPole && segs[1][0].x > xPole);

  // Also verify Rank 2 custom interior pole splits strictly across x_pole = 1
  const r2PoleSegs = M.sampleRank2Curve([-0.5, 0.5, -1], {count: 200});
  assert.equal(r2PoleSegs.length, 2, "Rank 2 interior pole must split into 2 segments");
  for (const pt of r2PoleSegs[0]) assert.ok(pt.x < 1.0);
  for (const pt of r2PoleSegs[1]) assert.ok(pt.x > 1.0);

  // Verify cusped models include exact cusp point in a single continuous segment
  for (const id of ["rank-1", "rank-2", "rank-8"]) {
    const xc = M.getModel(id).singularity.x;
    const cSegs = M.sampleCurve(id, {count: 200});
    assert.equal(cSegs.length, 1, `${id} cusp should remain 1 continuous segment`);
    assert.ok(cSegs[0].some(pt => Math.abs(pt.x - xc) < 1e-12 * xc), `${id} samples must include exact cusp ${xc}`);
  }

  const above1 = M.evaluateModel("rank-9", 600);
  const above2 = M.evaluateModel("rank-9", 10000);
  const above3 = M.evaluateModel("rank-9", 1e8);
  assert.ok(above1.y > above2.y && above2.y > above3.y && above3.y > r9.asymptoteHigh);
  assert.ok(above1.dy < 0 && above2.dy < 0);
  approx(above2.slope, -0.445833333, 1e-5, "Rank 9 slope at 1e4");
  approx(r9.subNewtonianIntervals[0][0], 9.338655361, 1e-6, "Rank 9 sub-Newtonian start");
  approx(r9.subNewtonianIntervals[0][1], 38.120018765, 1e-6, "Rank 9 sub-Newtonian end");
  approx(r9.subNewtonianIntervals[1][0], 960.831369783, 1e-6, "Rank 9 permanent sub-Newtonian");
});

test("sub-Newtonian crossings and zero-baryon floors match exact benchmark roots across all 10 models", () => {
  const expectedIntervals = {
    "rank-1": [[0.019999569626374, 0.020000430422374], [14.493714597846, Infinity]],
    "rank-2": [],
    "rank-3": [[0.019999936072035, 0.020000063933971]],
    "rank-4": [],
    "rank-5": [[9.8193729343741, Infinity]],
    "rank-6": [[9.3023472984909, 29.971259414221]],
    "rank-7": [],
    "rank-8": [[0.0017997460556679, 0.0018002540877185], [12.753301786729, Infinity]],
    "rank-9": [[9.3386553610239, 38.120018764598], [960.83136978284, Infinity]],
    "rank-10": []
  };
  for (const id of M.RANK_IDS) {
    const ivs = M.getModel(id).subNewtonianIntervals;
    const exp = expectedIntervals[id];
    assert.equal(ivs.length, exp.length, `${id} subNewtonianIntervals count`);
    for (let i = 0; i < exp.length; i++) {
      const [lo, hi] = ivs[i];
      assert.ok(hi > lo, `${id} interval[${i}] must have strictly positive width (${lo}, ${hi})`);
      const tolLo = 1e-10 * Math.max(1e-3, exp[i][0]);
      approx(lo, exp[i][0], tolLo, `${id} interval[${i}] start`);
      approx(M.evaluateModel(id, lo).y, lo, 1e-10 * Math.max(1, lo), `${id} y(lo) == lo`);
      if (exp[i][1] === Infinity) {
        assert.equal(hi, Infinity, `${id} interval[${i}] end`);
      } else {
        const tolHi = 1e-10 * Math.max(1e-3, exp[i][1]);
        approx(hi, exp[i][1], tolHi, `${id} interval[${i}] end`);
        approx(M.evaluateModel(id, hi).y, hi, 1e-10 * Math.max(1, hi), `${id} y(hi) == hi`);
      }
      const mid = hi === Infinity ? lo * 2 : 0.5 * (lo + hi);
      assert.ok(M.evaluateModel(id, mid).y < mid, `${id} interval[${i}] interior mid=${mid} must satisfy y(mid) < mid`);
    }
  }
  const r1 = M.getModel("rank-1");
  approx(r1.fittedLimits.y0, 0.189964, 2e-6, "Rank 1 y(0+)");
  approx(M.getModel("rank-2").fittedLimits.y0, 0.190546, 2e-6, "Rank 2 y(0+)");
  approx(M.getModel("rank-2").singularity.x, 0.022519889, 1e-6, "Rank 2 cusp");
});

test("Rank 2 numerical evaluator fixes constant base |b|=1, near-cancellation, and overflowed-y log-slope", () => {
  // 1. Constant base |b| === 1 with a = -1, c > 0 -> identically y = x, dy = 1, slope = 1 (NOT singular!)
  for (const b of [1, -1]) {
    const idEv = M.evaluateRank2(1, [-1, b, 0.5]);
    assert.deepEqual(idEv, {x: 1, y: 1, dy: 1, boost: 1, slope: 1, singular: false});
    const idEv2 = M.evaluateRank2(42.5, [-1, b, 0.5]);
    assert.deepEqual(idEv2, {x: 42.5, y: 42.5, dy: 1, boost: 1, slope: 1, singular: false});

    // |b| === 1 with a = -1, c = 0 -> y = 1 + x
    const c0Ev = M.evaluateRank2(3, [-1, b, 0]);
    assert.equal(c0Ev.singular, false);
    assert.equal(c0Ev.y, 4);
    assert.equal(c0Ev.dy, 1);
    approx(c0Ev.slope, 0.75, 1e-15);

    // |b| === 1 with a = -1, c < 0 -> singular everywhere
    const negEv = M.evaluateRank2(1, [-1, b, -0.5]);
    assert.equal(negEv.singular, true);
    assert.equal(negEv.y, Infinity);

    // |b| === 1 with a = 3, c = 0.5 -> constant offset y = 2 + x, dy = 1
    const offEv = M.evaluateRank2(2, [3, b, 0.5]);
    assert.equal(offEv.singular, false);
    approx(offEv.y, 4, 1e-15);
    assert.equal(offEv.dy, 1);
    approx(offEv.slope, 0.5, 1e-15);
  }

  // |b| === 0 with a = 0, c > 0 -> identically y = x
  assert.deepEqual(M.evaluateRank2(5, [0, 0, 2]), {x: 5, y: 5, dy: 1, boost: 1, slope: 1, singular: false});

  // 2. Near-cancellation: evaluateRank2(0.00832, [-1, 1 + 2.220446049250313e-16, -1])
  // Must NOT falsely report an infinite pole!
  const eps = Number.EPSILON;
  const xNear = 0.00832;
  const nearEv = M.evaluateRank2(xNear, [-1, 1 + eps, -1]);
  assert.equal(nearEv.singular, false, "near-cancellation must not falsely report singular pole");
  assert.ok(Number.isFinite(nearEv.y), `expected finite y, got ${nearEv.y}`);
  assert.ok(Number.isFinite(nearEv.dy), `expected finite dy, got ${nearEv.dy}`);
  assert.ok(Number.isFinite(nearEv.slope), `expected finite slope, got ${nearEv.slope}`);
  const expectedDelta = xNear * Math.log1p(eps);
  const expectedY = 1 / Math.expm1(expectedDelta) + xNear;
  approx(nearEv.y, expectedY, 1e-12 * expectedY, "near-cancellation y");
  approx(nearEv.slope, -1.0, 1e-12, "near-cancellation slope");

  // 3. Overflowed y with finite logarithmic slope: evaluateRank2(1000, [0, 3, 1])
  const ovEv = M.evaluateRank2(1000, [0, 3, 1]);
  assert.equal(ovEv.singular, false);
  assert.equal(ovEv.y, Infinity);
  assert.equal(ovEv.boost, Infinity);
  assert.ok(Number.isFinite(ovEv.slope), `expected finite log-slope, got ${ovEv.slope}`);
  approx(ovEv.slope, 1000 * Math.log(3), 1e-9, "overflowed y finite slope (3^1000 + 1000)");

  // Overflowed y with non-zero a and different c
  const ovEvA = M.evaluateRank2(1000, [5, 3, 1]);
  approx(ovEvA.slope, 1000 * Math.log(3), 1e-9, "overflowed y finite slope with a=5");
  const ovEvNeg = M.evaluateRank2(1000, [-5, 3, 2]);
  approx(ovEvNeg.slope, 2000 * Math.log(3), 1e-9, "overflowed y finite slope with a=-5, c=2");
  const ovEvBHalf = M.evaluateRank2(2000, [0, 0.5, -1]);
  approx(ovEvBHalf.slope, 2000 * Math.LN2, 1e-9, "overflowed y finite slope for 2^2000 + 2000");

  // 4. Overflow near-cancellation guard (adjacent float64 magnitudes near 2^1024)
  const big = M.evaluateRank2(2, [-Number.MAX_VALUE, Math.pow(2, 512), 0.25]);
  const expectedBig = Math.pow(2, 971 / 4);
  assert.ok(Number.isFinite(big.y) && Math.abs(big.y - expectedBig) / expectedBig < 1e-12,
    `overflow cancellation failed: got ${big.y}, expected ${expectedBig}`);

  // 5. Intermediate (x * dy) / y overflow guard: finite y & dy near 1e307 must still yield finite slope!
  const midOv = M.evaluateRank2(1000, [0, 2, 1.02]);
  assert.ok(Number.isFinite(midOv.y) && Number.isFinite(midOv.dy));
  assert.ok(Number.isFinite(midOv.slope), `expected finite slope, got ${midOv.slope}`);
  approx(midOv.slope, 1000 * 1.02 * Math.LN2, 1e-9, "intermediate x*dy overflow slope");

  // 6. Analytical singularity injection stays strictly separate from ordinary numerical evaluation
  const cuspParams = [-10, 3, 0.05];
  const cuspClass = M.classifyRank2(cuspParams);
  assert.equal(cuspClass.singularity.type, "cusp");
  const xc = cuspClass.singularity.x;
  const atCuspInjected = M.evaluateRank2(xc, cuspParams, {atAnalyticalSingularity: true});
  assert.equal(atCuspInjected.singular, true, "explicit analytical singularity injection must mark cusp singular");
  assert.equal(atCuspInjected.y, xc, "y(x_c) must equal x_c for c > 0");
  assert.equal(atCuspInjected.dy, null);
  assert.equal(atCuspInjected.slope, null);
  const nearCusp = M.evaluateRank2(xc * (1 + 1e-12), cuspParams);
  assert.equal(nearCusp.singular, false, "nearby distinct float must NOT be snapped to singular");
  assert.ok(Number.isFinite(nearCusp.dy) && Number.isFinite(nearCusp.slope));

  // 7. Rank 3 overflow slope at x = 1e16 must remain finite in log-space
  const r3Ov = M.evaluateModel("rank-3", 1e16);
  assert.equal(r3Ov.y, Infinity);
  assert.equal(r3Ov.singular, false);
  assert.ok(Number.isFinite(r3Ov.slope), `Rank 3 overflow slope must be finite, got ${r3Ov.slope}`);
  approx(r3Ov.slope, 120.22633103, 1e-4, "Rank 3 overflow slope at x=1e16");

  // 8. Low-x slope for zero-cancellation vanish obeys min(c, 1)
  const lowHalf = M.classifyRank2([-1, Math.exp(-1), 0.5]);
  assert.equal(lowHalf.actualSMinus, 0.5, "s_- must equal min(0.5, 1) = 0.5, not 1");
  assert.equal(lowHalf.refutesSMinus, true);
  const lowCapped = M.classifyRank2([-1, Math.exp(-1), 2.5]);
  assert.equal(lowCapped.actualSMinus, 1, "s_- must equal min(2.5, 1) = 1, not 2.5");

  // 9. Exact-cancellation vs log-rounding at x = 1 (no false pole when B^1 + a !== 0)
  const exactX1 = M.evaluateRank2(1, [-10, 10.000000000000002, -1]);
  assert.equal(exactX1.singular, false, "B^1 + a = 1.776e-15 !== 0 must NOT be a pole");
  assert.equal(exactX1.y, 562949953421313, `expected exact 562949953421313, got ${exactX1.y}`);
  assert.ok(Number.isFinite(exactX1.dy) && Number.isFinite(exactX1.slope));
  // True exact pole at x = 1 when B + a === 0
  const truePoleX1 = M.evaluateRank2(1, [-10, 10, -1]);
  assert.equal(truePoleX1.singular, true);
  assert.equal(truePoleX1.y, Infinity);

  // 10. Subnormal pole classification vs exact dyadic residual at integer x = 310
  const subParams = [-1e-310, 0.1, -1];
  const subClass = M.classifyRank2(subParams);
  assert.equal(subClass.singularity.type, "pole");
  assert.equal(subClass.singularity.x, 310);
  const subEvalExact = M.evaluateRank2(310, subParams);
  assert.equal(subEvalExact.singular, false, "exact binary64 (0.1)^310 - 1e-310 !== 0 must not be snapped to singular");
  const subEvalAnalytic = M.evaluateRank2(subClass.singularity.x, subParams, {atAnalyticalSingularity: true});
  assert.equal(subEvalAnalytic.singular, true);
  assert.equal(subEvalAnalytic.y, Infinity);
  assert.equal(subEvalAnalytic.dy, null);
  assert.equal(subEvalAnalytic.slope, null);

  // 11. Rank 8 derivative has opposite signs on each side of its cusp at x = 0.0018
  const r8Below = M.evaluateModel("rank-8", 0.001);
  const r8Above = M.evaluateModel("rank-8", 0.003);
  assert.ok(r8Below.dy < 0, `Rank 8 dy(0.001) must be negative below cusp, got ${r8Below.dy}`);
  approx(r8Below.dy, 0.72 - 0.5 / Math.sqrt(0.0008), 1e-12, "Rank 8 dy(0.001)");
  assert.ok(r8Above.dy > 0, `Rank 8 dy(0.003) must be positive above cusp, got ${r8Above.dy}`);
  approx(r8Above.dy, 0.72 + 0.5 / Math.sqrt(0.0012), 1e-12, "Rank 8 dy(0.003)");

  // 12. Rank 6 is non-monotone below its cusp at x = 0.02
  assert.equal(M.getModel("rank-6").criteria.globallyMonotone, false);
  assert.equal(M.getModel("rank-6").criteria.globallySmooth, false);
  assert.ok(M.evaluateModel("rank-6", 0.0199).dy < 0, "Rank 6 dy must be negative just below cusp 0.02");

  // 13. Exact algebraic interior-root existence (no invented singularity when B^x = -a has no x > 0 root)
  for (const noRootParams of [
    [-1, 0.9, -1],
    [-1, 0.5, 0.5],
    [-1, 2, -1],
    [-1, 1.1, 0.36],
    [-0.5, 2, -1],
    [-2, 0.5, -1]
  ]) {
    const cls = M.classifyRank2(noRootParams);
    assert.equal(cls.singularity.x, null, `expected no interior singularity for ${JSON.stringify(noRootParams)}, got ${cls.singularity.x}`);
    assert.equal(cls.singularity.type, null, `expected null singularity type for ${JSON.stringify(noRootParams)}, got ${cls.singularity.type}`);
  }

  // 14. Exact power-of-2 evaluation separates nonzero binary64 residuals from rounded log roots
  const exactPow2Res = M.evaluateRank2(10, [-1024.0000000000002, 2, -1]);
  assert.equal(exactPow2Res.singular, false, "2^10 - 1024.0000000000002 = -2^-42 !== 0 must NOT be singular");
  assert.equal(exactPow2Res.y, 4398046511114, `expected exact y = 4398046511114, got ${exactPow2Res.y}`);
  assert.ok(Number.isFinite(exactPow2Res.dy) && exactPow2Res.dy > 0, `expected finite positive dy, got ${exactPow2Res.dy}`);
  assert.ok(Number.isFinite(exactPow2Res.slope) && exactPow2Res.slope > 0, `expected finite positive slope, got ${exactPow2Res.slope}`);
  // Exact cancellation at 2^10 - 1024 = 0 IS genuinely singular
  const exactPow2Pole = M.evaluateRank2(10, [-1024, 2, -1]);
  assert.equal(exactPow2Pole.singular, true);
  assert.equal(exactPow2Pole.y, Infinity);
  // Safe-integer exact base 3^2 - 9.000000000000002 !== 0 is also non-singular
  const exactIntPow = M.evaluateRank2(2, [-9.000000000000002, 3, -1]);
  assert.equal(exactIntPow.singular, false);
  assert.ok(Number.isFinite(exactIntPow.y) && exactIntPow.y > 1e14);

  // 15. Exact BigInt dyadic evaluation across all exported integer probes (x = 10, 100, 1000)
  const exactDyadicRes = M.evaluateRank2(10, [-57.665039062500014, 1.5, -1]);
  assert.equal(exactDyadicRes.singular, false, "1.5^10 - 57.665039062500014 = -2^-46 !== 0 must NOT be singular");
  assert.equal(exactDyadicRes.y, 70368744177674, `expected exact y(10) = 2^46 + 10 = 70368744177674, got ${exactDyadicRes.y}`);
  assert.ok(Number.isFinite(exactDyadicRes.dy) && exactDyadicRes.dy > 0);
  assert.ok(Number.isFinite(exactDyadicRes.slope) && exactDyadicRes.slope > 0);
  const exactDyadicPole = M.evaluateRank2(10, [-57.6650390625, 1.5, -1]);
  assert.equal(exactDyadicPole.singular, true);
  assert.equal(exactDyadicPole.y, Infinity);

  // Exact dyadic residual at x = 100: (3/4)^100 - 3.207202185381504e-13 = 4.257702955842334e-30 !== 0
  const exactX100 = M.evaluateRank2(100, [-3.207202185381504e-13, 0.75, -1]);
  assert.equal(exactX100.singular, false, "(3/4)^100 - 3.207202185381504e-13 !== 0 must NOT be singular");
  approx(exactX100.y, 2.3486842796955107e29, 1e20, "exact dyadic y(100)");
  approx(exactX100.dy, 5.0896558779646666e45, 1e36, "exact dyadic dy(100)");
  approx(exactX100.slope, 2.1670242875830472e18, 1e9, "exact dyadic slope(100)");

  // Exact dyadic residual at x = 1000: (3/4)^1000 - float64(0.75^1000) !== 0
  const exactX1000 = M.evaluateRank2(1000, [-Math.pow(0.75, 1000), 0.75, -1]);
  assert.equal(exactX1000.singular, false, "(3/4)^1000 - float64(0.75^1000) !== 0 must NOT be singular");
  assert.ok(Number.isFinite(exactX1000.y) && Number.isFinite(exactX1000.dy) && Number.isFinite(exactX1000.slope));

  // 16. Fractional-x near-cancellation: double-double resolution avoids false poles and dyadic BigInt catches exact roots
  const fracNonZero = M.evaluateRank2(0.1, [-1.2589254117941673, 10, -1]);
  assert.equal(fracNonZero.singular, false, "10^0.1 - 1.2589254117941673 = -5.518e-17 !== 0 must NOT be singular");
  approx(fracNonZero.y, 1.8121577795597976e16, 1e6, "double-double y(0.1) for [-1.2589254117941673, 10, -1]");
  approx(fracNonZero.dy, 9.519358973614705e32, 1e20, "double-double dy(0.1) for [-1.2589254117941673, 10, -1]");
  approx(fracNonZero.slope, 5.253051958823979e15, 1e5, "double-double slope(0.1) for [-1.2589254117941673, 10, -1]");

  // Exact fractional dyadic roots (e.g. 9^(1/2) - 3 = 0, (9/4)^(1/2) - 3/2 = 0, 4^(3/2) - 8 = 0) are exact singularities
  for (const [rx, rParams] of [
    [0.5, [-3, 9, -1]],
    [0.5, [-1.5, 2.25, -1]],
    [1.5, [-8, 4, -1]]
  ]) {
    const exactRoot = M.evaluateRank2(rx, rParams);
    assert.equal(exactRoot.singular, true, `exact dyadic root x=${rx} for ${JSON.stringify(rParams)} must be singular`);
    assert.equal(exactRoot.y, Infinity, `exact dyadic pole y must be Infinity for ${JSON.stringify(rParams)}`);
    assert.equal(exactRoot.dy, null);
    assert.equal(exactRoot.slope, null);
  }

  // 17. Overflow-safe boost when y overflows float64 but y/x is representable
  const ovBoostEv = M.evaluateRank2(1000, [0, 2, 1.025]);
  assert.equal(ovBoostEv.singular, false);
  assert.equal(ovBoostEv.y, Infinity);
  assert.ok(Number.isFinite(ovBoostEv.boost), `expected finite boost, got ${ovBoostEv.boost}`);
  approx(ovBoostEv.boost, 3.5953862697246314e305, 1e295, "overflow-safe boost 1 + 2^1025/1000");
  approx(ovBoostEv.slope, 1025 * Math.LN2, 1e-9, "overflow-safe slope for [0, 2, 1.025]");

  // 18. Extreme-domain analytical slopes for Rank 9 and Rank 2
  const r9Tiny = M.evaluateModel("rank-9", 1e-250);
  assert.equal(r9Tiny.singular, false);
  approx(r9Tiny.slope, 0.535, 1e-12, "Rank 9 slope(1e-250)");
  assert.ok(Number.isFinite(r9Tiny.dy) && r9Tiny.dy > 0, `Rank 9 dy(1e-250) must be finite positive, got ${r9Tiny.dy}`);
  approx(r9Tiny.dy, 9.513794843708067e115, 1e106, "Rank 9 dy(1e-250)");

  const r9Huge = M.evaluateModel("rank-9", 1e308);
  assert.equal(r9Huge.singular, false);
  approx(r9Huge.slope, -0.535 / (0.22 * 1e77), 1e-88, "Rank 9 slope(1e308)");
  assert.ok(Number.isFinite(r9Huge.dy), `Rank 9 dy(1e308) must be finite, got ${r9Huge.dy}`);

  const r2Huge = M.evaluateRank2(1e20, [0, 2, 1]);
  assert.equal(r2Huge.singular, false);
  approx(r2Huge.slope, 1e20 * Math.LN2, 1e10, "Rank 2 (0, 2, 1) slope(1e20)");
  const r2HugeNeg = M.evaluateRank2(1e20, [0, 0.5, -1]);
  approx(r2HugeNeg.slope, 1e20 * Math.LN2, 1e10, "Rank 2 (0, 0.5, -1) slope(1e20)");
  const r2HugeDecay = M.evaluateRank2(1e20, [0, 2, -1]);
  approx(r2HugeDecay.slope, 1.0, 1e-12, "Rank 2 (0, 2, -1) decaying exponential slope(1e20)");

  // 19. Cancellation-resistant Rank 9 denominator near non-dyadic pole 0.22^-4 = 6250000/14641
  const r9Near = M.evaluateModel("rank-9", 426.88340960316907);
  assert.equal(r9Near.singular, false, "Rank 9 at 426.88340960316907 must NOT falsely cancel to singular");
  assert.ok(Number.isFinite(r9Near.y), `expected finite Rank 9 y, got ${r9Near.y}`);
  approx(r9Near.y, 1.09740996783607e36, 1e26, "Rank 9 near-pole rationalized y");
  assert.ok(Number.isFinite(r9Near.dy) && r9Near.dy > 0, `expected finite positive dy left of pole, got ${r9Near.dy}`);
  assert.ok(Number.isFinite(r9Near.boost) && r9Near.boost > 0);
  assert.ok(Number.isFinite(r9Near.slope) && r9Near.slope > 0);
  const r9AnalyticPole = M.evaluateModel("rank-9", 426.88340960316907, {atAnalyticalSingularity: true});
  assert.equal(r9AnalyticPole.singular, true);
  assert.equal(r9AnalyticPole.y, Infinity);
  assert.equal(r9AnalyticPole.dy, null);
  assert.equal(r9AnalyticPole.slope, null);

  // 20. Rank 2 c = 0 boundary metadata and evaluation across all (a, b) regimes
  for (const params of [[0, 0.5, 0], [-1, 0.5, 0], [0, 2, 0], [-2, 2, 0], [-1, 1, 0], [0, 0, 0]]) {
    const cls = M.classifyRank2(params);
    assert.equal(cls.constantOffset, true, `c=0 constantOffset for ${JSON.stringify(params)}`);
    assert.equal(cls.blowsUp, false, `c=0 blowsUp=false for ${JSON.stringify(params)}`);
    assert.equal(cls.degenerate, false, `c=0 degenerate=false for ${JSON.stringify(params)}`);
    assert.equal(cls.y0, 1, `c=0 y0=1 for ${JSON.stringify(params)}`);
    assert.equal(cls.y0Status, "exact");
    assert.equal(cls.highOffset, 1, `c=0 highOffset=1 for ${JSON.stringify(params)}`);
    assert.equal(cls.highOffsetStatus, "exact");
    assert.equal(cls.actualSMinus, 0);
    assert.equal(cls.actualSPlus, 1);
    assert.equal(cls.printedSPlus, 1);
    assert.equal(cls.refutesSMinus, false);
    assert.equal(cls.refutesSPlus, false);
    assert.equal(cls.singularity.x, null);
    assert.equal(cls.singularity.type, null);
    const ev = M.evaluateRank2(1, params);
    assert.equal(ev.singular, false);
    assert.equal(ev.y, 2);
    assert.equal(ev.dy, 1);
    assert.equal(ev.boost, 2);
    assert.equal(ev.slope, 0.5);
  }
});

test("Rank 2 classification and bilingual explanations stay consistent across all parameter regimes", () => {
  const cases = [
    {
      name: "[-1, 0.5, -1] zero-baryon pole + subtle non-blowup",
      params: [-1, 0.5, -1],
      checkInfo: info => {
        assert.equal(info.y0, Infinity);
        assert.equal(info.actualSMinus, -1);
        assert.equal(info.actualSPlus, 1);
        assert.equal(info.refutesSMinus, true);
        assert.equal(info.refutesSPlus, false);
        assert.equal(info.subtleNonBlowup, true);
      },
      enMust: ["y(0⁺) = +∞", "s₋ = c = −1"],
      enForbid: ["y(0⁺) = 0", "min(c, 1)"],
      zhMust: ["y(0⁺) = +∞", "s₋ = c = −1"],
      zhForbid: ["y(0⁺) = 0", "min(c, 1)", "cusp", "pole", "kink"]
    },
    {
      name: "[1, 0.5, 1] negative c*ln(B), regular Newtonian",
      params: [1, 0.5, 1],
      checkInfo: info => {
        assert.equal(info.y0, 2);
        assert.equal(info.actualSMinus, 0);
        assert.equal(info.actualSPlus, 1);
        assert.ok(info.cLnB < 0);
        assert.equal(info.subtleNonBlowup, false);
        assert.equal(info.blowsUp, false);
      },
      enMust: ["−0.6931 < 0"],
      enForbid: ["−0.6931 > 0", "Subtle non-blowup"],
      zhMust: ["−0.6931 < 0"],
      zhForbid: ["−0.6931 > 0", "非发散对照", "微妙的非发散", "cusp", "pole"]
    },
    {
      name: "[-2, 2, 0.5] exponential blow-up matching Table B1 + interior cusp",
      params: [-2, 2, 0.5],
      checkInfo: info => {
        assert.equal(info.blowsUp, true);
        assert.equal(info.actualSPlus, Infinity);
        assert.equal(info.refutesSPlus, false);
        assert.equal(info.singularity.type, "cusp");
        approx(info.singularity.x, 1.0, 1e-12);
      },
      enMust: ["s₊ = +∞", "cusp"],
      enForbid: ["s₊ = 1"],
      zhMust: ["s₊ = +∞", "尖点"],
      zhForbid: ["s₊ = 1", "cusp", "pole"]
    },
    {
      name: "[-1, 1, 0.5] identical y = x via |b|=1, a=-1",
      params: [-1, 1, 0.5],
      checkInfo: info => {
        assert.equal(info.identicalLinear, true);
        assert.equal(info.y0, 0);
        assert.equal(info.actualSMinus, 1);
        assert.equal(info.actualSPlus, 1);
        assert.equal(info.refutesSMinus, true);
      },
      enMust: ["y(x) = x", "s₋ = 1", "s₊ = 1"],
      enForbid: ["min(c, 1)"],
      zhMust: ["y(x) = x", "s₋ = 1", "s₊ = 1"],
      zhForbid: ["min(c, 1)", "cusp", "pole"]
    },
    {
      name: "[0, 0, 2] identical y = x via b=0, a=0",
      params: [0, 0, 2],
      checkInfo: info => {
        assert.equal(info.identicalLinear, true);
        assert.equal(info.y0, 0);
        assert.equal(info.actualSMinus, 1);
        assert.equal(info.actualSPlus, 1);
        assert.equal(info.refutesSMinus, true);
      },
      enMust: ["θ₀ = 0", "y(x) = x", "s₋ = 1", "s₊ = 1"],
      enForbid: ["θ₀ = −1", "min(c, 1)"],
      zhMust: ["θ₀ = 0", "y(x) = x", "s₋ = 1", "s₊ = 1"],
      zhForbid: ["θ₀ = −1", "min(c, 1)", "cusp", "pole"]
    }
  ];

  for (const tc of cases) {
    const info = M.classifyRank2(tc.params);
    tc.checkInfo(info);
    const en = M.describeRank2(info, "en");
    const zh = M.describeRank2(info, "zh");
    const enAll = en.note + " | " + en.caption;
    const zhAll = zh.note + " | " + zh.caption;
    for (const s of tc.enMust) assert.ok(en.note.includes(s), `${tc.name} EN note missing "${s}": ${en.note}`);
    for (const s of tc.enForbid) assert.ok(!enAll.includes(s), `${tc.name} EN must not contain "${s}": ${enAll}`);
    for (const s of tc.zhMust) assert.ok(zh.note.includes(s), `${tc.name} ZH note missing "${s}": ${zh.note}`);
    for (const s of tc.zhForbid) assert.ok(!zhAll.includes(s), `${tc.name} ZH must not contain "${s}": ${zhAll}`);
  }

  // Verify ALL singularity types translate to Chinese with zero English enum names
  for (const [params, expType, zhWord, enWord] of [
    [[-0.99, 0.64, 0.36], "cusp", "尖点", "cusp"],
    [[-0.5, 0.5, -1], "pole", "极点", "pole"],
    [[-0.5, 0.5, 1], "kink", "折点", "kink"],
    [[-2, 2, 1.5], "differentiable-correction-zero", "修正项可微零点", "differentiable zero of correction term"]
  ]) {
    const info = M.classifyRank2(params);
    assert.equal(info.singularity.type, expType);
    const en = M.describeRank2(info, "en");
    const zh = M.describeRank2(info, "zh");
    assert.ok(en.note.includes(enWord), `EN note missing ${enWord}: ${en.note}`);
    assert.ok(zh.note.includes(zhWord), `ZH note missing ${zhWord}: ${zh.note}`);
    if (expType === "differentiable-correction-zero") {
      assert.ok(en.note.includes("y(x₀) = x₀"), `EN note must clarify y(x₀) = x₀: ${en.note}`);
      assert.ok(zh.note.includes("y(x₀) = x₀"), `ZH note must clarify y(x₀) = x₀: ${zh.note}`);
    }
    assert.ok(!/\b(cusp|pole|kink|smooth-zero|smooth zero|differentiable-correction-zero)\b/i.test(zh.note + " " + zh.caption),
      `ZH text leaked English singularity type: ${zh.note} | ${zh.caption}`);
  }

  // Precision-aware Rank 2 explanation formatting
  // (a) (1, 1.00001, 1) must NEVER render "1 > 1"
  const p1 = M.classifyRank2([1, 1.00001, 1]);
  const p1En = M.describeRank2(p1, "en");
  const p1Zh = M.describeRank2(p1, "zh");
  assert.ok(p1En.note.includes("1.00001 > 1"), `expected 1.00001 > 1, got: ${p1En.note}`);
  assert.ok(!p1En.note.includes("= 1 > 1"), `must not render 1 > 1: ${p1En.note}`);
  assert.ok(p1Zh.note.includes("1.00001 > 1"), `ZH expected 1.00001 > 1, got: ${p1Zh.note}`);

  // (b) (-1, 1 + 2e-16, -0.00001) must format exact tiny nonzero slope without rounding to 0
  const p2 = M.classifyRank2([-1, 1 + 2e-16, -0.00001]);
  const p2En = M.describeRank2(p2, "en");
  const p2Zh = M.describeRank2(p2, "zh");
  assert.ok(p2En.note.includes("s₋ = c = −0.00001"), `expected exact slope −0.00001, got: ${p2En.note}`);
  assert.ok(!p2En.note.includes("s₋ = c = 0"), `must not round tiny nonzero slope to 0: ${p2En.note}`);
  assert.ok(p2Zh.note.includes("s₋ = c = −0.00001"), `ZH expected exact slope −0.00001, got: ${p2Zh.note}`);

  // (b2) (-1, 0.5, 0.49999) must render exact s₋ = min(c, 1) = 0.49999 (never rounded to 0.5)
  const p2b = M.classifyRank2([-1, 0.5, 0.49999]);
  assert.equal(p2b.actualSMinus, 0.49999);
  const p2bEn = M.describeRank2(p2b, "en");
  const p2bZh = M.describeRank2(p2b, "zh");
  assert.ok(p2bEn.note.includes("s₋ = min(c, 1) = 0.49999"), `EN note must preserve 0.49999: ${p2bEn.note}`);
  assert.ok(p2bEn.caption.includes("s₋ = min(c, 1) = 0.49999"), `EN caption must preserve 0.49999: ${p2bEn.caption}`);
  assert.ok(!(p2bEn.note + p2bEn.caption).includes("= 0.5"), `EN must NEVER round 0.49999 to = 0.5: ${p2bEn.note} | ${p2bEn.caption}`);
  assert.ok(p2bZh.note.includes("s₋ = min(c, 1) = 0.49999"), `ZH note must preserve 0.49999: ${p2bZh.note}`);
  assert.ok(p2bZh.caption.includes("s₋ = min(c, 1) = 0.49999"), `ZH caption must preserve 0.49999: ${p2bZh.caption}`);
  assert.ok(!(p2bZh.note + p2bZh.caption).includes("= 0.5"), `ZH must NEVER round 0.49999 to = 0.5: ${p2bZh.note} | ${p2bZh.caption}`);

  // Rounded numerical approximations use ≈ instead of = (including constant-offset sqrt(3) for (2, 1, 0.5))
  const fitR2Desc = M.describeRank2(M.classifyRank2([-0.99, 0.64, 0.36]), "en");
  assert.ok(fitR2Desc.note.includes("c·ln|θ₁| ≈ "), `rounded c·ln|θ₁| must use ≈: ${fitR2Desc.note}`);
  assert.ok(fitR2Desc.note.includes("y(0⁺) ≈ "), `rounded y(0⁺) must use ≈: ${fitR2Desc.note}`);
  const irrConst = M.classifyRank2([2, 1, 0.5]);
  for (const l of ["en", "zh"]) {
    const desc = M.describeRank2(irrConst, l);
    assert.ok(desc.note.includes("y(x) ≈ 1.732051 + x"), `${l} note must use ≈ for rounded sqrt(3): ${desc.note}`);
    assert.ok(desc.caption.includes("y(x) ≈ 1.732051 + x"), `${l} caption must use ≈ for rounded sqrt(3): ${desc.caption}`);
    assert.ok(!(desc.note + desc.caption).includes("y(x) = 1.732051 + x"), `${l} must not present rounded sqrt(3) with =`);
  }
  const exactConst = M.classifyRank2([3, 1, 0.5]);
  for (const l of ["en", "zh"]) {
    const desc = M.describeRank2(exactConst, l);
    assert.ok(desc.note.includes("y(x) = 2 + x"), `${l} exact integer offset must keep =: ${desc.note}`);
    assert.ok(desc.caption.includes("y(x) = 2 + x"), `${l} exact integer offset caption must keep =: ${desc.caption}`);
  }

  // (c) Overflowing finite offsets state Number.MAX_VALUE / float64 overflow (never "+∞" or "> 1.8e308")
  const p3 = M.classifyRank2([1e-7, 0.5, -50]);
  assert.equal(p3.highOffsetStatus, "overflow");
  const p3En = M.describeRank2(p3, "en");
  const p3Zh = M.describeRank2(p3, "zh");
  assert.ok(p3En.note.includes("finite (> Number.MAX_VALUE, float64 overflow)"), `expected overflow notice, got: ${p3En.note}`);
  assert.ok(!(p3En.note + p3En.caption).includes("1.8e308"), `must not claim > 1.8e308: ${p3En.note}`);
  assert.ok(!(p3En.note + p3En.caption).includes("+∞ finite"), `must not render +∞ finite: ${p3En.note}`);
  assert.ok(!(p3En.note + p3En.caption).includes("x + +∞"), `must not render x + +∞: ${p3En.note}`);
  assert.ok(p3Zh.note.includes("超出 Number.MAX_VALUE，float64 上溢"), `ZH expected overflow notice, got: ${p3Zh.note}`);
  assert.ok(!(p3Zh.note + p3Zh.caption).includes("1.8e308"), `ZH must not claim > 1.8e308: ${p3Zh.note}`);
  assert.ok(!(p3Zh.note + p3Zh.caption).includes("+∞"), `ZH must not claim +∞ for finite overflow: ${p3Zh.note}`);

  // [5.56e-309, 0, -1] has finite constant ≈ 1.79856115e308 > Number.MAX_VALUE (< 1.8e308)
  const p3Tight = M.classifyRank2([5.56e-309, 0, -1]);
  assert.equal(p3Tight.y0Status, "overflow");
  const p3TightEn = M.describeRank2(p3Tight, "en");
  const p3TightZh = M.describeRank2(p3Tight, "zh");
  assert.ok(p3TightEn.note.includes("Number.MAX_VALUE") && !p3TightEn.note.includes("1.8e308"),
    `EN tight overflow wording must reference Number.MAX_VALUE without 1.8e308: ${p3TightEn.note}`);
  assert.ok(p3TightZh.note.includes("Number.MAX_VALUE") && !p3TightZh.note.includes("1.8e308"),
    `ZH tight overflow wording must reference Number.MAX_VALUE without 1.8e308: ${p3TightZh.note}`);

  // (d) (-0.99999999, 0.5, 50) must NEVER display positive floor underflow as "y(0⁺) = 0"
  const p4 = M.classifyRank2([-0.99999999, 0.5, 50]);
  assert.equal(p4.y0Status, "underflow");
  const p4En = M.describeRank2(p4, "en");
  const p4Zh = M.describeRank2(p4, "zh");
  assert.ok(p4En.note.includes("> 0 (float64 underflow)"), `expected underflow notice, got: ${p4En.note}`);
  assert.ok(!(p4En.note + p4En.caption).includes("y(0⁺) = 0"), `must not display underflowed floor as 0: ${p4En.note}`);
  assert.ok(p4Zh.note.includes("> 0（float64 下溢）"), `ZH expected underflow notice, got: ${p4Zh.note}`);
  assert.ok(!(p4Zh.note + p4Zh.caption).includes("y(0⁺) = 0"), `ZH must not display underflowed floor as 0: ${p4Zh.note}`);

  // (e) (-0.99999, 0.5, -1) must display exact −0.99999 in EN & ZH explanations (never round to −1!)
  const p5 = M.classifyRank2([-0.99999, 0.5, -1]);
  const p5En = M.describeRank2(p5, "en");
  const p5Zh = M.describeRank2(p5, "zh");
  assert.ok(p5En.note.includes("−0.99999"), `EN explanation must preserve −0.99999: ${p5En.note}`);
  assert.ok(!p5En.note.includes("θ₀ = −1 "), `EN explanation must never round −0.99999 to −1: ${p5En.note}`);
  assert.ok(p5Zh.note.includes("−0.99999"), `ZH explanation must preserve −0.99999: ${p5Zh.note}`);
  assert.ok(!p5Zh.note.includes("θ₀ = −1 "), `ZH explanation must never round −0.99999 to −1: ${p5Zh.note}`);

  // (f) Subnormal c*ln(B) underflow [1, 1.2, 5e-324] must NEVER print "= 0 > 0"
  const p6 = M.classifyRank2([1, 1.2, 5e-324]);
  assert.equal(p6.cLnBSign, 1);
  assert.equal(p6.cLnBStatus, "underflow");
  const p6En = M.describeRank2(p6, "en");
  const p6Zh = M.describeRank2(p6, "zh");
  assert.ok(p6En.note.includes("c·ln|θ₁| > 0 (float64 underflow)"), `EN missing underflow clause: ${p6En.note}`);
  assert.ok(!(p6En.note + p6En.caption).includes("= 0 > 0"), `EN must never print = 0 > 0: ${p6En.note}`);
  assert.ok(p6Zh.note.includes("c·ln|θ₁| > 0（float64 下溢）"), `ZH missing underflow clause: ${p6Zh.note}`);
  assert.ok(!(p6Zh.note + p6Zh.caption).includes("= 0 > 0"), `ZH must never print = 0 > 0: ${p6Zh.note}`);

  // Negative subnormal c*ln(B) underflow [1, 0.8, 5e-324]
  const p7 = M.classifyRank2([1, 0.8, 5e-324]);
  assert.equal(p7.cLnBSign, -1);
  assert.equal(p7.cLnBStatus, "underflow");
  const p7En = M.describeRank2(p7, "en");
  const p7Zh = M.describeRank2(p7, "zh");
  assert.ok(p7En.note.includes("c·ln|θ₁| < 0 (float64 underflow)"), `EN missing negative underflow clause: ${p7En.note}`);
  assert.ok(p7Zh.note.includes("c·ln|θ₁| < 0（float64 下溢）"), `ZH missing negative underflow clause: ${p7Zh.note}`);
  assert.ok(!(p7En.note + p7En.caption).includes("= 0 < 0"));
  assert.ok(!(p7Zh.note + p7Zh.caption).includes("= 0 < 0"));

  // Exhaustive blow-up truth table across all sign/magnitude combinations
  for (const a of [-1, 0, 1]) {
    for (const b of [-2, -0.5, 0, 0.5, 1, 2]) {
      for (const c of [-1, 0, 1]) {
        const res = M.classifyRank2([a, b, c]);
        const B = Math.abs(b);
        const expectedBlowUp = (B > 1 && c > 0) || (B > 0 && B < 1 && a === 0 && c < 0);
        assert.equal(res.blowsUp, expectedBlowUp, `blow-up mismatch for (${a},${b},${c})`);
      }
    }
  }
});

test("strict input guards reject unknown models, invalid numbers, and sparse arrays", () => {
  for (const badId of ["", "rank-0", "rank-11", "RANK-1", "__proto__", "constructor", null, 1]) {
    assert.throws(() => M.getModel(badId), RangeError);
    assert.throws(() => M.evaluateModel(badId, 1.0), RangeError);
  }
  for (const badX of [-1, 0, NaN, Infinity, -Infinity, "1", null, undefined]) {
    assert.throws(() => M.evaluateModel("rank-1", badX), RangeError);
    assert.throws(() => M.mlsValue(badX), RangeError);
    assert.throws(() => M.evaluateRank2(badX, [-0.99, 0.64, 0.36]), RangeError);
  }
  const sparse = new Array(3);
  sparse[0] = 0;
  sparse[2] = -1;
  assert.throws(() => M.evaluateRank2(1.0, sparse), RangeError);
  assert.throws(() => M.classifyRank2(sparse), RangeError);
  assert.throws(() => M.classifyRank2([0, 0.5]), RangeError);
  assert.throws(() => M.classifyRank2([0, NaN, -1]), RangeError);
  assert.throws(() => M.classifyRank2([0, Infinity, -1]), RangeError);
  assert.throws(() => M.sampleCurve("rank-1", {xMin: 10, xMax: 1}), RangeError);
  assert.throws(() => M.sampleCurve("rank-1", {count: 3}), RangeError);
});

test("URL hash parsing, custom Rank 2 lossless serialization, and window.SparcRAR UMD parity", () => {
  assert.deepEqual(M.parseHash("#s1/rank-1/rar"), {rankId: "rank-1", view: "rar", preset: null, customParams: null});
  assert.deepEqual(M.parseHash("#s1/rank-10/slope"), {rankId: "rank-10", view: "slope", preset: null, customParams: null});
  assert.deepEqual(
    M.parseHash("#s1/rank-2/boost/counterexample-splus"),
    {rankId: "rank-2", view: "boost", preset: "counterexample-splus", customParams: null}
  );
  // Lossless custom Rank 2 hash round-trip (including scientific notation & full float64 precision)
  const customTuple = [-1, 1.0000000000000002, -1e-5];
  const encoded = M.formatHash("rank-2", "slope", customTuple);
  assert.equal(encoded, "#s1/rank-2/slope/custom/-1/1.0000000000000002/-0.00001");
  assert.deepEqual(M.parseHash(encoded), {
    rankId: "rank-2",
    view: "slope",
    preset: null,
    customParams: customTuple
  });
  const sciHash = M.formatHash("rank-2", "rar", [1e-9, Math.exp(-1), 0.5]);
  assert.deepEqual(M.parseHash(sciHash).customParams, [1e-9, Math.exp(-1), 0.5]);

  for (const bad of [
    "", "#s1/rank-0/rar", "#s1/rank-11/rar", "#s1/rank-1/bad",
    "#s1/rank-3/rar/fitted", "#s2/rank-1/rar", null,
    "#s1/rank-1/rar/custom/1/2/3",
    "#s1/rank-2/rar/custom/1/2",
    "#s1/rank-2/rar/custom/NaN/1/1",
    "#s1/rank-2/rar/custom/Infinity/1/1",
    "#s1/rank-2/rar/custom/1e7/1/1",
    "#s1/rank-2/rar/custom/0/1/51",
    "#s1/rank-2/rar/custom/0x10/1/1",
    "#s1/rank-2/rar/custom/1e-999/0.5/-1",
    "#s1/rank-2/rar/custom/-1e-400/0.5/-1",
    "#s1/rank-2/rar/custom/.001e-999/0.5/-1"
  ]) {
    assert.equal(M.parseHash(bad), null, `expected null for ${bad}`);
  }
  // Syntactic zeros are accepted while nonzero underflow-to-zero tokens are rejected
  for (const zTok of ["0", "-0", "+0", "0.00", ".000", "0e-999", "0.0e-999"]) {
    assert.equal(M.parseStrictFinite(zTok), 0, `expected syntactic zero for ${zTok}`);
  }
  for (const ufTok of ["1e-999", "-1e-400", "1e-324", ".001e-999", "0.0001e-999", "", ".", "NaN", "Infinity", "0x10"]) {
    assert.equal(M.parseStrictFinite(ufTok), null, `expected null for ${ufTok}`);
  }
  assert.equal(M.parseStrictFinite("5e-324"), Number.MIN_VALUE);
  assert.deepEqual(M.parseHash("#s1/rank-2/rar/custom/0.00/0.5/-1").customParams, [0, 0.5, -1]);
  assert.equal(M.formatHash("rank-9", "boost"), "#s1/rank-9/boost");
  assert.equal(M.formatHash("rank-2", "rar", "fitted"), "#s1/rank-2/rar");
  assert.equal(M.formatHash("rank-2", "slope", "subtle-non-blowup"), "#s1/rank-2/slope/subtle-non-blowup");
  assert.throws(() => M.formatHash("rank-1", "rar", "subtle-non-blowup"), RangeError);
  assert.throws(() => M.formatHash("rank-1", "rar", [0, 0.5, -1]), RangeError);
  assert.throws(() => M.formatHash("rank-2", "rar", [0, 0.5, 99]), RangeError);

  const win = {};
  vm.runInNewContext(read("web/experiments/sparc-rar-model.js"), {window: win});
  for (const id of M.RANK_IDS) {
    approx(win.SparcRAR.evaluateModel(id, 1.5).y, M.evaluateModel(id, 1.5).y, 1e-15, id);
  }
});

test("JSON snapshot cleanly separates fitted_model and plotted_model without mixing metadata and probes", () => {
  // 1. Fitted Rank 9
  const snapFit = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-9",
    view: "boost",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-9/boost",
    rank2Params: [0, 0.5, -1],
    rank2Preset: "counterexample-splus",
    useCustomRank2: false
  })));
  assert.equal("active" in snapFit, false, "must not expose ambiguous active key");
  assert.equal(snapFit.fitted_model.rank_id, "rank-9");
  assert.equal(snapFit.plotted_model.kind, "fitted-table-1");
  assert.equal(snapFit.plotted_model.rank_id, "rank-9");
  assert.equal(snapFit.plotted_model.singularity.x, Math.pow(0.22, -4));
  assert.equal(snapFit.plotted_model.asymptote_high, Math.pow(0.22, -2.14));
  assert.equal(snapFit.plotted_model.sub_newtonian_intervals[1][1], "Infinity");
  assert.equal(snapFit.rank2_explorer.actual_s_plus, "Infinity");
  assert.equal(snapFit.rank2_explorer.refutes_s_plus, true);
  assert.equal(snapFit.benchmark.counts.physical_pass, 2);
  assert.equal(snapFit.benchmark.counts.strict_mond_pass, 0);
  const r7 = snapFit.benchmark.models.find(m => m.id === "rank-7");
  assert.equal(r7.derivative_min.x, M.getModel("rank-7").derivativeMin.x);
  assert.equal(r7.derivative_min.dy, M.getModel("rank-7").derivativeMin.dy);
  const r9Bench = snapFit.benchmark.models.find(m => m.id === "rank-9");
  assert.deepEqual(r9Bench.table_b1, {sMinus: "−θ₁ / 4", sPlus: "0"},
    "exported Rank 9 benchmark row must preserve exact Table B1 s_- and s_+ expressions");
  assert.equal(r9Bench.fitted_limits.sMinus, 0.535);
  assert.equal(r9Bench.fitted_limits.sPlus, 0);

  // 2. Custom Rank 2: plotted_model MUST match custom params, classification, singularity & probes
  const customParams = [-2, 2, 0.5];
  const snapCustom = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/-2/2/0.5",
    rank2Params: customParams,
    rank2Preset: null,
    useCustomRank2: true
  })));
  assert.deepEqual(snapCustom.fitted_model.params, [-0.99, 0.64, 0.36]);
  assert.equal(snapCustom.plotted_model.kind, "custom-rank-2");
  assert.deepEqual(snapCustom.plotted_model.params, customParams);
  assert.equal(snapCustom.plotted_model.blows_up, true);
  assert.equal(snapCustom.plotted_model.limits.sPlus, "Infinity");
  assert.equal(snapCustom.plotted_model.singularity.type, "cusp");
  approx(snapCustom.plotted_model.singularity.x, 1.0, 1e-12);
  const probeAt1 = snapCustom.probes.find(p => p.x === 1.0);
  assert.equal(probeAt1.singular, true);
  assert.equal(probeAt1.y, 1.0);
  const probeAt10 = snapCustom.probes.find(p => p.x === 10.0);
  approx(probeAt10.y, Math.sqrt(1022) + 10, 1e-12);
  // Custom snapshot exports must preserve fitted MLS dex deviations and finite logarithmic slopes
  assert.ok(snapCustom.fitted_model.max_dex_fit_mls > 0.8, "custom snapshot must preserve nonzero fitted_model.max_dex_fit_mls");
  assert.ok(snapCustom.fitted_model.max_dex_unit_mls > 0.8, "custom snapshot must preserve nonzero fitted_model.max_dex_unit_mls");
  assert.ok(snapCustom.benchmark.baselines.mls_fit.max_dex_unit_mls > 0.02, "snapshot benchmark mls_fit dex must be nonzero");
  assert.ok(Number.isFinite(probeAt10.slope) && Math.abs(probeAt10.slope) > 1, "custom snapshot probe slope must be nonzero");
  const probeAtLow = snapCustom.probes.find(p => p.x === M.SPARC_RANGE.min);
  assert.ok(Number.isFinite(probeAtLow.slope) && Math.abs(probeAtLow.slope) > 1e-4, "low-x probe slope must be nonzero");

  // Exported snapshot probes preserve nonzero dy, exact boost = y/x, distinct mls_unit vs mls_fit, and full slope precision
  for (const snap of [snapFit, snapCustom]) {
    let sawHighPrecSlope = false;
    let sawNonUnitBoost = false;
    for (const p of snap.probes) {
      assert.notEqual(p.mls_unit, p.mls_fit, `probe x=${p.x}: mls_unit and mls_fit must be distinct`);
      approx(p.mls_unit, M.mlsValue(p.x, 1.0), 1e-12, `probe x=${p.x} mls_unit`);
      approx(p.mls_fit, M.mlsValue(p.x, 1.13), 1e-12, `probe x=${p.x} mls_fit`);
      if (!p.singular) {
        assert.ok(typeof p.dy === "number" && Number.isFinite(p.dy) && p.dy !== 0,
          `probe x=${p.x}: expected finite nonzero dy, got ${p.dy}`);
        assert.ok(typeof p.slope === "number" && Number.isFinite(p.slope),
          `probe x=${p.x}: expected finite slope, got ${p.slope}`);
        if (typeof p.y === "number" && Number.isFinite(p.y)) {
          assert.ok(typeof p.boost === "number" && Number.isFinite(p.boost),
            `probe x=${p.x}: expected finite boost, got ${p.boost}`);
          approx(p.boost, p.y / p.x, 1e-12 * Math.max(1, p.boost), `probe x=${p.x} boost = y/x`);
          if (Math.abs(p.boost - 1) > 0.1) sawNonUnitBoost = true;
        }
        if (Math.abs(p.slope - Number(p.slope.toFixed(3))) > 1e-6) {
          sawHighPrecSlope = true;
        }
      }
    }
    assert.ok(sawHighPrecSlope, "exported snapshot probes must retain full unrounded slope precision (> 3 decimals)");
    assert.ok(sawNonUnitBoost, "exported snapshot probes must preserve true non-unit boost values (!== 1)");
  }
  const snapFitAt1 = snapFit.probes.find(p => p.x === 1.0);
  const exactR9At1 = M.evaluateModel("rank-9", 1.0);
  approx(snapFitAt1.dy, exactR9At1.dy, 1e-12, "snapFit probe dy(1.0)");
  approx(snapFitAt1.slope, exactR9At1.slope, 1e-12, "snapFit probe slope(1.0)");
  const exactCustomAt10 = M.evaluateRank2(10.0, customParams);
  approx(probeAt10.dy, exactCustomAt10.dy, 1e-12, "snapCustom probe dy(10.0)");
  approx(probeAt10.slope, exactCustomAt10.slope, 1e-12, "snapCustom probe slope(10.0)");

  // Exact power-of-2 snapshot regression: #s1/rank-2/rar/custom/-1024.0000000000002/2/-1 -> probe y(10) === 4398046511114
  const snapPow2 = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/-1024.0000000000002/2/-1",
    rank2Params: [-1024.0000000000002, 2, -1],
    rank2Preset: null,
    useCustomRank2: true
  })));
  const pow2Probe10 = snapPow2.probes.find(p => p.x === 10.0);
  assert.equal(pow2Probe10.y, 4398046511114);
  assert.equal(pow2Probe10.singular, false);
  assert.ok(typeof pow2Probe10.dy === "number" && Number.isFinite(pow2Probe10.dy) && pow2Probe10.dy !== 0);
  assert.ok(typeof pow2Probe10.slope === "number" && Number.isFinite(pow2Probe10.slope));

  // Dyadic BigInt snapshot precision: #s1/rank-2/rar/custom/-57.665039062500014/1.5/-1 -> probe y(10) === 70368744177674
  const snapDyadic = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/-57.665039062500014/1.5/-1",
    rank2Params: [-57.665039062500014, 1.5, -1],
    rank2Preset: null,
    useCustomRank2: true
  })));
  const dyadicProbe10 = snapDyadic.probes.find(p => p.x === 10.0);
  assert.equal(dyadicProbe10.y, 70368744177674);
  assert.equal(dyadicProbe10.singular, false);
  assert.ok(typeof dyadicProbe10.dy === "number" && Number.isFinite(dyadicProbe10.dy) && dyadicProbe10.dy > 0);
  assert.ok(typeof dyadicProbe10.slope === "number" && Number.isFinite(dyadicProbe10.slope) && dyadicProbe10.slope > 0);

  // Fractional near-cancellation snapshot precision: #s1/rank-2/rar/custom/-1.2589254117941673/10/-1 at probe x = 0.1
  const snapFrac = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/-1.2589254117941673/10/-1",
    rank2Params: [-1.2589254117941673, 10, -1],
    rank2Preset: null,
    useCustomRank2: true
  })));
  const fracProbe01 = snapFrac.probes.find(p => p.x === 0.1);
  assert.equal(fracProbe01.singular, false);
  assert.equal(typeof fracProbe01.y, "number");
  approx(fracProbe01.y, 1.8121577795597976e16, 1e6, "snapshot probe y(0.1) for [-1.2589254117941673, 10, -1]");
  assert.ok(typeof fracProbe01.dy === "number" && Number.isFinite(fracProbe01.dy));
  assert.ok(typeof fracProbe01.slope === "number" && Number.isFinite(fracProbe01.slope));

  // Overflow-safe boost snapshot precision: #s1/rank-2/boost/custom/0/2/1.025 -> probe x=1000 has finite numeric boost
  const snapOvBoost = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "boost",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/boost/custom/0/2/1.025",
    rank2Params: [0, 2, 1.025],
    rank2Preset: null,
    useCustomRank2: true
  })));
  const ovBoostProbe1000 = snapOvBoost.probes.find(p => p.x === 1000.0);
  assert.equal(ovBoostProbe1000.y, "Infinity");
  assert.equal(ovBoostProbe1000.singular, false);
  assert.equal(typeof ovBoostProbe1000.boost, "number");
  approx(ovBoostProbe1000.boost, 3.5953862697246314e305, 1e295, "snapshot probe x=1000 finite boost");

  // Snapshot classification completeness: c_ln_B_sign, c_ln_B_status, c_ln_B_is_exact, and high_offset_value
  const snapSubCLnB = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/1/1.2/5e-324",
    rank2Params: [1, 1.2, 5e-324],
    rank2Preset: null,
    useCustomRank2: true
  })));
  assert.equal(snapSubCLnB.plotted_model.c_ln_B_sign, 1);
  assert.equal(snapSubCLnB.plotted_model.c_ln_B_status, "underflow");
  assert.equal(snapSubCLnB.plotted_model.c_ln_B_is_exact, false);
  assert.equal(snapSubCLnB.plotted_model.high_offset_value, "Infinity");
  assert.equal(snapSubCLnB.plotted_model.high_offset_status, "infinite");
  assert.equal(snapSubCLnB.rank2_explorer.c_ln_B_sign, 1);
  assert.equal(snapSubCLnB.rank2_explorer.c_ln_B_status, "underflow");
  assert.equal(snapSubCLnB.rank2_explorer.c_ln_B_is_exact, false);
  assert.equal(snapSubCLnB.rank2_explorer.high_offset_value, "Infinity");
  assert.equal(snapSubCLnB.rank2_explorer.high_offset_status, "infinite");

  const snapSubtle = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/1/0.5/-1",
    rank2Params: [1, 0.5, -1],
    rank2Preset: "subtle-non-blowup",
    useCustomRank2: true
  })));
  assert.equal(snapSubtle.plotted_model.c_ln_B_sign, 1);
  assert.equal(snapSubtle.plotted_model.c_ln_B_status, "inexact_binary64");
  assert.equal(snapSubtle.plotted_model.c_ln_B_is_exact, false);
  assert.equal(snapSubtle.plotted_model.high_offset_value, 1);
  assert.equal(snapSubtle.plotted_model.high_offset_status, "exact");
  assert.equal(snapSubtle.rank2_explorer.c_ln_B_sign, 1);
  assert.equal(snapSubtle.rank2_explorer.c_ln_B_status, "inexact_binary64");
  assert.equal(snapSubtle.rank2_explorer.c_ln_B_is_exact, false);
  assert.equal(snapSubtle.rank2_explorer.high_offset_value, 1);
  assert.equal(snapSubtle.rank2_explorer.high_offset_status, "exact");

  // Exact zero c*ln(B) when c === 0 or |b| === 1, undefined when |b| === 0, and overflow when |c*ln(B)| > MAX_VALUE
  for (const [params, expStatus, expExact, expSign, expVal] of [
    [[1, 0.5, 0], "exact", true, 0, 0],
    [[1, 1, -3], "exact", true, 0, 0],
    [[1, -1, 50], "exact", true, 0, 0],
    [[1, 0, -1], "undefined", false, null, null],
    [[1, 10, 1e308], "overflow", false, 1, "Infinity"],
    [[1, 0.1, 1e308], "overflow", false, -1, "-Infinity"],
    [[-0.99, 0.64, 0.36], "inexact_binary64", false, -1, 0.36 * Math.log(0.64)]
  ]) {
    const cls = M.classifyRank2(params);
    assert.equal(cls.cLnBStatus, expStatus, `classifyRank2(${params}) cLnBStatus`);
    assert.equal(cls.cLnBIsExact, expExact, `classifyRank2(${params}) cLnBIsExact`);
    assert.equal(Object.is(cls.cLnBSign, expSign), true, `classifyRank2(${params}) cLnBSign`);
    const snap = JSON.parse(JSON.stringify(M.buildSnapshot({
      rankId: "rank-2",
      view: "rar",
      url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar",
      rank2Params: params,
      rank2Preset: null,
      useCustomRank2: true
    })));
    for (const section of [snap.plotted_model, snap.rank2_explorer]) {
      assert.equal(section.c_ln_B_status, expStatus, `snapshot(${params}) c_ln_B_status`);
      assert.equal(section.c_ln_B_is_exact, expExact, `snapshot(${params}) c_ln_B_is_exact`);
      assert.equal(section.c_ln_B_sign, expSign, `snapshot(${params}) c_ln_B_sign`);
      assert.equal(section.c_ln_B, expVal, `snapshot(${params}) c_ln_B`);
    }
  }

  const snapHighOv = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/1e-7/0.5/-50",
    rank2Params: [1e-7, 0.5, -50],
    rank2Preset: null,
    useCustomRank2: true
  })));
  assert.equal(snapHighOv.plotted_model.high_offset_value, "Infinity");
  assert.equal(snapHighOv.plotted_model.high_offset_status, "overflow");
  assert.equal(snapHighOv.rank2_explorer.high_offset_value, "Infinity");
  assert.equal(snapHighOv.rank2_explorer.high_offset_status, "overflow");
});

// Minimal DOM harness for end-to-end controller + lang.js verification in both EN and ZH.
function mountController({lang = "en", hash = "", reducedMotion = false, sessionStore = null, plotWidth = 480, patchModel = null} = {}) {
  const isZh = lang === "zh";
  const baseHref = isZh
    ? "https://ephemeral6.github.io/OpenSciLang/zh/sparc-rar.html"
    : "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en";
  let currentUrl = new URL(baseHref + hash);
  const listeners = Object.create(null);
  const storage = sessionStore || new Map();
  let lastDownload = null;
  let lastBlobText = null;
  let downloadCount = 0;
  let clipboardWrites = [];
  let lastScrollArg = null;
  let replacedNav = null;
  let activeElement = null;

  function makeEl(tag, attrs = {}) {
    const el = {
      tagName: tag.toUpperCase(),
      id: attrs.id || "",
      className: attrs.className || "",
      dataset: {...(attrs.dataset || {})},
      attributes: {},
      style: {},
      children: [],
      textContent: "",
      innerHTML: "",
      value: attrs.value ?? "",
      get hidden() { return Object.prototype.hasOwnProperty.call(this.attributes, "hidden"); },
      set hidden(v) {
        if (v) this.attributes.hidden = "";
        else delete this.attributes.hidden;
      },
      disabled: Boolean(attrs.disabled),
      href: attrs.href || "",
      lang: attrs.lang || "",
      type: attrs.type || "",
      onclick: null,
      oninput: null,
      listeners: Object.create(null),
      setAttribute(k, v) {
        this.attributes[k] = String(v);
        if (k === "href") this.href = String(v);
      },
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k) ? this.attributes[k] : null; },
      hasAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attributes, k); },
      removeAttribute(k) { delete this.attributes[k]; },
      addEventListener(name, fn, opts) {
        (this.listeners[name] ||= []).push({fn, once: Boolean(opts && opts.once)});
      },
      dispatchEvent(name, ev = {}) {
        const list = [...(this.listeners[name] || [])];
        for (const entry of list) {
          if (entry.once) {
            const arr = this.listeners[name];
            const idx = arr ? arr.indexOf(entry) : -1;
            if (idx >= 0) arr.splice(idx, 1);
          }
          entry.fn(ev);
        }
      },
      append(...nodes) {
        for (const n of nodes) this.children.push(n);
      },
      replaceChildren(...nodes) {
        this.children = [...nodes];
      },
      insertCell() {
        const td = makeEl("td");
        this.children.push(td);
        return td;
      },
      closest() { return null; },
      focus() { activeElement = this; },
      select() {},
      click() {
        if (this.tagName === "A" && this.download) {
          downloadCount++;
          lastDownload = {download: this.download, href: this.href};
        }
      },
      scrollIntoView(arg) { lastScrollArg = arg; },
      getBoundingClientRect() { return {width: plotWidth, height: 315}; }
    };
    for (const [k, v] of Object.entries(attrs.attributes || {})) el.attributes[k] = String(v);
    if (attrs.hidden) el.attributes.hidden = "";
    return el;
  }

  const byId = Object.create(null);
  const initiallyHidden = new Set([
    "hash-warning", "controls", "custom-card-summary", "published-fit-label",
    "panel", "custom-banner", "manual", "r2-explorer", "r2-error"
  ]);
  const ids = [
    "main", "language", "hash-warning", "controls", "panel", "plot-heading", "r2-explorer",
    "custom-card-summary", "custom-card-title", "custom-card-tag", "custom-card-params",
    "custom-status-badges", "published-fit-label",
    "model-title", "model-prob", "model-formula", "model-params", "model-dl", "status-badges",
    "view-badge", "custom-banner", "chart-key", "plot", "plot-caption",
    "stat-y0", "stat-sminus", "stat-splus", "stat-dex",
    "copy-state", "save-result", "reset", "feedback", "manual",
    "r2-a", "r2-b", "r2-c", "r2-error", "r2-blowup", "r2-clnb", "r2-sminus", "r2-splus", "r2-note",
    "comparison-rows"
  ];
  for (const id of ids) {
    byId[id] = makeEl(id.startsWith("r2-") && id.length === 4 ? "input" : "div", {
      id,
      hidden: initiallyHidden.has(id)
    });
  }
  byId["r2-a"].value = byId["r2-a"].defaultValue = "-0.99";
  byId["r2-b"].value = byId["r2-b"].defaultValue = "0.64";
  byId["r2-c"].value = byId["r2-c"].defaultValue = "0.36";

  const skipLink = makeEl("a", {className: "skip", href: "#main", attributes: {href: "#main"}});
  const rankBtns = M.RANK_IDS.map(r => makeEl("button", {dataset: {rank: r}}));
  const viewBtns = M.VIEWS.map(v => makeEl("button", {dataset: {view: v}}));
  const presetBtns = M.RANK2_PRESETS.map(p => makeEl("button", {dataset: {preset: p.id}}));

  const document = {
    documentElement: {lang: isZh ? "zh-CN" : "en"},
    get activeElement() { return activeElement; },
    getElementById: id => byId[id] || null,
    querySelector: () => null,
    querySelectorAll: sel => {
      if (sel === "[data-rank]") return rankBtns;
      if (sel === "[data-view]") return viewBtns;
      if (sel === "[data-preset]") return presetBtns;
      if (sel === 'a.skip[href="#main"]') return [skipLink];
      if (sel === "input[id],select[id]") return [byId["r2-a"], byId["r2-b"], byId["r2-c"]];
      return [];
    },
    createElement: tag => makeEl(tag),
    createTextNode: text => ({nodeType: 3, textContent: String(text)})
  };

  const location = {
    get href() { return currentUrl.href; },
    get hash() { return currentUrl.hash; },
    set hash(h) { currentUrl = new URL(currentUrl.origin + currentUrl.pathname + currentUrl.search + h); },
    replace(href) { replacedNav = href; currentUrl = new URL(href); }
  };

  const history = {
    replaceState(_s, _t, newHash) {
      currentUrl = new URL(currentUrl.origin + currentUrl.pathname + currentUrl.search + newHash);
    }
  };

  const sessionStorage = {
    getItem: k => storage.has(k) ? storage.get(k) : null,
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: k => storage.delete(k)
  };

  const sandbox = {
    URL: Object.assign(function (u, b) { return new URL(u, b); }, {
      createObjectURL(blob) { lastBlobText = blob._parts.join(""); return "blob:test"; },
      revokeObjectURL() {}
    }),
    Blob: class { constructor(parts) { this._parts = parts; } },
    document,
    location,
    history,
    sessionStorage,
    localStorage: {getItem: () => null, setItem() {}},
    navigator: {
      language: isZh ? "zh-CN" : "en-US",
      clipboard: {writeText: async text => { clipboardWrites.push(String(text)); }}
    },
    scrollY: 0,
    scrollTo() {},
    setTimeout() {},
    addEventListener(name, fn) { (listeners[name] ||= []).push(fn); },
    matchMedia: q => ({matches: reducedMotion && q.includes("prefers-reduced-motion")})
  };
  sandbox.window = sandbox;

  vm.runInNewContext(read("web/shared/lang.js"), sandbox);
  vm.runInNewContext(read("web/experiments/sparc-rar-model.js"), sandbox);
  if (patchModel) patchModel(sandbox.SparcRAR);
  vm.runInNewContext(read("web/experiments/sparc-rar.js"), sandbox);

  function textOf(node) {
    if (!node) return "";
    if (node.nodeType === 3) return node.textContent;
    return (node.textContent || "") + (node.children ? node.children.map(textOf).join(" ") : "");
  }

  return {
    byId, skipLink, rankBtns, viewBtns, presetBtns, location, document, storage,
    textOf,
    getLastScrollArg: () => lastScrollArg,
    getLastDownload: () => lastDownload,
    getDownloadCount: () => downloadCount,
    getClipboardWrites: () => [...clipboardWrites],
    getLastBlobJson: () => lastBlobText ? JSON.parse(lastBlobText) : null,
    getReplacedNav: () => replacedNav,
    triggerHashChange(newHash) {
      location.hash = newHash;
      for (const fn of listeners.hashchange || []) fn();
    },
    setCustomInputs(a, b, c) {
      byId["r2-a"].value = String(a);
      byId["r2-b"].value = String(b);
      byId["r2-c"].value = String(c);
      byId["r2-c"].oninput();
    }
  };
}

// Helper to parse clip rect and SVG path coordinates from rendered innerHTML
function parsePlotSvg(svgHtml) {
  const clipM = /<clipPath id="sparc-clip"><rect x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"\/>/.exec(svgHtml);
  assert.ok(clipM, "SVG must include sparc-clip rect");
  const clip = {
    x: Number(clipM[1]),
    y: Number(clipM[2]),
    w: Number(clipM[3]),
    h: Number(clipM[4])
  };
  const paths = [];
  for (const m of svgHtml.matchAll(/<path ([^>]+)\/>/g)) {
    const attrs = m[1];
    const clsM = /class="([^"]+)"/.exec(attrs);
    const dM = /d="([^"]+)"/.exec(attrs);
    if (!clsM || !dM) continue;
    const dashM = /stroke-dasharray="([^"]+)"/.exec(attrs);
    const pts = [];
    for (const pm of dM[1].matchAll(/[ML](-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)/g)) {
      pts.push({x: Number(pm[1]), y: Number(pm[2])});
    }
    let len = 0;
    for (let i = 1; i < pts.length; i++) {
      len += Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y);
    }
    const insidePts = pts.filter(p =>
      p.x >= clip.x - 0.01 && p.x <= clip.x + clip.w + 0.01 &&
      p.y >= clip.y - 0.01 && p.y <= clip.y + clip.h + 0.01
    );
    paths.push({cls: clsM[1], d: dM[1], dasharray: dashM ? dashM[1] : null, pts, insidePts, len});
  }
  return {clip, paths};
}

test("DOM controller harness: custom Rank 2 plot, legend, hash, hashchange reset, lang switch, and JSON export", () => {
  const sessionStore = new Map();
  const enApp = mountController({lang: "en", sessionStore});

  // 1. Default chart legend includes BOTH Unit MLS and Fitted MLS (g0 = 1.13), displays literal Rank 1 formula,
  // distinct s_- vs s_+ metric cells, exact unit/fitted dex readout order, and sub-Newtonian badge
  assert.equal(enApp.byId["model-formula"].textContent, "y = θ₀(|θ₁ + x|^θ₂ + x)");
  assert.equal(enApp.byId["model-params"].textContent, "θ₀ = 0.84, θ₁ = −0.02, θ₂ = 0.38");
  assert.equal(enApp.byId["stat-sminus"].textContent, "0");
  assert.equal(enApp.byId["stat-splus"].textContent, "1");
  // Unit MLS max dex (0.9556) MUST appear before Fitted MLS max dex (0.9803) for Rank 1
  assert.equal(enApp.byId["stat-dex"].textContent, "0.9556 / 0.9803");
  const r1TableRow = enApp.byId["comparison-rows"].children[0];
  assert.equal(r1TableRow.children[5].textContent, "0.9556");
  assert.equal(r1TableRow.children[6].textContent, "0.9803");
  assert.ok(enApp.textOf(enApp.byId["status-badges"]).includes("Sub-Newtonian dip"),
    "Rank 1 status badges must report Sub-Newtonian dip");
  // Verify ALL 10 models display their exact formula in #model-formula (including Rank 5)
  for (const m of M.MODELS) {
    enApp.rankBtns.find(b => b.dataset.rank === m.id).onclick();
    assert.equal(enApp.byId["model-formula"].textContent, m.formula, `${m.id} displayed formula`);
  }
  enApp.rankBtns.find(b => b.dataset.rank === "rank-1").onclick();
  const keyTextDefault = enApp.textOf(enApp.byId["chart-key"]);
  assert.ok(keyTextDefault.includes("Selected ESR fit"));
  assert.ok(keyTextDefault.includes("Unit MLS (g₀ = 1)"));
  assert.ok(keyTextDefault.includes("Fitted MLS (g₀ = 1.13)"));

  // Verify SPARC shaded band <rect class="sparc-band"> maps accurately to [0.00832, 65.4]
  const r1Html = enApp.byId["plot"].innerHTML;
  const r1Svg = parsePlotSvg(r1Html);
  const bandM = /<rect class="sparc-band" x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"\/>/.exec(r1Html);
  assert.ok(bandM, "SVG must render SPARC shaded band rect");
  const mapPlotX = xVal => r1Svg.clip.x + ((Math.log10(xVal) - (-3)) / 6) * r1Svg.clip.w;
  const expBandX1 = mapPlotX(M.SPARC_RANGE.min);
  const expBandX2 = mapPlotX(M.SPARC_RANGE.max);
  approx(Number(bandM[1]), expBandX1, 0.05, "SPARC band start x maps to 0.00832");
  approx(Number(bandM[1]) + Number(bandM[3]), expBandX2, 0.05, "SPARC band end x maps to 65.4");

  // Verify visible rendered SVG paths exist inside clip bounds & Unit MLS vs Fitted MLS are distinct!
  const r1Esr = r1Svg.paths.filter(p => p.cls === "curve-esr");
  assert.ok(r1Esr.length >= 1 && r1Esr.some(p => p.insidePts.length >= 10 && p.len > 100),
    "Rank 1 SVG must render visible ESR curve inside clip bounds");
  const unitMlsPath = r1Svg.paths.find(p => p.cls === "curve-mls");
  const fitMlsPath = r1Svg.paths.find(p => p.cls === "curve-mls-fit");
  assert.ok(unitMlsPath && fitMlsPath && unitMlsPath.pts.length > 20 && fitMlsPath.pts.length > 20);
  assert.notEqual(unitMlsPath.d, fitMlsPath.d, "Unit MLS and Fitted MLS SVG paths must have distinct coordinates");

  // Independent SVG coordinate verification across ALL 3 views (rar, boost, slope)
  const r1RarEsr = r1Esr[0];
  const r1RarEsrD = r1RarEsr.d;
  const mapRarY = log10Y =>
    (r1Svg.clip.y + r1Svg.clip.h) - ((log10Y - (-2)) / (4 - (-2))) * r1Svg.clip.h;
  approx(r1RarEsr.pts[0].y, mapRarY(Math.log10(M.evaluateModel("rank-1", 1e-3).y)), 0.05, "RAR SVG y at x=1e-3");
  approx(r1RarEsr.pts[r1RarEsr.pts.length - 1].y, mapRarY(Math.log10(M.evaluateModel("rank-1", 1e3).y)), 0.05, "RAR SVG y at x=1e3");

  enApp.viewBtns.find(b => b.dataset.view === "boost").onclick();
  const r1BoostSvg = parsePlotSvg(enApp.byId["plot"].innerHTML);
  const r1BoostEsr = r1BoostSvg.paths.find(p => p.cls === "curve-esr");
  assert.notEqual(r1BoostEsr.d, r1RarEsrD, "Boost view SVG path must differ from RAR view");
  const mapBoostY = log10Boost =>
    (r1BoostSvg.clip.y + r1BoostSvg.clip.h) - ((log10Boost - (-1.5)) / (2.5 - (-1.5))) * r1BoostSvg.clip.h;
  approx(r1BoostEsr.pts[0].y, mapBoostY(Math.log10(M.evaluateModel("rank-1", 1e-3).boost)), 0.05, "Boost SVG y at x=1e-3");
  approx(r1BoostEsr.pts[r1BoostEsr.pts.length - 1].y, mapBoostY(Math.log10(M.evaluateModel("rank-1", 1e3).boost)), 0.05, "Boost SVG y at x=1e3");

  enApp.viewBtns.find(b => b.dataset.view === "slope").onclick();
  const r1SlopeSvg = parsePlotSvg(enApp.byId["plot"].innerHTML);
  const r1SlopeEsrs = r1SlopeSvg.paths.filter(p => p.cls === "curve-esr");
  assert.ok(r1SlopeEsrs.length >= 2, "Rank 1 slope view splits across cusp at x = 0.02");
  const r1SlopeFirst = r1SlopeEsrs[0];
  const r1SlopeLast = r1SlopeEsrs[r1SlopeEsrs.length - 1];
  const r1SlopeAllD = r1SlopeEsrs.map(p => p.d).join("|");
  assert.notEqual(r1SlopeAllD, r1RarEsrD, "Slope view SVG path must differ from RAR view");
  assert.notEqual(r1SlopeAllD, r1BoostEsr.d, "Slope view SVG path must differ from Boost view");
  const mapSlopeY = sVal =>
    (r1SlopeSvg.clip.y + r1SlopeSvg.clip.h) - ((sVal - (-2)) / (2.5 - (-2))) * r1SlopeSvg.clip.h;
  approx(r1SlopeFirst.pts[0].y, mapSlopeY(M.evaluateModel("rank-1", 1e-3).slope), 0.05, "Slope SVG y at x=1e-3");
  approx(r1SlopeLast.pts[r1SlopeLast.pts.length - 1].y, mapSlopeY(M.evaluateModel("rank-1", 1e3).slope), 0.05, "Slope SVG y at x=1e3");
  enApp.viewBtns.find(b => b.dataset.view === "rar").onclick();

  // Rank 8 RAR SVG geometry: cusp (0.0018, 0.001296) and BOTH dashed sub-Newtonian red overlays inside #sparc-clip!
  enApp.rankBtns.find(b => b.dataset.rank === "rank-8").onclick();
  const r8RarHtml = enApp.byId["plot"].innerHTML;
  const r8RarSvg = parsePlotSvg(r8RarHtml);
  const r8RarSubs = r8RarSvg.paths.filter(p => p.cls === "curve-sub");
  assert.equal(r8RarSubs.length, 2, "Rank 8 RAR view must render both sub-Newtonian red intervals");
  for (const sp of r8RarSubs) {
    assert.equal(sp.dasharray, "6 3", "red anomaly overlay must carry stroke-dasharray=\"6 3\" for non-color distinction");
    assert.ok(sp.insidePts.length >= 2 && sp.len > 0.5,
      `Rank 8 RAR sub-Newtonian overlay must have visible points inside clip rect: inside=${sp.insidePts.length}, len=${sp.len}`);
  }
  assert.ok(r8RarHtml.includes('class="sing-dot"'), "Rank 8 RAR view must render visible cusp dot inside clip rect");

  // Narrow mobile viewport (300px) respects container width (<= 400) and STILL shows Rank 8 cusp overlay inside clip!
  const narrowApp = mountController({lang: "en", hash: "#s1/rank-8/rar", plotWidth: 300});
  const narrowVb = narrowApp.byId["plot"].getAttribute("viewBox").split(/\s+/).map(Number);
  assert.ok(narrowVb[2] <= 400 && narrowVb[2] === 300,
    `Narrow viewport SVG viewBox width must respect container (<= 400), got ${narrowVb[2]}`);
  const narrowR8Svg = parsePlotSvg(narrowApp.byId["plot"].innerHTML);
  const narrowR8Subs = narrowR8Svg.paths.filter(p => p.cls === "curve-sub");
  assert.equal(narrowR8Subs.length, 2);
  for (const sp of narrowR8Subs) {
    assert.ok(sp.insidePts.length >= 2 && sp.len > 0.5, "Narrow Rank 8 RAR red overlay must lie inside clip rect");
  }
  assert.ok(narrowApp.byId["plot"].innerHTML.includes('class="sing-dot"'));

  // High-slope refutation indicator toggles accurately for (0, 0.5, -1) vs fitted & subtle-non-blowup
  const sPlusPreset = M.RANK2_PRESETS.find(p => p.id === "counterexample-splus");
  assert.deepEqual([...sPlusPreset.params], [0, 0.5, -1]);
  enApp.rankBtns.find(b => b.dataset.rank === "rank-2").onclick();
  assert.equal(enApp.byId["r2-splus"].className, "ok");
  assert.ok(!enApp.byId["r2-splus"].textContent.includes("REFUTED"));
  const fittedR2Path = parsePlotSvg(enApp.byId["plot"].innerHTML).paths.find(p => p.cls === "curve-esr").d;
  enApp.presetBtns.find(b => b.dataset.preset === "counterexample-splus").onclick();
  assert.equal(enApp.byId["r2-a"].value, "0");
  assert.equal(enApp.byId["r2-b"].value, "0.5");
  assert.equal(enApp.byId["r2-c"].value, "-1");
  assert.equal(enApp.byId["r2-splus"].className, "refuted", "counterexample-splus must mark #r2-splus refuted");
  assert.ok(enApp.byId["r2-splus"].textContent.includes("+∞ / 1 · REFUTED"),
    `expected +∞ / 1 · REFUTED, got ${enApp.byId["r2-splus"].textContent}`);
  const customR2Path = parsePlotSvg(enApp.byId["plot"].innerHTML).paths.find(p => p.cls === "curve-esr").d;
  assert.notEqual(customR2Path, fittedR2Path, "Custom Rank 2 preset must alter plotted SVG path coordinates");
  const zhRefuteApp = mountController({lang: "zh", hash: "#s1/rank-2/rar/counterexample-splus"});
  assert.equal(zhRefuteApp.byId["r2-splus"].className, "refuted");
  assert.ok(zhRefuteApp.byId["r2-splus"].textContent.includes("+∞ / 1 · 反驳表 B1"));
  enApp.presetBtns.find(b => b.dataset.preset === "subtle-non-blowup").onclick();
  assert.equal(enApp.byId["r2-splus"].className, "ok");
  assert.ok(!enApp.byId["r2-splus"].textContent.includes("REFUTED"));

  // Retained explorer state resets cleanly when leaving Rank 2, so EN and ZH match identically on lang switch
  enApp.rankBtns.find(b => b.dataset.rank === "rank-7").onclick();
  assert.equal(enApp.location.hash, "#s1/rank-7/rar");
  assert.equal(enApp.byId["stat-sminus"].textContent, "0.52");
  assert.equal(enApp.byId["stat-splus"].textContent, "1");
  const r7LangUrl = new URL(enApp.byId["language"].href);
  assert.ok(r7LangUrl.pathname.endsWith("/zh/sparc-rar.html"),
    `EN #language link must target /zh/sparc-rar.html, got ${r7LangUrl.href}`);
  assert.equal(r7LangUrl.hash, "#s1/rank-7/rar");
  assert.equal(enApp.byId["r2-a"].value, "-0.99");
  assert.equal(enApp.byId["r2-b"].value, "0.64");
  assert.equal(enApp.byId["r2-c"].value, "0.36");
  enApp.byId["language"].dispatchEvent("click", {preventDefault() {}});
  const zhR7 = mountController({lang: "zh", hash: new URL(enApp.getReplacedNav()).hash, sessionStore});
  assert.equal(zhR7.byId["r2-a"].value, "-0.99");
  assert.equal(zhR7.byId["r2-b"].value, "0.64");
  assert.equal(zhR7.byId["r2-c"].value, "0.36");
  const zhR7LangUrl = new URL(zhR7.byId["language"].href);
  assert.ok(zhR7LangUrl.pathname.endsWith("/sparc-rar.html") && !zhR7LangUrl.pathname.includes("/zh/"),
    `ZH #language link must target EN /sparc-rar.html, got ${zhR7LangUrl.href}`);
  assert.equal(zhR7LangUrl.searchParams.get("lang"), "en");
  assert.equal(zhR7LangUrl.hash, "#s1/rank-7/rar");

  // Independent a, b, and c input handlers: each input updates plot, hash, and readout on its own event!
  enApp.rankBtns.find(b => b.dataset.rank === "rank-2").onclick();
  const basePathBeforeA = parsePlotSvg(enApp.byId["plot"].innerHTML).paths.find(p => p.cls === "curve-esr").d;
  enApp.byId["r2-a"].value = "2";
  enApp.byId["r2-a"].oninput();
  assert.equal(enApp.location.hash, "#s1/rank-2/rar/custom/2/0.64/0.36", "r2-a oninput must update hash");
  const pathAfterA = parsePlotSvg(enApp.byId["plot"].innerHTML).paths.find(p => p.cls === "curve-esr").d;
  assert.notEqual(pathAfterA, basePathBeforeA, "r2-a oninput must update plotted SVG curve");
  assert.ok(enApp.byId["custom-banner"].textContent.includes("(2, 0.64, 0.36)"), "r2-a oninput must update banner");

  enApp.byId["r2-b"].value = "2";
  enApp.byId["r2-b"].oninput();
  assert.equal(enApp.location.hash, "#s1/rank-2/rar/custom/2/2/0.36", "r2-b oninput must update hash");
  const pathAfterB = parsePlotSvg(enApp.byId["plot"].innerHTML).paths.find(p => p.cls === "curve-esr").d;
  assert.notEqual(pathAfterB, pathAfterA, "r2-b oninput must update plotted SVG curve");
  assert.ok(enApp.byId["r2-blowup"].textContent.includes("Yes"), "r2-b oninput must update blow-up readout");

  enApp.byId["r2-c"].value = "-0.5";
  enApp.byId["r2-c"].oninput();
  assert.equal(enApp.location.hash, "#s1/rank-2/rar/custom/2/2/-0.5", "r2-c oninput must update hash");
  const pathAfterC = parsePlotSvg(enApp.byId["plot"].innerHTML).paths.find(p => p.cls === "curve-esr").d;
  assert.notEqual(pathAfterC, pathAfterB, "r2-c oninput must update plotted SVG curve");
  assert.ok(enApp.byId["r2-blowup"].textContent.includes("No"), "r2-c oninput must update blow-up readout");

  // High constant-offset custom curve #s1/rank-2/rar/custom/9/1/5 (y = x + 100000) adapts y-axis and plots inside #sparc-clip
  const highCustomEn = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/9/1/5"});
  const highCustomSvg = parsePlotSvg(highCustomEn.byId["plot"].innerHTML);
  const highCustomEsr = highCustomSvg.paths.filter(p => p.cls === "curve-esr");
  assert.ok(highCustomEsr.length === 1 && highCustomEsr[0].insidePts.length >= 300 && highCustomEsr[0].len > 100,
    `#s1/rank-2/rar/custom/9/1/5 must be visibly plotted inside clip rect: inside=${highCustomEsr[0]?.insidePts.length}, len=${highCustomEsr[0]?.len}`);
  assert.ok(highCustomEn.byId["plot"].innerHTML.includes("10⁶"), "adapted RAR y-axis must format 10⁶ with superscript ⁶");
  assert.ok(!highCustomEn.byId["plot"].innerHTML.includes(">106<"), "must not render broken tick label 106");
  // Boost view also adapts for high constant-offset custom curve #s1/rank-2/boost/custom/99/1/5
  const highBoostEn = mountController({lang: "en", hash: "#s1/rank-2/boost/custom/99/1/5"});
  const highBoostEsr = parsePlotSvg(highBoostEn.byId["plot"].innerHTML).paths.filter(p => p.cls === "curve-esr");
  assert.ok(highBoostEsr.length === 1 && highBoostEsr[0].insidePts.length >= 300 && highBoostEsr[0].len > 50,
    "#s1/rank-2/boost/custom/99/1/5 must adapt y-axis and plot visibly inside clip rect");

  // Completely off-scale / float64-overflowing custom curves show explicit bilingual notice in banner and <desc>
  const offScaleEn = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/1e-7/0/-50"});
  assert.equal(offScaleEn.byId["custom-banner"].hidden, false);
  assert.ok(offScaleEn.byId["custom-banner"].textContent.includes("off-scale"),
    `EN off-scale banner missing notice: ${offScaleEn.byId["custom-banner"].textContent}`);
  assert.ok(/<desc id="plot-desc">[^<]*off-scale[^<]*<\/desc>/.test(offScaleEn.byId["plot"].innerHTML),
    "EN <desc id=\"plot-desc\"> missing off-scale notice");
  const offScaleZh = mountController({lang: "zh", hash: "#s1/rank-2/rar/custom/1e-7/0/-50"});
  assert.equal(offScaleZh.byId["custom-banner"].hidden, false);
  assert.ok(offScaleZh.byId["custom-banner"].textContent.includes("超出范围"),
    `ZH off-scale banner missing notice: ${offScaleZh.byId["custom-banner"].textContent}`);
  assert.ok(/<desc id="plot-desc">[^<]*超出范围[^<]*<\/desc>/.test(offScaleZh.byId["plot"].innerHTML),
    "ZH <desc id=\"plot-desc\"> missing off-scale notice");

  // Subnormal c*ln(B) underflow [1, 1.2, 5e-324] in EN & ZH DOM readouts
  const subCLnBEn = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/1/1.2/5e-324"});
  assert.ok(subCLnBEn.byId["r2-clnb"].textContent.includes("> 0 (float64 underflow)"),
    `EN #r2-clnb must indicate float64 underflow: ${subCLnBEn.byId["r2-clnb"].textContent}`);
  assert.ok(!subCLnBEn.byId["r2-note"].textContent.includes("= 0 > 0"));
  const subCLnBZh = mountController({lang: "zh", hash: "#s1/rank-2/rar/custom/1/1.2/5e-324"});
  assert.ok(subCLnBZh.byId["r2-clnb"].textContent.includes("> 0（float64 下溢）"),
    `ZH #r2-clnb must indicate float64 underflow: ${subCLnBZh.byId["r2-clnb"].textContent}`);
  assert.ok(!subCLnBZh.byId["r2-note"].textContent.includes("= 0 > 0"));

  // Rank 7 and Rank 10 slope views render global derivative-minimum SVG markers at exact mapped coordinates
  for (const minLang of ["en", "zh"]) {
    for (const minRank of ["rank-7", "rank-10"]) {
      const minApp = mountController({lang: minLang, hash: `#s1/${minRank}/slope`});
      const minHtml = minApp.byId["plot"].innerHTML;
      const minSvg = parsePlotSvg(minHtml);
      const dotM = /<circle class="min-dot" cx="([^"]+)" cy="([^"]+)" r="4\.5"><title>([^<]+)<\/title><\/circle>/.exec(minHtml);
      assert.ok(dotM, `${minLang} ${minRank} slope view must render derivative-minimum marker <circle class="min-dot">`);
      const modelMeta = M.getModel(minRank);
      const evAtMin = M.evaluateModel(minRank, modelMeta.derivativeMin.x);
      const expCx = minSvg.clip.x + ((Math.log10(modelMeta.derivativeMin.x) - (-3)) / 6) * minSvg.clip.w;
      const expCy = (minSvg.clip.y + minSvg.clip.h) - ((evAtMin.slope - (-2)) / (2.5 - (-2))) * minSvg.clip.h;
      approx(Number(dotM[1]), expCx, 0.05, `${minLang} ${minRank} min-dot cx`);
      approx(Number(dotM[2]), expCy, 0.05, `${minLang} ${minRank} min-dot cy`);
      assert.ok(dotM[3].includes(modelMeta.derivativeMin.dy.toFixed(6)),
        `${minLang} ${minRank} min-dot title missing derivative minimum: ${dotM[3]}`);
    }
  }

  // Rank 9 SVG geometry & displayed formula/params
  enApp.rankBtns.find(b => b.dataset.rank === "rank-9").onclick();
  assert.ok(enApp.byId["model-formula"].textContent.includes("x^(−1/4)"),
    `Rank 9 formula must contain x^(−1/4), got ${enApp.byId["model-formula"].textContent}`);
  assert.ok(!enApp.byId["model-formula"].textContent.includes("x⁻¹/⁴"),
    `Rank 9 formula must not use ambiguous x⁻¹/⁴, got ${enApp.byId["model-formula"].textContent}`);
  assert.ok(enApp.byId["model-params"].textContent.includes("−2.14"),
    `Rank 9 params must contain −2.14, got ${enApp.byId["model-params"].textContent}`);
  const r9RarSvg = parsePlotSvg(enApp.byId["plot"].innerHTML);
  const r9RarSubs = r9RarSvg.paths.filter(p => p.cls === "curve-sub");
  assert.equal(r9RarSubs.length, 2, "Rank 9 RAR view must render both sub-Newtonian red paths");
  for (const sp of r9RarSubs) {
    assert.ok(sp.pts.length >= 2 && sp.insidePts.length >= 2 && sp.len > 0.5,
      `Rank 9 RAR sub-Newtonian red path must have nonzero visible length inside clip rect: len=${sp.len}, pts=${sp.pts.length}`);
  }
  enApp.viewBtns.find(b => b.dataset.view === "slope").onclick();
  const r9SlopeSvg = parsePlotSvg(enApp.byId["plot"].innerHTML);
  const r9SlopeSubs = r9SlopeSvg.paths.filter(p => p.cls === "curve-sub");
  assert.ok(r9SlopeSubs.length >= 1, "Rank 9 slope view must render red negative-slope branch");
  assert.ok(
    r9SlopeSubs.some(p => p.insidePts.length >= 2 && p.len > 5),
    "Rank 9 post-pole red negative-slope branch must lie visibly INSIDE the SVG clip rect with nonzero length"
  );

  // Precision-sensitive DOM readouts: (-1, 1 + 2e-16, -0.00001), (-1, 0.5, 0.49999), and (-0.99999999, 0.5, 50)
  enApp.setCustomInputs(-1, 1 + 2e-16, -0.00001);
  assert.ok(enApp.byId["r2-sminus"].textContent.includes("−0.00001 / 0"),
    `r2-sminus must preserve exact −0.00001 / 0: ${enApp.byId["r2-sminus"].textContent}`);
  assert.ok(!enApp.byId["r2-sminus"].textContent.startsWith("0 / 0"));
  assert.ok(enApp.byId["r2-clnb"].textContent.includes("e−"),
    `r2-clnb must show scientific notation: ${enApp.byId["r2-clnb"].textContent}`);
  // Exact slope display for #s1/rank-2/slope/custom/-1/0.5/0.49999 in both EN & ZH (never rounded to 0.5)
  for (const slopeLang of ["en", "zh"]) {
    const slope49 = mountController({lang: slopeLang, hash: "#s1/rank-2/slope/custom/-1/0.5/0.49999"});
    assert.equal(slope49.byId["stat-sminus"].textContent, "0.49999", `${slopeLang} #stat-sminus`);
    assert.ok(slope49.byId["r2-sminus"].textContent.startsWith("0.49999 / 0"), `${slopeLang} #r2-sminus`);
    assert.ok(slope49.byId["r2-note"].textContent.includes("s₋ = min(c, 1) = 0.49999"), `${slopeLang} #r2-note`);
    assert.ok(slope49.byId["plot-caption"].textContent.includes("s₋ = min(c, 1) = 0.49999"), `${slopeLang} #plot-caption`);
    assert.ok(!slope49.byId["r2-note"].textContent.includes("= 0.5"), `${slopeLang} #r2-note must not round to 0.5`);
    assert.ok(!slope49.byId["plot-caption"].textContent.includes("= 0.5"), `${slopeLang} #plot-caption must not round to 0.5`);
    assert.ok(slope49.byId["plot"].innerHTML.includes("s₋ = 0.49999"), `${slopeLang} SVG <desc> must preserve s₋ = 0.49999`);
  }
  enApp.setCustomInputs(-0.99999999, 0.5, 50);
  assert.ok(enApp.byId["stat-y0"].textContent.includes("float64 underflow"),
    `stat-y0 must distinguish float64 underflow from 0: ${enApp.byId["stat-y0"].textContent}`);
  // Lossless custom parameter display in banner, SVG <desc>, and explanation (never rounds away differences!)
  enApp.setCustomInputs(1, 1.00001, 1);
  assert.ok(enApp.byId["custom-banner"].textContent.includes("1.00001"),
    `custom-banner must preserve 1.00001: ${enApp.byId["custom-banner"].textContent}`);
  assert.ok(!enApp.byId["custom-banner"].textContent.includes("(1, 1, 1)"));
  assert.ok(enApp.byId["plot"].innerHTML.includes("1.00001"),
    "SVG <desc> must preserve 1.00001");
  assert.ok(!enApp.byId["plot"].innerHTML.includes("(1, 1, 1)"));
  enApp.setCustomInputs(-0.99999, 0.5, -1);
  assert.ok(enApp.byId["custom-banner"].textContent.includes("−0.99999"),
    `custom-banner must preserve −0.99999: ${enApp.byId["custom-banner"].textContent}`);
  assert.ok(!enApp.byId["custom-banner"].textContent.includes("(−1,"));
  assert.ok(enApp.byId["plot"].innerHTML.includes("−0.99999"), "SVG <desc> must preserve −0.99999");
  assert.ok(enApp.byId["r2-note"].textContent.includes("−0.99999"), "r2-note must preserve −0.99999");

  // Underflow-to-zero rejection in custom form inputs and URL hash
  const hashBeforeUnderflow = enApp.location.hash;
  enApp.setCustomInputs("1e-999", 0.5, -1);
  assert.equal(enApp.byId["r2-error"].hidden, false, "1e-999 must trigger form validation error");
  assert.equal(enApp.location.hash, hashBeforeUnderflow,
    "rejected 1e-999 input must not mutate active custom state to 0");
  const ufHashApp = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/1e-999/0.5/-1"});
  assert.equal(ufHashApp.byId["hash-warning"].hidden, false, "1e-999 hash must show hash-warning");
  assert.equal(ufHashApp.byId["r2-a"].value, "-0.99", "rejected hash must keep fitted Rank 2 params, never 0");
  assert.equal(ufHashApp.byId["custom-banner"].hidden, true);

  enApp.rankBtns.find(b => b.dataset.rank === "rank-1").onclick();

  // 2. Slope view caption NEVER claims red means y < x
  enApp.viewBtns.find(b => b.dataset.view === "slope").onclick();
  assert.ok(enApp.byId["plot-caption"].textContent.includes("s < 0"));
  assert.ok(!enApp.byId["plot-caption"].textContent.includes("y < x"));
  enApp.viewBtns.find(b => b.dataset.view === "rar").onclick();

  // 3. Enter custom Rank 2 parameters (-1, 0.5, -1) -> verify plot, legend, hash, language link, aria-label, JSON export
  enApp.setCustomInputs(-1, 0.5, -1);
  assert.equal(enApp.location.hash, "#s1/rank-2/rar/custom/-1/0.5/-1");
  const customLangUrl = new URL(enApp.byId["language"].href);
  assert.ok(customLangUrl.pathname.endsWith("/zh/sparc-rar.html"),
    `Custom EN #language link must target /zh/sparc-rar.html, got ${customLangUrl.href}`);
  assert.equal(customLangUrl.hash, "#s1/rank-2/rar/custom/-1/0.5/-1");
  const keyTextCustom = enApp.textOf(enApp.byId["chart-key"]);
  assert.ok(keyTextCustom.includes("Custom Rank 2 curve"), "legend must label custom Rank 2 curve");
  assert.ok(!keyTextCustom.includes("Selected ESR fit"), "legend must not call custom curve Selected ESR fit");
  assert.ok(keyTextCustom.includes("Fitted MLS (g₀ = 1.13)"));
  assert.ok(enApp.byId["r2-note"].textContent.includes("y(0⁺) = +∞"));
  assert.ok(enApp.byId["r2-note"].textContent.includes("s₋ = c = −1"));
  assert.ok(!enApp.byId["r2-note"].textContent.includes("y(0⁺) = 0"));
  // Accessible chart narration uses aria-labelledby="plot-heading" + distinct <desc> without triple redundancy
  assert.equal(enApp.byId["plot"].getAttribute("aria-labelledby"), "plot-heading");
  assert.equal(enApp.byId["plot"].getAttribute("aria-label"), null);
  assert.equal(enApp.byId["plot"].getAttribute("aria-describedby"), "plot-desc plot-caption");
  const descMatch = /<desc id="plot-desc">([^<]+)<\/desc>/.exec(enApp.byId["plot"].innerHTML);
  assert.ok(descMatch && descMatch[1].includes("Custom Rank 2"), "SVG <desc> must describe Custom Rank 2");
  assert.ok(!descMatch[1].includes(enApp.byId["plot-caption"].textContent),
    "SVG <desc> must stay distinct from #plot-caption to avoid redundant narration");

  // 4. JSON export separates fitted_model and plotted_model cleanly
  enApp.byId["save-result"].onclick();
  const exported = enApp.getLastBlobJson();
  assert.equal(exported.fitted_model.rank_id, "rank-2");
  assert.deepEqual(exported.fitted_model.params, [-0.99, 0.64, 0.36]);
  assert.equal(exported.plotted_model.kind, "custom-rank-2");
  assert.deepEqual(exported.plotted_model.params, [-1, 0.5, -1]);
  assert.equal(exported.plotted_model.limits.y0, "Infinity");
  assert.equal(exported.plotted_model.limits.sMinus, -1);
  assert.ok(enApp.getLastDownload().download.includes("rank-2-custom-rar.json"));

  // 5. Language switch via web/shared/lang.js preserves custom hash & reloads exact same custom model in ZH!
  enApp.byId["language"].dispatchEvent("click", {preventDefault() {}});
  const navUrl = new URL(enApp.getReplacedNav());
  assert.ok(navUrl.pathname.endsWith("/zh/sparc-rar.html"));
  assert.equal(navUrl.hash, "#s1/rank-2/rar/custom/-1/0.5/-1");

  const zhApp = mountController({lang: "zh", hash: navUrl.hash, sessionStore});
  assert.equal(zhApp.byId["r2-a"].value, "-1");
  assert.equal(zhApp.byId["r2-b"].value, "0.5");
  assert.equal(zhApp.byId["r2-c"].value, "-1");
  assert.equal(zhApp.byId["custom-banner"].hidden, false);
  const zhKeyText = zhApp.textOf(zhApp.byId["chart-key"]);
  assert.ok(zhKeyText.includes("自定义 Rank 2 曲线"));
  assert.ok(zhKeyText.includes("拟合 MLS (g₀ = 1.13)"));
  assert.ok(zhApp.byId["r2-note"].textContent.includes("y(0⁺) = +∞"));
  assert.ok(zhApp.byId["r2-note"].textContent.includes("s₋ = c = −1"));

  // 6. hashchange back to bare #s1/rank-2/rar resets BOTH plot AND Rank 2 inputs atomically!
  zhApp.triggerHashChange("#s1/rank-2/rar");
  assert.equal(zhApp.byId["custom-banner"].hidden, true);
  assert.equal(zhApp.byId["custom-card-summary"].hidden, true);
  assert.equal(zhApp.byId["published-fit-label"].hidden, true);
  assert.equal(zhApp.byId["r2-a"].value, "-0.99");
  assert.equal(zhApp.byId["r2-b"].value, "0.64");
  assert.equal(zhApp.byId["r2-c"].value, "0.36");
  assert.ok(zhApp.textOf(zhApp.byId["chart-key"]).includes("当前 ESR 模型"));

  // 7. EN & ZH JSON exports for integer and fractional near-cancellation Rank 2 probes
  for (const expLang of ["en", "zh"]) {
    const app100 = mountController({lang: expLang, hash: "#s1/rank-2/rar/custom/-3.207202185381504e-13/0.75/-1"});
    app100.byId["save-result"].onclick();
    const expJson = app100.getLastBlobJson();
    const p100 = expJson.probes.find(p => p.x === 100);
    assert.equal(p100.singular, false, `${expLang} JSON probe x=100 must not be singular`);
    approx(p100.y, 2.3486842796955107e29, 1e20, `${expLang} JSON probe y(100)`);
    approx(p100.dy, 5.0896558779646666e45, 1e36, `${expLang} JSON probe dy(100)`);
    approx(p100.slope, 2.1670242875830472e18, 1e9, `${expLang} JSON probe slope(100)`);

    const app01 = mountController({lang: expLang, hash: "#s1/rank-2/rar/custom/-1.2589254117941673/10/-1"});
    app01.byId["save-result"].onclick();
    const expJson01 = app01.getLastBlobJson();
    const p01 = expJson01.probes.find(p => p.x === 0.1);
    assert.equal(p01.singular, false, `${expLang} JSON probe x=0.1 must not be singular`);
    approx(p01.y, 1.8121577795597976e16, 1e6, `${expLang} JSON probe y(0.1)`);
    approx(p01.dy, 9.519358973614705e32, 1e20, `${expLang} JSON probe dy(0.1)`);
    approx(p01.slope, 5.253051958823979e15, 1e5, `${expLang} JSON probe slope(0.1)`);
  }

  // 8. Negative-slope captions distinguish visible red curves, off-scale regions, and shallow in-range regions
  for (const expLang of ["en", "zh"]) {
    const narrowNeg = mountController({lang: expLang, hash: "#s1/rank-2/slope/custom/-1/2/-50", plotWidth: 268});
    const negSvg = parsePlotSvg(narrowNeg.byId["plot"].innerHTML);
    const negSubs = negSvg.paths.filter(p => p.cls === "curve-sub");
    assert.ok(negSubs.length >= 1 && negSubs.some(p => p.insidePts.length >= 4 && p.len > 20),
      `${expLang} 268px #s1/rank-2/slope/custom/-1/2/-50 must render visible red curve inside clip rect`);
    assert.ok(narrowNeg.byId["plot-caption"].textContent.includes(expLang === "zh" ? "红色线段标出负斜率区" : "Red marks negative slope"));

    const offNeg = mountController({lang: expLang, hash: "#s1/rank-2/slope/custom/-146/1.005/-50", plotWidth: 268});
    const offNegSvg = parsePlotSvg(offNeg.byId["plot"].innerHTML);
    assert.equal(offNegSvg.paths.filter(p => p.cls === "curve-sub").length, 0,
      `${expLang} completely off-scale negative slope must not emit invisible curve-sub path`);
    const offCap = offNeg.byId["plot-caption"].textContent;
    assert.ok(offCap.includes(expLang === "zh" ? "位于当前纵轴下界" : "lies off-scale below"),
      `${expLang} off-scale negative-slope caption missing explicit notice: ${offCap}`);
    assert.ok(!offCap.includes(expLang === "zh" ? "红色线段标出负斜率区" : "Red marks negative slope"));

    // Shallow/narrow in-range negative slopes (#s1/rank-2/slope/custom/-1/2/-0.001, s in [-7.59e-6, -2.93e-7])
    // must NOT be misclassified as below the y-axis floor (-2)
    for (const pw of [268, 480, 700]) {
      const tinyNeg = mountController({lang: expLang, hash: "#s1/rank-2/slope/custom/-1/2/-0.001", plotWidth: pw});
      const tinyCap = tinyNeg.byId["plot-caption"].textContent;
      assert.ok(!tinyCap.includes(expLang === "zh" ? "位于当前纵轴下界" : "lies off-scale below"),
        `${expLang} ${pw}px shallow in-range negative slope must not claim below y-axis floor: ${tinyCap}`);
      assert.ok(tinyCap.includes(expLang === "zh" ? "当前纵轴范围内存在微小的负斜率区" : "lies inside the plotted y-axis range"),
        `${expLang} ${pw}px shallow in-range negative slope caption missing scale notice: ${tinyCap}`);
      assert.ok(tinyCap.includes("−7.59e−6"),
        `${expLang} ${pw}px shallow in-range negative slope caption missing sample magnitude: ${tinyCap}`);
    }
  }

  // 9. Custom parameters vs published Table 1 fit badge separation for (-1, 1, 0.5)
  for (const expLang of ["en", "zh"]) {
    const linApp = mountController({lang: expLang, hash: "#s1/rank-2/rar/custom/-1/1/0.5"});
    assert.equal(linApp.byId["custom-card-summary"].hidden, false, `${expLang} custom-card-summary must be visible`);
    assert.equal(linApp.byId["published-fit-label"].hidden, false, `${expLang} published-fit-label must be visible`);
    assert.ok(linApp.byId["published-fit-label"].textContent.includes(expLang === "zh" ? "原论文 Table 1 拟合" : "Published fit (Table 1)"));
    const customBadgesText = linApp.textOf(linApp.byId["custom-status-badges"]);
    assert.ok(customBadgesText.includes("y(0⁺) = 0"), `${expLang} custom badges missing y(0⁺) = 0: ${customBadgesText}`);
    assert.ok(customBadgesText.includes("s₋ = 1, s₊ = 1"), `${expLang} custom badges missing slopes: ${customBadgesText}`);
    assert.ok(customBadgesText.includes("y = x"), `${expLang} custom badges missing y = x: ${customBadgesText}`);
  }

  // 10. SVG XML escaping in <desc id="plot-desc"> for all 4 entities (<, >, &, ")
  const ufDescApp = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/-0.99999999/0.5/50"});
  const ufDescMatch = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec(ufDescApp.byId["plot"].innerHTML);
  assert.ok(ufDescMatch, "SVG must contain <desc id=\"plot-desc\">");
  assert.ok(ufDescMatch[1].includes("&gt; 0"), `SVG <desc> must XML-escape '>' as &gt;: ${ufDescMatch[1]}`);
  assert.ok(!/[<>"]|&(?!amp;|lt;|gt;|quot;)/.test(ufDescMatch[1]), `SVG <desc> contains unescaped XML char: ${ufDescMatch[1]}`);
  const xssDescApp = mountController({
    lang: "en",
    hash: "#s1/rank-1/rar",
    patchModel: api => {
      const orig = api.getModel;
      api.getModel = id => ({...orig(id), formula: 'y < 1 & "x" > 0'});
    }
  });
  const xssDescMatch = /<desc id="plot-desc">([\s\S]*?)<\/desc>/.exec(xssDescApp.byId["plot"].innerHTML);
  assert.ok(xssDescMatch && xssDescMatch[1].includes("y &lt; 1 &amp; &quot;x&quot; &gt; 0"),
    `SVG <desc> must escape <, >, &, ": ${xssDescMatch ? xssDescMatch[1] : null}`);
});

test("DOM controller moves keyboard focus to #plot-heading on comparison table row activation and honors reduced motion", () => {
  const app = mountController({lang: "en", reducedMotion: true});
  const rows = app.byId["comparison-rows"].children;
  const r7Btn = rows[6].children[0].children[0];
  assert.equal(r7Btn.textContent, "Rank 7");

  r7Btn.focus();
  assert.equal(app.document.activeElement, r7Btn);
  r7Btn.onclick();

  // Focus moves cleanly to #plot-heading so keyboard focus is never left off-screen below the viewport!
  assert.equal(app.byId["comparison-rows"].children[6].children[0].children[0], r7Btn);
  assert.equal(app.document.activeElement, app.byId["plot-heading"]);
  assert.equal(r7Btn.getAttribute("aria-pressed"), "true");
  assert.equal(rows[6].className, "selected");
  assert.deepEqual({...app.getLastScrollArg()}, {behavior: "auto", block: "start"});
});

test("EN and ZH pages have true conservative lower bounds, non-color indicators, matching IDs, and discovery links", () => {
  const js = read("web/experiments/sparc-rar.js");
  const requiredIds = [...new Set([...js.matchAll(/\bget\("([^"]+)"\)/g)].map(m => m[1]))];
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
    assert.equal(new Set(ids).size, ids.length, `Duplicate ID in ${file}`);
    for (const id of requiredIds) {
      assert.ok(ids.includes(id), `Missing id="${id}" in ${file}`);
    }
    const scripts = [...html.matchAll(/<script defer src="\.{1,2}\/([^"]+)"/g)].map(m => m[1]);
    assert.deepEqual(scripts, [
      "web/shared/lang.js",
      "web/experiments/sparc-rar-model.js",
      "web/experiments/sparc-rar.js"
    ]);
    // No false mathematical inequalities (>= 0.8904 or >= 0.9690)
    assert.ok(!/(?:≥|>=)\s*0\.8904/.test(html), `${file} contains false inequality >= 0.8904`);
    assert.ok(!/(?:≥|>=)\s*0\.9690/.test(html), `${file} contains false inequality >= 0.9690`);
    // True conservative bounds present
    assert.ok(/(?:>|&gt;)\s*0\.8903/.test(html), `${file} missing true conservative bound > 0.8903`);
    assert.ok(/(?:>|&gt;)\s*0\.9689/.test(html), `${file} missing true conservative bound > 0.9689`);
    // Non-color pass/fail symbols in rank selector, 0^0 = 1 disclosure, and focusable #plot-heading
    assert.ok(html.includes('<span class="dot pass" aria-hidden="true">✓</span>'), `${file} missing ✓ indicator`);
    assert.ok(html.includes('<span class="dot fail" aria-hidden="true">×</span>'), `${file} missing × indicator`);
    assert.ok(html.includes("0⁰ = 1"), `${file} missing explicit 0^0 = 1 convention disclosure`);
    assert.ok(html.includes('id="plot-heading"') && html.includes('tabindex="-1"'), `${file} missing focusable #plot-heading`);
    // Skip-link target #main exists
    assert.ok(html.includes('href="#main"') && html.includes('id="main"'), `${file} missing skip-link target #main`);
    // All 10 rank buttons have distinct data-rank 1..10, WCAG Label in Name, and accurate physicalPass labels/dots
    const rankBtnMatches = [
      ...html.matchAll(/<button[^>]*data-rank="(rank-\d+)"[^>]*\saria-label="([^"]+)"[^>]*><span class="dot (pass|fail)"[^>]*>([✓×])<\/span>/g)
    ];
    assert.equal(rankBtnMatches.length, 10, `${file} must have 10 rank buttons`);
    assert.deepEqual(
      rankBtnMatches.map(m => m[1]),
      M.RANK_IDS,
      `${file} rank buttons must have distinct data-rank rank-1..rank-10`
    );
    const isZhFile = file.startsWith("zh/");
    for (let i = 0; i < 10; i++) {
      const id = rankBtnMatches[i][1];
      const aria = rankBtnMatches[i][2];
      const dotCls = rankBtnMatches[i][3];
      const dotSym = rankBtnMatches[i][4];
      const expectedPass = M.getModel(id).criteria.physicalPass;
      assert.ok(aria.startsWith("R" + (i + 1)), `${file} rank button ${i + 1} aria-label prefix: ${aria}`);
      assert.equal(dotCls, expectedPass ? "pass" : "fail", `${file} ${id} dot class`);
      assert.equal(dotSym, expectedPass ? "✓" : "×", `${file} ${id} dot symbol`);
      if (isZhFile) {
        assert.equal(aria.includes("未通过全局物理条件"), !expectedPass, `${file} ${id} ZH aria-label mismatch: ${aria}`);
        assert.equal(aria.includes("：通过全局物理条件"), expectedPass, `${file} ${id} ZH aria-label pass check: ${aria}`);
      } else {
        assert.equal(aria.includes("passes global physical criteria"), expectedPass, `${file} ${id} EN aria-label pass check: ${aria}`);
        assert.equal(aria.includes("fails global physical criteria"), !expectedPass, `${file} ${id} EN aria-label fail check: ${aria}`);
      }
    }
    // SVG uses aria-labelledby="plot-heading" (no triple-redundant aria-label)
    assert.ok(html.includes('<svg id="plot" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="plot-heading"'),
      `${file} plot SVG must use aria-labelledby="plot-heading"`);
    // Strict MOND criteria explicitly stated (s_- = 1/2, s_+ = 1, y/x -> 1, smooth, monotone, super-Newtonian, y(0+) = 0)
    assert.ok(html.includes("s₋ = 1/2") && html.includes("s₊ = 1") && html.includes("y(0⁺) = 0"),
      `${file} must explicitly state strict MOND criteria (s₋ = 1/2, s₊ = 1, y(0⁺) = 0)`);
    // Comparison table stays inside horizontally scrollable .table-wrap container
    assert.ok(/<div class="table-wrap"[^>]*>\s*<table>/.test(html), `${file} must wrap comparison table in .table-wrap`);
    // Improved Chinese terminology: zero occurrences of "零重子底噪"
    assert.equal(html.includes("零重子底噪"), false, `${file} must not use 零重子底噪`);
  }
  const css = read("web/experiments/sparc-rar.css");
  assert.ok(/\.table-wrap\s*\{[^}]*overflow-x:\s*auto/.test(css),
    "sparc-rar.css .table-wrap must preserve overflow-x: auto for mobile horizontal scrolling");
  assert.ok(/\.table-wrap\s*\{[^}]*max-width:\s*100%/.test(css),
    "sparc-rar.css .table-wrap must cap max-width: 100% to prevent document horizontal overflow");
  assert.ok(/\btable\s*\{[^}]*min-width:\s*\d+px/.test(css),
    "sparc-rar.css table must retain min-width so columns remain legible inside .table-wrap");
  assert.ok(read("sparc-rar.html").includes("Unit MLS / Fitted MLS max dex"),
    "sparc-rar.html must label Unit MLS / Fitted MLS max dex order");
  assert.ok(read("sparc-rar.html").includes("strict MOND criteria (y(0⁺) = 0, smooth, monotone, super-Newtonian y ≥ x, Newtonian high limit y/x → 1"),
    "sparc-rar.html strict MOND definition must explicitly include y/x → 1");
  assert.ok(read("zh/sparc-rar.html").includes("单位 MLS / 拟合 MLS 最大 dex"),
    "zh/sparc-rar.html must label 单位 MLS / 拟合 MLS 最大 dex order");
  assert.equal(read("zh/sparc-rar.html").includes("data-zh"), false);
  assert.ok(read("zh/sparc-rar.html").includes("零重子加速度下的非零极限"),
    "zh/sparc-rar.html must use 零重子加速度下的非零极限");
  assert.equal(read("web/experiments/sparc-rar-model.js").includes("零重子底噪"), false);
  assert.equal(read("web/experiments/sparc-rar.js").includes("零重子底噪"), false);
  assert.equal(read("tools/experiments.json").includes("零重子底噪"), false);
  assert.equal(read("zh/feed.xml").includes("零重子底噪"), false);
  // Chinese precision wording must NOT make the inaccurate "两位有效" claim
  assert.equal(read("zh/sparc-rar.html").includes("两位有效"), false, "zh/sparc-rar.html must not claim 两位有效");
  assert.equal(read("sparc-rar.html").includes("两位有效"), false, "sparc-rar.html must not claim 两位有效");
  // Strict MOND badge & table cell must be driven dynamically from strictMondPass (not hardcoded fail)
  assert.ok(js.includes("m.criteria.strictMondPass"), "comparison table must drive strict MOND cell from strictMondPass");
  assert.ok(js.includes("c.strictMondPass"), "status badges must drive strict MOND badge from strictMondPass");
  for (const file of ["index.html", "zh/index.html", "feed.xml", "zh/feed.xml", "sitemap.xml"]) {
    assert.ok(read(file).includes("sparc-rar.html"), `${file} missing sparc-rar.html`);
  }
  // Feed provenance: linked contributions/sparc-rar-1/ JSON is credited as Rank 1 audit, and paper is cited for full table
  const feedEn = read("feed.xml");
  const feedZh = read("zh/feed.xml");
  assert.ok(feedEn.includes("Desmond, Bartlett &amp;amp; Ferreira (arXiv:2301.04368v2)"));
  assert.ok(feedEn.includes("Rank 1 audit record"));
  assert.ok(!feedEn.includes("SPARC RAR 10-model benchmark"));
  assert.ok(feedZh.includes("Desmond、Bartlett 与 Ferreira（arXiv:2301.04368v2）"));
  assert.ok(feedZh.includes("排名 1 审计记录"));
  assert.ok(!feedZh.includes("SPARC RAR 十模型基准"));

  // HTML view buttons must have distinct data-view="rar|boost|slope"
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    const viewGroupMatch = /<div class="view-tabs" id="view-buttons"[^>]*>([\s\S]*?)<\/div>/.exec(html);
    assert.ok(viewGroupMatch, `${file} must contain #view-buttons container`);
    const viewBtnMatches = [...viewGroupMatch[1].matchAll(/<button[^>]*data-view="([^"]+)"[^>]*>([^<]+)<\/button>/g)];
    assert.deepEqual(
      viewBtnMatches.map(m => m[1]),
      ["rar", "boost", "slope"],
      `${file} #view-buttons must expose distinct rar, boost, and slope buttons in order`
    );
    assert.equal(new Set(viewBtnMatches.map(m => m[2].trim())).size, 3,
      `${file} #view-buttons must have three distinct visible labels`);
  }

  // CSS and HTML must never hide the comparison table or its wrapper
  const hiddenRuleRe = /(?:^|[}\s,])(?:[^}]*(?:\.comparison-section|#comparison-details|\.table-wrap|\btable\b|\btbody\b|#comparison-rows)[^{]*)\{([^}]*)\}/gi;
  for (const m of css.matchAll(hiddenRuleRe)) {
    const body = m[1];
    assert.ok(!/\bdisplay\s*:\s*none\b/i.test(body),
      `sparc-rar.css must not hide comparison table with display:none: ${m[0]}`);
    assert.ok(!/\bvisibility\s*:\s*hidden\b/i.test(body),
      `sparc-rar.css must not hide comparison table with visibility:hidden: ${m[0]}`);
  }
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    assert.ok(!/<section[^>]*class="comparison-section"[^>]*\bhidden\b/.test(html),
      `${file} .comparison-section must not be hidden`);
    assert.ok(!/<div[^>]*class="table-wrap"[^>]*\bhidden\b/.test(html),
      `${file} .table-wrap must not be hidden`);
    assert.ok(!/<table[^>]*\bhidden\b/.test(html),
      `${file} comparison table must not be hidden`);
  }

  // HTML headlines in EN & ZH must report exact 2/10 physical and 0/10 strict MOND
  const counts = M.summaryTable().counts;
  const expPhys = `${counts.physical_pass}/${counts.total_models}`;
  const expMond = `${counts.strict_mond_pass}/${counts.total_models}`;
  assert.equal(expPhys, "2/10");
  assert.equal(expMond, "0/10");
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    const headingMatch = /<h2 id="compare-heading"[^>]*>([^<]+)<\/h2>/.exec(html);
    assert.ok(headingMatch, `${file} missing #compare-heading`);
    const heading = headingMatch[1];
    assert.ok(heading.includes(expPhys), `${file} #compare-heading must report ${expPhys}: ${heading}`);
    assert.ok(heading.includes(expMond), `${file} #compare-heading must report ${expMond}: ${heading}`);
    assert.ok(!/\b3\s*\/\s*10\b/.test(html), `${file} must not report bogus 3/10 count`);
  }
});

test("Exported snapshot probes have complete, independently verified derivatives across all 10 published ranks", () => {
  for (const rankId of M.RANK_IDS) {
    const snap = M.buildSnapshot({
      rankId,
      view: "rar",
      url: `https://ephemeral6.github.io/OpenSciLang/sparc-rar.html#s1/${rankId}/rar`
    });
    assert.equal(snap.probes.length, 8, `${rankId} must export 8 standard probes`);
    let regularCount = 0;
    for (const probe of snap.probes) {
      const ev = M.evaluateModel(rankId, probe.x);
      assert.equal(probe.singular, ev.singular, `${rankId} x=${probe.x} singular flag`);
      if (probe.singular) {
        assert.equal(probe.dy, null, `${rankId} singular probe x=${probe.x} dy`);
        assert.equal(probe.slope, null, `${rankId} singular probe x=${probe.x} slope`);
        continue;
      }
      regularCount++;
      assert.equal(typeof probe.y, "number", `${rankId} x=${probe.x} y must be numeric`);
      assert.equal(typeof probe.dy, "number", `${rankId} x=${probe.x} dy must be numeric`);
      assert.equal(typeof probe.boost, "number", `${rankId} x=${probe.x} boost must be numeric`);
      assert.equal(typeof probe.slope, "number", `${rankId} x=${probe.x} slope must be numeric`);
      assert.ok(Number.isFinite(probe.y), `${rankId} x=${probe.x} y must be finite`);
      assert.ok(Number.isFinite(probe.dy), `${rankId} x=${probe.x} dy must be finite`);
      assert.ok(Number.isFinite(probe.boost), `${rankId} x=${probe.x} boost must be finite`);
      assert.ok(Number.isFinite(probe.slope), `${rankId} x=${probe.x} slope must be finite`);
      // Independently verify dy, boost, and slope from central finite difference on y(x)
      const h = probe.x * 1e-6;
      const yPlus = M.evaluateModel(rankId, probe.x + h).y;
      const yMinus = M.evaluateModel(rankId, probe.x - h).y;
      const fdDy = (yPlus - yMinus) / (2 * h);
      const dyTol = Math.max(1e-5, Math.abs(fdDy) * 1e-5);
      approx(probe.dy, fdDy, dyTol, `${rankId} x=${probe.x} exported dy vs finite difference`);
      approx(probe.boost, probe.y / probe.x, Math.max(1e-12, Math.abs(probe.boost) * 1e-12),
        `${rankId} x=${probe.x} exported boost`);
      const expSlope = (probe.x * probe.dy) / probe.y;
      approx(probe.slope, expSlope, Math.max(1e-10, Math.abs(expSlope) * 1e-10),
        `${rankId} x=${probe.x} exported slope`);
    }
    assert.ok(regularCount >= 7, `${rankId} must have at least 7 regular exported probes`);
  }
});

test("Rank 5 rendered SVG curve extends past x = 1 across the full SPARC upper range to x = 1000", () => {
  for (const view of M.VIEWS) {
    const app = mountController({lang: "en", hash: `#s1/rank-5/${view}`, plotWidth: 695});
    const svg = parsePlotSvg(app.byId["plot"].innerHTML);
    const esrPaths = svg.paths.filter(p => p.cls === "curve-esr");
    assert.ok(esrPaths.length >= 1, `Rank 5 ${view} must render curve-esr path`);
    const allPts = esrPaths.flatMap(p => p.pts);
    const maxPx = Math.max(...allPts.map(pt => pt.x));
    const minPx = Math.min(...allPts.map(pt => pt.x));
    const maxLogX = -3 + 6 * ((maxPx - svg.clip.x) / svg.clip.w);
    const minLogX = -3 + 6 * ((minPx - svg.clip.x) / svg.clip.w);
    const x1Px = svg.clip.x + ((0 - (-3)) / 6) * svg.clip.w;
    const aboveOnePts = allPts.filter(pt => pt.x > x1Px + 1);
    assert.ok(aboveOnePts.length >= 20,
      `Rank 5 ${view} must plot curve points above x = 1, got ${aboveOnePts.length}`);
    assert.ok(minLogX <= -2.9, `Rank 5 ${view} must start near x = 1e-3, got log10(x)=${minLogX}`);
    assert.ok(maxLogX >= Math.log10(M.SPARC_RANGE.max),
      `Rank 5 ${view} must extend past SPARC upper bound 65.4, got log10(x)=${maxLogX}`);
    assert.ok(maxLogX >= 2.95, `Rank 5 ${view} must extend to x = 1000, got log10(x)=${maxLogX}`);
  }
});

test("Regression: #s1/rank-2/slope/custom/-0.5/0.5/0.93 resolves steep left-of-cusp negative slopes across widths", () => {
  const segs = M.sampleRank2Curve([-0.5, 0.5, 0.93], {count: 340});
  const pts = segs.flat();
  const leftNeg = pts.filter(p => p.x < 1 && p.x > 0.99999 && p.slope !== null && p.slope < 0);
  assert.ok(leftNeg.length >= 8, `Expected dense left-of-cusp negative slope samples, got ${leftNeg.length}`);
  const minLeftSlope = Math.min(...leftNeg.map(p => p.slope));
  assert.ok(minLeftSlope < -2.0, `Expected sampled slope < -2 immediately left of x = 1, got ${minLeftSlope}`);

  for (const lang of ["en", "zh"]) {
    for (const pw of [268, 323, 695]) {
      const app = mountController({lang, hash: "#s1/rank-2/slope/custom/-0.5/0.5/0.93", plotWidth: pw});
      const svg = parsePlotSvg(app.byId["plot"].innerHTML);
      const subPaths = svg.paths.filter(p => p.cls === "curve-sub");
      assert.ok(subPaths.length >= 1 && subPaths.some(p => p.insidePts.length >= 2 && p.len > 10),
        `${lang} ${pw}px #s1/rank-2/slope/custom/-0.5/0.5/0.93 must render visible red negative-slope overlay`);
      const cap = app.byId["plot-caption"].textContent;
      assert.ok(
        cap.includes(lang === "zh" ? "红色线段标出负斜率区" : "Red marks negative slope"),
        `${lang} ${pw}px caption must report negative-slope region: ${cap}`
      );
    }
  }
});

test("Regression: constant-base Rank 2 overflow exports scaled slope 1/boost instead of 0", () => {
  const ev1000 = M.evaluateRank2(1000, [1e-31, 0, -10]);
  assert.equal(ev1000.y, Infinity);
  assert.equal(ev1000.dy, 1);
  assert.ok(Number.isFinite(ev1000.boost) && ev1000.boost > 0);
  assert.ok(Number.isFinite(ev1000.slope) && ev1000.slope > 0,
    `slope at x=1000 must be strictly positive, got ${ev1000.slope}`);
  approx(ev1000.slope, 1 / ev1000.boost, (1 / ev1000.boost) * 1e-12, "slope === 1/boost");
  approx(ev1000.slope, 1e-307, 1e-318, "slope ≈ 1e-307");

  // Also check subnormal log-scaled fallback when boost itself overflows (x = 1, y = 10^310 + 1)
  const ev1 = M.evaluateRank2(1, [1e-31, 0, -10]);
  assert.equal(ev1.y, Infinity);
  assert.equal(ev1.boost, Infinity);
  assert.ok(Number.isFinite(ev1.slope) && ev1.slope > 0,
    `subnormal slope at x=1 must remain strictly positive, got ${ev1.slope}`);
  approx(ev1.slope, 1e-310, 1e-320, "subnormal slope ≈ 1e-310");

  // Verify JSON snapshot export matches
  const app = mountController({lang: "en", hash: "#s1/rank-2/slope/custom/1e-31/0/-10"});
  app.byId["save-result"].onclick();
  const snap = app.getLastBlobJson();
  const p1000 = snap.probes.find(p => p.x === 1000);
  assert.equal(p1000.y, "Infinity");
  assert.equal(p1000.dy, 1);
  assert.ok(typeof p1000.boost === "number" && Number.isFinite(p1000.boost));
  assert.ok(typeof p1000.slope === "number" && p1000.slope > 0,
    `Exported JSON probe slope at x=1000 must be > 0, got ${p1000.slope}`);
  approx(p1000.slope, 1 / p1000.boost, (1 / p1000.boost) * 1e-12, "JSON probe slope === 1/boost");
});

test("Regression: Rank 7 evaluator stays finite without 1/x overflow at extreme x", () => {
  const ev = M.evaluateModel("rank-7", 1e-310);
  assert.equal(ev.singular, false);
  assert.ok(Number.isFinite(ev.y) && ev.y > 0, `Rank 7 y(1e-310) finite: ${ev.y}`);
  assert.ok(Number.isFinite(ev.dy) && ev.dy > 0, `Rank 7 dy(1e-310) finite: ${ev.dy}`);
  assert.ok(Number.isFinite(ev.boost) && ev.boost > 0, `Rank 7 boost(1e-310) finite: ${ev.boost}`);
  assert.ok(Number.isFinite(ev.slope), `Rank 7 slope(1e-310) finite: ${ev.slope}`);
  approx(ev.dy, 3.280978191297005e148, 1e138, "Rank 7 dy(1e-310)");
  approx(ev.slope, 0.52, 1e-12, "Rank 7 slope(1e-310)");

  // Also check subnormal x and extreme large x
  const evTiny = M.evaluateModel("rank-7", Number.MIN_VALUE);
  assert.ok(Number.isFinite(evTiny.dy) && Number.isFinite(evTiny.slope));
  approx(evTiny.slope, 0.52, 1e-12, "Rank 7 slope(MIN_VALUE)");
  const evHuge = M.evaluateModel("rank-7", 1e300);
  assert.equal(evHuge.y, 1e300);
  assert.equal(evHuge.dy, 1);
  assert.equal(evHuge.boost, 1);
  assert.equal(evHuge.slope, 1);
});

test("Regression: activating custom Rank 2 parameters deselects the published Rank 2 comparison row in EN and ZH", () => {
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash: "#s1/rank-2/rar"});
    const rows = app.byId["comparison-rows"].children;
    const r2Row = rows[1];
    const r2Btn = r2Row.children[0].children[0];
    assert.equal(r2Row.className, "selected", `${lang} published Rank 2 row must be selected initially`);
    assert.equal(r2Btn.getAttribute("aria-pressed"), "true", `${lang} published Rank 2 button aria-pressed initially`);

    // Custom input deselects published Rank 2 row
    app.setCustomInputs(-0.5, 0.5, 0.93);
    assert.equal(r2Row.className, "", `${lang} custom Rank 2 must clear selected class on published Rank 2 row`);
    assert.equal(r2Btn.getAttribute("aria-pressed"), "false",
      `${lang} custom Rank 2 must set aria-pressed="false" on published Rank 2 row`);
    for (let i = 0; i < 10; i++) {
      assert.equal(rows[i].className, "", `${lang} no published row should be selected when custom Rank 2 is active`);
      assert.equal(rows[i].children[0].children[0].getAttribute("aria-pressed"), "false",
        `${lang} no published row button should have aria-pressed="true" when custom Rank 2 is active`);
    }

    // Direct load from custom URL hash also keeps published Rank 2 row deselected
    const directCustom = mountController({lang, hash: "#s1/rank-2/slope/custom/-0.5/0.5/0.93"});
    const directR2Row = directCustom.byId["comparison-rows"].children[1];
    assert.equal(directR2Row.className, "", `${lang} custom hash must not select published Rank 2 row`);
    assert.equal(directR2Row.children[0].children[0].getAttribute("aria-pressed"), "false",
      `${lang} custom hash must set aria-pressed="false" on published Rank 2 row`);

    // Clicking the published Rank 2 comparison row restores selection and fitted state
    r2Btn.onclick();
    assert.equal(r2Row.className, "selected", `${lang} clicking published Rank 2 row must re-select it`);
    assert.equal(r2Btn.getAttribute("aria-pressed"), "true",
      `${lang} clicking published Rank 2 row must set aria-pressed="true"`);
  }
});

test("Interior poles refine both branches past the plot ceiling in RAR and boost views", () => {
  // Sample-level verification for #s1/rank-2/rar/custom/-0.5/0.5/-0.5 (pole at x = 1)
  const segs = M.sampleRank2Curve([-0.5, 0.5, -0.5], {count: 340});
  assert.equal(segs.length, 2, "Interior pole must split into two separate branches");
  const leftTip = segs[0][segs[0].length - 1];
  const rightTip = segs[1][0];
  assert.ok(leftTip.x < 1 && 1 - leftTip.x <= 1e-13, `Left branch must probe within 1e-13 of pole, got x=${leftTip.x}`);
  assert.ok(rightTip.x > 1 && rightTip.x - 1 <= 1e-13, `Right branch must probe within 1e-13 of pole, got x=${rightTip.x}`);
  assert.ok(leftTip.y > 1e6 && rightTip.y > 1e6, `Both pole-adjacent endpoints must exceed 1e6, got ${leftTip.y}, ${rightTip.y}`);
  assert.ok(leftTip.boost > 1e6 && rightTip.boost > 1e6, `Both pole-adjacent boosts must exceed 1e6`);

  for (const [label, hash, poleX] of [
    ["weak pole c=-0.5", "#s1/rank-2/rar/custom/-0.5/0.5/-0.5", 1],
    ["weak pole c=-0.5 boost", "#s1/rank-2/boost/custom/-0.5/0.5/-0.5", 1],
    ["ultra-weak pole c=-0.05", "#s1/rank-2/rar/custom/-0.5/0.5/-0.05", 1],
    ["ultra-weak pole c=-0.05 boost", "#s1/rank-2/boost/custom/-0.5/0.5/-0.05", 1],
    ["rounded-root pole x≈10", "#s1/rank-2/rar/custom/-0.0060466176/0.6/-1", 10],
    ["Rank 9 pole", "#s1/rank-9/rar", M.getModel("rank-9").singularity.x],
    ["Rank 9 pole boost", "#s1/rank-9/boost", M.getModel("rank-9").singularity.x]
  ]) {
    for (const lang of ["en", "zh"]) {
      for (const pw of [268, 695]) {
        const app = mountController({lang, hash, plotWidth: pw});
        const svg = parsePlotSvg(app.byId["plot"].innerHTML);
        const esrPaths = svg.paths.filter(p => p.cls === "curve-esr");
        assert.equal(esrPaths.length, 2, `${label} (${lang}, ${pw}px) must render two separate pole branches`);
        const polePx = svg.clip.x + ((Math.log10(poleX) - (-3)) / 6) * svg.clip.w;
        const leftBranch = esrPaths[0];
        const rightBranch = esrPaths[1];
        const leftEnd = leftBranch.pts[leftBranch.pts.length - 1];
        const rightStart = rightBranch.pts[0];
        assert.ok(Math.abs(leftEnd.x - polePx) <= 0.5,
          `${label} (${lang}, ${pw}px) left branch must approach pole pixel ${polePx}, got ${leftEnd.x}`);
        assert.ok(Math.abs(rightStart.x - polePx) <= 0.5,
          `${label} (${lang}, ${pw}px) right branch must approach pole pixel ${polePx}, got ${rightStart.x}`);
        assert.ok(leftEnd.y <= svg.clip.y + 2,
          `${label} (${lang}, ${pw}px) left branch must climb to/past ceiling ${svg.clip.y}, got y=${leftEnd.y}`);
        assert.ok(rightStart.y <= svg.clip.y + 2,
          `${label} (${lang}, ${pw}px) right branch must climb to/past ceiling ${svg.clip.y}, got y=${rightStart.y}`);
      }
    }
  }
});

test("Distinguish analytically exact roots (=) from binary64-rounded roots (≈) in captions, badges, and JSON", () => {
  // 1. Exact binary64 roots: (-0.5, 0.5, -0.5) at x = 1 and (-3, 9, -1) at x = 0.5
  for (const [params, expX, hash, expExactStr] of [
    [[-0.5, 0.5, -0.5], 1, "#s1/rank-2/rar/custom/-0.5/0.5/-0.5", "1.000000"],
    [[-3, 9, -1], 0.5, "#s1/rank-2/rar/custom/-3/9/-1", "0.500000"]
  ]) {
    const info = M.classifyRank2(params);
    assert.equal(info.singularity.type, "pole");
    assert.equal(info.singularity.x, expX);
    assert.equal(info.singularity.xIsExact, true, `Exact root ${JSON.stringify(params)} must have xIsExact === true`);
    assert.equal(M.evaluateRank2(expX, params).singular, true, `Exact root ${JSON.stringify(params)} evaluates singular at x=${expX}`);

    for (const lang of ["en", "zh"]) {
      const desc = M.describeRank2(info, lang);
      assert.ok(desc.caption.includes(`x = ${expExactStr}`),
        `${lang} exact root caption must use '=': ${desc.caption}`);
      assert.ok(desc.note.includes(`x = ${expExactStr}`),
        `${lang} exact root note must use '=': ${desc.note}`);
      const app = mountController({lang, hash});
      assert.ok(app.byId["plot-caption"].textContent.includes(`x = ${expExactStr}`),
        `${lang} DOM caption must use '=': ${app.byId["plot-caption"].textContent}`);
      app.byId["save-result"].onclick();
      const snap = app.getLastBlobJson();
      assert.equal(snap.plotted_model.singularity.x, expX);
      assert.equal(snap.plotted_model.singularity.x_is_exact, true);
      assert.equal(snap.rank2_explorer.singularity.x_is_exact, true);
    }
  }

  // 2. Binary64-rounded root: #s1/rank-2/rar/custom/-0.0060466176/0.6/-1 (0.6^10 !== 0.0060466176 in binary64)
  const roundedParams = [-0.0060466176, 0.6, -1];
  const roundedInfo = M.classifyRank2(roundedParams);
  assert.equal(roundedInfo.singularity.type, "pole");
  assert.equal(roundedInfo.singularity.x, 10);
  assert.equal(roundedInfo.singularity.xIsExact, false, "Rounded binary64 root must have xIsExact === false");
  const probe10 = M.evaluateRank2(10, roundedParams);
  assert.equal(probe10.singular, false);
  assert.equal(probe10.y, 447857941645932860);

  for (const lang of ["en", "zh"]) {
    const desc = M.describeRank2(roundedInfo, lang);
    assert.ok(desc.caption.includes("x ≈ 10.000000"), `${lang} rounded root caption must use '≈': ${desc.caption}`);
    assert.ok(!desc.caption.includes("x = 10.000000"), `${lang} rounded root caption must NOT claim '=': ${desc.caption}`);
    assert.ok(desc.note.includes("x ≈ 10.000000"), `${lang} rounded root note must use '≈': ${desc.note}`);
    assert.ok(!desc.note.includes("x = 10.000000"), `${lang} rounded root note must NOT claim '=': ${desc.note}`);

    const app = mountController({lang, hash: "#s1/rank-2/rar/custom/-0.0060466176/0.6/-1"});
    const cap = app.byId["plot-caption"].textContent;
    const badgesText = app.textOf(app.byId["custom-status-badges"]);
    assert.ok(cap.includes("x ≈ 10.000000") && !cap.includes("x = 10.000000"), `${lang} DOM caption: ${cap}`);
    assert.ok(badgesText.includes("x ≈ 10") && !badgesText.includes("x = 10"), `${lang} custom badge: ${badgesText}`);

    app.byId["save-result"].onclick();
    const snap = app.getLastBlobJson();
    assert.equal(snap.plotted_model.singularity.type, "pole");
    assert.equal(snap.plotted_model.singularity.x, 10);
    assert.equal(snap.plotted_model.singularity.x_is_exact, false);
    assert.equal(snap.rank2_explorer.singularity.x_is_exact, false);
    const snapProbe10 = snap.probes.find(p => p.x === 10);
    assert.equal(snapProbe10.singular, false);
    assert.equal(snapProbe10.y, 447857941645932860);
  }
});

test("MLS curve identity, all 10 rank SVG curves, mobile plot CSS, Rank 9 pole text, skip link, and sub-Newtonian captions", () => {
  const direct = {
    "rank-1": x => 0.84 * (Math.pow(Math.abs(-0.02 + x), 0.38) + x),
    "rank-2": x => Math.pow(Math.abs(Math.pow(0.64, x) - 0.99), 0.36) + x,
    "rank-3": x => Math.pow(140, Math.pow(Math.abs(0.02 - x), 0.14) - 0.89),
    "rank-4": x => Math.pow(Math.abs(0.35 * (-0.02 + x)), 0.34) + x,
    "rank-5": x => Math.pow(Math.abs(-0.30 - Math.pow(Math.abs(0.02 - x), 0.42)), 2.14),
    "rank-6": x => Math.sqrt(x) * Math.exp(0.5 * Math.pow(Math.abs(-0.02 + x), 0.36)),
    "rank-7": x => Math.pow(Math.pow(1.87, x) / x, -0.52) + x,
    "rank-8": x => Math.sqrt(Math.abs(-0.0018 + x)) + 0.72 * x,
    "rank-9": x => Math.pow(Math.abs(-0.22 + Math.pow(x, -0.25)), -2.14),
    "rank-10": x => Math.pow(Math.sqrt(x) + 1 / x, -0.53) + x
  };
  const mlsDirect = (x, g0) => x / (1 - Math.exp(-Math.sqrt(x / g0)));

  // 1. Unit MLS (g0 = 1.0) vs Fitted MLS (g0 = 1.13) SVG curves numerically match their own formulas across rar, boost, AND slope views
  for (const [view, yMin, yMax] of [["rar", -2, 4], ["boost", -1.5, 2.5], ["slope", -2, 2.5]]) {
    const app = mountController({lang: "en", hash: `#s1/rank-7/${view}`, plotWidth: 695});
    const svg = parsePlotSvg(app.byId["plot"].innerHTML);
    const mapY = yv => svg.clip.y + svg.clip.h - ((yv - yMin) / (yMax - yMin)) * svg.clip.h;
    const unitPath = svg.paths.find(p => p.cls === "curve-mls");
    const fitPath = svg.paths.find(p => p.cls === "curve-mls-fit");
    assert.ok(unitPath && unitPath.pts.length > 50, `${view} must render curve-mls`);
    assert.ok(fitPath && fitPath.pts.length > 50, `${view} must render curve-mls-fit`);
    let maxUnitSwapDiff = 0;
    for (const [pathObj, g0, otherG0, label] of [
      [unitPath, 1.0, 1.13, "curve-mls"],
      [fitPath, 1.13, 1.0, "curve-mls-fit"]
    ]) {
      let maxErr = 0;
      let maxOtherDiff = 0;
      let minDistFromZero = Infinity;
      for (const pt of pathObj.pts) {
        if (pt.y <= svg.clip.y + 3 || pt.y >= svg.clip.y + svg.clip.h - 3) continue;
        const x = Math.pow(10, -3 + 6 * ((pt.x - svg.clip.x) / svg.clip.w));
        let expPy;
        let otherPy;
        if (view === "slope") {
          expPy = mapY(complexStepMls(x, g0).slope);
          otherPy = mapY(complexStepMls(x, otherG0).slope);
          minDistFromZero = Math.min(minDistFromZero, Math.abs(pt.y - mapY(0)));
        } else {
          const yOwn = mlsDirect(x, g0);
          const yOther = mlsDirect(x, otherG0);
          expPy = mapY(Math.log10(view === "rar" ? yOwn : yOwn / x));
          otherPy = mapY(Math.log10(view === "rar" ? yOther : yOther / x));
        }
        maxErr = Math.max(maxErr, Math.abs(pt.y - expPy));
        maxOtherDiff = Math.max(maxOtherDiff, Math.abs(pt.y - otherPy));
      }
      assert.ok(maxErr <= 0.15, `${view} ${label} must match g0=${g0} formula within 0.15px, got ${maxErr}`);
      if (view === "slope") {
        assert.ok(minDistFromZero > 20, `${view} ${label} must remain well above s = 0, got ${minDistFromZero}`);
      }
      maxUnitSwapDiff = Math.max(maxUnitSwapDiff, maxOtherDiff);
    }
    assert.ok(maxUnitSwapDiff >= 0.3,
      `${view} unit vs fitted MLS curves must be measurably distinct, got ${maxUnitSwapDiff}`);
  }

  // 2. All 10 published ranks render their own distinct SVG coordinates matching each rank's independent formula in ALL THREE views (rar, boost, slope)
  const directSlope = (rankId, x) => {
    const h = 1e-6 * x;
    const f = direct[rankId];
    const y = f(x);
    const dy = (f(x + h) - f(x - h)) / (2 * h);
    return (x * dy) / y;
  };
  for (const rankId of M.RANK_IDS) {
    const singX = M.getModel(rankId).singularity.x;
    for (const view of M.VIEWS) {
      const app = mountController({lang: "en", hash: `#s1/${rankId}/${view}`, plotWidth: 695});
      const svgHtml = app.byId["plot"].innerHTML;
      const svg = parsePlotSvg(svgHtml);
      let yMin, yMax;
      if (view === "rar") {
        yMin = svgHtml.includes('text-anchor="end">10⁻³</text>') ? -3 : -2;
        yMax = 4;
      } else if (view === "boost") {
        yMin = -1.5;
        yMax = 2.5;
      } else {
        yMin = rankId === "rank-9" ? -4 : -2;
        yMax = 2.5;
      }
      const mapY = yv => svg.clip.y + svg.clip.h - ((yv - yMin) / (yMax - yMin)) * svg.clip.h;
      const esrPts = svg.paths.filter(p => p.cls === "curve-esr").flatMap(p => p.pts);
      assert.ok(esrPts.length >= 100, `${rankId} (${view}) must plot >= 100 SVG curve points`);

      const interiorPts = esrPts.filter(pt =>
        pt.x >= svg.clip.x + 2 && pt.x <= svg.clip.x + svg.clip.w - 2 &&
        pt.y >= svg.clip.y + 8 && pt.y <= svg.clip.y + svg.clip.h - 8
      );
      assert.ok(interiorPts.length >= 50, `${rankId} (${view}) must have >= 50 interior plotted points`);

      const expectedVal = (id, x) => {
        if (view === "rar") return Math.log10(direct[id](x));
        if (view === "boost") return Math.log10(direct[id](x) / x);
        return directSlope(id, x);
      };

      let maxSelfErr = 0;
      let checkedPts = 0;
      for (const pt of interiorPts) {
        const x = Math.pow(10, -3 + 6 * ((pt.x - svg.clip.x) / svg.clip.w));
        if (singX !== null && Math.abs(x - singX) < 0.08 * singX) continue;
        const ev = expectedVal(rankId, x);
        if (!Number.isFinite(ev)) continue;
        checkedPts++;
        const expPy = mapY(ev);
        maxSelfErr = Math.max(maxSelfErr, Math.abs(pt.y - expPy));
      }
      assert.ok(checkedPts >= 40, `${rankId} (${view}) must verify >= 40 non-singular points`);
      assert.ok(maxSelfErr <= 0.4,
        `${rankId} (${view}) rendered SVG curve must match its own independent formula within 0.4px, got ${maxSelfErr}`);

      if (view === "slope") {
        // Explicitly verify non-constant slope curve (kills replacing any rank's plotted slope with constant 1)
        let maxDiffFromOne = 0;
        for (const pt of interiorPts) {
          maxDiffFromOne = Math.max(maxDiffFromOne, Math.abs(pt.y - mapY(1)));
        }
        assert.ok(maxDiffFromOne > 10,
          `${rankId} (slope) rendered curve must deviate from constant s = 1 by > 10px, got ${maxDiffFromOne}`);
      }

      if (view === "rar") {
        // Confirm rendered curve does NOT match any other rank's formula (kills rendering Rank 4 when Rank 3 is selected, etc.)
        for (const otherId of M.RANK_IDS) {
          if (otherId === rankId) continue;
          let maxDiff = 0;
          for (const pt of interiorPts) {
            const x = Math.pow(10, -3 + 6 * ((pt.x - svg.clip.x) / svg.clip.w));
            const oy = direct[otherId](x);
            if (!(oy > 0 && Number.isFinite(oy))) continue;
            const otherPy = mapY(Math.log10(oy));
            maxDiff = Math.max(maxDiff, Math.abs(pt.y - otherPy));
          }
          assert.ok(maxDiff > 0.8, `${rankId} rendered SVG curve must differ from ${otherId} by > 0.8px, got ${maxDiff}`);
        }
      }
    }
  }

  // 2b. Reference-line SVG coordinates match exact analytical values across boost, slope, and rar views
  {
    const boostApp = mountController({lang: "en", hash: "#s1/rank-7/boost", plotWidth: 695});
    const boostHtml = boostApp.byId["plot"].innerHTML;
    const boostSvg = parsePlotSvg(boostHtml);
    const boostMapY = yv => boostSvg.clip.y + boostSvg.clip.h - ((yv - (-1.5)) / (2.5 - (-1.5))) * boostSvg.clip.h;
    const refMatch = boostHtml.match(/<line class="ref-line" x1="([^"]+)" x2="([^"]+)" y1="([^"]+)" y2="([^"]+)"\/>/);
    assert.ok(refMatch, "boost view must render Newtonian ref-line");
    const expectedY0 = boostMapY(0);
    approx(Number(refMatch[3]), expectedY0, 0.05, "boost Newtonian ref-line y1 must equal mapY(0)");
    approx(Number(refMatch[4]), expectedY0, 0.05, "boost Newtonian ref-line y2 must equal mapY(0)");
    assert.ok(Math.abs(Number(refMatch[3]) - boostMapY(1)) > 20,
      "boost Newtonian ref-line must sit at log10(y/x)=0, not 1");
    const dangerMatch = boostHtml.match(/<rect class="danger-band" x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)"\/>/);
    assert.ok(dangerMatch, "boost view must render sub-Newtonian danger-band");
    approx(Number(dangerMatch[2]), expectedY0, 0.05, "boost danger-band top must start at mapY(0)");

    const slopeApp = mountController({lang: "en", hash: "#s1/rank-7/slope", plotWidth: 695});
    const slopeHtml = slopeApp.byId["plot"].innerHTML;
    const slopeSvg = parsePlotSvg(slopeHtml);
    const slopeMapY = yv => slopeSvg.clip.y + slopeSvg.clip.h - ((yv - (-2)) / (2.5 - (-2))) * slopeSvg.clip.h;
    const targetMatch = slopeHtml.match(/<line class="target-line" x1="[^"]+" x2="[^"]+" y1="([^"]+)" y2="([^"]+)"\/>/);
    const slopeRefMatch = slopeHtml.match(/<line class="ref-line" x1="[^"]+" x2="[^"]+" y1="([^"]+)" y2="([^"]+)"\/>/);
    const zeroMatch = slopeHtml.match(/<line class="zero-line" x1="[^"]+" x2="[^"]+" y1="([^"]+)" y2="([^"]+)"\/>/);
    assert.ok(targetMatch && slopeRefMatch && zeroMatch, "slope view must render target-line, ref-line, and zero-line");
    approx(Number(targetMatch[1]), slopeMapY(0.5), 0.05, "slope target-line at s=0.5");
    approx(Number(slopeRefMatch[1]), slopeMapY(1), 0.05, "slope ref-line at s=1");
    approx(Number(zeroMatch[1]), slopeMapY(0), 0.05, "slope zero-line at s=0");
  }

  // 3. Plot and all ancestor/layout containers must never be hidden or collapsed by CSS at any breakpoint (including @media)
  const css = read("web/experiments/sparc-rar.css");
  const LAYOUT_CONTAINER_RE = /(?:^|[\s>+~,(])(?:\bhtml\b|\bbody\b|\.sparc-page\b|\bmain\b|#main\b|\.wrap\b|\.lab-grid\b|\.intro\b|\.controls\b|#controls\b|\.panel\b|#panel\b|\.plot-box\b|#plot\b|\bsvg\b|\.explorer-section\b|#r2-explorer\b|\.r2-grid\b|\.comparison-section\b|\.methods\b)/i;
  function assertNoHiddenLayoutContainers(cssText, sourceLabel, selRe = LAYOUT_CONTAINER_RE) {
    const stripped = cssText.replace(/\/\*[\s\S]*?\*\//g, "");
    let sawPlotHeightAuto = false;
    for (const m of stripped.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      const selList = m[1].split(",").map(s => s.trim()).filter(Boolean);
      const body = m[2];
      for (const sel of selList) {
        if (!selRe.test(sel)) continue;
        if (/(?:^|[\s>+~])#plot\b/.test(sel) && /\bheight\s*:\s*auto\b/i.test(body)) sawPlotHeightAuto = true;
        assert.ok(!/\bdisplay\s*:\s*none\b/i.test(body), `${sourceLabel} must never hide layout container (${sel}) with display:none: ${m[0]}`);
        assert.ok(!/\bvisibility\s*:\s*hidden\b/i.test(body), `${sourceLabel} must never hide layout container (${sel}) with visibility:hidden: ${m[0]}`);
        assert.ok(!/\bopacity\s*:\s*0(?:\.0+)?\s*(?:!important)?\s*(?:;|$)/i.test(body), `${sourceLabel} must never hide layout container (${sel}) with opacity:0: ${m[0]}`);
        assert.ok(!/(?:^|[;\s])(?:max-)?height\s*:\s*0(?:\.0+)?(?:px|%|em|rem|vh|vw|ch)?\s*(?:!important)?\s*(?:;|$)/i.test(body),
          `${sourceLabel} must never collapse layout container (${sel}) height to 0 (including mobile breakpoints): ${m[0]}`);
        assert.ok(!/(?:^|[;\s])(?:max-)?width\s*:\s*0(?:\.0+)?(?:px|%|em|rem|vh|vw|ch)?\s*(?:!important)?\s*(?:;|$)/i.test(body),
          `${sourceLabel} must never collapse layout container (${sel}) width to 0 (including mobile breakpoints): ${m[0]}`);
      }
    }
    return sawPlotHeightAuto;
  }
  const sawPlotHeightAuto = assertNoHiddenLayoutContainers(css, "sparc-rar.css");
  assert.ok(sawPlotHeightAuto, "sparc-rar.css must keep #plot height:auto so SVG preserves viewBox aspect ratio");
  assertNoHiddenLayoutContainers(
    read("web/shared/site.css"),
    "site.css",
    /(?:^|[\s>+~,(])(?:\bhtml\b|\bbody\b|\.sparc-page\b|\bmain\b|#main\b|\.wrap\b|\.lab-grid\b|\.panel\b|#panel\b|\.plot-box\b|#plot\b)/i
  );
  assert.throws(
    () => assertNoHiddenLayoutContainers(css + "\n@media (max-width: 520px) { .lab-grid { display: none } }", "mutated sparc-rar.css"),
    /must never hide layout container/,
    "CSS visibility check must immediately fail on @media (max-width: 520px) { .lab-grid { display: none } }"
  );
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    assert.ok(!/<div[^>]*class="lab-grid"[^>]*\bhidden\b/.test(html), `${file} .lab-grid must not be hidden`);
    assert.ok(!/<div[^>]*class="plot-box"[^>]*\bhidden\b/.test(html), `${file} .plot-box must not be hidden`);
    assert.ok(!/<svg[^>]*id="plot"[^>]*\bhidden\b/.test(html), `${file} #plot must not be hidden`);
  }

  // 4. Displayed Rank 9 pole text shows 426.8834 (never 246.8834) in EN & ZH captions, badges, and table
  for (const lang of ["en", "zh"]) {
    for (const view of M.VIEWS) {
      const app = mountController({lang, hash: `#s1/rank-9/${view}`});
      const cap = app.byId["plot-caption"].textContent;
      assert.ok(cap.includes("426.8834"), `${lang} Rank 9 ${view} caption must display 426.8834: ${cap}`);
      assert.ok(!cap.includes("246.8834"), `${lang} Rank 9 ${view} caption must not display 246.8834: ${cap}`);
      const badges = app.textOf(app.byId["status-badges"]);
      assert.ok(badges.includes("426.9"), `${lang} Rank 9 ${view} badge must display 426.9: ${badges}`);
      const r9SingCell = app.byId["comparison-rows"].children[8].children[4].textContent;
      assert.ok(r9SingCell.includes("426.88"), `${lang} Rank 9 table row must display 426.88: ${r9SingCell}`);
    }
  }

  // 5. Skip link keeps class="skip" AND lang.js intercepts primary clicks to focus #main while preserving hash
  const siteCss = read("web/shared/site.css");
  assert.ok(/\.skip\s*\{/.test(siteCss) && /\.skip:focus\s*\{/.test(siteCss),
    "web/shared/site.css must define .skip and .skip:focus");
  for (const [file, lang] of [["sparc-rar.html", "en"], ["zh/sparc-rar.html", "zh"]]) {
    const html = read(file);
    assert.ok(/<a\s+class="skip"\s+href="#main"/.test(html),
      `${file} must keep <a class="skip" href="#main"> skip-link class`);
    const stateHash = "#s1/rank-2/slope/custom/-0.5/0.5/0.5";
    const app = mountController({lang, hash: stateHash});
    const clickEv = {
      defaultPrevented: false,
      button: 0,
      metaKey: false,
      ctrlKey: false,
      shiftKey: false,
      altKey: false,
      preventDefault() { this.defaultPrevented = true; }
    };
    app.skipLink.dispatchEvent("click", clickEv);
    assert.equal(clickEv.defaultPrevented, true, `${file} skip-link click must call preventDefault()`);
    assert.equal(app.document.activeElement, app.byId["main"], `${file} skip-link click must focus #main`);
    assert.equal(app.byId["main"].getAttribute("tabindex"), "-1", `${file} skip-link click must set tabindex=-1 on #main`);
    assert.equal(app.location.hash, stateHash, `${file} skip-link click must preserve experiment URL hash`);
    app.byId["main"].dispatchEvent("blur");
    assert.equal(app.byId["main"].hasAttribute("tabindex"), false, `${file} #main blur must clean up temporary tabindex`);

    const modEv = {
      defaultPrevented: false,
      button: 0,
      metaKey: false,
      ctrlKey: true,
      shiftKey: false,
      altKey: false,
      preventDefault() { this.defaultPrevented = true; }
    };
    app.skipLink.dispatchEvent("click", modEv);
    assert.equal(modEv.defaultPrevented, false, `${file} modified skip-link click must not be intercepted`);
  }

  // 6. Plot panel, controls, explorer, and SVG stay visible throughout controller mount and interactive rendering
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    for (const id of ["controls", "panel", "r2-explorer"]) {
      const tagMatch = new RegExp(`<[^>]+\\bid="${id}"[^>]*>`).exec(html);
      assert.ok(tagMatch && /\bhidden\b/.test(tagMatch[0]),
        `${file} must initialize #${id} with hidden attribute so harness matches shipped HTML`);
    }
  }
  function assertPlotVisible(app, ctx) {
    for (const id of ["controls", "panel", "plot", "r2-explorer"]) {
      const el = app.byId[id];
      assert.equal(el.hidden, false, `${ctx}: #${id} must not be hidden`);
      assert.equal(el.hasAttribute("hidden"), false, `${ctx}: #${id} must not have hidden attribute`);
      assert.notEqual(String(el.style.display || "").toLowerCase(), "none", `${ctx}: #${id} must not set style.display="none"`);
      assert.notEqual(String(el.style.visibility || "").toLowerCase(), "hidden", `${ctx}: #${id} must not set style.visibility="hidden"`);
      assert.notEqual(String(el.style.opacity ?? ""), "0", `${ctx}: #${id} must not set style.opacity="0"`);
      const inlineStyle = el.getAttribute("style") || "";
      assert.ok(!/(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?(?:\s*;|$))/i.test(inlineStyle),
        `${ctx}: #${id} inline style must not hide element: ${inlineStyle}`);
    }
    const vb = (app.byId["plot"].getAttribute("viewBox") || "").split(/\s+/).map(Number);
    assert.ok(vb.length === 4 && vb[2] > 0 && vb[3] > 0, `${ctx}: #plot viewBox must have positive dimensions`);
    assert.ok(app.byId["plot"].innerHTML.includes("<path "), `${ctx}: #plot must render SVG paths`);
  }
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash: "#s1/rank-1/rar"});
    assertPlotVisible(app, `${lang} initial mount`);
    app.rankBtns[6].onclick();
    assertPlotVisible(app, `${lang} after rank switch`);
    app.viewBtns[2].onclick();
    assertPlotVisible(app, `${lang} after view switch`);
    app.setCustomInputs(-0.5, 0.5, 0.5);
    assertPlotVisible(app, `${lang} after custom input`);
    app.byId["reset"].onclick();
    assertPlotVisible(app, `${lang} after reset`);
  }

  // 6b. CSS curve classes (.curve-mls, .curve-mls-fit, .curve-esr, .curve-sub) must declare visible strokes
  const sparcCss = read("web/experiments/sparc-rar.css");
  for (const cls of [".curve-mls", ".curve-mls-fit", ".curve-esr", ".curve-sub"]) {
    const escaped = cls.replace(/\./g, "\\.");
    const ruleRe = new RegExp(`#plot\\s+${escaped}\\s*\\{([^}]+)\\}`);
    const m = ruleRe.exec(sparcCss);
    assert.ok(m, `sparc-rar.css must define #plot ${cls}`);
    const body = m[1];
    const strokeMatch = /(?:^|;)\s*stroke\s*:\s*([^;]+)/i.exec(body);
    assert.ok(strokeMatch, `#plot ${cls} must declare a stroke property`);
    const strokeVal = strokeMatch[1].trim().toLowerCase();
    assert.ok(
      strokeVal.length > 0 &&
      strokeVal !== "none" &&
      strokeVal !== "transparent" &&
      !/^#[0-9a-f]{3}0$/i.test(strokeVal) &&
      !/^#[0-9a-f]{6}00$/i.test(strokeVal) &&
      !/^rgba\([^)]*,\s*0(?:\.0+)?\s*\)$/i.test(strokeVal),
      `#plot ${cls} must declare a visible non-none/non-transparent stroke, got "${strokeVal}"`
    );
    const widthMatch = /(?:^|;)\s*stroke-width\s*:\s*([0-9.]+)/i.exec(body);
    assert.ok(widthMatch && Number(widthMatch[1]) > 0, `#plot ${cls} must declare positive stroke-width`);
    assert.ok(!/(?:display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?(?:\s*;|$))/i.test(body),
      `#plot ${cls} must not hide curve via display/visibility/opacity`);
  }

  // 7. Sub-Newtonian captions and legend must state y < x (never y > x) in both EN & ZH
  for (const lang of ["en", "zh"]) {
    for (const rankId of ["rank-1", "rank-3", "rank-5", "rank-6", "rank-8", "rank-9"]) {
      for (const view of ["rar", "boost"]) {
        const app = mountController({lang, hash: `#s1/${rankId}/${view}`});
        const cap = app.byId["plot-caption"].textContent;
        const keyText = app.textOf(app.byId["chart-key"]);
        assert.ok(cap.includes("y < x"), `${lang} ${rankId} ${view} caption must state y < x: ${cap}`);
        assert.ok(!cap.includes("y > x"), `${lang} ${rankId} ${view} caption must never state y > x: ${cap}`);
        assert.ok(keyText.includes("y < x") && !keyText.includes("y > x"),
          `${lang} ${rankId} ${view} chart key must state y < x: ${keyText}`);
      }
    }
  }
});

test("Cancellation-resistant Rank 2 derivative and slope for tiny |c|", () => {
  const x = 1e20;
  const two100 = Math.pow(2, 100);
  const expY = two100 + x;
  const expDy = 1e-18 * Math.LN2 * two100 + 1;
  const expSlope = x * (expDy / expY);

  // Small positive exponent: y = 2^(1e-18 * x) + x
  const pos = M.evaluateRank2(x, [0, 2, 1e-18]);
  assert.equal(pos.singular, false);
  approx(pos.y, expY, expY * 1e-11, "small +c y");
  approx(pos.dy, expDy, expDy * 1e-11, "small +c dy");
  approx(pos.slope, expSlope, expSlope * 1e-11, "small +c slope");
  approx(pos.dy, 878668439484.324, 1e2, "small +c dy vs 70-digit oracle");
  approx(pos.slope, 69.3147180506, 1e-9, "small +c slope vs 70-digit oracle");

  // Small negative exponent with B < 1: y = 0.5^(-1e-18 * x) + x === 2^(1e-18 * x) + x
  const neg = M.evaluateRank2(x, [0, 0.5, -1e-18]);
  assert.equal(neg.singular, false);
  approx(neg.y, expY, expY * 1e-11, "small -c y");
  approx(neg.dy, expDy, expDy * 1e-11, "small -c dy");
  approx(neg.slope, expSlope, expSlope * 1e-11, "small -c slope");

  // Nonzero a with huge B^x >> |a| must also avoid cancellation
  for (const a of [1, -1]) {
    const ev = M.evaluateRank2(x, [a, 2, 1e-18]);
    approx(ev.y, expY, expY * 1e-11, `a=${a} small +c y`);
    approx(ev.dy, expDy, expDy * 1e-11, `a=${a} small +c dy`);
    approx(ev.slope, expSlope, expSlope * 1e-11, `a=${a} small +c slope`);
  }

  // Decaying small negative exponent: y = 2^(-1e-18 * x) + x
  const decay = M.evaluateRank2(x, [0, 2, -1e-18]);
  assert.equal(decay.singular, false);
  approx(decay.y, x, x * 1e-12, "decaying small -c y");
  approx(decay.dy, 1, 1e-12, "decaying small -c dy");
  approx(decay.slope, 1, 1e-12, "decaying small -c slope");
});

test("Analytical one-sided cusp negative-slope detection and caption disclosure for c = 0.97 and 0.99", () => {
  // Sample-level: c = 0.97 probes 1 - 0.5 * Number.EPSILON and captures negative slope s ≈ -0.044747
  const cls97 = M.classifyRank2([-0.5, 0.5, 0.97]);
  const cls99 = M.classifyRank2([-0.5, 0.5, 0.99]);
  assert.equal(cls97.hasAnalyticalNegSlopeCusp, true);
  assert.equal(cls99.hasAnalyticalNegSlopeCusp, true);

  const pts97 = M.sampleRank2Curve([-0.5, 0.5, 0.97]).flat();
  const negPts97 = pts97.filter(p => p.x < 1 && p.slope !== null && p.slope < 0);
  assert.ok(negPts97.length >= 1, "c=0.97 sampling must include 1-ULP left probe capturing s < 0");
  const prevFloatPt = negPts97.find(p => p.x === 1 - 0.5 * Number.EPSILON);
  assert.ok(prevFloatPt, "c=0.97 sampling must include exact prevFloat(1) = 1 - 0.5*Number.EPSILON");
  approx(prevFloatPt.slope, -0.04474675, 1e-6, "c=0.97 slope at prevFloat(1)");

  // Even for c = 0.99 where prevFloat(1) still has s > 0, analytical disclosure must fire in EN and ZH
  assert.ok(M.evaluateRank2(1 - 0.5 * Number.EPSILON, [-0.5, 0.5, 0.99]).slope > 0);

  for (const cVal of ["0.97", "0.99"]) {
    const hash = `#s1/rank-2/slope/custom/-0.5/0.5/${cVal}`;
    for (const lang of ["en", "zh"]) {
      for (const pw of [268, 695]) {
        const app = mountController({lang, hash, plotWidth: pw});
        const cap = app.byId["plot-caption"].textContent;
        if (lang === "en") {
          assert.ok(cap.includes("Analytical negative-slope branch") && cap.includes("s → −∞") && cap.includes("x = 1.000000"),
            `EN ${pw}px ${hash} must disclose unresolved analytical negative-slope cusp branch: ${cap}`);
        } else {
          assert.ok(cap.includes("解析负斜率分支") && cap.includes("s → −∞") && cap.includes("x = 1.000000"),
            `ZH ${pw}px ${hash} must disclose unresolved analytical negative-slope cusp branch: ${cap}`);
        }
      }
    }
  }
});

test("Invalid custom parameter edit disables copy-link and export-JSON buttons until valid state is restored", async () => {
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash: "#s1/rank-2/rar"});
    const copyBtn = app.byId["copy-state"];
    const saveBtn = app.byId["save-result"];

    // 1. Valid custom input keeps exports enabled
    app.setCustomInputs(-0.5, 0.5, 0.5);
    assert.equal(app.byId["r2-error"].hidden, true);
    assert.equal(copyBtn.disabled, false, `${lang} copy-state enabled on valid custom input`);
    assert.equal(saveBtn.disabled, false, `${lang} save-result enabled on valid custom input`);
    assert.equal(copyBtn.getAttribute("aria-disabled"), null);
    assert.equal(saveBtn.getAttribute("aria-disabled"), null);

    // 2. Invalid edit c = 51 shows error and disables both export buttons
    app.setCustomInputs(-0.5, 0.5, 51);
    assert.equal(app.byId["r2-error"].hidden, false, `${lang} c=51 must display error`);
    assert.equal(copyBtn.disabled, true, `${lang} copy-state must be disabled while c=51 is invalid`);
    assert.equal(saveBtn.disabled, true, `${lang} save-result must be disabled while c=51 is invalid`);
    assert.equal(copyBtn.getAttribute("aria-disabled"), "true");
    assert.equal(saveBtn.getAttribute("aria-disabled"), "true");

    // Direct handler calls while invalid must NOT export stale c = 0.5
    const writesBefore = app.getClipboardWrites().length;
    const downloadsBefore = app.getDownloadCount();
    await copyBtn.onclick();
    saveBtn.onclick();
    assert.equal(app.getClipboardWrites().length, writesBefore, `${lang} copy-state must not copy stale URL while invalid`);
    assert.equal(app.getDownloadCount(), downloadsBefore, `${lang} save-result must not export stale JSON while invalid`);

    // 3. Entering valid custom input immediately re-enables both buttons and exports fresh params
    app.setCustomInputs(-0.5, 0.5, 0.4);
    assert.equal(app.byId["r2-error"].hidden, true);
    assert.equal(copyBtn.disabled, false);
    assert.equal(saveBtn.disabled, false);
    assert.equal(copyBtn.getAttribute("aria-disabled"), null);
    assert.equal(saveBtn.getAttribute("aria-disabled"), null);
    await copyBtn.onclick();
    saveBtn.onclick();
    assert.equal(app.getClipboardWrites().length, writesBefore + 1);
    assert.ok(app.getClipboardWrites().at(-1).includes("/custom/-0.5/0.5/0.4"));
    assert.equal(app.getDownloadCount(), downloadsBefore + 1);
    assert.deepEqual(app.getLastBlobJson().plotted_model.params, [-0.5, 0.5, 0.4]);

    // 4. Preset click re-enables exports after invalid input
    app.setCustomInputs(-0.5, 0.5, 51);
    assert.equal(copyBtn.disabled, true);
    assert.equal(saveBtn.disabled, true);
    app.presetBtns[1].onclick();
    assert.equal(app.byId["r2-error"].hidden, true);
    assert.equal(copyBtn.disabled, false);
    assert.equal(saveBtn.disabled, false);

    // 5. Reset button re-enables exports after invalid input
    app.setCustomInputs(-0.5, 0.5, 51);
    assert.equal(copyBtn.disabled, true);
    assert.equal(saveBtn.disabled, true);
    app.byId["reset"].onclick();
    assert.equal(app.byId["r2-error"].hidden, true);
    assert.equal(copyBtn.disabled, false);
    assert.equal(saveBtn.disabled, false);
  }
});

test("Pure log-space subnormal Rank 2 cancellation residual at x = 65.4 matches 90-digit oracle", () => {
  // Independent 90-digit decimal oracle for (-1e-318, 1.3728234446733851e-5, -0.5) at x = 65.4:
  // inner = B^x + a ≈ 2.5197347912373353e-324 (~0.51 * Number.MIN_VALUE).
  const oracleY = 6.2997393894492010e161;
  const oracleDy = 1.3995981698455403e168;
  const oracleSlope = 145297630.02767853;
  const params = [-1e-318, 1.3728234446733851e-5, -0.5];

  const ev = M.evaluateRank2(65.4, params);
  assert.equal(ev.singular, false);
  approx(ev.y, oracleY, oracleY * 1e-6, "API subnormal residual y at x=65.4");
  approx(ev.dy, oracleDy, oracleDy * 1e-6, "API subnormal residual dy at x=65.4");
  approx(ev.slope, oracleSlope, oracleSlope * 1e-6, "API subnormal residual slope at x=65.4");

  const hash = "#s1/rank-2/slope/custom/-1e-318/1.3728234446733851e-5/-0.5";
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash});
    app.byId["save-result"].onclick();
    const snap = app.getLastBlobJson();
    const probe = snap.probes.find(p => p.x === 65.4);
    assert.ok(probe, `${lang} exported snapshot must include x=65.4 probe`);
    assert.equal(probe.singular, false);
    approx(probe.y, oracleY, oracleY * 1e-6, `${lang} JSON probe y at x=65.4`);
    approx(probe.dy, oracleDy, oracleDy * 1e-6, `${lang} JSON probe dy at x=65.4`);
    approx(probe.slope, oracleSlope, oracleSlope * 1e-6, `${lang} JSON probe slope at x=65.4`);
  }
});

test("Analytical one-sided pole negative-slope disclosure for c = -1e-14 and -1e-15", () => {
  for (const cVal of [-1e-14, -1e-15]) {
    const cls = M.classifyRank2([-0.5, 0.5, cVal]);
    assert.equal(cls.singularity.type, "pole");
    assert.equal(cls.singularity.x, 1);
    assert.equal(cls.hasAnalyticalNegSlopePole, true);
    assert.equal(cls.hasAnalyticalNegSlopeCusp, false);
  }
  assert.equal(M.classifyRank2([-0.5, 0.5, 0.5]).hasAnalyticalNegSlopePole, false);
  assert.equal(M.classifyRank2([1, 0.5, -1]).hasAnalyticalNegSlopePole, false);

  for (const cStr of ["-1e-14", "-1e-15"]) {
    const hash = `#s1/rank-2/slope/custom/-0.5/0.5/${cStr}`;
    for (const lang of ["en", "zh"]) {
      for (const pw of [250, 268, 320, 375, 520, 695]) {
        const app = mountController({lang, hash, plotWidth: pw});
        const cap = app.byId["plot-caption"].textContent;
        assert.ok(!cap.includes("0.0004") && !cap.includes("min s ≈") && !cap.includes("最小 s ≈"),
          `${lang} ${pw}px ${hash} must NEVER claim a finite sampled minimum on an unbounded pole branch: ${cap}`);
        if (lang === "en") {
          assert.ok(
            cap.includes("Analytical negative-slope branch") &&
            cap.includes("s → −∞") &&
            cap.includes("right of the pole x = 1.000000"),
            `EN ${pw}px ${hash} must disclose s → −∞ immediately right of the pole: ${cap}`
          );
        } else {
          assert.ok(
            cap.includes("解析负斜率分支") &&
            cap.includes("s → −∞") &&
            cap.includes("紧邻极点 x = 1.000000 右侧"),
            `ZH ${pw}px ${hash} must disclose s → −∞ immediately right of the pole: ${cap}`
          );
        }
      }
    }
  }
});

test("evaluateRank2 handles extreme finite x = 1e308 with c = 0 and tiny c without NaN or overflow", () => {
  // c = 0 under z^0 = 1 convention: y = x + 1, dy = 1, boost = 1, slope = 1
  const z0 = M.evaluateRank2(1e308, [0, 10, 0]);
  assert.deepEqual(z0, {x: 1e308, y: 1e308, dy: 1, boost: 1, slope: 1, singular: false});

  const z0NegA = M.evaluateRank2(1e308, [-1, 10, 0]);
  assert.deepEqual(z0NegA, {x: 1e308, y: 1e308, dy: 1, boost: 1, slope: 1, singular: false});

  // a = 0, B = 10, c = 1e-308 at x = 1e308: 10^(c*x) = 10, dy = 1 + c*ln(10)*10 ≈ 1
  const tinyC = M.evaluateRank2(1e308, [0, 10, 1e-308]);
  assert.equal(tinyC.singular, false);
  assert.equal(Number.isFinite(tinyC.y), true);
  assert.equal(Number.isFinite(tinyC.dy), true);
  assert.equal(Number.isFinite(tinyC.boost), true);
  assert.equal(Number.isFinite(tinyC.slope), true);
  approx(tinyC.y, 1e308, 1e295, "1e308 [0, 10, 1e-308] y");
  approx(tinyC.dy, 1, 1e-12, "1e308 [0, 10, 1e-308] dy");
  approx(tinyC.boost, 1, 1e-12, "1e308 [0, 10, 1e-308] boost");
  approx(tinyC.slope, 1, 1e-12, "1e308 [0, 10, 1e-308] slope");

  // Symmetric decaying-base case: 0.1^(-1e-308 * 1e308) + 1e308 = 10 + 1e308
  const tinyCNeg = M.evaluateRank2(1e308, [0, 0.1, -1e-308]);
  assert.deepEqual(tinyCNeg, {x: 1e308, y: 1e308, dy: 1, boost: 1, slope: 1, singular: false});

  // Comparable exponential term 10^308 at x = 1e308 (c = 3.08e-306): boost = 2, dy = 1 + 308*ln(10), slope = dy / 2
  const comp = M.evaluateRank2(1e308, [0, 10, 3.08e-306]);
  assert.equal(comp.singular, false);
  approx(comp.boost, 2, 1e-11, "1e308 [0, 10, 3.08e-306] boost");
  approx(comp.dy, 1 + 308 * Math.LN10, 1e-9, "1e308 [0, 10, 3.08e-306] dy");
  approx(comp.slope, (1 + 308 * Math.LN10) / 2, 1e-9, "1e308 [0, 10, 3.08e-306] slope");
});

test("Reject decimal strings that round onto exact binary64 classification boundaries (0, -1, +1)", () => {
  // Exact boundary strings must remain accepted
  for (const [tok, expected] of [
    ["0", 0], ["-0", 0], ["+0", 0], ["0.0", 0], [".0", 0], ["0e-999", 0],
    ["1", 1], ["+1", 1], ["1.0", 1], ["1.000", 1], ["1e0", 1], ["10e-1", 1], ["0.1e1", 1], [".1e+1", 1],
    ["-1", -1], ["-1.0", -1], ["-1.00", -1], ["-1e0", -1], ["-10e-1", -1], ["-0.1e1", -1]
  ]) {
    assert.equal(M.parseStrictFinite(tok), expected, `Exact boundary token ${tok} must parse to ${expected}`);
  }

  // Non-exact strings that round onto 0, -1, or +1 in binary64 must be rejected
  for (const tok of [
    "1.0000000000000001",
    "-1.0000000000000001",
    "0.99999999999999999",
    "-0.99999999999999999",
    "10.0000000000000001e-1",
    "-9.9999999999999999e-1",
    "1e-400",
    "-1e-400"
  ]) {
    assert.equal(M.parseStrictFinite(tok), null, `Boundary-rounding token ${tok} must be rejected`);
  }

  // Distinguishable binary64 neighbors must remain accepted
  assert.ok(M.parseStrictFinite("1.0000000000000002") > 1);
  assert.ok(M.parseStrictFinite("-0.9999999999999999") > -1);

  const cases = [
    {
      label: "B rounding to +1",
      raw: ["0", "1.0000000000000001", "1"],
      hash: "#s1/rank-2/rar/custom/0/1.0000000000000001/1"
    },
    {
      label: "a rounding to -1",
      raw: ["-0.99999999999999999", "0.5", "0.5"],
      hash: "#s1/rank-2/rar/custom/-0.99999999999999999/0.5/0.5"
    }
  ];

  for (const tc of cases) {
    assert.equal(M.parseHash(tc.hash), null, `parseHash must reject ${tc.label}: ${tc.hash}`);
    for (const lang of ["en", "zh"]) {
      // 1. UI controller rejects boundary-rounding input, disables exports, and preserves prior valid state
      const app = mountController({lang, hash: "#s1/rank-2/rar/custom/-0.5/0.5/0.5"});
      const prevHash = app.location.hash;
      app.setCustomInputs(tc.raw[0], tc.raw[1], tc.raw[2]);
      assert.equal(app.byId["r2-error"].hidden, false, `${lang} UI must reject ${tc.label}`);
      const errText = app.byId["r2-error"].textContent;
      assert.ok(
        errText.includes("binary64") && (lang === "en" ? errText.includes("classification boundary") : errText.includes("分类边界")),
        `${lang} UI error for ${tc.label} must explain binary64 classification boundary rounding: ${errText}`
      );
      assert.equal(app.byId["copy-state"].disabled, true, `${lang} copy-state disabled for ${tc.label}`);
      assert.equal(app.byId["save-result"].disabled, true, `${lang} save-result disabled for ${tc.label}`);
      assert.equal(app.location.hash, prevHash, `${lang} rejected ${tc.label} must not overwrite URL hash`);

      // 2. URL hash parser rejects boundary-rounding hash and falls back with warning
      const hashApp = mountController({lang, hash: tc.hash});
      assert.equal(hashApp.byId["hash-warning"].hidden, false, `${lang} hash must show warning for ${tc.label}`);
      assert.equal(hashApp.byId["custom-banner"].hidden, true, `${lang} rejected hash must not activate custom plot`);
      assert.equal(hashApp.byId["r2-a"].value, "-0.99", `${lang} rejected hash must keep fitted Rank 2 params`);

      // 3. Exact boundary values remain accepted in UI & URL
      app.setCustomInputs("-1", "1.0", "0");
      assert.equal(app.byId["r2-error"].hidden, true, `${lang} exact (-1, 1.0, 0) must be accepted`);
      assert.equal(app.byId["copy-state"].disabled, false);
      assert.equal(app.byId["save-result"].disabled, false);
    }
  }
  assert.deepEqual(M.parseHash("#s1/rank-2/rar/custom/-1/1.0/0").customParams, [-1, 1, 0]);
});

test("evaluateRank2 avoids underflow false singularity for a = -1 and tiny x * ln(B)", () => {
  const ev = M.evaluateRank2(1e-310, [-1, 1.0000000000000002, 0.5]);
  assert.equal(ev.singular, false, "positive finite x with B > 1 and a = -1 is never singular");
  approx(ev.y, 1.4901161193847656e-163, 1e-173, "underflow a=-1 y matches 100-digit oracle");
  approx(ev.dy, 7.450580596923828e146, 1e137, "underflow a=-1 dy matches 100-digit oracle");
  approx(ev.slope, 0.5, 1e-11, "underflow a=-1 slope matches 0.5");
  approx(ev.boost, 1.4901161193847656e147, 1e137, "underflow a=-1 boost");

  // Symmetric B < 1 case with a = -1 and underflowing x * ln(B)
  const evNeg = M.evaluateRank2(1e-310, [-1, 1 - 1.1102230246251565e-16, 0.5]);
  assert.equal(evNeg.singular, false);
  assert.ok(evNeg.y > 0 && Number.isFinite(evNeg.y));
  assert.ok(evNeg.dy > 0 && Number.isFinite(evNeg.dy));
  approx(evNeg.slope, 0.5, 1e-11, "underflow a=-1, B<1, c=0.5 slope");

  // Negative exponent c = -0.5 with a = -1 and underflowing x * ln(B): s(x) -> -0.5
  const evNegC = M.evaluateRank2(1e-310, [-1, 1.0000000000000002, -0.5]);
  assert.equal(evNegC.singular, false);
  assert.ok(evNegC.y > 1e160 && Number.isFinite(evNegC.y));
  approx(evNegC.slope, -0.5, 1e-11, "underflow a=-1, c=-0.5 slope");
});

test("Endpoint poles at x = xMax (1000) and x = xMin (0.001) climb cleanly to plot ceiling", () => {
  const rightPoleParams = [-(2 ** -1000), 0.5, -0.001];
  const rightInfo = M.classifyRank2(rightPoleParams);
  assert.equal(rightInfo.singularity.type, "pole");
  assert.equal(rightInfo.singularity.x, 1000);
  const rightSegs = M.sampleRank2Curve(rightPoleParams, {count: 340});
  assert.equal(rightSegs.length, 1, "xMax endpoint pole produces one interior left branch");
  assert.ok(1000 - rightSegs[0][rightSegs[0].length - 1].x <= 1e-10, "xMax pole branch probes tightly to x=1000");

  const leftPoleParams = [-0.5, 2 ** -1000, -0.001];
  const leftInfo = M.classifyRank2(leftPoleParams);
  assert.equal(leftInfo.singularity.type, "pole");
  assert.equal(leftInfo.singularity.x, 0.001);
  const leftSegs = M.sampleRank2Curve(leftPoleParams, {count: 340});
  assert.equal(leftSegs.length, 1, "xMin endpoint pole produces one interior right branch");
  assert.ok(leftSegs[0][0].x - 0.001 <= 1e-15, "xMin pole branch probes tightly to x=0.001");

  const rightHashBase = `${rightPoleParams[0]}/0.5/-0.001`;
  const leftHashBase = `-0.5/${leftPoleParams[1]}/-0.001`;
  for (const view of ["rar", "boost"]) {
    for (const lang of ["en", "zh"]) {
      for (const pw of [268, 480, 695]) {
        // Right endpoint pole x = 1000
        const rApp = mountController({lang, hash: `#s1/rank-2/${view}/custom/${rightHashBase}`, plotWidth: pw});
        const rSvg = parsePlotSvg(rApp.byId["plot"].innerHTML);
        const rPaths = rSvg.paths.filter(p => p.cls === "curve-esr");
        assert.equal(rPaths.length, 1, `x=1000 pole (${view}, ${lang}, ${pw}px) renders single left branch`);
        const rEnd = rPaths[0].pts[rPaths[0].pts.length - 1];
        const rPolePx = rSvg.clip.x + rSvg.clip.w;
        assert.ok(Math.abs(rEnd.x - rPolePx) <= 0.5,
          `x=1000 pole (${view}, ${lang}, ${pw}px) must reach right edge ${rPolePx}, got ${rEnd.x}`);
        assert.ok(rEnd.y <= rSvg.clip.y + 2,
          `x=1000 pole (${view}, ${lang}, ${pw}px) must climb to/past plot ceiling ${rSvg.clip.y}, got y=${rEnd.y}`);

        // Left endpoint pole x = 0.001
        const lApp = mountController({lang, hash: `#s1/rank-2/${view}/custom/${leftHashBase}`, plotWidth: pw});
        const lSvg = parsePlotSvg(lApp.byId["plot"].innerHTML);
        const lPaths = lSvg.paths.filter(p => p.cls === "curve-esr");
        assert.equal(lPaths.length, 1, `x=0.001 pole (${view}, ${lang}, ${pw}px) renders single right branch`);
        const lStart = lPaths[0].pts[0];
        const lPolePx = lSvg.clip.x;
        assert.ok(Math.abs(lStart.x - lPolePx) <= 0.5,
          `x=0.001 pole (${view}, ${lang}, ${pw}px) must reach left edge ${lPolePx}, got ${lStart.x}`);
        assert.ok(lStart.y <= lSvg.clip.y + 2,
          `x=0.001 pole (${view}, ${lang}, ${pw}px) must climb to/past plot ceiling ${lSvg.clip.y}, got y=${lStart.y}`);
      }
    }
  }
});

test("Custom Rank 2 analytical derivative-extremum sampling and negative-slope disclosure (#s1/rank-2/slope/custom/-4.581/1.1/2)", () => {
  const params = [-4.581, 1.1, 2];
  const info = M.classifyRank2(params);
  assert.ok(info.derivExtremum, "classifyRank2 must compute analytical derivExtremum for B > 0, B !== 1, a*c < 0");
  const expectedXStar = Math.log(4.581 / 2) / Math.log(1.1);
  approx(info.derivExtremum.x, expectedXStar, 1e-12, "x_* = ln(4.581/2) / ln(1.1)");
  approx(info.derivExtremum.dy, -0.0000687996, 1e-8, "y'(x_*)");
  approx(info.derivExtremum.slope, -0.000042907, 1e-8, "s(x_*)");
  assert.equal(info.derivExtremum.negativeSlope, true, "derivExtremum must flag negativeSlope");

  // Sampler must inject x_* and bracket both derivative zeros (8.60812027, 8.78216771)
  const segs = M.sampleRank2Curve(params, {count: 340});
  const pts = segs.flat();
  const negPts = pts.filter(p => p.slope !== null && p.slope < 0);
  assert.ok(negPts.length >= 3, `expected multiple negative-slope samples around x_*, got ${negPts.length}`);
  assert.ok(negPts.some(p => Math.abs(p.x - expectedXStar) < 1e-9), "sampler must include exact x_* ≈ 8.695505");
  const minSampledS = Math.min(...negPts.map(p => p.slope));
  approx(minSampledS, info.derivExtremum.slope, 1e-10, "sampled min slope matches analytical minimum");
  // Check adaptive bracketing near both derivative zeros
  assert.ok(negPts[0].x >= 8.608 && negPts[0].x <= 8.615, `left derivative zero should be bracketed near 8.60812, got ${negPts[0].x}`);
  const lastNeg = negPts[negPts.length - 1];
  assert.ok(lastNeg.x >= 8.775 && lastNeg.x <= 8.783, `right derivative zero should be bracketed near 8.78217, got ${lastNeg.x}`);

  // End-to-end UI disclosure in both EN & ZH across narrow & wide widths
  for (const lang of ["en", "zh"]) {
    for (const pw of [268, 480, 695]) {
      const app = mountController({lang, hash: "#s1/rank-2/slope/custom/-4.581/1.1/2", plotWidth: pw});
      const cap = app.byId["plot-caption"].textContent;
      const note = app.byId["r2-note"].textContent;
      const hasRedPath = app.byId["plot"].innerHTML.includes('class="curve-sub"');
      if (pw >= 480) {
        assert.equal(hasRedPath, true, `${lang} (${pw}px) must draw curve-sub for negative-slope interval`);
      }
      assert.ok(cap.includes("s < 0") && cap.includes("y′ < 0"),
        `${lang} (${pw}px) slope caption must disclose negative-slope interval: ${cap}`);
      assert.ok(note.includes("s < 0") && note.includes("y′ < 0") && note.includes("8.695505"),
        `${lang} (${pw}px) explorer note must disclose negative-slope interval around x_*: ${note}`);
      if (lang === "en") {
        assert.ok(/negative-slope|negative slope/i.test(cap), `EN (${pw}px) caption must mention negative slope: ${cap}`);
        assert.ok(/negative-slope/i.test(note), `EN (${pw}px) note must mention negative-slope interval: ${note}`);
      } else {
        assert.ok(cap.includes("负斜率"), `ZH (${pw}px) caption must mention 负斜率: ${cap}`);
        assert.ok(note.includes("负斜率"), `ZH (${pw}px) note must mention 负斜率: ${note}`);
      }
    }
  }

  // Also verify smooth negative-slope extremum in the c < 0, a > 0, B > 1 family (no singularity)
  const negCParams = [2, 20, -1];
  const negCInfo = M.classifyRank2(negCParams);
  assert.equal(negCInfo.singularity.x, null, "a > 0 has no interior singularity");
  assert.ok(negCInfo.derivExtremum && negCInfo.derivExtremum.x > 0, "c < 0, a > 0, B > 1 has analytical x_*");
});

test("Dekker twoSum exactness check distinguishes = vs ≈ for constant-offset rounding (#s1/rank-2/rar/custom/1e-16/1/1)", () => {
  // 1 + 1e-16 rounds to 1 in binary64 -> must use ≈, never =
  const approxInfo = M.classifyRank2([1e-16, 1, 1]);
  assert.equal(approxInfo.y0, 1);
  assert.equal(approxInfo.y0IsExact, false, "1 + 1e-16 loses 1e-16 in binary64, so y0IsExact must be false");
  assert.equal(approxInfo.highOffsetIsExact, false, "highOffsetIsExact must be false for 1 + 1e-16");

  for (const lang of ["en", "zh"]) {
    const desc = M.describeRank2(approxInfo, lang);
    assert.ok(desc.caption.includes("y(x) ≈ 1 + x"), `${lang} caption must use ≈: ${desc.caption}`);
    assert.ok(desc.note.includes("y(x) ≈ 1 + x"), `${lang} note must use ≈: ${desc.note}`);
    assert.ok(desc.note.includes("y(0⁺) ≈ 1"), `${lang} note must use y(0⁺) ≈ 1: ${desc.note}`);
    assert.ok(!(desc.caption + desc.note).includes("y(x) = 1 + x"), `${lang} must NOT claim y(x) = 1 + x`);
    assert.ok(!(desc.caption + desc.note).includes("y(0⁺) = 1"), `${lang} must NOT claim y(0⁺) = 1`);

    const app = mountController({lang, hash: "#s1/rank-2/rar/custom/1e-16/1/1"});
    const cap = app.byId["plot-caption"].textContent;
    const note = app.byId["r2-note"].textContent;
    const badges = app.textOf(app.byId["custom-status-badges"]);
    const svg = app.byId["plot"].innerHTML;
    assert.ok(cap.includes("y(x) ≈ 1 + x") && !cap.includes("y(x) = 1 + x"), `${lang} mounted caption: ${cap}`);
    assert.ok(note.includes("y(x) ≈ 1 + x") && note.includes("y(0⁺) ≈ 1"), `${lang} mounted note: ${note}`);
    assert.ok(badges.includes("y(0⁺) ≈ 1") && !badges.includes("y(0⁺) = 1"), `${lang} custom badges: ${badges}`);
    assert.ok(svg.includes("y(0⁺) ≈ 1") && !svg.includes("y(0⁺) = 1"), `${lang} SVG desc must use ≈`);
  }

  // Power rounding: |1 + 1|^(1e-17) = 2^(1e-17) rounds to 1 in binary64 -> must also use ≈
  const powRound = M.classifyRank2([1, 1, 1e-17]);
  assert.equal(powRound.y0, 1);
  assert.equal(powRound.y0IsExact, false);
  for (const lang of ["en", "zh"]) {
    const desc = M.describeRank2(powRound, lang);
    assert.ok(desc.caption.includes("y(x) ≈ 1 + x") && desc.note.includes("y(0⁺) ≈ 1"),
      `${lang} 2^(1e-17) must use ≈: ${desc.caption} | ${desc.note}`);
  }

  // Non-constant-offset rounding: y(0+) = |1 + 1e-16|^1 with B = 0.5 -> must use y(0⁺) ≈ 1
  const nonConstRound = M.classifyRank2([1e-16, 0.5, 1]);
  assert.equal(nonConstRound.y0IsExact, false);
  for (const lang of ["en", "zh"]) {
    const desc = M.describeRank2(nonConstRound, lang);
    assert.ok(desc.note.includes("y(0⁺) ≈ 1") && !desc.note.includes("y(0⁺) = 1"),
      `${lang} non-constant 1 + 1e-16 must use ≈: ${desc.note}`);
  }

  // Analytically exact cases MUST retain =
  for (const [params, expectedVal] of [[[0, 1, 1], "1"], [[3, 1, 0.5], "2"], [[1e-16, 1, 0], "1"]]) {
    const exactInfo = M.classifyRank2(params);
    assert.equal(exactInfo.y0IsExact, true, `params ${JSON.stringify(params)} must be analytically exact`);
    for (const lang of ["en", "zh"]) {
      const desc = M.describeRank2(exactInfo, lang);
      assert.ok(desc.caption.includes(`y(x) = ${expectedVal} + x`), `${lang} exact ${params} caption: ${desc.caption}`);
      assert.ok(desc.note.includes(`y(x) = ${expectedVal} + x`), `${lang} exact ${params} note: ${desc.note}`);
      assert.ok(desc.note.includes(`y(0⁺) = ${expectedVal}`), `${lang} exact ${params} y(0⁺): ${desc.note}`);
    }
  }
});

test("JSON exports preserve y0_is_exact and high_offset_is_exact without false exact status", () => {
  // 1. Inexact binary64 rounding reproducer: #s1/rank-2/rar/custom/1e-16/1/1
  const roundTripApprox = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2",
    view: "rar",
    url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en#s1/rank-2/rar/custom/1e-16/1/1",
    rank2Params: [1e-16, 1, 1],
    rank2Preset: null,
    useCustomRank2: true
  })));
  for (const [label, limObj, highObj] of [
    ["plotted_model", roundTripApprox.plotted_model.limits, roundTripApprox.plotted_model],
    ["rank2_explorer", roundTripApprox.rank2_explorer, roundTripApprox.rank2_explorer]
  ]) {
    assert.equal(limObj.y0, 1, `${label} y0`);
    assert.notEqual(limObj.y0_status, "exact", `${label} y0_status must NOT claim exact for 1 + 1e-16`);
    assert.equal(limObj.y0_status, "inexact_binary64", `${label} y0_status`);
    assert.equal(limObj.y0_is_exact, false, `${label} y0_is_exact`);
    assert.equal(highObj.high_offset_value, 1, `${label} high_offset_value`);
    assert.notEqual(highObj.high_offset_status, "exact", `${label} high_offset_status must NOT claim exact for 1 + 1e-16`);
    assert.equal(highObj.high_offset_status, "inexact_binary64", `${label} high_offset_status`);
    assert.equal(highObj.high_offset_is_exact, false, `${label} high_offset_is_exact`);
  }

  // Round-trip through mounted UI JSON export in both EN and ZH
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash: "#s1/rank-2/rar/custom/1e-16/1/1"});
    app.byId["save-result"].onclick();
    const exported = app.getLastBlobJson();
    assert.equal(exported.plotted_model.limits.y0_status, "inexact_binary64", `${lang} UI JSON plotted y0_status`);
    assert.equal(exported.plotted_model.limits.y0_is_exact, false, `${lang} UI JSON plotted y0_is_exact`);
    assert.equal(exported.plotted_model.high_offset_status, "inexact_binary64", `${lang} UI JSON plotted high_offset_status`);
    assert.equal(exported.plotted_model.high_offset_is_exact, false, `${lang} UI JSON plotted high_offset_is_exact`);
    assert.equal(exported.rank2_explorer.y0_status, "inexact_binary64", `${lang} UI JSON explorer y0_status`);
    assert.equal(exported.rank2_explorer.y0_is_exact, false, `${lang} UI JSON explorer y0_is_exact`);
    assert.equal(exported.rank2_explorer.high_offset_status, "inexact_binary64", `${lang} UI JSON explorer high_offset_status`);
    assert.equal(exported.rank2_explorer.high_offset_is_exact, false, `${lang} UI JSON explorer high_offset_is_exact`);
  }

  // 2. Analytically exact cases MUST export *_status === "exact" and *_is_exact === true
  for (const [params, expectedVal] of [
    [[0, 1, 1], 1],
    [[3, 1, 0.5], 2],
    [[1e-16, 1, 0], 1]
  ]) {
    const hash = `#s1/rank-2/rar/custom/${params.join("/")}`;
    const snap = JSON.parse(JSON.stringify(M.buildSnapshot({
      rankId: "rank-2",
      view: "rar",
      url: "https://ephemeral6.github.io/OpenSciLang/sparc-rar.html?lang=en" + hash,
      rank2Params: params,
      rank2Preset: null,
      useCustomRank2: true
    })));
    for (const [label, limObj, highObj] of [
      ["plotted_model", snap.plotted_model.limits, snap.plotted_model],
      ["rank2_explorer", snap.rank2_explorer, snap.rank2_explorer]
    ]) {
      assert.equal(limObj.y0, expectedVal, `${JSON.stringify(params)} ${label} y0`);
      assert.equal(limObj.y0_status, "exact", `${JSON.stringify(params)} ${label} y0_status`);
      assert.equal(limObj.y0_is_exact, true, `${JSON.stringify(params)} ${label} y0_is_exact`);
      assert.equal(highObj.high_offset_value, expectedVal, `${JSON.stringify(params)} ${label} high_offset_value`);
      assert.equal(highObj.high_offset_status, "exact", `${JSON.stringify(params)} ${label} high_offset_status`);
      assert.equal(highObj.high_offset_is_exact, true, `${JSON.stringify(params)} ${label} high_offset_is_exact`);
    }
  }

  // 3. Non-finite / special statuses remain preserved alongside exactness booleans
  const snapBlow = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2", view: "rar", rank2Params: [0, 0.5, -1], rank2Preset: "counterexample-splus", useCustomRank2: true
  })));
  assert.equal(snapBlow.plotted_model.high_offset_status, "infinite");
  assert.equal(snapBlow.plotted_model.high_offset_is_exact, true);
  assert.equal(snapBlow.rank2_explorer.high_offset_status, "infinite");
  assert.equal(snapBlow.rank2_explorer.high_offset_is_exact, true);

  const snapPole = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2", view: "rar", rank2Params: [-1, 0.5, -1], rank2Preset: null, useCustomRank2: true
  })));
  assert.equal(snapPole.plotted_model.limits.y0_status, "pole");
  assert.equal(snapPole.plotted_model.limits.y0_is_exact, true);
  assert.equal(snapPole.rank2_explorer.y0_status, "pole");
  assert.equal(snapPole.rank2_explorer.y0_is_exact, true);

  const snapDeg = JSON.parse(JSON.stringify(M.buildSnapshot({
    rankId: "rank-2", view: "rar", rank2Params: [-1, 1, -1], rank2Preset: null, useCustomRank2: true
  })));
  assert.equal(snapDeg.plotted_model.limits.y0_status, "degenerate");
  assert.equal(snapDeg.plotted_model.limits.y0_is_exact, false);
  assert.equal(snapDeg.plotted_model.high_offset_status, "degenerate");
  assert.equal(snapDeg.plotted_model.high_offset_is_exact, false);
});

test("Fitted MLS curve is painted after unit MLS with distinct stroke and matching legend swatch", () => {
  // 1. Paint order: .curve-mls < .curve-mls-fit < .curve-esr in SVG markup across all views
  for (const view of M.VIEWS) {
    const app = mountController({lang: "en", hash: `#s1/rank-1/${view}`, plotWidth: 320});
    const svgHtml = app.byId["plot"].innerHTML;
    const unitIdx = svgHtml.indexOf('class="curve-mls"');
    const fitIdx = svgHtml.indexOf('class="curve-mls-fit"');
    const esrIdx = svgHtml.indexOf('class="curve-esr"');
    assert.ok(unitIdx >= 0 && fitIdx >= 0 && esrIdx >= 0, `${view} SVG must contain unit MLS, fitted MLS, and ESR paths`);
    assert.ok(fitIdx > unitIdx, `${view} .curve-mls-fit (${fitIdx}) must be rendered AFTER .curve-mls (${unitIdx})`);
    assert.ok(esrIdx > fitIdx, `${view} .curve-esr (${esrIdx}) must remain rendered AFTER .curve-mls-fit (${fitIdx})`);
  }

  // 2. CSS styling: .curve-mls-fit has distinct stroke color from .curve-mls, positive stroke-width, dashed pattern, and matching legend swatch
  const css = read("web/experiments/sparc-rar.css");
  const extractRule = selRe => {
    const m = selRe.exec(css);
    assert.ok(m, `sparc-rar.css must define rule matching ${selRe}`);
    return m[1];
  };
  const mlsBody = extractRule(/#plot\s+\.curve-mls\s*\{([^}]+)\}/);
  const fitBody = extractRule(/#plot\s+\.curve-mls-fit\s*\{([^}]+)\}/);
  const swatchBody = extractRule(/\.swatch\.mls-fit\s*\{([^}]+)\}/);

  const mlsStroke = /(?:^|;)\s*stroke\s*:\s*([^;]+)/i.exec(mlsBody)[1].trim().toLowerCase();
  const fitStroke = /(?:^|;)\s*stroke\s*:\s*([^;]+)/i.exec(fitBody)[1].trim().toLowerCase();
  const fitWidth = Number(/(?:^|;)\s*stroke-width\s*:\s*([0-9.]+)/i.exec(fitBody)[1]);
  assert.ok(fitStroke && fitStroke !== "none" && fitStroke !== "transparent",
    `#plot .curve-mls-fit must have visible stroke, got "${fitStroke}"`);
  assert.ok(fitWidth > 0, `#plot .curve-mls-fit must have positive stroke-width, got ${fitWidth}`);
  assert.ok(/(?:^|;)\s*stroke-dasharray\s*:/i.test(fitBody),
    "#plot .curve-mls-fit must declare stroke-dasharray");

  // Compare base RGB hex (stripping any 8-digit hex alpha suffix) so translucent same-hue is also rejected
  const stripHexAlpha = c => /^#[0-9a-f]{8}$/i.test(c) ? c.slice(0, 7) : c;
  assert.notEqual(stripHexAlpha(fitStroke), stripHexAlpha(mlsStroke),
    `#plot .curve-mls-fit stroke (${fitStroke}) must be a distinct color from .curve-mls (${mlsStroke})`);
  assert.ok(swatchBody.toLowerCase().includes(fitStroke),
    `.swatch.mls-fit (${swatchBody}) must match #plot .curve-mls-fit stroke color (${fitStroke})`);
});

test("Frontend invariants: preset HTML wiring, Rank 9 caption numbers, responsive SVG width, and summary probability totals", () => {
  // 1. Preset button wiring parsed directly from shipped HTML (both sparc-rar.html and zh/sparc-rar.html)
  const expectedPresets = [
    {
      id: "fitted",
      enText: "Fitted (−0.99, 0.64, 0.36)",
      zhText: "表 1 拟合 (−0.99, 0.64, 0.36)",
      params: [-0.99, 0.64, 0.36],
      refutesSPlus: false,
      refutesSMinus: false
    },
    {
      id: "counterexample-splus",
      enText: "Table B1 s₊ counterexample (0, 0.5, −1)",
      zhText: "表 B1 s₊ 反例 (0, 0.5, −1) → 2ˣ + x",
      params: [0, 0.5, -1],
      refutesSPlus: true,
      refutesSMinus: false
    },
    {
      id: "subtle-non-blowup",
      enText: "Subtle non-blowup (1, 0.5, −1)",
      zhText: "非发散对照 (1, 0.5, −1) → x + 1/(1+2⁻ˣ)",
      params: [1, 0.5, -1],
      refutesSPlus: false,
      refutesSMinus: false
    },
    {
      id: "counterexample-sminus",
      enText: "Table B1 s₋ counterexample (−1, e⁻¹, 0.5)",
      zhText: "表 B1 s₋ 反例 (−1, e⁻¹, 0.5) → s₋ = 1/2",
      params: [-1, Math.exp(-1), 0.5],
      refutesSPlus: false,
      refutesSMinus: true
    }
  ];

  function parsePresetButtons(html, fileLabel) {
    const groupMatch = /<div[^>]*id="r2-presets"[^>]*>([\s\S]*?)<\/div>/.exec(html);
    assert.ok(groupMatch, `${fileLabel} must contain #r2-presets button group`);
    const btns = [];
    for (const m of groupMatch[1].matchAll(/<button\b([^>]*)>([\s\S]*?)<\/button>/g)) {
      const attrs = m[1];
      const text = m[2].trim();
      const presetMatch = /\bdata-preset="([^"]+)"/.exec(attrs);
      const zhMatch = /\bdata-zh="([^"]+)"/.exec(attrs);
      assert.ok(presetMatch, `${fileLabel} preset button must declare data-preset attribute: ${m[0]}`);
      btns.push({preset: presetMatch[1], text, dataZh: zhMatch ? zhMatch[1] : null});
    }
    return btns;
  }

  for (const [file, lang] of [["sparc-rar.html", "en"], ["zh/sparc-rar.html", "zh"]]) {
    const html = read(file);
    const parsed = parsePresetButtons(html, file);
    assert.equal(parsed.length, expectedPresets.length, `${file} must have ${expectedPresets.length} preset buttons`);
    for (let i = 0; i < expectedPresets.length; i++) {
      const exp = expectedPresets[i];
      const got = parsed[i];
      assert.equal(got.preset, exp.id, `${file} preset button[${i}] data-preset must be "${exp.id}", got "${got.preset}"`);
      const expLabel = lang === "en" ? exp.enText : exp.zhText;
      assert.equal(got.text, expLabel, `${file} preset button "${exp.id}" visible label mismatch`);
      if (lang === "en") {
        assert.equal(got.dataZh, exp.zhText, `${file} preset button "${exp.id}" data-zh mismatch`);
      }
    }
    // Verify clicking the actual HTML-parsed preset wiring drives the controller to the expected theorem regime
    const app = mountController({lang, hash: "#s1/rank-2/rar"});
    for (let i = 0; i < parsed.length; i++) {
      const exp = expectedPresets[i];
      app.presetBtns[i].dataset.preset = parsed[i].preset;
      app.presetBtns[i].onclick();
      assert.deepEqual(
        [Number(app.byId["r2-a"].value), Number(app.byId["r2-b"].value), Number(app.byId["r2-c"].value)],
        exp.params,
        `${file} clicking "${parsed[i].text}" must load params ${JSON.stringify(exp.params)}`
      );
      const cls = M.classifyRank2(exp.params);
      assert.equal(cls.refutesSPlus, exp.refutesSPlus, `${file} "${parsed[i].text}" refutesSPlus`);
      assert.equal(cls.refutesSMinus, exp.refutesSMinus, `${file} "${parsed[i].text}" refutesSMinus`);
    }
  }

  // 2 & 3. Rank 9 captions in EN and ZH must display independently computed asymptote (25.54) and crossing (960.83)
  const r9Eval = x => Math.pow(Math.abs(-0.22 + Math.pow(x, -0.25)), -2.14);
  function indepBisect(fn, lo, hi) {
    let a = lo, b = hi, fa = fn(a);
    for (let i = 0; i < 80; i++) {
      const mid = 0.5 * (a + b);
      const fm = fn(mid);
      if (fa * fm <= 0) b = mid;
      else { a = mid; fa = fm; }
    }
    return 0.5 * (a + b);
  }
  const indepPole = Math.pow(0.22, -4).toFixed(4);
  const indepAsym = Math.pow(0.22, -2.14).toFixed(2);
  const indepSubLo = indepBisect(x => r9Eval(x) - x, 5, 15).toFixed(2);
  const indepSubHi = indepBisect(x => r9Eval(x) - x, 25, 50).toFixed(2);
  const indepHighCross = indepBisect(x => r9Eval(x) - x, 500, 1500).toFixed(2);
  assert.equal(indepPole, "426.8834");
  assert.equal(indepAsym, "25.54");
  assert.equal(indepHighCross, "960.83");

  for (const lang of ["en", "zh"]) {
    for (const view of M.VIEWS) {
      const app = mountController({lang, hash: `#s1/rank-9/${view}`});
      const cap = app.byId["plot-caption"].textContent;
      assert.ok(cap.includes(indepPole), `${lang} Rank 9 ${view} caption must contain pole ${indepPole}: ${cap}`);
      assert.ok(cap.includes(indepAsym), `${lang} Rank 9 ${view} caption must contain asymptote ${indepAsym}: ${cap}`);
      if (view !== "slope") {
        assert.ok(cap.includes(`(${indepSubLo}, ${indepSubHi})`),
          `${lang} Rank 9 ${view} caption must contain sub-Newtonian interval (${indepSubLo}, ${indepSubHi}): ${cap}`);
        assert.ok(cap.includes(`x > ${indepHighCross}`),
          `${lang} Rank 9 ${view} caption must contain high-x crossing x > ${indepHighCross}: ${cap}`);
      }
    }
  }
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    assert.ok(html.includes(indepPole) && html.includes(indepAsym) && html.includes(indepHighCross),
      `${file} must display Rank 9 pole (${indepPole}), asymptote (${indepAsym}), and crossing (${indepHighCross})`);
  }

  // 4. Responsive SVG width: CSS must enforce width: 100% (never a fixed pixel width like 800px), and rendered SVG must not hardcode width attr
  function assertResponsivePlotSvgCss(cssText, sourceLabel) {
    const stripped = cssText.replace(/\/\*[\s\S]*?\*\//g, "");
    let sawPlotWidth100 = false;
    for (const m of stripped.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      const selList = m[1].split(",").map(s => s.trim()).filter(Boolean);
      const body = m[2];
      for (const sel of selList) {
        const targetsPlot = /^(?:svg)?#plot(?:\s+svg)?$/i.test(sel) || /^\.plot-box(?:\s+svg)?$/i.test(sel);
        if (!targetsPlot) continue;
        for (const wm of body.matchAll(/(?:^|[;\s])(width|min-width)\s*:\s*([^;]+)/gi)) {
          const prop = wm[1].toLowerCase();
          const val = wm[2].trim().toLowerCase();
          if (prop === "width") {
            assert.equal(val, "100%",
              `${sourceLabel} selector "${sel}" must keep responsive width:100% (not "${val}")`);
            if (/^(?:svg)?#plot$/i.test(sel)) sawPlotWidth100 = true;
          } else if (prop === "min-width") {
            assert.ok(/^0(?:px|%|em|rem)?$/.test(val),
              `${sourceLabel} selector "${sel}" must not set nonzero min-width ("${val}")`);
          }
        }
      }
    }
    assert.ok(sawPlotWidth100, `${sourceLabel} must explicitly set #plot { width: 100% }`);
  }

  const sparcCss = read("web/experiments/sparc-rar.css");
  assertResponsivePlotSvgCss(sparcCss, "sparc-rar.css");
  assert.throws(
    () => assertResponsivePlotSvgCss(sparcCss.replace("#plot {display:block;width:100%", "#plot {display:block;width:800px"), "mutated sparc-rar.css"),
    /must keep responsive width:100%/,
    "Responsive SVG width check must immediately fail when #plot width is mutated to 800px"
  );

  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = read(file);
    const svgTag = /<svg\b[^>]*id="plot"[^>]*>/i.exec(html);
    assert.ok(svgTag, `${file} must contain <svg id="plot">`);
    assert.ok(!/\bwidth\s*=/i.test(svgTag[0]), `${file} <svg id="plot"> must not hardcode a pixel width attribute: ${svgTag[0]}`);
  }
  for (const pw of [280, 350, 695]) {
    const app = mountController({lang: "en", hash: "#s1/rank-1/rar", plotWidth: pw});
    const plotEl = app.byId["plot"];
    assert.equal(plotEl.getAttribute("width"), null, `Mounted #plot (${pw}px) must not set a hardcoded width attribute`);
    const vb = (plotEl.getAttribute("viewBox") || "").split(/\s+/).map(Number);
    assert.equal(vb[2], pw, `Mounted #plot viewBox width must match container width ${pw}, got ${vb[2]}`);
  }

  // 5. Summary probability totals in EN & ZH HTML match independently summed Table 1 probability fixtures
  const table1ProbFixtures = {
    1: 9.3e-1,
    2: 6.4e-2,
    3: 2.0e-3,
    4: 1.4e-4,
    5: 1.0e-5,
    6: 1.5e-9,
    7: 2.4e-10,
    8: 1.8e-10,
    9: 9.6e-11,
    10: 8.2e-11
  };
  const floorRanks = [1, 2, 3, 4, 5, 8];
  const passingRanks = [7, 10];
  const floorProbSum = floorRanks.reduce((acc, r) => acc + table1ProbFixtures[r], 0);
  const passingProbSum = passingRanks.reduce((acc, r) => acc + table1ProbFixtures[r], 0);
  const expectedFloorPct = `${(floorProbSum * 100).toFixed(3)}%`;
  const [passMant, passExpRaw] = passingProbSum.toExponential(2).split("e");
  const supDigits = {
    "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
    "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹"
  };
  const passExpSup = String(Number(passExpRaw)).replace(/[-0-9]/g, ch => supDigits[ch]);
  const expectedPassingWeight = `${passMant}×10${passExpSup}`;
  assert.equal(expectedFloorPct, "99.615%");
  assert.equal(expectedPassingWeight, "3.22×10⁻¹⁰");

  const summaryWeights = M.summaryTable().printed_weights;
  approx(summaryWeights.floor_models, floorProbSum, 1e-15, "summaryTable floor_models weight");
  approx(summaryWeights.passing_models, passingProbSum, 1e-22, "summaryTable passing_models weight");

  for (const [file, hasDataZh] of [["sparc-rar.html", true], ["zh/sparc-rar.html", false]]) {
    const html = read(file);
    const fineMatch = /<div class="summary-banner">[\s\S]*?<p class="fine"((?:[^>"']|"[^"]*"|'[^']*')*)>([\s\S]*?)<\/p>/.exec(html);
    assert.ok(fineMatch, `${file} must contain .summary-banner <p class="fine">`);
    const fineAttrs = fineMatch[1];
    const fineVisible = fineMatch[2];
    assert.ok(fineVisible.includes(expectedFloorPct),
      `${file} summary banner must display derived floor probability weight ${expectedFloorPct}, got: ${fineVisible}`);
    assert.ok(fineVisible.includes(expectedPassingWeight),
      `${file} summary banner must display derived passing probability weight ${expectedPassingWeight}, got: ${fineVisible}`);
    if (hasDataZh) {
      const zhAttr = /\bdata-zh="([^"]+)"/.exec(fineAttrs);
      assert.ok(zhAttr, `${file} summary banner <p class="fine"> must declare data-zh attribute`);
      assert.ok(zhAttr[1].includes(expectedFloorPct),
        `${file} summary banner data-zh must display derived floor probability weight ${expectedFloorPct}`);
      assert.ok(zhAttr[1].includes(expectedPassingWeight),
        `${file} summary banner data-zh must display derived passing probability weight ${expectedPassingWeight}`);
    }
  }
});

test("Constant-base and general finite Rank 2 power evaluation matches exact integer values for #s1/rank-2/rar/custom/1/1/50", () => {
  const params = [1, 1, 50];
  const cls = M.classifyRank2(params);
  assert.equal(cls.y0, 1125899906842624);
  assert.equal(cls.y0Status, "exact");
  assert.equal(cls.y0IsExact, true);
  assert.equal(cls.highOffset, 1125899906842624);
  assert.equal(cls.highOffsetStatus, "exact");
  assert.equal(cls.highOffsetIsExact, true);
  assert.equal(cls.cLnB, 0);
  assert.equal(Object.is(cls.cLnBSign, 0), true);
  assert.equal(cls.cLnBStatus, "exact");
  assert.equal(cls.cLnBIsExact, true);

  const ev1 = M.evaluateRank2(1, params);
  const ev1000 = M.evaluateRank2(1000, params);
  assert.equal(ev1.y, 1125899906842625);
  assert.equal(ev1.dy, 1);
  assert.equal(ev1.singular, false);
  assert.equal(ev1000.y, 1125899906843624);
  assert.equal(ev1000.dy, 1);
  assert.equal(ev1000.singular, false);

  // Also verify B === 0 ([2, 0, 50]) and general finite |B^x + a|^c ([1.5, 0.5, 50], [0, 0.5, -50]) share exact Math.pow
  assert.equal(M.evaluateRank2(1, [2, 0, 50]).y, 1125899906842625);
  assert.equal(M.evaluateRank2(1000, [2, 0, 50]).y, 1125899906843624);
  assert.equal(M.evaluateRank2(1, [1.5, 0.5, 50]).y, 1125899906842625);
  assert.equal(M.evaluateRank2(1, [0, 0.5, -50]).y, 1125899906842625);

  // Verify exported JSON snapshot via both buildSnapshot and mounted DOM controller
  const app = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/1/1/50"});
  app.byId["save-result"].onclick();
  const snap = app.getLastBlobJson();
  assert.equal(snap.plotted_model.limits.y0, 1125899906842624);
  assert.equal(snap.plotted_model.limits.y0_status, "exact");
  assert.equal(snap.plotted_model.limits.y0_is_exact, true);
  assert.equal(snap.plotted_model.high_offset_value, 1125899906842624);
  assert.equal(snap.plotted_model.high_offset_status, "exact");
  assert.equal(snap.plotted_model.high_offset_is_exact, true);
  assert.equal(snap.plotted_model.c_ln_B, 0);
  assert.equal(snap.plotted_model.c_ln_B_sign, 0);
  assert.equal(snap.plotted_model.c_ln_B_status, "exact");
  assert.equal(snap.plotted_model.c_ln_B_is_exact, true);
  assert.equal(snap.rank2_explorer.y0, 1125899906842624);
  assert.equal(snap.rank2_explorer.c_ln_B, 0);
  assert.equal(snap.rank2_explorer.c_ln_B_sign, 0);
  assert.equal(snap.rank2_explorer.c_ln_B_status, "exact");
  assert.equal(snap.rank2_explorer.c_ln_B_is_exact, true);
  assert.equal(snap.probes.find(p => p.x === 1).y, 1125899906842625);
  assert.equal(snap.probes.find(p => p.x === 1000).y, 1125899906843624);
});

test("Rank 2 106-bit double-double derivExtremum resolves monotonicity boundary reproducers accurately", () => {
  // Reproducer 1 (strictly increasing): [-10.125195862261258, 1.0197, 2]
  // Exact 80-digit Decimal minimum derivative: dy = +7.16876583377231112648e-17 > 0,
  // slope = +5.47951701001595355373e-17 > 0.
  const posParams = [-10.125195862261258, 1.0197, 2];
  const posCls = M.classifyRank2(posParams);
  assert.ok(posCls.derivExtremum, "reproducer 1 must expose derivExtremum");
  const posExpDy = 7.168765833772311e-17;
  const posExpSlope = 5.4795170100159535e-17;
  assert.ok(posCls.derivExtremum.dy > 0, `expected dy > 0, got ${posCls.derivExtremum.dy}`);
  assert.ok(
    Math.abs(posCls.derivExtremum.dy - posExpDy) / Math.abs(posExpDy) < 1e-12,
    `reproducer 1 dy rel err too large: got ${posCls.derivExtremum.dy}, expected ${posExpDy}`
  );
  assert.ok(
    Math.abs(posCls.derivExtremum.slope - posExpSlope) / Math.abs(posExpSlope) < 1e-12,
    `reproducer 1 slope rel err too large: got ${posCls.derivExtremum.slope}, expected ${posExpSlope}`
  );
  assert.equal(posCls.derivExtremum.negativeSlope, false, "reproducer 1 must NOT assert negativeSlope");
  assert.equal(posCls.derivExtremum.dySignUncertain, false);
  // Every sampled curve point on reproducer 1 must remain strictly increasing (dy > 0, slope > 0)
  for (const seg of M.sampleRank2Curve(posParams, {count: 340})) {
    for (const pt of seg) {
      assert.ok(pt.dy > 0 && pt.slope > 0, `reproducer 1 sample at x=${pt.x} must be strictly increasing, got dy=${pt.dy}, slope=${pt.slope}`);
    }
  }
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash: "#s1/rank-2/slope/custom/-10.125195862261258/1.0197/2"});
    const uiText = app.byId["r2-note"].textContent + " | " + app.byId["plot-caption"].textContent;
    assert.ok(!/negative-slope|负斜率/i.test(uiText),
      `${lang} UI must NOT claim a negative-slope interval for strictly increasing reproducer 1: ${uiText}`);
    const svg = parsePlotSvg(app.byId["plot"].innerHTML);
    assert.equal(svg.paths.filter(p => p.cls === "curve-sub").length, 0,
      `${lang} reproducer 1 must not render any red negative-slope overlay`);
  }

  // Reproducer 2 (strictly negative minimum derivative): [-4, 1.1331484530668263, 2]
  // Exact 80-digit Decimal minimum derivative: dy = -3.79172751391740004540e-17 < 0,
  // slope = -2.20276700020360232435e-17 < 0.
  const negParams = [-4, 1.1331484530668263, 2];
  const negCls = M.classifyRank2(negParams);
  assert.ok(negCls.derivExtremum, "reproducer 2 must expose derivExtremum");
  const negExpDy = -3.791727513917400e-17;
  const negExpSlope = -2.2027670002036023e-17;
  assert.ok(negCls.derivExtremum.dy < 0, `expected dy < 0, got ${negCls.derivExtremum.dy}`);
  assert.ok(
    Math.abs(negCls.derivExtremum.dy - negExpDy) / Math.abs(negExpDy) < 1e-12,
    `reproducer 2 dy rel err too large: got ${negCls.derivExtremum.dy}, expected ${negExpDy}`
  );
  assert.ok(
    Math.abs(negCls.derivExtremum.slope - negExpSlope) / Math.abs(negExpSlope) < 1e-12,
    `reproducer 2 slope rel err too large: got ${negCls.derivExtremum.slope}, expected ${negExpSlope}`
  );
  assert.equal(negCls.derivExtremum.negativeSlope, true, "reproducer 2 must assert negativeSlope = true");
  assert.equal(negCls.derivExtremum.dySignUncertain, false);
  for (const [lang, expectedPhrase] of [["en", "negative-slope"], ["zh", "负斜率"]]) {
    const app = mountController({lang, hash: "#s1/rank-2/slope/custom/-4/1.1331484530668263/2"});
    assert.ok(app.byId["r2-note"].textContent.toLowerCase().includes(expectedPhrase),
      `${lang} #r2-note must report negative slope for reproducer 2: ${app.byId["r2-note"].textContent}`);
    assert.ok(app.byId["plot-caption"].textContent.toLowerCase().includes(expectedPhrase),
      `${lang} #plot-caption must report negative slope for reproducer 2: ${app.byId["plot-caption"].textContent}`);
  }

  // Indeterminate boundary within 106-bit precision (|dy| <= 1e-28):
  // B = 1 + 2^-49, a = -(2^25 + 2^-26), c = 2 => exact dy ≈ -4.60e-31.
  const uncCls = M.classifyRank2([-(Math.pow(2, 25) + Math.pow(2, -26)), 1 + Math.pow(2, -49), 2]);
  assert.ok(uncCls.derivExtremum);
  assert.equal(uncCls.derivExtremum.dySignUncertain, true, "sub-1e-28 dy must flag dySignUncertain = true");
  assert.equal(uncCls.derivExtremum.negativeSlope, false, "indeterminate dy must NOT assert negativeSlope");

  // General non-integer c (c = 1.5) agrees with 80-digit Decimal
  const genCls = M.classifyRank2([-5.0, 1.2, 1.5]);
  approx(genCls.derivExtremum.dy, -0.17688058852932642, 1e-14, "general c=1.5 derivExtremum dy");
  approx(genCls.derivExtremum.slope, -0.1334109563601139, 1e-14, "general c=1.5 derivExtremum slope");
  assert.equal(genCls.derivExtremum.negativeSlope, true);
  assert.equal(genCls.derivExtremum.dySignUncertain, false);
});

test("Pending invalid Rank 2 edits are preserved and revalidated across EN <-> ZH language switches", () => {
  const hash = "#s1/rank-2/slope/custom/1/0.5/-1";

  // Direction 1: EN -> ZH
  const storeEnToZh = new Map();
  const enApp = mountController({lang: "en", hash, sessionStore: storeEnToZh});
  assert.equal(enApp.byId["r2-a"].value, "1");
  assert.equal(enApp.byId["r2-b"].value, "0.5");
  assert.equal(enApp.byId["r2-c"].value, "-1");
  assert.equal(enApp.byId["r2-error"].hidden, true);
  assert.equal(enApp.byId["save-result"].disabled, false);

  // Enter invalid c = 51
  enApp.byId["r2-c"].value = "51";
  enApp.byId["r2-c"].oninput();
  assert.equal(enApp.byId["r2-error"].hidden, false, "EN validation error must be visible");
  assert.equal(enApp.byId["r2-c"].getAttribute("aria-invalid"), "true", "EN #r2-c must have aria-invalid=true");
  assert.equal(enApp.byId["r2-c"].getAttribute("aria-describedby"), "r2-error", "EN #r2-c aria-describedby must point to r2-error");
  assert.equal(enApp.byId["r2-a"].getAttribute("aria-invalid"), null, "EN valid #r2-a must not have aria-invalid");
  assert.equal(enApp.byId["r2-b"].getAttribute("aria-invalid"), null, "EN valid #r2-b must not have aria-invalid");
  assert.equal(enApp.byId["save-result"].disabled, true, "EN JSON export must be disabled on invalid c");
  assert.equal(enApp.byId["copy-state"].disabled, true, "EN copy link must be disabled on invalid c");

  // Click language switch EN -> ZH (lang.js saves inputs into sessionStorage)
  let prevented = false;
  enApp.byId["language"].dispatchEvent("click", {preventDefault() { prevented = true; }});
  assert.equal(prevented, true);
  assert.ok(enApp.getReplacedNav().includes("/zh/sparc-rar.html" + hash));

  // Mount target ZH page with same sessionStorage
  const zhApp = mountController({lang: "zh", hash, sessionStore: storeEnToZh});
  assert.equal(zhApp.byId["r2-a"].value, "1", "ZH must preserve restored a=1");
  assert.equal(zhApp.byId["r2-b"].value, "0.5", "ZH must preserve restored b=0.5");
  assert.equal(zhApp.byId["r2-c"].value, "51", "ZH must preserve restored invalid c=51 (not overwrite back to -1)");
  assert.equal(zhApp.byId["r2-error"].hidden, false, "ZH validation error must remain visible after switch");
  assert.ok(zhApp.byId["r2-error"].textContent.includes("请输入有限实数"),
    `ZH validation error must be localized in Chinese, got: ${zhApp.byId["r2-error"].textContent}`);
  assert.equal(zhApp.byId["r2-c"].getAttribute("aria-invalid"), "true", "ZH #r2-c must keep aria-invalid=true");
  assert.equal(zhApp.byId["r2-c"].getAttribute("aria-describedby"), "r2-error", "ZH #r2-c aria-describedby must point to r2-error");
  assert.equal(zhApp.byId["r2-a"].getAttribute("aria-invalid"), null);
  assert.equal(zhApp.byId["r2-b"].getAttribute("aria-invalid"), null);
  assert.equal(zhApp.byId["save-result"].disabled, true, "ZH JSON export must remain disabled");
  assert.equal(zhApp.byId["copy-state"].disabled, true, "ZH copy link must remain disabled");
  zhApp.byId["save-result"].onclick();
  assert.equal(zhApp.getDownloadCount(), 0, "ZH disabled JSON export must not download");

  // Direction 2: ZH -> EN (carrying the same invalid c = 51 back to English)
  let preventedBack = false;
  zhApp.byId["language"].dispatchEvent("click", {preventDefault() { preventedBack = true; }});
  assert.equal(preventedBack, true);
  assert.ok(zhApp.getReplacedNav().includes("/sparc-rar.html?lang=en" + hash));

  const enBackApp = mountController({lang: "en", hash, sessionStore: storeEnToZh});
  assert.equal(enBackApp.byId["r2-a"].value, "1", "EN must preserve restored a=1");
  assert.equal(enBackApp.byId["r2-b"].value, "0.5", "EN must preserve restored b=0.5");
  assert.equal(enBackApp.byId["r2-c"].value, "51", "EN must preserve restored invalid c=51");
  assert.equal(enBackApp.byId["r2-error"].hidden, false, "EN validation error must remain visible after switch back");
  assert.ok(enBackApp.byId["r2-error"].textContent.includes("Enter finite real numbers"),
    `EN validation error must be localized in English, got: ${enBackApp.byId["r2-error"].textContent}`);
  assert.equal(enBackApp.byId["r2-c"].getAttribute("aria-invalid"), "true", "EN #r2-c must keep aria-invalid=true");
  assert.equal(enBackApp.byId["r2-c"].getAttribute("aria-describedby"), "r2-error");
  assert.equal(enBackApp.byId["save-result"].disabled, true, "EN JSON export must remain disabled");
  assert.equal(enBackApp.byId["copy-state"].disabled, true, "EN copy link must remain disabled");
});

test("Field-level aria-invalid and aria-describedby accurately flag invalid a, b, or c and clear when valid", () => {
  const app = mountController({lang: "en", hash: "#s1/rank-2/rar/custom/1/0.5/-1"});

  // Initially valid: no aria-invalid or aria-describedby
  for (const id of ["r2-a", "r2-b", "r2-c"]) {
    assert.equal(app.byId[id].getAttribute("aria-invalid"), null, `${id} initially valid`);
    assert.equal(app.byId[id].getAttribute("aria-describedby"), null, `${id} initially has no error aria-describedby`);
  }

  // Invalid a only (|a| > 1e6)
  app.setCustomInputs("2e6", "0.5", "-1");
  assert.equal(app.byId["r2-a"].getAttribute("aria-invalid"), "true");
  assert.equal(app.byId["r2-a"].getAttribute("aria-describedby"), "r2-error");
  assert.equal(app.byId["r2-b"].getAttribute("aria-invalid"), null);
  assert.equal(app.byId["r2-b"].getAttribute("aria-describedby"), null);
  assert.equal(app.byId["r2-c"].getAttribute("aria-invalid"), null);
  assert.equal(app.byId["r2-c"].getAttribute("aria-describedby"), null);

  // Invalid b only (boundary-rounded underflow 1e-999)
  app.setCustomInputs("1", "1e-999", "-1");
  assert.equal(app.byId["r2-a"].getAttribute("aria-invalid"), null);
  assert.equal(app.byId["r2-a"].getAttribute("aria-describedby"), null);
  assert.equal(app.byId["r2-b"].getAttribute("aria-invalid"), "true");
  assert.equal(app.byId["r2-b"].getAttribute("aria-describedby"), "r2-error");
  assert.equal(app.byId["r2-c"].getAttribute("aria-invalid"), null);

  // Invalid c only (|c| > 50)
  app.setCustomInputs("1", "0.5", "-51");
  assert.equal(app.byId["r2-a"].getAttribute("aria-invalid"), null);
  assert.equal(app.byId["r2-b"].getAttribute("aria-invalid"), null);
  assert.equal(app.byId["r2-c"].getAttribute("aria-invalid"), "true");
  assert.equal(app.byId["r2-c"].getAttribute("aria-describedby"), "r2-error");

  // Multiple invalid fields (a and c simultaneously)
  app.setCustomInputs("", "0.5", "51");
  assert.equal(app.byId["r2-a"].getAttribute("aria-invalid"), "true");
  assert.equal(app.byId["r2-a"].getAttribute("aria-describedby"), "r2-error");
  assert.equal(app.byId["r2-b"].getAttribute("aria-invalid"), null);
  assert.equal(app.byId["r2-c"].getAttribute("aria-invalid"), "true");
  assert.equal(app.byId["r2-c"].getAttribute("aria-describedby"), "r2-error");

  // Returning to valid input clears aria-invalid and aria-describedby on all fields
  app.setCustomInputs("1", "0.5", "-1");
  assert.equal(app.byId["r2-error"].hidden, true);
  assert.equal(app.byId["save-result"].disabled, false);
  for (const id of ["r2-a", "r2-b", "r2-c"]) {
    assert.equal(app.byId[id].getAttribute("aria-invalid"), null, `${id} aria-invalid must clear when valid`);
    assert.equal(app.byId[id].getAttribute("aria-describedby"), null, `${id} aria-describedby must clear when valid`);
  }
});

test("Mobile CSS mutation guard rejects fixed width or min-width > 320px on core layout containers across all @media blocks", () => {
  function parseCssBlocks(cssText, mediaContext = null) {
    const stripped = cssText.replace(/\/\*[\s\S]*?\*\//g, "");
    const rules = [];
    let i = 0;
    const n = stripped.length;
    while (i < n) {
      while (i < n && /\s/.test(stripped[i])) i++;
      if (i >= n) break;
      const start = i;
      while (i < n && stripped[i] !== "{" && stripped[i] !== ";") i++;
      if (i >= n) break;
      if (stripped[i] === ";") {
        i++;
        continue;
      }
      const header = stripped.slice(start, i).trim();
      let depth = 1;
      const bodyStart = ++i;
      while (i < n && depth > 0) {
        if (stripped[i] === "{") depth++;
        else if (stripped[i] === "}") depth--;
        i++;
      }
      const body = stripped.slice(bodyStart, i - 1);
      if (/^@(?:media|supports|layer|container)\b/i.test(header)) {
        const ctx = mediaContext ? `${mediaContext} > ${header}` : header;
        rules.push(...parseCssBlocks(body, ctx));
      } else if (!header.startsWith("@")) {
        const selectors = header.split(",").map(s => s.trim()).filter(Boolean);
        rules.push({media: mediaContext, selectors, body});
      }
    }
    return rules;
  }

  function cssLengthToPx(val) {
    const m = /^([+-]?(?:\d+(?:\.\d*)?|\.\d+))(px|rem|em|in|cm|mm|pt|pc)$/i.exec(val.trim());
    if (!m) return null;
    const num = Number(m[1]);
    switch (m[2].toLowerCase()) {
      case "px": return num;
      case "rem":
      case "em": return num * 16;
      case "in": return num * 96;
      case "cm": return num * (96 / 2.54);
      case "mm": return num * (96 / 25.4);
      case "pt": return num * (96 / 72);
      case "pc": return num * 16;
      default: return null;
    }
  }

  const guardedSelectorRe = /(?:^|(?=[.#]))(?:#panel|#controls|#plot|#r2-explorer|\.lab-grid|\.r2-grid|\.wrap|\.table-wrap|\.panel|main)(?=$|[.#:\[])/i;

  function assertNoMobileFixedWidthOver320(cssText, sourceLabel) {
    for (const rule of parseCssBlocks(cssText)) {
      const matchingSels = rule.selectors.filter(sel => {
        const subject = sel.split(/[\s>+~]+/).pop() || "";
        return guardedSelectorRe.test(subject);
      });
      if (!matchingSels.length) continue;
      for (const decl of rule.body.split(";")) {
        const colon = decl.indexOf(":");
        if (colon < 0) continue;
        const prop = decl.slice(0, colon).trim().toLowerCase();
        if (prop !== "width" && prop !== "min-width") continue;
        const rawVal = decl.slice(colon + 1).replace(/!important\s*$/i, "").trim();
        const px = cssLengthToPx(rawVal);
        const loc = rule.media ? `${sourceLabel} (${rule.media}) ${matchingSels.join(", ")}` : `${sourceLabel} ${matchingSels.join(", ")}`;
        if (px !== null) {
          assert.ok(px <= 320, `${loc} sets ${prop}: ${rawVal} (${px}px > 320px), which causes mobile horizontal overflow`);
        }
        const pctM = /^([+-]?(?:\d+(?:\.\d*)?|\.\d+))%$/.exec(rawVal);
        if (pctM) {
          assert.ok(Number(pctM[1]) <= 100, `${loc} sets ${prop}: ${rawVal} (> 100%)`);
        }
        const vwM = /^([+-]?(?:\d+(?:\.\d*)?|\.\d+))[dsl]?vw$/i.exec(rawVal);
        if (vwM) {
          assert.ok(Number(vwM[1]) <= 100, `${loc} sets ${prop}: ${rawVal} (> 100vw)`);
        }
        // Reject max(...) / clamp(min, ...) / calc(...) fixed lengths > 320px
        const fnM = /^(max|clamp|calc)\((.+)\)$/i.exec(rawVal);
        if (fnM) {
          const fnName = fnM[1].toLowerCase();
          const args = fnM[2].split(",").map(a => a.trim());
          const checkedArgs = fnName === "clamp" ? [args[0]] : args;
          for (const arg of checkedArgs) {
            for (const tok of arg.matchAll(/[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:px|rem|em|in|cm|mm|pt|pc)\b/gi)) {
              const fnPx = cssLengthToPx(tok[0]);
              if (fnPx !== null) {
                assert.ok(fnPx <= 320, `${loc} sets ${prop}: ${rawVal} (exceeds 320px)`);
              }
            }
          }
        }
      }
    }
  }

  const sparcCss = read("web/experiments/sparc-rar.css");
  assertNoMobileFixedWidthOver320(sparcCss, "web/experiments/sparc-rar.css");

  // Mutation self-tests: forcing a 600px panel width below 360px (or on any guarded container) MUST fail immediately
  assert.throws(
    () => assertNoMobileFixedWidthOver320(
      sparcCss.replace("@media(max-width:360px) {", "@media(max-width:360px) {\n  .panel {width:600px}"),
      "mutated sparc-rar.css"
    ),
    /600px > 320px/,
    "Guard must immediately fail when .panel width is forced to 600px inside @media(max-width:360px)"
  );
  for (const mutatedRule of [
    "@media (max-width: 360px) { #panel { min-width: 600px; } }",
    "@media (max-width: 360px) { .lab-grid { min-width: 600px; } }",
    "#controls { width: 400px; }",
    "#r2-explorer { min-width: 360px; }",
    ".r2-grid { width: 25rem; }"
  ]) {
    assert.throws(
      () => assertNoMobileFixedWidthOver320(sparcCss + "\n" + mutatedRule, "mutated sparc-rar.css"),
      /320px/,
      `Guard must reject mutated rule: ${mutatedRule}`
    );
  }
});

test("Rank 2 deep-cancellation derivative preserves exact negative sign across evaluator, snapshot, and EN/ZH controllers", () => {
  const params = [-1.0000000000000002, 1.0000000000000022, 9.437e-17];
  const pt = M.evaluateRank2(0.1, params);
  assert.equal(pt.singular, false);
  assert.ok(Math.abs(pt.y - 1.0999999999999934) < 1e-13, `unexpected y=${pt.y}`);
  assert.ok(pt.dy < 0 && Math.abs(pt.dy - (-1.10513764e-5)) / 1.10513764e-5 < 1e-5, `expected dy ≈ -1.10513764e-5, got ${pt.dy}`);
  assert.ok(pt.slope < 0 && Math.abs(pt.slope - (-1.0046706e-6)) / 1.0046706e-6 < 1e-5, `expected slope ≈ -1.0046706e-6, got ${pt.slope}`);

  const hash = "#s1/rank-2/slope/custom/-1.0000000000000002/1.0000000000000022/9.437e-17";
  for (const lang of ["en", "zh"]) {
    const app = mountController({lang, hash});
    app.byId["save-result"].onclick();
    const snap = app.getLastBlobJson();
    const probe = snap.probes.find(p => p.x === 0.1);
    assert.ok(probe, `${lang}: missing x=0.1 probe`);
    assert.ok(probe.dy < 0 && Math.abs(probe.dy - (-1.10513764e-5)) / 1.10513764e-5 < 1e-5, `${lang}: snapshot dy=${probe.dy}`);
    assert.ok(probe.slope < 0 && Math.abs(probe.slope - (-1.0046706e-6)) / 1.0046706e-6 < 1e-5, `${lang}: snapshot slope=${probe.slope}`);
  }
});
