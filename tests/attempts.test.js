"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {spawnSync} = require("node:child_process");
const R = require("../web/research/research-core.js");
const A = require("../web/research/attempts.js");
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

test("the UTF-8 line limit applies before skipping whitespace-only records", () => {
  const blank = " ".repeat(524288);
  assert.equal(A.replay(blank + "\r\n" + raw,"en").summary.awaitingReview,6);
  for (const line of [blank + " ", "\u3000".repeat(174763)]) {
    assert.throws(() => A.replay(line + "\n" + raw,"en"), /512 KiB/);
  }
});

test("the delimiter accepts CRLF but leaves the proof and raw certificate unchanged", () => {
  const proof = "Line 1\r\nLine 2";
  const cert = rows[0].reply.split(A.marker + "\n")[1].trim();
  const attempt = (p, c) => A.replay(altered(p + "\r\n" + A.marker + "\r\n" + c), "en");
  assert.equal(attempt(proof, cert).packet(rows[0].id).derivation, proof);
  assert.equal(attempt("a\r\n".repeat(26000), cert).summary.results[0].status, "invalid");
  assert.equal(attempt(proof, cert + "\r\n".repeat(33000)).summary.results[0].status, "invalid");
  assert.equal(attempt("a".repeat(R.limit), cert).summary.results[0].status, "review");
});

test("valid certificates stay counted if JSON escaping overflows the review packet", t => {
  const row = rows[0];
  const cert = row.reply.split(A.marker + "\n")[1].trim();
  const base = Buffer.byteLength(JSON.stringify(R.packet(row.id, "en", cert, "A")));
  const available = R.packetLimit - base;
  // One byte of U+0000 in the proof takes six ASCII bytes in JSON.
  const proof = "A" + "\0".repeat(Math.floor(available / 6)) + "x".repeat(available % 6);
  const batch = p => jsonl([{...row,reply:p + "\n" + A.marker + "\n" + cert},...rows.slice(1)]);
  const good = batch(proof), tooLarge = batch(proof + "x");
  assert.ok(Buffer.byteLength(proof) + 1 < R.limit);
  const blocked = A.replay(tooLarge, "en");
  assert.equal(blocked.summary.results[0].status, "packet-too-large");
  assert.equal(blocked.summary.certificates, 6);
  assert.equal(blocked.summary.awaitingReview, 5);
  assert.throws(() => blocked.packet(row.id));

  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "osl-packet-"));
  t.after(() => fs.rmSync(tmp, {recursive:true, force:true}));
  const cli = (name,...args) => spawnSync(process.execPath,[require.resolve("../" + name + ".cjs"),...args],
    {cwd:tmp,encoding:"utf8"});
  const write = (name, data) => fs.writeFileSync(path.join(tmp,name), data);
  write("batch", tooLarge);
  write("cert", cert);
  write("proof", proof + "x");
  assert.equal(cli("attempts", "check", "en", "batch").status, 1);
  assert.equal(cli("research", "check", row.id, "en", "cert", "proof").status, 1);
  write("batch", good);
  write("proof", proof);
  for (const result of [cli("attempts", "packet", "en", "batch", row.id),
    cli("research", "pack", row.id, "en", "cert", "proof")]) {
    assert.equal(result.status, 0, result.stderr);
    assert.equal(Buffer.byteLength(result.stdout), R.packetLimit);
    assert.equal(R.open(result.stdout, "en").derivation, proof);
  }
});

test("a false interpolation argument and a correct one carry the same valid certificate", () => {
  const cert = read("web/research/replay.js").match(/const cert = '([^']+)'/)[1];
  // Represent each step with a common denominator of 30. The state returns
  // to its line after two steps, scaled by -729/900.
  const {state, word} = JSON.parse(cert);
  const end = word.reduce(([x, v], k) => {
    const w = 18*v - k*x;
    return [30*x + w, w];
  }, state);
  assert.deepEqual(end, state.map(x => -729*x));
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
  for (const args of [[], ["--help"], ["tasks"], ["unknown"], ["check", "en"]]) {
    const r = cli(...args);
    assert.equal(r.status, 2);
    assert.match(r.stderr, /node attempts\.cjs tasks en\|zh/);
  }
  const badLang = cli("tasks", "fr");
  assert.equal(badLang.status, 2);
  assert.match(badLang.stderr, /Use en or zh/);
});

test("the browser and the bilingual sites include review and pilot links", () => {
  for (const name of ["replay.html","zh/replay.html"]) {
    const html=read(name);
    for (const [,id] of read("web/research/replay.js").matchAll(/\$\("([^"]+)"\)/g)) assert.ok(html.includes('id="'+id+'"'),id);
    for (const src of ["web/research/attempts.js","web/research/research-core.js","web/research/replay.js"]) assert.ok(html.includes(src));
  }
  for(const name of ["README.md","README.zh-CN.md","index.html","zh/index.html","research.html","zh/research.html"])
    assert.ok(read(name).includes("replay.html"),name);
});
