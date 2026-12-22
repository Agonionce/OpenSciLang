"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const api = require("../mcp/operations.cjs");
const web = require("../web/papers/paper-source.js");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");
const template = lang => read("prompts/paper-" + lang + ".txt").replaceAll("\r\n","\n").trim();

test("The release snapshot contains public references and supports exact bilingual replay", () => {
  const rows = [];
  let offset = 0;
  do {
    const page = api.search({collection:"readings",offset});
    assert.ok(page.sources.length <= 10);
    rows.push(...page.sources);
    offset = page.nextOffset;
  } while (offset !== null);
  assert.equal(rows.length,235);
  assert.equal(new Set(rows.map(r=>r.id)).size,rows.length);
  assert.equal(new Set(rows.map(r=>r.url)).size,rows.length);
  assert.equal(rows.filter(r=>web.source(r.url).kind==="doi").length,232);
  for (const entry of rows) {
    assert.deepEqual(Object.keys(entry),["id","citation","url"]);
    const ref = web.source(entry.url);
    for (const query of [ref.id,ref.url]) {
      const match = api.search({query});
      assert.equal(match.total,1);
      assert.equal(match.sources[0].id,entry.id);
    }
    for (const lang of ["en","zh"]) {
      const task = api.reference({reference:entry.url,lang});
      assert.deepEqual(task,{id:ref.id,url:ref.url,needsEdition:false,input:web.task(ref,template(lang))});
      const direct = api.audit({id:entry.id,lang});
      if (!api.search({collection:"casebook",query:ref.id}).total) assert.equal(direct.input,task.input);
    }
  }
  for (const {id} of web.readList("#practice").items) assert.equal(api.search({query:id}).total,1);
  assert.equal(api.search({query:"ref-6fda25e2f20d"}).total,1);
  assert.ok(api.search({collection:"readings",query:"OPERA 2011"}).sources.some(r=>r.url.endsWith("1109.4897v2")));
});

test("A partial identifier never silently selects a different paper or edition", () => {
  for (const query of ["10.3390/axioms1204034","1109.4897","1109.4897v1"])
    assert.equal(api.search({query}).total,0);
  assert.equal(api.search({query:"doi:10.3390/ACOUSTICS2010012"}).sources[0].id,"ref-9ee2f9b9a2bb");
  for (const reference of ["1109.4897","doi:10.48550/arXiv.1109.4897"]) {
    const task = api.reference({reference});
    assert.equal(task.needsEdition,true);
    assert.ok(!task.input.includes("1109.4897v2"));
  }
  for (const reference of ["https://example.com/x","file:///tmp/paper","../paper","astro-ph/0206228v0",
    "https://doi.org/10.1234/%2e%2e/x","doi:1109.4897","10.1234/one\ntwo","",null,{}])
    assert.throws(()=>api.reference({reference}));
});

test("An unlisted paper gets the same general prompt as the browser without a lookup", () => {
  for (const lang of ["en","zh"]) {
    const reference = "https://doi.org/10.3847/1538-3881/ac8dee?extra=ignore#part";
    assert.equal(api.search({query:reference}).total,0);
    const ref = web.source(reference);
    const task = api.reference({reference,lang});
    assert.deepEqual(task,{id:ref.id,url:ref.url,needsEdition:false,input:web.task(ref,template(lang))});
    assert.ok(!/ignore|#part|orbit\.html|community\.html|paper-readings/.test(task.input));
  }
});

test("build-readings rejects unrecognized flags instead of overwriting readings.json", () => {
  const script = path.join(__dirname, "..", "mcp", "build-readings.cjs");
  const readings = path.join(__dirname, "..", "mcp", "readings.json");
  const before = fs.readFileSync(readings);
  for (const args of [["--help"], ["--chek"], ["--check", "extra"]]) {
    const r = spawnSync(process.execPath, [script, ...args], {encoding: "utf8", windowsHide: true});
    assert.equal(r.status, 2);
    assert.equal(r.stdout, "");
    assert.match(r.stderr, /build-readings\.cjs \[--check\]/);
  }
  assert.deepEqual(fs.readFileSync(readings), before);
});
