"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {data, period, fit} = require("../web/experiments/orbit-model.js");
const paper = require("../web/papers/paper-source.js");
const read = file => readFileSync(join(__dirname, "..", file), "utf8");
const sum = a => a.reduce((s, x) => s + x, 0);
const near = (a,b,e=1e-9) => assert.ok(Math.abs(a-b) < e, a+" vs "+b);

test("Every prefix has a matching sinusoid and a lower bound against all sinusoids", () => {
  const radii = [0.571743159, 33.363388732, 192.587724492, 200.751723731];
  const phase = day => 2 * Math.PI * day / period;
  for (const n of [4,5,6,7]) {
    const {radius, rows, values, weights, predict} = fit(n);
    near(radius, radii[n-4]);
    assert.equal(rows.length, n);
    assert.equal(weights.filter(Boolean).length, 4);
    near(sum(weights.map(Math.abs)), 1);
    for (const f of [() => 1, Math.cos, Math.sin]) {
      near(sum(rows.map(({day},i) => weights[i] * f(phase(day)))), 0, 1e-12);
    }
    near(Math.abs(sum(rows.map(({rv},i) => weights[i] * rv))), radius);
    near(Math.max(...rows.map(({rv},i) => Math.abs(rv-values[i]))), radius);
    // Recover the curve from three distant phases, then check it at every data point.
    const g = (predict(0) + predict(period / 2)) / 2;
    const a = predict(0) - g;
    const b = predict(period / 4) - g;
    rows.forEach(({day},i) => near(values[i], g + a*Math.cos(phase(day)) + b*Math.sin(phase(day)), 1e-7));
  }
  for (const n of [0,3,4.1,8,Infinity,"7"]) assert.throws(() => fit(n), RangeError);
});

test("A twenty metre per second budget preserves three signs across the period interval", () => {
  const pairs = [[0,3],[3,4],[4,5]];
  const mid = pairs.map(([a,b]) => (data[a].day + data[b].day)/2);
  assert.ok(mid[0] < mid[1] && mid[1] < mid[2]);
  near(2*(mid[2]-mid[0]),12.256);
  const diffs = pairs.map(([a,b]) => {
    assert.ok(data[b].day > data[a].day && data[b].day-data[a].day < 12.256);
    return data[b].rv-data[a].rv;
  });
  assert.deepEqual(diffs.map(Math.sign),[-1,1,-1]);
  assert.ok(diffs.every(x => Math.abs(x) > 2*20));
  assert.ok(Math.abs(diffs[0]) < 2*20.03);
});

test("Both languages link to the blind reading separately from the worked example", () => {
  for (const id of ["10.3390/atmos14020353","10.3847/1538-3881/ac8dee"])
    assert.equal(paper.comparison(paper.source(id)), "orbit.html");
  for (const [prefix, lang] of [["","en"],["zh/","zh"]]) {
    const prompt = "prompts/orbit-" + lang + ".txt";
    assert.match(read(prompt), /ajac8deet6_mrt\.txt/);
    assert.doesNotMatch(read(prompt), /200\.75|111\.436|12\.256|HIRES_j|orbit\.html/);
    for (const page of ["research.html","orbit.html"]) assert.ok(read(prefix+page).includes(prompt));
    assert.ok(read(prefix+"feed.xml").includes("OpenSciLang/"+prefix+"orbit.html"));
    assert.ok(read(prefix+"index.html").includes('href="./orbit.html"'));
  }
});
