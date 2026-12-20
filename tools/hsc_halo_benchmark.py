"""Unified HSC Halo 17-Model Dimensional & Extrapolation Benchmark (arXiv:2601.05203v1).

Audits all 17 ESR galaxy-cluster density profiles in OpenSciLang's `hsc-halo` collection
(Tables 1-3, pp. 10-11 of Martin et al. 2026; 149 HSC-XXL clusters, comoving R in [0.3, 3.0] h^-1 Mpc,
rho in 10^12 M_sun Mpc^-3, h = 0.7) against NFW 1 and Einasto baselines for unit covariance, unrefitted
unit sensitivity, poles, monotonicity, enclosed mass, and printed table arithmetic. Frozen probes are
illustrative pole-free synthetic 3D NFW parameters (not global unconstrained fits or projected ESD fits).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import lru_cache
import json
import math
import sys
from typing import Any

H_COSMO = 0.7
KPC_PER_HMPC = 1000.0 / H_COSMO
HSC_R_MIN, HSC_R_MAX = 0.3, 3.0
SYNTHETIC_3D_RADII = tuple(HSC_R_MIN * (10.0 ** (i / 8.0)) for i in range(9))
HSC_RADII = SYNTHETIC_3D_RADII
NFW_REF_PARAMS = (13.66875, 0.45)
SUPPORTED_MASS_R_MIN, SUPPORTED_MASS_R_MAX = 1e-4, 1e3
SUPPORTED_PARAM_MIN, SUPPORTED_PARAM_MAX = 1e-6, 1e7
_PI_DEC = Decimal("3.1415926535897932384626433832795028841971693993751058209749445923")
_MAX_FLOAT_DEC = Decimal.from_float(sys.float_info.max)
_MAX_LOG_FLOAT = math.log(sys.float_info.max)
_MIN_SUBNORMAL_LOG = -745.1332191019412
_LN_4PI = math.log(4.0 * math.pi)


@dataclass(frozen=True)
class HaloModelSpec:
    key: str
    task_id: str
    table: str
    rank: int
    formula: str
    complexity: int
    dl_parts: tuple[float, float, float, float, float, float]  # res, par, fun, katz, tot, tot_katz
    flags: tuple[bool, bool, bool, bool]  # radial_cov, density_cov, monomial_cov, trans_r_exp
    pole_risk: str
    inner_class: str
    outer_mass_class: str
    ref_params: tuple[float, ...]


MODELS: tuple[HaloModelSpec, ...] = (
    HaloModelSpec("rank-1", "hsc-halo-rank-1", "Table 1", 1, "1/(t0*(r*|t1|)^(r^2))", 10, (601.4, 223.5, 16.1, 16.8, 841.0, 841.6), (False, True, False, True), "none", "core", "finite", (0.1017, 0.5686)),
    HaloModelSpec("rank-2", "hsc-halo-rank-2", "Table 1", 2, "1/(t0*(-r+|t1|^(r^r)))", 10, (620.0, 204.8, 17.9, 25.1, 842.6, 849.8), (False, True, False, True), "conditional_1_or_2_poles", "core", "finite", (0.1151, 1.304)),
    HaloModelSpec("rank-3", "hsc-halo-rank-3", "Table 1", 3, "(|t0*r|^r*|t1|)^(-r)", 10, (601.3, 229.1, 16.1, 17.3, 846.5, 847.7), (False, False, False, True), "none", "unit_core", "finite", (0.9019, 0.1139)),
    HaloModelSpec("rank-4", "hsc-halo-rank-4", "Table 1", 4, "1/(t0*(r^r*|t1|)^r)", 10, (622.3, 212.3, 16.1, 25.7, 850.7, 860.4), (False, True, False, True), "none", "core", "finite", (0.1635, 0.2403)),
    HaloModelSpec("rank-5", "hsc-halo-rank-5", "Table 1", 5, "(1/(r^2*|t0|))^r/t1", 10, (615.7, 219.1, 16.1, 11.0, 850.8, 845.7), (False, True, False, True), "none", "core", "finite", (0.4723, 0.1283)),
    HaloModelSpec("rank-6", "hsc-halo-rank-6", "Table 1/3", 6, "r^2/(t0*|t1|^r)", 9, (616.47, 222.08, 12.48, 15.47, 851.03, 854.02), (True, True, False, True), "none", "hole", "finite", (0.001678, 35.65)),
    HaloModelSpec("rank-7", "hsc-halo-rank-7", "Table 1", 7, "(r^(1/r)*|1/t0|)^r/t1", 10, (623.3, 212.7, 16.1, 16.9, 851.6, 852.4), (True, True, False, True), "none", "hole", "finite", (15.75, 0.004841)),
    HaloModelSpec("rank-8", "hsc-halo-rank-8", "Table 1", 8, "r/(|t0|^r*|t1|)^r", 9, (622.2, 216.3, 14.5, 17.4, 853.0, 855.9), (False, False, False, True), "none", "hole", "finite", (6.461, 0.01235)),
    HaloModelSpec("rank-9", "hsc-halo-rank-9", "Table 1", 9, "(|t0|^r*|t1|/r)^(-r)", 10, (605.2, 231.9, 16.1, 12.2, 853.2, 849.2), (False, False, False, True), "none", "unit_core", "finite", (8.246, 0.01169)),
    HaloModelSpec("rank-10", "hsc-halo-rank-10", "Table 1/3", 10, "r/(t0*|t1|^r)", 7, (623.76, 219.76, 9.70, 14.14, 853.22, 857.66), (True, True, False, True), "none", "hole", "finite", (0.004841, 15.75)),
    HaloModelSpec("rank-38", "hsc-halo-rank-38", "Table 2", 38, "|t0|^(-|t1|^r)", 6, (753.98, 105.06, 14.48, 5.68, 873.53, 879.21), (True, False, False, True), "none", "core", "div_r3", (0.000982, 0.2403)),
    HaloModelSpec("rank-49", "hsc-halo-rank-49", "Table 2", 49, "(r*|t0|)^(-1/|t1|^r)", 9, (753.32, 106.05, 20.92, 19.02, 880.30, 899.32), (True, False, False, True), "none", "cusp_1_r", "div_r3", (0.004489, 3.322)),
    HaloModelSpec("rank-50", "hsc-halo-rank-50", "Table 2", 50, "(r*|1/t0|)^(|t1|^(-r))", 8, (756.02, 104.80, 19.71, 19.67, 880.53, 900.20), (True, False, False, True), "none", "hole", "div_r3", (0.0002335, 4.953)),
    HaloModelSpec("rank-53", "hsc-halo-rank-53", "Table 2", 53, "(r*|1/t0|)^(|t1|^r)", 7, (759.10, 109.16, 14.48, 11.67, 882.75, 894.42), (True, False, False, True), "none", "hole", "div_r3", (0.0002335, 0.2019)),
    HaloModelSpec("rank-21", "hsc-halo-rank-21", "Table 3", 21, "1/r+r/(t0*|t1|^r)", 10, (623.64, 217.88, 17.92, 19.60, 859.44, 861.12), (False, False, False, True), "conditional_sign_flip", "cusp_1_r", "div_r2", (0.001815, 72.14)),
    HaloModelSpec("rank-22", "hsc-halo-rank-22", "Table 3", 22, "1/(t0*(r+(t1-r)/r))", 10, (399.38, 442.62, 17.92, 15.54, 859.92, 857.54), (False, True, False, False), "conditional_1_or_2_poles", "hole", "div_r2", (0.5709, 0.2645)),
    HaloModelSpec("rank-32", "hsc-halo-rank-32", "Table 3", 32, "(r^(-2)+r/t0)/t1", 10, (641.83, 214.02, 16.09, 10.33, 871.94, 866.18), (True, True, True, False), "outer_sign_flip", "cusp_1_r2", "div_r4_or_neg", (-51.64, 0.1492)),
    HaloModelSpec("nfw-1", "baseline-nfw-1", "Tbl 1 ref", 221, "t0/(r*(|t1|+r)^2)", 9, (685.3, 206.8, 24.0, 12.6, 904.7, 916.2), (True, True, True, False), "none", "cusp_1_r", "div_log", NFW_REF_PARAMS),
    HaloModelSpec("einasto", "baseline-einasto", "Tbl 1 ref", 3251, "t0*exp(t1*r^t2)", 8, (953.2, 355.1, 12.9, 11.6, 1321.2, 1319.9), (True, True, True, False), "none", "core", "finite", (2927610.0, -13.0177, 0.18)),
)
MODEL_BY_KEY = {m.key: m for m in MODELS}
TABLE1_EXTRA_FORENSIC_ROWS = (("burkert", 3507, "t0/((t1+r)(t1+(r)^2)", 13, (707.9, 1310.1, 31.2, 20.7, 2038.7, 2049.2)),)
TABLE2_EXTRA_FORENSIC_ROWS = (("rank-54", 54, "r^t0/t1", 5, (761.11, 112.73, 9.70, 7.85, 883.54, 891.39)),)


def _sign(x: float) -> int:
    return 1 if x > 0.0 else (-1 if x < 0.0 else 0)


def _sexp(x: float) -> float | None:
    if math.isnan(x) or x > _MAX_LOG_FLOAT:
        return None
    if x < _MIN_SUBNORMAL_LOG:
        return 0.0
    try:
        return math.exp(x)
    except OverflowError:
        return None


def _dec_to_float_or_none(val: Decimal) -> float | None:
    return None if abs(val) > _MAX_FLOAT_DEC else float(val)


def _validate_positive_finite(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"{name} must be a finite positive number")
    return float(value)


def _validate_model_params(key: str, params: tuple[float, ...] | None) -> tuple[float, ...]:
    """Validate model key, arity, finiteness, and each model's admissible nonzero parameter domain."""
    if key not in MODEL_BY_KEY:
        raise ValueError(f"unknown model key: {key}")
    p = MODEL_BY_KEY[key].ref_params if params is None else params
    if len(p) != len(MODEL_BY_KEY[key].ref_params) or any(
        isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in p
    ):
        raise ValueError("invalid or non-finite model parameters")
    out = tuple(float(v) for v in p)
    if key == "rank-22" and out[0] == 0.0:
        raise ValueError("model rank-22 requires nonzero theta_0")
    if key not in ("einasto", "nfw-1", "rank-22") and (out[0] == 0.0 or out[1] == 0.0):
        raise ValueError(f"model {key} requires nonzero parameters")
    return out


def _quad_lin_log(r: float, c2: float, c1: float, c0: float) -> float:
    if c2 == 0.0:
        return c1 * r + c0
    r2 = r * r
    if math.isfinite(r2) and math.isfinite(c2 * r2) and math.isfinite(c1 * r):
        return c2 * r2 + c1 * r + c0
    inner = c2 * r + c1
    return c0 if inner == 0.0 else (r * inner + c0 if math.isfinite(r * inner) else r * inner)


def _log_product(x: float, y: float) -> float:
    prod = x * y
    if 0.5 <= prod <= 2.0 and abs(prod - 1.0) < 1e-3:
        with localcontext() as ctx:
            ctx.prec = 80
            return float((Decimal.from_float(x) * Decimal.from_float(y)).ln())
    return math.log(x) + math.log(y)


def _log_r2_product(r: float, a: float) -> float:
    s = 2.0 * math.log(r) + math.log(a)
    if abs(s) < 1e-3:
        prod_f = Fraction(r) * Fraction(r) * Fraction(a)
        if prod_f == 1:
            return 0.0
        with localcontext() as ctx:
            ctx.prec = 120
            return float((Decimal(prod_f.numerator) / Decimal(prod_f.denominator)).ln())
    return s


def _rank2_denom_dec(r: float, b: float) -> Decimal:
    """Evaluate D(r) = b^(r^r) - r to adaptive Decimal precision without cancellation."""
    if b == 1.0:
        return Decimal(1) - Decimal.from_float(r)
    if r == 1.0:
        return Decimal.from_float(b) - Decimal(1)
    min_scale = min(r, b)
    neg_exp = max(0, int(math.ceil(-math.log10(min_scale)))) if min_scale < 1.0 else 0
    with localcontext() as ctx:
        ctx.prec = max(100, neg_exp * 3 + 80)
        r_d, b_d = Decimal.from_float(r), Decimal.from_float(b)
        return ((r_d * r_d.ln()).exp() * b_d.ln()).exp() - r_d


def _rank2_denom_sign(r: float, b: float) -> int:
    if b == 1.0:
        return 1 if r < 1.0 else (-1 if r > 1.0 else 0)
    if r == 1.0:
        return 1 if b > 1.0 else -1
    if r >= 140.0 or (r > 1.0 and b < 1.0) or (r < 1.0 and b > 1.0):
        return 1 if b > 1.0 else -1
    if r > 1.0 and b > 1.0 and ((rr := _sexp(r * math.log(r))) is None or rr * math.log(b) > 20.0):
        return 1
    d = _rank2_denom_dec(r, b)
    return 1 if d > 0 else (-1 if d < 0 else 0)


def _rank22_denom_exact(r: float, t1: float) -> Fraction:
    rf = Fraction(r)
    return rf * rf - rf + Fraction(t1)


def _rank22_denom(r: float, t1: float) -> float:
    denom = ((r - 0.5) ** 2 + (t1 - 0.25)) if (0.25 <= r <= 0.75) else (r * (r - 1.0) + t1)
    if abs(denom) <= 1e-6 * max(r * r, r, abs(t1)):
        df = _rank22_denom_exact(r, t1)
        if df == 0:
            return 0.0
        try:
            val = float(df)
        except OverflowError:
            return math.inf if df > 0 else -math.inf
        return val if val != 0.0 else math.nextafter(0.0, 1.0 if df > 0 else -1.0)
    return denom


