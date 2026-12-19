"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const table = require("../metrics.js");
const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");

test("check the published matrix and the synthetic control", () => {
  for (const [key, row, published] of [["figure9", table(2938,2475,150227), true],
                                      ["control", table(2940,2940,98000), false]]) {
    assert.deepEqual(row.counts, JSON.parse(read("audits/transit-metrics/" + key + ".json")));
    assert.equal(row.published, published);
    assert.equal(row.accOK, true);
    assert.equal(row.tssOK, !published);
  }
  assert.equal(table(2938,2475,150227).tss.toFixed(6), "0.980434");
  for (const args of [[2938,2939,150227],[2990,0,150227],[2938,0,0],[2938,1.5,98000]])
    assert.throws(() => table(...args), RangeError);
});

test("all allowed error assignments at the published class totals violate the TSS display", () => {
  for (let e = 2900; e <= 2970; ++e) {
    for (let fn = 0; fn <= e; ++fn) {
      const r = table(e, fn, 150227);
      assert.equal(r.accOK, e >= 2925 && e <= 2955);
      assert.equal(r.tssOK, false);
    }
  }
  // Coverage of both inclusive midpoint boundaries for TSS.
  assert.equal(table(2940,2940,84000).tssOK, true);
  assert.equal(table(2940,2940,83999).tssOK, false);
  assert.equal(table(2940,2940,117600).tssOK, true);
  assert.equal(table(2940,2940,117601).tssOK, false);
});

test("both versions link the source-only task, evidence, proof and offline lab", () => {
  for (const prefix of ["", "zh/"]) {
    const html = read(prefix + "metrics.html");
    for (const id of ["#source=ref-c4f1b6670ac4", "axioms-12-00348-v4.pdf#page=11",
                      "2955 / 149773", "openscilang.pyz", "counts.json"]) assert.ok(html.includes(id));
    for (const doc of ["index.html", "research.html"]) assert.ok(read(prefix + doc).includes("metrics.html"));
  }
});
