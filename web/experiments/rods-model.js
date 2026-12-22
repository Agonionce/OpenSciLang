// Leon & Chen (2019), §2.2, equation (10). https://doi.org/10.3390/vibration2010010
(function (root) {
  "use strict";

  // A uniform, isotropic circular rod, free at both ends. The caller must
  // identify the first nonzero torsional mode. Density is in kg/m³.
  function modulus(rho, lengthMetres, frequencyHz, poisson) {
    if (![rho, lengthMetres, frequencyHz].every(x => Number.isFinite(x) && x > 0)) {
      throw new RangeError("Density, length and torsional frequency must be positive finite numbers");
    }
    // The exercise follows the nonnegative Poisson ratio domain of proposal #82.
    if (!Number.isFinite(poisson) || poisson < 0 || poisson >= 0.5) {
      throw new RangeError("Poisson ratio must be in [0, 0.5)");
    }
    const gpa = 8 * rho * (lengthMetres * frequencyHz) ** 2 * (1 + poisson) / 1e9;
    if (!Number.isFinite(gpa) || gpa <= 0) {
      throw new RangeError("Modulus outside the numeric range");
    }
    return gpa;
  }

  function model(rho) {
    if (!Number.isInteger(rho) || rho < 1000 || rho > 12000 || rho % 100 !== 0) {
      throw new RangeError("Choose a density from 1000 to 12000 kg/m³ in steps of 100");
    }
    return modulus(rho, 1, 1000, 0.25);
  }

  // Tables 7–8, method 1. Convert the printed 736.60 mm to metres.
  function aluminium(nu) {
    return modulus(2780.56, 0.73660, 2083.02, nu);
  }

  // SH₁ on a hypothetical traction-free plate of the same material, assuming
  // nondispersive shear speed. Table 8's ±0.45 Hz is a continuous sensitivity
  // sweep around 2083.02 Hz, with no assigned confidence level.
  function plateScan(frequencyTicks) {
    if (!Number.isSafeInteger(frequencyTicks) ||
        frequencyTicks < 3_834_500_000 || frequencyTicks > 3_837_300_000) {
      throw new RangeError("Choose 383450 to 383730 Hz in integer ticks of 0.0001 Hz");
    }

    // f_cut = c/(2d) = L f_rod/d. With total thickness d = 4 mm, each
    // rod centihertz gives (736.60 / 4) × 100 = 18415 plate ticks exactly.
    const center = 208_302 * 18_415;
    const spread = 45 * 18_415;
    const low = center - spread;
    const high = center + spread;
    const nominal = frequencyTicks < center ? "evanescent" :
      frequencyTicks > center ? "propagating" : "cutoff";
    const possible = [];
    if (frequencyTicks < high) possible.push("evanescent");
    if (low <= frequencyTicks && frequencyTicks <= high) possible.push("cutoff");
    if (frequencyTicks > low) possible.push("propagating");
    return {low, center, high, nominal, possible};
  }

  const api = {model, modulus, aluminium, plateScan};
  if (typeof module !== "undefined") module.exports = api;
  else root.RodModel = api;
})(globalThis);
