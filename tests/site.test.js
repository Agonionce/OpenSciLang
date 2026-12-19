"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const read = file => fs.readFileSync(path.join(__dirname, "..", file), "utf8");

test("featured tasks, sources and field notes have an English reading guide", () => {
  const {tasks, sources} = JSON.parse(read("catalog.json"));
  const window = {};
  vm.runInNewContext(read("catalog-en.js"), {window});
  const en = window.featuredEN;
  for (const task of tasks) {
    assert.ok(en.tasks[task.id]?.title && en.tasks[task.id]?.brief, task.id);
    if (task.example) assert.ok(en.notes[task.id]?.summary, task.id);
  }
  for (const source of sources) assert.ok(en.sources[source.id], source.id);
});

test("challenge links match across both READMEs, the homepage and the lab", () => {
  const {cases} = require("../rules.js");
  for (const {id} of cases) {
    for (const [name,lang] of [["README.md","en"],["README.zh-CN.md","zh"]]) {
      assert.ok(read(name).includes("challenges.html?lang=" + lang + "#" + id));
    }
    assert.ok(read("index.html").includes('href="./challenges.html#' + id + '"'));
    assert.ok(read("challenges.html").includes('href="#' + id + '"'));
  }
});
