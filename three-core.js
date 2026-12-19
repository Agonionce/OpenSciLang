/* Exact reconstruction from a rounded, single-label, three-class report.
 * Rows are actual classes. Columns are predictions. */
"use strict";

const ThreeAudit = (() => {
  const header = "precision  recall  f1-score  support";
  const keys = ["a", "b", "c", "accuracy", "macro", "weighted"];
  const names = ["A", "B", "C", "accuracy", "macro avg", "weighted avg"];
  const fail = code => { throw new RangeError(code); };

  function score(raw) {
    if (!/^(?:0(?:\.[0-9]{1,9})?|1(?:\.0{1,9})?|\.[0-9]{1,9})$/.test(raw)) fail("score");
    const text = raw.startsWith(".") ? "0" + raw : raw;
    const scale = 10n ** BigInt((text.split(".")[1] || "").length);
    const twice = 2n * BigInt(text.replace(".", ""));
    return {text, d: 2n * scale, low: twice - 1n, high: twice + 1n};
  }

  // Labels are used only to validate the input. Keep the printed precision.
  function parse(text) {
    if (typeof text !== "string" || text.length > 16384) fail("format");
    const lines = text.trim().split(/\r?\n/).map(s => s.trim().replace(/\s+/g, " ")).filter(Boolean);
    if (/^precision recall f1-score support$/i.test(lines[0])) lines.shift();
    if (lines.length < 3 || lines.length > 6) fail("classes");
    const report = {}, labels = new Set();
    let total = 0;
    for (const [index, line] of lines.entries()) {
      const parts = line.split(" ");
      const raw = parts.pop(), n = Number(raw);
      if (!/^[1-9][0-9]{0,9}(?:\.0+)?$/.test(raw) || n > 3000000000) fail("support");
      let key;
      if (index < 3) {
        if (parts.length < 4) fail("classes");
        const label = parts.slice(0, -3).join(" ");
        if (labels.has(label) || /^(?:accuracy|(?:macro|micro|weighted|samples) avg|avg \/ total)$/i.test(label))
          fail("classes");
        labels.add(label);
        if (n > 1000000000) fail("support");
        key = keys[index];
        total += n;
      } else {
        const label = parts.slice(0, parts.length === 2 ? -1 : -3).join(" ");
        const at = names.indexOf(label);
        if (at < 3 || report[keys[at]] || parts.length !== (at === 3 ? 2 : 5)) fail("classes");
        if (n !== total) fail("total");
        key = keys[at];
      }
      report[key] = {n, scores: parts.slice(key === "accuracy" ? -1 : -3).map(score)};
    }
    return report;
  }

  function normalized(r) {
    return header + "\n" + keys.map((key, i) => {
      const row = r[key];
      return row && [names[i], ...row.scores.map(v => v.text), row.n].join("  ");
    }).filter(Boolean).join("\n");
  }
  function encode(r) {
    return "#t1/" + keys.map(key => {
      const row = r[key];
      return row ? [row.n, ...row.scores.map(v => v.text)].join(",") : "-";
    }).join("/");
  }
  function decode(hash) {
    if (typeof hash !== "string" || hash.length > 300 || !/^#t1\/[0-9.,/-]+$/.test(hash)) fail("link");
    const sections = hash.slice(4).split("/");
    if (sections.length !== keys.length) fail("link");
    const rows = sections.map((section, i) => {
      if (section === "-" && i >= 3) return "";
      const [n, ...scores] = section.split(",");
      if (scores.length !== (i === 3 ? 1 : 3)) fail("link");
      return [names[i], ...scores, n].join(" ");
    });
    let r;
    try { r = parse(rows.join("\n")); } catch { fail("link"); }
    if (encode(r) !== hash) fail("link");
    return normalized(r);
  }

  // Inclusive decimal midpoint ties. Divide before converting integer limits
  // to Number. The populations and all matrix entries fit within 3 billion.
  function hits({low, high, d}, n) {
    const lo = low <= 0n ? 0 : Number((low * BigInt(n) + d - 1n) / d);
    return [lo, Math.min(n, Number(high * BigInt(n) / d))];
  }

  // For a fixed diagonal h, constrain the predicted total c with h/c and
  // 2h/(n+c). At h=c=0 precision is defined as zero.
  function columns(row, h, errors) {
    const missed = row.n - h;
    let lo = h, hi = h + errors - missed;
    function restrict({low, high, d}, numerator, offset) {
      if (!numerator) {
        if (low > 0n) hi = -1;
        return;
      }
      const scaled = BigInt(numerator) * d;
      lo = Math.max(lo, Number((scaled + high - 1n) / high) - offset);
      if (low > 0n && scaled < low * BigInt(hi + offset))
        hi = Number(scaled / low) - offset;
    }
    restrict(row.scores[0], h, 0);
    restrict(row.scores[2], 2*h, row.n);
    return [lo, hi];
  }

  const sum = a => a[0] + a[1] + a[2];
  function within(s, p, q) {
    return s.low * q <= p * s.d && p * s.d <= s.high * q;
  }

  // Check means of the exact fractions. Weighted recall equals accuracy,
  // so its interval constrains the diagonal sum directly in solve().
  function averages(r, supports, total, metric, numerators, denominators) {
    if (!r.macro && (metric === 1 || !r.weighted)) return true;
    const [a,b,c] = denominators.map(n => BigInt(n || 1));
    const den = a*b*c;
    const [x,y,z] = numerators;
    const u = BigInt(x)*b*c, v = BigInt(y)*a*c, w = BigInt(z)*a*b;
    if (r.macro && !within(r.macro.scores[metric], u+v+w, 3n*den)) return false;
    return metric === 1 || !r.weighted || within(r.weighted.scores[metric],
      supports[0]*u + supports[1]*v + supports[2]*w, total*den);
  }

  function solve(r) {
    const rows = [r.a, r.b, r.c], n = rows.map(row => row.n), total = sum(n);
    const supports = n.map(BigInt), size = BigInt(total);
    const diagonals = rows.map(row => hits(row.scores[1], row.n));
    let low = 0, high = total;
    for (const score of [r.accuracy?.scores[0], r.weighted?.scores[1]]) {
      if (!score) continue;
      const [lo,hi] = hits(score, total);
      low = Math.max(low, lo);
      high = Math.min(high, hi);
    }

    // Visit narrow ranges first. Clamp each loop by the remaining sum.
    // First, second and third coordinate choices in both searches share a
    // work limit. An exhausted budget discards all partial counts and bounds.
    let budget = 100000;
    const exhausted = Symbol();
    function triples(ranges, lo, hi, visit) {
      if (lo > hi || ranges.some(([l,h]) => l > h)) return;
      const width = i => ranges[i][1] - ranges[i][0];
      const [i,j,k] = [0,1,2].sort((a,b) => width(a) - width(b));
      const [a,b] = ranges[i], [c,d] = ranges[j], [e,f] = ranges[k];
      const t = [];
      function reserve(cost) {
        budget -= Math.max(0, cost);
        if (budget < 0) throw exhausted;
      }
      const x0 = Math.max(a,lo-d-f), x1 = Math.min(b,hi-c-e);
      reserve(x1-x0+1);
      for (let x=x0; x<=x1; x++) {
        t[i] = x;
        const y0 = Math.max(c,lo-x-f), y1 = Math.min(d,hi-x-e);
        reserve(y1-y0+1);
        for (let y=y0; y<=y1; y++) {
          t[j] = y;
          const z0 = Math.max(e,lo-x-y), z1 = Math.min(f,hi-x-y);
          reserve(z1-z0+1);
          for (let z=z0; z<=z1; z++) {
            t[k] = z;
            visit(t);
          }
        }
      }
    }

    let count = 0n;
    const grid = value => Array.from({length:3}, () => Array(3).fill(value));
    const min = grid(Infinity), max = grid(-1);
    const witnesses = {min:grid(null), max:grid(null)};
    function record(matrix) {
      for (let i=0; i<3; i++) for (let j=0; j<3; j++) {
        const entry = matrix[i][j];
        if (entry < min[i][j]) { min[i][j] = entry; witnesses.min[i][j] = matrix; }
        if (entry > max[i][j]) { max[i][j] = entry; witnesses.max[i][j] = matrix; }
      }
    }
    function witness(i,j,side) {
      if (![i,j].every(k => Number.isInteger(k) && k >= 0 && k < 3) ||
          (side !== "min" && side !== "max")) fail("witness");
      return witnesses[side][i][j].map(row => row.slice());
    }

    function forDiagonal(h) {
      if (!averages(r,supports,size,1,h,n)) return;
      const errors = total - sum(h);
      const ranges = rows.map((row,i) => columns(row,h[i],errors));
      const u = n.map((value,i) => value-h[i]);
      const twice = h.map(v => 2*v);
      triples(ranges,total,total, c => {
        if (!averages(r,supports,size,0,h,c) ||
            !averages(r,supports,size,2,twice,c.map((v,i) => v+n[i]))) return;

        // Remaining row and column sums are u and v. Setting C[0][1]=x
        // determines every other entry. Nonnegativity gives one integer
        // interval, whose endpoints attain every cell's extrema.
        const v = c.map((value,i) => value-h[i]);
        const first = Math.max(0, v[1]-u[2], u[0]-v[2]);
        const last = Math.min(u[0], v[1], u[0]+u[1]-v[2]);
        if (first > last) return;
        count += BigInt(last-first+1);
        const matrix = x => [
          [h[0], x, u[0]-x],
          [u[0]+u[1]-v[2]-x, h[1], v[2]-u[0]+x],
          [u[2]-v[1]+x, v[1]-x, h[2]]
        ];
        record(matrix(first));
        if (first < last) record(matrix(last));
      });
    }
    const empty = {min:null, max:null, witness:() => fail("witness")};
    try { triples(diagonals, low, high, forDiagonal); }
    catch (error) {
      if (error !== exhausted) throw error;
      return {status:"unresolved", count:null, ...empty};
    }
    if (!count) return {status:"incompatible", count, ...empty};
    return {status:"compatible", count, min, max, witness};
  }
  return {parse, normalized, encode, decode, solve};
})();
if (typeof module !== "undefined") module.exports = ThreeAudit;
