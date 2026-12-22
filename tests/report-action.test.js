"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {spawnSync} = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const folder = path.join(__dirname, "../actions/classification-report");
const example = name => fs.readFileSync(path.join(folder,"examples",name+".txt"),"utf8");
const coarse = example("digits-2");
const ci = require("../web/reports/report-ci.js");
const audit = require("../web/reports/report-core.js");

function check(t, content, extra = {}, file = "input report.txt", matrix) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),"osl-ci-"));
  t.after(() => fs.rmSync(dir, {recursive:true, force:true}));
  const root = path.join(dir,"work");
  fs.mkdirSync(root);
  fs.writeFileSync(path.join(root,"input report.txt"), content);
  if (matrix !== undefined) fs.writeFileSync(path.join(root,"matrix.json"),matrix);
  fs.writeFileSync(path.join(dir,"outside.txt"), coarse);
  if (file === "shortcut/outside.txt") {
    fs.symlinkSync(dir, path.join(root,"shortcut"), process.platform === "win32" ? "junction" : "dir");
  }
  const out = path.join(dir,"outputs");
  const summary = path.join(dir,"summary");
  const r = spawnSync(process.execPath,[path.join(folder,"index.cjs")], {
    cwd:dir, encoding:"utf8", timeout:10000, windowsHide:true,
    env: {GITHUB_WORKSPACE:root, GITHUB_OUTPUT:out, GITHUB_STEP_SUMMARY:summary,
          INPUT_REPORT:file, ...extra}
  });
  assert.ifError(r.error);
  assert.equal(r.stderr, "");
  const lines=fs.readFileSync(out,"utf8").trimEnd().split("\n");
  assert.equal(lines.length, 9);
  const outputs = Object.fromEntries(lines.map(s=>[s.slice(0,s.indexOf("=")),s.slice(s.indexOf("=")+1)]));
  return {code:r.status, outputs, summary:fs.readFileSync(summary,"utf8"), stdout:r.stdout};
}

test("action counts matrices, reports ambiguity and enforces an optional span limit", t => {
  for (const [text,count,span] of [[coarse,"2500","98"],
    [coarse.replaceAll("1.00","1.000"),"25","8"],[example("digits-4"),"1","0"]]) {
    const result = check(t,text,{"INPUT_MAX-ERROR-SPAN":span});
    assert.equal(result.code,0);
    assert.deepEqual(result.outputs,{status:"compatible",policy:"passed",count,
      "matrix-status":"not-requested",conflicts:"",
      "min-errors":"0","max-errors":span,"error-span":span,"replay-url":""});
    assert.ok(result.summary.includes("| " + count + " | 0 | " + span + " | " + span + " |"));
  }
  const fail = check(t,coarse,{"INPUT_MAX-ERROR-SPAN":"0"});
  assert.deepEqual([fail.code,fail.outputs.status,fail.outputs.policy],[1,"compatible","failed"]);
  assert.match(fail.summary,/exceeds 0/);
  assert.equal(check(t,coarse).code,0);
});

test("fixed total errors do not imply a unique table", t => {
  const report = example("same-total");
  const ok = check(t,report,{"INPUT_MAX-ERROR-SPAN":"0"});
  assert.equal(ok.code,0);
  assert.deepEqual([ok.outputs.count,ok.outputs["min-errors"],ok.outputs["max-errors"]],["2","9","9"]);
  assert.match(ok.summary,/fixed/);
  const strict = check(t,report,{"INPUT_REQUIRE-UNIQUE":"true"});
  assert.equal(strict.code,1);
  assert.equal(strict.outputs.policy,"failed");
});

