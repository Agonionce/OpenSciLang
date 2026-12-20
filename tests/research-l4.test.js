"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {cases} = require("../web/research/research-l4.js");
const [spring, transport] = cases;
const cycle = {rate: [81, 100], metric: [8, -3, 3], word: [41, 55], state: [9, 19]};
const face = {
  rate: [1, 4], flux: [1, -1, 1, 0, 1], potential: [1, 4],
  gram: [1, 0, 0, 2], face: [0, 1]
};

function rejects(problem, bad) {
  const result = problem.check(bad, "en");
  assert.equal(result.passed, false);
  assert.ok(result.message);
  assert.deepEqual(result.evidence, []);
}

test("both standalone challenges have bilingual prompts and non-solving format examples", () => {
  assert.deepEqual(cases.map(c => c.id), ["switched-oscillator", "entropy-flux"]);
  const window = {};
  vm.runInNewContext(fs.readFileSync(require.resolve("../web/research/research-l4.js"), "utf8"), {window});
  for (const [i, problem] of cases.entries()) {
    assert.equal(problem.level, 4);
    assert.ok(problem.time);
    const sample = [cycle, face][i];
    assert.deepEqual(Object.keys(problem.example), Object.keys(sample));
    rejects(problem, problem.example);
    for (const lang of ["en", "zh"]) {
      assert.ok(problem.title[lang] && problem.summary[lang]);
      assert.match(problem.prompt[lang], /JSON/);
      for (const key of Object.keys(sample)) assert.ok(problem.prompt[lang].includes(key));
      const result = window.ResearchL4.cases[i].check(sample, lang);
      assert.equal(result.passed, true);
      assert.equal(result.evidence.length, 3);
      for (const s of [result.message, ...result.evidence, problem.check(null, lang).message]) {
        assert.equal(/\p{Script=Han}/u.test(s), lang === "zh");
      }
    }
  }
});

test("both language editions of the solution contain valid certificates", () => {
  const text = fs.readFileSync(require.resolve("../docs/research-l4.md"), "utf8");
  const examples = text.split("\n").filter(line => line.startsWith("{"));
  assert.equal(examples.length, 4);
  for (const [i, line] of examples.entries()) {
    assert.ok(cases[i % 2].check(JSON.parse(line), i < 2 ? "en" : "zh").passed);
  }
});

test("the oscillator accepts reversed cycles, scale changes and long exact products", () => {
  assert.ok(spring.check(cycle).passed);
  assert.ok(spring.check({...cycle, word: [55, 41], state: [9, -1]}).passed);
  const large = {
    rate: [810000, 1000000], metric: [800000, -300000, 300000],
    word: Array(6).fill(cycle.word).flat(), state: [-450000, -950000]
  };
  assert.ok(spring.check(large).passed);
  for (const delta of [-1, 1]) {
    rejects(spring, {...large, rate: [810000 + delta, 1000000]});
    rejects(spring, {...large, metric: [800000 + delta, -300000, 300000]});
  }
});

test("a frozen orbit, a single tight step or a vacuous metric cannot prove the switching optimum", () => {
  // The middle stiffness squared is −(3/5) I, so this is a genuine orbit
  // for the fixed model, but the alleged uniform bound is false.
  rejects(spring, {...cycle, rate: [3, 5], word: [48, 48]});
  // This step attains equality but cannot be repeated on the same line.
  rejects(spring, {...cycle, word: [41]});
  for (const change of [
    {rate: [82, 100]}, {rate: [0, 1]}, {rate: [1, 1]}, {rate: [-81, -100]},
    {metric: [1, 1, 1]}, {metric: [-8, 3, -3]}, {metric: [0, 0, 0]},
    {state: [0, 0]}, {state: [9, 18]}, {word: []}, {word: [40, 56]},
    {word: Array(7).fill(cycle.word).flat()}
  ]) rejects(spring, {...cycle, ...change});
});

test("flux identities are invariant under independent rescaling and either sign of the jump", () => {
  assert.ok(transport.check(face).passed);
  const large = {
    rate: [250000, 1000000], flux: [999999, -999999, 999999, 0, 999999],
    potential: [249999, 999996], gram: [499999, 0, 0, 999998], face: [0, -1000000]
  };
  assert.ok(transport.check(large).passed);
  for (const key of ["flux", "potential", "gram", "rate"]) {
    for (let j = 0; j < large[key].length; j++) {
      const changed = structuredClone(large);
      changed[key][j]--;
      rejects(transport, changed);
    }
  }
});

test("exact quartic identities alone cannot certify positivity or a global optimum", () => {
  // Every coefficient matches for this cubic. Its remainder has a negative direction.
  rejects(transport, {...face, flux: [1, 0, 0, 0, 1], gram: [1, 1, 0, 2]});
  // The inequality is valid and tight at (1,3) for this particular flux.
  // Competitors need not agree there, so it cannot certify the optimal rate.
  rejects(transport, {...face, rate: [3, 16], flux: [4, -5, 5, 0, 4],
    gram: [9, -3, 1, 16], face: [1, 3]});
  // A strictly weaker rate with a valid positive definite remainder.
  rejects(transport, {...face, rate: [1, 8], gram: [5, -1, 1, 8]});
  for (const change of [
    {face: [0, 0]}, {face: [1, 0]}, {face: [1, 1]}, {rate: [0, 0]},
    {potential: [-1, -4]}, {gram: [-1, 0, 0, -2]}, {flux: [0, 0, 0, 0, 0]},
    {flux: [1, -1, 2, 0, 1]}, {flux: [0, -1, 1, 1, 1]}
  ]) rejects(transport, {...face, ...change});
});

test("both decoders reject malformed and executable data without invoking accessors", () => {
  let calls = 0;
  const trap = () => { calls++; throw new Error("untrusted code ran"); };
  for (const [problem, valid] of [[spring, cycle], [transport, face]]) {
    const getter = Object.defineProperty({...valid}, "rate", {get: trap, enumerable: true});
    const array = Object.defineProperty([1, 4], "0", {get: trap, enumerable: true});
    for (const bad of [
      undefined, null, true, [], {}, JSON.stringify(valid), Object.create(valid),
      {...valid, extra: 0}, {...valid, [Symbol()]: 2}, {...valid, ["__proto__"]: null},
      getter, {...valid, rate: array}, {...valid, rate: Object.assign([1, 4], {foo: 3})},
      {...valid, rate: [1, 4, 0]}, {...valid, rate: new Array(2)}, {...valid, rate: new Array(1000000)}
    ]) rejects(problem, bad);
    for (const key of Object.keys(valid)) {
      const partial = {...valid};
      delete partial[key];
      rejects(problem, partial);
      for (const value of [null, true, "1", 1n, 0.5, Infinity, NaN, 1000001, -1000001, trap, {valueOf: trap}]) {
        const values = [...valid[key]];
        values[0] = value;
        rejects(problem, {...valid, [key]: values});
      }
    }
  }
  assert.equal(calls, 0);
});
