"use strict";
// The source-only CLI, desk and these files must name the same editions.
const fs = require("node:fs");
const path = require("node:path");
const {discovery} = require("../web/research/research-layer.js");
const {cases} = require("../web/research/research-l5.js");
const dir = path.join(__dirname, "..", "prompts", "discovery");
const base = "https://ephemeral6.github.io/OpenSciLang/prompts/discovery/";
const papers = discovery(cases);
const index = [
  "# Nine papers for a blind review · 九篇论文独立审读",
  "",
  "[Choose a paper](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) · [在线选题](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html) · [JSONL EN](tasks-en.jsonl) · [JSONL 中文](tasks-zh.jsonl)",
  "",
  "Give the solver **one TXT link** or paste the text into a fresh session. The file contains the task and the source it names. Verify access to the paper. Save the first answer before opening other material. These public links do not restrict browsing.",
  "",
  "只把一个 TXT 链接或对应的完整题面交给新会话。每份题面都附有指定版本的原文链接。先确认原文能否访问，保存首答后再查阅其他材料。公开链接无法限制 Agent 的浏览范围。",
  "",
  "| # | Paper · 论文原文 | English | 中文 |",
  "| --- | --- | --- | --- |"
];
fs.mkdirSync(dir, {recursive:true});
for (const [i,paper] of papers.entries()) {
  const n = String(i+1).padStart(2,"0");
  const source = paper.sources[0];
  for (const lang of ["en","zh"]) {
    fs.writeFileSync(path.join(dir,n+"-"+lang+".txt"), paper.prompt[lang]+"\n");
  }
  index.push("| "+n+" | ["+source.label+"]("+source.url+") | [TXT "+n+"]("+base+n+"-en.txt) | [题面 "+n+"]("+base+n+"-zh.txt) |");
}
index.push("", "Regenerate with `node tools/discovery-prompts.cjs` and then `python tools/localize_site.py` from the repository root. Run `node --test tests/research-field.test.js` to compare each file with the CLI.", "");
fs.writeFileSync(path.join(dir,"README.md"), index.join("\n"));
