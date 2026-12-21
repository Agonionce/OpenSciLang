"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const model = require("../web/experiments/heat-dissipation-model.js");

const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

test("spikes [0,1,0,1,0] jumps +50% in discrete sum and L2^2 while obeying max and <= 1/2 ULP, then freezes", () => {
  const s0 = model.simulate("spikes", 4, "ties-up", 0);
  assert.deepEqual(s0.profile.quantized, [0, 1, 0, 1, 0]);
  assert.equal(s0.sum, 2);
  assert.equal(s0.sqSum, 2);
  assert.equal(s0.maxVal, 1);
  assert.equal(s0.frozen, false);

  const s1 = model.simulate("spikes", 4, "ties-up", 1);
  assert.deepEqual(s1.profile.quantized, [0, 1, 1, 1, 0]);
  assert.equal(s1.maxVal, 1);
  assert.equal(s1.maxStepErrUlp, 0.5);
  assert.equal(s1.halfUlpHolds, true);
  assert.equal(s1.sum, 3);
  assert.equal(s1.sumDeltaPct, 50);
  assert.equal(s1.sqSum, 3);
  assert.equal(s1.sqSumDeltaPct, 50);
  assert.equal(s1.frozen, true);

  const rat1 = model.exactRational("spikes", 4, 1);
  assert.deepEqual(rat1, {numerators: [0, 2, 2, 2, 0], denom: 4});
  assert.deepEqual(s1.profile.exactDiscrete, [0, 0.5, 0.5, 0.5, 0]);

  const s20 = model.simulate("spikes", 4, "ties-up", 20);
  assert.deepEqual(s20.profile.quantized, [0, 1, 1, 1, 0]);
  assert.equal(s20.frozen, true);
  assert.ok(s20.exactSum < 0.2);
  assert.ok(Math.max(...s20.profile.continuous) < 0.1);
});

test("parabolic arch u_j = j(N-j) freezes in one step across all 254 even u16 grids and saturates m/2 through m = N/2 across all UI grid sizes", () => {
  let evenCount = 0;
  for (let N = 4; N <= 510; N += 2) {
    evenCount += 1;
    const peak = (N / 2) * (N / 2);
    assert.ok(peak <= 65535);
    const u0 = model.initialProfile("parabola", N);
    assert.equal(u0[N / 2], peak);
    // Check single-step freeze directly on all 254 grids.
    for (let j = 1; j < N; j++) {
      assert.equal(model.roundQuarter(u0[j - 1] + 2 * u0[j] + u0[j + 1], "ties-up"), u0[j]);
    }
  }
  assert.equal(evenCount, 254);

  for (const N of model.GRID_SIZES) {
    const mid = N / 2;
    const atHalf = model.simulate("parabola", N, "ties-up", mid);
    assert.equal(atHalf.frozen, true);
    assert.equal(atHalf.sum, atHalf.sum0);
    assert.equal(atHalf.maxStepErrUlp, 0.5);
    assert.equal(atHalf.halfUlpHolds, true);
    assert.equal(atHalf.boundUlp, mid / 2);
    assert.ok(Math.abs(atHalf.maxCumErrUlp - mid / 2) < 1e-12, `N=${N} tight at m=N/2`);
    if (mid <= 15) {
      const rat = model.exactRational("parabola", N, mid);
      assert.equal(atHalf.profile.quantized[mid] * rat.denom - rat.numerators[mid], (mid * rat.denom) / 2);
    }
    if (N <= 32) {
      const pastHalf = model.simulate("parabola", N, "ties-up", mid + 1);
      assert.ok(pastHalf.maxCumErrUlp < pastHalf.boundUlp, `N=${N} strictly below bound at m=N/2+1`);
    }
  }
});

test("N = 8 parabolic quantization comparison matches ties-up (84), floor (0 at step 22, 0.75 ULP), and half-to-even (68 at step 7)", () => {
  const tu = model.simulate("parabola", 8, "ties-up", 22);
  assert.equal(tu.sum, 84);
  assert.equal(tu.frozen, true);
  assert.equal(tu.maxStepErrUlp, 0.5);
  assert.equal(tu.halfUlpHolds, true);

  const fl21 = model.simulate("parabola", 8, "floor", 21);
  assert.equal(fl21.sum, 1);
  assert.equal(fl21.decayedToZero, false);

  const fl22 = model.simulate("parabola", 8, "floor", 22);
  assert.equal(fl22.sum, 0);
  assert.equal(fl22.decayedToZero, true);
  assert.equal(fl22.frozen, false);
  assert.equal(fl22.maxStepErrUlp, 0.75);
  assert.equal(fl22.halfUlpHolds, false);

  const hte6 = model.simulate("parabola", 8, "half-to-even", 6);
  assert.equal(hte6.sum, 69);
  assert.equal(hte6.frozen, false);

  const hte7 = model.simulate("parabola", 8, "half-to-even", 7);
  assert.deepEqual(hte7.profile.quantized, [0, 6, 10, 12, 12, 12, 10, 6, 0]);
  assert.equal(hte7.sum, 68);
  assert.equal(hte7.frozen, true);
  assert.equal(hte7.maxStepErrUlp, 0.5);
  assert.equal(hte7.halfUlpHolds, true);

  const hte22 = model.simulate("parabola", 8, "half-to-even", 22);
  assert.equal(hte22.sum, 68);
  assert.equal(hte22.frozen, true);
});

