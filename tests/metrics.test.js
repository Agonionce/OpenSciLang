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

test("home and README share the unmodified casebook task with no hints from either example", () => {
  const record = "exoplanet-c4f1b6670ac4/table1-radius-mismatch";
  const input = name => read("casebook/" + name + ".jsonl").trim().split(/\r?\n/).map(JSON.parse);
  const source = input("records").find(row => row.record === record).source;
  const row = table(2938,2475,150227);
  for (const [lang, prefix, doc] of [["en","","README.md"], ["zh","zh/","README.zh-CN.md"]]) {
    const expected = input("sources-" + lang).find(row => row.id === source).input;
    const prompt = "prompts/paper-" + lang + ".txt";
    assert.equal(read(prompt).replace(/\r\n/g, "\n"), expected + "\n");
    assert.doesNotMatch(expected, /99\.02|0\.97|TSS|Figure 9|Table 1|图 9|表 1|radius-mismatch/);
    const html = read(prefix + "index.html").replace(/\r\n/g, "\n");
    assert.ok(html.includes('<pre id="paper-' + lang + '" hidden>' + expected + '</pre>'));
    assert.ok(html.includes('href="' + (prefix ? "../" : "./") + prompt + '"'));
    for (const page of [html, read(doc)]) {
      assert.ok(page.includes("#record=" + record));
      assert.ok(page.includes("/" + prompt));
    }
    const check = html.split('class="paper-check"')[1].split("</section>")[0];
    assert.ok(check.includes("axioms-12-00348-v4.pdf#page=11"));
    const cells = [...check.matchAll(/<td[^>]*>([\d,]+)<\/td>/g)].map(m => Number(m[1].replaceAll(",", "")));
    assert.deepEqual(cells, ["tn", "fp", "fn", "tp"].map(key => row.counts[key]));
    assert.ok(check.includes(row.accuracy.toFixed(2) + "%"));
    assert.ok(check.includes(row.tss.toFixed(6)));
  }
});

test("both versions link the source-only task, evidence, proof and offline lab", () => {
  for (const prefix of ["", "zh/"]) {
    const html = read(prefix + "metrics.html");
    for (const id of ["#source=ref-c4f1b6670ac4", "axioms-12-00348-v4.pdf#page=11",
                      "2955 / 149773", "openscilang.pyz", "counts.json"]) assert.ok(html.includes(id));
    for (const doc of ["index.html", "research.html"]) assert.ok(read(prefix + doc).includes("metrics.html"));
  }
});
