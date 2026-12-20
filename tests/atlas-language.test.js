"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const {runPython} = require("./python.cjs");
const {render} = require("../tools/swarm_english.cjs");
const {localizeAtlas, fieldEN} = require("../web/desk/atlas-en.js");
const original = require("../atlas.json");
const data = structuredClone(original);
localizeAtlas(data);

test("offline queue translations are current and match every English atlas brief", () => {
  const root = path.join(__dirname, "..");
  const file = fs.readFileSync(path.join(root, "tools/swarm-en.json"), "utf8");
  assert.ok(file.replaceAll("\r\n", "\n") === render(), "Run node tools/swarm_english.cjs");
  const rows = [
    ...data.tracks.map(t => [t.id, t.fieldLabel, t.title, t.question, t.probe]),
    ...data.sources.map(s => [s.id, s.locator]),
    ...data.tasks.map(t => [t.id, t.title, t.question, t.brief])
  ];
  // Compare the entire snapshot without piping megabytes through the test runner.
  const result = runPython(["-B", "-c", [
    "import hashlib, json, swarm",
    "tasks, sources = swarm.load_catalog(swarm.ROOT / 'catalog.json', lang='en')",
    "tracks = swarm.tracks_for(tasks, lang='en')",
    "atlas = json.loads((swarm.ROOT / 'atlas.json').read_bytes())",
    "rows = [[t['id'], t['field'], t['title'], t['question'], t['probe']]",
    "        for t in (tracks[row['id']] for row in atlas['tracks'])]",
    "rows.extend([s['id'], sources[s['id']]['locator']] for s in atlas['sources'])",
    "rows.extend([t['id'], t['title'], t.get('question'), t['brief']] for t in tasks.values() if 'track' in t)",
    "print(hashlib.sha256(json.dumps(rows, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest())"
  ].join("\n")], {cwd: root, encoding: "utf8", timeout: 30000});
  assert.equal(result.status, 0, String(result.error || result.stderr));
  assert.equal(result.stdout.trim(), createHash("sha256").update(JSON.stringify(rows)).digest("hex"));
});

function checkEnglish(text, id) {
  assert.ok(text?.trim(), id);
  assert.doesNotMatch(text, /\p{Script=Han}|undefined/u, id);
}

test("every topic has an English field, name, question and check", () => {
  assert.equal(data.tracks.length, 50);
  for (const [i, track] of data.tracks.entries()) {
    const source = original.tracks[i];
    assert.equal(track.id, source.id);
    assert.equal(track.field, source.field);
    assert.equal(track.originalTitle, source.title);
    assert.equal(track.fieldLabel, fieldEN[source.field]);
    for (const text of [track.fieldLabel, track.title, track.question, track.probe]) {
      checkEnglish(text, track.id);
    }
  }
});

test("source metadata is preserved and license tags retain their version", () => {
  for (const [i, {locator, ...info}] of data.sources.entries()) {
    const {locator: raw, ...expected} = original.sources[i];
    assert.deepEqual(info, expected);
    checkEnglish(locator, info.id);
    assert.ok(locator.startsWith(raw.split(" · Crossref ")[0] + " · Crossref license tag CC BY 4.0"));
    assert.ok(locator.endsWith(info.version === "vor" ? "(version of record)" : "(accepted manuscript)"));
  }
});

test("all 10,000 tasks retain assignment, links, custom questions and comparison terms", () => {
  assert.equal(data.tasks.length, 10000);
  const sources = new Map(data.sources.map(s => [s.id, s]));
  const tracks = new Map(data.tracks.map(t => [t.id, t]));
  for (const [i, {title, brief, question, ...info}] of data.tasks.entries()) {
    const {title: rawTitle, brief: rawBrief, question: rawQuestion, ...expected} = original.tasks[i];
    assert.deepEqual(info, expected);
    checkEnglish(title, info.id);
    checkEnglish(brief, info.id);
    assert.notEqual(title, rawTitle);
    if (rawQuestion) {
      checkEnglish(question, info.id);
    } else {
      assert.ok(brief.includes(sources.get(info.source).title), info.id);
      assert.ok(brief.includes(tracks.get(info.track).probe), info.id);
    }
    if (info.compare) {
      const terms = rawBrief.match(/对读线索（([^）]+)）/)[1];
      assert.ok(brief.includes(terms), info.id);
    }
  }
  assert.equal(new Set(data.tasks.map(t => t.brief)).size, data.tasks.length);
  const spotlight = data.tasks.filter(t => t.question);
  assert.equal(spotlight.length, 3);
  const again = structuredClone(spotlight);
  localizeAtlas({...data, tasks: again});
  assert.deepEqual(again, spotlight);
});