test("browser global window.OSLHeatDissipation agrees with CommonJS and rejects invalid inputs", () => {
  const window = {};
  vm.runInNewContext(read("web/experiments/heat-dissipation-model.js"), {window});
  const a = model.simulate("parabola", 8, "ties-up", 16);
  const b = JSON.parse(JSON.stringify(window.OSLHeatDissipation.simulate("parabola", 8, "ties-up", 16)));
  assert.deepEqual(b, a);
  assert.ok(Math.abs(a.profile.continuous[4] - a.profile.exactDiscrete[4]) < 0.05);

  for (const args of [
    ["unknown", 8, "ties-up", 1],
    ["parabola", 7, "ties-up", 1],
    ["parabola", 2, "ties-up", 1],
    ["parabola", 512, "ties-up", 1],
    ["spikes", 8, "ties-up", 1],
    ["parabola", 8, "round-up", 1],
    ["parabola", 8, "ties-up", -1],
    ["parabola", 8, "ties-up", 1.5],
    ["parabola", 8, "ties-up", 201],
    ["parabola", NaN, "ties-up", 0],
    ["parabola", Infinity, "ties-up", 0]
  ]) {
    assert.throws(() => model.simulate(...args), RangeError);
  }

  // Exported helpers validate presets, rules, grid sizes, steps, and x consistently.
  for (const args of [["unknown", 8], ["spikes", 8], ["parabola", 7], ["parabola", 512]]) {
    assert.throws(() => model.initialProfile(...args), RangeError);
  }
  for (const args of [[4, "unknown"], [4, "ceil"], [1.5, "ties-up"], [NaN, "floor"]]) {
    assert.throws(() => model.roundQuarter(...args), RangeError);
  }
  for (const args of [
    ["unknown", 8, 1, 0.5], ["spikes", 8, 1, 0.5], ["parabola", 7, 1, 0.5],
    ["parabola", 8, -1, 0.5], ["parabola", 8, 201, 0.5], ["parabola", 8, 1, NaN], ["parabola", 8, 1, Infinity]
  ]) {
    assert.throws(() => model.continuousAt(...args), RangeError);
  }
  assert.throws(() => model.continuousSamples("parabola", 8, 1, 0), RangeError);
});

test("hash state parsing validates #h1/<profile>/<N>/<rule>/<m> and rejects malformed or non-experiment hashes", () => {
  for (const st of [
    {preset: "spikes", N: 4, rule: "ties-up", step: 1},
    {preset: "parabola", N: 8, rule: "floor", step: 22},
    {preset: "parabola", N: 64, rule: "half-to-even", step: 40}
  ]) {
    const hash = model.formatHash(st);
    assert.deepEqual(model.parseHash(hash), st);
  }
  for (const bad of [
    "", "#main", "#h1/spikes/8/ties-up/1", "#h1/parabola/10/ties-up/1",
    "#h1/parabola/8/ties-up/41", "#h1/parabola/8/unknown/1", "#h1/other/8/ties-up/1"
  ]) {
    assert.equal(model.parseHash(bad), null, bad);
  }
});