def _exact_rational_power(b: float, rf: Fraction) -> Fraction | None:
    """Return exact rational b^rf when rf = p / 2^k (k <= 12, p <= 4096) and b^(1/2^k) is rational."""
    k = rf.denominator.bit_length() - 1
    if k > 12 or rf.numerator > 4096 or (1 << k) != rf.denominator:
        return None
    bf = Fraction(b)
    un, ud = bf.numerator, bf.denominator
    for _ in range(k):
        sn, sd = math.isqrt(un), math.isqrt(ud)
        if sn * sn != un or sd * sd != ud:
            return None
        un, ud = sn, sd
    return Fraction(un, ud) ** rf.numerator


def _log_density_dec(key: str, r_d: Decimal, p: tuple[float, ...]) -> tuple[int, Decimal] | None:
    """Evaluate (sign, ln|rho(r)|) in an active Decimal context for log-space models."""
    ln_r_d = r_d.ln()
    if key == "einasto":
        a_d, b_d, c_d = Decimal.from_float(p[0]), Decimal.from_float(p[1]), Decimal.from_float(p[2])
        if a_d == 0:
            return 0, Decimal("-Infinity")
        return (1 if a_d > 0 else -1), abs(a_d).ln() + (Decimal(0) if b_d == 0 else (b_d if c_d == 0 else b_d * (c_d * ln_r_d).exp()))
    a_d, b_d = Decimal.from_float(abs(p[0])), Decimal.from_float(abs(p[1]))
    tbl = {
        "rank-1": lambda: (_sign(p[0]), -a_d.ln() - r_d * r_d * (r_d * b_d).ln()),
        "rank-3": lambda: (1, -r_d * (r_d * (a_d * r_d).ln() + b_d.ln())),
        "rank-4": lambda: (_sign(p[0]), -a_d.ln() - r_d * (r_d * ln_r_d + b_d.ln())),
        "rank-5": lambda: (_sign(p[1]), -b_d.ln() - r_d * (r_d * r_d * a_d).ln()),
        "rank-8": lambda: (1, ln_r_d - r_d * (r_d * a_d.ln() + b_d.ln())),
        "rank-9": lambda: (1, r_d * ((r_d / b_d).ln() - r_d * a_d.ln())),
        "rank-38": lambda: (1, -(r_d * b_d.ln()).exp() * a_d.ln()),
        "rank-49": lambda: (1, -(-r_d * b_d.ln()).exp() * (r_d * a_d).ln()),
        "rank-50": lambda: (1, (-r_d * b_d.ln()).exp() * (r_d / a_d).ln()),
        "rank-53": lambda: (1, (r_d * b_d.ln()).exp() * (r_d / a_d).ln()),
    }
    return tbl[key]() if key in tbl else None


def _finalize_log_density(sign: int, val: float) -> tuple[int, float] | None:
    if sign == 0:
        return 0, -math.inf
    if math.isfinite(val):
        return sign, val
    return (0, -math.inf) if val < 0.0 else None


def _log_density_at_r(key: str, r: float, p: tuple[float, ...]) -> tuple[int, float] | None:
    """Return (sign, ln|rho(r)|) in log-space; (0, -inf) on zero/negative-log underflow, None on pole or +inf overflow."""
    ln_r = math.log(r)
    if key == "einasto":
        a, b, c = p
        if a == 0.0:
            return 0, -math.inf
        if b == 0.0 or c == 0.0:
            term = 0.0 if b == 0.0 else b
        elif -700.0 <= c * ln_r <= 700.0:
            term = b * (r ** c)
        else:
            abs_term = _sexp(math.log(abs(b)) + c * ln_r)
            if abs_term is None:
                return (0, -math.inf) if b < 0.0 else None
            term = abs_term if b > 0.0 else -abs_term
        return _finalize_log_density(_sign(a), math.log(abs(a)) + term)
    if key == "rank-2":
        val = eval_density("rank-2", r, p)
        return None if (val is None or not math.isfinite(val)) else ((0, -math.inf) if val == 0.0 else (_sign(val), math.log(abs(val))))
    t0, t1 = p[0], p[1]
    a, b = abs(t0), abs(t1)
    la, lb = math.log(a), math.log(b)
    if key == "rank-38":
        if a == 1.0:
            return 1, 0.0
        if (eb := _sexp(r * lb)) is None:
            return (0, -math.inf) if a > 1.0 else None
        return _finalize_log_density(1, -eb * la)
    if key in ("rank-49", "rank-50", "rank-53"):
        if key != "rank-49" and r == a:
            return 1, 0.0
        base_ln, exp_sign, outer_sign = (ln_r + la, -1.0, -1.0) if key == "rank-49" else (ln_r - la, -1.0 if key == "rank-50" else 1.0, 1.0)
        if abs(base_ln) < 1e-4:
            with localcontext() as ctx:
                ctx.prec = 70
                base_d = (Decimal.from_float(r) * Decimal.from_float(a)) if key == "rank-49" else (Decimal.from_float(r) / Decimal.from_float(a))
                if base_d == Decimal(1):
                    return 1, 0.0
                if (exp_log := exp_sign * r * lb) > _MAX_LOG_FLOAT:
                    return (0, -math.inf) if (outer_sign * (1.0 if base_d > 1 else -1.0)) < 0.0 else None
                if exp_log < -800.0:
                    return 1, 0.0
                return _finalize_log_density(1, float(_log_density_dec(key, Decimal.from_float(r), p)[1]))
        if (eb := _sexp(exp_sign * r * lb)) is None:
            return (0, -math.inf) if (outer_sign * base_ln) < 0.0 else None
        return _finalize_log_density(1, outer_sign * eb * base_ln)
    if key == "rank-1":
        return _finalize_log_density(_sign(t0), _quad_lin_log(r, -_log_product(r, b), 0.0, -la))
    if key == "rank-4":
        return _finalize_log_density(_sign(t0), _quad_lin_log(r, -ln_r, -lb, -la))
    if key in ("rank-6", "rank-7", "rank-10"):
        return _finalize_log_density(_sign(t1 if key == "rank-7" else t0), (2.0 if key == "rank-6" else 1.0) * ln_r - (lb if key == "rank-7" else la) - r * (la if key == "rank-7" else lb))
    # Ranks 3, 5, 8, 9 with 120-digit Decimal combined-exponent cancellation fallback
    r_la = r * la
    near_cancel = (
        (key == "rank-3" and (abs(ln_r + la) < 1e-3 or (math.isfinite(r * (ln_r + la)) and abs(r * (ln_r + la) + lb) <= 1e-3 * max(abs(r * (ln_r + la)), abs(lb), 1e-300))))
        or (key == "rank-5" and abs(2.0 * ln_r + la) < 1e-3)
        or (key == "rank-8" and ((math.isfinite(r_la) and abs(r_la + lb) <= 1e-3 * max(abs(r_la), abs(lb), 1e-300)) or (a != 1.0 and abs(a - 1.0) < 1e-3 and r > 1e6)))
        or (key == "rank-9" and (abs(ln_r - lb) < 1e-3 or (math.isfinite(r_la) and abs(ln_r - r_la - lb) <= 1e-3 * max(abs(ln_r), abs(r_la), abs(lb), 1e-300)) or (a != 1.0 and abs(a - 1.0) < 1e-3 and r > 1e6)))
    )
    if near_cancel:
        with localcontext() as ctx:
            ctx.prec = 120
            if key == "rank-3":
                pf = Fraction(r) * Fraction(a)
                ln_ar = Decimal(0) if pf == 1 else (Decimal(1) + Decimal(pf.numerator - pf.denominator) / Decimal(pf.denominator)).ln()
                r_d = Decimal.from_float(r)
                return _finalize_log_density(1, float(-r_d * (r_d * ln_ar + (Decimal(0) if b == 1.0 else Decimal.from_float(b).ln()))))
            if key == "rank-5":
                pf = Fraction(r) * Fraction(r) * Fraction(a)
                lr2a = Decimal(0) if pf == 1 else (Decimal(pf.numerator) / Decimal(pf.denominator)).ln()
                return _finalize_log_density(_sign(t1), float(-Decimal.from_float(b).ln() - Decimal.from_float(r) * lr2a))
            s_d, lm_d = _log_density_dec(key, Decimal.from_float(r), p)
            return _finalize_log_density(s_d, float(lm_d))
    s_out, lv = (
        (1, _quad_lin_log(r, -_log_product(a, r), -lb, 0.0)) if key == "rank-3"
        else ((_sign(t1), -lb - r * _log_r2_product(r, a)) if key == "rank-5"
              else ((1, _quad_lin_log(r, -la, -lb, ln_r)) if key == "rank-8" else (1, _quad_lin_log(r, -la, ln_r - lb, 0.0))))
    )
    return _finalize_log_density(s_out, lv)


def eval_density(key: str, r: float, params: tuple[float, ...] | None = None) -> float | None:
    """Evaluate rho(r) in 10^12 M_sun Mpc^-3; returns None on pole or float64 overflow."""
    p = _validate_model_params(key, params)
    r = _validate_positive_finite(r, "radius r")
    ln_r = math.log(r)
    if key == "nfw-1":
        t0, b = p[0], abs(p[1])
        if t0 == 0.0:
            return 0.0
        ln_sum = ln_r if b == 0.0 else (max(math.log(b), ln_r) + math.log1p(math.exp(-abs(math.log(b) - ln_r))))
        v = _sexp(math.log(abs(t0)) - ln_r - 2.0 * ln_sum)
        return None if v is None else (0.0 if v == 0.0 else (v if t0 > 0.0 else -v))
    if key == "rank-22":
        t0, t1 = p
        big_r = r > 1e150
        denom = (r + (t1 / r - 1.0)) if big_r else _rank22_denom(r, t1)
        if denom == 0.0:
            return None
        d = t0 * denom
        scale = max(r, abs(t1 / r) if math.isfinite(t1 / r) else r) if big_r else max(r * r, r, abs(t1))
        if abs(denom) <= 1e-290 or abs(d) < 1e-300 or not math.isfinite(d) or abs(denom) <= 1e-6 * scale:
            if (df := _rank22_denom_exact(r, t1)) == 0:
                return None
            try:
                res = float(Fraction(r) / (Fraction(t0) * df))
            except OverflowError:
                return None
            return res if math.isfinite(res) else None
        res = (1.0 / d) if big_r else (r / d)
        return res if math.isfinite(res) else None
    if key == "rank-32":
        t0, t1 = p
        r2 = r * r
        if r2 != 0.0 and math.isfinite(r2) and math.isfinite(1.0 / r2) and math.isfinite(r / t0):
            inv_r2, q = 1.0 / r2, r / t0
            if abs(inv_r2 + q) <= 1e-4 * max(inv_r2, abs(q)):
                rf, t0f, t1f = Fraction(r), Fraction(t0), Fraction(t1)
                try:
                    res = float((t0f + rf * rf * rf) / (t0f * t1f * rf * rf))
                except OverflowError:
                    return None
                return res if math.isfinite(res) else None
            if math.isfinite((inv_r2 + q) / t1):
                return (inv_r2 + q) / t1
        v1 = _sexp(-2.0 * ln_r - math.log(abs(t1)))
        prod = t0 * t1
        if abs(prod) >= 1e-300 and math.isfinite(prod) and math.isfinite(r / prod):
            term2 = r / prod
        else:
            v2 = _sexp(ln_r - math.log(abs(t0)) - math.log(abs(t1)))
            if v2 is None:
                return None
            term2 = 0.0 if v2 == 0.0 else (v2 if (t0 > 0.0) == (t1 > 0.0) else -v2)
        if v1 is None:
            return None
        res = (0.0 if v1 == 0.0 else (v1 if t1 > 0.0 else -v1)) + term2
        return res if math.isfinite(res) else None
    if key == "rank-2":
        t0, b = p[0], abs(p[1])
        la, lb = math.log(abs(t0)), math.log(b)
        if (rr := _sexp(r * ln_r)) is None:
            if b > 1.0:
                return 0.0
            if b < 1.0:
                v = _sexp(-la - ln_r)
                return None if v is None else (0.0 if v == 0.0 else (-v if t0 > 0.0 else v))
            if r == 1.0:
                return None
            try:
                res = float(Fraction(1) / (Fraction(t0) * (Fraction(1) - Fraction(r))))
            except OverflowError:
                return None
            return res if math.isfinite(res) else None
        if (log_pwr := rr * lb) > 700.0:
            v = _sexp(-la - log_pwr)
            return None if v is None else (0.0 if v == 0.0 else math.copysign(v, t0))
        if (pwr := _sexp(log_pwr)) is None:
            return 0.0
        diff, d = pwr - r, t0 * (pwr - r)
        if abs(diff) <= 1e-5 * max(r, pwr) or abs(d) < 1e-300 or not math.isfinite(d):
            if (diff_d := _rank2_denom_dec(r, b)) == 0:
                return None
            with localcontext() as ctx:
                ctx.prec = max(100, len(diff_d.as_tuple().digits) + 20)
                return _dec_to_float_or_none(Decimal(1) / (Decimal.from_float(t0) * diff_d))
        return (1.0 / d) if math.isfinite(1.0 / d) else None
    if key == "rank-21":
        t0, b = p[0], abs(p[1])
        if (term := _sexp(ln_r - math.log(abs(t0)) - r * math.log(b))) is None:
            return None
        inv_r, signed_term = 1.0 / r, (0.0 if term == 0.0 else (term if t0 > 0.0 else -term))
        res = inv_r + signed_term
        if t0 < 0.0 and math.isfinite(inv_r) and abs(res) <= 1e-6 * max(abs(inv_r), abs(signed_term)):
            rf = Fraction(r)
            if (bp := _exact_rational_power(b, rf)) is not None:
                exact_f = Fraction(1) / rf + rf / (Fraction(t0) * bp)
                if exact_f == 0:
                    return 0.0
                try:
                    return float(exact_f)
                except OverflowError:
                    return None
            with localcontext() as ctx:
                ctx.prec = 100
                r_d, t0_d, b_d = Decimal.from_float(r), Decimal.from_float(t0), Decimal.from_float(b)
                return _dec_to_float_or_none((Decimal(1) / r_d) + (r_d * (-r_d * b_d.ln()).exp()) / t0_d)
        return res if math.isfinite(res) else None
    if (log_res := _log_density_at_r(key, r, p)) is None:
        return None
    sign, log_mag = log_res
    if sign == 0:
        return 0.0
    v = _sexp(log_mag)
    return None if v is None else (0.0 if v == 0.0 else (v if sign > 0 else -v))


