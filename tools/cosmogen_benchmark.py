"""Unified CosmoGen 20-model equivalence, pole, and background-selection benchmark.

Covers all 20 Table 2 dark-energy density functions rho_DE(a) = A / f(a; D) from
D. Castelao & I. Tereno, arXiv:2509.15453v2 (p. 7), normalized via Eq. (6):
Omega_DE(a) / Omega_DE,0 = f(1; D) / f(a; D), with w(a) = a f'(a)/(3 f(a)) - 1
and flat-FLRW deceleration q_0 = 0.5 * (Omega_m + (1 + 3 w_0) (1 - Omega_m))
from Eq. (7) (neglecting radiation). Pure Python stdlib, -I -O safe, zero bare asserts.
"""
from __future__ import annotations

import argparse
import copy
from decimal import Decimal, InvalidOperation, Overflow, getcontext, localcontext
from fractions import Fraction
from functools import lru_cache
import json
import math
import sys
from types import MappingProxyType
from typing import Callable, NamedTuple, TypeVar

_Num = TypeVar("_Num", float, Decimal)


class ModelSpec(NamedTuple):
    rank: int
    family_id: str
    expression: str
    score_text: str
    chi2_text: str
    complexity: int
    log10_d_text: str
    h_text: str
    omega_m_text: str
    s8_text: str
    pole_regime: str
    lcdm_regime: str
    w_inf_regime: str
    f: Callable[[float, float], float]
    df: Callable[[float, float], float]


_LN = math.log
_LN10 = math.log(10.0)
_MAX_EXP_X = 709.0
_EXP_DEC_BOUND = 750.0  # covers full binary64 range [5e-324, 1.7976931348623157e308]
_MPC_M = 3.0856775814913673e22
_GYR_S = 365.25 * 86400.0 * 1e9
_H0_INV_GYR_AT_H1 = _MPC_M / (1e5 * _GYR_S)
_LN_DA_RANKS = frozenset({5, 9, 13, 14, 19})
_EXP_LIN_RANKS = frozenset({1, 4, 6, 8, 9, 10, 14, 15, 16, 19})

