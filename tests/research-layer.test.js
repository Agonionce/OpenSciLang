"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {item, power, discovery} = require("../web/research/research-layer.js");
const {cases} = require("../web/research/research-l5.js");
const read = name => fs.readFileSync(path.resolve(__dirname,"..",name),"utf8").replace(/\r/g,"").trimEnd();

test("bilingual design briefs reproduce the published files", () => {
  for (const lang of ["en","zh"]) {
    const zh = lang === "zh";
    assert.equal(item.prompt[lang],read("audits/layer/open"+(zh?".zh":"")+".txt"));
    const html = read((zh?"zh/":"")+"research.html");
    assert.ok(html.indexOf("web/research/research-layer.js") > 0);
    assert.ok(html.indexOf("web/research/research-layer.js") < html.indexOf("web/research/research.js"));
    for (const link of ["notebooks/layer.ipynb","audits/layer/derivation.md","#discovery"])
      assert.ok(html.includes(link));
  }
});

test("source-only handoffs have one edition and no task-specific hints", () => {
  const list = discovery(cases);
  assert.equal(list.length, 9);
  assert.equal(list[0].prompt.en,read("audits/layer/discovery.txt"));
  assert.equal(new Set(list.map(c => c.id)).size,9);
  for (const lang of ["en","zh"]) {
    const forms = list.map(c => {
      const prompt = c.prompt[lang], source = c.sources[0];
      assert.deepEqual(prompt.match(/https:\S+/g), [source.url]);
      assert.doesNotMatch(prompt, /#page|OpenSciLang|github\.com|reflection|反射|200π|§4|31\)|#30[59]|74\.07|0\.134|residual|增储|折返|#353|tide|tidal|aliasing|sampling|海温|潮流|采样|混叠/i);
      return prompt.replace(source.label,"").replace(source.url,"");
    });
    assert.equal(new Set(forms).size, 1);
  }
});

test("paper 08 keeps the blind task separate from the design problem and replay", () => {
  for (const lang of ["en","zh"]) {
    const html = read((lang === "zh" ? "zh/" : "")+"research.html");
    const intro = html.split('<details class="field" id="sensor-review" hidden>')[1].split("</summary>")[0];
    const blind = read("prompts/discovery/08-"+lang+".txt");
    const design = read("prompts/sensor-"+lang+".txt");
    assert.doesNotMatch(intro+blind,/sensor\b|twist|corner|#410|传感器|扭率|角点|254|307|333|1\.488/i);
    for (const token of ["3.925","1.488","333","439","1.484","1.482","3.142","CC BY 4.0"])
      assert.ok(design.includes(token));
    assert.doesNotMatch(design,/254|307|8374|6\.625|#410|github\.com/);
    assert.ok(html.includes("prompts/sensor-"+lang+".txt"));
    assert.ok(html.includes("https://github.com/Ephemeral6/OpenSciLang/pull/410"));
  }
});

test("paper 07 keeps both readings inside a closed panel with a neutral summary", () => {
  const panel = read("research.html").match(/<details class="field" id="tide-review" hidden>([\s\S]*?)<\/details>/);
  assert.ok(panel);
  const summary = panel[1].match(/<summary.*?<\/summary>/)[0];
  assert.doesNotMatch(summary, /tide|tidal|sampling|current|#353|海温|潮流|采样|流向/i);
  assert.ok(panel[1].includes('href="./tides.html"'));
  assert.ok(panel[1].includes('href="https://github.com/Ephemeral6/OpenSciLang/pull/353"'));
  for (const lang of ["en","zh"]) {
    const prefix = lang === "en" ? "" : "zh/";
    const href = (prefix ? "../" : "./")+"prompts/tides-"+lang+".txt";
    for (const file of ["research.html","tides.html"])
      assert.ok(read(prefix+file).includes('href="'+href+'"'));
    const task = read("prompts/tides-"+lang+".txt");
    assert.match(task, /400\/207/);
    assert.match(task, /14\/207/);
    assert.match(task, /2 < t < 3/);
    assert.doesNotMatch(task, /03:00|09:00|0\.0945|0\.945|http/);
  }
});

test("plot reproduces the Python solver and zero-reflection control", () => {
  for (const [frequency, expected] of [[99.5,1.313552312624858e-7],[99.721,4.1326430094208515e-7],
      [100,6.754906640350205e-7],[100.3,6.277296990479825e-7],[100.5,7.73055059306214e-8]]) {
    assert.ok(Math.abs(power(frequency)-expected) < 1e-18);
    assert.equal(power(frequency,true),0);
  }
  for (const f of [99.49,100.51,NaN,Infinity,undefined,"100"]) assert.throws(()=>power(f),RangeError);
});