@lru_cache(maxsize=1)
def _rank2_tangency_dec() -> tuple[Decimal, Decimal]:
    """Solve r*ln(r)*(ln(r)+1)=1 to 80-digit Decimal precision for exact (r_crit, |t1|_crit)."""
    with localcontext() as ctx:
        ctx.prec = 80
        r = Decimal("1.5591335")
        for _ in range(18):
            lr = r.ln()
            r -= (r * lr * (lr + Decimal(1)) - Decimal(1)) / ((lr + Decimal(1)) ** 2 + lr)
        lr = r.ln()
        return r, (lr / (r * lr).exp()).exp()


def rank2_tangency_threshold() -> tuple[float, float]:
    r_crit_d, a_crit_d = _rank2_tangency_dec()
    return float(r_crit_d), float(a_crit_d)


def _bisect_dec(pred_lo: Any, lo: Decimal, hi: Decimal, steps: int = 360) -> Decimal:
    half = Decimal("0.5")
    for _ in range(steps):
        mid = (lo + hi) * half
        if mid in (lo, hi):
            break
        lo, hi = (mid, hi) if pred_lo(mid) else (lo, mid)
    return (lo + hi) * half


def _rank2_two_poles_dec(a_d: Decimal, prec: int = 80) -> tuple[Decimal, Decimal]:
    with localcontext() as ctx:
        ctx.prec = max(80, prec)
        r_crit_d, _ = _rank2_tangency_dec()
        u_crit_d, ln_a_d = r_crit_d.ln(), a_d.ln()
        h_u = lambda u: u / (u.exp() * u).exp()
        u_hi = Decimal(3)
        while h_u(u_hi) > ln_a_d:
            u_hi += Decimal(1)
        steps = max(260, prec * 4)
        return _bisect_dec(lambda m: h_u(m) < ln_a_d, ln_a_d, u_crit_d, steps).exp(), _bisect_dec(lambda m: h_u(m) > ln_a_d, u_crit_d, u_hi, steps).exp()


def find_poles_in_interval(key: str, radius: float, params: tuple[float, ...] | None = None) -> list[float]:
    """Analytically detect poles or non-integrable singularities on (0, radius]."""
    p = _validate_model_params(key, params)
    radius = _validate_positive_finite(radius, "radius")
    if key == "einasto":
        return [0.0] if (p[0] != 0.0 and p[2] < 0.0 and p[1] > 0.0) else []
    if key == "nfw-1":
        return [0.0] if (p[0] != 0.0 and p[1] == 0.0) else []
    if key == "rank-22":
        t1 = p[1]
        if t1 > 0.25:
            return []
        if t1 == 0.25:
            return [0.5] if radius >= 0.5 else []
        f_r = _rank22_denom_exact(radius, t1)
        has_minus, has_plus = (t1 > 0.0 and (radius >= 0.5 or f_r <= 0)), (radius > 0.5 and f_r >= 0)
        if not has_minus and not has_plus:
            return []
        with localcontext() as ctx:
            ctx.prec = 70 if (t1 == 0.0 or abs(t1) >= 1e-20) else max(70, 2 * int(abs(math.log10(abs(t1)))) + 40)
            t1_d = Decimal.from_float(t1)
            r_plus_d = (Decimal(1) + (Decimal(1) - Decimal(4) * t1_d).sqrt()) * Decimal("0.5")
            return ([float(t1_d / r_plus_d)] if has_minus else []) + ([float(r_plus_d)] if has_plus else [])
    if key == "rank-2":
        a = abs(p[1])
        ln_a, ln_r = math.log(a), math.log(radius)
        if a <= 1.0:
            if a == 1.0:
                return [1.0] if radius >= 1.0 else []
            if radius < 1.0 and _rank2_denom_sign(radius, a) > 0:
                return []
            h_u = lambda u: (0.0 if (rv := _sexp(u)) is None else (u if rv == 0.0 else (0.0 if (rr := _sexp(rv * u)) is None else u / rr)))
            hi_u, lo_u = min(ln_r, 0.0), min(ln_a, min(ln_r, 0.0))
            while lo_u > -745.0 and h_u(lo_u) > ln_a:
                lo_u = max(-745.0, lo_u - 1.0)
            for _ in range(90):
                mid = 0.5 * (lo_u + hi_u)
                if mid in (lo_u, hi_u):
                    break
                lo_u, hi_u = (mid, hi_u) if h_u(mid) < ln_a else (lo_u, mid)
            return [math.exp(0.5 * (lo_u + hi_u))]
        a_d, r_d = Decimal.from_float(a), Decimal.from_float(radius)
        r_crit_d, a_crit_d = _rank2_tangency_dec()
        if a_d > a_crit_d or radius <= 1.0:
            return []
        if a_d == a_crit_d:
            return [float(r_crit_d)] if r_d >= r_crit_d else []
        d_sign = _rank2_denom_sign(radius, a)
        if r_d < r_crit_d:
            return [] if d_sign > 0 else [float(_rank2_two_poles_dec(a_d)[0])]
        r1_d, r2_d = _rank2_two_poles_dec(a_d)
        return [float(r1_d), float(r2_d)] if (r_d > r_crit_d and d_sign >= 0) else [float(r1_d)]
    return []


def _dec_atan(x: Decimal) -> Decimal:
    if x == 0:
        return Decimal(0)
    neg, x = x < 0, abs(x)
    inv, x = x > 1, (Decimal(1) / x) if x > 1 else x
    scale = 1
    while x > Decimal("0.05"):
        x, scale = x / (Decimal(1) + (Decimal(1) + x * x).sqrt()), scale * 2
    x2, term, total, k = x * x, x, x, 1
    while True:
        term = -term * x2
        if total + term / (2 * k + 1) == total:
            break
        total, k = total + term / (2 * k + 1), k + 1
    ans = (_PI_DEC / Decimal(2) - total * scale) if inv else (total * scale)
    return -ans if neg else ans


def _dec_exp_poly_integral(r_d: Decimal, c_d: Decimal, k: int) -> Decimal | None:
    """Exact integral_0^R r^k * exp(-c*r) dr in high-precision Decimal for k in (3, 4)."""
    if c_d == 0:
        return (r_d ** (k + 1)) / Decimal(k + 1)
    x = c_d * r_d
    if abs(x) <= 2:
        total, term, m = Decimal(0), Decimal(1), 0
        while True:
            if total + term / Decimal(m + k + 1) == total:
                return (r_d ** (k + 1)) * total
            total, m, term = total + term / Decimal(m + k + 1), m + 1, -term * x / Decimal(m + 1)
    fact_k = Decimal(24 if k == 4 else 6)
    if x > Decimal(1000):
        return fact_k / (c_d ** (k + 1))
    if x < Decimal(-5000):
        return None
    poly = term = Decimal(1)
    for m in range(1, k + 1):
        term = term * x / Decimal(m)
        poly += term
    return (fact_k / (c_d ** (k + 1))) * (Decimal(1) - (-x).exp() * poly)


def _rank2_near_pole_mass(radius: float, p: tuple[float, ...]) -> float | None:
    """Integrate rank-2 when radius lies strictly below and within 1% of the first real pole r_p > radius."""
    t0, b = p[0], abs(p[1])
    if b == 1.0:
        if 1.0 - radius >= 0.01 * radius:
            return None
        with localcontext() as ctx:
            ctx.prec = 80
            r_d = Decimal.from_float(radius)
            return _dec_to_float_or_none((Decimal(4) * _PI_DEC / Decimal.from_float(t0)) * (-(Decimal(1) - r_d).ln() - r_d - (r_d * r_d) * Decimal("0.5")))
    b_d, r_d = Decimal.from_float(b), Decimal.from_float(radius)
    r_crit_d, a_crit_d = _rank2_tangency_dec()
    if b_d > a_crit_d:
        return None
    with localcontext() as ctx:
        ctx.prec = 100
        ln_b_d = b_d.ln()
        if b > 1.0:
            r_p = r_crit_d if b_d == a_crit_d else _rank2_two_poles_dec(b_d, prec=100)[0]
        else:
            r_p = _bisect_dec(lambda m: (((m * m.ln()).exp() * ln_b_d).exp() - m) > 0, r_d, Decimal(1), 360)
        gap = r_p - r_d
        if gap <= 0 or gap >= r_d * Decimal("0.01"):
            return None
        r_split_f = 0.5 * radius
        if (m_inner := _enclosed_mass_core("rank-2", r_split_f, p, 2000)) is None:
            return None
        s_lo_d = gap.ln()
        ds_d = (r_p - Decimal.from_float(r_split_f)).ln() - s_lo_d
        pref_d = Decimal(4) * _PI_DEC * ds_d / Decimal.from_float(t0)

        def _f_u(u_frac: float) -> float | None:
            es_d = (s_lo_d + ds_d * Decimal.from_float(u_frac)).exp()
            rv_d = r_p - es_d
            if rv_d <= 0:
                return 0.0
            diff_d = ((rv_d * rv_d.ln()).exp() * ln_b_d).exp() - rv_d
            return None if diff_d == 0 else _dec_to_float_or_none(pref_d * rv_d * rv_d * es_d / diff_d)

        part = _adaptive_simpson_interval(_f_u, 0.0, 1.0, 0.0, 1e-10)
        return None if (part is None or not math.isfinite(m_inner + part[0])) else (m_inner + part[0])


def _enclosed_mass_exact(key: str, radius: float, p: tuple[float, ...]) -> tuple[bool, float | None]:
    """Evaluate exact analytical closed-form M(<R) in 70-digit Decimal where available."""
    if key not in ("nfw-1", "rank-32", "rank-6", "rank-7", "rank-10", "rank-21", "rank-22"):
        return False, None
    with localcontext() as ctx:
        ctx.prec = 70
        r_d = Decimal.from_float(radius)
        if key == "nfw-1":
            x = r_d / Decimal.from_float(abs(p[1]))
            return True, _dec_to_float_or_none(Decimal(4) * _PI_DEC * Decimal.from_float(p[0]) * ((Decimal(1) + x).ln() - x / (Decimal(1) + x)))
        if key == "rank-32":
            return True, _dec_to_float_or_none((Decimal(4) * _PI_DEC / Decimal.from_float(p[1])) * (r_d + (r_d ** 4) / (Decimal(4) * Decimal.from_float(p[0]))))
        if key in ("rank-6", "rank-7", "rank-10"):
            base_idx, norm_idx, k_pow = (1, 0, 4) if key == "rank-6" else ((0, 1, 3) if key == "rank-7" else (1, 0, 3))
            integ = _dec_exp_poly_integral(r_d, Decimal.from_float(abs(p[base_idx])).ln(), k_pow)
            return True, (None if integ is None else _dec_to_float_or_none((Decimal(4) * _PI_DEC / Decimal.from_float(p[norm_idx])) * integ))
        if key == "rank-21":
            if abs(p[1]) == 1.0:
                t0_f, r_f = Fraction(p[0]), Fraction(radius)
                num_f = 2 * t0_f + r_f * r_f
                if num_f == 0:
                    return True, 0.0
                ratio_f = (r_f * r_f * num_f) / t0_f
                return True, _dec_to_float_or_none(_PI_DEC * (Decimal(ratio_f.numerator) / Decimal(ratio_f.denominator)))
            integ = _dec_exp_poly_integral(r_d, Decimal.from_float(abs(p[1])).ln(), 3)
            return True, (None if integ is None else _dec_to_float_or_none(Decimal(2) * _PI_DEC * (r_d ** 2) + (Decimal(4) * _PI_DEC / Decimal.from_float(p[0])) * integ))
        t0_d, t1_d, half, quarter = Decimal.from_float(p[0]), Decimal.from_float(p[1]), Decimal("0.5"), Decimal("0.25")
        if t1_d == 0:
            val = r_d * r_d * half + r_d + (Decimal(1) - r_d).ln()
        elif t1_d == quarter:
            denom = Decimal(1) - Decimal(2) * r_d
            val = r_d * r_d * half + r_d + Decimal("0.75") * denom.ln() + r_d / (Decimal(2) * denom)
        elif t1_d > quarter:
            w = (t1_d - quarter).sqrt()
            val = r_d * r_d * half + r_d + ((Decimal(1) - t1_d) * half) * ((r_d * r_d - r_d + t1_d) / t1_d).ln() + ((Decimal(1) - Decimal(3) * t1_d) / (Decimal(2) * w)) * (_dec_atan((r_d - half) / w) + _dec_atan(half / w))
        else:
            r2 = (Decimal(1) + (Decimal(1) - Decimal(4) * t1_d).sqrt()) * half
            r1 = t1_d / r2
            df = _rank22_denom_exact(radius, p[1])
            omz1 = (Decimal(df.numerator) / Decimal(df.denominator)) / (r1 * (r2 - r_d)) if (r_d / r1) > half else (Decimal(1) - r_d / r1)
            val = r_d * r_d * half + r_d + ((r1 ** 3) / (r1 - r2)) * omz1.ln() + ((r2 ** 3) / (r2 - r1)) * (Decimal(1) - r_d / r2).ln()
        return True, _dec_to_float_or_none((Decimal(4) * _PI_DEC / t0_d) * val)


