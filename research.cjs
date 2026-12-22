#!/usr/bin/env node
"use strict";
const fs = require("node:fs");
const {isDeepStrictEqual} = require("node:util");
const R = require("./web/research/research-core.js");

function read(file, limit = R.limit) {
  const info = fs.statSync(file);
  if (!info.isFile() || info.size > limit) throw Error("Expected a regular file up to " + limit + " bytes.");
  return new TextDecoder("utf-8", {fatal:true}).decode(fs.readFileSync(file));
}

function run(args) {
  const [op, id, lang = "en", file, proof] = args;
  if (op === "list" && args.length <= 1) {
    return R.cases.map(c => [c.id, "L" + c.level, c.title.en, c.title.zh].join("\t")).join("\n");
  }
  if (op === "discover" && args.length <= 3) {
    const papers = require("./web/research/research-layer.js").discovery(R.cases.filter(c => c.level === 5));
    if (args.length === 1) return papers.map((p,i) => [i+1, p.title.en, p.sources[0].url].join("\t")).join("\n");
    const paper = papers.find((_,i) => String(i+1) === id);
    if (!paper || !["en", "zh"].includes(lang)) throw Error("Use a listed paper number and en or zh.");
    return paper.prompt[lang];
  }
  if (op === "prompt" && [2, 3].includes(args.length)) return R.prompt(id, lang);
  if (op === "compare" && args.length === 3) {
    const [a,b] = args.slice(1).map(f => R.readReview(read(f, 524288)));
    if (!isDeepStrictEqual(a.work, b.work)) throw Error("Different submissions / 作答不一致");
    return JSON.stringify({id: a.work.id, version: R.version,
      identicalRecords: isDeepStrictEqual(a.review, b.review),
      judgments: a.review.map(({key, finding}, i) => ({
        key, first: finding, second: b.review[i].finding, disagree: finding !== b.review[i].finding
      }))}, null, 2);
  }
  if (["check", "pack"].includes(op) && [4, 5].includes(args.length)) {
    const inputs = [id, lang, read(file), args.length === 5 ? read(proof) : ""];
    if (op === "pack") return JSON.stringify(R.packet(...inputs));
    const result = R.inspect(...inputs);
    if (["incorrect", "missing-proof", "packet-too-large"].includes(result.status)) process.exitCode = 1;
    return JSON.stringify(result, null, 2);
  }
  throw Error([
    "node research.cjs list",
    "node research.cjs discover [PAPER_NUMBER [en|zh]]",
    "node research.cjs prompt TASK [en|zh]",
    "node research.cjs check TASK en|zh ANSWER.json [DERIVATION.txt]",
    "node research.cjs pack TASK en|zh ANSWER.json [DERIVATION.txt]",
    "node research.cjs compare REVIEW-A.json REVIEW-B.json"
  ].join("\n"));
}
try {
  const args = process.argv.slice(2);
  process.stdout.write(run(args) + (args[0] === "pack" ? "" : "\n"));
} catch (error) {
  process.stderr.write(error.message + "\n");
  process.exitCode = 2;
}
