"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {sample, check} = require("../web/experiments/afterglow-model.js");

test("independent integer scaling checks every displayed sample and both quartic bounds", () => {
  for (let step = 0; step <= 64; step++) {
    const {components, readings} = sample(step, step === 0);
    assert.deepEqual(readings.slice(0,4).map(String), ["512","192","80","36"]);
    for (const {q,weight} of components) {
      assert.ok(q.n >= 0n && q.n <= q.d && q.d > 0n);
      if (step) assert.ok(q.n > 0n);
      assert.ok(weight.n >= 0n && weight.d > 0n);
    }
    // Recompute moments and both integrals without the site's Rational methods.
    const D = components.reduce((v,{q,weight}) => v*weight.d*q.d**5n, 1n);
    const integrate = f => components.reduce((v,{q,weight}) =>
      v + weight.n * (D / (weight.d*q.d**5n)) * f(q.n,q.d), 0n);
    const moments = readings.map(({n,d},i) => {
      const m = integrate((x,y) => x**BigInt(i) * y**BigInt(5-i));
      assert.equal(d*m, n*D);
      return m;
    });
    const lower = integrate((x,y) => y*(8n*x*x-6n*x*y+y*y)**2n);
    const upper = integrate((x,y) => y*x*(y-x)*(28n*x-11n*y)**2n);
    assert.equal(lower, 64n*(moments[4]-17n*D));
    assert.equal(upper, 112n*(131n*D-7n*moments[4]));
    assert.equal(lower === 0n, step === 64);
    assert.equal(upper === 0n, step === 0);
  }
});

test("witnesses, vanishing component and sixth readings", () => {
  for (const step of [0,-1,65,2.5,NaN,"1"]) assert.throws(() => sample(step), RangeError);
  for (const [step, exact, weights] of [
    [64, ["17","33/4"], ["256","256","0"]],
    [32, ["18","253/24"], ["4096/49","20736/49","256/49"]],
    [0, ["131/7","2337/196"], ["384/11","87808/187","128/17"]]
  ]) {
    const s = sample(step,true);
    assert.deepEqual(s.readings.slice(4).map(String),exact);
    assert.deepEqual(s.components.map(c => String(c.weight)),weights);
  }
});

test("interval feedback keeps endpoint attainment separate from the sharp bound", () => {
  assert.equal(check("[17,131/7)",false),"match");
  assert.equal(check("[34/2， 262/14]",true),"match");
  assert.equal(check("[17,131/7]",false),"ends");
  assert.equal(check("[17,131/7)",true),"ends");
  assert.equal(check("(17,131/7)",false),"ends");
  assert.equal(check("[17,18]",false),"bounds");
  assert.equal(check("[17,131000000000000000001/7000000000000000000)",false),"bounds");
  for (const s of [null,"[17,0/0]","[17,18.7142857)","[17,131/7]tail","[17,131/7]".repeat(20)]) {
    assert.equal(check(s,true),"syntax");
  }
});

test("link from both entry points, copy the prompt without the solution", () => {
  for (const zh of [false,true]) {
    const read = file => fs.readFileSync(path.resolve(__dirname,"..",file),"utf8");
    const dir = zh ? "zh/" : "";
    const page = read(dir+"afterglow.html");
    const prompt = page.split('id="glow-prompt">')[1].split("</div>")[0];
    assert.match(prompt, /512.+192.+80.+36/);
    assert.match(prompt, /0⁰ = 1/);
    assert.doesNotMatch(prompt, /131|17|11\/28/);
    assert.ok(page.includes("web/experiments/afterglow-model.js"));
    assert.ok(read(dir+"index.html").includes("afterglow.html#bench"));
    assert.ok(read(dir+"research.html").includes("afterglow.html#agent-proof"));
    assert.ok(read(zh?"README.zh-CN.md":"README.md").includes(dir+"afterglow.html"));
  }
});
