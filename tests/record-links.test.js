"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const entry = file => ({path: file, mode: "100644", type: "blob"});
const snapshot = tree => ({tree, truncated: false});

test("every contribution path is discoverable without a second manifest", async () => {
  const {indexRecords} = await import("../web/desk/record-links.mjs");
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
  const {indexRecords} = await import("../web/desk/record-links.mjs");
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
  const {showRecords} = await import("../web/desk/record-links.mjs");
  assert.equal(requests, 0);
  const first = {}, second = {};
  await Promise.all([first, second].map(slot => showRecords(slot, "absent", en => en)));
  assert.equal(requests, 1);
  assert.ok(first.hidden && second.hidden);
});

test("review links share one recent page, match full Atlas IDs and never display GitHub text", async t => {
  const base = "https://github.com/Ephemeral6/OpenSciLang/pull/";
  const heat = "heat-7167d23c0b0f", ice = "elastic-da776708bece";
  const pr = (number, title = heat) => ({number, state:"open", title, pull_request:{html_url:base+number}});
  const rows = [
    pr(363, "["+heat+"] <img src=x>"), pr(362, ice+"：复核 "+heat), pr(362),
    pr(361, heat+"a"), pr(360, heat+"-other"), pr(359, "pre_"+heat), pr(358, "x-"+heat),
    pr(357, heat.toUpperCase()), pr(356, [heat]), pr("355"), pr(0), pr(-1), pr(2.3), pr(2**53),
    {...pr(354), state:"closed"}, {...pr(353), pull_request:null},
    {...pr(352), pull_request:{html_url:base+"1"}},
    {...pr(351), pull_request:{html_url:"https://example.org/pull/351"}}, null
  ];
  const requests = [];
  t.mock.method(globalThis, "fetch", async (url, options) => {
    requests.push({url, options});
    return {ok:true, json:async () => rows};
  });
  globalThis.document = {createElement: tag => ({tag})};
  t.after(() => { delete globalThis.document; });
  const {showReviews} = await import("../web/desk/record-links.mjs?reviews");
  for (const id of [null, [heat], "heat", heat+"/files", heat+" other"]) {
    await showReviews({}, id, en => en);
  }
  assert.equal(requests.length, 0);
  const slot = () => ({parts:[], append(...args) { this.parts.push(...args); }});
  const a = slot(), b = slot(), c = slot();
  await Promise.all([showReviews(a, heat, en => en), showReviews(b, ice, (_,zh) => zh)]);
  await showReviews(c, "heat-aaaaaaaaaaaa", en => en);
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, "https://api.github.com/repos/Ephemeral6/OpenSciLang/issues?state=open&sort=created&direction=desc&per_page=100");
  assert.equal(requests[0].options.credentials, "omit");
  assert.equal(requests[0].options.referrerPolicy, "no-referrer");
  const links = node => node.parts.filter(child => child.tag === "a");
  assert.deepEqual(links(a).map(a => a.href), [base+"363", base+"362"]);
  assert.deepEqual(links(b).map(a => a.href), [base+"362"]);
  assert.ok(links(a).every(a => a.rel === "noopener noreferrer" && a.target === "_blank"));
  assert.doesNotMatch(JSON.stringify(a), /img src|example\.org/);
  assert.match(a.parts.join(""), /incomplete/);
  assert.match(b.parts.join(""), /独立复核/);
  assert.match(c.textContent, /No recent title match/);
});

test("review lookup failures stay distinct from an empty result, with no per-task retries", async t => {
  const failures = [
    {ok:false, status:403}, {ok:false, status:429}, {ok:true, json:async () => ({})}, null
  ];
  let calls = 0;
  t.mock.method(globalThis, "fetch", async () => {
    const response = failures[calls++];
    if (!response) throw new Error("offline");
    return response;
  });
  for (let i=0; i<failures.length; i++) {
    const {showReviews} = await import("../web/desk/record-links.mjs?error="+i);
    const a = {}, b = {};
    await showReviews(a, "heat-7167d23c0b0f", en => en);
    await showReviews(b, "elastic-da776708bece", (_,zh) => zh);
    assert.match(a.textContent, /unavailable/);
    assert.match(b.textContent, /暂时无法读取/);
    assert.equal(calls, i+1);
  }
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
    assert.equal(url.href, require("node:url").pathToFileURL(path.join(__dirname, "../record-index.json")).href);
    return {ok: true, json: async () => [...saved, "contributions/../bad.json"]};
  });
  const old = globalThis.document;
  globalThis.document = {createElement: () => ({})};
  t.after(() => {
    if (old) globalThis.document = old;
    else delete globalThis.document;
  });
  const {showRecords} = await import("../web/desk/record-links.mjs?fallback");
  for (const [page, query, browser, lang] of [
    ["index.html", "?lang=en", "zh-CN", "en"],
    ["index.html", "", "en-US", "en"],
    ["index.html", "", "zh-CN", "zh"],
    ["index.html", "?lang=zh", "en-US", "zh"],
    ["zh/index.html", "", "en-US", "zh"]
  ]) {
    const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");
    const html = read(page);
    const link = html.match(/<a [^>]*data-agent-guide[^>]*>/)[0];
    const guide = {href:link.match(/ href="([^"]+)"/)[1], dataset:{zhHref:link.match(/data-zh-href="([^"]+)"/)?.[1]}};
    const window = {};
    vm.runInNewContext(read("web/shared/lang.js"), {
      URL, window, navigator:{language:browser}, location:{href:"https://ephemeral6.github.io/OpenSciLang/"+page+query},
      document:{
        documentElement:{lang:html.match(/<html lang="([^"]+)"/)[1]},
        getElementById:() => ({addEventListener(){}}),
        querySelector:() => null,
        querySelectorAll:selector => selector.includes("[data-agent-guide]") ? [guide] : []
      }
    });
    const {t:translate, briefCommand} = window.OSL;
    const repo = "https://github.com/Ephemeral6/OpenSciLang/blob/main/";
    assert.ok(html.includes('href="' + repo + 'AGENTS.md"'));
    assert.equal(guide.href, repo + (lang === "zh" ? "docs/agents.md" : "docs/agents-en.md"));
    const slot = {append(...nodes) { this.nodes = nodes; }};
    await showRecords(slot, "missing-entry", translate, briefCommand);
    assert.equal(slot.nodes[1].textContent, "python swarm.py brief missing-entry" + (lang === "en" ? " --lang en" : ""));
  }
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