def _simpson_panel(dx: float, y0: float, ym: float, y1: float) -> float:
    m = max(abs(y0), abs(ym), abs(y1))
    return 0.0 if m == 0.0 else (((((y0 / m) + 4.0 * (ym / m) + (y1 / m)) * dx) * m) if m > 1e290 else (dx * (y0 + 4.0 * ym + y1)))


def _adaptive_simpson_interval(
    fn: Any, a: float, b: float, atol: float, rtol: float, max_depth: int = 40, max_evals: int = 100000, min_depth: int = 2
) -> tuple[float, float] | None:
    fa, fb = fn(a), fn(b)
    if fa is None or fb is None or (fm := fn(0.5 * (a + b))) is None or not math.isfinite(whole := _simpson_panel((b - a) / 6.0, fa, fm, fb)):
        return None
    stack, total, err_bound, evals = [(a, b, fa, fm, fb, whole, atol, max_depth, 0)], 0.0, 0.0, 3
    while stack:
        x0, x2, y0, y1, y2, s_whole, t, depth, level = stack.pop()
        xm = 0.5 * (x0 + x2)
        xl, xr = 0.5 * (x0 + xm), 0.5 * (xm + x2)
        yl, yr = fn(xl), fn(xr)
        evals += 2
        if yl is None or yr is None:
            return None
        dx = (xm - x0) / 6.0
        s_left, s_right = _simpson_panel(dx, y0, yl, y1), _simpson_panel(dx, y1, yr, y2)
        delta = s_left + s_right - s_whole
        if not (math.isfinite(s_left) and math.isfinite(s_right) and math.isfinite(delta)):
            return None
        tol = rtol * (abs(s_left) + abs(s_right)) + t
        if (level >= min_depth and abs(delta) <= 15.0 * tol) or xl == x0 or xr == x2:
            if abs(delta) > 15.0 * tol and (xl == x0 or xr == x2):
                raise RuntimeError("quadrature did not converge")
            total += s_left + s_right + delta / 15.0
            if not math.isfinite(total):
                return None
            err_bound += abs(delta) / 15.0
        else:
            if depth <= 0 or evals >= max_evals:
                raise RuntimeError("quadrature did not converge")
            stack.append((xm, x2, y1, yr, y2, s_right, 0.5 * t, depth - 1, level + 1))
            stack.append((x0, xm, y0, yl, y1, s_left, 0.5 * t, depth - 1, level + 1))
    return total, err_bound


def _log_mass_integrand_at_u(key: str, u: float, p: tuple[float, ...], u_hi: float | None = None, r_hi: float | None = None) -> tuple[int, float] | None:
    r = r_hi if (r_hi is not None and u_hi is not None and u >= u_hi) else (min(math.exp(u), r_hi) if r_hi is not None else math.exp(u))
    if (res := _log_density_at_r(key, r, p)) is None:
        return None
    return (0, -math.inf) if res[0] == 0 else _finalize_log_density(res[0], _LN_4PI + 3.0 * u + res[1])


def _mass_integrand_at_u(
    key: str, u: float, p: tuple[float, ...], abs_val: bool = False, u_hi: float | None = None, r_hi: float | None = None, log_scale: float = 0.0
) -> float | None:
    if (res := _log_mass_integrand_at_u(key, u, p, u_hi=u_hi, r_hi=r_hi)) is None:
        return None
    if res[0] == 0:
        return 0.0
    mag = _sexp(res[1] - log_scale)
    return None if mag is None else (0.0 if mag == 0.0 else (mag if (abs_val or res[0] > 0) else -mag))


def _upper_boundary_log_kappa(key: str, radius: float, p: tuple[float, ...]) -> float | None:
    """Return ln(kappa(R)) where kappa(R) = d(ln|4*pi*r^2*rho(r)|)/dr|_{r=R} if kappa(R)*R > 100."""
    if key == "rank-2":
        return None
    ln_r, log_term = math.log(radius), None
    if key == "einasto":
        if p[1] * p[2] > 0.0:
            log_term = math.log(abs(p[1])) + math.log(abs(p[2])) + (p[2] - 1.0) * ln_r
    else:
        a, b = abs(p[0]), abs(p[1])
        la, lb = math.log(a), math.log(b)
        if key == "rank-38" and -lb * la > 0.0:
            log_term = radius * lb + math.log(-lb * la)
        elif key == "rank-49" and (bracket := lb * _log_product(radius, a) - 1.0 / radius) > 0.0:
            log_term = -radius * lb + math.log(bracket)
        elif key in ("rank-50", "rank-53"):
            exp_sign = -1.0 if key == "rank-50" else 1.0
            ln_ratio = 0.0 if radius == a else (float((Decimal.from_float(radius) / Decimal.from_float(a)).ln()) if abs(ln_r - la) < 1e-4 else (ln_r - la))
            if (bracket := 1.0 / radius + exp_sign * lb * ln_ratio) > 0.0:
                log_term = exp_sign * radius * lb + math.log(bracket)
        else:
            term = {
                "rank-1": -radius * (2.0 * _log_product(radius, b) + 1.0),
                "rank-3": -radius * (2.0 * _log_product(a, radius) + 1.0) - lb,
                "rank-4": -radius * (2.0 * ln_r + 1.0) - lb,
                "rank-5": -_log_r2_product(radius, a) - 2.0,
                "rank-8": 1.0 / radius - 2.0 * radius * la - lb,
                "rank-9": (ln_r - lb) + 1.0 - 2.0 * radius * la,
            }.get(key, -1.0)
            if math.isfinite(term) and term > 0.0:
                log_term = math.log(term)
    if log_term is None or not math.isfinite(log_term) or (log_term + ln_r) <= math.log(98.0):
        return None
    ratio = _sexp(math.log(2.0) - ln_r - log_term)
    log_kappa = log_term + (0.0 if ratio is None else math.log1p(ratio))
    return log_kappa if (log_kappa + ln_r) > math.log(100.0) else None


def _integrate_upper_boundary_layer(
    key: str, radius: float, p: tuple[float, ...], hi: float, log_kappa: float, sign_hi: int, log_g_hi: float
) -> tuple[float, float] | None:
    """Split off and integrate a sharp upper boundary layer [r_bulk, radius] in log-scaled coordinates."""
    log_rel_width = -(log_kappa + hi)
    log_peak = log_g_hi + log_rel_width
    if log_rel_width < -80.0 or abs(log_kappa) > 680.0:
        mag = _sexp(log_peak)
        return None if mag is None else (math.nextafter(radius, 0.0), 0.0 if mag == 0.0 else (mag if sign_hi > 0 else -mag))
    layer_l = math.exp(-log_kappa)
    r_bulk = min(radius - min(0.25 * radius, 45.0 * layer_l), math.nextafter(radius, 0.0))
    with localcontext() as ctx:
        ctx.prec = max(70, int(math.ceil(-log_rel_width / math.log(10.0))) + 40)
        r_d, delta_d = Decimal.from_float(radius), Decimal.from_float(radius) - Decimal.from_float(r_bulk)
        ln_l_d, ln_4pi_d, shift_d = -Decimal.from_float(log_kappa), (Decimal(4) * _PI_DEC).ln(), Decimal.from_float(log_peak)
        l_d = ln_l_d.exp()
        s1_d = min(delta_d, Decimal(45) * l_d)

        def _eval_bl(rv_d: Decimal, ln_shift_d: Decimal) -> float | None:
            if rv_d <= 0:
                return 0.0
            if (ld := _log_density_dec(key, rv_d, p)) is None:
                return None
            if ld[0] == 0:
                return 0.0
            lm = ln_4pi_d + Decimal(2) * rv_d.ln() + ld[1] + ln_shift_d
            if lm > Decimal(710):
                return None
            if lm < Decimal(-750):
                return 0.0
            v = _dec_to_float_or_none(lm.exp())
            return None if v is None else (0.0 if v == 0.0 else (v if ld[0] > 0 else -v))

        main_part = _adaptive_simpson_interval(lambda t: _eval_bl(r_d - l_d * Decimal.from_float(t), ln_l_d - shift_d), 0.0, float(s1_d / l_d), 1e-30, 1e-10)
        if main_part is None:
            return None
        scaled_m = main_part[0]
        if s1_d < delta_d and (v1 := float(delta_d.ln())) > (v0 := float(s1_d.ln())):
            fn_ls = lambda v: _eval_bl(r_d - Decimal.from_float(v).exp(), Decimal.from_float(v) - shift_d)
            probes = [fn_ls(v0), fn_ls(0.5 * (v0 + v1)), fn_ls(v1)]
            if any(y is None for y in probes):
                return None
            if any(abs(y) > 1e-15 * abs(scaled_m) for y in probes if y is not None):
                if (tail := _adaptive_simpson_interval(fn_ls, v0, v1, 1e-30, 1e-10)) is None:
                    return None
                scaled_m += tail[0]
        if scaled_m == 0.0:
            return r_bulk, 0.0
        mag = _sexp(log_peak + math.log(abs(scaled_m)))
        return None if mag is None else (r_bulk, 0.0 if mag == 0.0 else (mag if scaled_m > 0.0 else -mag))


def _bisect_sign_change(fn: Any, u_lo: float, u_hi: float) -> float | None:
    if not (u_hi > u_lo) or (f_lo := fn(u_lo)) is None or (f_hi := fn(u_hi)) is None or not (math.isfinite(f_lo) and math.isfinite(f_hi)):
        return None
    if f_lo == 0.0 or f_hi == 0.0:
        return u_lo if f_lo == 0.0 else u_hi
    if f_lo * f_hi > 0.0:
        return None
    a_u, b_u, fa = u_lo, u_hi, f_lo
    for _ in range(60):
        m_u = 0.5 * (a_u + b_u)
        if m_u in (a_u, b_u):
            break
        if (fm := fn(m_u)) is None or not math.isfinite(fm):
            return None
        if fm == 0.0:
            return m_u
        a_u, b_u, fa = (a_u, m_u, fa) if fa * fm < 0.0 else (m_u, b_u, fm)
    return 0.5 * (a_u + b_u)


def _mass_stationary_u_points(key: str, u_lo: float, u_hi: float, p: tuple[float, ...]) -> list[float]:
    """Return analytical density and mass-integrand stationary points u = ln(r) inside (u_lo, u_hi)."""
    pts = [math.log(r_s) for r_s in _analytical_stationary_points(key, p) if u_lo < math.log(r_s) < u_hi]
    add = lambda u_v: pts.append(u_v) if (u_v is not None and math.isfinite(u_v) and u_lo < u_v < u_hi) else None
    scan = lambda fn, cuts: [add(_bisect_sign_change(fn, c0, c1)) for c0, c1 in zip(sorted(set(cuts))[:-1], sorted(set(cuts))[1:])]
    if key == "einasto":
        if p[1] * p[2] < 0.0:
            add((math.log(3.0) - math.log(abs(p[1])) - math.log(abs(p[2]))) / p[2])
        return sorted(set(pts))
    la, lb = math.log(abs(p[0])), math.log(abs(p[1]))
    if key == "rank-1":
        add(_bisect_sign_change(lambda u: 3.0 - math.exp(2.0 * u) * (2.0 * (u + lb) + 1.0), max(u_lo, -0.5 - lb), u_hi))
    elif key == "rank-2" and lb > 0.0 and u_hi > -1.0:
        add(_bisect_sign_change(lambda u: math.exp(u) * u + math.log(u + 1.0) + math.log(lb / 3.0), max(u_lo, -1.0 + 1e-12), u_hi))
    elif key in ("rank-3", "rank-4"):
        la_e = la if key == "rank-3" else 0.0
        u_2 = -2.0 - la_e
        add(-0.5 - la_e)
        add(u_2)
        hp = lambda u: -4.0 * math.exp(u) * (u + la_e + 1.0) - lb
        cuts = [u_lo, u_hi] + [r for seg in ((u_lo, min(u_hi, u_2)), (max(u_lo, u_2), u_hi)) if (r := _bisect_sign_change(hp, *seg)) is not None and u_lo < r < u_hi]
        scan(lambda u: 3.0 - math.exp(u) * (math.exp(u) * (2.0 * (u + la_e) + 1.0) + lb), cuts)
    elif key == "rank-5":
        u_h = -2.0 - 0.5 * la
        add(u_h)
        scan(lambda u: 3.0 - math.exp(u) * (2.0 * u + la + 2.0), [u_lo, min(u_hi, u_h), max(u_lo, u_h), u_hi])
    elif key == "rank-8":
        if la == 0.0 and lb > 0.0:
            add(math.log(4.0 / lb))
            add(math.log(1.0 / lb))
        elif la != 0.0:
            for c_const in (4.0, 1.0):
                if (disc := lb * lb + 8.0 * c_const * la) >= 0.0:
                    sd = math.sqrt(disc)
                    for r_c in ((-lb + sd) / (4.0 * la), (-lb - sd) / (4.0 * la)):
                        if r_c > 0.0:
                            add(math.log(r_c))
    elif key == "rank-9":
        hp = lambda u: (u - lb) + 2.0 - 4.0 * la * math.exp(u)
        u_2 = math.log(1.0 / (4.0 * la)) if la > 0.0 else None
        segs = ((u_lo, min(u_hi, u_2)), (max(u_lo, u_2), u_hi)) if u_2 is not None else ((u_lo, u_hi),)
        add(u_2)
        cuts = [u_lo, u_hi] + [r for seg in segs if (r := _bisect_sign_change(hp, *seg)) is not None and u_lo < r < u_hi]
        scan(lambda u: 3.0 + math.exp(u) * ((u - lb) + 1.0 - 2.0 * la * math.exp(u)), cuts)
    elif key == "rank-38" and la * lb > 0.0:
        f38 = lambda u: u + math.exp(u) * lb + math.log(la * lb / 3.0)
        if lb > 0.0:
            add(_bisect_sign_change(f38, u_lo, u_hi))
        else:
            u_s = math.log(-1.0 / lb)
            add(u_s)
            scan(f38, [u_lo, min(u_hi, u_s), max(u_lo, u_s), u_hi])
    elif key in ("rank-49", "rank-50", "rank-53"):
        is_49 = key == "rank-49"
        u_e = (-1.0 - la) if is_49 else (la - 1.0)
        add(-la if is_49 else la)
        add(u_e)
        if lb != 0.0:
            add(math.log(1.0 / abs(lb)))
            slb = -lb if key == "rank-50" else lb
            q_fn = (lambda u: math.exp(u) * lb * (u + la) - 1.0) if is_49 else (lambda u: 1.0 + slb * math.exp(u) * (u - la))
            exp_c = -lb if is_49 else slb
            q_cuts = [u_lo, u_hi] + ([u_e] if u_lo < u_e < u_hi else [])
            for seg in ((u_lo, min(u_hi, u_e)), (max(u_lo, u_e), u_hi)):
                if (rq := _bisect_sign_change(q_fn, *seg)) is not None and u_lo < rq < u_hi:
                    add(rq)
                    q_cuts.append(rq)
            ln3 = math.log(3.0)
            for c0, c1 in zip(sorted(set(q_cuts))[:-1], sorted(set(q_cuts))[1:]):
                if q_fn(0.5 * (c0 + c1)) < 0.0:
                    eps = 1e-12 * max(1.0, c1 - c0)
                    add(_bisect_sign_change(lambda u: (exp_c * math.exp(u) + math.log(-q_fn(u)) - ln3) if q_fn(u) < 0.0 else None, c0 + eps, c1 - eps))
    return sorted(set(pts))


