"""Unified SPARC RAR 10-model asymptotic-slope and physical-limit benchmark.

Audits all 10 Exhaustive Symbolic Regression (ESR) radial-acceleration-relation
formulas from Desmond, Bartlett & Ferreira (2023), arXiv:2301.04368v2 (Table 1,
p. 8; Table B1, p. 15), against the McGaugh-Lelli-Schombert (MLS) RAR baseline.
Dimensionless units: x = g_bar / 1e-10 m s^-2, y = g_obs / 1e-10 m s^-2.

Analytical theorems (exact limits, Table B1 status via explicit counterexamples
or proofs, and global derivative bounds) are strictly separated from finite-grid
numerical diagnostics.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import decimal
from fractions import Fraction
import json
import math
import re
import sys
from typing import Callable, Iterable

G_REF_M_S2 = 1e-10
SPARC_X_MIN, SPARC_X_MAX = 0.00832, 65.4
WIDE_X_MIN, WIDE_X_MAX = 1e-3, 1e2
DEFAULT_GRID_STEPS = 4000
_FD_Y_MIN, _FD_Y_MAX = 1e-290, 1e290
EvalFn = Callable[[float, tuple[float, ...]], float]
DerivFn = Callable[[float], float]


def _dec(v: float) -> decimal.Decimal:
    return decimal.Decimal.from_float(float(v))


def _finite(out: float) -> float:
    if not math.isfinite(out):
        raise OverflowError("math range error")
    return out


def _dec_to_float(val: decimal.Decimal) -> float:
    return _finite(float(val))


def _exp_log_dec(log_val: decimal.Decimal, sign: float = 1.0) -> float:
    if log_val > 710:
        raise OverflowError("math range error")
    if log_val < -746:
        return 0.0
    mag = log_val.exp()
    return _dec_to_float(mag if sign >= 0.0 else -mag)


def _exp_log_float(log_val: float, sign: float = 1.0) -> float:
    if log_val > 710.0:
        raise OverflowError("math range error")
    if log_val < -746.0:
        return 0.0
    return _finite(math.copysign(math.exp(log_val), sign))


def _cancel_prec(*values: float) -> int:
    mags = [abs(v) for v in values if v != 0.0 and math.isfinite(v)]
    return 80 if len(mags) < 2 else min(760, max(80, int(math.log10(max(mags)) - math.log10(min(mags))) + 80))


def _needs_pow_dec(a_term: float, b_term: float, exp: float) -> bool:
    """Return True if float64 a_term + b_term before **exp risks cancellation or rounding amplification."""
    if exp == 0.0:
        return False
    s, hi = a_term + b_term, max(abs(a_term), abs(b_term))
    if not math.isfinite(s) or abs(s) <= 1e-4 * hi:
        return True
    if a_term != 0.0 and b_term != 0.0:
        lo = min(abs(a_term), abs(b_term))
        if abs(exp) > 1e3 or s == a_term or s == b_term or (lo < 1e-6 * hi and abs(exp) * (lo / hi) > 1e-10):
            return True
    return False


def _float_odd_pow2(v: float) -> tuple[int, int]:
    """Decompose positive finite float64 v = odd_int * 2**exp exactly."""
    m, e = math.frexp(v)
    u = int(math.ldexp(m, 53))
    tz = (u & -u).bit_length() - 1
    return u >> tz, (e - 53) + tz


def _frac_odd_pow2(f: Fraction) -> tuple[int, int] | None:
    """Decompose positive dyadic Fraction f = odd_int * 2**exp, or None if not dyadic."""
    num, den = f.numerator, f.denominator
    if num <= 0 or (den & (den - 1)):
        return None
    tz = (num & -num).bit_length() - 1
    return num >> tz, tz - (den.bit_length() - 1)


def _dec_ln_odd_pow2(u: int, k: int, ln2: decimal.Decimal) -> decimal.Decimal:
    return (decimal.Decimal(u).ln() if u > 1 else decimal.Decimal(0)) + decimal.Decimal(k) * ln2


def _dyadic_exact_pow_eq(diff_frac: Fraction, exp: float, target: float) -> bool:
    """Decide exactly whether diff_frac**exp == target for positive dyadic diff_frac and finite float64 exp, target."""
    if diff_frac <= 0 or target <= 0.0 or not (math.isfinite(exp) and math.isfinite(target)):
        return False
    if exp == 0.0 or diff_frac == 1:
        return target == 1.0
    decomp = _frac_odd_pow2(diff_frac)
    if decomp is None:
        return False
    u_b, k_b = decomp
    u_t, k_t = _float_odd_pow2(target)
    u_e, k_e = _float_odd_pow2(abs(exp))
    sign_e = -1 if exp < 0.0 else 1
    p, q = (sign_e * (u_e << k_e), 1) if k_e >= 0 else (sign_e * u_e, 1 << (-k_e))
    if k_b * p != k_t * q:
        return False
    if u_b == 1 and u_t == 1:
        return True
    return not (u_b == 1 or u_t == 1 or p < 0 or p > 33 or q > u_b.bit_length()) and (u_b ** p) == (u_t ** q)


def _r2_exact_cancellation(x: float, abs_a: float, base: float) -> bool:
    """Decide exactly whether base**x == abs_a for positive finite float64 base, abs_a and finite x."""
    return (
        abs_a > 0.0 and base > 0.0 and math.isfinite(base) and math.isfinite(abs_a)
        and _dyadic_exact_pow_eq(Fraction.from_float(float(base)), x, abs_a)
    )


def _dyadic_pow_cmp(base_frac: Fraction, exp: float, target: float) -> int:
    """Exact sign (-1, 0, +1) of base_frac**exp - target for positive dyadic base_frac and target."""
    if _dyadic_exact_pow_eq(base_frac, exp, target):
        return 0
    if base_frac == 1 or exp == 0.0:
        return 1 if 1.0 > target else -1
    if target == 1.0:
        return 1 if ((base_frac > 1) if exp > 0.0 else (base_frac < 1)) else -1
    bf = float(base_frac)
    if bf > 0.0 and math.isfinite(bf):
        t1_f, t2_f = exp * math.log(bf), math.log(target)
        delta_f = t1_f - t2_f
        if math.isfinite(delta_f) and abs(delta_f) > 1e-8 * max(1.0, abs(t1_f), abs(t2_f), abs(exp)):
            return 1 if delta_f > 0.0 else -1
    decomp = _frac_odd_pow2(base_frac)
    assert decomp is not None
    u_b, k_b = decomp
    u_t, k_t = _float_odd_pow2(target)
    u_e, k_e = _float_odd_pow2(abs(exp))
    sign_e = -1 if exp < 0.0 else 1
    prec = 100
    while True:
        with decimal.localcontext() as ctx:
            ctx.prec = prec
            ln2 = decimal.Decimal(2).ln()
            t1 = (decimal.Decimal(sign_e * u_e) * (decimal.Decimal(2) ** k_e)) * _dec_ln_odd_pow2(u_b, k_b, ln2)
            ln_t = _dec_ln_odd_pow2(u_t, k_t, ln2)
            delta = t1 - ln_t
            if delta == 0:
                prec *= 2
                continue
            lost = 0 if (t1 == 0 or ln_t == 0) else max(0, max(t1.adjusted(), ln_t.adjusted()) - delta.adjusted())
            if prec - lost - 25 < 30:
                prec = max(prec * 2, lost + 80)
                continue
            return 1 if delta > 0 else -1


def _pow0(exp: float) -> float:
    if exp < 0.0:
        raise ZeroDivisionError("0.0 cannot be raised to a negative power")
    return 1.0 if exp == 0.0 else 0.0


def _exact_diff_pow(b: float, x: float, c: float) -> tuple[Fraction, Fraction | None]:
    diff_frac = abs(Fraction.from_float(float(b)) - Fraction.from_float(float(x)))
    if diff_frac == 0:
        return diff_frac, Fraction(int(_pow0(c)))
    return diff_frac, Fraction(1) if c == 0.0 else _exact_int_pow_frac(diff_frac, c)


def _exact_int_pow_frac(diff_frac: Fraction, exp: float) -> Fraction | None:
    """Return exact diff_frac**int(exp) when exp is an integer in [-1024, 1024] with bounded bit size."""
    if diff_frac <= 0 or not math.isfinite(exp) or not float(exp).is_integer():
        return None
    ei = int(exp)
    if abs(ei) > 1024:
        return None
    if ei == 0:
        return Fraction(1)
    if max(diff_frac.numerator.bit_length(), diff_frac.denominator.bit_length()) * abs(ei) > 20000:
        return None
    return diff_frac ** ei


def _dec_log1p_frac(num: int, den: int, prec: int) -> decimal.Decimal:
    """Compute ln(num / den) accurately even when |num - den| << den."""
    delta_num = num - den
    if abs(delta_num) * 10**12 < den:
        eps = decimal.Decimal(delta_num) / decimal.Decimal(den)
        log_val, term, k, tol = decimal.Decimal(0), eps, 1, abs(eps).scaleb(-(prec - 10))
        while True:
            add = term / k
            log_val += add if (k & 1) else -add
            if add == 0 or abs(add) <= tol:
                return log_val
            term *= eps
            k += 1
    return (decimal.Decimal(num) / decimal.Decimal(den)).ln()


def _eval_r1(x: float, p: tuple[float, ...]) -> float:
    a, b, c = p
    if _needs_pow_dec(b, x, c):
        with decimal.localcontext() as ctx:
            ctx.prec = _cancel_prec(x, b)
            xd, ad, sd = _dec(x), _dec(a), abs(_dec(b) + _dec(x))
            if sd == 0:
                return _dec_to_float(ad * (_dec(_pow0(c)) + xd))
            if a == 0.0:
                return 0.0
            first_d = _dec(_exp_log_dec(abs(ad).ln() + _dec(c) * sd.ln(), a))
            return _dec_to_float(first_d + ad * xd)
    if a == 0.0:
        return 0.0
    s = abs(b + x)
    lp = 0.0 if c == 0.0 else c * math.log(s)
    return _finite((_exp_log_float(math.log(abs(a)) + lp, a) + a * x) if abs(lp) > 680.0 else a * ((1.0 if c == 0.0 else s ** c) + x))


def _r2_pow_plus_x(base_term: float, c: float, x: float) -> float:
    return (_pow0(c) if base_term == 0.0 else (1.0 if c == 0.0 else base_term ** c)) + x


def _r2_decimal_log_eval(x: float, a: float, base: float, c: float) -> float:
    """Evaluate ||base|^x + a|^c + x in adaptive-precision log-space Decimal (requires base > 0)."""
    if c == 0.0:
        return x + 1.0
    abs_a = abs(a)
    if a < 0.0 and _r2_exact_cancellation(x, abs_a, base):
        return _r2_pow_plus_x(0.0, c, x)
    u_b, k_b = _float_odd_pow2(base)
    u_a, k_a = _float_odd_pow2(abs_a) if a != 0.0 else (0, 0)
    u_x, k_x = _float_odd_pow2(abs(x)) if x != 0.0 else (0, 0)
    u_c, k_c = _float_odd_pow2(abs(c))
    sign_x, sign_c = (-1 if x < 0.0 else 1), (-1 if c < 0.0 else 1)

    prec = 100
    while True:
        with decimal.localcontext() as ctx:
            ctx.prec = prec
            ln2 = decimal.Decimal(2).ln()
            x_d = decimal.Decimal(0) if x == 0.0 else decimal.Decimal(sign_x * u_x) * (decimal.Decimal(2) ** k_x)
            c_d = decimal.Decimal(sign_c * u_c) * (decimal.Decimal(2) ** k_c)
            term_b = x_d * _dec_ln_odd_pow2(u_b, k_b, ln2)
            if a == 0.0:
                return _exp_log_dec(c_d * term_b) + x
            ln_a = _dec_ln_odd_pow2(u_a, k_a, ln2)
            delta = term_b - ln_a
            if a < 0.0 and delta == 0:
                prec *= 2
                continue
            lost = 0 if (term_b == 0 or ln_a == 0 or delta == 0) else max(0, max(term_b.adjusted(), ln_a.adjusted()) - delta.adjusted())
            if prec - lost - 25 < 50:
                prec = max(prec * 2, lost + 100)
                continue
            ad = abs(delta)
            t1 = c_d * (term_b if delta > 0 else ln_a)
            if ad > 40:
                ln_abs_c = _dec_ln_odd_pow2(u_c, k_c, ln2)
                t2, k = decimal.Decimal(0), 1
                while True:
                    ek = ln_abs_c - k * ad
                    if ek < -200:
                        break
                    tm = ek.exp() / k
                    t2 += tm if ((-sign_c if a < 0.0 else (sign_c if (k & 1) else -sign_c)) > 0) else -tm
                    k += 1
                eff_prec = prec - lost - 25
            else:
                if a < 0.0 and ad < decimal.Decimal(1).scaleb(-(prec // 4)):
                    ad2 = ad * ad
                    log_corr = ad.ln() - ad / 2 + ad2 / 24 - (ad2 * ad2) / 2880
                else:
                    log_corr = (decimal.Decimal(1) - (-ad).exp()).ln() if a < 0.0 else (decimal.Decimal(1) + (-ad).exp()).ln()
                t2, eff_prec = c_d * log_corr, prec - lost - 25 - (prec // 4)
            scaled_d = t1 + t2
            max_e = max(0, t1.adjusted() if t1 != 0 else 0, t2.adjusted() if t2 != 0 else 0)
            definitely_extreme = scaled_d != 0 and abs(scaled_d) > 800 and eff_prec - max(0, max_e - scaled_d.adjusted()) >= 20
            if not definitely_extreme and eff_prec - max_e < 50:
                prec = max(prec * 2, ((max_e + lost + 100) * 4) // 3)
                continue
            return _exp_log_dec(scaled_d) + x


def _eval_r2(x: float, p: tuple[float, ...]) -> float:
    """Evaluate Rank 2: ||b|^x + a|^c + x (0^0 = 1 convention when base term is 0 and c = 0)."""
    a, b, c = p
    if c == 0.0:
        return x + 1.0
    base = abs(b)
    if base == 0.0:
        return _r2_pow_plus_x(abs(a), c, x)
    if abs(c) > 1e3 or a == 0.0:
        return _r2_decimal_log_eval(x, a, base, c)
    if base == 1.0:
        return _r2_pow_plus_x(abs(1.0 + a), c, x)
    arg = x * math.log(base)
    if abs(arg) > 700.0 or abs(a) > 1e300 or (a < 0.0 and abs(arg - math.log(abs(a))) < 1e-4):
        return _r2_decimal_log_eval(x, a, base, c)
    bx = base ** x
    inner = bx + a
    if (
        not math.isfinite(inner) or inner == 0.0 or (a < 0.0 and abs(inner) <= 1e-6 * abs(a))
        or abs(c) * max(abs(a), bx) > 1e4 * abs(inner) or abs(c * math.log(abs(inner))) > 680.0
    ):
        return _r2_decimal_log_eval(x, a, base, c)
    return _r2_pow_plus_x(abs(inner), c, x)


def _r3_zero_base_eval(x: float, b: float, c: float, d: float) -> float:
    """Evaluate 0^(|b - x|^c - d) using the exact sign of the exponent without underflow truncation."""
    if b == x:
        return _pow0(_pow0(c) - d)
    if d <= 0.0:
        return 0.0
    cmp = _dyadic_pow_cmp(abs(Fraction.from_float(float(b)) - Fraction.from_float(float(x))), c, d)
    return _pow0(float(cmp))


def _eval_r3(x: float, p: tuple[float, ...]) -> float:
    a, b, c, d = p
    if a == 0.0:
        return _r3_zero_base_eval(x, b, c, d)
    use_dec, exp_inner = _needs_pow_dec(b, -x, c), 0.0
    if not use_dec:
        try:
            pow_term = 1.0 if c == 0.0 else abs(b - x) ** c
        except OverflowError:
            use_dec = True
        else:
            exp_inner = pow_term - d
            if (
                not math.isfinite(exp_inner) or abs(exp_inner) <= 1e-4 * max(abs(d), pow_term, 1e-300)
                or (d != 0.0 and pow_term != 0.0 and (exp_inner == pow_term or exp_inner == -d))
            ):
                use_dec = True
    if not use_dec:
        return math.exp(exp_inner * math.log(abs(a)))
    with decimal.localcontext() as ctx:
        ctx.prec = _cancel_prec(x, b, d)
        diff_frac, pow_frac = _exact_diff_pow(b, x, c)
        if pow_frac is not None:
            ef = pow_frac - Fraction.from_float(float(d))
            exp_d = decimal.Decimal(0) if ef == 0 else decimal.Decimal(ef.numerator) / decimal.Decimal(ef.denominator)
        elif d > 0.0 and _dyadic_exact_pow_eq(diff_frac, c, d):
            exp_d = decimal.Decimal(0)
        else:
            lp = _dec(c) * (decimal.Decimal(diff_frac.numerator) / decimal.Decimal(diff_frac.denominator)).ln()
            if lp > 1000:
                if abs(a) > 1.0:
                    raise OverflowError("math range error")
                return 1.0 if abs(a) == 1.0 else 0.0
            exp_d = (decimal.Decimal(0) if lp < -1000 else lp.exp()) - _dec(d)
        abs_ad = abs(_dec(a))
        return 1.0 if (abs_ad == 1 or exp_d == 0) else _exp_log_dec(exp_d * abs_ad.ln())


def _eval_r4(x: float, p: tuple[float, ...]) -> float:
    a, b, c = p
    if c == 0.0:
        return 1.0 + x
    abs_a = abs(a)
    if abs_a == 0.0:
        return _pow0(c) + x
    if _needs_pow_dec(b, x, c) or abs(c) > 1e3:
        with decimal.localcontext() as ctx:
            ctx.prec = _cancel_prec(x, b)
            sd = abs(_dec(b) + _dec(x))
            if sd == 0:
                return _pow0(c) + x
            log_val = _dec(c) * (_dec(abs_a) * sd).ln()
            return x if log_val < -746 else _dec_to_float(_dec(_exp_log_dec(log_val)) + _dec(x))
    s = abs(b + x)
    prod = abs_a * s
    if not math.isfinite(prod) or prod < 1e-300 or prod > 1e300:
        return _finite(_exp_log_float(c * (math.log(abs_a) + math.log(s))) + x)
    return prod ** c + x


def _eval_r5(x: float, p: tuple[float, ...]) -> float:
    a, b, c, d = p
    if a == 0.0:
        if b == x:
            return 1.0 if _pow0(c) == 1.0 else _pow0(d)
        if c == 0.0 or d == 0.0:
            return 1.0
        diff, cd = b - x, c * d
        if math.isfinite(diff) and math.isfinite(cd) and 1e-300 <= abs(cd) <= 1e3 and abs(diff) > 1e-4 * max(abs(b), abs(x)) and not _needs_pow_dec(b, -x, cd):
            s = abs(diff)
            if s == 1.0:
                return 1.0
            lv = cd * math.log(s)
            return s ** cd if abs(lv) <= 680.0 else _exp_log_float(lv)
        diff_frac = abs(Fraction.from_float(float(b)) - Fraction.from_float(float(x)))
        if diff_frac == 1:
            return 1.0
        prec = max(80, _cancel_prec(x, b))
        while True:
            with decimal.localcontext() as ctx:
                ctx.prec = prec
                sd = decimal.Decimal(diff_frac.numerator) / decimal.Decimal(diff_frac.denominator)
                if sd == 1:
                    prec *= 2
                    continue
                return _exp_log_dec(_dec(c) * _dec(d) * sd.ln())

    diff, use_dec, inner, pow_term = b - x, _needs_pow_dec(b, -x, c), 0.0, 0.0
    if not use_dec:
        try:
            pow_term = 1.0 if c == 0.0 else abs(diff) ** c
        except OverflowError:
            use_dec = True
        else:
            inner = a - pow_term
            if (
                not math.isfinite(inner) or (pow_term == 0.0 and diff != 0.0 and abs(d) > 1e3)
                or abs(inner) <= 1e-4 * max(abs(a), pow_term, 1e-300) or _needs_pow_dec(a, -pow_term, d)
            ):
                use_dec = True
    if not use_dec:
        return 1.0 if d == 0.0 else abs(inner) ** d

    diff_frac, pow_frac = _exact_diff_pow(b, x, c)
    if pow_frac is not None:
        inner_frac = Fraction.from_float(float(a)) - pow_frac
        if inner_frac == 0:
            return _pow0(d)
        if d == 0.0 or abs(inner_frac.numerator) == inner_frac.denominator:
            return 1.0
        with decimal.localcontext() as ctx:
            ctx.prec = max(int(math.log10(abs(d))) + 100 if abs(d) > 1e3 else 100, _cancel_prec(x, a, b))
            return _exp_log_dec(_dec(d) * _dec_log1p_frac(abs(inner_frac.numerator), inner_frac.denominator, ctx.prec))

    if a > 0.0 and _dyadic_exact_pow_eq(diff_frac, c, a):
        return _pow0(d)
    if d == 0.0:
        return 1.0

    prec_args = (x, a, b, pow_term) if (pow_term != 0.0 and math.isfinite(pow_term)) else (x, a, b)
    prec = max(int(math.log10(abs(d))) + 100 if abs(d) > 1e3 else 100, _cancel_prec(*prec_args))
    while True:
        with decimal.localcontext() as ctx:
            ctx.prec = prec
            sd = decimal.Decimal(diff_frac.numerator) / decimal.Decimal(diff_frac.denominator)
            if diff_frac != 1 and sd == 1:
                prec *= 2
                continue
            lp, ln_abs_a = _dec(c) * sd.ln(), abs(_dec(a)).ln()
            delta = lp - ln_abs_a
            if a > 0.0:
                if delta == 0:
                    prec *= 2
                    continue
                lost = 0 if (lp == 0 or ln_abs_a == 0) else max(0, max(lp.adjusted(), ln_abs_a.adjusted()) - delta.adjusted())
                if prec - lost - 25 < 40:
                    prec = max(prec * 2, lost + 100)
                    continue
            abs_delta = abs(delta)
            if a > 0.0 and abs_delta < decimal.Decimal("1e-12"):
                d2 = delta * delta
                log_inner = ln_abs_a + abs_delta.ln() + delta / 2 + d2 / 24 - (d2 * d2) / 2880
            elif delta > 1000:
                log_inner = lp
            elif delta < -1000:
                log_inner = ln_abs_a
            else:
                lead = lp if delta > 0 else ln_abs_a
                if abs_delta > 40:
                    e = (-abs_delta).exp()
                    corr = -(e + e * e / 2 + e * e * e / 3) if a > 0.0 else (e - e * e / 2 + e * e * e / 3)
                else:
                    corr = (decimal.Decimal(1) - (-abs_delta).exp()).ln() if a > 0.0 else (decimal.Decimal(1) + (-abs_delta).exp()).ln()
                log_inner = lead + corr
            return _exp_log_dec(_dec(d) * log_inner)


def _eval_r6(x: float, p: tuple[float, ...]) -> float:
    a, b = p
    use_dec, pow_val = _needs_pow_dec(a, x, b), 0.0
    if not use_dec:
        pow_val = 1.0 if b == 0.0 else abs(a + x) ** b
        if not math.isfinite(pow_val) or pow_val > 1350.0 or (x < 1e-300 and pow_val > 100.0):
            use_dec = True
    if not use_dec:
        return _finite(math.sqrt(x) * math.exp(0.5 * pow_val))
    with decimal.localcontext() as ctx:
        ctx.prec = _cancel_prec(x, a)
        xd, sd = _dec(x), abs(_dec(a) + _dec(x))
        if sd == 0:
            pow_d = _dec(_pow0(b))
        elif b == 0.0:
            pow_d = decimal.Decimal(1)
        else:
            lp = _dec(b) * sd.ln()
            if lp > 8:
                raise OverflowError("math range error")
            pow_d = decimal.Decimal(0) if lp < -100 else lp.exp()
        return _exp_log_dec(decimal.Decimal("0.5") * (xd.ln() + pow_d))


def _eval_r7(x: float, p: tuple[float, ...]) -> float:
    a, b = abs(p[0]), p[1]
    if b == 0.0:
        return 1.0 + x
    if a == 0.0:
        return _pow0(b) + x
    la, lx = math.log(a), math.log(x)
    t1, t2 = ((b * x) * la if la != 0.0 else 0.0), b * lx
    arg = t1 - t2
    if (
        not (math.isfinite(t1) and math.isfinite(t2) and math.isfinite(arg))
        or (la != 0.0 and t1 == 0.0)
        or ((t1 != 0.0 or t2 != 0.0) and abs(arg) <= 1e-4 * max(abs(t1), abs(t2)))
    ):
        if _dyadic_exact_pow_eq(Fraction.from_float(float(a)), x, x):
            return 1.0 + x
        with decimal.localcontext() as ctx:
            ctx.prec = min(450, max(100, int(max(0.0, math.log10(max(abs(b), 1.0)))) + 60))
            xd = _dec(x)
            out = _exp_log_dec(_dec(b) * (xd * _dec(a).ln() - xd.ln())) + x
    else:
        out = _exp_log_float(arg) + x
    return _finite(out)


def _eval_r8(x: float, p: tuple[float, ...]) -> float:
    a, b = p
    m = max(abs(a), abs(x))
    if m == 0.0:
        sqrt_term = 0.0
    else:
        s = a + x
        if not math.isfinite(s):
            sqrt_term = math.sqrt(m) * math.sqrt(abs(a / m + x / m))
        elif abs(s) <= 1e-4 * m and a != 0.0 and x != 0.0:
            with decimal.localcontext() as ctx:
                ctx.prec = _cancel_prec(a, x)
                sqrt_term = _dec_to_float(abs(_dec(a) + _dec(x)).sqrt())
        else:
            sqrt_term = math.sqrt(abs(s))
    bx = b * x
    if bx < 0.0 and math.isfinite(bx) and abs(sqrt_term + bx) <= 1e-3 * abs(bx):
        rad_f = abs(Fraction.from_float(float(a)) + Fraction.from_float(float(x)))
        t_f = -(Fraction.from_float(float(b)) * Fraction.from_float(float(x)))
        num_f = rad_f - t_f * t_f
        if num_f == 0:
            return 0.0
        exp_diff = abs((rad_f.numerator.bit_length() - rad_f.denominator.bit_length()) - 2 * (t_f.numerator.bit_length() - t_f.denominator.bit_length()))
        with decimal.localcontext() as ctx:
            ctx.prec = min(760, max(80, exp_diff + 40, _cancel_prec(a, x, bx)))
            rad_d = decimal.Decimal(rad_f.numerator) / decimal.Decimal(rad_f.denominator)
            num_d = decimal.Decimal(num_f.numerator) / decimal.Decimal(num_f.denominator)
            t_d = decimal.Decimal(t_f.numerator) / decimal.Decimal(t_f.denominator)
            return _dec_to_float(num_d / (rad_d.sqrt() + t_d))
    return _finite(sqrt_term + bx)


def _eval_r9(x: float, p: tuple[float, ...]) -> float:
    a, b = p
    if b == 0.0:
        return 1.0
    term = x ** (-0.25)
    inner = a + term
    if _needs_pow_dec(a, term, b) or abs(b) > 1e3:
        if a < 0.0 and abs(inner) <= 1e-4 * term and (Fraction.from_float(float(-a)) ** 4) * Fraction.from_float(float(x)) == 1:
            return _pow0(b)
        with decimal.localcontext() as ctx:
            ctx.prec = max(120, _cancel_prec(term, a))
            inner_d = abs(_dec(a) + (decimal.Decimal(1) / _dec(x).sqrt().sqrt()))
            return _pow0(b) if inner_d == 0 else _exp_log_dec(_dec(b) * inner_d.ln())
    return abs(inner) ** b


def _eval_r10(x: float, p: tuple[float, ...]) -> float:
    """Evaluate Rank 10: (sqrt(x) + 1/x)^t + x without forming overflowing 1/x."""
    t = p[0]
    if t == 0.0:
        return 1.0 + x
    e_pow, aux = (-t, x ** 1.5) if x <= 1.0 else (0.5 * t, x ** (-1.5))
    try:
        u_pow_t = (x ** e_pow) * ((1.0 + aux) ** t)
    except OverflowError:
        u_pow_t = math.inf
    if not math.isfinite(u_pow_t) or u_pow_t == 0.0:
        u_pow_t = _exp_log_float(e_pow * math.log(x) + t * math.log1p(aux))
    return x + u_pow_t


def _eval_mls(x: float, p: tuple[float, ...]) -> float:
    return x / (-math.expm1(-math.sqrt(x / p[0])))


def dy_rank7(x: float, a: float = 1.87, b: float = -0.52) -> float:
    """Exact derivative y_7'(x) (default: Table 1 fitted parameters (1.87, -0.52)) without 1/x overflow."""
    if b == 0.0:
        return 1.0
    abs_a = abs(a)
    if abs_a == 0.0:
        _pow0(b)
        return 1.0
    la = 0.0 if abs_a == 1.0 else math.log(abs_a)
    x_la = x * la
    factor = b * (x_la - 1.0)
    if factor == 0.0:
        return 1.0
    log_mag = (-b - 1.0) * math.log(x) + b * x_la + math.log(abs(factor))
    if log_mag < -746.0:
        return 1.0
    if log_mag > 710.0:
        raise OverflowError("math range error")
    try:
        term = (x ** (-b - 1.0)) * (1.0 if abs_a == 1.0 else abs_a ** (b * x)) * factor
    except OverflowError:
        term = math.inf
    if not math.isfinite(term) or term == 0.0:
        term = _exp_log_float(log_mag, factor)
    return _finite(1.0 + term)


