"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const P = require("../web/papers/paper-source.js");
const engine = require("../zotero/engine.json");
const vm = require("node:vm");
const read = name => fs.readFileSync(path.resolve(__dirname,"..",name),"utf8").replace(/\r/g,"");

test("Locate requires only a DOI and the server path never carries that DOI", () => {
  assert.equal(engine._method,"GET");
  assert.deepEqual(engine._urlParams,[]);
  assert.equal(engine._urlNamespaces.z,"http://www.zotero.org/namespaces/openSearch#");
  assert.equal(engine._urlTemplate,"https://ephemeral6.github.io/OpenSciLang/paper.html#p/{z:DOI}");
  for (const raw of ["10.3390/s20051490","10.1000/A(B)/C;D:7","https://doi.org/10.1234/ABC",
      "10.48550/arXiv.1402.1516","doi:10.1000/xyz"]) {
    const url = new URL(engine._urlTemplate.replace("{z:DOI}",encodeURIComponent(raw)));
    assert.deepEqual(P.fromHash(url.hash),P.source(raw));
    url.hash = "";
    assert.equal(url.href,"https://ephemeral6.github.io/OpenSciLang/paper.html");
  }
});

test("the offline helper appends only one lookup and preserves existing entries verbatim", () => {
  const page = read("zotero/locate.html");
  assert.ok(page.includes("connect-src 'none'"));
  assert.doesNotMatch(page, /<script[^>]*src=|fetch\(|localStorage|sessionStorage|innerHTML|navigator\.clipboard/);
  const entry = JSON.parse(page.match(/<pre id="entry">([\s\S]*?)<\/pre>/)[1]);
  assert.deepEqual(entry,engine);
  const append = vm.runInNewContext(page.match(/<script id="compose">([\s\S]*?)<\/script>/)[1]+"\nappendEngine");
  const old = '{"_name":"本地","_hidden":true,"_urlTemplate":"https://example.org/#p/{z:DOI}","extension":12345678901234567890}';
  const existing = '[\n '+old+'\n]\n';
  const result = append(existing,engine);
  assert.equal(result.count,1);
  assert.ok(result.json.includes(old));
  assert.deepEqual(JSON.parse(result.json),[JSON.parse(old),engine]);
  assert.deepEqual(JSON.parse(append("[]",engine).json),[engine]);
  for (const duplicate of [result.json,existing.replace("本地","openscilang"),
    JSON.stringify([{...engine,name:"Renamed"}])]) assert.equal(append(duplicate,engine),null);
  for (const bad of ["", "{}", "[{", "[null]", '[{"name":"one"}]', '[{"_name":" "}]'])
    assert.throws(()=>append(bad,engine));
});

test("Quick Copy takes the format from the first record, ignoring private fields", () => {
  const a = "10.3390/s20051490", b = "10.3390/rs11010005";
  const first = "TY  - JOUR\nDO  - "+a+"\nN1  - @article{a,doi={10.1234/private}}\nER  - ";
  const second = "TY  - JOUR\nDO  - "+b+"\nER  -";
  for (const sep of ["\n","\r\n","\r"]) {
    const ris = ("\uFEFF\n"+first+"\n\n"+first+"\n"+second).replace(/\n/g,sep);
    assert.deepEqual(P.quickCopy(ris),{ids:[a,b],duplicates:1,skipped:0});
  }
  const bib = "% exported by Zotero\n@article{a,doi={"+b+"},note={\n"+first+"\n}}";
  assert.deepEqual(P.quickCopy(bib),{ids:[b],duplicates:0,skipped:0});
  for (const input of [null,"","Doe (2020), https://doi.org/"+a,"private\n"+first,first+"\0",
    first+"研".repeat(700000)]) assert.equal(P.quickCopy(input),null);
  assert.deepEqual(P.quickCopy("TY  - JOUR\nTI  - "+a+"\nER  -"),{ids:[],duplicates:0,skipped:1});
});

test("Zotero handoff does not treat a DataCite arXiv DOI as an edition ID", () => {
  const item = P.source("10.48550/arXiv.1402.1516");
  assert.equal(item.kind,"doi");
  assert.equal(item.id,"10.48550/arXiv.1402.1516");
  assert.equal(P.needsEdition(item),true);
  assert.equal(P.needsEdition(P.source("arXiv:1402.1516")),true);
  assert.equal(P.needsEdition(P.source("arXiv:1402.1516v1")),false);
  assert.equal(P.needsEdition(P.source("10.3390/s20051490")),false);
});
