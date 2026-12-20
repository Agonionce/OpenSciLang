"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {testLoss, orbitScale} = require("../web/reports/paper-checks.js");

test("a synthetic cross-entropy control can display 0.03 at 99.02% accuracy", () => {
  const hits = [];
  for (let n = 900; n <= 999; ++n) {
    const loss = testLoss(n);
    const reference = -0.9902 * Math.log(n / 1000) - 0.0098 * Math.log(0.4);
    assert.ok(Math.abs(loss - reference) < 1e-14);
    if (loss.toFixed(2) === "0.03") hits.push(n);
  }
  assert.deepEqual(hits,[975,976,977,978,979,980,981,982,983]);
  assert.equal(testLoss(979).toFixed(7), "0.0299953");
  const figure9 = -(297062 * Math.log(0.979) + 2938 * Math.log(0.4)) / 300000;
  assert.equal(figure9.toFixed(2), "0.03");
  assert.equal((150227 / 300000 * Math.log(27/4)).toFixed(6), "0.956216");
  for (const input of [899, 979.5, 1000, NaN]) assert.throws(() => testLoss(input), RangeError);
});

test("literal coefficient, circular motion and rounding witness for Table 1", () => {
  const printed = 4 * Math.PI, circular = 4 * Math.PI ** 2;
  const hits = [];
  for (let n = 3206; n <= 3214; ++n) {
    const m = n/1000;
    assert.equal(m.toFixed(2), "3.21");
    const a = orbitScale(m, printed), b = orbitScale(m, circular);
    assert.ok(Math.abs(a / b - Math.cbrt(Math.PI)) < 1e-12);
    assert.ok(a > 39.45 && a < 39.93);
    if (b.toFixed(2) === "27.09") hits.push(n);
  }
  assert.deepEqual(hits, [3206,3207,3208]);
  assert.equal(orbitScale(3.207, circular).toFixed(5), "27.08948");
  assert.equal(orbitScale(3.205, printed, 9.115, 1.005).toFixed(5), "39.45501");
  assert.equal(orbitScale(3.215, printed, 9.125, 0.995).toFixed(5), "39.92212");
  const hours = c => 24 * 9.12 / Math.PI * Math.asin(1.03 / orbitScale(3.21, c));
  assert.equal(hours(printed).toFixed(2), "1.81");
  assert.equal(hours(circular).toFixed(2), "2.65");
});

test("both languages link the first answers after the guided check", () => {
  const read = file => fs.readFileSync(path.join(__dirname,"..",file), "utf8");
  for (const prefix of ["","zh/"]) {
    const paper = read(prefix + "metrics.html");
    assert.ok(read(prefix + "index.html").includes("metrics.html#independent"));
    for (const [,id] of read("web/reports/paper-checks.js").matchAll(/(?:get|show)\("([^"]+)"/g))
      assert.ok(paper.includes('id="' + id + '"'), id);
    for (const doc of ["en","zh","README"]) {
      const url = "audits/transit-metrics/first-answers/" + doc + ".md";
      assert.ok(paper.includes(url) && read(url).includes("10.3390/axioms12040348"));
    }
  }
});