def dy_rank10(x: float, t: float = -0.53) -> float:
    """Exact derivative y_10'(x) (default: Table 1 fitted parameter (-0.53,)) without reciprocal overflow."""
    if t == 0.0:
        return 1.0
    aux, e_pow, factor = (
        (x ** 1.5, -t - 1.0, t * (0.5 * (x ** 1.5) - 1.0))
        if x <= 1.0
        else (x ** (-1.5), 0.5 * t - 1.0, t * (0.5 - x ** (-1.5)))
    )
    if factor == 0.0:
        return 1.0
    try:
        term = (x ** e_pow) * ((1.0 + aux) ** (t - 1.0)) * factor
    except OverflowError:
        term = math.inf
    if not math.isfinite(term) or term == 0.0:
        term = _exp_log_float(e_pow * math.log(x) + (t - 1.0) * math.log1p(aux) + math.log(abs(factor)), factor)
    return 1.0 + term


def exact_min_x_rank7() -> float:
    """Exact unique positive stationary point of y_7'(x): x_* = (1 + 1/sqrt(a)) / ln(1.87)."""
    return (1.0 + 1.0 / math.sqrt(0.52)) / math.log(1.87)


def exact_min_x_rank10() -> float:
    """Exact unique positive stationary point of y_10'(x) from (a+2)z^2 - (4a+11)z + 4(a-1) = 0, z = x^(3/2)."""
    a = 0.53
    qa, qb, qc = a + 2.0, -(4.0 * a + 11.0), 4.0 * (a - 1.0)
    return ((-qb + math.sqrt(qb * qb - 4.0 * qa * qc)) / (2.0 * qa)) ** (2.0 / 3.0)


