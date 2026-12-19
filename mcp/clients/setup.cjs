"use strict";

// Run in the extracted editor kit. Only print a preview. No file writes,
// subprocesses, network access or client registration.
const fs = require("node:fs");
const path = require("node:path");
const app = process.argv[2];
if (process.argv.length !== 3 || !["copilot","vscode","cursor"].includes(app)) {
  console.error("node setup.cjs copilot | vscode | cursor");
  process.exitCode = 2;
} else {
  const entry = path.join(__dirname, "server", "index.cjs");
  for (const file of [entry, "casebook/sources-en.jsonl", "casebook/sources-zh.jsonl"]) {
    if (!fs.existsSync(path.resolve(__dirname,file))) {
      throw Error("Extract the complete OpenSciLang editor ZIP before running setup.");
    }
  }
  const key = app === "vscode" ? "servers" : "mcpServers";
  const server = app === "cursor" ? {} : {type:"stdio"};
  server.command = process.execPath;
  server.args = [entry];
  console.log(JSON.stringify({[key]:{openscilang:server}},null,2));
}
