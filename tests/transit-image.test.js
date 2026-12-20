"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const table = require("../web/reports/metrics.js");
const {TransitImage} = require("../web/reports/transit-image.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

function picture(row, zh) {
  const text = [], black = [];
  const ctx = {
    fillText(value) { text.push(value); },
    fillRect(...args) { if (this.fillStyle === "#000000") black.push(args); }
  };
  const canvas = {getContext: () => ctx};
  const encoder = vm.runInNewContext(read("vendor/qrcodegen.js") + "\nqrcodegen.QrCode");
  const link = table.trialLink(row, zh);
  const original = encoder.encodeText;
  let encoded;
  encoder.encodeText = (value, mode) => {
    encoded = value;
    return original(value, mode);
  };
  TransitImage.render(canvas, row, zh, link, table.displayTSS(row.tss), encoder);
  assert.equal(encoded, link);
  assert.deepEqual(table.parseTrial(new URL(encoded).hash), row);
  assert.deepEqual([canvas.width,canvas.height],[1200,1400]);
  assert.ok(black.length > 400);
  for (const [x,y,w,h] of black) {
    assert.ok(x > 900 && y > 1130 && x+w < canvas.width && y+h < canvas.height);
    assert.ok(Number.isInteger(w) && w >= 4 && w === h);
  }
  return text.join("\n");
}

test("Both replay pages keep the original table visible on demand and link to the source", () => {
  for (const prefix of ["", "zh/"]) {
    const html = read(prefix + "metrics.html");
    const section = html.split('<section id="test"')[1].split("</section>")[0];
    assert.ok(section.includes("axioms-12-00348-v4.pdf#page=11"));
    assert.ok(section.includes("doi.org/10.3390/axioms12040348"));
    const counts = table.examples().reset.counts;
    for (const cell of ["tn", "fp", "fn", "tp"]) {
      assert.ok(section.includes("<td>" + counts[cell].toLocaleString("en-US") +
        '</td><td id="now-' + cell + '">'));
    }
    for (const id of ["trial-png","trial-evidence","share-trial"]) {
      assert.ok(section.split('class="trial-math"')[0].includes('id="' + id + '"'));
    }
    assert.ok(html.includes('src="' + (prefix ? "../" : "./") + 'web/reports/transit-image.js"'));
    assert.ok(!html.includes("qrcodegen.js"));
  }
});

test("PNG keeps provenance, counts, source, assumptions and the precise rounding result", () => {
  const rows = [table.examples().reset, table.examples().control,
    table(2940,1496,130047,"truncate"),table(2940,1673,87935,"half-up"),
    table(2900,2900,98000,"half-even"),table(2900,0,150227,"nearest")];
  assert.equal(new Set(rows.map(r => String(r.accOK)+r.tssOK)).size, 4);
  for (const row of rows) {
    for (const zh of [false,true]) {
      const text = picture(row,zh);
      assert.equal(text.includes(zh ? "合成对照" : "SYNTHETIC TABLE"),!row.published);
      assert.equal(text.includes(zh ? "论文原始计数" : "PUBLISHED COUNTS"),row.published);
      assert.ok(text.includes(zh ? "同一阈值、样本等权" : "One threshold, equal weights"));
      assert.ok(text.includes("10.3390/axioms12040348"));
      for (const k of ["tn","fp","fn","tp"]) assert.ok(text.includes(row.counts[k].toLocaleString("en-US")));
      assert.ok(text.includes(table.displayTSS(row.tss)));
      assert.ok(text.includes("0.97   ·   " + (zh ? (row.tssOK ? "相符" : "不符") :
        (row.tssOK ? "Matches" : "Misses target"))));
    }
  }
});
