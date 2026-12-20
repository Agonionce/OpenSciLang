"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const P = require("../web/papers/paper-source.js");

test("an existing 1,800-character list opens its tenth paper in both languages", () => {
  const ids = Array.from({length:10}, (_,i) => "10.1234/" + i + "a".repeat(i ? 167 : 171));
  const items = P.listOf(ids);
  for (const lang of ["en","zh"]) {
    const first = new URL(P.listLink(items,lang)).hash;
    assert.equal(first.length,1800);
    const last = new URL(P.listLink(P.readList(first).items,lang,10)).hash;
    assert.equal(last.length,1801);
    assert.deepEqual(P.fromHash(last),items[9]);
    assert.equal(P.readList(first + "x"),null);
    assert.equal(P.readList(last + "x"),null);
  }
});
const {tasks,sources} = require("../atlas.json");
const flags = require("../atlas-flags.json");
const ids = ["10.3390/axioms12040348", "10.5194/acp-19-5005-2019", "10.3390/math10142455"];

test("RIS accepts explicit DOI fields only and preserves order, case and punctuation", () => {
  const text = [
    "\uFEFFTY  - JOUR", "TI  - Personal note", "DO  - 10.1234/A(B)/C;D:7",
    "N1  - 10.1000/private", "   DO  - 10.9999/private", "ER  - ",
    "TY  - JOUR","DO  - https://doi.org/10.1234/a%28B%29/c%3Bd%3A7","ER  -",
    "TY  - JOUR","DO  - doi:10.3390/RS11010005", "DO  - 10.3390/rs11010005","ER  - "
  ];
  for (const sep of ["\n","\r\n","\r"]) {
    const result = P.readRIS(text.join(sep));
    assert.deepEqual(result,{ids:["10.1234/A(B)/C;D:7","10.3390/RS11010005"],duplicates:1,skipped:0});
    for (const lang of ["en","zh"]) {
      const share = P.listLink(P.listOf(result.ids),lang);
      assert.ok(!share.includes("private"));
      assert.deepEqual(P.readList(new URL(share).hash).items.map(x=>x.id),result.ids);
    }
  }
});

test("RIS drops partial, ambiguous, non-DOI and unsupported records without scanning prose", () => {
  const data = [
    "DO  - 10.1000/orphan","ER  -","TY  - JOUR","DO  - 10.2000/a",
    "TY  - JOUR","UR  - https://doi.org/10.2000/b","ER  -",
    "TY  - JOUR","DO  - 10.2000/c","DO  - 10.2000/d","ER  -",
    "TY  - JOUR","DO  - arXiv:2301.12345","ER  -",
    "TY  - JOUR","DO  - 10.2000/<script>","ER  -",
    "TY  - JOUR","DO  - 10.2000/ok","ER  -",
    "TY  - JOUR","DO  - 10.2000/incomplete"
  ];
  assert.deepEqual(P.readRIS(data.join("\n")),{ids:["10.2000/ok"],duplicates:0,skipped:6});
  assert.deepEqual(P.readRIS("10.1234/foo").ids,[]);
  for (const value of [null,"a\0b","x".repeat(P.risBytes+1)]) assert.equal(P.readRIS(value),null);
});

