"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {modes, replay, csv} = require("../web/research/research-pairs.js");

test("all table entries match, including the impossible merge control", () => {
  const [a,b,c] = modes.map(replay);
  assert.deepEqual([a.overlap,b.overlap,c.overlap],[5,0,5]);
  for (const {stats} of [a,b,c]) {
    assert.deepEqual(stats.map(row => row.n), [1192n,702n,1889n]);
    assert.equal(stats.flatMap(row => row.fields).filter(f => f.match).length,24);
  }
  assert.deepEqual(a.stats,b.stats);
  assert.notEqual(csv("overlap"),csv("filter"));
  assert.deepEqual(a.stats.slice(0,2),c.stats.slice(0,2));
  assert.ok(a.residual > 0n && b.residual === a.residual && c.residual < 0n);
  assert.throws(()=>csv("unknown"));
});
