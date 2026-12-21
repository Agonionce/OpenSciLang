"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {spawnSync} = require("node:child_process");
const R = require("../web/research/research-core.js");
const sheets = require("../web/research/research-replication.js");
const read = name => fs.readFileSync(path.resolve(__dirname, "..", name), "utf8");
const samples = ["l23","l4"].flatMap(group =>
  [...read("docs/research-" + group + ".md").matchAll(/^\{.+\}$/gm)].map(match => match[0])).slice(0,6);
const paper = R.cases.find(c => c.id === "transit");
const draft = {
  source:paper.sources[0].url, locator:"v1 p. 3", claim:"A", assumptions:"B", model:"C",
  test:"D", control:"E", reproduction:"1.0 in m/s", limits:"F", conclusion:"G", verdict:"unresolved"
};

test("all questions have English and Chinese prompt paths plus matching crosslinks", () => {
  assert.deepEqual(R.cases.map(c => c.level), [1,2,2,3,3,4,4,5,5,5]);
  assert.equal(new Set(R.cases.map(c => c.id)).size, 10);
  for (const [lang, doc, page] of [["en","README.md","research.html"],["zh","README.zh-CN.md","zh/research.html"]]) {
    const html = read(page);
    for (const [,id] of read("web/research/research.js").matchAll(/\$\("([^"]+)"\)/g)) assert.ok(html.includes('id="' + id + '"'), id);
    for (const item of R.cases) {
      // Task fragments route through JS. Native anchors must not jump over the question.
      assert.ok(!html.includes('id="' + item.id + '"'), item.id);
      const task = R.prompt(item.id, lang);
      assert.ok(task.includes(item.title[lang]) && task.includes(item.prompt[lang]));
      assert.ok(read(doc).includes(page + (lang === "zh" ? "#" : "?lang=en#") + item.id));
      assert.equal(R.rubric(item.id, lang).length, item.level === 1 ? 0 : item.level === 5 ? 5 : 3);
      for (const link of item.sources || []) assert.ok(task.includes(link.url));
    }
  }
  assert.throws(() => R.prompt("unknown","zh"));
  assert.throws(() => R.prompt("starter","es"));
});

test("L1 uses the original grid, L2–4 certificates require separate human review", () => {
  for (const lang of ["en", "zh"]) {
    const raw = '{"x024":[0],"velocity":[1,66],"threshold":null}';
    assert.equal(R.inspect("starter", lang, raw).status, "correct");
    assert.throws(() => R.packet("starter", lang, raw));
    assert.equal(samples.length, 6);
    for (const [i, item] of R.cases.slice(1,7).entries()) {
      const {id} = item;
      assert.equal(R.inspect(id, lang, JSON.stringify(item.example), "text").status, "incorrect");
      assert.equal(R.inspect(id, lang, samples[i], "\u200b \n").status, "missing-proof");
      assert.throws(() => R.packet(id, lang, samples[i], ""));
      const packet = R.packet(id, lang, samples[i], "Unverified text. 待审。");
      assert.deepEqual(R.open(JSON.stringify(packet), lang), packet);
      assert.throws(() => R.open(JSON.stringify({...packet, answer:item.example}), lang));
    }
  }
});

test("no rounded, duplicate, reserved, overlong, deeply nested or malformed input", () => {
  const id = "switched-oscillator";
  for (const bad of [
    samples[4].replace("81", "81.000000000000001"),
    samples[4].replace("81", "81e0"),
    samples[4].replace("81", "9007199254740992"),
    samples[4].replace("{", '{"\\u0072ate":0,'),
    '{"a":{"b":1,"b":2}}', '{"a":-0}', '{"a":"\\u0022","a":false}', '{"__proto__":{}}',
    '{"a":"we\\"ird","constructor":0}', '['.repeat(20) + ']'.repeat(20),
    null, "null", "{}", "[]", "bad", "纸".repeat(24000)
  ]) {
    if (bad === "{}") assert.equal(R.inspect(id, "en", bad).status, "incorrect");
    else assert.throws(() => R.inspect(id, "en", bad));
  }
  assert.throws(() => R.packet(id, "en", samples[4], "a".repeat(R.limit+1)));
});

test("L5 distinguishes packaging from scientific merit, even for implausible content", () => {
  for (const verdict of ["supports","contradicts","conditional","unresolved"]) {
    const raw = JSON.stringify({...draft, verdict, claim:'A { "1.0": 2e4 } <script>.'});
    const result = R.inspect("transit","en",raw);
    assert.equal(result.status,"review");
    assert.ok(!("score" in result) && !("passed" in result));
    const packet = R.packet("transit","en",raw);
    assert.deepEqual(R.open(JSON.stringify(packet),"zh"),packet);
    for (const changes of [{id:"opera"},{version:"older"},{task:"other"},{passed:true},{score:10},
      {answer:{...draft, source:"file:///bad"}},{derivation:12}]) {
      assert.throws(() => R.open(JSON.stringify({...packet,...changes}),"zh"));
    }
  }
  for (const changes of [{verdict:"bug"},{claim:"\u200b"},{locator:"somewhere"},
    {control:null},{test:[]},{model:{}},{reproduction:"trust me"},{extra:true},{source:paper.sources[0].url + "#other"}]) {
    assert.throws(() => R.inspect("transit","en",JSON.stringify({...draft,...changes})));
  }
  assert.throws(() => R.inspect("transit","zh",R.template(paper,"zh")));
});

test("replication worksheets check domains and respond to physically distinct controls", () => {
  const run = (id, changed={}) => {
    const sheet = sheets[id];
    return Object.values(sheet.run(...Object.values({...sheet.inputs,...changed})));
  };
  const t = run("transit");
  [259200, 0.01, 8107.059732, 6187.709016, 0.5].forEach((n,i) => assert.ok(Math.abs(t[i]-n)<1e-5));
  const scaled = Object.values(sheets.transit.inputs).map((x,i) => x * [8,2,2,2,1][i]);
  Object.values(sheets.transit.run(...scaled)).forEach((x, i) => assert.ok(Math.abs(x-t[i])<1e-9));
  assert.equal(sheets.transit.run(1,1,2,6,90),undefined);
  assert.equal(sheets.transit.run(1e300,1,0.1,10,89),undefined);
  assert.equal(sheets.transit.run(1,1,0.1,10,90).b,0);
  assert.equal(sheets.pulsar.run(1,1,1,1,1,1),undefined);
  assert.equal(sheets.opera.run(0,0,0,0,0,0,1),undefined);
  for (const args of [
    [NaN,0,0,0,0,0,0], [1,0,1,0,Infinity,0,0], ["1",0,1,0,0,0,0],
    [1e308,0,-1e308,0,0,0,0], [1,1.5e308,1,1.5e308,0,0,0],
  ]) assert.equal(sheets.opera.run(...args),undefined);
  assert.equal(sheets.opera.run(1,0,1,0,73.2,1e306,0)["Δδt (ns)"],-73.2);
  for (const args of [
    [1.4,1.4,0.3,0.6,NaN,0], [1.4,1.4,0.3,0.6,-2.4,Infinity],
    [1.4,1.4,0.3,0.6,1e308,-1e308], [1,1,1e100,0,-1e200,0], ["1.4",1.4,0.3,0.6,-2.4,0],
  ]) assert.equal(sheets.pulsar.run(...args),undefined);
  for (const args of [[NaN,1,0.1,10,90], [1,1,0.1,Infinity,90], ["1",1,0.1,10,90]])
    assert.equal(sheets.transit.run(...args),undefined);
  assert.equal(run("opera")[0],-73);
  assert.ok(Math.abs(run("opera",{"t (s)":0.6})[2]-1.2)<1e-8);
  assert.ok(run("pulsar")[2] < 1 && run("pulsar",{"Ṗgal":0})[2] > 1);
});

test("CLI compares two complete reviews only for the same packet", t => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(),"osl-review-"));
  t.after(() => fs.rmSync(tmp, {recursive:true,force:true}));
  const cli = (...args) => spawnSync(process.execPath, [require.resolve("../research.cjs"), ...args],
    {cwd:tmp,encoding:"utf8"});
  const write = (f,a) => fs.writeFileSync(path.join(tmp,f),JSON.stringify(a));
  write("answer", draft);
  assert.equal(cli("list").stdout.trim().split("\n").length,10);
  assert.equal(cli("prompt","transit","zh").stdout.trim(),R.prompt("transit","zh"));
  assert.equal(JSON.parse(cli("check","transit","en","answer").stdout).status,"review");
  const packet = JSON.parse(cli("pack","transit","en","answer").stdout);
  const record = {packet, independentCheckDeclared:true,
    review:R.rubric(packet.id,"en").map(d => ({key:d.key, finding:"partial", note:"missing evidence"}))};
  assert.throws(() => R.readReview(JSON.stringify({...record,independentCheckDeclared:false})));
  assert.throws(() => R.readReview(JSON.stringify({...record,review:[]})));
  write("one",record);
  record.review[1].finding = "unsupported";
  write("two",record);
  assert.deepEqual(JSON.parse(cli("compare","one","two").stdout).judgments.map(j=>j.disagree),
    [false,true,false,false,false]);
  record.packet.answer.claim = "different";
  write("two",record);
  assert.equal(cli("compare","one","two").status, 2);
  write("starter", {x024:[0], velocity:[1,66], threshold:null});
  assert.equal(cli("check","starter","en","starter","").status, 2);
  assert.equal(cli("pack","transit","en","answer","").status, 2);
});
