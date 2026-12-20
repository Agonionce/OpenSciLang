"use strict";

// PSMSL Dublin 432, annual MTL. This is an inverse exercise, not raw gauge data.
// See audits/dublin for source dates, units and the separate reconstructed MSL series.
const Dublin = (() => {
  const rlr = [6901, 6952, 6913, 6923];
  const offsets = [4815, 4815, 4577, 4577];
  const native = rlr.map((v, i) => v - offsets[i]);
  const max = 2 * (offsets[0] - offsets[2]);
  function experiment(shift) {
    if (!Number.isInteger(shift) || shift < 0 || shift > max) throw new RangeError("Whole millimetres only");
    const heights = native.map((value, i) => i < 2 ? value : value - shift);
    const step = heights[2] - heights[1];
    const slope = heights.reduce((sum, h, i) => sum + (2*i - 3)*h, 0) / 10;
    const mean = heights.reduce((sum,h) => sum + h, 0) / 4;
    return {heights, step, slope, fit:heights.map((_,i) => mean + (i - 1.5)*slope)};
  }
  function readShift(hash) {
    const match = /^#lab\/(0|[1-9]\d{0,2})$/.exec(hash);
    return match && Number(match[1]) <= max ? Number(match[1]) : null;
  }
  // Accept exact nonnegative decimals and ratios. Do not round a near miss to an endpoint.
  function exact(value, quarters) {
    const parts = /^(\d{1,12})(?:\.(\d{1,12})|\/(\d{1,12}))?$/.exec(value.trim());
    if (!parts) return false;
    const [, whole, decimals = "", ratio] = parts;
    const divisor = ratio ? BigInt(ratio) : 10n ** BigInt(decimals.length);
    return divisor !== 0n && 4n * BigInt(whole + decimals) === divisor * BigInt(quarters);
  }
  function interval(left, low, high, right) {
    return left === "(" && right === ")" && exact(low, 796) && exact(high, 979);
  }
  return {experiment, readShift, interval, max};
})();
if (typeof module !== "undefined") module.exports = Dublin;
