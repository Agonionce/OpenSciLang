"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {spawnSync} = require("node:child_process");
const R = require("../research-core.js");
const A = require("../attempts.js");
const read = name => fs.readFileSync(path.resolve(__dirname,"..",name),"utf8");
const raw = read("evals/first-answers.jsonl");
const rows = raw.trim().split(/\r?\n/).map(s=>JSON.parse(s));
const jsonl = records => records.map(row=>JSON.stringify(row)).join("\n");
const altered = reply => jsonl([{...rows[0],reply}]);

test("batch inputs are the full bilingual prompts with only the transport format appended", () => {
  for (const lang of ["en","zh"]) {
    assert.deepEqual(A.tasks(lang).map(q=>q.id),rows.map(r=>r.id));
    assert.deepEqual(A.tasks(lang).map(q=>q.metadata.level),[2,2,3,3,4,4]);
    for (const q of A.tasks(lang)) {
      assert.ok(q.input.startsWith(R.prompt(q.id,lang) + "\n\n"));
      assert.equal(q.input.split(A.marker).length,2);
      assert.equal(q.metadata.version,R.version);
      assert.equal(q.metadata.lang,lang);
    }
    const set = A.replay(jsonl(rows.map(row=>({...row,lang}))),lang);
    assert.equal(set.summary.total,6);
    assert.equal(set.summary.certificates,6);
    assert.equal(set.summary.awaitingReview,6);
    assert.ok(!("score" in set.summary));
    for (const row of rows) {
      const packet = set.packet(row.id);
      assert.deepEqual(R.open(JSON.stringify(packet),lang),packet);
      assert.equal(set.reply(row.id),row.reply);
      assert.ok(!JSON.stringify(set.summary).includes(packet.derivation));
    }
  }
});

test("replay preserves the denominator, timeouts and partial evidence", () => {
  const [first,...rest] = rows;
  const noText = first.reply.slice(first.reply.indexOf(A.marker));
  const failed = (i,error) => ({id:rest[i].id,lang:"en",version:R.version,error});
  const run = A.replay(jsonl([failed(0,"timeout"),{...first,reply:noText},failed(1,"error"),
    {...rest[3],reply:"No answer"},rest[4]]),"en");
  assert.equal(run.summary.total,6);
  assert.equal(run.summary.replies,3);
  assert.equal(run.summary.certificates,2);
  assert.equal(run.summary.awaitingReview,1);
  assert.deepEqual(run.summary.results.map(x=>x.status),
    ["missing-proof","timeout","error","missing","invalid","review"]);
  assert.throws(()=>run.packet(first.id));
  assert.throws(()=>run.packet("starter"));
  const empty = A.replay("","zh").summary;
  assert.equal(empty.total,6);
  assert.ok(empty.results.every(r => r.status==="missing"));
});

test("do not repair bad certificates, duplicate fields or ambiguously framed answers", () => {
  const ok = rows[0].reply;
  for (const text of [ok+ok,ok+"extra",ok.replace(A.marker,""),ok.replace("218428","218428.0"),
    ok.replace("218428","218428.000000000001"),ok.replace("218428","2.18428e5"),
    ok.replace('{"drive"','{"dr\\u0069ve":[],"drive"'),"X".repeat(65550)+"\n"+A.marker+"\n{}"]) {
    assert.equal(A.replay(altered(text),"en").summary.results[0].status,"invalid");
  }
  assert.equal(A.replay(altered(ok.replace("218428","218420")),"en").summary.results[0].status,"incorrect");
  assert.equal(A.replay(altered(ok.replaceAll("\n","\r\n")),"en").summary.results[0].status,"review");
});

test("reject cherry-picking, mixed languages and unrecognized or oversized envelopes", () => {
  for(const bad of [
    raw + "\n" + JSON.stringify(rows[0]), raw.replace('{"id"','{"\\u0069d":1,"id"'),
    raw.replace("pulse-lock","starter"), raw.replace(R.version,"research-2"),
    raw.replace('"lang":"en"','"lang":"zh"'), raw.replace("pulse-lock","unknown"),
    jsonl([{...rows[0],score:100}]),jsonl([{...rows[0],error:"timeout"}]),"null","{}",
    altered("测".repeat(180000))," ".repeat(A.fileLimit+1)
  ]) assert.throws(()=>A.replay(bad,"en"));
});

test("a false interpolation argument and a correct one carry the same valid certificate", () => {
  const cert = read("replay.js").match(/const cert = '([^']+)'/)[1];
  const calc = k => {
    const v = 0.6*30 - k;
    const x = 30+v;
    return 5*x*x+3*(x-v)**2;
  };
  assert.equal((calc(41)+calc(55))/2 - calc(48),245);
  for (const energy of [2945,2700]) {
    const result = R.inspect("switched-oscillator","en",cert,"Midpoint energy equals "+energy);
    assert.equal(result.status,"review");
  }
});

test("CLI replays the published file from a different directory", () => {
  const cli = (...args) => spawnSync(process.execPath,[require.resolve("../attempts.cjs"),...args],
    {cwd:__dirname,encoding:"utf8"});
  const input = "../evals/first-answers.jsonl";
  assert.deepEqual(JSON.parse(cli("check","en",input).stdout),A.replay(raw,"en").summary);
  assert.equal(cli("check","zh",input).status,2);
  assert.equal(R.open(cli("packet","en",input,"entropy-flux").stdout,"en").id,"entropy-flux");
  assert.deepEqual(cli("tasks","zh").stdout.trim().split("\n").map(s=>JSON.parse(s)),A.tasks("zh"));
});

test("the browser and the bilingual sites include review and pilot links", () => {
  for (const name of ["replay.html","zh/replay.html"]) {
    const html=read(name);
    for (const [,id] of read("replay.js").matchAll(/\$\("([^"]+)"\)/g)) assert.ok(html.includes('id="'+id+'"'),id);
    for (const src of ["attempts.js","research-core.js","replay.js"]) assert.ok(html.includes(src));
  }
  for(const name of ["README.md","README.zh-CN.md","index.html","zh/index.html","research.html","zh/research.html"])
    assert.ok(read(name).includes("replay.html"),name);
});
