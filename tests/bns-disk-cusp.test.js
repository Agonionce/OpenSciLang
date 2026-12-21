"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const B = require("../web/experiments/bns-disk-cusp-model.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");
const near = (a, b, tol = 1e-6) => assert.ok(Math.abs(a - b) <= tol, `${a} vs ${b} (tol ${tol})`);

// Exact IEEE-754 binary64 ±1 ULP neighbor helper (for positive finite floats).
function nextAfter(val, dir) {
  if (!Number.isFinite(val) || val <= 0 || (dir !== 1 && dir !== -1)) {
    throw new RangeError("nextAfter expects positive finite value and dir in {-1, 1}");
  }
  const f64 = new Float64Array([val]);
  const u64 = new BigUint64Array(f64.buffer);
  u64[0] = dir > 0 ? u64[0] + 1n : u64[0] - 1n;
  return f64[0];
}

// Independent textbook implementations of all 10 models for pointwise mutation-killing verification.
const INDEPENDENT_MODELS = {
  "eq-3": r => 0.118824 - 0.142985 * Math.sin(Math.sin(40.896317 * r.C1)),
  "eq-11": r => Math.abs(0.1126 / r.C1 - 0.6026) - 0.0177,
  "eq-12": r => Math.max(r.M1 * (0.1750 - r.C1), 0.00136) / 0.2308,
  "eq-13": r => Math.tanh(Math.max(0.00622, (0.1763 - r.C1) / 0.1920)),
  "eq-14": r => Math.min(0.2676, (0.0006162 * r.lambda_tilde) / (r.M1 ** 3)) - 0.1508 / (r.M2 ** 3),
  "eq-15": r => 18170.047 * (r.C1 ** 6.911347) - 6.031138 * Math.exp(r.C1) - 0.02342195 * r.M2 - 0.017214041 * 432.73465 - 0.3142357,
  "eq-15+": r => 18170.047 * (r.C1 ** 6.911347) - 6.031138 * Math.exp(r.C1) - 0.02342195 * r.M2 + 0.017214041 * 432.73465 - 0.3142357,
  lund25: r => 10 ** (-1.27 * Math.tanh(68.01 * r.C1 - 11.72) - 1.98),
  kruger20: r => r.M1 * Math.max(5e-4, Math.max(0, -8.1324 * r.C1 + 1.4820) ** 1.7784),
  radice18: r => Math.max(1e-3, 0.084 + 0.127 * Math.tanh((r.lambda_tilde - 567.1) / 405.14))
};

test("embedded Nedora21 dataset matches deterministic SHA-256 checksum, counts, and overlaps", () => {
  assert.equal(B.DATA.length, 119);
  assert.equal(B.DATASET_META.count, 119);
  assert.equal(B.DATASET_META.csvSha256, "0c623e197803c2f894d4ad5c1759b3aef95860dce2565a45107a3eab3321ff1e");
  assert.equal(B.MODEL_IDS.length, 10);
  assert.deepEqual(B.SPLIT_IDS, ["all", "q1", "qlt1", "split-56-63", "split-48-71"]);

  // Full-table SHA-256 locks every field (index, id, q, M1, M2, C1, C2, lambda_tilde, M_disk, group).
  const canonical = B.DATA.map(r => [r.index, r.id, r.q, r.M1, r.M2, r.C1, r.C2, r.lambda_tilde, r.M_disk, r.group]);
  const digest = crypto.createHash("sha256").update(JSON.stringify(canonical)).digest("hex");
  assert.equal(digest, "96cc9da03df8c006d74e4f3127a658ef5325b7f1a1e86ac51f97220e3e0b4c1e");

  for (const row of B.DATA) {
    assert.ok(row.M1 > 0 && row.M2 >= row.M1, row.id);
    assert.ok(row.q > 0 && row.q <= 1, row.id);
    assert.ok(row.C1 > 0 && row.C2 > 0 && row.lambda_tilde > 0 && row.M_disk > 0, row.id);
    assert.ok(row.group === 0 || row.group === 1 || row.group === 2, row.id);
  }

  const q1 = B.subsetRows("q1").rows;
  const qlt1 = B.subsetRows("qlt1").rows;
  assert.equal(q1.length, 53);
  assert.equal(qlt1.length, 66);
  assert.equal(q1.length + qlt1.length, 119);

  const s56 = B.subsetRows("split-56-63");
  assert.equal(s56.primary.length, 56);
  assert.equal(s56.secondary.length, 63);
  assert.equal(s56.overlap.sharedRowCount, 0);
  assert.equal(s56.overlap.uniqueTupleCount, 0);
  assert.equal(s56.overlap.sharedC1RowCount, 4);
  assert.equal(s56.overlap.uniqueSharedC1Count, 2);

  assert.equal(B.DATA_C1_MIN, 0.119837852304679);
  assert.equal(B.DATA_C1_MAX, 0.205);

  const s48 = B.subsetRows("split-48-71");
  assert.equal(s48.primary.length, 48);
  assert.equal(s48.secondary.length, 71);
  assert.equal(s48.overlap.sharedRowCount, 8);
  assert.equal(s48.overlap.uniqueTupleCount, 6);
  for (const id of s48.overlap.sharedIds) assert.match(id, /_M0$/);

  // Model-specific predictor overlap across all 10 models on both 56/63 and 48/71 proxy splits
  const expected56ModelOverlap = {
    "eq-3": {rows: 4, uniq: 2},
    "eq-11": {rows: 4, uniq: 2},
    "eq-12": {rows: 1, uniq: 1, ids: ["ALF2-137137-R2s"]},
    "eq-13": {rows: 4, uniq: 2},
    "eq-14": {rows: 0, uniq: 0, ids: []},
    "eq-15": {rows: 1, uniq: 1, ids: ["ALF2-137137-R2s"]},
    "eq-15+": {rows: 1, uniq: 1, ids: ["ALF2-137137-R2s"]},
    lund25: {rows: 4, uniq: 2},
    kruger20: {rows: 1, uniq: 1, ids: ["ALF2-137137-R2s"]},
    radice18: {rows: 0, uniq: 0, ids: []}
  };
  const expected48ModelOverlap = {
    "eq-3": {rows: 12, uniq: 8},
    "eq-11": {rows: 12, uniq: 8},
    "eq-12": {rows: 9, uniq: 7},
    "eq-13": {rows: 12, uniq: 8},
    "eq-14": {rows: 8, uniq: 6},
    "eq-15": {rows: 9, uniq: 7},
    "eq-15+": {rows: 9, uniq: 7},
    lund25: {rows: 12, uniq: 8},
    kruger20: {rows: 9, uniq: 7},
    radice18: {rows: 8, uniq: 6}
  };
  for (const id of B.MODEL_IDS) {
    const o56 = B.evaluate(id, "split-56-63", false).overlap;
    assert.equal(o56.sharedRowCount, 0, `${id} 56/63 4-var overlap must be 0`);
    assert.equal(o56.modelSpecificOverlap.sharedRowCount, expected56ModelOverlap[id].rows, `${id} 56/63 model overlap rows`);
    assert.equal(o56.modelSpecificOverlap.uniqueTupleCount, expected56ModelOverlap[id].uniq, `${id} 56/63 model overlap unique tuples`);
    if (expected56ModelOverlap[id].ids) {
      assert.deepEqual([...o56.modelSpecificOverlap.sharedIds], expected56ModelOverlap[id].ids, `${id} 56/63 matched IDs`);
    }
    const o48 = B.evaluate(id, "split-48-71", false).overlap;
    assert.equal(o48.sharedRowCount, 8, `${id} 48/71 4-var overlap must be 8`);
    assert.equal(o48.modelSpecificOverlap.sharedRowCount, expected48ModelOverlap[id].rows, `${id} 48/71 model overlap rows`);
    assert.equal(o48.modelSpecificOverlap.uniqueTupleCount, expected48ModelOverlap[id].uniq, `${id} 48/71 model overlap unique tuples`);
  }

  // Verify the exact calibration/remaining collision pair G2.640_P34.5_1.000 vs ALF2-137137-R2s
  const calMatch = B.DATA.find(r => r.id === "G2.640_P34.5_1.000");
  const remMatch = B.DATA.find(r => r.id === "ALF2-137137-R2s");
  assert.equal(calMatch.M1, 1.375);
  assert.equal(remMatch.M1, 1.375);
  assert.equal(calMatch.M2, 1.375);
  assert.equal(remMatch.M2, 1.375);
  assert.equal(calMatch.C1, 0.164);
  assert.equal(remMatch.C1, 0.164);
  assert.notEqual(calMatch.lambda_tilde, remMatch.lambda_tilde);
  for (const id of ["eq-12", "eq-15", "eq-15+", "kruger20"]) {
    assert.equal(B.predict(id, calMatch, false), B.predict(id, remMatch, false), `${id} gives identical prediction on collision pair`);
  }

  // Synthetic 4-predictor collision fixtures:
  // (a) lambda_tilde collides while M1/M2/C1 differ (catches reducing 4-predictor key to lambda_tilde alone).
  const synthCal = [{id: "synth-cal", M1: 1.30, M2: 1.40, C1: 0.150, lambda_tilde: 500}];
  const synthRem = [{id: "synth-rem", M1: 1.35, M2: 1.45, C1: 0.160, lambda_tilde: 500}];
  const synthRadice = B.findSharedPredictorOverlap(synthCal, synthRem, "radice18");
  assert.equal(synthRadice.sharedRowCount, 0, "4-predictor key must NOT collide when only lambda_tilde matches");
  assert.equal(synthRadice.uniqueTupleCount, 0);
  assert.equal(synthRadice.sharedC1RowCount, 0);
  assert.equal(synthRadice.modelSpecificOverlap.sharedRowCount, 1, "radice18 uses lambda_tilde alone and must match");
  assert.deepEqual([...synthRadice.modelSpecificOverlap.sharedIds], ["synth-rem"]);
  const synthEq14 = B.findSharedPredictorOverlap(synthCal, synthRem, "eq-14");
  assert.equal(synthEq14.sharedRowCount, 0);
  assert.equal(synthEq14.modelSpecificOverlap.sharedRowCount, 0, "eq-14 uses (M1, M2, lambda_tilde) and must not match");

  // (b) (M2, C1, lambda_tilde) match identically while M1 differs (catches omitting M1 from the 4-predictor key).
  const synthM1Cal = [{id: "synth-m1-cal", M1: 1.25, M2: 1.45, C1: 0.155, lambda_tilde: 520}];
  const synthM1Rem = [{id: "synth-m1-rem", M1: 1.30, M2: 1.45, C1: 0.155, lambda_tilde: 520}];
  const synthM1Eq15 = B.findSharedPredictorOverlap(synthM1Cal, synthM1Rem, "eq-15+");
  assert.equal(synthM1Eq15.sharedRowCount, 0, "4-predictor key must include M1 and not collide when M1 differs");
  assert.equal(synthM1Eq15.uniqueTupleCount, 0);
  assert.equal(synthM1Eq15.sharedC1RowCount, 1);
  assert.equal(synthM1Eq15.modelSpecificOverlap.sharedRowCount, 1, "eq-15+ depends on (C1, M2) and must match");
  const synthM1Eq12 = B.findSharedPredictorOverlap(synthM1Cal, synthM1Rem, "eq-12");
  assert.equal(synthM1Eq12.sharedRowCount, 0);
  assert.equal(synthM1Eq12.modelSpecificOverlap.sharedRowCount, 0, "eq-12 depends on (C1, M1) and must not match");
});

test("independent pointwise predictions match all 10 models across all 119 rows in raw and clamped modes", () => {
  for (const id of B.MODEL_IDS) {
    const refFn = INDEPENDENT_MODELS[id];
    assert.equal(typeof refFn, "function", `missing reference fn for ${id}`);
    for (const row of B.DATA) {
      const refRaw = refFn(row);
      const refClamped = Math.max(0, refRaw);
      near(B.predict(id, row, false), refRaw, 1e-14);
      near(B.predict(id, row, true), refClamped, 1e-14);
    }
  }
});

test("all 10 models reproduce exact raw MSE, MAE, R2, BIC_k, and Table 1 Eq. (15)+ BIC distinction", () => {
  const expectedAll = {
    "eq-3":     {mse: 0.002698, mae: 0.035552, r2: 0.611885, bic: -660.921141, neg: 7},
    "eq-11":    {mse: 0.003340, mae: 0.038946, r2: 0.519428, bic: -640.272756, neg: 8},
    "eq-12":    {mse: 0.002752, mae: 0.035721, r2: 0.604034, bic: -658.537957, neg: 0},
    "eq-13":    {mse: 0.003028, mae: 0.036695, r2: 0.564280, bic: -651.931992, neg: 0},
    "eq-14":    {mse: 0.002791, mae: 0.037437, r2: 0.598463, bic: -637.758741, neg: 6},
    "eq-15":    {mse: 222.069664, mae: 14.901897, r2: -31949.467314, bic: 738.538415, neg: 119},
    "eq-15+":   {mse: 0.003156, mae: 0.037854, r2: 0.545986, bic: -589.688430, neg: 7},
    "lund25":   {mse: 0.002910, mae: 0.036369, r2: 0.581383, bic: -637.580875, neg: 0},
    "kruger20": {mse: 0.003665, mae: 0.039238, r2: 0.472704, bic: -595.777606, neg: 0},
    "radice18": {mse: 0.006179, mae: 0.057595, r2: 0.111014, bic: -547.958922, neg: 0}
  };

  for (const id of B.MODEL_IDS) {
    const exp = expectedAll[id];
    const res = B.evaluate(id, "all", false);
    const mt = res.metrics;
    assert.equal(mt.n, 119, id);
    near(mt.mse, exp.mse, id === "eq-15" ? 1e-5 : 1e-6);
    near(mt.mae, exp.mae, id === "eq-15" ? 1e-5 : 1e-6);
    assert.equal(mt.rmse, Math.sqrt(mt.mse), `${id} rmse === Math.sqrt(mse)`);
    if (mt.mse > 0 && mt.mse < 1) assert.ok(mt.rmse > mt.mse, `${id} rmse must exceed mse when 0 < mse < 1`);
    near(mt.r2, exp.r2, id === "eq-15" ? 1e-3 : 1e-6);
    near(mt.bic, exp.bic, 1e-6);
    assert.equal(mt.negCount, exp.neg, id);
    assert.equal(mt.rawNegCount, exp.neg, id);
    assert.equal(mt.negativeRows.length, exp.neg, id);
    // Residual sign convention: residual = pred - M_disk (never flipped).
    for (const pt of mt.points) {
      near(pt.residual, pt.pred - pt.M_disk, 1e-15);
    }
  }

  // Eq. (3) |pred| reproduces all four printed Table 1 metrics simultaneously.
  const eq3 = B.evaluate("eq-3", "all", false);
  const eq3AbsSse = eq3.metrics.points.reduce((s, p) => s + (Math.abs(p.rawPred) - p.M_disk) ** 2, 0);
  const eq3AbsSae = eq3.metrics.points.reduce((s, p) => s + Math.abs(Math.abs(p.rawPred) - p.M_disk), 0);
  const eq3AbsMse = eq3AbsSse / 119;
  const eq3AbsMae = eq3AbsSae / 119;
  const eq3AbsR2 = 1 - eq3AbsMse / eq3.metrics.varY;
  const eq3AbsBic = 119 * Math.log(eq3AbsMse) + 9 * Math.log(119);
  near(eq3AbsMse, eq3.model.table1.mse, 1e-6);
  near(eq3AbsMae, eq3.model.table1.mae, 1e-6);
  near(eq3AbsR2, eq3.model.table1.r2, 1e-6);
  near(eq3AbsBic, eq3.model.table1.bic, 1e-6);

  // Eq. (15)+ reproduces Table 1 MSE, MAE, R2 to 6 decimals, whereas raw BIC_k (-589.688430)
  // differs from Table 1 (-589.732988) by +0.044558; taking |pred| reproduces BIC_k (-589.732988)
  // while shifting MSE (0.003154), MAE (0.037700), and R2 (0.546156) away from Table 1.
  const eq15p = B.evaluate("eq-15+", "all", false);
  near(eq15p.metrics.mse, eq15p.model.table1.mse, 1e-6);
  near(eq15p.metrics.mae, eq15p.model.table1.mae, 1e-6);
  near(eq15p.metrics.r2, eq15p.model.table1.r2, 1e-6);
  near(eq15p.metrics.bic, -589.688430, 1e-6);
  near(eq15p.metrics.bic - eq15p.model.table1.bic, 0.044558, 1e-6);
  const absSse = eq15p.metrics.points.reduce((s, p) => s + (Math.abs(p.rawPred) - p.M_disk) ** 2, 0);
  const absSae = eq15p.metrics.points.reduce((s, p) => s + Math.abs(Math.abs(p.rawPred) - p.M_disk), 0);
  const absMse = absSse / 119;
  const absMae = absSae / 119;
  const absR2 = 1 - absMse / eq15p.metrics.varY;
  const absBic = 119 * Math.log(absMse) + 20 * Math.log(119);
  near(absMse, 0.003154, 1e-6);
  near(absMae, 0.037700, 1e-6);
  near(absR2, 0.546156, 1e-6);
  near(absBic, eq15p.model.table1.bic, 1e-6);

  // Disclosed Krüger20 real-valued inner clamp covers 11 rows where -8.1324 * C1 + 1.4820 < 0.
  const clampedBaseRows = B.DATA.filter(r => -8.1324 * r.C1 + 1.4820 < 0);
  assert.equal(clampedBaseRows.length, 11);
  for (const row of clampedBaseRows) {
    near(B.predict("kruger20", row, false), row.M1 * 5e-4, 1e-12);
  }
});

test("equal-mass q = 1 contains every working SR negative prediction; q < 1 has zero", () => {
  const expectedQ1 = {
    "eq-3":     {mse: 0.003087, r2: 0.3962, neg: 7},
    "eq-11":    {mse: 0.003072, r2: 0.3990, neg: 8},
    "eq-12":    {mse: 0.003117, r2: 0.3903, neg: 0},
    "eq-13":    {mse: 0.003155, r2: 0.3829, neg: 0},
    "eq-14":    {mse: 0.002715, r2: 0.4690, neg: 6},
    "eq-15":    {mse: 222.450200, r2: -43513.9421, neg: 53},
    "eq-15+":   {mse: 0.003029, r2: 0.4075, neg: 7},
    "lund25":   {mse: 0.003540, r2: 0.3075, neg: 0},
    "kruger20": {mse: 0.003692, r2: 0.2777, neg: 0},
    "radice18": {mse: 0.002652, r2: 0.4813, neg: 0}
  };
  const expectedQlt1 = {
    "eq-3":     {mse: 0.002385, r2: 0.5514, neg: 0},
    "eq-11":    {mse: 0.003555, r2: 0.3313, neg: 0},
    "eq-12":    {mse: 0.002459, r2: 0.5374, neg: 0},
    "eq-13":    {mse: 0.002927, r2: 0.4494, neg: 0},
    "eq-14":    {mse: 0.002852, r2: 0.4635, neg: 0},
    "eq-15":    {mse: 221.764082, r2: -41711.6519, neg: 66},
    "eq-15+":   {mse: 0.003258, r2: 0.3873, neg: 0},
    "lund25":   {mse: 0.002403, r2: 0.5480, neg: 0},
    "kruger20": {mse: 0.003643, r2: 0.3148, neg: 0},
    "radice18": {mse: 0.009011, r2: -0.6950, neg: 0}
  };

  for (const id of B.MODEL_IDS) {
    const r1 = B.evaluate(id, "q1", false).metrics;
    const r2 = B.evaluate(id, "qlt1", false).metrics;
    near(r1.mse, expectedQ1[id].mse, id === "eq-15" ? 1e-4 : 1e-6);
    near(r1.r2, expectedQ1[id].r2, id === "eq-15" ? 1e-2 : 1e-4);
    assert.equal(r1.negCount, expectedQ1[id].neg, `${id} q1 neg`);

    near(r2.mse, expectedQlt1[id].mse, id === "eq-15" ? 1e-4 : 1e-6);
    near(r2.r2, expectedQlt1[id].r2, id === "eq-15" ? 1e-2 : 1e-4);
    assert.equal(r2.negCount, expectedQlt1[id].neg, `${id} qlt1 neg`);
  }
});

