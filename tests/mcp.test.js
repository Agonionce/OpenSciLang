"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const api = require("../mcp/operations.cjs");
const lab = require("../web/research/research-core.js");
const read = file => fs.readFileSync(path.resolve(__dirname,"..",file),"utf8");

test("both languages use the exact ten research prompts", () => {
  assert.deepEqual(api.ids,lab.cases.map(c => c.id));
  assert.equal(api.ids.length,10);
  for (const lang of ["en","zh"]) {
    for (let level=1; level<=5; level++) {
      const items = api.list({lang,level}).challenges;
      assert.deepEqual(items.map(c=>c.id),lab.cases.filter(c=>c.level===level).map(c=>c.id));
      for (const {id} of items) assert.deepEqual(api.challenge({id,lang}),{id,input:lab.prompt(id,lang)});
    }
  }
  assert.throws(()=>api.challenge({id:"layer"}));
  assert.throws(()=>api.challenge({id:"ref-6fda25e2f20d"}));
});

test("raw answer text, proof and verdict semantics survive the tool boundary", () => {
  const answer_json = '{"x024":[0],"velocity":[1,66],"threshold":null}';
  assert.equal(api.check({id:"starter",answer_json}).status,"correct");
  const samples = ["l23","l4"].flatMap(group => [...read("docs/research-"+group+".md").matchAll(/^\{.+\}$/gm)].map(m=>m[0]));
  for (const [n,c] of lab.cases.slice(1,7).entries()) {
    const attempt = {id:c.id,answer_json:samples[n]};
    assert.equal(api.check(attempt).status,"missing-proof");
    const checked = api.check({...attempt,derivation:"Unreviewed placeholder"});
    assert.equal(checked.scope,"certificate-only");
    assert.equal(checked.status,"review");
    assert.equal(checked.reviewQuestions.length,3);
    assert.equal(api.check({id:c.id,answer_json:JSON.stringify(c.example)}).status,"incorrect");
  }
  assert.equal(api.check({id:"pulse-lock",answer_json:"{}"}).status,"incorrect");
  for (const raw of ['{"a":1,"a":2}',samples[0].replace("218428","218428.000000000001"),"1e6","[]","甲".repeat(22000)]) {
    assert.throws(()=>api.check({id:"pulse-lock",answer_json:raw}));
  }
  // A well-shaped but unsupported L5 report must never yield a passing score.
  const report = {source:lab.cases.find(c=>c.id==="transit").sources[0].url,locator:"p. 1",
    claim:"unsupported",assumptions:"A",model:"B",test:"C",control:"D",
    reproduction:"1 m",limits:"E",conclusion:"F",verdict:"unresolved"};
  const checked = api.check({id:"transit",answer_json:JSON.stringify(report)});
  assert.equal(checked.status,"review");
  assert.equal(checked.scope,"report-format-only");
  assert.equal(checked.reviewQuestions.length,5);
  assert(!("score" in checked));
});

test("source search is paginated and each audit contains exactly the solver input", () => {
  const ids = [];
  let offset = 0;
  do {
    const page = api.search({offset});
    assert(page.sources.length<=10);
    for (const item of page.sources) {
      assert.deepEqual(Object.keys(item),["id","citation","url"]);
      ids.push(item.id);
    }
    offset=page.nextOffset;
  } while (offset!==null);
  assert.equal(new Set(ids).size,79);
  assert.equal(ids.length,79);
  assert.equal(api.search({query:"10.3390/math8060874"}).sources[0].id,"ref-6fda25e2f20d");
  for (const lang of ["zh","en"]) {
    const file = read("casebook/sources-"+lang+".jsonl");
    for (const line of file.trim().split("\n")) {
      const item = JSON.parse(line);
      assert.deepEqual(api.audit({id:item.id,lang}),item);
      assert(ids.includes(item.id));
    }
    assert(ids.includes(api.audit({lang}).id));
  }
  for (const id of ["../README.md","toString","__proto__","",null]) assert.throws(()=>api.audit({id}));
});

test("version and entry point match across the desktop and npm packages", () => {
  const manifest = JSON.parse(read("mcp/manifest.json"));
  const pkg = JSON.parse(read("mcp/package.json"));
  assert.equal(manifest.version,pkg.version);
  assert.equal(manifest.server.entry_point,"server/index.cjs");
  assert.equal(manifest.server.mcp_config.command,"node");
  assert.deepEqual(manifest.server.mcp_config.args,["${__dirname}/server/index.cjs"]);
  assert.deepEqual(manifest.tools.map(t=>t.name),["list_challenges","get_challenge","check_submission","list_sources","audit_source","audit_reference"]);
});

test("operations reject invalid languages, levels, offsets, collections and queries", () => {
  for (const lang of ["es", "", null, "toString", "__proto__"]) {
    assert.throws(() => api.list({lang}), /language/i);
    assert.throws(() => api.reference({reference:"1109.4897v2",lang}), /language/i);
    assert.throws(() => api.audit({lang}), /language/i);
  }
  for (const level of [0, 6, 1.5, NaN, null, "3"]) assert.throws(() => api.list({level}), /level/i);
  for (const offset of [-1, 236, 1.5, NaN, "10", null]) assert.throws(() => api.search({offset}), /offset/i);
  for (const collection of ["unknown", "", null, "toString"]) assert.throws(() => api.search({collection}), /collection/i);
  for (const query of [123, null, "a".repeat(1025)]) assert.throws(() => api.search({query}), /query/i);
  assert.equal(api.list().challenges.length, 10);
  assert.equal(api.search({offset:235}).sources.length, 0);
});
