"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const {models, reference, judge, curve, plotted, observed} = require("../web/experiments/sparc-rar-model.js");

const slope = (y, x) => Math.log(y(x * 1.001) / y(x / 1.001)) / Math.log(1.001 ** 2);
const near = (a, b, tol, note) => assert.ok(Math.abs(a - b) <= tol, `${note}: ${a} vs ${b}`);

test("stated limits match the formulas far outside the data", () => {
  assert.equal(models.length, 10);
  models.forEach(({y, low, high}, i) => {
    near(slope(y, 1e-12), low, 1e-3, `formula ${i + 1} low slope`);
    if (high.slope === Infinity) {
      const [a, b, c] = [1e4, 1e5, 1e6].map(x => slope(y, x));
      assert.ok(1 < a && a < b && b < c, `formula ${i + 1} keeps steepening`);
    } else {
      near(slope(y, 1e12), high.slope, 3e-3, `formula ${i + 1} high slope`);
      near(y(1e16) / 1e16 ** high.slope / high.factor, 1, 1e-3, `formula ${i + 1} coefficient`);
    }
  });
  near(slope(reference, 1e-12), .5, 1e-3, "reference low slope");
  near(reference(1e4) / 1e4, 1, 1e-9, "reference high end");
});

test("only 7 and 10 pass both ends within 0.05, none with slope exactly 1/2", () => {
  const passing = (end, exact) => models.flatMap((m, i) => judge(m, exact)[end] ? [i + 1] : []);
  assert.deepEqual(passing("low", false), [6, 7, 9, 10]);
  assert.deepEqual(passing("low", true), [6]);
  assert.deepEqual(passing("high", false), [2, 4, 7, 10]);
});

test("cusps of formulas 1 to 6 lie in the data, as the paper reports", () => {
  models.forEach(({y, cusp, pole}, i) => {
    if (i < 6) assert.ok(observed[0] < cusp && cusp < observed[1]);
    if (cusp) assert.ok(slope(y, cusp * .999) < slope(y, cusp * 1.001) - .5, `formula ${i + 1} turns at its cusp`);
    if (pole) assert.ok(y(pole * 1.0001) > 1e6 && y(pole * .9999) > 1e6);
  });
});

test("every plotted point is finite and positive", () => {
  for (const m of [...models, {y:reference}])
    for (const [x, y] of curve(m.y, plotted, m.cusp)) assert.ok(y > 0 && Number.isFinite(y), `y(${x}) = ${y}`);
});

test("both pages print the parameters used by the model", () => {
  for (const file of ["sparc-rar.html", "zh/sparc-rar.html"]) {
    const html = fs.readFileSync(path.join(__dirname, "..", file), "utf8");
    models.forEach(({theta}, i) => {
      const formula = new RegExp(`id="f${i + 1}">(.*?)</button>`).exec(html)[1];
      for (const value of theta) assert.match(formula, new RegExp(`(^|[^\\d.])${Math.abs(value)}`));
    });
  }
});
