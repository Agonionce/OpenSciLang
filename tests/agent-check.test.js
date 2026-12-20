"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {runPython} = require("./python.cjs");
const {prompt, grade} = require("../web/research/agent-check.js");
const root = path.join(__dirname, "..");
const correct = '{"x024":[64],"velocity":[6,11],"threshold":null}';

test("browser scripts work without network access, a DOM or a module loader", () => {
  const browser = vm.createContext({TextEncoder});
  browser.window = browser;
  for (const file of ["web/research/rules.js", "web/research/agent-data.js", "web/research/agent-check.js"]) {
    vm.runInContext(fs.readFileSync(path.join(root, file), "utf8"), browser);
  }
  const api = browser.window.AgentCheck;
  assert.equal(api.prompt(999, "zh"), prompt(999, "zh"));
  assert.equal(api.grade(correct, null, "en").correct, 3);
  assert.match(api.prompt(999, "en"), /variant-999, variant-1000, variant-1001/);
});

test("check all inputs and distinguish misses, false alarms and incorrect witnesses", () => {
  const {cases, correct: score} = grade(correct, null, "en");
  assert.equal(score, 3);
  assert.deepEqual(cases.map(c => [c.tested, c.mismatches, c.witness]), [
    [257, 256, [0]], [65536, 8, [1, 66]], [65536, 0, null]
  ]);
  assert.deepEqual(cases[0].observed, {expected: "(1/8, 3/8)", actual: "(1/4, 1/4)", mismatch: true});
  assert.deepEqual(cases[1].observed, {expected: "reject", actual: "accept", mismatch: true});
  assert.ok(!("observed" in cases[2]) && !("example" in cases[2]));
  const wrong = grade('{"x024":[128],"velocity":null,"threshold":[16,16]}', null, "zh");
  assert.equal(wrong.correct, 0);
  assert.deepEqual(wrong.cases.map(c => c.verdict), ["not_a_witness", "miss", "false_alarm"]);
  assert.equal(grade(correct.replace("[64]", "[256]")).cases[0].observed.expected, "(1/2, 0)");
});

test("reject malformed answers without silently changing key or number types", () => {
  for (const value of ["[1.0]", "[1e0]", "[-0E+1]", "[1e-9999]", "[1.00000000000000001]",
    "[257]", "[-1]", "[]", "[1,2]", "[true]", "[null]", '["1"]', "[[1]]", "{}", "1"]) {
    assert.throws(() => grade(correct.replace("[64]", value)), Error, value);
  }
  for (const text of [null, false, [], {}, "", "[]", "null", "{}", correct + " extra",
    "globalThis.x = 1", correct.replace("6,11", "0,256"), correct.replace("6,11", "6"),
    '{"__proto__":null,' + correct.slice(1), '{"extra":null,' + correct.slice(1)]) {
    assert.throws(() => grade(text, null, "en"), Error);
    assert.throws(() => grade(text, null, "zh"), /[\u4e00-\u9fff]/);
  }
  for (const key of ["x024", "\\u0078024"]) {
    const duplicate = '{"' + key + '":"unused: value",' + correct.slice(1);
    assert.throws(() => grade(duplicate), /[Dd]uplicate/);
    assert.throws(() => grade(duplicate, null, "zh"), /重复/);
  }
  const escaped = '{"threshold":null,"\\u0078024":[-0],"velocity":[6,11]}';
  assert.deepEqual(grade(escaped).cases[0].answer, [0]);
  for (const seed of [-1, 1.5, 1000, "1", NaN, true]) {
    assert.throws(() => prompt(seed, "zh"), /整数/);
    assert.throws(() => grade(correct, seed, "en"), /seed/);
  }
  assert.throws(() => grade(correct, 1, "en"), /variant-1, variant-2, variant-3/);
  assert.throws(() => prompt(null, "fr"), Error);
});

test("measure the 16 KiB limit in UTF-8 bytes, including the optional BOM", () => {
  const exact = "\uFEFF" + correct.padEnd(16384 - 3);
  assert.equal(grade(exact).correct, 3);
  assert.throws(() => grade(exact + " "), /16 KiB/);
  assert.throws(() => grade("答".repeat(6000), null, "zh"), /16 KiB/);
});

test("match prompts and grading reports from the offline Python CLI", () => {
  for (const [seed, lang] of [[null, "en"], [null, "zh"], [0, "zh"], [41, "en"], [999, "zh"]]) {
    const flags = ["--lang", lang];
    if (seed !== null) flags.push("--seed", String(seed));
    const run = (args, input) => {
      const r = runPython(["-B", "-m", "openscilang", ...args, ...flags],
        {cwd: root, input, encoding: "utf8", timeout: 15000});
      assert.ok(r.status === 0 || (input && r.status === 1), String(r.error || r.stderr));
      return r.stdout.replace(/\r\n/g, "\n");
    };
    assert.equal(prompt(seed, lang) + "\n", run(["prompt"]));
    const ids = [seed, seed + 1, seed + 2].map(i => "variant-" + i);
    const raw = seed === null ? correct : JSON.stringify({[ids[0]]: null, [ids[1]]: [0, 0], [ids[2]]: [255, 255]});
    const expected = JSON.parse(run(["grade", "-", "--json"], raw));
    const cases = expected.cases.map(({source, scope, problem, ...row}) => row);
    assert.deepEqual(grade(raw, seed, lang), {correct: expected.correct, cases});
    const witnesses = Object.fromEntries(cases.map(c => [c.id, c.witness]));
    assert.equal(grade(JSON.stringify(witnesses), seed, lang).correct, 3);
  }
});
