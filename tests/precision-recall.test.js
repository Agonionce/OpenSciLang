"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {solve, link, fromHash, modelCard, csv} = require("../web/reports/precision-core.js");

// Compare counts directly with the printed digits. All products in this small
// table oracle are exact integers in Number, including percentage conversions.
function matches(text, exact) {
  if (!text) return () => true;
  const value = text.replace("%", "");
  const scale = (text.endsWith("%") ? 100 : 1) * 10 ** (value.split(".")[1] || "").length;
  const digits = Number(value.replace(".", ""));
  return (p, q) => 2 * Math.abs(p * scale - q * digits) <= (exact ? 0 : q);
}

function compare(input) {
  const n = Number(input.n), exact = input.mode === "exact";
  const precision = matches(input.precision, exact);
  const recall = matches(input.recall, exact);
  const accuracy = matches(input.accuracy, exact);
  const tables = [];
  for (let positive = 1; positive < n; positive++) {
    if (input.actual && positive !== Number(input.actual)) continue;
    for (let tp = 0; tp <= positive; tp++) {
      for (let fp = 0; fp <= n - positive; fp++) {
        const fn = positive - tp, tn = n - positive - fp;
        if (precision(tp, tp + fp || 1) && recall(tp, positive) && accuracy(tp + tn, n))
          tables.push({tp, fp, fn, tn});
      }
    }
  }
  const result = solve(input), label = JSON.stringify(input);
  assert.equal(result.count, BigInt(tables.length), label);
  const possible = new Set(tables.map(m => m.tp + m.tn));
  const mask = new Uint8Array(n + 1);
  for (const k of possible) mask[k] = 1;
  assert.deepEqual(result.correct, mask, label);
  assert.equal(result.distinct, possible.size, label);
  if (!tables.length) {
    assert.equal(result.best, null, label);
    assert.equal(result.worst, null, label);
  } else {
    const correct = m => m.tp + m.tn;
    for (const [m, target] of [[result.best, Math.max(...possible)], [result.worst, Math.min(...possible)]]) {
      assert.ok(tables.some(t => t.tp === m.tp && t.fp === m.fp && t.fn === m.fn && t.tn === m.tn), label);
      assert.equal(correct(m), target, label);
    }
  }
  return result;
}

const demo = {n:"100", precision:"0.80", recall:"0.80"};
test("the closed form for two printed 0.80 scores covers all attainable totals", () => {
  for (let n = 2; n <= 500; n++) {
    const r = solve({...demo, n:String(n)});
    for (let e = 0; e <= n; e++) {
      const k = Math.floor(e/2);
      const yes = e%2 ? k >= 16 && 241*k+200 <= 41*n : k >= 1 && 241*k <= 41*n;
      assert.equal(r.correct[n-e], Number(yes));
    }
    assert.equal(r.distinct, Math.floor(41*n/241) + Math.max(0, Math.floor((41*n-200)/241)-15));
    assert.equal(solve({...demo, n:String(n), mode:"exact"}).distinct, Math.floor(n/6));
  }
  const n = 10n**60n + 37n;
  assert.equal(41n*n/241n + (41n*n-200n)/241n - 15n,
    340248962655601659751037344398340248962655601659751037344394n);
});

test("CSV contains every table once, including the 67% witness and no 69% row", () => {
  const [header,...rows] = csv(demo).trimEnd().split("\r\n");
  assert.equal(header, "TP,FP,FN,TN,correct,total");
  assert.equal(rows.length, 37);
  assert.equal(new Set(rows).size, 37);
  assert.ok(rows.includes("66,16,17,1,67,100"));
  assert.ok(!rows.some(row => row.endsWith(",69,100")));
  const values = new Set();
  for (const row of rows) {
    const [tp,fp,fn,tn,k,n] = row.split(",").map(Number);
    assert.ok([tp,fp,fn,tn].every(x => Number.isInteger(x) && x >= 0));
    assert.equal(tp+tn, k);
    assert.equal(k+fp+fn, n);
    assert.equal(n, 100);
    assert.ok(matches("0.80",false)(tp,tp+fp) && matches("0.80",false)(tp,tp+fn));
    values.add(k);
  }
  assert.equal(values.size,18);
  const three = solve({...demo,accuracy:"80%"});
  assert.notDeepEqual(three.best,three.worst);
  assert.throws(() => csv({...demo,accuracy:"69%"}), /csv/);
  assert.throws(() => csv({...demo,n:"1000000"}), /csv/);
});

