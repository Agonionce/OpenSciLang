// Exact arithmetic and physical models for the Newton Cooling & Fake-Ambient
// Confounding experiment (Featured Task #27, cooling-attack).
// Zero external dependencies; matches kernel/cooling/src/lib.rt contracts.
(function () {
  "use strict";

  const U16_MAX = 65535;
  const MAX_RK4_STEPS = 2_000_000;
  const F64_BUF = new ArrayBuffer(8);
  const F64_VIEW = new DataView(F64_BUF);

  const IRON_PARAMS = Object.freeze({
    T0_C: 1000,
    Ta_C: 10,
    kelvinOffset: 273.15,
    h: 10,
    emissivity: 0.8,
    sigma: 5.67e-8,
    rho: 7870,
    c: 450,
    volumeOverArea: 0.005,
    dt: 0.01,
    times: Object.freeze([0, 200, 400, 600])
  });

  const PLANE_WALL_MODEL = Object.freeze({
    biotNumber: 2,
    eigencondition: "lambda_n * tan(lambda_n) = Bi = 2",
    pde: "d(theta)/d(Fo) = d^2(theta)/d(x*)^2 on x* in [0, 1]",
    initialCondition: "theta(x*, 0) = 1",
    boundaryConditions: Object.freeze({
      center: "d(theta)/d(x*)|_{x*=0} = 0 (insulated symmetry plane)",
      surface: "-d(theta)/d(x*)|_{x*=1} = Bi * theta(1, Fo) (convective surface)"
    }),
    seriesFormula: "theta(x*, Fo) = sum_{n=1}^{30} [4*sin(lambda_n) / (2*lambda_n + sin(2*lambda_n))] * exp(-lambda_n^2 * Fo) * cos(lambda_n * x*)",
    seriesTerms: 30,
    scaleFactor: 10000,
    rounding: "nearest integer"
  });

  function assertFiniteNumber(value, label) {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new RangeError("Expected finite number for " + label);
    }
  }

  function assertDenseFiniteArray(values, minLength, label) {
    if (!Array.isArray(values) || values.length < minLength) {
      throw new RangeError("Expected array of at least " + minLength + " numbers for " + label);
    }
    for (let i = 0; i < values.length; i++) {
      if (!Object.prototype.hasOwnProperty.call(values, i)) {
        throw new RangeError("Sparse array hole at index " + i + " in " + label);
      }
      assertFiniteNumber(values[i], label + "[" + i + "]");
    }
  }

  function gcdBigInt(a, b) {
    if (typeof a !== "bigint" || typeof b !== "bigint") {
      throw new TypeError("gcdBigInt requires BigInt arguments");
    }
    let x = a < 0n ? -a : a;
    let y = b < 0n ? -b : b;
    while (y !== 0n) {
      const r = x % y;
      x = y;
      y = r;
    }
    return x;
  }

  function bigIntBitLength(x) {
    const a = x < 0n ? -x : x;
    return a === 0n ? 0 : a.toString(2).length;
  }

  // Convert a BigInt fraction n / d (with d !== 0n) to a correctly rounded IEEE-754
  // binary64 double without intermediate overflow even when |n| or |d| exceeds 2^1024.
  function bigIntRatioToNumber(n, d) {
    if (d < 0n) {
      n = -n;
      d = -d;
    }
    if (n === 0n) return 0;
    const neg = n < 0n;
    const absN = neg ? -n : n;
    const nb = bigIntBitLength(absN);
    const db = bigIntBitLength(d);
    if (nb <= 53 && db <= 53) {
      return Number(n) / Number(d);
    }
    let exp = nb - db;
    if (exp >= 0) {
      if (absN < (d << BigInt(exp))) exp -= 1;
    } else if ((absN << BigInt(-exp)) < d) {
      exp -= 1;
    }
    if (exp > 1023) return neg ? -Infinity : Infinity;
    if (exp < -1075) return 0;
    const shift = exp >= -1022 ? 52 - exp : 1074;
    const num = shift >= 0 ? (absN << BigInt(shift)) : absN;
    const den = shift >= 0 ? d : (d << BigInt(-shift));
    let q = num / den;
    const rem = num % den;
    const cmp = (rem << 1n) - den;
    if (cmp > 0n || (cmp === 0n && (q & 1n) === 1n)) {
      q += 1n;
    }
    if (q === 0n) return 0;
    const s1 = Math.trunc(shift / 2);
    const s2 = shift - s1;
    const val = (Number(q) * (2 ** -s1)) * (2 ** -s2);
    return neg ? -val : val;
  }

  function makeRat(num, den) {
    if (typeof num !== "bigint" || typeof den !== "bigint") {
      throw new TypeError("Rational numerator and denominator must be BigInt");
    }
    if (den === 0n) throw new RangeError("Rational denominator cannot be zero");
    let n = num;
    let d = den;
    if (d < 0n) {
      n = -n;
      d = -d;
    }
    const g = gcdBigInt(n, d);
    n /= g;
    d /= g;
    return Object.freeze({
      num: n,
      den: d,
      numStr: n.toString(),
      denStr: d.toString(),
      value: bigIntRatioToNumber(n, d),
      text: d === 1n ? n.toString() : n.toString() + "/" + d.toString()
    });
  }

  function ratToJson(r) {
    return r ? {num: r.numStr, den: r.denStr, text: r.text} : null;
  }

  function addRat(a, b) {
    return makeRat(a.num * b.den + b.num * a.den, a.den * b.den);
  }

  function subRat(a, b) {
    return makeRat(a.num * b.den - b.num * a.den, a.den * b.den);
  }

  function negRat(a) {
    return makeRat(-a.num, a.den);
  }

  function divRat(a, b) {
    if (b.num === 0n) throw new RangeError("Rational division by zero");
    return makeRat(a.num * b.den, a.den * b.num);
  }

  function isSafeInt(x) {
    return typeof x === "number" && Number.isSafeInteger(x);
  }

  // Exact IEEE-754 binary64 bit extraction into dyadic form mantissa * 2^exp2.
  // Every finite JS Number is an exact dyadic rational; note that decimal literals
  // such as 0.3 or 0.1 are rounded to their nearest binary64 dyadic value by JS
  // before reaching this function.
  function float64ToDyadic(x) {
    assertFiniteNumber(x, "x");
    if (x === 0) return {mantissa: 0n, exp2: 0};
    F64_VIEW.setFloat64(0, x, false);
    const bits = F64_VIEW.getBigUint64(0, false);
    const sign = (bits >> 63n) !== 0n ? -1n : 1n;
    const rawExp = Number((bits >> 52n) & 0x7ffn);
    const frac = bits & 0xfffffffffffffn;
    let mantissa;
    let exp2;
    if (rawExp === 0) {
      mantissa = sign * frac;
      exp2 = -1074;
    } else {
      mantissa = sign * ((1n << 52n) | frac);
      exp2 = rawExp - 1075;
    }
    while ((mantissa & 1n) === 0n) {
      mantissa >>= 1n;
      exp2 += 1;
    }
    return {mantissa, exp2};
  }

  function dyadicToRat(mantissa, exp2) {
    if (mantissa === 0n) return makeRat(0n, 1n);
    if (exp2 >= 0) return makeRat(mantissa << BigInt(exp2), 1n);
    return makeRat(mantissa, 1n << BigInt(-exp2));
  }

  function float64ToRat(x) {
    const {mantissa, exp2} = float64ToDyadic(x);
    return dyadicToRat(mantissa, exp2);
  }

  // Scale a list of finite binary64 numbers to exact BigInts sharing 2^minExp.
  function scaleDyadicToBigInts(values) {
    const dyadics = values.map(float64ToDyadic);
    let minExp = 0;
    let hasNonZero = false;
    for (const d of dyadics) {
      if (d.mantissa !== 0n) {
        if (!hasNonZero || d.exp2 < minExp) {
          minExp = d.exp2;
          hasNonZero = true;
        }
      }
    }
    const scaled = dyadics.map(d =>
      d.mantissa === 0n ? 0n : (d.mantissa << BigInt(d.exp2 - minExp))
    );
    return {scaled, exp2: minExp};
  }

  function parseToleranceOption(options) {
    if (!options || typeof options !== "object") return {tol: 0, hasExplicitTol: false};
    const rawTol = options.tolerance !== undefined ? options.tolerance : options.tol;
    if (rawTol === undefined) return {tol: 0, hasExplicitTol: false};
    assertFiniteNumber(rawTol, "tol");
    if (rawTol < 0) throw new RangeError("tol must be nonnegative");
    return {tol: rawTol, hasExplicitTol: true};
  }

  // Fourth-order Runge-Kutta (RK4) integration of the 1 cm radiative+convective iron slab ODE:
  // dT/dt = -(A/(m*c)) * [h*(T - Ta) + eps*sigma*(T^4 - Ta^4)]
  // Enforces a bounded step budget (MAX_RK4_STEPS) before iterating and rejects coarse
  // unstable steps whose intermediate stages or end state violate passive-cooling positivity
  // (T_stage < Ta, T_abs <= 0, or non-monotonic heating T_next > T_prev).
  function solveIronSlabRK4(times = IRON_PARAMS.times, dt = IRON_PARAMS.dt) {
    assertDenseFiniteArray(times, 1, "times");
    assertFiniteNumber(dt, "dt");
    if (dt <= 0) throw new RangeError("dt must be positive");
    for (let i = 0; i < times.length; i++) {
      if (times[i] < 0) throw new RangeError("times must be nonnegative");
      if (i > 0 && times[i] <= times[i - 1]) {
        throw new RangeError("times must be strictly increasing");
      }
    }

    // Validate step counts across all intervals BEFORE any iteration begins
    let plannedSteps = 0;
    let prevTime = 0;
    const intervalPlans = [];
    for (let i = 0; i < times.length; i++) {
      const target = times[i];
      const span = target - prevTime;
      if (span > 0) {
        const rawSteps = span / dt;
        if (!Number.isFinite(rawSteps) || rawSteps > MAX_RK4_STEPS) {
          throw new RangeError(
            "RK4 step count exceeds safe limit (" + MAX_RK4_STEPS + "); use a larger dt"
          );
        }
        let fullSteps = Math.floor(rawSteps);
        while (fullSteps > 0 && fullSteps * dt > span) fullSteps--;
        const rem = span - fullSteps * dt;
        const hasRem = fullSteps === 0 || rem > 1e-14 * span;
        plannedSteps += fullSteps + (hasRem ? 1 : 0);
        if (!Number.isFinite(plannedSteps) || plannedSteps > MAX_RK4_STEPS) {
          throw new RangeError(
            "RK4 total step count exceeds safe limit (" + MAX_RK4_STEPS + "); use a larger dt"
          );
        }
        intervalPlans.push({target, fullSteps, rem, hasRem});
        prevTime = target;
      } else {
        intervalPlans.push({target, fullSteps: 0, rem: 0, hasRem: false});
      }
    }

    const Ta = IRON_PARAMS.Ta_C + IRON_PARAMS.kelvinOffset;
    const mcA = IRON_PARAMS.rho * IRON_PARAMS.c * IRON_PARAMS.volumeOverArea;
    const f = T => -(IRON_PARAMS.h * (T - Ta) +
      IRON_PARAMS.emissivity * IRON_PARAMS.sigma * (T ** 4 - Ta ** 4)) / mcA;
    function assertPhysicalTemp(Tstage, prevT, checkMonotone) {
      if (!Number.isFinite(Tstage) || Tstage <= 0 || Tstage < Ta) {
        throw new RangeError(
          "RK4 step size dt violates passive-cooling physical domain (temperature dropped below ambient Ta or became non-finite); use a smaller dt"
        );
      }
      if (checkMonotone && Tstage > prevT) {
        throw new RangeError(
          "RK4 step size dt is numerically unstable (non-monotonic temperature rise during passive cooling); use a smaller dt"
        );
      }
    }
    function rk4Step(Tval, h) {
      const k1 = f(Tval);
      const T2 = Tval + 0.5 * h * k1;
      assertPhysicalTemp(T2, Tval, false);
      const k2 = f(T2);
      const T3 = Tval + 0.5 * h * k2;
      assertPhysicalTemp(T3, Tval, false);
      const k3 = f(T3);
      const T4 = Tval + h * k3;
      assertPhysicalTemp(T4, Tval, false);
      const k4 = f(T4);
      const Tnext = Tval + (h / 6) * (k1 + 2 * k2 + 2 * k3 + k4);
      assertPhysicalTemp(Tnext, Tval, true);
      return Tnext;
    }
    let T = IRON_PARAMS.T0_C + IRON_PARAMS.kelvinOffset;
    const out = [];
    for (let i = 0; i < intervalPlans.length; i++) {
      const {fullSteps, rem, hasRem} = intervalPlans[i];
      for (let step = 0; step < fullSteps; step++) {
        T = rk4Step(T, dt);
      }
      if (hasRem) {
        T = rk4Step(T, rem);
      }
      out.push(T - Ta);
    }
    return Object.freeze(out);
  }

  const IRON_RK4_UNROUNDED = solveIronSlabRK4();

  function absBigInt(x) {
    return x < 0n ? -x : x;
  }

  // Scale-invariant classification on exact BigInt scaled coordinates (s0, s1, s2).
  // Because any positive common scale factor cancels out of both sign comparisons
  // and the relative discrepancy |s1^2 - s0*s2| / max(|s1^2|, |s0*s2|), both exact
  // and approximate verdicts are invariant across every finite binary64 scale
  // (including 2**600 and 2**-600 where Number products overflow or underflow).
  function classifyScaledBigInts(s0, s1, s2, tol, hasExplicitTol) {
    const ordered = s2 < s1 && s1 < s0;
    const orderedPositive = s2 > 0n && ordered;
    const l = s1 * s1;
    const r = s0 * s2;
    const diff = r - l;
    const absDiff = absBigInt(diff);
    const absL = absBigInt(l);
    const absR = absBigInt(r);
    const scaleBig = absL >= absR ? absL : absR;
    const relGap = scaleBig === 0n ? 0 : bigIntRatioToNumber(absDiff, scaleBig);
    const relTol = hasExplicitTol ? tol : 1e-12;

    const linDiff = s0 + s2 - 2n * s1;
    const absLinDiff = absBigInt(linDiff);
    const linScaleA = absBigInt(s0) + absBigInt(s2);
    const linScaleB = 2n * absBigInt(s1);
    const linScale = linScaleA >= linScaleB ? linScaleA : linScaleB;
    const linRelGap = linScale === 0n ? 0 : bigIntRatioToNumber(absLinDiff, linScale);
    const isLinear = ordered && (tol === 0 ? linDiff === 0n : linRelGap <= tol);

    let exactVerdict = "Invalid";
    if (orderedPositive) {
      if (diff === 0n) exactVerdict = "Geometric";
      else if (diff > 0n) exactVerdict = "Radiative";
      else exactVerdict = "SubGeometric";
    }

    let approxVerdict = "Invalid";
    if (orderedPositive) {
      if (diff === 0n || relGap <= relTol) approxVerdict = "Geometric";
      else if (diff > 0n) approxVerdict = "Radiative";
      else approxVerdict = "SubGeometric";
    }

    const verdict = hasExplicitTol && tol > 0 ? approxVerdict : exactVerdict;
    return {
      ordered,
      orderedPositive,
      isLinear,
      l,
      r,
      diff,
      relGap,
      exactVerdict,
      approxVerdict,
      verdict
    };
  }

  // Exact 3-sample kernel classifier mirroring kernel/cooling/src/lib.rt:
  //   Geometric:    0 < d2 < d1 < d0 and d1^2 == d0 * d2
  //   Radiative:    0 < d2 < d1 < d0 and d1^2 <  d0 * d2  (d1/d0 < d2/d1)
  //   SubGeometric: 0 < d2 < d1 < d0 and d0 * d2 < d1^2   (d2/d1 < d1/d0)
  //   Invalid:      domain guard violated (non-positive or non-strictly-decreasing)
  // Evaluates EVERY finite IEEE-754 binary64 triple via exact dyadic BigInt arithmetic
  // (m * 2^e), so `exactVerdict` and default `verdict` (tol = 0) suffer zero intermediate
  // floating-point rounding. Pass `{tol}` or `{tolerance}` for scale-invariant relative
  // approximate classification.
  function classifyTriple(d0, d1, d2, options = {}) {
    assertFiniteNumber(d0, "d0");
    assertFiniteNumber(d1, "d1");
    assertFiniteNumber(d2, "d2");
    const {tol, hasExplicitTol} = parseToleranceOption(options);

    const allInt = isSafeInt(d0) && isSafeInt(d1) && isSafeInt(d2);
    const {scaled: [m0, m1, m2], exp2} = scaleDyadicToBigInts([d0, d1, d2]);
    const u16Valid = allInt && d0 >= 0 && d1 >= 0 && d2 >= 0 &&
      d0 <= U16_MAX && d1 <= U16_MAX && d2 <= U16_MAX;

    const {
      ordered, orderedPositive, isLinear, l, r, diff, relGap,
      exactVerdict, approxVerdict, verdict
    } = classifyScaledBigInts(m0, m1, m2, tol, hasExplicitTol);
    const lhsRat = dyadicToRat(l, 2 * exp2);
    const rhsRat = dyadicToRat(r, 2 * exp2);
    const marginRat = dyadicToRat(diff, 2 * exp2);

    let exactBigInt = null;
    if (allInt) {
      const b0 = BigInt(d0), b1 = BigInt(d1), b2 = BigInt(d2);
      const bl = b1 * b1;
      const br = b0 * b2;
      exactBigInt = Object.freeze({
        lhs: bl,
        rhs: br,
        margin: br - bl
      });
    }

    return Object.freeze({
      verdict,
      exactVerdict,
      approxVerdict,
      ordered,
      orderedPositive,
      isLinear,
      u16Valid,
      exactInteger: allInt,
      lhs: lhsRat.value,
      rhs: rhsRat.value,
      margin: marginRat.value,
      relGap,
      lhsRat,
      rhsRat,
      marginRat,
      exactBigInt,
      q01: m0 !== 0n ? bigIntRatioToNumber(m1, m0) : null,
      q12: m1 !== 0n ? bigIntRatioToNumber(m2, m1) : null
    });
  }

  // Classify (d0 - shift, d1 - shift, d2 - shift) using exact rational / dyadic BigInt
  // arithmetic so subtracting `shift` from each sample never loses precision near s*.
  function classifyShiftedTriple(d0, d1, d2, shift, options = {}) {
    assertFiniteNumber(d0, "d0");
    assertFiniteNumber(d1, "d1");
    assertFiniteNumber(d2, "d2");
    assertFiniteNumber(shift, "shift");
    const {tol, hasExplicitTol} = parseToleranceOption(options);

    // When shift is exact rational matching s* (passed via options.exactShiftRat),
    // evaluate exact rational arithmetic (works for both integer and dyadic float samples).
    if (options && options.exactShiftRat) {
      const exactShiftRat = makeRat(options.exactShiftRat.num, options.exactShiftRat.den);
      const {num: p, den: q} = exactShiftRat;
      const {scaled: [m0, m1, m2], exp2} = scaleDyadicToBigInts([d0, d1, d2]);
      const pScaled = exp2 >= 0 ? p : (p << BigInt(-exp2));
      const dScale = exp2 >= 0 ? (1n << BigInt(exp2)) : 1n;
      const denFactor = exp2 >= 0 ? q : (q << BigInt(-exp2));
      const sd0 = q * m0 * dScale - pScaled;
      const sd1 = q * m1 * dScale - pScaled;
      const sd2 = q * m2 * dScale - pScaled;
      const {
        ordered, orderedPositive, isLinear, l, r, diff, relGap,
        exactVerdict, approxVerdict, verdict
      } = classifyScaledBigInts(sd0, sd1, sd2, tol, hasExplicitTol);
      const denSq = denFactor * denFactor;
      const lhsRat = makeRat(l, denSq);
      const rhsRat = makeRat(r, denSq);
      const marginRat = makeRat(diff, denSq);
      const shiftedRat = Object.freeze([
        makeRat(sd0, denFactor),
        makeRat(sd1, denFactor),
        makeRat(sd2, denFactor)
      ]);
      const [r0, r1, r2] = shiftedRat;
      const exactInteger = r0.den === 1n && r1.den === 1n && r2.den === 1n;
      const u16MaxBig = BigInt(U16_MAX);
      const u16Valid = exactInteger &&
        r0.num >= 0n && r0.num <= u16MaxBig &&
        r1.num >= 0n && r1.num <= u16MaxBig &&
        r2.num >= 0n && r2.num <= u16MaxBig;
      const exactBigInt = exactInteger ? Object.freeze({
        lhs: r1.num * r1.num,
        rhs: r0.num * r2.num,
        margin: r0.num * r2.num - r1.num * r1.num
      }) : null;
      const allIntRescaled = isSafeInt(d0) && isSafeInt(d1) && isSafeInt(d2);
      return Object.freeze({
        verdict,
        exactVerdict,
        approxVerdict,
        ordered,
        orderedPositive,
        isLinear,
        u16Valid,
        exactInteger,
        shifted: Object.freeze(shiftedRat.map(v => v.value)),
        shiftedRat,
        rescaledIntTriple: allIntRescaled
          ? Object.freeze([q * BigInt(d0) - p, q * BigInt(d1) - p, q * BigInt(d2) - p])
          : null,
        lhs: lhsRat.value,
        rhs: rhsRat.value,
        margin: marginRat.value,
        relGap,
        lhsRat,
        rhsRat,
        marginRat,
        exactBigInt,
        q01: sd0 !== 0n ? bigIntRatioToNumber(sd1, sd0) : null,
        q12: sd1 !== 0n ? bigIntRatioToNumber(sd2, sd1) : null
      });
    }

    // Exact dyadic BigInt subtraction (d_i - shift) for arbitrary finite binary64 inputs
    const {scaled: [m0, m1, m2, ms], exp2} = scaleDyadicToBigInts([d0, d1, d2, shift]);
    const sd0 = m0 - ms;
    const sd1 = m1 - ms;
    const sd2 = m2 - ms;
    const shiftedRat = Object.freeze([
      dyadicToRat(sd0, exp2),
      dyadicToRat(sd1, exp2),
      dyadicToRat(sd2, exp2)
    ]);
    const {
      ordered, orderedPositive, isLinear, l, r, diff, relGap,
      exactVerdict, approxVerdict, verdict
    } = classifyScaledBigInts(sd0, sd1, sd2, tol, hasExplicitTol);
    const lhsRat = dyadicToRat(l, 2 * exp2);
    const rhsRat = dyadicToRat(r, 2 * exp2);
    const marginRat = dyadicToRat(diff, 2 * exp2);
    const allInt = isSafeInt(d0) && isSafeInt(d1) && isSafeInt(d2) && isSafeInt(shift);
    const [r0, r1, r2] = shiftedRat;
    const exactInteger = allInt || (r0.den === 1n && r1.den === 1n && r2.den === 1n);
    let exactBigInt = null;
    let u16Valid = false;
    if (exactInteger) {
      const bs0 = allInt ? BigInt(d0) - BigInt(shift) : r0.num;
      const bs1 = allInt ? BigInt(d1) - BigInt(shift) : r1.num;
      const bs2 = allInt ? BigInt(d2) - BigInt(shift) : r2.num;
      const bl = bs1 * bs1;
      const br = bs0 * bs2;
      exactBigInt = Object.freeze({
        lhs: bl,
        rhs: br,
        margin: br - bl
      });
      const u16MaxBig = BigInt(U16_MAX);
      u16Valid = bs0 >= 0n && bs1 >= 0n && bs2 >= 0n &&
        bs0 <= u16MaxBig && bs1 <= u16MaxBig && bs2 <= u16MaxBig;
    }

    return Object.freeze({
      verdict,
      exactVerdict,
      approxVerdict,
      ordered,
      orderedPositive,
      isLinear,
      u16Valid,
      exactInteger,
      shifted: Object.freeze(shiftedRat.map(v => v.value)),
      shiftedRat,
      lhs: lhsRat.value,
      rhs: rhsRat.value,
      margin: marginRat.value,
      relGap,
      lhsRat,
      rhsRat,
      marginRat,
      exactBigInt,
      q01: sd0 !== 0n ? bigIntRatioToNumber(sd1, sd0) : null,
      q12: sd1 !== 0n ? bigIntRatioToNumber(sd2, sd1) : null
    });
  }

  // Inverse Fake-Ambient Theorem:
  // For any strictly decreasing positive triple (d0, d1, d2):
  //   N = d0*d2 - d1^2,  D = d0 + d2 - 2*d1
  //   s* = N / D,        r* = (d1 - d2) / (d0 - d1)
  // Whenever (d0, d1, d2) is Radiative (N > 0), AM-GM guarantees D > 0 and
  //   0 < s* < d2,  0 < r* < 1,  and (d0 - s*, d1 - s*, d2 - s*) is EXACTLY Geometric!
  //
  // Precision contract:
  // - All finite IEEE-754 binary64 inputs are evaluated at their EXACT dyadic rational
  //   values m * 2^e via BigInt bit extraction (no intermediate float rounding in N, D,
  //   or D === 0 checks).
  // - Safe-integer triples additionally expose reduced exact rational `sStarRat`,
  //   `rStarRat`, `rescaleFactor`, and `rescaledTriple`. Non-integer JS Numbers leave
  //   `sStarRat = null` because a binary64 float (such as Math.sqrt(5) or 0.3) may be a
  //   rounded approximation to an irrational or non-dyadic decimal real: e.g., JS 0.3 is
  //   NOT exact 3/10, so binary64 (0.4, 0.3, 0.2) has exact dyadic D = 2^-54 != 0 rather
  //   than decimal 0, whereas exact dyadic collinear triples such as (0.5, 0.375, 0.25)
  //   have D = 0 and return `exists: false`.
  function inverseFakeAmbient(d0, d1, d2) {
    assertFiniteNumber(d0, "d0");
    assertFiniteNumber(d1, "d1");
    assertFiniteNumber(d2, "d2");
    const base = classifyTriple(d0, d1, d2);
    if (!base.orderedPositive) {
      return Object.freeze({
        valid: false,
        exists: false,
        inPositiveDomain: false,
        baseVerdict: base.verdict,
        sStar: null,
        rStar: null,
        sStarRat: null,
        rStarRat: null,
        rescaleFactor: null,
        rescaledTriple: null,
        fitsU16: false
      });
    }

    const allInt = isSafeInt(d0) && isSafeInt(d1) && isSafeInt(d2);
    if (allInt) {
      const b0 = BigInt(d0), b1 = BigInt(d1), b2 = BigInt(d2);
      const N = b0 * b2 - b1 * b1;
      const D = b0 + b2 - 2n * b1;
      if (D === 0n) {
        return Object.freeze({
          valid: true,
          exists: false,
          inPositiveDomain: false,
          baseVerdict: base.verdict,
          sStar: null,
          rStar: null,
          sStarRat: null,
          rStarRat: null,
          rescaleFactor: null,
          rescaledTriple: null,
          fitsU16: false
        });
      }
      const sStarRat = makeRat(N, D);
      const rStarRat = makeRat(b1 - b2, b0 - b1);
      const amplitudeRat = subRat(makeRat(b0, 1n), sStarRat);
      const k = sStarRat.den;
      const t0 = k * b0 - sStarRat.num;
      const t1 = k * b1 - sStarRat.num;
      const t2 = k * b2 - sStarRat.num;
      const inPositiveDomain = sStarRat.num >= 0n && t2 > 0n && t2 < t1 && t1 < t0;
      const fitsU16 = inPositiveDomain && t0 <= BigInt(U16_MAX);
      const rescaledTriple = inPositiveDomain
        ? Object.freeze([t0, t1, t2])
        : null;
      const rescaledNumbers = inPositiveDomain && t0 <= BigInt(Number.MAX_SAFE_INTEGER)
        ? Object.freeze([Number(t0), Number(t1), Number(t2)])
        : null;
      return Object.freeze({
        valid: true,
        exists: true,
        inPositiveDomain,
        baseVerdict: base.verdict,
        sStar: sStarRat.value,
        rStar: rStarRat.value,
        sStarRat,
        rStarRat,
        rescaleFactor: k,
        rescaleFactorNumber: k <= BigInt(Number.MAX_SAFE_INTEGER) ? Number(k) : null,
        rescaledTriple,
        rescaledNumbers,
        fitsU16,
        shiftedAmplitude: bigIntRatioToNumber(amplitudeRat.num, amplitudeRat.den)
      });
    }

    // Exact dyadic BigInt evaluation for non-integer finite binary64 triples
    const {scaled: [m0, m1, m2], exp2} = scaleDyadicToBigInts([d0, d1, d2]);
    const N = m0 * m2 - m1 * m1;
    const D = m0 + m2 - 2n * m1;
    if (D === 0n) {
      return Object.freeze({
        valid: true,
        exists: false,
        inPositiveDomain: false,
        baseVerdict: base.verdict,
        sStar: null,
        rStar: null,
        sStarRat: null,
        rStarRat: null,
        rescaleFactor: null,
        rescaledTriple: null,
        fitsU16: false
      });
    }
    const sDyadRat = exp2 >= 0
      ? makeRat(N << BigInt(exp2), D)
      : makeRat(N, D << BigInt(-exp2));
    const rDyadRat = makeRat(m1 - m2, m0 - m1);
    const d0Rat = dyadicToRat(m0, exp2);
    const d2Rat = dyadicToRat(m2, exp2);
    const amplitudeRat = subRat(d0Rat, sDyadRat);
    const inPositiveDomain =
      sDyadRat.num >= 0n &&
      sDyadRat.num * d2Rat.den < d2Rat.num * sDyadRat.den &&
      rDyadRat.num > 0n &&
      rDyadRat.num < rDyadRat.den;
    const sStar = sDyadRat.value;
    const rStar = rDyadRat.value;
    return Object.freeze({
      valid: true,
      exists: true,
      inPositiveDomain,
      baseVerdict: base.verdict,
      sStar,
      rStar,
      sStarRat: null,
      rStarRat: null,
      rescaleFactor: null,
      rescaleFactorNumber: null,
      rescaledTriple: null,
      rescaledNumbers: null,
      fitsU16: false,
      shiftedAmplitude: bigIntRatioToNumber(amplitudeRat.num, amplitudeRat.den)
    });
  }

  // 4-sample shift-invariant drop test:
  // Consecutive differences (d0 - d1, d1 - d2, d2 - d3) cancel ANY constant
  // ambient shift s identically: (d_i - s) - (d_{i+1} - s) == d_i - d_{i+1}.
  // Evaluates EVERY finite IEEE-754 binary64 input as its exact dyadic rational m * 2^e
  // via BigInt scaling so `exactVerdict`, default `verdict` (tol = 0), and `marginRat`
  // are 100% shift-invariant under any exact binary64 translation (e.g. x => x + 0.5).
  // Pass `{tol}` or `{tolerance}` > 0 to request tolerance-based classification, or
  // inspect `approxVerdict` (computed at 1e-12 relative scale when no tol is specified).
  function dropTest(samples, options = {}) {
    assertDenseFiniteArray(samples, 4, "samples");
    if (samples.length !== 4) {
      throw new RangeError("Expected exactly 4 finite numbers for samples, got " + samples.length);
    }
    const [d0, d1, d2, d3] = samples;
    const {tol, hasExplicitTol} = parseToleranceOption(options);

    const {scaled: [m0, m1, m2, m3], exp2} = scaleDyadicToBigInts([d0, d1, d2, d3]);
    const u0 = m0 - m1;
    const u1 = m1 - m2;
    const u2 = m2 - m3;

    const dropsRat = Object.freeze([
      dyadicToRat(u0, exp2),
      dyadicToRat(u1, exp2),
      dyadicToRat(u2, exp2)
    ]);
    const drops = Object.freeze(dropsRat.map(r => r.value));

    const {
      ordered, orderedPositive, isLinear, l: lhsBig, r: rhsBig, diff: marginBig, relGap,
      exactVerdict, approxVerdict, verdict
    } = classifyScaledBigInts(u0, u1, u2, tol, hasExplicitTol);
    const lhsRat = dyadicToRat(lhsBig, 2 * exp2);
    const rhsRat = dyadicToRat(rhsBig, 2 * exp2);
    const marginRat = dyadicToRat(marginBig, 2 * exp2);

    // Derive exactInteger, u16Valid, and exactBigInt from the reduced dropsRat values
    // so dropTest metadata is strictly translation-invariant (e.g. [9,5,3,2] vs [9.5,5.5,3.5,2.5]).
    const [dr0, dr1, dr2] = dropsRat;
    const exactInteger = dr0.den === 1n && dr1.den === 1n && dr2.den === 1n;
    const u16MaxBig = BigInt(U16_MAX);
    const u16Valid = exactInteger &&
      dr0.num >= 0n && dr0.num <= u16MaxBig &&
      dr1.num >= 0n && dr1.num <= u16MaxBig &&
      dr2.num >= 0n && dr2.num <= u16MaxBig;

    let exactBigInt = null;
    if (exactInteger) {
      const bu0 = dr0.num;
      const bu1 = dr1.num;
      const bu2 = dr2.num;
      exactBigInt = Object.freeze({
        lhs: bu1 * bu1,
        rhs: bu0 * bu2,
        margin: bu0 * bu2 - bu1 * bu1
      });
    }

    const classification = Object.freeze({
      verdict,
      exactVerdict,
      approxVerdict,
      ordered,
      orderedPositive,
      isLinear,
      u16Valid,
      exactInteger,
      lhs: lhsRat.value,
      rhs: rhsRat.value,
      margin: marginRat.value,
      relGap,
      lhsRat,
      rhsRat,
      marginRat,
      exactBigInt,
      q01: u0 !== 0n ? bigIntRatioToNumber(u1, u0) : null,
      q12: u1 !== 0n ? bigIntRatioToNumber(u2, u1) : null
    });

    // Separate 3-point shifted-exponential fit availability (strictly from the first three
    // samples: strictly decreasing first two positive drops u0 > u1 > 0, i.e., d0 > d1 > d2
    // with D = u0 - u1 > 0 and 0 < r* = u1/u0 < 1) from full 3-drop triple (u0, u1, u2) validity.
    const initialFitExists = u0 > u1 && u1 > 0n;
    let sStar = null;
    let rStar = null;
    let sStarRat = null;
    let rStarRat = null;
    let predictedD3 = null;
    let gapD3 = null;
    let predictedD3Rat = null;
    let gapD3Rat = null;
    let fittedOffsetNonnegative = false;

    if (initialFitExists) {
      // Exact algebraic identity for the fitted 3-sample shifted geometric curve:
      //   s*          = (d0*d2 - d1^2) / (u0 - u1),   r* = u1 / u0
      //   d3_hat - d3 = (u0 * u2 - u1^2) / u0  (scaled by 2^exp2),
      //   d3_hat      = d3 + (d3_hat - d3) = d2 - u1^2 / u0
      // Works identically for both safe integers and arbitrary binary64 dyadics,
      // independently of u2 / d3, guaranteeing gapD3Rat & gapD3 always match marginRat / u0.
      const D = u0 - u1;
      const N = m0 * m2 - m1 * m1;
      sStarRat = exp2 >= 0
        ? makeRat(N << BigInt(exp2), D)
        : makeRat(N, D << BigInt(-exp2));
      rStarRat = makeRat(u1, u0);
      sStar = sStarRat.value;
      rStar = rStarRat.value;
      fittedOffsetNonnegative = N >= 0n;
      const d3Rat = dyadicToRat(m3, exp2);
      gapD3Rat = exp2 >= 0
        ? makeRat(marginBig << BigInt(exp2), u0)
        : makeRat(marginBig, u0 << BigInt(-exp2));
      predictedD3Rat = addRat(d3Rat, gapD3Rat);
      gapD3 = bigIntRatioToNumber(gapD3Rat.num, gapD3Rat.den);
      predictedD3 = bigIntRatioToNumber(predictedD3Rat.num, predictedD3Rat.den);
    }

    return Object.freeze({
      drops,
      dropsRat,
      verdict,
      exactVerdict,
      approxVerdict,
      marginRat,
      classification,
      initialFitExists,
      sStar,
      rStar,
      sStarRat,
      rStarRat,
      predictedD3,
      actualD3: d3,
      gapD3,
      predictedD3Rat,
      gapD3Rat,
      fittedOffsetNonnegative,
      refutesShiftedExponential: verdict !== "Geometric",
      exactRefutesShiftedExponential: exactVerdict !== "Geometric"
    });
  }

  // Exact BigInt dyadic rational evaluation of f_s(n) = s + (d1 - s)^n / (d0 - s)^(n - 1)
  // for small integer steps n >= 2, preventing catastrophic floating-point cancellation
  // when s + A * r^n cancels near zero.
  function shiftedCurveValueExactIntStep(d0, d1, shift, stepIndex) {
    const {scaled: [m0, m1, ms], exp2} = scaleDyadicToBigInts([d0, d1, shift]);
    const a0 = m0 - ms;
    const a1 = m1 - ms;
    if (a0 <= 0n || a1 <= 0n) return null;
    const n = BigInt(stepIndex);
    const den = a0 ** (n - 1n);
    const num = ms * den + (a1 ** n);
    if (exp2 >= 0) {
      return bigIntRatioToNumber(num << BigInt(exp2), den);
    }
    return bigIntRatioToNumber(num, den << BigInt(-exp2));
  }

  // Evaluate the shifted geometric curve passing through (t0, d0) with ambient
  // shift s and step retention ratio r = (d1 - s) / (d0 - s):
  //   f_s(n) = s + (d0 - s) * r^n
  // Scales by an exact power of 2 when d0 - s or d1 - s would overflow binary64,
  // uses expm1 only when |n * ln(r)| < 0.5 (avoiding cancellation for both large
  // negative shifts and large decay exponents), falls back to log-space when r^n
  // would overflow or underflow subnormally before multiplying by (d0 - s), and
  // uses exact BigInt dyadic rational arithmetic for small integer steps (0..12)
  // whenever floating-point evaluation suffers significant cancellation.
  function shiftedCurveValue(d0, d1, shift, stepIndex) {
    assertFiniteNumber(d0, "d0");
    assertFiniteNumber(d1, "d1");
    assertFiniteNumber(shift, "shift");
    assertFiniteNumber(stepIndex, "stepIndex");
    let scaleBack = 1;
    let d0s = d0;
    let d1s = d1;
    let ss = shift;
    if (!Number.isFinite(d0 - shift) || !Number.isFinite(d1 - shift)) {
      scaleBack = 4;
      d0s = d0 * 0.25;
      d1s = d1 * 0.25;
      ss = shift * 0.25;
    }
    const a0 = d0s - ss;
    const a1 = d1s - ss;
    if (a0 <= 0 || a1 <= 0) return null;
    if (stepIndex === 0) return d0;
    if (stepIndex === 1) return d1;
    const drop = d0s - d1s;
    if (drop === 0) return d0;
    let result;
    const logU = Math.log(Math.abs(drop)) - Math.log(a0);
    const logStepScale = Math.log(Math.max(1, Math.abs(stepIndex)));
    if (logStepScale + logU < -13.815510557964274) {
      const u = logU < -745 ? 0 : Math.sign(drop) * Math.exp(logU);
      const term1 = -stepIndex * drop;
      const term2 = -0.5 * term1 * ((stepIndex - 1) * u);
      const term3 = -(term2 * ((stepIndex - 2) * u)) / 3;
      result = (d0s + term1 + term2 + term3) * scaleBack;
    } else {
      const delta = -drop;
      const logR = Math.abs(delta) < 0.5 * a0
        ? Math.log1p(delta / a0)
        : Math.log(a1) - Math.log(a0);
      const exponent = stepIndex * logR;
      if (Math.abs(exponent) < 0.5) {
        result = (d0s + a0 * Math.expm1(exponent)) * scaleBack;
      } else {
        const expVal = Math.exp(exponent);
        let term;
        if (Number.isFinite(expVal) && expVal >= 2 ** -900 && expVal <= 2 ** 900) {
          term = a0 * expVal;
          if (!Number.isFinite(term) || term === 0) {
            term = Math.exp(Math.log(a0) + exponent);
          }
        } else {
          term = Math.exp(Math.log(a0) + exponent);
        }
        result = (ss + term) * scaleBack;
      }
    }
    if (
      Number.isInteger(stepIndex) &&
      stepIndex >= 2 &&
      stepIndex <= 12 &&
      (
        (result === 0 && shift !== 0) ||
        Math.abs(result) <= 1e-6 * Math.max(Math.abs(shift), Math.abs(d0), Math.abs(d1))
      )
    ) {
      return shiftedCurveValueExactIntStep(d0, d1, shift, stepIndex);
    }
    return result;
  }

  const PRESET_ORDER = Object.freeze([
    "minimal",
    "iron",
    "convection",
    "reservoir",
    "slab-surface",
    "aliasing"
  ]);

  const PRESETS = Object.freeze({
    minimal: Object.freeze({
      id: "minimal",
      samples: Object.freeze([5, 3, 2]),
      times: Object.freeze([0, 1, 2]),
      timeUnit: Object.freeze({en: "step", zh: "步"}),
      valueUnit: Object.freeze({en: "units", zh: "份"}),
      sliderStep: 0.05,
      defaultShift: 0,
      hasRadiation: false,
      mechanism: "dual-witness",
      title: Object.freeze({
        en: "Minimal dual witness (5, 3, 2)",
        zh: "最小整数对偶见证 (5, 3, 2)"
      }),
      shortLabel: Object.freeze({
        en: "Minimal (5, 3, 2)",
        zh: "最小见证 (5,3,2)"
      }),
      summary: Object.freeze({
        en: "Minimal integer-offset Radiative witness: three positive integers satisfy 3² = 9 < 10 = 5 × 2 (Radiative), yet subtracting ambient offset s* = 1 yields (4, 2, 1), exact Geometric decay with zero radiation (note (5, 2, 1) is also Radiative with rational offset s* = 1/2).",
        zh: "最小整数偏移辐射超线性见证：三个正整数满足 3² = 9 < 10 = 5 × 2（判为辐射超线性），但扣除假想环境偏移 s* = 1 立即得到 (4, 2, 1)，是零辐射的精确等比衰减（注：(5, 2, 1) 亦呈辐射超线性，对应有理偏移 s* = 1/2）。"
      })
    }),
    iron: Object.freeze({
      id: "iron",
      samples: Object.freeze([990, 472, 324, 244]),
      unroundedSamples: IRON_RK4_UNROUNDED,
      times: Object.freeze([0, 200, 400, 600]),
      timeUnit: Object.freeze({en: "s", zh: "秒"}),
      valueUnit: Object.freeze({en: "K", zh: "K"}),
      sliderStep: 1,
      defaultShift: 0,
      hasRadiation: true,
      mechanism: "radiative-convective-ode",
      title: Object.freeze({
        en: "Iron slab RK4 ODE (990, 472, 324, 244 K)",
        zh: "炽热铁板 RK4 辐射对流 (990, 472, 324, 244 K)"
      }),
      shortLabel: Object.freeze({
        en: "Iron slab (RK4)",
        zh: "铁板辐射 (RK4)"
      }),
      summary: Object.freeze({
        en: "Constant-property, lumped-capacitance 1 cm iron slab from 1000 °C at Ta = 10 °C (h = 10 W/m²K, ε = 0.8). Three samples admit a fake ambient offset s* = +1324/5 = +264.8 K (+265.259 K unrounded RK4 above Ta), which the 4th sample at 600 s refutes as a constant-rate shifted single exponential by +37.71 K (264/7 K, rounded u16) or +38.52 K (unrounded RK4).",
        zh: "常物性集总热容近似下的 1 cm 铁板，自 1000 °C 在 Ta = 10 °C 下冷却（h = 10 W/m²K, ε = 0.8）。前三点容许假想环境偏移 s* = +1324/5 = +264.8 K（高于 Ta；未舍入 RK4 为 +265.259 K），但在 600 秒第 4 点处高估 +37.71 K（取整 u16，精确值 264/7 K）或 +38.52 K（未舍入 RK4），证伪常速率平移单指数模型。"
      })
    }),
    convection: Object.freeze({
      id: "convection",
      samples: Object.freeze([1296, 81, 16, 5.0625]),
      times: Object.freeze([0, 1, 2, 3]),
      timeUnit: Object.freeze({en: "step", zh: "步"}),
      valueUnit: Object.freeze({en: "units", zh: "份"}),
      sliderStep: 0.25,
      defaultShift: 0,
      hasRadiation: false,
      mechanism: "natural-convection-power-law",
      title: Object.freeze({
        en: "Zero-radiation natural convection (1296, 81, 16)",
        zh: "零辐射层流自然对流 (1296, 81, 16)"
      }),
      shortLabel: Object.freeze({
        en: "Convection d^(5/4)",
        zh: "自然对流 d^(5/4)"
      }),
      summary: Object.freeze({
        en: "Exact solution d(t) = (1/6 + t/6)^(−4) of laminar natural convection d′ = −κ d^(5/4) (ε = 0). Both 3-sample and 4-sample drop tests classify Radiative despite zero radiation.",
        zh: "零辐射层流自然对流 d′ = −κ d^(5/4)（ε = 0）的精确闭式解 d(t) = (1/6 + t/6)^(−4)。无任何辐射，三点判别与四点相邻温降判别仍双双判为辐射超线性。"
      })
    }),
    reservoir: Object.freeze({
      id: "reservoir",
      samples: Object.freeze([8, 6, 5, 4.5]),
      times: Object.freeze([0, 1, 2, 3]),
      timeUnit: Object.freeze({en: "step", zh: "步"}),
      valueUnit: Object.freeze({en: "units", zh: "份"}),
      sliderStep: 0.1,
      defaultShift: 0,
      hasRadiation: false,
      mechanism: "finite-capacity-reservoir",
      title: Object.freeze({
        en: "Finite-capacity reservoir (8, 6, 5)",
        zh: "有限热容环境槽 (8, 6, 5)"
      }),
      shortLabel: Object.freeze({
        en: "Finite reservoir",
        zh: "有限热容槽"
      }),
      summary: Object.freeze({
        en: "Lumped Newton cooling into an insulated equal-capacity reservoir (ε = 0). Relative to initial reservoir temperature, (8, 6, 5) looks Radiative, while 4-sample drops (2, 1, 0.5) reveal exact Geometric decay toward equilibrium offset s* = 4.",
        zh: "零辐射集总物体向等热容绝热槽散热（ε = 0）。相对初始槽温，(8, 6, 5) 呈辐射超线性，但四点相邻温降 (2, 1, 0.5) 严格等比，揭露其真实趋近新平衡偏移 s* = 4。"
      })
    }),
    "slab-surface": Object.freeze({
      id: "slab-surface",
      samples: Object.freeze([7466, 5287, 4441, 3884]),
      companion: Object.freeze({
        label: Object.freeze({en: "Slab center (x* = 0)", zh: "平板中心 (x* = 0)"}),
        samples: Object.freeze([10000, 9777, 9003, 8097])
      }),
      planeWallModel: PLANE_WALL_MODEL,
      times: Object.freeze([0.02, 0.12, 0.22, 0.32]),
      timeUnit: Object.freeze({en: "Fo", zh: "Fo"}),
      valueUnit: Object.freeze({en: "10⁻⁴ θ", zh: "10⁻⁴ θ"}),
      sliderStep: 10,
      defaultShift: 0,
      hasRadiation: false,
      mechanism: "plane-wall-conduction-bi2",
      title: Object.freeze({
        en: "Bi = 2 plane-wall conduction: surface vs center",
        zh: "Bi = 2 平板导热：表面与中心对照"
      }),
      shortLabel: Object.freeze({
        en: "Bi = 2 slab",
        zh: "Bi = 2 平板导热"
      }),
      summary: Object.freeze({
        en: "Zero-radiation linear conduction in a plane wall (λ_n tan λ_n = Bi = 2, 30-term eigenfunction series × 10⁴ at Fo = 0.02, 0.12, 0.22, 0.32). The surface (7466, 5287, 4441) classifies Radiative while the center (10000, 9777, 9003) classifies SubGeometric.",
        zh: "零辐射线性平板导热（λ_n tan λ_n = Bi = 2，30 项特征函数展开 × 10⁴，Fo = 0.02, 0.12, 0.22, 0.32）。表面 (7466, 5287, 4441) 判为辐射超线性，同一平板中心 (10000, 9777, 9003) 却判为亚几何。"
      })
    }),
    aliasing: Object.freeze({
      id: "aliasing",
      samples: Object.freeze([16, 4, 1]),
      fullTrajectory: Object.freeze([16, -8, 4, -2, 1]),
      fullTimes: Object.freeze([0, 1, 2, 3, 4]),
      times: Object.freeze([0, 2, 4]),
      timeUnit: Object.freeze({en: "step", zh: "步"}),
      valueUnit: Object.freeze({en: "units", zh: "份"}),
      sliderStep: 0.1,
      defaultShift: 0,
      hasRadiation: false,
      mechanism: "oscillatory-aliasing",
      title: Object.freeze({
        en: "Oscillatory aliasing: CN (z = 6) / EE (z = 3/2)",
        zh: "振荡混叠：CN (z = 6) 与 EE (z = 3/2)"
      }),
      shortLabel: Object.freeze({
        en: "Aliasing (r = −1/2)",
        zh: "振荡混叠 (r=−1/2)"
      }),
      summary: Object.freeze({
        en: "Both Crank–Nicolson at z = 6 and Explicit Euler at z = 3/2 have amplification factor r = −1/2, producing (16, −8, 4, −2, 1). Subsampling even steps yields (16, 4, 1) — exact Geometric!",
        zh: "Crank–Nicolson 取 z = 6 与显式 Euler 取 z = 3/2 的单步因子均为 r = −1/2，轨迹为 (16, −8, 4, −2, 1) 正负交替。仅抽偶步 (16, 4, 1) 竟呈精确等比衰减！"
      })
    })
  });

  function getPreset(presetId) {
    if (typeof presetId !== "string" || !Object.prototype.hasOwnProperty.call(PRESETS, presetId)) {
      throw new RangeError("Unknown cooling preset: " + String(presetId));
    }
    return PRESETS[presetId];
  }

  function sliderBounds(presetId) {
    const preset = getPreset(presetId);
    const d2 = preset.samples[2];
    const max = Math.max(0, d2 - 1);
    return Object.freeze({min: 0, max, step: preset.sliderStep});
  }

  function analyzePreset(presetId, shift, options = {}) {
    const preset = getPreset(presetId);
    const bounds = sliderBounds(presetId);
    const [d0, d1, d2] = preset.samples;
    const rawTriple = classifyTriple(d0, d1, d2);
    const inverse = inverseFakeAmbient(d0, d1, d2);
    const requestedSnap = Boolean(options && options.snapped);
    const canSnap = Boolean(inverse.exists && inverse.inPositiveDomain);
    let s;
    if (requestedSnap && canSnap && (arguments.length < 2 || shift === undefined)) {
      s = inverse.sStar;
    } else {
      s = arguments.length < 2 ? 0 : shift;
      assertFiniteNumber(s, "shift");
      if (s < bounds.min || s > bounds.max) {
        throw new RangeError("Shift " + s + " outside [" + bounds.min + ", " + bounds.max + "]");
      }
      if (requestedSnap && canSnap) {
        // Canonicalize snapped state to the exact inverse solution s*
        s = inverse.sStar;
      }
    }
    const isExactSnap = requestedSnap && canSnap;
    const appliedShiftRat = isExactSnap && inverse.sStarRat
      ? inverse.sStarRat
      : float64ToRat(s);
    const shiftedTriple = classifyShiftedTriple(d0, d1, d2, s, {
      exactShiftRat: isExactSnap && inverse.sStarRat ? inverse.sStarRat : null,
      tol: isExactSnap && !inverse.sStarRat ? 1e-12 : 0
    });
    const drops = preset.samples.length >= 4 ? dropTest(preset.samples) : null;
    const unroundedInverse = preset.unroundedSamples
      ? inverseFakeAmbient(
          preset.unroundedSamples[0],
          preset.unroundedSamples[1],
          preset.unroundedSamples[2]
        )
      : null;
    const unroundedDrops = preset.unroundedSamples
      ? dropTest(preset.unroundedSamples)
      : null;
    const companionTriple = preset.companion
      ? classifyTriple(
          preset.companion.samples[0],
          preset.companion.samples[1],
          preset.companion.samples[2]
        )
      : null;
    const companionDrops = preset.companion && preset.companion.samples.length >= 4
      ? dropTest(preset.companion.samples)
      : null;

    // Exact third-point residual from shifted triple margin:
    //   f_s(2) - d2 = ((d1 - s)^2 - (d0 - s)(d2 - s)) / (d0 - s) = -marginRat / (d0 - s)
    // Shared between buildSnapshot() and the UI table so sign always matches exact marginRat.
    const residual2Rat = shiftedTriple.marginRat && shiftedTriple.shiftedRat && shiftedTriple.shiftedRat[0].num > 0n
      ? divRat(negRat(shiftedTriple.marginRat), shiftedTriple.shiftedRat[0])
      : null;

    // Exact fourth-point residual for the current shift s:
    //   e_3(s) = f_s(3) - d3 = ((d1 - s)^3 - (d3 - s)(d0 - s)^2) / (d0 - s)^2
    let gapD3AtShiftRat = null;
    if (preset.samples.length >= 4) {
      if (isExactSnap && drops && drops.gapD3Rat !== null) {
        gapD3AtShiftRat = drops.gapD3Rat;
      } else if (
        shiftedTriple.shiftedRat &&
        shiftedTriple.shiftedRat[0].num > 0n &&
        shiftedTriple.shiftedRat[1].num > 0n
      ) {
        const a0 = shiftedTriple.shiftedRat[0];
        const a1 = shiftedTriple.shiftedRat[1];
        const a3 = subRat(float64ToRat(preset.samples[3]), appliedShiftRat);
        const a1Cubed = makeRat(a1.num * a1.num * a1.num, a1.den * a1.den * a1.den);
        const a0Sq = makeRat(a0.num * a0.num, a0.den * a0.den);
        gapD3AtShiftRat = subRat(divRat(a1Cubed, a0Sq), a3);
      }
    }

    // Curve prediction at each sample step for the current slider shift s
    const curveStepRatio = isExactSnap && inverse.rStar !== null
      ? inverse.rStar
      : ((d0 - s) > 0 && (d1 - s) > 0 ? (d1 - s) / (d0 - s) : null);
    const predictionsAtShift = preset.samples.map((_, idx) => {
      if (idx === 0) return d0;
      if (idx === 1) return d1;
      if (idx === 2) {
        if (isExactSnap) return d2;
        if (residual2Rat !== null) return addRat(float64ToRat(d2), residual2Rat).value;
      }
      if (idx === 3) {
        if (isExactSnap && drops && drops.predictedD3 !== null) {
          return drops.predictedD3;
        }
        if (gapD3AtShiftRat !== null) {
          return addRat(float64ToRat(preset.samples[3]), gapD3AtShiftRat).value;
        }
      }
      if (isExactSnap && curveStepRatio !== null) {
        return s + (d0 - s) * (curveStepRatio ** idx);
      }
      return shiftedCurveValue(d0, d1, s, idx);
    });
    const gapAtShiftD3 = gapD3AtShiftRat !== null
      ? gapD3AtShiftRat.value
      : (preset.samples.length >= 4 && predictionsAtShift[3] !== null
          ? predictionsAtShift[3] - preset.samples[3]
          : null);
    const residualsAtShift = preset.samples.map((v, idx) => {
      if (predictionsAtShift[idx] === null) return null;
      if (idx === 0 || idx === 1) return 0;
      if (idx === 2 && residual2Rat !== null) return residual2Rat.value;
      if (idx === 3 && gapAtShiftD3 !== null) return gapAtShiftD3;
      return predictionsAtShift[idx] - v;
    });

    return Object.freeze({
      preset,
      shift: s,
      appliedShiftRat,
      isExactSnap,
      bounds,
      rawTriple,
      shiftedTriple,
      inverse,
      drops,
      unroundedInverse,
      unroundedDrops,
      companionTriple,
      companionDrops,
      curveStepRatio,
      residual2Rat,
      gapD3AtShiftRat,
      predictionsAtShift: Object.freeze(predictionsAtShift),
      residualsAtShift: Object.freeze(residualsAtShift),
      gapAtShiftD3
    });
  }

  function formatHash(presetId, shift, options = {}) {
    const preset = getPreset(presetId);
    if (options && options.snapped) {
      const [d0, d1, d2] = preset.samples;
      const inv = inverseFakeAmbient(d0, d1, d2);
      if (inv.exists && inv.inPositiveDomain) {
        return "#c1/" + preset.id + "/snap";
      }
    }
    assertFiniteNumber(shift, "shift");
    const bounds = sliderBounds(preset.id);
    const clamped = Math.min(bounds.max, Math.max(bounds.min, shift));
    const normalized = clamped === 0 ? 0 : clamped;
    // Full lossless IEEE-754 shortest round-trip serialization (never truncating to 15 digits)
    return "#c1/" + preset.id + "/" + String(normalized);
  }

  function parseHash(hash) {
    if (typeof hash !== "string") return null;
    const trimmed = hash.trim();
    const snapMatch = /^#c1\/([a-z-]+)\/snap$/.exec(trimmed);
    if (snapMatch) {
      const presetId = snapMatch[1];
      if (!Object.prototype.hasOwnProperty.call(PRESETS, presetId)) return null;
      const preset = PRESETS[presetId];
      const inv = inverseFakeAmbient(preset.samples[0], preset.samples[1], preset.samples[2]);
      if (!inv.exists || !inv.inPositiveDomain) return null;
      const bounds = sliderBounds(presetId);
      if (inv.sStar < bounds.min || inv.sStar > bounds.max) return null;
      return Object.freeze({presetId, shift: inv.sStar, snapped: true});
    }
    const match = /^#c1\/([a-z-]+)\/(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)$/.exec(trimmed);
    if (!match) return null;
    const presetId = match[1];
    if (!Object.prototype.hasOwnProperty.call(PRESETS, presetId)) return null;
    const shift = Number(match[2]);
    if (!Number.isFinite(shift)) return null;
    const bounds = sliderBounds(presetId);
    if (shift < bounds.min || shift > bounds.max) return null;
    return Object.freeze({presetId, shift, snapped: false});
  }

  function buildSnapshot(presetId, shift, options = {}) {
    const analysis = analyzePreset(presetId, shift, options);
    const {preset, inverse, drops, unroundedInverse, unroundedDrops} = analysis;
    const defaultHash = formatHash(presetId, analysis.shift, {snapped: analysis.isExactSnap});
    return {
      schema: "openscilang.cooling-identifiability.v1",
      experiment: options.url || ("https://ephemeral6.github.io/OpenSciLang/cooling-identifiability.html" + defaultHash),
      source: {
        historical: "I. Newton (anonymous), Scala graduum caloris, Phil. Trans. 22 (1701), pp. 824-829, DOI 10.1098/rstl.1700.0082",
        kernel: "kernel/cooling/src/lib.rt",
        task: "cooling-attack"
      },
      preset: preset.id,
      mechanism: preset.mechanism,
      has_radiation: preset.hasRadiation,
      units: {
        value: preset.valueUnit.en,
        time: preset.timeUnit.en
      },
      snapped_to_exact_s_star: analysis.isExactSnap,
      assumed_ambient_shift: analysis.shift,
      assumed_ambient_shift_rational: ratToJson(analysis.appliedShiftRat),
      samples: [...preset.samples],
      times: [...preset.times],
      raw_three_sample_verdict: analysis.rawTriple.verdict,
      shifted_three_sample_verdict: analysis.shiftedTriple.verdict,
      shifted_three_sample_margin_rational: ratToJson(analysis.shiftedTriple.marginRat),
      shifted_triple: [...analysis.shiftedTriple.shifted],
      shifted_triple_rational: analysis.shiftedTriple.shiftedRat
        ? analysis.shiftedTriple.shiftedRat.map(ratToJson)
        : null,
      current_shift_series: {
        curve_step_ratio: analysis.curveStepRatio,
        predictions: [...analysis.predictionsAtShift],
        residuals: [...analysis.residualsAtShift],
        residual_d2_rational: ratToJson(analysis.residual2Rat),
        gap_d3: analysis.gapAtShiftD3,
        gap_d3_rational: ratToJson(analysis.gapD3AtShiftRat)
      },
      inverse_fake_ambient: inverse.exists ? {
        s_star: inverse.sStar,
        r_star: inverse.rStar,
        in_positive_domain: inverse.inPositiveDomain,
        s_star_rational: ratToJson(inverse.sStarRat),
        r_star_rational: ratToJson(inverse.rStarRat),
        nat_rescale_factor_k: inverse.rescaleFactor !== null ? inverse.rescaleFactor.toString() : null,
        rescaled_nat_triple: inverse.rescaledTriple ? inverse.rescaledTriple.map(v => v.toString()) : null,
        fits_u16: inverse.fitsU16
      } : null,
      four_sample_drop_test: drops ? {
        drops: [...drops.drops],
        drops_rational: drops.dropsRat ? drops.dropsRat.map(ratToJson) : null,
        verdict: drops.verdict,
        exact_verdict: drops.exactVerdict,
        margin_rational: ratToJson(drops.marginRat),
        refutes_shifted_exponential: drops.refutesShiftedExponential,
        predicted_d3_at_s_star: drops.predictedD3,
        predicted_d3_at_s_star_rational: ratToJson(drops.predictedD3Rat),
        actual_d3: drops.actualD3,
        gap_d3: drops.gapD3,
        gap_d3_rational: ratToJson(drops.gapD3Rat)
      } : null,
      iron_model_parameters: preset.id === "iron" ? {
        ...IRON_PARAMS,
        times: [...IRON_PARAMS.times]
      } : null,
      plane_wall_model: preset.planeWallModel ? {
        ...preset.planeWallModel,
        boundaryConditions: {...preset.planeWallModel.boundaryConditions}
      } : null,
      unrounded_ode: preset.unroundedSamples ? {
        samples: [...preset.unroundedSamples],
        s_star: unroundedInverse.sStar,
        r_star: unroundedInverse.rStar,
        predicted_d3: unroundedDrops.predictedD3,
        actual_d3: unroundedDrops.actualD3,
        gap_d3: unroundedDrops.gapD3,
        drop_verdict: unroundedDrops.verdict
      } : null,
      companion_sensor: preset.companion ? {
        samples: [...preset.companion.samples],
        three_sample_verdict: analysis.companionTriple.verdict,
        four_sample_drop_verdict: analysis.companionDrops ? analysis.companionDrops.verdict : null
      } : null,
      full_aliasing_trajectory: preset.fullTrajectory ? [...preset.fullTrajectory] : null,
      full_aliasing_times: preset.fullTimes ? [...preset.fullTimes] : null,
      precision_disclosure: "Exact fields: *_rational objects, nat_rescale_factor_k, and rescaled_nat_triple use arbitrary-precision BigInt reduced rationals p/q (with finite binary64 inputs converted to their exact dyadic rationals m*2^e). Floating-point numeric fields (assumed_ambient_shift, shifted_triple, current_shift_series.*, s_star, r_star, predicted_d3_at_s_star, gap_d3, and unrounded_ode.*) are IEEE-754 double-precision values."
    };
  }

  const model = Object.freeze({
    U16_MAX,
    MAX_RK4_STEPS,
    IRON_PARAMS,
    PLANE_WALL_MODEL,
    IRON_RK4_UNROUNDED,
    PRESET_ORDER,
    PRESETS,
    gcdBigInt,
    makeRat,
    float64ToDyadic,
    float64ToRat,
    solveIronSlabRK4,
    classifyTriple,
    classifyShiftedTriple,
    inverseFakeAmbient,
    dropTest,
    shiftedCurveValue,
    getPreset,
    sliderBounds,
    analyzePreset,
    formatHash,
    parseHash,
    buildSnapshot
  });

  if (typeof module !== "undefined" && module.exports) module.exports = model;
  else window.CoolingIdentifiability = model;
})();