test("56 vs 63 proxy split and 48 vs 71 sensitivity capture MSE jump, R2 sign flips, and paired clamping", () => {
  const exp56 = {
    "eq-3":     {calMse: 0.000708, remMse: 0.004466, remR2: 0.1404},
    "eq-11":    {calMse: 0.000774, remMse: 0.005621, remR2: -0.0819},
    "eq-12":    {calMse: 0.000690, remMse: 0.004586, remR2: 0.1174},
    "eq-13":    {calMse: 0.000698, remMse: 0.005100, remR2: 0.0184},
    "eq-14":    {calMse: 0.000662, remMse: 0.004683, remR2: 0.0986},
    "eq-15":    {calMse: 221.957818, remMse: 222.169083, remR2: -42760.9930},
    "eq-15+":   {calMse: 0.000730, remMse: 0.005312, remR2: -0.0224},
    "lund25":   {calMse: 0.000855, remMse: 0.004736, remR2: 0.0885},
    "kruger20": {calMse: 0.000860, remMse: 0.006158, remR2: -0.1852},
    "radice18": {calMse: 0.001527, remMse: 0.010314, remR2: -0.9851}
  };
  const exp48 = {
    "eq-3":     {calMse: 0.000744, remMse: 0.004018, remR2: 0.2197},
    "eq-11":    {calMse: 0.000787, remMse: 0.005066, remR2: 0.0162},
    "eq-12":    {calMse: 0.000707, remMse: 0.004135, remR2: 0.1970},
    "eq-13":    {calMse: 0.000722, remMse: 0.004588, remR2: 0.1090},
    "eq-14":    {calMse: 0.000704, remMse: 0.004202, remR2: 0.1840},
    "eq-15":    {calMse: 221.941494, remMse: 222.156314, remR2: -43141.5501},
    "eq-15+":   {calMse: 0.000745, remMse: 0.004785, remR2: 0.0708},
    "lund25":   {calMse: 0.000895, remMse: 0.004271, remR2: 0.1705},
    "kruger20": {calMse: 0.000872, remMse: 0.005553, remR2: -0.0784},
    "radice18": {calMse: 0.001474, remMse: 0.009360, remR2: -0.8176}
  };

  for (const id of B.MODEL_IDS) {
    const r56 = B.evaluate(id, "split-56-63", false);
    near(r56.calibration.mse, exp56[id].calMse, id === "eq-15" ? 1e-4 : 1e-6);
    near(r56.remaining.mse, exp56[id].remMse, id === "eq-15" ? 1e-4 : 1e-6);
    near(r56.remaining.r2, exp56[id].remR2, id === "eq-15" ? 1e-2 : 1e-4);
    near((56 * r56.calibration.mse + 63 * r56.remaining.mse) / 119, r56.metrics.mse, 1e-12);

    const r48 = B.evaluate(id, "split-48-71", false);
    near(r48.calibration.mse, exp48[id].calMse, id === "eq-15" ? 1e-4 : 1e-6);
    near(r48.remaining.mse, exp48[id].remMse, id === "eq-15" ? 1e-4 : 1e-6);
    near(r48.remaining.r2, exp48[id].remR2, id === "eq-15" ? 1e-2 : 1e-4);
    near((48 * r48.calibration.mse + 71 * r48.remaining.mse) / 119, r48.metrics.mse, 1e-12);

    // Paired splits under clamping obey weighted MSE identity, zero active negatives, and exact residual sign.
    for (const [splitId, wCal, wRem] of [["split-56-63", 56, 63], ["split-48-71", 48, 71]]) {
      const rc = B.evaluate(id, splitId, true);
      assert.equal(rc.calibration.negCount, 0);
      assert.equal(rc.remaining.negCount, 0);
      assert.ok(rc.calibration.minPred >= 0 && rc.remaining.minPred >= 0);
      near((wCal * rc.calibration.mse + wRem * rc.remaining.mse) / 119, rc.metrics.mse, 1e-12);
      near(rc.mseRatio, rc.remaining.mse / rc.calibration.mse, 1e-12);
      for (const pt of rc.metrics.points) {
        near(pt.pred, Math.max(0, pt.rawPred), 1e-15);
        near(pt.residual, pt.pred - pt.M_disk, 1e-15);
      }
    }
  }

  // Verify ~6-7x MSE jump and sign flip on remaining R2 between 56/63 and 48/71
  const eq11_56 = B.evaluate("eq-11", "split-56-63", false);
  const eq11_48 = B.evaluate("eq-11", "split-48-71", false);
  assert.ok(eq11_56.mseRatio > 7.2 && eq11_56.mseRatio < 7.3);
  assert.ok(eq11_56.remaining.r2 < 0 && eq11_48.remaining.r2 > 0);
  const eq15p_56 = B.evaluate("eq-15+", "split-56-63", false);
  const eq15p_48 = B.evaluate("eq-15+", "split-48-71", false);
  assert.ok(eq15p_56.remaining.r2 < 0 && eq15p_48.remaining.r2 > 0);
});

test("negative-mass clamping reports active metrics cleanly without conflating raw negatives", () => {
  const expectedClamped = {
    "eq-3":   {mse: 0.002697, r2: 0.611937, bic: -660.936878, rawNeg: 7},
    "eq-11":  {mse: 0.003331, r2: 0.520767, bic: -640.604772, rawNeg: 8},
    "eq-14":  {mse: 0.002787, r2: 0.599064, bic: -637.936897, rawNeg: 6},
    "eq-15":  {mse: 0.021099, r2: -2.035652, bic: -363.581983, rawNeg: 119},
    "eq-15+": {mse: 0.003154, r2: 0.546172, bic: -589.737126, rawNeg: 7}
  };
  for (const id of B.MODEL_IDS) {
    const res = B.evaluate(id, "all", true);
    const mt = res.metrics;
    assert.equal(mt.negCount, 0, `${id} clamped negCount must be 0`);
    assert.ok(mt.minPred >= 0 && mt.maxPred >= 0, `${id} clamped range must be >= 0`);
    assert.equal(mt.activeNegativeRows.length, 0);
    if (expectedClamped[id]) {
      near(mt.mse, expectedClamped[id].mse, 1e-6);
      near(mt.r2, expectedClamped[id].r2, 1e-6);
      near(mt.bic, expectedClamped[id].bic, 1e-6);
      assert.equal(mt.rawNegCount, expectedClamped[id].rawNeg);
    }
  }
  const eq15Clamped = B.evaluate("eq-15", "all", true).metrics;
  assert.equal(eq15Clamped.minPred, 0);
  assert.equal(eq15Clamped.maxPred, 0);
  // Clamped Eq. (15) predicts 0 on every positive-M_disk row, so every residual is strictly negative.
  for (const pt of eq15Clamped.points) {
    assert.equal(pt.pred, 0);
    near(pt.residual, -pt.M_disk, 1e-15);
    assert.ok(pt.residual < 0);
  }
});

test("Eq. (11) compactness probe enforces exact raw and clamped derivative semantics at cusp and boundaries", () => {
  const {cLeft, cMin, cRight, minValue, slopeMag, pole005, pole004, buchdahl, schwarzschild} = B.EQ11_CUSP;
  near(cLeft, 1126 / 6203, 1e-15);
  near(cMin, 1126 / 6026, 1e-15);
  near(cRight, 1126 / 5849, 1e-15);
  assert.equal(minValue, -0.0177);
  near(slopeMag, 9078169 / 2815000, 1e-12);
  near(pole005, 1.6317, 1e-12);
  near(pole004, 2.1947, 1e-12);
  near(buchdahl, 6631 / 20000, 1e-12);
  near(schwarzschild, 3597 / 10000, 1e-12);

  // Raw V-cusp: derivative is UNDEFINED (null, NOT 0!), with finite opposite one-sided slopes.
  const cuspRaw = B.probeCompactness(cMin, false);
  near(cuspRaw.eq11Raw, -0.0177, 1e-15);
  near(cuspRaw.eq11, -0.0177, 1e-15);
  assert.equal(cuspRaw.eq11InNegWindow, true);
  assert.equal(cuspRaw.rawSlope, null);
  assert.equal(cuspRaw.activeSlope, null);
  assert.equal(cuspRaw.eq11Slope, null);
  near(cuspRaw.leftSlope, -9078169 / 2815000, 1e-12);
  near(cuspRaw.rightSlope, 9078169 / 2815000, 1e-12);

  // Clamped V-cusp: flat 0 neighborhood so activeSlope = leftSlope = rightSlope = 0, rawSlope remains null.
  const cuspClamped = B.probeCompactness(cMin, true);
  assert.equal(cuspClamped.eq11, 0);
  near(cuspClamped.eq11Raw, -0.0177, 1e-15);
  assert.equal(cuspClamped.rawSlope, null);
  assert.equal(cuspClamped.activeSlope, 0);
  assert.equal(cuspClamped.eq11Slope, 0);
  assert.equal(cuspClamped.leftSlope, 0);
  assert.equal(cuspClamped.rightSlope, 0);

  // Strictly inside (cLeft, cRight) off the cusp: clamped slope is 0 while rawSlope stays finite nonzero.
  const midLeft = 0.184;
  const midLeftRaw = B.probeCompactness(midLeft, false);
  const midLeftClamped = B.probeCompactness(midLeft, true);
  near(midLeftRaw.rawSlope, -0.1126 / (midLeft * midLeft), 1e-12);
  near(midLeftRaw.activeSlope, midLeftRaw.rawSlope, 1e-15);
  near(midLeftClamped.rawSlope, midLeftRaw.rawSlope, 1e-15);
  assert.equal(midLeftClamped.activeSlope, 0);
  assert.equal(midLeftClamped.leftSlope, 0);
  assert.equal(midLeftClamped.rightSlope, 0);

  const midRight = 0.190;
  const midRightRaw = B.probeCompactness(midRight, false);
  const midRightClamped = B.probeCompactness(midRight, true);
  near(midRightRaw.rawSlope, 0.1126 / (midRight * midRight), 1e-12);
  near(midRightClamped.rawSlope, midRightRaw.rawSlope, 1e-15);
  assert.equal(midRightClamped.activeSlope, 0);

  // Boundary zeros: exact 0 (no 4.857e-17 float residue) on canonical zero-lo / zero-hi landmarks;
  // raw is smooth; clamped has corner kinks with activeSlope = null and asymmetric one-sided slopes.
  const leftRaw = B.probeCompactness(cLeft, false);
  assert.ok(Object.is(leftRaw.eq11Raw, 0), `zero-lo raw must be exact 0, got ${leftRaw.eq11Raw}`);
  assert.ok(Object.is(leftRaw.eq11, 0), `zero-lo active must be exact 0, got ${leftRaw.eq11}`);
  assert.ok(Object.is(B.predict("eq-11", {C1: cLeft}, false), 0));
  assert.ok(Object.is(B.predict("eq-11", {C1: cLeft}, true), 0));
  near(leftRaw.rawSlope, -0.1126 / (cLeft * cLeft), 1e-12);
  near(leftRaw.activeSlope, leftRaw.rawSlope, 1e-15);
  assert.equal(leftRaw.eq11InNegWindow, false);

  const leftClamped = B.probeCompactness(cLeft, true);
  assert.ok(Object.is(leftClamped.eq11Raw, 0));
  assert.ok(Object.is(leftClamped.eq11, 0));
  near(leftClamped.rawSlope, -0.1126 / (cLeft * cLeft), 1e-12);
  assert.equal(leftClamped.activeSlope, null);
  assert.equal(leftClamped.eq11Slope, null);
  near(leftClamped.leftSlope, -0.1126 / (cLeft * cLeft), 1e-12);
  assert.equal(leftClamped.rightSlope, 0);

  const rightRaw = B.probeCompactness(cRight, false);
  assert.ok(Object.is(rightRaw.eq11Raw, 0), `zero-hi raw must be exact 0, got ${rightRaw.eq11Raw}`);
  assert.ok(Object.is(rightRaw.eq11, 0), `zero-hi active must be exact 0, got ${rightRaw.eq11}`);
  assert.ok(Object.is(B.predict("eq-11", {C1: cRight}, false), 0));
  assert.ok(Object.is(B.predict("eq-11", {C1: cRight}, true), 0));
  near(rightRaw.rawSlope, 0.1126 / (cRight * cRight), 1e-12);
  near(rightRaw.activeSlope, rightRaw.rawSlope, 1e-15);

  const rightClamped = B.probeCompactness(cRight, true);
  assert.ok(Object.is(rightClamped.eq11Raw, 0));
  assert.ok(Object.is(rightClamped.eq11, 0));
  near(rightClamped.rawSlope, 0.1126 / (cRight * cRight), 1e-12);
  assert.equal(rightClamped.activeSlope, null);
  assert.equal(rightClamped.eq11Slope, null);
  assert.equal(rightClamped.leftSlope, 0);
  near(rightClamped.rightSlope, 0.1126 / (cRight * cRight), 1e-12);

  // Outside negative interval: raw and clamped slopes agree exactly.
  const atPole = B.probeCompactness(0.05, false);
  const atPoleClamped = B.probeCompactness(0.05, true);
  near(atPole.eq11, 1.6317, 1e-12);
  near(atPole.activeSlope, -0.1126 / (0.05 * 0.05), 1e-12);
  assert.equal(atPole.activeSlope, atPoleClamped.activeSlope);
  assert.equal(atPole.leftSlope, atPole.rightSlope);

  // Adjacent distinct binary64 values within 1e-12 of landmarks MUST NOT be conflated with landmarks.
  const adjacentCases = [
    {c1: 0.18152506851573455, sign: -1, postKink: false},
    {c1: 0.18685695320228793, sign: -1, postKink: false},
    {c1: 0.1868569532032879,  sign: +1, postKink: true},
    {c1: 0.19251154043376228, sign: +1, postKink: true}
  ];
  for (const {c1, sign, postKink} of adjacentCases) {
    assert.equal(B.matchProbeLandmark(c1), null, `adjacent ${c1} must not match landmark`);
    assert.equal(B.formatProbeToken(c1), String(c1), `adjacent ${c1} must serialize losslessly`);
    const hash = B.formatHash("eq-11", "all", false, c1);
    assert.equal(hash, `#b1/eq-11/all/raw/${String(c1)}`);
    const parsed = B.parseHash(hash);
    assert.equal(parsed.valid, true);
    assert.equal(parsed.probeC1, c1, `adjacent ${c1} must round-trip losslessly`);

    const rawP = B.probeCompactness(c1, false);
    assert.equal(rawP.eq11InNegWindow, true, `adjacent ${c1} lies strictly inside negative window`);
    assert.ok(rawP.eq11Raw < 0, `adjacent ${c1} raw Eq. (11) must be negative`);
    assert.equal(rawP.eq11PostKink, postKink);
    assert.ok(rawP.rawSlope !== null && Number.isFinite(rawP.rawSlope));
    assert.equal(Math.sign(rawP.rawSlope), sign);
    near(rawP.rawSlope, sign * 0.1126 / (c1 * c1), 1e-12);
    assert.equal(rawP.activeSlope, rawP.rawSlope);
    assert.equal(rawP.leftSlope, rawP.rawSlope);
    assert.equal(rawP.rightSlope, rawP.rawSlope);

    const clampP = B.probeCompactness(c1, true);
    assert.equal(clampP.eq11, 0);
    assert.equal(clampP.rawSlope, rawP.rawSlope);
    assert.equal(clampP.activeSlope, 0, `adjacent ${c1} clamped slope must be flat 0, not corner null`);
    assert.equal(clampP.leftSlope, 0);
    assert.equal(clampP.rightSlope, 0);
  }

  // Genuine ±1 ULP binary64 neighbors around exact cusp and zero-crossing rationals.
  // Catches introducing even a 1e-15 tolerance around landmarks and verifies nonzero signs around zeros.
  const ulpCases = [
    {label: "cLeft - 1 ULP", c1: nextAfter(cLeft, -1), inNeg: false, postKink: false, sign: -1, valSign: +1, clampedSlopeIsZero: false},
    {label: "cLeft + 1 ULP", c1: nextAfter(cLeft, +1), inNeg: true,  postKink: false, sign: -1, valSign: -1, clampedSlopeIsZero: true},
    {label: "cMin  - 1 ULP", c1: nextAfter(cMin,  -1), inNeg: true,  postKink: false, sign: -1, valSign: -1, clampedSlopeIsZero: true},
    {label: "cMin  + 1 ULP", c1: nextAfter(cMin,  +1), inNeg: true,  postKink: true,  sign: +1, valSign: -1, clampedSlopeIsZero: true},
    {label: "cRight - 1 ULP", c1: nextAfter(cRight, -1), inNeg: true,  postKink: true,  sign: +1, valSign: -1, clampedSlopeIsZero: true},
    {label: "cRight + 1 ULP", c1: nextAfter(cRight, +1), inNeg: false, postKink: true,  sign: +1, valSign: +1, clampedSlopeIsZero: false}
  ];
  for (const {label, c1, inNeg, postKink, sign, valSign, clampedSlopeIsZero} of ulpCases) {
    assert.equal(B.matchProbeLandmark(c1), null, `${label}: must not match any landmark`);
    assert.equal(B.formatProbeToken(c1), String(c1), `${label}: must serialize losslessly`);
    const hash = B.formatHash("eq-11", "all", false, c1);
    const parsed = B.parseHash(hash);
    assert.equal(parsed.valid, true, `${label}: hash must parse`);
    assert.equal(parsed.probeC1, c1, `${label}: hash must round-trip bit-for-bit`);

    const rawP = B.probeCompactness(c1, false);
    assert.equal(Math.sign(rawP.eq11Raw), valSign, `${label}: raw eq11 must retain strict nonzero sign`);
    assert.equal(Math.sign(B.predict("eq-11", {C1: c1}, false)), valSign, `${label}: predict raw sign`);
    assert.equal(rawP.eq11InNegWindow, inNeg, `${label}: eq11InNegWindow`);
    assert.equal(rawP.eq11PostKink, postKink, `${label}: eq11PostKink`);
    assert.ok(rawP.rawSlope !== null && Number.isFinite(rawP.rawSlope), `${label}: rawSlope must be finite, never null`);
    assert.equal(Math.sign(rawP.rawSlope), sign, `${label}: rawSlope sign`);
    near(rawP.rawSlope, sign * 0.1126 / (c1 * c1), 1e-12);
    assert.equal(rawP.activeSlope, rawP.rawSlope, `${label}: raw activeSlope`);

    const clampP = B.probeCompactness(c1, true);
    assert.equal(clampP.rawSlope, rawP.rawSlope, `${label}: clamped rawSlope preserved`);
    if (clampedSlopeIsZero) {
      assert.equal(clampP.activeSlope, 0, `${label}: clamped interior slope must be 0, not null`);
      assert.equal(clampP.leftSlope, 0);
      assert.equal(clampP.rightSlope, 0);
    } else {
      assert.equal(clampP.activeSlope, rawP.rawSlope, `${label}: clamped exterior slope must equal rawSlope, not null`);
      assert.equal(clampP.leftSlope, rawP.rawSlope);
      assert.equal(clampP.rightSlope, rawP.rawSlope);
    }
  }

  // Lund25 stays strictly positive and decreasing across probe points.
  let prevLund = Infinity;
  for (const c1 of [0.05, 0.12, cLeft, cMin, cRight, 0.205, 4 / 9, 0.5]) {
    const p = B.probeCompactness(c1, false);
    assert.ok(p.lund25 > 0 && p.lund25 <= prevLund + 1e-15);
    assert.ok(p.kruger20At14 > 0);
    prevLund = p.lund25;
  }
});

