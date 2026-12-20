// Desmond, Bartlett & Ferreira (2023), MNRAS / arXiv:2301.04368v2, Tables 1 & B1.
// Dimensionless variables: x = g_bar / (1e-10 m s^-2), y = g_obs / (1e-10 m s^-2).
// Pure dependency-free UMD module for the 10-model SPARC RAR benchmark.
(function () {
  "use strict";

  const PAPER_URL = "https://arxiv.org/abs/2301.04368v2";
  const SPARC_RANGE = Object.freeze({min: 0.00832, max: 65.4});
  const PLOT_DOMAIN = Object.freeze({min: 1e-3, max: 1e3});
  const VIEWS = Object.freeze(["rar", "boost", "slope"]);
  const RANK2_PARAM_LIMITS = Object.freeze({aMax: 1e6, bMax: 1e6, cMax: 50});
  const MAX_DEX_METHOD = "2,000 log-spaced samples over [0.00832, 65.4] plus cusp probes and bisected stationary points (s_model = s_MLS)";

  function safeLog(v) {
    return Math.abs(v - 1.0) < 0.5 ? Math.log1p(v - 1.0) : Math.log(v);
  }

  function normalizeZero(v) {
    return v === 0 ? 0 : v;
  }

  const DYADIC_BUF = new ArrayBuffer(8);
  const DYADIC_VIEW = new DataView(DYADIC_BUF);

  // Exact IEEE-754 binary64 decomposition: v = m * 2^e with odd BigInt m (or m = 0n for 0).
  function float64ToDyadic(v) {
    if (v === 0) return {m: 0n, e: 0};
    DYADIC_VIEW.setFloat64(0, v, false);
    const hi = DYADIC_VIEW.getUint32(0, false);
    const lo = DYADIC_VIEW.getUint32(4, false);
    const neg = (hi >>> 31) !== 0;
    const rawExp = (hi >>> 20) & 0x7ff;
    const fracHi = hi & 0xfffff;
    let m;
    let e;
    if (rawExp === 0) {
      m = (BigInt(fracHi) << 32n) | BigInt(lo);
      e = -1074;
    } else {
      m = ((BigInt(fracHi) | (1n << 20n)) << 32n) | BigInt(lo);
      e = rawExp - 1075;
    }
    while ((m & 1n) === 0n) {
      m >>= 1n;
      e++;
    }
    return {m: neg ? -m : m, e};
  }

  function bigIntBitLength(n) {
    return n === 0n ? 0 : n.toString(2).length;
  }

  function dyadicToLogAndNumber(absM, e) {
    while ((absM & 1n) === 0n) {
      absM >>= 1n;
      e++;
    }
    const bits = bigIntBitLength(absM);
    let sigNum;
    let e2;
    if (bits <= 53) {
      sigNum = Number(absM);
      e2 = e;
    } else {
      const shift = bits - 53;
      const top = Number(absM >> BigInt(shift));
      const rem = absM & ((1n << BigInt(shift)) - 1n);
      const half = 1n << BigInt(shift - 1);
      sigNum = (rem > half || (rem === half && (top & 1) === 1)) ? top + 1 : top;
      e2 = e + shift;
    }
    const msb = e2 + bigIntBitLength(BigInt(sigNum)) - 1;
    if (msb <= 1023 && msb >= -1022) {
      const exactMag = sigNum * Math.pow(2, e2);
      if (exactMag > 0 && Number.isFinite(exactMag)) {
        return {logMag: safeLog(exactMag), exactMag};
      }
    }
    return {logMag: Math.log(sigNum) + e2 * Math.LN2, exactMag: undefined};
  }

  // Exact BigInt dyadic evaluation of B^x + a for positive integer x <= 1024.
  function exactDyadicPowPlusA(B, x, a) {
    const dB = float64ToDyadic(B);
    const dA = float64ToDyadic(a);
    const pM = dB.m ** BigInt(x);
    const pE = dB.e * x;
    const absMA = dA.m < 0n ? -dA.m : dA.m;
    const msbP = bigIntBitLength(pM) - 1 + pE;
    const msbA = bigIntBitLength(absMA) - 1 + dA.e;
    if (msbP - msbA > 200) {
      const conv = dyadicToLogAndNumber(pM, pE);
      return {zero: false, sgn: 1.0, logMag: conv.logMag, exactMag: conv.exactMag};
    }
    if (msbA - msbP > 200) {
      const magA = Math.abs(a);
      return {zero: false, sgn: a > 0 ? 1.0 : -1.0, logMag: safeLog(magA), exactMag: magA};
    }
    const minE = Math.min(pE, dA.e);
    const sumM = (pM << BigInt(pE - minE)) + (dA.m << BigInt(dA.e - minE));
    if (sumM === 0n) return {zero: true};
    const sgn = sumM > 0n ? 1.0 : -1.0;
    const absM = sumM > 0n ? sumM : -sumM;
    const conv = dyadicToLogAndNumber(absM, minE);
    return {zero: false, sgn, logMag: conv.logMag, exactMag: conv.exactMag};
  }

  // Exact BigInt check for B^x === absA across all positive finite IEEE-754 binary64 inputs.
  function isExactDyadicPowerRoot(B, x, absA) {
    if (!(B > 0 && x > 0 && absA > 0 && Number.isFinite(B) && Number.isFinite(x) && Number.isFinite(absA))) {
      return false;
    }
    const dB = float64ToDyadic(B);
    const dA = float64ToDyadic(absA);
    const dX = float64ToDyadic(x);
    if (dB.m === 1n || dA.m === 1n) {
      if (dB.m !== 1n || dA.m !== 1n) return false;
      if (dB.e === 0) return dA.e === 0;
      if (dX.e >= 0) {
        if (dX.e > 12) return false;
        const p = dX.m << BigInt(dX.e);
        return BigInt(dB.e) * p === BigInt(dA.e);
      }
      const negE = -dX.e;
      if (negE > 12) return false;
      const q = 1n << BigInt(negE);
      return BigInt(dB.e) * dX.m === BigInt(dA.e) * q;
    }
    // For odd mantissas 3 <= m_B, m_A < 2^53 and reduced x = p / 2^k, m_B^p === m_A^q implies q <= 32 and p <= 33.
    if (dX.e < -5 || dX.e > 5) return false;
    const p = dX.e >= 0 ? (dX.m << BigInt(dX.e)) : dX.m;
    const q = dX.e >= 0 ? 1n : (1n << BigInt(-dX.e));
    if (p > 33n) return false;
    if (BigInt(dB.e) * p !== BigInt(dA.e) * q) return false;
    return (dB.m ** p) === (dA.m ** q);
  }

  // Dekker/Veltkamp 106-bit double-double arithmetic for cancellation-safe evaluation of x*ln(B) - ln(|a|).
  const DD_SPLIT = 134217729; // 2^27 + 1
  const DD_LN2 = [Math.LN2, 2.3190468138462996e-17];

  function ddTwoSum(a, b) {
    const s = a + b;
    const v = s - a;
    return [s, (a - (s - v)) + (b - v)];
  }

  function ddQuickTwoSum(a, b) {
    const s = a + b;
    return [s, b - (s - a)];
  }

  function ddSplit(a) {
    const t = DD_SPLIT * a;
    const hi = t - (t - a);
    return [hi, a - hi];
  }

  function ddTwoProd(a, b) {
    const p = a * b;
    const [ah, al] = ddSplit(a);
    const [bh, bl] = ddSplit(b);
    return [p, ((ah * bh - p) + ah * bl + al * bh) + al * bl];
  }

  function ddAdd(a, b) {
    const [s1, s2] = ddTwoSum(a[0], b[0]);
    const [t1, t2] = ddTwoSum(a[1], b[1]);
    const [c1, c2] = ddQuickTwoSum(s1, s2 + t1);
    return ddQuickTwoSum(c1, c2 + t2);
  }

  function ddSub(a, b) {
    return ddAdd(a, [-b[0], -b[1]]);
  }

  function ddMul(a, b) {
    const [p1, p2] = ddTwoProd(a[0], b[0]);
    return ddQuickTwoSum(p1, p2 + a[0] * b[1] + a[1] * b[0]);
  }

  function ddDiv(a, b) {
    const q1 = a[0] / b[0];
    let r = ddSub(a, ddMul([q1, 0.0], b));
    const q2 = r[0] / b[0];
    r = ddSub(r, ddMul([q2, 0.0], b));
    const q3 = r[0] / b[0];
    const [s1, s2] = ddQuickTwoSum(q1, q2);
    return ddAdd([s1, s2], [q3, 0.0]);
  }

  function ddFrom(a) {
    return [a, 0.0];
  }

  function ddNeg(a) {
    return [-a[0], -a[1]];
  }

  function ddAbs(a) {
    return (a[0] < 0 || (a[0] === 0 && a[1] < 0)) ? [-a[0], -a[1]] : [a[0], a[1]];
  }

  function ddScalePow2(a, exp2) {
    if (exp2 === 0) return [a[0], a[1]];
    if (exp2 >= -1022 && exp2 <= 1023) {
      const s = Math.pow(2, exp2);
      return [a[0] * s, a[1] * s];
    }
    const half = Math.trunc(exp2 / 2);
    const s1 = Math.pow(2, half);
    const s2 = Math.pow(2, exp2 - half);
    return [(a[0] * s1) * s2, (a[1] * s1) * s2];
  }

  function ddLogDD(a) {
    let hi = a[0];
    let lo = a[1];
    let k = 0;
    if (hi < 1e-250) {
      const s = Math.pow(2, 1022);
      hi *= s;
      lo *= s;
      k -= 1022;
    } else if (hi > 1e250) {
      const s = Math.pow(2, -512);
      hi *= s;
      lo *= s;
      k += 512;
    }
    const e = Math.floor(Math.log2(hi));
    if (e !== 0) {
      const s = Math.pow(2, -e);
      hi *= s;
      lo *= s;
      k += e;
    }
    if (hi > Math.SQRT2) {
      hi *= 0.5;
      lo *= 0.5;
      k += 1;
    }
    const m = [hi, lo];
    const t = ddDiv(ddSub(m, [1.0, 0.0]), ddAdd(m, [1.0, 0.0]));
    const t2 = ddMul(t, t);
    let term = t;
    let sum = t;
    for (let j = 3; j <= 49; j += 2) {
      term = ddMul(term, t2);
      sum = ddAdd(sum, ddDiv(term, [j, 0.0]));
    }
    const lnM = [2.0 * sum[0], 2.0 * sum[1]];
    return k === 0 ? lnM : ddAdd(lnM, ddMul([k, 0.0], DD_LN2));
  }

  function ddLog(v) {
    return ddLogDD([v, 0.0]);
  }

  function ddExp(a) {
    if (a[0] > 709.782712893384) return [Infinity, 0.0];
    if (a[0] < -745.1332191019412) return [0.0, 0.0];
    const k = Math.round(a[0] / Math.LN2);
    const r = k === 0 ? [a[0], a[1]] : ddSub(a, ddMul([k, 0.0], DD_LN2));
    // Scale r by 1/16 so |u| <= ln(2)/32 < 0.0217; 18-term Taylor error < 1e-45.
    const u = [r[0] * 0.0625, r[1] * 0.0625];
    let sum = [1.0, 0.0];
    let term = [1.0, 0.0];
    for (let n = 1; n <= 18; n++) {
      term = ddDiv(ddMul(term, u), [n, 0.0]);
      sum = ddAdd(sum, term);
    }
    for (let s = 0; s < 4; s++) {
      sum = ddMul(sum, sum);
    }
    return ddScalePow2(sum, k);
  }

  function ddPowInt(base, n) {
    if (n === 0) return [1.0, 0.0];
    const neg = n < 0;
    let exp = neg ? -n : n;
    let res = [1.0, 0.0];
    let cur = [base[0], base[1]];
    while (exp > 0) {
      if (exp & 1) res = ddMul(res, cur);
      exp >>= 1;
      if (exp > 0) cur = ddMul(cur, cur);
    }
    return neg ? ddDiv([1.0, 0.0], res) : res;
  }

  function isExactPow2(v) {
    return v > 0 && Number.isFinite(v) && Math.pow(2, Math.round(Math.log2(v))) === v;
  }

  function exactPow(B, x) {
    if (isExactPow2(B) && Number.isInteger(x)) {
      const exp2 = Math.round(Math.log2(B)) * x;
      if (exp2 >= -1074 && exp2 <= 1023) {
        return {exact: true, value: Math.pow(2, exp2), exp2};
      }
      if (exp2 > 1023) return {exact: true, overflow: true, exp2};
      return {exact: true, underflow: true, exp2};
    }
    return {exact: false};
  }

  function hasRank2InteriorRoot(a, B) {
    return (B > 1 && a < -1) || (B > 0 && B < 1 && a > -1 && a < 0);
  }

  function rank2SingularityX(a, B) {
    if (!hasRank2InteriorRoot(a, B)) return null;
    if (B + a === 0) return 1.0;
    const ddRoot = ddDiv(ddLog(-a), ddLog(B));
    const xc = ddRoot[0] + ddRoot[1];
    return Number.isFinite(xc) && xc > 0 ? xc : null;
  }

  function rank2DerivExtremumX(a, B, c) {
    if (!(B > 0 && B !== 1 && a * c < 0 && c !== 1)) return null;
    const ddX = ddDiv(ddSub(ddLog(Math.abs(a)), ddLog(Math.abs(c))), ddLog(B));
    const xStar = ddX[0] + ddX[1];
    return Number.isFinite(xStar) && xStar > 0 ? xStar : null;
  }

  function isExactDyadicRatioPowerRoot(B, x, absA, absC) {
    if (!(B > 0 && x > 0 && absA > 0 && absC > 0)) return false;
    const q = absA / absC;
    if (!Number.isFinite(q) || q <= 0) return false;
    const [p, err] = ddTwoProd(q, absC);
    if (err !== 0 || p !== absA) return false;
    return isExactDyadicPowerRoot(B, x, q);
  }

  function fmtParamExact(v) {
    if (v === null || v === undefined) return "—";
    if (v === Infinity) return "+∞";
    if (v === -Infinity) return "−∞";
    return String(normalizeZero(v)).replace(/-/g, "−");
  }

  const STRICT_NUM_RE = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
  const DECIMAL_PARTS_RE = /^([+-]?)(?:(\d+)(?:\.(\d*))?|\.(\d+))(?:[eE]([+-]?\d+))?$/;

  // Exact decimal check against classification boundaries {-1, 0, 1} without float64 rounding.
  function decimalStringEqualsInt(str, targetInt) {
    const m = DECIMAL_PARTS_RE.exec(str);
    if (!m) return false;
    const neg = m[1] === "-";
    const intPart = m[2] || "";
    const fracPart = m[3] !== undefined ? m[3] : (m[4] || "");
    const digits = intPart + fracPart;
    const sig = digits.replace(/^0+|0+$/g, "");
    if (sig.length === 0) return targetInt === 0;
    if (targetInt === 0 || (targetInt < 0) !== neg || sig !== "1") return false;
    const shift = intPart.length - 1 - digits.indexOf("1");
    const exp = m[5] !== undefined ? Number(m[5]) : 0;
    return Number.isSafeInteger(exp) && shift + exp === 0;
  }

  function parseStrictFinite(tok) {
    if (typeof tok !== "string") return null;
    const s = tok.trim();
    if (!STRICT_NUM_RE.test(s)) return null;
    const val = Number(s);
    if (!Number.isFinite(val)) return null;
    const norm = normalizeZero(val);
    if ((norm === 0 || norm === 1 || norm === -1) && !decimalStringEqualsInt(s, norm)) {
      return null;
    }
    return norm;
  }

  function isValidRank2CustomParams(params) {
    if (!Array.isArray(params) || params.length !== 3) return false;
    for (let i = 0; i < 3; i++) {
      if (!Object.prototype.hasOwnProperty.call(params, i)) return false;
      if (typeof params[i] !== "number" || !Number.isFinite(params[i])) return false;
    }
    return Math.abs(params[0]) <= RANK2_PARAM_LIMITS.aMax &&
      Math.abs(params[1]) <= RANK2_PARAM_LIMITS.bMax &&
      Math.abs(params[2]) <= RANK2_PARAM_LIMITS.cMax;
  }

  function assertPositiveFinite(value, label) {
    if (typeof value !== "number" || !Number.isFinite(value) || value <= 0) {
      throw new RangeError(label + " must be a positive finite number");
    }
  }

  function assertFinite(value, label) {
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new RangeError(label + " must be a finite number");
    }
  }

  function assertDenseTuple(arr, expectedLength, label) {
    if (!Array.isArray(arr) || arr.length !== expectedLength) {
      throw new RangeError(label + " must be an array of length " + expectedLength);
    }
    for (let i = 0; i < expectedLength; i++) {
      if (!Object.prototype.hasOwnProperty.call(arr, i)) {
        throw new RangeError(label + " must not be sparse");
      }
      assertFinite(arr[i], label + "[" + i + "]");
    }
  }

  // McGaugh, Lelli & Schombert (2016) RAR interpolating function:
  // y = x / (1 - exp(-sqrt(x / g0))).
  function mlsValue(x, g0 = 1.0) {
    assertPositiveFinite(x, "x");
    assertPositiveFinite(g0, "g0");
    const z = Math.sqrt(x / g0);
    const denom = -Math.expm1(-z);
    return x / denom;
  }

  function mlsDerivative(x, g0 = 1.0) {
    assertPositiveFinite(x, "x");
    assertPositiveFinite(g0, "g0");
    const z = Math.sqrt(x / g0);
    const ez = Math.exp(-z);
    const denom = -Math.expm1(-z);
    return (denom - 0.5 * z * ez) / (denom * denom);
  }

  function mlsSlope(x, g0 = 1.0) {
    assertPositiveFinite(x, "x");
    assertPositiveFinite(g0, "g0");
    const z = Math.sqrt(x / g0);
    const ez = Math.exp(-z);
    const denom = -Math.expm1(-z);
    return 1.0 - 0.5 * z * ez / denom;
  }

  // Overflow- and cancellation-safe evaluation of Rank 2:
  // y(x) = |(|b|^x + a)|^c + x for any finite (a, b, c) and x > 0.
  function evaluateRank2(x, params, opts) {
    assertPositiveFinite(x, "x");
    assertDenseTuple(params, 3, "params");
    const a = params[0];
    const b = params[1];
    const c = params[2];
    const B = Math.abs(b);

    // Zero exponent convention (z^0 = 1, including 0^0 = 1): y(x) = 1 + x identically on x > 0.
    // Handle before forming x * ln(B) so huge x (e.g. x = 1e308) never yields 0 * Infinity = NaN.
    if (c === 0) {
      const y = 1.0 + x;
      return {x, y, dy: 1.0, boost: y / x, slope: x / y, singular: false};
    }

    // Constant base cases: |b| === 0 (0^x = 0 on x > 0) and |b| === 1 (1^x = 1 on x > 0).
    if (B === 0 || B === 1) {
      const baseVal = (B === 0 ? 0.0 : 1.0) + a;
      const mag = Math.abs(baseVal);
      if (mag === 0) {
        if (c < 0) return {x, y: Infinity, dy: null, boost: Infinity, slope: null, singular: true};
        if (c === 0) {
          const y = 1.0 + x;
          return {x, y, dy: 1.0, boost: y / x, slope: x / y, singular: false};
        }
        // c > 0: |baseVal|^c === 0 identically on x > 0, so y(x) = x, dy = 1, slope = 1.
        return {x, y: x, dy: 1.0, boost: 1.0, slope: 1.0, singular: false};
      }
      const powRes = B === 1 ? evalOnePlusAPower(a, c) : evalPosPower(mag, c);
      const logTerm = c * safeLog(mag);
      const term = (powRes.status === "exact" || powRes.status === "inexact_binary64")
        ? powRes.value
        : Math.exp(logTerm);
      const y = term + x;
      let boost;
      if (Number.isFinite(y)) {
        boost = y / x;
      } else {
        const expRatio = Math.exp(logTerm - Math.log(x));
        boost = Number.isFinite(expRatio) ? 1.0 + expRatio : Infinity;
      }
      let slope;
      if (Number.isFinite(y) && y > 0) {
        slope = x / y;
      } else if (Number.isFinite(boost) && boost > 0) {
        slope = 1.0 / boost;
      } else {
        slope = Math.exp(Math.log(x) - logTerm);
      }
      return {x, y, dy: 1.0, boost, slope, singular: false};
    }

    const lnB = safeLog(B);
    const logBx = x * lnB;
    const cLnBSign = Math.sign(c) * Math.sign(B - 1);

    function evalZeroInterior() {
      if (c < 0) return {x, y: Infinity, dy: null, boost: Infinity, slope: null, singular: true};
      if (c === 0) {
        const y = 1.0 + x;
        return {x, y, dy: 1.0, boost: y / x, slope: x / y, singular: false};
      }
      if (c > 1) return {x, y: x, dy: 1.0, boost: 1.0, slope: 1.0, singular: false};
      return {x, y: x, dy: null, boost: 1.0, slope: null, singular: true};
    }

    function evalFromLogMag(sgn, logMag, exactMag, dLogOverride, ddInnerOverride) {
      let logTerm;
      if (logMag === logBx && !Number.isFinite(logBx)) {
        // Avoid intermediate overflow of x * ln(B) when c * x is finite (e.g. x = 1e308, B = 10, c = 1e-308).
        const cxDirect = c * x;
        const cx = (Number.isFinite(cxDirect) && cxDirect !== 0)
          ? cxDirect
          : Math.sign(c) * Math.exp(Math.log(Math.abs(c)) + Math.log(x));
        const ltDirect = cx * lnB;
        logTerm = (Number.isFinite(ltDirect) && ltDirect !== 0)
          ? ltDirect
          : cLnBSign * Math.exp(Math.log(Math.abs(c)) + Math.log(x) + Math.log(Math.abs(lnB)));
      } else {
        logTerm = c * logMag;
      }
      const dLog = dLogOverride !== undefined
        ? dLogOverride
        : (logMag === logBx ? 0.0 : logBx - logMag);
      let term;
      if (exactMag !== undefined && exactMag > 0 && Number.isFinite(exactMag)) {
        const powRes = evalPosPower(exactMag, c);
        term = (powRes.status === "exact" || powRes.status === "inexact_binary64")
          ? powRes.value
          : Math.exp(logTerm);
      } else {
        term = Math.exp(logTerm);
      }
      const y = term + x;
      let boost;
      if (Number.isFinite(y)) {
        boost = y / x;
      } else {
        const expRatio = Math.exp(logTerm - Math.log(x));
        boost = Number.isFinite(expRatio) ? 1.0 + expRatio : Infinity;
      }
      const signDTerm = cLnBSign === 0 ? 0.0 : (cLnBSign > 0 ? sgn : -sgn);
      const logPowerDeriv = c === 1.0 ? logBx : logTerm + dLog;
      const logAbsDTerm = c === 0
        ? -Infinity
        : logPowerDeriv + Math.log(Math.abs(c)) + Math.log(Math.abs(lnB));
      const dTerm = c === 0 ? 0.0 : signDTerm * Math.exp(logAbsDTerm);
      let dy = dTerm + 1.0;
      if (c !== 0 && signDTerm < 0 && Math.abs(logAbsDTerm) < 1e-4 && Math.abs(logBx) < 690) {
        const ddLnB = ddLog(B);
        const ddBx = ddExp(ddMul(ddFrom(x), ddLnB));
        const ddInner = ddInnerOverride !== undefined ? ddInnerOverride : ddAdd(ddBx, ddFrom(a));
        const ddAbsInner = ddAbs(ddInner);
        const innerScale = Math.max(ddBx[0], Math.abs(a));
        const innerReliable = ddInnerOverride !== undefined || ddAbsInner[0] > 1e-20 * innerScale;
        if (innerReliable && ddAbsInner[0] > 0 && Number.isFinite(ddAbsInner[0])) {
          const sgnInner = ddInner[0] > 0 ? 1.0 : -1.0;
          const ddPow = (Number.isInteger(c) && Math.abs(c - 1) <= 64)
            ? ddPowInt(ddAbsInner, c - 1)
            : ddExp(ddMul(ddSub(ddFrom(c), [1.0, 0.0]), ddLogDD(ddAbsInner)));
          const ddDTerm = ddMul(ddMul(ddFrom(c), ddLnB), ddMul(ddPow, ddMul(ddFrom(sgnInner), ddBx)));
          if (Number.isFinite(ddDTerm[0])) {
            const ddDy = ddAdd([1.0, 0.0], ddDTerm);
            dy = normalizeZero(ddDy[0] + ddDy[1]);
          }
        }
      }

      let slope;
      if (Number.isFinite(y) && Number.isFinite(dy) && y > 0 && Math.abs(y) <= 1e150) {
        const candidate = x * (dy / y);
        if (Number.isFinite(candidate)) slope = candidate;
      }
      if (slope === undefined) {
        // Compute s(x) = (x * dTerm + x) / (term + x) cancelling (c - 1)*logMag against c*logMag
        // before combining with log(x), so huge |logBx| (e.g. x = 1e20) preserves c * x * ln(B).
        const logX = Math.log(x);
        let term1;
        let term2;
        if (logTerm >= logX) {
          const expDiff = Math.exp(logX - logTerm);
          const logRatio = dLog - Math.log1p(expDiff);
          if (c === 0) {
            term1 = 0.0;
          } else {
            const baseFactor = x * Math.abs(c) * Math.abs(lnB);
            term1 = Number.isFinite(baseFactor) && Math.abs(logRatio) < 500
              ? signDTerm * baseFactor * Math.exp(logRatio)
              : signDTerm * Math.exp(logRatio + logX + Math.log(Math.abs(c)) + Math.log(Math.abs(lnB)));
          }
          term2 = expDiff / (1.0 + expDiff);
        } else {
          const expDiff = Math.exp(logTerm - logX);
          const logRatio = dLog + (logTerm - logX) - Math.log1p(expDiff);
          term1 = c === 0
            ? 0.0
            : signDTerm * Math.exp(logRatio + logX + Math.log(Math.abs(c)) + Math.log(Math.abs(lnB)));
          term2 = 1.0 / (1.0 + expDiff);
        }
        slope = term1 + term2;
      }
      return {x, y, dy, boost, slope, singular: false};
    }

    if (a === 0) {
      let exactMag;
      if (x === 1) {
        exactMag = B;
      } else {
        const ep0 = exactPow(B, x);
        if (ep0.exact && ep0.value !== undefined) {
          exactMag = ep0.value;
        } else if (Number.isInteger(x) && x >= 1 && x <= 1024 && Math.abs(logBx) < 690) {
          const bx = Math.pow(B, x);
          if (bx >= 1e-300 && Number.isFinite(bx)) exactMag = bx;
        }
      }
      return evalFromLogMag(1.0, logBx, exactMag);
    }

    if (a > 0) {
      const logA = safeLog(a);
      const delta = logBx - logA;
      const logMag = delta >= 0
        ? logBx + Math.log1p(Math.exp(-delta))
        : logA + Math.log1p(Math.exp(delta));
      let exactMag;
      if (x === 1) {
        const mag1 = B + a;
        if (Number.isFinite(mag1) && mag1 > 0) exactMag = mag1;
      } else if (delta < -60) {
        exactMag = a;
      } else {
        const epPos = exactPow(B, x);
        const bx = epPos.exact
          ? epPos.value
          : (Math.abs(logBx) < 690 ? Math.pow(B, x) : undefined);
        if (bx !== undefined && bx >= 1e-300 && Number.isFinite(bx)) {
          const magPos = bx + a;
          if (Number.isFinite(magPos) && magPos > 0) exactMag = magPos;
        }
      }
      return evalFromLogMag(1.0, logMag, exactMag);
    }

    // Explicit analytical singularity probe (used by curve sampler at inserted root x_c).
    if (opts && opts.atAnalyticalSingularity === true && hasRank2InteriorRoot(a, B)) {
      return evalZeroInterior();
    }

    // a < 0: cancellation possible when B^x ≈ |a|.
    // At x === 1, B^1 === B is exact in IEEE-754: avoid false poles from log rounding.
    if (x === 1) {
      const inner = B + a;
      if (inner === 0) return evalZeroInterior();
      const mag = Math.abs(inner);
      return evalFromLogMag(inner > 0 ? 1.0 : -1.0, safeLog(mag), mag);
    }

    // Exact IEEE-754 power-of-2 B^x for any integer x (O(1), including x > 1024).
    const ep = exactPow(B, x);
    if (ep.exact) {
      if (ep.value !== undefined) {
        const inner = ep.value + a;
        if (inner === 0) return evalZeroInterior();
        const mag = Math.abs(inner);
        return evalFromLogMag(inner > 0 ? 1.0 : -1.0, safeLog(mag), mag);
      }
      if (ep.overflow) {
        if (ep.exp2 <= 1535) {
          const shiftBits = 512;
          const signedScaled = Math.pow(2, ep.exp2 - shiftBits) + a * Math.pow(2, -shiftBits);
          return evalFromLogMag(1.0, Math.log(signedScaled) + shiftBits * Math.LN2);
        }
        return evalFromLogMag(1.0, ep.exp2 * Math.LN2);
      }
      const logAExact = safeLog(-a);
      const deltaExact = ep.exp2 * Math.LN2 - logAExact;
      if (deltaExact < -50) return evalFromLogMag(-1.0, logAExact, -a);
      return evalFromLogMag(-1.0, logAExact + Math.log1p(-Math.exp(deltaExact)));
    }

    const absA = -a;
    const logA = safeLog(absA);
    const delta = logBx - logA;

    // Exact IEEE-754 dyadic BigInt evaluation for positive integer x <= 1024:
    // covers all exported integer probes (including 1, 10, 100, 1000) so nonzero
    // binary64 residuals (e.g. 0.75^100 - 3.207202185381504e-13) are never falsely
    // promoted to singularities by floating-point rounding collisions.
    if (Number.isInteger(x) && x >= 1 && x <= 1024) {
      if (delta > 100) return evalFromLogMag(1.0, logBx);
      if (delta < -100) return evalFromLogMag(-1.0, logA, absA);
      const exact = exactDyadicPowPlusA(B, x, a);
      if (exact.zero) return evalZeroInterior();
      return evalFromLogMag(exact.sgn, exact.logMag, exact.exactMag);
    }

    if (a === -1) {
      if (logBx >= 700) return evalFromLogMag(1.0, logBx);
      if (logBx <= -700) return evalFromLogMag(-1.0, 0.0);
      if (Math.abs(logBx) < 1e-100) {
        const logMagSmall = Math.log(x) + Math.log(Math.abs(lnB));
        return evalFromLogMag(lnB > 0 ? 1.0 : -1.0, logMagSmall);
      }
      const expm1Val = Math.expm1(logBx);
      if (expm1Val === 0) return evalZeroInterior();
      const magM1 = Math.abs(expm1Val);
      return evalFromLogMag(
        expm1Val > 0 ? 1.0 : -1.0,
        Math.log(magM1),
        magM1 >= 1e-300 && Number.isFinite(magM1) ? magM1 : undefined
      );
    }

    if (delta > 50) return evalFromLogMag(1.0, logBx);
    if (delta < -50) return evalFromLogMag(-1.0, logA, absA);

    // Near cancellation (B^x ≈ |a|) for non-integer or large x:
    // 1. Check exact BigInt identity B^p === |a|^q for small dyadic rational x = p / 2^k (k <= 8, p <= 1024).
    // 2. Otherwise evaluate delta = x*ln(B) - ln(|a|) in 106-bit double-double precision so nonzero
    //    binary64 residuals (e.g. 10^0.1 - 1.2589254117941673) are never falsely promoted to singularities.
    if (Math.abs(delta) < 1e-4 * Math.max(1.0, Math.abs(logA))) {
      if (isExactDyadicPowerRoot(B, x, absA)) return evalZeroInterior();
      const ddLogA = ddLog(absA);
      const ddDelta = ddSub(ddMul([x, 0.0], ddLog(B)), ddLogA);
      const deltaDD = ddDelta[0] + ddDelta[1];
      if (deltaDD === 0) return evalZeroInterior();
      const expm1DD = Math.expm1(deltaDD);
      if (expm1DD === 0) return evalZeroInterior();
      const sgnDD = expm1DD > 0 ? 1.0 : -1.0;
      // Stay strictly in log-space so tiny subnormal residuals (e.g. |a| = 1e-318)
      // never round to Number.MIN_VALUE before raising to c.
      const logExpm1 = Math.log(Math.abs(expm1DD));
      const logMagDD = ddLogA[0] + (logExpm1 + ddLogA[1]);
      const dLogDD = deltaDD - logExpm1;
      let ddInnerOverride;
      if (Math.abs(deltaDD) < 1e-6) {
        const halfDelta = ddMul(ddDelta, [0.5, 0.0]);
        const poly = ddAdd([1.0, 0.0], ddAdd(halfDelta, ddMul(ddMul(ddDelta, ddDelta), [1.0 / 6.0, 0.0])));
        ddInnerOverride = ddMul(ddFrom(absA), ddMul(ddDelta, poly));
      } else if (Math.abs(deltaDD) < 690) {
        ddInnerOverride = ddMul(ddFrom(absA), ddSub(ddExp(ddDelta), [1.0, 0.0]));
      }
      return evalFromLogMag(sgnDD, logMagDD, undefined, dLogDD, ddInnerOverride);
    }

    // Transition band near float64 overflow (logBx >= 700): exact power-of-2 scaling by 2^-512.
    if (logBx >= 700) {
      const shiftBits = 512;
      const aScaled = a * Math.pow(2, -shiftBits);
      const bScaled = B * Math.pow(2, -shiftBits / x);
      const bxScaled = Number.isFinite(bScaled) && bScaled > 0
        ? Math.pow(bScaled, x)
        : Math.exp(logBx - shiftBits * Math.LN2);
      const signedScaled = bxScaled + aScaled;
      if (signedScaled === 0) return evalZeroInterior();
      return evalFromLogMag(
        signedScaled > 0 ? 1.0 : -1.0,
        Math.log(Math.abs(signedScaled)) + shiftBits * Math.LN2
      );
    }

    // Very small B^x (logBx <= -700) with comparable |a|: exact power-of-2 scaling by 2^1000.
    if (logBx <= -700) {
      const scalePow = 1000;
      const aScaled = a * Math.pow(2, scalePow);
      const bxScaled = Math.exp(logBx + scalePow * Math.LN2);
      const signedScaled = bxScaled + aScaled;
      if (signedScaled === 0) return evalZeroInterior();
      return evalFromLogMag(
        signedScaled > 0 ? 1.0 : -1.0,
        Math.log(Math.abs(signedScaled)) - scalePow * Math.LN2
      );
    }

    // Normal range with cancellation-safe expm1: |B^x - |a|| = |a| * |expm1(delta)|.
    // Analytical singularity injection stays strictly gated on opts.atAnalyticalSingularity.
    const expm1Delta = Math.expm1(delta);
    if (expm1Delta === 0) return evalZeroInterior();
    const sgn = expm1Delta > 0 ? 1.0 : -1.0;
    const logMag = logA + Math.log(Math.abs(expm1Delta));
    const directMag = absA * Math.abs(expm1Delta);
    return evalFromLogMag(
      sgn,
      logMag,
      directMag >= 1e-300 && Number.isFinite(directMag) ? directMag : undefined
    );
  }

  function singularityLabel(type, lang = "en") {
    const zh = lang === "zh";
    if (type === "cusp") return zh ? "尖点" : "cusp";
    if (type === "pole") return zh ? "极点" : "pole";
    if (type === "kink") return zh ? "折点" : "kink";
    if (type === "differentiable-correction-zero") {
      return zh ? "修正项可微零点" : "differentiable zero of correction term";
    }
    return zh ? "无" : "none";
  }

  function isExactPosPower(mag, c, value) {
    if (c === 0) return value === 1;
    if (mag === 1) return value === 1;
    if (c === 1) return value === mag;
    if (c > 0) return isExactDyadicPowerRoot(mag, c, value);
    // For c < 0 and positive binary64 mag, value: mag^c === value iff both are exact powers of 2.
    const dMag = float64ToDyadic(mag);
    const dVal = float64ToDyadic(value);
    if (dMag.m !== 1n || dVal.m !== 1n) return false;
    const dC = float64ToDyadic(-c);
    if (dC.e >= 0) {
      if (dC.e > 12) return false;
      const p = dC.m << BigInt(dC.e);
      return BigInt(-dMag.e) * p === BigInt(dVal.e);
    }
    const negE = -dC.e;
    if (negE > 12) return false;
    const q = 1n << BigInt(negE);
    return BigInt(-dMag.e) * dC.m === BigInt(dVal.e) * q;
  }

  function evalPosPower(mag, c, baseExact = true) {
    if (c === 0) return {value: 1, status: "exact", log10: 0, isExact: true};
    const value = Math.pow(mag, c);
    const log10 = c * Math.log10(mag);
    if (!Number.isFinite(value)) return {value: Infinity, status: "overflow", log10, isExact: false};
    if (value === 0) return {value: 0, status: "underflow", log10, isExact: false};
    const isExact = Boolean(baseExact) && isExactPosPower(mag, c, value);
    return {value, status: isExact ? "exact" : "inexact_binary64", log10, isExact};
  }

  function evalOnePlusAPower(a, c) {
    if (c === 0) return {value: 1, status: "exact", log10: 0, isExact: true};
    const [sum1A, err1A] = ddTwoSum(1, a);
    return evalPosPower(Math.abs(sum1A), c, err1A === 0);
  }

  // Exact necessary & sufficient Rank 2 classification for arbitrary finite (a, b, c).
  // Under 0^0 = 1 convention for degenerate zero-base cases.
  function classifyRank2(params) {
    assertDenseTuple(params, 3, "params");
    const a = normalizeZero(params[0]);
    const b = normalizeZero(params[1]);
    const c = normalizeZero(params[2]);
    const B = Math.abs(b);

    const printedSMinus = 0;
    const printedSPlus = (B <= 1 || (B > 1 && c <= 0)) ? 1 : Infinity;

    const degenerate = (B === 1 && a === -1 && c < 0) || (B === 0 && a === 0 && c < 0);
    const identicalLinear = (B === 1 && a === -1 && c > 0) || (B === 0 && a === 0 && c > 0);
    const constantOffset = !degenerate && !identicalLinear && (B === 0 || B === 1 || c === 0);
    const blowsUp = !degenerate && ((B > 1 && c > 0) || (B > 0 && B < 1 && a === 0 && c < 0));
    const subtleNonBlowup = !degenerate && B > 0 && B < 1 && a !== 0 && c < 0;
    const cLnB = B > 0 ? normalizeZero(c * safeLog(B)) : null;
    const cLnBSign = B > 0 ? normalizeZero(Math.sign(c) * Math.sign(B - 1)) : null;
    const cLnBIsExact = B > 0 && cLnBSign === 0;
    const cLnBStatus = B === 0
      ? "undefined"
      : (cLnBSign === 0
          ? "exact"
          : (cLnB === 0
              ? "underflow"
              : (!Number.isFinite(cLnB) ? "overflow" : "inexact_binary64")));

    let actualSPlus = null;
    let highXRegime = "degenerate";
    let highOffset = null;
    let highOffsetStatus = "degenerate";
    let highOffsetIsExact = false;
    if (!degenerate) {
      if (blowsUp) {
        actualSPlus = Infinity;
        highXRegime = (B > 1 && c > 0) ? "blowup-matches-table-b1" : "blowup-refutes-table-b1";
        highOffset = Infinity;
        highOffsetStatus = "infinite";
        highOffsetIsExact = true;
      } else {
        actualSPlus = 1;
        highXRegime = subtleNonBlowup ? "subtle-non-blowup" : "newtonian";
        if (identicalLinear) {
          highOffset = 0;
          highOffsetStatus = "exact";
          highOffsetIsExact = true;
        } else if (c === 0) {
          highOffset = 1;
          highOffsetStatus = "exact";
          highOffsetIsExact = true;
        } else if (B === 0) {
          const p = evalPosPower(Math.abs(a), c);
          highOffset = p.value;
          highOffsetStatus = p.status;
          highOffsetIsExact = p.isExact;
        } else if (B === 1) {
          const p = evalOnePlusAPower(a, c);
          highOffset = p.value;
          highOffsetStatus = p.status;
          highOffsetIsExact = p.isExact;
        } else if (B > 1) {
          highOffset = 0;
          highOffsetStatus = "exact";
          highOffsetIsExact = true;
        } else if (a === 0) {
          highOffset = 0;
          highOffsetStatus = "exact";
          highOffsetIsExact = true;
        } else {
          const p = evalPosPower(Math.abs(a), c);
          highOffset = p.value;
          highOffsetStatus = p.status;
          highOffsetIsExact = p.isExact;
        }
      }
    }

    let actualSMinus = null;
    let y0 = null;
    let y0Status = "degenerate";
    let y0IsExact = false;
    let lowXRegime = "degenerate";
    if (!degenerate) {
      if (B === 0 && a === 0 && c > 0) {
        y0 = 0;
        y0Status = "exact";
        y0IsExact = true;
        actualSMinus = 1;
        lowXRegime = "identity-linear-zero-base";
      } else if (B === 1 && a === -1 && c > 0) {
        y0 = 0;
        y0Status = "exact";
        y0IsExact = true;
        actualSMinus = 1;
        lowXRegime = "identity-linear-unit-base";
      } else if (B === 0) {
        if (a === 0) {
          y0 = 1;
          y0Status = "exact";
          y0IsExact = true;
        } else {
          const p = evalPosPower(Math.abs(a), c);
          y0 = p.value;
          y0Status = p.status;
          y0IsExact = p.isExact;
        }
        actualSMinus = 0;
        lowXRegime = "positive-floor";
      } else if (B === 1) {
        if (a === -1) {
          y0 = 1;
          y0Status = "exact";
          y0IsExact = true;
        } else {
          const p = evalOnePlusAPower(a, c);
          y0 = p.value;
          y0Status = p.status;
          y0IsExact = p.isExact;
        }
        actualSMinus = 0;
        lowXRegime = "positive-floor";
      } else if (a !== -1) {
        const p = evalOnePlusAPower(a, c);
        y0 = p.value;
        y0Status = p.status;
        y0IsExact = p.isExact;
        actualSMinus = 0;
        lowXRegime = "positive-floor";
      } else if (c < 0) {
        y0 = Infinity;
        y0Status = "pole";
        y0IsExact = true;
        actualSMinus = c;
        lowXRegime = "zero-cancellation-pole";
      } else if (c === 0) {
        y0 = 1;
        y0Status = "exact";
        y0IsExact = true;
        actualSMinus = 0;
        lowXRegime = "positive-floor";
      } else {
        y0 = 0;
        y0Status = "exact";
        y0IsExact = true;
        actualSMinus = Math.min(c, 1);
        lowXRegime = "zero-cancellation-vanish";
      }
    }

    let regime;
    if (degenerate) regime = "degenerate";
    else if (identicalLinear) regime = "identity-linear";
    else if (constantOffset) regime = "constant-offset";
    else if (highXRegime === "blowup-refutes-table-b1") regime = "blowup-refutes-table-b1";
    else if (highXRegime === "blowup-matches-table-b1") regime = "blowup-matches-table-b1";
    else if (subtleNonBlowup) regime = "subtle-non-blowup";
    else regime = "regular-newtonian";

    // Interior zero of B^x + a = 0 on x > 0:
    let singularity = {type: null, x: null, xIsExact: null};
    if (!degenerate && hasRank2InteriorRoot(a, B)) {
      const xc = rank2SingularityX(a, B);
      if (xc !== null) {
        const type = c < 0 ? "pole"
          : (c === 0 ? null : (c < 1 ? "cusp" : (c === 1 ? "kink" : "differentiable-correction-zero")));
        if (type) singularity = {type, x: xc, xIsExact: isExactDyadicPowerRoot(B, xc, -a)};
      }
    }

    // Analytical stationary point of y'(x) (y''(x) = 0 <=> c * B^x + a = 0 <=> B^x = -a / c):
    // Evaluate dy = 1 + c * ln(B) * |t_* + a|^(c - 1) * sign(t_* + a) * t_* in 106-bit double-double
    // directly from t_* = -a / c so catastrophic float64 cancellation near y'(x_*) = 0 never flips the sign.
    let derivExtremum = null;
    if (!degenerate) {
      const xStar = rank2DerivExtremumX(a, B, c);
      if (xStar !== null) {
        const ddLnB = ddLog(B);
        const ddA = ddFrom(a);
        const ddC = ddFrom(c);
        const ddX = ddDiv(ddSub(ddLog(Math.abs(a)), ddLog(Math.abs(c))), ddLnB);
        const ddT = ddDiv(ddNeg(ddA), ddC);
        const ddCMinus1 = ddSub(ddC, [1.0, 0.0]);
        const ddSum = ddDiv(ddMul(ddA, ddCMinus1), ddC);
        const ddAbsSum = ddAbs(ddSum);
        const sgnSum = ddSum[0] > 0 ? 1.0 : -1.0;
        const logAbsTerm = (ddAbsSum[0] > 0 && ddT[0] > 0)
          ? (c - 1.0) * Math.log(ddAbsSum[0]) + Math.log(Math.abs(c)) + Math.log(Math.abs(ddLnB[0])) + Math.log(ddT[0])
          : NaN;

        let ddDy = null;
        if (Number.isFinite(logAbsTerm) && logAbsTerm < -650) {
          ddDy = [1.0, 0.0];
        } else if (Number.isFinite(logAbsTerm) && logAbsTerm <= 650) {
          let ddTerm;
          if (c === 2 && Math.abs(a) < 1e140) {
            ddTerm = ddMul(ddMul([-0.5, 0.0], ddMul(ddA, ddA)), ddLnB);
          } else {
            const ddPow = (Number.isInteger(c) && Math.abs(c - 1) <= 64)
              ? ddPowInt(ddAbsSum, c - 1)
              : ddExp(ddMul(ddCMinus1, ddLogDD(ddAbsSum)));
            ddTerm = ddMul(ddMul(ddC, ddLnB), ddMul(ddPow, ddMul(ddFrom(sgnSum), ddT)));
          }
          if (Number.isFinite(ddTerm[0])) {
            ddDy = ddAdd([1.0, 0.0], ddTerm);
          }
        }

        let dyVal;
        let slopeVal;
        let dySignUncertain = false;
        let negativeSlope = false;
        if (ddDy !== null) {
          dyVal = normalizeZero(ddDy[0] + ddDy[1]);
          dySignUncertain = Math.abs(ddDy[0]) <= 1e-28;
          const logAbsPowC = ddAbsSum[0] > 0 ? c * Math.log(ddAbsSum[0]) : NaN;
          if (Number.isFinite(logAbsPowC) && logAbsPowC <= -690) {
            slopeVal = dyVal;
          } else if (Number.isFinite(logAbsPowC) && logAbsPowC < 690) {
            const ddPowC = (Number.isInteger(c) && Math.abs(c) <= 64)
              ? ddPowInt(ddAbsSum, c)
              : ddExp(ddMul(ddC, ddLogDD(ddAbsSum)));
            const ddY = ddAdd(ddPowC, ddX);
            if (ddY[0] > 0 && Number.isFinite(ddY[0])) {
              const ddSlope = ddDiv(ddMul(ddX, ddDy), ddY);
              slopeVal = normalizeZero(ddSlope[0] + ddSlope[1]);
            }
          }
          if (slopeVal === undefined) {
            const ptStar = evaluateRank2(xStar, [a, b, c]);
            slopeVal = dyVal === 0 ? 0 : ptStar.slope;
          }
          negativeSlope = !dySignUncertain && (
            (Number.isFinite(dyVal) && dyVal < 0) ||
            (slopeVal !== null && Number.isFinite(slopeVal) && slopeVal < 0)
          );
        } else {
          const ptStar = evaluateRank2(xStar, [a, b, c]);
          dyVal = ptStar.dy;
          slopeVal = ptStar.slope;
          negativeSlope = !ptStar.singular && (
            (ptStar.slope !== null && Number.isFinite(ptStar.slope) && ptStar.slope < 0) ||
            (ptStar.dy !== null && Number.isFinite(ptStar.dy) && ptStar.dy < 0)
          );
        }

        derivExtremum = {
          x: xStar,
          xIsExact: isExactDyadicRatioPowerRoot(B, xStar, Math.abs(a), Math.abs(c)),
          dy: dyVal,
          slope: slopeVal,
          negativeSlope,
          dySignUncertain
        };
      }
    }

    const refutesSPlus = !degenerate && actualSPlus !== printedSPlus;
    const refutesSMinus = !degenerate && actualSMinus !== printedSMinus;
    // For every interior Rank 2 cusp (0 < c < 1, B^xc + a = 0), |B^x + a|^c drops
    // vertically to 0 from the left, so y'(x) -> -Infinity and s(x) -> -Infinity as x -> xc^-.
    const hasAnalyticalNegSlopeCusp = !degenerate && singularity.type === "cusp" && singularity.x !== null;
    // For every interior Rank 2 pole (c < 0, B^xc + a = 0), |B^x + a|^c drops
    // vertically from +Infinity on the right, so y'(x) -> -Infinity and s(x) -> -Infinity as x -> xc^+.
    const hasAnalyticalNegSlopePole = !degenerate && singularity.type === "pole" && singularity.x !== null;

    return {
      params: [a, b, c],
      B,
      cLnB,
      cLnBSign,
      cLnBStatus,
      cLnBIsExact,
      degenerate,
      identicalLinear,
      constantOffset,
      blowsUp,
      subtleNonBlowup,
      regime,
      lowXRegime,
      highXRegime,
      highOffset,
      highOffsetStatus,
      highOffsetIsExact,
      y0,
      y0Status,
      y0IsExact,
      actualSMinus,
      printedSMinus,
      refutesSMinus,
      actualSPlus,
      printedSPlus,
      refutesSPlus,
      singularity,
      derivExtremum,
      hasAnalyticalNegSlopeCusp,
      hasAnalyticalNegSlopePole
    };
  }

  function formatExplainNum(v, digits = 4) {
    if (v === null || v === undefined) return "—";
    if (v === Infinity) return "+∞";
    if (v === -Infinity) return "−∞";
    if (v === 0) return "0";
    const abs = Math.abs(v);
    const raw = (abs >= 1e5 || (abs > 0 && abs < 1e-4))
      ? v.toExponential(2)
      : String(Number(v.toFixed(digits)));
    return raw.replace(/-/g, "−");
  }

  function formatDistinctFrom(v, ref, minDigits = 4) {
    if (v === null || v === undefined || !Number.isFinite(v) || v === ref) {
      return formatExplainNum(v, minDigits);
    }
    const abs = Math.abs(v);
    if (abs >= 1e5 || (abs > 0 && abs < 1e-4)) {
      return formatExplainNum(v, minDigits);
    }
    for (let d = minDigits; d <= 16; d++) {
      const rounded = Number(v.toFixed(d));
      if (rounded !== ref) {
        return String(rounded).replace(/-/g, "−");
      }
    }
    return String(v).replace(/-/g, "−");
  }

  function eqOrApprox(val, formatted, isExact = true) {
    if (!Number.isFinite(val)) return " = ";
    if (isExact === false) return " ≈ ";
    const parsed = Number(String(formatted).replace(/−/g, "-"));
    return parsed === val ? " = " : " ≈ ";
  }

  function formatSingularityX(x) {
    if (x === null || x === undefined) return "—";
    const abs = Math.abs(x);
    if (abs >= 1e5 || (abs > 0 && abs < 1e-4)) return formatExplainNum(x, 6);
    return x.toFixed(6);
  }

  function formatBoundedValue(val, status, digits, lang = "en") {
    const zh = lang === "zh";
    if (status === "overflow") {
      return zh ? "有限（超出 Number.MAX_VALUE，float64 上溢）" : "finite (> Number.MAX_VALUE, float64 overflow)";
    }
    if (status === "underflow") {
      return zh ? "> 0（float64 下溢）" : "> 0 (float64 underflow)";
    }
    return formatExplainNum(val, digits);
  }

  function formatEqBounded(lhs, val, status, digits, lang = "en", isExact = true) {
    const zh = lang === "zh";
    if (status === "overflow") {
      return zh
        ? lhs + " 有限（超出 Number.MAX_VALUE，float64 上溢）"
        : lhs + " finite (> Number.MAX_VALUE, float64 overflow)";
    }
    if (status === "underflow") {
      return zh
        ? lhs + " > 0（float64 下溢）"
        : lhs + " > 0 (float64 underflow)";
    }
    const formatted = formatExplainNum(val, digits);
    return lhs + eqOrApprox(val, formatted, isExact) + formatted;
  }

  function formatHighTail(highOffset, highOffsetStatus, lang = "en") {
    const zh = lang === "zh";
    if (highOffsetStatus === "overflow") {
      return zh
        ? "x + |θ₀|^θ₂（有限常数，超出 Number.MAX_VALUE，float64 上溢）"
        : "x + |θ₀|^θ₂ (finite > Number.MAX_VALUE, float64 overflow)";
    }
    if (highOffsetStatus === "underflow") {
      return zh ? "x + |θ₀|^θ₂（> 0，float64 下溢）" : "x + |θ₀|^θ₂ (> 0, float64 underflow)";
    }
    if (highOffset === 0) return "x";
    return "x + " + formatExplainNum(highOffset, 4);
  }

  function formatCLnBClause(info, lang = "en") {
    const zh = lang === "zh";
    if (info.cLnB === null || info.cLnBStatus === "undefined") return "c·ln|θ₁| = —";
    if (info.cLnBStatus === "underflow") {
      if (info.cLnBSign > 0) {
        return zh ? "c·ln|θ₁| > 0（float64 下溢）" : "c·ln|θ₁| > 0 (float64 underflow)";
      }
      if (info.cLnBSign < 0) {
        return zh ? "c·ln|θ₁| < 0（float64 下溢）" : "c·ln|θ₁| < 0 (float64 underflow)";
      }
    }
    const cLnBStr = formatDistinctFrom(info.cLnB, 0, 4);
    const signCmp = info.cLnBSign < 0 ? " < 0" : info.cLnBSign > 0 ? " > 0" : "";
    return "c·ln|θ₁|" + eqOrApprox(info.cLnB, cLnBStr, info.cLnBIsExact) + cLnBStr + signCmp;
  }

  // Single authoritative EN/ZH explanation builder driven strictly by classifyRank2().
  function describeRank2(info, lang = "en") {
    const zh = lang === "zh";
    const [a, , c] = info.params;
    const aStr = fmtParamExact(a);
    const bStr = fmtParamExact(info.B);
    const cStr = fmtParamExact(c);
    const smStr = fmtParamExact(info.actualSMinus);
    const spStr = fmtParamExact(info.actualSPlus);
    const y0Eq = formatEqBounded("y(0⁺)", info.y0, info.y0Status, 6, lang, info.y0IsExact);
    const y0ValStr = formatBoundedValue(info.y0, info.y0Status, 6, lang);
    const cLnBClause = formatCLnBClause(info, lang);
    const highTailStr = formatHighTail(info.highOffset, info.highOffsetStatus, lang);
    const offValStr = formatExplainNum(info.highOffset, 4);
    const offOp = eqOrApprox(info.highOffset, offValStr, info.highOffsetIsExact);
    const offClause = info.highOffsetStatus === "overflow"
      ? (zh ? "|θ₀|^θ₂ 有限（超出 Number.MAX_VALUE，float64 上溢）" : "|θ₀|^θ₂ finite (> Number.MAX_VALUE, float64 overflow)")
      : info.highOffsetStatus === "underflow"
        ? (zh ? "|θ₀|^θ₂ > 0（float64 下溢）" : "|θ₀|^θ₂ > 0 (float64 underflow)")
        : (zh ? "|θ₀|^θ₂" + offOp + offValStr : "|θ₀|^θ₂" + offOp + offValStr + " finite");

    if (info.degenerate) {
      const reason = info.B === 0
        ? (zh ? "θ₁ = 0、θ₀ = 0 且 θ₂ < 0" : "θ₁ = 0, θ₀ = 0, and θ₂ < 0")
        : (zh ? "|θ₁| = 1、θ₀ = −1 且 θ₂ < 0" : "|θ₁| = 1, θ₀ = −1, and θ₂ < 0");
      return {
        note: zh
          ? "退化零底数与负指数（" + reason + "）：对全部 x > 0，y(x) = +∞ 无定义。"
          : "Degenerate zero base with negative exponent (" + reason + "): y(x) = +∞ is undefined for all x > 0.",
        caption: zh
          ? "当前排名 2 参数（" + reason + "）在全部 x > 0 上奇异无定义。"
          : "Rank 2 custom parameters (" + reason + ") are singular everywhere on x > 0."
      };
    }

    if (info.lowXRegime === "identity-linear-unit-base") {
      return {
        note: zh
          ? "表 B1 低端斜率反例：|θ₁| = 1、θ₀ = −1 且 θ₂ = " + cStr + " > 0 使 ||θ₁|ˣ + θ₀|^θ₂ 恒为 0，模型退化为恒等式 y(x) = x（y(0⁺) = 0，s₋ = 1，s₊ = 1），反驳无条件 s₋ = 0。"
          : "Counterexample to Table B1 s₋: |θ₁| = 1, θ₀ = −1, and θ₂ = " + cStr + " > 0 make ||θ₁|ˣ + θ₀|^θ₂ = 0 identically, reducing the model to y(x) = x (y(0⁺) = 0, s₋ = 1, s₊ = 1) and refuting unconditional s₋ = 0.",
        caption: zh
          ? "恒等线性退化 y(x) = x（|θ₁| = 1，θ₀ = −1，θ₂ > 0）：y(0⁺) = 0，s₋ = 1，s₊ = 1（反驳表 B1 的 s₋ = 0）。"
          : "Identical linear reduction y(x) = x (|θ₁| = 1, θ₀ = −1, θ₂ > 0): y(0⁺) = 0, s₋ = 1, s₊ = 1 (refutes Table B1 s₋ = 0)."
      };
    }

    if (info.lowXRegime === "identity-linear-zero-base") {
      return {
        note: zh
          ? "表 B1 低端斜率反例：θ₁ = 0、θ₀ = 0 且 θ₂ = " + cStr + " > 0 使 |0ˣ + 0|^θ₂ 在 x > 0 上恒为 0，模型退化为恒等式 y(x) = x（y(0⁺) = 0，s₋ = 1，s₊ = 1），反驳无条件 s₋ = 0。"
          : "Counterexample to Table B1 s₋: θ₁ = 0, θ₀ = 0, and θ₂ = " + cStr + " > 0 make |0ˣ + 0|^θ₂ = 0 identically on x > 0, reducing the model to y(x) = x (y(0⁺) = 0, s₋ = 1, s₊ = 1) and refuting unconditional s₋ = 0.",
        caption: zh
          ? "恒等线性退化 y(x) = x（θ₁ = 0，θ₀ = 0，θ₂ > 0）：y(0⁺) = 0，s₋ = 1，s₊ = 1（反驳表 B1 的 s₋ = 0）。"
          : "Identical linear reduction y(x) = x (θ₁ = 0, θ₀ = 0, θ₂ > 0): y(0⁺) = 0, s₋ = 1, s₊ = 1 (refutes Table B1 s₋ = 0)."
      };
    }

    const parts = [];
    // Low-x clause
    if (info.lowXRegime === "zero-cancellation-pole") {
      parts.push(zh
        ? "表 B1 低端斜率反例：θ₀ = −1 在 x → 0⁺ 处抵消 |θ₁|⁰ = 1，且 θ₂ = " + cStr + " < 0，导致零重子极点 y(0⁺) = +∞ 与 s₋ = c = " + smStr + "（反驳无条件 0）。"
        : "Counterexample to Table B1 s₋: θ₀ = −1 cancels |θ₁|⁰ = 1 as x → 0⁺ with θ₂ = " + cStr + " < 0, producing a zero-baryon pole y(0⁺) = +∞ and s₋ = c = " + smStr + " (refuting unconditional 0).");
    } else if (info.lowXRegime === "zero-cancellation-vanish") {
      parts.push(zh
        ? "表 B1 低端斜率反例：θ₀ = −1 在 x → 0⁺ 处抵消 |θ₁|⁰ = 1，且 θ₂ = " + cStr + " > 0，使 y(0⁺) = 0 且 s₋ = min(c, 1) = " + smStr + "（反驳无条件 0）。"
        : "Counterexample to Table B1 s₋: θ₀ = −1 cancels |θ₁|⁰ = 1 as x → 0⁺ with θ₂ = " + cStr + " > 0, giving y(0⁺) = 0 and s₋ = min(c, 1) = " + smStr + " (refuting unconditional 0).");
    } else if (info.constantOffset) {
      const zeroZeroNote = (c === 0 && ((info.B === 0 && a === 0) || (info.B === 1 && a === -1)))
        ? (zh ? "（按 0⁰ = 1 约定）" : " (under 0⁰ = 1)")
        : "";
      const constOp = eqOrApprox(info.y0, y0ValStr, info.y0IsExact);
      const isFiniteY0 = info.y0Status === "exact" || info.y0Status === "inexact_binary64";
      const constExpr = isFiniteY0 ? "y(x)" + constOp + y0ValStr + " + x" : "y(x) = c₀ + x";
      parts.push(zh
        ? "常偏移直线模型 " + constExpr + zeroZeroNote + "：两端斜率与表 B1 一致（s₋ = 0，s₊ = 1），零重子加速度下的非零极限 " + y0Eq + "，无内部奇点。"
        : "Constant-offset linear model " + constExpr + zeroZeroNote + ": matches Table B1 limits (s₋ = 0, s₊ = 1) with zero-baryon floor " + y0Eq + " and no interior singularity.");
    }

    // High-x clause (when not already fully covered by constantOffset)
    if (!info.constantOffset) {
      if (info.highXRegime === "blowup-refutes-table-b1") {
        parts.push(zh
          ? "表 B1 高端斜率反例：|θ₁| = " + bStr + " ≤ 1 落入表 B1 的 s₊ = 1 分支，但 θ₀ = 0 且 θ₂ = " + cStr + " < 0 导致指数发散 s₊ = +∞（" + y0Eq + "，s₋ = " + smStr + "）。"
          : "Counterexample to Table B1 s₊: |θ₁| = " + bStr + " ≤ 1 satisfies Table B1's printed s₊ = 1 branch, yet θ₀ = 0 and θ₂ = " + cStr + " < 0 yield exponential blow-up s₊ = +∞ (" + y0Eq + ", s₋ = " + smStr + ").");
      } else if (info.highXRegime === "blowup-matches-table-b1") {
        parts.push(zh
          ? "高端指数发散（与表 B1 一致，s₊ = +∞）：|θ₁| = " + bStr + " > 1 且 θ₂ = " + cStr + " > 0 使 " + cLnBClause + " 并驱动指数增长；" +
            (info.refutesSMinus ? "" : "低端 s₋ = " + smStr + "，" + y0Eq + "。")
          : "Exponential blow-up matching Table B1 (s₊ = +∞): |θ₁| = " + bStr + " > 1 and θ₂ = " + cStr + " > 0 give " + cLnBClause + "; " +
            (info.refutesSMinus ? "" : "low-x limit has s₋ = " + smStr + " and " + y0Eq + "."));
      } else if (info.highXRegime === "subtle-non-blowup") {
        parts.push(zh
          ? "微妙的非发散情形：虽然 " + cLnBClause + "，但 θ₀ = " + aStr + " ≠ 0 使 |θ₁|ˣ → 0 后余下有限常数 " + offClause + "，故高端 s₊ = 1（渐近于 " + highTailStr + "）" +
            (info.refutesSMinus ? "。" : "，且 " + y0Eq + "、s₋ = 0。")
          : "Subtle non-blowup: although " + cLnBClause + ", θ₀ = " + aStr + " ≠ 0 keeps ||θ₁|ˣ + θ₀|^θ₂ → " + offClause + ", so s₊ = 1 (approaches " + highTailStr + ")" +
            (info.refutesSMinus ? "." : " with " + y0Eq + " and s₋ = 0."));
      } else if (!info.refutesSMinus) {
        parts.push(zh
          ? "两端斜率与表 B1 一致（s₋ = " + smStr + "，s₊ = " + spStr + "）：" + cLnBClause + "，零重子加速度下的非零极限 " + y0Eq + "，高端渐近于 " + highTailStr + "。"
          : "Matches Table B1 limits (s₋ = " + smStr + ", s₊ = " + spStr + "): " + cLnBClause + ", zero-baryon floor " + y0Eq + ", approaching " + highTailStr + " at high x.");
      } else {
        parts.push(zh
          ? "高端保持牛顿斜率 s₊ = 1（渐近于 " + highTailStr + "）。"
          : "High-x tail remains Newtonian with s₊ = 1 (approaching " + highTailStr + ").");
      }

      if (info.singularity.x !== null) {
        const sLbl = singularityLabel(info.singularity.type, lang);
        const sxStr = formatSingularityX(info.singularity.x);
        const sxOp = eqOrApprox(info.singularity.x, sxStr, info.singularity.xIsExact);
        const corrClarify = info.singularity.type === "differentiable-correction-zero"
          ? (zh ? "（y(x₀) = x₀，仅附加修正项归零）" : " (y(x₀) = x₀; only the additive correction term vanishes)")
          : "";
        parts.push(zh
          ? "在 x" + sxOp + sxStr + " 处存在内部" + sLbl + corrClarify + "。"
          : "Interior " + sLbl + " at x" + sxOp + sxStr + corrClarify + ".");
      }

      if (info.derivExtremum && info.derivExtremum.negativeSlope) {
        const exXStr = formatSingularityX(info.derivExtremum.x);
        const exXOp = eqOrApprox(info.derivExtremum.x, exXStr, info.derivExtremum.xIsExact);
        const exDyStr = formatExplainNum(info.derivExtremum.dy, 4);
        const exSlopeStr = formatExplainNum(info.derivExtremum.slope, 4);
        parts.push(zh
          ? "在 x" + exXOp + exXStr + " 附近存在非单调负斜率区间（s < 0，y′ < 0；y′ ≈ " + exDyStr + "，s ≈ " + exSlopeStr + "）。"
          : "Non-monotone negative-slope interval (s < 0, y′ < 0) around x" + exXOp + exXStr + " (y′ ≈ " + exDyStr + ", s ≈ " + exSlopeStr + ").");
      }
    }

    const note = parts.join(zh ? "" : " ");

    // Concise plot caption built from the exact same classification
    let caption;
    const singSuffix = info.singularity.x !== null
      ? (() => {
          const sxStr = formatSingularityX(info.singularity.x);
          const sxOp = eqOrApprox(info.singularity.x, sxStr, info.singularity.xIsExact);
          const corrNote = info.singularity.type === "differentiable-correction-zero"
            ? (zh ? "（y(x₀) = x₀）" : " (y(x₀) = x₀)")
            : "";
          return zh
            ? "，内部" + singularityLabel(info.singularity.type, "zh") + "位于 x" + sxOp + sxStr + corrNote
            : "; interior " + singularityLabel(info.singularity.type, "en") + " at x" + sxOp + sxStr + corrNote;
        })()
      : "";
    if (info.refutesSPlus) {
      caption = zh
        ? "自定义排名 2 高端指数发散：s₊ = +∞（反驳表 B1 的 s₊ = 1）；" + y0Eq + "，s₋ = " + smStr + "。"
        : "Custom Rank 2 blows up exponentially: s₊ = +∞ (refutes Table B1 s₊ = 1); " + y0Eq + ", s₋ = " + smStr + ".";
    } else if (info.lowXRegime === "zero-cancellation-pole") {
      caption = zh
        ? "自定义排名 2 在 x → 0⁺ 处出现零重子极点 y(0⁺) = +∞，s₋ = c = " + smStr + "（反驳表 B1 无条件 0）；高端 s₊ = " + spStr + "。"
        : "Custom Rank 2 has a zero-baryon pole y(0⁺) = +∞ with s₋ = c = " + smStr + " (refutes Table B1 unconditional 0); high-x s₊ = " + spStr + ".";
    } else if (info.lowXRegime === "zero-cancellation-vanish") {
      caption = zh
        ? "自定义排名 2 在 x → 0⁺ 处归零且 s₋ = min(c, 1) = " + smStr + "（反驳表 B1 无条件 0）；高端 s₊ = " + spStr + "。"
        : "Custom Rank 2 vanishes at x → 0⁺ with s₋ = min(c, 1) = " + smStr + " (refutes Table B1 unconditional 0); high-x s₊ = " + spStr + ".";
    } else if (info.highXRegime === "blowup-matches-table-b1") {
      caption = zh
        ? "自定义排名 2 指数发散（|θ₁| > 1 且 θ₂ > 0）：s₊ = +∞，s₋ = " + smStr + singSuffix + "。"
        : "Custom Rank 2 blows up exponentially (|θ₁| > 1, θ₂ > 0): s₊ = +∞, s₋ = " + smStr + singSuffix + ".";
    } else if (info.subtleNonBlowup) {
      caption = zh
        ? "非发散对照：尽管 " + cLnBClause + "，但高端 s₊ = 1（渐近于 " + highTailStr + "）" + singSuffix + "。"
        : "Subtle non-blowup: " + cLnBClause + " yet s₊ = 1 (approaches " + highTailStr + ")" + singSuffix + ".";
    } else if (info.singularity.x !== null) {
      const sLbl = singularityLabel(info.singularity.type, lang);
      const sxStr = formatSingularityX(info.singularity.x);
      const sxOp = eqOrApprox(info.singularity.x, sxStr, info.singularity.xIsExact);
      const corrNote = info.singularity.type === "differentiable-correction-zero"
        ? (zh ? "（y(x₀) = x₀）" : " (y(x₀) = x₀)")
        : "";
      caption = zh
        ? "自定义排名 2 在 x" + sxOp + sxStr + " 处存在内部" + sLbl + corrNote + "；" + y0Eq + "，s₋ = " + smStr + "，s₊ = " + spStr + "。"
        : "Custom Rank 2 interior " + sLbl + " at x" + sxOp + sxStr + corrNote + "; " + y0Eq + ", s₋ = " + smStr + ", s₊ = " + spStr + ".";
    } else if (info.constantOffset) {
      const constOp = eqOrApprox(info.y0, y0ValStr, info.y0IsExact);
      const isFiniteY0 = info.y0Status === "exact" || info.y0Status === "inexact_binary64";
      const constExpr = isFiniteY0 ? "y(x)" + constOp + y0ValStr + " + x" : "y(x) = c₀ + x（" + y0Eq + "）";
      const constExprEn = isFiniteY0 ? "y(x)" + constOp + y0ValStr + " + x" : "y(x) = c₀ + x (" + y0Eq + ")";
      caption = zh
        ? "常偏移直线 " + constExpr + "：s₋ = 0，s₊ = 1，无内部奇点。"
        : "Constant-offset line " + constExprEn + ": s₋ = 0, s₊ = 1, no interior singularity.";
    } else {
      caption = zh
        ? "自定义排名 2 无内部奇点：" + y0Eq + "，" + cLnBClause + "，s₋ = " + smStr + "，s₊ = " + spStr + "。"
        : "Custom Rank 2 with no interior singularity: " + y0Eq + ", " + cLnBClause + ", s₋ = " + smStr + ", s₊ = " + spStr + ".";
    }

    return {note, caption};
  }

  const RANK2_PRESETS = Object.freeze([
    Object.freeze({
      id: "fitted",
      params: Object.freeze([-0.99, 0.64, 0.36]),
      formula: "y = |0.64ˣ − 0.99|^0.36 + x"
    }),
    Object.freeze({
      id: "counterexample-splus",
      params: Object.freeze([0, 0.5, -1]),
      formula: "y = 2ˣ + x"
    }),
    Object.freeze({
      id: "subtle-non-blowup",
      params: Object.freeze([1, 0.5, -1]),
      formula: "y = x + 1 / (1 + 2⁻ˣ)"
    }),
    Object.freeze({
      id: "counterexample-sminus",
      params: Object.freeze([-1, Math.exp(-1), 0.5]),
      formula: "y = |e⁻ˣ − 1|^(1/2) + x"
    })
  ]);

  // Helper for exact root bisection (used for crossing intervals & Rank 10 deriv min).
  function bisect(fn, lo, hi, iters = 90) {
    let flo = fn(lo);
    let fhi = fn(hi);
    if (flo === 0) return lo;
    if (fhi === 0) return hi;
    if (flo * fhi > 0) throw new Error("Bisection bracket does not change sign");
    let a = lo, b = hi;
    for (let i = 0; i < iters; i++) {
      const mid = 0.5 * (a + b);
      const fm = fn(mid);
      if (fm === 0 || b - a <= 1e-15 * Math.max(1, Math.abs(mid))) return mid;
      if (flo * fm <= 0) {
        b = mid;
        fhi = fm;
      } else {
        a = mid;
        flo = fm;
      }
    }
    return 0.5 * (a + b);
  }

  const R1 = [0.84, -0.02, 0.38];
  const R2 = [-0.99, 0.64, 0.36];
  const R3 = [-140.0, 0.02, 0.14, 0.89];
  const R4 = [0.35, -0.02, 0.34];
  const R5 = [-0.30, 0.02, 0.42, 2.14];
  const R6 = [-0.02, 0.36];
  const R7 = [1.87, -0.52];
  const R8 = [-0.0018, 0.72];
  const R9 = [-0.22, -2.14];
  const R10 = [-0.53];

  const R2_CUSP = safeLog(0.99) / safeLog(0.64);
  const R9_POLE = Math.pow(0.22, -4);
  const R9_ASYMPTOTE = Math.pow(0.22, -2.14);

  // Rank 7 exact analytic derivative minimum: x = (1 + 1/sqrt(-theta1)) / ln(|theta0|)
  const R7_LN_B = Math.log(R7[0]);
  const R7_DMIN_X = (1.0 + 1.0 / Math.sqrt(-R7[1])) / R7_LN_B;
  const R7_DMIN_DY = Math.exp(R7[1] * (R7_DMIN_X * R7_LN_B - Math.log(R7_DMIN_X))) *
    R7[1] * (R7_LN_B - 1.0 / R7_DMIN_X) + 1.0;

  // Rank 10 exact global derivative minimum:
  // With p = -theta0 = 0.53 and t = x^(3/2), y''(x) = 0 reduces to the quadratic
  // (p + 2) t^2 - (4p + 11) t + 4(p - 1) = 2.53 t^2 - 13.12 t - 1.88 = 0,
  // which has a unique positive root t_* > 0, giving x_* = t_*^(2/3).
  const R10_P = -R10[0];
  const R10_DMIN_T = ((4.0 * R10_P + 11.0) + Math.sqrt((4.0 * R10_P + 11.0) ** 2 - 16.0 * (R10_P + 2.0) * (R10_P - 1.0))) /
    (2.0 * (R10_P + 2.0));
  const R10_DMIN_X = Math.pow(R10_DMIN_T, 2.0 / 3.0);
  const R10_DMIN_DY = R10_P * Math.pow(R10_DMIN_X, R10_P - 1.0) *
    Math.pow(1.0 + R10_DMIN_T, -R10_P - 1.0) * (1.0 - 0.5 * R10_DMIN_T) + 1.0;

  const EVALUATORS = {
    "rank-1": x => {
      const [t0, t1, t2] = R1;
      const d = t1 + x;
      const mag = Math.abs(d);
      const y = t0 * (Math.pow(mag, t2) + x);
      if (mag === 0) return {x, y, dy: null, boost: y / x, slope: null, singular: true};
      const sgn = d > 0 ? 1.0 : -1.0;
      const dy = t0 * (t2 * sgn * Math.pow(mag, t2 - 1.0) + 1.0);
      return {x, y, dy, boost: y / x, slope: (x * dy) / y, singular: false};
    },
    "rank-2": (x, opts) => evaluateRank2(x, R2, opts),
    "rank-3": x => {
      const [t0, t1, t2, t3] = R3;
      const u = t1 - x;
      const mag = Math.abs(u);
      const lnA = Math.log(Math.abs(t0));
      const exponent = Math.pow(mag, t2) - t3;
      const y = Math.exp(exponent * lnA);
      if (mag === 0) return {x, y, dy: null, boost: y / x, slope: null, singular: true};
      const sgn = u > 0 ? 1.0 : -1.0;
      const dExp = -t2 * sgn * Math.pow(mag, t2 - 1.0);
      const slope = -sgn * Math.exp(Math.log(x) + Math.log(t2 * lnA) + (t2 - 1.0) * Math.log(mag));
      if (!Number.isFinite(y)) {
        return {x, y: Infinity, dy: dExp >= 0 ? Infinity : -Infinity, boost: Infinity, slope, singular: false};
      }
      const dy = y * lnA * dExp;
      return {x, y, dy, boost: y / x, slope, singular: false};
    },
    "rank-4": x => {
      const [t0, t1, t2] = R4;
      const u = t0 * (t1 + x);
      const mag = Math.abs(u);
      const y = Math.pow(mag, t2) + x;
      if (mag === 0) return {x, y, dy: null, boost: y / x, slope: null, singular: true};
      const sgn = u > 0 ? 1.0 : -1.0;
      const dy = t2 * sgn * t0 * Math.pow(mag, t2 - 1.0) + 1.0;
      return {x, y, dy, boost: y / x, slope: (x * dy) / y, singular: false};
    },
    "rank-5": x => {
      const [t0, t1, t2, t3] = R5;
      const u = t1 - x;
      const magU = Math.abs(u);
      const inner = t0 - Math.pow(magU, t2);
      const magI = Math.abs(inner);
      const y = Math.pow(magI, t3);
      if (magU === 0) return {x, y, dy: null, boost: y / x, slope: null, singular: true};
      const sgnU = u > 0 ? 1.0 : -1.0;
      const dInner = t2 * sgnU * Math.pow(magU, t2 - 1.0);
      const sgnI = inner > 0 ? 1.0 : -1.0;
      const dy = t3 * sgnI * Math.pow(magI, t3 - 1.0) * dInner;
      return {x, y, dy, boost: y / x, slope: (x * dy) / y, singular: false};
    },
    "rank-6": x => {
      const [t0, t1] = R6;
      const u = t0 + x;
      const mag = Math.abs(u);
      const halfPow = 0.5 * Math.pow(mag, t1);
      const y = Math.sqrt(x) * Math.exp(halfPow);
      if (mag === 0) return {x, y, dy: null, boost: y / x, slope: null, singular: true};
      const sgn = u > 0 ? 1.0 : -1.0;
      const slope = 0.5 + 0.5 * x * t1 * sgn * Math.pow(mag, t1 - 1.0);
      if (!Number.isFinite(y)) return {x, y: Infinity, dy: Infinity, boost: Infinity, slope, singular: false};
      const dy = (y / x) * slope;
      return {x, y, dy, boost: y / x, slope, singular: false};
    },
    "rank-7": x => {
      const [t0, t1] = R7;
      const p = -t1;
      const L = Math.log(Math.abs(t0));
      const expFactor = Math.exp(-p * L * x);
      const term = Math.pow(x, p) * expFactor;
      const y = term + x;
      const dy = 1.0 + p * Math.pow(x, p - 1.0) * expFactor * (1.0 - L * x);
      const slope = (x + p * term * (1.0 - L * x)) / y;
      return {x, y, dy, boost: y / x, slope, singular: false};
    },
    "rank-8": x => {
      const [t0, t1] = R8;
      const u = t0 + x;
      const mag = Math.abs(u);
      const root = Math.sqrt(mag);
      const y = root + t1 * x;
      if (mag === 0) return {x, y, dy: null, boost: y / x, slope: null, singular: true};
      const sgn = u > 0 ? 1.0 : -1.0;
      const dy = (0.5 * sgn) / root + t1;
      return {x, y, dy, boost: y / x, slope: (x * dy) / y, singular: false};
    },
    "rank-9": (x, opts) => {
      const [t0, t1] = R9;
      if (opts && opts.atAnalyticalSingularity === true) {
        return {x, y: Infinity, dy: null, boost: Infinity, slope: null, singular: true};
      }
      const x14 = Math.pow(x, -0.25);
      let u = t0 + x14;
      const nearPole = Math.abs(u) < 1e-3;
      if (nearPole) {
        // Exact rationalized identity: x^(-1/4) - 0.22 = (6250000 - 14641*x) / (6250000 * x * (0.22 + x^(-1/4)) * (0.22^2 + x^(-1/2))).
        const {m, e} = float64ToDyadic(x);
        let numBig;
        let numE;
        if (e < 0) {
          numBig = (6250000n << BigInt(-e)) - 14641n * m;
          numE = e;
        } else {
          numBig = 6250000n - ((14641n * m) << BigInt(e));
          numE = 0;
        }
        const num = Number(numBig) * Math.pow(2, numE);
        const x12 = Math.pow(x, -0.5);
        u = num / (6250000 * x * (0.22 + x14) * (0.0484 + x12));
      }
      const mag = Math.abs(u);
      if (mag === 0) return {x, y: Infinity, dy: null, boost: Infinity, slope: null, singular: true};
      const y = Math.pow(mag, t1);
      if (!Number.isFinite(y)) return {x, y: Infinity, dy: null, boost: Infinity, slope: null, singular: true};
      const xPos14 = Math.pow(x, 0.25);
      const slopeDenom = nearPole ? u * xPos14 : 1.0 + t0 * xPos14;
      const slope = (-0.25 * t1) / slopeDenom;
      const boost = y / x;
      const dy = normalizeZero(slope * boost);
      return {x, y, dy, boost, slope, singular: false};
    },
    "rank-10": x => {
      // Factor powers of x cleanly to prevent overflow/underflow at extreme x (e.g. 1e-200 or 1e200):
      // y = x^p (1 + t)^(-p) + x for x <= 1 (t = x^(3/2)),
      // y = x^(-p/2) (1 + s)^(-p) + x for x > 1 (s = x^(-3/2)), with p = -theta0 = 0.53.
      const p = R10_P;
      if (x <= 1.0) {
        const t = x * Math.sqrt(x);
        const onePlusT = 1.0 + t;
        const factor = Math.pow(onePlusT, -p);
        const g = Math.pow(x, p) * factor;
        const y = g + x;
        const boost = Math.pow(x, p - 1.0) * factor + 1.0;
        const dy = p * Math.pow(x, p - 1.0) * Math.pow(onePlusT, -p - 1.0) * (1.0 - 0.5 * t) + 1.0;
        const xDg = g * (p * (1.0 - 0.5 * t) / onePlusT);
        const slope = (xDg + x) / y;
        return {x, y, dy, boost, slope, singular: false};
      }
      const sInv = Math.pow(x, -1.5);
      const onePlusS = 1.0 + sInv;
      const factor = Math.pow(onePlusS, -p);
      const g = Math.pow(x, -0.5 * p) * factor;
      const y = g + x;
      const boost = Math.pow(x, -0.5 * p - 1.0) * factor + 1.0;
      const dy = -p * Math.pow(x, -0.5 * p - 1.0) * Math.pow(onePlusS, -p - 1.0) * (0.5 - sInv) + 1.0;
      const xDg = -g * (p * (0.5 - sInv) / onePlusS);
      const slope = (xDg + x) / y;
      return {x, y, dy, boost, slope, singular: false};
    }
  };

  function evaluateModel(id, x, opts) {
    assertPositiveFinite(x, "x");
    if (typeof id !== "string" || !Object.prototype.hasOwnProperty.call(EVALUATORS, id)) {
      throw new RangeError("Unknown model id: " + id);
    }
    return EVALUATORS[id](x, opts);
  }

  // Compute exact sub-Newtonian crossings (y(x) = x) dynamically via bisection.
  const SUB_NEWTONIAN = {
    "rank-1": [
      [bisect(x => EVALUATORS["rank-1"](x).y - x, 0.01999, 0.02),
        bisect(x => EVALUATORS["rank-1"](x).y - x, 0.02, 0.02001)],
      [bisect(x => EVALUATORS["rank-1"](x).y - x, 10.0, 20.0), Infinity]
    ],
    "rank-2": [],
    "rank-3": [
      [bisect(x => EVALUATORS["rank-3"](x).y - x, 0.01999, 0.02),
        bisect(x => EVALUATORS["rank-3"](x).y - x, 0.02, 0.02001)]
    ],
    "rank-4": [],
    "rank-5": [
      [bisect(x => EVALUATORS["rank-5"](x).y - x, 5.0, 15.0), Infinity]
    ],
    "rank-6": [
      [bisect(x => EVALUATORS["rank-6"](x).y - x, 5.0, 15.0),
        bisect(x => EVALUATORS["rank-6"](x).y - x, 20.0, 40.0)]
    ],
    "rank-7": [],
    "rank-8": [
      [bisect(x => EVALUATORS["rank-8"](x).y - x, 0.00179, 0.0018),
        bisect(x => EVALUATORS["rank-8"](x).y - x, 0.0018, 0.00181)],
      [bisect(x => EVALUATORS["rank-8"](x).y - x, 5.0, 20.0), Infinity]
    ],
    "rank-9": [
      [bisect(x => EVALUATORS["rank-9"](x).y - x, 5.0, 15.0),
        bisect(x => EVALUATORS["rank-9"](x).y - x, 25.0, 50.0)],
      [bisect(x => EVALUATORS["rank-9"](x).y - x, 500.0, 1500.0), Infinity]
    ],
    "rank-10": []
  };

  // Sampled grid maximum over SPARC [0.00832, 65.4] with cusp probes and
  // bisected stationary points where d/d(ln x) ln(y_model / y_MLS) = s_model - s_MLS = 0.
  function computeMaxDex(id) {
    if (typeof id !== "string" || !Object.prototype.hasOwnProperty.call(EVALUATORS, id)) {
      throw new RangeError("Unknown model id: " + id);
    }
    const model = MODEL_MAP[id];
    const fn = EVALUATORS[id];
    const n = 2000;
    const lo = SPARC_RANGE.min;
    const hi = SPARC_RANGE.max;
    const ratio = hi / lo;
    const grid = [];
    for (let i = 0; i < n; i++) {
      grid.push(lo * Math.pow(ratio, i / (n - 1)));
    }
    const xc = model.singularity.x;
    const evalCache = grid.map(x => fn(x));

    function maxAgainst(g0) {
      let mx = 0;
      function consider(x, opts) {
        const y = fn(x, opts).y;
        if (!(y > 0) || !Number.isFinite(y)) return;
        const d = Math.abs(Math.log10(y / mlsValue(x, g0)));
        if (d > mx) mx = d;
      }
      for (let i = 0; i < grid.length; i++) {
        const y = evalCache[i].y;
        if (y > 0 && Number.isFinite(y)) {
          const d = Math.abs(Math.log10(y / mlsValue(grid[i], g0)));
          if (d > mx) mx = d;
        }
        if (i + 1 < grid.length) {
          const x0 = grid[i];
          const x1 = grid[i + 1];
          if (xc !== null && x0 <= xc && xc <= x1) continue;
          const s0 = evalCache[i].slope;
          const s1 = evalCache[i + 1].slope;
          if (s0 !== null && s1 !== null && Number.isFinite(s0) && Number.isFinite(s1)) {
            const gA = s0 - mlsSlope(x0, g0);
            const gB = s1 - mlsSlope(x1, g0);
            if (gA * gB < 0) {
              const xStar = bisect(x => fn(x).slope - mlsSlope(x, g0), x0, x1, 60);
              consider(xStar);
            }
          }
        }
      }
      if (xc !== null && xc >= lo && xc <= hi) {
        consider(xc, {atAnalyticalSingularity: true});
        if (xc * (1 - 1e-10) >= lo) consider(xc * (1 - 1e-10));
        if (xc * (1 + 1e-10) <= hi) consider(xc * (1 + 1e-10));
      }
      return mx;
    }

    return {unit: maxAgainst(1.0), fit: maxAgainst(1.13)};
  }

  const RAW_MODELS = [
    {
      id: "rank-1", rank: 1,
      formula: "y = θ₀(|θ₁ + x|^θ₂ + x)",
      formulaAscii: "theta0 * (|theta1 + x|^theta2 + x)",
      complexity: 9,
      probability: 9.3e-1, probabilityText: "9.3×10⁻¹",
      params: R1, paramLabels: ["θ₀", "θ₁", "θ₂"],
      dl: {resid: -1279.1, func: 14.5, param: 14.0, total: -1250.6},
      tableB1: {sMinus: "0", sPlus: "θ₂ (θ₂ ≥ 1) else 1"},
      fittedLimits: {y0: 0.84 * Math.pow(0.02, 0.38), sMinus: 0, sPlus: 1, highBoost: 0.84},
      singularity: {type: "cusp", x: 0.02, xIsExact: true},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-2", rank: 2,
      formula: "y = ||θ₁|ˣ + θ₀|^θ₂ + x",
      formulaAscii: "||theta1|^x + theta0|^theta2 + x",
      complexity: 9,
      probability: 6.4e-2, probabilityText: "6.4×10⁻²",
      params: R2, paramLabels: ["θ₀", "θ₁", "θ₂"],
      dl: {resid: -1279.9, func: 12.5, param: 19.6, total: -1247.9},
      tableB1: {sMinus: "0", sPlus: "1 if |θ₁| ≤ 1 or (|θ₁| > 1, θ₂ ≤ 0) else ∞"},
      fittedLimits: {y0: Math.pow(0.01, 0.36), sMinus: 0, sPlus: 1, highBoost: 1},
      singularity: {type: "cusp", x: R2_CUSP, xIsExact: false},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-3", rank: 3,
      formula: "y = |θ₀|^(|θ₁ − x|^θ₂ − θ₃)",
      formulaAscii: "|theta0|^(|theta1 - x|^theta2 - theta3)",
      complexity: 9,
      probability: 2.0e-3, probabilityText: "2.0×10⁻³",
      params: R3, paramLabels: ["θ₀", "θ₁", "θ₂", "θ₃"],
      dl: {resid: -1276.4, func: 12.5, param: 19.5, total: -1244.4},
      tableB1: {sMinus: "0", sPlus: "∞ (|θ₀| > 1, θ₂ > 0); −∞ (0 < |θ₀| < 1, θ₂ > 0); 0 otherwise"},
      fittedLimits: {y0: Math.pow(140, Math.pow(0.02, 0.14) - 0.89), sMinus: 0, sPlus: Infinity, highBoost: Infinity},
      singularity: {type: "cusp", x: 0.02, xIsExact: true},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-4", rank: 4,
      formula: "y = |θ₀(θ₁ + x)|^θ₂ + x",
      formulaAscii: "|theta0 * (theta1 + x)|^theta2 + x",
      complexity: 9,
      probability: 1.4e-4, probabilityText: "1.4×10⁻⁴",
      params: R4, paramLabels: ["θ₀", "θ₁", "θ₂"],
      dl: {resid: -1268.9, func: 14.5, param: 12.7, total: -1241.7},
      tableB1: {sMinus: "0", sPlus: "θ₂ (θ₂ ≥ 1) else 1"},
      fittedLimits: {y0: Math.pow(0.35 * 0.02, 0.34), sMinus: 0, sPlus: 1, highBoost: 1},
      singularity: {type: "cusp", x: 0.02, xIsExact: true},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-5", rank: 5,
      formula: "y = |θ₀ − |θ₁ − x|^θ₂|^θ₃",
      formulaAscii: "|theta0 - |theta1 - x|^theta2|^theta3",
      complexity: 9,
      probability: 1.0e-5, probabilityText: "1.0×10⁻⁵",
      params: R5, paramLabels: ["θ₀", "θ₁", "θ₂", "θ₃"],
      dl: {resid: -1271.1, func: 12.5, param: 19.5, total: -1239.1},
      tableB1: {sMinus: "0", sPlus: "θ₂θ₃ (θ₂ ≥ 0) else 0"},
      fittedLimits: {y0: Math.pow(0.30 + Math.pow(0.02, 0.42), 2.14), sMinus: 0, sPlus: 0.42 * 2.14, highBoost: 0},
      singularity: {type: "cusp", x: 0.02, xIsExact: true},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-6", rank: 6,
      formula: "y = √x · exp(|θ₀ + x|^θ₁ / 2)",
      formulaAscii: "sqrt(x) * exp(|theta0 + x|^theta1 / 2)",
      complexity: 9,
      probability: 1.5e-9, probabilityText: "1.5×10⁻⁹",
      params: R6, paramLabels: ["θ₀", "θ₁"],
      dl: {resid: -1257.9, func: 17.5, param: 10.0, total: -1230.3},
      tableB1: {sMinus: "1/2", sPlus: "1/2 (θ₁ ≤ 0) else ∞"},
      fittedLimits: {y0: 0, sMinus: 0.5, sPlus: Infinity, highBoost: Infinity},
      singularity: {type: "cusp", x: 0.02, xIsExact: true},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: true, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-7", rank: 7,
      formula: "y = (|θ₀|ˣ / x)^θ₁ + x",
      formulaAscii: "(|theta0|^x / x)^theta1 + x",
      complexity: 9,
      probability: 2.4e-10, probabilityText: "2.4×10⁻¹⁰",
      params: R7, paramLabels: ["θ₀", "θ₁"],
      dl: {resid: -1250.6, func: 14.5, param: 7.6, total: -1228.5},
      tableB1: {
        sMinus: "−θ₁ (θ₁ ≥ −1) else 1",
        sPlus: "1 ((|θ₀| > 1, θ₁ ≤ 0) or (0 < |θ₀| < 1, θ₁ ≥ 0) or (|θ₀| = 1, θ₁ ≥ −1)); −θ₁ (|θ₀| = 1, θ₁ < −1); 1 + 0^θ₁ θ₁(−∞) (θ₀ = 0); ∞ otherwise"
      },
      fittedLimits: {y0: 0, sMinus: 0.52, sPlus: 1, highBoost: 1},
      singularity: {type: null, x: null, xIsExact: null},
      asymptoteHigh: null,
      derivativeMin: {x: R7_DMIN_X, dy: R7_DMIN_DY},
      criteria: {
        zeroFloor: true, globallySmooth: true, globallyMonotone: true,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: true, strictMondPass: false
      }
    },
    {
      id: "rank-8", rank: 8,
      formula: "y = √|θ₀ + x| + θ₁x",
      formulaAscii: "sqrt(|theta0 + x|) + theta1 * x",
      complexity: 8,
      probability: 1.8e-10, probabilityText: "1.8×10⁻¹⁰",
      params: R8, paramLabels: ["θ₀", "θ₁"],
      dl: {resid: -1245.6, func: 12.9, param: 4.5, total: -1228.2},
      tableB1: {sMinus: "0", sPlus: "1"},
      fittedLimits: {y0: Math.sqrt(0.0018), sMinus: 0, sPlus: 1, highBoost: 0.72},
      singularity: {type: "cusp", x: 0.0018, xIsExact: true},
      asymptoteHigh: null,
      derivativeMin: null,
      criteria: {
        zeroFloor: false, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-9", rank: 9,
      formula: "y = |θ₀ + x^(−1/4)|^θ₁",
      formulaAscii: "|theta0 + x^(-1/4)|^theta1",
      complexity: 8,
      probability: 9.6e-11, probabilityText: "9.6×10⁻¹¹",
      params: R9, paramLabels: ["θ₀", "θ₁"],
      dl: {resid: -1251.1, func: 14.3, param: 9.2, total: -1227.6},
      tableB1: {sMinus: "−θ₁ / 4", sPlus: "0"},
      fittedLimits: {y0: 0, sMinus: 2.14 / 4, sPlus: 0, highBoost: 0},
      singularity: {type: "pole", x: R9_POLE, xIsExact: false},
      asymptoteHigh: R9_ASYMPTOTE,
      derivativeMin: null,
      criteria: {
        zeroFloor: true, globallySmooth: false, globallyMonotone: false,
        globalSuperNewtonian: false, newtonianHighLimit: false,
        physicalPass: false, strictMondPass: false
      }
    },
    {
      id: "rank-10", rank: 10,
      formula: "y = (√x + 1/x)^θ₀ + x",
      formulaAscii: "(sqrt(x) + 1/x)^theta0 + x",
      complexity: 9,
      probability: 8.2e-11, probabilityText: "8.2×10⁻¹¹",
      params: R10, paramLabels: ["θ₀"],
      dl: {resid: -1248.3, func: 16.1, param: 4.8, total: -1227.4},
      tableB1: {sMinus: "−θ₀ (θ₀ ≥ −1) else 1", sPlus: "θ₀/2 (θ₀ ≥ 2) else 1"},
      fittedLimits: {y0: 0, sMinus: 0.53, sPlus: 1, highBoost: 1},
      singularity: {type: null, x: null, xIsExact: null},
      asymptoteHigh: null,
      derivativeMin: {x: R10_DMIN_X, dy: R10_DMIN_DY},
      criteria: {
        zeroFloor: true, globallySmooth: true, globallyMonotone: true,
        globalSuperNewtonian: true, newtonianHighLimit: true,
        physicalPass: true, strictMondPass: false
      }
    }
  ];

  const MODEL_MAP = Object.create(null);
  for (const m of RAW_MODELS) MODEL_MAP[m.id] = m;

  const MODELS = Object.freeze(RAW_MODELS.map(m => {
    const maxDex = computeMaxDex(m.id);
    const frozen = Object.freeze({
      ...m,
      params: Object.freeze([...m.params]),
      paramLabels: Object.freeze([...m.paramLabels]),
      dl: Object.freeze({...m.dl}),
      tableB1: Object.freeze({...m.tableB1}),
      fittedLimits: Object.freeze({...m.fittedLimits}),
      singularity: Object.freeze({...m.singularity}),
      derivativeMin: m.derivativeMin ? Object.freeze({...m.derivativeMin}) : null,
      subNewtonianIntervals: Object.freeze(SUB_NEWTONIAN[m.id].map(iv => Object.freeze([...iv]))),
      maxDex: Object.freeze(maxDex),
      criteria: Object.freeze({...m.criteria})
    });
    MODEL_MAP[m.id] = frozen;
    return frozen;
  }));

  const RANK_IDS = Object.freeze(MODELS.map(m => m.id));

  const MLS_UNIT = Object.freeze({
    id: "mls-unit",
    g0: 1.0,
    formula: "y = x / (1 − exp(−√x))",
    complexity: null,
    probability: null,
    dl: null,
    fittedLimits: Object.freeze({y0: 0, sMinus: 0.5, sPlus: 1, highBoost: 1}),
    maxDex: Object.freeze({
      unit: 0,
      fit: (() => {
        let mx = 0;
        const n = 2000;
        const r = SPARC_RANGE.max / SPARC_RANGE.min;
        for (let i = 0; i < n; i++) {
          const x = SPARC_RANGE.min * Math.pow(r, i / (n - 1));
          const d = Math.abs(Math.log10(mlsValue(x, 1.0) / mlsValue(x, 1.13)));
          if (d > mx) mx = d;
        }
        return mx;
      })()
    })
  });

  const MLS_FIT = Object.freeze({
    id: "mls-fit",
    g0: 1.13,
    formula: "y = x / (1 − exp(−√(x / 1.13)))",
    complexity: 9,
    probability: 6.7e-26,
    probabilityText: "6.7×10⁻²⁶",
    dl: Object.freeze({resid: -1212.8, func: 16.1, param: 3.9, total: -1192.7}),
    fittedLimits: Object.freeze({y0: 0, sMinus: 0.5, sPlus: 1, highBoost: 1}),
    maxDex: Object.freeze({unit: MLS_UNIT.maxDex.fit, fit: 0})
  });

  function getModel(id) {
    if (typeof id !== "string" || !Object.prototype.hasOwnProperty.call(MODEL_MAP, id)) {
      throw new RangeError("Unknown SPARC RAR model: " + id);
    }
    return MODEL_MAP[id];
  }

  // Generate log-spaced sampling segments over [xMin, xMax], splitting at a
  // singularity (cusp/pole) and injecting exact analytical crossing endpoints
  // so SVG paths cleanly resolve cusps, break at poles, and render narrow sub-Newtonian tails.
  function buildSampleSegments(evalFn, singularity, opts = {}) {
    const xMin = opts.xMin ?? PLOT_DOMAIN.min;
    const xMax = opts.xMax ?? PLOT_DOMAIN.max;
    const count = opts.count ?? 320;
    const intervals = opts.intervals ?? [];
    assertPositiveFinite(xMin, "xMin");
    assertPositiveFinite(xMax, "xMax");
    if (xMin >= xMax) throw new RangeError("xMin must be less than xMax");
    if (!Number.isInteger(count) || count < 8 || count > 4000) {
      throw new RangeError("count must be an integer between 8 and 4000");
    }

    const xs = [];
    const ratio = xMax / xMin;
    for (let i = 0; i < count; i++) {
      xs.push({x: xMin * Math.pow(ratio, i / (count - 1)), anchor: i === 0 || i === count - 1});
    }

    const xc = singularity && singularity.x;
    const sType = singularity && singularity.type;
    if (xc !== null && xc >= xMin && xc <= xMax) {
      const eps = sType === "pole"
        ? [1e-14, 1e-13, 1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2]
        : [1e-14, 1e-13, 1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 5e-3, 2e-2];
      for (const f of eps) {
        const xl = xc * (1 - f);
        const xr = xc * (1 + f);
        if (xl > xMin && xl < xc) xs.push({x: xl, anchor: false});
        if (xr > xc && xr < xMax) xs.push({x: xr, anchor: false});
      }
      if (sType === "cusp") {
        // Adjacent float64 probes around interior cusps so ultra-narrow negative-slope
        // neighborhoods (e.g. c = 0.97 at x = 1) are sampled down to 1 ULP.
        for (const xl of [xc * (1 - Number.EPSILON), xc * (1 - 0.5 * Number.EPSILON)]) {
          if (xl > xMin && xl < xc) xs.push({x: xl, anchor: false, singProbe: true});
        }
        const xr = xc * (1 + Number.EPSILON);
        if (xr > xc && xr < xMax) xs.push({x: xr, anchor: false, singProbe: true});
      }
      if (sType !== "pole") xs.push({x: xc, anchor: true, atSingularity: true});
    }

    // Explicitly sample analytical crossing endpoints and intermediate sub-interval points.
    for (const iv of intervals) {
      const a = Math.max(iv[0], xMin);
      const b = Math.min(iv[1], xMax);
      if (!(b > a)) continue;
      if (a > xMin) {
        xs.push({x: a, anchor: true});
        const aIn = a * (1 + 1e-7);
        if (aIn < b) xs.push({x: aIn, anchor: true});
      }
      if (b < xMax) {
        xs.push({x: b, anchor: true});
        const bIn = b * (1 - 1e-7);
        if (bIn > a) xs.push({x: bIn, anchor: true});
      }
      const subSteps = 6;
      for (let k = 1; k < subSteps; k++) {
        xs.push({x: a * Math.pow(b / a, k / subSteps), anchor: false});
      }
    }

    // Explicitly sample analytical derivative-extremum candidates (and tight neighbors)
    // before adaptive refinement so shallow/narrow negative-slope intervals are always bracketed.
    const extraPoints = opts.extraPoints ?? [];
    for (const xp of extraPoints) {
      if (typeof xp !== "number" || !Number.isFinite(xp) || !(xp >= xMin && xp <= xMax)) continue;
      if (sType === "pole" && xc !== null && Math.abs(xp - xc) <= 1e-15 * xc) continue;
      xs.push({x: xp, anchor: true});
      for (const f of [1e-4]) {
        const xl = xp * (1 - f);
        const xr = xp * (1 + f);
        if (xl > xMin && xl < xMax && !(sType === "pole" && xc !== null && Math.abs(xl - xc) <= 1e-15 * xc)) {
          xs.push({x: xl, anchor: false});
        }
        if (xr > xMin && xr < xMax && !(sType === "pole" && xc !== null && Math.abs(xr - xc) <= 1e-15 * xc)) {
          xs.push({x: xr, anchor: false});
        }
      }
    }

    xs.sort((u, v) => u.x - v.x);

    // Deduplicate adjacent identical x while always preserving exact anchor and 1-ULP cusp probes.
    const dedup = [];
    for (const item of xs) {
      if (dedup.length === 0) {
        dedup.push(item);
      } else {
        const prev = dedup[dedup.length - 1];
        const keepClose = item.singProbe || prev.singProbe || item.atSingularity || prev.atSingularity;
        if (keepClose ? item.x > prev.x : item.x - prev.x > 1e-15 * item.x) {
          dedup.push(item);
        } else if (item.atSingularity && !prev.atSingularity) {
          dedup[dedup.length - 1] = item;
        } else if (item.anchor && !prev.anchor && !prev.atSingularity) {
          dedup[dedup.length - 1] = item;
        }
      }
    }

    const segments = [];
    let current = [];
    for (const item of dedup) {
      const x = item.x;
      if (sType === "pole" && Math.abs(x - xc) <= 1e-15 * xc) {
        if (current.length) {
          segments.push(current);
          current = [];
        }
        continue;
      }
      if (sType === "pole" && current.length && current[current.length - 1].x < xc && x > xc) {
        segments.push(current);
        current = [];
      }
      const pt = evalFn(x, item.atSingularity ? {atAnalyticalSingularity: true} : undefined);
      current.push(pt);
    }
    if (current.length) segments.push(current);

    // Adaptive refinement around slope-zero crossings, steep transitions into/out of
    // the visible slope band, finite-to-overflow transitions, and each finite side approaching a singularity independently.
    const refinedSegments = segments.map(seg => {
      if (seg.length < 2) return seg;
      const out = [seg[0]];
      let budget = 200;
      function refinePair(p0, p1, depth) {
        const s0 = p0.slope;
        const s1 = p1.slope;
        const valid0 = s0 !== null && Number.isFinite(s0);
        const valid1 = s1 !== null && Number.isFinite(s1);
        const valid = valid0 && valid1;
        const oneSidedSing = valid0 !== valid1;
        const crossesZero = valid && ((s0 < 0 && s1 > 0) || (s0 > 0 && s1 < 0));
        const steepVisible = valid && Math.abs(s1 - s0) > 0.6 &&
          Math.max(s0, s1) >= -8.0 && Math.min(s0, s1) <= 3.0;
        const finiteSide = valid0 ? s0 : s1;
        const approachSing = oneSidedSing && finiteSide >= -8.0 && finiteSide <= 3.0;
        const finY0 = Number.isFinite(p0.y);
        const finY1 = Number.isFinite(p1.y);
        const oneSidedOverflow = finY0 !== finY1 &&
          ((finY0 && (p0.y < 1e16 || p0.boost < 1e16)) || (finY1 && (p1.y < 1e16 || p1.boost < 1e16)));
        if ((!crossesZero && !steepVisible && !approachSing && !oneSidedOverflow) || depth >= 7 || budget <= 0 || p1.x - p0.x <= 1e-15 * p0.x) {
          out.push(p1);
          return;
        }
        const xm = p1.x / p0.x < 1.01 ? 0.5 * (p0.x + p1.x) : Math.sqrt(p0.x * p1.x);
        if (!(xm > p0.x && xm < p1.x)) {
          out.push(p1);
          return;
        }
        const pm = evalFn(xm);
        budget--;
        const validM = !pm.singular && pm.slope !== null && Number.isFinite(pm.slope);
        if (!validM) {
          if (valid0) refinePair(p0, pm, depth + 1);
          else out.push(pm);
          if (valid1) refinePair(pm, p1, depth + 1);
          else out.push(p1);
          return;
        }
        refinePair(p0, pm, depth + 1);
        refinePair(pm, p1, depth + 1);
      }
      for (let i = 0; i < seg.length - 1; i++) {
        refinePair(seg[i], seg[i + 1], 0);
      }
      return out;
    });
    return refinedSegments;
  }

  function sampleCurve(id, opts) {
    const model = getModel(id);
    return buildSampleSegments((x, evalOpts) => evaluateModel(id, x, evalOpts), model.singularity, {
      ...(opts || {}),
      intervals: model.subNewtonianIntervals
    });
  }

  function sampleRank2Curve(params, opts) {
    const info = classifyRank2(params);
    if (info.degenerate) return [];
    const extraPoints = [];
    if (info.derivExtremum && info.derivExtremum.x !== null) {
      extraPoints.push(info.derivExtremum.x);
    }
    return buildSampleSegments((x, evalOpts) => evaluateRank2(x, params, evalOpts), info.singularity, {
      ...(opts || {}),
      extraPoints
    });
  }

  function sampleReference(kind, opts = {}) {
    const xMin = opts.xMin ?? PLOT_DOMAIN.min;
    const xMax = opts.xMax ?? PLOT_DOMAIN.max;
    const count = opts.count ?? 240;
    assertPositiveFinite(xMin, "xMin");
    assertPositiveFinite(xMax, "xMax");
    if (xMin >= xMax) throw new RangeError("xMin must be less than xMax");
    if (!Number.isInteger(count) || count < 8 || count > 4000) {
      throw new RangeError("count must be an integer between 8 and 4000");
    }
    const g0 = kind === "mls-fit" ? 1.13 : kind === "mls-unit" ? 1.0 : null;
    if (g0 === null) throw new RangeError("Unknown reference curve: " + kind);
    const pts = [];
    const ratio = xMax / xMin;
    for (let i = 0; i < count; i++) {
      const x = xMin * Math.pow(ratio, i / (count - 1));
      const y = mlsValue(x, g0);
      const dy = mlsDerivative(x, g0);
      const slope = mlsSlope(x, g0);
      pts.push({x, y, dy, boost: y / x, slope, singular: false});
    }
    return pts;
  }

  const PRESET_IDS = Object.freeze(RANK2_PRESETS.map(p => p.id));
  const HASH_NUM_RE = /^-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;

  // Shareable URL hash:
  //   #s1/<rank>/<view>
  //   #s1/rank-2/<view>/<preset>
  //   #s1/rank-2/<view>/custom/<a>/<b>/<c>
  function parseHash(rawHash) {
    if (typeof rawHash !== "string") return null;
    const trimmed = rawHash.trim();
    const customMatch = /^#s1\/rank-2\/(rar|boost|slope)\/custom\/([^/]+)\/([^/]+)\/([^/]+)$/.exec(trimmed);
    if (customMatch) {
      const view = customMatch[1];
      const rawNums = [customMatch[2], customMatch[3], customMatch[4]];
      if (!rawNums.every(tok => HASH_NUM_RE.test(tok))) return null;
      const params = rawNums.map(parseStrictFinite);
      if (params.some(v => v === null) || !isValidRank2CustomParams(params)) return null;
      return {rankId: "rank-2", view, preset: null, customParams: params};
    }
    const match = /^#s1\/(rank-(?:10|[1-9]))\/(rar|boost|slope)(?:\/([a-z-]+))?$/.exec(trimmed);
    if (!match) return null;
    const rankId = match[1];
    const view = match[2];
    const preset = match[3] || null;
    if (preset !== null) {
      if (rankId !== "rank-2" || !PRESET_IDS.includes(preset)) return null;
    }
    return {rankId, view, preset, customParams: null};
  }

  function formatHash(rankId, view, presetOrCustom = null) {
    getModel(rankId);
    if (!VIEWS.includes(view)) throw new RangeError("Unknown view: " + view);
    if (Array.isArray(presetOrCustom)) {
      if (rankId !== "rank-2") {
        throw new RangeError("Custom parameters are only supported for rank-2");
      }
      if (!isValidRank2CustomParams(presetOrCustom)) {
        throw new RangeError("Invalid custom Rank 2 parameters");
      }
      const encoded = presetOrCustom.map(v => String(normalizeZero(v)));
      return "#s1/rank-2/" + view + "/custom/" + encoded.join("/");
    }
    if (presetOrCustom !== null && presetOrCustom !== "fitted") {
      if (rankId !== "rank-2" || !PRESET_IDS.includes(presetOrCustom)) {
        throw new RangeError("Invalid Rank 2 preset: " + presetOrCustom);
      }
      return "#s1/" + rankId + "/" + view + "/" + presetOrCustom;
    }
    return "#s1/" + rankId + "/" + view;
  }

  function summaryTable() {
    const physicalPassCount = MODELS.filter(m => m.criteria.physicalPass).length;
    const strictMondPassCount = MODELS.filter(m => m.criteria.strictMondPass).length;
    const floorWeight = MODELS.filter(m => !m.criteria.zeroFloor).reduce((s, m) => s + m.probability, 0);
    const topTenWeight = MODELS.reduce((s, m) => s + m.probability, 0);
    const passingWeight = MODELS.filter(m => m.criteria.physicalPass).reduce((s, m) => s + m.probability, 0);
    return {
      paper: PAPER_URL,
      sparc_range: {...SPARC_RANGE},
      plot_domain: {...PLOT_DOMAIN},
      max_dex_method: MAX_DEX_METHOD,
      qualification: "Benchmark-defined global physical criteria evaluated on rounded Table 1 fits; not an empirical refutation of MOND.",
      counts: {
        total_models: MODELS.length,
        physical_pass: physicalPassCount,
        strict_mond_pass: strictMondPassCount,
        zero_baryon_floor_models: MODELS.filter(m => !m.criteria.zeroFloor).length
      },
      printed_weights: {
        floor_models: floorWeight,
        top_ten: topTenWeight,
        passing_models: passingWeight
      },
      models: MODELS.map(m => ({
        id: m.id,
        rank: m.rank,
        formula: m.formula,
        complexity: m.complexity,
        printed_probability: m.probability,
        params: [...m.params],
        dl: {...m.dl},
        table_b1: {...m.tableB1},
        fitted_limits: {...m.fittedLimits},
        singularity: jsonSingularity(m.singularity),
        asymptote_high: m.asymptoteHigh,
        derivative_min: m.derivativeMin ? {...m.derivativeMin} : null,
        sub_newtonian_intervals: m.subNewtonianIntervals.map(iv => [...iv]),
        max_dex_unit_mls: m.maxDex.unit,
        max_dex_fit_mls: m.maxDex.fit,
        criteria: {...m.criteria}
      })),
      baselines: {
        mls_unit: {
          id: MLS_UNIT.id,
          g0: MLS_UNIT.g0,
          formula: MLS_UNIT.formula,
          fitted_limits: {...MLS_UNIT.fittedLimits},
          max_dex_unit_mls: MLS_UNIT.maxDex.unit,
          max_dex_fit_mls: MLS_UNIT.maxDex.fit
        },
        mls_fit: {
          id: MLS_FIT.id,
          g0: MLS_FIT.g0,
          formula: MLS_FIT.formula,
          complexity: MLS_FIT.complexity,
          printed_probability: MLS_FIT.probability,
          dl: {...MLS_FIT.dl},
          fitted_limits: {...MLS_FIT.fittedLimits},
          max_dex_unit_mls: MLS_FIT.maxDex.unit,
          max_dex_fit_mls: MLS_FIT.maxDex.fit
        }
      }
    };
  }

  function jsonNumber(v) {
    if (v === Infinity) return "Infinity";
    if (v === -Infinity) return "-Infinity";
    return v;
  }

  function jsonIntervals(intervals) {
    return intervals.map(iv => [jsonNumber(iv[0]), jsonNumber(iv[1])]);
  }

  function jsonSingularity(s) {
    if (!s || s.x === null) return {type: null, x: null, x_is_exact: null};
    return {type: s.type, x: s.x, x_is_exact: Boolean(s.xIsExact)};
  }

  function jsonLimits(lim) {
    return {
      y0: jsonNumber(lim.y0),
      sMinus: jsonNumber(lim.sMinus),
      sPlus: jsonNumber(lim.sPlus),
      highBoost: jsonNumber(lim.highBoost)
    };
  }

  function buildSnapshot(state) {
    if (!state || typeof state !== "object") throw new RangeError("Snapshot state must be an object");
    const model = getModel(state.rankId);
    if (!VIEWS.includes(state.view)) throw new RangeError("Unknown view: " + state.view);
    const r2Params = state.rank2Params ?? [...R2];
    const r2Class = classifyRank2(r2Params);
    const isCustomRank2 = Boolean(state.rankId === "rank-2" && state.useCustomRank2);
    const probes = [SPARC_RANGE.min, 0.02, 0.1, 1.0, 10.0, SPARC_RANGE.max, 100.0, 1000.0].map(x => {
      const ev = isCustomRank2
        ? evaluateRank2(x, r2Params)
        : evaluateModel(state.rankId, x);
      return {
        x,
        y: jsonNumber(ev.y),
        dy: jsonNumber(ev.dy),
        boost: jsonNumber(ev.boost),
        slope: jsonNumber(ev.slope),
        singular: ev.singular,
        mls_unit: mlsValue(x, 1.0),
        mls_fit: mlsValue(x, 1.13)
      };
    });
    const bench = summaryTable();
    const fittedModel = {
      kind: "fitted-table-1",
      rank_id: model.id,
      rank: model.rank,
      view: state.view,
      formula: model.formula,
      params: [...model.params],
      dl: {...model.dl},
      printed_probability: model.probability,
      fitted_limits: jsonLimits(model.fittedLimits),
      singularity: jsonSingularity(model.singularity),
      asymptote_high: model.asymptoteHigh,
      derivative_min: model.derivativeMin ? {...model.derivativeMin} : null,
      sub_newtonian_intervals: jsonIntervals(model.subNewtonianIntervals),
      max_dex_unit_mls: model.maxDex.unit,
      max_dex_fit_mls: model.maxDex.fit,
      max_dex_method: MAX_DEX_METHOD,
      criteria: {...model.criteria}
    };
    const plottedModel = isCustomRank2
      ? {
          kind: "custom-rank-2",
          rank_id: "rank-2",
          rank: 2,
          view: state.view,
          preset: state.rank2Preset || null,
          formula: model.formula,
          params: [...r2Class.params],
          B: r2Class.B,
          c_ln_B: jsonNumber(r2Class.cLnB),
          c_ln_B_sign: r2Class.cLnBSign,
          c_ln_B_status: r2Class.cLnBStatus,
          c_ln_B_is_exact: r2Class.cLnBIsExact,
          regime: r2Class.regime,
          low_x_regime: r2Class.lowXRegime,
          high_x_regime: r2Class.highXRegime,
          blows_up: r2Class.blowsUp,
          degenerate: r2Class.degenerate,
          limits: {
            y0: jsonNumber(r2Class.y0),
            y0_status: r2Class.y0Status,
            y0_is_exact: r2Class.y0IsExact,
            sMinus: jsonNumber(r2Class.actualSMinus),
            sPlus: jsonNumber(r2Class.actualSPlus)
          },
          high_offset_value: jsonNumber(r2Class.highOffset),
          high_offset_status: r2Class.highOffsetStatus,
          high_offset_is_exact: r2Class.highOffsetIsExact,
          table_b1_comparison: {
            printed_s_minus: jsonNumber(r2Class.printedSMinus),
            refutes_s_minus: r2Class.refutesSMinus,
            printed_s_plus: jsonNumber(r2Class.printedSPlus),
            refutes_s_plus: r2Class.refutesSPlus
          },
          singularity: jsonSingularity(r2Class.singularity)
        }
      : {
          ...fittedModel,
          params: [...fittedModel.params],
          dl: {...fittedModel.dl},
          fitted_limits: {...fittedModel.fitted_limits},
          singularity: {...fittedModel.singularity},
          derivative_min: fittedModel.derivative_min ? {...fittedModel.derivative_min} : null,
          sub_newtonian_intervals: fittedModel.sub_newtonian_intervals.map(iv => [...iv]),
          criteria: {...fittedModel.criteria}
        };
    return {
      paper: PAPER_URL,
      experiment: state.url || null,
      units: "x = g_bar / 1e-10 m s^-2, y = g_obs / 1e-10 m s^-2",
      fitted_model: fittedModel,
      plotted_model: plottedModel,
      rank2_explorer: {
        active_on_plot: isCustomRank2,
        preset: state.rank2Preset || null,
        params: [...r2Class.params],
        B: r2Class.B,
        c_ln_B: jsonNumber(r2Class.cLnB),
        c_ln_B_sign: r2Class.cLnBSign,
        c_ln_B_status: r2Class.cLnBStatus,
        c_ln_B_is_exact: r2Class.cLnBIsExact,
        regime: r2Class.regime,
        low_x_regime: r2Class.lowXRegime,
        high_x_regime: r2Class.highXRegime,
        blow_up_condition: "(B > 1 and c > 0) or (0 < B < 1 and a == 0 and c < 0)",
        blows_up: r2Class.blowsUp,
        subtle_non_blowup: r2Class.subtleNonBlowup,
        degenerate: r2Class.degenerate,
        y0: jsonNumber(r2Class.y0),
        y0_status: r2Class.y0Status,
        y0_is_exact: r2Class.y0IsExact,
        high_offset_value: jsonNumber(r2Class.highOffset),
        high_offset_status: r2Class.highOffsetStatus,
        high_offset_is_exact: r2Class.highOffsetIsExact,
        actual_s_minus: jsonNumber(r2Class.actualSMinus),
        printed_s_minus: jsonNumber(r2Class.printedSMinus),
        refutes_s_minus: r2Class.refutesSMinus,
        actual_s_plus: jsonNumber(r2Class.actualSPlus),
        printed_s_plus: jsonNumber(r2Class.printedSPlus),
        refutes_s_plus: r2Class.refutesSPlus,
        singularity: jsonSingularity(r2Class.singularity)
      },
      probes,
      benchmark: {
        ...bench,
        models: bench.models.map(m => ({
          ...m,
          fitted_limits: jsonLimits(m.fitted_limits),
          sub_newtonian_intervals: jsonIntervals(m.sub_newtonian_intervals)
        }))
      }
    };
  }

  const api = {
    PAPER_URL,
    SPARC_RANGE,
    PLOT_DOMAIN,
    VIEWS,
    RANK2_PARAM_LIMITS,
    MAX_DEX_METHOD,
    RANK_IDS,
    MODELS,
    MLS_UNIT,
    MLS_FIT,
    RANK2_PRESETS,
    getModel,
    mlsValue,
    mlsDerivative,
    mlsSlope,
    evaluateModel,
    evaluateRank2,
    classifyRank2,
    describeRank2,
    fmtParamExact,
    formatBoundedValue,
    formatEqBounded,
    eqOrApprox,
    parseStrictFinite,
    singularityLabel,
    isValidRank2CustomParams,
    computeMaxDex,
    sampleCurve,
    sampleRank2Curve,
    sampleReference,
    parseHash,
    formatHash,
    summaryTable,
    buildSnapshot
  };

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.SparcRAR = api;
})();
