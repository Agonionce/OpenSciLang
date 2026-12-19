// No lookups. Only public identifiers are accepted, never arbitrary URLs or titles.
(function (root) {
  "use strict";
  const site = "https://ephemeral6.github.io/OpenSciLang/";
  const example = "10.3390/axioms12040348";

  // Keep Markdown delimiters out of generated links, including parentheses in DOIs.
  const encode = s => encodeURIComponent(s).replace(/[()]/g, c => c === "(" ? "%28" : "%29");
  function source(text) {
    if (typeof text !== "string" || text.length > 1024) return null;
    let s = text.trim();
    if (/[\x00-\x1f\x7f]/.test(s)) return null;
    let kind;
    const url = s.match(/^https?:\/\/((?:dx\.)?doi\.org|(?:www\.)?arxiv\.org)\/([^?#\s]+)(?:[?#].*)?$/i);
    if (url) {
      kind = /doi\.org$/i.test(url[1]) ? "doi" : "arxiv";
      try { s = decodeURIComponent(url[2]); } catch { return null; }
      if (kind === "arxiv") {
        if (!/^(abs|pdf|html)\//.test(s)) return null;
        s = s.slice(s.indexOf("/") + 1).replace(/\.pdf$/i, "");
      }
    } else if (/^(doi|arxiv):/i.test(s)) {
      kind = s.split(":")[0].toLowerCase();
      s = s.slice(kind.length + 1).trim();
    }
    if (s.length > 320 || /[^\x21-\x7e]/.test(s)) return null;
    // Common Crossref syntax, not a test for registration. Never collapse path segments.
    if (kind !== "arxiv" && /^10\.\d{4,9}\/[-._;()/:a-z0-9]+$/i.test(s) &&
        !s.split("/").some(x => x === "." || x === "..")) {
      const url = "https://doi.org/" + s.split("/").map(encode).join("/");
      return {kind:"doi", id:s, url, label:"DOI " + s};
    }
    if (kind === "doi") return null;
    const current = s.match(/^(\d{2})(0[1-9]|1[0-2])\.(\d{4,5})(v[1-9]\d*)?$/);
    const old = s.match(/^([a-z]+(?:-[a-z]+)*(?:\.[A-Z]{2})?)\/(\d{2})(0[1-9]|1[0-2])(\d{3})(v[1-9]\d*)?$/);
    if (current) {
      const ym = Number(current[1] + current[2]);
      if (ym < 704 || current[3].length !== (ym < 1501 ? 4 : 5) || Number(current[3]) === 0) return null;
    } else if (old) {
      const ym = Number(old[2] + old[3]);
      if ((ym > 703 && ym < 9108) || old[4] === "000") return null;
    } else return null;
    return {kind:"arxiv", id:s, url:"https://arxiv.org/abs/" + s, label:"arXiv:" + s};
  }

  function fromHash(hash) {
    if (!hash) return source(example);
    if (!hash.startsWith("#p/") || hash.length > 1024) return null;
    try { return source(decodeURIComponent(hash.slice(3))); } catch { return null; }
  }
  function link(item, lang) {
    return site + (lang === "zh" ? "zh/paper.html" : "paper.html?lang=en") +
      "#p/" + encode(item.id);
  }
  function badge(item, lang) {
    const alt = lang === "zh" ? "用 OpenSciLang 复核这篇论文" : "Audit this paper with OpenSciLang";
    return "[![" + alt + "](" + site + "art/audit-" + lang + ".svg)](" + link(item, lang) + ")";
  }
  function task(item, template) {
    if (item.id === example) return template;
    return item.url + template.slice(template.indexOf("\n\n"));
  }

  function review(item, lang, prompt, reply) {
    const zh = lang === "zh";
    // Keep the student's text literal, even if it contains nested code blocks or HTML.
    const fence = value => {
      const width = (value.match(/~+/g) || []).reduce((n, run) => Math.max(n, run.length+1), 3);
      const mark = "~".repeat(width);
      return [mark + "text",value,mark].join("\n");
    };
    const questions = zh ? [
      "使用了哪一版？给出页码和表格、公式或段落。",
      "作者实际主张什么？列出明示假设、隐含假设和另加的条件。",
      "列出输入、单位、公式和容差。独立算得什么结果？",
      "只改一个条件作对照。什么证据可以推翻你的解读？",
      "证据支持什么？哪些问题仍无定论？"
    ] : [
      "Which edition? Cite a page and an equation, table or passage.",
      "What did the authors claim? Separate stated, inferred and added assumptions.",
      "Give inputs, units, formulas and tolerances. What did you independently calculate?",
      "Change one condition as a control. What evidence would overturn your reading?",
      "What is supported and what remains unresolved?"
    ];
    return [
      zh ? "# 论文复核草稿" : "# Paper review draft", item.url,
      "[" + (zh ? "独立试答" : "Try independently") + "](" + link(item,lang) + ")",
      zh ? "## 题面" : "## Task", fence(prompt),
      zh ? "## 首答原文（未经核验）" : "## First response (unverified)",
      fence(reply), zh ? "## 复核记录" : "## Independent review",
      ...questions.map(q => "- [ ] " + q), ""
    ].join("\n\n");
  }

  const api = {example, source, fromHash, link, badge, task, review};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PaperSource = api;
})(globalThis);
