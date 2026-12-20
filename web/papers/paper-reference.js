// Shared by the website and the offline MCP server. No solutions or comparison links.
(function (root) {
  "use strict";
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

  function needsEdition(item) {
    return item.kind === "arxiv" ? !/v\d+$/.test(item.id) :
      /^10\.48550\/arxiv\./i.test(item.id);
  }

  function task(item, template) {
    if (item.id === example) return template;
    const start = template.search(/\r?\n\r?\n/);
    if (start < 0) throw Error("Missing paper instructions");
    return item.url + template.slice(start);
  }

  const api = {example, encode, source, needsEdition, task};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PaperReference = api;
})(globalThis);
