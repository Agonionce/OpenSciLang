/* A binary classification report constrains two integer error counts.
 * See docs/classification-report.md for the monotonicity argument. */
"use strict";

const ReportAudit = (() => {
  const header = "precision  recall  f1-score  support";
  const keys = ["a", "b", "accuracy", "macro", "weighted"];
  const names = ["A", "B", "accuracy", "macro avg", "weighted avg"];
  const fail = code => { throw new RangeError(code); };

  function support(text) {
    if (!/^[1-9][0-9]{0,9}(?:\.0+)?$/.test(text) || Number(text) > 2000000000) fail("support");
    return Number(text);
  }
  function score(raw) {
    if (!/^(?:0(?:\.[0-9]{1,9})?|1(?:\.0{1,9})?|\.[0-9]{1,9})$/.test(raw)) fail("score");
    const text = raw.startsWith(".") ? "0" + raw : raw;
    const scale = 10n ** BigInt((text.split(".")[1] || "").length);
    const v = BigInt(text.replace(".", ""));
    return {text, d: 2n * scale, low: 2n * v - 1n, high: 2n * v + 1n};
  }

  // Keep numeric tokens only. Labels never enter a replay URL or export.
  function parse(text) {
    if (typeof text !== "string" || text.length > 16384) fail("format");
    const lines = text.trim().split(/\r?\n/).map(s => s.trim().replace(/\s+/g, " ")).filter(Boolean);
    if (/^precision recall f1-score support$/i.test(lines[0])) lines.shift();
    if (lines.length < 2 || lines.length > 5) fail("binary");
    const report = {};
    let previous;
    for (const [index, line] of lines.entries()) {
      const parts = line.split(" ");
      const n = support(parts.pop());
      let key;
      if (index < 2) {
        if (parts.length < 4) fail("binary");
        const label = parts.slice(0, -3).join(" ");
        if (label === previous || /^(?:macro avg|weighted avg|micro avg|samples avg|accuracy)$/i.test(label)) fail("binary");
        previous = label;
        if (n > 1000000000) fail("support");
        key = keys[index];
      } else {
        if (n !== report.a.n + report.b.n) fail("total");
        const label = parts.slice(0, parts.length === 2 ? -1 : -3).join(" ");
        key = keys[names.indexOf(label)];
        if (!key || report[key] || parts.length !== (key === "accuracy" ? 2 : 5)) fail("binary");
      }
      report[key] = {n, scores: parts.slice(key === "accuracy" ? -1 : -3).map(score)};
    }
    return report;
  }

  function normalized(r) {
    return header + "\n" + keys.map((key, i) => {
      const row = r[key];
      if (!row) return "";
      return names[i] + "  " + row.scores.map(v => v.text).join("  ") + "  " + row.n;
    }).filter(Boolean).join("\n");
  }
  function encode(r) {
    return "#r1/" + keys.map(key => {
      const row = r[key];
      return row ? [row.n, ...row.scores.map(v => v.text)].join(",") : "-";
    }).join("/");
  }
  function decode(hash) {
    if (typeof hash !== "string" || hash.length > 300 || !/^#r1\/[0-9.,/-]+$/.test(hash)) fail("link");
    const sections = hash.slice(4).split("/");
    if (sections.length !== keys.length) fail("link");
    const rows = sections.map((s, i) => {
      if (s === "-" && i > 1) return "";
      const [n, ...scores] = s.split(",");
      if (scores.length !== (i === 2 ? 1 : 3)) fail("link");
      return [names[i], ...scores, n].join(" ");
    });
    const r = parse(rows.join("\n"));
    if (encode(r) !== hash) fail("link");
    return normalized(r);
  }

  function recallBand(row) {
    const n = BigInt(row.n), {low, high, d} = row.scores[1];
    const min = Number(((d - high) * n + d - 1n) / d);
    const max = Number((d - low) * n / d);
    return [Math.max(0, min), Math.min(row.n, max)];
  }

  function rates(n, misses, other) {
    const hit = n - misses, predicted = hit + other;
    return [[hit, predicted || 1n], [hit, n], [2n * hit, n + predicted]];
  }

  function matrix(r, x, y) {
    return [[r.a.n - x, x], [y, r.b.n - y]];
  }

  // The search stops at the first violation. A supplied matrix visits every
  // score so the reader can see which values disagree, including recalls.
  function inspect(r, a, b, X, Y, visit, includeRecall) {
    if (r.accuracy && visit("accuracy", 0, a+b-X-Y, a+b)) return "accuracy";
    const A = rates(a, X, Y), B = rates(b, Y, X);
    for (let i = 0; i < 3; i++) {
      const [u,v] = A[i], [w,z] = B[i];
      if (includeRecall || i !== 1) {
        if (visit("a", i, u, v)) return "a" + i;
        if (visit("b", i, w, z)) return "b" + i;
      }
      if (r.macro && visit("macro", i, u*z + w*v, 2n*v*z)) return "macro" + i;
      if (r.weighted && visit("weighted", i, a*u*z + b*w*v, (a+b)*v*z)) return "weighted" + i;
    }
    return null;
  }

  function compareMatrix(r, text) {
    // Only JSON integer literals. Conversion to Number could otherwise turn
    // a fractional count into an integer before validation.
    if (typeof text !== "string" || text.length > 16384 || /[^\d[\], \t\r\n]/.test(text)) fail("matrix");
    let table;
    try { table = JSON.parse(text); } catch { fail("matrix"); }
    const pair = row => Array.isArray(row) && row.length === 2;
    if (!pair(table) || !table.every(row => pair(row) &&
        row.every(n => Number.isSafeInteger(n) && n >= 0 && n <= 1000000000))) fail("matrix");
    const conflicts = [];
    for (const [i,key] of ["a", "b"].entries()) {
      const actual = table[i][0] + table[i][1];
      if (actual !== r[key].n) conflicts.push({field:key + ".support", expected:String(r[key].n),
        num:BigInt(actual), den:1n});
    }
    // A different support changes the denominators and the averaging weights.
    if (conflicts.length) return conflicts;
    inspect(r, BigInt(r.a.n), BigInt(r.b.n), BigInt(table[0][1]), BigInt(table[1][0]),
      (key, i, num, den) => {
        const s = r[key].scores[i];
        if (num*s.d < den*s.low || num*s.d > den*s.high) {
          const field = key === "accuracy" ? key : key + "." + ["precision","recall","f1"][i];
          conflicts.push({field, expected:s.text, num, den});
        }
        return false;
      }, true);
    return conflicts;
  }

  function solve(r) {
    const a = BigInt(r.a.n), b = BigInt(r.b.n);
    const [x0, x1] = recallBand(r.a), [y0, y1] = recallBand(r.b);
    const bands = [[x0, x1], [y0, y1]];
    const empty = reason => ({count: 0n, bands, reason, best: null, worst: null});
    if (x0 > x1 || y0 > y1) return empty(x0 > x1 ? "recallA" : "recallB");

    // Test one side of every display band. No floating-point metric is used.
    function violation(x, y, side) {
      return inspect(r, a, b, BigInt(x), BigInt(y), (key, i, num, den) => {
        const s = r[key].scores[i];
        return side === "low" ? num*s.d < den*s.low : num*s.d > den*s.high;
      }, false);
    }

    // Increasing either error count never improves a score. The corners
    // suffice when one constraint excludes or every constraint admits the box.
    const impossible = violation(x0, y0, "low") || violation(x1, y1, "high");
    if (impossible) return empty(impossible);
    if (!violation(x0, y0, "high") && !violation(x1, y1, "low")) {
      return {count: BigInt(x1-x0+1) * BigInt(y1-y0+1), bands,
              best: matrix(r, x0, y0), worst: matrix(r, x1, y1)};
    }

    // Both boundaries move only left as x increases. At most two passes
    // over each axis, with a fixed ceiling for interactive responsiveness.
    if (x1 - x0 + y1 - y0 > 100000) fail("budget");
    let first = y1 + 1, last = y1, count = 0n;
    let best, worst, min = Infinity, max = -1;
    for (let x = x0; x <= x1; x++) {
      while (first > y0 && !violation(x, first-1, "high")) first--;
      while (last >= y0 && violation(x, last, "low")) last--;
      if (last < y0) break;
      if (first > last) continue;
      count += BigInt(last - first + 1);
      if (x + first < min) {
        min = x + first;
        best = matrix(r, x, first);
      }
      if (x + last >= max) {
        max = x + last;
        worst = matrix(r, x, last);
      }
    }
    if (!count) return empty("joint");
    return {count, bands, best, worst};
  }
  return {parse, solve, encode, decode, normalized, compareMatrix};
})();
if (typeof module !== "undefined") module.exports = ReportAudit;