test("each Atlas primary DOI survives single and classroom links in both languages", () => {
  const papers = sources.map(s=>P.source(s.url));
  assert.equal(papers.length,10000);
  assert.ok(papers.every(item => item && item.kind === "doi"));
  assert.equal(new Set(papers.map(item=>item.id.toLowerCase())).size, papers.length);
  assert.equal(new Set(tasks.map(t=>t.source)).size,papers.length);
  const references = new Set(sources.map(s=>s.id));
  assert.ok(tasks.every(t=>references.has(t.source)));
  const byId = new Map(sources.map((s,i)=>[s.id,papers[i]]));
  const flagged = new Map(tasks.filter(t=>flags[t.id]).map(t=>[t.source,flags[t.id]]));
  const pool = P.eligible(tasks.map(task=>({task,paper:byId.get(task.source)})), flagged);
  assert.equal(pool.length,tasks.length - Object.keys(flags).length);
  assert.ok(pool.every(r=>!flags[r.task.id]));
  assert.ok(pool.some(r=>flagged.has(r.task.compare)), "only primary sources are assigned");
  for (const lang of ["en","zh"]) {
    for (const item of papers) {
      assert.deepEqual(P.fromHash(new URL(P.link(item,lang)).hash),item);
    }
    for (let i=0;i<papers.length;i+=20) {
      const items = papers.slice(i,i+20);
      const hash = new URL(P.listLink(items,lang,20)).hash;
      assert.deepEqual(P.readList(hash),{items,number:20});
      assert.deepEqual(P.fromHash(hash),items[19]);
    }
  }
});

