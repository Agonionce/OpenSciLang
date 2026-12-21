"use strict";
// Offline agent interface. Logs go to stdout, never to the contribution directory.
const fs = require("node:fs");
const path = require("node:path");
const trail = require("../web/desk/trail.js");
const {catalogRows} = require("../web/desk/conjectures.js");

const usage = `node tools/trail.cjs new ID
node tools/trail.cjs draft ID person|agent|team < contribution.json
node tools/trail.cjs append trail.json < step.json
node tools/trail.cjs check [zh|en] < trail.json
node tools/trail.cjs html [zh|en] < trail.json`;

function context(id, lang) {
  const zh = lang === "zh";
  if (id === "dublin") return {
    target:{id,version:"PSMSL-432-MTL-2026-12-17"},
    title:zh ? "都柏林潮位练习" : "Dublin tide exercise",
    byline:"@UknownPerson · PR #511", url:"https://github.com/Ephemeral6/OpenSciLang/pull/511"
  };
  if (typeof id !== "string") throw new Error("target");
  if (id.startsWith("note/")) {
    const community = require("../community.json");
    const key = "contributions/" + id.slice(5) + ".json";
    const row = community.records[key];
    if (!row) throw new Error("target");
    const url = "https://github.com/Ephemeral6/OpenSciLang/blob/" + community.revision + "/" + key;
    return {target:trail.submission(id,row.sha256), url, title:row.title, description:row[lang],
      byline:row.pr ? "@" + row.submitted_by + " · PR #" + row.pr : zh ? "初始示例" : "Initial example"};
  }
  if (["galileo-attack","spring-compose","parallel-model"].includes(id)) {
    const {tasks,sources} = require("../catalog.json");
    const task = tasks.find(r => r.id === id);
    const source = sources.find(r => r.id === task.source);
    return {target:{id,version:source.url}, url:source.url, title:source.title, byline:"Issue #" + task.issue};
  }
  const data = require("../conjectures.json");
  const row = catalogRows(data).find(r => r.id === id);
  if (!row) throw new Error("target");
  return {target:trail.conjecture(row),url:row.url,acceptDraft:true,title:row[lang],byline:row.source.name +
    (zh ? " · 原站 " : " · Source ") + data.statuses[row.status][lang] +
    " · OpenSciLang " + data.reviews[row.reviewStatus][lang]};
}

function read(fd) {
  const buf = Buffer.alloc(trail.limit + 1);
  let size = 0, n;
  while ((n = fs.readSync(fd,buf,size,buf.length-size,null))) {
    size += n;
    if (size > trail.limit) throw new Error("size");
  }
  return trail.decode(new TextDecoder("utf-8",{fatal:true}).decode(buf.subarray(0,size)));
}

function run([cmd,arg,actor,...extra]) {
  if (extra.length || (cmd !== "draft" && actor !== undefined)) throw new Error(usage);
  if (cmd === "new" || cmd === "draft") {
    const {target,acceptDraft} = context(arg,"en");
    if (cmd === "new") return trail.empty(target);
    if (!acceptDraft || !trail.actors.includes(actor)) throw new Error(usage);
    return trail.append(trail.empty(target),trail.fromDraft(read(0),target,actor));
  }
  if (cmd === "append" && arg) {
    const fd = fs.openSync(arg,"r");
    let log;
    try { log = read(fd); } finally { fs.closeSync(fd); }
    trail.check(log,context(log?.target?.id,"en").target);
    return trail.append(log,read(0));
  }
  const lang = arg || "en";
  if (!["check","html"].includes(cmd) || !["en","zh"].includes(lang)) throw new Error(usage);
  const log = read(0), info = context(log?.target?.id,lang);
  const results = trail.check(log,info.target);
  if (cmd === "html") {
    const style = fs.readFileSync(path.join(__dirname,"../web/desk/trail.css"),"utf8");
    return trail.report(log,info,lang,style);
  }
  const labels = trail.labels(lang);
  const last = results.at(-1);
  return {target:log.target, results, scope:labels.scope, route:trail.route(last,lang),
    next:last ? trail.advice(info,last,lang) : null,
    remaining:log.steps.at(-1)?.remaining ?? null};
}

if (require.main === module) {
  try {
    const out = run(process.argv.slice(2));
    console.log(typeof out === "string" ? out : JSON.stringify(out));
  } catch (error) {
    console.error("Review trail / 复核手记 · " + error.message);
    process.exitCode = 1;
  }
}
module.exports = {context};
