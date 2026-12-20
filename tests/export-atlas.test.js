"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const os = require("node:os");
const {spawnSync} = require("node:child_process");
const {createHash} = require("node:crypto");
const {localizeAtlas} = require("../web/desk/atlas-en.js");
const {render} = require("../tools/export_atlas.cjs");
const snapshot = require("../atlas.json");
const flags = require("../tools/atlas-2026-12-19-flags.json");
const provenance = require("../atlas.provenance.json");
const bytes = fs.readFileSync(require.resolve("../atlas.json"));
const digest = buffer => createHash("sha256").update(buffer).digest("hex");

// Decode a single physical record, including quoted commas and doubled quotes.
function parse(line) {
  const column = /(?:"((?:[^"]|"")*)"|([^",]*))(,|$)/y;
  const values = [];
  let match;
  do {
    match = column.exec(line);
    assert.ok(match, "Malformed CSV field");
    values.push(match[1] === undefined ? match[2] : match[1].replaceAll('""', '"'));
  } while (match[3] === ",");
  return values;
}

test("all bilingual rows match the explorer, including custom questions and comparison DOIs", () => {
  const {csv, stats} = render(bytes, provenance);
  assert.equal(digest(csv), "a4ca88ca4c0c9031b499230df2608f381bbd9dc1cbdb62c9d6a943d6e6280514");
  const notebook = fs.readFileSync(path.join(__dirname, "../notebooks/atlas.ipynb"), "utf8");
  assert.ok(notebook.includes(digest(csv)));
  assert.deepEqual(stats, {rows: 10000, comparisons: 5643, flattened: 5643, protected: 0});
  const lines = csv.toString("utf8").split("\r\n");
  assert.equal(lines.pop(), "");
  assert.equal(lines.shift(), "task_id,field_en,field_zh,topic_id,topic_en,topic_zh,role,year,doi," +
    "paper_title,version,question_origin,question_en,question_zh,brief_en,brief_zh,comparison_doi,task_url,source_flag,comparison_flag");
  assert.equal(lines.length, 10000);
  const en = structuredClone(snapshot);
  localizeAtlas(en);
  const byId = rows => new Map(rows.map(row => [row.id, row]));
  const sources = byId(snapshot.sources);
  const topics = byId(snapshot.tracks), translated = byId(en.tracks);
  const ids = new Set(), dois = new Set(), comparisons = [];
  const origins = {task: 0, topic: 0};
  const owner = new Map(snapshot.tasks.map(t => [t.source,t.id]));
  const counts = {topic_mismatch:0, editorial:0, companion:0};
  for (const [i, line] of lines.entries()) {
    assert.doesNotMatch(line, /[\r\n]/);
    const t = snapshot.tasks[i], other = en.tasks[i];
    const src = sources.get(t.source);
    const topic = topics.get(t.track), english = translated.get(t.track);
    const values = parse(line);
    assert.deepEqual(values, [
      t.id, english.fieldLabel, topic.field, t.track, english.title, topic.title, t.role,
      String(src.year), src.url.slice("https://doi.org/".length), src.title, src.version,
      t.question ? "task" : "topic", other.question || english.question, t.question || topic.question,
      other.brief.replaceAll("\n", " "), t.brief,
      t.compare ? sources.get(t.compare).url.slice("https://doi.org/".length) : "",
      "https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#task-" + t.id,
      flags[t.id]?.flag || "", flags[owner.get(t.compare)]?.flag || ""
    ], t.id);
    if (values[18]) counts[values[18]]++;
    if (values[19]) counts.companion++;
    ids.add(values[0]);
    dois.add(values[8]);
    origins[values[11]]++;
    if (values[16]) comparisons.push(values[16]);
  }
  assert.deepEqual(counts, {topic_mismatch:7, editorial:3, companion:3});
  assert.equal(ids.size, lines.length);
  assert.equal(dois.size, lines.length);
  assert.deepEqual(origins, {task: 3, topic: 9997});
  assert.ok(comparisons.every(doi => dois.has(doi)));
});

function sample() {
  const task = snapshot.tasks[0];
  return structuredClone({
    tracks: snapshot.tracks.filter(t => t.id === task.track),
    tasks: [task],
    sources: snapshot.sources.filter(s => s.id === task.source)
  });
}

function exportSample(atlas) {
  const input = Buffer.from(JSON.stringify(atlas));
  return render(input, {sha256: digest(input), candidates: atlas.tasks.length, queries: {wave: {}}}, {});
}

test("reject a changed snapshot, missing or duplicate references and unverified aliases", () => {
  assert.throws(() => render(bytes, {...provenance, sha256: "0".repeat(64)}), /SHA-256/);
  const bad = sample();
  bad.tasks[0].compare = "ref-missing";
  assert.throws(() => exportSample(bad), /comparison/);
  bad.tasks[0].compare = bad.tasks[0].source;
  assert.throws(() => exportSample(bad), /comparison/);
  delete bad.tasks[0].compare;
  bad.sources[0].url = "https://doi.org/10.3390/wrong";
  assert.throws(() => exportSample(bad), /mapping/);
  const duplicate = sample();
  duplicate.tasks.push({...duplicate.tasks[0], id: "wave-duplicate"});
  duplicate.sources.push({...duplicate.sources[0], id: "ref-duplicate"});
  assert.throws(() => exportSample(duplicate), /duplicate primary source/);
});

test("preserve punctuation, fold line breaks and neutralize formula prefixes", () => {
  for (const prefix of ["=", "+", "-", "@", "  =", "\t", "\uFEFF =", "＋", "＠"]) {
    const data = sample();
    data.sources[0].title = prefix + 'A("b",2)\r\nsecond line';
    const {csv, stats} = exportSample(data);
    assert.equal(stats.protected, 1);
    assert.equal(stats.flattened, 1);
    const row = parse(csv.toString().split("\r\n")[1]);
    assert.equal(row[9], "'" + prefix + 'A("b",2) second line');
  }
});

test("the CLI resolves its own inputs, is deterministic and refuses to overwrite", t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "osl-export-"));
  const file = path.join(dir, "atlas.csv");
  t.after(() => {
    if (fs.existsSync(file)) fs.unlinkSync(file);
    fs.rmdirSync(dir);
  });
  const run = () => spawnSync(process.execPath, [require.resolve("../tools/export_atlas.cjs"), "atlas.csv"],
    {cwd: dir, encoding: "utf8"});
  const first = run();
  assert.equal(first.status, 0, first.stderr);
  const {csv, stats} = render(bytes, provenance);
  assert.ok(csv.equals(fs.readFileSync(file)));
  assert.deepEqual(JSON.parse(first.stdout), {...stats, bytes: csv.length, sha256: digest(csv)});
  fs.writeFileSync(file, "keep me");
  const second = run();
  assert.notEqual(second.status, 0);
  assert.match(second.stderr, /EEXIST/);
  assert.equal(fs.readFileSync(file, "utf8"), "keep me");
});
