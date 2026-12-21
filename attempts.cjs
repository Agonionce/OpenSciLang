#!/usr/bin/env node
"use strict";
const A = require("./web/research/attempts.js");
const fs = require("node:fs");
const [command,lang,file,id] = process.argv.slice(2);
try {
  const n = process.argv.length - 2;
  if (!((command === "tasks" && n === 2) || (command === "check" && n === 3) || (command === "packet" && n === 4))) {
    throw Error(["node attempts.cjs tasks en|zh", "node attempts.cjs check en|zh FILE.jsonl",
      "node attempts.cjs packet en|zh FILE.jsonl TASK"].join("\n"));
  }
  if (!["en","zh"].includes(lang)) throw Error("Use en or zh / 请选择 en 或 zh");
  if (command === "tasks") {
    for (const task of A.tasks(lang)) console.log(JSON.stringify(task));
  } else {
    const stat = fs.statSync(file);
    if (!stat.isFile() || stat.size > A.fileLimit) throw Error("Expected a regular JSONL file up to 3 MiB.");
    const text = new TextDecoder("utf-8", {fatal:true}).decode(fs.readFileSync(file));
    const run = A.replay(text,lang);
    if (command === "packet") {
      // A packet can fill the entire import limit, leaving no room for a newline.
      process.stdout.write(JSON.stringify(run.packet(id)));
    } else {
      console.log(JSON.stringify(run.summary,null,2));
      if (run.summary.awaitingReview !== run.summary.total) process.exitCode = 1;
    }
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 2;
}