test("input, observation, finite-output, zero-variance, and zero-residual guards behave cleanly", () => {
  for (const badModel of ["", "EQ-11", "constructor", "__proto__", "toString", null, undefined, 11]) {
    assert.throws(() => B.evaluate(badModel, "all", false), RangeError);
    assert.throws(() => B.predict(badModel, B.DATA[0], false), RangeError);
    assert.throws(() => B.formatHash(badModel, "all", false), RangeError);
  }
  for (const badSplit of ["", "ALL", "split-1-2", "constructor", null, 56, {}]) {
    assert.throws(() => B.evaluate("eq-11", badSplit, false), RangeError);
    assert.throws(() => B.subsetRows(badSplit), RangeError);
  }
  assert.throws(() => B.subsetRows(undefined), RangeError);
  for (const badClamp of [0, 1, "yes", "raw", "clamped", null, {}]) {
    assert.throws(() => B.predict("eq-11", B.DATA[0], badClamp), RangeError, `predict must reject clamp=${String(badClamp)}`);
    assert.throws(() => B.computeMetrics([B.DATA[0]], "eq-11", badClamp), RangeError, `computeMetrics must reject clamp=${String(badClamp)}`);
    assert.throws(() => B.evaluate("eq-11", "all", badClamp), RangeError);
    assert.throws(() => B.probeCompactness(0.18, badClamp), RangeError);
    assert.throws(() => B.formatHash("eq-11", "all", badClamp), RangeError);
  }
  for (const badC1 of [-0.1, 0, NaN, Infinity, -Infinity, "0.18", null, undefined]) {
    assert.throws(() => B.probeCompactness(badC1, false), RangeError);
  }
  assert.throws(() => B.computeMetrics([], "eq-11", false), RangeError);
  assert.throws(() => B.predict("eq-11", null, false), RangeError);
  assert.throws(() => B.predict("eq-11", {C1: 0}, false), RangeError);

  // Reject reversed stellar masses (M1 > M2) across ALL 10 models whenever both masses are supplied,
  // including reversing dataset row 2 (which would otherwise silently change eq-11 from 0.135975 to 0.014960).
  const reversedRow2 = {
    ...B.DATA[2],
    M1: B.DATA[2].M2,
    M2: B.DATA[2].M1,
    C1: B.DATA[2].C2,
    C2: B.DATA[2].C1
  };
  for (const id of B.MODEL_IDS) {
    assert.throws(
      () => B.predict(id, reversedRow2, false),
      /Lighter-star ordering requires M1 <= M2/,
      `${id} predict(raw) must reject M1 > M2`
    );
    assert.throws(
      () => B.predict(id, reversedRow2, true),
      /Lighter-star ordering requires M1 <= M2/,
      `${id} predict(clamped) must reject M1 > M2`
    );
    assert.throws(
      () => B.computeMetrics([reversedRow2], id, false),
      /Lighter-star ordering requires M1 <= M2/,
      `${id} computeMetrics must reject M1 > M2`
    );
  }
  // C1-only row without masses still works for C1-only models; equal-mass row works for Eq. (14).
  assert.ok(Number.isFinite(B.predict("eq-11", {C1: 0.15}, false)));
  assert.ok(Number.isFinite(B.predict("eq-14", {M1: 1.4, M2: 1.4, C1: 0.15, lambda_tilde: 500}, false)));
  // Eq. (14) and Radice18 both reject invalid / non-positive lambda_tilde in raw, clamped, and computeMetrics paths.
  for (const id of ["eq-14", "radice18"]) {
    for (const badLam of [0, -1, -500, NaN, Infinity, -Infinity, null, undefined, "500"]) {
      const badRow = {M1: 1.3, M2: 1.4, C1: 0.15, lambda_tilde: badLam, M_disk: 0.05};
      assert.throws(() => B.predict(id, badRow, false), RangeError, `${id} raw must reject lambda_tilde=${String(badLam)}`);
      assert.throws(() => B.predict(id, badRow, true), RangeError, `${id} clamped must reject lambda_tilde=${String(badLam)}`);
      assert.throws(() => B.computeMetrics([badRow], id, false), RangeError, `${id} computeMetrics must reject lambda_tilde=${String(badLam)}`);
    }
  }

  // Caller-supplied mass ratio q must stay consistent with M1 / M2 (and within (0, 1]).
  for (const badQ of [0, -0.5, 0.5, 1, 1.0001, 1.5, NaN, Infinity, null, "0.9285714286"]) {
    const mismatchRow = {M1: 1.3, M2: 1.4, q: badQ, C1: 0.15, lambda_tilde: 500, M_disk: 0.05};
    assert.throws(() => B.predict("eq-11", mismatchRow, false), RangeError, `predict must reject mismatched q=${String(badQ)}`);
    assert.throws(() => B.computeMetrics([mismatchRow], "eq-11", false), RangeError, `computeMetrics must reject mismatched q=${String(badQ)}`);
  }
  const consistentRow = {M1: 1.3, M2: 1.4, q: 1.3 / 1.4, C1: 0.15, lambda_tilde: 500, M_disk: 0.05};
  assert.ok(Number.isFinite(B.predict("eq-11", consistentRow, false)));
  near(B.computeMetrics([{M1: 1.3, M2: 1.4, C1: 0.15, M_disk: 0.05}], "eq-11", false).points[0].q, 1.3 / 1.4, 1e-15);

  // Whenever both M1 and M2 are supplied, returned point.q is canonicalized to M1 / M2 after the 1e-9 consistency check.
  const eqMassApproxQ = {M1: 1.4, M2: 1.4, q: 0.9999999995, C1: 0.15, lambda_tilde: 500, M_disk: 0.05};
  assert.ok(Number.isFinite(B.predict("eq-11", eqMassApproxQ, false)));
  const eqMassPt = B.computeMetrics([eqMassApproxQ], "eq-11", false).points[0];
  assert.equal(eqMassPt.q, 1, "equal masses with q=0.9999999995 must canonicalize to q === 1");

  const uneqMassApproxQ = {M1: 1.3999999995, M2: 1.4, q: 1, C1: 0.15, lambda_tilde: 500, M_disk: 0.05};
  assert.ok(Number.isFinite(B.predict("eq-11", uneqMassApproxQ, false)));
  const uneqMassPt = B.computeMetrics([uneqMassApproxQ], "eq-11", false).points[0];
  assert.equal(uneqMassPt.q, 1.3999999995 / 1.4, "unequal masses with q=1 must canonicalize to M1 / M2");
  assert.ok(uneqMassPt.q < 1, "unequal masses must classify as q < 1");

  // buildSnapshot must always validate modelId, splitId, and clamp even when a precomputed result matches them.
  const validEval = B.evaluate("eq-11", "all", false);
  assert.throws(
    () => B.buildSnapshot("bogus-model", "all", false, 0.18, "", {
      ...validEval,
      model: {...validEval.model, id: "bogus-model"}
    }),
    RangeError,
    "buildSnapshot must reject unknown modelId even with matching precomputedResult"
  );
  assert.throws(
    () => B.buildSnapshot("eq-11", "bogus-split", false, 0.18, "", {
      ...validEval,
      split: "bogus-split"
    }),
    RangeError,
    "buildSnapshot must reject unknown splitId even with matching precomputedResult"
  );
  assert.throws(
    () => B.buildSnapshot("eq-11", "all", "raw", 0.18, "", {
      ...validEval,
      clamp: "raw"
    }),
    RangeError,
    "buildSnapshot must reject non-boolean clamp even with matching precomputedResult"
  );

  // Reject invalid observed M_disk (negative, NaN, Infinity, non-number).
  const baseRow = {...B.DATA[0]};
  for (const badDisk of [-1e-6, -0.1, NaN, Infinity, -Infinity, "0.1", null, undefined]) {
    assert.throws(() => B.computeMetrics([{...baseRow, M_disk: badDisk}], "eq-11", false), RangeError);
  }
  assert.throws(() => B.computeMetrics([null], "eq-11", false), RangeError);

  // Reject Number.MIN_VALUE and overflow-induced infinite predictions/slopes.
  assert.throws(() => B.predict("eq-11", {...baseRow, C1: Number.MIN_VALUE}, false), RangeError);
  assert.throws(() => B.predict("eq-14", {...baseRow, M2: Number.MIN_VALUE}, false), RangeError);
  assert.throws(() => B.predict("eq-15", {...baseRow, C1: 1000}, false), RangeError);
  assert.throws(() => B.computeMetrics([{...baseRow, C1: Number.MIN_VALUE}], "eq-11", false), RangeError);
  assert.throws(() => B.probeCompactness(Number.MIN_VALUE, false), RangeError);
  assert.throws(() => B.probeCompactness(1e-200, false), RangeError);

  // Zero target variance -> r2 is explicitly null (never NaN or -Infinity); M_disk === 0 accepted.
  const singleRowMetrics = B.computeMetrics([{...baseRow, M_disk: 0}], "lund25", false);
  assert.equal(singleRowMetrics.r2, null);
  assert.ok(Number.isFinite(singleRowMetrics.mse) && singleRowMetrics.mse > 0);
  const constTargetMetrics = B.computeMetrics(
    [{...B.DATA[0], M_disk: 0.1}, {...B.DATA[1], M_disk: 0.1}],
    "eq-11",
    false
  );
  assert.equal(constTargetMetrics.r2, null);
  assert.ok(Number.isFinite(constTargetMetrics.bic));

  // Zero residual error (mse === 0) -> bic is explicitly null (never -Infinity) and r2 === 1.
  const exactRows = [B.DATA[0], B.DATA[10]].map(r => ({...r, M_disk: B.predict("lund25", r, false)}));
  const zeroErrMetrics = B.computeMetrics(exactRows, "lund25", false);
  assert.equal(zeroErrMetrics.mse, 0);
  assert.equal(zeroErrMetrics.bic, null);
  assert.equal(zeroErrMetrics.r2, 1);

  // Both zero variance and zero residual error -> r2: null, bic: null.
  const exactSingle = B.computeMetrics([{...B.DATA[0], M_disk: B.predict("lund25", B.DATA[0], false)}], "lund25", false);
  assert.equal(exactSingle.mse, 0);
  assert.equal(exactSingle.r2, null);
  assert.equal(exactSingle.bic, null);

  // Non-finite R2 overflow guard: tiny subnormal variance ([0, 1e-156] with C1=0.15) overflows mse/varY -> r2: null.
  const tinyVarRows = [
    {...B.DATA[0], C1: 0.15, M_disk: 0},
    {...B.DATA[1], C1: 0.15, M_disk: 1e-156}
  ];
  const tinyVarMetrics = B.computeMetrics(tinyVarRows, "eq-11", false);
  assert.equal(tinyVarMetrics.r2, null);
  assert.ok(Number.isFinite(tinyVarMetrics.mse) && tinyVarMetrics.mse > 0);
  const tinyVarJson = JSON.stringify({r2: tinyVarMetrics.r2, mse: tinyVarMetrics.mse});
  assert.ok(tinyVarJson.includes('"r2":null') && !tinyVarJson.includes("Infinity"));
});

test("hash serialization/parsing (with optional C_1), lossless cusp sides, domain bounds, browser parity, and unrounded JSON snapshot export", () => {
  // Backward-compatible 3-arg hashes
  assert.equal(B.formatHash("eq-11", "split-56-63", false), "#b1/eq-11/split-56-63/raw");
  assert.equal(B.formatHash("eq-15+", "split-48-71", true), "#b1/eq-15+/split-48-71/clamped");

  // Extended 4-part hashes emit canonical landmark tokens
  assert.equal(B.formatHash("eq-11", "split-56-63", false, B.EQ11_CUSP.cMin), "#b1/eq-11/split-56-63/raw/cusp");
  assert.equal(B.formatHash("eq-11", "all", false, 0.05), "#b1/eq-11/all/raw/low-c");
  assert.equal(B.formatHash("eq-15+", "split-56-63", true, 0.205), "#b1/eq-15+/split-56-63/clamped/0.205");
  assert.equal(B.formatHash("eq-11", "all", false, B.EQ11_CUSP.cLeft), "#b1/eq-11/all/raw/zero-lo");
  assert.equal(B.formatHash("eq-11", "all", false, B.EQ11_CUSP.cRight), "#b1/eq-11/all/raw/zero-hi");
  assert.equal(B.formatHash("eq-11", "all", false, 4 / 9), "#b1/eq-11/all/raw/buchdahl");
  assert.equal(B.formatHash("eq-11", "all", false, 0.5), "#b1/eq-11/all/raw/schwarzschild");

  // Out-of-domain compactness values (< 0.05 or > 0.5) are rejected by both formatHash and buildSnapshot
  for (const badC1 of [0, -0.05, 0.04, 0.0499999999999, 1e-7, 1e-160, 0.5000001, 0.6, NaN, Infinity]) {
    assert.throws(() => B.formatHash("eq-11", "all", false, badC1), RangeError, `formatHash must reject ${badC1}`);
    assert.throws(() => B.buildSnapshot("eq-11", "all", false, badC1), RangeError, `buildSnapshot must reject ${badC1}`);
  }

  // Lossless serialization around the V-cusp: 0.1868569 vs 0.186857 MUST round-trip with opposite derivative signs
  const hashLeftOfCusp = B.formatHash("eq-11", "all", false, 0.1868569);
  const hashRightOfCusp = B.formatHash("eq-11", "all", false, 0.186857);
  assert.equal(hashLeftOfCusp, "#b1/eq-11/all/raw/0.1868569");
  assert.equal(hashRightOfCusp, "#b1/eq-11/all/raw/0.186857");
  const parsedLeft = B.parseHash(hashLeftOfCusp);
  const parsedRight = B.parseHash(hashRightOfCusp);
  assert.equal(parsedLeft.valid, true);
  assert.equal(parsedRight.valid, true);
  assert.equal(parsedLeft.probeC1, 0.1868569);
  assert.equal(parsedRight.probeC1, 0.186857);
  const probeLeft = B.probeCompactness(parsedLeft.probeC1, false);
  const probeRight = B.probeCompactness(parsedRight.probeC1, false);
  assert.ok(probeLeft.rawSlope < 0, `expected negative slope at 0.1868569, got ${probeLeft.rawSlope}`);
  assert.ok(probeRight.rawSlope > 0, `expected positive slope at 0.186857, got ${probeRight.rawSlope}`);
  assert.equal(probeLeft.eq11PostKink, false);
  assert.equal(probeRight.eq11PostKink, true);

  // Legacy 3-part hashes parse with default cusp C_1
  assert.deepEqual(B.parseHash("#b1/eq-15+/split-48-71/clamped"), {
    model: "eq-15+", split: "split-48-71", clamp: true, probeC1: B.EQ11_CUSP.cMin, valid: true
  });
  assert.deepEqual(B.parseHash("b1/eq-3/q1/0"), {
    model: "eq-3", split: "q1", clamp: false, probeC1: B.EQ11_CUSP.cMin, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-14/qlt1/1"), {
    model: "eq-14", split: "qlt1", clamp: true, probeC1: B.EQ11_CUSP.cMin, valid: true
  });

  // 4-part hashes parse canonical tokens, legacy aliases, and numeric C_1 in [0.05, 0.5]
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/low-c"), {
    model: "eq-11", split: "all", clamp: false, probeC1: 0.05, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/0.05"), {
    model: "eq-11", split: "all", clamp: false, probeC1: 0.05, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/clamped/zero-lo"), {
    model: "eq-11", split: "all", clamp: true, probeC1: B.EQ11_CUSP.cLeft, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/clamped/left"), {
    model: "eq-11", split: "all", clamp: true, probeC1: B.EQ11_CUSP.cLeft, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/zero-hi"), {
    model: "eq-11", split: "all", clamp: false, probeC1: B.EQ11_CUSP.cRight, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/right"), {
    model: "eq-11", split: "all", clamp: false, probeC1: B.EQ11_CUSP.cRight, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/buchdahl"), {
    model: "eq-11", split: "all", clamp: false, probeC1: 4 / 9, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/schwarzschild"), {
    model: "eq-11", split: "all", clamp: false, probeC1: 0.5, valid: true
  });
  assert.deepEqual(B.parseHash("#b1/eq-11/all/raw/cusp"), {
    model: "eq-11", split: "all", clamp: false, probeC1: B.EQ11_CUSP.cMin, valid: true
  });

  // Strict rejection of malformed hashes and out-of-domain compactness (< 0.05 or > 0.5)
  for (const bad of [
    "", "#b2/eq-11/all/raw", "#b1/unknown/all/raw", "#b1/eq-11/bad/raw", "#b1/eq-11/all/yes",
    "#b1/eq-11/all/raw/0", "#b1/eq-11/all/raw/-0.05", "#b1/eq-11/all/raw/0.04",
    "#b1/eq-11/all/raw/0.0499999999999", "#b1/eq-11/all/raw/1e-7", "#b1/eq-11/all/raw/1e-160",
    "#b1/eq-11/all/raw/0.0000001", "#b1/eq-11/all/raw/0.5001", "#b1/eq-11/all/raw/0.6",
    "#b1/eq-11/all/raw/abc", null
  ]) {
    assert.deepEqual(B.parseHash(bad), {
      model: "eq-11", split: "all", clamp: false, probeC1: B.EQ11_CUSP.cMin, valid: false
    }, `expected fallback for ${String(bad)}`);
  }

  // Table 1 printed metadata (MSE, MAE, R2, BIC, complexity) and formula text checks across all 10 models
  const expectedTable1 = {
    "eq-3":     {mse: 0.002697, mae: 0.035435, r2: 0.611964, bic: -660.945373, comp: 9,  denom: "40.896317"},
    "eq-11":    {mse: 0.003340, mae: 0.038944, r2: 0.520834, bic: -640.621426, comp: 8,  denom: "/ C₁"},
    "eq-12":    {mse: 0.002751, mae: 0.035714, r2: 0.604268, bic: -658.608259, comp: 9,  denom: "/ 0.2308"},
    "eq-13":    {mse: 0.003029, mae: 0.036696, r2: 0.564164, bic: -651.900268, comp: 8,  denom: "/ 0.1920"},
    "eq-14":    {mse: 0.002789, mae: 0.037436, r2: 0.598510, bic: -637.772776, comp: 13, denom: "/ M₂³"},
    "eq-15":    {mse: 0.003156, mae: 0.037854, r2: 0.545986, bic: -589.732988, comp: 20, denom: "C₁^(6.911347)"},
    "eq-15+":   {mse: 0.003156, mae: 0.037854, r2: 0.545986, bic: -589.732988, comp: 20, denom: "C₁^(6.911347)"},
    lund25:     {mse: 0.002910, mae: 0.036369, r2: 0.581383, bic: -637.580875, comp: 12, denom: "68.01"},
    kruger20:   {mse: 0.003665, mae: 0.039238, r2: 0.472704, bic: -595.777066, comp: 15, denom: "1.7784"},
    radice18:   {mse: 0.006179, mae: 0.057595, r2: 0.111014, bic: -524.063305, comp: 12, denom: "/ 405.14"}
  };
  for (const model of B.MODELS) {
    const expT1 = expectedTable1[model.id];
    assert.equal(model.table1.mse, expT1.mse, `${model.id} Table 1 MSE`);
    assert.equal(model.table1.mae, expT1.mae, `${model.id} Table 1 MAE`);
    assert.equal(model.table1.r2, expT1.r2, `${model.id} Table 1 R2`);
    assert.equal(model.table1.bic, expT1.bic, `${model.id} Table 1 BIC`);
    assert.equal(model.table1.comp, expT1.comp, `${model.id} Table 1 comp`);
    assert.ok(model.formulaText.includes(expT1.denom), `${model.id} formulaText missing "${expT1.denom}"`);
    const evalRaw = B.evaluate(model.id, "all", false).metrics;
    if (model.id === "radice18") {
      // Table 1 printed BIC (-524.063305) implies k ~= 17 rather than listed complexity 12.
      const impliedK = (model.table1.bic - 119 * Math.log(evalRaw.mse)) / Math.log(119);
      assert.ok(Math.abs(impliedK - 17) < 0.05, `expected implied k ~= 17, got ${impliedK}`);
    } else if (model.id !== "eq-15") {
      assert.ok(Math.abs(evalRaw.bic - model.table1.bic) < 0.4, `${model.id} raw BIC close to Table 1`);
    }
  }

  // Raw vs clamped nested snapshot fields (paired split + unrounded IEEE-754 precision)
  const urlRaw = "https://ephemeral6.github.io/OpenSciLang/bns-disk-cusp.html?lang=en#b1/eq-11/split-56-63/raw/cusp";
  const urlClamped = "https://ephemeral6.github.io/OpenSciLang/bns-disk-cusp.html?lang=en#b1/eq-11/split-56-63/clamped/cusp";
  const snapRaw = JSON.parse(JSON.stringify(B.buildSnapshot("eq-11", "split-56-63", false, 1126 / 6026, urlRaw)));
  const snapClamped = JSON.parse(JSON.stringify(B.buildSnapshot("eq-11", "split-56-63", true, 1126 / 6026, urlClamped)));
  const rawEval = B.evaluate("eq-11", "split-56-63", false);
  const clampedEval = B.evaluate("eq-11", "split-56-63", true);

  assert.equal(snapRaw.experiment, urlRaw);
  assert.equal(snapRaw.selection.clamp, false);
  assert.equal(snapRaw.metrics.mse, rawEval.metrics.mse);
  assert.equal(snapRaw.metrics.negCount, 8);
  assert.equal(snapRaw.metrics.rawNegCount, 8);
  assert.ok(snapRaw.metrics.minPred < 0 && snapRaw.metrics.rawMinPred < 0);
  assert.equal(snapRaw.calibration.mse, rawEval.calibration.mse);
  assert.equal(snapRaw.remaining.r2, rawEval.remaining.r2);
  assert.equal(snapRaw.mse_ratio, rawEval.mseRatio);
  assert.equal(snapRaw.eq11_probe.eq11, snapRaw.eq11_probe.eq11Raw);
  assert.equal(snapRaw.eq11_probe.rawSlope, null);
  assert.equal(snapRaw.eq11_probe.activeSlope, null);
  near(snapRaw.eq11_probe.leftSlope, -9078169 / 2815000, 1e-12);
  near(snapRaw.eq11_probe.rightSlope, 9078169 / 2815000, 1e-12);
  assert.equal(snapRaw.all_models.length, 10);
  assert.equal(snapRaw.all_models.find(m => m.id === "eq-11").metrics.negCount, 8);
  assert.equal(typeof snapRaw.all_models.find(m => m.id === "eq-11").mse_ratio, "number");
  assert.equal(snapRaw.negative_rows.length, 8);

  // Calibration proxy provenance conflict metadata is exported in every snapshot
  const prov = snapRaw.calibration_proxy_provenance;
  assert.equal(prov.proxy_56_63.calibration_count, 56);
  assert.equal(prov.proxy_56_63.remaining_count, 63);
  assert.equal(prov.proxy_48_71.calibration_count, 48);
  assert.equal(prov.proxy_48_71.remaining_count, 71);
  assert.equal(prov.moved_m0_count, 8);

  // Paired all_models[] calibration vs remaining MSE must remain distinct and match exact split evaluations
  for (const splitId of ["split-56-63", "split-48-71"]) {
    // Deliberately reuse the first URL. A cached fragment must not override the exported selection.
    const snapPaired = JSON.parse(JSON.stringify(B.buildSnapshot("eq-11", splitId, false, 1126 / 6026, urlRaw)));
    assert.equal(snapPaired.experiment, urlRaw.replace("split-56-63", splitId));
    for (const entry of snapPaired.all_models) {
      const refSplit = B.evaluate(entry.id, splitId, false);
      assert.equal(entry.calibration.mse, refSplit.calibration.mse, `${splitId} ${entry.id} calibration.mse`);
      assert.equal(entry.remaining.mse, refSplit.remaining.mse, `${splitId} ${entry.id} remaining.mse`);
      assert.notEqual(
        entry.remaining.mse,
        entry.calibration.mse,
        `${splitId} ${entry.id} all_models[].remaining.mse must not equal calibration.mse`
      );
    }
  }

  // Exported negative_rows keep exact per-row provenance (group) and physical columns
  const dataByIdSnap = new Map(B.DATA.map(r => [r.id, r]));
  for (const row of snapRaw.negative_rows) {
    const src = dataByIdSnap.get(row.id);
    assert.ok(src, `snapshot negative row id ${row.id} must exist in DATA`);
    assert.equal(row.group, src.group, `${row.id} exported negative_rows group provenance must match DATA`);
    assert.equal(row.q, src.q);
    assert.equal(row.M1, src.M1);
    assert.equal(row.M2, src.M2);
    assert.equal(row.C1, src.C1);
    assert.equal(row.C2, src.C2);
    assert.equal(row.lambda_tilde, src.lambda_tilde);
    assert.equal(row.M_disk, src.M_disk);
    assert.ok(row.raw_pred < 0);
    assert.equal(row.pred, row.raw_pred);
    near(row.residual, row.pred - row.M_disk, 1e-15);
  }
  assert.ok(snapRaw.negative_rows.some(r => r.group === 2), "eq-11 negative_rows must include non-zero group provenance");
  // Eq. (15) exports all 119 rows as negative_rows across all three groups (0: 63, 1: 8, 2: 48)
  const snapEq15 = JSON.parse(JSON.stringify(B.buildSnapshot("eq-15", "all", false, 1126 / 6026, "")));
  assert.equal(snapEq15.negative_rows.length, 119);
  const groupCounts = {0: 0, 1: 0, 2: 0};
  for (const row of snapEq15.negative_rows) {
    const src = dataByIdSnap.get(row.id);
    assert.equal(row.group, src.group, `eq-15 negative_rows ${row.id} group must match DATA`);
    groupCounts[row.group]++;
  }
  assert.deepEqual(groupCounts, {0: 63, 1: 8, 2: 48});
  assert.equal(typeof snapRaw.metrics.mse, "number");
  assert.equal(snapRaw.metrics.mae, rawEval.metrics.mae);
  assert.equal(snapRaw.metrics.rmse, Math.sqrt(snapRaw.metrics.mse));
  assert.ok(String(snapRaw.metrics.mse).length > 10, "expected unrounded MSE float precision");
  assert.ok(String(snapRaw.metrics.mae).length > 10, "expected unrounded MAE float precision");

  assert.equal(snapClamped.experiment, urlClamped);
  assert.equal(snapClamped.selection.clamp, true);
  assert.equal(snapClamped.metrics.mse, clampedEval.metrics.mse);
  assert.equal(snapClamped.metrics.negCount, 0);
  assert.equal(snapClamped.metrics.rawNegCount, 8);
  assert.ok(snapClamped.metrics.minPred >= 0 && snapClamped.metrics.rawMinPred < 0);
  assert.equal(snapClamped.calibration.negCount, 0);
  assert.equal(snapClamped.remaining.negCount, 0);
  assert.equal(snapClamped.eq11_probe.eq11, 0);
  near(snapClamped.eq11_probe.eq11Raw, -0.0177, 1e-15);
  assert.equal(snapClamped.eq11_probe.rawSlope, null);
  assert.equal(snapClamped.eq11_probe.activeSlope, 0);
  assert.equal(snapClamped.all_models.find(m => m.id === "eq-11").metrics.negCount, 0);
  assert.equal(snapClamped.all_models.find(m => m.id === "eq-11").metrics.rawNegCount, 8);
  assert.equal(snapClamped.negative_rows.length, 8);
  for (const row of snapClamped.negative_rows) {
    assert.ok(row.raw_pred < 0);
    assert.equal(row.pred, 0);
    near(row.residual, -row.M_disk, 1e-15);
  }

  // Single-split snapshot omits paired fields while retaining calibration_proxy_provenance
  const snapSingle = B.buildSnapshot("eq-11", "q1", false, 0.205, "");
  assert.equal("calibration" in snapSingle, false);
  assert.equal("remaining" in snapSingle, false);
  assert.equal("calibration" in snapSingle.all_models[0], false);
  assert.ok(snapSingle.calibration_proxy_provenance && snapSingle.calibration_proxy_provenance.moved_m0_count === 8);

  // Browser window.BNSDisk agrees with CommonJS
  const window = {};
  vm.runInNewContext(read("web/experiments/bns-disk-cusp-model.js"), {window});
  assert.equal(window.BNSDisk.DATA.length, 119);
  assert.equal(
    window.BNSDisk.evaluate("eq-11", "split-56-63", false).remaining.r2,
    rawEval.remaining.r2
  );
});

