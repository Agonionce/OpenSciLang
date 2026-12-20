"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {discovery} = require("../web/research/research-layer.js");
const {cases} = require("../web/research/research-l5.js");
const papers = discovery(cases);
const base = "https://ephemeral6.github.io/OpenSciLang/";
const file = name => fs.readFileSync(path.join(__dirname,"..",name));
const read = name => file(name).toString("utf8").replaceAll("\r\n","\n");

for (const lang of ["en","zh"]) {
  const zh = lang === "zh", prefix = zh ? "zh/" : "";
  const url = base + prefix + "paper-audits.html";
  const html = read(prefix+"paper-audits.html");
  const dir = "prompts/discovery/";
  const rows = read(dir+"tasks-"+lang+".jsonl").trimEnd().split("\n").map(line=>JSON.parse(line));
  const plain = JSON.parse(html.match(/<script id="plain-tasks" type="application\/json">(.*?)<\/script>/)[1]);
  const cards = [...html.matchAll(/<li id="paper-([0-9]+)" data-audit="(\d+)">([\s\S]*?)<\/li>/g)];
  const pdf = file("lesson/nine-"+lang+".pdf").toString("latin1");

  test(lang+" paper directory gives all nine sources, reviews and raw links without scripts", () => {
    assert.equal(cards.length,papers.length);
    assert.ok(html.includes('<link rel="canonical" href="'+url+'"'));
    assert.ok(read(zh?"README.zh-CN.md":"README.md").includes(url));
    for (const entry of ["index","paper","research"]) {
      assert.ok(read(prefix+entry+".html").includes('href="./paper-audits.html"'));
    }
    assert.equal(new URL(html.match(/id="handout"[^>]*? href="([^"]+)"/)[1],url).href,base+"lesson/nine-"+lang+".pdf");
    assert.equal(new URL(html.match(/id="batch"[^>]*? href="([^"]+)"/)[1],url).href,base+dir+"tasks-"+lang+".jsonl");
    assert.ok(pdf.startsWith("%PDF-"));
    for (const [i, [,id,data,body]] of cards.entries()) {
      const expected = papers[i];
      assert.equal(id,String(i+1).padStart(2,"0"));
      assert.equal(id,data);
      assert.ok(body.includes('href="'+expected.sources[0].url+'"'));
      assert.ok(body.includes('href="./research.html#'+expected.id+'"'));
      const raw = new URL(body.match(/class="raw"[^>]*? href="([^"]+)"/)[1],url).href;
      assert.equal(raw,base+dir+id+"-"+lang+".txt");
      assert.ok(pdf.includes("/URI ("+raw+")"));
    }
  });

  test(lang+" batch and copy inputs contain exactly the CLI prompt, including the edition and terminal newline", () => {
    assert.equal(rows.length,9);
    assert.equal(Object.keys(plain).length,rows.length);
    assert.equal(new Set(rows.map(row=>row.id)).size,rows.length);
    for (const [i,item] of papers.entries()) {
      const n = String(i+1).padStart(2,"0");
      const input = read(dir+n+"-"+lang+".txt");
      assert.deepEqual(rows[i],{id:item.id,input});
      assert.equal(plain[n][lang],input);
      assert.equal(input,item.prompt[lang]+"\n");
      assert.deepEqual(input.match(/https?:\/\/\S+/g),[item.sources[0].url]);
      assert.doesNotMatch(input,/\/contributions\/|#discovery|paper-readings\.json|^\s*(?:Answer key|参考答案)/im);
    }
  });
}
