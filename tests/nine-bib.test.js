"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const P = require("../paper-source.js");

const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");
const bib = read("lesson/nine.bib");
const practice = P.readList("#practice").items;
const site = "https://ephemeral6.github.io/OpenSciLang/";

test("the nine source references preserve editions and contain no review links", () => {
  const entries = bib.trim().split(/\s+(?=@)/);
  assert.equal(entries.length, 9);
  assert.equal(new Set(entries.map(entry => entry.match(/^@\w+\{(\w+),/)[1])).size, 9);
  assert.doesNotMatch(bib, /openscilang|discovery-|#practice|#record|contributions\//i);
  assert.deepEqual(P.readBibTeX(bib), {ids:practice.map(x => x.id), duplicates:0, skipped:0});
  const titles = [...read("paper-audits.html").matchAll(/class="paper-link"[^>]*>([^<]+) ↗<\/a>/g)];
  assert.equal(titles.length, entries.length);
  // Use the preprint years for papers 2–4 and the 2019 journal volume for paper 7.
  const years = [2020, 2002, 2011, 2016, 2019, 2022, 2019, 2020, 2019];
  for (const [i, entry] of entries.entries()) {
    const paper = practice[i];
    const title = entry.match(/title\s*=\s*\{(.+)\},/)[1].replace(/[{}]/g, "");
    assert.equal(title, titles[i][1]);
    assert.match(entry, /author\s*=\s*\{.+\},/);
    assert.equal(Number(entry.match(/\byear\s*=\s*\{(\d{4})\}/)[1]), years[i]);
    if (paper.kind === "arxiv") {
      // A journal DOI would override the pinned preprint in the importer.
      assert.doesNotMatch(entry, /\bdoi\s*=/i);
      assert.match(entry, /eprinttype\s*=\s*\{arXiv\}/);
      assert.equal(entry.match(/\burl\s*=\s*\{([^}]+)\}/)[1], paper.url);
      assert.equal(P.needsEdition(paper), false);
      for (const lang of ["en", "zh"]) {
        const n = String(i + 1).padStart(2, "0");
        const source = read("prompts/discovery/" + n + "-" + lang + ".txt").split(/\r?\n/)[3];
        assert.deepEqual(P.source(source), paper);
      }
    } else {
      assert.match(entry, /^@article\{/);
      for (const field of ["journal", "volume", "number", "pages"]) {
        assert.match(entry, new RegExp("\\b" + field + "\\s*=\\s*\\{[^}]+\\}"));
      }
    }
  }
});

for (const lang of ["en", "zh"]) {
  test(lang + " bibliography reopens all nine papers and their matching reviews in order", () => {
    const file = (lang === "zh" ? "zh/" : "") + "paper-audits.html";
    const link = read(file).match(/<a [^>]*id="bibliography"[^>]*>/)[0];
    assert.match(link, /\bdownload\b/);
    const href = link.match(/\shref="([^"]+)"/)[1];
    assert.equal(new URL(href, site + file).href, site + "lesson/nine.bib");
    const items = P.listOf(P.quickCopy(bib).ids);
    assert.deepEqual(items, practice);
    for (const [i, item] of items.entries()) {
      const hash = new URL(P.listLink(items, lang, i + 1)).hash;
      assert.deepEqual(P.readList(hash), {items:practice, number:i + 1});
      const selected = P.fromHash(hash);
      assert.deepEqual(selected, item);
      assert.ok(P.comparison(selected));
    }
  });
}