// Lightweight simulated DOM harness loading BOTH production web/shared/lang.js and web/experiments/bns-disk-cusp.js
// in exact HTML script order, with WHATWG DOM capture -> target (registration order) -> bubble dispatch.
function runUiHarness({lang = "en", initialHash = "", clipboardShouldFail = false, svgWidth = 440} = {}) {
  const html = read(lang === "zh" ? "zh/bns-disk-cusp.html" : "bns-disk-cusp.html");
  const elements = new Map();
  const splitButtons = [];
  const landmarkButtons = [];
  const cuspViewButtons = [];
  const blobs = new Map();
  let lastDownload = null;
  let lastClipboard = null;
  let nowMs = 1000;
  let nextTimerId = 1;
  const timers = new Map();
  const historyWrites = [];
  const replacedUrls = [];
  const resizeCallbacks = [];
  let evaluateCalls = 0;
  const documentListeners = Object.create(null);

  const isCapture = opts => Boolean(typeof opts === "boolean" ? opts : opts && opts.capture);
  const makeStorage = () => {
    const store = new Map();
    return {
      getItem: k => (store.has(String(k)) ? store.get(String(k)) : null),
      setItem: (k, v) => { store.set(String(k), String(v)); },
      removeItem: k => { store.delete(String(k)); }
    };
  };

  function makeEl(id, extra = {}) {
    const attrs = {...(extra.attrs || {})};
    const listeners = Object.create(null);
    let _innerHTML = "";
    let _circles = [];
    let _href = "";
    const classes = new Set();
    const el = {
      id,
      type: extra.type || "",
      value: extra.value || "",
      step: extra.step || "",
      checked: Boolean(extra.checked),
      hidden: Boolean(extra.hidden),
      get href() { return _href; },
      set href(v) { _href = String(v); },
      textContent: "",
      className: "",
      lang: "",
      dataset: {...(extra.dataset || {})},
      children: [],
      append(...nodes) { el.children.push(...nodes); },
      replaceChildren(...nodes) { el.children = nodes; },
      cloneNode() { return makeEl(id); },
      classList: {
        toggle(cls, force) {
          if (force) classes.add(cls);
          else classes.delete(cls);
        },
        contains(cls) { return classes.has(cls); }
      },
      closest(sel) { return id && sel === `#${id}` ? el : null; },
      setAttribute(k, v) {
        attrs[k] = String(v);
        if (k === "step") el.step = String(v);
      },
      getAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
      hasAttribute(k) { return Object.prototype.hasOwnProperty.call(attrs, k); },
      removeAttribute(k) { delete attrs[k]; },
      addEventListener(type, fn, opts) { (listeners[type] ||= []).push({fn, capture: isCapture(opts)}); },
      dispatch(type, event = {}) {
        event.target = el;
        event.defaultPrevented = false;
        event.preventDefault = () => { event.defaultPrevented = true; };
        for (const entry of documentListeners[type] || []) {
          if (entry.capture) entry.fn(event);
        }
        for (const entry of listeners[type] || []) {
          entry.fn(event);
        }
        for (const entry of documentListeners[type] || []) {
          if (!entry.capture) entry.fn(event);
        }
      },
      getBoundingClientRect() { return {width: svgWidth, height: 300}; },
      querySelectorAll(sel) {
        if (sel === "circle.pt") return _circles;
        return [];
      },
      focus() {},
      select() {},
      click() { el.dispatch("click"); },
      get innerHTML() { return _innerHTML; },
      set innerHTML(markup) {
        _innerHTML = String(markup);
        _circles = [];
        for (const m of _innerHTML.matchAll(/<circle\b([^>]*)>/g)) {
          const rawAttrs = m[1];
          const cAttrs = {};
          for (const a of rawAttrs.matchAll(/([a-z0-9-]+)="([^"]*)"/gi)) cAttrs[a[1]] = a[2];
          if ((cAttrs.class || "").split(/\s+/).includes("pt")) {
            const cEl = makeEl("", {attrs: cAttrs, dataset: {pos: cAttrs["data-pos"]}});
            _circles.push(cEl);
          }
        }
      }
    };
    return el;
  }

  for (const m of html.matchAll(/\bid="([^"]+)"/g)) {
    const id = m[1];
    elements.set(id, makeEl(id, {
      type: id === "clamp" ? "checkbox" : id === "probe-c1" ? "range" : id === "model" ? "select-one" : "",
      value: id === "model" ? "eq-11" : id === "probe-c1" ? String(B.EQ11_CUSP.cMin) : "",
      step: id === "probe-c1" ? "any" : ""
    }));
  }
  for (const m of html.matchAll(/data-split="([^"]+)"/g)) {
    splitButtons.push(makeEl("", {dataset: {split: m[1]}, attrs: {"aria-pressed": "false"}}));
  }
  for (const m of html.matchAll(/data-c1="([^"]+)"/g)) {
    landmarkButtons.push(makeEl("", {dataset: {c1: m[1]}, attrs: {"aria-pressed": "false"}}));
  }
  for (const m of html.matchAll(/data-cusp-view="([^"]+)"/g)) {
    cuspViewButtons.push(makeEl("", {dataset: {cuspView: m[1]}, attrs: {"aria-pressed": m[1] === "full" ? "true" : "false"}}));
  }

  const pageBase = lang === "zh"
    ? "https://ephemeral6.github.io/OpenSciLang/zh/bns-disk-cusp.html"
    : "https://ephemeral6.github.io/OpenSciLang/bns-disk-cusp.html";
  let currentUrl = new URL(initialHash || "", pageBase);

  const locationObj = {
    get href() { return currentUrl.href; },
    set href(v) { currentUrl = new URL(String(v), currentUrl.href); },
    get hash() { return currentUrl.hash; },
    set hash(v) { currentUrl.hash = String(v); },
    replace(v) {
      const next = new URL(String(v), currentUrl.href);
      replacedUrls.push(next.href);
      currentUrl = next;
    }
  };
  const historyObj = {
    replaceState(_state, _title, url) {
      currentUrl = new URL(String(url), currentUrl.href);
      historyWrites.push(currentUrl.hash);
    }
  };
  const windowListeners = Object.create(null);
  // Let the real shared language script build the page footer, including its #top link.
  const footer = html.includes("<footer") ? makeEl("footer") : null;
  const brand = makeEl("brand");
  const topLink = () => footer?.children.flatMap(row => row.children).find(a => a.href === "#top");
  const documentObj = {
    documentElement: {lang: lang === "zh" ? "zh-CN" : "en"},
    getElementById: id => elements.get(id) || null,
    querySelector: sel => sel === ".masthead .brand" ? brand : sel === 'footer a[href="#top"]' ? topLink() : null,
    querySelectorAll: sel => {
      if (sel === "body:not(.home-page) footer") return footer ? [footer] : [];
      if (sel === "[data-split]") return splitButtons;
      if (sel === "[data-c1]") return landmarkButtons;
      if (sel === "[data-cusp-view]") return cuspViewButtons;
      if (sel === "input[id],select[id]") {
        return ["model", "clamp", "probe-c1"].map(id => elements.get(id)).filter(Boolean);
      }
      return [];
    },
    addEventListener(type, fn, opts) { (documentListeners[type] ||= []).push({fn, capture: isCapture(opts)}); },
    createElement(tag) {
      const el = makeEl(tag);
      el.click = () => { lastDownload = {download: el.download, href: el.href}; };
      return el;
    }
  };

  class FakeBlob {
    constructor(parts, opts) {
      this.text = parts.join("");
      this.type = opts && opts.type;
    }
  }
  const URLShim = Object.assign(function (...args) { return new URL(...args); }, {
    createObjectURL(blob) {
      const id = `blob:test-${blobs.size + 1}`;
      blobs.set(id, blob.text);
      return id;
    },
    revokeObjectURL() {}
  });
  class FakeResizeObserver {
    constructor(cb) { resizeCallbacks.push(cb); }
    observe() {}
    disconnect() {}
  }

  const bnsSpy = Object.assign({}, B, {
    evaluate(...args) {
      evaluateCalls++;
      return B.evaluate(...args);
    }
  });

  const FakeDate = Object.assign(function (...args) { return new Date(...args); }, {
    now: () => nowMs
  });

  const sandbox = {
    window: null,
    document: documentObj,
    location: locationObj,
    history: historyObj,
    localStorage: makeStorage(),
    sessionStorage: makeStorage(),
    scrollY: 0,
    scrollTo({top}) { sandbox.scrollY = top; },
    navigator: {
      language: lang === "zh" ? "zh-CN" : "en-US",
      clipboard: {
        writeText: async text => {
          if (clipboardShouldFail) throw new Error("clipboard denied");
          lastClipboard = text;
        }
      }
    },
    Blob: FakeBlob,
    URL: URLShim,
    Date: FakeDate,
    ResizeObserver: FakeResizeObserver,
    setTimeout(fn, delay = 0) {
      const id = nextTimerId++;
      timers.set(id, {fn, at: nowMs + Math.max(0, Number(delay) || 0)});
      return id;
    },
    clearTimeout(id) {
      timers.delete(id);
    },
    addEventListener: (type, fn) => { (windowListeners[type] ||= []).push(fn); }
  };
  sandbox.window = sandbox;
  sandbox.window.BNSDisk = bnsSpy;

  // Load real web/shared/lang.js BEFORE bns-disk-cusp.js, matching HTML <script defer> order.
  vm.runInNewContext(read("web/shared/lang.js"), sandbox);
  vm.runInNewContext(read("web/experiments/bns-disk-cusp.js"), sandbox);
  return {
    elements,
    topLink: topLink(),
    window: sandbox,
    splitButtons,
    landmarkButtons,
    cuspViewButtons,
    location: locationObj,
    historyWrites,
    replacedUrls,
    getEvaluateCalls: () => evaluateCalls,
    resetEvaluateCalls: () => { evaluateCalls = 0; },
    getLastDownload: () => lastDownload && {download: lastDownload.download, body: blobs.get(lastDownload.href)},
    getLastClipboard: () => lastClipboard,
    advanceTime(ms) {
      nowMs += ms;
      for (const [id, entry] of [...timers.entries()]) {
        if (entry.at <= nowMs) {
          timers.delete(id);
          entry.fn();
        }
      }
    },
    triggerResize() {
      for (const cb of resizeCallbacks) cb();
    },
    fireHashChange(newHash) {
      locationObj.hash = newHash;
      for (const fn of windowListeners.hashchange || []) fn();
    }
  };
}

test("footer navigation preserves both legacy and extended experiment links and their snapshots", () => {
  for (const [lang, hash] of [
    ["en", "#b1/eq-15+/split-48-71/clamped/0.205"],
    ["zh", "#b1/eq-14/qlt1/1"]
  ]) {
    const ui = runUiHarness({lang, initialHash: hash});
    assert.ok(ui.topLink, "shared footer must expose its #top link");
    const snapshot = () => {
      ui.elements.get("save-result").dispatch("click");
      return JSON.parse(ui.getLastDownload().body);
    };
    const before = snapshot();
    ui.window.scrollY = 900;
    const click = {button: 0};
    ui.topLink.dispatch("click", click);
    if (!click.defaultPrevented) ui.fireHashChange(ui.topLink.href);
    const after = snapshot();
    assert.deepEqual(after.selection, before.selection);
    assert.equal(after.experiment, before.experiment);
    assert.equal(ui.location.hash, hash);
    assert.equal(ui.window.scrollY, 0);
  }
});

test("zoom distinguishes off-grid values outside the window from its included endpoints", () => {
  for (const lang of ["en", "zh"]) {
    for (const [outside, edge] of [["0.17199", "0.172"], ["0.20201", "0.202"], [String(nextAfter(0.202, 1)), "0.202"]]) {
      const ui = runUiHarness({lang, initialHash: `#b1/eq-11/all/raw/${outside}`, svgWidth: 268});
      ui.cuspViewButtons.find(b => b.dataset.cuspView === "zoom").dispatch("click");
      const plot = ui.elements.get("cusp-plot");
      const note = lang === "en" ? "outside zoom" : "在放大窗外";
      assert.ok(plot.innerHTML.includes(note));
      const notes = [...plot.innerHTML.matchAll(/<text class="cusp-note"[^>]*>([^<]+)<\/text>/g)].map(m => m[1]);
      assert.ok(notes.some(line => line.includes(`C₁ = ${outside}`)));
      // Same 10.5px monospace estimate as the cusp annotation check below.
      assert.ok(notes.every(line => line.length * 6.5 <= 268 - 48 - 18 - 4), notes.join(" / "));
      assert.ok(!plot.innerHTML.includes('class="probe-ring"'));
      ui.fireHashChange(`#b1/eq-11/all/raw/${edge}`);
      assert.ok(!plot.innerHTML.includes(note));
      assert.ok(plot.innerHTML.includes('class="probe-ring"'));
    }
  }
});

test("Eq. (3) probe shows its own signed and clamped values in both locales and JSON", () => {
  // Independent Eq. (3) values. At 0.185 Eq. (11) is negative while Eq. (3) stays positive.
  for (const [c1, raw, printed] of [[0.192, -0.00149359096063055, "−0.001494"], [0.185, 0.00179304882629345, "0.001793"]]) {
    for (const lang of ["en", "zh"]) {
      const ui = runUiHarness({lang, initialHash: `#b1/eq-11/all/raw/${c1}`});
      for (const clamp of [false, true]) {
        const box = ui.elements.get("clamp");
        box.checked = clamp;
        box.dispatch("change");
        const label = lang === "en" ? "Eq. (3)" : "式 (3)";
        const expected = clamp && raw < 0 ? "0.000000" : printed;
        assert.ok(ui.elements.get("probe-readout").innerHTML.includes(`<strong>${label}:</strong> ${expected} M☉`));
        ui.elements.get("save-result").dispatch("click");
        const probe = JSON.parse(ui.getLastDownload().body).eq11_probe;
        near(probe.eq3Raw, raw, 1e-14);
        near(probe.eq3, clamp ? Math.max(0, raw) : raw, 1e-14);
      }
    }
  }
});