def enclosed_mass(key: str, radius: float, params: tuple[float, ...] | None = None, n: int = 2000) -> float | None:
    """Compute M(<R) = 4*pi * integral_0^R r^2 rho(r) dr via exact closed forms or adaptive quadrature.

    Supported numerical domain (raises ValueError outside): R in [1e-4, 1e3], nonzero |theta_i| in [1e-6, 1e7].
    Uses 70-digit Decimal closed forms for NFW 1 and Ranks 6, 7, 10, 21, 22, 32 (exact Fraction unit-base
    for rank-21) and log-space adaptive Simpson quadrature with stationary-point splitting and log-scaled
    upper boundary layers (returning None only if the final mass overflows binary64). Known limitation:
    near-tangency pole-free rank-2 at b = 1.2488437681830507 (1 ULP above rounded b_crit) raises RuntimeError.
    """
    radius = _validate_positive_finite(radius, "radius")
    if isinstance(n, bool) or not isinstance(n, int) or n < 2 or n % 2 != 0:
        raise ValueError("n must be an even integer >= 2")
    p = _validate_model_params(key, params)
    if not (SUPPORTED_MASS_R_MIN <= radius <= SUPPORTED_MASS_R_MAX):
        raise ValueError(f"radius={radius!r} is outside supported benchmark numerical domain [{SUPPORTED_MASS_R_MIN:g}, {SUPPORTED_MASS_R_MAX:g}]")
    for idx, val in enumerate(p):
        if val != 0.0 and not (SUPPORTED_PARAM_MIN <= abs(val) <= SUPPORTED_PARAM_MAX):
            raise ValueError(f"param[{idx}]={val!r} is outside supported benchmark numerical domain [{SUPPORTED_PARAM_MIN:g}, {SUPPORTED_PARAM_MAX:g}]")
    return _enclosed_mass_core(key, radius, p, n)


def _enclosed_mass_core(key: str, radius: float, p: tuple[float, ...], n: int) -> float | None:
    if key in ("einasto", "nfw-1") and p[0] == 0.0:
        return 0.0
    if find_poles_in_interval(key, radius, p):
        raise ValueError("divergent enclosed mass: pole in (0, R]")
    is_exact, exact_val = _enclosed_mass_exact(key, radius, p)
    if is_exact:
        return exact_val
    if key == "rank-2" and (near_pole_val := _rank2_near_pole_mass(radius, p)) is not None:
        return near_pole_val

    r_hi, hi, m_bl = radius, math.log(radius), 0.0
    if (hi_res := _log_mass_integrand_at_u(key, hi, p, u_hi=hi, r_hi=radius)) is None:
        return None
    if hi_res[0] != 0 and (log_kappa := _upper_boundary_log_kappa(key, radius, p)) is not None:
        if (bl_res := _integrate_upper_boundary_layer(key, radius, p, hi, log_kappa, hi_res[0], hi_res[1])) is None:
            return None
        r_hi, m_bl = bl_res
        hi = math.log(r_hi)

    r_lo, u_floor = min(1e-10, r_hi * 1e-8), math.log(1e-100)
    if key == "einasto" and p[0] != 0.0 and p[1] < 0.0 and p[2] > 0.0:
        u_peak = (math.log(3.0) - math.log(abs(p[1])) - math.log(abs(p[2]))) / p[2]
        if u_peak < u_floor and u_peak < hi:
            raise ValueError("enclosed mass inner-tail truncation exceeds tolerance")
        if math.isfinite(u_peak) and u_peak < math.log(r_lo):
            r_lo = max(1e-100, math.exp(max(u_peak - 12.0, u_floor)))

    if (bulk_hi := _log_mass_integrand_at_u(key, hi, p, u_hi=hi, r_hi=r_hi)) is None:
        return None
    max_log_g = bulk_hi[1] if bulk_hi[0] != 0 else -math.inf
    while r_lo > 1e-100:
        tail = _log_mass_integrand_at_u(key, math.log(r_lo), p, u_hi=hi, r_hi=r_hi)
        if tail is None or tail[0] == 0:
            break
        ref_log = max(max_log_g, math.log(abs(m_bl)) if m_bl != 0.0 else -math.inf)
        if math.isfinite(ref_log) and (tail[1] - ref_log) <= -23.0:
            break
        max_log_g, r_lo = max(max_log_g, tail[1]), max(1e-100, r_lo * 1e-3)
    lo = math.log(r_lo)

    stat_us = _mass_stationary_u_points(key, lo, hi, p)
    sample_n = max(256, int(math.ceil((hi - lo) * 4.0)))
    sample_us = [hi if i == sample_n else (lo + (hi - lo) * i / sample_n) for i in range(sample_n + 1)]
    max_idx = 0
    for i, u in enumerate((*sample_us, *stat_us)):
        if (res := _log_mass_integrand_at_u(key, u, p, u_hi=hi, r_hi=r_hi)) is not None and res[0] != 0 and res[1] > max_log_g:
            max_log_g, max_idx = res[1], (i if i <= sample_n else max_idx)
    log_scale = max(0.0, max_log_g - 600.0) if math.isfinite(max_log_g) else 0.0
    _integrand = lambda u: _mass_integrand_at_u(key, u, p, u_hi=hi, r_hi=r_hi, log_scale=log_scale)

    raw = sorted(set([lo, hi] + stat_us + ([sample_us[max_idx]] if 0 < max_idx < sample_n else [])))
    dedup = [raw[0]]
    for u in raw[1:-1]:
        if (u - dedup[-1]) > 1e-12 * max(1.0, abs(u)) and (raw[-1] - u) > 1e-12 * max(1.0, abs(u)):
            dedup.append(u)
    if raw[-1] > dedup[-1]:
        dedup.append(raw[-1])

    sub_n = max(16, min(n, 64))
    seg_counts = [max(sub_n, int(math.ceil((b_u - a_u) / 2.0))) for a_u, b_u in zip(dedup[:-1], dedup[1:])]
    n_subs = sum(seg_counts)

    def _integrate_bulk(atol_sub: float, rtol_sub: float) -> tuple[float, float] | None:
        tot_val = tot_err = 0.0
        for (a_u, b_u), count in zip(zip(dedup[:-1], dedup[1:]), seg_counts):
            step = (b_u - a_u) / count
            for i in range(count):
                part = _adaptive_simpson_interval(_integrand, a_u + i * step, b_u if i == count - 1 else a_u + (i + 1) * step, atol_sub, rtol_sub)
                if part is None or not math.isfinite(tot_val + part[0]):
                    return None
                tot_val, tot_err = tot_val + part[0], tot_err + part[1]
        if log_scale == 0.0 or tot_val == 0.0:
            return tot_val, tot_err
        mag, e_mag = _sexp(math.log(abs(tot_val)) + log_scale), (0.0 if tot_err == 0.0 else _sexp(math.log(abs(tot_err)) + log_scale))
        return None if (mag is None or e_mag is None) else ((mag if tot_val > 0.0 else -mag), e_mag)

    res1 = _integrate_bulk(1e-18 / n_subs, 1e-8)
    if res1 is None or not math.isfinite(total := res1[0] + m_bl):
        return None
    if res1[1] > 1e-8 * abs(total) + 1e-18:
        scale_f = math.exp(-log_scale) if log_scale > 0.0 else 1.0
        res2 = _integrate_bulk(0.5 * (1e-8 * abs(total) + 1e-18) * scale_f / n_subs, 1e-12)
        if res2 is None or not math.isfinite(total := res2[0] + m_bl):
            return None
        if res2[1] > 1e-8 * abs(total) + 1e-18:
            raise ValueError("enclosed mass quadrature failed error refinement tolerance")

    if (g0 := _mass_integrand_at_u(key, math.log(r_lo), p, abs_val=True)) is None:
        raise ValueError("enclosed mass inner-tail truncation cannot be bounded")
    if g0 > 0.0:
        g1 = _mass_integrand_at_u(key, math.log(2.0 * r_lo), p, abs_val=True) or 0.0
        tol = 1e-8 * abs(total) + 1e-18
        if (g1 <= 0.0 and g0 > tol) or (g1 > 0.0 and ((slope := math.log(g1 / g0) / math.log(2.0)) <= 0.05 and g0 > 1e-10 * abs(total) + 1e-20 or slope > 0.05 and (g0 / slope) > tol)):
            raise ValueError("enclosed mass inner-tail truncation exceeds tolerance")
    return total


def _rescale_exp_base(base: float, s_r: float, power: int = 1) -> float:
    a = abs(base)
    if a == 1.0:
        return 1.0
    msg = "rescaled exponential base is not representable in binary64 without losing covariance; use logarithmic rate lambda = ln|b|"
    with localcontext() as ctx:
        ctx.prec = 80
        ln_new_d = Decimal.from_float(a).ln() / (Decimal.from_float(s_r) ** power)
        if ln_new_d > Decimal.from_float(_MAX_LOG_FLOAT) or ln_new_d < Decimal.from_float(_MIN_SUBNORMAL_LOG):
            raise ValueError(msg)
        b_new = float(ln_new_d.exp())
        if not math.isfinite(b_new) or b_new in (0.0, 1.0):
            raise ValueError(msg)
        if abs(Decimal.from_float(b_new).ln() - ln_new_d) > Decimal("1e-6") * abs(ln_new_d):
            raise ValueError("rescaled exponential base loses >1e-6 relative precision in ln|b|; use logarithmic rate lambda = ln|b|")
    return b_new


def _rescale_power_coeff(coeff: float, s_r: float, exponent: float, c_rho: float = 1.0, c_exp: float = 0.0) -> float:
    if coeff == 0.0 or ((s_r == 1.0 or exponent == 0.0) and (c_rho == 1.0 or c_exp == 0.0)):
        return float(coeff)
    msg = "rescaled parameter is not representable in binary64 without losing covariance"
    with localcontext() as ctx:
        ctx.prec = 80
        ln_mag = Decimal.from_float(abs(coeff)).ln()
        if exponent != 0.0 and s_r != 1.0:
            ln_mag += Decimal.from_float(exponent) * Decimal.from_float(s_r).ln()
        if c_exp != 0.0 and c_rho != 1.0:
            ln_mag += Decimal.from_float(c_exp) * Decimal.from_float(c_rho).ln()
        if ln_mag > Decimal.from_float(_MAX_LOG_FLOAT) or ln_mag < Decimal.from_float(_MIN_SUBNORMAL_LOG):
            raise ValueError(msg)
        exact_dec = ln_mag.exp()
        mag = float(exact_dec)
        if not math.isfinite(mag) or mag == 0.0:
            raise ValueError(msg)
        if abs(Decimal.from_float(mag) - exact_dec) > Decimal("1e-6") * abs(exact_dec):
            raise ValueError("rescaled parameter loses >1e-6 relative precision in binary64")
    return mag if coeff > 0.0 else -mag


def rescale_params(key: str, params: tuple[float, ...], s_r: float, c_rho: float = 1.0) -> tuple[float, ...] | None:
    """Return exact rescaled parameters preserving rho'(s_r*r)=c_rho*rho(r), or None."""
    p = _validate_model_params(key, params)
    s_r, c_rho = _validate_positive_finite(s_r, "s_r"), _validate_positive_finite(c_rho, "c_rho")
    if s_r == 1.0 and c_rho == 1.0:
        return p
    rp, eb = _rescale_power_coeff, _rescale_exp_base
    if key == "nfw-1":
        return (rp(p[0], s_r, 3.0, c_rho, 1.0), rp(p[1], s_r, 1.0))
    if key == "einasto":
        return (rp(p[0], 1.0, 0.0, c_rho, 1.0), rp(p[1], s_r, -p[2]), p[2])
    if key == "rank-32":
        return (rp(p[0], s_r, 3.0), rp(p[1], s_r, -2.0, c_rho, -1.0))
    if key in ("rank-6", "rank-10"):
        return (rp(p[0], s_r, 2.0 if key == "rank-6" else 1.0, c_rho, -1.0), eb(p[1], s_r))
    if key == "rank-7":
        return (eb(p[0], s_r), rp(p[1], s_r, 1.0, c_rho, -1.0))
    if c_rho == 1.0 and key in ("rank-38", "rank-49", "rank-50", "rank-53"):
        return (p[0] if key == "rank-38" else rp(abs(p[0]), s_r, -1.0 if key == "rank-49" else 1.0), eb(p[1], s_r))
    if s_r == 1.0 and key in ("rank-1", "rank-2", "rank-4", "rank-22"):
        return (rp(p[0], 1.0, 0.0, c_rho, -1.0), p[1])
    if s_r == 1.0 and key == "rank-5":
        return (p[0], rp(p[1], 1.0, 0.0, c_rho, -1.0))
    if key == "rank-8" and math.isclose(c_rho, s_r, rel_tol=1e-15, abs_tol=0.0):
        return (eb(p[0], s_r, 2), eb(p[1], s_r))
    if key == "rank-21" and math.isclose(c_rho, 1.0 / s_r, rel_tol=1e-15, abs_tol=0.0):
        return (rp(p[0], s_r, 2.0), eb(p[1], s_r))
    return None


