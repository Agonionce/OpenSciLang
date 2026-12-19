"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const entry = file => ({path: file, mode: "100644", type: "blob"});
const snapshot = tree => ({tree, truncated: false});

test("every contribution path is discoverable without a second manifest", async () => {
  const {indexRecords} = await import("../record-links.mjs");
  const base = path.join(__dirname, "../contributions");
  const entries = [];
  for (const id of fs.readdirSync(base)) {
    for (const file of fs.readdirSync(path.join(base, id))) {
      entries.push(entry("contributions/" + id + "/" + file));
    }
  }
  const index = indexRecords(snapshot(entries));
  for (const item of entries) {
    const [, id, file] = item.path.split("/");
    assert.ok(index.get(id)?.has(file), item.path);
  }
  assert.ok(index.get("elastic-88988747ee18").has("density-identifiability.json"));
});

test("incomplete trees, symlinks, directories and unexpected paths are not trusted", async () => {
  const {indexRecords} = await import("../record-links.mjs");
  const valid = entry("contributions/ohm-source/page-images.json");
  assert.equal(indexRecords({truncated: true, tree: [valid]}), null);
  assert.equal(indexRecords({}), null);
  const index = indexRecords(snapshot([
    valid, valid, {...entry("contributions/task/link.json"), mode: "120000"},
    {...entry("contributions/task/name.json"), type: "tree"},
    entry("contributions/../escape.json"), entry("contributions/task/bad?.json"),
    entry("contributions/task/dir/file.json"), entry("docs/other.json"), null
  ]));
  assert.deepEqual([...index.keys()], ["ohm-source"]);
  assert.deepEqual([...index.get("ohm-source")], ["page-images.json"]);
});

test("two tasks share a single anonymous request and never fetch the submissions", async t => {
  let requests = 0;
  t.mock.method(globalThis, "fetch", async (url, options) => {
    requests++;
    assert.equal(url, "https://api.github.com/repos/Ephemeral6/OpenSciLang/git/trees/main?recursive=1");
    assert.equal(options.credentials, "omit");
    return {ok: true, json: async () => snapshot([entry("contributions/demo/a.json")])};
  });
  const {showRecords} = await import("../record-links.mjs");
  assert.equal(requests, 0);
  const first = {}, second = {};
  await Promise.all([first, second].map(slot => showRecords(slot, "absent", en => en)));
  assert.equal(requests, 1);
  assert.ok(first.hidden && second.hidden);
});

test("rate limits fall back to public paths under either language", async t => {
  const saved = JSON.parse(fs.readFileSync(path.join(__dirname, "../record-index.json"), "utf8"));
  assert.equal(saved.length, new Set(saved).size);
  for (const name of saved) {
    assert.match(name, /^contributions\/[a-z0-9_-]+\/[a-z0-9-]+\.json$/);
    assert.ok(fs.lstatSync(path.join(__dirname, "..", name)).isFile(), name);
  }
  let requests = 0;
  t.mock.method(globalThis, "fetch", async (url, options) => {
    requests++;
    assert.equal(options.credentials, "omit");
    if (requests === 1) return {ok: false, status: 403};
    assert.ok(url.pathname.endsWith("/record-index.json"));
    return {ok: true, json: async () => [...saved, "contributions/../bad.json"]};
  });
  const old = globalThis.document;
  globalThis.document = {createElement: () => ({})};
  t.after(() => {
    if (old) globalThis.document = old;
    else delete globalThis.document;
  });
  const {showRecords} = await import("../record-links.mjs?fallback");
  for (const name of saved) {
    const slot = {
      children: [],
      replaceChildren(...args) { this.children = args; },
      append(...args) { this.children.push(...args); },
      get childElementCount() { return this.children.filter(x=>typeof x==="object").length; }
    };
    const id = name.split("/")[1];
    await showRecords(slot, id, (en, zh) => zh);
    assert.ok(slot.children.some(a => a.href?.endsWith("/blob/main/" + name)), name);
    assert.ok(slot.children.some(a => a.href?.endsWith("/tree/main/contributions/" + id)));
  }
  assert.equal(requests, 2);
});