test("production UI controller restores full hash state (including C_1), renders accessible scatter, and exports unrounded JSON", () => {
  // 1. Restore 4-part hash including probe C_1 = 0.05 (canonical low-c)
  const ui = runUiHarness({lang: "en", initialHash: "#b1/eq-15+/split-56-63/clamped/0.05"});
  assert.equal(ui.getEvaluateCalls(), 1, "initial render must evaluate benchmark exactly once");
  assert.equal(ui.elements.get("model").value, "eq-15+");
  assert.equal(ui.elements.get("clamp").checked, true);
  assert.equal(ui.elements.get("probe-c1").value, "0.05");
  assert.equal(ui.elements.get("probe-c1").step, "0.0005");
  assert.equal(ui.elements.get("probe-c1-value").textContent, "C₁ = 0.0500 (low-C₁ extrapolation)");
  assert.ok(ui.elements.get("probe-c1").getAttribute("aria-valuetext").includes("0.0500"));
  assert.ok(ui.elements.get("language").href.endsWith("#b1/eq-15+/split-56-63/clamped/low-c"));
  assert.equal(
    ui.splitButtons.find(b => b.dataset.split === "split-56-63").getAttribute("aria-pressed"),
    "true"
  );
  assert.equal(
    ui.landmarkButtons.find(b => b.dataset.c1 === "low-c").getAttribute("aria-pressed"),
    "true"
  );

  // 2. Scatter SVG renders all 119 points with NO per-point tabindex; keyboard ArrowRight cycles readout and survives resize
  const scatter = ui.elements.get("scatter-plot");
  assert.equal(scatter.querySelectorAll("circle.pt").length, 119);
  assert.ok(!scatter.innerHTML.includes("tabindex="), "scatter circles must not add individual tab stops");
  const initialReadout = ui.elements.get("point-readout").textContent;
  assert.ok(initialReadout.length > 20);
  scatter.dispatch("keydown", {key: "ArrowRight"});
  const nextReadout = ui.elements.get("point-readout").textContent;
  assert.notEqual(nextReadout, initialReadout);
  ui.triggerResize();
  assert.equal(ui.elements.get("point-readout").textContent, nextReadout, "resize must preserve selected scatter point");
  scatter.dispatch("keydown", {key: "ArrowLeft"});
  assert.equal(ui.elements.get("point-readout").textContent, initialReadout);

  // 3. Switch to cusp landmark under clamping -> canonical /cusp hash, step="any", exact aria-valuetext, clamped readout
  ui.resetEvaluateCalls();
  ui.landmarkButtons.find(b => b.dataset.c1 === "cusp").dispatch("click");
  assert.equal(ui.getEvaluateCalls(), 0, "landmark click must not recompute full benchmark");
  assert.equal(ui.location.hash, "#b1/eq-15+/split-56-63/clamped/cusp");
  assert.equal(ui.elements.get("probe-c1").step, "any");
  assert.equal(ui.elements.get("probe-c1").value, String(B.EQ11_CUSP.cMin));
  assert.equal(ui.elements.get("probe-c1").getAttribute("aria-valuetext"), "1126/6026 ≈ 0.186857 (exact V-cusp)");
  assert.equal(ui.elements.get("probe-c1-value").textContent, "C₁ = 1126/6026 ≈ 0.186857 (exact V-cusp)");
  assert.ok(ui.elements.get("cusp-plot").innerHTML.includes("0.0000 M☉ (raw −0.0177)"));
  assert.ok(!ui.elements.get("cusp-plot").innerHTML.includes("M_min = −0.0177"));
  assert.ok(ui.elements.get("probe-readout").innerHTML.includes("0.0000 (clamped flat; raw undefined at V-cusp"));

  // 4. Export JSON snapshot -> reuses cached evaluation, exports unrounded IEEE-754 numbers and exact derivative metadata
  ui.elements.get("save-result").dispatch("click");
  assert.equal(ui.getEvaluateCalls(), 0, "JSON export must reuse cached benchmark evaluation");
  const dl = ui.getLastDownload();
  assert.ok(dl && dl.download === "openscilang-bns-disk-cusp-eq-15+-split-56-63-clamped.json");
  const parsed = JSON.parse(dl.body);
  const expectedEval = B.evaluate("eq-15+", "split-56-63", true);
  assert.equal(parsed.metrics.mse, expectedEval.metrics.mse);
  assert.equal(parsed.calibration.mse, expectedEval.calibration.mse);
  assert.equal(parsed.remaining.r2, expectedEval.remaining.r2);
  assert.equal(parsed.selection.probe_C1, B.EQ11_CUSP.cMin);
  assert.equal(parsed.eq11_probe.rawSlope, null);
  assert.equal(parsed.eq11_probe.activeSlope, 0);

  // 5. Legacy 3-part hash restore in ZH mode -> zero stray English fragments, localized aria-valuetext & scatter <title>
  const uiZh = runUiHarness({lang: "zh", initialHash: "#b1/eq-15+/all/raw"});
  assert.equal(uiZh.elements.get("probe-c1-value").textContent, "C₁ = 1126/6026 ≈ 0.186857（精确 V 形尖点）");
  assert.equal(uiZh.elements.get("probe-c1").step, "any");
  assert.equal(uiZh.elements.get("probe-c1").getAttribute("aria-valuetext"), "1126/6026 ≈ 0.186857（精确 V 形尖点）");
  assert.ok(uiZh.elements.get("probe-readout").innerHTML.includes("V 形尖点"));
  assert.ok(uiZh.elements.get("formula-tag").textContent.includes("符号翻转"));
  assert.ok(uiZh.elements.get("models-body").innerHTML.includes("原文印刷"));
  assert.ok(uiZh.elements.get("models-body").innerHTML.includes("符号翻转"));
  assert.ok(uiZh.elements.get("scatter-plot").innerHTML.includes("预测="), "ZH scatter <title> must localize pred -> 预测");
  assert.ok(!uiZh.elements.get("scatter-plot").innerHTML.includes("pred="), "ZH scatter <title> must not contain English pred=");
  const zhDynamicText = [
    uiZh.elements.get("formula-tag").textContent,
    uiZh.elements.get("model-note").textContent,
    uiZh.elements.get("probe-c1-value").textContent,
    uiZh.elements.get("probe-readout").innerHTML,
    uiZh.elements.get("cusp-key").innerHTML,
    uiZh.elements.get("cusp-plot").getAttribute("aria-label") || "",
    uiZh.elements.get("models-head").innerHTML,
    uiZh.elements.get("models-body").innerHTML,
    uiZh.elements.get("negatives-summary-label").textContent,
    uiZh.elements.get("cusp-plot").innerHTML,
    uiZh.elements.get("scatter-plot").innerHTML
  ].join("\n");
  for (const stray of ["sign-flip", "printed", "V-cusp", "pred="]) {
    assert.ok(!zhDynamicText.includes(stray), `found stray English "${stray}" in ZH UI`);
  }

  // 6. Changing landmark in ZH preserves canonical probe token in English switch href
  uiZh.landmarkButtons.find(b => b.dataset.c1 === "low-c").dispatch("click");
  assert.ok(uiZh.elements.get("language").href.includes("lang=en#b1/eq-15+/all/raw/low-c"));
});

