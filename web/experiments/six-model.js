// Independent calculations for the six questions from @UknownPerson in PR #423.
// See notebooks/six-checks.ipynb for paper locators, data sources and limitations.
(function () {
  "use strict";

  const range = (min, max, step, initial) => Object.freeze({min, max, step, initial});
  const ranges = Object.freeze({
    frames: range(0, 1000, 10, 780),
    axes: range(0, 3, 1, 0),
    drag: range(-30, 30, 1, 15),
    soil: range(197, 237, 1, 217),
    season: range(7, 10, 1, 7),
    energy: range(0, 1, 1, 0)
  });

  // #405. Synthetic rigid comb, 1700 pm spacing. Every step here is in [0,1700).
  // At half a spacing, a nearest-valley tracker cannot choose between orders.
  function frames(helium) {
    const nearest = d => d === 850 ? [-850, 850] : [d < 850 ? d : d - 1700];
    // Only the synthetic translation tells us where the original order ends up.
    const sameOrder = 440 + helium;
    const last = nearest(helium), via = last.map(d => 440 + d), direct = nearest(sameOrder);
    const match = via.length > 1 || direct.length > 1 ? "tie"
      : via[0] !== direct[0] ? "different"
      : via[0] === sameOrder ? "same-order" : "both-shifted";
    return {via, direct, last, sameOrder, match};
  }

  // #399. Printed axes, not directed vectors. The last case is a synthetic control.
  function axes(index) {
    const angles = [[140,103,140], [170,17,166], [170,197,166], [0,60,120]][index];
    const wrap = a => (a % 180 + 180) % 180;
    const distance = (a,b) => Math.abs(wrap(a - b + 90) - 90);
    const radiusAt = a => Math.max(...angles.map(b => distance(a,b)));
    const pair = Math.max(...angles.map(radiusAt));
    const doubled = angles.map(a => wrap(a) * Math.PI / 90);
    const sum = f => doubled.reduce((s,x) => s + f(x), 0);
    const x = sum(Math.cos), y = sum(Math.sin);
    if (Math.hypot(x,y) / angles.length < 1e-12) {
      return {angles, axis:null, radius:null, pair};
    }
    const axis = wrap(Math.atan2(y,x) * 90 / Math.PI);
    return {angles, axis, radius:radiusAt(axis), pair};
  }

  // #400. Curves through two drag coefficients. Slopes depend on the force law.
  const lowSpeed = 7.95, highSpeed = 13.06;
  function coefficient(speed, bend) {
    if (!Number.isFinite(speed) || !Number.isFinite(bend)) throw new RangeError("Expected finite speed and bend");
    const t = (speed - lowSpeed) / (highSpeed - lowSpeed);
    return 0.70 + bend * t * (1 - t);
  }
  function drag(hundredths) {
    const bend = hundredths / 100;
    const low = coefficient(lowSpeed,bend), high = coefficient(highSpeed,bend);
    // Divide the derivative at lowSpeed by lowSpeed. The increment law's
    // factor (U² − lowSpeed²) vanishes there, so its C′ term drops out.
    const full = low + lowSpeed * bend / (2 * (highSpeed - lowSpeed));
    return {bend, low, high, full, increment:low};
  }

  // #402. Power reflectance from air at normal incidence onto a smooth,
  // homogeneous nonmagnetic half-space. Probe frequency and volume both differ.
  function soil(tenths) {
    const real = tenths / 10;
    function power(a,b) {
      // n² = a − ib, hence |n|² = hypot(a,b) and Re(n) ≥ 0.
      const norm2 = Math.hypot(a,b);
      const re = Math.sqrt((norm2 + a) / 2);
      return (1 + norm2 - 2 * re) / (1 + norm2 + 2 * re);
    }
    return {real, lossy:power(real,10) - power(22.8,5.7), lossless:power(real,0) - power(22.8,0)};
  }

  // #407. Year and Jul–Dec Niño 3 minus Niño 4 anomalies (0.01 °C), NOAA PSL
  // ERSST V6, 1981–2010 baseline. A fixed sample, not a rainfall prediction.
  const east = [
    [1965, 63, 78, 69, 60, 58, 63],
    [1972, 89, 154, 119, 111, 120, 142],
    [1976, 114, 100, 108, 80, 50, 63],
    [1982, 33, 70, 148, 127, 167, 215],
    [1987, 47, 59, 88, 23, 9, 9],
    [1997, 151, 193, 193, 227, 235, 238],
    [2015, 77, 83, 117, 119, 117, 116]
  ];
  const central = [
    [1963, 57, 42, 31, 13, 36, 49],
    [1969, 11, -21, -11, -1, 24, 18],
    [1991, 33, 7, -2, -3, 16, 28],
    [1994, -104, -96, -52, -21, 4, -9],
    [2002, -47, -25, -15, -3, 30, 38],
    [2004, -44, -41, -42, -38, -14, -24],
    [2009, 41, 8, 5, -21, -9, 11]
  ];
  function season(start) {
    const i = start - 6;
    const total = row => row[i] + row[i+1] + row[i+2];
    const mean = row => ({year:row[0], value:total(row) / 300});
    const gap = (Math.min(...east.map(total)) - Math.max(...central.map(total))) / 300;
    return {start, gap, epw:east.map(mean), cpw:central.map(mean)};
  }

  // #409. Rounded point 85, NTNU ShearGrid.D6.pos30, Schottler, Bartl & Mühle,
  // https://doi.org/10.5281/zenodo.1193656 (CC BY-NC 4.0). Treating TKE1 as
  // three-component energy is a hypothesis. The second point is synthetic.
  function energy(control) {
    const [u,v,stored] = control ? [0.5,0.25,0.5] : [0.448054,0.576296,0.633846];
    const w = 2 * stored - u - v;
    const estimate = (u + 2 * v) / 2;
    return {u, v, w, stored, estimate, gap:estimate / stored - 1};
  }

  const models = {frames, axes, drag, soil, season, energy};
  function calculate(slug, value) {
    if (typeof slug !== "string" || !Object.hasOwn(ranges,slug)) throw new RangeError("Unknown check");
    const {min,max,step} = ranges[slug];
    if (!Number.isInteger(value) || value < min || value > max || (value - min) % step !== 0) {
      throw new RangeError("Choose an integer on the slider scale");
    }
    return models[slug](value);
  }
  const api = {ranges, calculate, coefficient};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.SixModel = api;
})();
