// BSM Atlas, arXiv:2612.27739v1, Table 1 and Eqs. (6)–(7).
// Component fields for the MSSM follow hep-ph/9709356v7, Tables 1.1–1.2.
(function () {
  "use strict";

  // Pack a torus exponent (two color coordinates, twice weak isospin,
  // q = 6Y) into one additive key. Each coordinate of every sum lies in
  // [-24,24] (at most four fields), so base 64 has no collisions.
  const weight = (a, b, weak = 0, q = 0) => ((a * 64 + b) * 64 + weak) * 64 + q;
  const singlet = [0];
  const triplet = [weight(1, 0), weight(0, 1), weight(-1, -1)];
  const antitriplet = triplet.map(w => -w);
  const octet = triplet.flatMap(x => triplet.map(y => x - y));
  octet.splice(octet.indexOf(0), 1); // 3 ⊗ 3̄ = 8 ⊕ 1

  function field(color, dimension, q, parity = 1) {
    const basis = [];
    for (const w of color) {
      for (let m = 1 - dimension; m < dimension; m += 2) {
        basis.push({w: w + weight(0, 0, m, q), parity});
      }
    }
    return basis;
  }

  function inventory(kind, generations) {
    const family = [
      ...field(triplet, 2, 1),      // Q
      ...field(antitriplet, 1, -4), // u^c
      ...field(antitriplet, 1, 2),  // d^c
      ...field(singlet, 2, -3),     // L
      ...field(singlet, 1, 6)       // e^c
    ];
    const fermions = Array(generations).fill(family).flat();
    const scalars = field(singlet, 2, 3);
    if (kind === "doublet") scalars.push(...field(singlet, 2, 3, -1));
    if (kind === "mssm") {
      scalars.push(...field(singlet, 2, -3)); // H_d alongside H_u
      const partners = fields => fields.map(({w}) => ({w, parity: -1}));
      const higgsinos = partners(scalars);
      scalars.push(...partners(fermions)); // squarks and sleptons
      fermions.push(...higgsinos, ...field(octet, 1, 0, -1),
        ...field(singlet, 3, 0, -1), ...field(singlet, 1, 0, -1));
    }
    // Complexify the real scalar space. Each Weyl field stays left handed.
    scalars.push(...scalars.map(({w, parity}) => ({w: -w, parity})));
    return {scalars, fermions};
  }

  // A character is a map from weights to signed multiplicities.
  // Multiply by one basis monomial and add the result to the destination.
  function accumulate(destination, source, shift, sign) {
    for (const [w, n] of source) {
      const key = w + shift;
      destination.set(key, (destination.get(key) || 0) + sign * n);
    }
  }

  function symmetricPowers(fields, degree, insertParity) {
    const powers = Array.from({length: degree + 1}, () => new Map());
    powers[0].set(0, 1);
    for (const {w, parity} of fields) {
      // Ascending order includes every power of this basis vector once,
      // multiplying by the truncated series 1/(1 − sign · t · exp(w)).
      for (let d = 1; d <= degree; d++) {
        accumulate(powers[d], powers[d - 1], w, insertParity ? parity : 1);
      }
    }
    return powers;
  }

  // By the Weyl character formula the singlet multiplicity is the constant
  // term of χ times ∏(1 − exp(−root)). All roots have zero hypercharge.
  const [x, y, z] = triplet;
  const projector = new Map([[0, 1]]);
  for (const root of [x - y, x - z, y - z, weight(0, 0, 2)]) {
    accumulate(projector, new Map(projector), root, -1);
  }
  function singlets(character) {
    let n = 0;
    for (const [w, sign] of projector) n += sign * (character.get(w) || 0);
    return n;
  }

  function trace({scalars, fermions}, insertParity) {
    const potential = symmetricPowers(scalars, 4, insertParity).slice(1).map(singlets);
    // The antisymmetric spinor contraction cancels the Weyl exchange sign.
    const pairs = symmetricPowers(fermions, 2, insertParity)[2];
    const yukawa = new Map();
    for (const {w, parity} of scalars) {
      accumulate(yukawa, pairs, w, insertParity ? parity : 1);
    }
    // V1..V4 real, M and Y complex, then two simple factors with kinetic
    // and theta terms plus one Abelian kinetic term. All gauge terms are even.
    return [...potential, singlets(pairs), singlets(yukawa), 2 * 2 + 1];
  }

  function count(kind, generations) {
    if (!["sm", "doublet", "mssm"].includes(kind)) throw new RangeError("Unknown inventory");
    if (!Number.isInteger(generations) || generations < 1 || generations > 4) {
      throw new RangeError("Choose one to four generations");
    }
    // At most 128 scalar and 76 fermion weights. Sym^4 has ≤ C(131,4)
    // = 11,716,640 states, and the Yukawa space ≤ 128 · C(77,2).
    // Even summing 16 signed projector terms twice stays well below 2^53.
    const fields = inventory(kind, generations);
    const all = trace(fields, false);
    const signed = trace(fields, true); // even minus odd
    return {all, even: all.map((n, i) => (n + signed[i]) / 2)};
  }

  const api = {count};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.BSM = api;
})();