def _rank21_is_globally_positive(t0: float, t1: float) -> bool:
    if t0 > 0.0:
        return True
    if (b := abs(t1)) <= 1.0:
        return False
    with localcontext() as ctx:
        ctx.prec = 70
        lnb_d, e_d = Decimal.from_float(b).ln(), Decimal(1).exp()
        return Decimal.from_float(abs(t0)) > Decimal(4) / (e_d * e_d * lnb_d * lnb_d)


def _rank21_is_negative_at_point(r_val: float, t0: float, abs_t1: float) -> bool:
    prec = 70
    while True:
        with localcontext() as ctx:
            ctx.prec = prec
            r_d, a_d, b_d = Decimal.from_float(r_val), Decimal.from_float(-t0), Decimal.from_float(abs_t1)
            diff_d = Decimal(2) * r_d.ln() - r_d * b_d.ln() - a_d.ln()
            scale_d = max(Decimal(1), abs(Decimal(2) * r_d.ln()), abs(r_d * b_d.ln()), abs(a_d.ln()))
            if abs(diff_d) > scale_d * Decimal(10) ** (-(prec - 20)) or prec > 8000:
                return diff_d > 0
        if prec == 70 and (bp := _exact_rational_power(abs_t1, rf := Fraction(r_val))) is not None:
            return ((rf * rf) / Fraction(-t0)) > bp
        prec *= 2


def _is_strictly_positive_form(key: str, params: tuple[float, ...]) -> bool:
    p = _validate_model_params(key, params)
    if key in ("einasto", "nfw-1", "rank-1", "rank-4", "rank-6", "rank-10"):
        return p[0] > 0.0
    if key == "rank-21":
        return _rank21_is_globally_positive(p[0], p[1])
    if key in ("rank-5", "rank-7"):
        return p[1] > 0.0
    if key in ("rank-3", "rank-8", "rank-9", "rank-38", "rank-49", "rank-50", "rank-53"):
        return True
    if key == "rank-2":
        return p[0] > 0.0 and Decimal.from_float(abs(p[1])) > _rank2_tangency_dec()[1]
    return (p[0] > 0.0 and p[1] > 0.25) if key == "rank-22" else (p[0] > 0.0 and p[1] > 0.0)


def _has_negative_density(key: str, lo: float, hi: float, params: tuple[float, ...]) -> bool:
    """Return True iff exact mathematical rho(r) < 0 at any point in [lo, hi]."""
    p = _validate_model_params(key, params)
    if key in ("einasto", "nfw-1", "rank-1", "rank-4", "rank-6", "rank-10"):
        return p[0] < 0.0
    if key in ("rank-5", "rank-7"):
        return p[1] < 0.0
    if key in ("rank-3", "rank-8", "rank-9", "rank-38", "rank-49", "rank-50", "rank-53"):
        return False
    t0, t1 = p[0], p[1]
    if key == "rank-32":
        fa, fb = Fraction(t0), Fraction(t1)
        return any((fa + Fraction(r_end) ** 3) / (fa * fb) < 0 for r_end in (lo, hi))
    if key == "rank-22":
        if t1 >= 0.25:
            return t0 < 0.0 and (t1 > 0.25 or lo != 0.5 or hi != 0.5)
        f_lo, f_hi = _rank22_denom_exact(lo, t1), _rank22_denom_exact(hi, t1)
        lo_lt_rp, hi_gt_rp = (lo <= 0.5 or f_lo < 0), (hi > 0.5 and f_hi > 0)
        if t1 <= 0.0:
            return lo_lt_rp if t0 > 0.0 else hi_gt_rp
        return (lo_lt_rp and (hi >= 0.5 or f_hi < 0)) if t0 > 0.0 else ((lo < 0.5 and f_lo > 0) or hi_gt_rp)
    if key == "rank-21":
        if t0 >= 0.0 or _rank21_is_globally_positive(t0, t1):
            return False
        abs_t1 = abs(t1)
        if abs_t1 == 1.0:
            return Fraction(hi) ** 2 > Fraction(-t0)
        with localcontext() as ctx:
            ctx.prec = 70
            lnb_d = Decimal.from_float(abs_t1).ln()
            if lnb_d > 0 and Decimal.from_float(lo) <= (Decimal(2) / lnb_d) <= Decimal.from_float(hi):
                e_d = Decimal(1).exp()
                if Decimal.from_float(abs(t0)) < Decimal(4) / (e_d * e_d * lnb_d * lnb_d):
                    return True
        return any(_rank21_is_negative_at_point(r_c, t0, abs_t1) for r_c in (lo, hi))
    a = abs(t1)
    if a <= 1.0:
        if a == 1.0:
            return (hi > 1.0) if t0 > 0.0 else (lo < 1.0)
        return (_rank2_denom_sign(hi, a) < 0) if t0 > 0.0 else (_rank2_denom_sign(lo, a) > 0)
    a_d, lo_d, hi_d = Decimal.from_float(a), Decimal.from_float(lo), Decimal.from_float(hi)
    r_crit_d, a_crit_d = _rank2_tangency_dec()
    if a_d >= a_crit_d:
        return t0 < 0.0 and (a_d > a_crit_d or lo_d != r_crit_d or hi_d != r_crit_d)
    if t0 > 0.0:
        return ((lo_d <= r_crit_d) or (_rank2_denom_sign(lo, a) < 0)) and ((hi_d >= r_crit_d) or (hi > 1.0 and _rank2_denom_sign(hi, a) < 0))
    return ((lo <= 1.0) or (lo_d < r_crit_d and _rank2_denom_sign(lo, a) > 0)) or ((hi_d > r_crit_d) and (_rank2_denom_sign(hi, a) > 0))


def inner_class(key: str, params: tuple[float, ...] | None = None) -> str:
    """Classify the r -> 0+ asymptotic density behavior dynamically from model parameters."""
    p = _validate_model_params(key, params)
    if key == "einasto":
        t0, t1, t2 = p
        if t0 == 0.0:
            return "zero"
        if t1 == 0.0 or t2 >= 0.0:
            return "core" if t0 > 0.0 else "negative_core"
        return "hole" if t1 < 0.0 else ("divergent_exp" if t0 > 0.0 else "negative_divergent_exp")
    t0, t1 = p[0], p[1]
    dispatch = {
        "nfw-1": "zero" if t0 == 0.0 else (("cusp_1_r3" if t0 > 0.0 else "negative_cusp_1_r3") if t1 == 0.0 else ("cusp_1_r" if t0 > 0.0 else "negative_cusp_1_r")),
        "rank-22": "hole" if t1 != 0.0 else ("negative_core" if t0 > 0.0 else "core"),
        "rank-32": "cusp_1_r2" if t1 > 0.0 else "negative_cusp_1_r2",
        "rank-5": "core" if t1 > 0.0 else "negative_core",
        "rank-3": "unit_core", "rank-9": "unit_core", "rank-38": "core",
    }
    if key in dispatch:
        return dispatch[key]
    if key in ("rank-1", "rank-2", "rank-4"):
        return "core" if t0 > 0.0 else "negative_core"
    return "hole" if key in ("rank-6", "rank-7", "rank-8", "rank-10", "rank-50", "rank-53") else "cusp_1_r"


def outer_mass_class(key: str, params: tuple[float, ...] | None = None) -> str:
    """Classify the global R -> inf enclosed-mass behavior dynamically from model parameters."""
    p = _validate_model_params(key, params)
    if key == "einasto":
        t0, t1, t2 = p
        return "finite" if (t0 == 0.0 or (t1 < 0.0 and t2 > 0.0)) else ("div_inner_singularity" if (t2 < 0.0 and t1 > 0.0) else ("div_r3" if (t1 == 0.0 or t2 <= 0.0) else "divergent"))
    t0, t1 = p[0], p[1]
    a, b = abs(t0), abs(t1)
    if key in ("rank-1", "rank-3", "rank-4", "rank-5"):
        return "finite"
    if key == "rank-2":
        return "finite" if Decimal.from_float(b) > _rank2_tangency_dec()[1] else "divergent"
    return {
        "nfw-1": "finite" if t0 == 0.0 else ("divergent" if b == 0.0 else "div_log"),
        "rank-32": "div_r4" if _sign(t0) * _sign(t1) > 0 else "div_r4_or_neg",
        "rank-22": "nonintegrable_intervening_poles" if t1 <= 0.25 else "div_r2",
        "rank-6": "finite" if b > 1.0 else "divergent", "rank-10": "finite" if b > 1.0 else "divergent",
        "rank-7": "finite" if a > 1.0 else "divergent", "rank-9": "finite" if a > 1.0 else "divergent",
        "rank-8": "finite" if (a > 1.0 or (a == 1.0 and b > 1.0)) else ("div_r4" if (a == 1.0 and b == 1.0) else "divergent"),
        "rank-38": "finite" if (a > 1.0 and b > 1.0) else ("div_r3" if (b <= 1.0 or a == 1.0) else "divergent"),
        "rank-49": "div_r3" if b > 1.0 else ("div_r2" if b == 1.0 else "finite"),
        "rank-50": "div_r3" if b > 1.0 else "divergent",
        "rank-53": "div_r3" if b < 1.0 else "divergent",
        "rank-21": "div_r2" if b > 1.0 else "divergent",
    }[key]


def _dec_sign_fallback(val: float, scale: float, dec_expr: Any, mult: int = 1) -> int:
    if abs(val) > 1e-10 * scale:
        return mult * _sign(val)
    with localcontext() as ctx:
        ctx.prec = 80
        d = dec_expr()
        return mult * (1 if d > 0 else (-1 if d < 0 else 0))


