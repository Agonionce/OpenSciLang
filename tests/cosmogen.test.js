"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {A_MIN, A_MAX, models, branches} = require("../web/experiments/cosmogen-model.js");

const near = (actual, expected, tolerance) =>
  assert.ok(Math.abs(actual - expected) <= tolerance, `${actual} is not within ${tolerance} of ${expected}`);

test("the 20 constants match Table 2 of arXiv:2509.15453v2 and every curve is 1 today", () => {
  assert.deepEqual(models.map(m => m.log10D), [
    -0.130, 0.088, 0.099, -0.117, -0.351, -0.184, -0.102, -0.875, -0.330, 0.172,
    -0.122, -0.010, -0.306, 0.259, -0.075, 0.175, -0.006, 0.068, 0.150, 0.053]);
  for (const m of models) assert.equal(m.density(1), 1);
});

test("only rank 20 has poles, where a^(a-1) = D²", () => {
  assert.deepEqual(models.filter(m => m.poles.length).map(m => m.rank), [20]);
  const {D, poles} = models[19];
  assert.equal(poles.length, 2);
  for (const a of poles) near((a - 1) * Math.log(a), 2 * Math.log(D), 1e-12);
  near(poles[0], 0.568211, 1e-6);
  near(poles[1], 1.553816, 1e-6);
});

test("the denominators of the other 19 keep their sign far beyond the chart", () => {
  for (const m of models.slice(0, 19)) {
    for (let a = 1; a < 100; a *= 1.001) assert.ok(m.inverse(a) > 0, `rank ${m.rank} at a = ${a}`);
  }
});

test("published equivalences hold: 8, 10, 16 and 2, 20 share a shape", () => {
  // f / (coefficient of the log or tower term) = k a - ln a, or a^a - k a.
  const a = 2.3;
  for (const [rank, k] of [[8, D => 1 / D], [10, D => D ** 3], [16, D => D * D]]) {
    const m = models[rank - 1];
    near(m.inverse(a), a - Math.log(a) / k(m.D), 1e-12);
  }
  for (const [rank, k] of [[2, D => 1 / D], [20, D => D * D]]) {
    const m = models[rank - 1];
    near(m.inverse(a), (a ** a - k(m.D) * a) / (1 - k(m.D)), 1e-11);
  }
});

test("drawn branches cover the range and run off the chart with the right sign at each pole", () => {
  for (const m of models) {
    const parts = branches(m);
    assert.equal(parts[0][0][0], A_MIN);
    assert.equal(parts.at(-1).at(-1)[0], A_MAX);
    assert.equal(parts.length, m.poles.length + 1);
  }
  const [past, today, later] = branches(models[19]);
  assert.ok(past.every(([, r]) => r < 0) && past.at(-1)[1] < -1e3);
  assert.ok(today.every(([, r]) => r > 0) && today[0][1] > 1e3 && today.at(-1)[1] > 1e3);
  assert.ok(later.every(([, r]) => r < 0) && later[0][1] < -1e3);
  assert.ok(branches(models[0])[0].every(([, r]) => r > 0 && r < 1.02));
});
