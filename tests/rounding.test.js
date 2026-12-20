"use strict";
const assert = require("node:assert/strict");
const test = require("node:test");
const fs = require("node:fs");
const path = require("node:path");
const binary = require("../web/reports/report-core.js");
const three = require("../web/reports/three-core.js");

function rows(name) {
  return fs.readFileSync(path.join(__dirname, "..", "rounding", name+".jsonl"), "utf8")
    .trim().split(/\r?\n/).map(line => JSON.parse(line));
}

test("browser solvers count all printed reports and replay every display", () => {
  const cases = rows("reports"), keys = rows("answers");
  assert.equal(cases.length, 5978);
  assert.equal(keys.length, cases.length);
  for (const [i, record] of cases.entries()) {
    const solver = record.classes === 2 ? binary : three;
    const key = keys[i], report = solver.parse(record.report);
    assert.equal(record.id, key.id);
    assert.equal(solver.solve(report).count, BigInt(key.both_ties.count), record.id);
    assert.equal(solver.decode(solver.encode(report)), solver.normalized(report), record.id);
  }
});