_META = (
    (1, "F01", "A / (D^3 a^3 - ln a)", "637.17", "627.17", 10, "-0.130", "0.754", "0.247", "0.767", "future_only_D_le_crit", "no_lcdm_limit", "non_accelerating_zero"),
    (2, "F02", "A / (D a^a - a)", "638.99", "629.99", 9, "0.088", "0.741", "0.256", "0.772", "past_and_future_D_lt_1_degen_D_eq_1", "no_lcdm_limit", "super_stiff_pos_inf"),
    (3, "F03", "A / (D a^(a^D) - a)", "640.87", "629.87", 11, "0.099", "0.744", "0.254", "0.771", "past_and_future_D_lt_1_degen_D_eq_1", "no_lcdm_limit", "super_stiff_pos_inf"),
    (4, "F04", "A / (D^2 a^2 - ln a)", "642.03", "632.03", 10, "-0.117", "0.730", "0.261", "0.770", "future_only_D_le_crit", "no_lcdm_limit", "curvature_boundary"),
    (5, "F05", "A / (D a - ln(D a))", "644.25", "634.25", 10, "-0.351", "0.737", "0.257", "0.769", "always_pole_free", "global_boundary_limit", "accelerating_finite"),
    (6, "F06", "A / (D a^D - ln a)", "645.09", "635.09", 10, "-0.184", "0.765", "0.240", "0.768", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (7, "F07", "A / (D^3 a^(a+2) - ln a)", "645.50", "633.50", 12, "-0.102", "0.734", "0.259", "0.769", "future_only_D_le_crit", "no_lcdm_limit", "super_stiff_pos_inf"),
    (8, "F08", "-A / (a - ln(a^D))", "645.65", "636.65", 9, "-0.875", "0.711", "0.274", "0.770", "future_only_D_ge_crit", "no_lcdm_limit", "accelerating_finite"),
    (9, "F09", "A / (D ln(D a) - a)", "646.91", "636.91", 10, "-0.330", "0.746", "0.251", "0.769", "future_then_past_D_ge_crit", "no_lcdm_limit", "accelerating_finite"),
    (10, "F08", "A / (D^3 a - ln a)", "647.15", "638.16", 9, "0.172", "0.730", "0.262", "0.774", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (11, "F11", "A / (a^D - ln(a^D))", "647.38", "637.38", 10, "-0.122", "0.696", "0.285", "0.775", "always_pole_free", "global_boundary_limit", "accelerating_finite"),
    (12, "F12", "A / (D^2)^a", "647.46", "641.46", 6, "-0.010", "0.720", "0.269", "0.775", "always_pole_free", "exact_interior", "big_rip_neg_inf"),
    (13, "F13", "A / (D^a ln(D a) - a)", "647.84", "635.84", 12, "-0.306", "0.763", "0.241", "0.768", "future_then_past_D_gt_1", "no_lcdm_limit", "accelerating_finite"),
    (14, "F14", "A / (D a^D - ln(D a))", "648.88", "636.88", 12, "0.259", "0.769", "0.238", "0.767", "two_sided_future_lo_past_hi", "past_only_boundary_limit", "accelerating_finite"),
    (15, "F15", "A / (D (a^D)^D - ln a)", "649.14", "637.14", 12, "-0.075", "0.736", "0.258", "0.772", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (16, "F08", "A / (D^2 a - ln a)", "649.77", "640.78", 9, "0.175", "0.692", "0.288", "0.773", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (17, "F12", "A / (D^3)^a", "649.97", "643.97", 6, "-0.006", "0.693", "0.289", "0.781", "always_pole_free", "exact_interior", "big_rip_neg_inf"),
    (18, "F18", "A / (D^2 a^a - ln a)", "650.19", "639.19", 11, "0.068", "0.683", "0.294", "0.774", "future_only_D_le_crit", "no_lcdm_limit", "super_stiff_pos_inf"),
    (19, "F19", "A / (D^3 a - ln(D a))", "650.75", "639.75", 11, "0.150", "0.696", "0.285", "0.772", "future_only_D_le_crit", "past_only_boundary_limit", "accelerating_finite"),
    (20, "F02", "-A / (D (D^2 a - a^a))", "657.09", "644.09", 13, "0.053", "0.690", "0.290", "0.776", "past_and_future_D_gt_1_degen_D_eq_1", "no_lcdm_limit", "super_stiff_pos_inf"),
)
_FUNCS: dict[int, tuple[Callable[[float, float], float], Callable[[float, float], float]]] = {
    1: (lambda a, D: D**3 * a**3 - _LN(a), lambda a, D: 3.0 * D**3 * a**2 - 1.0 / a),
    2: (lambda a, D: D * a**a - a, lambda a, D: D * a**a * (1.0 + _LN(a)) - 1.0),
    3: (lambda a, D: D * a**(a**D) - a, lambda a, D: D * a**(a**D) * a**(D - 1.0) * (1.0 + D * _LN(a)) - 1.0),
    4: (lambda a, D: D**2 * a**2 - _LN(a), lambda a, D: 2.0 * D**2 * a - 1.0 / a),
    5: (lambda a, D: D * a - (_LN(D) + _LN(a)), lambda a, D: D - 1.0 / a),
    6: (lambda a, D: D * a**D - _LN(a), lambda a, D: D**2 * a**(D - 1.0) - 1.0 / a),
    7: (lambda a, D: D**3 * a**(a + 2.0) - _LN(a), lambda a, D: D**3 * a**(a + 2.0) * (_LN(a) + (a + 2.0) / a) - 1.0 / a),
    8: (lambda a, D: -(a - D * _LN(a)), lambda a, D: -(1.0 - D / a)),
    9: (lambda a, D: D * (_LN(D) + _LN(a)) - a, lambda a, D: D / a - 1.0),
    10: (lambda a, D: D**3 * a - _LN(a), lambda a, D: D**3 - 1.0 / a),
    11: (lambda a, D: a**D - D * _LN(a), lambda a, D: D * a**(D - 1.0) - D / a),
    12: (lambda a, D: (D**2)**a, lambda a, D: (D**2)**a * 2.0 * _LN(D)),
    13: (lambda a, D: (D**a) * (_LN(D) + _LN(a)) - a, lambda a, D: (D**a) * (_LN(D) * (_LN(D) + _LN(a)) + 1.0 / a) - 1.0),
    14: (lambda a, D: D * a**D - (_LN(D) + _LN(a)), lambda a, D: D**2 * a**(D - 1.0) - 1.0 / a),
    15: (lambda a, D: D * a**(D**2) - _LN(a), lambda a, D: D**3 * a**(D**2 - 1.0) - 1.0 / a),
    16: (lambda a, D: D**2 * a - _LN(a), lambda a, D: D**2 - 1.0 / a),
    17: (lambda a, D: (D**3)**a, lambda a, D: (D**3)**a * 3.0 * _LN(D)),
    18: (lambda a, D: D**2 * a**a - _LN(a), lambda a, D: D**2 * a**a * (1.0 + _LN(a)) - 1.0 / a),
    19: (lambda a, D: D**3 * a - (_LN(D) + _LN(a)), lambda a, D: D**3 - 1.0 / a),
    20: (lambda a, D: -D * (D**2 * a - a**a), lambda a, D: -D * (D**2 - a**a * (1.0 + _LN(a)))),
}
TABLE_2: tuple[ModelSpec, ...] = tuple(ModelSpec(*row, *_FUNCS[row[0]]) for row in _META)
BY_RANK: dict[int, ModelSpec] = {m.rank: m for m in TABLE_2}
EXACT_LCDM_GAP_RANKS: frozenset[int] = frozenset({1, 2, 3, 4, 5, 8, 10, 11, 12, 14, 16, 17, 19, 20})


def _bisect(fn: Callable[[_Num], _Num], lo: _Num, hi: _Num, steps: int = 96, *, check_sign: bool = True) -> _Num:
    """Generic bisection supporting both binary64 float and arbitrary-precision Decimal."""
    flo, fhi = fn(lo), fn(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if check_sign and (flo < 0) == (fhi < 0):
        raise ValueError("bisection bracket does not change sign")
    for _ in range(steps):
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        fmid = fn(mid)
        if fmid == 0:
            return mid
        if (flo < 0) == (fmid < 0):
            lo, flo = mid, fmid
        else:
            hi = mid
    return (lo + hi) / 2


def _golden_min(fn: Callable[[float], float], lo: float, hi: float, steps: int = 45) -> tuple[float, float]:
    phi = 0.5 * (math.sqrt(5.0) - 1.0)
    c, d = hi - phi * (hi - lo), lo + phi * (hi - lo)
    fc, fd = fn(c), fn(d)
    for _ in range(steps):
        if fc < fd:
            hi, d, fd = d, c, fc
            c = hi - phi * (hi - lo)
            fc = fn(c)
        else:
            lo, c, fc = c, d, fd
            d = lo + phi * (hi - lo)
            fd = fn(d)
    x = 0.5 * (lo + hi)
    return x, fn(x)


def get_model(rank: int) -> ModelSpec:
    if type(rank) is not int or rank not in BY_RANK:
        raise ValueError(f"rank must be an integer in 1..20, got {rank!r}")
    return BY_RANK[rank]


def _finite(val: float, name: str) -> float:
    if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(val):
        raise ValueError(f"{name} must be a finite number")
    return float(val)


def _pos(val: float, name: str) -> float:
    v = _finite(val, name)
    if v <= 0.0:
        raise ValueError(f"{name} must be a positive finite number")
    return v


def q0_flat_flrw(w0: float, omega_m: float) -> float:
    """Flat-FLRW present-day deceleration parameter q_0 from Eq. (7), neglecting radiation."""
    w0_f, om_f = _finite(w0, "w0"), _finite(omega_m, "omega_m")
    if not (0.0 < om_f < 1.0):
        raise ValueError("omega_m must lie strictly in (0, 1)")
    q = 0.5 + (1.5 * (1.0 - om_f)) * w0_f
    if not math.isfinite(q):
        raise OverflowError(f"overflow evaluating q0_flat_flrw(w0={w0_f}, omega_m={om_f})")
    return q


def _is_degenerate_norm(rank: int, D: float) -> bool:
    """True only at exact mathematical normalization zeros f(1; D) = 0 on D > 0."""
    if rank in (2, 3, 20):
        return D == 1.0
    if rank in (9, 13) and abs(D - 1.7632228343518968) <= 1e-12:
        with localcontext() as ctx:
            ctx.prec = 70
            d_dec = Decimal.from_float(D)
            return (d_dec * d_dec.ln() - Decimal(1)) == 0
    return False


# --- High-precision Decimal primitives & family evaluator ---

def _dyadic_pow_params(exp: Decimal) -> tuple[int, int] | None:
    if abs(exp) <= Decimal(1000):
        for shifts in (0, 1, 2, 3):
            scaled = exp * (1 << shifts)
            if abs(scaled) <= Decimal(1000) and scaled == scaled.to_integral_value():
                return shifts, int(scaled)
    return None


def _dec_pow(base: Decimal, exp: Decimal, ln_base: Decimal | None = None) -> Decimal:
    dy = _dyadic_pow_params(exp)
    if dy is not None:
        shifts, k = dy
        root = base
        for _ in range(shifts):
            root = root.sqrt()
        return root ** k
    return (exp * (base.ln() if ln_base is None else ln_base)).exp()


def _frac_to_dec(fr: Fraction) -> Decimal:
    return Decimal(fr.numerator) / Decimal(fr.denominator)


def _dec_eval_prec(rank: int, a: float, D: float) -> int:
    return max(90, int(max(0.0, -math.log10(max(a, 1e-323)))) + 60) if rank in (2, 3, 20) else 70


def _dec_series(u: Decimal, *, log1p: bool) -> Decimal:
    """Taylor series for expm1(u) (|u|<=1e-4) or log1p(u) (0<u<=1e-4) in active Decimal context."""
    tol = Decimal(1).scaleb(-max(95, getcontext().prec + 10))
    if not log1p:
        total = term = u
        for n in range(2, 200):
            term = term * u / Decimal(n)
            total += term
            if abs(term) <= abs(total) * tol:
                break
        return total
    total, term = Decimal(0), u
    for n in range(1, 200):
        add = term / Decimal(n)
        total = total + add if (n & 1) else total - add
        if abs(add) <= tol * u:
            break
        term *= u
    return total


def _dec_expm1(u: Decimal) -> Decimal:
    if u == 0:
        return Decimal(0)
    if u < Decimal(-(getcontext().prec * 3 + 50)):
        return Decimal(-1)
    return _dec_series(u, log1p=False) if abs(u) <= Decimal("1e-4") else (u.exp() - Decimal(1))


def _dec_log1p(delta: Decimal) -> Decimal:
    return _dec_series(delta, log1p=True) if delta <= Decimal("1e-4") else (Decimal(1) + delta).ln()


def _dec_tower_pow(a_dec: Decimal, exp_dec: Decimal, ln_a: Decimal) -> tuple[Decimal, Decimal | None]:
    if _dyadic_pow_params(exp_dec) is not None:
        return _dec_pow(a_dec, exp_dec, ln_a), None
    u = exp_dec * ln_a
    if abs(u) <= Decimal("1e-4"):
        em1 = _dec_expm1(u)
        return Decimal(1) + em1, em1
    return u.exp(), None


def _eval_f_df_dec(rank: int, a_dec: Decimal, d_dec: Decimal) -> tuple[Decimal, Decimal]:
    """Evaluate (f(a; D), f'(a; D)) in the active Decimal context."""
    one, two, three = Decimal(1), Decimal(2), Decimal(3)
    ln_a, ln_d = a_dec.ln(), d_dec.ln()
    if rank in _LN_DA_RANKS:
        da = d_dec * a_dec
        ln_da = Decimal(0) if da == one else (da.ln() if Decimal("0.5") <= da <= two else ln_d + ln_a)
    if rank in (12, 17):
        m_dec = two if rank == 12 else three
        p = _dec_pow(d_dec, m_dec * a_dec, ln_d)
        return p, p * m_dec * ln_d
    if rank in (2, 3, 20):
        if a_dec == one:
            diff = _frac_to_dec((Fraction(1) - Fraction(d_dec) ** 2) if rank == 20 else (Fraction(d_dec) - 1))
            val = d_dec * diff if rank == 20 else diff
            return val, val
        exp_dec = _dec_pow(a_dec, d_dec, ln_a) if rank == 3 else a_dec
        pw, em1 = _dec_tower_pow(a_dec, exp_dec, ln_a)
        dpw = pw * (exp_dec / a_dec) * (one + d_dec * ln_a) if rank == 3 else pw * (one + ln_a)
        if rank == 20:
            d2 = d_dec * d_dec
            fv = (
                d_dec * (em1 + _frac_to_dec(Fraction(1) - (Fraction(d_dec) ** 2) * Fraction(a_dec)))
                if em1 is not None
                else -d_dec * (d2 * a_dec - pw)
            )
            return fv, -d_dec * (d2 - dpw)
        fv = d_dec * em1 + _frac_to_dec(Fraction(d_dec) - Fraction(a_dec)) if em1 is not None else d_dec * pw - a_dec
        return fv, d_dec * dpw - one
    if rank == 7:
        d3, p = d_dec ** 3, _dec_pow(a_dec, a_dec + two, ln_a)
        return d3 * p - ln_a, d3 * p * (ln_a + (a_dec + two) / a_dec) - one / a_dec
    if rank == 8:
        return -(a_dec - d_dec * ln_a), -(one - d_dec / a_dec)
    if rank == 9:
        return d_dec * ln_da - a_dec, d_dec / a_dec - one
    if rank == 11:
        ad = _dec_pow(a_dec, d_dec, ln_a)
        return ad - d_dec * ln_a, d_dec * (ad - one) / a_dec
    if rank == 13:
        da = _dec_pow(d_dec, a_dec, ln_d)
        return da * ln_da - a_dec, da * (ln_d * ln_da + one / a_dec) - one
    if rank == 18:
        d2, aa = d_dec * d_dec, _dec_pow(a_dec, a_dec, ln_a)
        return d2 * aa - ln_a, d2 * aa * (one + ln_a) - one / a_dec
    log_term = ln_da if rank in _LN_DA_RANKS else ln_a
    if rank in (1, 4, 5, 10, 16, 19):
        k_dec = d_dec if rank == 5 else (d_dec * d_dec if rank in (4, 16) else d_dec ** 3)
        p_dec = three if rank == 1 else (two if rank == 4 else one)
        ap = a_dec ** int(p_dec)
    elif rank in (6, 14, 15):
        k_dec, p_dec = d_dec, (d_dec * d_dec if rank == 15 else d_dec)
        ap = _dec_pow(a_dec, p_dec, ln_a)
    else:
        raise ValueError(f"unsupported rank={rank}")
    return k_dec * ap - log_term, (k_dec * p_dec) * ap / a_dec - one / a_dec


# --- Overflow-safe asymptotic & cancellation guards for rho_norm and w_of_a ---

def _unsafe_da_product(rank: int, a: float, D: float) -> bool:
    if rank not in _LN_DA_RANKS:
        return False
    da = D * a
    return not math.isfinite(da) or da < 1e-300 or da > 1e300


def _near_cancellation(rank: int, a: float, D: float, fa: float) -> bool:
    if rank in (12, 17) or not math.isfinite(fa):
        return False
    if rank in _LN_DA_RANKS and abs(D * a - 1.0) < 1e-6:
        return True
    if rank in (2, 3, 9, 13):
        scale = a
    elif rank == 20:
        scale = D * (D * (D * a))
    elif rank in (8, 11):
        scale = abs(D * _LN(a))
    else:
        scale = abs((_LN(D) + _LN(a)) if rank in (5, 14, 19) else _LN(a))
    return scale > 0.0 and math.isfinite(scale) and abs(fa) <= 1e-8 * scale


def _w_of_a_asymptotic(rank: int, a: float, D: float) -> float | None:
    """Overflow-safe asymptotic w(a) = a f'(a) / (3 f(a)) - 1 when one term dominates by > e^100."""
    ln_a, ln_d = _LN(a), _LN(D)
    if rank in _LN_DA_RANKS and abs(ln_d + ln_a) < 1e-3:
        return None
    w: float | None = None
    if rank in (1, 4, 5, 6, 10, 14, 15, 16, 19):
        log_t = ln_d + ln_a if rank in _LN_DA_RANKS else ln_a
        fixed_p = {1: (3.0 * (ln_d + ln_a), 0.0), 4: (2.0 * (ln_d + ln_a), -1.0 / 3.0),
                   5: (ln_d + ln_a, -2.0 / 3.0), 10: (3.0 * ln_d + ln_a, -2.0 / 3.0),
                   16: (2.0 * ln_d + ln_a, -2.0 / 3.0), 19: (3.0 * ln_d + ln_a, -2.0 / 3.0)}
        if rank in fixed_p:
            dom, w_cand = fixed_p[rank]
        elif rank in (6, 14):
            dom, w_cand = ln_d + D * ln_a, D / 3.0 - 1.0
        else:
            p3 = D * (D / 3.0)
            dom, w_cand = (ln_d + (p3 * ln_a) * 3.0, p3 - 1.0) if math.isfinite(p3) else (float("-inf"), float("nan"))
        if dom - _LN(max(1.0, abs(log_t))) > 100.0:
            w = w_cand
    elif rank in (2, 20):
        u = (ln_d + (a - 1.0) * ln_a) if rank == 2 else ((a - 1.0) * ln_a - 2.0 * ln_d)
        if u > 100.0:
            w = (a / 3.0) * (1.0 + ln_a) - 1.0
        elif u < -100.0 and u + _LN(max(1.0, a * abs(1.0 + ln_a))) < -100.0:
            w = -2.0 / 3.0
    elif rank == 3:
        d_lna = D * ln_a
        if d_lna <= _MAX_EXP_X:
            ad = math.exp(d_lna)
            u = ln_d + (ad - 1.0) * ln_a
            if u > 100.0:
                if d_lna > 500.0:
                    with localcontext() as ctx:
                        ctx.prec = 70
                        dlna_dec = Decimal.from_float(D) * Decimal.from_float(a).ln()
                        w = float(dlna_dec.exp() * (Decimal(1) + dlna_dec) / Decimal(3) - Decimal(1))
                else:
                    w = (ad / 3.0) * (1.0 + d_lna) - 1.0
            elif u < -100.0 and u + _LN(max(1.0, ad * abs(1.0 + d_lna))) < -100.0:
                w = -2.0 / 3.0
    elif rank in (7, 18):
        c_d, c_a = (3.0, 2.0) if rank == 7 else (2.0, 0.0)
        if c_d * ln_d + (a + c_a) * ln_a - _LN(max(1.0, abs(ln_a))) > 100.0:
            w = (a / 3.0) * (1.0 + ln_a) + (c_a / 3.0 - 1.0)
    elif rank == 11:
        d_lna = D * ln_a
        if ln_a > 0.0 and (not math.isfinite(d_lna) or d_lna - _LN(max(1.0, d_lna)) > 100.0):
            w = D / 3.0 - 1.0
        elif d_lna < -100.0:
            w = 1.0 / (3.0 * ln_a) - 1.0
    elif rank == 13:
        ln_da = ln_d + ln_a
        if ln_da != 0.0 and a * ln_d + _LN(abs(ln_da)) - ln_a > 100.0:
            w = (a / 3.0) * ln_d + 1.0 / (3.0 * ln_da) - 1.0
    return w if (w is not None and math.isfinite(w)) else None


def _rho_norm_underflow(rank: int, a: float, D: float) -> float | None:
    """Return signed 0.0 when |f(1; D) / f(a; D)| is guaranteed < exp(-800) (exact binary64 underflow)."""
    if a <= 1.0:
        return None
    ln_a, ln_d = _LN(a), _LN(D)
    if rank in (2, 20):
        a_lna = a * ln_a
        ln_f1_hi = max(0.0, ln_d if rank == 2 else 2.0 * ln_d) + 1.0
        dom = (ln_d + (a - 1.0) * ln_a) if rank == 2 else ((a - 1.0) * ln_a - 2.0 * ln_d)
        gap = (ln_d + a_lna - ln_f1_hi) if rank == 2 else (a_lna - ln_f1_hi)
        if dom > 100.0 and gap > 800.0:
            return math.copysign(0.0, (D - 1.0) if rank == 2 else (1.0 - D))
    elif rank == 3:
        d_lna = D * ln_a
        ad_lna = float("inf") if d_lna > _MAX_EXP_X else math.exp(d_lna) * ln_a
        if ln_d + ad_lna - ln_a > 100.0 and ln_d + ad_lna - (max(0.0, ln_d) + 1.0) > 800.0:
            return math.copysign(0.0, D - 1.0)
    elif rank == 11 and D * ln_a > 800.0:
        return 0.0
    elif rank == 13 and D > 1.0 and ln_d + ln_a > 0.0:
        a_lnd, ln_da = a * ln_d, ln_d + ln_a
        ln_f1_hi = ln_d + _LN(max(1.0, ln_d)) + 1.0
        if a_lnd + _LN(ln_da) - ln_a > 100.0 and a_lnd + _LN(ln_da) - ln_f1_hi > 800.0:
            return math.copysign(0.0, 1.0 if Decimal.from_float(D) > _exact_critical_decimals()["rank9_13_d_past_crit"] else -1.0)
    elif rank in (6, 7, 14, 15, 18):
        p_lna = {6: D * ln_a, 7: (a + 2.0) * ln_a, 14: ln_d + D * ln_a, 15: D * (D * ln_a), 18: a * ln_a}[rank]
        if rank == 14:
            dom, ln_f1_hi = p_lna - _LN(max(1.0, abs(ln_d + ln_a))), max(ln_d, _LN(max(1.0, abs(ln_d)))) + 1.0
        else:
            c_d = 3.0 if rank == 7 else (2.0 if rank == 18 else 1.0)
            dom, ln_f1_hi = c_d * ln_d + p_lna - _LN(max(1.0, ln_a)), 0.0
        if dom > 100.0 and p_lna - ln_f1_hi > 800.0:
            return 0.0
    return None


def _safe_eval(fn: Callable[[float, float], float], a: float, D: float) -> tuple[float, bool]:
    try:
        v = fn(a, D)
        return v, not math.isfinite(v)
    except OverflowError:
        return float("nan"), True


def _eval_rank14_da_eq_1(D: float, mode: str) -> float:
    if (D - 1.0) * _LN(D) > (710.0 if mode == "rho" else 715.0):
        raise OverflowError(f"overflow evaluating {mode} at rank=14, D={D}")
    with localcontext() as ctx:
        ctx.prec = 70
        d_dec = Decimal.from_float(D)
        ln_d = d_dec.ln()
        pow_dec = ((d_dec - Decimal(1)) * ln_d).exp()
        res_f = float((d_dec - ln_d) * pow_dec if mode == "rho" else (d_dec - pow_dec) / Decimal(3) - Decimal(1))
        if not math.isfinite(res_f):
            raise OverflowError(f"overflow evaluating {mode} at rank=14, D={D}")
        return res_f


def _eval_dec_ratio(rank: int, a: float, D: float, mode: str) -> float | None:
    with localcontext() as ctx:
        ctx.prec = _dec_eval_prec(rank, a, D)
        a_dec, d_dec = Decimal.from_float(a), Decimal.from_float(D)
        fa_dec, df_dec = _eval_f_df_dec(rank, a_dec, d_dec)
        if fa_dec == 0:
            raise ZeroDivisionError(f"denominator pole at rank={rank}, a={a}, D={D}")
        if mode == "rho":
            f1_dec, _ = _eval_f_df_dec(rank, Decimal(1), d_dec)
            res_f = float(f1_dec / fa_dec)
            if not math.isfinite(res_f):
                raise OverflowError(f"overflow evaluating rho_norm at rank={rank}, a={a}, D={D}")
            return res_f
        res_f = float(a_dec * df_dec / (Decimal(3) * fa_dec) - Decimal(1))
        return res_f if math.isfinite(res_f) else None


def rho_norm(rank: int, a: float, D: float) -> float:
    m, a, D = get_model(rank), _pos(a, "a"), _pos(D, "D")
    if rank in (12, 17):
        if a == 1.0 or D == 1.0:
            return 1.0
        exp_m = 2.0 if rank == 12 else 3.0
        exp_arg = (1.0 - a) * (exp_m * _LN(D)) if a > 1e300 else exp_m * (1.0 - a) * _LN(D)
        # The log of the largest float rounds to the same value as log(2^1024).
        # Resolve only that narrow neighborhood from the original inputs.
        if abs(exp_arg - math.log(sys.float_info.max)) < 1e-11:
            with localcontext() as ctx:
                ctx.prec = 80
                exponent = int(exp_m) * (1 - Decimal.from_float(a))
                res = float(ctx.power(Decimal.from_float(D), exponent))
            if math.isfinite(res):
                return res
            raise OverflowError(f"overflow evaluating rho_norm at rank={rank}, a={a}, D={D}")
        if exp_arg > 709.782712893384 or not math.isfinite(res := math.exp(exp_arg)):
            raise OverflowError(f"overflow evaluating rho_norm at rank={rank}, a={a}, D={D}")
        return res
    if _is_degenerate_norm(rank, D):
        raise ValueError(f"degenerate normalization f(1; D) = 0 at rank={rank}, D={D}")
    if a == 1.0:
        return 1.0
    if rank == 14 and abs(D * a - 1.0) < 1e-12 and Fraction(D) * Fraction(a) == 1:
        return _eval_rank14_da_eq_1(D, "rho")
    f1, ov1 = _safe_eval(m.f, 1.0, D)
    fa, ova = _safe_eval(m.f, a, D)
    f_ov = ov1 or ova
    if f_ov:
        r_under = _rho_norm_underflow(rank, a, D)
        if r_under is not None:
            return r_under
    if not f_ov and (fa == 0.0 or _near_cancellation(rank, a, D, fa)) and _is_exact_endpoint_zero(rank, a, D):
        raise ZeroDivisionError(f"denominator pole at rank={rank}, a={a}, D={D}")
    if (
        f_ov or abs(f1) > 1e200 or abs(f1) < 1e-200 or abs(fa) > 1e200 or abs(fa) < 1e-200
        or _unsafe_da_product(rank, a, D) or _near_cancellation(rank, 1.0, D, f1) or _near_cancellation(rank, a, D, fa)
    ):
        try:
            res_d = _eval_dec_ratio(rank, a, D, "rho")
            if res_d is not None:
                return res_d
        except (Overflow, InvalidOperation):
            r_under = _rho_norm_underflow(rank, a, D)
            if r_under is not None:
                return r_under
            if f_ov:
                raise OverflowError(f"overflow evaluating rho_norm at rank={rank}, a={a}, D={D}") from None
    if fa == 0.0:
        raise ZeroDivisionError(f"denominator pole at rank={rank}, a={a}, D={D}")
    res = f1 / fa
    if not math.isfinite(res):
        raise OverflowError(f"overflow evaluating rho_norm at rank={rank}, a={a}, D={D}")
    return res


def _w_of_a_fallback(rank: int, a: float, D: float) -> float:
    w_asym = _w_of_a_asymptotic(rank, a, D)
    if w_asym is not None:
        return w_asym
    try:
        res_f = _eval_dec_ratio(rank, a, D, "w")
        if res_f is not None:
            return res_f
    except (Overflow, InvalidOperation):
        pass
    raise OverflowError(f"overflow evaluating w(a) at rank={rank}, a={a}, D={D}")


def w_of_a(rank: int, a: float, D: float) -> float:
    m, a, D = get_model(rank), _pos(a, "a"), _pos(D, "D")
    if rank in (12, 17):
        if D == 1.0:
            return -1.0
        res = a * (((2.0 if rank == 12 else 3.0) / 3.0) * _LN(D)) - 1.0
        if not math.isfinite(res):
            raise OverflowError(f"overflow evaluating w(a) at rank={rank}, a={a}, D={D}")
        return res
    if _is_degenerate_norm(rank, D):
        raise ValueError(f"degenerate normalization f(1; D) = 0 at rank={rank}, D={D}")
    if rank == 14 and abs(D * a - 1.0) < 1e-12 and Fraction(D) * Fraction(a) == 1:
        return _eval_rank14_da_eq_1(D, "w")
    fa, ovf = _safe_eval(m.f, a, D)
    dfa, ovdf = _safe_eval(m.df, a, D)
    if ovf or ovdf:
        return _w_of_a_fallback(rank, a, D)
    if a != 1.0 and (fa == 0.0 or _near_cancellation(rank, a, D, fa)) and _is_exact_endpoint_zero(rank, a, D):
        raise ZeroDivisionError(f"denominator pole at rank={rank}, a={a}, D={D}")
    if (
        abs(fa) > 1e200 or abs(fa) < 1e-200 or abs(dfa) > 1e200
        or _unsafe_da_product(rank, a, D) or _near_cancellation(rank, a, D, fa)
    ):
        try:
            res_f = _eval_dec_ratio(rank, a, D, "w")
            if res_f is not None:
                return res_f
            raise OverflowError(f"overflow evaluating w(a) at rank={rank}, a={a}, D={D}")
        except (Overflow, InvalidOperation):
            pass
    if fa == 0.0:
        if a == 1.0:
            raise OverflowError(f"float64 underflow in nonzero denominator f(1; D) at rank={rank}, D={D}")
        raise ZeroDivisionError(f"denominator pole at rank={rank}, a={a}, D={D}")
    res = (dfa / fa) * (a / 3.0) - 1.0
    return res if math.isfinite(res) else _w_of_a_fallback(rank, a, D)


def big_rip_time_gyr(
    rank: int, D: float | None = None, h: float | None = None, omega_m: float | None = None,
) -> float | None:
    """Deterministic flat-FLRW (radiation-free) Big Rip time t_rip - t_0 in Gyr for ranks 12 & 17."""
    m = get_model(rank)
    if rank not in (12, 17):
        return None
    D_val = _pos(10.0 ** float(m.log10_d_text) if D is None else D, "D")
    if D_val >= 1.0:
        return None
    h_val = _pos(float(m.h_text) if h is None else h, "h")
    om_val = _pos(float(m.omega_m_text) if omega_m is None else omega_m, "omega_m")
    if om_val >= 1.0:
        raise ValueError("omega_m must lie in (0, 1)")
    ode_val = 1.0 - om_val
    beta = (-2.0 if rank == 12 else -3.0) * _LN(D_val)
    s_max = _LN(1.0 + 120.0 / beta)
    n_steps = 4000
    ds = s_max / n_steps
    integrand = lambda s: 1.0 / math.sqrt(om_val * math.exp(-3.0 * s) + ode_val * math.exp(beta * math.expm1(s)))
    total = integrand(0.0) + integrand(s_max)
    for i in range(1, n_steps):
        total += (4.0 if (i & 1) else 2.0) * integrand(i * ds)
    return ((total * ds / 3.0) * _H0_INV_GYR_AT_H1) / h_val


def check_table2_scores() -> list[dict[str, object]]:
    return [
        {
            "rank": m.rank, "score": m.score_text, "chi2_min": m.chi2_text, "complexity": m.complexity,
            "delta": float(Fraction(m.score_text) - (Fraction(m.chi2_text) + m.complexity)),
            "status": "unresolved_printed_inconsistency",
        }
        for m in TABLE_2
        if Fraction(m.score_text) != Fraction(m.chi2_text) + m.complexity
    ]


# --- Exact critical thresholds & unified high-precision analytic pole solvers ---

@lru_cache(maxsize=1)
def _exact_critical_decimals() -> MappingProxyType[str, Decimal]:
    """Exact 70-digit Decimal critical thresholds and stationary points for all threshold models."""
    with localcontext() as ctx:
        ctx.prec = 70
        one, two, three, half = Decimal(1), Decimal(2), Decimal(3), Decimal("0.5")
        e = one.exp()
        a7 = _bisect(lambda a: one / a.ln() - (a * a.ln() + a + two), Decimal("1.01"), two, 250, check_sign=False)
        x7_star = a7.ln()
        a18 = _bisect(lambda a: one / a.ln() - a * (one + a.ln()), Decimal("1.01"), three, 250, check_sign=False)
        x18_star = a18.ln()
        e_inv_sqrt, e_inv_cbrt = e ** (-half), e ** (-one / three)
        return MappingProxyType({
            "a7": a7, "x7_star": x7_star, "a18": a18, "x18_star": x18_star,
            "rank1_d_crit": (three * e) ** (-one / three),
            "rank4_d_crit": (two * e) ** (-half),
            "rank6_d_crit": e_inv_sqrt,
            "rank7_d_crit": (x7_star / (a7 ** (a7 + two))) ** (one / three),
            "rank8_d_crit": e,
            "rank9_d_fut_crit": e ** half,
            "rank9_13_d_past_crit": _bisect(lambda d: d * d.ln() - one, Decimal("1.5"), two, 250, check_sign=False),
            "rank10_d_crit": e_inv_cbrt,
            "rank14_d_fut_crit": _bisect(lambda d: one + (two - d) * d.ln(), Decimal("0.1"), one, 250, check_sign=False),
            "rank14_d_past_crit": _bisect(lambda d: one + (two - d) * d.ln(), one, Decimal("10.0"), 250, check_sign=False),
            "rank15_d_crit": e_inv_cbrt,
            "rank16_d_crit": e_inv_sqrt,
            "rank18_d_crit": (x18_star / (a18 ** a18)).sqrt(),
            "rank19_d_crit": e_inv_sqrt,
        })


@lru_cache(maxsize=1)
def _cached_exact_thresholds() -> dict[str, float]:
    c_star = _bisect(lambda c: _LN(c * (2.0 * c - 1.0) / (c - 1.0)) - 1.0 / (c - 1.0), 1.1, 3.0)
    d1 = (c_star - 1.0) / (3.0 * c_star)
    c = _exact_critical_decimals()
    return {
        "c_star": c_star, "delta_1": d1,
        "rank1_d_crit": float(c["rank1_d_crit"]), "rank1_minimax_gap": 3.0 * d1,
        "rank4_d_crit": float(c["rank4_d_crit"]), "rank4_minimax_gap": 2.0 * d1,
        "rank8_d_crit": float(c["rank8_d_crit"]), "rank10_d_crit": float(c["rank10_d_crit"]),
        "rank16_d_crit": float(c["rank16_d_crit"]), "rank8_10_16_minimax_gap": d1,
        "rank6_d_crit": float(c["rank6_d_crit"]), "rank15_d_crit": float(c["rank15_d_crit"]),
        "rank19_d_crit": float(c["rank19_d_crit"]), "rank7_d_crit": float(c["rank7_d_crit"]),
        "rank18_d_crit": float(c["rank18_d_crit"]), "rank9_d_fut_crit": float(c["rank9_d_fut_crit"]),
        "rank9_13_d_past_crit": float(c["rank9_13_d_past_crit"]),
        "rank14_d_fut_crit": float(c["rank14_d_fut_crit"]), "rank14_d_past_crit": float(c["rank14_d_past_crit"]),
    }


def exact_thresholds() -> dict[str, float]:
    return copy.deepcopy(_cached_exact_thresholds())


class _PoleItem(NamedTuple):
    l10: float
    x: float
    x_dec: Decimal | None = None
    y_dec: Decimal | None = None  # y = ln(D * a) > 0 for Ranks 9, 13, 14, 19
    a_ov: float | None = None


def _is_exact_endpoint_zero(rank: int, a: float, D: float) -> bool:
    """Exact zero test for f(a; D) = 0 at explicit window endpoints (zero fuzzy tolerance)."""
    if rank in (5, 11, 12, 17):
        return False
    if a == 1.0:
        return (D == 1.0) if rank in (2, 3, 20) else (_is_degenerate_norm(rank, D) if rank in (9, 13) else False)
    if rank in (1, 4, 6, 7, 8, 10, 15, 16, 18) and a <= 1.0:
        return False
    if rank in (9, 13, 14, 19) and Fraction(D) * Fraction(a) <= 1:
        return False
    if rank in (2, 20) and a > 1.0 and a.is_integer() and a <= 1000.0:
        ai = int(a)
        a_pow, d_frac = Fraction(ai) ** (ai - 1), Fraction(D)
        return (d_frac * a_pow == 1) if rank == 2 else (a_pow == d_frac * d_frac)
    try:
        with localcontext() as ctx:
            ctx.prec = _dec_eval_prec(rank, a, D)
            return _eval_f_df_dec(rank, Decimal.from_float(a), Decimal.from_float(D))[0] == 0
    except (Overflow, InvalidOperation):
        return False


def _item_branch(item: _PoleItem) -> str:
    v = item.x_dec if item.x_dec is not None else item.x
    return "present" if v == 0 else ("past" if v < 0 else "future")


def _to_linear_coord(item: _PoleItem, branch: str, a_lo: float | None, a_hi: float | None) -> tuple[float | None, str]:
    """Convert root to strictly distinguishable finite binary64 a (never emitting boundary-rounded 0 or 1)."""
    if branch == "present":
        return 1.0, "ok"
    _, x, x_dec, _, a_ov = item
    if a_ov is not None:
        val = a_ov
    elif x_dec is not None:
        if x_dec > Decimal(710):
            val = float("inf")
        elif x_dec < Decimal(-_EXP_DEC_BOUND):
            val = 0.0
        else:
            with localcontext() as ctx:
                ctx.prec = 80
                val = float(x_dec.exp())
    elif math.isfinite(x) and -_EXP_DEC_BOUND <= x <= 710.0:
        try:
            val = math.exp(x)
        except OverflowError:
            val = float("inf")
    else:
        val = float("inf") if x > 0.0 else 0.0
    if branch == "future":
        if not math.isfinite(val):
            return None, "overflow"
        if val <= 1.0:
            return None, "boundary"
    elif not math.isfinite(val) or val <= 0.0 or val >= 1.0:
        return None, "boundary"
    val = a_lo if (a_lo is not None and val < a_lo) else val
    return (a_hi if (a_hi is not None and val > a_hi) else val), "ok"


def _pack_poles(
    past_items: list[_PoleItem], present_items: list[_PoleItem],
    future_items: list[_PoleItem], double_items: list[_PoleItem],
    method: str, a_lo: float | None = None, a_hi: float | None = None,
) -> dict[str, object]:
    tol = 0.0 if method == "analytic" else 1e-10

    def _dedup(items: list[_PoleItem]) -> list[_PoleItem]:
        out: list[_PoleItem] = []
        for it in sorted(items, key=lambda t: (t.l10, t.a_ov is None)):
            if not out or abs(it.l10 - out[-1].l10) > tol:
                out.append(it)
            elif out[-1].a_ov is None and it.a_ov is not None:
                out[-1] = it
        return out

    p_it, pr_it, f_it, d_it = _dedup(past_items), _dedup(present_items), _dedup(future_items), _dedup(double_items)
    lo_l10 = None if a_lo is None else math.log10(a_lo)
    hi_l10 = None if a_hi is None else math.log10(a_hi)

    def _collect(items: list[_PoleItem], branch: str | None) -> tuple[list[float], int, int]:
        vals, bnd, ovf = [], 0, 0
        for it in items:
            v, st = _to_linear_coord(it, _item_branch(it) if branch is None else branch, a_lo, a_hi)
            if v is not None:
                vals.append(v)
            elif st == "boundary":
                bnd += 1
            else:
                ovf += 1
        return vals, bnd, ovf

    def _clamp_l10(val: float) -> float:
        if lo_l10 is not None and val < lo_l10:
            val = lo_l10
        return hi_l10 if (hi_l10 is not None and val > hi_l10) else val

    p_vals, p_bnd, _ = _collect(p_it, "past")
    pr_vals, _, _ = _collect(pr_it, "present")
    f_vals, f_bnd, f_ovf = _collect(f_it, "future")
    d_vals, _, _ = _collect(d_it, None)
    return {
        "past": p_vals, "present": pr_vals, "future": f_vals,
        "past_log10": [_clamp_l10(it.l10) for it in p_it],
        "future_log10": [_clamp_l10(it.l10) for it in f_it],
        "past_count": len(p_it), "future_count": len(f_it),
        "past_rounded_to_boundary": p_bnd, "future_rounded_to_boundary": f_bnd,
        "future_overflowed_float64": f_ovf,
        "double_poles": d_vals, "double_poles_log10": [_clamp_l10(it.l10) for it in d_it],
        "method": method,
    }


def _p_family_params(rank: int, D: float) -> tuple[float, float] | None:
    """Return (p, k) for p-family models k * a^p - ln(a) = 0."""
    ln_d = _LN(D)
    lp = {1: (_LN(3.0), 3.0 * ln_d), 4: (_LN(2.0), 2.0 * ln_d), 6: (ln_d, ln_d), 8: (0.0, -ln_d),
          10: (0.0, 3.0 * ln_d), 15: (2.0 * ln_d, ln_d), 16: (0.0, 2.0 * ln_d)}.get(rank)
    return None if lp is None else (math.exp(lp[0]), math.exp(lp[1]))


def _exp_lin_params_dec(rank: int, d_dec: Decimal) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    """Return (p, ln_p, ln_k, x_offset) for k * exp(p * y) - y = 0, x = y + x_offset."""
    zero, one, two, three = Decimal(0), Decimal(1), Decimal(2), Decimal(3)
    ln_d = d_dec.ln()
    table = {
        1: (three, three.ln(), three * ln_d, zero),
        4: (two, two.ln(), two * ln_d, zero),
        6: (d_dec, ln_d, ln_d, zero),
        8: (one, zero, -ln_d, zero),
        9: (one, zero, -two * ln_d, -ln_d),
        10: (one, zero, three * ln_d, zero),
        14: (d_dec, ln_d, (one - d_dec) * ln_d, -ln_d),
        15: (d_dec * d_dec, two * ln_d, ln_d, zero),
        16: (one, zero, two * ln_d, zero),
        19: (one, zero, two * ln_d, -ln_d),
    }
    if rank not in table:
        raise ValueError(f"unsupported exp-lin rank={rank}")
    return table[rank]


def _dec_phi(delta: Decimal) -> Decimal:
    """Evaluate delta - ln(1 + delta) in active Decimal context without cancellation near 0."""
    if abs(delta) <= Decimal("1e-5"):
        total, one = Decimal(0), Decimal(1)
        for n in range(18, 1, -1):
            term = one / Decimal(n)
            total = (term if (n & 1) == 0 else -term) + delta * total
        return delta * delta * total
    return delta - (Decimal(1) + delta).ln()


def _dec_item(x_dec: Decimal, ln10: Decimal, y_dec: Decimal | None = None, a_ov: float | None = None) -> _PoleItem:
    return _PoleItem(float(x_dec / ln10), float(x_dec), x_dec, y_dec, a_ov)


def _solve_exp_lin_dec(rank: int, D: float) -> tuple[list[_PoleItem], list[_PoleItem], list[_PoleItem]]:
    """Unified 80-digit Decimal exact solver for all 10 exp-lin ranks (1, 4, 6, 8, 9, 10, 14, 15, 16, 19)."""
    strict_future, has_y = rank not in (9, 14), rank in (9, 14, 19)
    with localcontext() as ctx:
        ctx.prec = 80
        zero, one, two, ln10 = Decimal(0), Decimal(1), Decimal(2), Decimal(10).ln()
        d_dec = Decimal.from_float(D)
        ln_d = d_dec.ln()
        p_dec, ln_p, ln_k, x_off = _exp_lin_params_dec(rank, d_dec)
        r = -(one + ln_p + ln_k)
        if r < zero:
            return [], [], []
        if r == zero:
            y_d = one / p_dec
            it = _dec_item(y_d + x_off, ln10, y_d if has_y else None)
            return ([], [it], [it]) if (strict_future or (y_d + x_off) > zero) else ([it], [], [it])

        ln_pk = -(one + r)
        if r > Decimal(5):
            if ln_pk < Decimal(-900000):
                y_1 = zero
            else:
                pk = u_1 = ln_pk.exp()
                for _ in range(16):
                    res = u_1 - pk * u_1.exp()
                    if res == zero:
                        break
                    om = one - u_1
                    u_n = u_1 - res / (om + Decimal("0.5") * (u_1 - two) * res / om)
                    if abs(u_n - u_1) <= Decimal("1e-74") * max(u_1, pk):
                        u_1 = u_n
                        break
                    u_1 = u_n
                y_1 = u_1 / p_dec
        else:
            lo = -min(Decimal("0.95"), max(two * (two * r).sqrt(), Decimal("1e-35")))
            while _dec_phi(lo) < r:
                lo = (lo - one) / two
            y_1 = (one + _bisect(lambda d: _dec_phi(d) - r, lo, zero, 280, check_sign=False)) / p_dec
        x_1 = y_1 + x_off
        a_ov_1 = (1.0 / D) if (has_y and y_1 == zero and 0.0 < 1.0 / D < 1.0) else None
        it_1 = _dec_item(x_1, ln10, y_1 if has_y else None, a_ov_1)

        if rank == 14 and D >= 200.0:
            x_2 = -_bisect(lambda t: t - ln_d + (ln_d - t / d_dec).ln(), zero, two * ln_d, 280, check_sign=False) / d_dec
            y_2 = ln_d + x_2
        elif r <= Decimal("1e-6"):
            hi = max(two * (two * r).sqrt(), Decimal("1e-35"))
            while _dec_phi(hi) < r:
                hi *= two
            y_2 = (one + _bisect(lambda d: _dec_phi(d) - r, zero, hi, 280, check_sign=False)) / p_dec
            x_2 = y_2 + x_off
        else:
            u_2 = (one + r + (one + r).ln()) if r >= Decimal("0.5") else (one + (two * r).sqrt())
            for _ in range(36):
                res = u_2 - one - u_2.ln() - r
                if res == zero:
                    break
                u_n = u_2 - res / (one - one / u_2)
                u_n = (u_2 + one) / two if u_n <= one else u_n
                if abs(u_n - u_2) <= Decimal("1e-74") * u_2:
                    u_2 = u_n
                    break
                u_2 = u_n
            y_2, x_2 = u_2 / p_dec, u_2 / p_dec + x_off
        it_2 = _dec_item(x_2, ln10, y_2 if has_y else None)
        past = [it for it in (it_1, it_2) if not (strict_future or (it.x_dec is not None and it.x_dec > zero))]
        fut = [it for it in (it_1, it_2) if strict_future or (it.x_dec is not None and it.x_dec > zero)]
        return past, fut, []


def _solve_unimodal_future_poles(rank: int, D: float) -> tuple[list[_PoleItem], list[_PoleItem], list[_PoleItem]]:
    """Stationary-point-bracketed 80-digit Decimal future pole solver for Ranks 7 & 18."""
    crits = _exact_critical_decimals()
    d_crit_dec = crits["rank7_d_crit" if rank == 7 else "rank18_d_crit"]
    x_star_dec = crits["x7_star" if rank == 7 else "x18_star"]
    d_dec = Decimal.from_float(D)
    if d_dec > d_crit_dec:
        return [], [], []
    with localcontext() as ctx:
        ctx.prec = 80
        two, ln10 = Decimal(2), Decimal(10).ln()
        if d_dec == d_crit_dec:
            it = _dec_item(x_star_dec, ln10)
            return [], [it], [it]
        c_dec = two if rank == 7 else Decimal(0)
        ln_k = (Decimal(3) if rank == 7 else two) * d_dec.ln()
        h_dec = lambda x: ln_k + (x.exp() + c_dec) * x - x.ln()
        if d_crit_dec - d_dec < Decimal("1e-10"):
            x_1 = _bisect(h_dec, x_star_dec / two, x_star_dec, 260, check_sign=False)
            x_2 = _bisect(h_dec, x_star_dec, two * x_star_dec, 260, check_sign=False)
        else:
            if ln_k < Decimal(-200):
                x_1 = ln_k.exp() if ln_k > Decimal(-900000) else Decimal(0)
            else:
                g_u = lambda u: (ln_k - u) + (u.exp().exp() + c_dec) * u.exp()
                x_1 = _bisect(g_u, ln_k, x_star_dec.ln(), 260, check_sign=False).exp()
            hi = max(two * x_star_dec, Decimal(1))
            while h_dec(hi) <= 0:
                hi = min(Decimal(700), hi * two)
            x_2 = _bisect(h_dec, x_star_dec, hi, 260, check_sign=False)
        return [], [_dec_item(x_1, ln10), _dec_item(x_2, ln10)], []


def _solve_f02_r3_poles(rank: int, D: float) -> tuple[list[_PoleItem], list[_PoleItem], list[_PoleItem], list[_PoleItem]]:
    """Exact monotone-branch 80-digit Decimal pole solver for Ranks 2, 3, and 20."""
    if (D > 1.0 if rank in (2, 3) else D < 1.0):
        return [], [], [], []
    if D == 1.0:
        pres = _PoleItem(0.0, 0.0, Decimal(0), None, 1.0)
        return [], [pres], [], [pres]
    with localcontext() as ctx:
        ctx.prec = 80
        zero, two, ln10 = Decimal(0), Decimal(2), Decimal(10).ln()
        d_dec = Decimal.from_float(D)
        ln_d = d_dec.ln()
        if rank == 3:
            g_dec = lambda x: ln_d + x * _dec_expm1(d_dec * x)
            sb = (-ln_d / d_dec).sqrt()
            lo, hi = -max(-ln_d, sb) * two, sb
        else:
            ln_k = -ln_d if rank == 2 else two * ln_d
            g_dec = lambda x: _dec_expm1(x) * x - ln_k
            lo, hi = -max(two, two * ln_k), Decimal(1)
        while g_dec(lo) < zero:
            lo *= two
        while g_dec(hi) < zero:
            hi *= two
        xp = _bisect(g_dec, lo, zero, 280, check_sign=False)
        xf = _bisect(g_dec, zero, hi, 280, check_sign=False)
        return [_dec_item(xp, ln10)], [], [_dec_item(xf, ln10)], []


def _dec_ln_da_positive(D: float, a: float, ln_d: Decimal) -> Decimal | None:
    prod = Fraction(D) * Fraction(a)
    if prod <= 1:
        return None
    if prod <= 2:
        diff = prod - 1
        return _dec_log1p(_frac_to_dec(diff)) if diff <= Fraction(1, 10000) else _frac_to_dec(prod).ln()
    return ln_d + Decimal.from_float(a).ln()


def _solve_rank13_poles(D: float, a_lo: float | None, a_hi: float | None) -> dict[str, object]:
    """Exact unique-root solver for Rank 13 (f(a; D) = D^a ln(D a) - a) at D > 1 in w = ln(D * x)."""
    with localcontext() as ctx:
        ctx.prec = 90
        zero, one, two, small, ln10 = Decimal(0), Decimal(1), Decimal(2), Decimal("1e-4"), Decimal(10).ln()
        d_dec = Decimal.from_float(D)
        ln_d = d_dec.ln()
        c_dec = ln_d / d_dec

        def h_dec(w: Decimal) -> Decimal:
            x = ((one + _dec_expm1(w)) if abs(w) <= small else w.exp()) / d_dec
            return (w + c_dec - x) + c_dec * _dec_expm1(x) if x <= small else w + c_dec * x.exp() - x

        h0 = h_dec(zero)
        if h0 == zero:
            w_root = zero
        elif h0 > zero:
            w_lo = -c_dec
            while h_dec(w_lo) >= zero:
                w_lo *= two
            w_root = _bisect(h_dec, w_lo, zero, 320, check_sign=False)
        else:
            w_hi = one
            while h_dec(w_hi) <= zero:
                w_hi += one
            w_root = _bisect(h_dec, zero, w_hi, 320, check_sign=False)

        x_root = ((one + _dec_expm1(w_root)) if abs(w_root) <= small else w_root.exp()) / d_dec
        if a_lo is not None:
            x_lo = _dec_ln_da_positive(D, a_lo, ln_d)
            if x_lo is not None and x_root < x_lo:
                return _pack_poles([], [], [], [], "analytic", a_lo=a_lo, a_hi=a_hi)
        if a_hi is not None:
            x_hi = _dec_ln_da_positive(D, a_hi, ln_d)
            if x_hi is None or x_root > x_hi:
                return _pack_poles([], [], [], [], "analytic", a_lo=a_lo, a_hi=a_hi)

        ln_a_dec = x_root - ln_d
        a_dec = ((one + _dec_expm1(x_root)) if x_root <= small else x_root.exp()) / d_dec
        a_f = float(a_dec)
        item = _dec_item(ln_a_dec, ln10, x_root, a_f if (a_f > 0.0 and math.isfinite(a_f)) else None)
        d_lnd = d_dec * ln_d
        return _pack_poles(
            [item] if d_lnd > one else [], [item] if d_lnd == one else [],
            [item] if d_lnd < one else [], [], "analytic", a_lo=a_lo, a_hi=a_hi,
        )


def _monotone_f02_r3_in_window(rank: int, D: float, branch: str, a_lo: float | None, a_hi: float | None) -> bool:
    """Exact monotone-branch window test on (0, 1) and (1, inf) for Ranks 2, 3, 20."""
    def _f_at(a_val: float) -> Decimal:
        with localcontext() as ctx:
            ctx.prec = max(120, _dec_eval_prec(rank, a_val, D))
            return _eval_f_df_dec(rank, Decimal.from_float(a_val), Decimal.from_float(D))[0]

    if branch == "past":
        if a_lo is not None:
            if a_lo >= 1.0 or (rank in (2, 3) and a_lo >= D) or (rank == 20 and Fraction(D) ** 2 * Fraction(a_lo) >= 1):
                return False
            if _f_at(a_lo) < 0:
                return False
        if a_hi is not None and a_hi < 1.0:
            if (rank in (2, 3) and a_hi >= D) or (rank == 20 and Fraction(D) ** 2 * Fraction(a_hi) >= 1):
                return True
            if _f_at(a_hi) > 0:
                return False
        return True
    if branch == "future":
        if a_hi is not None and a_hi <= 1.0:
            return False

        def _h_fut(a_val: float) -> Decimal:
            with localcontext() as ctx:
                ctx.prec = 120
                d_dec = Decimal.from_float(D)
                ln_d = d_dec.ln()
                diff = _frac_to_dec(Fraction(a_val) - 1)
                ln_a = _dec_log1p(diff) if diff <= Decimal("1e-4") else Decimal.from_float(a_val).ln()
                if rank == 2:
                    return ln_d + diff * ln_a
                return (diff * ln_a - Decimal(2) * ln_d) if rank == 20 else (ln_d + _dec_expm1(d_dec * ln_a) * ln_a)

        if a_lo is not None and a_lo > 1.0 and not _is_exact_endpoint_zero(rank, a_lo, D) and _h_fut(a_lo) > 0:
            return False
        if a_hi is not None and not _is_exact_endpoint_zero(rank, a_hi, D) and _h_fut(a_hi) < 0:
            return False
        return True
    return False


def _root_in_window_exact(rank: int, D: float, branch: str, item: _PoleItem, a_lo: float | None, a_hi: float | None) -> bool:
    """Exact window inclusion test in [a_lo, a_hi] using 80-digit Decimal x_dec / y_dec coordinates."""
    if rank in (2, 3, 20) and branch in ("past", "future"):
        return _monotone_f02_r3_in_window(rank, D, branch, a_lo, a_hi)
    if branch == "present":
        return not ((a_lo is not None and a_lo > 1.0) or (a_hi is not None and a_hi < 1.0))
    if (branch == "future" and a_hi is not None and a_hi <= 1.0) or (branch == "past" and a_lo is not None and a_lo >= 1.0):
        return False
    if rank in (9, 13, 14, 19) and a_hi is not None and Fraction(D) * Fraction(a_hi) <= 1:
        return False
    if a_lo is None and a_hi is None:
        return True
    with localcontext() as ctx:
        ctx.prec = 80
        tol = Decimal("1e-55")
        use_y = item.y_dec is not None and rank in (9, 13, 14, 19)
        coord = item.y_dec if use_y else (item.x_dec if item.x_dec is not None else Decimal.from_float(item.x))
        ln_d = Decimal.from_float(D).ln() if use_y else Decimal(0)
        if a_lo is not None:
            b_lo = _dec_ln_da_positive(D, a_lo, ln_d) if use_y else (Decimal(0) if a_lo == 1.0 else Decimal.from_float(a_lo).ln())
            if b_lo is not None and coord < (b_lo - tol if _is_exact_endpoint_zero(rank, a_lo, D) else b_lo):
                return False
        if a_hi is not None:
            b_hi = _dec_ln_da_positive(D, a_hi, ln_d) if use_y else (Decimal(0) if a_hi == 1.0 else Decimal.from_float(a_hi).ln())
            if b_hi is None or coord > (b_hi + tol if _is_exact_endpoint_zero(rank, a_hi, D) else b_hi):
                return False
        return True


def _finalize_poles(
    rank: int, D: float, past_items: list[_PoleItem], present_items: list[_PoleItem],
    future_items: list[_PoleItem], double_items: list[_PoleItem],
    a_lo: float | None, a_hi: float | None, method: str,
) -> dict[str, object]:
    p_it = [it for it in past_items if _root_in_window_exact(rank, D, "past", it, a_lo, a_hi)]
    pr_it = [it for it in present_items if _root_in_window_exact(rank, D, "present", it, a_lo, a_hi)]
    f_it = [it for it in future_items if _root_in_window_exact(rank, D, "future", it, a_lo, a_hi)]
    d_it = [it for it in double_items if _root_in_window_exact(rank, D, _item_branch(it), it, a_lo, a_hi)]
    for a_end in (a_lo, a_hi):
        if a_end is not None and _is_exact_endpoint_zero(rank, a_end, D):
            end_l10 = math.log10(a_end)
            with localcontext() as ctx:
                ctx.prec = 80
                end_x_dec = Decimal(0) if a_end == 1.0 else Decimal.from_float(a_end).ln()
            end_item = _PoleItem(end_l10, _LN(a_end), end_x_dec, None, a_end)
            bucket = pr_it if a_end == 1.0 else (p_it if a_end < 1.0 else f_it)
            bucket[:] = [it for it in bucket if abs(it.l10 - end_l10) > 1e-10] + [end_item]
            if rank in (2, 3, 20) and a_end == 1.0 and D == 1.0:
                d_it[:] = [it for it in d_it if abs(it.l10 - end_l10) > 1e-10] + [end_item]
    return _pack_poles(p_it, pr_it, f_it, d_it, method, a_lo=a_lo, a_hi=a_hi)


def find_poles(
    rank: int, D: float, a_lo: float | None = None, a_hi: float | None = None, steps: int = 8000,
) -> dict[str, object]:
    """Classify denominator zeros on (0, inf) in x = ln(a), analytically across all 20 models.

    Linear lists (`past`, `present`, `future`, `double_poles`) emit only strictly
    distinguishable finite binary64 roots (`0 < a < 1`, `a == 1`, `a > 1`) across the
    full binary64 range (never emitting boundary-rounded `0.0`/`1.0`). Exact roots and
    counts are always preserved in `past_log10`/`future_log10`, `past_count`/`future_count`,
    and `past_rounded_to_boundary`/`future_rounded_to_boundary`/`future_overflowed_float64`.
    """
    get_model(rank)
    D = _pos(D, "D")
    a_lo = None if a_lo is None else _pos(a_lo, "a_lo")
    a_hi = None if a_hi is None else _pos(a_hi, "a_hi")
    if a_lo is not None and a_hi is not None and a_lo >= a_hi:
        raise ValueError("a_lo must be strictly less than a_hi")
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive integer")

    if rank in (5, 11, 12, 17):
        return _pack_poles([], [], [], [], "analytic")
    if rank in (9, 14, 19) and a_hi is not None and Fraction(D) * Fraction(a_hi) <= 1:
        return _pack_poles([], [], [], [], "analytic")
    if rank in _EXP_LIN_RANKS:
        res = _solve_exp_lin_dec(rank, D)
        return _finalize_poles(rank, D, res[0], [], res[1], res[2], a_lo, a_hi, "analytic")
    if rank in (2, 3, 20):
        res4 = _solve_f02_r3_poles(rank, D)
        return _finalize_poles(rank, D, res4[0], res4[1], res4[2], res4[3], a_lo, a_hi, "analytic")
    if rank in (7, 18):
        res = _solve_unimodal_future_poles(rank, D)
        return _finalize_poles(rank, D, res[0], [], res[1], res[2], a_lo, a_hi, "analytic")
    return _pack_poles([], [], [], [], "analytic") if D <= 1.0 else _solve_rank13_poles(D, a_lo, a_hi)


# --- Minimax LCDM gap, equivalence classes, benchmark & CLI ---

def lcdm_gap_method(rank: int) -> str:
    get_model(rank)
    return "analytic" if rank in EXACT_LCDM_GAP_RANKS else "numerical_estimate"


@lru_cache(maxsize=None)
def compute_lcdm_minimax_gap(rank: int) -> float:
    """Uniform past-window LCDM deviation inf_D sup_{a in (0, 1]} |w(a; D) + 1|."""
    m = get_model(rank)
    if m.lcdm_regime != "no_lcdm_limit":
        return 0.0
    th = exact_thresholds()
    exact = {
        1: th["rank1_minimax_gap"], 4: th["rank4_minimax_gap"],
        8: th["rank8_10_16_minimax_gap"], 10: th["rank8_10_16_minimax_gap"], 16: th["rank8_10_16_minimax_gap"],
        2: 1.0 / 3.0, 3: 1.0 / 3.0, 20: 1.0 / 3.0,
    }
    if rank in exact:
        return exact[rank]
    pts = sorted(
        {10.0 ** (-12.0 + 12.0 * i / 1200) for i in range(1201)}
        | {0.01 + 0.99 * i / 1200 for i in range(1, 1201)}
    )

    def _sup(ld: float) -> float:
        D = 10.0 ** ld
        vals = [abs(a * m.df(a, D) / (3.0 * m.f(a, D))) for a in pts]
        best_v = max(vals[0], vals[-1], abs(m.df(1.0, D) / (3.0 * m.f(1.0, D))))
        for i in range(1, len(vals) - 1):
            if vals[i] >= vals[i - 1] and vals[i] >= vals[i + 1]:
                _, neg_v = _golden_min(lambda a: -abs(a * m.df(a, D) / (3.0 * m.f(a, D))), pts[i - 1], pts[i + 1], 45)
                if -neg_v > best_v:
                    best_v = -neg_v
        return best_v

    hi = math.log10(th["rank9_13_d_past_crit"] - 1e-4) if rank in (9, 13) else 1.5
    lo = -1.5
    best_ld = min((lo + (hi - lo) * i / 200 for i in range(201)), key=_sup)
    return _golden_min(_sup, max(lo, best_ld - 0.05), min(hi, best_ld + 0.05), 55)[1]


def verify_equivalence_classes() -> dict[str, object]:
    groups: dict[str, list[int]] = {}
    for m in TABLE_2:
        groups.setdefault(m.family_id, []).append(m.rank)
    probe_a = (0.15, 0.4, 0.7, 1.0, 1.8)
    dup_maps = (
        (8, 10, lambda d: d ** (-1.0 / 3.0), "D_10 = D_8^(-1/3)"),
        (8, 16, lambda d: d ** (-0.5), "D_16 = D_8^(-1/2)"),
        (2, 20, lambda d: d ** (-0.5), "D_20 = D_2^(-1/2)"),
        (12, 17, lambda d: d ** (2.0 / 3.0), "D_17 = D_12^(2/3)"),
    )
    dup_checks = [
        {
            "rep": r1, "dup": r2, "reparam": fml,
            "max_rho_diff": max(abs(rho_norm(r1, a, d) - rho_norm(r2, a, phi(d))) for d in (0.45, 0.75, 1.35) for a in probe_a),
        }
        for r1, r2, phi, fml in dup_maps
    ]
    canon_d0 = {
        1: 0.85, 2: 1.4, 3: 1.4, 4: 0.85, 5: 0.6, 6: 1.3, 7: 0.85, 8: 0.6,
        9: 0.6, 11: 0.7, 12: 0.85, 13: 0.6, 14: 1.3, 15: 1.3, 18: 1.3, 19: 1.3,
    }
    lds = [-2.0 + 4.0 * k / 160 for k in range(161)]
    grid_vecs: dict[int, list[tuple[float, list[float]]]] = {r: [] for r in canon_d0}
    for r in canon_d0:
        for ld in lds:
            try:
                v = [w_of_a(r, a, 10.0 ** ld) for a in probe_a]
                if all(math.isfinite(x) and abs(x) < 10.0 for x in v):
                    grid_vecs[r].append((ld, v))
            except (OverflowError, ZeroDivisionError, ValueError):
                pass
    min_sep, closest, reps = float("inf"), [], sorted(canon_d0)
    for r1 in reps:
        v1 = [w_of_a(r1, a, canon_d0[r1]) for a in probe_a]
        for r2 in reps:
            if r1 == r2:
                continue
            best_ld, best_d = min(((ld, max(abs(x - y) for x, y in zip(v1, v2))) for ld, v2 in grid_vecs[r2]), key=lambda p: p[1])

            def _err(ld: float) -> float:
                try:
                    return max(abs(x - w_of_a(r2, a, 10.0 ** ld)) for x, a in zip(v1, probe_a))
                except (OverflowError, ZeroDivisionError, ValueError):
                    return 1e9

            sep = min(best_d, _golden_min(_err, best_ld - 0.04, best_ld + 0.04, 20)[1])
            if sep < min_sep:
                min_sep, closest = sep, [r1, r2]
    return {
        "total_models": 20, "distinct_families": len(groups), "duplicate_count": 20 - len(groups),
        "conjectures_json_variant_of": {"10": "cosmogen-8", "16": "cosmogen-8", "17": "cosmogen-12", "20": "cosmogen-2"},
        "multi_row_classes": {fid: rs for fid, rs in groups.items() if len(rs) > 1},
        "duplicate_checks": dup_checks,
        "max_duplicate_rho_diff": max(c["max_rho_diff"] for c in dup_checks),
        "canonical_pairs_checked": len(reps) * (len(reps) - 1) // 2,
        "min_fixed_param_w_separation": min_sep,
        "closest_fixed_param_pair": closest,
        "separation_diagnostic_scope": (
            "Finite-search fixed-parameter diagnostic at generic D_0 != 1 across probe_a = "
            "(0.15, 0.4, 0.7, 1.0, 1.8) searching opponent log10(D) in [-2.0, 2.0] (161-point "
            "grid + local golden-section refinement on +/- 0.04) numerically corroborating "
            "the 16-family partition alongside exact symbolic inspection; NOT global disjointness across independently "
            "chosen D (e.g., at D = 1, Ranks 5, 6, 8, 10, 11, 14, 15, 16, 19 all yield a - ln a)."
        ),
    }


@lru_cache(maxsize=1)
def _past_sample_grid() -> tuple[float, ...]:
    pts = {10.0 ** (-6.0 + 6.0 * i / 2000) for i in range(2001)}
    pts.update(1e-6 + (1.0 - 1e-6) * i / 1000 for i in range(1001))
    return tuple(sorted(pts))


def cosmogen1_summary() -> dict[str, object]:
    """Direct quantitative answer to the anchor cosmogen-1 task (Table 2 rank 1)."""
    m = get_model(1)
    D = 10.0 ** float(m.log10_d_text)
    a_star = (3.0 * D**3) ** (-1.0 / 3.0)
    w0 = w_of_a(1, 1.0, D)
    a_wmin, w_min_num = _golden_min(lambda a: w_of_a(1, a, D), 0.1, 0.9, 70)
    th = exact_thresholds()
    return {
        "rank": 1, "expression": m.expression, "log10_D": float(m.log10_d_text), "D": D,
        "D_crit_future_poles": th["rank1_d_crit"],
        "f_global_min_a": a_star, "f_global_min_value": D**3 * a_star**3 - _LN(a_star),
        "rho_norm_peak_a": a_star, "rho_norm_peak_value": rho_norm(1, a_star, D),
        "w0": w0, "q0": q0_flat_flrw(w0, float(m.omega_m_text)),
        "w_min_past_a": a_wmin, "w_min_past_num": w_min_num,
        "future_scaling": "rho_DE(a) ~ a^-3 (w -> 0, dust-like, non-accelerating)",
        "lcdm_minimax_gap_exact": th["rank1_minimax_gap"],
    }


def evaluate_model(rank: int) -> dict[str, object]:
    m = get_model(rank)
    D = 10.0 ** float(m.log10_d_text)
    h, omega_m, s8 = float(m.h_text), float(m.omega_m_text), float(m.s8_text)
    poles = find_poles(rank, D)
    w0 = w_of_a(rank, 1.0, D)
    q0 = q0_flat_flrw(w0, omega_m)
    if rank in (1, 4, 5, 8, 9, 10, 13, 16, 19):
        w_inf: float | None = 0.0 if rank == 1 else (-1.0 / 3.0 if rank == 4 else -2.0 / 3.0)
    elif rank in (6, 11, 14, 15):
        w_inf = -1.0 + (D * D if rank == 15 else D) / 3.0
    else:
        w_inf = None
    w_inf_continuous = not poles["future_log10"]
    if poles["past_log10"]:
        w_min, w_max, pos_rho, smooth_cross = None, None, False, False
    else:
        grid = _past_sample_grid()
        ws = [w_of_a(rank, a, D) for a in grid]
        w_min, w_max = min(ws), max(ws)
        pos_rho = all(rho_norm(rank, a, D) > 0.0 for a in grid)
        smooth_cross = (w_min < -1.0) and (w_max > -1.0)
    return {
        "rank": m.rank, "family_id": m.family_id, "expression": m.expression,
        "score": float(m.score_text), "chi2_min": float(m.chi2_text), "complexity": m.complexity,
        "log10_D": float(m.log10_d_text), "D": D, "h": h, "omega_m": omega_m, "s8": s8,
        "w0": w0, "q0": q0, "past_sample_interval": [1e-6, 1.0],
        "w_min_sampled_past": w_min, "w_max_sampled_past": w_max,
        "w_inf_regime": m.w_inf_regime, "w_inf_value": w_inf,
        "w_inf_continuous_from_today": w_inf_continuous,
        "past_poles": list(poles["past"]), "future_poles": list(poles["future"]),
        "double_poles": list(poles["double_poles"]),
        "pole_method": poles["method"], "pole_regime": m.pole_regime,
        "big_rip_time_gyr": big_rip_time_gyr(rank),
        "lcdm_regime": m.lcdm_regime, "lcdm_minimax_gap": compute_lcdm_minimax_gap(rank),
        "lcdm_gap_method": lcdm_gap_method(rank),
        "pass_F1_past_regular_pos_rho": (not poles["past_log10"]) and pos_rho,
        "pass_F2_accel_today": q0 < 0.0,
        "pass_F3_selected_future_asymptote": w_inf_continuous and (w_inf is not None) and (-1.0 <= w_inf < -1.0 / 3.0),
        "pass_F4_lcdm_limit_past": m.lcdm_regime != "no_lcdm_limit",
        "pass_F5_globally_pole_free_all_D": m.pole_regime == "always_pole_free",
        "smooth_phantom_crossing_past": smooth_cross,
    }


def evaluate_cascade(records: list[dict[str, object]]) -> dict[str, object]:
    """Evaluate the 5-stage background-selection cascade sequentially (F1 -> F2 -> F3 -> F4 -> F5)."""
    f1 = [r["rank"] for r in records if r["pass_F1_past_regular_pos_rho"]]
    f2 = [r["rank"] for r in records if r["rank"] in f1 and r["pass_F2_accel_today"]]
    f3 = [r["rank"] for r in records if r["rank"] in f2 and r["pass_F3_selected_future_asymptote"]]
    f4 = [r["rank"] for r in records if r["rank"] in f3 and r["pass_F4_lcdm_limit_past"]]
    f5 = [r["rank"] for r in records if r["rank"] in f4 and r["pass_F5_globally_pole_free_all_D"]]
    return {
        "q0_assumption": "flat FLRW Eq. (7) neglecting radiation",
        "criteria_note": (
            "Counts models satisfying the five specified background-selection criteria; "
            "surviving ranks [5, 11] still have adiabatic barotropic c_s^2 poles while "
            "the paper models dark energy as homogeneous."
        ),
        "F1_past_regular_pos_rho": f1, "F2_plus_accel_today_q0_lt_0": f2,
        "F3_plus_selected_future_asymptote": f3, "F4_plus_lcdm_limit_past": f4,
        "F5_plus_globally_pole_free_all_D": f5,
    }


def run_benchmark() -> dict[str, object]:
    rows = [evaluate_model(m.rank) for m in TABLE_2]
    return {
        "source": "arXiv:2509.15453v2 Table 2 (p. 7)",
        "cosmogen1_summary": cosmogen1_summary(),
        "equivalence": verify_equivalence_classes(),
        "score_discrepancies": check_table2_scores(),
        "exact_thresholds": exact_thresholds(),
        "background_selection_cascade": evaluate_cascade(rows),
        "models": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CosmoGen 20-model Table 2 benchmark.")
    parser.add_argument("--json", action="store_true", help="Emit strict finite JSON report.")
    args = parser.parse_args(argv)
    report = run_benchmark()
    if args.json:
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0
    c1, eq, rr = report["cosmogen1_summary"], report["equivalence"], report["background_selection_cascade"]
    print(
        f"cosmogen-1 (Rank 1): f_min={c1['f_global_min_value']:.6f} at a={c1['f_global_min_a']:.6f}, "
        f"w_min={c1['w_min_past_num']:.6f}, w0={c1['w0']:+.6f}, q0={c1['q0']:+.6f}, "
        f"D_crit={c1['D_crit_future_poles']:.6f}, No-LCDM gap={c1['lcdm_minimax_gap_exact']:.6f}"
    )
    print(
        f"CosmoGen Table 2: {eq['total_models']} models -> {eq['distinct_families']} distinct 1-param families "
        f"(max dup diff={eq['max_duplicate_rho_diff']:.2e}, "
        f"fixed-param min sep={eq['min_fixed_param_w_separation']:.4f})"
    )
    print(
        f"Background cascade: F1={len(rr['F1_past_regular_pos_rho'])} -> "
        f"F2={len(rr['F2_plus_accel_today_q0_lt_0'])} -> "
        f"F3={len(rr['F3_plus_selected_future_asymptote'])} -> "
        f"F4={len(rr['F4_plus_lcdm_limit_past'])} -> "
        f"F5={len(rr['F5_plus_globally_pole_free_all_D'])} {rr['F5_plus_globally_pole_free_all_D']}"
    )
    for r in report["models"]:
        poles_s = ",".join(f"{x:.4f}" for x in r["past_poles"]) or "-"
        gap_tag = "exact" if r["lcdm_gap_method"] == "analytic" else "num"
        print(
            f"R{r['rank']:02d} [{r['family_id']}] {r['expression']:24s} "
            f"w0={r['w0']:+.4f} q0={r['q0']:+.4f} gap={r['lcdm_minimax_gap']:.6f}({gap_tag:5s}) "
            f"past_pole={poles_s:7s} {r['w_inf_regime']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
