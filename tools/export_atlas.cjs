// Offline export of the pinned Crossref snapshot, in the explorer's original order.
"use strict";
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const {localizeAtlas} = require("../web/desk/atlas-en.js");

const ROOT = path.resolve(__dirname, "..");
const HEADER = "task_id,field_en,field_zh,topic_id,topic_en,topic_zh,role,year,doi,paper_title," +
  "version,question_origin,question_en,question_zh,brief_en,brief_zh,comparison_doi,task_url,source_flag,comparison_flag";
const OPTIONAL = new Set(["comparison_doi", "source_flag", "comparison_flag"]);
const labels = HEADER.split(",");
const EXPLORER = "https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#task-";
const sha256 = value => createHash("sha256").update(value).digest("hex");

function index(rows, name, key = "id") {
  const byKey = new Map();
  for (const row of rows) {
    const id = row[key];
    assert(typeof id === "string" && id && !byKey.has(id), "Missing or duplicate " + name + ": " + id);
    byKey.set(id, row);
  }
  return byKey;
}

function cell(value, stats) {
  // The English comparison hint starts on a new line in the browser.
  // Keep each CSV record on a single physical line.
  const raw = String(value);
  let s = raw.replace(/\r\n|[\r\n\u2028\u2029]/gu, " ");
  if (s !== raw) stats.flattened++;
  // Quoting alone does not prevent a spreadsheet from evaluating a formula.
  if (/^[\t\r\n]|^[\s\p{Cc}\p{Cf}]*[=+\-@＝＋－＠]/u.test(raw)) {
    s = "'" + s;
    stats.protected++;
  }
  return /[",]/.test(s) ? '"' + s.replaceAll('"', '""') + '"' : s;
}

function render(bytes, provenance, flags = require("./atlas-2026-12-19-flags.json")) {
  assert.equal(sha256(bytes), provenance.sha256, "atlas.json SHA-256 differs from atlas.provenance.json");
  const zh = JSON.parse(bytes.toString("utf8"));
  assert.equal(zh.tasks.length, provenance.candidates, "Unexpected candidate count");
  assert.equal(zh.sources.length, zh.tasks.length, "Expected one primary source per task");
  const sources = index(zh.sources, "source");
  const tasks = index(zh.tasks, "task");
  const owners = index(zh.tasks, "primary source", "source");
  const topics = index(zh.tracks, "topic");
  assert.deepEqual(new Set(topics.keys()), new Set(Object.keys(provenance.queries)), "Topic queries differ");
  assert.deepEqual(new Set(zh.tasks.map(t => t.track)), new Set(topics.keys()), "Topic references differ");

  // A reference and its single owning task share the first 12 hex digits of the DOI hash.
  for (const source of sources.values()) {
    const match = /^https:\/\/doi\.org\/(10\.\d{4,9}\/[-a-z0-9._;()/]+)$/.exec(source.url);
    assert(match, "Invalid DOI URL for " + source.id);
    const digest = sha256(match[1]).slice(0, 12);
    const owner = owners.get(source.id);
    assert(source.id === "ref-" + digest && owner && owner.id === owner.track + "-" + digest,
      "Broken DOI / source / task mapping for " + source.id);
    assert(Number.isInteger(source.year) && ["vor", "am"].includes(source.version),
      "Invalid year or source version for " + source.id);
    source.doi = match[1];
  }

  for (const [id, note] of Object.entries(flags)) {
    assert(tasks.has(id) && ["topic_mismatch", "editorial"].includes(note.flag),
      "Unexpected review note: " + id);
  }
  const en = structuredClone(zh);
  localizeAtlas(en);
  const english = index(en.tasks, "English task");
  const englishTopics = index(en.tracks, "English topic");
  const stats = {rows: tasks.size, comparisons: 0, flattened: 0, protected: 0};
  const lines = [HEADER];
  for (const t of tasks.values()) {
    const task = english.get(t.id);
    const topic = topics.get(t.track), translated = englishTopics.get(t.track);
    const source = sources.get(t.source);
    assert(task && task.source === t.source && task.track === t.track && task.role === t.role &&
      task.compare === t.compare && task.brief !== t.brief && translated?.originalTitle === topic.title &&
      translated.field === topic.field, "Missing or inconsistent translation for " + t.id);
    const origin = t.question ? "task" : "topic";
    assert(Boolean(task.question) === Boolean(t.question) && (!t.question || task.question !== t.question),
      "Missing or inconsistent question translation for " + t.id);
    let comparison = "";
    if (Object.hasOwn(t, "compare")) {
      assert(t.compare !== t.source && owners.get(t.compare)?.track === t.track,
        "Missing, self or cross-topic comparison for " + t.id);
      comparison = sources.get(t.compare).doi;
      stats.comparisons++;
    }
    const row = [
      t.id, translated.fieldLabel, topic.field, t.track, translated.title, topic.title,
      t.role, String(source.year), source.doi, source.title, source.version,
      origin, task.question || translated.question, t.question || topic.question,
      task.brief, t.brief, comparison, EXPLORER + t.id,
      flags[t.id]?.flag || "", flags[owners.get(t.compare)?.id]?.flag || ""
    ];
    assert(row.every((v, i) => typeof v === "string" && (v.trim() || OPTIONAL.has(labels[i]))),
      "Missing CSV value for " + t.id);
    lines.push(row.map(value => cell(value, stats)).join(","));
  }
  const csv = Buffer.from(lines.join("\r\n") + "\r\n", "utf8");
  return {csv, stats};
}

if (require.main === module) {
  try {
    const args = process.argv.slice(2);
    if (args.length !== 1 || !args[0] || args[0] === "--help") {
      throw new Error("Usage: node tools/export_atlas.cjs OUT.csv");
    }
    const {csv, stats} = render(fs.readFileSync(path.join(ROOT, "atlas.json")),
      JSON.parse(fs.readFileSync(path.join(ROOT, "atlas.provenance.json"), "utf8")));
    fs.writeFileSync(args[0], csv, {flag: "wx"});
    console.log(JSON.stringify({...stats, bytes: csv.length, sha256: sha256(csv)}));
  } catch (error) {
    console.error(error.message);
    process.exitCode = 1;
  }
}

module.exports = {render};
