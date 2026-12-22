"use strict";
// Regenerate at release time. Keep only bibliographic metadata in the bundle.
// Read the site's public ID list, never the summaries in paper-readings.json.
const fs = require("node:fs");
const path = require("node:path");
if (process.argv.length > 3 || (process.argv.length === 3 && process.argv[2] !== "--check")) {
  fs.writeSync(2, "Usage: node build-readings.cjs [--check]\n");
  process.exit(2);
}
const {source,readList} = require("../web/papers/paper-source.js");
const read = name => fs.readFileSync(path.join(__dirname, "..", name), "utf8");
const {eligible} = JSON.parse(read("paper.html").match(/<script id="paper-pool" type="application\/json">(.*?)<\/script>/)[1]);
const byUrl = new Map(JSON.parse(read("atlas.json")).sources.map(s => [s.url, s]));
const entries = new Map();
for (const doi of eligible) {
  const {url} = source(doi);
  const {id,title,year} = byUrl.get("https://doi.org/" + doi);
  entries.set(url,{id, citation:title + " (" + year + ")", url});
}

// Six handout DOIs are already indexed. Keep the other three editions exact.
const bib = read("lesson/nine.bib").replaceAll("\r\n","\n").split(/\n\n/);
const field = (entry,key) => entry.match(new RegExp("^  " + key + " = \\{(.+)\\},?$","m"))[1].replace(/[{}]/g,"");
for (const ref of readList("#practice").items) {
  if (entries.has(ref.url)) continue;
  if (ref.kind !== "arxiv") throw Error("Check the handout DOI against the atlas");
  const record = bib.find(s => s.includes("url = {" + ref.url + "}"));
  const id = "arxiv-" + ref.id.replace(/[./]/g, "-");
  const citation = field(record,"title") + " (" + field(record,"year") + ")";
  entries.set(ref.url,{id, citation, url:ref.url});
}
const rows = [...entries.values()];
const ids = new Set();
for (const row of rows) {
  if (ids.has(row.id) || !/^[a-z0-9_-]{1,80}$/.test(row.id) || source(row.url)?.url !== row.url ||
      !row.citation || /[\r\n]/.test(row.citation)) throw Error("Check reading " + row.id);
  ids.add(row.id);
}
const file = path.join(__dirname, "readings.json");
const data = "[\n" + rows.map(r => "  " + JSON.stringify(r)).join(",\n") + "\n]\n";
if (process.argv[2] === "--check") {
  if (read("mcp/readings.json").replaceAll("\r\n","\n") !== data) throw Error("Reading list differs from the current website");
} else {
  fs.writeFileSync(file, data);
}
console.log(rows.length + " unique references from " + eligible.length + " DOIs and nine handout papers");
