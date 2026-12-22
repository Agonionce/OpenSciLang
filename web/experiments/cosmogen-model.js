// Table 2 of arXiv:2509.15453v2 (p. 7), evaluated only at the printed log10(D).
// By Eq. (6), R(a) = density(a) / density(today) = f(1) / f(a).
(() => {
  "use strict";
  const {log, exp} = Math;
  // Each f takes the scale factor a and the fitted constant D.
  const rows = [
    ["A / (D³a³ − ln a)", -0.130, (a, D) => (D * a) ** 3 - log(a)],
    ["A / (D·aᵃ − a)", 0.088, (a, D) => D * a ** a - a],
    ["A / (D·a^(a^D) − a)", 0.099, (a, D) => D * a ** (a ** D) - a],
    ["A / (D²a² − ln a)", -0.117, (a, D) => (D * a) ** 2 - log(a)],
    ["A / (Da − ln(Da))", -0.351, (a, D) => D * a - log(D * a)],
    ["A / (D·a^D − ln a)", -0.184, (a, D) => D * a ** D - log(a)],
    ["A / (D³·a^(a+2) − ln a)", -0.102, (a, D) => D ** 3 * a ** (a + 2) - log(a)],
    ["−A / (a − ln(a^D))", -0.875, (a, D) => D * log(a) - a],
    ["A / (D·ln(Da) − a)", -0.330, (a, D) => D * log(D * a) - a],
    ["A / (D³a − ln a)", 0.172, (a, D) => D ** 3 * a - log(a)],
    ["A / (a^D − ln(a^D))", -0.122, (a, D) => a ** D - D * log(a)],
    ["A / (D²)ᵃ", -0.010, (a, D) => D ** (2 * a)],
    ["A / (Dᵃ·ln(Da) − a)", -0.306, (a, D) => D ** a * log(D * a) - a],
    ["A / (D·a^D − ln(Da))", 0.259, (a, D) => D * a ** D - log(D * a)],
    ["A / (D·(a^D)^D − ln a)", -0.075, (a, D) => D * a ** (D * D) - log(a)],
    ["A / (D²a − ln a)", 0.175, (a, D) => D * D * a - log(a)],
    ["A / (D³)ᵃ", -0.006, (a, D) => D ** (3 * a)],
    ["A / (D²·aᵃ − ln a)", 0.068, (a, D) => D * D * a ** a - log(a)],
    ["A / (D³a − ln(Da))", 0.150, (a, D) => D ** 3 * a - log(D * a)],
    ["−A / (D·(D²a − aᵃ))", 0.053, (a, D) => D * (a ** a - D * D * a)]
  ];
  const A_MIN = 0.1, A_MAX = 3;

  const models = rows.map(([formula, log10D, f], i) => {
    const D = 10 ** log10D;
    const g = a => f(a, D) / f(1, D); // 1 / R, smooth where R has a pole
    const poles = [];
    const n = 2900;
    const at = k => A_MIN + (A_MAX - A_MIN) * k / n;
    for (let k = 0; k < n; k++) {
      let lo = at(k), hi = at(k + 1);
      if (g(lo) * g(hi) > 0) continue;
      for (let j = 0; j < 50; j++) {
        const mid = (lo + hi) / 2;
        if (g(lo) * g(mid) > 0) lo = mid; else hi = mid;
      }
      poles.push((lo + hi) / 2);
    }
    return {rank: i + 1, formula, log10D, D, inverse: g, density: a => 1 / g(a), poles};
  });

  // One list of [a, R] per side of every pole, closing in on the pole so each branch runs off the chart.
  function branches({density, poles}) {
    const ends = [A_MIN, ...poles, A_MAX];
    return ends.slice(1).map((right, i) => {
      const left = ends[i], width = right - left, points = [];
      const near = Array.from({length: 40}, (_, k) => 0.7 ** (40 - k) / 100);
      const inner = Array.from({length: 299}, (_, k) => 0.01 + 0.98 * k / 298);
      const parts = [...(i ? near : [0]), ...inner,
        ...(right === A_MAX ? [1] : near.map(x => 1 - x).reverse())];
      for (const s of parts) points.push([left + width * s, density(left + width * s)]);
      return points;
    });
  }

  const api = {A_MIN, A_MAX, models, branches};
  if (typeof module === "object") module.exports = api;
  else window.CosmoGen = api;
})();
