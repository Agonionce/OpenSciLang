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

  const api = {model, modulus, aluminium};
  if (typeof module !== "undefined") module.exports = api;
  else root.RodModel = api;
})(globalThis);