def _analytical_derivative_sign(key: str, r: float, params: tuple[float, ...]) -> int | None:
    """Return exact sign of d(rho)/dr at r > 0 (+1, 0, -1), or None at a pole."""
    p = _validate_model_params(key, params)
    if key == "einasto":
        return _sign(p[0]) * _sign(p[1]) * _sign(p[2])
    if key == "nfw-1":
        return -_sign(p[0])
    t0, t1 = p[0], p[1]
    if key == "rank-22":
        denom = _rank22_denom(r, t1) if r <= 1e150 else (r + (t1 - r) / r)
        if denom == 0.0:
            return None
        num = (t1 - r * r) if r <= 1e150 else (t1 / r - r)
        if abs(num) <= 1e-10 * max(1.0, abs(t1) if r <= 1e150 else abs(t1 / r), r * r if r <= 1e150 else r):
            num_f = Fraction(t1) - Fraction(r) * Fraction(r)
            return _sign(t0) * (1 if num_f > 0 else (-1 if num_f < 0 else 0))
        return _sign(num) * _sign(t0)
    if key == "rank-32":
        if t0 < 0.0:
            return -_sign(t1)
        log_lhs, log_rhs = math.log(2.0) - 3.0 * math.log(r), -math.log(t0)
        if abs(log_rhs - log_lhs) <= 1e-10 * max(1.0, abs(log_lhs), abs(log_rhs)):
            num_f = Fraction(r) ** 3 - 2 * Fraction(t0)
            return (1 if num_f > 0 else (-1 if num_f < 0 else 0)) * _sign(t1)
        return (1 if log_rhs > log_lhs else -1) * _sign(t1)
    a, b = abs(t0), abs(t1)
    la, lb, ln_r = math.log(a), math.log(b), math.log(r)
    if key == "rank-38":
        return -_sign(la) * _sign(lb)
    simple_derivs = {
        "rank-1": (-(2.0 * ln_r + 2.0 * lb + 1.0), max(1.0, abs(2.0 * ln_r), abs(2.0 * lb)), lambda rd, ad, bd: Decimal(-2) * (rd * bd).ln() - Decimal(1), _sign(t0)),
        "rank-3": (-2.0 * r * ln_r - (2.0 * la + 1.0) * r - lb, max(1.0, abs(r * ln_r), abs(r * la), abs(r), abs(lb)), lambda rd, ad, bd: Decimal(-2) * rd * (ad * rd).ln() - rd - bd.ln(), 1),
        "rank-4": (-2.0 * r * ln_r - r - lb, max(1.0, abs(r * ln_r), abs(r), abs(lb)), lambda rd, ad, bd: Decimal(-2) * rd * rd.ln() - rd - bd.ln(), _sign(t0)),
        "rank-5": (-2.0 * ln_r - la - 2.0, max(1.0, abs(2.0 * ln_r), abs(la)), lambda rd, ad, bd: Decimal(-2) * rd.ln() - ad.ln() - Decimal(2), _sign(t1)),
        "rank-6": (2.0 / r - lb, max(1.0, 2.0 / r, abs(lb)), lambda rd, ad, bd: Decimal(2) / rd - bd.ln(), _sign(t0)),
        "rank-7": (1.0 / r - la, max(1.0, 1.0 / r, abs(la)), lambda rd, ad, bd: Decimal(1) / rd - ad.ln(), _sign(t1)),
        "rank-8": (1.0 / r - 2.0 * la * r - lb, max(1.0, 1.0 / r, abs(2.0 * la * r), abs(lb)), lambda rd, ad, bd: Decimal(1) / rd - Decimal(2) * ad.ln() * rd - bd.ln(), 1),
        "rank-9": (ln_r + 1.0 - 2.0 * la * r - lb, max(1.0, abs(ln_r), abs(2.0 * la * r), abs(lb)), lambda rd, ad, bd: rd.ln() + Decimal(1) - Decimal(2) * ad.ln() * rd - bd.ln(), 1),
        "rank-10": (1.0 / r - lb, max(1.0, 1.0 / r, abs(lb)), lambda rd, ad, bd: Decimal(1) / rd - bd.ln(), _sign(t0)),
        "rank-49": (lb * (ln_r + la) - 1.0 / r, max(1.0, abs(lb) * max(1.0, abs(ln_r), abs(la)), 1.0 / r), lambda rd, ad, bd: bd.ln() * (rd * ad).ln() - Decimal(1) / rd, 1),
        "rank-50": (1.0 / r - lb * (ln_r - la), max(1.0, 1.0 / r, abs(lb) * max(1.0, abs(ln_r), abs(la))), lambda rd, ad, bd: Decimal(1) / rd - bd.ln() * (rd / ad).ln(), 1),
        "rank-53": (1.0 / r + lb * (ln_r - la), max(1.0, 1.0 / r, abs(lb) * max(1.0, abs(ln_r), abs(la))), lambda rd, ad, bd: Decimal(1) / rd + bd.ln() * (rd / ad).ln(), 1),
    }
    if key in simple_derivs:
        val, scale, fn_d, mult = simple_derivs[key]
        return _dec_sign_fallback(val, scale, lambda: fn_d(Decimal.from_float(r), Decimal.from_float(a), Decimal.from_float(b)), mult)
    if key == "rank-21":
        rlb = r * lb
        if not math.isfinite(rlb):
            return -1 if rlb > 0.0 else (1 if t0 > 0.0 else -1)
        factor = 1.0 - rlb
        if abs(factor) > 1e-10 * max(1.0, abs(rlb)):
            if _sign(factor) * _sign(t0) <= 0:
                return -1
            log_t1, log_t2 = -2.0 * ln_r, -la + math.log(abs(factor)) - rlb
            if abs(log_t2 - log_t1) > 1e-10 * max(1.0, abs(log_t1), abs(log_t2)):
                return 1 if log_t2 > log_t1 else -1
        with localcontext() as ctx:
            ctx.prec = 80
            r_d, t0_d, lb_d = Decimal.from_float(r), Decimal.from_float(t0), Decimal.from_float(b).ln()
            factor_d = Decimal(1) - r_d * lb_d
            if factor_d == 0 or ((1 if factor_d > 0 else -1) * (1 if t0_d > 0 else -1)) <= 0:
                return -1
            diff_d = Decimal(2) * r_d.ln() + abs(factor_d).ln() - r_d * lb_d - abs(t0_d).ln()
            return 1 if diff_d > 0 else (-1 if diff_d < 0 else 0)
    if lb == 0.0:
        return None if r == 1.0 else _sign(t0)
    if (rr := _sexp(r * ln_r)) is None:
        return (-_sign(t0) if (ln_r + 1.0) > 0.0 else _sign(t0)) if lb > 0.0 else _sign(t0)
    if (pwr := _sexp(rr * lb)) is None:
        return -_sign(t0) if (ln_r + 1.0) > 0.0 else _sign(t0)
    dprime = pwr * lb * rr * (ln_r + 1.0) - 1.0
    if abs(pwr - r) <= 1e-5 * max(r, pwr) or abs(dprime) <= 1e-10 * max(1.0, abs(pwr * lb * rr * (ln_r + 1.0))):
        if _rank2_denom_sign(r, b) == 0:
            return None
        with localcontext() as ctx:
            ctx.prec = 100
            r_d, b_d = Decimal.from_float(r), Decimal.from_float(b)
            rr_d = (r_d * r_d.ln()).exp()
            dp_d = (rr_d * b_d.ln()).exp() * b_d.ln() * rr_d * (r_d.ln() + Decimal(1)) - Decimal(1)
            return -_sign(t0) * (1 if dp_d > 0 else (-1 if dp_d < 0 else 0))
    return -_sign(t0) * _sign(dprime)


def _analytical_stationary_points(key: str, p: tuple[float, ...]) -> list[float]:
    if key in ("nfw-1", "einasto", "rank-38"):
        return []
    t0, t1 = p[0], p[1]
    if key == "rank-22":
        return [math.sqrt(t1)] if t1 > 0.0 else []
    if key == "rank-32":
        return [(2.0 * t0) ** (1.0 / 3.0)] if t0 > 0.0 else []
    la, lb, s2 = math.log(abs(t0)), math.log(abs(t1)), math.sqrt(2.0)
    raw = {
        "rank-1": [_sexp(-lb - 0.5), _sexp(-lb - 1.5)], "rank-2": [math.exp(-1.0), rank2_tangency_threshold()[0]],
        "rank-3": [_sexp(-la - 1.5)], "rank-4": [math.exp(-1.5)], "rank-5": [_sexp(-0.5 * la - 1.0)],
        "rank-6": [2.0 / lb] if lb > 0.0 else [], "rank-7": [1.0 / la] if la > 0.0 else [],
        "rank-8": [1.0 / math.sqrt(-2.0 * la)] if la < 0.0 else [], "rank-9": [1.0 / (2.0 * la)] if la > 0.0 else [],
        "rank-10": [1.0 / lb] if lb > 0.0 else [], "rank-49": [-1.0 / lb] if lb < 0.0 else [],
        "rank-50": [-1.0 / lb] if lb < 0.0 else [], "rank-53": [1.0 / lb] if lb > 0.0 else [],
        "rank-21": [(2.0 - s2) / lb, (2.0 + s2) / lb] if lb > 0.0 else [],
    }.get(key, [])
    return [x for x in raw if x is not None and math.isfinite(x) and x > 0.0]


def _has_upward_slope(key: str, lo: float, hi: float, params: tuple[float, ...]) -> tuple[bool, str]:
    p = _validate_model_params(key, params)
    # High-precision stationary-point resolution near zero-maximum derivative thresholds
    if key in ("rank-3", "rank-4", "rank-9", "rank-49"):
        a_v, b_v = abs(p[0]), abs(p[1])
        la_v, lb_v = math.log(a_v), math.log(b_v)
        r_star = (
            (_sexp(-la_v - 1.5) if key == "rank-3" else math.exp(-1.5)) if (key == "rank-3" or (key == "rank-4" and p[0] > 0.0))
            else (1.0 / (2.0 * la_v) if (key == "rank-9" and la_v > 0.0) else (-1.0 / lb_v if (key == "rank-49" and lb_v < 0.0) else None))
        )
        if r_star is not None and math.isfinite(r_star) and r_star > 0.0:
            ln_rs = math.log(r_star)
            g_max, scale = (
                (2.0 * r_star - lb_v, max(1.0, abs(lb_v))) if key in ("rank-3", "rank-4")
                else ((ln_rs - lb_v, max(1.0, abs(ln_rs), abs(lb_v))) if key == "rank-9" else (lb_v * (ln_rs + la_v + 1.0), max(1.0, abs(lb_v) * max(1.0, abs(ln_rs), abs(la_v)))))
            )
            if abs(g_max) <= 1e-10 * scale:
                with localcontext() as ctx:
                    ctx.prec = 80
                    la_d, lb_d = Decimal.from_float(a_v).ln(), Decimal.from_float(b_v).ln()
                    r_sd = (Decimal("-1.5").exp() / (Decimal.from_float(a_v) if key == "rank-3" else Decimal(1))) if key in ("rank-3", "rank-4") else ((Decimal(1) / (Decimal(2) * la_d)) if key == "rank-9" else (Decimal(-1) / lb_d))
                    g_md = (Decimal(2) * r_sd - lb_d) if key in ("rank-3", "rank-4") else ((r_sd.ln() - lb_d) if key == "rank-9" else (lb_d * (r_sd.ln() + la_d + Decimal(1))))
                    if g_md <= 0:
                        return False, "analytical_derivative"
                    if Decimal.from_float(lo) <= r_sd <= Decimal.from_float(hi):
                        return True, "analytical_derivative"
    elif key == "rank-21" and abs(p[1]) > 1.0:
        with localcontext() as ctx:
            ctx.prec = 70
            lo_d, hi_d, t0_d, lb_d, s2 = Decimal.from_float(lo), Decimal.from_float(hi), Decimal.from_float(p[0]), Decimal.from_float(abs(p[1])).ln(), Decimal(2).sqrt()
            for x_d in (Decimal(2) - s2, Decimal(2) + s2):
                if lo_d <= (x_d / lb_d) <= hi_d and (Decimal(-1) + (x_d * x_d * (Decimal(1) - x_d) * (-x_d).exp()) / (t0_d * lb_d * lb_d)) > 0:
                    return True, "analytical_derivative"
    poles = [x for x in find_poles_in_interval(key, hi, p) if lo < x < hi]
    pts = sorted(x for x in _analytical_stationary_points(key, p) if lo < x < hi)
    checkpoints = sorted(set([lo, *poles, *pts, hi]))
    probe_points = [lo, hi, *pts] + [math.sqrt(a_r * b_r) for a_r, b_r in zip(checkpoints[:-1], checkpoints[1:])]
    method = "analytical_derivative_and_grid" if key == "rank-2" else "analytical_derivative"
    if key == "rank-2":
        ratio = hi / lo
        probe_points.extend(lo * (ratio ** (i / 200.0)) for i in range(1, 200))
    return any(lo <= r_pt <= hi and _analytical_derivative_sign(key, r_pt, p) == 1 for r_pt in probe_points), method


def _audit_dl_katz(dl_parts: tuple[float, float, float, float, float, float], tol_str: str = "0.02") -> tuple[float, float, float, bool]:
    res_d, par_d, fun_d, katz_d, tot_d, tot_katz_d = (Decimal(str(v)) for v in dl_parts)
    tol_d = Decimal(tol_str)
    d_sum, d_katz, d_dbl = tot_d - (res_d + par_d + fun_d), tot_katz_d - (res_d + par_d + katz_d), tot_katz_d - (res_d + par_d + fun_d + katz_d)
    return float(round(d_sum, 2)) + 0.0, float(round(d_katz, 2)) + 0.0, float(round(d_dbl, 2)) + 0.0, (abs(d_dbl) <= tol_d and abs(d_katz) > tol_d)


def _safe_mass_for_audit(key: str, r_lim: float, p: tuple[float, ...]) -> float | None:
    if find_poles_in_interval(key, r_lim, p):
        return None
    try:
        return enclosed_mass(key, r_lim, p)
    except ValueError:
        return None


