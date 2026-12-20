"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {spawnSync} = require("node:child_process");

const runtime = ["server/index.cjs","casebook/sources-en.jsonl","casebook/sources-zh.jsonl"];
function extract(t) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(),"OpenSciLang 本地 MCP "));
  t.after(() => fs.rmSync(folder,{recursive:true,force:true}));
  const checker = path.join(folder,"check.cjs");
  fs.copyFileSync(path.join(__dirname,"../mcp/clients/check.cjs"),checker);
  for (const file of runtime) {
    const target = path.join(folder,file);
    fs.mkdirSync(path.dirname(target),{recursive:true});
    fs.copyFileSync(path.join(__dirname,"../plugins/openscilang",file),target);
  }
  function run(args,expected,env={}) {
    const result = spawnSync(process.execPath,[checker,...args],{
      cwd:os.tmpdir(),env,encoding:"utf8",windowsHide:true,timeout:25000
    });
    assert.ifError(result.error);
    assert.equal(result.status,expected,result.stderr);
    assert.equal(expected ? result.stdout : result.stderr,"");
    assert.ok(!result.stderr.includes(folder));
    return expected ? result.stderr : result.stdout;
  }
  return {folder,run};
}

test("a clean kit checks the shipped MCP server over stdio without an editor or SDK", t => {
  const {folder,run} = extract(t);
  // This preload runs in the checker. Forwarding NODE_OPTIONS to the server would fail the check.
  const preload = path.join(folder,"sentinel.cjs");
  fs.writeFileSync(preload,'if (process.argv[1].endsWith("index.cjs")) process.exit(81);');
  const en = run([],0,{NODE_OPTIONS:'--require "' + preload.replaceAll("\\","/") + '"'});
  assert.equal(run(["en"],0),en);
  const zh = run(["zh"],0);
  assert.match(en,/6 tools/);
  assert.match(en,/Editor connections were not tested/);
  assert.match(zh,/6 个工具/);
  assert.match(zh,/编辑器连接需要另行验证/);
  for (const output of [en,zh]) {
    assert.ok(output.includes("OpenSciLang MCP 0.2.0"));
    assert.ok(output.includes("L3 · mixed-samples, tank-order"));
    assert.ok(output.includes("audit_reference · https://arxiv.org/abs/1109.4897v2"));
    assert.ok(!output.includes(folder));
  }
});

test("the local check only accepts a language and never runs a modified entry", t => {
  const {folder,run} = extract(t);
  const marker = path.join(folder,"started");
  fs.writeFileSync(path.join(folder,runtime[0]),'require("node:fs").writeFileSync(__dirname+"/../started","unexpected");');
  for (const args of [["es"],["en","zh"],["server/index.cjs"],["--version"]])
    assert.match(run(args,2),/node check\.cjs/);
  assert.ok(run([],1).includes("SHA-256 mismatch"));
  assert.ok(!fs.existsSync(marker));
});

test("both languages require the complete, unmodified runtime before starting", t => {
  const {folder,run} = extract(t);
  for (const file of runtime) {
    const target = path.join(folder,file);
    const bytes = fs.readFileSync(target);
    fs.unlinkSync(target);
    const missing = run(["zh"],1);
    assert.ok(missing.includes("重新完整解压") && missing.includes(file));
    fs.writeFileSync(target,Buffer.concat([bytes,Buffer.from("\n")]));
    const changed = run([],1);
    assert.ok(changed.includes("SHA-256 mismatch") && changed.includes(file));
    fs.writeFileSync(target,bytes);
  }
});
