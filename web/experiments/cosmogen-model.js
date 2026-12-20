// CosmoGen 20-model dark-energy benchmark, arXiv:2509.15453v2, Table 2 (p. 7).
// Normalization (Eq. 6): R(a) = Omega_DE(a) / Omega_DE,0 = f(1; D) / f(a; D).
// Continuity equation (scale-factor derivative): w(a) = -1 + (a f'(a; D)) / (3 f(a; D)).
// Flat radiation-free deceleration today: q_0 = 0.5 * (Omega_m + (1 + 3 w_0) * (1 - Omega_m)).
(function () {
  "use strict";

  const LN10 = Math.LN10;
  // 1 / (100 km/s/Mpc) in Gyr using IAU Mpc = 3.0856775814913673e19 km and Julian year = 365.25 d.
  const H0_INV_GYR_100 = 3.0856775814913673e19 / (100 * 365.25 * 86400 * 1e9);
  // Unique root of D * ln(D) = 1: exp(W(1)), and its exact binary64 base-10 logarithm.
  const D_DEG_LOG = 1.7632228343518967;
  const LOG10_D_DEG_9_13 = 0.24630720147342258;
  // Dynamically solve the equioscillation equation y * exp(y) = (y + 1) * (y + 2)
  // for the fixed-p minimax constant DELTA_1 = 1 / (3 * (1 + y)):
  // inf_{k > 0} sup_{a in (0, 1]} |w(a; k) + 1| = p * DELTA_1 for f(a) = k * a^p - ln(a).
  function solveDelta1() {
    let lo = 1;
    let hi = 2;
    for (let i = 0; i < 110; i++) {
      const mid = 0.5 * (lo + hi);
      if (mid === lo || mid === hi) break;
      const fmid = mid * Math.exp(mid) - (mid + 1) * (mid + 2);
      if (fmid === 0) {
        lo = hi = mid;
        break;
      }
      if (fmid < 0) lo = mid;
      else hi = mid;
    }
    const y = 0.5 * (lo + hi);
    return {
      y,
      delta1: 1 / (3 * (1 + y)),
      residual: y * Math.exp(y) - (y + 1) * (y + 2)
    };
  }
  const DELTA_1_SOL = solveDelta1();
  const DELTA_1_Y = DELTA_1_SOL.y;
  const DELTA_1 = DELTA_1_SOL.delta1;
  // Verified nearest-binary64 pole-onset thresholds for non-elementary families.
  const D_CRIT_RANK7 = 0.47982916248426993;
  const D_CRIT_RANK14_LO = 0.5109144629637754;
  const D_CRIT_RANK14_HI = 2.93017792011624;
  const D_CRIT_RANK18 = 0.4714001885846219;
  // Verified 16-digit critical double-pole log-coordinates x_* = ln(a_*) for non-elementary families
  // (refined to 106-bit double-double precision in solveRank7Or18CritDD below):
  // Rank 7: x_* (e^(x_*) (1 + x_*) + 2) = 1; Rank 18: x_* (1 + x_*) e^(x_*) = 1.
  const X_STAR_RANK7 = 0.27241628590666134;
  const X_STAR_RANK18 = 0.4441302288239666;

  const DD_SPLIT = 134217729;
  const LN2_DD = [0.6931471805599453, 2.3190468138462996e-17];
  // 106-bit split of ln(10), verified to < 1e-32 against 80-digit Decimal.
  const LN10_DD = [2.302585092994046, -2.1707562233822494e-16];

  function ddFrom(x) {
    return [x, 0];
  }

  // 106-bit Dekker/Veltkamp double-double arithmetic for cancellation-free threshold
  // residuals near transcendental zeros (e.g. D * ln(D) = 1, 1 + (2 - D) ln(D) = 0, 1 + 2 ln(D) = 0).
  function twoSum(a, b) {
    const s = a + b;
    const v = s - a;
    return [s, (a - (s - v)) + (b - v)];
  }

  function twoProd(a, b) {
    const p = a * b;
    const ca = DD_SPLIT * a, ah = ca - (ca - a), al = a - ah;
    const cb = DD_SPLIT * b, bh = cb - (cb - b), bl = b - bh;
    return [p, ((ah * bh - p) + ah * bl + al * bh) + al * bl];
  }

  function ddAdd(a, b) {
    const [s, e] = twoSum(a[0], b[0]);
    return twoSum(s, e + a[1] + b[1]);
  }

  function ddSub(a, b) {
    return ddAdd(a, [-b[0], -b[1]]);
  }

  function ddMul(a, b) {
    const [p, e] = twoProd(a[0], b[0]);
    return twoSum(p, e + a[0] * b[1] + a[1] * b[0]);
  }

  function ddDiv(a, b) {
    const q1 = a[0] / b[0];
    const r1 = ddSub(a, ddMul([q1, 0], b));
    const q2 = r1[0] / b[0];
    const r2 = ddSub(r1, ddMul([q2, 0], b));
    const q3 = r2[0] / b[0];
    const [s, e] = twoSum(q1, q2);
    return twoSum(s, e + q3);
  }

  function ddLog(x) {
    let m = x;
    let k = 0;
    const pow512 = Math.pow(2, 512);
    const inv512 = Math.pow(2, -512);
    if (m < 1e-100) { m *= pow512; k -= 512; }
    if (m < 1e-100) { m *= pow512; k -= 512; }
    if (m > 1e100) { m *= inv512; k += 512; }
    if (m > 1e100) { m *= inv512; k += 512; }
    const k2 = Math.floor(Math.log2(m));
    m *= Math.pow(2, -k2);
    k += k2;
    if (m >= Math.SQRT2) { m *= 0.5; k += 1; }
    else if (m < Math.SQRT1_2) { m *= 2; k -= 1; }
    const t = ddDiv(twoSum(m, -1), twoSum(m, 1));
    const t2 = ddMul(t, t);
    let term = t, sum = t;
    for (let n = 1; n <= 16; n++) {
      term = ddMul(term, t2);
      sum = ddAdd(sum, ddDiv(term, [2 * n + 1, 0]));
    }
    const lnM = [sum[0] * 2, sum[1] * 2];
    return k === 0 ? lnM : ddAdd(lnM, ddMul([k, 0], LN2_DD));
  }

  function ddExp(x) {
    const k = Math.round(x[0] / Math.LN2);
    const r = k === 0 ? x : ddSub(x, ddMul([k, 0], LN2_DD));
    let sum = [1, 0], term = [1, 0];
    for (let n = 1; n <= 24; n++) {
      term = ddDiv(ddMul(term, r), [n, 0]);
      sum = ddAdd(sum, term);
      if (Math.abs(term[0]) < 1e-34) break;
    }
    const scale = Math.pow(2, k);
    return [sum[0] * scale, sum[1] * scale];
  }

  function ddExpm1(x) {
    if (Math.abs(x[0]) < 0.5) {
      let sum = x;
      let term = x;
      for (let n = 2; n <= 26; n++) {
        term = ddDiv(ddMul(term, x), [n, 0]);
        sum = ddAdd(sum, term);
        if (Math.abs(term[0]) <= 1e-34 * Math.abs(sum[0])) break;
      }
      return sum;
    }
    return ddSub(ddExp(x), [1, 0]);
  }

  function ddPow(aVal, expDD) {
    return ddExp(ddMul(expDD, ddLog(aVal)));
  }

  function ddLogDD(x) {
    const hi = ddLog(x[0]);
    return x[1] === 0 ? hi : ddAdd(hi, ddDiv([x[1], 0], [x[0], 0]));
  }

  const LN3_DD = ddLog(3);
  const ONE_THIRD_DD = ddDiv([1, 0], [3, 0]);
  const EXP_HALF_DD = ddExp([0.5, 0]);
  const EXP_TWO_THIRDS_DD = ddExp(ddDiv([2, 0], [3, 0]));

  // Solve critical double-pole tangency x_* and k*ln(D_crit) to 106-bit double-double precision:
  // Rank 7 (k=3): x_*(e^(x_*)(1 + x_*) + 2) = 1; Rank 18 (k=2): x_* e^(x_*)(1 + x_*) = 1.
  function solveRank7Or18CritDD(rank) {
    const k = rank === 7 ? 3 : 2;
    let x = [rank === 7 ? X_STAR_RANK7 : X_STAR_RANK18, 0];
    for (let i = 0; i < 6; i++) {
      const ex = ddExp(x);
      const onePlusX = ddAdd([1, 0], x);
      const twoPlusX = ddAdd([2, 0], x);
      const gp = rank === 7 ? ddAdd(ddMul(ex, onePlusX), [2, 0]) : ddMul(ex, onePlusX);
      const gpp = ddMul(ex, twoPlusX);
      const F = ddSub(ddMul(x, gp), [1, 0]);
      const Fp = ddAdd(gp, ddMul(x, gpp));
      x = ddSub(x, ddDiv(F, Fp));
    }
    const aStarDD = ddExp(x);
    const onePlusX = ddAdd([1, 0], x);
    const gpStarDD = rank === 7 ? ddAdd(ddMul(aStarDD, onePlusX), [2, 0]) : ddMul(aStarDD, onePlusX);
    const gStarDD = rank === 7 ? ddMul(ddAdd(aStarDD, [2, 0]), x) : ddMul(aStarDD, x);
    const lnKCritDD = ddSub(ddLogDD(x), gStarDD);
    const gppStar = aStarDD[0] * (2 + x[0]);
    const gpStar = gpStarDD[0];
    return {
      rank,
      k,
      xStarDD: x,
      aStarDD,
      gpStarDD,
      lnKCritDD,
      fppStar: gpStar + gppStar / gpStar,
      quadCurv: gpStar * gpStar + gppStar
    };
  }

  function solveRank14CritXStarDD(dInit) {
    // 1 + (2 - D) * ln(D) = 0 => F(D) = 1 + (2 - D) ln D, F'(D) = (2 - D)/D - ln D.
    let d = [dInit, 0];
    for (let i = 0; i < 6; i++) {
      const lnD = ddLogDD(d);
      const twoMinusD = ddSub([2, 0], d);
      const F = ddAdd([1, 0], ddMul(twoMinusD, lnD));
      const Fp = ddSub(ddDiv(twoMinusD, d), lnD);
      d = ddSub(d, ddDiv(F, Fp));
    }
    const lnD = ddLogDD(d);
    return ddDiv([-2 * lnD[0], -2 * lnD[1]], d);
  }

  const CRIT_RANK7 = solveRank7Or18CritDD(7);
  const CRIT_RANK18 = solveRank7Or18CritDD(18);
  const CRIT_RANK14_LO_XSTAR_DD = solveRank14CritXStarDD(D_CRIT_RANK14_LO);
  const CRIT_RANK14_HI_XSTAR_DD = solveRank14CritXStarDD(D_CRIT_RANK14_HI);

  // Authoritative 106-bit logarithmic parameter resolution:
  // precedence opts.log10D -> explicit lnD -> ddLog(D), shared identically across
  // findPoles(), evalModel(), summarize(), pastIntervals(), and sampleCurve().
  function resolveParamDD(D, lnDOpt, opts) {
    const optObj = normalizeEvalOpts(opts);
    const hasLog10D = typeof optObj.log10D === "number" && Number.isFinite(optObj.log10D);
    let lnD_dd;
    let d_dd;
    if (hasLog10D) {
      lnD_dd = ddMul(ddFrom(optObj.log10D), LN10_DD);
      d_dd = Math.abs(lnD_dd[0]) <= 660 ? ddExp(lnD_dd) : [D, 0];
    } else if (typeof lnDOpt === "number" && Number.isFinite(lnDOpt)) {
      lnD_dd = ddFrom(lnDOpt);
      d_dd = Math.abs(lnDOpt) <= 660 ? ddExp(lnD_dd) : [D, 0];
    } else {
      lnD_dd = ddLog(D);
      d_dd = [D, 0];
    }
    return {lnD_dd, d_dd, lnD: lnD_dd[0] + lnD_dd[1]};
  }

  function ddLnD(D, log10DOpt, lnDOpt) {
    if (typeof log10DOpt === "number" && Number.isFinite(log10DOpt)) {
      return ddMul(ddFrom(log10DOpt), LN10_DD);
    }
    if (typeof lnDOpt === "number" && Number.isFinite(lnDOpt)) {
      return ddFrom(lnDOpt);
    }
    return ddLog(D);
  }

  // 106-bit double-double denominator evaluation for all cancellation-prone models
  // (Ranks 1, 2, 3, 4, 6, 7, 8, 9, 10, 13, 14, 15, 16, 18, 19, 20).
  // Returns {f, exactZero} (or null if out of safe DD range); declares f = 0 ONLY
  // when the 106-bit residual itself vanishes within genuine 106-bit resolution (<= 1e-30 * termScale).
  function evalDenomDDFromAX(rank, aDD, xDD, lnD_dd, d_dd) {
    const a0 = aDD[0];
    const x0 = xDD[0];
    const d0 = d_dd[0];
    if (!Number.isFinite(a0) || a0 <= 1e-140 || a0 >= 1e140 ||
        !Number.isFinite(d0) || d0 <= 1e-140 || d0 >= 1e140 ||
        !Number.isFinite(lnD_dd[0]) || Math.abs(lnD_dd[0]) > 320) {
      return null;
    }
    const finalizeSub = (fDD, scale) => {
      const f = fDD[0] + fDD[1];
      if (!Number.isFinite(f)) return null;
      if (f === 0 || (scale > 0 && Math.abs(f) <= 1e-30 * scale)) {
        return {f: 0, exactZero: true};
      }
      return {f, exactZero: false};
    };
    switch (rank) {
      case 1: {
        const arg = ddMul([3, 0], ddAdd(lnD_dd, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 2:
      case 20: {
        const lnK_dd = rank === 2 ? lnD_dd : [-2 * lnD_dd[0], -2 * lnD_dd[1]];
        const am1 = ddSub(aDD, [1, 0]);
        const term = ddMul(am1, xDD);
        const expArg = ddAdd(lnK_dd, term);
        if (Math.abs(expArg[0]) > 660) return null;
        const argVal = expArg[0] + expArg[1];
        const argScale = Math.max(Math.abs(lnK_dd[0]), Math.abs(term[0]));
        if (argVal === 0 || (argScale > 0 && Math.abs(argVal) <= 1e-30 * argScale)) {
          return {f: 0, exactZero: true};
        }
        const fDD = ddMul(aDD, ddExpm1(expArg));
        const f = fDD[0] + fDD[1];
        return Number.isFinite(f) ? {f, exactZero: false, expArg} : null;
      }
      case 3: {
        const dx = ddMul(d_dd, xDD);
        if (Math.abs(dx[0]) > 660) return null;
        const aDm1 = ddExpm1(dx);
        const term = ddMul(aDm1, xDD);
        const expArg = ddAdd(lnD_dd, term);
        if (Math.abs(expArg[0]) > 660) return null;
        const argVal = expArg[0] + expArg[1];
        const argScale = Math.max(Math.abs(lnD_dd[0]), Math.abs(term[0]));
        if (argVal === 0 || (argScale > 0 && Math.abs(argVal) <= 1e-30 * argScale)) {
          return {f: 0, exactZero: true};
        }
        const fDD = ddMul(aDD, ddExpm1(expArg));
        const f = fDD[0] + fDD[1];
        return Number.isFinite(f) ? {f, exactZero: false, expArg} : null;
      }
      case 4: {
        const arg = ddMul([2, 0], ddAdd(lnD_dd, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 6: {
        const arg = ddAdd(lnD_dd, ddMul(d_dd, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 7: {
        const aPlus2 = ddAdd(aDD, [2, 0]);
        const arg = ddAdd(ddMul([3, 0], lnD_dd), ddMul(aPlus2, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 8: {
        const t = ddMul(d_dd, xDD);
        return finalizeSub(ddSub(t, aDD), Math.max(Math.abs(t[0]), Math.abs(a0)));
      }
      case 9: {
        const t = ddMul(d_dd, ddAdd(lnD_dd, xDD));
        return finalizeSub(ddSub(t, aDD), Math.max(Math.abs(t[0]), Math.abs(a0)));
      }
      case 10: {
        const arg = ddAdd(ddMul([3, 0], lnD_dd), xDD);
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 13: {
        const da = (aDD[0] === 1 && aDD[1] === 0) ? d_dd : (() => {
          const arg = ddMul(aDD, lnD_dd);
          return Math.abs(arg[0]) > 660 ? null : ddExp(arg);
        })();
        if (da === null) return null;
        const l = ddAdd(lnD_dd, xDD);
        const t = ddMul(da, l);
        return finalizeSub(ddSub(t, aDD), Math.max(Math.abs(t[0]), Math.abs(a0)));
      }
      case 14: {
        const arg = ddAdd(lnD_dd, ddMul(d_dd, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        const l = ddAdd(lnD_dd, xDD);
        return finalizeSub(ddSub(t, l), Math.max(Math.abs(t[0]), Math.abs(l[0])));
      }
      case 15: {
        if (d0 > 1e70 || d0 < 1e-70) return null;
        const d2 = ddMul(d_dd, d_dd);
        const arg = ddAdd(lnD_dd, ddMul(d2, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 16: {
        const arg = ddAdd(ddMul([2, 0], lnD_dd), xDD);
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 18: {
        const arg = ddAdd(ddMul([2, 0], lnD_dd), ddMul(aDD, xDD));
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        return finalizeSub(ddSub(t, xDD), Math.max(Math.abs(t[0]), Math.abs(x0)));
      }
      case 19: {
        const arg = ddAdd(ddMul([3, 0], lnD_dd), xDD);
        if (Math.abs(arg[0]) > 660) return null;
        const t = ddExp(arg);
        const l = ddAdd(lnD_dd, xDD);
        return finalizeSub(ddSub(t, l), Math.max(Math.abs(t[0]), Math.abs(l[0])));
      }
      default:
        return null;
    }
  }

  function evalDenomDDAtA(rank, a, lnD_dd, d_dd) {
    const xDD = a === 1 ? [0, 0] : ddLog(a);
    return evalDenomDDFromAX(rank, [a, 0], xDD, lnD_dd, d_dd);
  }

  function evalDenomDDAtX(rank, x, lnD_dd, d_dd) {
    if (!Number.isFinite(x) || Math.abs(x) > 320) return null;
    const xDD = [x, 0];
    const aDD = x === 0 ? [1, 0] : ddExp(xDD);
    return evalDenomDDFromAX(rank, aDD, xDD, lnD_dd, d_dd);
  }

  function evalRank7Or18NearCrit(rank, dx, cDiff) {
    const crit = rank === 7 ? CRIT_RANK7 : CRIT_RANK18;
    const xStar = crit.xStarDD[0];
    const aStar = crit.aStarDD[0];
    const gpStar = crit.gpStarDD[0];
    const em1dx = Math.expm1(dx);
    const edx = Math.exp(dx);
    const deltaG = rank === 7
      ? aStar * (xStar * em1dx + dx * edx) + 2 * dx
      : aStar * (xStar * em1dx + dx * edx);
    const rG = aStar * (xStar * expm1Minus(dx) + dx * em1dx);
    const eDeltaG = Math.exp(deltaG);
    const f = (cDiff * eDeltaG + expm1Minus(deltaG) + rG) / gpStar;
    const dgp = aStar * ((1 + xStar) * em1dx + dx * edx);
    const gp = gpStar + dgp;
    const dfdx = (gp * (cDiff * eDeltaG + Math.expm1(deltaG)) + dgp) / gpStar;
    return [f, dfdx];
  }

  function computeRank7Or18Min(rank, cDiff) {
    const crit = rank === 7 ? CRIT_RANK7 : CRIT_RANK18;
    if (cDiff === 0) {
      return {dxMin: 0, xMin: crit.xStarDD[0], aMin: crit.aStarDD[0], fMin: 0};
    }
    let dxMin;
    if (Math.abs(cDiff) < 1e-7) {
      dxMin = -cDiff / crit.fppStar;
      const [, df1] = evalRank7Or18NearCrit(rank, dxMin, cDiff);
      dxMin -= df1 / crit.fppStar;
    } else {
      const df = dx => evalRank7Or18NearCrit(rank, dx, cDiff)[1];
      if (cDiff < 0) {
        let hi = Math.min(1, Math.max(1e-6, -2 * cDiff / crit.fppStar));
        while (df(hi) <= 0 && hi < 10) hi *= 2;
        dxMin = bisect(df, 0, hi, 110);
      } else {
        let lo = -Math.min(0.5, Math.max(1e-6, 2 * cDiff / crit.fppStar));
        while (df(lo) >= 0 && lo > -crit.xStarDD[0] - 0.5) lo *= 2;
        dxMin = bisect(df, lo, 0, 110);
      }
    }
    const [fMin] = evalRank7Or18NearCrit(rank, dxMin, cDiff);
    const xMin = (crit.xStarDD[0] + dxMin) + crit.xStarDD[1];
    return {dxMin, xMin, aMin: Math.exp(xMin), fMin};
  }

  function normalizeEvalOpts(optsOrBool) {
    if (optsOrBool && typeof optsOrBool === "object") return optsOrBool;
    return {exactCritical: Boolean(optsOrBool)};
  }

  // Single authoritative 106-bit double-double critical-extremum residual used consistently
  // across findPoles(), evalDenomAndDerivLog(), summarize(), and sampleCurve().
  function computeExtremumResidual(rank, D, opts, lnDOpt) {
    const optObj = normalizeEvalOpts(opts);
    const exactCrit = optObj.exactCritical === true;
    const param = resolveParamDD(D, lnDOpt, optObj);
    const lnD_dd = param.lnD_dd;
    const d_dd = param.d_dd;
    const dEff = d_dd[0] + d_dd[1];
    const finiteDDMul = D > 1e-150 && D < 1e150;

    switch (rank) {
      case 1: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: ONE_THIRD_DD, xStar: ONE_THIRD_DD[0], aStar: Math.exp(ONE_THIRD_DD[0]), cDiff: 0};
        }
        const lnPK_dd = ddAdd(LN3_DD, ddMul([3, 0], lnD_dd));
        const uRes_dd = ddAdd([1, 0], lnPK_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const xStarDD = ddDiv([-lnPK_dd[0], -lnPK_dd[1]], [3, 0]);
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes / 3, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 4: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: [0.5, 0], xStar: 0.5, aStar: Math.exp(0.5), cDiff: 0};
        }
        const lnPK_dd = ddAdd(LN2_DD, ddMul([2, 0], lnD_dd));
        const uRes_dd = ddAdd([1, 0], lnPK_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const xStarDD = [-0.5 * lnPK_dd[0], -0.5 * lnPK_dd[1]];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: 0.5 * uRes, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 6: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: EXP_HALF_DD, xStar: EXP_HALF_DD[0], aStar: Math.exp(EXP_HALF_DD[0]), cDiff: 0};
        }
        const twoLnD_dd = [2 * lnD_dd[0], 2 * lnD_dd[1]];
        const uRes_dd = ddAdd([1, 0], twoLnD_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const xStarDD = finiteDDMul ? ddDiv([-twoLnD_dd[0], -twoLnD_dd[1]], d_dd) : [-(2 * lnD_dd[0]) / D, 0];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes / dEff, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 7:
      case 18: {
        const crit = rank === 7 ? CRIT_RANK7 : CRIT_RANK18;
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: crit.xStarDD, xStar: crit.xStarDD[0], aStar: crit.aStarDD[0], cDiff: 0};
        }
        const kLnD_dd = ddMul([crit.k, 0], lnD_dd);
        const uRes_dd = ddSub(kLnD_dd, crit.lnKCritDD);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const cDiff = Math.expm1(uRes);
        return {kind: "min", uRes, fExt: null, xStarDD: crit.xStarDD, xStar: crit.xStarDD[0], aStar: crit.aStarDD[0], cDiff};
      }
      case 8: {
        if (exactCrit) {
          return {kind: "max", uRes: 0, fExt: 0, xStarDD: [1, 0], xStar: 1, aStar: Math.E, cDiff: 0};
        }
        const uRes_dd = ddSub(lnD_dd, [1, 0]);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const fExt_dd = finiteDDMul ? ddMul(d_dd, uRes_dd) : null;
        const fExt = fExt_dd ? (fExt_dd[0] + fExt_dd[1]) : D * uRes;
        const xStar = lnD_dd[0] + lnD_dd[1];
        return {kind: "max", uRes, fExt, xStarDD: lnD_dd, xStar, aStar: dEff, cDiff: 0};
      }
      case 9: {
        if (exactCrit) {
          return {kind: "max", uRes: 0, fExt: 0, xStarDD: [0.5, 0], xStar: 0.5, aStar: Math.exp(0.5), cDiff: 0};
        }
        const uRes_dd = ddSub([2 * lnD_dd[0], 2 * lnD_dd[1]], [1, 0]);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const fExt_dd = finiteDDMul ? ddMul(d_dd, uRes_dd) : null;
        const fExt = fExt_dd ? (fExt_dd[0] + fExt_dd[1]) : D * uRes;
        const xStar = lnD_dd[0] + lnD_dd[1];
        return {kind: "max", uRes, fExt, xStarDD: lnD_dd, xStar, aStar: dEff, cDiff: 0};
      }
      case 10: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: [1, 0], xStar: 1, aStar: Math.E, cDiff: 0};
        }
        const threeLnD_dd = ddMul([3, 0], lnD_dd);
        const uRes_dd = ddAdd([1, 0], threeLnD_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const xStarDD = [-threeLnD_dd[0], -threeLnD_dd[1]];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 14: {
        if (exactCrit) {
          const cp = resolveExactCritical(BY_RANK.get(14), D, lnD_dd[0], optObj);
          const xStarDD = (cp && cp.side === "past") ? CRIT_RANK14_HI_XSTAR_DD : CRIT_RANK14_LO_XSTAR_DD;
          const xStar = xStarDD[0] + xStarDD[1];
          return {kind: "min", uRes: 0, fExt: 0, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
        }
        const uRes_dd = finiteDDMul ? ddAdd([1, 0], ddMul(ddSub([2, 0], d_dd), lnD_dd)) : null;
        const uRes = uRes_dd ? (uRes_dd[0] + uRes_dd[1]) : (1 + (2 - D) * lnD_dd[0]);
        const xStarDD = finiteDDMul ? ddDiv([-2 * lnD_dd[0], -2 * lnD_dd[1]], d_dd) : [-(2 * lnD_dd[0]) / D, 0];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes / dEff, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 15: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: EXP_TWO_THIRDS_DD, xStar: EXP_TWO_THIRDS_DD[0], aStar: Math.exp(EXP_TWO_THIRDS_DD[0]), cDiff: 0};
        }
        const threeLnD_dd = ddMul([3, 0], lnD_dd);
        const uRes_dd = ddAdd([1, 0], threeLnD_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const d2 = D * D;
        if (!Number.isFinite(d2) || d2 === 0) {
          const fExt = d2 === 0 ? (uRes >= 0 ? Infinity : -Infinity) : (uRes >= 0 ? 0 : -Infinity);
          const xStar = d2 === 0 ? (lnD_dd[0] < 0 ? Infinity : -Infinity) : 0;
          const aStar = d2 === 0 ? (lnD_dd[0] < 0 ? Infinity : 0) : 1;
          return {kind: "min", uRes, fExt, xStarDD: [xStar, 0], xStar, aStar, cDiff: 0};
        }
        const d2_dd = (D > 1e-75 && D < 1e75) ? ddMul(d_dd, d_dd) : [d2, 0];
        const xStarDD = (D > 1e-75 && D < 1e75) ? ddDiv([-threeLnD_dd[0], -threeLnD_dd[1]], d2_dd) : [-(3 * lnD_dd[0]) / d2, 0];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes / (d2_dd[0] + d2_dd[1]), xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 16: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: [1, 0], xStar: 1, aStar: Math.E, cDiff: 0};
        }
        const twoLnD_dd = [2 * lnD_dd[0], 2 * lnD_dd[1]];
        const uRes_dd = ddAdd([1, 0], twoLnD_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const xStarDD = [-twoLnD_dd[0], -twoLnD_dd[1]];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      case 19: {
        if (exactCrit) {
          return {kind: "min", uRes: 0, fExt: 0, xStarDD: [1.5, 0], xStar: 1.5, aStar: Math.exp(1.5), cDiff: 0};
        }
        const twoLnD_dd = [2 * lnD_dd[0], 2 * lnD_dd[1]];
        const uRes_dd = ddAdd([1, 0], twoLnD_dd);
        const uRes = uRes_dd[0] + uRes_dd[1];
        const threeLnD_dd = ddMul([3, 0], lnD_dd);
        const xStarDD = [-threeLnD_dd[0], -threeLnD_dd[1]];
        const xStar = xStarDD[0] + xStarDD[1];
        return {kind: "min", uRes, fExt: uRes, xStarDD, xStar, aStar: Math.exp(xStar), cDiff: 0};
      }
      default:
        return null;
    }
  }

  function ddDlnDMinus1FromParam(param) {
    const res = ddSub(ddMul(param.d_dd, param.lnD_dd), [1, 0]);
    const val = res[0] + res[1];
    const scale = Math.max(Math.abs(param.d_dd[0] * param.lnD_dd[0]), 1);
    return (val === 0 || Math.abs(val) <= 1e-30 * scale) ? 0 : val;
  }

  function ddDlnDMinus1(D, log10DOpt, lnDOpt) {
    const param = resolveParamDD(D, lnDOpt, log10DOpt !== undefined ? {log10D: log10DOpt} : null);
    return ddDlnDMinus1FromParam(param);
  }

  function dlnDMinus1(D, param) {
    const lnD = param.lnD;
    const approx = D * lnD - 1;
    if (Math.abs(approx) < 1e-6 * Math.max(1, Math.abs(D * lnD)) && D > 1e-140 && D < 1e140) {
      return ddDlnDMinus1FromParam(param);
    }
    return approx;
  }

  const LOG10_D_MIN = -3.0;
  const LOG10_D_MAX = 2.0;
  const VIEWS = Object.freeze(["w", "rho", "cascade"]);
  const STAGES = Object.freeze(["F0", "F1", "F2", "F3", "F4", "F5"]);

  // All 20 Table 2 rows transcribed verbatim from arXiv:2509.15453v2, p. 7.
  const RAW_MODELS = [
    {
      rank: 1, id: "rank-1", expr: "A / (D³a³ − ln a)", shortExpr: "A/(D³a³−ln a)",
      score: 637.17, chi2: 627.17, complexity: 10, log10D: -0.130, h: 0.754, omegaM: 0.247, s8: 0.767,
      equivClass: null, dCrit: Math.pow(3 * Math.E, -1 / 3), dCritLabel: "(3e)^(-1/3)",
      minimaxGap: 3 * DELTA_1, minimaxExact: true, poleFreeAllD: false,
      archetype: "flagship"
    },
    {
      rank: 2, id: "rank-2", expr: "A / (D·a^a − a)", shortExpr: "A/(D·a^a−a)",
      score: 638.99, chi2: 629.99, complexity: 9, log10D: 0.088, h: 0.741, omegaM: 0.256, s8: 0.772,
      equivClass: "E2", dCrit: 1, dCritLabel: "1",
      minimaxGap: 1 / 3, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 3, id: "rank-3", expr: "A / (D·a^(a^D) − a)", shortExpr: "A/(D·a^(a^D)−a)",
      score: 640.87, chi2: 629.87, complexity: 11, log10D: 0.099, h: 0.744, omegaM: 0.254, s8: 0.771,
      equivClass: null, dCrit: 1, dCritLabel: "1",
      minimaxGap: 1 / 3, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 4, id: "rank-4", expr: "A / (D²a² − ln a)", shortExpr: "A/(D²a²−ln a)",
      score: 642.03, chi2: 632.03, complexity: 10, log10D: -0.117, h: 0.730, omegaM: 0.261, s8: 0.770,
      equivClass: null, dCrit: Math.pow(2 * Math.E, -0.5), dCritLabel: "(2e)^(-1/2)",
      minimaxGap: 2 * DELTA_1, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 5, id: "rank-5", expr: "A / (Da − ln(Da))", shortExpr: "A/(Da−ln(Da))",
      score: 644.25, chi2: 634.25, complexity: 10, log10D: -0.351, h: 0.737, omegaM: 0.257, s8: 0.769,
      equivClass: null, dCrit: null, dCritLabel: null,
      minimaxGap: 0, minimaxExact: true, poleFreeAllD: true,
      archetype: "survivor", cs2PoleNote: "a = 1/D"
    },
    {
      rank: 6, id: "rank-6", expr: "A / (D·a^D − ln a)", shortExpr: "A/(D·a^D−ln a)",
      score: 645.09, chi2: 635.09, complexity: 10, log10D: -0.184, h: 0.765, omegaM: 0.240, s8: 0.768,
      equivClass: null, dCrit: Math.exp(-0.5), dCritLabel: "e^(-1/2)",
      minimaxGap: 0.15015031718685523, minimaxExact: false, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 7, id: "rank-7", expr: "A / (D³·a^(a+2) − ln a)", shortExpr: "A/(D³a^(a+2)−ln a)",
      score: 645.50, chi2: 633.50, complexity: 12, log10D: -0.102, h: 0.734, omegaM: 0.259, s8: 0.769,
      equivClass: null, dCrit: D_CRIT_RANK7, dCritLabel: "≈0.4798",
      minimaxGap: 0.354210231257592, minimaxExact: false, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 8, id: "rank-8", expr: "−A / (a − ln(a^D))", shortExpr: "−A/(a−ln(a^D))",
      score: 645.65, chi2: 636.65, complexity: 9, log10D: -0.875, h: 0.711, omegaM: 0.274, s8: 0.770,
      equivClass: "E1", dCrit: Math.E, dCritLabel: "e",
      minimaxGap: DELTA_1, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 9, id: "rank-9", expr: "A / (D·ln(Da) − a)", shortExpr: "A/(D·ln(Da)−a)",
      score: 646.91, chi2: 636.91, complexity: 10, log10D: -0.330, h: 0.746, omegaM: 0.251, s8: 0.769,
      equivClass: null, dCrit: Math.exp(0.5), dCritLabel: "e^(1/2)",
      minimaxGap: 0.09702271727084688, minimaxExact: false, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 10, id: "rank-10", expr: "A / (D³a − ln a)", shortExpr: "A/(D³a−ln a)",
      score: 647.15, chi2: 638.16, complexity: 9, log10D: 0.172, h: 0.730, omegaM: 0.262, s8: 0.774,
      equivClass: "E1", dCrit: Math.exp(-1 / 3), dCritLabel: "e^(-1/3)",
      minimaxGap: DELTA_1, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 11, id: "rank-11", expr: "A / (a^D − ln(a^D))", shortExpr: "A/(a^D−ln(a^D))",
      score: 647.38, chi2: 637.38, complexity: 10, log10D: -0.122, h: 0.696, omegaM: 0.285, s8: 0.775,
      equivClass: null, dCrit: null, dCritLabel: null,
      minimaxGap: 0, minimaxExact: true, poleFreeAllD: true,
      archetype: "survivor", cs2PoleNote: "a = 1"
    },
    {
      rank: 12, id: "rank-12", expr: "A / (D²)^a", shortExpr: "A/(D²)^a",
      score: 647.46, chi2: 641.46, complexity: 6, log10D: -0.010, h: 0.720, omegaM: 0.269, s8: 0.775,
      equivClass: "E3", dCrit: null, dCritLabel: null,
      minimaxGap: 0, minimaxExact: true, poleFreeAllD: true,
      archetype: "bigrip"
    },
    {
      rank: 13, id: "rank-13", expr: "A / (D^a·ln(Da) − a)", shortExpr: "A/(D^a ln(Da)−a)",
      score: 647.84, chi2: 635.84, complexity: 12, log10D: -0.306, h: 0.763, omegaM: 0.241, s8: 0.768,
      equivClass: null, dCrit: 1, dCritLabel: "1",
      minimaxGap: 0.14670567614343666, minimaxExact: false, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 14, id: "rank-14", expr: "A / (D·a^D − ln(Da))", shortExpr: "A/(D·a^D−ln(Da))",
      score: 648.88, chi2: 636.88, complexity: 12, log10D: 0.259, h: 0.769, omegaM: 0.238, s8: 0.767,
      equivClass: null, dCrit: D_CRIT_RANK14_HI, dCritLabel: "≈2.9302",
      dCritLow: D_CRIT_RANK14_LO, dCritLowLabel: "≈0.5109",
      minimaxGap: 0, minimaxExact: true, poleFreeAllD: false,
      archetype: "decelerating"
    },
    {
      rank: 15, id: "rank-15", expr: "A / (D·(a^D)^D − ln a)", shortExpr: "A/(D(a^D)^D−ln a)",
      score: 649.14, chi2: 637.14, complexity: 12, log10D: -0.075, h: 0.736, omegaM: 0.258, s8: 0.772,
      equivClass: null, dCrit: Math.exp(-1 / 3), dCritLabel: "e^(-1/3)",
      minimaxGap: 0.15527930403462098, minimaxExact: false, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 16, id: "rank-16", expr: "A / (D²a − ln a)", shortExpr: "A/(D²a−ln a)",
      score: 649.77, chi2: 640.78, complexity: 9, log10D: 0.175, h: 0.692, omegaM: 0.288, s8: 0.773,
      equivClass: "E1", dCrit: Math.exp(-0.5), dCritLabel: "e^(-1/2)",
      minimaxGap: DELTA_1, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 17, id: "rank-17", expr: "A / (D³)^a", shortExpr: "A/(D³)^a",
      score: 649.97, chi2: 643.97, complexity: 6, log10D: -0.006, h: 0.693, omegaM: 0.289, s8: 0.781,
      equivClass: "E3", dCrit: null, dCritLabel: null,
      minimaxGap: 0, minimaxExact: true, poleFreeAllD: true,
      archetype: "bigrip"
    },
    {
      rank: 18, id: "rank-18", expr: "A / (D²·a^a − ln a)", shortExpr: "A/(D²a^a−ln a)",
      score: 650.19, chi2: 639.19, complexity: 11, log10D: 0.068, h: 0.683, omegaM: 0.294, s8: 0.774,
      equivClass: null, dCrit: D_CRIT_RANK18, dCritLabel: "≈0.4714",
      minimaxGap: 0.1483413511866345, minimaxExact: false, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 19, id: "rank-19", expr: "A / (D³a − ln(Da))", shortExpr: "A/(D³a−ln(Da))",
      score: 650.75, chi2: 639.75, complexity: 11, log10D: 0.150, h: 0.696, omegaM: 0.285, s8: 0.772,
      equivClass: null, dCrit: Math.exp(-0.5), dCritLabel: "e^(-1/2)",
      minimaxGap: 0, minimaxExact: true, poleFreeAllD: false,
      archetype: null
    },
    {
      rank: 20, id: "rank-20", expr: "−A / (D·(D²a − a^a))", shortExpr: "−A/(D(D²a−a^a))",
      score: 657.09, chi2: 644.09, complexity: 13, log10D: 0.053, h: 0.690, omegaM: 0.290, s8: 0.776,
      equivClass: "E2", dCrit: 1, dCritLabel: "1",
      minimaxGap: 1 / 3, minimaxExact: true, poleFreeAllD: false,
      archetype: "pastpole"
    }
  ];

  const EQUIVALENCE_CLASSES = Object.freeze({
    E1: Object.freeze({
      id: "E1",
      ranks: Object.freeze([8, 10, 16]),
      canonical: "k·a − ln a",
      mapping: Object.freeze({8: "k = 1/D", 10: "k = D³", 16: "k = D²"})
    }),
    E2: Object.freeze({
      id: "E2",
      ranks: Object.freeze([2, 20]),
      canonical: "a^a − k·a",
      mapping: Object.freeze({2: "k = 1/D", 20: "k = D²"})
    }),
    E3: Object.freeze({
      id: "E3",
      ranks: Object.freeze([12, 17]),
      canonical: "exp(β·(a − 1))",
      mapping: Object.freeze({12: "β = 2 ln D", 17: "β = 3 ln D"})
    })
  });

  function buildCriticalPoints(m) {
    if (m.rank === 14) {
      return Object.freeze([
        Object.freeze({
          token: "crit-lo",
          d: D_CRIT_RANK14_LO,
          log10D: Math.log10(D_CRIT_RANK14_LO),
          label: m.dCritLowLabel,
          side: "future"
        }),
        Object.freeze({
          token: "crit-hi",
          d: D_CRIT_RANK14_HI,
          log10D: Math.log10(D_CRIT_RANK14_HI),
          label: m.dCritLabel,
          side: "past"
        })
      ]);
    }
    if (m.dCrit === null) return Object.freeze([]);
    const side = (m.rank === 2 || m.rank === 3 || m.rank === 20) ? "present" : "future";
    return Object.freeze([
      Object.freeze({
        token: "crit",
        d: m.dCrit,
        log10D: Math.log10(m.dCrit),
        label: m.dCritLabel,
        side
      })
    ]);
  }

  const MODELS = Object.freeze(RAW_MODELS.map(m => Object.freeze({
    ...m,
    dFit: Math.pow(10, m.log10D),
    log10DCrit: m.dCrit !== null ? Math.log10(m.dCrit) : null,
    dCritLow: m.dCritLow !== undefined ? m.dCritLow : null,
    log10DCritLow: m.dCritLow !== undefined ? Math.log10(m.dCritLow) : null,
    dCritLowLabel: m.dCritLowLabel !== undefined ? m.dCritLowLabel : null,
    criticalPoints: buildCriticalPoints(m),
    scoreDiff: Math.round((m.score - (m.chi2 + m.complexity)) * 100) / 100
  })));

  const BY_ID = new Map(MODELS.map(m => [m.id, m]));
  const BY_RANK = new Map(MODELS.map(m => [m.rank, m]));

  function getModel(idOrRank) {
    if (typeof idOrRank === "number" && Number.isInteger(idOrRank)) {
      const m = BY_RANK.get(idOrRank);
      if (m) return m;
    }
    if (typeof idOrRank === "string" && Object.prototype.hasOwnProperty.call(Object.fromEntries(BY_ID), idOrRank)) {
      return BY_ID.get(idOrRank);
    }
    throw new RangeError("Unknown CosmoGen model: " + String(idOrRank));
  }

  function validateD(D) {
    if (typeof D !== "number" || !Number.isFinite(D) || D <= 0) {
      throw new RangeError("Parameter D must be a finite positive number");
    }
    return D;
  }

  function validateLog10D(log10D) {
    if (typeof log10D !== "number" || !Number.isFinite(log10D)) {
      throw new RangeError("Parameter log10(D) must be finite");
    }
    return log10D === 0 ? 0 : log10D;
  }

  function clampLog10D(log10D) {
    const v = validateLog10D(log10D);
    const clamped = Math.max(LOG10_D_MIN, Math.min(LOG10_D_MAX, v));
    return clamped === 0 ? 0 : clamped;
  }

  function lnDFromLog10D(l10) {
    if (l10 === 0) return 0;
    const dd = ddMul(ddFrom(l10), LN10_DD);
    return dd[0] + dd[1];
  }

  // Validate that an explicit { exactCritical: true } option corresponds to an actual
  // critical point of model m matching the supplied log10(D) with zero tolerance.
  function validateExactCritical(m, l10, opts) {
    if (!opts || opts.exactCritical !== true) return null;
    if (!m.criticalPoints.length) {
      throw new RangeError("exactCritical option does not match supplied log10D");
    }
    let cp = null;
    if (opts.criticalToken) {
      cp = m.criticalPoints.find(item => item.token === opts.criticalToken) || null;
      if (!cp) {
        throw new RangeError("exactCritical option does not match supplied log10D");
      }
    } else if (m.criticalPoints.length === 1) {
      cp = m.criticalPoints[0];
    } else {
      cp = l10 >= 0 ? m.criticalPoints[1] : m.criticalPoints[0];
    }
    if (!Number.isFinite(l10) || l10 !== cp.log10D) {
      throw new RangeError("exactCritical option does not match supplied log10D");
    }
    return cp;
  }

  // Only resolve an exact analytical critical preset when explicitly requested via
  // opts.exactCritical === true (e.g. /crit, /crit-lo, /crit-hi presets). Never snap
  // ordinary numeric parameters or arbitrary D calls to a double pole.
  function resolveExactCritical(m, dVal, lnD, opts) {
    if (!opts || opts.exactCritical !== true) return null;
    if (!m.criticalPoints.length) {
      throw new RangeError("exactCritical option does not match supplied log10D");
    }
    let cp = null;
    if (opts.criticalToken) {
      cp = m.criticalPoints.find(item => item.token === opts.criticalToken) || null;
      if (!cp) {
        throw new RangeError("exactCritical option does not match supplied log10D");
      }
    } else if (m.criticalPoints.length === 1) {
      cp = m.criticalPoints[0];
    } else {
      cp = (typeof opts.log10D === "number" && Number.isFinite(opts.log10D))
        ? (opts.log10D >= 0 ? m.criticalPoints[1] : m.criticalPoints[0])
        : (dVal >= 1 ? m.criticalPoints[1] : m.criticalPoints[0]);
    }
    if (typeof opts.log10D === "number" && Number.isFinite(opts.log10D) && opts.log10D !== cp.log10D) {
      throw new RangeError("exactCritical option does not match supplied log10D");
    }
    if (dVal !== cp.d && dVal !== Math.pow(10, cp.log10D)) {
      throw new RangeError("exactCritical option does not match supplied D");
    }
    return cp;
  }

  function degenerateLog10DForRank(rank) {
    if (rank === 2 || rank === 3 || rank === 20) return 0;
    if (rank === 9 || rank === 13) return LOG10_D_DEG_9_13;
    return null;
  }

  function validateExactDegenerate(m, l10, opts) {
    if (!opts || opts.exactDegenerate !== true) return false;
    const degLog10D = degenerateLog10DForRank(m.rank);
    if (degLog10D === null || !Number.isFinite(l10) || l10 !== degLog10D) {
      throw new RangeError("exactDegenerate option does not match supplied log10D");
    }
    return true;
  }

  function resolveExactDegenerate(m, dVal, opts) {
    if (!opts || opts.exactDegenerate !== true) return false;
    const degLog10D = degenerateLog10DForRank(m.rank);
    if (degLog10D === null) {
      throw new RangeError("exactDegenerate option does not match supplied log10D");
    }
    if (typeof opts.log10D === "number" && Number.isFinite(opts.log10D) && opts.log10D !== degLog10D) {
      throw new RangeError("exactDegenerate option does not match supplied log10D");
    }
    const degD = (m.rank === 9 || m.rank === 13) ? D_DEG_LOG : 1;
    if (dVal !== degD && dVal !== Math.pow(10, degLog10D)) {
      throw new RangeError("exactDegenerate option does not match supplied D");
    }
    return true;
  }

  // Unified consistency guard invoked at the entry of every low-level and high-level
  // API entry point BEFORE any exact-preset fast path: rejects contradictory (D, lnD, opts).
  function validateConsistentParams(m, dSupplied, dVal, lnDArg, opts) {
    const optObj = normalizeEvalOpts(opts);
    const hasLnD = lnDArg !== undefined;
    const hasLog10D = optObj.log10D !== undefined && optObj.log10D !== null;
    if (hasLnD && (typeof lnDArg !== "number" || !Number.isFinite(lnDArg))) {
      throw new RangeError("Parameter lnD must be a finite number");
    }
    if (hasLog10D && (typeof optObj.log10D !== "number" || !Number.isFinite(optObj.log10D))) {
      throw new RangeError("Parameter opts.log10D must be a finite number");
    }

    let matchedCritical = null;
    if (optObj.exactCritical === true) {
      if (!m.criticalPoints.length) {
        throw new RangeError("exactCritical option does not match supplied log10D");
      }
      let cp = null;
      if (optObj.criticalToken) {
        cp = m.criticalPoints.find(item => item.token === optObj.criticalToken) || null;
        if (!cp) {
          throw new RangeError("exactCritical option does not match supplied log10D");
        }
      } else if (m.criticalPoints.length === 1) {
        cp = m.criticalPoints[0];
      } else {
        const refPos = hasLog10D ? (optObj.log10D >= 0) : (hasLnD ? (lnDArg >= 0) : (dVal >= 1));
        cp = refPos ? m.criticalPoints[1] : m.criticalPoints[0];
      }
      if (hasLog10D && optObj.log10D !== cp.log10D) {
        throw new RangeError("exactCritical option does not match supplied log10D");
      }
      const cpDFromLog = Math.pow(10, cp.log10D);
      if (dSupplied && dVal !== cp.d && dVal !== cpDFromLog) {
        throw new RangeError("exactCritical option does not match supplied D");
      }
      if (hasLnD) {
        const cpLnD = lnDFromLog10D(cp.log10D);
        if (cp.log10D === 0
          ? lnDArg !== 0
          : Math.abs(lnDArg - cpLnD) > 1e-12 * Math.max(1, Math.abs(cpLnD))) {
          throw new RangeError("exactCritical option does not match supplied lnD");
        }
      }
      matchedCritical = cp;
    }

    let matchedDegenerate = false;
    if (optObj.exactDegenerate === true) {
      const degLog10D = degenerateLog10DForRank(m.rank);
      if (degLog10D === null) {
        throw new RangeError("exactDegenerate option does not match supplied log10D");
      }
      if (hasLog10D && optObj.log10D !== degLog10D) {
        throw new RangeError("exactDegenerate option does not match supplied log10D");
      }
      const degD = (m.rank === 9 || m.rank === 13) ? D_DEG_LOG : 1;
      const degDFromLog = Math.pow(10, degLog10D);
      if (dSupplied && dVal !== degD && dVal !== degDFromLog) {
        throw new RangeError("exactDegenerate option does not match supplied D");
      }
      if (hasLnD) {
        const degLnD = lnDFromLog10D(degLog10D);
        if (degLog10D === 0
          ? lnDArg !== 0
          : Math.abs(lnDArg - degLnD) > 1e-12 * Math.max(1, Math.abs(degLnD))) {
          throw new RangeError("exactDegenerate option does not match supplied lnD");
        }
      }
      matchedDegenerate = true;
    }

    if (hasLnD && hasLog10D) {
      const targetLnD = lnDFromLog10D(optObj.log10D);
      if ((optObj.log10D === 0) !== (lnDArg === 0) ||
          (optObj.log10D > 0) !== (lnDArg > 0) ||
          Math.abs(lnDArg - targetLnD) > 8 * Number.EPSILON * Math.max(Math.abs(lnDArg), Math.abs(targetLnD)) + 8 * Number.MIN_VALUE) {
        throw new RangeError("Inconsistent lnD and opts.log10D arguments");
      }
    }
    if (dSupplied && hasLnD) {
      if (dVal === 1) {
        if (Math.abs(lnDArg) > 1e-15) {
          throw new RangeError("Inconsistent D and lnD arguments");
        }
      } else {
        if ((dVal > 1 && lnDArg <= 0) || (dVal < 1 && lnDArg >= 0)) {
          throw new RangeError("Inconsistent D and lnD arguments");
        }
        const lnActual = Math.log(dVal);
        const expLnD = Math.exp(lnDArg);
        if (Math.abs(lnDArg - lnActual) > 8 * Number.EPSILON * Math.max(1, Math.abs(lnDArg)) ||
            (Number.isFinite(expLnD) && Math.abs(dVal - expLnD) > 8 * Number.EPSILON * Math.max(1, dVal) * Math.max(1, Math.abs(lnDArg)))) {
          throw new RangeError("Inconsistent D and lnD arguments");
        }
      }
    }
    if (dSupplied && hasLog10D) {
      const targetLnD = lnDFromLog10D(optObj.log10D);
      if (dVal === 1) {
        if (Math.abs(targetLnD) > 1e-15) {
          throw new RangeError("Inconsistent D and opts.log10D arguments");
        }
      } else {
        if ((dVal > 1 && optObj.log10D <= 0) || (dVal < 1 && optObj.log10D >= 0)) {
          throw new RangeError("Inconsistent D and opts.log10D arguments");
        }
        const lnActual = Math.log(dVal);
        const l10Actual = Math.log10(dVal);
        const expTarget = Math.exp(targetLnD);
        if (Math.abs(optObj.log10D - l10Actual) > 8 * Number.EPSILON * Math.max(1, Math.abs(optObj.log10D)) ||
            Math.abs(targetLnD - lnActual) > 8 * Number.EPSILON * Math.max(1, Math.abs(targetLnD)) ||
            (Number.isFinite(expTarget) && Math.abs(dVal - expTarget) > 8 * Number.EPSILON * Math.max(1, dVal) * Math.max(1, Math.abs(targetLnD)))) {
          throw new RangeError("Inconsistent D and opts.log10D arguments");
        }
      }
    }

    return {optObj, matchedCritical, matchedDegenerate};
  }

  function validateA(a) {
    if (typeof a !== "number" || !Number.isFinite(a) || a <= 0) {
      throw new RangeError("Scale factor a must be a finite positive number");
    }
    return a;
  }

  function ddLnKForE2(rank, D, log10DOpt, lnDOpt) {
    const lnD_dd = ddLnD(D, log10DOpt, lnDOpt);
    return rank === 2 ? lnD_dd : [-2 * lnD_dd[0], -2 * lnD_dd[1]];
  }

  // Canonical E2 denominator f_canon(a) = exp(lnK + a * x) - a = a * (exp(lnK + (a - 1) * x) - 1)
  // and df_canon/dx, shared by Rank 2 (lnK = ln D) and Rank 20 (lnK = -2 ln D).
  function evalCanonicalE2(x, lnK, aVal, lnKDD) {
    const a = aVal !== undefined ? aVal : Math.exp(x);
    if (x === 0) {
      const kArg = lnKDD ? (lnKDD[0] + lnKDD[1]) : lnK;
      const em1 = Math.expm1(kArg);
      return [em1, em1];
    }
    const am1 = aVal !== undefined ? (aVal - 1) : Math.expm1(x);
    const term = am1 * x;
    const expArgFloat = lnK + term;
    const argScaleFloat = Math.max(Math.abs(lnK), Math.abs(term));
    // Whenever float64 expArg shows cancellation (|expArg| < 1e-6 * max(1, scale) or 0),
    // evaluate lnK + (a - 1) * ln(a) in 106-bit double-double; declare 0 ONLY when the
    // 106-bit residual is 0 or below genuine 106-bit resolution (<= 1e-30 * argScale).
    if ((expArgFloat === 0 || Math.abs(expArgFloat) < 1e-6 * Math.max(1, argScaleFloat)) &&
        Number.isFinite(a) && a > 1e-140 && a < 1e140 && lnKDD) {
      const xDD = aVal !== undefined ? ddLog(aVal) : [x, 0];
      const am1DD = aVal !== undefined ? twoSum(aVal, -1) : ddExpm1([x, 0]);
      const termDD = ddMul(am1DD, xDD);
      const expArgDD = ddAdd(lnKDD, termDD);
      const expArg = expArgDD[0] + expArgDD[1];
      const argScale = Math.max(Math.abs(lnKDD[0]), Math.abs(termDD[0]));
      if (expArg === 0 || (argScale > 0 && Math.abs(expArg) <= 1e-30 * argScale)) {
        const axm1DD = ddAdd(am1DD, ddMul([a, 0], xDD));
        return [0, a * (axm1DD[0] + axm1DD[1])];
      }
      const em1DD = Math.abs(expArg) <= 660 ? ddExpm1(expArgDD) : [Math.expm1(expArg), 0];
      const em1 = em1DD[0] + em1DD[1];
      const axm1DD = ddAdd(am1DD, ddMul([a, 0], xDD));
      const axm1 = axm1DD[0] + axm1DD[1];
      return [a * em1, a * (a * (1 + x) * em1 + axm1)];
    }
    // For small a (e.g. a = 1e-310 where dividing by a overflows exp(lnK + (a - 1) * x)),
    // evaluate exp(lnK + a * x) - a directly without dividing by a.
    if (a < 0.25) {
      const t = Math.exp(lnK + a * x);
      const fc = t - a;
      const scale = Math.max(Math.abs(t), a);
      if (Number.isFinite(t) && scale > 0 && (fc === 0 || Math.abs(fc) < 1e-6 * scale) &&
          a > 1e-140 && lnKDD) {
        const xDD = aVal !== undefined ? ddLog(aVal) : [x, 0];
        const am1DD = aVal !== undefined ? twoSum(aVal, -1) : ddExpm1([x, 0]);
        const termDD = ddMul(am1DD, xDD);
        const expArgDD = ddAdd(lnKDD, termDD);
        const expArg = expArgDD[0] + expArgDD[1];
        const argScale = Math.max(Math.abs(lnKDD[0]), Math.abs(termDD[0]));
        if (expArg === 0 || (argScale > 0 && Math.abs(expArg) <= 1e-30 * argScale)) {
          const axm1DD = ddAdd(am1DD, ddMul([a, 0], xDD));
          return [0, a * (axm1DD[0] + axm1DD[1])];
        }
        const em1DD = Math.abs(expArg) <= 660 ? ddExpm1(expArgDD) : [Math.expm1(expArg), 0];
        const em1 = em1DD[0] + em1DD[1];
        const axm1DD = ddAdd(am1DD, ddMul([a, 0], xDD));
        const axm1 = axm1DD[0] + axm1DD[1];
        return [a * em1, a * (a * (1 + x) * em1 + axm1)];
      }
      return [fc, (a * (1 + x)) * t - a];
    }
    const em1 = Math.expm1(expArgFloat);
    const axm1 = am1 + a * x;
    return [a * em1, a * (a * (1 + x) * em1 + axm1)];
  }

  // Exact analytic present-day equation of state w(1; D) without dividing f(1)/f(1),
  // avoiding spurious NaN/Infinity when f(1) underflows or overflows in float64.
  function w0AtOne(rank, D, param) {
    const lnD = param.lnD;
    switch (rank) {
      case 1:
      case 7:
        return -Math.exp(-3 * lnD) / 3;
      case 2:
      case 3:
      case 20:
        return -2 / 3;
      case 4:
        return -1 / 3 - Math.exp(-2 * lnD) / 3;
      case 5: {
        const f1 = D - lnD;
        return Number.isFinite(f1) ? -1 + ((D - 1) / f1) / 3 : -2 / 3;
      }
      case 6:
        return -1 + (D - 1 / D) / 3;
      case 8:
        return -(D + 2) / 3;
      case 9: {
        const f1 = dlnDMinus1(D, param);
        return Number.isFinite(f1) ? -1 + (D - 1) / (3 * f1) : -1;
      }
      case 10:
        return -2 / 3 - Math.exp(-3 * lnD) / 3;
      case 11:
        return -1;
      case 12:
        return -1 + (2 / 3) * lnD;
      case 13: {
        const f1 = dlnDMinus1(D, param);
        const df1 = D * (lnD * lnD + 1) - 1;
        return (Number.isFinite(f1) && Number.isFinite(df1)) ? -1 + df1 / (3 * f1) : Infinity;
      }
      case 14: {
        if (D > 1e100) {
          return -1 + ((D - 1 / D) / (1 - lnD / D)) / 3;
        }
        const f1 = D - lnD;
        const df1 = D * D - 1;
        return (Number.isFinite(f1) && Number.isFinite(df1)) ? -1 + df1 / (3 * f1) : Infinity;
      }
      case 15:
        return -1 + (D * D - 1 / D) / 3;
      case 16:
      case 18:
        return -2 / 3 - Math.exp(-2 * lnD) / 3;
      case 17:
        return -1 + lnD;
      case 19: {
        const d3 = Math.exp(3 * lnD);
        return Number.isFinite(d3) ? -1 + (d3 - 1) / (3 * (d3 - lnD)) : -2 / 3;
      }
      default:
        throw new RangeError("Unsupported rank: " + rank);
    }
  }

  // Closed-form stationary point a_* where f'(a_*) = 0 (hence R'(a_*) = 0), when elementary.
  function stationaryPointA(rank, D, lnD) {
    let aStar = null;
    switch (rank) {
      case 1: aStar = Math.exp(-lnD - Math.log(3) / 3); break;
      case 4: aStar = Math.exp(-lnD - Math.LN2 / 2); break;
      case 5: aStar = Math.exp(-lnD); break;
      case 6:
      case 14: aStar = Math.exp((-2 * lnD) / D); break;
      case 8:
      case 9: aStar = D; break;
      case 10:
      case 19: aStar = Math.exp(-3 * lnD); break;
      case 15: aStar = Math.exp((-3 * lnD) / (D * D)); break;
      case 16: aStar = Math.exp(-2 * lnD); break;
      default: return null;
    }
    return (Number.isFinite(aStar) && aStar > 0) ? aStar : null;
  }

  // Cancellation-free exp(u) - 1 - u >= 0 for all finite u (zero iff u === 0).
  function expm1Minus(u) {
    if (Math.abs(u) < 0.1) {
      return u * u * (
        1 / 2 + u * (
          1 / 6 + u * (
            1 / 24 + u * (
              1 / 120 + u * (
                1 / 720 + u * (
                  1 / 5040 + u * (
                    1 / 40320 + u * (
                      1 / 362880 + u * (
                        1 / 3628800 + u / 39916800
                      )
                    )
                  )
                )
              )
            )
          )
        )
      );
    }
    return Math.expm1(u) - u;
  }

  // Evaluate denominator f(a; D) and logarithmic derivative df/dx = a * f'(a; D),
  // where x = ln(a), so w(a) = -1 + (df/dx) / (3 * f).
  function evalDenomAndDerivLog(rank, x, D, lnDOpt, aOpt, optsOrBool) {
    const a = aOpt !== undefined ? aOpt : Math.exp(x);
    const optObj = normalizeEvalOpts(optsOrBool);
    const exactCrit = optObj.exactCritical === true;
    const param = resolveParamDD(D, lnDOpt, optObj);
    const lnD = param.lnD;
    const lnD_dd = param.lnD_dd;
    const d_dd = param.d_dd;
    const critDx = (ext) => {
      if (exactCrit && a === ext.aStar) return 0;
      if (aOpt !== undefined && aOpt > 0 && Number.isFinite(aOpt)) {
        const dxDD = ddSub(ddLog(aOpt), ext.xStarDD);
        return dxDD[0] + dxDD[1];
      }
      return (x - ext.xStarDD[0]) - ext.xStarDD[1];
    };
    const refineIfCancelled = (f, dfdx, termScale) => {
      if (!exactCrit && termScale > 0 && (f === 0 || Math.abs(f) < 1e-6 * termScale)) {
        const dd = aOpt !== undefined
          ? evalDenomDDAtA(rank, aOpt, lnD_dd, d_dd)
          : evalDenomDDAtX(rank, x, lnD_dd, d_dd);
        if (dd !== null) return [dd.f, dfdx];
      }
      return [f, dfdx];
    };
    switch (rank) {
      case 1: {
        if ((exactCrit && Math.abs(3 * (x - 1 / 3)) < 2) ||
            (Math.abs(1 + Math.log(3) + 3 * lnD) < 0.25 && Math.abs(3 * (x + lnD) + Math.log(3)) < 1.5)) {
          const ext = computeExtremumResidual(1, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const u = 3 * dx;
          const f = expm1Minus(u) / 3 + ext.fExt;
          return refineIfCancelled(f, Math.expm1(u), Math.max(Math.abs(expm1Minus(u) / 3), Math.abs(ext.fExt), Math.abs(x), 1));
        }
        const t = Math.exp(3 * (lnD + x));
        return refineIfCancelled(t - x, 3 * t - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 2: {
        return evalCanonicalE2(x, lnD, aOpt, lnD_dd);
      }
      case 3: {
        if (x === 0) {
          const em1DD = Math.abs(lnD_dd[0]) <= 660 ? ddExpm1(lnD_dd) : [Math.expm1(lnD), 0];
          const em1 = em1DD[0] + em1DD[1];
          return [em1, em1];
        }
        const aD = Math.exp(D * x);
        const aDm1 = Math.expm1(D * x);
        const expArg = lnD + aDm1 * x;
        const expArgScale = Math.max(Math.abs(lnD), Math.abs(aDm1 * x));
        let f, dfdx, termScale;
        if (Math.abs(lnD) < 1e-6 && Math.abs(expArg) < 1e-2) {
          const em1 = Math.expm1(expArg);
          const termM1 = aDm1 + aD * D * x;
          f = a * em1;
          dfdx = a * (aD * (1 + D * x) * em1 + termM1);
          termScale = Math.max(Math.abs(f), a * expArgScale);
        } else {
          const p = Math.exp(lnD + aD * x);
          f = p - a;
          dfdx = p * aD * (1 + D * x) - a;
          termScale = Math.max(Math.abs(p), a);
        }
        if (!exactCrit && (f === 0 || (termScale > 0 && Math.abs(f) < 1e-6 * termScale) ||
            Math.abs(expArg) < 1e-6 * Math.max(1, expArgScale))) {
          const dd = aOpt !== undefined
            ? evalDenomDDAtA(3, aOpt, lnD_dd, d_dd)
            : evalDenomDDAtX(3, x, lnD_dd, d_dd);
          if (dd !== null) return [dd.f, dfdx];
        }
        return [f, dfdx];
      }
      case 4: {
        if ((exactCrit && Math.abs(2 * (x - 0.5)) < 2) ||
            (Math.abs(1 + Math.LN2 + 2 * lnD) < 0.25 && Math.abs(2 * (x + lnD) + Math.LN2) < 1.5)) {
          const ext = computeExtremumResidual(4, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const u = 2 * dx;
          const f = 0.5 * expm1Minus(u) + ext.fExt;
          return refineIfCancelled(f, Math.expm1(u), Math.max(0.5 * Math.abs(expm1Minus(u)), Math.abs(ext.fExt), Math.abs(x), 1));
        }
        const t = Math.exp(2 * (lnD + x));
        return refineIfCancelled(t - x, 2 * t - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 5: {
        const u = D * a;
        return [u - (lnD + x), u - 1];
      }
      case 6: {
        if ((exactCrit && Math.abs(D * x - 1) < 2) ||
            (Math.abs(1 + 2 * lnD) < 0.25 && Math.abs(D * x + 2 * lnD) < 1.5)) {
          const ext = computeExtremumResidual(6, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const u = D * dx;
          const f = expm1Minus(u) / D + ext.fExt;
          return refineIfCancelled(f, Math.expm1(u), Math.max(Math.abs(expm1Minus(u) / D), Math.abs(ext.fExt), Math.abs(x), 1));
        }
        const t = Math.exp(lnD + D * x);
        return refineIfCancelled(t - x, D * t - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 7: {
        if ((exactCrit && Math.abs(x - CRIT_RANK7.xStarDD[0]) < 5) ||
            (Math.abs(3 * lnD - CRIT_RANK7.lnKCritDD[0]) < 0.75 && Math.abs(x - CRIT_RANK7.xStarDD[0]) < 1.5)) {
          const ext = computeExtremumResidual(7, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const [f, dfdx] = evalRank7Or18NearCrit(7, dx, ext.cDiff);
          return refineIfCancelled(f, dfdx, Math.max(Math.abs(f), Math.abs(x), 1));
        }
        const t = Math.exp(3 * lnD + (a + 2) * x);
        return refineIfCancelled(t - x, t * (a * x + a + 2) - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 8: {
        // Printed -A / (a - ln(a^D)); minus sign on A cancels in R(a) = f(1)/f(a).
        if ((exactCrit && Math.abs(x - 1) < 2) ||
            (Math.abs(lnD - 1) < 0.25 && Math.abs(x - lnD) < 1.5)) {
          const ext = computeExtremumResidual(8, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const f = ext.fExt - D * expm1Minus(dx);
          return refineIfCancelled(f, -D * Math.expm1(dx), Math.max(Math.abs(ext.fExt), Math.abs(D * expm1Minus(dx)), a, 1));
        }
        return refineIfCancelled(D * x - a, D - a, Math.max(Math.abs(D * x), a));
      }
      case 9: {
        if (x === 0) {
          const dd = evalDenomDDAtA(9, 1, lnD_dd, d_dd);
          const f1 = dd !== null ? dd.f : (D * lnD - 1);
          return [f1, D - 1];
        }
        if (Math.abs(D * lnD - 1) < 1e-10 && D > 1 && D < 3 && Math.abs(x) < 0.5) {
          const f1 = ddDlnDMinus1(D, optObj.log10D, lnDOpt);
          const f = f1 + (D - 1) * x - expm1Minus(x);
          return refineIfCancelled(f, (D - 1) - Math.expm1(x), Math.max(Math.abs(D * (lnD + x)), a));
        }
        if ((exactCrit && Math.abs(x - 0.5) < 2) ||
            (Math.abs(2 * lnD - 1) < 0.25 && Math.abs(x - lnD) < 1.5)) {
          const ext = computeExtremumResidual(9, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const f = ext.fExt - D * expm1Minus(dx);
          return refineIfCancelled(f, -D * Math.expm1(dx), Math.max(Math.abs(ext.fExt), Math.abs(D * expm1Minus(dx)), a, 1));
        }
        return refineIfCancelled(D * (lnD + x) - a, D - a, Math.max(Math.abs(D * (lnD + x)), a));
      }
      case 10: {
        if ((exactCrit && Math.abs(x - 1) < 2) ||
            (Math.abs(1 + 3 * lnD) < 0.25 && Math.abs(x + 3 * lnD) < 1.5)) {
          const ext = computeExtremumResidual(10, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const f = expm1Minus(dx) + ext.fExt;
          return refineIfCancelled(f, Math.expm1(dx), Math.max(Math.abs(expm1Minus(dx)), Math.abs(ext.fExt), Math.abs(x), 1));
        }
        const t = Math.exp(3 * lnD + x);
        return refineIfCancelled(t - x, t - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 11: {
        const u = Math.exp(D * x);
        return [u - D * x, D * (u - 1)];
      }
      case 12: {
        const t = Math.exp(2 * a * lnD);
        return [t, 2 * a * lnD * t];
      }
      case 13: {
        if (x === 0) {
          const dd = evalDenomDDAtA(13, 1, lnD_dd, d_dd);
          const f1 = dd !== null ? dd.f : (D * lnD - 1);
          return [f1, D * (lnD * lnD + 1) - 1];
        }
        if (Math.abs(D * lnD - 1) < 1e-10 && D > 1 && D < 3 && Math.abs(x) < 0.5) {
          const f1 = ddDlnDMinus1(D, optObj.log10D, lnDOpt);
          const am1 = Math.expm1(x);
          const em1 = Math.expm1(am1 * lnD);
          const f = f1 + (D - 1) * x - expm1Minus(x) + D * em1 * (lnD + x);
          const da = D * (1 + em1);
          return refineIfCancelled(f, da * (a * lnD * (lnD + x) + 1) - a, Math.max(Math.abs(da * (lnD + x)), a));
        }
        const da = Math.exp(a * lnD);
        const l = lnD + x;
        return refineIfCancelled(da * l - a, da * (a * lnD * l + 1) - a, Math.max(Math.abs(da * l), a));
      }
      case 14: {
        const cCritApprox = 1 + (2 - D) * lnD;
        if ((exactCrit && Math.abs(D * x + 2 * lnD) < 2) ||
            (Math.abs(cCritApprox) < 0.5 && Math.abs(D * x + 2 * lnD) < 1.5)) {
          const ext = computeExtremumResidual(14, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const u = D * dx;
          const f = expm1Minus(u) / D + ext.fExt;
          return refineIfCancelled(f, Math.expm1(u), Math.max(Math.abs(expm1Minus(u) / D), Math.abs(ext.fExt), Math.abs(lnD), Math.abs(x), 1));
        }
        const t = Math.exp(lnD + D * x);
        return refineIfCancelled(t - (lnD + x), D * t - 1, Math.max(Math.abs(t), Math.abs(lnD), Math.abs(x)));
      }
      case 15: {
        const d2 = D * D;
        if (!Number.isFinite(d2)) {
          if (x < 0) return [-x, -1];
          if (x > 0) return [Infinity, Infinity];
          return [D, Infinity];
        }
        if ((exactCrit && Math.abs(d2 * x - 1) < 2) ||
            (Number.isFinite(d2) && d2 > 0 && Math.abs(1 + 3 * lnD) < 0.25 && Math.abs(d2 * x + 3 * lnD) < 1.5)) {
          const ext = computeExtremumResidual(15, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const u = d2 * dx;
          const f = expm1Minus(u) / d2 + ext.fExt;
          return refineIfCancelled(f, Math.expm1(u), Math.max(Math.abs(expm1Minus(u) / d2), Math.abs(ext.fExt), Math.abs(x), 1));
        }
        const t = Math.exp(lnD + d2 * x);
        return refineIfCancelled(t - x, d2 * t - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 16: {
        if ((exactCrit && Math.abs(x - 1) < 2) ||
            (Math.abs(1 + 2 * lnD) < 0.25 && Math.abs(x + 2 * lnD) < 1.5)) {
          const ext = computeExtremumResidual(16, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const f = expm1Minus(dx) + ext.fExt;
          return refineIfCancelled(f, Math.expm1(dx), Math.max(Math.abs(expm1Minus(dx)), Math.abs(ext.fExt), Math.abs(x), 1));
        }
        const t = Math.exp(2 * lnD + x);
        return refineIfCancelled(t - x, t - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 17: {
        const t = Math.exp(3 * a * lnD);
        return [t, 3 * a * lnD * t];
      }
      case 18: {
        if ((exactCrit && Math.abs(x - CRIT_RANK18.xStarDD[0]) < 5) ||
            (Math.abs(2 * lnD - CRIT_RANK18.lnKCritDD[0]) < 0.75 && Math.abs(x - CRIT_RANK18.xStarDD[0]) < 1.5)) {
          const ext = computeExtremumResidual(18, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const [f, dfdx] = evalRank7Or18NearCrit(18, dx, ext.cDiff);
          return refineIfCancelled(f, dfdx, Math.max(Math.abs(f), Math.abs(x), 1));
        }
        const t = Math.exp(2 * lnD + a * x);
        return refineIfCancelled(t - x, t * a * (1 + x) - 1, Math.max(Math.abs(t), Math.abs(x)));
      }
      case 19: {
        if ((exactCrit && Math.abs(x - 1.5) < 2) ||
            (Math.abs(1 + 2 * lnD) < 0.25 && Math.abs(x + 3 * lnD) < 1.5)) {
          const ext = computeExtremumResidual(19, D, optObj, lnDOpt);
          const dx = critDx(ext);
          const f = expm1Minus(dx) + ext.fExt;
          return refineIfCancelled(f, Math.expm1(dx), Math.max(Math.abs(expm1Minus(dx)), Math.abs(ext.fExt), Math.abs(lnD), Math.abs(x), 1));
        }
        const t = Math.exp(3 * lnD + x);
        return refineIfCancelled(t - (lnD + x), t - 1, Math.max(Math.abs(t), Math.abs(lnD), Math.abs(x)));
      }
      case 20: {
        // Printed -A / (D(D^2 a - a^a)) = A / (D(a^a - D^2 a)) = D^3 * f_canon(a; lnK = -2 ln D).
        const scale = Math.exp(3 * lnD);
        const [fc, dfdxc] = evalCanonicalE2(x, -2 * lnD, aOpt, [-2 * lnD_dd[0], -2 * lnD_dd[1]]);
        return [scale * fc, scale * dfdxc];
      }
      default:
        throw new RangeError("Unsupported rank: " + rank);
    }
  }

  function isDegenerateNorm(rank, D, lnDOpt, opts) {
    // Exact mathematical normalization zeros f(1; D) = 0 on D > 0 without fuzzy tolerances.
    // Only Ranks 2, 3, 20 (D = 1 <=> ln D = 0) and Ranks 9, 13 (D * ln D = 1) can vanish at a = 1.
    // All other 15 models are strictly nonzero at a = 1 for every D > 0, distinguishing true zeros
    // from float64 underflow (e.g. D = 1e-110 on Rank 1 or D = 1e-200 on Rank 12).
    const optObj = normalizeEvalOpts(opts);
    if (optObj.exactDegenerate === true) {
      return resolveExactDegenerate(BY_RANK.get(rank), D, optObj);
    }
    const param = resolveParamDD(D, lnDOpt, optObj);
    const lnD = param.lnD;
    if (rank === 2 || rank === 3 || rank === 20) {
      return lnD === 0;
    }
    if (rank === 9 || rank === 13) {
      return dlnDMinus1(D, param) === 0;
    }
    return false;
  }

  function evalModel(idOrRank, a, D, lnDOpt, opts) {
    let lnDArg = lnDOpt;
    let optObj = opts;
    if (lnDOpt && typeof lnDOpt === "object") {
      optObj = lnDOpt;
      lnDArg = undefined;
    }
    const m = getModel(idOrRank);
    validateA(a);
    const dSupplied = D !== undefined;
    const dVal = dSupplied ? validateD(D) : m.dFit;
    const {optObj: baseOpts} = validateConsistentParams(m, true, dVal, lnDArg, optObj);
    const evalOpts = (!dSupplied && lnDArg === undefined && baseOpts.log10D === undefined)
      ? {...baseOpts, log10D: m.log10D}
      : baseOpts;
    const param = resolveParamDD(dVal, lnDArg, evalOpts);
    const lnD = param.lnD;
    if (isDegenerateNorm(m.rank, dVal, lnDArg, evalOpts)) {
      throw new RangeError("Degenerate normalization: denominator f(1; D) vanishes");
    }
    const x = Math.log(a);
    const [f1] = evalDenomAndDerivLog(m.rank, 0, dVal, lnDArg, 1, evalOpts);
    if (a === 1) {
      return {a: 1, D: dVal, f: f1, f1, R: 1, w: w0AtOne(m.rank, dVal, param)};
    }
    if (m.rank === 2 || m.rank === 20) {
      // Canonical E2 evaluation guarantees identical R(a), w(a), and pole handling for Ranks 2 & 20.
      const lnK = m.rank === 2 ? lnD : -2 * lnD;
      const lnKDD = m.rank === 2 ? param.lnD_dd : [-2 * param.lnD_dd[0], -2 * param.lnD_dd[1]];
      const scale = m.rank === 2 ? 1 : Math.exp(3 * lnD);
      const [f1c] = evalCanonicalE2(0, lnK, 1, lnKDD);
      const [fc, dfdxc] = evalCanonicalE2(x, lnK, a, lnKDD);
      const f = scale * fc;
      if (!Number.isFinite(fc)) {
        const R = Number.isFinite(f1c) ? 0 : Math.exp(-a * x);
        return {a, D: dVal, f: Infinity, f1, R, w: -1 + (a * (1 + x)) / 3};
      }
      const R = fc === 0
        ? Infinity
        : (!Number.isFinite(f1c) ? (fc > 0 ? Infinity : -Infinity) : f1c / fc);
      const w = fc === 0
        ? NaN
        : (!Number.isFinite(dfdxc) ? -1 + (a * (1 + x)) / 3 : -1 + dfdxc / (3 * fc));
      return {a, D: dVal, f, f1, R, w};
    }
    if (m.rank === 12 || m.rank === 17) {
      // Exact overflow-safe exponential formula: R(a) = exp(k * ln(D) * (1 - a)).
      const k = m.rank === 12 ? 2 : 3;
      const R = Math.exp(k * lnD * (1 - a));
      const w = -1 + (k / 3) * a * lnD;
      return {a, D: dVal, f: Math.exp(k * a * lnD), f1, R, w};
    }
    if (m.rank === 3) {
      // Log-space ratio avoids Infinity / Infinity = NaN when a^D * ln(a) is large,
      // and preserves representable normal/subnormal R(a) = f(1)/f(a) when exp(u) overflows.
      const dx = dVal * x;
      const aD = Math.exp(dx);
      if (!Number.isFinite(aD) && x > 0) {
        return {a, D: dVal, f: Infinity, f1, R: 0, w: Infinity};
      }
      const u = lnD + aD * x;
      if (u > 300 && u > x + 40) {
        const diff = x - u;
        const ratio = Math.exp(diff);
        const w = -1 + (aD * (1 + dx) - ratio) / (3 * (1 - ratio));
        const expU = Math.exp(u);
        const f = Number.isFinite(expU) ? expU - a : Infinity;
        let R;
        if (f === Infinity) {
          if (Number.isFinite(f1) && f1 !== 0) {
            let logRatio = Math.log(Math.abs(f1)) - u - Math.log1p(-ratio);
            if (Math.abs(dx) <= 660 && a > 1e-140 && a < 1e140 && dVal > 1e-140 && dVal < 1e140) {
              const xDD = ddLog(a);
              const aDDD = ddExp(ddMul(param.d_dd, xDD));
              const uDD = ddAdd(param.lnD_dd, ddMul(aDDD, xDD));
              const diffDD = ddSub(ddLog(Math.abs(f1)), uDD);
              logRatio = (diffDD[0] + diffDD[1]) - Math.log1p(-ratio);
            }
            const mag = Math.exp(logRatio);
            R = mag === 0 ? 0 : Math.sign(f1) * mag;
          } else {
            R = 0;
          }
        } else {
          R = f1 / f;
        }
        return {a, D: dVal, f, f1, R, w};
      }
    }
    if (!Number.isFinite(f1) && (m.rank === 1 || m.rank === 4 || m.rank === 7 || m.rank === 10 || m.rank === 16 || m.rank === 18 || m.rank === 19)) {
      // Factor out D^k when D^k overflows binary64 so R(a) = f(1)/f(a) stays accurate instead of 0/NaN.
      const k = (m.rank === 4 || m.rank === 16 || m.rank === 18) ? 2 : 3;
      const g = m.rank === 1 ? 3 * x
        : m.rank === 4 ? 2 * x
          : m.rank === 7 ? (a + 2) * x
            : m.rank === 18 ? a * x
              : x;
      const h = m.rank === 1 ? 3
        : m.rank === 4 ? 2
          : m.rank === 7 ? a * x + a + 2
            : m.rank === 18 ? a * (1 + x)
              : 1;
      const cLin = m.rank === 19 ? (lnD + x) : x;
      const u = k * lnD + g;
      if (u > 700 && u > Math.log(Math.abs(cLin) + 1) + 40) {
        return {a, D: dVal, f: Infinity, f1, R: Math.exp(-g), w: -1 + h / 3};
      }
      const [fFin, dfdxFin] = evalDenomAndDerivLog(m.rank, x, dVal, lnDArg, a, evalOpts);
      if (Number.isFinite(fFin) && Number.isFinite(dfdxFin)) {
        const R = fFin === 0 ? Infinity : (fFin > 0 ? Infinity : -Infinity);
        const w = fFin === 0 ? NaN : -1 + dfdxFin / (3 * fFin);
        return {a, D: dVal, f: fFin, f1, R, w};
      }
    }
    const [f, dfdx] = evalDenomAndDerivLog(m.rank, x, dVal, lnDArg, a, evalOpts);
    if (!Number.isFinite(f) || !Number.isFinite(dfdx)) {
      let h = null;
      if (m.rank === 1) h = 3;
      else if (m.rank === 2 || m.rank === 18 || m.rank === 20) h = a * (1 + x);
      else if (m.rank === 4) h = 2;
      else if (m.rank === 6 || m.rank === 11 || m.rank === 14) h = dVal;
      else if (m.rank === 7) h = a * x + a + 2;
      else if (m.rank === 10 || m.rank === 16 || m.rank === 19) h = 1;
      else if (m.rank === 13) h = (lnD + x) !== 0 ? a * lnD + 1 / (lnD + x) : Infinity;
      else if (m.rank === 15) h = dVal * dVal;
      if (h !== null) {
        if (Number.isFinite(f)) {
          const R = f === 0 ? Infinity : f1 / f;
          const w = f === 0 ? NaN : -1 + h / 3;
          return {a, D: dVal, f, f1, R, w};
        }
        // Compute representable R(a) = f(1)/f(a) in log-space when the dominant exponential
        // term of f(a) overflows binary64 while ln|f(1)| - ln|f(a)| stays representable.
        let R = 0;
        if (m.rank === 15) {
          R = Math.exp(-(dVal * dVal) * x);
        } else if (m.rank === 1) {
          R = Math.exp(-3 * x);
        } else if (m.rank === 4) {
          R = Math.exp(-2 * x);
        } else if (m.rank === 6 || m.rank === 11) {
          R = Math.exp(-dVal * x);
        } else if (m.rank === 7) {
          R = Math.exp(-(a + 2) * x);
        } else if (m.rank === 10 || m.rank === 16) {
          R = Math.exp(-x);
        } else if (m.rank === 18) {
          R = Math.exp(-a * x);
        } else if (m.rank === 14 && Number.isFinite(f1) && f1 !== 0) {
          R = Math.sign(f1) * Math.exp(Math.log(Math.abs(f1)) - (lnD + dVal * x));
        } else if (m.rank === 19 && Number.isFinite(f1) && f1 !== 0) {
          R = Math.sign(f1) * Math.exp(Math.log(Math.abs(f1)) - (3 * lnD + x));
        } else if (m.rank === 13 && Number.isFinite(f1) && f1 !== 0 && (lnD + x) !== 0) {
          R = Math.sign(f1) * Math.sign(lnD + x) *
            Math.exp(Math.log(Math.abs(f1)) - a * lnD - Math.log(Math.abs(lnD + x)));
        }
        return {a, D: dVal, f: Infinity, f1, R, w: -1 + h / 3};
      }
    }
    const R = f === 0 ? Infinity : f1 / f;
    const w = f === 0 ? NaN : -1 + dfdx / (3 * f);
    return {a, D: dVal, f, f1, R, w};
  }

  function wOfA(idOrRank, a, D, lnDOpt, opts) {
    return evalModel(idOrRank, a, D, lnDOpt, opts).w;
  }

  function rOfA(idOrRank, a, D, lnDOpt, opts) {
    return evalModel(idOrRank, a, D, lnDOpt, opts).R;
  }

  function q0Of(w0, omegaM) {
    if (typeof w0 !== "number" || !Number.isFinite(w0)) {
      throw new RangeError("w0 must be finite");
    }
    if (typeof omegaM !== "number" || !Number.isFinite(omegaM) || omegaM < 0 || omegaM > 1) {
      throw new RangeError("Omega_m must lie in [0, 1]");
    }
    return 0.5 * (omegaM + (1 + 3 * w0) * (1 - omegaM));
  }

  function wInfOf(idOrRank, D, lnDOpt) {
    const m = getModel(idOrRank);
    const dSupplied = D !== undefined;
    const dVal = dSupplied ? validateD(D) : m.dFit;
    validateConsistentParams(m, true, dVal, lnDOpt, null);
    const lnD = lnDOpt !== undefined ? lnDOpt : (dSupplied ? Math.log(dVal) : lnDFromLog10D(m.log10D));
    switch (m.rank) {
      case 1: return 0;
      case 2: case 3: case 7: case 18: case 20: return Infinity;
      case 4: return -1 / 3;
      case 5: case 8: case 9: case 10: case 16: case 19: return -2 / 3;
      case 6: case 11: case 14: return (dVal - 3) / 3;
      case 15: return (dVal * dVal - 3) / 3;
      case 12: case 17: {
        if (lnD === 0) return -1;
        return lnD < 0 ? -Infinity : Infinity;
      }
      case 13: {
        if (lnD <= 0) return -2 / 3;
        return Infinity;
      }
      default:
        throw new RangeError("Unsupported rank: " + m.rank);
    }
  }

  // Exact analytic formal-asymptote test (-1 <= w_inf < -1/3, finite) directly on (D, lnD).
  function isFormalWInfAccel(rank, D, lnDOpt) {
    const lnD = lnDOpt !== undefined ? lnDOpt : Math.log(D);
    switch (rank) {
      case 5: case 8: case 9: case 10: case 16: case 19:
        return true;
      case 6: case 11: case 14:
        return D < 2;
      case 15:
        return D * D < 2;
      case 12: case 17:
        return lnD === 0;
      case 13:
        return lnD <= 0;
      default:
        return false;
    }
  }

  function bisect(fn, lo, hi, iters = 110) {
    let flo = fn(lo);
    let fhi = fn(hi);
    if (flo === 0) return lo;
    if (fhi === 0) return hi;
    if (flo * fhi > 0) {
      throw new Error("Bisection bracket has no sign change");
    }
    for (let i = 0; i < iters; i++) {
      const mid = 0.5 * (lo + hi);
      if (mid === lo || mid === hi) break;
      const fmid = fn(mid);
      if (fmid === 0) return mid;
      if ((flo > 0 && fmid > 0) || (flo < 0 && fmid < 0)) {
        lo = mid;
        flo = fmid;
      } else {
        hi = mid;
        fhi = fmid;
      }
    }
    return 0.5 * (lo + hi);
  }

  // Authoritative pole record: x (= ln a) and log10a remain strictly nonzero even when
  // Math.exp(x) rounds to 1.0 in float64 (e.g. findPoles(1, 1e-6) has x ≈ 1e-18 > 0).
  function makePole(x, side, multiplicity) {
    const aVal = Math.exp(x);
    return {
      x,
      a: Number.isFinite(aVal) ? aVal : Infinity,
      log10a: x / LN10,
      side,
      multiplicity: multiplicity || 1
    };
  }

  function solvePFamilyPoles(lnK, p, exactCrit, onePlusLnPK, xStarDD) {
    // f(x) = exp(lnK + p * x) - x. Strictly positive on x <= 0 -> NEVER a past pole.
    // Uses the authoritative double-double onePlusLnPK and xStarDD from computeExtremumResidual.
    const xStar = xStarDD[0] + xStarDD[1];
    if (exactCrit) {
      return [makePole(xStar, "future", 2)];
    }
    if (onePlusLnPK > 0) return [];
    if (onePlusLnPK === 0) {
      return [makePole(xStar, "future", 2)];
    }
    const eps = -onePlusLnPK;
    // Near critical tangency (0 < eps < 1e-5), solve cancellation-free
    // expm1Minus(u) = eps with u = p * (x - xStar), matching evalDenomAndDerivLog identically.
    if (eps < 1e-5) {
      const scale = Math.sqrt(2 * eps);
      let loU = -Math.max(4 * scale, 1e-9);
      while (expm1Minus(loU) <= eps && loU > -100) loU *= 2;
      const u1 = bisect(u => expm1Minus(u) - eps, loU, 0, 120);
      let hiU = Math.max(4 * scale, 1e-9);
      while (expm1Minus(hiU) <= eps && hiU < 100) hiU *= 2;
      const u2 = bisect(u => expm1Minus(u) - eps, 0, hiU, 120);
      return [
        makePole((xStarDD[0] + u1 / p) + xStarDD[1], "future", 1),
        makePole((xStarDD[0] + u2 / p) + xStarDD[1], "future", 1)
      ];
    }
    // Two future poles: 0 < x1 < xStar < x2.
    // Left root in u = ln(x): g(u) = lnK + p * exp(u) - u = 0 on [lnK, logXStar].
    const c = -(lnK + Math.log(p));
    const logXStar = Math.log(c) - Math.log(p);
    const g = u => lnK + p * Math.exp(u) - u;
    let x1;
    if (g(lnK) <= 0) {
      x1 = Math.exp(lnK) || Number.MIN_VALUE;
    } else {
      const u1 = bisect(g, lnK, logXStar, 110);
      x1 = Math.exp(u1) || Number.MIN_VALUE;
    }
    // Right root in scaled coordinate u = p * x > c: u - ln(u) = c = -(lnK + ln(p)),
    // then x2 = u2 / p, preventing premature overflow of intermediate brackets/midpoints.
    if (!(p > 0) || !Number.isFinite(c) || !(c > 1)) {
      return [
        makePole(x1, "future", 1),
        {x: Infinity, a: Infinity, log10a: Infinity, log10A: Infinity, side: "future", multiplicity: 1, overflow: true}
      ];
    }
    const hU = u => u - Math.log(u) - c;
    let hiU = Math.max(c + Math.log(c) + 2, c + 2);
    while (hU(hiU) <= 0 && hiU < 1e300) hiU *= 2;
    if (hU(hiU) <= 0) {
      return [
        makePole(x1, "future", 1),
        {x: Infinity, a: Infinity, log10a: Infinity, log10A: Infinity, side: "future", multiplicity: 1, overflow: true}
      ];
    }
    const u2 = bisect(hU, c, hiU, 120);
    const x2 = u2 / p;
    if (!Number.isFinite(x2)) {
      const log10A2 = (u2 / LN10) / p;
      const finLog10A = Number.isFinite(log10A2) ? log10A2 : Infinity;
      return [
        makePole(x1, "future", 1),
        {x: Infinity, a: Infinity, log10a: finLog10A, log10A: finLog10A, side: "future", multiplicity: 1, overflow: true}
      ];
    }
    return [makePole(x1, "future", 1), makePole(x2, "future", 1)];
  }

  function polishSimplePole(rank, pole, dVal, param, avoidX) {
    if (!pole || pole.multiplicity !== 1 || pole.overflow || pole.side === "present") return pole;
    const x0 = pole.x;
    if (!Number.isFinite(x0) || x0 === 0 || Math.abs(x0) > 300) return pole;
    if (!(dVal > 1e-100 && dVal < 1e100) || Math.abs(param.lnD) > 300) return pole;
    const evalF = x => {
      const dd = evalDenomDDAtX(rank, x, param.lnD_dd, param.d_dd);
      return dd ? dd.f : NaN;
    };
    const f0 = evalF(x0);
    if (!Number.isFinite(f0) || f0 === 0) return pole;
    let half = Math.max(1e-13, 64 * Math.abs(x0) * Number.EPSILON);
    half = Math.min(half, 0.25 * Math.abs(x0));
    if (avoidX !== null && Number.isFinite(avoidX) && Math.abs(x0 - avoidX) > 0) {
      half = Math.min(half, 0.25 * Math.abs(x0 - avoidX));
    }
    if (!(half > 0)) return pole;
    let lo = x0 - half;
    let hi = x0 + half;
    let flo = evalF(lo);
    let fhi = evalF(hi);
    for (let k = 0; k < 6 && Number.isFinite(flo) && Number.isFinite(fhi) && flo * fhi > 0; k++) {
      half *= 4;
      if (half >= 0.4 * Math.abs(x0)) break;
      if (avoidX !== null && Number.isFinite(avoidX) && half >= 0.4 * Math.abs(x0 - avoidX)) break;
      lo = x0 - half;
      hi = x0 + half;
      flo = evalF(lo);
      fhi = evalF(hi);
    }
    if (!Number.isFinite(flo) || !Number.isFinite(fhi) || flo * fhi > 0) return pole;
    const xRefined = bisect(evalF, lo, hi, 80);
    return makePole(xRefined, pole.side, 1);
  }

  // Log-space (x = ln a) pole finder for all 20 models across D > 0, using the same
  // authoritative 106-bit ddLnD residual as evalModel().
  function findPoles(idOrRank, D, lnDOpt, opts) {
    let lnDArg = lnDOpt;
    let optObj = opts;
    if (lnDOpt && typeof lnDOpt === "object") {
      optObj = lnDOpt;
      lnDArg = undefined;
    }
    const m = getModel(idOrRank);
    const dSupplied = D !== undefined;
    const dVal = dSupplied ? validateD(D) : m.dFit;
    const {optObj: baseOpts, matchedCritical: exactCrit} = validateConsistentParams(m, true, dVal, lnDArg, optObj);
    const poleOpts = (!dSupplied && lnDArg === undefined && baseOpts.log10D === undefined)
      ? {...baseOpts, log10D: m.log10D}
      : baseOpts;
    const param = resolveParamDD(dVal, lnDArg, poleOpts);
    const lnD = param.lnD;
    const lnD_dd = param.lnD_dd;
    const d_dd = param.d_dd;
    const degenerate = isDegenerateNorm(m.rank, dVal, lnDArg, poleOpts);
    let poles = [];
    let avoidX = null;

    if (m.rank === 5 || m.rank === 11 || m.rank === 12 || m.rank === 17) {
      poles = [];
    } else if (m.rank === 1) {
      const ext = computeExtremumResidual(1, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      poles = solvePFamilyPoles(3 * lnD, 3, exactCrit, ext.uRes, ext.xStarDD);
    } else if (m.rank === 4) {
      const ext = computeExtremumResidual(4, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      poles = solvePFamilyPoles(2 * lnD, 2, exactCrit, ext.uRes, ext.xStarDD);
    } else if (m.rank === 6) {
      const ext = computeExtremumResidual(6, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      poles = solvePFamilyPoles(lnD, dVal, exactCrit, ext.uRes, ext.xStarDD);
    } else if (m.rank === 8) {
      const ext = computeExtremumResidual(8, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      poles = solvePFamilyPoles(-lnD, 1, exactCrit, -ext.uRes, ext.xStarDD);
    } else if (m.rank === 10) {
      const ext = computeExtremumResidual(10, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      poles = solvePFamilyPoles(3 * lnD, 1, exactCrit, ext.uRes, ext.xStarDD);
    } else if (m.rank === 15) {
      // f(a) = D * a^(D^2) - ln(a) has f_min = (1 + 3 ln D) / D^2 > 0 strictly for all
      // D > e^(-1/3): check uRes = 1 + 3 ln D BEFORE forming D * D to prevent overflow at huge D.
      const ext = computeExtremumResidual(15, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      if (exactCrit || ext.uRes === 0) {
        poles = [makePole(ext.xStar, "future", 2)];
      } else if (ext.uRes > 0) {
        poles = [];
      } else if (dVal < 1e-100) {
        // Solve p = D^2 strictly in log-space (lnP = 2 * lnD) so D * D never underflows.
        // Small root: ln(x_1) = ln(D) + u_1 with u_1 ~ D^3 < 1e-300 -> x_1 = D.
        const x1 = dVal;
        // Large root: u - ln(u) = -3 * ln(D) (u > 1), ln(x_2) = ln(u) - 2 * ln(D).
        const c = -3 * lnD;
        const hU = u => u - Math.log(u) - c;
        let hiU = Math.max(2, c + Math.log(c) + 2);
        while (hU(hiU) <= 0 && hiU < 1e300) hiU *= 2;
        const u2 = bisect(hU, 1, hiU, 120);
        const lnX2 = Math.log(u2) - 2 * lnD;
        const x2Val = Math.exp(lnX2);
        let pole2;
        if (!Number.isFinite(x2Val)) {
          const lnLog10A2 = lnX2 - Math.log(LN10);
          const log10A2 = Math.exp(lnLog10A2);
          const finLog10A = Number.isFinite(log10A2) ? log10A2 : Infinity;
          pole2 = {
            x: Infinity,
            a: Infinity,
            log10a: finLog10A,
            log10A: finLog10A,
            side: "future",
            multiplicity: 1,
            overflow: true
          };
        } else {
          pole2 = makePole(x2Val, "future", 1);
        }
        poles = [makePole(x1, "future", 1), pole2];
      } else {
        poles = solvePFamilyPoles(lnD, dVal * dVal, null, ext.uRes, ext.xStarDD);
      }
    } else if (m.rank === 16) {
      const ext = computeExtremumResidual(16, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      poles = solvePFamilyPoles(2 * lnD, 1, exactCrit, ext.uRes, ext.xStarDD);
    } else if (m.rank === 7 || m.rank === 18) {
      const ext = computeExtremumResidual(m.rank, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      if (exactCrit || ext.uRes === 0) {
        poles = [makePole(ext.xStar, "future", 2)];
      } else if (ext.uRes < 0) {
        if (Math.abs(ext.uRes) < 1e-4) {
          const crit = m.rank === 7 ? CRIT_RANK7 : CRIT_RANK18;
          const fDx = dx => evalRank7Or18NearCrit(m.rank, dx, ext.cDiff)[0];
          const scale = Math.sqrt((-2 * ext.cDiff) / crit.quadCurv);
          let loDx = -Math.max(4 * scale, 1e-9);
          while (fDx(loDx) <= 0 && loDx > -ext.xStar) loDx = Math.max(-ext.xStar, loDx * 2);
          const dx1 = bisect(fDx, loDx, 0, 120);
          let hiDx = Math.max(4 * scale, 1e-9);
          while (fDx(hiDx) <= 0 && hiDx < 10) hiDx *= 2;
          const dx2 = bisect(fDx, 0, hiDx, 120);
          const x1 = (ext.xStarDD[0] + dx1) + ext.xStarDD[1];
          const x2 = (ext.xStarDD[0] + dx2) + ext.xStarDD[1];
          poles = [makePole(x1, "future", 1), makePole(x2, "future", 1)];
        } else {
          // Overflow-free log-space solver across all positive D < D_crit (including tiny D like 1e-104 / 1e-155).
          // Rank 7: lnK = 3 ln D, g(x) = (a + 2)x; Rank 18: lnK = 2 ln D, g(x) = a*x.
          // At x = ext.xStar, lnK + g(xStar) - ln(xStar) = ext.uRes < 0, strictly bracketing 0 < x1 < xStar < x2.
          const lnK = (m.rank === 7 ? 3 : 2) * lnD;
          const gVal = x => {
            const a = Math.exp(x);
            return m.rank === 7 ? (a + 2) * x : a * x;
          };
          let x1;
          if (lnK < -40) {
            x1 = Math.exp(lnK) || Number.MIN_VALUE;
          } else {
            const logXStar = Math.log(ext.xStar);
            const hLeft = u => {
              const x = Math.exp(u);
              return lnK + gVal(x) - u;
            };
            if (hLeft(lnK) <= 0) {
              x1 = Math.exp(lnK) || Number.MIN_VALUE;
            } else {
              const u1 = bisect(hLeft, lnK, logXStar, 120);
              x1 = Math.exp(u1) || Number.MIN_VALUE;
            }
          }
          const hRight = x => lnK + gVal(x) - Math.log(x);
          let rhi = ext.xStar + 0.5;
          while (hRight(rhi) <= 0 && rhi < 50) rhi *= 2;
          const x2 = bisect(hRight, ext.xStar, rhi, 120);
          poles = [makePole(x1, "future", 1), makePole(x2, "future", 1)];
        }
      }
    } else if (m.rank === 2 || m.rank === 3 || m.rank === 20) {
      // g(x) = (a^q - 1) * x + lnK = 0, where q = 1 (Ranks 2, 20) or D (Rank 3),
      // evaluated with the unified 106-bit lnK_dd / d_dd whenever in safe DD range.
      const lnK_dd = m.rank === 20 ? [-2 * lnD_dd[0], -2 * lnD_dd[1]] : lnD_dd;
      const c = -(lnK_dd[0] + lnK_dd[1]);
      if (degenerate) {
        poles = [makePole(0, "present", 2)];
      } else if (c > 0) {
        const rate = m.rank === 3 ? dVal : 1;
        const useDD = c > 1e-250 && c < 1e100 && dVal > 1e-100 && dVal < 1e100;
        const g = x => {
          if (useDD && Math.abs(rate * x) < 500 && Math.abs(x) < 1e100) {
            const qx = m.rank === 3 ? ddMul(d_dd, [x, 0]) : [x, 0];
            const res = ddAdd(ddMul(ddExpm1(qx), [x, 0]), lnK_dd);
            return res[0] + res[1];
          }
          const em1 = Math.expm1(rate * x);
          if (!Number.isFinite(em1)) return x >= 0 ? Infinity : -Infinity;
          return em1 * x - c;
        };
        const scale = Math.sqrt(c) / Math.sqrt(rate);
        let lo = -Math.max(2 * scale, 2 * c);
        while (g(lo) <= 0 && lo > -1e300) lo *= 2;
        const xPast = bisect(g, lo, 0, 120);
        const hiCap = rate > 700 / 1e300 ? 700 / rate : 1e300;
        let hi = Math.min(2 * scale, hiCap);
        while (g(hi) <= 0 && hi < 1e300) hi *= 2;
        const xFuture = bisect(g, 0, hi, 120);
        poles = [makePole(xPast, "past", 1), makePole(xFuture, "future", 1)];
      }
    } else if (m.rank === 19) {
      // f(x) = D^3 exp(x) - ln(D) - x; global min at xStar = -3 ln(D), fStar = 1 + 2 ln(D).
      // For 0 < D <= e^(-1/2), f(0) = D^3 - ln(D) > 0 and xStar >= 1.5 > 0 => future poles only.
      const ext = computeExtremumResidual(19, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      if (exactCrit || ext.uRes === 0) {
        poles = [makePole(ext.xStar, "future", 2)];
      } else if (ext.uRes < 0) {
        const target = -ext.uRes;
        let loDx = -Math.max(2, target + 2);
        while (expm1Minus(loDx) <= target && loDx > -1e300) loDx *= 2;
        const dx1 = bisect(dx => expm1Minus(dx) - target, loDx, 0, 120);
        let dx2;
        if (target < 1e-5) {
          let hiDx = Math.max(4 * Math.sqrt(2 * target), 1e-9);
          while (expm1Minus(hiDx) <= target && hiDx < 100) hiDx *= 2;
          dx2 = bisect(dx => expm1Minus(dx) - target, 0, hiDx, 120);
        } else {
          // exp(dx) = 1 + target + dx <=> dx - ln(1 + target + dx) = 0 (overflow-free for all D > 0).
          const h2 = dx => dx - Math.log(1 + target + dx);
          let hiDx = Math.max(2, Math.log(1 + target) + 2);
          while (h2(hiDx) <= 0 && hiDx < 1e300) hiDx *= 2;
          dx2 = bisect(h2, 0, hiDx, 120);
        }
        poles = [
          makePole((ext.xStarDD[0] + dx1) + ext.xStarDD[1], "future", 1),
          makePole((ext.xStarDD[0] + dx2) + ext.xStarDD[1], "future", 1)
        ];
      }
    } else if (m.rank === 14) {
      // f(x) = D exp(D x) - ln(D) - x; f(0) = D - ln(D) >= 1 > 0 always.
      // Substituting v = D x + 2 ln(D) transforms f(x) = 0 identically into
      // expm1Minus(v) = -(1 + (2 - D) ln(D)), avoiding D^2/xStar overflow/underflow for all D > 0.
      const ext = computeExtremumResidual(14, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      if (exactCrit || ext.uRes === 0) {
        poles = [makePole(ext.xStar, exactCrit ? exactCrit.side : (lnD > 0 ? "past" : "future"), 2)];
      } else if (ext.uRes < 0) {
        const side = lnD > 0 ? "past" : "future";
        const target = -ext.uRes;
        let x1, x2;
        if (!Number.isFinite(target) && dVal > 2) {
          x1 = -lnD;
          x2 = (Math.log(lnD) - lnD) / dVal;
        } else {
          let lo1 = -Math.max(2, target + 2);
          while (expm1Minus(lo1) <= target && lo1 > -1e300) lo1 *= 2;
          const v1 = bisect(v => expm1Minus(v) - target, lo1, 0, 120);
          let hi2 = Math.max(2, Math.log(target + 2) + 2);
          while (expm1Minus(hi2) <= target && hi2 < 709) hi2 = Math.min(709, hi2 * 2);
          const v2 = bisect(v => expm1Minus(v) - target, 0, hi2, 120);
          if (target < 1e-5) {
            x1 = (ext.xStarDD[0] + v1 / dVal) + ext.xStarDD[1];
            x2 = (ext.xStarDD[0] + v2 / dVal) + ext.xStarDD[1];
          } else {
            x1 = Math.exp(v1 - lnD) - lnD;
            x2 = (v2 - 2 * lnD) / dVal;
          }
        }
        poles = [makePole(x1, side, 1), makePole(x2, side, 1)];
      }
    } else if (m.rank === 9) {
      // f(x) = D (ln D + x) - exp(x); global max at xStar = ln D, fStar = D (2 ln D - 1).
      const ext = computeExtremumResidual(9, dVal, poleOpts, lnDArg);
      avoidX = ext.xStar;
      if (exactCrit || ext.uRes === 0) {
        poles = [makePole(ext.xStar, "future", 2)];
      } else if (ext.uRes > 0) {
        const twoLnDMinus1 = ext.uRes;
        let x2;
        if (twoLnDMinus1 < 1e-5) {
          let hiDx = Math.max(4 * Math.sqrt(2 * twoLnDMinus1), 1e-9);
          while (expm1Minus(hiDx) <= twoLnDMinus1 && hiDx < 100) hiDx *= 2;
          const dx2 = bisect(dx => expm1Minus(dx) - twoLnDMinus1, 0, hiDx, 120);
          x2 = (ext.xStarDD[0] + dx2) + ext.xStarDD[1];
        } else {
          // Solve x - ln(D) - ln(ln(D) + x) = 0 directly in x = ln(a) without calling Math.exp(x).
          const hFuture = x => x - lnD - Math.log(lnD + x);
          let hi = ext.xStar + Math.max(2, Math.log(2 * ext.xStar) + 2);
          while (hFuture(hi) <= 0 && hi < 1e300) hi += Math.max(4, hi - ext.xStar);
          x2 = bisect(hFuture, ext.xStar, hi, 120);
        }
        const nearDeg = Math.abs(dVal * lnD - 1) < 1e-10 && dVal > 1 && dVal < 3;
        const log10DOpt = (typeof poleOpts.log10D === "number" && Number.isFinite(poleOpts.log10D))
          ? poleOpts.log10D
          : undefined;
        const f0 = nearDeg ? ddDlnDMinus1(dVal, log10DOpt, lnDArg) : (lnD - Math.exp(-lnD));
        if (degenerate || f0 === 0) {
          poles = [makePole(0, "present", 1), makePole(x2, "future", 1)];
        } else if (f0 > 0) {
          // Solve ln(D) + x - exp(x - ln(D)) = 0 on [-ln(D), 0] without D * ln(D) overflow.
          const gPast = nearDeg
            ? (x => evalDenomAndDerivLog(9, x, dVal, lnDArg, undefined, poleOpts)[0])
            : (x => lnD + x - Math.exp(x - lnD));
          const x1 = (!nearDeg && gPast(-lnD) === 0) ? -lnD : bisect(gPast, -lnD, 0, 120);
          poles = [makePole(x1, "past", 1), makePole(x2, "future", 1)];
        } else if (twoLnDMinus1 < 1e-5) {
          let loDx = -Math.min(ext.xStar, Math.max(4 * Math.sqrt(2 * twoLnDMinus1), 1e-9));
          while (expm1Minus(loDx) <= twoLnDMinus1 && loDx > -ext.xStar) loDx = Math.max(-ext.xStar, loDx * 2);
          const dx1 = bisect(dx => expm1Minus(dx) - twoLnDMinus1, loDx, 0, 120);
          const x1 = (ext.xStarDD[0] + dx1) + ext.xStarDD[1];
          poles = [makePole(x1, "future", 1), makePole(x2, "future", 1)];
        } else {
          const gLeft = nearDeg
            ? (x => evalDenomAndDerivLog(9, x, dVal, lnDArg, undefined, poleOpts)[0])
            : (x => lnD + x - Math.exp(x - lnD));
          const x1 = bisect(gLeft, 0, ext.xStar, 120);
          poles = [makePole(x1, "future", 1), makePole(x2, "future", 1)];
        }
      }
    } else if (m.rank === 13) {
      // f(x) = D^a (ln D + x) - a. No roots for 0 < D <= 1 (lnD <= 0).
      // For D > 1 (L = lnD > 0): unique root on x > -L; use double-double f(0) near D = e^Omega
      // and overflow-free log-space G(x) = exp(x + ln(L)) + ln(L + x) - x = 0 elsewhere.
      if (lnD > 0) {
        const L = lnD;
        const lnL = Math.log(L);
        const nearZero = Math.abs(dVal * L - 1) < 1e-10 && dVal > 1 && dVal < 3;
        if (degenerate) {
          poles = [makePole(0, "present", 1)];
        } else if (nearZero) {
          const f13 = x => evalDenomAndDerivLog(13, x, dVal, lnDArg, undefined, poleOpts)[0];
          const f0 = f13(0);
          if (f0 === 0) {
            poles = [makePole(0, "present", 1)];
          } else if (f0 > 0) {
            const xPast = bisect(f13, -L, 0, 120);
            poles = [makePole(xPast, "past", 1)];
          } else {
            const xFuture = bisect(f13, 0, 1, 120);
            poles = [makePole(xFuture, "future", 1)];
          }
        } else if (L + lnL > 0) {
          // Past pole on (-L, 0): solve in t = ln(L + x) so L + x = exp(t) avoids cancellation near -L.
          const gPast = t => {
            const u = Math.exp(t);
            const arg = u - L + lnL;
            const eTerm = arg > 709 ? Infinity : Math.exp(arg);
            return eTerm + t - u + L;
          };
          if (gPast(lnL) <= 0) {
            poles = [makePole(0, "present", 1)];
          } else {
            const tRoot = bisect(gPast, -L - 1, lnL, 120);
            const xPast = Math.exp(tRoot) - L;
            poles = [makePole(xPast, "past", 1)];
          }
        } else {
          // Future pole on (0, +Infinity): G(x) = exp(x + lnL) + ln(L + x) - x = 0.
          const gFut = x => {
            const arg = x + lnL;
            const eTerm = arg > 709 ? Infinity : Math.exp(arg);
            return eTerm + Math.log(L + x) - x;
          };
          let lo = 0;
          if (-lnL > 1 && gFut(-lnL) < 0) {
            lo = -lnL;
          }
          let hi = Math.max(2, -lnL + Math.log(Math.max(2, -lnL)) + 2);
          while (gFut(hi) <= 0 && hi < 1e300) hi += Math.max(4, hi - lo);
          const xFuture = bisect(gFut, lo, hi, 120);
          poles = [makePole(xFuture, "future", 1)];
        }
      }
    }

    if (!exactCrit && poles.length > 0 && m.rank !== 2 && m.rank !== 3 && m.rank !== 20) {
      poles = poles.map(p => polishSimplePole(m.rank, p, dVal, param, avoidX));
    }

    const past = poles.filter(p => p.side === "past");
    const present = poles.filter(p => p.side === "present");
    const future = poles.filter(p => p.side === "future");
    return {
      rank: m.rank,
      id: m.id,
      D: dVal,
      degenerate,
      past,
      present,
      future,
      all: poles
    };
  }

  // Remaining proper time to Big Rip (in Gyr) for Ranks 12 and 17 when D < 1 (ln D < 0):
  // t_rip - t_0 = (1/H_0) * int_1^inf da / (a * sqrt(Omega_m a^-3 + (1 - Omega_m) exp(gamma (a - 1)))).
  function bigRipTimeGyr(idOrRank, D, h, omegaM, lnDOpt) {
    const m = getModel(idOrRank);
    if (m.rank !== 12 && m.rank !== 17) return null;
    const dSupplied = D !== undefined;
    const dVal = dSupplied ? validateD(D) : m.dFit;
    validateConsistentParams(m, true, dVal, lnDOpt, null);
    const lnD = lnDOpt !== undefined ? lnDOpt : (dSupplied ? Math.log(dVal) : lnDFromLog10D(m.log10D));
    if (lnD >= 0) return null;
    const hVal = h === undefined ? m.h : h;
    const omVal = omegaM === undefined ? m.omegaM : omegaM;
    if (typeof hVal !== "number" || !Number.isFinite(hVal) || hVal <= 0) {
      throw new RangeError("Hubble parameter h must be positive");
    }
    if (typeof omVal !== "number" || !Number.isFinite(omVal) || omVal < 0 || omVal >= 1) {
      throw new RangeError("Omega_m must lie in [0, 1)");
    }
    const k = m.rank === 12 ? 2 : 3;
    const gamma = -k * lnD;
    if (gamma <= 0) return null;
    const h0InvGyr = H0_INV_GYR_100 / hVal;
    // Composite Simpson in x = ln(a) with log-space cutoff ln(700) - ln(gamma) and
    // overflow-free exponent gamma*(exp(x)-1) = exp(x + ln(gamma)) for large x.
    const lnGamma = Math.log(gamma);
    const lnCut = Math.log(700) - lnGamma;
    const xMax = lnCut > 50 ? lnCut : Math.log1p(Math.exp(lnCut));
    const n = 16000;
    const dx = xMax / n;
    let sum = 0;
    for (let i = 0; i <= n; i++) {
      const x = i * dx;
      let exponent;
      if (x < 50) {
        exponent = gamma * Math.expm1(x);
      } else {
        const logExp = x + lnGamma;
        exponent = logExp > 6.56 ? Infinity : Math.exp(logExp);
      }
      const de = exponent > 700 ? Infinity : (1 - omVal) * Math.exp(exponent);
      const invE = de === Infinity ? 0 : 1 / Math.sqrt(omVal * Math.exp(-3 * x) + de);
      const weight = (i === 0 || i === n) ? 1 : (i % 2 === 1 ? 4 : 2);
      sum += weight * invE;
    }
    return h0InvGyr * sum * dx / 3;
  }

  // Sample normalized density R(a) on each open subinterval of (0, 1] split by past poles.
  function pastIntervals(idOrRank, D, polesOpt, lnDOpt, opts) {
    const m = getModel(idOrRank);
    const dSupplied = D !== undefined;
    const dVal = dSupplied ? validateD(D) : m.dFit;
    const {optObj: baseOpts} = validateConsistentParams(m, true, dVal, lnDOpt, opts);
    const evalOpts = (!dSupplied && lnDOpt === undefined && baseOpts.log10D === undefined)
      ? {...baseOpts, log10D: m.log10D}
      : baseOpts;
    const poles = polesOpt || findPoles(m.rank, dVal, lnDOpt, evalOpts);
    if (poles.degenerate) return [];
    const sortedPast = [...poles.past].sort((u, v) => u.x - v.x);
    const bounds = [0, ...sortedPast.map(p => p.a), 1];
    const intervals = [];
    for (let i = 0; i < bounds.length - 1; i++) {
      const lo = bounds[i];
      const hi = bounds[i + 1];
      if (!(hi > lo)) continue;
      let aMid;
      if (lo === 0) {
        aMid = hi > 0.2 ? 0.1 : hi * 0.5;
      } else if (lo < 0.5 && 0.5 < hi) {
        aMid = 0.5;
      } else {
        aMid = 0.5 * (lo + hi);
      }
      if (!(aMid > 0 && Number.isFinite(aMid))) continue;
      const val = evalModel(m.rank, aMid, dVal, lnDOpt, evalOpts);
      intervals.push({
        lo,
        hi,
        aMid,
        R: val.R,
        negative: Number.isFinite(val.R) && val.R < 0
      });
    }
    return intervals;
  }

  const CONVEX_EXTREMUM_RANKS = new Set([1, 4, 5, 6, 7, 10, 11, 14, 15, 16, 18, 19]);

  // Summarize a single model at a chosen log10(D) (default: Table 2 fit).
  function summarize(idOrRank, log10D, opts) {
    const m = getModel(idOrRank);
    const l10 = log10D === undefined ? m.log10D : clampLog10D(log10D);
    if (opts && opts.log10D !== undefined && opts.log10D !== null) {
      const optL10 = validateLog10D(opts.log10D);
      if (Math.abs(l10 - optL10) > 1e-12 * Math.max(1, Math.abs(l10))) {
        throw new RangeError("Inconsistent log10D and opts.log10D arguments");
      }
    }
    const exactCritical = Boolean(opts && opts.exactCritical === true);
    const matchedCriticalPoint = exactCritical ? validateExactCritical(m, l10, opts) : null;
    const exactDegenerate = validateExactDegenerate(m, l10, opts);
    const D = matchedCriticalPoint ? matchedCriticalPoint.d : Math.pow(10, l10);
    const lnD = lnDFromLog10D(l10);
    const poleOpts = {
      exactCritical,
      criticalToken: matchedCriticalPoint ? matchedCriticalPoint.token : (opts && opts.criticalToken ? opts.criticalToken : null),
      exactDegenerate,
      log10D: l10
    };
    validateConsistentParams(m, true, D, lnD, poleOpts);
    const poles = findPoles(m.rank, D, lnD, poleOpts);
    const wInf = wInfOf(m.rank, D, lnD);
    const bigRipGyr = bigRipTimeGyr(m.rank, D, m.h, m.omegaM, lnD);
    const atTable2Fit = !exactCritical && !exactDegenerate && l10 === m.log10D;
    const intervals = pastIntervals(m.rank, D, poles, lnD, poleOpts);
    let w0 = null, q0 = null, r05 = null;
    let aMin = null, fMin = null, aMax = null, fMax = null;
    let aExtremum = null, fExtremum = null, extremumKind = null;
    if (!poles.degenerate) {
      w0 = wOfA(m.rank, 1, D, lnD, poleOpts);
      q0 = q0Of(w0, m.omegaM);
      r05 = rOfA(m.rank, 0.5, D, lnD, poleOpts);
    }
    const doublePole = !poles.degenerate ? (poles.all.find(p => p.multiplicity === 2) || null) : null;
    const ext = computeExtremumResidual(m.rank, D, poleOpts, lnD);
    if (ext && ext.kind === "max") {
      // Strictly concave denominators (f''(a) = -D / a^2 < 0): stationary point a_* = D is a global MAXIMUM.
      extremumKind = "max";
      aMax = doublePole ? doublePole.a : ext.aStar;
      fMax = doublePole ? 0 : ext.fExt;
      aExtremum = aMax;
      fExtremum = fMax;
    } else if (m.rank === 5) {
      extremumKind = "min";
      aMin = 1 / D;
      fMin = 1;
      aExtremum = aMin;
      fExtremum = fMin;
    } else if (m.rank === 11) {
      extremumKind = "min";
      aMin = 1;
      fMin = 1;
      aExtremum = aMin;
      fExtremum = fMin;
    } else if (ext && ext.kind === "min") {
      extremumKind = "min";
      if (doublePole) {
        aMin = doublePole.a;
        fMin = 0;
      } else if (m.rank === 7 || m.rank === 18) {
        if (Math.abs(ext.uRes) < 0.75) {
          const minInfo = computeRank7Or18Min(m.rank, ext.cDiff);
          aMin = minInfo.aMin;
          fMin = minInfo.fMin;
        }
      } else {
        aMin = ext.aStar;
        fMin = ext.fExt;
      }
      aExtremum = aMin;
      fExtremum = fMin;
    } else if (CONVEX_EXTREMUM_RANKS.has(m.rank)) {
      extremumKind = "min";
    }
    const pastPositive = !poles.degenerate && poles.past.length === 0 && r05 !== null && r05 > 0;
    const acceleratingToday = q0 !== null && q0 < 0;
    const formalWInfAccel = isFormalWInfAccel(m.rank, D, lnD);
    const accessibleAccelFuture = formalWInfAccel && poles.future.length === 0 && !poles.degenerate;
    const finiteAccelFuture = accessibleAccelFuture;
    const uniformWLimit = m.minimaxGap === 0;
    const globallyPoleFree = m.poleFreeAllD;

    return {
      rank: m.rank,
      id: m.id,
      expr: m.expr,
      shortExpr: m.shortExpr,
      score: m.score,
      chi2: m.chi2,
      complexity: m.complexity,
      scoreDiff: m.scoreDiff,
      log10DFit: m.log10D,
      log10D: l10,
      D,
      lnD,
      atTable2Fit,
      matchedCriticalPoint,
      h: m.h,
      omegaM: m.omegaM,
      s8: m.s8,
      dCrit: m.dCrit,
      log10DCrit: m.log10DCrit,
      dCritLabel: m.dCritLabel,
      dCritLow: m.dCritLow,
      log10DCritLow: m.log10DCritLow,
      dCritLowLabel: m.dCritLowLabel,
      criticalPoints: m.criticalPoints,
      equivClass: m.equivClass,
      archetype: m.archetype,
      cs2PoleNote: m.cs2PoleNote || null,
      w0,
      q0,
      r05,
      wInf,
      formalWInfAccel,
      accessibleAccelFuture,
      finiteAccelFuture,
      aMin,
      fMin,
      aMax,
      fMax,
      aExtremum,
      fExtremum,
      extremumKind,
      minimaxGap: m.minimaxGap,
      minimaxExact: m.minimaxExact,
      bigRipGyr,
      poles,
      pastIntervals: intervals,
      checks: {
        F1: pastPositive,
        F2: pastPositive && acceleratingToday,
        F3: pastPositive && acceleratingToday && accessibleAccelFuture,
        F4: pastPositive && acceleratingToday && accessibleAccelFuture && uniformWLimit,
        F5: pastPositive && acceleratingToday && accessibleAccelFuture && uniformWLimit && globallyPoleFree
      }
    };
  }

  // Exact 5-stage benchmark-defined background-selection cascade on the 20 Table 2 fits.
  function cascade() {
    const rows = MODELS.map(m => summarize(m.id));
    const stageDefs = [
      {
        id: "F0",
        key: null,
        labelEn: "Table 2 benchmark",
        labelZh: "表 2 候选全集",
        ruleEn: "All 20 top-scoring CosmoGen symbolic-regression models (arXiv:2509.15453v2, p. 7).",
        ruleZh: "论文表 2 排名前 20 的 CosmoGen 符号回归暗能量模型（arXiv:2509.15453v2 第 7 页）。"
      },
      {
        id: "F1",
        key: "F1",
        labelEn: "F1 · Regular positive past",
        labelZh: "F1 · 过去无奇点且正密度",
        ruleEn: "No pole on a ∈ (0, 1] and R(a) > 0 throughout cosmic history. Drops Rank 20 (past pole a₋ ≈ 0.5682, R(0.5) ≈ −4.01).",
        ruleZh: "在 a ∈ (0, 1] 内无奇点且密度恒正。排除第 20 名（过去奇点 a₋ ≈ 0.5682，R(0.5) ≈ −4.01）。"
      },
      {
        id: "F2",
        key: "F2",
        labelEn: "F2 · Accelerating today",
        labelZh: "F2 · 当今宇宙加速膨胀",
        ruleEn: "Flat-FLRW present deceleration q₀ < 0. Drops Rank 14 (q₀ ≈ +0.0746 > 0 despite w₀ ≈ −0.372).",
        ruleZh: "平坦 FLRW 当今减速因子 q₀ < 0。排除第 14 名（虽有 w₀ ≈ −0.372，但 q₀ ≈ +0.0746 > 0）。"
      },
      {
        id: "F3",
        key: "F3",
        labelEn: "F3 · Finite accelerating future",
        labelZh: "F3 · 未来渐近有限且加速",
        ruleEn: "Finite asymptotic −1 ≤ w∞ < −1/3. Drops Big Rip (Ranks 12, 17: w∞ = −∞) and non-accelerating/super-stiff futures (Ranks 1, 2, 3, 4, 7, 18; Rank 4 hits w∞ = −1/3).",
        ruleZh: "未来渐近满足有限的 −1 ≤ w∞ < −1/3。排除大撕裂（第 12、17 名：w∞ = −∞）与非加速/超硬渐近（第 1、2、3、4、7、18 名；第 4 名恰为 −1/3）。"
      },
      {
        id: "F4",
        key: "F4",
        labelEn: "F4 · Uniform past w → −1 limit",
        labelZh: "F4 · 过去一致逼近 w → −1",
        ruleEn: "Zero minimax equation-of-state gap inf_D sup_(0,1] |w(a; D) + 1| = 0 (equation-of-state limit, not uniform density R → 1). Leaves Ranks 5, 11, 19.",
        ruleZh: "状态方程过去极小极大间隙 inf_D sup_(0,1] |w(a; D) + 1| = 0（指状态方程一致逼近，而非密度 R 一致趋于 1）。仅留第 5、11、19 名。"
      },
      {
        id: "F5",
        key: "F5",
        labelEn: "F5 · Pole-free for all D > 0",
        labelZh: "F5 · 对所有 D > 0 全局无奇点",
        ruleEn: "Denominator stays nonzero on (0, ∞) for every D > 0. Drops Rank 19 (poles for D ≤ e^(−1/2)), leaving Ranks 5 & 11 (both still have adiabatic c_s² poles, omitted by the paper's homogeneous-fluid runs).",
        ruleZh: "对任意 D > 0 分母在 (0, ∞) 均无零点。排除第 19 名（D ≤ e^(−1/2) 出现奇点），仅剩第 5、11 名（二者在绝热声速 c_s² 中仍有奇点，论文按均匀流体忽略微扰）。"
      }
    ];

    let prevIds = rows.map(r => r.id);
    const stages = stageDefs.map(def => {
      const survivors = def.key ? rows.filter(r => r.checks[def.key]) : rows;
      const survivorIds = survivors.map(r => r.id);
      const dropped = prevIds.filter(id => !survivorIds.includes(id));
      prevIds = survivorIds;
      return {
        ...def,
        count: survivors.length,
        survivors: survivorIds,
        survivorRanks: survivors.map(r => r.rank),
        dropped,
        droppedRanks: dropped.map(id => getModel(id).rank)
      };
    });
    return {
      total: rows.length,
      distinctFamilies: 16,
      equivalenceClasses: EQUIVALENCE_CLASSES,
      stages,
      models: rows
    };
  }

  // Sample w(a) or R(a) over [aMin, aMax], splitting cleanly at poles so SVG polylines never jump asymptotes.
  function sampleCurve(idOrRank, log10D, options) {
    const m = getModel(idOrRank);
    const l10 = log10D === undefined ? m.log10D : clampLog10D(log10D);
    const opts = options || {};
    if (opts.log10D !== undefined && opts.log10D !== null) {
      const optL10 = validateLog10D(opts.log10D);
      if (Math.abs(l10 - optL10) > 1e-12 * Math.max(1, Math.abs(l10))) {
        throw new RangeError("Inconsistent log10D and opts.log10D arguments");
      }
    }
    const D = Math.pow(10, l10);
    const lnD = lnDFromLog10D(l10);
    const aMin = opts.aMin !== undefined ? validateA(opts.aMin) : 0.05;
    const aMax = opts.aMax !== undefined ? validateA(opts.aMax) : 3.0;
    const steps = opts.steps !== undefined ? opts.steps : 320;
    if (!(aMax > aMin)) throw new RangeError("aMax must exceed aMin");
    if (!Number.isInteger(steps) || steps < 10 || steps > 2000) {
      throw new RangeError("steps must be an integer in [10, 2000]");
    }
    const matchedCritical = opts.exactCritical === true ? validateExactCritical(m, l10, opts) : null;
    const exactDegenerate = validateExactDegenerate(m, l10, opts);
    const poleOpts = {
      exactCritical: Boolean(opts.exactCritical === true),
      criticalToken: matchedCritical ? matchedCritical.token : (opts.criticalToken || null),
      exactDegenerate,
      log10D: l10
    };
    validateConsistentParams(m, true, D, lnD, poleOpts);
    const poles = findPoles(m.rank, D, lnD, poleOpts);
    if (poles.degenerate) {
      return {degenerate: true, poles, inWindowPoles: [], subResolutionBranches: [], segments: []};
    }
    const xMin = Math.log(aMin);
    const xMax = Math.log(aMax);
    const inWindowPoleRecords = poles.all
      .filter(p => Number.isFinite(p.x) && p.x > xMin && p.x < xMax)
      .sort((u, v) => u.x - v.x);
    const inWindow = inWindowPoleRecords.map(p => p.a);
    const protectOne = !poles.degenerate && poles.present.length === 0 && aMin <= 1 && 1 <= aMax;
    const ext = computeExtremumResidual(m.rank, D, poleOpts, lnD);
    let aStar = null;
    let xStar = null;
    if (ext) {
      if ((m.rank === 7 || m.rank === 18) && Math.abs(ext.uRes) < 0.75) {
        const minInfo = computeRank7Or18Min(m.rank, ext.cDiff);
        aStar = minInfo.aMin;
        xStar = minInfo.xMin;
      } else if (m.rank !== 7 && m.rank !== 18 && Number.isFinite(ext.aStar) && ext.aStar > 0) {
        aStar = ext.aStar;
        xStar = ext.xStar;
      }
    } else {
      aStar = stationaryPointA(m.rank, D, lnD);
      xStar = aStar !== null ? Math.log(aStar) : null;
    }

    // Split [xMin, xMax] in log-space x = ln(a) so poles that round to the same float64 a
    // (e.g. Rank 2 at log10D = -1e-100) NEVER merge outer branches across the excluded interval.
    const boundaries = [{x: xMin, isPole: false}];
    for (const p of inWindowPoleRecords) boundaries.push({x: p.x, isPole: true});
    boundaries.push({x: xMax, isPole: false});

    const intervals = [];
    const subResolutionBranches = [];
    for (let i = 0; i < boundaries.length - 1; i++) {
      const leftB = boundaries[i];
      const rightB = boundaries[i + 1];
      const rawLoX = leftB.x;
      const rawHiX = rightB.x;
      if (!(rawHiX > rawLoX)) continue;
      const containsOne = protectOne && (leftB.isPole ? rawLoX < 0 : rawLoX <= 0) && (rightB.isPole ? 0 < rawHiX : 0 <= rawHiX);
      const gapLeft = containsOne && leftB.isPole ? Math.min(rawHiX - rawLoX, -rawLoX) : (rawHiX - rawLoX);
      const gapRight = containsOne && rightB.isPole ? Math.min(rawHiX - rawLoX, rawHiX) : (rawHiX - rawLoX);
      const epsLoX = leftB.isPole ? Math.min(1e-4, 0.1 * gapLeft) : 0;
      const epsHiX = rightB.isPole ? Math.min(1e-4, 0.1 * gapRight) : 0;
      const loX = rawLoX + epsLoX;
      const hiX = rawHiX - epsHiX;
      let loA = leftB.isPole ? Math.exp(loX) : aMin;
      let hiA = rightB.isPole ? Math.exp(hiX) : aMax;

      // Guard against float64 a rounding back onto or across a pole boundary.
      if (leftB.isPole && Math.log(loA) <= rawLoX) {
        if (containsOne && rawLoX < 0) {
          loA = 1;
        } else if (!rightB.isPole) {
          const pA = Math.exp(rawLoX);
          loA = pA + Math.min(1e-4, 0.1 * Math.max(0, hiA - pA));
        }
      }
      if (rightB.isPole && Math.log(hiA) >= rawHiX) {
        if (containsOne && rawHiX > 0) {
          hiA = 1;
        } else if (!leftB.isPole) {
          const pA = Math.exp(rawHiX);
          hiA = pA - Math.min(1e-4, 0.1 * Math.max(0, pA - loA));
        }
      }

      const loValid = !leftB.isPole || Math.log(loA) > rawLoX;
      const hiValid = !rightB.isPole || Math.log(hiA) < rawHiX;
      if (!(loValid && hiValid && hiA > loA)) {
        if (leftB.isPole && rightB.isPole) {
          subResolutionBranches.push({
            loX: rawLoX,
            hiX: rawHiX,
            widthX: rawHiX - rawLoX,
            containsPresent: containsOne
          });
        }
        continue;
      }
      intervals.push({loA, hiA, rawLoX, rawHiX, hasLeftPole: leftB.isPole, hasRightPole: rightB.isPole, containsOne});
    }

    const totalSpan = aMax - aMin;
    const segments = [];
    for (const iv of intervals) {
      const {loA, hiA, rawLoX, rawHiX, hasLeftPole, hasRightPole, containsOne} = iv;
      const segSteps = Math.max(12, Math.round(steps * (hiA - loA) / totalSpan));
      const pts = [];
      let hasOne = false;
      for (let i = 0; i <= segSteps; i++) {
        const a = loA + (hiA - loA) * i / segSteps;
        const x = Math.log(a);
        if ((hasLeftPole && x <= rawLoX) || (hasRightPole && x >= rawHiX)) continue;
        if (a === 1) hasOne = true;
        const val = evalModel(m.rank, a, D, lnD, poleOpts);
        pts.push({a, w: val.w, R: val.R});
      }
      if (containsOne && !hasOne && loA <= 1 && 1 <= hiA) {
        const val1 = evalModel(m.rank, 1, D, lnD, poleOpts);
        const pos = pts.findIndex(pt => pt.a > 1);
        if (pos === -1) pts.push({a: 1, w: val1.w, R: val1.R});
        else pts.splice(pos, 0, {a: 1, w: val1.w, R: val1.R});
      }
      if (aStar !== null && xStar !== null &&
          (!hasLeftPole || xStar > rawLoX) && (!hasRightPole || xStar < rawHiX) &&
          loA < aStar && aStar < hiA && !pts.some(pt => pt.a === aStar)) {
        const valStar = evalModel(m.rank, aStar, D, lnD, poleOpts);
        const pos = pts.findIndex(pt => pt.a > aStar);
        if (pos === -1) pts.push({a: aStar, w: valStar.w, R: valStar.R});
        else pts.splice(pos, 0, {a: aStar, w: valStar.w, R: valStar.R});
      }
      if (pts.length > 0) segments.push(pts);
    }
    return {degenerate: false, poles, inWindowPoles: inWindow, inWindowPoleRecords, subResolutionBranches, segments};
  }

  // Bounded numerical supremum estimate of sup_{a in [exp(-50), 1]} |w(a; D) + 1|
  // for pole-free D via grid + golden-section search (not a global analytic proof).
  function supPastAbsWPlus1(rank, D) {
    const poles = findPoles(rank, D);
    if (poles.degenerate || poles.past.length > 0) return Infinity;
    const evalObj = x => {
      const a = Math.exp(x);
      if (a === 0) return 0;
      const w = wOfA(rank, a, D);
      return Number.isFinite(w) ? Math.abs(w + 1) : Infinity;
    };
    const xs = [];
    for (let i = 0; i <= 120; i++) xs.push(-50 * Math.pow(i / 120, 2.2));
    xs.sort((a, b) => a - b);
    const vals = xs.map(evalObj);
    let best = vals[vals.length - 1];
    const phi = (Math.sqrt(5) - 1) / 2;
    const refineMax = (lo0, hi0) => {
      let lo = lo0, hi = hi0;
      let c = hi - phi * (hi - lo), d = lo + phi * (hi - lo);
      let fc = evalObj(c), fd = evalObj(d);
      for (let it = 0; it < 55; it++) {
        if (fc < fd) {
          lo = c; c = d; fc = fd;
          d = lo + phi * (hi - lo); fd = evalObj(d);
        } else {
          hi = d; d = c; fd = fc;
          c = hi - phi * (hi - lo); fc = evalObj(c);
        }
      }
      return Math.max(fc, fd);
    };
    for (let i = 1; i < xs.length - 1; i++) {
      if (vals[i] >= vals[i - 1] && vals[i] >= vals[i + 1]) {
        const mVal = refineMax(xs[i - 1], xs[i + 1]);
        if (mVal > best) best = mVal;
      }
    }
    best = Math.max(best, refineMax(xs[xs.length - 2], 0));
    return best;
  }

  // Minimax equation-of-state gap inf_D sup_{(0,1]} |w(a; D) + 1|.
  // Analytic proofs cover 14 models (0, p * DELTA_1, and 1/3); the remaining 6
  // non-elementary models (Ranks 6, 7, 9, 13, 15, 18) return a bounded numerical minimax
  // estimate over log10(D) in [-1.5, 1.5] and ln(a) in [-50, 0] (not a global proof).
  function computeMinimaxGap(idOrRank) {
    const m = getModel(idOrRank);
    if (m.rank === 5 || m.rank === 11 || m.rank === 12 || m.rank === 14 || m.rank === 17 || m.rank === 19) {
      const formula = (m.rank === 12 || m.rank === 17) ? "0 (exact at D = 1)" : "0 (as D -> 0+)";
      return {rank: m.rank, id: m.id, gap: 0, exact: true, method: "analytic-zero", formula, dOpt: (m.rank === 12 || m.rank === 17) ? 1 : null};
    }
    if (m.rank === 2 || m.rank === 3 || m.rank === 20) {
      return {rank: m.rank, id: m.id, gap: 1 / 3, exact: true, method: "analytic-one-third", formula: "1/3 (w(1; D) = -2/3 identically)", dOpt: null};
    }
    if (m.rank === 1 || m.rank === 4 || m.rank === 8 || m.rank === 10 || m.rank === 16) {
      const p = m.rank === 1 ? 3 : m.rank === 4 ? 2 : 1;
      return {rank: m.rank, id: m.id, gap: p * DELTA_1, exact: true, method: "analytic-p-delta1", formula: p + " * DELTA_1", dOpt: null};
    }
    // Bounded numerical minimax estimate for Ranks 6, 7, 9, 13, 15, 18 on log10(D) in [-1.5, 1.5], ln(a) in [-50, 0].
    const n = 120;
    const grid = [];
    for (let i = 0; i <= n; i++) {
      const l10 = -1.5 + 3.0 * i / n;
      grid.push([l10, supPastAbsWPlus1(m.rank, Math.pow(10, l10))]);
    }
    let bestIdx = 0;
    for (let i = 1; i < grid.length; i++) {
      if (grid[i][1] < grid[bestIdx][1]) bestIdx = i;
    }
    let lo = grid[Math.max(0, bestIdx - 2)][0];
    let hi = grid[Math.min(n, bestIdx + 2)][0];
    const phi = (Math.sqrt(5) - 1) / 2;
    let c = hi - phi * (hi - lo), d = lo + phi * (hi - lo);
    let fc = supPastAbsWPlus1(m.rank, Math.pow(10, c));
    let fd = supPastAbsWPlus1(m.rank, Math.pow(10, d));
    for (let it = 0; it < 65; it++) {
      if (fc < fd) {
        hi = d; d = c; fd = fc;
        c = hi - phi * (hi - lo); fc = supPastAbsWPlus1(m.rank, Math.pow(10, c));
      } else {
        lo = c; c = d; fc = fd;
        d = lo + phi * (hi - lo); fd = supPastAbsWPlus1(m.rank, Math.pow(10, d));
      }
    }
    const bestL10 = fc < fd ? c : d;
    return {
      rank: m.rank,
      id: m.id,
      gap: Math.min(fc, fd),
      exact: false,
      method: "numerical-minimax",
      formula: "bounded numerical minimax estimate on log10(D) in [-1.5, 1.5], ln(a) in [-50, 0]",
      dOpt: Math.pow(10, bestL10)
    };
  }

  function verifyMinimaxGaps(tol = 1e-9) {
    const delta1Residual = DELTA_1_Y * Math.exp(DELTA_1_Y) - (DELTA_1_Y + 1) * (DELTA_1_Y + 2);
    const delta1Ok = Math.abs(delta1Residual) < 1e-14 &&
      Math.abs(DELTA_1 - 1 / (3 * (1 + DELTA_1_Y))) < 1e-15;
    const results = MODELS.map(m => {
      const computed = computeMinimaxGap(m.rank);
      const absDiff = Math.abs(computed.gap - m.minimaxGap);
      return {...computed, reference: m.minimaxGap, absDiff, ok: absDiff <= tol};
    });
    const maxAbsDiff = results.reduce((acc, r) => Math.max(acc, r.absDiff), 0);
    return {
      ok: delta1Ok && results.every(r => r.ok),
      maxAbsDiff,
      delta1Y: DELTA_1_Y,
      delta1: DELTA_1,
      delta1Residual,
      results
    };
  }

  function formatParamToken(m, l10, opts) {
    const clamped = clampLog10D(l10);
    const hasCrit = Boolean(opts && opts.exactCritical === true);
    const hasDegen = Boolean(opts && opts.exactDegenerate === true);
    let cp = null;
    if (hasCrit) cp = validateExactCritical(m, clamped, opts);
    if (hasDegen) validateExactDegenerate(m, clamped, opts);
    if (cp) return cp.token;
    if (hasDegen) return "degen";
    if (clamped === m.log10D) return "fit";
    return String(clamped === 0 ? 0 : clamped);
  }

  function formatHash(idOrRank, view, log10D, stageId, opts) {
    const m = getModel(idOrRank);
    if (!VIEWS.includes(view)) throw new RangeError("Unknown view: " + view);
    const l10 = log10D === undefined ? m.log10D : clampLog10D(log10D);
    if (stageId !== undefined && stageId !== null && !STAGES.includes(stageId)) {
      throw new RangeError("Unknown cascade stage: " + stageId);
    }
    const resolvedStage = stageId || "F5";
    const token = formatParamToken(m, l10, opts);
    const base = "#g1/" + m.id + "/" + view + "/" + token;
    if (view === "cascade" || resolvedStage !== "F5") {
      return base + "/" + resolvedStage;
    }
    return base;
  }

  // Parse URL hash "#g1/<rank-id>/<view>/<param>[/<stage>]".
  // Representable numeric hash domain: log10(D) in [LOG10_D_MIN, LOG10_D_MAX] = [-3, 2]
  // within IEEE-754 binary64 (exact zero tokens or nonzero |log10(D)| >= Number.MIN_VALUE ≈ 5e-324);
  // nonzero tokens that underflow to 0 / -0 (e.g. "-1e-400") are rejected to fallback (valid: false).
  const ZERO_TOKEN_RE = /^[+-]?(?:0+(?:\.0*)?|\.0+)(?:[eE][+-]?\d+)?$/;

  function parseHash(hash) {
    const fallback = {
      id: "rank-1",
      view: "w",
      log10D: BY_ID.get("rank-1").log10D,
      stageId: "F5",
      paramToken: "fit",
      exactCritical: false,
      criticalToken: null,
      exactDegenerate: false,
      valid: false
    };
    if (typeof hash !== "string") return fallback;
    const match = /^#g1\/(rank-(?:[1-9]|1[0-9]|20))\/(w|rho|cascade)\/([^/]+)(?:\/(F[0-5]))?$/.exec(hash.trim());
    if (!match) return fallback;
    const m = BY_ID.get(match[1]);
    if (!m) return fallback;
    const rawParam = match[3];
    const stageId = match[4] || "F5";
    let l10;
    let paramToken;
    let exactCritical = false;
    let criticalToken = null;
    let exactDegenerate = false;
    if (rawParam === "fit") {
      l10 = m.log10D;
      paramToken = "fit";
    } else if (rawParam === "crit") {
      if (m.log10DCrit === null) return fallback;
      l10 = m.log10DCrit;
      paramToken = m.criticalPoints.length === 2 ? "crit-hi" : "crit";
      exactCritical = true;
      criticalToken = paramToken;
    } else if (rawParam === "crit-lo" || rawParam === "crit-hi") {
      const cp = m.criticalPoints.find(item => item.token === rawParam);
      if (!cp) return fallback;
      l10 = cp.log10D;
      paramToken = cp.token;
      exactCritical = true;
      criticalToken = cp.token;
    } else if (rawParam === "degen") {
      const degLog10D = degenerateLog10DForRank(m.rank);
      if (degLog10D === null) return fallback;
      l10 = degLog10D;
      paramToken = "degen";
      exactDegenerate = true;
    } else if (/^-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(rawParam)) {
      l10 = Number(rawParam);
      if (!Number.isFinite(l10) || l10 < LOG10_D_MIN || l10 > LOG10_D_MAX) return fallback;
      if (l10 === 0) {
        if (!ZERO_TOKEN_RE.test(rawParam)) return fallback;
        l10 = 0;
      }
      paramToken = formatParamToken(m, l10, {exactCritical: false, exactDegenerate: false});
    } else {
      return fallback;
    }
    return {
      id: m.id,
      view: match[2],
      log10D: l10,
      stageId,
      paramToken,
      exactCritical,
      criticalToken,
      exactDegenerate,
      valid: true
    };
  }

  function serializeNum(v) {
    if (v === null || v === undefined) return null;
    if (typeof v !== "number") return v;
    if (Number.isFinite(v)) return v;
    if (Number.isNaN(v)) return "NaN";
    return v > 0 ? "+Infinity" : "-Infinity";
  }

  function serializePole(p) {
    return {
      a: serializeNum(p.a),
      x_ln_a: serializeNum(p.x),
      log10_a: serializeNum(p.log10a),
      side: p.side,
      multiplicity: p.multiplicity
    };
  }

  // Unrounded JSON-serializable snapshot of the current experiment state and full 20-model benchmark.
  function snapshot(idOrRank, view, log10D, lang, stageId, cachedCascade, opts) {
    const m = getModel(idOrRank);
    if (!VIEWS.includes(view)) throw new RangeError("Unknown view: " + view);
    const l10 = log10D === undefined ? m.log10D : clampLog10D(log10D);
    const resolvedStage = stageId === undefined || stageId === null ? "F5" : stageId;
    if (!STAGES.includes(resolvedStage)) {
      throw new RangeError("Unknown cascade stage: " + resolvedStage);
    }
    const snapOpts = opts || null;
    const current = summarize(m.id, l10, snapOpts);
    const hash = formatHash(m.id, view, l10, resolvedStage, snapOpts);
    const isZh = lang === "zh";
    const base = "https://ephemeral6.github.io/OpenSciLang/" + (isZh ? "zh/" : "");
    const experimentUrl = base + "cosmogen.html" + (isZh ? "" : "?lang=en") + hash;
    const casc = (cachedCascade && Array.isArray(cachedCascade.stages)) ? cachedCascade : cascade();
    const pastPoles = current.poles.past.map(p => serializePole(p));
    const presentPoles = current.poles.present.map(p => serializePole(p));
    const futurePoles = current.poles.future.map(p => serializePole(p));
    const doublePoles = current.poles.all.filter(p => p.multiplicity === 2).map(p => serializePole(p));
    return {
      schema: "openscilang.cosmogen.snapshot.v1",
      paper: "https://arxiv.org/abs/2509.15453v2",
      locator: "Table 2, p. 7",
      experiment: experimentUrl,
      selection: {
        id: m.id,
        rank: m.rank,
        view,
        stageId: resolvedStage,
        paramToken: formatParamToken(m, l10, snapOpts),
        log10D: serializeNum(l10),
        D: serializeNum(current.D),
        dIsSymbolicApprox: Boolean(current.matchedCriticalPoint || (snapOpts && snapOpts.exactDegenerate === true)),
        atTable2Fit: current.atTable2Fit,
        atCriticalPoint: current.matchedCriticalPoint ? current.matchedCriticalPoint.token : null
      },
      metrics: {
        expr: current.expr,
        score: current.score,
        chi2_min: current.chi2,
        complexity: current.complexity,
        score_minus_chi2_plus_complexity: current.scoreDiff,
        h: current.h,
        omega_m: current.omegaM,
        s8: current.s8,
        w0: serializeNum(current.w0),
        q0: serializeNum(current.q0),
        r_at_0_5: serializeNum(current.r05),
        w_inf: serializeNum(current.wInf),
        formal_w_inf_accel: current.formalWInfAccel,
        accessible_accel_future: current.accessibleAccelFuture,
        minimax_w_gap: serializeNum(current.minimaxGap),
        minimax_exact: current.minimaxExact,
        a_min: serializeNum(current.aMin),
        f_min: serializeNum(current.fMin),
        a_max: serializeNum(current.aMax),
        f_max: serializeNum(current.fMax),
        a_extremum: serializeNum(current.aExtremum),
        f_extremum: serializeNum(current.fExtremum),
        f_extremum_kind: current.extremumKind,
        d_crit: serializeNum(current.dCrit),
        log10_d_crit: serializeNum(current.log10DCrit),
        d_crit_low: serializeNum(current.dCritLow),
        log10_d_crit_low: serializeNum(current.log10DCritLow),
        critical_points: current.criticalPoints.map(cp => ({token: cp.token, d: cp.d, log10_d: cp.log10D, label: cp.label, side: cp.side})),
        big_rip_gyr: serializeNum(current.bigRipGyr),
        equivalence_class: current.equivClass,
        degenerate_normalization: current.poles.degenerate,
        poles: {
          past: pastPoles,
          present: presentPoles,
          future: futurePoles,
          double_poles: doublePoles
        },
        past_poles: pastPoles,
        present_poles: presentPoles,
        future_poles: futurePoles
      },
      current_checks: {
        parameter_basis: "selected_D",
        F1: current.checks.F1,
        F2: current.checks.F2,
        F3: current.checks.F3,
        F4: current.checks.F4,
        F5: current.checks.F5
      },
      table2_cascade: {
        parameter_basis: "table2_published_fits",
        benchmark_defined_criteria: true,
        homogeneous_fluid_note: "Paper disables dark-energy perturbations in CLASS; Ranks 5 (a=1/D) and 11 (a=1) retain adiabatic c_s^2 poles.",
        stages: casc.stages.map(s => ({id: s.id, count: s.count, survivor_ranks: s.survivorRanks, dropped_ranks: s.droppedRanks}))
      },
      all_models: casc.models.map(r => ({
        rank: r.rank,
        id: r.id,
        expr: r.expr,
        score: r.score,
        chi2_min: r.chi2,
        complexity: r.complexity,
        score_minus_chi2_plus_complexity: r.scoreDiff,
        log10D: serializeNum(r.log10DFit),
        D: serializeNum(r.D),
        h: r.h,
        omega_m: r.omegaM,
        s8: r.s8,
        w0: serializeNum(r.w0),
        q0: serializeNum(r.q0),
        r_at_0_5: serializeNum(r.r05),
        w_inf: serializeNum(r.wInf),
        minimax_w_gap: serializeNum(r.minimaxGap),
        minimax_exact: r.minimaxExact,
        a_min: serializeNum(r.aMin),
        f_min: serializeNum(r.fMin),
        a_max: serializeNum(r.aMax),
        f_max: serializeNum(r.fMax),
        a_extremum: serializeNum(r.aExtremum),
        f_extremum: serializeNum(r.fExtremum),
        f_extremum_kind: r.extremumKind,
        big_rip_gyr: serializeNum(r.bigRipGyr),
        equivalence_class: r.equivClass,
        poles: {
          past: r.poles.past.map(serializePole),
          present: r.poles.present.map(serializePole),
          future: r.poles.future.map(serializePole)
        },
        checks: {F1: r.checks.F1, F2: r.checks.F2, F3: r.checks.F3, F4: r.checks.F4, F5: r.checks.F5}
      }))
    };
  }

  const api = Object.freeze({
    MODELS,
    EQUIVALENCE_CLASSES,
    VIEWS,
    STAGES,
    LOG10_D_MIN,
    LOG10_D_MAX,
    H0_INV_GYR_100,
    D_DEG_LOG,
    LOG10_D_DEG_9_13,
    DELTA_1_Y,
    DELTA_1,
    D_CRIT_RANK7,
    D_CRIT_RANK14_LO,
    D_CRIT_RANK14_HI,
    D_CRIT_RANK18,
    getModel,
    evalModel,
    wOfA,
    rOfA,
    q0Of,
    wInfOf,
    findPoles,
    pastIntervals,
    bigRipTimeGyr,
    computeMinimaxGap,
    verifyMinimaxGaps,
    summarize,
    cascade,
    sampleCurve,
    formatHash,
    parseHash,
    snapshot
  });

  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else window.CosmoGen = api;
})();
