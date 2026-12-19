"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const P = require("../paper-source.js");
const read = name => fs.readFileSync(path.join(__dirname, "..", name),"utf8").replace(/\r/g,"");

test("DOIs retain case and punctuation, leaving browser tracking and fragments behind", () => {
  const doi = P.source("10.1016/A(B)/C;D:7");
  assert.equal(doi.url, "https://doi.org/10.1016/A%28B%29/C%3BD%3A7");
  for (const raw of [" doi: 10.1016/A(B)/C;D:7 ", doi.url, "http://dx.doi.org/10.1016/A(B)/C;D:7?src=x#p2"])
    assert.deepEqual(P.source(raw), doi);
  for (const lang of ["en","zh"]) {
    const markdown = P.badge(doi,lang);
    assert.match(markdown, /^\[!\[.+\]\(https:\/\/ephemeral6\.github\.io\/OpenSciLang\/art\/audit-(en|zh)\.svg\)\]\(https:\/\/[^()]+\)$/);
    assert.ok(markdown.endsWith("(" + P.link(doi,lang) + ")"));
  }
});

test("arXiv editions retain the exact requested version across historical formats", () => {
  for (const id of ["astro-ph/0206228v1","math.GT/0309136","0704.0001v2","1412.9999","1501.00001","2105.01234v12"]) {
    const item = P.source(id);
    assert.equal(item.url, "https://arxiv.org/abs/" + id);
    for (const raw of ["arXiv:"+id,"https://arxiv.org/pdf/"+id+".pdf#page=2","https://arxiv.org/html/"+id,item.url])
      assert.deepEqual(P.source(raw),item);
  }
});

test("unsupported forms do not silently switch to the default paper", () => {
  for (const raw of [null, "", "abc", "10.1/ABC", "10.1111/", "10.3390/../x", "10.1234/a\\b", "10.1234/x\nrun",
    "javascript:alert(1)", "https://doi.org.evil.test/10.1234/hi", "https://arxiv.org@other.test/abs/1901.00004",
    "https://doi.org/10.1245/%0D%0Ax", "https://doi.org/10.1000/%2e%2e/x","10.1000/x<svg>", "DOI:2301.12345",
    "arxiv:10.1234/a", "0703.1245", "1410.12345","1501.1234","2400.12345", "2401.00000","1701.12345v0",
    "abc/0712012", "https://arxiv.org/abs/10.1111/b", "https://doi.org/2301.12345", "1".repeat(1025)]) {
    assert.equal(P.source(raw),null,String(raw));
  }
  assert.equal(P.fromHash("").id,P.example);
  for (const hash of ["#p/%", "#p/", "#other", "#p/%00test", "#p/"+ "1".repeat(1025)])
    assert.equal(P.fromHash(hash),null);
});

test("the share link and badge identify only a paper, never the draft", () => {
  for (const lang of ["en","zh"]) {
    const template = read("prompts/paper-" + lang + ".txt").trimEnd();
    const page = read((lang === "zh" ? "zh/" : "") + "paper.html");
    assert.ok(page.includes(template));
    const chosen = [P.example,"10.5194/acp-19-5005-2019","10.1016/A(B)/C;D:7","astro-ph/0206228v1","2301.12345v2"];
    for (const id of chosen) {
      const src = P.source(id);
      const link = P.link(src,lang);
      assert.deepEqual(P.fromHash(new URL(link).hash),src);
      const task = P.task(src,template);
      assert.deepEqual(task.match(/https:\/\/\S+/g),[src.url]);
      assert.doesNotMatch(task,/github\.com|#p\/|0\.980434|1\.051006|Figure 9|图 9/);
      if (id === P.example) assert.equal(task,template);
      else assert.ok(!task.includes(P.example));
      const reply = "DRAFT\n~~~\n# Heading\n<script>\n~~~~~";
      const report = P.review(src,lang,task,reply);
      assert.ok(report.includes("~~~~~~text\n"+reply+"\n~~~~~~"));
      assert.equal(report.match(/^- \[ \]/gm).length,5);
      assert.ok(report.includes(link));
      assert.ok(!P.badge(src,lang).includes("DRAFT"));
    }
  }
});
