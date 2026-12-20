// No lookups. Only public identifiers are accepted, never arbitrary URLs or titles.
(function (root) {
  "use strict";
  const site = "https://ephemeral6.github.io/OpenSciLang/";
  const example = "10.3390/axioms12040348";

  // In prompts/discovery order. Match preprints only at the edition we read.
  // The shared #set URL always expands the IDs so the assignment stays fixed.
  const practice = [
    ["10.3390/acoustics2010012", "research.html#layer", "Bschorr & Raida"],
    ["astro-ph/0206228v1", "research.html#transit", "Seager & Mallén-Ornelas"],
    ["1109.4897v2", "research.html#opera", "OPERA · v2"],
    ["1606.02744v1", "research.html#pulsar", "Weisberg & Huang"],
    ["10.5194/acp-19-5005-2019", "research.html#discovery-5", "Zhang et al. (2019)"],
    ["10.3390/math10142455", "research.html#discovery-6", "Bedrikovetsky & Borazjani"],
    ["10.3390/rs11010005", "tides.html", "Susanto et al."],
    ["10.3390/s20051490", "research.html#sensor", "Zhang et al. (2020)"],
    ["10.5194/amt-12-6465-2019", "research.html#pairs/overlap", "Uchiyama et al."]
  ];
  const key = item => item.kind === "doi" ? item.id.toLowerCase() : item.id;
  function readingLabel(item) {
    return practice.find(([id]) => id === key(item))?.[2] || item.label;
  }
  const comparisons = new Map([
    ...practice,
    [example, "metrics.html#independent"],
    ["10.3390/atmos14020353", "orbit.html"],
    ["10.3847/1538-3881/ac8dee", "orbit.html"],
    ["10.1103/physrevlett.119.161101", "gw170817.html"],
    ["1710.05832v1", "gw170817.html"],
    ["10.3390/fractalfract6060292", "https://github.com/Ephemeral6/OpenSciLang/blob/main/notebooks/corner.ipynb"]
  ]);
  function comparison(item) {
    return comparisons.get(key(item));
  }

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

  // Accept only explicit DO fields inside complete RIS records. Never scan
  // notes, titles or links for possible identifiers. Keep the first spelling.
  const risBytes = 2 * 1024 * 1024;
  function readRIS(text) {
    if (typeof text !== "string" || text.length > risBytes || text.includes("\0")) return null;
    const seen = new Set(), ids = [];
    let row = null, skipped = 0, duplicates = 0;
    for (const line of text.replace(/^\uFEFF/,"").split(/\r\n?|\n/)) {
      const field = /^(TY|DO|ER) {2}-(?:[ \t](.*)|$)/.exec(line);
      if (!field) continue;
      const [,tag,value=""] = field;
      if (tag === "TY") {
        if (row) skipped++;
        row = {valid:!!value.trim(), id:null};
      } else if (row && tag === "DO") {
        const ref = source(value);
        if (ref?.kind !== "doi" || (row.id && row.id.toLowerCase() !== ref.id.toLowerCase())) row.valid = false;
        else row.id ??= ref.id;
      } else if (row && tag === "ER") {
        if (!row.valid || !row.id || value.trim()) skipped++;
        else if (seen.has(row.id.toLowerCase())) duplicates++;
        else {
          seen.add(row.id.toLowerCase());
          ids.push(row.id);
        }
        row = null;
      }
    }
    if (row) skipped++;
    return {ids, skipped, duplicates};
  }

  // A literal-only subset. Consume whole values, including nested braces, so
  // text inside a note, URL or TeX command can never become a new field.
  function readBibTeX(text) {
    if (typeof text !== "string" || text.length > risBytes || text.includes("\0") ||
        new TextEncoder().encode(text).length > risBytes) return null;
    const ids = [], seen = new Set();
    const header = /@([a-z][a-z0-9_-]*)\s*([{(])/iy;
    const word = /[^\s{}()",=#%]+/y;
    let i = 0, skipped = 0, duplicates = 0;
    function nextLine() {
      while (i < text.length && text[i] !== "\n" && text[i] !== "\r") i++;
    }
    function space() {
      while (i < text.length) {
        if (text[i] === "%") nextLine();
        else if (/\s/.test(text[i])) i++;
        else break;
      }
    }
    function readWord() {
      word.lastIndex = i;
      const name = word.exec(text)?.[0];
      if (name) i = word.lastIndex;
      return name;
    }
    function literal(close) {
      const start = i;
      let depth = 0;
      while (i < text.length) {
        const c = text[i++];
        if (c === "\\") i++;
        else if (c === close && !depth) return text.slice(start,i-1).trim();
        else if (c === "{") depth++;
        else if (c === "}" && depth) depth--;
      }
      return null;
    }
    // Skip directives and invalid records without reinterpreting their contents.
    function skipRecord(end) {
      let depth = 0;
      while (i < text.length) {
        space();
        const c = text[i++];
        if (c === end && !depth) break;
        if (c === "\\") i++;
        else if (c === "{" || c === '"') literal(c === "{" ? "}" : '"');
        else if (end === ")" && c === "(") depth++;
        else if (depth && c === ")") depth--;
      }
      return null;
    }
    function record(end) {
      const fields = new Map();
      let url;
      space();
      if (!readWord()) return skipRecord(end); // citation key
      space();
      while (text[i] === ",") {
        i++;
        space();
        if (text[i] === end) break;
        const name = readWord();
        space();
        if (!name || text[i] !== "=") return skipRecord(end);
        i++;
        // Other fields may contain macros or concatenation. Consume those
        // expressions for synchronization but never resolve or use them.
        let value = null, parts = 0;
        for (;;) {
          space();
          const c = text[i];
          if (c === "{" || c === '"') {
            i++;
            value = literal(c === "{" ? "}" : '"');
          } else if (!readWord()) return skipRecord(end);
          parts++;
          space();
          if (text[i] !== "#") break;
          i++;
        }
        if (/^url$/i.test(name)) {
          // A duplicate or computed URL cannot identify an edition. It does
          // not invalidate a separate DOI or an explicitly typed eprint.
          url = url === undefined && parts === 1 ? value : null;
        } else if (/^(doi|archiveprefix|eprinttype|eprint)$/i.test(name)) {
          const field = name.toLowerCase();
          if (fields.has(field)) return skipRecord(end);
          fields.set(field, parts === 1 ? value : null);
        }
      }
      if (text[i] !== end) return skipRecord(end);
      i++;
      if (fields.has("doi")) {
        const doi = source(fields.get("doi"));
        return doi?.kind === "doi" ? doi.id : null;
      }
      const types = ["archiveprefix","eprinttype"].filter(k => fields.has(k));
      if (!types.length && !fields.has("eprint")) {
        // Zotero can move an arXiv eprint into a note on BibTeX export.
        // Only accept a canonical, versioned abstract link. Never read notes.
        const item = source(url);
        return item?.kind === "arxiv" && item.url === url && !needsEdition(item) ? item.id : null;
      }
      if (!types.length || !types.every(k => /^arxiv$/i.test(fields.get(k)))) return null;
      const eprint = source(fields.get("eprint"));
      return eprint?.kind === "arxiv" ? eprint.id : null;
    }
    while (i < text.length) {
      space();
      header.lastIndex = i;
      const match = header.exec(text);
      if (!match) { nextLine(); continue; }
      i = header.lastIndex;
      const end = match[2] === "{" ? "}" : ")";
      if (/^(comment|preamble|string)$/i.test(match[1])) {
        skipRecord(end);
        continue;
      }
      const id = record(end);
      if (!id) skipped++;
      else if (seen.has(id.toLowerCase())) duplicates++;
      else {
        seen.add(id.toLowerCase());
        ids.push(id);
      }
    }
    return {ids, skipped, duplicates};
  }

  // Quick Copy can also contain a formatted citation. Do not guess a DOI
  // from prose or retry another grammar on the contents of a note.
  function quickCopy(text) {
    if (typeof text !== "string" || text.length > risBytes || text.includes("\0") ||
        new TextEncoder().encode(text).length > risBytes) return null;
    const start = text.trimStart();
    if (/^TY  -[ \t]/.test(start)) return readRIS(start);
    if (/^[@%]/.test(start)) return readBibTeX(start);
    return null;
  }

  function needsEdition(item) {
    return item.kind === "arxiv" ? !/v\d+$/.test(item.id) :
      /^10\.48550\/arxiv\./i.test(item.id);
  }

  function fromHash(hash) {
    if (!hash) return source(example);
    if (hash === "#practice" || hash.startsWith("#set/")) {
      const list = readList(hash);
      return list ? list.items[list.number - 1] : null;
    }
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
    const start = template.search(/\r?\n\r?\n/);
    if (start < 0) throw Error("Missing paper instructions");
    return item.url + template.slice(start);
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

  // A public reading list is self-contained. No atlas version, account,
  // roster, response, topic, task ID or random seed is needed to open it.
  const limit = 20;
  function listOf(lines) {
    if (!Array.isArray(lines) || lines.length < 2 || lines.length > limit) return null;
    const items = lines.map(source);
    if (items.some(item => !item)) return null;
    const keys = new Set(items.map(item => item.id.toLowerCase()));
    return keys.size === items.length ? items : null;
  }
  function listLink(items, lang, number = 1) {
    if (!Number.isInteger(number) || number < 1 || number > items.length ||
        !listOf(items.map(item => item.id))) return null;
    const hash = "#set/" + number + "/" + items.map(item => encode(item.id)).join(",");
    if (hash.length > 1800) return null;
    return site + (lang === "zh" ? "zh/paper.html" : "paper.html?lang=en") + hash;
  }
  function readList(hash) {
    if (hash === "#practice") return {items:practice.map(([id]) => source(id)), number:1};
    if (typeof hash !== "string" || hash.length > 1800) return null;
    const fields = hash.match(/^#set\/([1-9]\d?)\/([^?#\s]+)$/);
    if (!fields) return null;
    const number = Number(fields[1]);
    let ids;
    try { ids = fields[2].split(",").map(decodeURIComponent); } catch { return null; }
    const items = listOf(ids);
    if (!items || number > items.length || items.some((item,i) => item.id !== ids[i])) return null;
    if (!listLink(items, "en", number)) return null;
    return {items, number};
  }
  function readingSheet(items, lang) {
    const zh = lang === "zh";
    return [
      zh ? "# 论文读书会" : "# Journal club",
      "[" + (zh ? "打开整组论文" : "Open the reading list") + "](" + listLink(items,lang) + ")",
      zh ? "按编号独立作答。一篇论文开一个新会话，只给 Agent 对应的题面。保存首答，交换复核。无法查阅原文时记录缺失材料。"
         : "Choose your assigned number. Start a fresh chat per paper and give the agent only that prompt. Save the first response for a second reader. If the paper is inaccessible, record the missing evidence.",
      items.map((item,i) => (i+1) + ". [" + (zh ? "独立审读" : "Start review") + "](" +
        link(item,lang) + ") · " + item.url).join("\n"),
      zh ? "复核时核对原文位置、显式与隐含假设、反例、单一改动的对照及可复算步骤。"
         : "Review source locators, stated and inferred assumptions, counterexamples, a one-change control and repeatable calculations.",
      ""
    ].join("\n\n");
  }

  function promptJSONL(items, template) {
    return items.map((item,i) => JSON.stringify({
      id:"paper-" + String(i+1).padStart(2,"0"), input:task(item,template)
    }) + "\n").join("");
  }

  // Sampling is for assigning readings, never a benchmark or a scientific verdict.
  function eligible(records, flags) {
    return records.filter(r => r.paper && !flags.has(r.task.source));
  }
  function drawOne(ids, current, random = Math.random) {
    const choices = ids.filter(id => id.toLowerCase() !== current?.id.toLowerCase());
    return choices.length ? source(choices[Math.floor(random() * choices.length)]) : null;
  }

  function draw(pool, count, random = Math.random) {
    if (!Number.isInteger(count) || count < 2 || count > limit || count > pool.length) return [];
    const copy = pool.slice();
    for (let i = 0; i < count; i++) {
      const j = i + Math.floor(random() * (copy.length - i));
      [copy[i],copy[j]] = [copy[j],copy[i]];
    }
    return copy.slice(0,count);
  }

  const api = {example, source, fromHash, link, badge, task, review, comparison, readingLabel, readRIS, readBibTeX, risBytes,
    quickCopy, needsEdition, limit, listOf, listLink, readList, readingSheet, promptJSONL, eligible, drawOne, draw};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PaperSource = api;
})(globalThis);