test("compare a supplied matrix even when the total, accuracy and supports agree", t => {
  const run = (matrix,report = example("same-total"),extra = {}) => check(t,report,
    {INPUT_MATRIX:"matrix.json","INPUT_MAX-ERROR-SPAN":"0",...extra},undefined,matrix);
  const json = name => fs.readFileSync(path.join(folder,"examples",name+".json"),"utf8");
  for (const value of [json("matrix"), "[[120,3],[6,122]]"]) {
    const r = run(value);
    assert.deepEqual([r.code,r.outputs["matrix-status"],r.outputs.conflicts],[0,"matched",""]);
    assert.match(r.summary,/Supplied matrix · matched/);
    const strict = run(value, undefined, {"INPUT_REQUIRE-UNIQUE":"true"});
    assert.deepEqual([strict.code,strict.outputs["matrix-status"],strict.outputs.policy],[1,"matched","failed"]);
  }
  const stale = run(json("stale"));
  assert.deepEqual([stale.code,stale.outputs.status,stale.outputs.policy,stale.outputs["matrix-status"]],
    [1,"compatible","failed","mismatch"]);
  assert.equal(stale.outputs.conflicts,"a.precision,b.precision,a.recall,b.recall");
  assert.doesNotMatch(JSON.stringify(stale),/119|123|matrix\.json|0\.95/);
  assert.equal(run("[[121,2],[5,122]]").outputs.conflicts,"b.support");
  const big = "A 1 1 1 1000000000\nB 1 1 1 1000000000\naccuracy 0.90 2000000000";
  const r = run("[[900000000,100000000],[100000000,900000000]]",big);
  assert.deepEqual([r.code,r.outputs.status,r.outputs["matrix-status"]],[3,"unresolved","matched"]);
  for (const value of [undefined,"bad secret","[]","[[0,0],[0,-1]]",json("matrix")+" ".repeat(16384)]) {
    const invalid = run(value);
    assert.deepEqual([invalid.code,invalid.outputs["matrix-status"]],[2,"invalid"]);
    assert.doesNotMatch(JSON.stringify(invalid),/secret/);
  }
  assert.equal(run(undefined,undefined,{INPUT_MATRIX:"../outside.txt"}).code,2);
});

test("the download, bilingual setup and checked-in workflow agree, including for unrelated PRs", () => {
  const read = file => fs.readFileSync(path.join(folder,file),"utf8").replaceAll("\r\n","\n");
  const defaultYaml = read("examples/check-report.yml");
  assert.equal(ci.workflow("total"), defaultYaml);
  assert.ok(read("README.md").includes("```yaml\n" + defaultYaml + "```"));
  const base = defaultYaml.replace("          max-error-span: '0'\n","");
  assert.equal(ci.workflow("compatible"),base);
  assert.equal(ci.workflow("unique"),base + "          require-unique: 'true'\n");
  assert.throws(() => ci.workflow("total\nrun: echo"), RangeError);
  assert.match(base,/^on:\n  pull_request:\n  merge_group:\n  workflow_dispatch:\n/m);
  assert.doesNotMatch(base,/paths|branches|if:|include-replay|\$\{\{/);
  assert.match(base,/permissions:\n  contents: read\n/);
  assert.match(base,/persist-credentials: false/);
  assert.match(base,/name: OpenSciLang report precision/);
  assert.equal((base.match(/uses: [\w/-]+@[\da-f]{40}\b/g) || []).length, 2);
});

test("README links share only the selected rule in both languages", () => {
  for (const rule of ["compatible","total","unique"]) for (const matrix of [true,false]) {
    for (const lang of ["en","zh"]) {
      const link = ci.markdown(rule,matrix,lang);
      const url = new URL(link.match(/\]\(([^)]+)\)$/)[1]);
      assert.equal(url.origin,"https://ephemeral6.github.io");
      assert.equal(url.pathname,"/OpenSciLang/" + (lang === "zh" ? "zh/" : "") + "classification-report.html");
      assert.equal(url.hash,"#ci");
      assert.deepEqual(ci.readRule(url.search),{rule,matrix});
      assert.equal(url.search,(lang === "zh" ? "?" : "?lang=en&")+"check="+rule+(matrix?"-matrix":""));
      assert.doesNotMatch(link,/passed|failed|\d\.\d|通过|失败/i);
    }
    const base = ci.workflow(rule);
    const joined = base.replace("report: evaluation/report.txt\n","report: evaluation/report.txt\n          matrix: evaluation/matrix.json\n");
    assert.equal(ci.workflow(rule,matrix),matrix ? joined : base);
  }
  for (const invalid of ["","?check=total-matrix-matrix","?check=unique&check=total","?check=total%0A","?check=../../test"])
    assert.equal(ci.readRule(invalid),null);
  assert.throws(() => ci.markdown("total/extra",false,"en"),RangeError);
});

test("only two allocations preserve all 13 scores when accuracy stays fixed", () => {
  const r = audit.parse(audit.decode(ci.examples[2]));
  const matching = [];
  for (let x=0;x<=9;x++) {
    const m = [[123-x,x],[9-x,119+x]];
    const conflicts = audit.compareMatrix(r,JSON.stringify(m));
    if (!conflicts.length) matching.push(x);
    assert.ok(conflicts.every(c => c.field !== "accuracy"));
    if (x === 4) assert.deepEqual(conflicts.find(c => c.field === "a.recall"),
      {field:"a.recall", expected:"0.98",num:119n,den:123n});
  }
  assert.deepEqual(matching,[2,3]);
});

