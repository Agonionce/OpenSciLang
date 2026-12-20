"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {pair, design, direction} = require("../web/experiments/tides-model.js");

function close(x, y, tolerance = 1e-12) {
  assert.ok(Math.abs(x - y) <= tolerance, x + " vs " + y);
}

test("the printed periods alias exactly every half day, even across repeated blocks", () => {
  for (const angle of [-35, 0, 12.75, 60, 180, 408.5]) {
    for (let n = -414; n <= 414; n++) {
      const {fast, slow} = pair(12 * n, angle);
      assert.equal(fast, slow);
      close(fast, 25 + 0.1 * Math.cos(Math.PI * (n / 0.5175 + angle / 180)));
    }
    for (const hour of [-2.75, 0, 2, 8.125, 4598.5]) {
      const {fast, slow} = pair(hour, angle);
      const turns = hour / 24, phase = angle * Math.PI / 180;
      close(fast, 25 + 0.1 * Math.cos(2 * Math.PI * turns / 0.5175 + phase));
      close(slow, 25 + 0.1 * Math.cos(2 * Math.PI * turns * (2 - 1 / 0.5175) - phase));
      const repeated = pair(hour + 24 * 207, angle + 360);
      close(repeated.fast, fast, 1e-13);
      close(repeated.slow, slow, 1e-13);
    }
  }
  const first = pair(2, 60);
  close(first.fast - first.slow, -0.09993730437392538);
  assert.deepEqual(pair(414, 60), {fast: 24.9, slow: 25.1});
  for (const value of Object.values(pair(Number.MAX_VALUE, -Number.MAX_VALUE)))
    assert.ok(value >= 24.9 && value <= 25.1);
});

test("a centered 24-hour mean changes the signed gains of the equal-amplitude signals", () => {
  // Integrate the two curves with Simpson weights, independently of the analytic sinc response.
  const steps = 2048;
  let fast = 0, slow = 0;
  for (let i = 0; i <= steps; i++) {
    const sample = pair(24 * i / steps - 12, 0);
    const weight = i === 0 || i === steps ? 1 : i % 2 ? 4 : 2;
    fast += weight * (sample.fast - 25);
    slow += weight * (sample.slow - 25);
  }
  close(fast / (3 * steps), -0.003473724466447412);
  close(slow / (3 * steps), 0.0992492704699259);
  close(fast / slow, -14 / 400, 1e-10);
});

// Rows of M map (cos φ, sin φ) to the two temperature differences in K.
function row(hour) {
  const fast = 2 * Math.PI * hour / (24 * 0.5175), slow = Math.PI * hour / 6 - fast;
  return [0.1 * (Math.cos(fast) - Math.cos(slow)), -0.1 * (Math.sin(fast) + Math.sin(slow))];
}

function difference(hour, phase) {
  const {fast, slow} = pair(hour, phase);
  return Math.abs(fast - slow);
}

test("all one-point and two-point schedules attain the independent worst-case bound", () => {
  for (let i = 1; i < 24; i++) {
    const single = design(i, null);
    assert.equal(single.guaranteed, false);
    assert.equal(single.gap, 0);
    assert.ok(single.phase >= 0 && single.phase < 180);
    close(difference(i, single.phase), 0);
    for (let j = 1; j < 24; j++) {
      const result = design(i, j);
      assert.deepEqual(result, design(j, i));
      const {guaranteed, gap, phase} = result;
      assert.equal(guaranteed, i !== 12 && j !== 12 && i !== j);
      assert.ok(phase >= 0 && phase < 180);
      close(difference(i, phase), gap);
      close(difference(j, phase), gap);
      if (!guaranteed) {
        assert.equal(gap, 0);
        continue;
      }
      // The reciprocal minimum is max ||M⁻¹ y||₂ over the four corners of the unit square.
      const [a,b] = row(i), [c,d] = row(j);
      const bound = Math.abs(a*d - b*c) / Math.max(Math.hypot(a+c, b+d), Math.hypot(a-c, b-d));
      assert.ok(gap > 0);
      close(gap, bound);
    }
  }
  close(design(3, 9).gap, 0.09454957927355603);
  close(design(8, 15).gap, 0.10186409871336426);
});

test("slider phases reproduce the standalone task on its third day", () => {
  const shift = 28 * 360 / 207;
  for (let hour = 1; hour < 24; hour++) {
    for (const local of [0, 60, design(hour, null).phase, design(hour, 9).phase]) {
      const graph = pair(hour, local);
      const task = pair(48 + hour, local + shift);
      close(graph.fast, task.fast);
      close(graph.slow, task.slow);
    }
  }
});

test("changing direction alone reverses which difference-frequency amplitude is larger", () => {
  assert.deepEqual(direction(0), {mf: 0.060, msf: 0.0525});
  assert.deepEqual(direction(90), {mf: 0, msf: 0.0525});
  const crossing = Math.acos(7/8) * 180 / Math.PI;
  close(direction(crossing).mf, direction(crossing).msf);
  assert.ok(direction(crossing - 0.001).mf > 0.0525);
  assert.ok(direction(crossing + 0.001).mf < 0.0525);
  close(direction(60).mf, 0.030);
  // Five decimal places preserve the ordering on the whole-degree slider, including 29°.
  for (let theta = 0; theta <= 90; theta++) {
    const {mf, msf} = direction(theta);
    assert.equal(Math.sign(Number(mf.toFixed(5)) - Number(msf.toFixed(5))), Math.sign(mf - msf));
  }
});

test("reject invalid numbers, coercion, invalid hour schedules and invalid directions", () => {
  for (const x of [undefined, null, true, false, NaN, Infinity, -Infinity, "3", [1], {}, 1n]) {
    assert.throws(() => pair(x, 60), RangeError);
    assert.throws(() => pair(0, x), RangeError);
    assert.throws(() => design(x, 1), RangeError);
    if (x !== null) assert.throws(() => design(1, x), RangeError);
    assert.throws(() => direction(x), RangeError);
  }
  for (const bad of [-1, 0, 1.5, 24, 25]) {
    assert.throws(() => design(bad, null), RangeError);
    assert.throws(() => design(2, bad), RangeError);
  }
  for (const bad of [-0.001, 90.001]) assert.throws(() => direction(bad), RangeError);
});
