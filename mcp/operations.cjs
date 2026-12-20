"use strict";
const fs = require("node:fs");
const path = require("node:path");
const {randomInt} = require("node:crypto");
const lab = require("../web/research/research-core.js");

// Only the two published solver inputs are included. Never load the submission
// index, an answer file or a pathname provided in a tool call.
function load(filename) {
  const raw = fs.readFileSync(path.join(__dirname, "..", "casebook", filename), "utf8");
  const rows = raw.trim().split("\n").map(line => JSON.parse(line));
  return new Map(rows.map(item => [item.id, item.input]));
}
const sources = new Map([["en",load("sources-en.jsonl")],["zh",load("sources-zh.jsonl")]]);
const ids = lab.cases.map(c => c.id);
const normalize = value => value.normalize("NFKC").toLowerCase();

function list({lang = "en", level}) {
  return {
    version:lab.version,
    challenges:lab.cases.filter(c => !level || c.level === level).map(c => ({
      id:c.id, level:c.level, title:c.title[lang], summary:c.summary[lang]
    }))
  };
}
function challenge({id,lang = "en"}) {
  return {id, input:lab.prompt(id,lang)};
}
function check({id,lang = "en",answer_json,derivation = ""}) {
  // Do not JSON.parse then stringify. The original number tokens and
  // duplicate keys carry information the strict certificate parser needs.
  const result = lab.inspect(id,lang,answer_json,derivation);
  const level = lab.cases.find(c => c.id === id).level;
  const scope = level === 1 ? "finite-grid" : level === 5 ? "report-format-only" : "certificate-only";
  return {id,level,scope,...result,reviewQuestions:lab.rubric(id,lang)};
}
function search({query = "",offset = 0}) {
  const words = normalize(query.trim()).split(/\s+/);
  const matches = [];
  for (const [id, input] of sources.get("en")) {
    const [citation,url] = input.split("\n",2);
    const key = normalize([id,citation,url].join(" "));
    if (words.every(w => key.includes(w))) matches.push({id,citation,url});
  }
  return {
    total:matches.length, sources:matches.slice(offset,offset+10),
    nextOffset:offset+10 < matches.length ? offset+10 : null
  };
}
function audit({id,lang = "en"}) {
  const inputs = sources.get(lang);
  if (id === undefined) id = [...inputs.keys()][randomInt(inputs.size)];
  if (!inputs.has(id)) throw Error(lang === "en" ?
    "Unknown source. Choose an ID from list_sources or omit id for a random source." :
    "找不到来源。请从 list_sources 选择编号，或省略 id 随机抽取。");
  return {id,input:inputs.get(id)};
}

module.exports = {ids,list,challenge,check,search,audit};
