"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const BNS = require("../web/experiments/bns-model.js");

function rows() {
  const page = fs.readFileSync(require.resolve("../bns-disk.html"), "utf8");
  return JSON.parse(page.match(/<script id="bns-rows" type="application\/json">([^<]+)<\/script>/)[1]);
}

test("both printed equations keep the negative predictions visible across treatments", () => {
  const data = rows();
  for (const [eq, indices, scores] of [
    [3, [70,77,79,81,82,84,86], ["0.002698 0.611885", "0.002697 0.611964", "0.002697 0.611937"]],
    [11, [70,76,82,84,86,87,88,90], ["0.003340 0.519428", "0.003331 0.520816", "0.003331 0.520767"]]
  ]) {
    for (const [i, mode] of ["raw", "abs", "clamp0"].entries()) {
      const [all, equal, unequal] = ["all", "equal", "unequal"].map(g => BNS.evaluate(data,eq,mode,g));
      assert.deepEqual([all.n, equal.n, unequal.n], [119, 53, 66]);
      assert.equal(all.mse.toFixed(6) + " " + all.r2.toFixed(6), scores[i]);
      assert.deepEqual([all.negative, all.equalNegative, equal.negative, unequal.negative],
        [indices.length, indices.length, indices.length, 0]);
      assert.deepEqual(equal.points.filter(p => p.raw < 0).map(p => p.index), indices);
      assert.deepEqual(equal.points, all.points.filter(p => p.q === 1));
      assert.deepEqual(unequal.points, all.points.filter(p => p.q < 1));
      assert.ok(Math.abs(all.mse*119 - equal.mse*53 - unequal.mse*66) < 1e-14);
      for (const {index, c, y, raw, pred} of all.points) {
        assert.equal(c, Number(data[index-1][0]));
        assert.equal(y, Number(data[index-1][3]));
        assert.equal(pred, mode === "raw" ? raw : mode === "abs" ? Math.abs(raw) : Math.max(0,raw));
      }
    }
  }
});

test("Table 1 and the common 119 targets constrain the two intervals independently of predictions", () => {
  const data = rows();
  const a = BNS.intervals(data,3), b = BNS.intervals(data,11);
  assert.deepEqual([a.reportedMSE, a.reportedR2, a.gap, a.overlap], [0.002697,0.611964,0,true]);
  assert.deepEqual([b.reportedMSE, b.reportedR2, b.overlap], [0.003340,0.520834,false]);
  assert.deepEqual(a.mse, [0.0026965,0.0026975]);
  assert.deepEqual(b.mse, [0.0033395,0.0033405]);
  assert.ok(a.mse[0] < a.fromR2[0] && a.fromR2[1] < a.mse[1]);
  assert.deepEqual(b.fromR2.map(x => x.toFixed(12)), ["0.003330408929", "0.003330415879"]);
  assert.ok(Math.abs(b.gap - 9.084120789613862e-6) < 1e-19);
  assert.deepEqual(BNS.intervals(data.map(r => ["0.15", ...r.slice(1)]),11), b);
});

// With 118 zero targets and one value x, Var(y) = 118 x² / 119².
const synthetic = x => Array.from({length:119}, (_,i) => ["0.18","1","1",i ? "0" : x]);

test("both ends of the six-place overlap survive decimal inputs indistinguishable as doubles", () => {
  for (const [a,b,inside] of [
    ["0.91454158466244113578", "0.91454158466244113579", false],
    ["0.91467945678334939713", "0.91467945678334939714", true]
  ]) {
    assert.equal(Number(a), Number(b));
    const left = BNS.intervals(synthetic(a),11), right = BNS.intervals(synthetic(b),11);
    assert.deepEqual([left.overlap, right.overlap], [inside, !inside]);
    assert.deepEqual([left.gap > 0, right.gap > 0], [!inside, inside]);
  }
});

test("browser uses the same kernel and gets both Eq. 11 root signs right", () => {
  const window = {};
  vm.runInNewContext(fs.readFileSync(require.resolve("../web/experiments/bns-model.js"),"utf8"), {window});
  const data = synthetic("0.15");
  // Neighbours of 1126/6203 and 1126/5849, respectively.
  ["0.18152506851523456392", "0.18152506851523456393",
    "0.19251154043426226705", "0.19251154043426226706"].forEach((c,i) => { data[i][0] = c; });
  const result = window.BNS.evaluate(data,11,"raw","all");
  assert.deepEqual(Array.from(result.points.slice(0,4), p => Math.sign(p.raw)), [1,-1,-1,1]);
  assert.equal(result.negative, 2);
});

test("reject incomplete data, invalid conventions and undefined R²", () => {
  const data = synthetic("0.1");
  for (const args of [[12,"raw","all"], ["11","raw","all"], [3,"clip","all"],
    [3,"raw","other"], [11,"raw","unequal"]]) {
    assert.throws(() => BNS.evaluate(data,...args), RangeError);
  }
  const badRows = [
    ["0","1","1","0"], ["0.2","2","1","0"], ["0.2","0","1","0"],
    ["0.2","1","1"]
  ];
  for (const y of [-1, 0.2, "", "1e-4", "NaN", "-0.1", "0." + "1".repeat(21)]) {
    badRows.push(["0.2","1","1",y]);
  }
  const invalid = [null, [], data.slice(1), synthetic("0"), ...badRows.map(row => [row,...data.slice(1)])];
  for (const bad of invalid) {
    assert.throws(() => BNS.evaluate(bad,3,"abs","all"));
    assert.throws(() => BNS.intervals(bad,11));
  }
});
