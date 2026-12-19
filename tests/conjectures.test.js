"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {catalogRows, filterRows, proportion} = require("../conjectures.js");
const data = require("../conjectures.json");
const rows = catalogRows(data).filter(r => r.source.id === "claude-gg");

test("bilingual search, exact numbers and reading filters", () => {
  assert.equal(rows.length,270);
  assert.equal(filterRows(rows,{q:"鲨鱼 GPR139"}).at(0).id,"claude-gg-22");
  assert.deepEqual(filterRows(rows,{q:"#２２"}).map(r => r.key),["22"]);
  assert.equal(filterRows(rows,{q:"3"}).length,0);
  assert.equal(filterRows(rows,{mode:"guide"}).length,10);
  assert.equal(filterRows(rows,{mode:"report"}).length,4);
  assert.deepEqual(filterRows(rows,{mode:"exercise"}).map(r => [r.key,r.guide.exercise]),
    [["22","share"],["233","independence"],["273","baseline"]]);
  assert.equal(filterRows(rows,{topic:"evolution",q:"sleep"}).at(0).key,"233");
  assert.ok(rows.every(r => /[\u4e00-\u9fff]/.test(r.zh) && /[a-z]/i.test(r.en)));
});

test("collection and discipline filters separate the same number from another model", () => {
  const catalog = structuredClone(data);
  catalog.fields.physics = {en:"Physics",zh:"物理学"};
  catalog.topics.waves = {en:"Waves",zh:"波动"};
  catalog.collections.push({id:"secondary",url:"https://example.org",model:"Example",field:"physics",
    entries:[{key:"22",url:"https://example.org/22",topic:"waves",en:"Demo",zh:"示例"}]});
  const all = catalogRows(catalog);
  assert.equal(filterRows(all,{collection:"secondary",q:"22"}).length,1);
  assert.equal(filterRows(all,{field:"physics",q:"示例"})[0].id,"secondary-22");
  assert.equal(filterRows(all,{collection:"secondary",field:"biology"}).length,0);
  catalog.collections.at(-1).entries[0].url = "javascript:void(0)";
  assert.throws(() => catalogRows(catalog));
});

test("zebra shark exercise changes majority at the exact denominator boundary", () => {
  assert.equal(proportion(0).toFixed(2), "96.66");
  assert.ok(proportion(3938) > 50);
  assert.equal(proportion(3939), 50);
  assert.ok(proportion(3940) < 50);
});