test("each browser rule matches the Action on downloaded examples and failed checks", t => {
  const examples = ci.examples.map(audit.decode);
  assert.deepEqual(examples, ["digits-2","digits-4","same-total"].map(name =>
    audit.normalized(audit.parse(example(name)))));
  const label = coarse.replace(" A ", " 私有 ");
  const atLimit = label + " ".repeat(16384 - Buffer.byteLength(label));
  const cases = [...examples, atLimit, atLimit+" ", "bad text", coarse.replace(/accuracy +1\.00/,"accuracy 0.60"),
    "A 1 1 1 1000000000\nB 1 1 1 1000000000\naccuracy 0.90 2000000000"];
  for (const text of cases) {
    let solved, issue;
    try { solved = audit.solve(audit.parse(text)); }
    catch (e) { assert.ok(e instanceof RangeError); issue = e.message; }
    for (const rule of ["compatible","total","unique"]) {
      const options = Object.fromEntries(Array.from(ci.workflow(rule).matchAll(/^          ([a-z-]+): '(.+)'$/gm),
        ([,key,value]) => ["INPUT_"+key.toUpperCase(), value]));
      const {outputs,code} = check(t,text,options);
      const p = ci.preview(rule,solved,text,issue);
      const status = outputs.status === "compatible" ? outputs.policy : outputs.status;
      assert.equal(p.status,text === atLimit+" " ? "oversize" : status);
      assert.equal(p.status === "passed",code === 0);
      if (p.count) assert.deepEqual([String(p.count),String(p.low),String(p.high)],
        [outputs.count,outputs["min-errors"],outputs["max-errors"]]);
    }
  }
  for (const issue of ["edited","link"])
    assert.equal(ci.preview("total",null,"",issue).status,"pending");
});

test("outputs preserve big integers and distinguish contradictions from search limits", t => {
  const large = "A 1 1 1 1000000000\nB 1 1 1 1000000000";
  assert.equal(check(t,large).outputs.count,"250000001000000001");
  for (const [body,code,status,n] of [
    [coarse.replace(/accuracy +1\.00/,"accuracy 0.60"),1,"incompatible","0"],
    [large+"\naccuracy 0.90 2000000000",3,"unresolved",""],
    ["broken",2,"invalid",""]
  ]) {
    const r = check(t,body);
    assert.deepEqual([r.code,r.outputs.status,r.outputs.policy,r.outputs.count],[code,status,"not-evaluated",n]);
    assert.equal(r.outputs["min-errors"],"");
    assert.equal(r.outputs["error-span"],"");
  }
});

test("labels stay local and replay numbers require explicit opt-in", t => {
  const text=coarse.replace(" A "," ::warning::PRIVATE ](hidden) ").replace(" B "," 私有 ");
  const normal=check(t,text);
  assert.equal(normal.code,0);
  assert.doesNotMatch(JSON.stringify(normal),/PRIVATE|hidden|私有|9999|https:/);
  const opt=check(t,text,{"INPUT_INCLUDE-REPLAY":"true"});
  assert.equal(opt.code,0);
  assert.doesNotMatch(JSON.stringify(opt),/PRIVATE|hidden|私有/);
  const url=new URL(opt.outputs["replay-url"]);
  assert.equal(url.origin,"https://ephemeral6.github.io");
  const core=require("../web/reports/report-core.js");
  assert.equal(core.decode(url.hash),core.normalized(core.parse(coarse)));
  assert.ok(opt.summary.includes(url.href));
});

test("invalid inputs, workspace escapes and malformed files fail without echoing input", t => {
  for(const file of ["","../outside.txt","shortcut/outside.txt","/private","C:\\private",".","missing","input report.txt/","input report.txt\\"]) {
    const r=check(t,coarse,{},file);
    assert.equal(r.code,2);
    assert.equal(r.outputs.status,"invalid");
    assert.doesNotMatch(JSON.stringify(r),/missing|private|outside|shortcut/);
  }
  for(const text of [Buffer.concat([Buffer.of(255),Buffer.from(coarse)])," ".repeat(16384)+coarse])
    assert.equal(check(t,text).code,2);
  for (const extra of [{"INPUT_MAX-ERROR-SPAN":"-1"},{"INPUT_MAX-ERROR-SPAN":"1.5"},
    {"INPUT_MAX-ERROR-SPAN":"2000000001"},{"INPUT_REQUIRE-UNIQUE":"yes"},{"INPUT_INCLUDE-REPLAY":"TRUE\nunsafe"}])
    assert.equal(check(t,coarse,extra).code,2);
});
