// Table 1 of arXiv:2301.04368v2 (p. 8) with its rounded parameters.
// x and y are accelerations in units of 1e-10 m/s². Only x > 0 is physical.
"use strict";

(() => {
  const {abs, exp, expm1, sqrt} = Math;
  // low: slope d ln y / d ln x as x → 0. high: y → factor · x^slope as x → ∞.
  const models = [
    {theta:[.84, -.02, .38], f:(x, [a, b, c]) => a * (abs(b + x) ** c + x),
      low:0, high:{slope:1, factor:.84}, cusp:.02},
    {theta:[-.99, .64, .36], f:(x, [a, b, c]) => abs(abs(b) ** x + a) ** c + x,
      low:0, high:{slope:1, factor:1}, cusp:Math.log(.99) / Math.log(.64)},
    {theta:[-140, .02, .14, .89], f:(x, [a, b, c, d]) => abs(a) ** (abs(b - x) ** c - d),
      low:0, high:{slope:Infinity}, cusp:.02},
    {theta:[.35, -.02, .34], f:(x, [a, b, c]) => abs(a * (b + x)) ** c + x,
      low:0, high:{slope:1, factor:1}, cusp:.02},
    {theta:[-.30, .02, .42, 2.14], f:(x, [a, b, c, d]) => abs(a - abs(b - x) ** c) ** d,
      low:0, high:{slope:.42 * 2.14, factor:1}, cusp:.02},
    {theta:[-.02, .36], f:(x, [a, b]) => sqrt(x) * exp(abs(a + x) ** b / 2),
      low:.5, high:{slope:Infinity}, cusp:.02},
    {theta:[1.87, -.52], f:(x, [a, b]) => (abs(a) ** x / x) ** b + x,
      low:.52, high:{slope:1, factor:1}},
    {theta:[-.0018, .72], f:(x, [a, b]) => sqrt(abs(a + x)) + b * x,
      low:0, high:{slope:1, factor:.72}, cusp:.0018},
    {theta:[-.22, -2.14], f:(x, [a, b]) => abs(a + x ** -.25) ** b,
      low:2.14 / 4, high:{slope:0, factor:.22 ** -2.14}, pole:.22 ** -4},
    {theta:[-.53], f:(x, [a]) => (sqrt(x) + 1 / x) ** a + x,
      low:.53, high:{slope:1, factor:1}},
  ].map(m => ({...m, y:x => m.f(x, m.theta)}));

  // The RAR interpolating function with the Table 1 value g0 = 1.13.
  const reference = x => x / -expm1(-sqrt(x / 1.13));

  function judge({low, high}, exact) {
    return {low:abs(low - .5) <= (exact ? 0 : .05), high:high.slope === 1 && high.factor === 1};
  }

  // Log-spaced points, plus the cusp so that the plot reaches its bottom.
  function curve(y, [from, to], cusp) {
    const xs = Array.from({length:801}, (_, i) => from * (to / from) ** (i / 800));
    if (cusp) xs.push(cusp);
    return xs.sort((a, b) => a - b).map(x => [x, y(x)]);
  }

  const RAR = {models, reference, judge, curve, plotted:[1e-4, 1e4], observed:[.00832, 65.4]};
  if (typeof module !== "undefined" && module.exports) module.exports = RAR;
  else window.RAR = RAR;
})();
