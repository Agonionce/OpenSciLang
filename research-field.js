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

  const api = {budget, front};
  if (typeof module !== "undefined") module.exports = api;
  else root.FieldAudit = api;
})(globalThis);
