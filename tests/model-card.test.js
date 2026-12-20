"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const binary = require("../web/reports/report-core.js");
const three = require("../web/reports/three-core.js");
const card = require("../web/reports/model-card.js");
const partial = require("../web/reports/precision-core.js");
const site = "https://ephemeral6.github.io/OpenSciLang/";
const example = name => fs.readFileSync(path.join(__dirname,"../actions/classification-report/examples",name + ".txt"),"utf8");

test("all six published model card examples use the current numerical replays", () => {
  const doc = fs.readFileSync(path.join(__dirname,"../docs/precision-recall.md"),"utf8");
  const scores = partial.solve({n:"100",precision:"0.80",recall:"0.80"});
  const report = binary.parse(example("digits-2"));
  const multi = three.parse(["A","B","C"].map(k => k+" 0.9000 0.9000 0.9000 100").join("\n"));
  for (const lang of ["en","zh"]) {
    const en = lang === "en";
    const b = site + (en ? "classification-report.html?lang=en" : "zh/classification-report.html");
    const m = site + (en ? "three-classes.html?lang=en&cell=BA" : "zh/three-classes.html?cell=BA");
    for (const line of [
      partial.modelCard(scores,lang),
      card.binary(binary.solve(report),b+binary.encode(report),lang),
      card.three(three.solve(multi),1,0,m+three.encode(multi),lang)
    ]) assert.ok(line && doc.includes("| "+line+" |"), line);
  }
});

test("a model card replays the printed binary scores without the original labels", () => {
  const report = binary.parse(example("digits-2").replace("A ", "PRIVATE ").replace("B ", "私有 "));
  const result = binary.solve(report);
  const replay = site + "classification-report.html?lang=en" + binary.encode(report);
  const line = card.binary(result, replay);
  assert.equal(line, "Rounded report · 2,500 compatible matrices · 0–98 possible errors · [Replay in OpenSciLang](" + replay + ")");
  assert.doesNotMatch(line, /PRIVATE|私有|[\r\n]/);
  assert.deepEqual(binary.solve(binary.parse(binary.decode(new URL(replay).hash))), result);
});

test("a fixed error count does not imply a unique matrix", () => {
  function summarize(name, lang) {
    const report = binary.parse(example(name));
    const replay = site + (lang === "zh" ? "zh/classification-report.html" : "classification-report.html?lang=en") + binary.encode(report);
    return card.binary(binary.solve(report), replay, lang);
  }
  assert.match(summarize("same-total","en"), /2 compatible matrices · 9 possible errors ·/);
  assert.match(summarize("same-total","zh"), /2 张相容矩阵 · 可能的错误数 9 · \[用 OpenSciLang 复算\]/);
  assert.match(summarize("digits-4","en"), /1 compatible matrix · 0 possible errors ·/);
  const big = binary.parse("A 1 1 1 1000000000\nB 1 1 1 1000000000");
  assert.match(card.binary(binary.solve(big), site + "classification-report.html" + binary.encode(big)),
    /250,000,001,000,000,001 compatible matrices/);
});

test("a three-class line identifies the selected direction, including correct predictions", () => {
  const report = three.parse(["PRIVATE","私有","C"].map(k => k + " 0.9000 0.9000 0.9000 100").join("\n"));
  const result = three.solve(report);
  const url = site + "three-classes.html?lang=en&cell=BA" + three.encode(report);
  const line = card.three(result,1,0,url);
  assert.equal(line, "Rounded report · 11 compatible matrices · Actual B → predicted A · 0–10 · [Replay in OpenSciLang](" + url + ")");
  assert.doesNotMatch(line, /PRIVATE|私有|[\r\n]/);
  const zh = site + "zh/three-classes.html?cell=AA" + three.encode(report);
  const hit = card.three(result,0,0,zh,"zh");
  assert.match(hit, /真实 A、预测 A 的样本数 90 · \[用 OpenSciLang 复算\]/);
  assert.doesNotMatch(hit, /错误|误判/);
});

test("incompatible and unresolved reports produce no model card", () => {
  const bad = binary.parse(example("digits-2").replace(/accuracy +1\.00/, "accuracy 0.60"));
  assert.equal(card.binary(binary.solve(bad),site), "");
  const clash = three.solve(three.parse("A .25 .25 .25 4\nB .50 .50 .50 2\nC .50 .50 .50 2"));
  const wide = three.solve(three.parse("A 1 1 1 1000000000\nB 1 1 1 1000000000\nC 1 1 1 1000000000"));
  assert.equal(wide.status,"unresolved");
  for (const result of [clash,wide]) assert.equal(card.three(result,0,1,site), "");
});
