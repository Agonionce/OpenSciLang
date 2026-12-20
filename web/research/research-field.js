// Independent replays for the source-only paper desk. No contribution is loaded or evaluated.
(function (root) {
  "use strict";

  // Adapted from Zhang, Meurey & Calvet (2019), Table 5, CC BY 4.0.
  // https://doi.org/10.5194/acp-19-5005-2019 · https://creativecommons.org/licenses/by/4.0/
  // Liquid cases only. Columns: case, station, event rain (0.1 mm),
  // initial and final 5 cm volumetric water content (0.001 m³/m³).
  const liquid = [
    [1, "PRG", 281, 232, 339], [2, "SFL", 290, 132, 310],
    [3, "LZC", 100, 127, 262], [4, "NBN", 144, 141, 263],
    [5, "PZN", 290, 166, 349], [6, "PRD", 262, 99, 338],
    [7, "PRD", 776, 252, 360], [8, "PRD", 169, 161, 274],
    [10, "PRD", 241, 126, 402], [11, "LGC", 139, 117, 247],
    [13, "CBR", 411, 170, 360]
  ];

  function budget(depth) {
    if (!Number.isInteger(depth) || depth < 50 || depth > 120) throw new RangeError("Depth in mm");
    return liquid.map(([id, site, rain, start, end]) => {
      // Compare integer micrometres. Allow ±0.0005 at each endpoint and ±0.05 mm rain.
      const supply = 100 * rain, gain = depth * (end - start);
      const excess = gain - supply, radius = depth + 50;
      return {id, site, supply, gain, excess, low: excess - radius, high: excess + radius};
    });
  }

  function front(tick, moving) {
    if (!Number.isInteger(tick) || tick < 4 || tick > 16) throw new RangeError("Step in eighths");
    const s = tick / 8, time = s ** 3;
    // In either coordinate system the control omits the +t translation in the lab.
    const centre = moving ? 0 : time, control = centre - time;
    return {
      s, time, centre, control, left: centre - 3*s, right: centre + 3*s,
      speed: (moving ? 0 : 1) - 1/(s*s),
      height: 3/(2*s),
      // Lab-frame PDE residual at one s to the right of the control's peak.
      residual: -1/(3*s*s)
    };
  }

  // Zhang et al. (2020), Tables 1–2. Rows reordered by increasing initial twist.
  // https://doi.org/10.3390/s20051490 · https://creativecommons.org/licenses/by/4.0/
  const twist = [[3.142,439],[3.305,437],[3.489,420],[3.694,395],[3.925,333]];
  const liquidIndex = [[1.482,446],[1.484,439],[1.486,399],[1.488,360]];
  function sensorGrid(corner) {
    if (!Number.isInteger(corner) || corner < 0 || corner > 333) throw new RangeError("Sensor slider");
    const scale = 106*79;
    const cells = twist.map(([alpha,a],i) => liquidIndex.map(([index,b],j) => {
      const product = (439-a)*(439-b);
      const numerator = scale*(a+b-439) + (corner-254)*product;
      // The design comparison always uses the original pair, even when the slider moves.
      return {alpha, index, printed:i === 0 || j === 1, numerator, value:numerator/scale,
        contrast:product/158};
    }));
    const positive = cells.every(row => row.every(c => c.numerator > 0));
    const decreasing = cells.every((row,i) => row.every(({numerator:n},j) =>
      (!i || n < cells[i-1][j].numerator) && (!j || n < row[j-1].numerator)));
    return {cells, positive, decreasing};
  }

  function sensorState(hash) {
    if (hash === "#sensor") return [254,2,2];
    const match = /^#sensor\/(0|[1-9]\d{0,2})\/([0-4])\/([0-3])$/.exec(hash);
    return match && Number(match[1]) <= 333 ? match.slice(1).map(Number) : null;
  }

  const api = {budget, front, sensorGrid, sensorState};
  if (typeof module !== "undefined") module.exports = api;
  else root.FieldAudit = api;
})(globalThis);
