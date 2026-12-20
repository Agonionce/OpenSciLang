"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const read = file => fs.readFileSync(path.join(__dirname,"..",file),"utf8");
const atlas = require("../atlas.json");
const flags = require("../atlas-flags.json");
const releaseFlags = require("../tools/atlas-2026-12-19-flags.json");
const P = require("../web/papers/paper-source.js");
const {revision,papers} = require("../paper-readings.json");
const rows = Object.values(papers).flat();
const byTask = new Map(atlas.tasks.map(t=>[t.id,t]));
const bySource = new Map(atlas.sources.map(s=>[s.id,s]));
const pool = file => JSON.parse(read(file).match(/<script id="paper-pool" type="application\/json">(.*?)<\/script>/)[1]);

test("draw metadata matches every pinned primary DOI without carrying submission content", () => {
  assert.match(revision,/^[a-f0-9]{40}$/);
  const docs = read("docs/atlas-data.md");
  const total = Object.keys(papers).length;
  assert.ok(docs.includes("/tree/"+revision+"/contributions"));
  assert.ok(docs.includes(rows.length+" public submissions"));
  assert.ok(docs.includes(total+" primary DOIs"));
  assert.ok(docs.includes(total+" 篇论文的 "+rows.length+" 份投稿"));
  const titles = {}, eligible = [];
  for (const [doi,notes] of Object.entries(papers)) {
    assert.ok(notes.length);
    for (const note of notes) {
      assert.match(note.path,/^contributions\/[a-z0-9_-]+\/[a-z0-9-]+\.json$/);
      const task = byTask.get(note.path.split("/")[1]);
      const ref = bySource.get(task.source);
      assert.equal(P.source(ref.url).id,doi);
      assert.ok(["replication","counterexample","negative-result","proposal"].includes(note.kind));
      assert.ok(note.summary.trim().length);
      titles[doi] = ref.title;
    }
    if (!flags[notes[0].path.split("/")[1]]) eligible.push(doi);
  }
  assert.equal(new Set(rows.map(r=>r.path)).size,rows.length);
  assert.equal(new Set(eligible.map(doi=>doi.toLowerCase())).size,eligible.length);
  const submissions = eligible.flatMap(doi=>papers[doi]).length;
  assert.ok(docs.includes(eligible.length+" papers with "+submissions+" submissions"));
  assert.ok(docs.includes("可抽 "+eligible.length+" 篇，对应 "+submissions+" 份投稿"));
  assert.equal(total - eligible.length,5);
  assert.ok(eligible.includes("10.3390/rs11010005"));
  assert.ok(eligible.includes("10.5194/amt-15-1373-2022"));
  assert.equal(papers["10.3390/math11112573"].length,2);
  assert.equal(papers[P.example].length,2);
  for (const prefix of ["","zh/"]) {
    const draw = pool(prefix+"paper.html"), filter = pool(prefix+"explorer.html");
    assert.deepEqual(draw,{revision,titles,eligible:draw.eligible});
    assert.deepEqual(filter,{revision,eligible:draw.eligible});
    assert.deepEqual([...draw.eligible].sort(),eligible.sort());
    assert.ok(read(prefix+"index.html").includes("paper.html#draw"));
    for (const page of ["paper","explorer"]) {
      const html = read(prefix+page+".html");
      for (const note of rows) assert.ok(!html.includes(note.path) && !html.includes(note.summary));
    }
  }
});

test("the live exclusions add three publisher editorials and keep release flags intact", () => {
  for (const [id,note] of Object.entries(releaseFlags)) assert.deepEqual(flags[id],note);
  const extra = Object.keys(flags).filter(id=>!releaseFlags[id]);
  assert.deepEqual(extra.map(id=>bySource.get(byTask.get(id).source).url).sort(),[
    "https://doi.org/10.3390/cryst11101171", "https://doi.org/10.3390/fluids9090207",
    "https://doi.org/10.3390/w13243598"
  ]);
  assert.ok(extra.every(id=>flags[id].flag==="editorial" && flags[id].basis==="publisher"));
});

test("one equal interval per paper, stable shares and no hints even on Windows", () => {
  const {eligible} = pool("paper.html");
  const current = P.source(eligible[0].toUpperCase());
  for (const lang of ["en","zh"]) {
    const template = read("prompts/paper-"+lang+".txt").replaceAll("\r\n","\n");
    const instructions = template.slice(template.indexOf("\n\n"));
    for (const [i,doi] of eligible.entries()) {
      const picked = P.drawOne(eligible,null,()=>(i+0.5)/eligible.length);
      assert.equal(picked.id,doi);
      const shared = new URL(P.link(picked,lang));
      assert.deepEqual(P.fromHash(shared.hash),picked);
      assert.ok(!shared.href.includes("#draw"));
      for (const eol of ["\n","\r\n"]) {
        const prompt = P.task(picked,template.replaceAll("\n",eol));
        const expected = doi===P.example ? template : picked.url + instructions;
        assert.equal(prompt,expected.replaceAll("\n",eol));
        assert.equal(prompt.match(/https:\/\/\S+/g).length,1);
        assert.doesNotMatch(prompt,/contributions\/|github\.com|paper-readings/);
      }
    }
  }
  assert.equal(P.drawOne(eligible,current,()=>0).id,eligible[1]);
  assert.equal(P.drawOne(eligible.slice(0,1),current),null);
  assert.throws(()=>P.task(P.source("10.1234/abc"),"no instructions"),/Missing/);
});
