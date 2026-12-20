"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {runPython} = require("./python.cjs");
const test = require("node:test");
const {prepare,comment} = require("../web/desk/first.js");
const base = path.join(__dirname, "..");
const read = name => fs.readFileSync(path.join(base,name),"utf8");
const sample = {finding:"A change in the timing", steps:"t = 0, 1, 2\n对照半秒偏差",
  evidence:"Third Day, Corollary I", limits:"Uniform acceleration", stem:"half-step"};

test("each starter matches the live task catalog and passes the submission checker", () => {
  const {tasks, sources} = JSON.parse(read("catalog.json"));
  const records = [];
  for (const page of ["first.html","zh/first.html"]) {
    const cards = [...read(page).matchAll(/<article id="([^"]+)" data-source="([^"]+)" data-issue="(\d+)"/g)];
    assert.deepEqual(cards.map(c => c[1]), ["galileo-attack", "spring-compose", "parallel-model"]);
    for (const card of cards) {
      const [,id,source,number] = card;
      const task = tasks.find(t => t.id === id);
      assert.equal(task.issue, Number(number));
      assert.equal(task.source, source);
      const html = read(page).slice(card.index).split("</article>")[0];
      assert.ok(html.includes('href="' + sources.find(s => s.id === source).url + '"'), id);
      assert.ok(html.includes('href="https://github.com/Ephemeral6/OpenSciLang/issues/' + number + '"'), id);
      const {name,json} = prepare(id, source, sample);
      assert.equal(name, "half-step.json");
      assert.equal(JSON.parse(json).draft.artifact, sample.steps);
      records.push(JSON.parse(json));
    }
  }
  const check = runPython(["-B", "-c", [
    "import json,sys,contribute,swarm",
    "tasks,_=swarm.load_catalog(contribute.ROOT / 'catalog.json')",
    "for row in json.load(sys.stdin.buffer): contribute.check(row,row['task'],tasks)"
  ].join("\n")], {cwd:base, encoding:"utf8", input:JSON.stringify(records), timeout:15000});
  assert.equal(check.status,0,String(check.error || check.stderr));
});

test("a note needs no filename and keeps all four fields literal in either language", () => {
  const {stem, ...fields} = sample;
  const text = "x = 1\n~~~\n~~~~~~\n```\n@reader /claim\n![image](https://example.org)\n</textarea>";
  for (const lang of ["zh", "en"]) {
    const {markdown} = comment("galileo-attack", {...fields, steps:text}, lang);
    assert.ok(markdown.includes(lang === "zh" ? "原文依据与复现方法" : "Source and reproduction"));
    assert.ok(markdown.includes("`galileo-attack`"));
    assert.ok(markdown.includes("~~~~~~~text\n" + text + "\n~~~~~~~"));
    assert.ok(!markdown.includes(stem));
    assert.ok(!markdown.includes("github.com"));
    assert.deepEqual([...markdown.matchAll(/^(~+)text\n([\s\S]*?)\n\1$/gm)].map(m=>m[2]),
      [fields.finding, text, fields.evidence, fields.limits]);
    assert.deepEqual(comment("galileo-attack",{...fields,steps:text,stem:"../bad"},lang),{markdown});
  }
});

test("empty, demo and oversize comments stay out of the preview", () => {
  const make = edit => comment("spring-compose",{...sample, ...edit},"en");
  for (const key of ["finding","steps","evidence","limits"]) {
    assert.equal(make({[key]:"   "}).error,"fields");
    assert.equal(make({[key]:null}).error,"fields");
  }
  assert.equal(make({finding:"  [DEMO example"}).error,"fields");
  assert.equal(make({limits:"x".repeat(65536)}).error,"long");
});

test("no placeholders, path traversal, blank fields or oversized JSON", () => {
  const make = edit => prepare("galileo-attack","galileo",{...sample,...edit});
  for (const stem of ["", "../x","a/b", "a\\b","a.json","ABC","-name","a".repeat(65)]) {
    assert.equal(make({stem}).error,"stem");
  }
  for (const field of ["finding","steps","evidence","limits"]) {
    assert.equal(make({[field]:" \n"}).error,"fields");
  }
  assert.equal(make({finding:"  [DEMO text"}).error,"fields");
  assert.equal(make({steps:"字".repeat(44000)}).error,"size");
  const raw = "</textarea><img onerror='doNotRun()'>\n\"test\"";
  assert.equal(JSON.parse(make({steps:raw}).json).draft.artifact,raw);
});