test("UI rendering contracts: scatter SVG geometry, mass precision, scope-explicit notes, tables, cusp plot, and adjacent float64 UI", () => {
  // 1. Clamped vs raw scatter SVG plotted coordinates for negative rows (catches plotting rawPred under clamp)
  const uiRaw = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp"});
  const uiClamped = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/clamped/cusp"});
  const getFloorY = svgMarkup => Number(/<line class="floor"[^>]*y1="([^"]+)"/.exec(svgMarkup)[1]);
  const getPointCyById = (svgMarkup, simId) => {
    const re = new RegExp(`<circle class="pt[^"]*"[^>]*cy="([^"]+)"[^>]*><title>${simId} \\|`);
    const m = re.exec(svgMarkup);
    assert.ok(m, `expected scatter circle for ${simId}`);
    return Number(m[1]);
  };
  const floorRaw = getFloorY(uiRaw.elements.get("scatter-plot").innerHTML);
  const floorClamped = getFloorY(uiClamped.elements.get("scatter-plot").innerHTML);
  // G3.132_P34.3_1.000 has C1 = 0.185 -> raw Eq. (11) ≈ -0.011651 < 0, clamped = 0.
  const cyRaw = getPointCyById(uiRaw.elements.get("scatter-plot").innerHTML, "G3.132_P34.3_1.000");
  const cyClamped = getPointCyById(uiClamped.elements.get("scatter-plot").innerHTML, "G3.132_P34.3_1.000");
  assert.ok(cyRaw > floorRaw + 5, `raw negative point must plot below y=0 floor (cy=${cyRaw} vs floor=${floorRaw})`);
  near(cyClamped, floorClamped, 0.2);

  // Independent scatter cx (NR M_disk) and cy (predicted M_disk) coordinate verification
  // on a point where NR M_disk differs substantially from predicted M_disk.
  const getPointCoordsById = (svgMarkup, simId) => {
    const re = new RegExp(`<circle class="pt[^"]*"[^>]*cx="([^"]+)"[^>]*cy="([^"]+)"[^>]*><title>${simId} \\|`);
    const m = re.exec(svgMarkup);
    assert.ok(m, `expected scatter circle for ${simId}`);
    return {cx: Number(m[1]), cy: Number(m[2])};
  };
  const slyRow = B.DATA.find(r => r.id === "SLy-137137-R2s");
  const slyPred = B.predict("eq-11", slyRow, false);
  assert.ok(Math.abs(slyRow.M_disk - slyPred) > 0.2, "test point must have distinct NR M_disk and predicted M_disk");
  const slyCoords = getPointCoordsById(uiRaw.elements.get("scatter-plot").innerHTML, "SLy-137137-R2s");
  const expectedSlyCx = 52 + ((slyRow.M_disk - 0) / (0.34 - 0)) * (440 - 16 - 52);
  const expectedSlyCy = (300 - 38) - ((slyPred - (-0.05)) / (0.36 - (-0.05))) * ((300 - 38) - 22);
  near(slyCoords.cx, expectedSlyCx, 0.2);
  near(slyCoords.cy, expectedSlyCy, 0.2);

  // Adaptive precision for small nonzero disk mass: SFHo_M13641364_M0_LK (M_disk = 3.0095e-5 M_sun)
  // must retain its exact simulation ID and display non-zero scientific mass (3.01e−5, never 0.0000) in EN & ZH.
  for (const locale of ["en", "zh"]) {
    const uiSmall = runUiHarness({lang: locale, initialHash: "#b1/eq-11/all/raw/cusp"});
    const scatterSvgSmall = uiSmall.elements.get("scatter-plot");
    const smallTitleMatch = /<title>(SFHo_M13641364_M0_LK \|[^<]+)<\/title>/.exec(scatterSvgSmall.innerHTML);
    assert.ok(smallTitleMatch, `${locale}: scatter <title> must carry exact simulation ID SFHo_M13641364_M0_LK`);
    assert.ok(smallTitleMatch[1].includes("NR=3.01e−5"), `${locale}: small nonzero NR mass in <title> must format as 3.01e−5, got ${smallTitleMatch[1]}`);
    assert.ok(!smallTitleMatch[1].includes("NR=0.0000"), `${locale}: small nonzero NR mass in <title> must never round to 0.0000`);
    // Home jumps to index 0 (smallest NR M_disk, which is SFHo_M13641364_M0_LK).
    scatterSvgSmall.dispatch("keydown", {key: "Home"});
    const readoutSmall = uiSmall.elements.get("point-readout").textContent;
    assert.ok(readoutSmall.startsWith("SFHo_M13641364_M0_LK · "), `${locale}: readout must display exact simulation ID, got ${readoutSmall}`);
    assert.ok(readoutSmall.includes("NR=3.01e−5 M☉"), `${locale}: readout must display NR=3.01e−5 M☉, got ${readoutSmall}`);
    assert.ok(!readoutSmall.includes("NR=0.0000"), `${locale}: readout must never display NR=0.0000 for SFHo_M13641364_M0_LK`);
  }

  // Distinct fill colors and CSS classes for equal-mass (q = 1), unequal-mass (q < 1), and negative predictions
  const dataByIdColors = new Map(B.DATA.map(r => [r.id, r]));
  const uiMassColors = runUiHarness({lang: "en", initialHash: "#b1/lund25/all/raw/cusp"});
  const massCircles = [...uiMassColors.elements.get("scatter-plot").innerHTML.matchAll(
    /<circle class="([^"]+)"[^>]*fill="([^"]+)"[^>]*><title>([^|\s]+) \|/g
  )];
  assert.equal(massCircles.length, 119);
  const q1Fills = new Set();
  const qlt1Fills = new Set();
  for (const [, clsStr, fill, simId] of massCircles) {
    const row = dataByIdColors.get(simId);
    assert.ok(row, `scatter circle must carry a real simulation ID, got ${simId}`);
    const cls = clsStr.split(/\s+/);
    if (row.q === 1) {
      assert.ok(cls.includes("pt-q1") && !cls.includes("pt-qlt1"), `${simId} must have pt-q1 class`);
      q1Fills.add(fill);
    } else {
      assert.ok(cls.includes("pt-qlt1") && !cls.includes("pt-q1"), `${simId} must have pt-qlt1 class`);
      qlt1Fills.add(fill);
    }
  }
  assert.deepEqual([...q1Fills], ["#ffd49e"]);
  assert.deepEqual([...qlt1Fills], ["#7fd3be"]);

  // Negative scatter predictions must use a distinct fill (#ff7866) and highlight stroke (#ffffff)
  // rather than the ordinary unequal-mass (#7fd3be) or equal-mass (#ffd49e) positive fill.
  const eq11RawCircles = [...uiRaw.elements.get("scatter-plot").innerHTML.matchAll(
    /<circle class="([^"]+)"[^>]*fill="([^"]+)" stroke="([^"]+)"[^>]*><title>([^|\s]+) \|/g
  )];
  assert.equal(eq11RawCircles.length, 119);
  let negCircleCount = 0;
  for (const [, clsStr, fill, stroke, simId] of eq11RawCircles) {
    const row = dataByIdColors.get(simId);
    const pred = B.predict("eq-11", row, false);
    const cls = clsStr.split(/\s+/);
    if (pred < 0) {
      negCircleCount++;
      assert.ok(cls.includes("pt-neg"), `${simId} negative point must carry pt-neg class`);
      assert.equal(fill, "#ff7866", `${simId} negative scatter point must use distinct negative fill`);
      assert.notEqual(fill, "#7fd3be", `${simId} negative scatter point must not use unequal-mass color`);
      assert.notEqual(fill, "#ffd49e", `${simId} negative scatter point must not use equal-mass color`);
      assert.equal(stroke, "#ffffff", `${simId} negative scatter point must use distinct white stroke`);
    } else {
      assert.ok(!cls.includes("pt-neg"), `${simId} non-negative point must not carry pt-neg class`);
      assert.equal(fill, row.q === 1 ? "#ffd49e" : "#7fd3be", `${simId} positive point fill`);
    }
  }
  assert.equal(negCircleCount, 8);

  // Scope-explicit model notes distinguish active subset/clamp counts from the 119-row benchmark
  const uiQlt1En = runUiHarness({lang: "en", initialHash: "#b1/eq-11/qlt1/raw/cusp"});
  const noteQlt1En = uiQlt1En.elements.get("model-note").textContent;
  assert.ok(noteQlt1En.startsWith("Active view (66 unequal-mass rows, raw): 0 negative predictions."), noteQlt1En);
  assert.ok(noteQlt1En.includes("Full 119-row raw benchmark:"), noteQlt1En);
  const noteAllClampedEn = uiClamped.elements.get("model-note").textContent;
  assert.ok(noteAllClampedEn.startsWith("Active view (all 119 rows, clamped): 0 negative predictions (8 raw clamped to 0)."), noteAllClampedEn);

  // ZH full-set rendering reports exact 119 simulation count across controls, headline, tables, and readout
  const uiAllZh = runUiHarness({lang: "zh", initialHash: "#b1/eq-11/all/raw/cusp"});
  assert.ok(uiAllZh.elements.get("scope").textContent.includes("119"), uiAllZh.elements.get("scope").textContent);
  assert.ok(uiAllZh.elements.get("table1-line").textContent.includes("119"), uiAllZh.elements.get("table1-line").textContent);
  assert.ok(uiAllZh.elements.get("negatives-summary-label").textContent.includes("8 / 119"), uiAllZh.elements.get("negatives-summary-label").textContent);
  assert.ok(uiAllZh.elements.get("model-note").textContent.includes("119"), uiAllZh.elements.get("model-note").textContent);
  assert.ok(uiAllZh.elements.get("point-readout").textContent.includes("119"), uiAllZh.elements.get("point-readout").textContent);

  // Split-dependent simulation provenance across all source groups (Radice LK, Kiuchi, Radice M0, Other Nedora21)
  // in both EN and ZH under split-56-63, split-48-71, and full-119 views.
  const selectById = (uiInst, simId) => {
    const svg = uiInst.elements.get("scatter-plot");
    const circles = svg.querySelectorAll("circle.pt");
    const match = new RegExp(`<circle class="pt[^"]*" data-pos="(\\d+)"[^>]*><title>${simId} \\|([^<]+)<\\/title>`).exec(svg.innerHTML);
    assert.ok(match, `expected circle for ${simId}`);
    const pos = Number(match[1]);
    const target = circles.find(c => Number(c.dataset.pos) === pos);
    assert.ok(target, `expected circle element at pos ${pos} for ${simId}`);
    target.dispatch("click");
    return {
      readout: uiInst.elements.get("point-readout").textContent,
      tooltip: match[2]
    };
  };

  for (const [locale, expected] of [
    ["en", {
      cal56: "Cal 56 proxy", rem63: "Remaining 63", cal48: "Cal 48 proxy",
      rem71: "Remaining 71", overlap8: "8 overlap rows", full119: "Full 119 benchmark",
      lk: "Radice LK (26)", kiuchi: "Kiuchi (22)", m0: "Radice M0 (8)", other: "Other Nedora21 (63)",
      forbidden56: ["Cal48", "Cal 48", "overlap"]
    }],
    ["zh", {
      cal56: "56 组校准代理", rem63: "63 组剩余集", cal48: "48 组校准代理",
      rem71: "71 组剩余集", overlap8: "8 组重合行", full119: "全部 119 组基准",
      lk: "Radice LK（26 组）", kiuchi: "Kiuchi（22 组）", m0: "Radice M0（8 组）", other: "其余 Nedora21（63 组）",
      forbidden56: ["校准48", "48 组", "重合", "overlap"]
    }]
  ]) {
    // Under split-56-63: Radice LK, Kiuchi, and Radice M0 are all inside the 56-row calibration proxy (no Cal48 / overlap).
    const ui56 = runUiHarness({lang: locale, initialHash: "#b1/eq-11/split-56-63/raw/cusp"});
    for (const [simId, srcLbl, roleLbl] of [
      ["BHBlp_M135135_LK", expected.lk, expected.cal56],
      ["G3.132_P34.3_1.000", expected.kiuchi, expected.cal56],
      ["SFHo_M135135_M0", expected.m0, expected.cal56],
      ["BLh_M13641364_M0_LK", expected.other, expected.rem63]
    ]) {
      const {readout, tooltip} = selectById(ui56, simId);
      for (const text of [readout, tooltip]) {
        assert.ok(text.includes(roleLbl), `${locale} 56/63 ${simId} missing "${roleLbl}": ${text}`);
        assert.ok(text.includes(srcLbl), `${locale} 56/63 ${simId} missing "${srcLbl}": ${text}`);
        for (const bad of expected.forbidden56) {
          assert.ok(!text.includes(bad), `${locale} 56/63 ${simId} must not contain "${bad}": ${text}`);
        }
      }
    }

    // Under split-48-71: Radice LK & Kiuchi are in Cal 48; Radice M0 is in Remaining 71 with EXACT 8 overlap rows.
    const ui48 = runUiHarness({lang: locale, initialHash: "#b1/eq-11/split-48-71/raw/cusp"});
    assert.ok(ui48.elements.get("rem-title").textContent.includes("8 "), `${locale} 48/71 #rem-title must report 8 M0`);
    assert.ok(!ui48.elements.get("rem-title").textContent.includes("98"), `${locale} 48/71 #rem-title must not report 98`);
    assert.ok(ui48.elements.get("chart-key").innerHTML.includes("Radice M0 (8)"), `${locale} 48/71 #chart-key must show Radice M0 (8)`);
    for (const [simId, srcLbl, roleLbl, expectOverlap] of [
      ["BHBlp_M135135_LK", expected.lk, expected.cal48, false],
      ["G3.132_P34.3_1.000", expected.kiuchi, expected.cal48, false],
      ["SFHo_M135135_M0", expected.m0, expected.rem71, true],
      ["BLh_M13641364_M0_LK", expected.other, expected.rem71, false]
    ]) {
      const {readout, tooltip} = selectById(ui48, simId);
      for (const text of [readout, tooltip]) {
        assert.ok(text.includes(roleLbl), `${locale} 48/71 ${simId} missing "${roleLbl}": ${text}`);
        assert.ok(text.includes(srcLbl), `${locale} 48/71 ${simId} missing "${srcLbl}": ${text}`);
        if (expectOverlap) {
          assert.ok(text.includes(expected.overlap8), `${locale} 48/71 ${simId} missing "${expected.overlap8}": ${text}`);
          assert.ok(!text.includes("98"), `${locale} 48/71 ${simId} must not corrupt overlap count to 98: ${text}`);
        } else {
          assert.ok(!text.includes(expected.overlap8), `${locale} 48/71 ${simId} must not claim M0 overlap: ${text}`);
        }
      }
    }

    // Under full 119 view: reports full benchmark + source group without false split membership
    const uiFull = runUiHarness({lang: locale, initialHash: "#b1/eq-11/all/raw/cusp"});
    const {readout: m0Full} = selectById(uiFull, "SFHo_M135135_M0");
    assert.ok(m0Full.includes(expected.full119) && m0Full.includes(expected.m0), `${locale} full M0: ${m0Full}`);
    for (const bad of expected.forbidden56) {
      assert.ok(!m0Full.includes(bad), `${locale} full M0 must not contain "${bad}": ${m0Full}`);
    }
  }

  // 2. Raw cusp SVG marker cx maps to 1126/6026 (NOT 0 or chart left edge) and cy lies below y=0 floor
  const cuspMarkup = uiRaw.elements.get("cusp-plot").innerHTML;
  const cuspMarker = /<circle cx="([^"]+)" cy="([^"]+)"[^>]*><title>C₁\* = 1126\/6026, M_min = −0\.0177 M☉<\/title>/.exec(cuspMarkup);
  assert.ok(cuspMarker, "expected raw cusp SVG marker circle");
  const expectedCuspCx = 54 + ((B.EQ11_CUSP.cMin - 0.05) / (0.50 - 0.05)) * (440 - 18 - 54);
  near(Number(cuspMarker[1]), expectedCuspCx, 0.2);
  const cuspFloorY = getFloorY(cuspMarkup);
  assert.ok(Number(cuspMarker[2]) > cuspFloorY, "raw cusp marker must plot below y=0 floor");

  // Cusp value annotation <text> bounding box must NEVER overlap the hollow probe ring [cx +- 7, cy +- 7]
  // across responsive SVG widths (268, 331, 440) in BOTH EN and ZH (raw and clamped, full and zoom views).
  const assertCuspAnnotationClearOfProbe = (svgEl, expectedText, label) => {
    const svgMarkup = svgEl.innerHTML;
    const vbMatch = /^0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)$/.exec(svgEl.getAttribute("viewBox") || "");
    assert.ok(vbMatch, `${label}: expected valid SVG viewBox`);
    const svgWidth = Number(vbMatch[1]);
    const svgHeight = Number(vbMatch[2]);

    const noteMatch = /<text class="cusp-note" x="([^"]+)" y="([^"]+)"[^>]*>([^<]+)<\/text>/.exec(svgMarkup);
    assert.ok(noteMatch, `${label}: expected cusp-note annotation`);
    assert.equal(noteMatch[3], expectedText, `${label}: cusp-note text`);
    const noteX = Number(noteMatch[1]);
    const noteBaselineY = Number(noteMatch[2]);
    // 10.5px monospace text box (7 chars ~= 45px wide centered on noteX; ascent 10.5px, descent 2.5px)
    const halfTextW = (expectedText.length * 6.5) / 2;
    const textBox = {
      left: noteX - halfTextW,
      right: noteX + halfTextW,
      top: noteBaselineY - 10.5,
      bottom: noteBaselineY + 2.5
    };
    assert.ok(textBox.left >= 0 && textBox.right <= svgWidth, `${label}: cusp-note overflows horizontally`);
    assert.ok(textBox.top >= 0 && textBox.bottom <= svgHeight, `${label}: cusp-note overflows SVG height (${textBox.bottom} > ${svgHeight})`);

    const probeRings = [...svgMarkup.matchAll(/<circle class="probe-ring" cx="([^"]+)" cy="([^"]+)"/g)];
    assert.ok(probeRings.length >= 1, `${label}: expected probe-ring marker`);
    const insetProbe = probeRings[probeRings.length - 1];
    const pcx = Number(insetProbe[1]);
    const pcy = Number(insetProbe[2]);
    const ringBox = {left: pcx - 7, right: pcx + 7, top: pcy - 7, bottom: pcy + 7};
    const overlapsX = textBox.left < ringBox.right && textBox.right > ringBox.left;
    const overlapsY = textBox.top < ringBox.bottom && textBox.bottom > ringBox.top;
    assert.ok(
      !(overlapsX && overlapsY),
      `${label}: cusp-note box [${textBox.top.toFixed(1)}, ${textBox.bottom.toFixed(1)}] overlaps probe ring [${ringBox.top.toFixed(1)}, ${ringBox.bottom.toFixed(1)}]`
    );
  };
  for (const locale of ["en", "zh"]) {
    for (const svgW of [268, 331, 440]) {
      const uiRawW = runUiHarness({lang: locale, initialHash: "#b1/eq-11/all/raw/cusp", svgWidth: svgW});
      assertCuspAnnotationClearOfProbe(uiRawW.elements.get("cusp-plot"), "−0.0177", `${locale} ${svgW}px raw full`);
      uiRawW.cuspViewButtons.find(b => b.dataset.cuspView === "zoom").dispatch("click");
      assertCuspAnnotationClearOfProbe(uiRawW.elements.get("cusp-plot"), "−0.0177", `${locale} ${svgW}px raw zoom`);

      const uiClampW = runUiHarness({lang: locale, initialHash: "#b1/eq-11/all/clamped/cusp", svgWidth: svgW});
      assertCuspAnnotationClearOfProbe(uiClampW.elements.get("cusp-plot"), "0.0000", `${locale} ${svgW}px clamped full`);
    }
  }

  // 2b. Clamped vs raw Eq. (11) compactness curve SVG path coordinates differ strictly inside (C_L, C_R)
  const parsePolylinePoints = (svgMarkup, className) => {
    const re = new RegExp(`<polyline class="${className}" points="([^"]+)"`);
    const m = re.exec(svgMarkup);
    assert.ok(m, `expected polyline with class "${className}"`);
    return m[1].trim().split(/\s+/).map(pair => {
      const [x, y] = pair.split(",").map(Number);
      return {x, y};
    });
  };
  const globalRawPts = parsePolylinePoints(uiRaw.elements.get("cusp-plot").innerHTML, "curve-eq11");
  const globalClampPts = parsePolylinePoints(uiClamped.elements.get("cusp-plot").innerHTML, "curve-eq11");
  assert.equal(globalRawPts.length, globalClampPts.length);
  const insetRawPts = parsePolylinePoints(uiRaw.elements.get("cusp-plot").innerHTML, "curve-eq11 inset-eq11");
  const insetClampPts = parsePolylinePoints(uiClamped.elements.get("cusp-plot").innerHTML, "curve-eq11 inset-eq11");
  assert.equal(insetRawPts.length, insetClampPts.length);

  // Compute inset x boundaries for (C_L, C_R) at width=440 (left=54, right=422)
  const insetX = c => 54 + ((c - 0.172) / (0.202 - 0.172)) * (440 - 18 - 54);
  const insetLeftX = insetX(B.EQ11_CUSP.cLeft);
  const insetRightX = insetX(B.EQ11_CUSP.cRight);
  const insetFloorY = Number(/<line class="floor inset-floor"[^>]*y1="([^"]+)"/.exec(uiRaw.elements.get("cusp-plot").innerHTML)[1]);
  let interiorDiffs = 0;
  let exteriorMatches = 0;
  for (let i = 0; i < insetRawPts.length; i++) {
    const rp = insetRawPts[i];
    const cp = insetClampPts[i];
    near(rp.x, cp.x, 0.05);
    if (rp.x > insetLeftX + 1.0 && rp.x < insetRightX - 1.0) {
      assert.ok(rp.y > insetFloorY + 0.5, `raw inset point inside (C_L, C_R) must lie below floor (y=${rp.y} vs ${insetFloorY})`);
      near(cp.y, insetFloorY, 0.2);
      assert.ok(rp.y - cp.y > 0.5, "clamped and raw inset curves must differ strictly inside (C_L, C_R)");
      interiorDiffs++;
    } else if (rp.x < insetLeftX - 1.0 || rp.x > insetRightX + 1.0) {
      near(rp.y, cp.y, 0.05);
      exteriorMatches++;
    }
  }
  assert.ok(interiorDiffs >= 20, `expected >=20 distinct interior points, got ${interiorDiffs}`);
  assert.ok(exteriorMatches >= 20, `expected >=20 identical exterior points, got ${exteriorMatches}`);

  // Global curve also differs strictly at the cusp vertex
  const maxGlobalDiff = Math.max(...globalRawPts.map((rp, i) => rp.y - globalClampPts[i].y));
  assert.ok(maxGlobalDiff >= 1.0, `global raw vs clamped curve must differ at cusp (got ${maxGlobalDiff}px)`);

  // Independent numerical SVG-coordinate verification for BOTH full-range and inset Lund25 curves.
  // Plot geometry at width=440: left=54, right=422, global y in [-0.10, 1.75] -> [168, 22], inset y in [-0.025, 0.045] -> [372, 224].
  const globalLundPts = parsePolylinePoints(uiRaw.elements.get("cusp-plot").innerHTML, "curve-lund");
  assert.equal(globalLundPts.length, globalRawPts.length);
  const gLeft = 54, gRight = 422, gTop = 22, gBottom = 168;
  const gSy = y => gBottom - ((y - (-0.10)) / (1.75 - (-0.10))) * (gBottom - gTop);
  for (const pt of globalLundPts) {
    const c1 = 0.05 + ((pt.x - gLeft) / (gRight - gLeft)) * (0.50 - 0.05);
    const expectedY = gSy(INDEPENDENT_MODELS.lund25({C1: c1}));
    near(pt.y, expectedY, 0.25);
  }
  const insetLundPts = parsePolylinePoints(uiRaw.elements.get("cusp-plot").innerHTML, "curve-lund inset-lund");
  const iTop = gBottom + 32 + 24;
  const iBottom = iTop + 148;
  const iSy = y => iBottom - ((Math.min(0.045, Math.max(-0.025, y)) - (-0.025)) / (0.045 - (-0.025))) * (iBottom - iTop);
  for (const pt of insetLundPts) {
    const c1 = 0.172 + ((pt.x - gLeft) / (gRight - gLeft)) * (0.202 - 0.172);
    const expectedY = iSy(INDEPENDENT_MODELS.lund25({C1: c1}));
    near(pt.y, expectedY, 0.25);
  }

  // 2c. Magnified V-cusp inset vertical visibility >= 30px even at 268px mobile SVG width,
  // hollow probe ring never covers cusp, plus legend, clamp-aware <desc> & aria-label, and view toggle.
  const uiMobile = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp", svgWidth: 268});
  const mobileCuspSvg = uiMobile.elements.get("cusp-plot");
  const mobileCuspHtml = mobileCuspSvg.innerHTML;
  const mobileFloorMatch = /<line class="floor inset-floor"[^>]*y1="([^"]+)"/.exec(mobileCuspHtml);
  const mobileVertexMatch = /<circle class="cusp-vertex inset-cusp-vertex" cx="([^"]+)" cy="([^"]+)"/.exec(mobileCuspHtml);
  assert.ok(mobileFloorMatch && mobileVertexMatch, "mobile SVG must render magnified V-cusp inset floor and vertex");
  const mobileCuspDepth = Number(mobileVertexMatch[2]) - Number(mobileFloorMatch[1]);
  assert.ok(mobileCuspDepth >= 30, `expected mobile V-cusp inset depth >= 30px at 268px width, got ${mobileCuspDepth.toFixed(2)}px`);
  assert.ok(mobileCuspHtml.includes('class="probe-ring"'), "probe marker must use hollow probe-ring class");
  assert.ok(mobileCuspHtml.startsWith("<desc>"), "cusp SVG must include accessible <desc>");
  assert.ok(mobileCuspHtml.includes("−0.0177 M☉") && mobileCuspSvg.getAttribute("aria-label").includes("raw"));
  assert.ok(uiMobile.elements.get("cusp-key").innerHTML.includes("Eq. (11) raw"));
  assert.ok(uiMobile.elements.get("cusp-key").innerHTML.includes("Lund25"));

  // Clamped mode updates <desc>, aria-label, and legend cleanly
  uiMobile.elements.get("clamp").checked = true;
  uiMobile.elements.get("clamp").dispatch("change");
  assert.ok(mobileCuspSvg.getAttribute("aria-label").includes("clamped"));
  assert.ok(mobileCuspSvg.innerHTML.includes("clamped flat at 0.0000 M☉"));
  assert.ok(uiMobile.elements.get("cusp-key").innerHTML.includes("Eq. (11) clamped"));

  // Zoom V-cusp view toggle switches to standalone zoomed view with even greater depth (>= 45px at 268px width)
  uiMobile.elements.get("clamp").checked = false;
  uiMobile.elements.get("clamp").dispatch("change");
  uiMobile.cuspViewButtons.find(b => b.dataset.cuspView === "zoom").dispatch("click");
  assert.equal(uiMobile.cuspViewButtons.find(b => b.dataset.cuspView === "zoom").getAttribute("aria-pressed"), "true");
  assert.equal(uiMobile.cuspViewButtons.find(b => b.dataset.cuspView === "full").getAttribute("aria-pressed"), "false");
  const zoomFloor = Number(/<line class="floor inset-floor"[^>]*y1="([^"]+)"/.exec(mobileCuspSvg.innerHTML)[1]);
  const zoomVertex = Number(/<circle class="cusp-vertex inset-cusp-vertex" cx="[^"]+" cy="([^"]+)"/.exec(mobileCuspSvg.innerHTML)[1]);
  assert.ok(zoomVertex - zoomFloor >= 45, `zoomed V-cusp depth at 268px must be >= 45px, got ${(zoomVertex - zoomFloor).toFixed(2)}px`);

  // 3. Single-split comparison table MSE vs MAE columns and paired split-comparison columns (Cal R², Rem R², Cal / Rem Neg.)
  const uiSplitRaw = runUiHarness({lang: "en", initialHash: "#b1/eq-11/split-56-63/raw/cusp"});
  const uiSplitClamped = runUiHarness({lang: "en", initialHash: "#b1/eq-11/split-56-63/clamped/cusp"});
  const uiSplitZh = runUiHarness({lang: "zh", initialHash: "#b1/eq-11/split-56-63/raw/cusp"});
  const extractRowCells = (tbodyHtml, labelPrefix) => {
    for (const m of tbodyHtml.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)) {
      const cells = [...m[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(c => c[1].trim());
      if (cells[0] && cells[0].startsWith(labelPrefix)) return cells;
    }
    throw new Error(`row not found for ${labelPrefix}`);
  };
  // Single-split table columns: [Model, k, MSE, MAE, R², BIC_k, Neg., Table 1 R²]
  const eq11SingleCells = extractRowCells(uiRaw.elements.get("models-body").innerHTML, "Eq. (11) (PySR_Free_Core)");
  const eq11SingleMetrics = B.evaluate("eq-11", "all", false).metrics;
  assert.equal(eq11SingleCells[2], eq11SingleMetrics.mse.toFixed(6), "single-split table MSE column must match metrics.mse");
  assert.equal(eq11SingleCells[3], eq11SingleMetrics.mae.toFixed(6), "single-split table MAE column must match metrics.mae");
  assert.notEqual(eq11SingleCells[2], eq11SingleCells[3], "MSE and MAE columns must stay distinct");
  const enSplitHead = uiSplitRaw.elements.get("models-head").innerHTML;
  assert.ok(enSplitHead.includes("Cal R²") && enSplitHead.includes("Rem R²") && enSplitHead.includes("Cal / Rem Neg."));
  const zhSplitHead = uiSplitZh.elements.get("models-head").innerHTML;
  assert.ok(zhSplitHead.includes("校准 R²") && zhSplitHead.includes("剩余 R²") && zhSplitHead.includes("校准/其余负值"));

  const eq11RawCells = extractRowCells(uiSplitRaw.elements.get("models-body").innerHTML, "Eq. (11) (PySR_Free_Core)");
  const eq11ClampedCells = extractRowCells(uiSplitClamped.elements.get("models-body").innerHTML, "Eq. (11) (PySR_Free_Core)");
  const eq15RawCells = extractRowCells(uiSplitRaw.elements.get("models-body").innerHTML, "Eq. (15) printed");
  // Columns: [Model, k, Cal 56 MSE, Rem 63 MSE, Jump, Cal R², Rem R², Cal / Rem Neg., Table 1 R²]
  const eq11CalR2Expected = B.evaluate("eq-11", "split-56-63", false).calibration.r2.toFixed(4);
  assert.equal(eq11RawCells[5], eq11CalR2Expected, "split table must show calibration R2 in Cal R² column");
  assert.equal(eq11RawCells[6], "−0.0819", "split table must show remaining R2 (−0.0819) in Rem R² column");
  assert.equal(eq11RawCells[7], "8 / 0", "raw 56/63 split table must separate Cal / Rem Neg. as 8 / 0 for Eq. (11)");
  assert.equal(eq11ClampedCells[7], "0 / 0", "clamped 56/63 split table must show 0 / 0 for Eq. (11)");
  assert.equal(eq15RawCells[7], "56 / 63", "raw 56/63 split table must separate Eq. (15) negatives as 56 / 63");
  assert.equal(eq11RawCells[8], "0.5208", "Table 1 R2 column");

  // 4. Complete displayed Eq. (3), Eq. (15), and Eq. (15)+ formula strings, ZH Eq. (15) sign note,
  // and exact physical columns (M1 vs M2, C1, rawPred) in the rendered negative-rows table.
  for (const [id, expectedFormula] of [
    ["eq-3", "M_disk = 0.118824 − 0.142985 · sin(sin(40.896317 · C₁))"],
    ["eq-15", "M_disk = 18170.047 C₁^(6.911347) − 6.031138 e^C₁ − 0.02342195 M₂ − 0.017214041 × 432.73465 − 0.3142357"],
    ["eq-15+", "M_disk = 18170.047 C₁^(6.911347) − 6.031138 e^C₁ − 0.02342195 M₂ + 0.017214041 × 432.73465 − 0.3142357"]
  ]) {
    uiRaw.elements.get("model").value = id;
    uiRaw.elements.get("model").dispatch("change");
    assert.equal(uiRaw.elements.get("formula-text").textContent, expectedFormula);
  }

  // Literal Eq. (15) explanatory text in ZH and EN accurately describes the negative sign & all-119 negative predictions.
  const uiEq15Zh = runUiHarness({lang: "zh", initialHash: "#b1/eq-15/all/raw/cusp"});
  const eq15NoteZh = uiEq15Zh.elements.get("model-note").textContent;
  assert.ok(eq15NoteZh.includes("−0.017214041 × 432.73465"), `ZH eq-15 note missing negative product term: ${eq15NoteZh}`);
  assert.ok(eq15NoteZh.includes("处为负号"), `ZH eq-15 note must state negative sign: ${eq15NoteZh}`);
  assert.ok(eq15NoteZh.includes("全部 119 组预测约 −14.9 M☉"), `ZH eq-15 note must state all-119 negative ~−14.9 M☉: ${eq15NoteZh}`);
  assert.ok(!eq15NoteZh.includes("+0.017214041") && !eq15NoteZh.includes("处为正号"), `ZH eq-15 note must not reverse sign: ${eq15NoteZh}`);

  const uiEq15En = runUiHarness({lang: "en", initialHash: "#b1/eq-15/all/raw/cusp"});
  const eq15NoteEn = uiEq15En.elements.get("model-note").textContent;
  assert.ok(eq15NoteEn.includes("minus sign on −0.017214041 × 432.73465"), `EN eq-15 note missing minus sign: ${eq15NoteEn}`);
  assert.ok(eq15NoteEn.includes("≈ −14.9 M☉ on every row"), `EN eq-15 note missing all-row negative output: ${eq15NoteEn}`);

  // Rendered negative-rows table preserves distinct M1 (col 3) and M2 (col 4) physical columns across unequal-mass rows.
  const uiEq15Uneq = runUiHarness({lang: "en", initialHash: "#b1/eq-15/qlt1/raw/cusp"});
  const eq15UneqNegs = B.evaluate("eq-15", "qlt1", false).metrics.negativeRows;
  assert.equal(eq15UneqNegs.length, 66);
  const renderedNegRows = [...uiEq15Uneq.elements.get("negatives-body").innerHTML.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)]
    .map(m => [...m[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(c => c[1].trim()));
  assert.equal(renderedNegRows.length, 66);
  let distinctMassRowCount = 0;
  for (let i = 0; i < eq15UneqNegs.length; i++) {
    const pt = eq15UneqNegs[i];
    const cells = renderedNegRows[i];
    // Columns: [Simulation, q, C1, M1, M2, lambda_tilde, NR M_disk, Raw pred, Clamped]
    assert.equal(cells.length, 9);
    assert.equal(cells[0], pt.id);
    assert.equal(cells[1], pt.q.toFixed(4));
    assert.equal(cells[2], pt.C1.toFixed(5));
    assert.equal(cells[3], pt.M1.toFixed(3), `row ${pt.id}: M1 column must display M1`);
    assert.equal(cells[4], pt.M2.toFixed(3), `row ${pt.id}: M2 column must display M2`);
    assert.equal(cells[5], pt.lambda_tilde.toFixed(1));
    assert.equal(cells[7], `−${Math.abs(pt.rawPred).toFixed(6)}`);
    assert.equal(cells[8], "0.000000");
    if (pt.M1.toFixed(3) !== pt.M2.toFixed(3)) {
      assert.notEqual(cells[3], cells[4], `row ${pt.id}: unequal M1 and M2 must remain distinct across columns 3 and 4`);
      distinctMassRowCount++;
    }
  }
  assert.ok(distinctMassRowCount >= 60, `expected >= 60 unequal-mass negative rows with distinct M1 != M2, got ${distinctMassRowCount}`);

  // 4b. Extrapolation thresholds at BOTH dataset bounds [DATA_C1_MIN, DATA_C1_MAX] in EN & ZH,
  // Krüger20 vs Lund25 probe values, and displayed raw vs clamped Eq. (11) readout values
  for (const lowC1 of [0.07, 0.10, 0.11, 0.1198]) {
    const uiLowEn = runUiHarness({lang: "en", initialHash: `#b1/eq-11/all/raw/${lowC1}`});
    assert.ok(
      uiLowEn.elements.get("probe-readout").innerHTML.includes("Low-C₁ pole extrapolation (outside Nedora21)"),
      `EN C1=${lowC1} must trigger low-C1 pole extrapolation status`
    );
    const uiLowZh = runUiHarness({lang: "zh", initialHash: `#b1/eq-11/all/raw/${lowC1}`});
    assert.ok(
      uiLowZh.elements.get("probe-readout").innerHTML.includes("低致密极点外推"),
      `ZH C1=${lowC1} must trigger low-C1 pole extrapolation status`
    );
  }
  for (const highC1 of ["0.2051", "0.4", "buchdahl", "schwarzschild"]) {
    const uiHighEn = runUiHarness({lang: "en", initialHash: `#b1/eq-11/all/raw/${highC1}`});
    assert.ok(
      uiHighEn.elements.get("probe-readout").innerHTML.includes("extrapolation (above Nedora21 max 0.205)"),
      `EN C1=${highC1} must trigger high-C1 extrapolation status`
    );
    const uiHighZh = runUiHarness({lang: "zh", initialHash: `#b1/eq-11/all/raw/${highC1}`});
    assert.ok(
      uiHighZh.elements.get("probe-readout").innerHTML.includes("外推（超出 Nedora21 上限 0.205）"),
      `ZH C1=${highC1} must trigger high-C1 extrapolation status`
    );
  }
  for (const inDomainC1 of [String(B.DATA_C1_MIN), "0.12", "0.15", "0.205"]) {
    const uiInEn = runUiHarness({lang: "en", initialHash: `#b1/eq-11/all/raw/${inDomainC1}`});
    const inHtmlEn = uiInEn.elements.get("probe-readout").innerHTML;
    assert.ok(
      !inHtmlEn.toLowerCase().includes("extrapolation"),
      `EN in-domain C1=${inDomainC1} must NOT trigger extrapolation warning (got ${inHtmlEn})`
    );
    const uiInZh = runUiHarness({lang: "zh", initialHash: `#b1/eq-11/all/raw/${inDomainC1}`});
    const inHtmlZh = uiInZh.elements.get("probe-readout").innerHTML;
    assert.ok(
      !inHtmlZh.includes("外推"),
      `ZH in-domain C1=${inDomainC1} must NOT trigger extrapolation warning (got ${inHtmlZh})`
    );
  }
  const uiInDomain = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/0.12"});
  assert.ok(
    uiInDomain.elements.get("probe-readout").innerHTML.includes("Decreasing branch (dM/dC₁ &lt; 0)"),
    "C1=0.12 must be on in-domain decreasing branch, not low-C1 extrapolation"
  );

  // Krüger20 vs Lund25 probe readout values at C1 = 0.15 (distinct non-trivial values)
  const uiProbe15 = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/0.15"});
  const refProbe15 = B.probeCompactness(0.15, false);
  const probe15Html = uiProbe15.elements.get("probe-readout").innerHTML;
  assert.notEqual(refProbe15.lund25.toFixed(6), refProbe15.kruger20At14.toFixed(6));
  assert.ok(probe15Html.includes(`<strong>Lund25:</strong> ${refProbe15.lund25.toFixed(6)} M☉`));
  assert.ok(probe15Html.includes(`<strong>Krüger20 (M₁=1.4):</strong> ${refProbe15.kruger20At14.toFixed(6)} M☉`));

  // Displayed raw vs clamped Eq. (11) readout values at V-cusp
  const rawCuspReadout = uiRaw.elements.get("probe-readout").innerHTML;
  const clampedCuspReadout = uiClamped.elements.get("probe-readout").innerHTML;
  assert.ok(rawCuspReadout.includes("<strong>Eq. (11):</strong> −0.017700 M☉ (raw −0.017700 M☉)"));
  assert.ok(clampedCuspReadout.includes("<strong>Eq. (11):</strong> 0.000000 M☉ (raw −0.017700 M☉)"));

  // Adaptive precision for small nonzero compactness-probe predictions near zero crossings (EN & ZH):
  // never round nonzero predictions to 0.000000 or −0.000000; reserve 0.000000 strictly for exact zero.
  for (const locale of ["en", "zh"]) {
    for (const [token, expectedReadout, expectedTip] of [
      ["0.181525", "2.341e−7", "2.34e−7"],
      ["0.1815251", "−1.076e−7", "−1.08e−7"],
      ["0.1925115", "−1.228e−7", "−1.23e−7"]
    ]) {
      const uiSmallProbe = runUiHarness({lang: locale, initialHash: `#b1/eq-11/all/raw/${token}`});
      const readoutHtml = uiSmallProbe.elements.get("probe-readout").innerHTML;
      const svgEl = uiSmallProbe.elements.get("cusp-plot");
      const svgHtml = svgEl.innerHTML;
      const ariaLbl = svgEl.getAttribute("aria-label") || "";
      assert.ok(readoutHtml.includes(`${expectedReadout} M☉`), `${locale} ${token} readout: ${readoutHtml}`);
      assert.ok(!readoutHtml.includes("0.000000"), `${locale} ${token} readout must not show 0.000000: ${readoutHtml}`);
      assert.ok(!readoutHtml.includes("−0.000000") && !readoutHtml.includes("-0.000000"), `${locale} ${token} readout must not show -0.000000`);
      assert.ok(ariaLbl.includes(`${expectedReadout} M☉`), `${locale} ${token} aria-label: ${ariaLbl}`);
      assert.ok(svgHtml.includes(`${expectedReadout} M☉`), `${locale} ${token} <desc>: ${svgHtml.slice(0, 300)}`);
      assert.ok(svgHtml.includes(`${expectedTip} M☉`), `${locale} ${token} tooltip: ${svgHtml}`);
    }

    // Clamped mode at C1 = 0.1815251 shows exact 0.000000 for clamped Eq. (11) while keeping −1.076e−7 for raw
    const uiSmallClamped = runUiHarness({lang: locale, initialHash: "#b1/eq-11/all/clamped/0.1815251"});
    const clampedHtml = uiSmallClamped.elements.get("probe-readout").innerHTML;
    assert.ok(clampedHtml.includes("0.000000 M☉") && clampedHtml.includes("−1.076e−7 M☉"), `${locale} clamped 0.1815251: ${clampedHtml}`);

    // Exact zero crossings display exact 0.000000 (and never scientific notation or negative zero)
    for (const exactZero of ["zero-lo", "zero-hi"]) {
      const uiExactZero = runUiHarness({lang: locale, initialHash: `#b1/eq-11/all/raw/${exactZero}`});
      const zeroHtml = uiExactZero.elements.get("probe-readout").innerHTML;
      assert.ok(zeroHtml.includes("0.000000 M☉"), `${locale} ${exactZero} must display exact 0.000000: ${zeroHtml}`);
      assert.ok(!zeroHtml.includes("−0.000000") && !zeroHtml.includes("-0.000000"), `${locale} ${exactZero} must not show -0.000000`);
    }
  }

  // 5. Unambiguous probe landmark labels vs nearby non-landmark decimal values (EN & ZH)
  for (const [locale, token, nearToken, expectedLandmark] of [
    ["en", "zero-lo", "0.1815", "C₁ = 1126/6203 ≈ 0.181525 (exact left zero)"],
    ["en", "zero-hi", "0.1925", "C₁ = 1126/5849 ≈ 0.192512 (exact right zero)"],
    ["zh", "zero-lo", "0.1815", "C₁ = 1126/6203 ≈ 0.181525（精确左零点）"]
  ]) {
    const uiLm = runUiHarness({lang: locale, initialHash: `#b1/eq-11/all/raw/${token}`});
    const uiNear = runUiHarness({lang: locale, initialHash: `#b1/eq-11/all/raw/${nearToken}`});
    assert.equal(uiLm.elements.get("probe-c1-value").textContent, expectedLandmark);
    assert.equal(uiNear.elements.get("probe-c1-value").textContent, `C₁ = ${nearToken}`);
  }

  // Adjacent float64 values in UI: non-landmark aria-pressed, lossless display & replay href
  for (const c1 of [
    0.18152506851573455,
    0.18685695320228793,
    0.1868569532032879,
    0.19251154043376228,
    nextAfter(B.EQ11_CUSP.cMin, -1),
    nextAfter(B.EQ11_CUSP.cMin, +1)
  ]) {
    const uiAdj = runUiHarness({lang: "en", initialHash: `#b1/eq-11/all/raw/${String(c1)}`});
    assert.equal(uiAdj.elements.get("probe-c1-value").textContent, `C₁ = ${String(c1)}`);
    assert.equal(uiAdj.elements.get("probe-c1").getAttribute("aria-valuetext"), String(c1));
    assert.ok(uiAdj.elements.get("language").href.endsWith(`/raw/${String(c1)}`), `language href must keep exact ${c1}`);
    for (const btn of uiAdj.landmarkButtons) {
      assert.equal(btn.getAttribute("aria-pressed"), "false", `adjacent ${c1} must not press landmark ${btn.dataset.c1}`);
    }
    assert.ok(!uiAdj.elements.get("probe-readout").innerHTML.includes("undefined"), `adjacent ${c1} must have finite slope`);
  }

  // 6. Headline #stat-r2 vs #stat-mse, paired #rem-stats vs #cal-stats, and #split-summary overlap counts
  const uiHeadline = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp"});
  const eq11AllEval = B.evaluate("eq-11", "all", false);
  assert.equal(uiHeadline.elements.get("stat-mse").textContent, eq11AllEval.metrics.mse.toFixed(6));
  assert.equal(uiHeadline.elements.get("stat-r2").textContent, eq11AllEval.metrics.r2.toFixed(4));
  assert.notEqual(uiHeadline.elements.get("stat-r2").textContent, eq11AllEval.metrics.mse.toFixed(4));

  const eq11SplitEval = B.evaluate("eq-11", "split-56-63", false);
  const calR2Text = eq11SplitEval.calibration.r2.toFixed(4);
  const remR2Text = "−" + Math.abs(eq11SplitEval.remaining.r2).toFixed(4);
  assert.ok(uiSplitRaw.elements.get("cal-stats").textContent.includes(`R² ${calR2Text}`), "cal card must display calMetrics.r2");
  assert.ok(uiSplitRaw.elements.get("rem-stats").textContent.includes(`R² ${remR2Text}`), "rem card must display remMetrics.r2");
  assert.ok(!uiSplitRaw.elements.get("rem-stats").textContent.includes(`R² ${calR2Text}`), "rem card must NOT display calMetrics.r2");

  // Paired #split-summary exact 4-predictor and model-specific overlap counts (EN & ZH)
  for (const [locale, modelId, splitId, pieces] of [
    ["en", "eq-11", "split-56-63", ["0 shared 4-predictor tuples", "4 remaining rows share 2 exact tuples"]],
    ["zh", "eq-11", "split-56-63", ["重合 0 组", "4 组行", "2 组精确输入"]],
    ["en", "eq-12", "split-56-63", ["0 shared 4-predictor tuples", "1 remaining row (ALF2-137137-R2s) shares 1 exact tuple"]],
    ["zh", "eq-12", "split-56-63", ["重合 0 组", "1 组行（ALF2-137137-R2s）", "1 组精确输入"]],
    ["en", "eq-14", "split-56-63", ["0 shared 4-predictor tuples", "0 remaining rows share 0 exact tuples"]],
    ["en", "eq-12", "split-48-71", ["8 Radice(M0) rows share 6 unique 4-predictor", "9 remaining rows share 7 exact tuples"]],
    ["zh", "eq-12", "split-48-71", ["8 组 Radice(M0)", "6 组唯一四变量", "9 组行", "7 组精确输入"]]
  ]) {
    const uiOv = runUiHarness({lang: locale, initialHash: `#b1/${modelId}/${splitId}/raw/cusp`});
    const summary = uiOv.elements.get("split-summary").textContent;
    for (const piece of pieces) {
      assert.ok(summary.includes(piece), `${locale} ${modelId} ${splitId} summary missing "${piece}": ${summary}`);
    }
  }

  // Touch #sim-prev / #sim-next cycling reaches BOTH coincident points SFHo_M140140_LK & SFHo_M146146_LK
  // in #b1/eq-12/all/raw/cusp while keeping exact SVG coordinates unchanged.
  for (const locale of ["en", "zh"]) {
    const uiTouch = runUiHarness({lang: locale, initialHash: "#b1/eq-12/all/raw/cusp", svgWidth: 268});
    const prevBtn = uiTouch.elements.get("sim-prev");
    const nextBtn = uiTouch.elements.get("sim-next");
    const counter = uiTouch.elements.get("sim-counter");
    const readout = uiTouch.elements.get("point-readout");
    assert.match(counter.textContent, /^\d+ \/ 119$/);

    const coords140 = getPointCoordsById(uiTouch.elements.get("scatter-plot").innerHTML, "SFHo_M140140_LK");
    const coords146 = getPointCoordsById(uiTouch.elements.get("scatter-plot").innerHTML, "SFHo_M146146_LK");
    assert.equal(coords140.cx, coords146.cx, `${locale}: SFHo_M140140_LK & SFHo_M146146_LK coincide on x at 268px`);
    assert.equal(coords140.cy, coords146.cy, `${locale}: SFHo_M140140_LK & SFHo_M146146_LK coincide on y at 268px`);

    const seenIds = new Set();
    let idx140Counter = null;
    let idx146Counter = null;
    for (let step = 0; step < 119; step++) {
      const simId = readout.textContent.split(" · ")[0];
      seenIds.add(simId);
      if (simId === "SFHo_M140140_LK") idx140Counter = counter.textContent;
      if (simId === "SFHo_M146146_LK") idx146Counter = counter.textContent;
      nextBtn.dispatch("click");
    }
    assert.equal(seenIds.size, 119, `${locale}: #sim-next must visit all 119 plotted simulations`);
    assert.ok(seenIds.has("SFHo_M140140_LK"), `${locale}: #sim-next must reach SFHo_M140140_LK`);
    assert.ok(seenIds.has("SFHo_M146146_LK"), `${locale}: #sim-next must reach SFHo_M146146_LK`);
    assert.equal(idx140Counter, "2 / 119");
    assert.equal(idx146Counter, "3 / 119");

    // Step until SFHo_M146146_LK, then click #sim-prev to land directly on SFHo_M140140_LK
    let navSteps = 0;
    while (!readout.textContent.startsWith("SFHo_M146146_LK ·")) {
      assert.ok(++navSteps <= B.DATA.length + 5, `${locale}: navigation loop exceeded bound`);
      nextBtn.dispatch("click");
    }
    assert.equal(counter.textContent, "3 / 119");
    prevBtn.dispatch("click");
    assert.ok(readout.textContent.startsWith("SFHo_M140140_LK ·"), `${locale}: #sim-prev from SFHo_M146146_LK must land on SFHo_M140140_LK`);
    assert.equal(counter.textContent, "2 / 119");
  }

  // Scatter plot circles classify calibration vs remaining CSS classes & fill matching inCal
  const dataById = new Map(B.DATA.map(r => [r.id, r]));
  for (const [splitId, isInCal] of [
    ["split-56-63", r => r.group >= 1],
    ["split-48-71", r => r.group === 2]
  ]) {
    const uiScat = runUiHarness({lang: "en", initialHash: `#b1/lund25/${splitId}/raw/cusp`});
    const circles = [...uiScat.elements.get("scatter-plot").innerHTML.matchAll(
      /<circle class="([^"]+)"[^>]*fill="([^"]+)"[^>]*><title>([^|\s]+) \|/g
    )];
    assert.equal(circles.length, 119);
    let calCount = 0;
    let remCount = 0;
    for (const [, clsStr, fill, simId] of circles) {
      const row = dataById.get(simId);
      assert.ok(row, `unknown simId ${simId}`);
      const cls = clsStr.split(/\s+/);
      const inCal = isInCal(row);
      assert.equal(cls.includes("pt-cal"), inCal, `${splitId} ${simId} pt-cal mismatch`);
      assert.equal(cls.includes("pt-rem"), !inCal, `${splitId} ${simId} pt-rem mismatch`);
      if (inCal) {
        assert.equal(fill, "#ffd49e", `${splitId} ${simId} calibration fill`);
        calCount++;
      } else {
        remCount++;
      }
    }
    assert.equal(calCount, splitId === "split-56-63" ? 56 : 48);
    assert.equal(remCount, splitId === "split-56-63" ? 63 : 71);
  }

  // Downloaded JSON contains non-empty valid experiment URL in BOTH EN and ZH matching locale path
  const uiDlEn = runUiHarness({lang: "en", initialHash: "#b1/eq-11/split-56-63/raw/cusp"});
  uiDlEn.elements.get("save-result").dispatch("click");
  const snapEn = JSON.parse(uiDlEn.getLastDownload().body);
  assert.equal(
    snapEn.experiment,
    "https://ephemeral6.github.io/OpenSciLang/bns-disk-cusp.html?lang=en#b1/eq-11/split-56-63/raw/cusp"
  );
  assert.doesNotThrow(() => new URL(snapEn.experiment));

  const uiDlZh = runUiHarness({lang: "zh", initialHash: "#b1/eq-11/split-56-63/raw/cusp"});
  uiDlZh.elements.get("save-result").dispatch("click");
  const snapZh = JSON.parse(uiDlZh.getLastDownload().body);
  assert.equal(
    snapZh.experiment,
    "https://ephemeral6.github.io/OpenSciLang/zh/bns-disk-cusp.html#b1/eq-11/split-56-63/raw/cusp"
  );
  assert.doesNotThrow(() => new URL(snapZh.experiment));

  // Responsive inset SVG title stays concise at 385px SVG width (both EN & ZH) and expands only at >= 520px
  const ui385En = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp", svgWidth: 385});
  const title385En = /<text class="inset-title"[^>]*>([^<]+)<\/text>/.exec(ui385En.elements.get("cusp-plot").innerHTML)[1];
  assert.equal(title385En, "Magnified V-cusp [0.172, 0.202]");
  const ui385Zh = runUiHarness({lang: "zh", initialHash: "#b1/eq-11/all/raw/cusp", svgWidth: 385});
  const title385Zh = /<text class="inset-title"[^>]*>([^<]+)<\/text>/.exec(ui385Zh.elements.get("cusp-plot").innerHTML)[1];
  assert.equal(title385Zh, "V 形尖点放大 [0.172, 0.202]");

  const ui520En = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp", svgWidth: 520});
  const title520En = /<text class="inset-title"[^>]*>([^<]+)<\/text>/.exec(ui520En.elements.get("cusp-plot").innerHTML)[1];
  assert.ok(title520En.includes("M_disk ∈ [−0.025, 0.045]"), `expected expanded inset title at 520px, got ${title520En}`);
});

test("UI controls: model select, split buttons, clamp checkbox, slider handler, arrow keys, hashchange, and /1e-160 fallback", () => {
  // Out-of-domain /1e-160 falls back cleanly to exact cusp before snapshot construction
  const uiBad = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/1e-160"});
  assert.equal(uiBad.elements.get("probe-c1").value, String(B.EQ11_CUSP.cMin));
  assert.equal(uiBad.elements.get("probe-c1").step, "any");
  assert.equal(uiBad.elements.get("probe-c1").getAttribute("aria-valuetext"), "1126/6026 ≈ 0.186857 (exact V-cusp)");
  uiBad.elements.get("save-result").dispatch("click");
  const badSnap = JSON.parse(uiBad.getLastDownload().body);
  assert.equal(badSnap.selection.probe_C1, B.EQ11_CUSP.cMin);

  // Model <select> handler
  const ui = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/0.1868569"});
  assert.equal(ui.elements.get("probe-c1").step, "any");
  assert.equal(ui.elements.get("probe-c1").value, "0.1868569");
  assert.equal(ui.elements.get("probe-c1").getAttribute("aria-valuetext"), "0.1868569");
  assert.equal(ui.elements.get("probe-c1-value").textContent, "C₁ = 0.1868569");
  assert.ok(ui.elements.get("probe-readout").innerHTML.includes("−3.2249"), "0.1868569 must stay on left negative-slope side of cusp");

  const modelEl = ui.elements.get("model");
  modelEl.value = "eq-14";
  modelEl.dispatch("change");
  assert.equal(ui.location.hash, "#b1/eq-14/all/raw/0.1868569");
  assert.ok(ui.elements.get("formula-tag").textContent.includes("PySR_Free_M12"));
  assert.equal(ui.elements.get("stat-neg").textContent, "6");

  // Split buttons handler
  ui.splitButtons.find(b => b.dataset.split === "q1").dispatch("click");
  assert.equal(ui.location.hash, "#b1/eq-14/q1/raw/0.1868569");
  assert.equal(ui.elements.get("split-cards").hidden, true);
  assert.equal(ui.elements.get("scatter-plot").querySelectorAll("circle.pt").length, 53);

  ui.splitButtons.find(b => b.dataset.split === "split-48-71").dispatch("click");
  assert.equal(ui.location.hash, "#b1/eq-14/split-48-71/raw/0.1868569");
  assert.equal(ui.elements.get("split-cards").hidden, false);
  assert.ok(ui.elements.get("split-summary").textContent.includes("6 unique"));

  // Clamp checkbox handler
  const clampEl = ui.elements.get("clamp");
  clampEl.checked = true;
  clampEl.dispatch("change");
  assert.equal(ui.location.hash, "#b1/eq-14/split-48-71/clamped/0.1868569");
  assert.equal(ui.elements.get("stat-neg").textContent, "0 (6 raw)");

  // Slider input + change handler
  const slider = ui.elements.get("probe-c1");
  ui.resetEvaluateCalls();
  slider.value = "0.25";
  slider.dispatch("input");
  slider.dispatch("change");
  assert.equal(ui.getEvaluateCalls(), 0);
  assert.equal(ui.location.hash, "#b1/eq-14/split-48-71/clamped/0.25");
  assert.equal(slider.step, "0.0005");
  assert.equal(slider.getAttribute("aria-valuetext"), "0.2500");
  assert.equal(ui.elements.get("probe-c1-value").textContent, "C₁ = 0.2500");

  // Exact landmark -> arrow key stepping restores step="0.0005" and steps cleanly across cusp
  ui.landmarkButtons.find(b => b.dataset.c1 === "cusp").dispatch("click");
  assert.equal(slider.step, "any");
  slider.dispatch("keydown", {key: "ArrowRight"});
  slider.dispatch("keyup", {key: "ArrowRight"});
  assert.equal(slider.step, "0.0005");
  assert.ok(Number(slider.value) > B.EQ11_CUSP.cMin);
  assert.equal(slider.value, "0.1875");

  ui.landmarkButtons.find(b => b.dataset.c1 === "cusp").dispatch("click");
  slider.dispatch("keydown", {key: "ArrowLeft"});
  slider.dispatch("keyup", {key: "ArrowLeft"});
  assert.equal(slider.step, "0.0005");
  assert.ok(Number(slider.value) < B.EQ11_CUSP.cMin);
  assert.equal(slider.value, "0.1865");

  // hashchange restoration (does not write back to history)
  const writesBefore = ui.historyWrites.length;
  ui.fireHashChange("#b1/lund25/qlt1/raw/buchdahl");
  assert.equal(ui.historyWrites.length, writesBefore, "hashchange restore must not call replaceState");
  assert.equal(ui.elements.get("model").value, "lund25");
  assert.equal(ui.elements.get("clamp").checked, false);
  assert.equal(slider.step, "any");
  assert.equal(slider.getAttribute("aria-valuetext"), "4/9 ≈ 0.444444 (Buchdahl limit)");
  assert.equal(ui.elements.get("scatter-plot").querySelectorAll("circle.pt").length, 66);

  // hashchange with out-of-domain /0.04 falls back cleanly to default cusp
  ui.fireHashChange("#b1/eq-11/all/raw/0.04");
  assert.equal(slider.value, String(B.EQ11_CUSP.cMin));
  assert.equal(slider.getAttribute("aria-valuetext"), "1126/6026 ≈ 0.186857 (exact V-cusp)");
});

test("UI clears stale copy box & feedback on every state change and coalesces rapid slider history writes", async () => {
  // 1. Failing clipboard shows #manual; EVERY state change clears #manual.value, hides #manual, and clears #feedback
  const ui = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp", clipboardShouldFail: true});
  const openManualCopy = async () => {
    ui.elements.get("copy-state").dispatch("click");
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(ui.elements.get("manual").hidden, false);
    assert.ok(ui.elements.get("manual").value.includes("#b1/"));
  };
  const assertCopyCleared = label => {
    assert.equal(ui.elements.get("manual").hidden, true, `${label}: manual textarea must be hidden`);
    assert.equal(ui.elements.get("manual").value, "", `${label}: manual textarea value must be cleared`);
    assert.equal(ui.elements.get("feedback").textContent, "", `${label}: feedback must be cleared`);
  };

  await openManualCopy();
  ui.elements.get("model").value = "eq-3";
  ui.elements.get("model").dispatch("change");
  assertCopyCleared("model select");

  await openManualCopy();
  ui.splitButtons.find(b => b.dataset.split === "q1").dispatch("click");
  assertCopyCleared("split click");

  await openManualCopy();
  ui.elements.get("clamp").checked = true;
  ui.elements.get("clamp").dispatch("change");
  assertCopyCleared("clamp toggle");

  await openManualCopy();
  ui.landmarkButtons.find(b => b.dataset.c1 === "zero-lo").dispatch("click");
  assertCopyCleared("landmark click");

  await openManualCopy();
  ui.elements.get("probe-c1").value = "0.22";
  ui.elements.get("probe-c1").dispatch("input");
  assertCopyCleared("slider input");

  await openManualCopy();
  ui.elements.get("reset").dispatch("click");
  assertCopyCleared("reset click");

  await openManualCopy();
  ui.fireHashChange("#b1/eq-12/all/raw/zero-hi");
  assertCopyCleared("hashchange");

  // 2. Successful clipboard feedback also clears on landmark & slider changes
  const uiOk = runUiHarness({lang: "en", initialHash: "#b1/eq-11/all/raw/cusp", clipboardShouldFail: false});
  uiOk.elements.get("copy-state").dispatch("click");
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(uiOk.elements.get("feedback").textContent, "Experiment link copied.");
  uiOk.landmarkButtons.find(b => b.dataset.c1 === "zero-hi").dispatch("click");
  assert.equal(uiOk.elements.get("feedback").textContent, "");

  // 3. 250 rapid slider inputs coalesce history.replaceState and flush on change / timer / copy / language
  const slider = uiOk.elements.get("probe-c1");
  uiOk.historyWrites.length = 0;
  uiOk.resetEvaluateCalls();
  uiOk.advanceTime(200);
  for (let i = 0; i < 250; i++) {
    const val = (0.10 + i * 0.001).toFixed(4);
    slider.value = val;
    slider.dispatch("input");
  }
  assert.equal(uiOk.getEvaluateCalls(), 0, "250 slider inputs must not recompute full benchmark");
  assert.ok(uiOk.historyWrites.length <= 2, `expected coalesced replaceState (<=2), got ${uiOk.historyWrites.length}`);
  assert.ok(uiOk.elements.get("language").href.endsWith("#b1/eq-11/all/raw/0.349"), "language href must reflect latest slider immediately");

  // Flush via slider change event writes final hash immediately
  slider.dispatch("change");
  assert.equal(uiOk.location.hash, "#b1/eq-11/all/raw/0.349");

  // Flush via timer after 120ms also writes final pending hash
  slider.value = "0.36";
  slider.dispatch("input");
  assert.notEqual(uiOk.location.hash, "#b1/eq-11/all/raw/0.36");
  uiOk.advanceTime(125);
  assert.equal(uiOk.location.hash, "#b1/eq-11/all/raw/0.36");

  // 4. Real web/shared/lang.js + bns-disk-cusp.js stale-hash race test in BOTH EN->ZH and ZH->EN directions
  // right after rapid slider input AND rapid keyboard steps (without change/keyup or timer flush).
  for (const [startLang, expectedPathPrefix] of [
    ["en", "https://ephemeral6.github.io/OpenSciLang/zh/bns-disk-cusp.html"],
    ["zh", "https://ephemeral6.github.io/OpenSciLang/bns-disk-cusp.html?lang=en"]
  ]) {
    // 4a. Rapid slider input -> immediate #language click (even pure click with no pointerdown/mousedown)
    const uiSlide = runUiHarness({lang: startLang, initialHash: "#b1/eq-11/all/raw/0.2"});
    const s = uiSlide.elements.get("probe-c1");
    s.value = "0.201";
    s.dispatch("input");
    s.value = "0.205";
    s.dispatch("input");
    assert.notEqual(uiSlide.location.hash, "#b1/eq-11/all/raw/0.205", `${startLang} hash should still be throttled before click`);
    uiSlide.elements.get("language").dispatch("click");
    assert.equal(
      uiSlide.replacedUrls.at(-1),
      `${expectedPathPrefix}#b1/eq-11/all/raw/0.205`,
      `${startLang} rapid slider -> #language click must navigate via lang.js with latest hash`
    );

    // 4b. Rapid keyboard steps -> immediate #language click (without keyup flush)
    const uiKey = runUiHarness({lang: startLang, initialHash: "#b1/eq-11/all/raw/0.2"});
    const sk = uiKey.elements.get("probe-c1");
    sk.dispatch("keydown", {key: "ArrowRight"});
    sk.dispatch("keydown", {key: "ArrowRight"});
    sk.dispatch("keydown", {key: "ArrowRight"});
    assert.notEqual(uiKey.location.hash, "#b1/eq-11/all/raw/0.2015", `${startLang} keyboard hash should still be throttled before click`);
    uiKey.elements.get("language").dispatch("click");
    assert.equal(
      uiKey.replacedUrls.at(-1),
      `${expectedPathPrefix}#b1/eq-11/all/raw/0.2015`,
      `${startLang} rapid keyboard -> #language click must navigate via lang.js with latest hash`
    );
  }
});

test("EN and ZH pages share every DOM target, accessible scatter attributes, script order, and site discovery entries", () => {
  const uiCode = read("web/experiments/bns-disk-cusp.js");
  const requiredIds = [...new Set([...uiCode.matchAll(/\bget\("([^"]+)"\)/g)].map(m => m[1]))];
  assert.ok(requiredIds.length >= 20);

  for (const [prefix, zh] of [["", false], ["zh/", true]]) {
    const html = read(prefix + "bns-disk-cusp.html");
    const sources = html.match(/<p class="sources">([\s\S]*?)<\/p>/)[1];
    for (const [author, pr, record] of [
      ["Monkeypox966", 318, "bns-disk-eq-3/pyoperon-periodicity-negativity-and-leakage-audit.json"],
      ["GavinNull", 519, "bns-disk-eq-11/bns-six-equation-benchmark.json"]
    ]) {
      assert.ok(sources.includes(`/contributions/${record}"`));
      assert.ok(sources.includes(`/pull/${pr}"`));
      assert.ok(sources.includes(`${author} #${pr}`));
    }
    const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
    assert.equal(new Set(ids).size, ids.length, prefix + "bns-disk-cusp.html duplicate id");
    for (const id of requiredIds) {
      assert.ok(ids.includes(id), `missing id="${id}" in ${prefix}bns-disk-cusp.html`);
    }
    const scatterTag = html.match(/<svg id="scatter-plot"[^>]*>/)[0];
    assert.ok(scatterTag.includes('tabindex="0"'), `${prefix}bns-disk-cusp.html scatter-plot must have single tabindex="0"`);
    assert.ok(!scatterTag.includes('role="img"'), `${prefix}bns-disk-cusp.html interactive scatter-plot must not use role="img"`);
    assert.ok(scatterTag.includes('aria-describedby="point-readout"'));

    // HTML form contracts: #probe-c1 min="0.05" max="0.5", no <output> nested inside <label>,
    // and distinct 10 <option> values including eq-15 and eq-15+
    const probeLabelMatch = html.match(/<label[^>]*for="probe-c1"[^>]*>([\s\S]*?)<\/label>/);
    assert.ok(probeLabelMatch, `${prefix}bns-disk-cusp.html must have <label for="probe-c1">`);
    assert.ok(!probeLabelMatch[1].includes("<output"), `${prefix}bns-disk-cusp.html <label for="probe-c1"> must NOT contain nested <output>`);
    assert.ok(
      /<div class="probe-label-row">[\s\S]*?<label[^>]*for="probe-c1"[\s\S]*?<\/label>[\s\S]*?<output[^>]*for="probe-c1"[^>]*id="probe-c1-value"[^>]*><\/output>[\s\S]*?<\/div>/.test(html),
      `${prefix}bns-disk-cusp.html must place <label> and <output> side-by-side inside .probe-label-row`
    );
    const probeInputTag = html.match(/<input id="probe-c1"[^>]*>/)[0];
    assert.ok(probeInputTag.includes('min="0.05"'), `${prefix}bns-disk-cusp.html #probe-c1 must have min="0.05"`);
    assert.ok(probeInputTag.includes('max="0.5"'), `${prefix}bns-disk-cusp.html #probe-c1 must have max="0.5"`);
    const selectBlock = html.match(/<select id="model">[\s\S]*?<\/select>/)[0];
    const optionValues = [...selectBlock.matchAll(/<option value="([^"]+)"/g)].map(m => m[1]);
    assert.equal(new Set(optionValues).size, optionValues.length, `${prefix}bns-disk-cusp.html <select id="model"> options must be distinct`);
    assert.deepEqual(optionValues, B.MODEL_IDS, `${prefix}bns-disk-cusp.html <select id="model"> must list all 10 distinct MODEL_IDS`);
    assert.ok(optionValues.includes("eq-15") && optionValues.includes("eq-15+"));

    const scripts = [...html.matchAll(/<script defer src="\.{1,2}\/([^"]+)"/g)].map(m => m[1]);
    assert.deepEqual(scripts, [
      "web/shared/lang.js",
      "web/experiments/bns-disk-cusp-model.js",
      "web/experiments/bns-disk-cusp.js"
    ]);
    assert.equal(/[\u4e00-\u9fff]/.test(html.match(/<title[^>]*>([^<]+)<\/title>/)[1]), zh);
    assert.ok(html.includes("LS220_M171171_LK"), `${prefix}bns-disk-cusp.html must use exact ID LS220_M171171_LK`);
    assert.ok(html.includes("ALF2-137137-R2s") && html.includes("G2.640_P34.5_1.000"), `${prefix}bns-disk-cusp.html must cite ALF2-137137-R2s / G2.640_P34.5_1.000 overlap`);
    const allBtnMatch = html.match(/<button[^>]*data-split="all"[^>]*>([^<]+)<\/button>/);
    assert.ok(allBtnMatch && allBtnMatch[1].includes("119"), `${prefix}bns-disk-cusp.html all-split button must report 119`);
    if (zh) {
      assert.ok(html.includes("119 组数值相对论模拟") && html.includes("119 组 Nedora21"), "zh/bns-disk-cusp.html must report exact 119 full-set count");
      assert.ok(
        html.includes("−0.017214041 × 432.73465 项取负号") && html.includes("全部 119 组预测值约为 −14.9 M☉"),
        "zh/bns-disk-cusp.html must accurately describe printed Eq. (15) negative sign and all-119 negative output"
      );
    }
    const negTableBlock = html.match(/<details id="details-negatives">[\s\S]*?<thead>([\s\S]*?)<\/thead>/);
    assert.ok(negTableBlock, `${prefix}bns-disk-cusp.html must include #details-negatives table headers`);
    const negHeaders = [...negTableBlock[1].matchAll(/<th[^>]*>([\s\S]*?)<\/th>/g)].map(m => m[1].trim());
    assert.deepEqual(negHeaders.slice(1, 6), ["q", "C₁", "M₁", "M₂", "Λ̃"], `${prefix}bns-disk-cusp.html negative table physical column headers`);
    const prevBtnTag = html.match(/<button[^>]*id="sim-prev"[^>]*>/);
    const nextBtnTag = html.match(/<button[^>]*id="sim-next"[^>]*>/);
    assert.ok(prevBtnTag && !/\bhidden\b/.test(prevBtnTag[0]), `${prefix}bns-disk-cusp.html #sim-prev must be visible`);
    assert.ok(nextBtnTag && !/\bhidden\b/.test(nextBtnTag[0]), `${prefix}bns-disk-cusp.html #sim-next must be visible`);
    assert.ok(read(prefix + "index.html").includes('href="./bns-disk-cusp.html"'));
    assert.ok(read(prefix + "feed.xml").includes("OpenSciLang/" + prefix + "bns-disk-cusp.html"));
  }
  const css = read("web/experiments/bns-disk-cusp.css");
  assert.match(css, /\.table-scroll\s*\{[^}]*overflow-x\s*:\s*auto/i, "bns-disk-cusp.css must keep overflow-x: auto on .table-scroll");
  assert.match(css, /#scatter-plot,#cusp-plot[^{]*\{[^}]*(?:^|[;{]\s*)width\s*:\s*100%(?:\s*[;}])/i, "bns-disk-cusp.css must keep width: 100% on chart SVGs");
  assert.match(css, /#scatter-plot,#cusp-plot[^{]*\{[^}]*(?:^|[;{]\s*)max-width\s*:\s*100%(?:\s*[;}])/i, "bns-disk-cusp.css must keep max-width: 100% on chart SVGs");
  assert.match(css, /#scatter-plot,#cusp-plot[^{]*\{[^}]*overflow\s*:\s*hidden/i, "bns-disk-cusp.css must set overflow: hidden on chart SVGs");
  assert.match(css, /#cusp-plot\s+\.probe-ring\s*\{[^}]*fill\s*:\s*none/i, "bns-disk-cusp.css probe-ring must be hollow (fill: none)");
  assert.match(css, /\.sim-nav\s+button\s*\{[^}]*min-height\s*:\s*40px/i, "bns-disk-cusp.css .sim-nav button must have min-height: 40px");
  const cuspBtnMinHeights = [...css.matchAll(/\.cusp-view-toggle\s+button\s*\{[^}]*min-height\s*:\s*(\d+(?:\.\d+)?)px/gi)].map(m => Number(m[1]));
  assert.ok(cuspBtnMinHeights.length >= 1, "bns-disk-cusp.css must define min-height on .cusp-view-toggle button");
  for (const h of cuspBtnMinHeights) {
    assert.ok(h >= 40, `bns-disk-cusp.css .cusp-view-toggle button min-height must be >= 40px (got ${h}px)`);
  }
  // Mobile simulation navigation must never be hidden in base or @media(max-width:520px) rules
  assert.doesNotMatch(
    css,
    /(?:\.sim-nav(?:-row|\s+button)?|#sim-(?:prev|next))[^{]*\{[^}]*(?:display\s*:\s*none|visibility\s*:\s*hidden)/i,
    "bns-disk-cusp.css must never hide simulation navigation controls"
  );
  const mobileBlock = css.match(/@media\s*\(max-width\s*:\s*520px\)\s*\{([\s\S]*?)\n\}/);
  assert.ok(mobileBlock, "bns-disk-cusp.css must define @media(max-width:520px) mobile rules");
  assert.match(mobileBlock[1], /\.sim-nav\s*\{[^}]*display\s*:\s*(?:grid|inline-flex|flex)/i, "mobile CSS must keep .sim-nav visibly laid out");
  assert.ok(read("sitemap.xml").includes("https://ephemeral6.github.io/OpenSciLang/bns-disk-cusp.html"));
  assert.ok(read("sitemap.xml").includes("https://ephemeral6.github.io/OpenSciLang/zh/bns-disk-cusp.html"));
});