def exact_neg_deriv_start_rank6() -> float:
    """Unique positive root of y_6'(x) = 0 on (0, 0.02): 0.5 - 0.18 * x * (0.02 - x)^(-0.64) = 0."""
    lo, hi = 0.019, 0.019999
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if 0.5 - 0.18 * mid * ((0.02 - mid) ** (-0.64)) > 0.0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


@dataclass(frozen=True)
class ModelSpec:
    rank: int
    task_id: str
    formula: str
    complexity: int | None
    prob: float | None
    params: tuple[float, ...]
    dl: tuple[float, float, float, float] | None
    eval_fn: EvalFn
    exact_y_zero: float
    exact_s_low: float
    exact_s_high: float | str
    exact_y_over_x_inf: float | str
    singularity_x: float | None
    singularity_kind: str
    sub_newtonian_intervals: str
    global_monotonicity_proved: bool
    global_boost_monotonicity_proved: bool
    global_super_newtonian_proved: bool
    exact_singularity_y: float | None = None
    singularity_expr: str | None = None


@dataclass(frozen=True)
class TableB1Counterexample:
    rank: int
    limit: str
    params: tuple[float, ...]
    table_b1_claim: str
    actual_limit: str
    probe_x: float
    probe_mode: str
    probe_target: float
    reason: str


@dataclass(frozen=True)
class TableB1ExactProof:
    rank: int
    s_low_formula: str
    s_high_formula: str
    log_derivative_identity: str
    proof_summary: str
    regime_checks: tuple[tuple[tuple[float, ...], float, float], ...]


@dataclass(frozen=True)
class MonotonicityProofSpec:
    rank: int
    deriv_fn: DerivFn
    exact_min_x_fn: Callable[[], float]
    stationary_point_formula: str
    analytical_lower_bound: float
    lower_bound_proof: str
    boost_monotonicity_proof: str


MODELS: tuple[ModelSpec, ...] = (
    ModelSpec(1, "sparc-rar-1", "th0*(|th1+x|^th2+x)", 9, 9.3e-1, (0.84, -0.02, 0.38), (-1279.1, 14.5, 14.0, -1250.6), _eval_r1, 0.84 * (0.02 ** 0.38), 0.0, 1.0, 0.84, 0.02, "cusp", "≈ (0.019999569626, 0.020000430422) and x > 14.49371460", False, False, False, exact_singularity_y=0.84 * 0.02, singularity_expr="0.02"),
    ModelSpec(2, "sparc-rar-2", "||th1|^x+th0|^th2+x", 9, 6.4e-2, (-0.99, 0.64, 0.36), (-1279.9, 12.5, 19.6, -1247.9), _eval_r2, 0.01 ** 0.36, 0.0, 1.0, 1.0, math.log(0.99) / math.log(0.64), "cusp", "none (y >= x globally)", False, False, True, exact_singularity_y=math.log(0.99) / math.log(0.64), singularity_expr="ln(0.99)/ln(0.64)"),
    ModelSpec(3, "sparc-rar-3", "|th0|^(|th1-x|^th2-th3)", 9, 2.0e-3, (-140.0, 0.02, 0.14, 0.89), (-1276.4, 12.5, 19.5, -1244.4), _eval_r3, 140.0 ** (0.02 ** 0.14 - 0.89), 0.0, "+inf", "+inf", 0.02, "cusp", "≈ (0.019999936072, 0.020000063934)", False, False, False, exact_singularity_y=140.0 ** (-0.89), singularity_expr="0.02"),
    ModelSpec(4, "sparc-rar-4", "|th0*(th1+x)|^th2+x", 9, 1.4e-4, (0.35, -0.02, 0.34), (-1268.9, 14.5, 12.7, -1241.7), _eval_r4, (0.35 * 0.02) ** 0.34, 0.0, 1.0, 1.0, 0.02, "cusp", "none (y >= x globally)", False, False, True, exact_singularity_y=0.02, singularity_expr="0.02"),
    ModelSpec(5, "sparc-rar-5", "|th0-|th1-x|^th2|^th3", 9, 1.0e-5, (-0.30, 0.02, 0.42, 2.14), (-1271.1, 12.5, 19.5, -1239.1), _eval_r5, (0.30 + 0.02 ** 0.42) ** 2.14, 0.0, 0.8988, 0.0, 0.02, "cusp", "x > 9.819373", False, False, False, exact_singularity_y=0.30 ** 2.14, singularity_expr="0.02"),
    ModelSpec(6, "sparc-rar-6", "sqrt(x)*exp(|th0+x|^th1/2)", 9, 1.5e-9, (-0.02, 0.36), (-1257.9, 17.5, 10.0, -1230.3), _eval_r6, 0.0, 0.5, "+inf", "+inf", 0.02, "cusp", "(9.302347, 29.971259)", False, False, False, exact_singularity_y=math.sqrt(0.02), singularity_expr="0.02"),
    ModelSpec(7, "sparc-rar-7", "(|th0|^x/x)^th1+x", 9, 2.4e-10, (1.87, -0.52), (-1250.6, 14.5, 7.6, -1228.5), _eval_r7, 0.0, 0.52, 1.0, 1.0, None, "none", "none (y > x globally)", True, True, True),
    ModelSpec(8, "sparc-rar-8", "sqrt(|th0+x|)+th1*x", 8, 1.8e-10, (-1.8e-3, 0.72), (-1245.6, 12.9, 4.5, -1228.2), _eval_r8, math.sqrt(1.8e-3), 0.0, 1.0, 0.72, 1.8e-3, "cusp", "≈ (0.001799746056, 0.001800254088) and x > 12.753302", False, False, False, exact_singularity_y=0.72 * 1.8e-3, singularity_expr="0.0018"),
    ModelSpec(9, "sparc-rar-9", "|th0+x^(-1/4)|^th1", 8, 9.6e-11, (-0.22, -2.14), (-1251.1, 14.3, 9.2, -1227.6), _eval_r9, 0.0, 0.535, 0.0, 0.0, 0.22 ** (-4), "pole", "(9.338655, 38.120019) and x > 960.831370", False, False, False, singularity_expr="0.22^(-4)"),
    ModelSpec(10, "sparc-rar-10", "(sqrt(x)+1/x)^th0+x", 9, 8.2e-11, (-0.53,), (-1248.3, 16.1, 4.8, -1227.4), _eval_r10, 0.0, 0.53, 1.0, 1.0, None, "none", "none (y > x globally)", True, True, True),
)

