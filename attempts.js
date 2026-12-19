// Public question feed and offline replay, shared by Node and the browser.
(function (root, build) {
  "use strict";
  if (typeof module !== "undefined") module.exports = build(require("./research-core.js"));
  else root.Attempts = build(root.Research);
})(globalThis, function (research) {
  "use strict";
  const marker = "---CERTIFICATE---";
  const delimiter = new RegExp("(?:^|\\r?\\n)" + marker + "\\r?\\n");
  const problems = research.cases.filter(c => c.level >= 2 && c.level <= 4);
  const instructions = {
    en: "Write the mathematical justification first. On a line by itself write " + marker +
      " and then the certificate as one raw JSON object on the following lines. No Markdown fences or trailing text. Give only the requested solution.",
    zh: "先写出数学证明。再单独用一行写 " + marker +
      "，后面另起一行写完整的 JSON 证书对象。不要使用 Markdown 代码块，证书后不要附加内容。仅提交题目所需的解答。"
  };
  function tasks(lang) {
    return problems.map(({id,level}) => ({
      id, input: research.prompt(id,lang) + "\n\n" + instructions[lang],
      metadata: {version:research.version, level, lang}
    }));
  }
  const fileLimit = 3 * 1024 * 1024;
  const lineLimit = 512 * 1024;
  const t = (lang, en, zh) => lang === "zh" ? zh : en;
  function read(text,lang) {
    if (typeof text !== "string" || text.length > fileLimit ||
        new TextEncoder().encode(text).length > fileLimit) {
      throw Error(t(lang, "Limit the file to 3 MiB.", "文件不能超过 3 MiB。"));
    }
    const rows = new Map();
    for (const [i, line] of text.replace(/^\uFEFF/, "").split(/\r?\n/).entries()) {
      if (!line) continue;
      if (!line.trim()) {
        if (new TextEncoder().encode(line).length > lineLimit) {
          throw Error(t(lang,"Line exceeds 512 KiB.","单行超过 512 KiB。"));
        }
        continue;
      }
      const row = research.parse(line,lang,lineLimit);
      const reply = typeof row?.reply === "string";
      if (!row || Array.isArray(row) || Object.keys(row).length !== 4 ||
          row.version !== research.version || row.lang !== lang ||
          !problems.some(p => row.id === p.id) ||
          (!reply && !["timeout","error"].includes(row.error))) {
        throw Error(t(lang,"Invalid record, task, language or version on line ","记录、题目、语言或版本不匹配，行号 ") + (i+1));
      }
      if (rows.has(row.id)) throw Error(t(lang,"Duplicate task / ","重复题目 / ") + row.id);
      rows.set(row.id,row);
    }
    return rows;
  }

  // Keep the exact certificate string. Parsing and re-encoding it before the
  // checker would silently repair duplicate keys and fractional coordinates.
  function split(reply) {
    // Consume the separator only. CRLF within either part counts toward its byte limit.
    const parts = reply.split(delimiter);
    if (parts.length !== 2) return null;
    return {proof:parts[0], raw:parts[1]};
  }
  function inspect(row,lang) {
    if (!row) return {status:"missing"};
    if (row.error) return {status:row.error};
    const parts = split(row.reply);
    if (!parts) {
      return {status:"invalid", message:t(lang,"Expected a separate line containing ","请单独用一行写 ") + marker};
    }
    try {
      return research.inspect(row.id,lang,parts.raw,parts.proof);
    } catch (error) {
      return {status:"invalid", message:error.message};
    }
  }
  function replay(text,lang) {
    const rows = read(text,lang);
    const results = tasks(lang).map(task => ({
      id:task.id, level:task.metadata.level, ...inspect(rows.get(task.id),lang)
    }));
    const count = status => results.filter(r => r.status === status).length;
    const review = count("review");
    const summary = {
      version:research.version, lang, total:results.length,
      replies:[...rows.values()].filter(row => typeof row.reply === "string").length,
      certificates:review + count("missing-proof") + count("packet-too-large"),
      awaitingReview:review, results
    };
    function packet(id) {
      if (!results.some(r => r.id === id && r.status === "review")) {
        throw Error(t(lang,"No review packet for this entry.","此记录没有可用的评审材料。"));
      }
      const {raw,proof} = split(rows.get(id).reply);
      return research.packet(id,lang,raw,proof);
    }
    return {summary, packet, reply:id => rows.get(id)?.reply};
  }
  return {tasks, marker, replay, fileLimit};
});
