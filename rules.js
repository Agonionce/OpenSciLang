// No floating-point comparison or external model in the grading path.
(function (root) {
  "use strict";
  const cases = [
    { id: "x024", initial: [128] },
    { id: "velocity", initial: [5, 13], denominator: 1000, threshold: 66 },
    { id: "threshold", initial: [16, 16], denominator: 256, threshold: 257 }
  ];

  function evaluate(id, inputs) {
    const item = cases.find(c => c.id === id);
    const max = id === "x024" ? 256 : 255;
    if (!item || !Array.isArray(inputs) || inputs.length !== item.initial.length ||
        !Array.from(inputs).every(v => Number.isInteger(v) && v >= 0 && v <= max)) {
      throw new RangeError("Invalid challenge input");
    }
    if (id === "x024") {
      // In units of 1/512, the total is 256. Its required first part is k.
      const [k] = inputs;
      return {expected: k, actual: 128, mismatch: k !== 128};
    }
    const [p, q] = inputs;
    // For nonzero speeds, G − E = Eab. At the origin both sides are zero.
    const product = p * q;
    const expected = item.denominator * product <= 65536;
    const actual = product <= item.threshold;
    return {expected, actual, mismatch: expected !== actual, product};
  }

  function grade(id, inputs, none) {
    const result = evaluate(id, inputs);
    // Only case 3 is equivalent. Product 257 is prime and each factor is at most 255.
    return none ? id === "threshold" : result.mismatch;
  }

  if (typeof module !== "undefined") module.exports = {cases, evaluate, grade};
  else root.challengeRules = {cases, evaluate, grade};
})(globalThis);