BASELINES: tuple[ModelSpec, ...] = (
    ModelSpec(0, "mls-rar-unit", "x/(1-exp(-sqrt(x)))", None, None, (1.0,), None, _eval_mls, 0.0, 0.5, 1.0, 1.0, None, "none", "none (y > x globally)", True, True, True),
    ModelSpec(-1, "mls-rar-fit", "x/(1-exp(-sqrt(x/1.13)))", 9, 6.7e-26, (1.13,), (-1212.8, 16.1, 3.9, -1192.7), _eval_mls, 0.0, 0.5, 1.0, 1.0, None, "none", "none (y > x globally)", True, True, True),
)

_PUBLISHED_SPECS: frozenset[ModelSpec] = frozenset((*MODELS, *BASELINES))

TABLE_B1_COUNTEREXAMPLES: tuple[TableB1Counterexample, ...] = (
    TableB1Counterexample(1, "s_low", (1.0, 0.0, 0.5), "0 (all theta)", "0.5", 1e-10, "eq", 0.5, "th1=0 -> sqrt(x)+x (credits sparc-rar-1 audit)"),
    TableB1Counterexample(2, "s_low", (-1.0, math.exp(-1.0), 0.5), "0 (all theta)", "0.5", 1e-10, "eq", 0.5, "th0=-1 -> |e^(-x)-1|^(1/2)+x ~ sqrt(x)"),
    TableB1Counterexample(2, "s_high", (0.0, 0.5, -1.0), "1 (|th1|<=1)", "+inf", 50.0, "gt", 30.0, "th0=0, th1=1/2, th2=-1 -> 2^x+x despite |th1|<=1"),
    TableB1Counterexample(3, "s_low", (2.0, 0.0, -1.0, 0.0), "0 (all theta)", "-inf", 0.02, "lt", -30.0, "th1=0, th2=-1 -> 2^(1/x), s=-ln(2)/x -> -inf"),
    TableB1Counterexample(4, "s_low", (1.0, 0.0, 0.5), "0 (all theta)", "0.5", 1e-10, "eq", 0.5, "th1=0 -> sqrt(x)+x"),
    TableB1Counterexample(4, "s_high", (0.0, 1.0, 2.0), "2 (th2>=1)", "1.0", 1e6, "eq", 1.0, "th0=0 -> y=x"),
    TableB1Counterexample(5, "s_low", (1.0, 1.0, 1.0, 0.5), "0 (all theta)", "0.5", 0.01, "eq", 0.5, "th0=|th1|^th2 -> y=sqrt(x) identically on (0,1)"),
    TableB1Counterexample(5, "s_high", (0.0, 0.0, -1.0, 1.0), "0 (th2<0)", "-1.0", 1e6, "eq", -1.0, "th0=0, th2=-1 -> y=1/x"),
    TableB1Counterexample(6, "s_low", (0.0, -1.0), "0.5 (all theta)", "-inf", 0.01, "lt", -40.0, "th0=0, th1=-1 -> sqrt(x)*exp(1/(2x))"),
    TableB1Counterexample(7, "s_low", (0.0, 1.0), "-1 (th1>=-1)", "1.0", 1e-8, "eq", 1.0, "th0=0 -> (0/x)^1+x = x"),
    TableB1Counterexample(8, "s_low", (0.0, 1.0), "0 (all theta)", "0.5", 1e-10, "eq", 0.5, "th0=0 -> sqrt(x)+x"),
    TableB1Counterexample(8, "s_high", (1.0, 0.0), "1 (all theta)", "0.5", 1e10, "eq", 0.5, "th1=0 -> sqrt(1+x)"),
    TableB1Counterexample(9, "s_high", (0.0, -2.0), "0 (all theta)", "0.5", 1e6, "eq", 0.5, "th0=0 -> sqrt(x)"),
)

TABLE_B1_EXACT_PROOFS: dict[int, TableB1ExactProof] = {
    10: TableB1ExactProof(
        rank=10, s_low_formula="min(-t, 1)", s_high_formula="max(t/2, 1)",
        log_derivative_identity="s(x) = (x + u^t * t * (x^(3/2)/2 - 1) / (x^(3/2) + 1)) / (x + u^t) with u = sqrt(x) + 1/x",
        proof_summary=(
            "For y(x) = u^t + x with u = sqrt(x) + 1/x = (x^(3/2) + 1)/x and all real t, both summands are > 0 for x > 0. "
            "Differentiating gives s(x) = (x + u^t * t * (x^(3/2)/2 - 1) / (x^(3/2) + 1)) / (x + u^t). "
            "As x -> 0+, (x^(3/2)/2 - 1)/(x^(3/2) + 1) -> -1 and u^t/x = x^(-t-1)*(1+x^(3/2))^t yields s_- = min(-t, 1) "
            "(including t = -1). As x -> +inf, (x^(3/2)/2 - 1)/(x^(3/2) + 1) -> 1/2 and u^t/x = x^(t/2-1)*(1+x^(-3/2))^t "
            "yields s_+ = max(t/2, 1) (including t = 2), matching Table B1 row 10."
        ),
        regime_checks=(((-2.0,), 1.0, 1.0), ((-1.0,), 1.0, 1.0), ((0.5,), -0.5, 1.0), ((2.0,), -2.0, 1.0), ((3.0,), -3.0, 1.5)),
    ),
}

GLOBAL_MONOTONICITY_PROOFS: tuple[MonotonicityProofSpec, ...] = (
    MonotonicityProofSpec(
        7, dy_rank7, exact_min_x_rank7, "x_* = (1 + 1/sqrt(a)) / ln(1.87) with a = 0.52",
        1.0 - 0.52 * (math.log(1.87) ** 0.48) * math.exp(-0.52),
        "y_7'(x) = 1 + 0.52*x^(-0.48)*e^(-0.52*x*ln(1.87))*(1 - x*ln(1.87)) > 1 - 0.52*(ln 1.87)^0.48*e^(-0.52) ≈ 0.753109 > 0.753 globally; unique minimum x_* = 3.813075492519385.",
        "y_7(x)/x = 1 + 1.87^(-0.52*x)*x^(-0.48): product of positive strictly decreasing terms, so d(y_7/x)/dx < 0.",
    ),
    MonotonicityProofSpec(
        10, dy_rank10, exact_min_x_rank10, "(a+2)z^2 - (4a+11)z + 4(a-1) = 0 with a = 0.53, z = x^(3/2)",
        1.0 - 0.53 * 0.5,
        "y_10'(x) = 1 - 0.53*(sqrt(x)+1/x)^(-1.53)*(0.5*x^(-1/2)-x^(-2)) > 1 - 0.53*0.5 = 0.735 > 0 globally; y_10''(x)=0 gives (a+2)z^2-(4a+11)z+4(a-1)=0 with x_* = 3.049508598879798.",
        "y_10(x)/x = 1 + (x^(1/0.53+1/2)+x^(1/0.53-1))^(-0.53): inner sum strictly increasing, so d(y_10/x)/dx < 0.",
    ),
)

BENCHMARK_GLOBAL_PHYSICAL_CRITERIA = (
    "Benchmark-defined global physical RAR criteria on (0, +inf): "
    "(1) C^inf smoothness (no cusp or pole), (2) zero-baryon limit y(0+) = 0, "
    "(3) global monotonicity y'(x) > 0, (4) global super-Newtonian gravity y(x) >= x, "
    "(5) global boost monotonicity d(y/x)/dx < 0, and (6) unit Newtonian limit lim_{x->+inf} y/x = 1. "
    "Strict MOND additionally requires exact deep-MOND slope s_- = 1/2."
)


def _span_contains_zero(lo: float, hi: float, shift: float) -> bool:
    sd = _dec(shift)
    return _dec(lo) + sd <= 0 <= _dec(hi) + sd


def _r5_inner_sign(x: float, a: float, b: float, c: float) -> int:
    diff_frac = abs(Fraction.from_float(float(b)) - Fraction.from_float(float(x)))
    return (1 if c > 0.0 else -1) if diff_frac == 0 else -_dyadic_pow_cmp(diff_frac, c, a)


def _check_param_singularity(fn: EvalFn, params: tuple[float, ...], x: float, lo: float, hi: float) -> None:
    """Reject exact or stencil-straddling nondifferentiable singularities for parameterized evaluators."""
    if fn is _eval_r1:
        a, b, c = params
        if a != 0.0 and c != 0.0 and c <= 1.0 and _span_contains_zero(lo, hi, b):
            raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r2:
        a, b, c = params
        if c == 0.0 or c > 1.0:
            return
        base = abs(b)
        if (base == 0.0 and a == 0.0 and c < 0.0) or (base == 1.0 and a == -1.0 and c < 0.0):
            raise ValueError("nondifferentiable singularity at x")
        if a < 0.0 and base > 0.0 and base != 1.0:
            bf = Fraction.from_float(float(base))
            s_mid = _dyadic_pow_cmp(bf, x, -a)
            if s_mid == 0 or (lo < hi and (_dyadic_pow_cmp(bf, lo, -a) != s_mid or _dyadic_pow_cmp(bf, hi, -a) != s_mid)):
                raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r3:
        a, b, c, _ = params
        if c != 0.0 and (c < 0.0 or (c <= 1.0 and abs(a) != 1.0)) and _dec(lo) <= _dec(b) <= _dec(hi):
            raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r4:
        a, b, c = params
        if (a == 0.0 and c < 0.0) or (a != 0.0 and c != 0.0 and c <= 1.0 and _span_contains_zero(lo, hi, b)):
            raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r5:
        a, b, c, d = params
        b_in_span = _dec(lo) <= _dec(b) <= _dec(hi)
        if b_in_span and (c < 0.0 or (0.0 < c <= 1.0 and d != 0.0 and (a != 0.0 or c * d <= 1.0))):
            raise ValueError("nondifferentiable singularity at x")
        if a > 0.0 and c != 0.0 and d != 0.0:
            s_mid = _r5_inner_sign(x, a, b, c)
            if s_mid == 0:
                raise ValueError("nondifferentiable singularity at x")
            if lo < hi:
                s_lo, s_hi = _r5_inner_sign(lo, a, b, c), _r5_inner_sign(hi, a, b, c)
                if s_lo == 0 or s_hi == 0 or (b_in_span and (s_lo < 0 or s_hi < 0)) or (not b_in_span and s_lo != s_hi):
                    raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r6:
        a, b = params
        if b != 0.0 and b <= 1.0 and _span_contains_zero(lo, hi, a):
            raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r7:
        if params[0] == 0.0 and params[1] < 0.0:
            raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r8:
        if _span_contains_zero(lo, hi, params[0]):
            raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_r9:
        a, b = params
        if a < 0.0 and b != 0.0 and lo ** (-0.25) >= (-a) * 0.99 and hi ** (-0.25) <= (-a) * 1.01:
            a4 = Fraction.from_float(-a) ** 4
            if Fraction.from_float(lo) * a4 <= 1 <= Fraction.from_float(hi) * a4:
                raise ValueError("nondifferentiable singularity at x")
    elif fn is _eval_mls:
        if not (math.isfinite(params[0]) and params[0] > 0.0):
            raise ValueError("nondifferentiable singularity at x")


def _x_over_1px(x: float) -> float:
    return 1.0 / (1.0 + 1.0 / x) if x >= 1.0 else x / (1.0 + x)


def _combine_additive_slope_safe(delta: float, r: float) -> float | None:
    """Compute (x + T*r)/(x + T) from delta = ln(T/x) and r = x*T'/T; None if cancellation or non-finite."""
    if not (math.isfinite(delta) and math.isfinite(r)):
        return None
    if delta >= 0.0:
        ed = 0.0 if delta > 746.0 else math.exp(-delta)
        num = ed + r
        if not math.isfinite(num) or (ed != 0.0 and r != 0.0 and abs(num) <= 1e-4 * max(ed, abs(r))):
            return None
        return _finite(num / (1.0 + ed))
    ed = 0.0 if delta < -746.0 else math.exp(delta)
    if r == 0.0:
        term = 0.0
    else:
        log_t = math.log(abs(r)) + delta
        if not math.isfinite(log_t) or log_t > 710.0:
            return None
        term = 0.0 if log_t < -746.0 else math.copysign(math.exp(log_t), r)
    num = 1.0 + term
    if not math.isfinite(num) or (term != 0.0 and abs(num) <= 1e-4 * max(1.0, abs(term))):
        return None
    return _finite(num / (1.0 + ed))


