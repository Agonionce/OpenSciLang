"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {grade, evaluate} = require("../web/research/rules.js");

test("X024: only the midpoint hides the lost variable at total 1/2", () => {
  for (let k = 0; k <= 256; k++) {
    const correct = (k / 256) * 0.5;
    assert.equal(evaluate("x024",[k]).expected / 512, correct);
    assert.equal(grade("x024",[k],false), correct !== 0.25);
    assert.equal(grade("x024",[k],true), false);
  }
});

for (const [id, budget, limit, count] of [["velocity",1000,66,8],["threshold",256,257,0]]) {
  test(id + ": check every pair against both original formulas", () => {
    let mismatches = 0;
    for (let p = 0; p < 256; ++p) {
      for (let q = 0; q < 256; ++q) {
        // G = (p + q)/256, E = (p + q) * 256 / (65536 + pq).
        // Put G and E over a common denominator before subtracting.
        const G = (p + q) * (65536 + p * q);
        const E = (p + q) * 65536;
        const allowed = budget * Math.abs(G - E) <= E;
        const differs = allowed !== (p * q <= limit);
        assert.equal(grade(id,[p,q],false), differs);
        if (differs) mismatches++;
      }
    }
    assert.equal(mismatches, count);
    assert.equal(grade(id,[0,0],true), mismatches === 0);
  });
}

test("grading rejects invalid coordinates and unknown questions", () => {
  for (const values of [[1.5,2],[NaN,0],[0,-1],[1,256],["1",2],[1],Array(2)]) {
    assert.throws(() => grade("velocity",values,false), RangeError);
  }
  assert.throws(() => grade("x024",[257],false), RangeError);
  assert.throws(() => grade("missing",[1],true), RangeError);
});