test("one set supports stable assignment numbers, independent paper links and a plain handout", () => {
  const list = P.listOf([...ids, "https://arxiv.org/pdf/astro-ph/0206228v1.pdf", "10.1234/a(b)"]);
  for (const lang of ["en","zh"]) {
    const sheet = P.readingSheet(list,lang);
    for (const [i,item] of list.entries()) {
      const url = new URL(P.listLink(list,lang,i+1));
      assert.deepEqual(P.readList(url.hash),{items:list,number:i+1});
      assert.ok(sheet.includes(P.link(item,lang)));
      const prompt = P.task(P.fromHash(url.hash),"Title\nurl\n\nInstructions");
      if (i) assert.equal(prompt,item.url+"\n\nInstructions");
      assert.doesNotMatch(prompt,/#set|#p\/|task-|github/);
    }
    assert.equal(sheet.match(/#set\//g).length,1);
    assert.equal(sheet.match(/#p\//g).length,list.length);
    assert.doesNotMatch(sheet,/atlas|task-|0\.980434|1\.051006/i);
  }
});

test("reject ambiguous identifiers, partial lists, oversize URLs and invalid selections", () => {
  assert.equal(P.listOf([ids[0],ids[0].toUpperCase()]),null);
  assert.equal(P.listOf([ids[0],"https://doi.org/"+ids[0]]),null);
  assert.equal(P.listOf(ids.slice(0,1)),null);
  assert.equal(P.listOf(sources.slice(0,21).map(s=>s.url)),null);
  assert.equal(P.listLink(P.listOf(ids),"en",0),null);
  assert.equal(P.listLink(P.listOf(ids),"en",4),null);
  const tooLong = P.listOf(Array.from({length:10},(_,i)=>"10.1234/"+i+"a".repeat(200)));
  assert.equal(P.listLink(tooLong,"zh"),null);
  const valid = new URL(P.listLink(P.listOf(ids),"en")).hash;
  for (const text of [valid+",", valid+",%zz", valid+",javascript:run", valid+",%0ajoin",
    valid.replace("/1/","/0/"),valid.replace("/1/","/4/"),"#set/1/10.1234%2Fx",
    "#set/1/10.1234%2Fx,10.1234%2FX", "#set/1/10.1234%2Fx,doi:10.1234%2Fy"]) {
    assert.equal(P.readList(text),null,text);
    assert.equal(P.fromHash(text),null,text);
  }
});

test("drawing samples without replacement across the whole filtered pool", () => {
  const pool = Array.from({length:100}, (_,i)=>i);
  assert.deepEqual(P.draw(pool,3,()=>0),[0,1,2]);
  assert.deepEqual(P.draw(pool,3,()=>0.999),[99,0,1]);
  assert.deepEqual(pool, Array.from({length:100}, (_,i)=>i));
  assert.equal(new Set(P.draw(pool,20)).size,20);
  for (const n of [0,1,2.5,21,101,NaN]) assert.deepEqual(P.draw(pool,n),[]);
  assert.deepEqual(P.draw([1],2),[]);
});

test("agent exports reproduce the source tasks in list order and leave private fields out", () => {
  const fs = require("node:fs"), path = require("node:path");
  const imported = P.readBibTeX([
    '@article{private, note="10.1234/secret", doi={10.1234/A(B)}}',
    '@misc{private2, eprint={astro-ph/0206228v1}, archivePrefix="arXiv", file={private.pdf}}',
    '@article{private3, title={secret}, doi={10.3390/axioms12040348}}'
  ].join("\n"));
  const items = P.listOf(imported.ids);
  assert.deepEqual(items.map(x => x.id), ["10.1234/A(B)", "astro-ph/0206228v1", P.example]);
  for (const lang of ["en","zh"]) {
    const template = fs.readFileSync(path.join(__dirname,"../prompts/paper-"+lang+".txt"),"utf8").replace(/\r\n/g,"\n").trimEnd();
    const active = P.readList(new URL(P.listLink(items,lang,2)).hash);
    const data = P.promptJSONL(active.items,template);
    assert.ok(data.endsWith("\n"));
    assert.doesNotMatch(data,/private|secret|paper-readings|#set\/|github\.com|contributions\//i);
    const rows = data.trimEnd().split("\n").map(line => JSON.parse(line));
    assert.deepEqual(rows,items.map((item,i) => ({id:"paper-0"+(i+1),input:P.task(item,template)})));
    assert.equal(rows[2].input,template);
    for (const [i,row] of rows.entries()) {
      assert.deepEqual(row.input.match(/https:\/\/\S+/g), [items[i].url]);
    }
    const full = P.listOf(Array.from({length:P.limit},(_,i) => "10.1234/item"+i));
    const last = JSON.parse(P.promptJSONL(full,template).trimEnd().split("\n").at(-1));
    assert.equal(last.id, "paper-20");
  }
});

test("printed exercises and launch links address the same ordered papers", () => {
  const fs = require("node:fs"), path = require("node:path");
  const read = name => fs.readFileSync(path.join(__dirname, "..", name),"utf8");
  const items = P.listOf(ids);
  assert.deepEqual(P.readRIS(read("lesson/club.ris")),{ids,duplicates:0,skipped:0});
  assert.deepEqual(P.readBibTeX(read("lesson/club.bib")),{ids,duplicates:0,skipped:0});
  for (const lang of ["en","zh"]) {
    const page = read((lang==="zh"?"zh/":"")+"paper.html");
    assert.ok(page.includes('href="'+(lang==="zh"?"../":"./")+'lesson/club.ris"'));
    assert.ok(page.includes('href="'+(lang==="zh"?"../":"./")+'lesson/club.bib"'));
    for(const [,id] of read("web/papers/paper.js").matchAll(/get\("((?:ris|bib|save-)[^"]*)"\)/g)) assert.ok(page.includes('id="'+id+'"'),id);
    assert.ok(read(lang==="en" ? "README.md" : "README.zh-CN.md").includes(lang==="en" ? "paper.html?lang=en#ris" : "zh/paper.html#ris"));
    const link = P.listLink(items, lang);
    const sheet = read("lesson/club-"+lang+".html");
    assert.ok(sheet.includes('class="scan" href="'+link+'"'));
    assert.ok(read("lesson/README.md").includes(link));
    assert.ok(read(lang==="en" ? "README.md" : "README.zh-CN.md").includes(link));
    assert.deepEqual([...sheet.matchAll(/href="([^"]+#p\/[^"]+)"/g)].map(m=>m[1]),items.map(i=>P.link(i,lang)));
    const pdf = fs.readFileSync(path.join(__dirname, "../lesson/club-"+lang+".pdf")).toString("latin1");
    assert.ok(pdf.startsWith("%PDF-") && pdf.includes(link) && !pdf.includes("file://"));
    assert.equal(pdf.match(/\/Type\s*\/Page\b/g).length,1);
    for (const src of items) assert.ok(pdf.includes(P.link(src,lang)));
  }
});
