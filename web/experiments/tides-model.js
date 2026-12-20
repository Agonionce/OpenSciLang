(function (root) {
  "use strict";
  const amplitude = 0.1, hoursPerBlock = 24 * 207;
  const fastCycles = 400, slowCycles = 14, difference = fastCycles - slowCycles;
  const radians = Math.PI / 180;

  function pair(hours, degrees) {
    if (!Number.isFinite(hours) || !Number.isFinite(degrees)) throw new RangeError("Finite hours and phase required");
    const slow = 2 * Math.PI * slowCycles * (hours % hoursPerBlock) / hoursPerBlock - (degrees % 360) * radians;
    // The phase sum advances one turn every 12 h, so the two cosines agree exactly on that grid.
    const fast = 2 * Math.PI * (hours % 12) / 12 - slow;
    return {fast: 25 + amplitude * Math.cos(fast), slow: 25 + amplitude * Math.cos(slow)};
  }

  function checkHour(hour) {
    if (!Number.isInteger(hour) || hour < 1 || hour > 23) throw new RangeError("Whole hour from 1 to 23 required");
  }

  function design(h1, h2) {
    checkHour(h1);
    if (h2 !== null) checkHour(h2);
    // The absolute gap is 2A |sin(πh/12) sin(φ + π·386h/4968)|. Test its zeros with integers.
    const hours = [h1, h2].filter(h => h !== null && h !== 12).sort((a,b) => a - b);
    if (!hours.length) return {guaranteed: false, gap: 0, phase: 0};
    const [u, v = u] = hours;
    const zero = -Math.PI * ((difference * u) % hoursPerBlock) / hoursPerBlock;
    const phase = angle => ((angle / radians) % 180 + 180) % 180;
    const offset = (difference * (v - u)) % hoursPerBlock;
    if (offset === 0) return {guaranteed: false, gap: 0, phase: phase(zero)};

    // On the shorter arc between the two zeros, the minimum equalizes the two weighted sines.
    const delta = Math.PI * (offset > hoursPerBlock / 2 ? offset - hoursPerBlock : offset) / hoursPerBlock;
    const a = Math.abs(Math.sin(Math.PI * u / 12)), b = Math.abs(Math.sin(Math.PI * v / 12));
    const x = Math.atan2(-b * Math.sin(delta), a + b * Math.cos(delta));
    return {guaranteed: true, gap: 2 * amplitude * a * Math.abs(Math.sin(x)), phase: phase(zero + x)};
  }

  function direction(degrees) {
    if (!Number.isFinite(degrees) || degrees < 0 || degrees > 90) throw new RangeError("Angle from 0 to 90 degrees required");
    return {mf: degrees === 90 ? 0 : 0.060 * Math.abs(Math.cos(degrees * radians)), msf: 0.0525};
  }

  const api = {pair, design, direction};
  if (typeof module !== "undefined") module.exports = api;
  else root.Tides = api;
})(globalThis);
