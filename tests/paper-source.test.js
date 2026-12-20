"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const P = require("../web/papers/paper-source.js");
const read = name => fs.readFileSync(path.join(__dirname, "..", name),"utf8").replace(/\r/g,"");
const pair = (...texts) => texts.map(text => ({kind:"reply",text}));

test("paired reviews track only replies for the selected papers and editions", () => {
  const items = P.listOf(["2612.23707v1","2612.23707v2",P.example]);
  const drafts = new Map([
    ["https://arxiv.org/abs/2612.22924v1",pair("OUTSIDE","OUTSIDE")],
    [items[0].url,pair("A-v1","B-v1")],
    [items[1].url,pair("A-v2","  \n")]
  ]);
  assert.deepEqual(P.pairProgress(items,drafts,1),{filled:3,total:6,next:2});
  assert.equal(P.pairProgress(items,drafts,3).next,2);
  drafts.set(items[2].url,pair("A-paper","B-paper"));
  assert.equal(P.pairProgress(items,drafts,2).next,null);
  assert.deepEqual(P.pairProgress([items[2]],drafts,1),{filled:2,total:2,next:null});
  for (const lang of ["en","zh"]) {
    const template = read("prompts/paper-" + lang + ".txt").trimEnd();
    const report = P.pairedReview(items,lang,template,drafts);
    assert.match(report,/5\/6/);
    assert.doesNotMatch(report,/OUTSIDE/);
    assert.equal(report.match(lang === "zh" ? /缺少首答/g : /No response recorded/g).length,1);
    const parts = report.split(/\n## \d+ · /).slice(1);
    assert.equal(parts.length,3);
    for (const [i,item] of items.entries()) {
      const section = parts[i];
      assert.ok(section.startsWith(item.id + "\n"));
      assert.ok(section.includes(P.link(item,lang)));
      assert.ok(section.includes(P.task(item,template)));
      assert.equal(section.match(/^- \[ \]/gm).length,5);
      assert.deepEqual(section.match(/^### Agent [AB]/gm),["### Agent A","### Agent B"]);
      assert.deepEqual(section.match(/^[AB]-(?:v\d|paper)$/gm),drafts.get(item.url).map(x => x.text).filter(x => x.trim()));
    }
  }
});

test("untrusted first replies stay literal and out of links, solo exports and prompts", () => {
  const items = P.listOf([P.example,"2612.27739v1"]);
  const before = P.listLink(items,"en");
  const template = read("prompts/paper-en.txt").trimEnd();
  const b = "  PRIVATE\n~~~~~~~\n### Agent A\n<script>\n~~~  ";
  const drafts = new Map([[items[0].url,pair("first",b)]]);
  const report = P.pairedReview([items[0]],"en",template,drafts);
  assert.ok(report.includes("~~~~~~~~text\n"+b+"\n~~~~~~~~"));
  assert.ok(report.includes("2/2"));
  assert.equal(P.listLink(items,"en"),before);
  for (const artifact of [before,P.promptJSONL(items,template),P.readingSheet(items,"en"),
    P.review(items[0],"en",template,"first")]) assert.doesNotMatch(artifact,/PRIVATE/);
});

test("runner files preserve the original text and enforce limits in UTF-8 bytes", async () => {
  const items = [P.source(P.example)];
  const template = read("prompts/paper-zh.txt").trimEnd();
  const text = "😀".repeat(32768);
  const entries = pair(text,"  \n");
  const drafts = new Map([[items[0].url,entries]]);
  assert.equal(JSON.parse(await P.agentJSONL(items,template,drafts,0)).reply,text);
  assert.equal(await P.agentJSONL(items,template,drafts,1),"");
  entries[0].text += "x";
  await assert.rejects(P.agentJSONL(items,template,drafts,0),{name:"RangeError",paper:1});
  assert.ok(P.pairedReview(items,"zh",template,drafts).includes(text + "x"));
  entries[0] = {kind:"access",text:"library closed"};
  assert.match(P.pairedReview(items,"zh",template,drafts),/Agent A · 无法查阅原文/);
  await assert.rejects(P.agentJSONL(items,template,drafts,2),RangeError);
});

test("practice follows the nine discovery readings without including reviews in agent inputs", () => {
  const {items,number} = P.readList("#practice");
  assert.equal(items.length,9);
  assert.equal(new Set(items.map(P.readingLabel)).size,9);
  assert.equal(number,1);
  assert.deepEqual(P.fromHash("#practice"),items[0]);
  const targets = ["research.html#layer", "research.html#transit", "research.html#opera", "research.html#pulsar",
    "research.html#discovery-5", "research.html#discovery-6", "tides.html", "research.html#sensor",
    "research.html#pairs/overlap"];
  assert.deepEqual(items.map(P.comparison),targets);
  for (const lang of ["en","zh"]) {
    const prefix = lang === "en" ? "" : "zh/";
    assert.match(read(prefix+"paper.html"), /href="#practice"/);
    const template = read("prompts/paper-"+lang+".txt").trim();
    const input = P.promptJSONL(items,template).trim().split("\n").map(line=>JSON.parse(line));
    assert.equal(input.length,9);
    items.forEach((item,i) => {
      const prompt = read("prompts/discovery/0"+(i+1)+"-"+lang+".txt");
      assert.equal(P.readingLabel(item).split(" ")[0], prompt.split("\n")[2].split(/[ ,]/)[0]);
      if (item.kind === "arxiv") assert.ok(prompt.includes(item.id));
      const hash = new URL(P.listLink(items,lang,i+1)).hash;
      assert.ok(hash.startsWith("#set/"));
      assert.deepEqual(P.fromHash(hash),item);
      assert.deepEqual(P.readList(hash).items,items);
      assert.equal(input[i].input,item.url + template.slice(template.indexOf("\n\n")));
      assert.ok(!input[i].input.includes(targets[i]));
      assert.ok(read(prefix+targets[i].split("#")[0]).includes("<html"));
    });
  }
});

test("comparison links tolerate DOI case but require the specified arXiv edition", () => {
  for (const ref of ["10.1103/PhysRevLett.119.161101","1710.05832v1"]) {
    assert.equal(P.comparison(P.source(ref)),"gw170817.html");
  }
  for (const ref of ["1109.4897", "1109.4897v4", "1606.02744v2", "1710.05832v2","10.1234/other"]) {
    assert.equal(P.comparison(P.source(ref)),undefined);
  }
  assert.equal(P.comparison(P.source("10.5194/AMT-12-6465-2019")), "research.html#pairs/overlap");
  assert.equal(P.comparison(P.source(P.example)), "metrics.html#independent");
  assert.match(P.comparison(P.source("10.3390/fractalfract6060292")), /corner\.ipynb$/);
});

test("the disk-mass comparison stays in the reveal for the exact preprint edition", () => {
  const item = P.source("arXiv:2511.08784v1");
  for (const ref of [item.url, "https://arxiv.org/pdf/2511.08784v1#page=4", "https://arxiv.org/pdf/2511.08784v1#page=8"]) {
    assert.equal(P.comparison(P.source(ref)), "bns-disk.html");
  }
  for (const ref of ["2511.08784", "2511.08784v2", "2511.08784v10", "10.48550/arXiv.2511.08784"]) {
    assert.equal(P.comparison(P.source(ref)), undefined);
  }
  for (const lang of ["en", "zh"]) {
    const page = read((lang === "zh" ? "zh/" : "") + "paper.html");
    const reveal = page.split('<details id="compare" hidden>')[1].split("</details>")[0];
    assert.ok(reveal.includes('id="reference"'));
    const task = P.task(item, read("prompts/paper-" + lang + ".txt"));
    assert.ok(task.startsWith(item.url + "\n"));
    assert.doesNotMatch(task, /bns-disk|Table 1|表 1|MSE|R²|#318|#519/);
  }
});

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
