// Exact arithmetic for a family of nonnegative brightness distributions.
(function (root) {
  "use strict";

  class Rational {
    constructor(n, d = 1n) {
      n = BigInt(n);
      d = BigInt(d);
      if (!d) throw RangeError("Zero denominator");
      let a = n, b = d;
      while (b) [a, b] = [b, a % b];
      const gcd = a * d < 0n ? -a : a;
      this.n = n / gcd;
      this.d = d / gcd;
    }
    plus(b) { return new Rational(this.n*b.d + b.n*this.d, this.d*b.d); }
    minus(b) { return new Rational(this.n*b.d - b.n*this.d, this.d*b.d); }
    times(b) { return new Rational(this.n*b.n, this.d*b.d); }
    over(b) { return new Rational(this.n*b.d, this.d*b.n); }
    toString() { return this.d === 1n ? String(this.n) : this.n + "/" + this.d; }
    valueOf() { return Number(this.n) / Number(this.d); }
  }
  const num = n => new Rational(n);
  const one = num(1);

  function read(components, count = 6) {
    const light = components.map(c => c.weight);
    return Array.from({length: count}, () => {
      const total = light.reduce((a,b) => a.plus(b));
      components.forEach(({q}, i) => { light[i] = light[i].times(q); });
      return total;
    });
  }

  // The first differences remove the constant component. Interpolate the
  // remaining two rates at s and r. Only the control permits s = 0.
  function sample(step, allowZero = false) {
    if (!Number.isInteger(step) || step < (allowZero ? 0 : 1) || step > 64) {
      throw RangeError("Retention outside the slider domain");
    }
    const s = new Rational(step, 256);
    const r = num(44).minus(num(112).times(s)).over(num(112).minus(num(320).times(s)));
    const a = num(320).times(r).minus(num(112)).over(r.minus(s).times(one.minus(s)));
    const b = num(112).minus(num(320).times(s)).over(r.minus(s).times(one.minus(r)));
    const components = [
      {q:s, weight:a}, {q:r, weight:b}, {q:one, weight:num(512).minus(a).minus(b)}
    ];
    return {components, readings:read(components)};
  }

  // Keep feedback limited to the submitted sets. Written arguments need review.
  function check(input, allowZero) {
    if (typeof input !== "string" || input.length > 120) return "syntax";
    const m = /^([[(])\s*(\d+)(?:\/(\d+))?\s*[,，]\s*(\d+)(?:\/(\d+))?\s*([)\]])$/.exec(input.trim());
    if (!m || !BigInt(m[3] || 1) || !BigInt(m[5] || 1)) return "syntax";
    if (BigInt(m[2]) !== 17n*BigInt(m[3] || 1) ||
        BigInt(m[4])*7n !== 131n*BigInt(m[5] || 1)) return "bounds";
    if (m[1] !== "[" || m[6] !== (allowZero ? "]" : ")")) return "ends";
    return "match";
  }

  const model = {sample, check};
  if (typeof module !== "undefined" && module.exports) module.exports = model;
  else root.Afterglow = model;
})(globalThis);