def audit_model(spec: HaloModelSpec) -> dict[str, Any]:
    """Audit one model across covariance, unrefitted scaling, poles, monotonicity, and mass."""
    rad_c, den_c, mono_c, tr_exp = spec.flags
    p = spec.ref_params
    rho_1, rho_mpc, rho_kpc = eval_density(spec.key, 1.0, p), eval_density(spec.key, 1.0 / H_COSMO, p), eval_density(spec.key, KPC_PER_HMPC, p)

    def _cov_err(s_val: float, c_val: float) -> float | None:
        if (rp := rescale_params(spec.key, p, s_val, c_val)) is None:
            return None
        lhs, rhs = eval_density(spec.key, 0.85, p), eval_density(spec.key, 0.85 * s_val, rp)
        return None if (lhs in (None, 0.0) or rhs is None) else abs(c_val * lhs - rhs) / abs(c_val * lhs)

    grid = [0.001 * (30000.0 ** (i / 400.0)) for i in range(401)]
    grid[0], grid[-1] = 0.001, 30.0
    vals = [eval_density(spec.key, r, p) for r in grid]
    peak_r = max(((v, r) for r, v in zip(grid, vals) if v is not None), default=(None, None))[1]
    poles_0_30 = find_poles_in_interval(spec.key, 30.0, p)
    pole_free_0_30 = len(poles_0_30) == 0
    grid_up_win = grid_up_any = False
    for i in range(len(grid) - 1):
        r0, r1, v0, v1 = grid[i], grid[i + 1], vals[i], vals[i + 1]
        if not any(r0 <= r_p <= r1 for r_p in poles_0_30) and v0 is not None and v1 is not None and (v1 - v0) > 1e-12 * max(abs(v0), abs(v1)):
            grid_up_any = True
            if HSC_R_MIN <= r0 and r1 <= HSC_R_MAX:
                grid_up_win = True

    up_any, mono_method = _has_upward_slope(spec.key, 0.001, 30.0, p)
    up_win, _ = _has_upward_slope(spec.key, HSC_R_MIN, HSC_R_MAX, p)
    positive_form = _is_strictly_positive_form(spec.key, p)
    negative_any = _has_negative_density(spec.key, 0.001, 30.0, p)
    strictly_positive = (not any(v is None for v in vals)) and (not negative_any) and (positive_form or all(v is not None and v > 0.0 for v in vals))
    inner_cls, outer_class = inner_class(spec.key, p), outer_mass_class(spec.key, p)
    synth_vals = [eval_density(spec.key, r, p) for r in SYNTHETIC_3D_RADII]
    rmse_ln = None if any(v is None or v <= 0.0 for v in synth_vals) else math.sqrt(
        sum((math.log(v) - math.log(eval_density("nfw-1", r, NFW_REF_PARAMS))) ** 2 for v, r in zip(synth_vals, SYNTHETIC_3D_RADII)) / len(SYNTHETIC_3D_RADII)
    )

    m_001, m_3, m_30 = _safe_mass_for_audit(spec.key, 0.01, p), _safe_mass_for_audit(spec.key, 3.0, p), _safe_mass_for_audit(spec.key, 30.0, p)
    d_sum, d_katz, d_dbl, katz_dbl = _audit_dl_katz(spec.dl_parts, "0.02" if spec.table in ("Table 2", "Table 3", "Table 1/3") else "0.15")
    return {
        "key": spec.key, "task_id": spec.task_id, "table": spec.table, "rank": spec.rank, "formula": spec.formula,
        "ref_params": [float(v) for v in p], "complexity": spec.complexity, "total_dl": spec.dl_parts[4],
        "radial_covariant": rad_c, "density_covariant": den_c, "monomial_covariant": mono_c, "transcendental_r_exp": tr_exp,
        "full_cov_rel_err": _cov_err(1.0 / H_COSMO, 10.0), "radial_cov_rel_err": _cov_err(1.0 / H_COSMO, 1.0), "density_cov_rel_err": _cov_err(1.0, 10.0),
        "unrefitted_h_to_mpc_ratio": None if (rho_1 in (None, 0.0) or rho_mpc is None) else rho_mpc / rho_1,
        "unrefitted_kpc_ratio": None if (rho_1 in (None, 0.0) or rho_kpc is None) else rho_kpc / rho_1,
        "pole_risk": spec.pole_risk, "pole_free_on_0_30": pole_free_0_30,
        "negative_on_0p001_30": negative_any, "grid_negative_on_0p001_30": any(v is not None and v < 0.0 for v in vals),
        "underflowed_on_grid": positive_form and any(v == 0.0 for v in vals),
        "physically_viable": strictly_positive and (not up_any) and pole_free_0_30 and (spec.pole_risk == "none") and (outer_class in ("finite", "div_log")),
        "monotonicity_method": mono_method, "upward_in_hsc_window": up_win, "upward_anywhere_0p001_30": up_any,
        "grid_upward_in_hsc_window": grid_up_win, "grid_upward_anywhere_0p001_30": grid_up_any, "grid_peak_r": peak_r,
        "inner_class": inner_cls, "outer_mass_class": outer_class, "rmse_ln_vs_nfw": rmse_ln,
        "rho_0p01": eval_density(spec.key, 0.01, p), "rho_0p3": eval_density(spec.key, 0.3, p),
        "rho_3p0": eval_density(spec.key, 3.0, p), "rho_10p0": eval_density(spec.key, 10.0, p),
        "mass_0p01": m_001, "mass_3p0": m_3, "mass_30p0": m_30,
        "mass_ratio_30_to_3": None if (m_3 in (None, 0.0) or m_30 is None) else m_30 / m_3,
        "dl_sum_diff": d_sum, "dl_katz_sum_diff": d_katz, "dl_katz_double_diff": d_dbl, "katz_double_counted": katz_dbl,
    }


def audit_table1_forensic() -> list[dict[str, Any]]:
    nfw = MODEL_BY_KEY["nfw-1"]
    entries = [(nfw.key, nfw.rank, nfw.formula, nfw.complexity, nfw.dl_parts, True)] + [(*row, False) for row in TABLE1_EXTRA_FORENSIC_ROWS]
    rows: list[dict[str, Any]] = []
    for key, rank, formula, comp, (res, par, fun, katz, tot, tot_katz), modeled in entries:
        rec_tot, rec_katz = round(res + par + fun, 2) + 0.0, round(res + par + katz, 2) + 0.0
        d_tot, d_katz = round(tot - rec_tot, 2) + 0.0, round(tot_katz - rec_katz, 2) + 0.0
        sw_tot, sw_katz = round(tot - rec_katz, 2) + 0.0, round(tot_katz - rec_tot, 2) + 0.0
        rows.append({
            "key": key, "rank": rank, "formula": formula, "complexity": comp, "modeled_in_benchmark": modeled,
            "printed_total": tot, "recomputed_total": rec_tot, "printed_total_katz": tot_katz, "recomputed_total_katz": rec_katz,
            "dl_sum_diff": d_tot, "dl_katz_sum_diff": d_katz, "swap_total_diff": sw_tot, "swap_total_katz_diff": sw_katz,
            "columns_swapped": abs(sw_tot) <= 0.15 and abs(sw_katz) <= 0.15 and (abs(d_tot) > 0.15 or abs(d_katz) > 0.15),
        })
    return rows


def audit_table2_katz() -> list[dict[str, Any]]:
    entries = [(m.key, m.rank, m.formula, m.complexity, m.dl_parts, True) for m in MODELS if m.table == "Table 2"] + [(*row, False) for row in TABLE2_EXTRA_FORENSIC_ROWS]
    return [
        {
            "key": key, "rank": rank, "formula": formula, "complexity": comp, "registered_in_hsc_halo": reg,
            "printed_fun": dl_p[2], "printed_total": dl_p[4], "printed_total_katz": dl_p[5],
            "dl_sum_diff": d[0], "dl_katz_sum_diff": d[1], "dl_katz_double_diff": d[2], "katz_double_counted": d[3],
        }
        for key, rank, formula, comp, dl_p, reg in entries
        for d in (_audit_dl_katz(dl_p, "0.02"),)
    ]


def build_benchmark() -> dict[str, Any]:
    """Run the unified 17-ESR + 2-baseline benchmark and constructive pole witnesses."""
    rows = [audit_model(spec) for spec in MODELS]
    esr = [r for r in rows if r["key"].startswith("rank-")]
    baselines = [r for r in rows if not r["key"].startswith("rank-")]
    table1_forensic, table2_forensic = audit_table1_forensic(), audit_table2_katz()
    t2_inflated_funs = [r["printed_fun"] for r in table2_forensic if r["katz_double_counted"]]
    r_crit, a_crit = rank2_tangency_threshold()
    x_b, r53_recip_t1 = 2.0 - math.sqrt(2.0), 1.0 / 4.953
    return {
        "source": "arXiv:2601.05203v1 (Martin et al. 2026, Tables 1-3, pp. 10-11)",
        "units": {
            "r": "illustrative 3D comoving h^-1 Mpc convention (h=0.7; paper specifies projected observational window in h^-1 Mpc while Fig. 4 labels plotted radii in Mpc; proper physical separation also depends on redshift 1+z)",
            "comoving_kpc_per_hmpc": KPC_PER_HMPC, "rho": "10^12 M_sun Mpc^-3", "synthetic_3d_window": [HSC_R_MIN, HSC_R_MAX],
            "synthetic_3d_probe_calibration": "hand-selected illustrative approximate frozen probes in the pole-free positive-on-window regime on the 9-point 3D NFW grid (not global unconstrained 9-point log-density RMSE minimizers; unconstrained fitting admits pole-bearing branches such as rank-2 (-0.2665, 0.1487) excluded for enclosed-mass admissibility; frozen probe counts reflect these chosen parameter vectors, not the unpublished fitted cluster profiles)",
        },
        "summary": {
            "esr_model_count": len(esr), "transcendental_r_exp_count": sum(r["transcendental_r_exp"] for r in esr),
            "radial_covariant_count": sum(r["radial_covariant"] for r in esr), "radial_non_covariant_count": sum(not r["radial_covariant"] for r in esr),
            "density_covariant_count": sum(r["density_covariant"] for r in esr), "density_non_covariant_count": sum(not r["density_covariant"] for r in esr),
            "both_covariant_count": sum(r["radial_covariant"] and r["density_covariant"] for r in esr),
            "monomial_covariant_count": sum(r["monomial_covariant"] for r in esr), "physically_viable_count": sum(r["physically_viable"] for r in esr),
            "monomial_covariant_and_physically_viable_count": sum(r["monomial_covariant"] and r["physically_viable"] for r in esr),
            "baselines_monomial_covariant_and_physically_viable_count": sum(r["monomial_covariant"] and r["physically_viable"] for r in baselines),
            "upward_turn_anywhere_count": sum(r["upward_anywhere_0p001_30"] for r in esr), "upward_turn_in_hsc_window_count": sum(r["upward_in_hsc_window"] for r in esr),
            "outer_mass_divergent_or_neg_count": sum(r["outer_mass_class"] != "finite" for r in esr),
            "table1_total_katz_swapped_rows": [r["key"] for r in table1_forensic if r["columns_swapped"]],
            "table2_katz_double_count_models": [r["key"] for r in esr if r["katz_double_counted"]],
            "table2_all_printed_katz_double_count_rows": [r["key"] for r in table2_forensic if r["katz_double_counted"]],
            "table2_katz_inflation_range_nats": [min(t2_inflated_funs), max(t2_inflated_funs)],
        },
        "table1_forensic_rows": table1_forensic, "table2_forensic_rows": table2_forensic,
        "witnesses": {
            "rank2_tangency_r_crit": r_crit, "rank2_tangency_abs_t1_crit": a_crit,
            "rank2_negative_at_r_crit_t1_1p2": eval_density("rank-2", r_crit, (0.1, 1.2)),
            "rank22_poles_at_t1_0p2": [(1.0 - math.sqrt(0.2)) / 2.0, (1.0 + math.sqrt(0.2)) / 2.0],
            "rank22_double_pole_at_t1_0p25": 0.5, "rank22_pole_at_t1_0": 1.0,
            "rank22_pole_at_t1_neg1": (1.0 + math.sqrt(5.0)) / 2.0,
            "rank22_negative_at_r_0p5_t1_0p2": eval_density("rank-22", 0.5, (1.0, 0.2)),
            "rank32_ref_zero_crossing_r": abs(MODEL_BY_KEY["rank-32"].ref_params[0]) ** (1.0 / 3.0),
            "rank32_ref_negative_at_r_10": eval_density("rank-32", 10.0),
            "rank38_tends_to_zero_at_2_2_r10": eval_density("rank-38", 10.0, (2.0, 2.0)),
            "rank4_monotonicity_threshold_abs_t1": math.exp(2.0 * math.exp(-1.5)),
            "rank9_unit_t0_diverges_at_1_2_r10": eval_density("rank-9", 10.0, (1.0, 2.0)),
            "rank21_upward_bump_threshold_t0_lam2": (x_b ** 2) * (1.0 - x_b) * math.exp(-x_b),
            "rank21_neg_t0_window_vs_r10": [eval_density("rank-21", r_w, (-10.0, 1.2)) for r_w in (0.3, 3.0, 10.0)],
            "rank49_outer_upturn_r_2_vs_5_at_t0_1": [eval_density("rank-49", r_w, (1.0, 3.322)) for r_w in (2.0, 5.0)],
            "duplicate_rank7_rank10_max_diff": max(abs(eval_density("rank-7", r, (15.75, 0.004841)) - eval_density("rank-10", r, (0.004841, 15.75))) for r in SYNTHETIC_3D_RADII),
            "duplicate_rank50_rank53_witness_t1": r53_recip_t1,
            "duplicate_rank50_rank53_max_diff": max(abs(eval_density("rank-50", r, (0.0002335, 4.953)) - eval_density("rank-53", r, (0.0002335, r53_recip_t1))) for r in SYNTHETIC_3D_RADII),
        },
        "models": rows,
    }


def format_table(report: dict[str, Any]) -> str:
    hdr = f"{'Model':8s} {'Tbl':9s} {'PubDL':7s} | {'3DRMSE':6s} {'TrExp':5s} {'MonoC':5s} {'UpWin':5s} {'UpAny':5s} {'Inner':9s} {'MassOut':13s} {'M30/M3':8s}"
    lines = [
        f"Source: {report['source']}",
        "Synthetic 3D Benchmark (published Tables 1-3 DL left of '|' vs illustrative frozen 3D NFW RMSE & enclosed-mass diagnostics right of '|')",
        hdr, "-" * len(hdr),
    ]
    for r in report["models"]:
        mr = "None" if r["mass_ratio_30_to_3"] is None else f"{r['mass_ratio_30_to_3']:8.2f}"
        lines.append(
            f"{r['key']:8s} {r['table']:9s} {r['total_dl']:7.2f} | {r['rmse_ln_vs_nfw']:6.3f} {'YES' if r['transcendental_r_exp'] else 'no':5s} "
            f"{'YES' if r['monomial_covariant'] else 'no':5s} {'YES' if r['upward_in_hsc_window'] else 'no':5s} "
            f"{'YES' if r['upward_anywhere_0p001_30'] else 'no':5s} {r['inner_class']:9s} {r['outer_mass_class']:13s} {mr}"
        )
    s, w = report["summary"], report["witnesses"]
    lines.append(
        f"Summary: {s['esr_model_count']} ESR | TrExp={s['transcendental_r_exp_count']}/17 | "
        f"FailRad={s['radial_non_covariant_count']}/17 FailDen={s['density_non_covariant_count']}/17 BothCov={s['both_covariant_count']}/17 | "
        f"MonoCov={s['monomial_covariant_count']}/17 ({s['monomial_covariant_and_physically_viable_count']} viable) | "
        f"UpTurn={s['upward_turn_anywhere_count']}/17 ({s['upward_turn_in_hsc_window_count']}/17 in [0.3,3])"
    )
    lines.append(
        f"Witnesses: rank-2 |t1|_crit={w['rank2_tangency_abs_t1_crit']:.6f} (r={w['rank2_tangency_r_crit']:.6f}); "
        f"rank-32 zero={w['rank32_ref_zero_crossing_r']:.3f}; Tbl2 Katz dbl={s['table2_katz_double_count_models']}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="HSC Halo 17-Model Dimensional & Extrapolation Benchmark")
    parser.add_argument("--json", action="store_true", help="Emit strict JSON (allow_nan=False)")
    report = build_benchmark()
    print(json.dumps(report, indent=2, allow_nan=False) if parser.parse_args(argv).json else format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
