"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const read = file => fs.readFileSync(path.join(__dirname,"..",file),"utf8").replace(/\r/g,"");

test("each learning resource links to the published exercise and image in its own language", () => {
  const base = "https://ephemeral6.github.io/OpenSciLang/";
  const records = read("metadata.yml").split(/^(?=- '@context':)/m);
  for (const slug of ["gw170817","metrics","bsm"]) {
    for (const lang of ["en","zh"]) {
      const page = (lang === "zh" ? "zh/" : "") + slug + ".html";
      const matches = records.filter(record => record.includes("  id: " + base + page + "\n"));
      assert.equal(matches.length,1,page);
      const record = matches[0];
      const html = read(page);
      const title = html.match(/property="og:title" content="([^"]+) · OpenSciLang"/)[1];
      const image = "art/social/" + slug + "-" + lang + ".png";
      assert.ok(html.includes('rel="canonical" href="' + base + page + '"'));
      assert.ok(html.includes('property="og:image" content="' + base + image + '"'));
      assert.ok(fs.statSync(path.join(__dirname,"..",image)).size > 0);
      for (const field of ["type: LearningResource","creativeWorkStatus: Published",
        'name: "' + title + '"',"inLanguage: [" + lang + "]","image: " + base + image,
        "license: https://opensource.org/license/apache-2-0"]) {
        assert.ok(record.includes("  " + field + "\n"),page + " · " + field);
      }
    }
  }
});
