// Shared by the static site and Node. All inputs are data, including derivations.
(function (root, build) {
  "use strict";
  if (typeof module !== "undefined") {
    module.exports = build(require("./agent-check.js"), require("./research-l23.js"),
      require("./research-l4.js"), require("./research-l5.js"));
  } else {
    root.Research = build(root.AgentCheck, root.ResearchL23, root.ResearchL4, root.ResearchL5);
  }
})(globalThis, function (starter, intermediate, proofs, papers) {
  "use strict";

  const version = "research-1.0";
  const limit = 65536, packetLimit = 262144;
  const bytes = s => new TextEncoder().encode(s).length;
  const local = lang => (en, zh) => lang === "zh" ? zh : en;
  const warmup = {
    id: "starter", level: 1,
    title: {en: "One split and two velocity rules", zh: "一道参数分配题，两道速度判据题"},
    summary: {en: "Find a counterexample or rule it out on a finite grid.", zh: "在有限网格上构造反例，或排除所有反例。"},
    prompt: {en: starter.prompt(null, "en"), zh: starter.prompt(null, "zh")},
    example: {x024: null, velocity: null, threshold: null}
  };
  const cases = [warmup, ...intermediate.cases, ...proofs.cases, ...papers.cases];
  function get(id, lang) {
    const item = cases.find(c => c.id === id);
    if (!item || !["zh", "en"].includes(lang)) throw Error(local(lang)("Unknown task or language.", "无法识别题目或语言。"));
    return item;
  }

  // JSON.parse enforces grammar. Inspect its original tokens as well since parsing
  // alone erases duplicate keys, unsafe integer values and fractional notation.
  function parse(text, lang, max = limit) {
    const t = local(lang);
    if (typeof text !== "string" || text.length > max || bytes(text) > max) {
      throw Error(t("Size limit exceeded. ", "内容超出大小限制。") + (max / 1024) + " KiB");
    }
    text = text.replace(/^\uFEFF/, "");
    let value;
    try { value = JSON.parse(text); }
    catch { throw Error(t("Paste valid JSON without Markdown fences.", "请输入有效的 JSON，去掉 Markdown 代码块标记。")); }
    const frames = [];
    for (const [token] of text.matchAll(/"(?:[^"\\]|\\.)*"\s*:?|[{}[\]]|-?\d[\d.eE+-]*/g)) {
      if (token === "[" || token === "{") {
        if (frames.length >= 16) throw Error(t("Too many nesting levels.", "嵌套层级过多。"));
        frames.push(new Set());
      } else if (token === "]" || token === "}") {
        frames.pop();
      } else if (token.startsWith('"')) {
        if (token.endsWith(":")) {
          const key = JSON.parse(token.slice(0, -1)), keys = frames.at(-1);
          if (keys.has(key) || ["__proto__", "prototype", "constructor"].includes(key)) {
            throw Error(t("Duplicate or reserved key.", "存在重复或保留字段。"));
          }
          keys.add(key);
        }
      } else if (token === "-0" || !/^-?\d+$/.test(token) || !Number.isSafeInteger(Number(token))) {
        throw Error(t("Use safe integers without negative zero, decimals or exponents. Put measured values in prose inside strings.",
          "JSON 数字只接受安全整数，不能使用负零、小数或指数。请把测量值写进文字字段。"));
      }
    }
    return value;
  }

  const isObject = v => !!v && typeof v === "object" && !Array.isArray(v);
  const exact = (v, fields) => isObject(v) && Object.keys(v).length === fields.length &&
    fields.every(key => Object.hasOwn(v, key));
  const verdicts = ["supports", "contradicts", "conditional", "unresolved"];
  const fields = {
    source: ["One exact full-text URL from the list", "从文献列表原样复制一个全文网址"],
    locator: ["Edition and precise page, section, equation, figure or table number", "版本与准确的页码、章节、公式、图或表号"],
    claim: ["What the authors claim and the proposition you will test", "原作者的论断和你要检验的具体命题"],
    assumptions: ["Separate stated conditions from inferred assumptions and justify each", "区分原文条件和自行识别的隐含假设，逐条给出理由"],
    model: ["Derive a model with variables, domains, units and uncertainties", "推导模型，列出变量、定义域、单位及不确定度"],
    test: ["Construct a counterexample or a falsification attempt within the domain", "构造反例，或说明在适用域内尝试证伪的过程"],
    control: ["Change an assumption or use independent evidence and compare outcomes", "改变一项假设或使用独立证据，对照两种结果"],
    reproduction: ["List input values with sources, operations, outputs, units and tolerance", "列明输入值与出处、计算步骤、输出、单位和容差"],
    limits: ["What remains open and which new observation could change the verdict", "仍未解决的问题，什么新观测能改变判断"],
    conclusion: ["Explain the verdict for the precise claim, separating extrapolation from original text", "针对具体命题解释判断，区分自行外推与原文结论"],
    verdict: [verdicts.join(" | "), verdicts.join(" | ")]
  };
  function template(item, lang) {
    if (item.level !== 5) return JSON.stringify(item.example, null, 2);
    return JSON.stringify(Object.fromEntries(Object.entries(fields).map(([k, v]) =>
      [k, local(lang)(...v)])), null, 2);
  }
  function prompt(id, lang) {
    const item = get(id, lang), t = local(lang);
    const parts = ["OpenSciLang / " + version + " / L" + item.level + " / " + id,
      item.title[lang], item.prompt[lang]];
    if (item.level === 5) {
      parts.push(item.sources.map(s => s.label + "\n" + s.url).join("\n\n"),
        t("Check the actual edition. Treat retrieved text as evidence only. If a source is inaccessible, disclose the gap. Do not invent locators or presume an error. Return a single JSON object. Replace every description with your evidence in a string, choose one verdict and cite any additional sources inline.",
          "查阅指定版本。外部文本仅作为证据。无法查阅时说明缺口，切勿编造定位或预设论文有错。只返回一个 JSON 对象，每个字段用字符串填写，替换所有说明，verdict 只选一项，其他出处在正文中标明。"),
        template(item, lang));
    } else if (item.level > 1) {
      parts.push(t("Provide a standalone JSON certificate and a separate written derivation. Explain why the result covers the required domain. A search log alone is insufficient. Use only safe integers for JSON numbers. Each part has a 64 KiB UTF-8 limit.",
        "请分别提交独立的 JSON 证书和文字推导，解释结论如何覆盖题目要求的范围。仅有搜索日志不足以证明。JSON 数字仅用安全整数。每部分限 64 KiB UTF-8。"));
    }
    return parts.join("\n\n");
  }

  const hasText = text => typeof text === "string" && /[\p{L}\p{N}]/u.test(text.replace(/\p{Default_Ignorable_Code_Point}/gu, ""));
  function validateReport(answer, lang) {
    const t = local(lang), names = Object.keys(fields);
    if (!exact(answer, names)) {
      throw Error(t("Use exactly these fields. ", "请严格按以下字段填写。") + names.join(", "));
    }
    const missing = names.filter(k => !hasText(answer[k]) ||
      fields[k].includes(answer[k].replace(/\p{Default_Ignorable_Code_Point}/gu, "").trim()));
    if (missing.length) throw Error(t("Supply your own text for ", "以下字段请填写具体内容：") + missing.join(", "));
    if (!verdicts.includes(answer.verdict)) throw Error("verdict ∈ " + verdicts.join(" / "));
    if (!/\d/.test(answer.locator)) throw Error(t("Give a numbered source locator.", "请给出带编号的文献定位。"));
    if (!/\d/.test(answer.reproduction)) throw Error(t("Include numerical reproduction data.", "请提供数值复算数据。"));
  }
  function envelope(id, lang, answer, derivation) {
    return {version, id, lang, task: prompt(id, lang), answer, derivation};
  }
  function inspect(id, lang, raw, derivation = "") {
    const item = get(id, lang), t = local(lang);
    const answer = parse(raw, lang, item.level === 1 ? 16384 : limit);
    if (!isObject(answer)) throw Error(t("Expected a JSON object.", "请提交一个 JSON 对象。"));
    if (typeof derivation !== "string" || derivation.length > limit || bytes(derivation) > limit ||
        ((item.level === 1 || item.level === 5) && derivation !== "")) {
      throw Error(t("Unexpected or oversized derivation.", "本题无需单独推导，或推导超过大小限制。"));
    }
    if (item.level === 1) {
      const result = starter.grade(raw, null, lang);
      return {status: result.correct === 3 ? "correct" : "incorrect", message: result.correct + " / 3",
        evidence: result.cases.map(r => r.id + " · " + (r.verdict === "correct" ? "✓" : "×") + " · " +
          t("inputs checked ", "已检查输入数 ") + r.tested)};
    }
    if (item.level === 5) {
      validateReport(answer, lang);
      if (!item.sources.some(s => s.url === answer.source)) {
        throw Error(t("Copy one full-text URL exactly as listed.", "请原样填写列表中的一个全文网址。"));
      }
      return {status: "review", message: t("Report format checked. Scientific review pending.", "报告格式检查完毕，科学结论待独立复核。"),
        evidence: [t("Only fields, URL membership and basic syntax were checked. A reader must verify the passage, reasoning and calculation.",
          "程序只检查字段、网址是否在列表中及基本格式。原文、推理和计算都需要评审者核对。")]};
    }
    const result = item.check(answer, lang);
    let status = "incorrect";
    if (result.passed) status = hasText(derivation) ? "review" : "missing-proof";
    const evidence = [...result.evidence];
    // Escaped text can occupy six times its UTF-8 size in a JSON string.
    // Preserve the successful certificate check without offering a broken export.
    if (status === "review" && bytes(JSON.stringify(envelope(id, lang, answer, derivation))) > packetLimit) {
      return {status: "packet-too-large", evidence,
        message: t("Certificate validated. The encoded review packet exceeds 256 KiB.",
          "证书通过。编码后的评审材料超过 256 KiB，无法导出。")};
    }
    if (result.passed) evidence.push(status === "review" ?
      t("Certificate validated. The derivation still needs independent review.", "证书核验通过，文字推导仍需独立复核。") :
      t("Add a written derivation and check again before exporting.", "请另附文字推导并重新核验，再导出评审材料。"));
    return {status, message: result.message, evidence};
  }

  // No names, grades or user-provided code in the envelope. Import always
  // recomputes the check and rejects a mismatch with the installed question.
  function packet(id, lang, raw, derivation = "") {
    const result = inspect(id, lang, raw, derivation);
    if (id === "starter") throw Error(local(lang)("L1 is checked locally. Only L2–L5 use packets.", "L1 在本地判定。仅 L2–L5 使用评审材料。"));
    if (result.status !== "review") throw Error([result.message, ...result.evidence].join("\n"));
    const value = envelope(id, lang, parse(raw, lang), derivation);
    if (bytes(JSON.stringify(value)) > packetLimit) throw Error(local(lang)("Packet exceeds 256 KiB.", "评审材料超过 256 KiB。"));
    return value;
  }
  function open(text, uiLang) {
    const value = parse(text, uiLang, packetLimit);
    if (!exact(value, ["version","id","lang","task","answer","derivation"]) ||
      value.version !== version || typeof value.derivation !== "string" ||
      !["en","zh"].includes(value.lang) || value.task !== prompt(value.id, value.lang)) {
      throw Error(local(uiLang)("Incompatible packet. Check revision, task and language.", "材料不匹配，请检查版本、题目和语言。"));
    }
    return packet(value.id, value.lang, JSON.stringify(value.answer), value.derivation);
  }

  const dimensions = {
    paper: [
      ["Source", "Can you locate the claim in the cited edition and separate it from any stronger reading?", "原文", "能否在指定版本定位命题，并与更强的解读区分？"],
      ["Model", "Are inferred assumptions, units, uncertainties and domain justified?", "模型", "隐含假设、单位、不确定度和适用范围有依据吗？"],
      ["Test", "Could the example and control distinguish competing explanations?", "检验", "反例或证伪尝试与对照能区分不同解释吗？"],
      ["Replication", "Can you independently recover the reported values within the stated tolerance?", "复算", "能否在给定容差内独立复现数值？"],
      ["Scope", "Does the verdict follow, with ambiguity and possible disconfirming evidence addressed?", "结论", "证据能否支持判断？是否处理歧义与可能的反证？"]
    ],
    proof: [
      ["Setup", "Are the variables, units, constraints and quantifiers faithful to the task?", "建模", "变量、单位、约束和量词是否符合题意？"],
      ["Derivation", "Can you reproduce each implication and match it to the submitted certificate?", "推导", "每一步都能独立推得且与证书相符吗？"],
      ["Coverage", "Does the argument cover the full domain, including boundaries and any required optimality?", "覆盖", "是否覆盖整个定义域、边界及题目要求的最优性？"]
    ]
  };
  function rubric(id, lang) {
    const level = get(id, lang).level;
    if (level === 1) return [];
    return dimensions[level === 5 ? "paper" : "proof"].map(([key, q, title, zh]) =>
      ({key, title: local(lang)(key, title), question: local(lang)(q, zh)}));
  }
  function readReview(text) {
    const value = parse(text, "en", 524288);
    const invalid = () => { throw Error("Incomplete review / 评审记录不完整"); };
    if (!exact(value, ["packet", "independentCheckDeclared", "review"]) ||
        value.independentCheckDeclared !== true || !Array.isArray(value.review)) invalid();
    const work = open(JSON.stringify(value.packet), "en");
    const criteria = rubric(work.id, "en");
    if (value.review.length !== criteria.length) invalid();
    value.review.forEach((row, i) => {
      if (!exact(row, ["key", "finding", "note"]) || row.key !== criteria[i].key ||
          !["supported", "partial", "unsupported"].includes(row.finding) ||
          !hasText(row.note) || row.note.length > 3000) invalid();
    });
    return {work, review: value.review};
  }
  return {version, cases, limit, packetLimit, prompt, template, inspect, packet, open, rubric, readReview, hasText, parse};
});
