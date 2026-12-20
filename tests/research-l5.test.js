"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");
const { cases } = require("../web/research/research-l5.js");
const read = name => fs.readFileSync(path.resolve(__dirname, "..", name), "utf8");
const notes = read("docs/research-l5.md");
const pi = Math.PI;

function near(actual, expected, tolerance) {
  assert.ok(Math.abs(actual - expected) <= tolerance,
    String(actual) + " differs from " + expected + " by more than " + tolerance);
}

test("browser and CommonJS expose the same three bilingual research prompts", () => {
  const source = read("web/research/research-l5.js");
  const browser = { window: {} };
  vm.runInNewContext(source, browser);
  assert.deepEqual(JSON.parse(JSON.stringify(browser.window.ResearchL5)), { cases });
  assert.deepEqual(cases.map(item => item.id), ["transit", "opera", "pulsar"]);
  for (const item of cases) {
    assert.equal(item.level, 5);
    assert.deepEqual(Object.keys(item).sort(), ["id", "level", "prompt", "sources", "summary", "title"]);
    for (const field of ["title", "summary", "prompt"]) {
      assert.match(item[field].en, /[a-z]/i);
      assert.match(item[field].zh, /[\u4e00-\u9fff]/);
    }
    assert.match(item.prompt.en, /units.*expected values.*tolerances/i);
    assert.match(item.prompt.zh, /单位.*预期值.*容差/);
    for (const language of ["en", "zh"]) {
      assert.match(item.prompt[language], /reproduction/);
      assert.doesNotMatch(item.prompt[language], /73\.2|0\.9983|1\.49088|2\.40263|0\.07959/);
    }
  }
});

test("primary texts are version-pinned, distinct and traceable to reviewer notes", () => {
  const expected = [
    ["astro-ph/0206228v1"],
    ["1109.4897v2", "1109.4897v4", "1206.2488v1", "1208.2629v2"],
    ["1606.02744v1"]
  ];
  cases.forEach(({ sources }, index) => {
    assert.deepEqual(sources.map(source => source.url),
      expected[index].map(id => "https://arxiv.org/pdf/" + id));
    for (const { label, url } of sources) {
      assert.ok(label.length > 0);
      assert.ok(notes.includes(url + "#page="));
    }
  });
});

// These examples validate the reviewer calculations. They never inspect a submission.
test("exact transit inversion, scale family and an independent duration control", () => {
  const mu = 1.3271244e20, sun = 6.957e8, period = 259200;
  const depth = 0.01, q = Math.sqrt(depth), outer = 8107.059732;
  const times = [6187.709016, 6247.709016];
  const expected = [
    [0.5, 10, 87.13401602, 1.49088491, 0.75181562, 0.79595603, 7.95956026, 0.07959560],
    [0.47236362, 10.13732505, 87.32925152, 1.55315298, 0.73016061, 0.77756145, 7.88239320, 0.07775615]
  ];
  for (const lang of ["en", "zh"]) {
    for (const value of [period, outer, times[0], "0.010000", "60 s"]) {
      assert.ok(cases[0].prompt[lang].includes(String(value)));
    }
  }
  times.forEach((inner, index) => {
    // Eqs. (7) and (8) use a ratio of squared sines instead of subtracting the contacts.
    const s = Math.sin(pi * outer / period);
    const ratio = (Math.sin(pi * inner / period) / s) ** 2;
    const b = Math.sqrt(((1 - q) ** 2 - ratio * (1 + q) ** 2) / (1 - ratio));
    const A = Math.sqrt(((1 + q) ** 2 - b * b * (1 - s * s)) / (s * s));
    const i = Math.acos(b / A);
    const d = (2 * pi / period) ** 2 * (A * sun) ** 3 / mu;
    const m = d ** (1 / (1 - 3 * 0.8)), r = m ** 0.8;
    const row = [b, A, i * 180 / pi, d, m, r, A * r, q * r];
    row.forEach((value, j) => near(value, expected[index][j], 1e-7));
    assert.ok(b >= 0 && b < 1 - q && A > 1 + q);
    for (const scale of [1, 1.1]) {
      const mass = m * scale ** 3, star = r * scale, planet = q * star, orbit = A * star;
      const P = 2 * pi * Math.sqrt((orbit * sun) ** 3 / (mu * mass));
      const duration = sign => P / pi * Math.asin(Math.sqrt(
        (star + sign * planet) ** 2 - (orbit * Math.cos(i)) ** 2) / (orbit * Math.sin(i)));
      near(P, period, 1e-4);
      near((planet / star) ** 2, depth, 1e-10);
      near(duration(1), outer, 1e-4);
      near(duration(-1), inner, 1e-4);
      if (scale === 1) near(star, mass ** 0.8, 1e-12);
      else assert.ok(Math.abs(star - mass ** 0.8) > 0.1);
    }
  });
});

test("OPERA sign convention, two timing probes, muon contrast and other detector", () => {
  const delay = 73.2, drift = 0.124e-6 * 1e9;
  const correction = phase => -delay + phase * drift;
  near(correction(0), -73.2, 0.01);
  near(correction(0.3), -36, 0.01);
  near(correction(0.6), 1.2, 0.01); // left limit of cycle
  const shift = 6.5 - 57.8;
  near((shift + delay) / drift, 0.17661, 1e-5);
  assert.ok(shift > correction(0) && shift < correction(0.6));
  near(595 - 668, -73, 0.01);
  near(Math.hypot(8, 4), 8.944, 0.01);
  near(Math.hypot(7.4, 8), 10.898, 0.01);
  near(Math.hypot(0.67, 2.39), 2.482, 0.01);
  const light = 730085 / 299792458 * 1e9;
  near(57.8 / (light - 57.8), 2.3735e-5, 1e-9);
  near(6.5 / (light - 6.5), 2.6691e-6, 1e-10);
});

test("pulsar prediction and observational estimate include both rounding and a control", () => {
  const period = 0.322997448918 * 86400;
  const predict = (m1, m2, e = 0.6171340, P = period, T = 4.925490947e-6) =>
    -1e12 * 192 * pi / 5 * (2 * pi * T / P) ** (5 / 3) *
    (1 + 73 * e ** 2 / 24 + 37 * e ** 4 / 96) / (1 - e ** 2) ** 3.5 *
    m1 * m2 / Math.cbrt(m1 + m2);
  const g = predict(1.438, 1.390), y = -2.423 - (-0.025);
  near(g, -2.402101851, 1e-7);
  near(y / g, 0.998292391, 1e-7);
  near(-2.423 / g, 1.008699943, 1e-7);
  near(predict(1.4375, 1.3895), -2.400685862, 1e-7);
  near(predict(1.4385, 1.3905), -2.403518173, 1e-7);
  const end = sign => predict(1.438 + sign * 0.0005, 1.39 + sign * 0.0005,
    0.617134 + sign * 5e-8, period - sign * 5e-13 * 86400, 4.925490947e-6 + sign * 5e-16);
  near(end(1), -2.40351924, 1e-7);
  near(end(-1), -2.40068480, 1e-7);
  const published = -2.40263;
  assert.ok(end(1) < published && published < end(-1));
  near(y / published, 0.998072945, 1e-7);
  near(2.3975 / 2.402635, 0.99786276, 1e-7);
  near(2.3985 / 2.402625, 0.99828313, 1e-7);
  assert.equal((2.39849 / 2.40263).toFixed(4), "0.9983");
  near(Math.abs(y - published) / Math.hypot(0.004, 0.00005), 1.16, 0.01);
  near(Math.abs(-2.423 - published) / Math.hypot(0.001, 0.00005), 20.34, 0.01);
});
