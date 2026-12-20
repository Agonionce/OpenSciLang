// Pearson et al. (2022), AJ 164, 178, Table 6, HIRES_j rows 228–234 in file order.
// Days since BJD 2455311.757, relative velocity and reported error (m/s).
// Attribution, selection and independent calculation in audits/hd80606/.
(function () {
  "use strict";
  const period = 111.436;
  const data = [
    [0.000, -276.40, 1.08],
    [1.083, -295.37, 1.00],
    [1.998, -308.83, 1.07],
    [3.038, -316.44, 1.14],
    [6.188,  363.25, 1.40],
    [9.106,  185.37, 1.12],
    [10.067, 156.70, 1.03]
  ].map(([day, rv, sigma]) => ({day, rv, sigma}));
  const sine = dt => Math.sin(Math.PI * dt / period);
  const sum = xs => xs.reduce((s, x) => s + x, 0);

  // For any four rows these signed cofactors cancel 1, cos and sin.
  // The unit L1 norm turns their dot product with the data into a lower bound.
  function witness(rows, indices) {
    const raw = indices.map(i => indices.reduce((w, j) =>
      i === j ? w : w / sine(rows[i].day - rows[j].day), 1));
    const scale = sum(raw.map(Math.abs));
    const weights = rows.map(() => 0);
    indices.forEach((i, k) => { weights[i] = raw[k] / scale; });
    const dot = sum(rows.map((row, i) => weights[i] * row.rv));
    return {indices, weights, dot, radius: Math.abs(dot)};
  }

  function fit(count) {
    if (!Number.isInteger(count) || count < 4 || count > data.length) throw new RangeError("Choose 4–7 observations");
    const rows = data.slice(0, count);
    let best;
    for (let a = 0; a < count - 3; a++)
      for (let b = a + 1; b < count - 2; b++)
        for (let c = b + 1; c < count - 1; c++)
          for (let d = c + 1; d < count; d++) {
            const trial = witness(rows, [a,b,c,d]);
            if (!best || trial.radius > best.radius) best = trial;
          }
    // Interpolate the three corrected velocities. Products of two half-angle
    // sines are a constant plus a sinusoid at the prescribed frequency.
    const {indices, weights, dot, radius} = best;
    const basis = indices.slice(0, 3);
    const predict = t => sum(basis.map(i => {
      const target = rows[i].rv - Math.sign(weights[i]) * dot;
      return basis.reduce((v, j) => i === j ? v :
        v * sine(t - rows[j].day) / sine(rows[i].day - rows[j].day), target);
    }));
    const values = rows.map(({day}) => predict(day));
    const error = Math.max(...rows.map(({rv}, i) => Math.abs(rv - values[i])));
    if (!(Math.abs(error - radius) < 1e-7)) throw new Error("Unmatched upper and lower bounds");
    return {...best, predict, rows, values};
  }
  const model = {data, period, fit};
  if (typeof module !== "undefined" && module.exports) module.exports = model;
  else window.Orbit = model;
})();
