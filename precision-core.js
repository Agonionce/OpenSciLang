// Invert positive-class scores on a single integer confusion matrix.
(function (root) {
  "use strict";
  const fields = ["mode", "n", "precision", "recall", "actual", "accuracy"];
  const base = "https://ephemeral6.github.io/OpenSciLang/";
  function invalid(field) { throw new RangeError(field); }

  function clean(input) {
    const labels = {};
    for (const field of fields) {
      const v = input[field] === undefined ? (field === "mode" ? "rounded" : "") : input[field];
      if (typeof v !== "string" || v.length > 32) invalid(field);
      labels[field] = v.trim();
    }
    if (!["rounded","exact","python"].includes(labels.mode)) invalid("mode");
    return labels;
  }

  function count(text, min, max, key) {
    if (!/^\d+$/.test(text) || Number(text) < min || Number(text) > max) invalid(key);
    return Number(text);
  }

  // Preserve the last printed digit, including percent units and trailing zeros.
  function band(text, mode, key) {
    if (!/^(?:\d+(?:\.\d{1,6})?|\.\d{1,6})%?$/.test(text)) invalid(key);
    const [whole, fraction = ""] = text.replace("%", "").split(".");
    const scale = (text.endsWith("%") ? 100 : 1) * 10 ** fraction.length;
    const m = Number(whole + fraction);
    if (m > scale) invalid(key);
    const radius = mode === "exact" ? 0 : 1;
    const lo = Math.max(0,2*m-radius), hi = Math.min(2*scale,2*m+radius), d = 2*scale;
    function open(edge, lower) {
      if (mode !== "python" || edge === 0 || edge === d) return 0;
      // For N <= 10^6, only exact decimal midpoints can change sides under
      // binary64 rounding. Compare the float to the true midpoint exactly.
      // Python's percent format multiplies the float by 100 before rounding.
      const value = (edge/d) * (text.endsWith("%") ? 100 : 1);
      // With at most six digits, the smallest midpoint here is 0.0000005.
      // Scaling by 2^80 makes each such binary64 value an exact integer.
      const delta = BigInt(value * 2**80) * BigInt(2 * 10**fraction.length) - (BigInt(edge) << 80n);
      if (delta === 0n) return m % 2;  // Exact ties round to even.
      return Number(lower ? delta < 0n : delta > 0n);
    }
    return {lo, hi, d, loOpen:open(lo,true), hiOpen:open(hi,false)};
  }

  function parse(input) {
    const labels = clean(input);
    const mode = labels.mode;
    const n = count(labels.n, 2, 1000000, "n");
    const p = band(labels.precision, mode, "precision");
    const r = band(labels.recall, mode, "recall");
    const actual = labels.actual ? count(labels.actual, 1, n-1, "actual") : null;
    const acc = labels.accuracy ? band(labels.accuracy, mode, "accuracy") : null;
    return {labels, n, p, r, actual, acc};
  }

  // For TP=t solve lo/d <= t/(t+x) <= hi/d for nonnegative integer x.
  // Precision is defined to be zero if no positives were predicted.
  function lower(t, b) {
    if (!t) return b.lo ? Infinity : 0;
    return b.hi ? Math.ceil((t*(b.d-b.hi)+b.hiOpen)/b.hi) : Infinity;
  }
  function upper(t, b, cap) {
    return b.lo ? Math.min(cap, Math.floor((t*(b.d-b.lo)-b.loOpen)/b.lo)) : cap;
  }
  const triangle = k => k < 0 ? 0 : (k+1)*(k+2)/2;
  function area(k, w, h) {
    return triangle(k)-triangle(k-w)-triangle(k-h)+triangle(k-w-h);
  }

  function solve(input, onSlice) {
    const {labels, n, p, r, actual, acc} = parse(input);
    const minErrors = acc ? Math.ceil((n*(acc.d-acc.hi)+acc.hiOpen)/acc.d) : 0;
    const maxErrors = acc ? Math.floor((n*(acc.d-acc.lo)-acc.loOpen)/acc.d) : n;
    const diff = new Int32Array(n+2);
    let total = 0n, best = null, worst = null, fewest = n+1, most = -1;
    for (let tp = 0; tp <= (actual ?? n-1); tp++) {
      const a = lower(tp, p), b = upper(tp, p, n-tp);
      if (a > b) continue;
      // Require both true classes. Fix the actual positives when supplied.
      const c = Math.max(lower(tp, r), (actual ?? 1)-tp);
      const d = upper(tp, r, (actual ?? n-1)-tp);
      if (c > d) continue;
      const lo = Math.max(a+c, minErrors);
      const hi = Math.min(b+d, n-tp, maxErrors);
      if (lo > hi) continue;
      const w = b-a+1, h = d-c+1;
      // Single slices and products are exact integers below 2^53. The sum need not be.
      total += BigInt(area(hi-a-c, w, h) - area(lo-1-a-c, w, h));
      diff[lo]++;
      diff[hi+1]--;
      // Opposite tie-breaks show two distinct examples even when accuracy is fixed.
      if (lo <= fewest) {
        fewest = lo;
        const fp = Math.min(b, lo-c);
        best = {tp, fp, fn:lo-fp, tn:n-tp-lo};
      }
      if (hi > most) {
        most = hi;
        const fp = Math.max(a, hi-d);
        worst = {tp, fp, fn:hi-fp, tn:n-tp-hi};
      }
      if (onSlice) onSlice(tp, a, b, c, d, lo, hi);
    }
    // Not all integer totals between the two extremes must be attainable.
    const correct = new Uint8Array(n+1);
    let active = 0, distinct = 0;
    for (let e = 0; e <= n; e++) {
      active += diff[e];
      if (active) { correct[n-e] = 1; distinct++; }
    }
    return {labels, n, count:total, best, worst, correct, distinct};
  }

  function csv(input) {
    const rows = ["TP,FP,FN,TN,correct,total"];
    const n = parse(input).n;
    const result = solve(input, (tp,a,b,c,d,lo,hi) => {
      for (let e = lo; e <= hi; e++) {
        for (let fp = Math.max(a,e-d); fp <= Math.min(b,e-c); fp++) {
          if (rows.length > 10000) throw new RangeError("csv");
          rows.push([tp, fp, e-fp, n-tp-e, n-e, n].join(","));
        }
      }
    });
    if (!result.count) throw new RangeError("csv");
    return rows.join("\r\n")+"\r\n";
  }
  function link(input, lang) {
    const {labels} = parse(input);
    return base + (lang === "zh" ? "zh/precision-recall.html" : "precision-recall.html?lang=en") +
      "#pr1/" + fields.map(key => encodeURIComponent(labels[key] || "-")).join("/");
  }
  function fromHash(hash) {
    if (typeof hash !== "string" || hash.length > 256 || !hash.startsWith("#pr1/")) return null;
    const parts = hash.slice(5).split("/");
    if (parts.length !== fields.length) return null;
    try {
      const labels = Object.fromEntries(fields.map((k,i) => [k, parts[i] === "-" ? "" : decodeURIComponent(parts[i])]));
      if (!link(labels, "en").endsWith(hash)) return null;
      return parse(labels).labels;
    } catch { return null; }
  }
  function modelCard(result, lang) {
    if (!result.count) return "";
    const zh = lang === "zh", v = result.labels;
    const kind = v.mode === "python" ? (zh ? "Python 格式化" : "Python format") :
      v.mode === "exact" ? (zh ? "精确值" : "Exact") : (zh ? "舍入值" : "Rounded");
    const n = result.count.toLocaleString("en-US");
    const a = result.worst.tp + result.worst.tn, b = result.best.tp + result.best.tn;
    const totals = result.distinct.toLocaleString("en-US");
    const description = a === b
      ? (zh ? result.n+" 例中正确 "+a+" 例" : a+" correct out of "+result.n)
      : (zh ? result.n+" 例中最少正确 "+a+" 例、最多 "+b+" 例，共 "+totals+" 种取值"
            : totals+" possible correct counts out of "+result.n+" (min "+a+", max "+b+")");
    const extras = (v.actual ? (zh ? "，正类 " : ", positives ") + v.actual : "") +
                   (v.accuracy ? (zh ? "，准确率 " : ", accuracy ") + v.accuracy : "");
    const summary = zh ? kind+" P="+v.precision+"，R="+v.recall+extras+" · "+n+" 张相容矩阵 · "+description+" · [在 OpenSciLang 复算]" :
      kind+" P="+v.precision+", R="+v.recall+extras+" · "+n+" compatible "+(result.count === 1n ? "matrix" : "matrices")+" · "+description+" · [Replay in OpenSciLang]";
    return summary+"("+link(v,lang)+")";
  }

  const api = {solve, link, fromHash, modelCard, csv};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.PrecisionRecall = api;
})(globalThis);