test("two displayed scores can give 37 tables and accuracy from 66% to 98%", () => {
  const r = compare(demo);
  assert.equal(r.count, 37n);
  assert.deepEqual(r.best, {tp:4, fp:1, fn:1, tn:94});
  assert.deepEqual(r.worst, {tp:66, fp:17, fn:17, tn:0});
  assert.equal(r.distinct, 18);
  assert.equal(r.correct[67], 1);
  assert.equal(r.correct[69], 0);
  const pct = compare({...demo, actual:"", accuracy:"", mode:"rounded", precision:"80%"});
  assert.equal(pct.labels.precision, "80%");
  assert.equal(pct.count, r.count);
  assert.deepEqual(pct.correct, r.correct);
  const exact = compare({...demo, mode:"exact"});
  assert.equal(exact.count, 16n);
  assert.equal(exact.worst.tp + exact.worst.tn, 68);
  assert.equal(compare({n:"100", precision:"80.00%", recall:"80.00%"}).count, 16n);
  assert.ok(compare({...demo, precision:".8", recall:".8"}).count > r.count);
  assert.equal(compare({...demo, accuracy:"80%"}).count, 3n);
  for (const constraint of [{actual:"50"}, {mode:"exact", accuracy:"80%"}, {actual:"50", accuracy:".800000"}]) {
    const only = compare({...demo, ...constraint});
    assert.equal(only.count, 1n);
    assert.deepEqual(only.best, {tp:40, fp:10, fn:10, tn:40});
  }
  assert.equal(compare({...demo, actual:"50", accuracy:"99%"}).count, 0n);
});

test("bilingual replay links preserve printed precision and optional constraints", () => {
  for (const lang of ["en", "zh"]) {
    for (const query of [demo, {...demo, precision:"80.00%", accuracy:".800", actual:"50", mode:"exact"}]) {
      const result = solve(query);
      const url = new URL(link(query, lang));
      assert.equal(url.pathname, "/OpenSciLang/" + (lang === "zh" ? "zh/" : "") + "precision-recall.html");
      assert.deepEqual(fromHash(url.hash), result.labels);
      assert.ok(modelCard(result, lang).includes(url.href));
      assert.equal(fromHash(url.hash + "/extra"), null);
      assert.equal(fromHash(url.hash.replace("/100/", "/0/")), null);
      assert.equal(fromHash(url.hash.replace("/100/", "/%ZZ/")), null);
    }
  }
  assert.equal(modelCard(solve({...demo, accuracy:"69%"}), "en"), "");
});

test("both midpoint ties are included independently for all three scores", () => {
  // 1/8 = 0.125 is halfway between the displayed values in every column.
  for (const precision of [".12", "13%"]) for (const recall of ["12%", ".13"])
    for (const accuracy of [".12", ".13"]) {
      const input = {n:"16", actual:"8", precision, recall, accuracy};
      const r = compare(input);
      assert.equal(r.count, 1n);
      assert.deepEqual(r.best, {tp:1, fp:7, fn:7, tn:1});
      assert.equal(compare({...input, mode:"exact"}).count, 0n);
    }
});

test("zero predicted positives use precision zero, and both true classes must occur", () => {
  const input = {n:"8", actual:"3", mode:"exact", precision:"0", recall:"0%"};
  assert.equal(compare(input).count, 6n);
  const r = compare({...input, accuracy:"62.500000%"});
  assert.equal(r.count, 1n);
  assert.deepEqual(r.best, {tp:0, fp:0, fn:3, tn:5});
  assert.equal(compare({...input, precision:"1"}).count, 0n);
  assert.equal(compare({n:"2", precision:"100%", recall:"1", mode:"exact"}).count, 1n);
});

