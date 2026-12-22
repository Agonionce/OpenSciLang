// 1D explicit FTCS (r = 1/4) heat diffusion: fixed-point quantization vs exact
// discrete FTCS and continuous Dirichlet PDE (kernel/heat/src/lib.rt).
(function () {
  "use strict";

  const PRESETS = Object.freeze(["spikes", "parabola"]);
  const RULES = Object.freeze(["ties-up", "floor", "half-to-even"]);
  const GRID_SIZES = Object.freeze([4, 6, 8, 12, 16, 24, 32, 64]);
  const MAX_STEP = 200;
  const UI_MAX_STEP = 40;
  const MAX_EVEN_U16_N = 510; // max u_j = (N/2)^2 = 65025 <= 65535 (u16)
  const FOURIER_MAX_K = 20001;
  const FOURIER_TOL = 1e-13;

  function validatePresetAndN(preset, N) {
    if (!PRESETS.includes(preset)) throw new RangeError("Unknown preset");
    if (!Number.isInteger(N) || N < 4 || N > MAX_EVEN_U16_N || N % 2 !== 0) {
      throw new RangeError("N must be an even integer in [4, 510]");
    }
    if (preset === "spikes" && N !== 4) {
      throw new RangeError("Spikes preset requires N = 4");
    }
  }

  function validateRule(rule) {
    if (!RULES.includes(rule)) throw new RangeError("Unknown rounding rule");
  }

  function validateStep(step) {
    if (!Number.isInteger(step) || step < 0 || step > MAX_STEP) {
      throw new RangeError("Step must be an integer in [0, 200]");
    }
  }

  function validate(preset, N, rule, step) {
    validatePresetAndN(preset, N);
    validateRule(rule);
    validateStep(step);
  }

  function initialProfile(preset, N) {
    validatePresetAndN(preset, N);
    if (preset === "spikes") return [0, 1, 0, 1, 0];
    return Array.from({length: N + 1}, (_, j) => j * (N - j));
  }

  function roundQuarter(sum4, rule) {
    validateRule(rule);
    if (!Number.isInteger(sum4)) throw new RangeError("sum4 must be an integer");
    if (rule === "ties-up") return Math.floor((sum4 + 2) / 4);
    if (rule === "floor") return Math.floor(sum4 / 4);
    const q = Math.floor(sum4 / 4);
    const rem = sum4 - 4 * q;
    if (rem < 2) return q;
    if (rem > 2) return q + 1;
    return q % 2 === 0 ? q : q + 1;
  }

  function stepQuantized(u, rule) {
    const n = u.length - 1;
    const next = new Array(n + 1).fill(0);
    let stepErr = 0;
    let changed = false;
    for (let j = 1; j < n; j++) {
      const sum4 = u[j - 1] + 2 * u[j] + u[j + 1];
      const v = roundQuarter(sum4, rule);
      const err = Math.abs(v - sum4 / 4);
      if (err > stepErr) stepErr = err;
      if (v !== u[j]) changed = true;
      next[j] = v;
    }
    return {next, stepErr, changed};
  }

  // Exact discrete FTCS iterated in IEEE-754 binary64 (~53-bit relative
  // precision: exact for small m with dyadic denominators 4^m where
  // 4^m * max(u0) <= 2^53, and incurring floating-point rounding relative to
  // exact BigInt / 4^m arithmetic at larger m; e.g., at N = 64, m = 33 the
  // center node's exact mathematical error is 16.5 - 2^-64 while binary64
  // reports 16.5, and nodal absolute error reaches ~2.4e-13).
  function stepExact(u) {
    const n = u.length - 1;
    const next = new Array(n + 1).fill(0);
    for (let j = 1; j < n; j++) {
      next[j] = (u[j - 1] + 2 * u[j] + u[j + 1]) / 4;
    }
    return next;
  }

  // Exact integer-scaled rational FTCS for small steps (4^m * max(u0) <= 2^53).
  function exactRational(preset, N, step) {
    validate(preset, N, "ties-up", step);
    if (step > 15) return null;
    let numerators = initialProfile(preset, N);
    let denom = 1;
    for (let s = 0; s < step; s++) {
      const next = new Array(N + 1).fill(0);
      for (let j = 1; j < N; j++) {
        next[j] = numerators[j - 1] + 2 * numerators[j] + numerators[j + 1];
      }
      numerators = next;
      denom *= 4;
    }
    return {numerators, denom};
  }

  function fourierEvaluator(preset, N, step) {
    const t = step / (4 * N * N);
    if (preset === "spikes") {
      const pi = Math.PI;
      const a1 = Math.exp(-(pi * pi) * t) / Math.SQRT2;
      const a3 = Math.exp(-9 * (pi * pi) * t) / Math.SQRT2;
      return x => (x <= 0 || x >= 1) ? 0 : a1 * Math.sin(pi * x) + a3 * Math.sin(3 * pi * x);
    }
    if (step === 0) {
      return x => (x <= 0 || x >= 1) ? 0 : N * N * x * (1 - x);
    }
    const modes = [];
    const scale = 8 * N * N;
    for (let k = 1; k <= FOURIER_MAX_K; k += 2) {
      const kp = k * Math.PI;
      const amp = (scale / (kp * kp * kp)) * Math.exp(-(kp * kp) * t);
      if (amp < FOURIER_TOL) break;
      modes.push([kp, amp]);
    }
    return x => {
      if (x <= 0 || x >= 1) return 0;
      let sum = 0;
      for (let i = 0; i < modes.length; i++) sum += modes[i][1] * Math.sin(modes[i][0] * x);
      return sum;
    };
  }

  // Continuous 1D Dirichlet heat PDE (u_t = u_xx, alpha = 1 on x in [0,1]) at t = m/(4N^2).
  // Spikes: u(x,0) = (sin(pi x) + sin(3 pi x)) / sqrt(2). Parabola: u(x,0) = N^2 x(1-x).
  function continuousAt(preset, N, step, x) {
    validatePresetAndN(preset, N);
    validateStep(step);
    if (typeof x !== "number" || !Number.isFinite(x)) throw new RangeError("x must be a finite number");
    if (x <= 0 || x >= 1) return 0;
    return fourierEvaluator(preset, N, step)(x);
  }

  function continuousSamples(preset, N, step, samples) {
    validatePresetAndN(preset, N);
    validateStep(step);
    if (!Number.isInteger(samples) || samples < 1) throw new RangeError("samples must be a positive integer");
    const evalAt = fourierEvaluator(preset, N, step);
    const pts = new Array(samples + 1);
    for (let i = 0; i <= samples; i++) {
      const x = i / samples;
      pts[i] = [x, evalAt(x)];
    }
    return pts;
  }

  function validateSharedArray(arr, expectedLen, label) {
    if (!Array.isArray(arr) || arr.length !== expectedLen) {
      throw new RangeError("Shared " + label + " must be an array of " + expectedLen + " finite numbers");
    }
    for (let i = 0; i < expectedLen; i += 1) {
      if (!(i in arr) || typeof arr[i] !== "number" || !Number.isFinite(arr[i])) {
        throw new RangeError("Shared " + label + " must be an array of " + expectedLen + " finite numbers");
      }
    }
  }

  function validateShared(shared, preset, N, step) {
    if (shared === undefined) return;
    if (!shared || typeof shared !== "object") {
      throw new RangeError("Shared reference must be an object");
    }
    if (shared.preset !== preset || shared.N !== N || shared.step !== step) {
      throw new RangeError("Shared reference must match preset, N, and step");
    }
    if (shared.exactDiscrete !== undefined) validateSharedArray(shared.exactDiscrete, N + 1, "exactDiscrete");
    if (shared.continuous !== undefined) validateSharedArray(shared.continuous, N + 1, "continuous");
  }

  function simulate(preset, N, rule, step, shared) {
    validate(preset, N, rule, step);
    validateShared(shared, preset, N, step);
    const u0 = initialProfile(preset, N);
    let quant = u0.slice();
    let exact = shared?.exactDiscrete ? shared.exactDiscrete.slice() : u0.slice();
    const computeExact = !shared?.exactDiscrete;
    let maxStepErrUlp = 0;
    let lastStepErrUlp = 0;
    for (let s = 0; s < step; s++) {
      const res = stepQuantized(quant, rule);
      quant = res.next;
      lastStepErrUlp = res.stepErr;
      if (res.stepErr > maxStepErrUlp) maxStepErrUlp = res.stepErr;
      if (computeExact) exact = stepExact(exact);
    }
    const probe = stepQuantized(quant, rule);
    let continuous;
    if (shared?.continuous) {
      continuous = shared.continuous.slice();
    } else if (step === 0) {
      continuous = u0.slice();
    } else {
      const evalAt = fourierEvaluator(preset, N, step);
      continuous = Array.from({length: N + 1}, (_, j) => (j === 0 || j === N ? 0 : evalAt(j / N)));
    }
    const sumOf = arr => arr.reduce((a, b) => a + b, 0);
    const sqSumOf = arr => arr.reduce((a, b) => a + b * b, 0);
    const sum0 = sumOf(u0), sqSum0 = sqSumOf(u0);
    const sum = sumOf(quant), sqSum = sqSumOf(quant);
    const exactSum = sumOf(exact), exactSqSum = sqSumOf(exact);
    let maxVal = 0, maxVal0 = 0, maxCumErrUlp = 0, maxDiscContDiff = 0;
    for (let j = 0; j <= N; j++) {
      if (quant[j] > maxVal) maxVal = quant[j];
      if (u0[j] > maxVal0) maxVal0 = u0[j];
      const d = Math.abs(quant[j] - exact[j]);
      if (d > maxCumErrUlp) maxCumErrUlp = d;
      const dc = Math.abs(exact[j] - continuous[j]);
      if (dc > maxDiscContDiff) maxDiscContDiff = dc;
    }
    const ruleStepBoundUlp = rule === "floor" ? 0.75 : 0.5;
    const boundUlp = ruleStepBoundUlp * step;
    const nearestRefBoundUlp = 0.5 * step;
    return {
      preset, N, rule, step,
      t: step / (4 * N * N),
      profile: {quantized: quant, exactDiscrete: exact, continuous},
      sum, sum0,
      sumDeltaPct: (100 * (sum - sum0)) / sum0,
      exactSum,
      sqSum, sqSum0,
      sqSumDeltaPct: (100 * (sqSum - sqSum0)) / sqSum0,
      exactSqSum,
      maxVal, maxVal0,
      lastStepErrUlp,
      maxStepErrUlp,
      maxCumErrUlp,
      maxDiscContDiff,
      ruleStepBoundUlp,
      boundUlp,
      nearestRefBoundUlp,
      frozen: !probe.changed && maxVal > 0,
      decayedToZero: maxVal === 0,
      halfUlpHolds: maxStepErrUlp <= 0.5
    };
  }

  // For the frozen parabola, e_m = p - A^m p. Recurrence on 2*4^m*e_m
  // avoids subtracting two binary64 numbers that can compare equal.
  function parabolaGap(N, step) {
    validatePresetAndN("parabola", N);
    if (!Number.isInteger(step) || step < 0 || step > MAX_EVEN_U16_N / 2 + 1) {
      throw new RangeError("Gap step must be in [0, 256]");
    }
    let err = Array(N + 1).fill(0n);
    let scale = 1n;
    for (let m = 1; m <= step; m++) {
      scale *= 4n;
      const next = Array(N + 1).fill(0n);
      for (let j = 1; j < N; j++) {
        next[j] = err[j-1] + 2n * err[j] + err[j+1] + scale;
      }
      err = next;
    }
    const peak = err.reduce((a, b) => a > b ? a : b);
    let numerator = BigInt(step) * scale - peak;
    let denominator = 2n * scale;
    while (denominator > 1n && numerator % 2n === 0n) {
      numerator /= 2n;
      denominator /= 2n;
    }
    return {numerator: String(numerator), denominator: String(denominator)};
  }

  function parseHash(hash) {
    const match = /^#h1\/(spikes|parabola)\/(\d+)\/(ties-up|floor|half-to-even)\/(\d+)$/.exec(hash || "");
    if (!match) return null;
    const preset = match[1];
    const N = Number(match[2]);
    const rule = match[3];
    const step = Number(match[4]);
    if (!GRID_SIZES.includes(N) || (preset === "spikes" && N !== 4) || step > UI_MAX_STEP) return null;
    return {preset, N, rule, step};
  }

  function formatHash({preset, N, rule, step}) {
    return "#h1/" + preset + "/" + N + "/" + rule + "/" + step;
  }

  const api = {
    PRESETS, RULES, GRID_SIZES, UI_MAX_STEP, MAX_EVEN_U16_N,
    initialProfile, roundQuarter, continuousAt, continuousSamples, exactRational, parabolaGap, simulate, parseHash, formatHash
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.OSLHeatDissipation = api;
})();