def _combine_additive_slope_dec(delta_d: decimal.Decimal, r_d: decimal.Decimal) -> float:
    """High-precision Decimal evaluation of (x + T*r)/(x + T) from delta = ln(T/x) and r = x*T'/T."""
    if delta_d >= 0:
        if delta_d > 1000:
            return _dec_to_float(r_d)
        ed = (-delta_d).exp()
        return _dec_to_float((ed + r_d) / (1 + ed))
    ed = decimal.Decimal(0) if delta_d < -1000 else delta_d.exp()
    if r_d == 0:
        term = decimal.Decimal(0)
    else:
        log_t = abs(r_d).ln() + delta_d
        if log_t > 710:
            raise OverflowError("math range error")
        if log_t < -1000:
            term = decimal.Decimal(0)
        else:
            mag = log_t.exp()
            term = mag if r_d > 0 else -mag
    return _dec_to_float((1 + term) / (1 + ed))


def _r2_decimal_slope(x: float, a: float, base: float, c: float) -> float:
    """Adaptive-precision Decimal log-slope for Rank 2: y = ||base|^x + a|^c + x (base > 0, base != 1, c != 0)."""
    abs_a = abs(a)
    u_b, k_b = _float_odd_pow2(base)
    u_a, k_a = _float_odd_pow2(abs_a) if a != 0.0 else (0, 0)
    u_x, k_x = _float_odd_pow2(x)
    u_c, k_c = _float_odd_pow2(abs(c))
    sign_c = -1 if c < 0.0 else 1

    prec = 100
    while True:
        with decimal.localcontext() as ctx:
            ctx.prec = prec
            ln2 = decimal.Decimal(2).ln()
            x_d = decimal.Decimal(u_x) * (decimal.Decimal(2) ** k_x)
            c_d = decimal.Decimal(sign_c * u_c) * (decimal.Decimal(2) ** k_c)
            ln_x = _dec_ln_odd_pow2(u_x, k_x, ln2)
            term_b = x_d * _dec_ln_odd_pow2(u_b, k_b, ln2)
            if a == 0.0:
                return _combine_additive_slope_dec(c_d * term_b - ln_x, c_d * term_b)
            ln_a = _dec_ln_odd_pow2(u_a, k_a, ln2)
            delta_in = term_b - ln_a
            if a < 0.0 and delta_in == 0:
                prec *= 2
                continue
            lost = 0 if (term_b == 0 or ln_a == 0 or delta_in == 0) else max(0, max(term_b.adjusted(), ln_a.adjusted()) - delta_in.adjusted())
            if prec - lost - 25 < 50:
                prec = max(prec * 2, lost + 100)
                continue
            ad = abs(delta_in)
            if ad > 1000:
                log_u = term_b if delta_in > 0 else ln_a
                if delta_in > 0:
                    r_d = c_d * term_b
                else:
                    # frac = sgn(a) * exp(delta_in) with delta_in < -1000
                    log_r = abs(c_d * term_b).ln() + delta_in
                    if log_r < -1000:
                        r_d = decimal.Decimal(0)
                    else:
                        sgn_r = (1 if (c_d * term_b) > 0 else -1) * (1 if a > 0.0 else -1)
                        r_d = log_r.exp() * sgn_r
            else:
                if a < 0.0 and ad < decimal.Decimal(1).scaleb(-(prec // 4)):
                    ad2 = ad * ad
                    log_corr = ad.ln() - ad / 2 + ad2 / 24 - (ad2 * ad2) / 2880
                    e_corr = ad * (1 - ad / 2 + ad2 / 6 - (ad2 * ad) / 24)
                    frac_d = (decimal.Decimal(1) / e_corr) if delta_in > 0 else (-((-ad).exp()) / e_corr)
                else:
                    e_ad = (-ad).exp()
                    denom_u = (1 - e_ad) if a < 0.0 else (1 + e_ad)
                    log_corr = denom_u.ln()
                    frac_d = (decimal.Decimal(1) / denom_u) if delta_in > 0 else ((e_ad if a > 0.0 else -e_ad) / denom_u)
                log_u = (term_b if delta_in > 0 else ln_a) + log_corr
                r_d = c_d * term_b * frac_d
            delta_d = c_d * log_u - ln_x
            eff_prec = prec - lost - 25 - (prec // 4)
            max_e = max(0, delta_d.adjusted() if delta_d != 0 else 0, r_d.adjusted() if r_d != 0 else 0)
            if eff_prec - max_e < 40 and prec < 1600:
                prec = max(prec * 2, ((max_e + lost + 100) * 4) // 3)
                continue
            return _combine_additive_slope_dec(delta_d, r_d)


def _r5_decimal_slope(x: float, a: float, b: float, c: float, d: float) -> float:
    """Adaptive-precision Decimal log-slope for Rank 5: y = |a - |b - x|^c|^d (a != 0, x != b, c != 0, d != 0)."""
    diff_frac = Fraction.from_float(float(x)) - Fraction.from_float(float(b))
    abs_df = abs(diff_frac)
    if a > 0.0 and _dyadic_exact_pow_eq(abs_df, c, a):
        raise ValueError("logarithmic slope is undefined across singularity")
    sgn_base = (1.0 if c > 0.0 else -1.0) * (1.0 if d > 0.0 else -1.0) * (1.0 if diff_frac > 0 else -1.0)
    prec = max(120, _cancel_prec(x, a, b))
    while True:
        with decimal.localcontext() as ctx:
            ctx.prec = prec
            ln_u = _dec_log1p_frac(abs_df.numerator, abs_df.denominator, prec)
            lp = _dec(c) * ln_u
            ln_a = abs(_dec(a)).ln()
            delta = lp - ln_a
            if a > 0.0:
                if delta == 0:
                    prec *= 2
                    continue
                lost = 0 if (lp == 0 or ln_a == 0) else max(0, max(lp.adjusted(), ln_a.adjusted()) - delta.adjusted())
                if prec - lost - 25 < 40:
                    prec = max(prec * 2, lost + 100)
                    continue
            abs_d = abs(delta)
            if a > 0.0 and abs_d < decimal.Decimal("1e-12"):
                d2 = abs_d * abs_d
                ln_denom = abs_d.ln() - abs_d / 2 + d2 / 24 - (d2 * d2) / 2880
            elif abs_d > 1000:
                ln_denom = decimal.Decimal(0)
            else:
                e_ad = (-abs_d).exp()
                ln_denom = (1 - e_ad).ln() if a > 0.0 else (1 + e_ad).ln()
            log_pref = abs(_dec(c)).ln() + abs(_dec(d)).ln() + _dec(x).ln() - ln_u
            if delta >= 0:
                return _exp_log_dec(log_pref - ln_denom, sgn_base)
            sgn = sgn_base * (-1.0 if a > 0.0 else 1.0)
            return _exp_log_dec(log_pref + delta - ln_denom, sgn)


def _pow_slope_term(x: float, shift: float, exp: float, scale: float) -> float:
    """Compute scale * exp * x * |shift + x|^(exp - 1) * sign(shift + x) in log-space without underflow."""
    if _needs_pow_dec(shift, x, exp - 1.0):
        with decimal.localcontext() as ctx:
            ctx.prec = _cancel_prec(shift, x)
            xd, ed, sd, u = _dec(x), _dec(exp), _dec(scale), _dec(shift) + _dec(x)
            sgn = (1.0 if ed > 0 else -1.0) * (1.0 if u > 0 else -1.0) * (1.0 if sd > 0 else -1.0)
            return _exp_log_dec(abs(sd).ln() + abs(ed).ln() + xd.ln() + (ed - 1) * abs(u).ln(), sgn)
    u = shift + x
    sgn = (1.0 if exp > 0.0 else -1.0) * (1.0 if u > 0.0 else -1.0) * (1.0 if scale > 0.0 else -1.0)
    return _exp_log_float(math.log(abs(scale)) + math.log(abs(exp)) + math.log(x) + (exp - 1.0) * math.log(abs(u)), sgn)


def _analytic_log_slope(fn: EvalFn, params: tuple[float, ...], x: float) -> float | None:
    """Closed-form log-space slope s(x) = x * d(ln y)/dx for all 10 ESR models and MLS baselines."""
    if fn is _eval_r1:
        a, b, c = params
        if a <= 0.0 or not math.isfinite(a):
            raise ValueError("non-positive or non-finite y in log_slope")
        if c == 0.0:
            return _x_over_1px(x)
        if b + x == 0.0:
            return 1.0
        if not _needs_pow_dec(b, x, c) and not _needs_pow_dec(b, x, 1.0):
            u = b + x
            delta = c * math.log(abs(u)) - math.log(x)
            r = (c * x) / u
            res = _combine_additive_slope_safe(delta, r)
            if res is not None:
                return res
        with decimal.localcontext() as ctx:
            ctx.prec = max(100, _cancel_prec(x, b))
            xd, cd, ud = _dec(x), _dec(c), _dec(b) + _dec(x)
            if ud == 0:
                return 1.0
            return _combine_additive_slope_dec(cd * abs(ud).ln() - xd.ln(), (cd * xd) / ud)

    if fn is _eval_r2:
        a, b, c = params
        if c == 0.0:
            return _x_over_1px(x)
        base = abs(b)
        if base == 0.0:
            if a == 0.0:
                return 1.0
            res = _combine_additive_slope_safe(c * math.log(abs(a)) - math.log(x), 0.0)
            if res is not None:
                return res
            with decimal.localcontext() as ctx:
                ctx.prec = 100
                return _combine_additive_slope_dec(_dec(c) * abs(_dec(a)).ln() - _dec(x).ln(), decimal.Decimal(0))
        if base == 1.0:
            if a == -1.0:
                return 1.0
            if not _needs_pow_dec(1.0, a, c):
                res = _combine_additive_slope_safe(c * math.log(abs(1.0 + a)) - math.log(x), 0.0)
                if res is not None:
                    return res
            with decimal.localcontext() as ctx:
                ctx.prec = max(100, _cancel_prec(1.0, a))
                return _combine_additive_slope_dec(_dec(c) * abs(decimal.Decimal(1) + _dec(a)).ln() - _dec(x).ln(), decimal.Decimal(0))
        if a < 0.0 and _r2_exact_cancellation(x, -a, base):
            return 1.0
        L = x * math.log(base)
        if a == 0.0:
            if math.isfinite(L) and abs(c) <= 1e3:
                res = _combine_additive_slope_safe(c * L - math.log(x), c * L)
                if res is not None:
                    return res
            return _r2_decimal_slope(x, a, base, c)
        ln_a = math.log(abs(a))
        delta_in = L - ln_a
        if (
            math.isfinite(L) and math.isfinite(delta_in) and abs(c) <= 1e3 and abs(L) <= 700.0 and abs(a) <= 1e300
            and not (a < 0.0 and abs(delta_in) <= 1e-4 * max(1.0, abs(L), abs(ln_a)))
        ):
            if delta_in >= 0.0:
                e_neg = 0.0 if delta_in > 746.0 else math.exp(-delta_in)
                signed_e = e_neg if a > 0.0 else -e_neg
                ln_u = L + math.log1p(signed_e)
                frac = 1.0 / (1.0 + signed_e)
            else:
                e_pos = 0.0 if delta_in < -746.0 else math.exp(delta_in)
                signed_e = e_pos if a > 0.0 else -e_pos
                ln_u = ln_a + math.log1p(signed_e)
                frac = signed_e / (1.0 + signed_e)
            res = _combine_additive_slope_safe(c * ln_u - math.log(x), (c * L) * frac)
            if res is not None:
                return res
        return _r2_decimal_slope(x, a, base, c)

    if fn is _eval_r3:
        a, b, c, d = params
        if a == 0.0:
            if c == 0.0 and d == 1.0:
                return 0.0
            raise ValueError("non-positive or non-finite y in log_slope")
        abs_a = abs(a)
        return 0.0 if (abs_a == 1.0 or c == 0.0 or x == b) else _pow_slope_term(x, -b, c, math.log(abs_a))

    if fn is _eval_r4:
        a, b, c = params
        if c == 0.0:
            return _x_over_1px(x)
        abs_a = abs(a)
        if abs_a == 0.0 or b + x == 0.0:
            return 1.0
        if not _needs_pow_dec(b, x, c) and not _needs_pow_dec(b, x, 1.0) and abs(c) <= 1e3:
            u = b + x
            delta = c * (math.log(abs_a) + math.log(abs(u))) - math.log(x)
            r = (c * x) / u
            res = _combine_additive_slope_safe(delta, r)
            if res is not None:
                return res
        with decimal.localcontext() as ctx:
            ctx.prec = max(100, _cancel_prec(x, b))
            xd, cd, ud = _dec(x), _dec(c), _dec(b) + _dec(x)
            if ud == 0:
                return 1.0
            return _combine_additive_slope_dec(cd * (_dec(abs_a).ln() + abs(ud).ln()) - xd.ln(), (cd * xd) / ud)

    if fn is _eval_r5:
        a, b, c, d = params
        if d == 0.0:
            return 0.0
        if c == 0.0:
            if a == 1.0:
                raise ValueError("non-positive or non-finite y in log_slope")
            return 0.0
        if x == b:
            if a == 0.0:
                raise ValueError("non-positive or non-finite y in log_slope")
            return 0.0
        if a == 0.0:
            if _needs_pow_dec(x, -b, 1.0) or not math.isfinite(c * d) or abs(c * d) < 1e-300:
                with decimal.localcontext() as ctx:
                    ctx.prec = _cancel_prec(x, b)
                    return _dec_to_float((_dec(c) * _dec(d) * _dec(x)) / (_dec(x) - _dec(b)))
            return _finite((c * d) * (x / (x - b)))
        u = x - b
        if not _needs_pow_dec(x, -b, c) and not _needs_pow_dec(x, -b, 1.0) and abs(c) <= 1e3 and abs(d) <= 1e3:
            lp, ln_a = c * math.log(abs(u)), math.log(abs(a))
            delta = lp - ln_a
            if math.isfinite(delta) and not (a > 0.0 and abs(delta) <= 1e-4 * max(1.0, abs(lp), abs(ln_a))):
                log_pref = math.log(abs(c)) + math.log(abs(d)) + math.log(x) - math.log(abs(u))
                sgn_base = (1.0 if c > 0.0 else -1.0) * (1.0 if d > 0.0 else -1.0) * (1.0 if u > 0.0 else -1.0)
                if delta >= 0.0:
                    e_neg = 0.0 if delta > 746.0 else math.exp(-delta)
                    denom_f = 1.0 - e_neg if a > 0.0 else 1.0 + e_neg
                    return _exp_log_float(log_pref - math.log(denom_f), sgn_base)
                e_pos = 0.0 if delta < -746.0 else math.exp(delta)
                denom_f = 1.0 - e_pos if a > 0.0 else 1.0 + e_pos
                return _exp_log_float(log_pref + delta - math.log(denom_f), sgn_base * (-1.0 if a > 0.0 else 1.0))
        return _r5_decimal_slope(x, a, b, c, d)

    if fn is _eval_r6:
        a, b = params
        if b == 0.0 or a + x == 0.0:
            return 0.5
        term = _pow_slope_term(x, a, b, 0.5)
        if abs(0.5 + term) <= 1e-4 * max(0.5, abs(term)):
            with decimal.localcontext() as ctx:
                ctx.prec = max(100, _cancel_prec(a, x))
                xd, bd, ud = _dec(x), _dec(b), _dec(a) + _dec(x)
                sgn = (1 if bd > 0 else -1) * (1 if ud > 0 else -1)
                td = (decimal.Decimal("0.5").ln() + abs(bd).ln() + xd.ln() + (bd - 1) * abs(ud).ln()).exp() * sgn
                return _dec_to_float(decimal.Decimal("0.5") + td)
        return _finite(0.5 + term)

    if fn is _eval_r7:
        a, b = abs(params[0]), params[1]
        if b == 0.0:
            return _x_over_1px(x)
        if a == 0.0:
            return 1.0
        la, lx = math.log(a), math.log(x)
        x_la = x * la if la != 0.0 else 0.0
        r = b * (x_la - 1.0)
        t1, t2 = b * x_la, (b + 1.0) * lx
        delta = t1 - t2
        cancel_r = la != 0.0 and abs(x_la - 1.0) <= 1e-4 * max(1.0, abs(x_la))
        cancel_d = (t1 != 0.0 or t2 != 0.0) and abs(delta) <= 1e-4 * max(abs(t1), abs(t2))
        if not (cancel_r or cancel_d) and math.isfinite(delta) and math.isfinite(r):
            res = _combine_additive_slope_safe(delta, r)
            if res is not None:
                return res
        with decimal.localcontext() as ctx:
            ctx.prec = min(450, max(120, int(max(0.0, math.log10(max(abs(b), 1.0)))) + 80))
            xd, bd, ad = _dec(x), _dec(b), _dec(a)
            x_la_d = xd * ad.ln()
            return _combine_additive_slope_dec(bd * x_la_d - (bd + 1) * xd.ln(), bd * (x_la_d - 1))

    if fn is _eval_r8:
        a, b = params
        u = a + x
        if b == 0.0:
            if not _needs_pow_dec(a, x, 1.0):
                return _finite(0.5 * x / u)
            with decimal.localcontext() as ctx:
                ctx.prec = max(100, _cancel_prec(a, x))
                return _dec_to_float((decimal.Decimal("0.5") * _dec(x)) / (_dec(a) + _dec(x)))
        bx = b * x
        use_dec = _needs_pow_dec(a, x, 0.5) or not (math.isfinite(u) and math.isfinite(bx))
        if not use_dec:
            t_sq = math.sqrt(abs(u))
            y_val = t_sq + bx
            if not math.isfinite(y_val) or abs(y_val) <= 1e-3 * max(t_sq, abs(bx)):
                use_dec = True
            else:
                if y_val <= 0.0:
                    raise ValueError("non-positive or non-finite y in log_slope")
                t_num = (0.5 * t_sq * x) / u
                num = bx + t_num
                if not math.isfinite(num) or abs(num) <= 1e-4 * max(abs(bx), abs(t_num)):
                    use_dec = True
                else:
                    return _finite(num / y_val)
        with decimal.localcontext() as ctx:
            ctx.prec = max(120, _cancel_prec(a, x, bx if math.isfinite(bx) else x))
            xd, ad, bd = _dec(x), _dec(a), _dec(b)
            ud = ad + xd
            td = abs(ud).sqrt()
            bxd = bd * xd
            yd = td + bxd
            if yd <= 0:
                raise ValueError("non-positive or non-finite y in log_slope")
            return _dec_to_float((bxd + (decimal.Decimal("0.5") * td * xd) / ud) / yd)

    if fn is _eval_r9:
        a, b = params
        if b == 0.0:
            return 0.0
        if a == 0.0:
            return -0.25 * b
        ax = a * (x ** 0.25)
        denom = ax + 1.0
        if not math.isfinite(denom) or abs(denom) <= 1e-4 * max(1.0, abs(ax)):
            with decimal.localcontext() as ctx:
                ctx.prec = max(120, _cancel_prec(ax, 1.0))
                denom_d = _dec(a) * _dec(x).sqrt().sqrt() + 1
                if denom_d == 0:
                    raise ValueError("logarithmic slope is undefined across singularity")
                return _dec_to_float((decimal.Decimal("-0.25") * _dec(b)) / denom_d)
        return (-0.25 * b) / denom

    if fn is _eval_r10:
        t = params[0]
        if t == 0.0:
            return _x_over_1px(x)
        if x <= 1.0:
            aux = x ** 1.5
            r = t * ((0.5 * aux - 1.0) / (aux + 1.0))
            delta = (-t - 1.0) * math.log(x) + t * math.log1p(aux)
        else:
            aux = x ** (-1.5)
            r = t * ((0.5 - aux) / (1.0 + aux))
            delta = (0.5 * t - 1.0) * math.log(x) + t * math.log1p(aux)
        res = _combine_additive_slope_safe(delta, r)
        if res is not None:
            return res
        with decimal.localcontext() as ctx:
            ctx.prec = 120
            xd, td = _dec(x), _dec(t)
            x32 = xd * xd.sqrt()
            if xd <= 1:
                r_d = td * ((decimal.Decimal("0.5") * x32 - 1) / (x32 + 1))
                delta_d = (-td - 1) * xd.ln() + td * (1 + x32).ln()
            else:
                inv = decimal.Decimal(1) / x32
                r_d = td * ((decimal.Decimal("0.5") - inv) / (1 + inv))
                delta_d = (decimal.Decimal("0.5") * td - 1) * xd.ln() + td * (1 + inv).ln()
            return _combine_additive_slope_dec(delta_d, r_d)

    if fn is _eval_mls:
        g0 = params[0]
        z = math.sqrt(x / g0)
        if z < 1e-8:
            return 0.5 + 0.25 * z - (z * z) / 24.0
        if z > 709.0:
            return 1.0
        return 1.0 - z / (2.0 * math.expm1(z))

    return None


def log_slope(fn: EvalFn, params: tuple[float, ...], x: float, h: float = 1e-6, *, singularities: Iterable[float] = ()) -> float:
    if not (math.isfinite(x) and x > 0.0):
        raise ValueError("x must be positive")
    if not (math.isfinite(h) and 1e-12 <= h <= 1e-2):
        raise ValueError("step h must be in [1e-12, 1e-2] to avoid float64 output collapse")
    x_lo, x_hi = x * math.exp(-h), x * math.exp(h)
    if not (x_lo < x < x_hi and math.isfinite(x_lo) and math.isfinite(x_hi)):
        raise ValueError("stencil step h is underflowed or non-finite")
    for xs in singularities:
        if math.isfinite(xs) and x_lo <= xs <= x_hi:
            raise ValueError(f"logarithmic slope is undefined across singularity at x={xs}")
    _check_param_singularity(fn, params, x, x_lo, x_hi)

    analytic = _analytic_log_slope(fn, params, x)
    if analytic is not None:
        return analytic

    if h < 1e-8:
        raise ValueError("finite-difference step h must be in [1e-8, 1e-2] for generic callables")

    def _eval_y(pt: float) -> float:
        try:
            y = fn(pt, params)
        except ZeroDivisionError as exc:
            raise ValueError("logarithmic slope is undefined across singularity") from exc
        if y <= 0.0 or not math.isfinite(y):
            raise ValueError("non-positive or non-finite y in log_slope")
        if y < _FD_Y_MIN or y > _FD_Y_MAX:
            raise ValueError("log_slope numerically unresolved (subnormal/underflow or precision loss)")
        return y

    y_mid = _eval_y(x)

    def _log_ratio(num: float, den: float) -> float:
        r = num / den
        return math.log(r) if (r > 0.0 and math.isfinite(r)) else math.log(num) - math.log(den)

    def _eval_stencil(step: float) -> tuple[float, float, float]:
        lo, hi = x * math.exp(-step), x * math.exp(step)
        if not (lo < x < hi and math.isfinite(lo) and math.isfinite(hi)):
            raise ValueError("stencil step h is underflowed or non-finite")
        y_lo, y_hi = _eval_y(lo), _eval_y(hi)
        return _log_ratio(y_mid, y_lo) / _log_ratio(x, lo), _log_ratio(y_hi, y_mid) / _log_ratio(hi, x), _log_ratio(y_hi, y_lo) / _log_ratio(hi, lo)

    tol = 1e-4
    s_l, s_r, s_m = _eval_stencil(h)
    if abs(s_r - s_l) <= tol * max(1.0, abs(s_m)):
        h_chk = h * 0.1 if h >= 1e-7 else h * 10.0
        lo_c, hi_c = x * math.exp(-h_chk), x * math.exp(h_chk)
        if lo_c < x < hi_c and math.isfinite(lo_c) and math.isfinite(hi_c):
            s_l2, s_r2, s_m2 = _eval_stencil(h_chk)
            if abs(s_r2 - s_l2) <= tol * max(1.0, abs(s_m2)) and abs(s_m2 - s_m) <= tol * max(1.0, abs(s_m2)):
                return s_m

    step, prev_ok = h * 0.5, None
    while step >= 1e-8:
        lo, hi = x * math.exp(-step), x * math.exp(step)
        if not (lo < x < hi and math.isfinite(lo) and math.isfinite(hi)):
            break
        s_l, s_r, s_m = _eval_stencil(step)
        if abs(s_r - s_l) <= tol * max(1.0, abs(s_m)):
            if prev_ok is not None and abs(s_m - prev_ok) <= tol * max(1.0, abs(s_m)):
                return s_m
            prev_ok = s_m
        else:
            prev_ok = None
        step *= 0.5
    raise ValueError("log_slope numerically unresolved (subnormal/underflow or precision loss)")


def model_log_slope(spec: ModelSpec, x: float, h: float = 1e-6) -> float:
    """Compute logarithmic slope for a ModelSpec while rejecting its analytical singularity."""
    return log_slope(spec.eval_fn, spec.params, x, h=h, singularities=() if spec.singularity_x is None else (spec.singularity_x,))


def evaluate_physical_criteria(spec: ModelSpec) -> tuple[bool, bool]:
    """Return (passes_global_physical_criteria, passes_strict_mond_criteria) from spec's analytical fields."""
    passes = (
        spec.exact_y_zero == 0.0 and spec.exact_y_over_x_inf == 1.0 and spec.singularity_kind == "none"
        and spec.global_monotonicity_proved and spec.global_boost_monotonicity_proved and spec.global_super_newtonian_proved
    )
    return passes, passes and spec.exact_s_low == 0.5


def _scan_finite_grid(spec: ModelSpec, lo: float, hi: float, steps: int = DEFAULT_GRID_STEPS) -> tuple[bool, bool, bool, float, list[float], list[float]]:
    xs = [lo * (hi / lo) ** (i / steps) for i in range(steps + 1)]
    sx = spec.singularity_x
    cusp_inserted = sx is not None and lo < sx < hi and spec.singularity_kind != "pole"
    if cusp_inserted:
        xs.extend([sx * (1.0 - 1e-7), sx, sx * (1.0 + 1e-7)])
        xs.sort()
    ys = [
        spec.exact_singularity_y if (cusp_inserted and spec.exact_singularity_y is not None and x == sx) else spec.eval_fn(x, spec.params)
        for x in xs
    ]
    boosts = [y / x for x, y in zip(xs, ys)]
    return (
        any(b < a for a, b in zip(ys, ys[1:])),
        any(b > a for a, b in zip(boosts, boosts[1:])),
        any(b < 1.0 - 1e-12 for b in boosts),
        min(boosts), xs, ys,
    )


def _dl_dict(dl: tuple[float, float, float, float] | None) -> dict[str, float | None]:
    if dl is None:
        return {"residual": None, "function": None, "parameter": None, "total": None, "sum_diff": None}
    return {"residual": dl[0], "function": dl[1], "parameter": dl[2], "total": dl[3], "sum_diff": round(dl[0] + dl[1] + dl[2] - dl[3], 2)}


def audit_model(spec: ModelSpec) -> dict[str, object]:
    if spec not in _PUBLISHED_SPECS:
        raise ValueError("audit_model requires an unmodified published ModelSpec")
    s_nm_y, s_nm_b, s_sub, s_min_b, xs, ys = _scan_finite_grid(spec, SPARC_X_MIN, SPARC_X_MAX)
    w_nm_y, w_nm_b, w_sub, _, w_xs, _ = _scan_finite_grid(spec, WIDE_X_MIN, WIDE_X_MAX)
    passes_phys, passes_mond = evaluate_physical_criteria(spec)
    if passes_phys and (s_nm_y or w_nm_y or s_nm_b or w_nm_b or s_sub or w_sub):
        raise ValueError(f"Finite-grid diagnostic contradicted global proof for rank {spec.rank}")

    sx = spec.singularity_x
    sing_y: float | str | None = None if sx is None else ("+inf" if spec.singularity_kind == "pole" else (spec.exact_singularity_y if spec.exact_singularity_y is not None else spec.eval_fn(sx, spec.params)))
    sing_b: float | str | None = sing_y if not isinstance(sing_y, float) else (sing_y / sx)  # type: ignore[operator]
    return {
        "rank": spec.rank, "task_id": spec.task_id, "formula": spec.formula, "complexity": spec.complexity,
        "prob": spec.prob, "params": list(spec.params), "dl_components": _dl_dict(spec.dl),
        "analytical": {
            "exact_y_zero": round(spec.exact_y_zero, 8), "has_zero_baryon_floor": spec.exact_y_zero > 0.0,
            "exact_s_low": spec.exact_s_low, "exact_s_high": spec.exact_s_high, "exact_y_over_x_inf": spec.exact_y_over_x_inf,
            "singularity_kind": spec.singularity_kind, "singularity_x": sx, "singularity_expr": spec.singularity_expr,
            "singularity_exact_y": sing_y, "singularity_exact_boost": sing_b,
            "singularity_in_sparc": sx is not None and SPARC_X_MIN <= sx <= SPARC_X_MAX,
            "singularity_in_wide": sx is not None and WIDE_X_MIN <= sx <= WIDE_X_MAX,
            "sub_newtonian_intervals": spec.sub_newtonian_intervals,
            "global_monotonicity_proved": spec.global_monotonicity_proved,
            "global_boost_monotonicity_proved": spec.global_boost_monotonicity_proved,
            "global_super_newtonian_proved": spec.global_super_newtonian_proved,
            "passes_benchmark_global_physical_criteria": passes_phys,
            "passes_benchmark_strict_mond_criteria": passes_mond,
        },
        "finite_grid_diagnostics": {
            "sparc_grid_steps": DEFAULT_GRID_STEPS, "sparc_sample_count": len(xs),
            "wide_grid_steps": DEFAULT_GRID_STEPS, "wide_sample_count": len(w_xs),
            "y_at_1e-12": round(spec.eval_fn(1e-12, spec.params), 8),
            "s_low_num_1e-8": round(model_log_slope(spec, 1e-8), 6), "s_high_num_1e4": round(model_log_slope(spec, 1e4), 6),
            "s_sparc_min": round(model_log_slope(spec, SPARC_X_MIN), 6), "s_sparc_max": round(model_log_slope(spec, SPARC_X_MAX), 6),
            "y_over_x_sparc_max": round(spec.eval_fn(SPARC_X_MAX, spec.params) / SPARC_X_MAX, 6),
            "sparc_non_monotone_y": s_nm_y, "wide_non_monotone_y": w_nm_y,
            "sparc_sub_newtonian": s_sub, "wide_sub_newtonian": w_sub, "sparc_min_boost": round(s_min_b, 6),
            "sparc_non_monotone_boost": s_nm_b, "wide_non_monotone_boost": w_nm_b,
            "max_dex_vs_mls_unit": round(max(abs(math.log10(y / _eval_mls(x, (1.0,)))) for x, y in zip(xs, ys)), 6),
            "max_dex_vs_mls_fit": round(max(abs(math.log10(y / _eval_mls(x, (1.13,)))) for x, y in zip(xs, ys)), 6),
        },
    }


_REQUIRED_CE_KEYS: frozenset[str] = frozenset({
    "rank", "limit", "params", "table_b1_claim", "actual_limit", "probe_x", "probe_slope", "refutes_b1", "reason",
})
_REVIEWED_COUNTEREXAMPLE_KEYS: frozenset[tuple[int, str, tuple[float, ...], str, str]] = frozenset(
    (ce.rank, ce.limit, ce.params, ce.table_b1_claim, ce.actual_limit) for ce in TABLE_B1_COUNTEREXAMPLES
)


def _parse_claimed_slope(claim: str) -> float:
    m = re.match(r"^\s*([+-]?\d+(?:\.\d+)?)\s*\(", claim)
    if m is None:
        raise ValueError(f"Unrecognized Table B1 claim format: {claim!r}")
    return float(m.group(1))


def _is_finite_num(v: object) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(float(v))


def _validate_counterexample_record(ce: object, by_rank: dict[int, ModelSpec]) -> tuple[int, str, tuple[float, ...]]:
    if not isinstance(ce, dict) or (_REQUIRED_CE_KEYS - ce.keys()):
        raise ValueError("Invalid or incomplete counterexample witness record")
    rank, limit = ce["rank"], ce["limit"]
    if isinstance(rank, bool) or not isinstance(rank, int) or rank not in by_rank or limit not in ("s_low", "s_high"):
        raise ValueError(f"Invalid counterexample rank/limit: {rank!r}, {limit!r}")
    spec, params_raw = by_rank[rank], ce["params"]
    if not isinstance(params_raw, (list, tuple)) or len(params_raw) != len(spec.params) or not all(_is_finite_num(v) for v in params_raw):
        raise ValueError(f"Invalid counterexample params for rank {rank}: {params_raw!r}")
    params = tuple(float(v) for v in params_raw)
    claim, actual_limit, reason = ce["table_b1_claim"], ce["actual_limit"], ce["reason"]
    if not all(isinstance(s, str) and s.strip() for s in (claim, actual_limit, reason)):
        raise ValueError(f"Counterexample metadata strings must be non-empty for rank {rank}")
    probe_x, probe_slope = ce["probe_x"], ce["probe_slope"]
    if not (_is_finite_num(probe_x) and float(probe_x) > 0.0 and _is_finite_num(probe_slope)) or ce["refutes_b1"] is not True:
        raise ValueError(f"Invalid counterexample probe or refutes_b1 flag for rank {rank}")
    if (rank, limit, params, claim, actual_limit) not in _REVIEWED_COUNTEREXAMPLE_KEYS:
        raise ValueError(f"Counterexample for rank {rank} {limit} must match a reviewed analytical witness")
    slope = log_slope(spec.eval_fn, params, float(probe_x))
    if abs(round(slope, 6) - float(probe_slope)) >= 1e-4:
        raise ValueError(f"Counterexample probe_slope mismatch for rank {rank}: got {probe_slope}, computed {slope}")
    actual_ok = (slope > 30.0) if actual_limit == "+inf" else ((slope < -30.0) if actual_limit == "-inf" else abs(slope - float(actual_limit)) < 1e-3)
    if not actual_ok or abs(slope - _parse_claimed_slope(claim)) <= 0.25:
        raise ValueError(f"Counterexample does not refute Table B1 claim for rank {rank}: slope={slope}")
    return rank, limit, params


def audit_table_b1_counterexamples() -> list[dict[str, object]]:
    by_rank = {m.rank: m for m in MODELS}
    rows: list[dict[str, object]] = []
    for ce in TABLE_B1_COUNTEREXAMPLES:
        slope = log_slope(by_rank[ce.rank].eval_fn, ce.params, ce.probe_x)
        ok = abs(slope - ce.probe_target) < 1e-4 if ce.probe_mode == "eq" else (slope > ce.probe_target if ce.probe_mode == "gt" else slope < ce.probe_target)
        if not ok or abs(slope - _parse_claimed_slope(ce.table_b1_claim)) <= 0.25:
            raise ValueError(f"Table B1 counterexample failed for rank {ce.rank} {ce.limit}: {slope}")
        rows.append({
            "rank": ce.rank, "limit": ce.limit, "params": list(ce.params),
            "table_b1_claim": ce.table_b1_claim, "actual_limit": ce.actual_limit,
            "probe_x": ce.probe_x, "probe_slope": round(slope, 6), "refutes_b1": True, "reason": ce.reason,
        })
    return rows


def classify_table_b1_rows(
    counterexamples: list[dict[str, object]],
    exact_proofs: dict[int, TableB1ExactProof] | None = None,
) -> list[dict[str, object]]:
    """Classify each Table B1 row explicitly using reviewed analytical records plus numerical corroboration."""
    proofs = TABLE_B1_EXACT_PROOFS if exact_proofs is None else exact_proofs
    by_rank = {m.rank: m for m in MODELS}
    for key_rank, proof in proofs.items():
        if isinstance(key_rank, bool) or not isinstance(key_rank, int) or key_rank not in by_rank:
            raise ValueError(f"Unknown model rank in exact_proofs: {key_rank!r}")
        if not isinstance(proof, TableB1ExactProof) or proof.rank != key_rank or proof != TABLE_B1_EXACT_PROOFS.get(key_rank):
            raise ValueError(f"Exact proof for rank {key_rank} must match a reviewed entry in TABLE_B1_EXACT_PROOFS")
        if not all(s.strip() for s in (proof.s_low_formula, proof.s_high_formula, proof.log_derivative_identity, proof.proof_summary)) or len(proof.regime_checks) < 5:
            raise ValueError(f"Exact proof for rank {key_rank} is incomplete")

    seen_witnesses: set[tuple[int, str, tuple[float, ...]]] = set()
    ce_by_rank: dict[int, list[dict[str, object]]] = {}
    for ce in counterexamples:
        key = _validate_counterexample_record(ce, by_rank)
        if key in seen_witnesses:
            raise ValueError(f"Duplicate counterexample witness for rank {key[0]} {key[1]} params={key[2]}")
        seen_witnesses.add(key)
        ce_by_rank.setdefault(key[0], []).append(ce)

    classifications: list[dict[str, object]] = []
    for spec in MODELS:
        r = spec.rank
        if r in ce_by_rank and r in proofs:
            raise ValueError(f"Rank {r} cannot be both disproved and proved exact")
        if r in ce_by_rank:
            classifications.append({
                "rank": r, "task_id": spec.task_id, "status": "disproved_by_counterexample",
                "evidence_role": "analytical_counterexample_with_numerical_corroboration",
                "counterexample_limits": [str(c["limit"]) for c in ce_by_rank[r]],
                "counterexample_count": len(ce_by_rank[r]),
            })
        elif r in proofs:
            proof = proofs[r]
            probes: list[dict[str, object]] = []
            for params, exp_low, exp_high in proof.regime_checks:
                s_lo, s_hi = log_slope(by_rank[r].eval_fn, params, 1e-8), log_slope(by_rank[r].eval_fn, params, 1e8)
                if abs(s_lo - exp_low) >= 1e-3 or abs(s_hi - exp_high) >= 1e-3:
                    raise ValueError(f"Exact proof regime corroboration failed for rank {r} params={params}")
                probes.append({
                    "params": list(params), "expected_s_low": exp_low, "probe_s_low_1e-8": round(s_lo, 6),
                    "expected_s_high": exp_high, "probe_s_high_1e8": round(s_hi, 6),
                })
            classifications.append({
                "rank": r, "task_id": spec.task_id, "status": "proved_exact",
                "evidence_role": "analytical_derivation_with_numerical_corroboration",
                "analytical_derivation": {
                    "s_low_formula": proof.s_low_formula, "s_high_formula": proof.s_high_formula,
                    "log_derivative_identity": proof.log_derivative_identity, "proof_summary": proof.proof_summary,
                },
                "numerical_corroboration": {
                    "scope_note": "Finite-point slope probes at x=1e-8 and x=1e8 corroborate the analytical derivation; registry checks are not formal proofs.",
                    "regime_probes": probes,
                },
            })
        else:
            classifications.append({"rank": r, "task_id": spec.task_id, "status": "unclassified"})
    return classifications


def audit_global_monotonicity_proofs() -> list[dict[str, object]]:
    """Corroborate closed-form derivative minima against analytical global lower bounds for Ranks 7 and 10."""
    wide_xs = [10.0 ** (-6.0 + 12.0 * i / 4000) for i in range(4001)]
    results: list[dict[str, object]] = []
    for spec in GLOBAL_MONOTONICITY_PROOFS:
        x_min, dy_min = spec.exact_min_x_fn(), spec.deriv_fn(spec.exact_min_x_fn())
        eps = x_min * 1e-6
        if not (spec.deriv_fn(x_min - eps) > dy_min and spec.deriv_fn(x_min + eps) > dy_min):
            raise ValueError(f"Closed-form stationary point check failed for rank {spec.rank} at x={x_min}")
        grid_min = min(spec.deriv_fn(x) for x in wide_xs)
        if not (dy_min <= grid_min + 1e-12 and dy_min > spec.analytical_lower_bound > 0.0):
            raise ValueError(f"Global monotonicity check failed for rank {spec.rank}")
        results.append({
            "rank": spec.rank, "analytical_lower_bound": round(spec.analytical_lower_bound, 6),
            "exact_min_derivative": round(dy_min, 6), "exact_min_derivative_x": round(x_min, 6),
            "exact_min_derivative_full": dy_min, "exact_min_derivative_x_full": x_min,
            "stationary_point_formula": spec.stationary_point_formula,
            "lower_bound_proof": spec.lower_bound_proof, "boost_monotonicity_proof": spec.boost_monotonicity_proof,
            "numerical_corroboration": {
                "local_bracket_rel_eps": 1e-6, "wide_log_grid_range": [1e-6, 1e6],
                "wide_log_grid_points": len(wide_xs), "wide_log_grid_min_derivative": round(grid_min, 6),
                "scope_note": "Finite-grid and local-perturbation checks corroborate the analytical bound and stationary point.",
            },
        })
    return results


def run_benchmark() -> dict[str, object]:
    esr, base, ces = [audit_model(m) for m in MODELS], [audit_model(b) for b in BASELINES], audit_table_b1_counterexamples()
    b1_cls, mono_proofs = classify_table_b1_rows(ces), audit_global_monotonicity_proofs()
    r6_neg_start = exact_neg_deriv_start_rank6()
    phys = [r["rank"] for r in esr if r["analytical"]["passes_benchmark_global_physical_criteria"]]
    mond = [r["rank"] for r in esr if r["analytical"]["passes_benchmark_strict_mond_criteria"]]
    return {
        "source": "arXiv:2301.04368v2 (Desmond, Bartlett & Ferreira 2023, Table 1 p. 8 & Table B1 p. 15)",
        "criteria_definition": BENCHMARK_GLOBAL_PHYSICAL_CRITERIA,
        "baseline_notes": {
            "mls-rar-unit": "Benchmark-defined unit-scale MLS control (g_0 = 1, not printed in Table 1; complexity is null).",
            "mls-rar-fit": "Rounded Table 1 RAR IF fit (g_0 = 1.13, complexity = 9; p. 5 of arXiv:2301.04368v2 also notes 1.127).",
        },
        "finite_grid_windows": {
            "sparc_range": [SPARC_X_MIN, SPARC_X_MAX], "wide_range": [WIDE_X_MIN, WIDE_X_MAX], "grid_steps": DEFAULT_GRID_STEPS,
            "sample_count": {"smooth": DEFAULT_GRID_STEPS + 1, "interior_cusp": DEFAULT_GRID_STEPS + 4},
            "grid_note": "4,001 base log-spaced points (4,000 steps) plus 3 cusp-augmented points x_c*(1 - 1e-7), x_c, x_c*(1 + 1e-7) around each interior cusp (4,004 total for cusped models, 4,001 for smooth; exact y(x_c) at inserted cusp).",
        },
        "esr_models": esr, "baselines": base,
        "analytical_theorems": {
            "verification_semantics": "Analytical derivations and counterexamples are explicit mathematical arguments; programmatic checks enforce internal consistency and finite-point numerical corroboration.",
            "rank2_high_x_classification": (
                "For B = |b| > 0 and B^x + a != 0, exact identity s(x) = (x/y) * [1 + c * |B^x + a|^c * (B^x ln B)/(B^x + a)] yields s_+ = +inf iff "
                "(B > 1 and c > 0) or (0 < B < 1 and a == 0 and c < 0); every other well-defined regime has s_+ = 1 "
                "(e.g. (1, 1/2, -1) has c*ln(B) = ln 2 > 0 yet y = x + 1/(1 + 2^-x) ~ x + 1, s_+ = 1). "
                "Inner-base zero cases (B^x + a == 0): "
                "(1) Identically zero inner base (B = 1, a = -1, so B^x + a == 0 for all x > 0): y(x) = x with s(x) = 1 when c > 0; "
                "y(x) = 1 + x with s(x) = x/(1 + x) (s_- = 0, s_+ = 1) when c = 0 under 0^0 = 1; undefined when c < 0. "
                "(2) Isolated inner zero (B != 1, a < 0, x_0 = ln(-a)/ln(B) > 0): differentiable with d/dx |B^x + a|^c = 0 so s(x_0) = 1 when c > 1; "
                "nondifferentiable cusp when 0 < c <= 1 (cusp for 0 < c < 1, corner for c = 1); y(x) = 1 + x with s(x) = x/(1 + x) when c = 0 under 0^0 = 1; pole/undefined when c < 0. "
                "Other edge case: B = 0 gives |a|^c + x (singular if a = 0, c < 0; 0^0 = 1)."
            ),
            "rank6_negative_derivative_interval": {
                "start": round(r6_neg_start, 12),
                "start_full": r6_neg_start,
                "end": 0.02,
                "equation": "y_6'(x) = 0 <=> 0.5 - 0.18 * x * (0.02 - x)^(-0.64) = 0 on (0, 0.02)",
            },
            "table_b1_classifications": b1_cls, "table_b1_counterexamples": ces, "global_monotonicity_proofs": mono_proofs,
        },
        "summary": {
            "total_esr_models": len(esr), "benchmark_global_physical_criteria_pass_ranks": phys, "benchmark_strict_mond_criteria_pass_ranks": mond,
            "table_b1_disproved_ranks": [c["rank"] for c in b1_cls if c["status"] == "disproved_by_counterexample"],
            "table_b1_proved_exact_ranks": [c["rank"] for c in b1_cls if c["status"] == "proved_exact"],
            "table_b1_unclassified_ranks": [c["rank"] for c in b1_cls if c["status"] == "unclassified"],
            "printed_top10_prob_sum": round(sum(m.prob for m in MODELS if m.prob is not None), 12),
            "printed_floor_models_prob_sum": round(sum(m.prob for m in MODELS if m.exact_y_zero > 0.0 and m.prob is not None), 12),
            "passing_phys_posterior_weight": sum(m.prob for m in MODELS if m.rank in phys and m.prob is not None),
        },
    }


def format_table(report: dict[str, object]) -> str:
    lines = [
        "SPARC RAR 10-Model Asymptotic-Slope & Physical-Limit Benchmark (arXiv:2301.04368v2)",
        "Analytical limits + finite-grid SPARC [0.00832, 65.4] diagnostics (4001 base log-spaced points + 3 cusp-augmented points at interior cusps)",
        "Baselines: M1 = benchmark-defined unit-scale control (g_0 = 1, not in Table 1); MF = Table 1 rounded RAR IF fit (g_0 = 1.13; p. 5 also notes 1.127)",
        "Rk | C | DL      | y(0+)   | s_-   | s_+    | y/x(inf) | Singularity    | Grid dy<0 | y<x   | Boost^ | DexM1  | DexMF  | GlobalPhys",
        "---+---+---------+---------+-------+--------+----------+----------------+-----------+-------+--------+--------+--------+-----------",
    ]
    for r in list(report["esr_models"]) + list(report["baselines"]):
        an, fg = r["analytical"], r["finite_grid_diagnostics"]
        c_str = "—" if r["complexity"] is None else str(r["complexity"])
        dl_tot = r["dl_components"]["total"]
        dl_str = "—" if dl_tot is None else f"{dl_tot:.1f}"
        rk = f"{r['rank']:2d}" if r["rank"] > 0 else ("M1" if r["rank"] == 0 else "MF")
        sing = "none" if an["singularity_x"] is None else f"{an['singularity_kind']}@{an['singularity_x']:.4g}"
        lines.append(
            f"{rk} | {c_str} | {dl_str:>7s} | {an['exact_y_zero']:7.4f} | {an['exact_s_low']:5.3f} | {str(an['exact_s_high']):>6s} | "
            f"{str(an['exact_y_over_x_inf']):>8s} | {sing:14s} | {str(fg['sparc_non_monotone_y']):9s} | "
            f"{str(fg['sparc_sub_newtonian']):5s} | {str(fg['sparc_non_monotone_boost']):6s} | "
            f"{fg['max_dex_vs_mls_unit']:6.4f} | {fg['max_dex_vs_mls_fit']:6.4f} | "
            f"{'PASS' if an['passes_benchmark_global_physical_criteria'] else 'FAIL'}"
        )
    s = report["summary"]
    mp = {p["rank"]: p for p in report["analytical_theorems"]["global_monotonicity_proofs"]}
    lines.append(
        f"\nAnalytical global monotonicity proofs: Rank 7 y' > {mp[7]['analytical_lower_bound']:.3f} "
        f"(min {mp[7]['exact_min_derivative']:.6f} @ x={mp[7]['exact_min_derivative_x']:.6f}); "
        f"Rank 10 y' > {mp[10]['analytical_lower_bound']:.3f} "
        f"(min {mp[10]['exact_min_derivative']:.6f} @ x={mp[10]['exact_min_derivative_x']:.6f})."
    )
    lines.append(
        f"Summary (benchmark-defined global physical criteria): "
        f"{len(s['benchmark_global_physical_criteria_pass_ranks'])}/10 ESR pass "
        f"(ranks {s['benchmark_global_physical_criteria_pass_ranks']}, P={s['passing_phys_posterior_weight']:.2e}); "
        f"{len(s['benchmark_strict_mond_criteria_pass_ranks'])}/10 pass strict MOND (s_-=1/2); "
        f"Table B1 analytical status: {len(s['table_b1_disproved_ranks'])}/10 disproved by counterexample, "
        f"{len(s['table_b1_proved_exact_ranks'])}/10 proved exact (ranks {s['table_b1_proved_exact_ranks']}), "
        f"{len(s['table_b1_unclassified_ranks'])}/10 unclassified."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit all 10 ESR SPARC RAR models vs MLS baseline.")
    parser.add_argument("--json", action="store_true", help="Emit strict JSON report (no NaN/Inf).")
    args = parser.parse_args(argv)
    report = run_benchmark()
    print(json.dumps(report, indent=2, allow_nan=False) if args.json else format_table(report))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
