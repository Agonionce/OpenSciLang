"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {model, modulus, aluminium, plateScan} = require("../web/experiments/rods-model.js");

test("different moduli give the same first torsional frequency across the slider", () => {
  assert.equal(model(2500), 25);
  assert.equal(model(5000), 50);
  for (let rho = 1000; rho <= 12000; rho += 100) {
    // Independent forward check from §2.1, with L = 1 m and R = 1.
    const shearPa = model(rho) * 1e9 / (2 * (1 + 0.25));
    assert.equal(Math.sqrt(shearPa / rho) / 2, 1000);
  }
});

test("the slider enforces its grid independently of the general formula", () => {
  for (const rho of [900, 1001, 2550, 2500.1, 12100, NaN, Infinity, null, "2500"]) {
    assert.throws(() => model(rho), RangeError);
  }
  assert.equal(modulus(2550, 1, 1000, 0), 20.4);
});

test("method 1 using the printed steel and aluminium values from tables 7 and 8", () => {
  assert.ok(Math.abs(modulus(8143.13, 0.2794, 5686.97, 0.332) - 219.078751860358) < 1e-10);
  assert.ok(Math.abs(aluminium(0.434) - 75.096849542092) < 1e-10);
  // Rounding ν to three decimals can account for the gap to the printed E.
  assert.ok(aluminium(0.4335) < 75.12 && aluminium(0.4345) > 75.12);
});

test("SH1 cutoff is reachable throughout the closed rod sensitivity interval", () => {
  // Same nondispersive material: 2 L f_T = 2 d f_cutoff, d is total plate thickness.
  // Lengths in micrometres and Table 8 frequencies in centihertz give 0.0001 Hz ticks.
  const [low, center, high] = [208257, 208302, 208347].map(f => 736600 * f * 100 / 4000);
  const e = "evanescent", c = "cutoff", p = "propagating";
  for (const [ticks, nominal, possible] of [
    [3834500000, e, [e]],
    [low - 1, e, [e]],
    [low, e, [e, c]],
    [low + 1, e, [e, c, p]],
    [center - 1, e, [e, c, p]],
    [center, c, [e, c, p]],
    [center + 1, p, [e, c, p]],
    [3835940000, p, [e, c, p]], // Rounding the nominal speed to 3069 m/s reverses this.
    [high - 1, p, [e, c, p]],
    [high, p, [c, p]],
    [high + 1, p, [p]],
    [3837300000, p, [p]],
  ]) {
    assert.deepEqual(plateScan(ticks), {low, center, high, nominal, possible}, String(ticks));
  }
});

test("plate scan rejects out-of-range, fractional and coerced ticks", () => {
  for (const ticks of [3834499999, 3837300001, 383594, 3835940000.5, 2 ** 53,
                       NaN, Infinity, undefined, null, true, "3835940000", 3835940000n]) {
    assert.throws(() => plateScan(ticks), {name: /^(RangeError|TypeError)$/});
  }
});

test("missing, nonphysical or nonnumeric measurements cannot produce a modulus", () => {
  for (let i = 0; i < 3; i++) {
    for (const value of [undefined, null, "1", NaN, Infinity, 0, -1]) {
      const inputs = [2500, 1, 1000, 0.25];
      inputs[i] = value;
      assert.throws(() => modulus(...inputs), RangeError);
    }
  }
  for (const nu of [undefined, null, "0.25", NaN, Infinity, -0.1, 0.5, 1]) {
    assert.throws(() => aluminium(nu), RangeError);
  }
  assert.throws(() => modulus(1, 1e-200, 1, 0), RangeError);
  assert.throws(() => modulus(1, 1, 1e200, 0), RangeError);
});
