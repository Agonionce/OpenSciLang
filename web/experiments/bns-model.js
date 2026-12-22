// Darc et al., arXiv:2511.08784v1, Eqs. (3), (11) and Table 1.
// Rows from tools/bns_lab.py: [C1, M1, M2, Mdisk] as decimal strings.
(function () {
  "use strict";

  // The smallest target needs 19 places after expanding scientific notation.
  const places = 20;
  const scale = 10n ** BigInt(places);
  function scaled(s) {
    if (typeof s !== "string" || !/^(?:0|[1-9]\d{0,8})(?:\.\d{1,20})?$/.test(s)) {
      throw new TypeError("Expected a nonnegative decimal string");
    }
    const [whole, fraction = ""] = s.split(".");
    return BigInt(whole + fraction.padEnd(places, "0"));
  }

  function catalog(rows, eq) {
    if (eq !== 3 && eq !== 11) throw new RangeError("Expected equation 3 or 11");
    if (!Array.isArray(rows) || rows.length !== 119) throw new RangeError("Expected all 119 rows");
    return Array.from(rows, (row, i) => {
      if (!Array.isArray(row) || row.length !== 4) throw new TypeError("Expected C1, M1, M2, Mdisk");
      const [compactness, m1, m2, target] = Array.from(row, scaled);
      if (!compactness || !m1 || m1 > m2) throw new RangeError("Require C1 > 0 and 0 < M1 ≤ M2");
      return {index:i + 1, c:Number(row[0]), q:Number(row[1]) / Number(row[2]), y:Number(row[3]),
        equal:m1 === m2, compactness, target};
    });
  }

  function predict(eq, {c, compactness}) {
    if (eq === 3) return 0.118824 - 0.142985 * Math.sin(Math.sin(40.896317 * c));
    // |0.1126 / C1 − 0.6026| − 0.0177. Preserve the sign near both roots.
    const d = 1126n * scale - 6026n * compactness;
    return Number((d < 0n ? -d : d) - 177n * compactness) / Number(10000n * compactness);
  }

  // Population variance with equal weights. Keep a common denominator so the
  // interval decision below never depends on the precision of a plotted value.
  function moments(rows) {
    const n = BigInt(rows.length);
    let sum = 0n, squares = 0n;
    for (const {target} of rows) {
      sum += target;
      squares += target * target;
    }
    const numerator = n * squares - sum * sum;
    if (!numerator) throw new RangeError("R² requires nonconstant targets");
    return {numerator, denominator:(n * scale) ** 2n};
  }

  function evaluate(rows, eq, mode, group) {
    if (!["raw", "abs", "clamp0"].includes(mode)) throw new RangeError("Unknown prediction rule");
    if (!["all", "equal", "unequal"].includes(group)) throw new RangeError("Unknown mass group");
    const selected = catalog(rows, eq).filter(row => group === "all" || row.equal === (group === "equal"));
    const {numerator, denominator} = moments(selected);
    const variance = Number(numerator) / Number(denominator);
    let negative = 0, equalNegative = 0, squaredError = 0;
    const points = selected.map(row => {
      const {index, c, q, y, equal} = row;
      const raw = predict(eq, row);
      if (raw < 0) {
        negative++;
        if (equal) equalNegative++;
      }
      const pred = mode === "raw" ? raw : mode === "abs" ? Math.abs(raw) : Math.max(0, raw);
      squaredError += (pred - y) ** 2;
      return {index, c, q, y, raw, pred};
    });
    const n = points.length, mse = squaredError / n;
    return {n, negative, equalNegative, variance, mse, r2:1 - mse / variance, points};
  }

  function intervals(rows, eq) {
    const {numerator, denominator} = moments(catalog(rows, eq));
    // Printed scores in millionths. Allow both ties, a conservative closed
    // enclosure for every nearest-rounding rule. MSE = variance × (1 − R²).
    const [m, r] = eq === 3 ? [2697n, 611964n] : [3340n, 520834n];
    const ticks = 2000000n;
    const mse = [2n * m - 1n, 2n * m + 1n];
    const [lo, hi] = mse.map(t => t * denominator);
    const fromR2 = [(ticks - 2n * r - 1n) * numerator, (ticks - 2n * r + 1n) * numerator];
    const gap = lo > fromR2[1] ? lo - fromR2[1] : fromR2[0] > hi ? fromR2[0] - hi : 0n;
    const value = x => Number(x) / Number(ticks * denominator);
    return {mse:mse.map(t => Number(t) / Number(ticks)), fromR2:fromR2.map(value),
      reportedMSE:Number(m) / 1e6, reportedR2:Number(r) / 1e6, gap:value(gap), overlap:gap === 0n};
  }

  const BNS = {evaluate, intervals};
  if (typeof module !== "undefined" && module.exports) module.exports = BNS;
  else window.BNS = BNS;
})();