test("skip-to-content preserves #h1 hash state and EN/ZH pages maintain full structural parity", () => {
  const enHtml = read("heat-dissipation.html");
  const zhHtml = read("zh/heat-dissipation.html");
  const controllerSrc = read("web/experiments/heat-dissipation.js");

  const idsOf = html => [...html.matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
  const enIds = idsOf(enHtml);
  const zhIds = idsOf(zhHtml);
  assert.equal(new Set(enIds).size, enIds.length, "EN duplicate HTML id");
  assert.deepEqual(zhIds, enIds, "EN/ZH HTML id parity");

  for (const [, id] of controllerSrc.matchAll(/\bget\("([^"]+)"\)/g)) {
    assert.ok(enIds.includes(id), `missing id="${id}" in heat-dissipation.html`);
    assert.ok(zhIds.includes(id), `missing id="${id}" in zh/heat-dissipation.html`);
  }

  for (const pattern of [/<script defer src="\.{1,2}\/([^"]+)"/g, /viewBox="([^"]+)"/g]) {
    assert.deepEqual([...enHtml.matchAll(pattern)].map(m => m[1]),
      [...zhHtml.matchAll(pattern)].map(m => m[1]));
  }
  assert.doesNotMatch(zhHtml, /\bdata-zh\b/);
  assert.match(enHtml, /<html lang="en">/);
  assert.match(zhHtml, /<html lang="zh-CN">/);
  assert.match(enHtml, /href="\.\/zh\/heat-dissipation\.html" id="language" lang="zh-CN"/);
  assert.match(zhHtml, /href="\.\.\/heat-dissipation\.html" id="language" lang="en"/);
  assert.match(enHtml, /<p class="chart-title"/);
  assert.match(zhHtml, /<p class="chart-title"/);
  assert.doesNotMatch(enHtml, /<div class="metrics"[^>]*aria-live/);
  assert.doesNotMatch(zhHtml, /<div class="metrics"[^>]*aria-live/);
  assert.match(enHtml, /<p id="explain" aria-live="polite" aria-atomic="true"><\/p>/);
  assert.match(zhHtml, /<p id="explain" aria-live="polite" aria-atomic="true"><\/p>/);
  assert.match(enHtml, /<div class="table-wrap" tabindex="0" role="region" aria-label="Rounding rule comparison table" data-zh-aria-label="舍入规则对照表">/);
  assert.match(zhHtml, /<div class="table-wrap" tabindex="0" role="region" aria-label="舍入规则对照表">/);

  // Verify every local asset reference exists on disk.
  for (const [folder, html] of [["", enHtml], ["zh", zhHtml]]) {
    for (const [, ref] of html.matchAll(/\b(?:src|href)="(\.{1,2}\/[^"#?]+)"/g)) {
      const target = path.resolve(__dirname, "..", folder, ref);
      assert.ok(fs.existsSync(target), `Missing local asset ${ref} from ${folder || "."}/heat-dissipation.html`);
    }
  }

  // Verify Skip-to-content focuses #main without losing #h1/... hash state in both languages.
  for (const page of [
    "heat-dissipation.html?lang=en#h1/spikes/4/ties-up/1",
    "zh/heat-dissipation.html#h1/parabola/8/half-to-even/7"
  ]) {
    const html = read(page.split(/[?#]/)[0]);
    const href = "https://example.org/OpenSciLang/" + page;
    const location = new URL(href);
    const skip = new EventTarget();
    skip.hash = html.match(/<a class="skip" href="(#[^"]+)"/)[1];
    assert.equal(skip.hash, "#main");
    const calls = [];
    const attrs = new Map();
    const main = Object.assign(new EventTarget(), {
      getAttribute: k => attrs.get(k),
      hasAttribute: k => attrs.has(k),
      setAttribute: (k, v) => attrs.set(k, String(v)),
      removeAttribute: k => attrs.delete(k),
      focus() { calls.push(attrs.has("tabindex") ? "focus" : "unfocusable"); },
      scrollIntoView() { calls.push("scroll"); }
    });
    const language = Object.assign(new EventTarget(), {href: ""});
    const document = {
      documentElement: {lang: html.match(/<html lang="([^"]+)"/)[1]},
      getElementById: id => ({main, language}[id] || null),
      querySelectorAll: sel => sel.includes(".skip") ? [skip] : []
    };
    const window = {};
    vm.runInNewContext(read("web/shared/lang.js"), {URL, window, location, document});
    const ev = Object.assign(new Event("click", {cancelable: true}), {button: 0, detail: 0});
    skip.dispatchEvent(ev);
    assert.equal(ev.defaultPrevented, true, page);
    assert.deepEqual(calls.sort(), ["focus", "scroll"]);
    assert.equal(location.href, href);
    // Language toggle preserves the exact #h1/... experiment hash across EN <-> ZH.
    const langHref = String(language.href);
    assert.ok(langHref.endsWith(location.hash), langHref);
    assert.equal(langHref.includes("/zh/"), !page.startsWith("zh/"));
  }
});

test("controller renders clean SVG and live metrics in EN and ZH without clobbering #main", () => {
  for (const lang of ["en", "zh"]) {
    const app = bootController(lang, "#h1/spikes/4/ties-up/1");
    assert.equal(app.get("m-sum").textContent, "3");
    assert.equal(app.get("m-sq").textContent, "3");
    assert.equal(app.get("m-step-err").textContent, "0.50 ULP (≤ 0.50 ✓)");
    assert.equal(app.get("state-badge").textContent, lang === "zh" ? "已冻结" : "Frozen");
    assert.doesNotMatch(app.get("chart").innerHTML, /NaN|Infinity|undefined|null/);
    assert.match(app.get("chart").innerHTML, /<polyline class="line-quant"/);
    assert.match(app.get("chart").innerHTML, lang === "zh" ? /精确解 / : /exact /);
    if (lang === "zh") assert.doesNotMatch(app.get("chart").innerHTML, /\(exact /);
    assert.ok(String(app.get("language").href).endsWith("#h1/spikes/4/ties-up/1"));
    assert.equal(app.get("compare-rows").children.length, 4);
    assert.equal(app.get("profile-rows").children.length, 5);
    assert.ok(app.get("profile-overlap").textContent.length > 0);

    // Switching to #main does not clobber state or rewrite history.
    const beforeCount = app.replaced.length;
    app.triggerHashChange("#main");
    assert.equal(app.replaced.length, beforeCount);
    assert.equal(app.get("m-sum").textContent, "3");
  }
});

function bootController(lang, hash, {withRealLang = false} = {}) {
  const els = {};
  const makeEl = (tag = "div") => {
    const et = new EventTarget();
    return Object.assign(et, {
      tagName: tag,
      hidden: false,
      disabled: false,
      value: "",
      textContent: "",
      innerHTML: "",
      className: "",
      href: "",
      lang: "",
      dataset: {},
      attrs: {},
      children: [],
      style: {setProperty(k, v) { this[k] = v; }},
      classList: {
        set: new Set(),
        toggle(name, on) { on ? this.set.add(name) : this.set.delete(name); }
      },
      setAttribute(k, v) { this.attrs[k] = String(v); },
      getAttribute(k) { return this.attrs[k] ?? null; },
      replaceChildren(...nodes) { this.children = nodes; },
      append(...nodes) { this.children.push(...nodes); },
      insertCell() { const td = makeEl("td"); this.children.push(td); return td; },
      contains(node) { return node === this; },
      closest() { return null; },
      click() {}
    });
  };
  const get = id => (els[id] ??= makeEl());
  const presetButtons = ["spikes", "parabola"].map(p => Object.assign(makeEl("button"), {dataset: {preset: p}}));
  const ruleButtons = ["ties-up", "floor", "half-to-even"].map(r => Object.assign(makeEl("button"), {dataset: {rule: r}}));
  const docTarget = new EventTarget();
  const replaced = [];
  const navigated = [];
  let savedBlob = null;
  const pagePath = (lang === "zh" ? "zh/" : "") + "heat-dissipation.html" + (lang === "en" ? "?lang=en" : "") + hash;
  const locUrl = new URL("https://example.org/OpenSciLang/" + pagePath);
  const location = {
    get href() { return locUrl.href; },
    set href(v) { locUrl.href = v; },
    get hash() { return locUrl.hash; },
    set hash(v) { locUrl.hash = v; },
    get pathname() { return locUrl.pathname; },
    get search() { return locUrl.search; },
    replace(dest) { navigated.push(dest); locUrl.href = dest; }
  };
  let onHashChange = null;
  const document = {
    documentElement: {lang: lang === "zh" ? "zh-CN" : "en"},
    getElementById: get,
    querySelector: () => null,
    querySelectorAll: sel => sel === "[data-preset]" ? presetButtons : sel === "[data-rule]" ? ruleButtons : [],
    createElement: tag => {
      const el = makeEl(tag);
      if (tag === "a") el.click = () => { els.__lastDownload = el; };
      return el;
    },
    addEventListener: docTarget.addEventListener.bind(docTarget),
    dispatchEvent: docTarget.dispatchEvent.bind(docTarget)
  };
  const window = {
    OSLHeatDissipation: model,
    addEventListener() {}
  };
  const ctx = {
    URL: Object.assign(function (u, b) { return new URL(u, b); }, {
      createObjectURL(blob) { savedBlob = blob; return "blob:test"; },
      revokeObjectURL() {}
    }),
    Blob: class FakeBlob {
      constructor(parts) { this.text = parts.join(""); }
    },
    setTimeout: fn => fn(),
    scrollY: 0,
    navigator: {language: lang === "zh" ? "zh-CN" : "en-US"},
    window,
    location,
    document,
    history: {replaceState(_s, _t, h) { replaced.push(h); location.hash = h; }},
    addEventListener(name, fn) { if (name === "hashchange") onHashChange = fn; }
  };
  if (withRealLang) {
    vm.runInNewContext(read("web/shared/lang.js"), ctx);
  } else {
    window.OSL = {
      lang,
      t: (en, cn) => (lang === "zh" ? cn : en),
      pageURL: (p, l) => new URL(p, "https://example.org/OpenSciLang/" + (l === "zh" ? "zh/" : ""))
    };
  }
  vm.runInNewContext(read("web/experiments/heat-dissipation.js"), ctx);
  return {
    get, els, location, replaced, navigated,
    getSavedJSON() {
      get("save-result").onclick();
      return JSON.parse(savedBlob.text);
    },
    triggerHashChange(newHash) {
      location.hash = newHash;
      onHashChange();
    },
    clickLanguage() {
      const toggle = get("language");
      const capEv = Object.assign(new Event("click", {cancelable: true}), {button: 0});
      Object.defineProperty(capEv, "target", {value: toggle});
      docTarget.dispatchEvent(capEv);
      const tgtEv = Object.assign(new Event("click", {cancelable: true}), {button: 0});
      toggle.dispatchEvent(tgtEv);
    }
  };
}

test("floor cumulative error bound is 3m/4 (0.75 * step) in model, UI, and JSON export (#h1/parabola/4/floor/2)", () => {
  const fl = model.simulate("parabola", 4, "floor", 2);
  assert.equal(fl.ruleStepBoundUlp, 0.75);
  assert.equal(fl.boundUlp, 1.5);
  assert.equal(fl.nearestRefBoundUlp, 1.0);
  assert.equal(fl.maxCumErrUlp, 1.125);
  assert.ok(fl.maxCumErrUlp <= fl.boundUlp);

  for (const nearestRule of ["ties-up", "half-to-even"]) {
    const r = model.simulate("parabola", 4, nearestRule, 2);
    assert.equal(r.ruleStepBoundUlp, 0.5);
    assert.equal(r.boundUlp, 1.0);
    assert.equal(r.nearestRefBoundUlp, 1.0);
    assert.ok(r.maxCumErrUlp <= r.boundUlp + 1e-12);
  }

  for (const lang of ["en", "zh"]) {
    const app = bootController(lang, "#h1/parabola/4/floor/2");
    assert.equal(app.get("m-cum-err").textContent, "1.125 ULP");
    assert.match(app.get("m-cum-err-sub").textContent, /3m\/4 = 1\.50/);
    assert.match(app.get("m-cum-err-sub").textContent, lang === "zh" ? /最近舍入参考 m\/2 = 1\.0/ : /nearest-rounding ref m\/2 = 1\.0/);
    assert.equal(app.get("m-cum-card").classList.set.has("alert"), false);
    assert.equal(app.get("m-step-card").classList.set.has("alert"), true);
    const exported = app.getSavedJSON();
    assert.equal(exported.rule_step_bound_ulp, 0.75);
    assert.equal(exported.bound_ulp, 1.5);
    assert.equal(exported.nearest_rounding_ref_bound_ulp, 1.0);
    assert.equal(exported.max_cum_err_ulp, 1.125);
  }
});

test("adaptive Fourier series converges to < 1e-9 for parabola at N = 510, step = 1", () => {
  const N = 510;
  const res = model.simulate("parabola", N, "ties-up", 1);
  const t = 1 / (4 * N * N);
  const scale = 8 * N * N;
  const convergedRef = x => {
    let sum = 0;
    for (let k = 1; k <= 30001; k += 2) {
      const kp = k * Math.PI;
      sum += (scale / (kp * kp * kp)) * Math.exp(-(kp * kp) * t) * Math.sin(kp * x);
    }
    return sum;
  };
  for (const j of [1, 2, 10, 64, 127, 255, 509]) {
    const err = Math.abs(res.profile.continuous[j] - convergedRef(j / N));
    assert.ok(err < 1e-9, `N=510 j=${j} Fourier error ${err} >= 1e-9`);
  }
});

test("spikes step 0/1/2 and half-to-even step 0 explanations and status badges stay state-accurate in EN and ZH", () => {
  for (const lang of ["en", "zh"]) {
    // #h1/spikes/4/ties-up/0: neutral Evolving status (not Decaying before +50% jump)
    const s0 = bootController(lang, "#h1/spikes/4/ties-up/0");
    assert.equal(s0.get("state-badge").textContent, lang === "zh" ? "演化中" : "Evolving");
    assert.equal(s0.get("m-state").textContent, lang === "zh" ? "演化中" : "Evolving");
    assert.doesNotMatch(s0.get("state-badge").textContent, /Decaying|衰减/);

    // #h1/spikes/4/ties-up/1: step-1 0.50 ULP and +50% jump
    const s1 = bootController(lang, "#h1/spikes/4/ties-up/1");
    assert.equal(s1.get("state-badge").textContent, lang === "zh" ? "已冻结" : "Frozen");
    assert.match(s1.get("explain").textContent, /0\.50 ULP/);
    assert.match(s1.get("explain").textContent, /\+50%/);

    // #h1/spikes/4/ties-up/2: distinguishes first-step 0.50, current-step 0.25, and historical max <= 0.50
    const s2 = bootController(lang, "#h1/spikes/4/ties-up/2");
    const ex2 = s2.get("explain").textContent;
    assert.match(ex2, /0\.50 ULP/);
    assert.match(ex2, /0\.25 ULP/);
    assert.match(ex2, /0\.50 ≤ 0\.50 ULP/);

    // #h1/spikes/4/half-to-even/0: does NOT predict a nonzero frozen plateau; predicts decay to 0 at step 1
    const h0 = bootController(lang, "#h1/spikes/4/half-to-even/0");
    const exH0 = h0.get("explain").textContent;
    assert.doesNotMatch(exH0, /plateau|非零|平台/i);
    assert.match(exH0, lang === "zh" ? /第 1 步.*归零/ : /step 1 decays to 0/i);

    const h1 = bootController(lang, "#h1/spikes/4/half-to-even/1");
    assert.equal(h1.get("state-badge").textContent, lang === "zh" ? "零平衡态" : "Zero eq.");
  }
});

test("SVG y-range accommodates continuous spikes peak (~1.08866) cleanly with no heading overlap", () => {
  const xPeak = Math.acos(Math.sqrt(2 / 3)) / Math.PI;
  const peak = model.continuousAt("spikes", 4, 0, xPeak);
  assert.ok(Math.abs(peak - 8 / (3 * Math.sqrt(6))) < 1e-12);
  assert.ok(peak > 1.0886 && peak < 1.0887);
  for (const lang of ["en", "zh"]) {
    const app = bootController(lang, "#h1/spikes/4/ties-up/0");
    const svg = app.get("chart").innerHTML;
    assert.doesNotMatch(svg, /Temperature u|温度 u/, "chart heading must stay outside SVG plot area");
    const match = /<polyline class="line-cont" points="([^"]+)"/.exec(svg);
    assert.ok(match, "missing continuous PDE polyline");
    const ys = match[1].trim().split(/\s+/).map(p => Number(p.split(",")[1]));
    const minY = Math.min(...ys);
    assert.ok(minY >= 18, `continuous curve y=${minY} intruded into top margin (< 18)`);
  }
});

test("clicking #language with real web/shared/lang.js preserves active #h1 state even from #main", () => {
  const challenge = bootController("en", "#stationary", {withRealLang:true});
  challenge.clickLanguage();
  assert.equal(challenge.navigated[0],"https://example.org/OpenSciLang/zh/heat-dissipation.html#stationary");
  // Direct #main landing in EN -> clicking #language switches to ZH with active default #h1 state
  const direct = bootController("en", "#main", {withRealLang: true});
  assert.equal(direct.location.hash, "#main");
  assert.ok(String(direct.get("language").href).endsWith("zh/heat-dissipation.html#h1/parabola/8/ties-up/16"));
  direct.clickLanguage();
  assert.equal(direct.navigated.length, 1);
  assert.equal(direct.navigated[0], "https://example.org/OpenSciLang/zh/heat-dissipation.html#h1/parabola/8/ties-up/16");

  // Active #h1/spikes/4/ties-up/1 in ZH -> hashchange to #main -> clicking #language switches to EN with #h1/spikes/4/ties-up/1
  const switched = bootController("zh", "#h1/spikes/4/ties-up/1", {withRealLang: true});
  switched.triggerHashChange("#main");
  assert.equal(switched.location.hash, "#main");
  switched.clickLanguage();
  assert.equal(switched.navigated.length, 1);
  assert.equal(switched.navigated[0], "https://example.org/OpenSciLang/heat-dissipation.html?lang=en#h1/spikes/4/ties-up/1");
});

test("comparison table labels, step-m vs historical max error, and static copy are accurate in EN and ZH", () => {
  const enHtml = read("heat-dissipation.html");
  const zhHtml = read("zh/heat-dissipation.html");
  assert.match(enHtml, />Max step err \(1\.\.m\)<\/th>/);
  assert.match(zhHtml, />最大单步误差 \(1\.\.m\)<\/th>/);
  assert.match(enHtml, /\[0\.25, 0, 0\.25\] ULP/);
  assert.match(zhHtml, /\[0\.25, 0, 0\.25\] ULP/);
  assert.match(zhHtml, /u_t = α u_xx/);
  assert.match(enHtml, /\(sin\(πx\) \+ sin\(3πx\)\) \/ √2/);
  assert.match(zhHtml, /\(sin\(πx\) \+ sin\(3πx\)\) \/ √2/);
  assert.match(enHtml, /N²x\(1 − x\)/);
  assert.match(zhHtml, /N²x\(1 − x\)/);
  assert.match(enHtml, /IEEE-754 binary64/);
  assert.match(zhHtml, /IEEE-754 binary64/);
  assert.doesNotMatch(enHtml, /1e-15/);
  assert.doesNotMatch(zhHtml, /1e-15/);
  assert.doesNotMatch(read("web/experiments/heat-dissipation-model.js"), /1e-15/);
  assert.match(enHtml, /2\.4e-13/);
  assert.match(zhHtml, /2\.4e-13/);
  assert.doesNotMatch(zhHtml, /frozen at m = 0|decays to \[0, 6|\(sum = 2/);

  for (const lang of ["en", "zh"]) {
    // spikes / ties-up / m=2: step 2 local error is 0.25 ULP while historical max (1..2) is 0.50 ULP
    const sp2 = bootController(lang, "#h1/spikes/4/ties-up/2");
    assert.equal(sp2.get("m-step-err").textContent, "0.50 ULP (≤ 0.50 ✓)");
    assert.equal(sp2.get("m-step-err-sub").textContent, lang === "zh" ? "第 2 步: 0.25 (≤ 0.50 ✓)" : "step 2: 0.25 (≤ 0.50 ✓)");
    const spRows = sp2.get("compare-rows").children;
    assert.equal(spRows[0].children[3].textContent, "0.50 ✓");
    assert.match(spRows[0].children[3].getAttribute("title"), /0\.25 ULP.*0\.50 ULP/);
    assert.equal(spRows[1].children[3].textContent, "0.50 ✓");
    assert.equal(spRows[2].children[3].textContent, "0.50 ✓");

    // parabola / N=8 / floor / m=23: decayed to 0 at m=22 so step 23 error is 0.00 ULP while historical max (1..23) is 0.75 ULP
    const fl23 = bootController(lang, "#h1/parabola/8/floor/23");
    assert.equal(fl23.get("m-step-err").textContent, "0.75 ULP (> 0.50 ✗)");
    assert.equal(fl23.get("m-step-err-sub").textContent, lang === "zh" ? "第 23 步: 0.00 (≤ 0.50 ✓)" : "step 23: 0.00 (≤ 0.50 ✓)");
    assert.match(fl23.get("explain").textContent, /0\.00 ULP/);
    assert.match(fl23.get("explain").textContent, /0\.75 ULP/);
    const flRows = fl23.get("compare-rows").children;
    assert.equal(flRows[1].children[1].textContent, "0 (−100.0%)");
    assert.equal(flRows[1].children[3].textContent, "0.75 ✗");
    assert.match(flRows[1].children[3].getAttribute("title"), /0\.00 ULP.*0\.75 ULP/);
    assert.equal(flRows[0].children[3].textContent, "0.50 ✓");
    assert.equal(flRows[2].children[3].textContent, "0.50 ✓");
  }
});

test("#h1/spikes/4/ties-up/40 formats tiny positive exact sum and L2^2 in scientific notation rather than 0.00", () => {
  const sim = model.simulate("spikes", 4, "ties-up", 40);
  assert.ok(sim.exactSum > 0 && sim.exactSum < 0.01);
  assert.ok(sim.exactSqSum > 0 && sim.exactSqSum < 1e-5);

  for (const lang of ["en", "zh"]) {
    const app = bootController(lang, "#h1/spikes/4/ties-up/40");
    const refRow = app.get("compare-rows").children[3];
    const refSum = refRow.children[1].textContent;
    const refSq = refRow.children[2].textContent;
    assert.doesNotMatch(refSum, /^0\.00\b/);
    assert.doesNotMatch(refSq, /^0\.00$/);
    assert.match(refSum, /e-\d+/);
    assert.match(refSq, /e-\d+/);
    assert.doesNotMatch(app.get("m-sum-sub").textContent, /0\.0$/);
    assert.doesNotMatch(app.get("m-sq-sub").textContent, /0\.0$/);
    assert.match(app.get("m-sum-sub").textContent, /e-\d+/);
    assert.match(app.get("m-sq-sub").textContent, /e-\d+/);
  }
});

test("stationary extension covers both parities, first arrival and both huge exact sums", () => {
  const T = (u,rule) => u.map((x,j) => j && j < u.length-1 ?
    model.roundQuarter(u[j-1]+2*x+u[j+1],rule) : 0);
  for (let n = 2; n <= 64; n++) {
    const p = Array.from({length:n+1}, (_,j) => j*(n-j));
    const q = p.map((x,j) => n%2 ? x : x-Math.min(j,n-j));
    assert.deepEqual(T(p,"ties-up"),p);
    assert.deepEqual(T(q,"half-to-even"),q);
    assert.deepEqual(T(p.map(() => 0),"floor"),p.map(() => 0));
    let u = p;
    if (n%2) continue;
    for (let step = 0; step < n-1; step++) {
      assert.notDeepEqual(u,q);
      if (step%2 === 0) assert.deepEqual(u,p.map((x,j) => x-Math.min(step/2,j,n-j)));
      u = T(u,"half-to-even");
    }
    assert.deepEqual(u,q);
  }
  for (const locale of ["en","zh"]) {
    const prompt = read("prompts/heat-fixed-points-"+locale+".txt");
    assert.match(prompt,/10\^18/);
    assert.doesNotMatch(prompt,/166666|N[−-]1|stationary-proof/);
    const html = read((locale === "zh" ? "zh/" : "")+"heat-dissipation.html");
    const proof = html.split('<details id="stationary-proof">')[1].split("</details>")[0];
    for (const n of [10n**18n,10n**18n+1n]) {
      const s = n*(n-1n)*(n+1n)/6n, even = n%2n ? s : s-n*n/4n;
      assert.ok(proof.includes("<br>0<br>"+s+"<br>"+even+"</p>"));
    }
  }
});

test("the exact gap first opens after half a grid, even when binary64 rounds it away", () => {
  const zero = {numerator:"0", denominator:"1"};
  for (let n = 4; n <= 510; n += 2) {
    assert.deepEqual(model.parabolaGap(n,n/2), zero);
    assert.deepEqual(model.parabolaGap(n,n/2+1), {numerator:"1", denominator:String(2n ** BigInt(n))});
  }
  assert.deepEqual(model.parabolaGap(4,0),zero);
  for (const m of [-1,1.25,257]) assert.throws(() => model.parabolaGap(64,m), RangeError);
  for (const lang of ["en","zh"]) {
    const equality = bootController(lang, "#h1/parabola/64/ties-up/32");
    assert.deepEqual(equality.getSavedJSON().exact_parabola_gap_ulp,zero);
    const app = bootController(lang, "#h1/parabola/64/ties-up/33");
    assert.match(app.get("m-cum-err").textContent, /^< 16\.500/);
    assert.match(app.get("m-cum-err-sub").textContent, /1\/18446744073709551616/);
    assert.deepEqual(app.getSavedJSON().exact_parabola_gap_ulp,{numerator:"1",denominator:"18446744073709551616"});
    assert.equal(bootController(lang,"#h1/parabola/8/floor/3").getSavedJSON().exact_parabola_gap_ulp,null);
  }
});

test("independent BigInt exact rational (num / 4^m) audit of exactDiscrete binary64 rounding at small and large m", () => {
  function exactBigIntFTCS(preset, N, step) {
    let num = model.initialProfile(preset, N).map(BigInt);
    let den = 1n;
    for (let s = 0; s < step; s++) {
      const next = new Array(N + 1).fill(0n);
      for (let j = 1; j < N; j++) next[j] = num[j - 1] + 2n * num[j] + num[j + 1];
      num = next;
      den *= 4n;
    }
    return {num, den};
  }
  function floatToExactRational(f) {
    if (f === 0) return {n: 0n, d: 1n};
    const buf = new ArrayBuffer(8);
    new DataView(buf).setFloat64(0, f);
    const bits = new DataView(buf).getBigUint64(0);
    const exp = Number((bits >> 52n) & 0x7ffn);
    const frac = bits & ((1n << 52n) - 1n);
    const mant = (1n << 52n) | frac;
    const shift = exp - 1023 - 52;
    return shift >= 0 ? {n: mant << BigInt(shift), d: 1n} : {n: mant, d: 1n << BigInt(-shift)};
  }
  function maxNodalFloatErr(exactFloatArr, {num, den}) {
    let maxErr = 0;
    for (let j = 0; j < exactFloatArr.length; j++) {
      const fr = floatToExactRational(exactFloatArr[j]);
      const lhs = fr.n * den;
      const rhs = num[j] * fr.d;
      const diffNum = lhs > rhs ? lhs - rhs : rhs - lhs;
      const diff = Number((diffNum * 10n ** 24n) / (fr.d * den)) / 1e24;
      if (diff > maxErr) maxErr = diff;
    }
    return maxErr;
  }

  // Small m with dyadic 4^m * peak <= 2^53: exact zero rounding error vs BigInt / 4^m.
  const exactSmall = exactBigIntFTCS("parabola", 8, 16);
  const simSmall = model.simulate("parabola", 8, "ties-up", 16);
  assert.equal(maxNodalFloatErr(simSmall.profile.exactDiscrete, exactSmall), 0);

  // N = 16, m = 34: binary64 incurs ~5.3e-15 nodal absolute error (> 1e-15).
  const exact16 = exactBigIntFTCS("parabola", 16, 34);
  const sim16 = model.simulate("parabola", 16, "ties-up", 34);
  const err16 = maxNodalFloatErr(sim16.profile.exactDiscrete, exact16);
  assert.ok(err16 > 5e-15 && err16 < 6e-15, `expected ~5.3e-15, got ${err16}`);

  // N = 64, m = 33: center node's exact mathematical error is 16.5 - 2^-64 while binary64 reports 16.5,
  // and maximum nodal absolute error reaches ~2.4e-13.
  const exact64 = exactBigIntFTCS("parabola", 64, 33);
  const sim64 = model.simulate("parabola", 64, "ties-up", 33);
  const err64 = maxNodalFloatErr(sim64.profile.exactDiscrete, exact64);
  assert.ok(err64 > 2.3e-13 && err64 < 2.5e-13, `expected ~2.4e-13, got ${err64}`);
  assert.equal(sim64.maxCumErrUlp, 16.5);
  const mid = 32;
  const centerExactDiffNum = BigInt(sim64.profile.quantized[mid]) * exact64.den - exact64.num[mid];
  const halfMNum = (33n * exact64.den) / 2n;
  // exact64.den = 4^33 = 2^66, so (halfMNum - centerExactDiffNum) / exact64.den = 4 / 2^66 = 2^-64.
  assert.equal(exact64.den, 1n << 66n);
  assert.equal(halfMNum - centerExactDiffNum, 4n);
});

test("all 1,107 UI states never pair a current-step error <= 0.50 with > 0.50 ✗ (or vice versa) in EN and ZH", () => {
  const states = [];
  for (const rule of model.RULES) {
    for (let step = 0; step <= model.UI_MAX_STEP; step++) {
      states.push({preset: "spikes", N: 4, rule, step});
    }
    for (const N of model.GRID_SIZES) {
      for (let step = 0; step <= model.UI_MAX_STEP; step++) {
        states.push({preset: "parabola", N, rule, step});
      }
    }
  }
  assert.equal(states.length, 1107);

  for (const lang of ["en", "zh"]) {
    const app = bootController(lang, "#h1/parabola/8/ties-up/16");
    for (const st of states) {
      app.triggerHashChange(model.formatHash(st));
      const histText = app.get("m-step-err").textContent;
      const subText = app.get("m-step-err-sub").textContent;

      const histMatch = /^(\d+\.\d{2}) ULP \((≤ 0\.50 ✓|> 0\.50 ✗)\)$/.exec(histText);
      assert.ok(histMatch, `unexpected historical badge format (${lang}): ${histText}`);
      const histVal = Number(histMatch[1]);
      assert.equal(histMatch[2], histVal <= 0.5 ? "≤ 0.50 ✓" : "> 0.50 ✗", `${lang} ${model.formatHash(st)} hist=${histText}`);

      const subMatch = /(?:step \d+: |第 \d+ 步: )(\d+\.\d{2}) \((≤ 0\.50 ✓|> 0\.50 ✗)\)$/.exec(subText);
      assert.ok(subMatch, `unexpected step badge format (${lang}): ${subText}`);
      const stepVal = Number(subMatch[1]);
      assert.equal(subMatch[2], stepVal <= 0.5 ? "≤ 0.50 ✓" : "> 0.50 ✗", `${lang} ${model.formatHash(st)} sub=${subText}`);
    }
  }
});

test("JSON snapshot export preserves unrounded binary64 exact sums and matches exported exactDiscrete profile", () => {
  for (const hash of [
    "#h1/parabola/64/ties-up/0",
    "#h1/parabola/64/ties-up/16",
    "#h1/parabola/8/floor/23",
    "#h1/spikes/4/ties-up/40"
  ]) {
    const app = bootController("en", hash);
    const snap = app.getSavedJSON();
    const sumExact = snap.profile.exactDiscrete.reduce((a, b) => a + b, 0);
    const sqSumExact = snap.profile.exactDiscrete.reduce((a, b) => a + b * b, 0);
    assert.equal(snap.exact_sum, sumExact, hash);
    assert.equal(snap.exact_sq_sum, sqSumExact, hash);
    if (hash === "#h1/parabola/64/ties-up/0") {
      assert.equal(snap.sq_sum, 35791392);
      assert.equal(snap.exact_sq_sum, 35791392);
      assert.equal(snap.sum, 43680);
      assert.equal(snap.exact_sum, 43680);
      assert.equal(snap.max_disc_cont_diff, 0);
    }
  }
});

test("profile overlap note labels nodal difference accurately without false visual-overlap claims, and step 0 has zero nodal diff", () => {
  for (const N of model.GRID_SIZES) {
    const p0 = model.simulate("parabola", N, "ties-up", 0);
    assert.equal(p0.maxDiscContDiff, 0, `parabola N=${N} step 0 must have exact zero nodal diff`);
    assert.deepEqual(p0.profile.continuous, p0.profile.exactDiscrete);
  }
  const s0 = model.simulate("spikes", 4, "ties-up", 0);
  assert.equal(s0.maxDiscContDiff, 0);
  assert.deepEqual(s0.profile.continuous, [0, 1, 0, 1, 0]);

  // continuousAt reuses fourierEvaluator cleanly and matches continuousSamples.
  const samples = model.continuousSamples("parabola", 8, 5, 8);
  for (const [x, y] of samples) {
    assert.equal(model.continuousAt("parabola", 8, 5, x), y);
  }

  for (const lang of ["en", "zh"]) {
    for (const hash of ["#h1/parabola/4/ties-up/0", "#h1/parabola/8/ties-up/16", "#h1/spikes/4/ties-up/0"]) {
      const app = bootController(lang, hash);
      const note = app.get("profile-overlap").textContent;
      assert.match(note, lang === "zh" ? /节点最大差 \|精确 FTCS − 连续解\|/ : /max nodal \|exact FTCS − continuous\|/);
      assert.doesNotMatch(note, /visually overlap|几乎重合/);
    }
  }
});

test("half-to-even explanation states exact 4 u_j - 2 = 2 (mod 4) step-1 behavior without 'odd remainders' in EN and ZH", () => {
  // Verify the mathematical claim on step 1 for parabola N = 8: odd nodes drop by 1, even nodes stay unchanged.
  const u0 = model.initialProfile("parabola", 8);
  const h1 = model.simulate("parabola", 8, "half-to-even", 1);
  for (let j = 1; j < 8; j++) {
    assert.equal(h1.profile.quantized[j], u0[j] % 2 === 1 ? u0[j] - 1 : u0[j]);
  }

  for (const lang of ["en", "zh"]) {
    const app = bootController(lang, "#h1/parabola/8/half-to-even/1");
    const ex = app.get("explain").textContent;
    assert.doesNotMatch(ex, /odd remainders|奇数余数/i);
    assert.match(ex, /4 u_j − 2 ≡ 2 \(mod 4\)/);
    if (lang === "en") {
      assert.match(ex, /step 1 lowers odd-valued nodes by 1 to the nearest even integer while leaving even-valued nodes unchanged/);
    } else {
      assert.match(ex, /第 1 步将奇数值节点减 1 舍入至最近偶数而偶数值节点不变/);
    }
  }
});

test("displayed time values at N = 64 for m = 0, 1, 2, 3, 4 are pairwise distinct in EN and ZH", () => {
  const expected = ["0", "6.104e-5", "1.221e-4", "1.831e-4", "2.441e-4"];
  for (const lang of ["en", "zh"]) {
    const seen = [];
    for (let m = 0; m <= 4; m++) {
      const app = bootController(lang, `#h1/parabola/64/ties-up/${m}`);
      const out = app.get("step-out").textContent;
      assert.equal(out, `m = ${m} · t = ${expected[m]}`, `${lang} m=${m}`);
      seen.push(out.split("t = ")[1]);
    }
    assert.equal(new Set(seen).size, 5, `${lang} N=64 time strings must be pairwise distinct`);
  }
});

test("simulate() validates optional shared reference metadata and array shapes", () => {
  const ref = model.simulate("parabola", 8, "ties-up", 5);
  const validShared = {
    preset: "parabola",
    N: 8,
    step: 5,
    exactDiscrete: ref.profile.exactDiscrete,
    continuous: ref.profile.continuous
  };
  const withShared = model.simulate("parabola", 8, "half-to-even", 5, validShared);
  const withoutShared = model.simulate("parabola", 8, "half-to-even", 5);
  assert.deepEqual(withShared, withoutShared);

  for (const badShared of [
    null,
    "invalid",
    {exactDiscrete: ref.profile.exactDiscrete, continuous: ref.profile.continuous},
    {...validShared, preset: "spikes"},
    {...validShared, N: 16},
    {...validShared, step: 6},
    {...validShared, exactDiscrete: ref.profile.exactDiscrete.slice(0, -1)},
    {...validShared, continuous: [...ref.profile.continuous.slice(0, -1), NaN]}
  ]) {
    assert.throws(() => model.simulate("parabola", 8, "half-to-even", 5, badShared), RangeError);
  }

  // Sparse arrays (holes) must be rejected explicitly rather than skipped by Array.prototype.every.
  const partialSparse = [0, , 0.5, 0.5, 0];
  for (const sparseShared of [
    {preset: "spikes", N: 4, step: 1, exactDiscrete: new Array(5)},
    {preset: "spikes", N: 4, step: 1, continuous: new Array(5)},
    {preset: "spikes", N: 4, step: 1, exactDiscrete: partialSparse},
    {preset: "spikes", N: 4, step: 1, continuous: partialSparse}
  ]) {
    assert.throws(() => model.simulate("spikes", 4, "ties-up", 1, sparseShared), RangeError);
  }
});

test("numerical profile table displays exact grid fractions j/N for N = 6, 8, 12, and 64 in EN and ZH", () => {
  const expectedByN = {
    6: ["0 (0/6)", "1 (1/6)", "2 (2/6)", "3 (3/6)", "4 (4/6)", "5 (5/6)", "6 (6/6)"],
    8: ["0 (0/8)", "1 (1/8)", "2 (2/8)", "3 (3/8)", "4 (4/8)", "5 (5/8)", "6 (6/8)", "7 (7/8)", "8 (8/8)"],
    12: ["0 (0/12)", "2 (2/12)", "4 (4/12)", "6 (6/12)", "8 (8/12)", "10 (10/12)", "12 (12/12)"],
    64: ["0 (0/64)", "8 (8/64)", "16 (16/64)", "24 (24/64)", "32 (32/64)", "40 (40/64)", "48 (48/64)", "56 (56/64)", "64 (64/64)"]
  };
  for (const lang of ["en", "zh"]) {
    for (const [N, expectedCoords] of Object.entries(expectedByN)) {
      const app = bootController(lang, `#h1/parabola/${N}/ties-up/16`);
      const coords = app.get("profile-rows").children.map(tr => tr.children[0].textContent);
      assert.deepEqual(coords, expectedCoords, `${lang} N=${N}`);
    }
  }
  assert.match(read("heat-dissipation.html"), /Sum of squares \(∑u²\)/);
  assert.match(read("zh/heat-dissipation.html"), /平方和 L2²/);
  assert.match(read("web/experiments/heat-dissipation.css"), /\.line-init \{[^}]*stroke:#ffffff6e/);
});
