"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {localizeAtlas, fieldEN} = require("../atlas-en.js");
const original = require("../atlas.json");
const data = structuredClone(original);
localizeAtlas(data);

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