test("exhaustive small tables agree on counts and witnesses with and without extra information", () => {
  for (let n = 2; n <= 11; n++) {
    for (let actual = 1; actual < n; actual++) {
      for (let tp = 0; tp <= actual; tp++) for (let fp = 0; fp <= n - actual; fp++) {
        const tn = n - actual - fp;
        const precision = (tp / (tp + fp || 1)).toFixed((tp + actual) % 3);
        const recall = (100 * tp / actual).toFixed(fp % 2) + "%";
        const accuracy = ((tp + tn) / n).toFixed((tp + fp) % 3);
        for (const mode of ["rounded", "exact"]) {
          const query = {n:String(n), precision, recall, mode};
          compare(query);
          compare({...query, accuracy});
          compare({...query, actual:String(actual)});
          compare({...query, actual:String(actual), accuracy});
        }
      }
    }
  }
});

test("a million samples can have more tables than a safe JS integer can count", () => {
  // Rounded 0 allows ratios up to 1/2. At TP = t, FP and FN must each
  // be at least t. Distribute n - 3t over their excesses and TN, giving
  // sum C(n - 3t + 2, 2) for t = 0..333333. Remove n + 2 single-class tables.
  const r = solve({n:"1000000", precision:"0", recall:"0"});
  assert.equal(r.count, 55556055555888888n);
  assert.equal(r.best.tp + r.best.tn, 999999);
  assert.equal(r.worst.tp + r.worst.tn, 0);
});

test("reject invalid counts, out-of-range scores, unsupported precision and unknown modes", () => {
  for (const n of ["", "1", "1000001", "5.5", "1e2"]) assert.throws(() => solve({...demo, n}));
  for (const actual of ["0", "-2", "100", "101", "2.5"]) assert.throws(() => solve({...demo, actual}));
  for (const key of ["precision", "recall", "accuracy"])
    for (const value of ["-0.1", "1.01", "100.01%", "NaN", "1e-1", "0.0000001", "80.0000000%", "%"])
      assert.throws(() => solve({...demo, [key]:value}), key + " " + value);
  for (const key of ["precision", "recall"]) assert.throws(() => solve({...demo, [key]:""}));
  assert.throws(() => solve({...demo, mode:"floor"}));
});

test("the model card reports discrete counts instead of implying an interval", () => {
  const r = solve(demo);
  assert.ok(modelCard(r,"en").includes("18 possible correct counts out of 100 (min 66, max 98)"));
  assert.ok(modelCard(r,"zh").includes("最少正确 66 例、最多 98 例，共 18 种取值"));
  assert.ok(modelCard(solve({...demo, actual:"50"}),"en").includes("80 correct out of 100"));
});

test("overlong pastes reach the parser as invalid values in both languages", () => {
  const {readFileSync} = require("node:fs");
  const path = require("node:path");
  for (const file of ["precision-recall.html", "zh/precision-recall.html"]) {
    const html = readFileSync(path.join(__dirname, "..", file), "utf8");
    for (const field of ["n", "actual", "precision", "recall", "accuracy"]) {
      const input = html.match(new RegExp('<input id="'+field+'"[^>]*>'))[0];
      const limit = Number(input.match(/maxlength="([0-9]+)"/)?.[1] ?? Infinity);
      // The parser rejects raw strings over 32 chars. A shorter DOM limit
      // can turn a long paste into a different, valid input before parsing.
      assert.ok(limit > 32);
      const pasted = ("1" + "0".repeat(39)).slice(0,limit);
      assert.throws(() => solve({...demo, [field]:pasted}), RangeError);
    }
  }
  assert.throws(() => solve({...demo, n:"10000000"}), RangeError);
});
