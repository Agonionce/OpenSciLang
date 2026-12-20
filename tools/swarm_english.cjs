// Export only reading instructions. The Python queue never runs JavaScript or loads sample answers.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const {fieldEN, topics, cues, spotlight} = require("../web/desk/atlas-en.js");

function render() {
  const window = {};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../web/desk/catalog-en.js"), "utf8"), {window});
  const {tasks, sources} = window.featuredEN;
  return JSON.stringify({featured: {tasks, sources}, fieldEN, topics, cues, spotlight}, null, 2) + "\n";
}

if (require.main === module) {
  const file = path.join(__dirname, "swarm-en.json");
  if (process.argv.includes("--check")) {
    if (fs.readFileSync(file, "utf8").replaceAll("\r\n", "\n") !== render()) {
      throw new Error("Regenerate the queue translations with node tools/swarm_english.cjs");
    }
  } else {
    fs.writeFileSync(file, render());
  }
}
module.exports = {render};
