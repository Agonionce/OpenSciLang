"use strict";
const fs = require("node:fs");
const path = require("node:path");
const {randomInt} = require("node:crypto");
const lab = require("../web/research/research-core.js");
const paper = require("../web/papers/paper-reference.js");
const readings = require("./readings.json");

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
const casebook = Array.from(sources.get("en"), ([id,input]) => {
  const [citation,url] = input.split("\n",2);
  return {id,citation,url};
});
const byId = new Map(readings.map(item => [item.id,item]));
// Resolve identifiers first so a short DOI can never select a longer DOI.
// A citation shared by the two collections retains its original casebook ID.
const all = new Map([...readings,...casebook].map(item => [item.id,item]));
const refKey = item => item && (item.kind === "doi" ? item.id.toLowerCase() : item.id);

const checkLang = lang => { if (!sources.has(lang)) throw Error("Unknown language. Use en or zh."); };

function list({lang = "en", level} = {}) {
  checkLang(lang);
  if (level !== undefined && (!Number.isInteger(level) || level < 1 || level > 5)) throw Error("Level must be an integer from 1 to 5.");
  return {
    version:lab.version,
    challenges:lab.cases.filter(c => level === undefined || c.level === level).map(c => ({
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
function search({query = "",offset = 0,collection} = {}) {
  if (typeof query !== "string" || query.length > 1024) throw Error("Query must be a string up to 1024 characters.");
  if (!Number.isInteger(offset) || offset < 0 || offset > 235) throw Error("Offset must be an integer from 0 to 235.");
  if (collection !== undefined && collection !== "casebook" && collection !== "readings") throw Error("Collection must be casebook or readings.");
  const text = query.trim();
  const exact = paper.source(text);
  const pool = collection === "readings" ? readings :
    exact && !collection ? [...all.values()] : casebook;
  const words = normalize(text).split(/\s+/);
  const matches = pool.filter(({id,citation,url}) => {
    if (exact) return refKey(paper.source(url)) === refKey(exact);
    const key = normalize([id,citation,url].join(" "));
    return words.every(w => key.includes(w));
  });
  return {
    total:matches.length, sources:matches.slice(offset,offset+10),
    nextOffset:offset+10 < matches.length ? offset+10 : null
  };
}
function reference({reference,lang = "en"} = {}) {
  checkLang(lang);
  const item = paper.source(reference);
  if (!item) throw Error(lang === "zh" ?
    "请提供 DOI、arXiv 编号或对应的 doi.org、arxiv.org 链接。" :
    "Use a DOI, arXiv ID or its doi.org or arxiv.org link.");
  const template = sources.get(lang).get("ref-c4f1b6670ac4");
  return {id:item.id, url:item.url, needsEdition:paper.needsEdition(item),
    input:paper.task(item,template)};
}
function audit({id,lang = "en"} = {}) {
  checkLang(lang);
  const inputs = sources.get(lang);
  if (id === undefined) id = [...inputs.keys()][randomInt(inputs.size)];
  if (!inputs.has(id) && byId.has(id)) {
    return {id,input:reference({reference:byId.get(id).url,lang}).input};
  }
  if (!inputs.has(id)) throw Error(lang === "en" ?
    "Unknown source. Choose an ID from list_sources or omit id for a random source." :
    "找不到来源。请从 list_sources 选择编号，或省略 id 随机抽取。");
  return {id,input:inputs.get(id)};
}

module.exports = {ids,list,challenge,check,search,audit,reference};
