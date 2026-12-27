"""Exact rounding-interval bounds for effect sizes, SS_tot partitions, and discrete grids.

Each printed decimal string (up to MAX_DECIMAL_DIGITS = 200 digits) retains its
trailing zeros and represents the closed half-ULP interval
[center - half_ulp, center + half_ulp] in exact Fraction arithmetic (intersected
with [0, +inf) for standard deviations, and restricted to {0} for realized
single-observation groups n = 1). These checks test arithmetic and lattice
feasibility under display rounding only; they do not model statistical sampling
uncertainty or diagnose why a table disagrees.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
import json
import math
import re
import sys


FORMULAS = ("pooled_d", "rms_d", "population_d", "hedges_g")
MAX_DECIMAL_DIGITS = 200
_MAX_INT_MAGNITUDE = 10 ** MAX_DECIMAL_DIGITS - 1
_WALLIS_MAX_DF = 256
_MAX_REFINEMENT_PAIRS = 2048

_CLI_DESCRIPTION = (
    "Exact display-rounding bounds for two-group standardized mean differences (d), "
    "cross-partition total sums of squares (sstot), and discrete rating grids (grid)."
)
_DECIMAL = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
_UNSIGNED_INT = re.compile(r"[+]?[0-9]+")
_SIGNED_INT = re.compile(r"[+-]?[0-9]+")
_PI_CACHE: dict[int, tuple[Fraction, Fraction]] = {}


class BudgetLimitError(RuntimeError):
    """Raised when input precision, search work, or serialization budget is exceeded."""


def _require_int(value: object, name: str, *, minimum: int | None = None) -> int:
    if type(value) is not int:
        raise ValueError(f"{name} must be an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    if abs(value) > _MAX_INT_MAGNITUDE:
        raise BudgetLimitError(
            f"{name} exceeds supported {MAX_DECIMAL_DIGITS}-digit integer limit"
        )
    return value


def _validate_label(label: object, seen: set[str]) -> str:
    if not isinstance(label, str) or not label.isprintable() or not label.strip() or label in seen:
        raise ValueError("labels must be printable, nonblank and unique")
    seen.add(label)
    return label


def _count_ascii_digits(text: str) -> int:
    whole, _, frac = text.lstrip("+-").partition(".")
    return len(whole) + len(frac)


def _interval(text: object) -> tuple[Fraction, Fraction]:
    if not isinstance(text, str) or not _DECIMAL.fullmatch(text):
        raise ValueError("use finite decimal text, retaining printed digits")
    digit_count = _count_ascii_digits(text)
    if digit_count > MAX_DECIMAL_DIGITS:
        raise BudgetLimitError(
            f"decimal precision ({digit_count} digits) exceeds supported "
            f"{MAX_DECIMAL_DIGITS}-digit limit"
        )
    center = Fraction(text)
    decimals = len(text.partition(".")[2])
    radius = Fraction(1, 2 * 10 ** decimals)
    return center - radius, center + radius


def _sd_interval(text: object) -> tuple[Fraction, Fraction]:
    raw_lo, raw_hi = _interval(text)
    if isinstance(text, str) and text.startswith("-"):
        raise ValueError("standard deviation text must be nonnegative")
    if Fraction(text) < 0:
        raise ValueError("standard deviation text must be nonnegative")
    return max(Fraction(0), raw_lo), raw_hi


def _group_sd_interval(n_g: int, sd_text: object) -> tuple[Fraction, Fraction]:
    """Return admissible SD bounds for a group of size `n_g`.

    A realized single-observation group (`n_g == 1`) has zero within-group sum
    of squares identically, so its `ddof=0` SD is strictly 0.
    """
    s_lo, s_hi = _sd_interval(sd_text)
    if n_g == 1:
        if s_lo > 0:
            raise ValueError(
                "single-observation group (n=1) requires a printed SD interval containing 0"
            )
        return Fraction(0), Fraction(0)
    return s_lo, s_hi


def _signed_square(x: Fraction) -> Fraction:
    return x * abs(x)


def _arctan_bounds(inv_x: int, pairs: int) -> tuple[Fraction, Fraction]:
    total = Fraction(0)
    power = inv_x
    step = inv_x * inv_x
    for k in range(pairs):
        total += Fraction(1, (4 * k + 1) * power)
        power *= step
        total -= Fraction(1, (4 * k + 3) * power)
        power *= step
    rem = Fraction(1, (4 * pairs + 1) * power)
    return total, total + rem


def _pi_bounds(pairs: int = 16) -> tuple[Fraction, Fraction]:
    cached = _PI_CACHE.get(pairs)
    if cached is not None:
        return cached
    a5_lo, a5_hi = _arctan_bounds(5, pairs)
    a239_lo, a239_hi = _arctan_bounds(239, pairs)
    bounds = (16 * a5_lo - 4 * a239_hi, 16 * a5_hi - 4 * a239_lo)
    _PI_CACHE[pairs] = bounds
    return bounds


def _watson_cf_convergent(df: int, depth: int) -> Fraction:
    """Stieltjes continued-fraction convergent for J(df)^2 (df >= 2); see Nanjundiah (1971, p. 746, Eq. I).

    4 * df * J(df)^2 = m + 2 / (m + 3^2 / (m + 5^2 / (m + ...))), m = 4 * df - 6 >= 2.
    All partial numerators and denominators are positive, so even `depth` gives
    a strict rational lower bound and odd `depth` gives a strict upper bound.
    """
    m = Fraction(4 * df - 6)
    acc = Fraction(0)
    for j in range(depth, 0, -1):
        num = Fraction(2) if j == 1 else Fraction((2 * j - 1) ** 2)
        acc = num / (m + acc)
    return (m + acc) / (4 * df)


def _hedges_j_squared_bounds(df: int, pairs: int = 16) -> tuple[Fraction, Fraction]:
    """Rigorous rational [lo, hi] enclosing J(df)^2 = (Gamma(df/2) / (sqrt(df/2) Gamma((df-1)/2)))^2."""
    if df > _WALLIS_MAX_DF:
        depth_k = max(4, pairs // 4)
        return (
            _watson_cf_convergent(df, 2 * depth_k),
            _watson_cf_convergent(df, 2 * depth_k + 1),
        )
    pi_lo, pi_hi = _pi_bounds(pairs)
    k = df // 2
    if df % 2 == 0:
        c_even = Fraction(4 ** (k - 1), math.comb(2 * k - 2, k - 1)) ** 2 / k
        return c_even / pi_hi, c_even / pi_lo
    c_odd = Fraction(2, df) * Fraction(k * math.comb(2 * k, k), 4 ** k) ** 2
    return c_odd * pi_lo, c_odd * pi_hi


def _scale_signed_square(val: Fraction, factor_lo: Fraction, factor_hi: Fraction) -> tuple[Fraction, Fraction]:
    """Return [lo, hi] in signed order (lo <= true <= hi) for val * factor."""
    if val > 0:
        return val * factor_lo, val * factor_hi
    if val < 0:
        return val * factor_hi, val * factor_lo
    return Fraction(0), Fraction(0)


def _inward_unscale_signed_square_interval(
    ss_lo: Fraction,
    ss_hi: Fraction,
    factor_lo: Fraction,
    factor_hi: Fraction,
) -> tuple[Fraction, Fraction]:
    """Return inward [raw_lo, raw_hi] such that raw in [raw_lo, raw_hi] => raw * factor in [ss_lo, ss_hi]."""
    if ss_lo > 0:
        raw_lo = ss_lo / factor_lo
    elif ss_lo < 0:
        raw_lo = ss_lo / factor_hi
    else:
        raw_lo = Fraction(0)

    if ss_hi > 0:
        raw_hi = ss_hi / factor_hi
    elif ss_hi < 0:
        raw_hi = ss_hi / factor_lo
    else:
        raw_hi = Fraction(0)
    return raw_lo, raw_hi


def _signed_sqrt_bounds(signed_sq: Fraction, digits: int = 12) -> tuple[Fraction, Fraction]:
    """Outward rational enclosure [lo, hi] of sgn(signed_sq) * sqrt(|signed_sq|) without floats."""
    if signed_sq == 0:
        return Fraction(0), Fraction(0)
    q = abs(signed_sq)
    num, den = q.numerator, q.denominator
    r_num = math.isqrt(num)
    r_den = math.isqrt(den)
    if r_num * r_num == num and r_den * r_den == den:
        exact = Fraction(r_num, r_den)
        if signed_sq < 0:
            exact = -exact
        return exact, exact
    scale = 10 ** digits
    k = math.isqrt((num * scale * scale) // den)
    if signed_sq > 0:
        return Fraction(k, scale), Fraction(k + 1, scale)
    return -Fraction(k + 1, scale), -Fraction(k, scale)


def _formula_variance(
    formula: str,
    n1: int,
    n2: int,
    s1: Fraction,
    s2: Fraction,
) -> Fraction:
    if formula in ("pooled_d", "hedges_g"):
        return ((n1 - 1) * s1 * s1 + (n2 - 1) * s2 * s2) / (n1 + n2 - 2)
    if formula == "population_d":
        return (n1 * s1 * s1 + n2 * s2 * s2) / (n1 + n2)
    if formula == "rms_d":
        return (s1 * s1 + s2 * s2) / 2
    raise ValueError(f"unsupported formula: {formula}")


def _point_signed_square_enclosure(
    formula: str,
    n1: int,
    n2: int,
    point: tuple[Fraction, Fraction, Fraction, Fraction],
    pairs: int = 16,
) -> tuple[Fraction, Fraction]:
    m1, s1, m2, s2 = point
    var = _formula_variance(formula, n1, n2, s1, s2)
    raw = _signed_square(m1 - m2) / var
    if formula != "hedges_g":
        return raw, raw
    j2_lo, j2_hi = _hedges_j_squared_bounds(n1 + n2 - 2, pairs)
    return _scale_signed_square(raw, j2_lo, j2_hi)


def _interpolate_point(
    p0: tuple[Fraction, Fraction, Fraction, Fraction],
    p1: tuple[Fraction, Fraction, Fraction, Fraction],
    lam: Fraction,
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    return (
        p0[0] + lam * (p1[0] - p0[0]),
        p0[1] + lam * (p1[1] - p0[1]),
        p0[2] + lam * (p1[2] - p0[2]),
        p0[3] + lam * (p1[3] - p0[3]),
    )


def _means_for_delta(
    m1_bounds: tuple[Fraction, Fraction],
    m2_bounds: tuple[Fraction, Fraction],
    delta_target: Fraction,
) -> tuple[Fraction, Fraction]:
    m1_lo, m1_hi = m1_bounds
    m2_lo, m2_hi = m2_bounds
    delta_lo = m1_lo - m2_hi
    span = (m1_hi - m1_lo) + (m2_hi - m2_lo)
    lam = Fraction(0) if span == 0 else (delta_target - delta_lo) / span
    if lam < 0:
        lam = Fraction(0)
    elif lam > 1:
        lam = Fraction(1)
    return m1_lo + lam * (m1_hi - m1_lo), m2_hi - lam * (m2_hi - m2_lo)


def _try_fixed_sd_witness(
    formula: str,
    n1: int,
    n2: int,
    m1_bounds: tuple[Fraction, Fraction],
    m2_bounds: tuple[Fraction, Fraction],
    s1_fixed: Fraction,
    s2_fixed: Fraction,
    rep_ss_lo: Fraction,
    rep_ss_hi: Fraction,
    pairs: int,
) -> tuple[Fraction, Fraction, Fraction, Fraction] | None:
    var_f = _formula_variance(formula, n1, n2, s1_fixed, s2_fixed)
    if var_f <= 0:
        return None
    delta_lo = m1_bounds[0] - m2_bounds[1]
    delta_hi = m1_bounds[1] - m2_bounds[0]
    dss_reach_lo = _signed_square(delta_lo)
    dss_reach_hi = _signed_square(delta_hi)

    cur_pairs = pairs
    while True:
        if formula == "hedges_g":
            j2_lo, j2_hi = _hedges_j_squared_bounds(n1 + n2 - 2, cur_pairs)
            raw_lo, raw_hi = _inward_unscale_signed_square_interval(
                rep_ss_lo, rep_ss_hi, j2_lo, j2_hi
            )
            req_dss_lo = raw_lo * var_f
            req_dss_hi = raw_hi * var_f
        else:
            req_dss_lo = rep_ss_lo * var_f
            req_dss_hi = rep_ss_hi * var_f

        ov_lo = max(dss_reach_lo, req_dss_lo)
        ov_hi = min(dss_reach_hi, req_dss_hi)
        if ov_lo <= ov_hi:
            break
        if formula != "hedges_g":
            return None
        # Check whether outward bounds also exclude overlap at this SD pair.
        j2_lo, j2_hi = _hedges_j_squared_bounds(n1 + n2 - 2, cur_pairs)
        out_lo, _ = _scale_signed_square(dss_reach_lo / var_f, j2_lo, j2_hi)
        _, out_hi = _scale_signed_square(dss_reach_hi / var_f, j2_lo, j2_hi)
        if out_hi < rep_ss_lo or out_lo > rep_ss_hi:
            return None
        if cur_pairs >= _MAX_REFINEMENT_PAIRS:
            return None
        cur_pairs *= 2

    target_dss = (ov_lo + ov_hi) / 2
    for digits in range(12, MAX_DECIMAL_DIGITS + 60, 12):
        cand_lo, cand_hi = _signed_sqrt_bounds(target_dss, digits=digits)
        for delta_cand in (cand_lo, cand_hi, (cand_lo + cand_hi) / 2):
            if delta_cand < delta_lo or delta_cand > delta_hi:
                continue
            m1_c, m2_c = _means_for_delta(m1_bounds, m2_bounds, delta_cand)
            pt = (m1_c, s1_fixed, m2_c, s2_fixed)
            c_lo, c_hi = _point_signed_square_enclosure(formula, n1, n2, pt, cur_pairs)
            if rep_ss_lo <= c_lo and c_hi <= rep_ss_hi:
                return pt
    return None


def _construct_d_witness(
    formula: str,
    n1: int,
    n2: int,
    m1_bounds: tuple[Fraction, Fraction],
    s1_bounds: tuple[Fraction, Fraction],
    m2_bounds: tuple[Fraction, Fraction],
    s2_bounds: tuple[Fraction, Fraction],
    corner_lo: tuple[Fraction, Fraction, Fraction, Fraction],
    corner_hi: tuple[Fraction, Fraction, Fraction, Fraction],
    rep_lo: Fraction,
    rep_hi: Fraction,
    rep_ss_lo: Fraction,
    rep_ss_hi: Fraction,
    pairs: int,
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    # 1. Exact analytical corners and segment midpoint.
    for candidate in (
        corner_lo,
        corner_hi,
        _interpolate_point(corner_lo, corner_hi, Fraction(1, 2)),
    ):
        c_lo, c_hi = _point_signed_square_enclosure(formula, n1, n2, candidate, pairs)
        if rep_ss_lo <= c_lo and c_hi <= rep_ss_hi:
            return candidate

    # 2. O(1) linear mean solve when an equal positive SD lies in both SD boxes.
    if formula in ("pooled_d", "rms_d", "population_d"):
        s_ov_lo = max(s1_bounds[0], s2_bounds[0])
        s_ov_hi = min(s1_bounds[1], s2_bounds[1])
        if s_ov_lo <= s_ov_hi and s_ov_hi > 0:
            s_common = (s_ov_lo + s_ov_hi) / 2 if s_ov_lo > 0 else s_ov_hi / 2
            delta_lo = m1_bounds[0] - m2_bounds[1]
            delta_hi = m1_bounds[1] - m2_bounds[0]
            d_ov_lo = max(delta_lo, s_common * rep_lo)
            d_ov_hi = min(delta_hi, s_common * rep_hi)
            if d_ov_lo <= d_ov_hi:
                delta_star = (d_ov_lo + d_ov_hi) / 2
                m1_star, m2_star = _means_for_delta(m1_bounds, m2_bounds, delta_star)
                pt = (m1_star, s_common, m2_star, s_common)
                c_lo, c_hi = _point_signed_square_enclosure(formula, n1, n2, pt, pairs)
                if rep_ss_lo <= c_lo and c_hi <= rep_ss_hi:
                    return pt

    # 3. Fixed-SD integer-isqrt delta solver at candidate SD pairs (compact decimal denominators).
    sd_candidates = [
        ((s1_bounds[0] + s1_bounds[1]) / 2, (s2_bounds[0] + s2_bounds[1]) / 2),
        (s1_bounds[0], s2_bounds[0]),
        (s1_bounds[1], s2_bounds[1]),
    ]
    for s1_f, s2_f in sd_candidates:
        hit = _try_fixed_sd_witness(
            formula, n1, n2, m1_bounds, m2_bounds, s1_f, s2_f, rep_ss_lo, rep_ss_hi, pairs
        )
        if hit is not None:
            return hit

    # If delta has fine precision and SD has coarse precision, bisect SD diagonal first.
    t_lo = Fraction(0)
    t_hi = Fraction(1)
    for _ in range(128):
        t_mid = (t_lo + t_hi) / 2
        s1_m = s1_bounds[0] + t_mid * (s1_bounds[1] - s1_bounds[0])
        s2_m = s2_bounds[0] + t_mid * (s2_bounds[1] - s2_bounds[0])
        hit = _try_fixed_sd_witness(
            formula, n1, n2, m1_bounds, m2_bounds, s1_m, s2_m, rep_ss_lo, rep_ss_hi, pairs
        )
        if hit is not None:
            return hit
        pt_lo = (m1_bounds[0], s1_m, m2_bounds[1], s2_m)
        pt_hi = (m1_bounds[1], s1_m, m2_bounds[0], s2_m)
        ss_a, _ = _point_signed_square_enclosure(formula, n1, n2, pt_lo, pairs)
        _, ss_b = _point_signed_square_enclosure(formula, n1, n2, pt_hi, pairs)
        span_lo = min(ss_a, ss_b)
        span_hi = max(ss_a, ss_b)
        # Larger t => larger SD => smaller |signed_square|.
        if rep_ss_hi > 0:
            if span_lo > rep_ss_hi:
                t_lo = t_mid
            else:
                t_hi = t_mid
        else:
            if span_hi < rep_ss_lo:
                t_lo = t_mid
            else:
                t_hi = t_mid

    # 4. General segment bisection fallback with dynamic budget.
    lam_lo = Fraction(0)
    lam_hi = Fraction(1)
    cur_pairs = pairs
    for _ in range(1024):
        lam_mid = (lam_lo + lam_hi) / 2
        mid_pt = _interpolate_point(corner_lo, corner_hi, lam_mid)
        c_lo, c_hi = _point_signed_square_enclosure(formula, n1, n2, mid_pt, cur_pairs)
        while c_lo < rep_ss_lo < c_hi or c_lo < rep_ss_hi < c_hi:
            if cur_pairs >= _MAX_REFINEMENT_PAIRS:
                raise BudgetLimitError(
                    "hedges_g witness isolation exceeded rational precision budget"
                )
            cur_pairs *= 2
            c_lo, c_hi = _point_signed_square_enclosure(formula, n1, n2, mid_pt, cur_pairs)
        if rep_ss_lo <= c_lo and c_hi <= rep_ss_hi:
            return mid_pt
        if c_hi < rep_ss_lo:
            lam_lo = lam_mid
        elif c_lo > rep_ss_hi:
            lam_hi = lam_mid
        else:
            if cur_pairs >= _MAX_REFINEMENT_PAIRS:
                raise BudgetLimitError(
                    "hedges_g witness isolation exceeded rational precision budget"
                )
            cur_pairs *= 2
    raise BudgetLimitError("standardized d witness isolation exceeded precision budget")


@dataclass(frozen=True)
class StandardizedFormulaResult:
    formula: str
    lower: Fraction
    upper: Fraction
    signed_square_lower: Fraction
    signed_square_upper: Fraction
    compatible: bool | None
    gap: Fraction | None
    signed_square_gap: Fraction | None
    witness: tuple[Fraction, Fraction, Fraction, Fraction] | None


@dataclass(frozen=True)
class StandardizedDResult:
    n1: int
    n2: int
    delta_lower: Fraction
    delta_upper: Fraction
    reported_lower: Fraction | None
    reported_upper: Fraction | None
    formulas: tuple[StandardizedFormulaResult, ...]

    def __getitem__(self, formula: str) -> StandardizedFormulaResult:
        for item in self.formulas:
            if item.formula == formula:
                return item
        raise KeyError(formula)

    @property
    def compatible_formulas(self) -> tuple[str, ...]:
        return tuple(item.formula for item in self.formulas if item.compatible is True)

    @property
    def incompatible_formulas(self) -> tuple[str, ...]:
        return tuple(item.formula for item in self.formulas if item.compatible is False)

    @property
    def any_compatible(self) -> bool | None:
        return (
            any(item.compatible is True for item in self.formulas)
            if self.reported_lower is not None
            else None
        )

    @property
    def all_compatible(self) -> bool | None:
        return (
            all(item.compatible is True for item in self.formulas)
            if self.reported_lower is not None
            else None
        )

    @property
    def compatible(self) -> bool | None:
        return self.any_compatible


def check_standardized_d(
    n1: int,
    mean1: str,
    sd1: str,
    n2: int,
    mean2: str,
    sd2: str,
    reported: str | None = None,
    *,
    formula: str = "all",
) -> StandardizedDResult:
    """Compute exact rounding bounds on two-group standardized mean differences.

    Evaluates one of "pooled_d", "rms_d", "population_d", "hedges_g", or "all".
    `pooled_d` and `hedges_g` (hence `all`) require `n1 >= 2` and `n2 >= 2`
    (df = n1 + n2 - 2 >= 2); `rms_d` and `population_d` require `n1 >= 1` and
    `n2 >= 1` (a group with `n == 1` has realized population SD identically 0
    and requires a printed SD interval containing 0). Standard deviations must
    stay nonnegative with strictly positive standardizer denominator across the
    entire rounding box.
    """
    if formula == "all":
        selected = FORMULAS
    elif formula in FORMULAS:
        selected = (formula,)
    else:
        raise ValueError("formula must be 'pooled_d', 'rms_d', 'population_d', 'hedges_g', or 'all'")

    min_n = 2 if ("pooled_d" in selected or "hedges_g" in selected) else 1
    _require_int(n1, "n1", minimum=min_n)
    _require_int(n2, "n2", minimum=min_n)

    m1_lo, m1_hi = _interval(mean1)
    s1_lo, s1_hi = _group_sd_interval(n1, sd1)
    m2_lo, m2_hi = _interval(mean2)
    s2_lo, s2_hi = _group_sd_interval(n2, sd2)

    if reported is not None:
        rep_lo, rep_hi = _interval(reported)
        rep_ss_lo = _signed_square(rep_lo)
        rep_ss_hi = _signed_square(rep_hi)
    else:
        rep_lo = rep_hi = None
        rep_ss_lo = rep_ss_hi = None

    delta_lo = m1_lo - m2_hi
    delta_hi = m1_hi - m2_lo

    if delta_lo > 0:
        corner_lo = (m1_lo, s1_hi, m2_hi, s2_hi)
        corner_hi = (m1_hi, s1_lo, m2_lo, s2_lo)
    elif delta_hi < 0:
        corner_lo = (m1_lo, s1_lo, m2_hi, s2_lo)
        corner_hi = (m1_hi, s1_hi, m2_lo, s2_hi)
    else:
        corner_lo = (m1_lo, s1_lo, m2_hi, s2_lo)
        corner_hi = (m1_hi, s1_lo, m2_lo, s2_lo)

    for fname in selected:
        if _formula_variance(fname, n1, n2, s1_lo, s2_lo) <= 0:
            raise ValueError("rounding interval allows zero standardizer denominator")

    results: list[StandardizedFormulaResult] = []
    for fname in selected:
        pairs = 16
        lo_out, lo_in = _point_signed_square_enclosure(fname, n1, n2, corner_lo, pairs)
        hi_in, hi_out = _point_signed_square_enclosure(fname, n1, n2, corner_hi, pairs)

        if rep_ss_lo is None or rep_ss_hi is None or rep_lo is None or rep_hi is None:
            compat = None
            ss_gap = None
            gap = None
            witness = None
            d_lo, _ = _signed_sqrt_bounds(lo_out, digits=12)
            _, d_hi = _signed_sqrt_bounds(hi_out, digits=12)
        else:
            # Refine J(df)^2 rational bounds if a reported endpoint falls inside the bracket.
            while fname == "hedges_g" and (
                (lo_out <= rep_ss_hi < lo_in) or (hi_in < rep_ss_lo <= hi_out)
            ):
                if pairs >= _MAX_REFINEMENT_PAIRS:
                    raise BudgetLimitError(
                        "hedges_g boundary comparison exceeded rational precision budget"
                    )
                pairs *= 2
                lo_out, lo_in = _point_signed_square_enclosure(fname, n1, n2, corner_lo, pairs)
                hi_in, hi_out = _point_signed_square_enclosure(fname, n1, n2, corner_hi, pairs)

            if lo_out > rep_ss_hi:
                compat = False
                ss_gap = lo_out - rep_ss_hi
                witness = None
            elif hi_out < rep_ss_lo:
                compat = False
                ss_gap = rep_ss_lo - hi_out
                witness = None
            else:
                compat = True
                ss_gap = Fraction(0)
                witness = _construct_d_witness(
                    fname,
                    n1,
                    n2,
                    (m1_lo, m1_hi),
                    (s1_lo, s1_hi),
                    (m2_lo, m2_hi),
                    (s2_lo, s2_hi),
                    corner_lo,
                    corner_hi,
                    rep_lo,
                    rep_hi,
                    rep_ss_lo,
                    rep_ss_hi,
                    pairs,
                )

            digits = max(12, len(reported.partition(".")[2]) + 6)
            d_lo, _ = _signed_sqrt_bounds(lo_out, digits=digits)
            _, d_hi = _signed_sqrt_bounds(hi_out, digits=digits)
            if not compat:
                while d_lo <= rep_hi and rep_lo <= d_hi:
                    if digits > MAX_DECIMAL_DIGITS + 120:
                        raise BudgetLimitError(
                            "outward root separation exceeded precision budget"
                        )
                    digits += 6
                    d_lo, _ = _signed_sqrt_bounds(lo_out, digits=digits)
                    _, d_hi = _signed_sqrt_bounds(hi_out, digits=digits)
                gap = d_lo - rep_hi if d_lo > rep_hi else rep_lo - d_hi
            else:
                gap = Fraction(0)

        results.append(
            StandardizedFormulaResult(
                formula=fname,
                lower=d_lo,
                upper=d_hi,
                signed_square_lower=lo_out,
                signed_square_upper=hi_out,
                compatible=compat,
                gap=gap,
                signed_square_gap=ss_gap,
                witness=witness,
            )
        )

    return StandardizedDResult(
        n1=n1,
        n2=n2,
        delta_lower=delta_lo,
        delta_upper=delta_hi,
        reported_lower=rep_lo,
        reported_upper=rep_hi,
        formulas=tuple(results),
    )


def _exact_ss_between(counts: tuple[int, ...], means: tuple[Fraction, ...], total_n: int) -> Fraction:
    weighted_sum = sum(n_g * mu_g for n_g, mu_g in zip(counts, means, strict=True))
    grand_mean = weighted_sum / total_n
    return sum(
        n_g * (mu_g - grand_mean) ** 2
        for n_g, mu_g in zip(counts, means, strict=True)
    )


def _exact_ss_tot(
    counts: tuple[int, ...],
    means: tuple[Fraction, ...],
    sds: tuple[Fraction, ...],
    total_n: int,
    ddof: int,
) -> Fraction:
    ss_within = sum(
        (n_g - ddof) * sd_g * sd_g
        for n_g, sd_g in zip(counts, sds, strict=True)
    )
    return ss_within + _exact_ss_between(counts, means, total_n)


def _min_ss_between(
    counts: tuple[int, ...],
    mean_bounds: list[tuple[Fraction, Fraction]],
    total_n: int,
) -> tuple[Fraction, tuple[Fraction, ...]]:
    """Exact global minimum of SS_between(mu) via 1D convex piecewise-quadratic sweep (O(K^2))."""
    breakpoints = sorted({ep for lo, hi in mean_bounds for ep in (lo, hi)})
    candidates: list[Fraction] = list(breakpoints)
    for j in range(len(breakpoints) - 1):
        b_lo = breakpoints[j]
        b_hi = breakpoints[j + 1]
        weight = 0
        weighted_ep = Fraction(0)
        for n_g, (lo_g, hi_g) in zip(counts, mean_bounds, strict=True):
            if hi_g <= b_lo:
                weight += n_g
                weighted_ep += n_g * hi_g
            elif lo_g >= b_hi:
                weight += n_g
                weighted_ep += n_g * lo_g
        if weight > 0:
            c_star = weighted_ep / weight
            if c_star < b_lo:
                c_star = b_lo
            elif c_star > b_hi:
                c_star = b_hi
            candidates.append(c_star)

    best_val: Fraction | None = None
    best_means: tuple[Fraction, ...] = ()
    for c in candidates:
        mu_vec = tuple(
            lo_g if c < lo_g else (hi_g if c > hi_g else c)
            for lo_g, hi_g in mean_bounds
        )
        val = _exact_ss_between(counts, mu_vec, total_n)
        if best_val is None or val < best_val:
            best_val = val
            best_means = mu_vec
    if best_val is None:
        raise ArithmeticError("empty breakpoint set in _min_ss_between")
    return best_val, best_means


def _max_ss_between(
    counts: tuple[int, ...],
    mean_bounds: list[tuple[Fraction, Fraction]],
    total_n: int,
) -> tuple[Fraction, tuple[Fraction, ...]]:
    """Exact global maximum of convex SS_between(mu) across all 2^K box vertices using int scaling."""
    common_den = 1
    for lo_g, hi_g in mean_bounds:
        common_den = math.lcm(common_den, lo_g.denominator, hi_g.denominator)
    int_lo = [int(lo_g * common_den) for lo_g, _ in mean_bounds]
    int_hi = [int(hi_g * common_den) for _, hi_g in mean_bounds]
    k = len(counts)

    best_scaled = -1
    best_mask = 0

    def visit(idx: int, mask: int, sum_ny: int, sum_ny2: int) -> None:
        nonlocal best_scaled, best_mask
        if idx == k:
            scaled = total_n * sum_ny2 - sum_ny * sum_ny
            if scaled > best_scaled:
                best_scaled = scaled
                best_mask = mask
            return
        n_g = counts[idx]
        y0 = int_lo[idx]
        visit(idx + 1, mask, sum_ny + n_g * y0, sum_ny2 + n_g * y0 * y0)
        y1 = int_hi[idx]
        if y1 != y0:
            visit(idx + 1, mask | (1 << idx), sum_ny + n_g * y1, sum_ny2 + n_g * y1 * y1)

    visit(0, 0, 0, 0)
    best_means = tuple(
        mean_bounds[i][1] if (best_mask >> i) & 1 else mean_bounds[i][0]
        for i in range(k)
    )
    return _exact_ss_between(counts, best_means, total_n), best_means


@dataclass(frozen=True)
class PartitionBounds:
    label: str
    group_count: int
    total_n: int
    ss_within_lower: Fraction
    ss_within_upper: Fraction
    ss_between_lower: Fraction
    ss_between_upper: Fraction
    ss_tot_lower: Fraction
    ss_tot_upper: Fraction
    lower_witness: tuple[tuple[Fraction, ...], tuple[Fraction, ...]]
    upper_witness: tuple[tuple[Fraction, ...], tuple[Fraction, ...]]


@dataclass(frozen=True)
class PartitionWitness:
    label: str
    means: tuple[Fraction, ...]
    sds: tuple[Fraction, ...]
    ss_tot: Fraction


@dataclass(frozen=True)
class PartitionSstotResult:
    ddof: int
    total_n: int
    partitions: tuple[PartitionBounds, ...]
    overlap_lower: Fraction
    overlap_upper: Fraction
    lower_partition: str
    upper_partition: str
    gap: Fraction
    witnesses: tuple[PartitionWitness, ...] | None
    partition_witnesses: tuple[PartitionWitness | None, ...] | None = None
    witness_status: str = "incompatible"

    @property
    def compatible(self) -> bool:
        return self.overlap_lower <= self.overlap_upper

    @property
    def shared_witness(self) -> bool | None:
        return (
            len({w.ss_tot for w in self.witnesses}) == 1
            if self.witnesses is not None
            else None
        )

    def __getitem__(self, label: str) -> PartitionBounds:
        for item in self.partitions:
            if item.label == label:
                return item
        raise KeyError(label)


def _parse_partition_groups(
    label: str,
    groups: object,
    *,
    ddof: int,
    max_groups: int,
) -> tuple[tuple[int, ...], list[tuple[Fraction, Fraction]], list[tuple[Fraction, Fraction]]]:
    if groups is None or isinstance(groups, (str, bytes)):
        raise ValueError(f"{label}: expected an iterable of (n, mean, sd) groups")
    try:
        items = list(groups)
    except TypeError as exc:
        raise ValueError(f"{label}: expected an iterable of (n, mean, sd) groups") from exc
    if len(items) < 2:
        raise ValueError(f"{label}: each partition requires at least 2 groups")
    if len(items) > max_groups:
        raise ValueError(f"{label}: partition exceeds max_groups={max_groups}")

    min_group_n = 2 if ddof == 1 else 1
    counts: list[int] = []
    mean_bounds: list[tuple[Fraction, Fraction]] = []
    sd_bounds: list[tuple[Fraction, Fraction]] = []
    for row in items:
        if not isinstance(row, (tuple, list)) or len(row) != 3:
            raise ValueError(f"{label}: expected (n, mean, sd) group tuples")
        n_g, mean_text, sd_text = row
        _require_int(n_g, "group n", minimum=min_group_n)
        counts.append(n_g)
        mean_bounds.append(_interval(mean_text))
        sd_bounds.append(_group_sd_interval(n_g, sd_text))
    return tuple(counts), mean_bounds, sd_bounds


def _compute_partition_bounds(
    label: str,
    counts: tuple[int, ...],
    mean_bounds: list[tuple[Fraction, Fraction]],
    sd_bounds: list[tuple[Fraction, Fraction]],
    ddof: int,
) -> PartitionBounds:
    total_n = sum(counts)
    sds_lo = tuple(lo for lo, _ in sd_bounds)
    sds_hi = tuple(hi for _, hi in sd_bounds)
    ss_within_lo = sum((n_g - ddof) * s * s for n_g, s in zip(counts, sds_lo, strict=True))
    ss_within_hi = sum((n_g - ddof) * s * s for n_g, s in zip(counts, sds_hi, strict=True))
    ss_between_lo, means_lo = _min_ss_between(counts, mean_bounds, total_n)
    ss_between_hi, means_hi = _max_ss_between(counts, mean_bounds, total_n)
    return PartitionBounds(
        label=label,
        group_count=len(counts),
        total_n=total_n,
        ss_within_lower=ss_within_lo,
        ss_within_upper=ss_within_hi,
        ss_between_lower=ss_between_lo,
        ss_between_upper=ss_between_hi,
        ss_tot_lower=ss_within_lo + ss_between_lo,
        ss_tot_upper=ss_within_hi + ss_between_hi,
        lower_witness=(means_lo, sds_lo),
        upper_witness=(means_hi, sds_hi),
    )


def partition_sstot_bounds(
    groups: object,
    *,
    label: str = "partition",
    ddof: int = 1,
    max_groups: int = 12,
) -> PartitionBounds:
    """Compute exact closed Fraction [SS_tot_lower, SS_tot_upper] bounds for one partition."""
    _require_int(ddof, "ddof")
    if ddof not in (0, 1):
        raise ValueError("ddof must be 0 or 1")
    _require_int(max_groups, "max_groups", minimum=2)
    if max_groups > 20:
        raise ValueError("max_groups must be <= 20")
    _validate_label(label, set())
    counts, mean_bounds, sd_bounds = _parse_partition_groups(
        label, groups, ddof=ddof, max_groups=max_groups
    )
    return _compute_partition_bounds(label, counts, mean_bounds, sd_bounds, ddof)


def _is_rational_square(value: Fraction) -> Fraction | None:
    if value < 0:
        return None
    rn = math.isqrt(value.numerator)
    rd = math.isqrt(value.denominator)
    if rn * rn == value.numerator and rd * rd == value.denominator:
        return Fraction(rn, rd)
    return None


def _solve_quadratic_on_segment(
    counts: tuple[int, ...],
    total_n: int,
    ddof: int,
    means0: tuple[Fraction, ...],
    sds0: tuple[Fraction, ...],
    means1: tuple[Fraction, ...],
    sds1: tuple[Fraction, ...],
    target: Fraction,
) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction] | None:
    f0 = _exact_ss_tot(counts, means0, sds0, total_n, ddof)
    if f0 == target:
        return means0, sds0, target
    f1 = _exact_ss_tot(counts, means1, sds1, total_n, ddof)
    if f1 == target:
        return means1, sds1, target
    means_half = tuple((a + b) / 2 for a, b in zip(means0, means1, strict=True))
    sds_half = tuple((a + b) / 2 for a, b in zip(sds0, sds1, strict=True))
    f_half = _exact_ss_tot(counts, means_half, sds_half, total_n, ddof)
    a_coef = 2 * f0 + 2 * f1 - 4 * f_half
    b_coef = 4 * f_half - 3 * f0 - f1
    c_coef = f0 - target
    if a_coef == 0 and b_coef != 0:
        lam = -c_coef / b_coef
        if 0 <= lam <= 1:
            m_w = tuple(a + lam * (b - a) for a, b in zip(means0, means1, strict=True))
            s_w = tuple(a + lam * (b - a) for a, b in zip(sds0, sds1, strict=True))
            if _exact_ss_tot(counts, m_w, s_w, total_n, ddof) == target:
                return m_w, s_w, target
    elif a_coef != 0:
        root = _is_rational_square(b_coef * b_coef - 4 * a_coef * c_coef)
        if root is not None:
            for cand in ((-b_coef + root) / (2 * a_coef), (-b_coef - root) / (2 * a_coef)):
                if 0 <= cand <= 1:
                    m_w = tuple(a + cand * (b - a) for a, b in zip(means0, means1, strict=True))
                    s_w = tuple(a + cand * (b - a) for a, b in zip(sds0, sds1, strict=True))
                    if _exact_ss_tot(counts, m_w, s_w, total_n, ddof) == target:
                        return m_w, s_w, target
    return None


def _find_exact_target_partition_witness(
    pb: PartitionBounds,
    counts: tuple[int, ...],
    mean_bounds: list[tuple[Fraction, Fraction]],
    sd_bounds: list[tuple[Fraction, Fraction]],
    ddof: int,
    target: Fraction,
    donor_pool: list[tuple[tuple[Fraction, ...], tuple[Fraction, ...]]],
) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction] | None:
    if target < pb.ss_tot_lower or target > pb.ss_tot_upper:
        return None
    if pb.ss_tot_lower == target:
        return pb.lower_witness[0], pb.lower_witness[1], pb.ss_tot_lower
    if pb.ss_tot_upper == target:
        return pb.upper_witness[0], pb.upper_witness[1], pb.ss_tot_upper

    # 1. Try transplanting candidate witnesses from identically sized partitions.
    k = len(counts)
    for cand_m, cand_s in donor_pool:
        if len(cand_m) != k or len(cand_s) != k:
            continue
        if all(lo <= v <= hi for v, (lo, hi) in zip(cand_m, mean_bounds, strict=True)) and all(
            lo <= v <= hi for v, (lo, hi) in zip(cand_s, sd_bounds, strict=True)
        ):
            if _exact_ss_tot(counts, cand_m, cand_s, pb.total_n, ddof) == target:
                return cand_m, cand_s, target

    means0, sds0 = pb.lower_witness
    means1, sds1 = pb.upper_witness

    # 2. Try coupled and decoupled 1D segments (joint, fixed-SD mean segments, fixed-mean SD segments).
    for seg_m0, seg_s0, seg_m1, seg_s1 in (
        (means0, sds0, means1, sds1),
        (means0, sds0, means1, sds0),
        (means0, sds1, means1, sds1),
        (means0, sds0, means0, sds1),
        (means1, sds0, means1, sds1),
    ):
        hit = _solve_quadratic_on_segment(
            counts, pb.total_n, ddof, seg_m0, seg_s0, seg_m1, seg_s1, target
        )
        if hit is not None:
            return hit

    # 3. Fix means at m_lo or m_hi and solve for a single active group's SD via exact rational square root.
    for fixed_m in (means0, means1):
        ss_b = _exact_ss_between(counts, fixed_m, pb.total_n)
        rem_within = target - ss_b
        if rem_within < pb.ss_within_lower or rem_within > pb.ss_within_upper:
            continue
        for base_sds in (sds0, sds1):
            base_within = sum(
                (n_g - ddof) * s_g * s_g for n_g, s_g in zip(counts, base_sds, strict=True)
            )
            for idx, (n_g, (s_lo, s_hi)) in enumerate(zip(counts, sd_bounds, strict=True)):
                weight = n_g - ddof
                if weight <= 0 or s_lo == s_hi:
                    continue
                other_within = base_within - weight * base_sds[idx] * base_sds[idx]
                needed_sq = (rem_within - other_within) / weight
                s_cand = _is_rational_square(needed_sq)
                if s_cand is not None and s_lo <= s_cand <= s_hi:
                    new_sds = tuple(
                        s_cand if j == idx else base_sds[j] for j in range(k)
                    )
                    if _exact_ss_tot(counts, fixed_m, new_sds, pb.total_n, ddof) == target:
                        return fixed_m, new_sds, target
    return None


def _proves_no_rational_sstot_witness(
    counts: tuple[int, ...],
    sd_bounds: list[tuple[Fraction, Fraction]],
    ddof: int,
    target: Fraction,
) -> bool:
    """Sound O(1) number-theoretic certificate when target SS_tot has no rational solution in Q^K."""
    if any((n_g - ddof) > 0 and lo < hi for n_g, (lo, hi) in zip(counts, sd_bounds, strict=True)):
        return False
    fixed_within = sum(
        (n_g - ddof) * lo * lo for n_g, (lo, _) in zip(counts, sd_bounds, strict=True)
    )
    rem = target - fixed_within
    if rem < 0:
        return True
    if rem == 0:
        return False
    if len(counts) == 2:
        # SS_between(m1, m2) = (n1 * n2 / (n1 + n2)) * (m1 - m2)^2 == rem.
        scaled = rem * (counts[0] + counts[1]) / (counts[0] * counts[1])
        return _is_rational_square(scaled) is None
    if len(counts) == 4 and len(set(counts)) == 1:
        # Orthogonal Hadamard transform: (m1+m2-m3-m4)^2 + (m1-m2+m3-m4)^2 + (m1-m2-m3+m4)^2 == 4*rem/n0.
        # By Legendre's three-square theorem, q = u/v is a sum of 3 rational squares iff u*v != 4^a(8b+7).
        q = Fraction(4, counts[0]) * rem
        m_int = q.numerator * q.denominator
        while m_int % 4 == 0:
            m_int //= 4
        return (m_int % 8) == 7
    return False


def _bisect_partition_witness(
    pb: PartitionBounds,
    counts: tuple[int, ...],
    ddof: int,
    ov_lo: Fraction,
    ov_hi: Fraction,
    align_tol: Fraction,
) -> tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction]:
    means0, sds0 = pb.lower_witness
    means1, sds1 = pb.upper_witness
    target = (ov_lo + ov_hi) / 2
    tol = min((ov_hi - ov_lo) / 16, align_tol)

    lam_lo = Fraction(0)
    lam_hi = Fraction(1)
    best_in_overlap: tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction] | None = None
    for _ in range(1024):
        lam_mid = (lam_lo + lam_hi) / 2
        m_mid = tuple(a + lam_mid * (b - a) for a, b in zip(means0, means1, strict=True))
        s_mid = tuple(a + lam_mid * (b - a) for a, b in zip(sds0, sds1, strict=True))
        val = _exact_ss_tot(counts, m_mid, s_mid, pb.total_n, ddof)
        if ov_lo <= val <= ov_hi:
            best_in_overlap = (m_mid, s_mid, val)
            if abs(val - target) <= tol:
                return best_in_overlap
        if val < target:
            lam_lo = lam_mid
        else:
            lam_hi = lam_mid
    if best_in_overlap is not None:
        return best_in_overlap
    raise BudgetLimitError("failed to isolate rational SS_tot witness within overlap interval")


def _align_two_partition_sstot(
    w1: tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction],
    counts1: tuple[int, ...],
    sd_bounds1: list[tuple[Fraction, Fraction]],
    w2: tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction],
    counts2: tuple[int, ...],
    sd_bounds2: list[tuple[Fraction, Fraction]],
    total_n: int,
    ddof: int,
    ov_lo: Fraction,
    ov_hi: Fraction,
) -> tuple[
    tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction],
    tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction],
]:
    """Align two compatible partitions to an exact shared rational SS_tot* via null-vector shift."""
    m1, s1, v1 = w1
    m2, s2, v2 = w2
    if v1 == v2:
        return w1, w2

    # Active groups with positive SD width (excluding pinned n_g == 1 groups whose SD is fixed at 0).
    free1 = [lo < hi for lo, hi in sd_bounds1]
    free2 = [lo < hi for lo, hi in sd_bounds2]
    weight_sum1 = sum((n_g - ddof) for n_g, is_free in zip(counts1, free1, strict=True) if is_free)
    weight_sum2 = sum((n_g - ddof) for n_g, is_free in zip(counts2, free2, strict=True) if is_free)
    if weight_sum1 == 0 or weight_sum1 != weight_sum2:
        return w1, w2

    first_free2 = free2.index(True)
    for sign2_first in (1, -1):
        signs2 = tuple(
            (sign2_first if idx == first_free2 else 1) if is_free else 0
            for idx, is_free in enumerate(free2)
        )
        signs1 = tuple(1 if is_free else 0 for is_free in free1)
        lin1 = sum(
            (n_g - ddof) * sg * sd_g
            for n_g, sg, sd_g in zip(counts1, signs1, s1, strict=True)
        )
        lin2 = sum(
            (n_g - ddof) * sg * sd_g
            for n_g, sg, sd_g in zip(counts2, signs2, s2, strict=True)
        )
        denom = 2 * (lin1 - lin2)
        if denom == 0:
            continue
        t_shift = -(v1 - v2) / denom
        new_s1 = tuple(sd_g + sg * t_shift for sd_g, sg in zip(s1, signs1, strict=True))
        new_s2 = tuple(sd_g + sg * t_shift for sd_g, sg in zip(s2, signs2, strict=True))
        in_box1 = all(
            lo <= val <= hi
            for val, (lo, hi) in zip(new_s1, sd_bounds1, strict=True)
        )
        in_box2 = all(
            lo <= val <= hi
            for val, (lo, hi) in zip(new_s2, sd_bounds2, strict=True)
        )
        if not (in_box1 and in_box2):
            continue
        shared = _exact_ss_tot(counts1, m1, new_s1, total_n, ddof)
        check2 = _exact_ss_tot(counts2, m2, new_s2, total_n, ddof)
        if shared == check2 and ov_lo <= shared <= ov_hi:
            return (m1, new_s1, shared), (m2, new_s2, check2)
    return w1, w2


def check_partition_sstot(
    partitions: object,
    *,
    ddof: int = 1,
    max_groups: int = 12,
) -> PartitionSstotResult:
    """Test whether multiple partitions of the same N observations admit a shared real SS_tot.

    `partitions` is an iterable of at least two `(label, groups)` pairs, where
    each `groups` is an iterable of `2 <= K <= max_groups` `(n, mean, sd)`
    tuples summing to the same total sample size `N`. Overlap of `SS_tot` is a
    necessary (not sufficient) condition for summary tables to arise from one
    dataset.

    When compatible (`overlap_lower <= overlap_upper`), the function attempts
    to construct exact rational witnesses inside `[overlap_lower, overlap_upper]`
    for every partition (`result.witnesses`). `result.shared_witness` is
    tri-state: `True` when a complete witness tuple is returned with one equal
    `SS_tot`, `False` when a complete witness tuple is returned with distinct
    per-partition `SS_tot` values inside the overlap, and `None` when
    incompatible or when a single-point overlap lacks a complete witness tuple.
    At a single-point overlap, `result.witness_status == "no_rational_witness"`
    means a rational solution was mathematically ruled out for at least one
    partition, whereas `result.witness_status == "unconstructed"` means the
    bounded algebraic search did not produce a complete set of witnesses even
    though a rational solution may still exist; available per-partition
    witnesses are retained in `result.partition_witnesses`.
    """
    _require_int(ddof, "ddof")
    if ddof not in (0, 1):
        raise ValueError("ddof must be 0 or 1")
    _require_int(max_groups, "max_groups", minimum=2)
    if max_groups > 20:
        raise ValueError("max_groups must be <= 20")
    if partitions is None or isinstance(partitions, (str, bytes, dict)):
        raise ValueError("expected an iterable of (label, groups) partitions")
    try:
        raw_partitions = list(partitions)
    except TypeError as exc:
        raise ValueError("expected an iterable of (label, groups) partitions") from exc
    if len(raw_partitions) < 2:
        raise ValueError("at least two partitions are required")

    seen: set[str] = set()
    parsed_specs: list[
        tuple[
            PartitionBounds,
            tuple[int, ...],
            list[tuple[Fraction, Fraction]],
            list[tuple[Fraction, Fraction]],
        ]
    ] = []
    expected_n: int | None = None

    for entry in raw_partitions:
        if not isinstance(entry, (tuple, list)) or len(entry) != 2:
            raise ValueError("expected (label, groups) partition pairs")
        label_raw, groups = entry
        label = _validate_label(label_raw, seen)
        counts, mean_bounds, sd_bounds = _parse_partition_groups(
            label, groups, ddof=ddof, max_groups=max_groups
        )
        pb = _compute_partition_bounds(label, counts, mean_bounds, sd_bounds, ddof)
        if expected_n is None:
            expected_n = pb.total_n
        elif pb.total_n != expected_n:
            raise ValueError(
                f"partition {label} has total N={pb.total_n}, expected N={expected_n}"
            )
        parsed_specs.append((pb, counts, mean_bounds, sd_bounds))

    if expected_n is None:
        raise ValueError("at least two partitions are required")

    ov_lo: Fraction | None = None
    ov_hi: Fraction | None = None
    lo_label = ""
    hi_label = ""
    for pb, _, _, _ in parsed_specs:
        if ov_lo is None or pb.ss_tot_lower > ov_lo:
            ov_lo = pb.ss_tot_lower
            lo_label = pb.label
        if ov_hi is None or pb.ss_tot_upper < ov_hi:
            ov_hi = pb.ss_tot_upper
            hi_label = pb.label

    if ov_lo is None or ov_hi is None:
        raise ArithmeticError("unreachable empty partition intersection")

    witnesses: tuple[PartitionWitness, ...] | None = None
    partition_witnesses: tuple[PartitionWitness | None, ...] | None = None
    witness_status = "incompatible"

    if ov_lo <= ov_hi:
        gap = Fraction(0)
        if all(pb.ss_tot_lower == ov_lo for pb, _, _, _ in parsed_specs):
            witnesses = tuple(
                PartitionWitness(pb.label, pb.lower_witness[0], pb.lower_witness[1], pb.ss_tot_lower)
                for pb, _, _, _ in parsed_specs
            )
            partition_witnesses = witnesses
            witness_status = "shared"
        elif all(pb.ss_tot_upper == ov_hi for pb, _, _, _ in parsed_specs):
            witnesses = tuple(
                PartitionWitness(pb.label, pb.upper_witness[0], pb.upper_witness[1], pb.ss_tot_upper)
                for pb, _, _, _ in parsed_specs
            )
            partition_witnesses = witnesses
            witness_status = "shared"
        elif ov_lo == ov_hi:
            donor_pool: list[tuple[tuple[Fraction, ...], tuple[Fraction, ...]]] = []
            for pb, _, _, _ in parsed_specs:
                donor_pool.append(pb.lower_witness)
                donor_pool.append(pb.upper_witness)
            found: list[tuple[tuple[Fraction, ...], tuple[Fraction, ...], Fraction] | None] = [
                None
            ] * len(parsed_specs)
            for _pass in range(2):
                progressed = False
                for idx, (pb, counts, mean_bounds, sd_bounds) in enumerate(parsed_specs):
                    if found[idx] is not None:
                        continue
                    hit = _find_exact_target_partition_witness(
                        pb, counts, mean_bounds, sd_bounds, ddof, ov_lo, donor_pool
                    )
                    if hit is not None:
                        found[idx] = hit
                        donor_pool.append((hit[0], hit[1]))
                        progressed = True
                if not progressed:
                    break
            partition_witnesses = tuple(
                PartitionWitness(pb.label, item[0], item[1], item[2]) if item is not None else None
                for (pb, _, _, _), item in zip(parsed_specs, found, strict=True)
            )
            if all(w is not None for w in partition_witnesses):
                witnesses = tuple(w for w in partition_witnesses if w is not None)
                witness_status = "shared"
            elif any(
                item is None and _proves_no_rational_sstot_witness(counts, sd_bounds, ddof, ov_lo)
                for (_, counts, _, sd_bounds), item in zip(parsed_specs, found, strict=True)
            ):
                witness_status = "no_rational_witness"
            else:
                witness_status = "unconstructed"
        else:
            positive_sd_half_widths = [
                (hi - lo) / 2
                for _, _, _, sds in parsed_specs
                for lo, hi in sds
                if hi > lo
            ]
            align_tol = Fraction(1, 10 ** 12)
            if positive_sd_half_widths:
                min_half = min(positive_sd_half_widths)
                align_tol = max(min(align_tol, min_half * min_half * min_half), Fraction(1, 10 ** 60))

            raw_witnesses = [
                _bisect_partition_witness(pb, counts, ddof, ov_lo, ov_hi, align_tol)
                for pb, counts, _, _ in parsed_specs
            ]
            if len(parsed_specs) == 2:
                w0, w1 = _align_two_partition_sstot(
                    raw_witnesses[0],
                    parsed_specs[0][1],
                    parsed_specs[0][3],
                    raw_witnesses[1],
                    parsed_specs[1][1],
                    parsed_specs[1][3],
                    expected_n,
                    ddof,
                    ov_lo,
                    ov_hi,
                )
                raw_witnesses = [w0, w1]
            witnesses = tuple(
                PartitionWitness(pb.label, m_w, s_w, val_w)
                for (pb, _, _, _), (m_w, s_w, val_w) in zip(parsed_specs, raw_witnesses, strict=True)
            )
            partition_witnesses = witnesses
            witness_status = (
                "shared" if len({w.ss_tot for w in witnesses}) == 1 else "per_partition"
            )
    else:
        gap = ov_lo - ov_hi

    return PartitionSstotResult(
        ddof=ddof,
        total_n=expected_n,
        partitions=tuple(pb for pb, _, _, _ in parsed_specs),
        overlap_lower=ov_lo,
        overlap_upper=ov_hi,
        lower_partition=lo_label,
        upper_partition=hi_label,
        gap=gap,
        witnesses=witnesses,
        partition_witnesses=partition_witnesses,
        witness_status=witness_status,
    )


@dataclass(frozen=True)
class DiscreteGridResult:
    n: int
    min_score: int
    max_score: int
    raters: int
    ddof: int
    mean_lower: Fraction
    mean_upper: Fraction
    sd_lower: Fraction | None
    sd_upper: Fraction | None
    sum_lower: int
    sum_upper: int
    mean_compatible: bool
    compatible: bool
    mean_gap: Fraction
    nearest_lattice_mean: Fraction
    variance_gap: Fraction | None
    witness_sum: int | None
    witness_scores: tuple[Fraction, ...] | None


def _qz_min_value(n: int, z_sum: int) -> int:
    q, rem = divmod(z_sum, n)
    return (n - rem) * q * q + rem * (q + 1) * (q + 1)


def _qz_max_value(n: int, width: int, z_sum: int) -> int:
    if z_sum == n * width:
        return n * width * width
    k, rem = divmod(z_sum, width)
    return rem * rem + k * width * width


def _build_balanced_vector(n: int, z_sum: int) -> list[int]:
    q, rem = divmod(z_sum, n)
    return [q] * (n - rem) + [q + 1] * rem


def _build_polarized_vector(n: int, width: int, z_sum: int) -> list[int]:
    if z_sum == n * width:
        return [width] * n
    k, rem = divmod(z_sum, width)
    zeros = n - 1 - k
    return [0] * zeros + [rem] + [width] * k


def _greedy_shifted_search(
    n: int,
    width: int,
    z_sum: int,
    qz_min: int,
    qz_max: int,
    target_lo: int,
    target_hi: int,
    remaining_budget: int,
) -> tuple[list[int] | None, int]:
    """Run-length greedy 1-unit polarizing search charging every transfer step against budget."""
    if target_lo <= qz_min <= target_hi:
        if n > remaining_budget:
            raise BudgetLimitError(
                "witness length n exceeds max_grid_work budget; increase --max-grid-work"
            )
        return _build_balanced_vector(n, z_sum), n
    if target_lo <= qz_max <= target_hi:
        if n > remaining_budget:
            raise BudgetLimitError(
                "witness length n exceeds max_grid_work budget; increase --max-grid-work"
            )
        return _build_polarized_vector(n, width, z_sum), n
    if width <= 1:
        return None, 0

    # Lower bound on 1-unit transfers needed: each transfer increases qz by at most 2 * (width - 1).
    max_step_gain = 2 * (width - 1)
    min_transfers = (target_lo - qz_min + max_step_gain - 1) // max_step_gain
    if min_transfers > remaining_budget:
        raise BudgetLimitError(
            "discrete grid search exceeded max_grid_work budget; increase --max-grid-work"
        )

    q, rem = divmod(z_sum, n)
    counts: dict[int, int] = {}
    if n - rem > 0:
        counts[q] = n - rem
    if rem > 0:
        counts[q + 1] = rem

    qz = qz_min
    work = 0
    while qz < target_lo:
        interior = sorted(val for val, cnt in counts.items() if cnt > 0 and 0 < val < width)
        work += max(1, len(interior))
        if work > remaining_budget:
            raise BudgetLimitError(
                "discrete grid search exceeded max_grid_work budget; increase --max-grid-work"
            )
        if not interior:
            break

        val_a = -1
        val_b = -1
        best_diff = width + 2
        for idx, v_cur in enumerate(interior):
            if counts[v_cur] >= 2:
                val_a = v_cur
                val_b = v_cur
                best_diff = 0
                break
            if idx + 1 < len(interior):
                v_next = interior[idx + 1]
                diff = v_next - v_cur
                if diff < best_diff:
                    best_diff = diff
                    val_a = v_cur
                    val_b = v_next

        if val_a < 0:
            break

        step_q = 2 * (val_b - val_a + 1)
        counts[val_a] -= 1
        if counts[val_a] == 0:
            del counts[val_a]
        counts[val_b] -= 1
        if counts[val_b] == 0:
            del counts[val_b]
        counts[val_a - 1] = counts.get(val_a - 1, 0) + 1
        counts[val_b + 1] = counts.get(val_b + 1, 0) + 1
        qz += step_q

        if target_lo <= qz <= target_hi:
            if work + n > remaining_budget:
                raise BudgetLimitError(
                    "witness length n exceeds max_grid_work budget; increase --max-grid-work"
                )
            expanded: list[int] = []
            for val in sorted(counts):
                expanded.extend([val] * counts[val])
            return expanded, work + n
        if qz > target_hi:
            return None, work
    return None, work


def _exact_dp_shifted_search(
    n: int,
    width: int,
    z_sum: int,
    qz_max: int,
    target_lo: int,
    target_hi: int,
    remaining_budget: int,
) -> tuple[list[int] | None, int, int]:
    """Exact sound-and-complete bitset DP over multisets of size <= n in {1..width} summing to z_sum.

    Returns `(witness_or_None, reachable_qz_bitmask, work_used)`.
    """
    max_k = min(n, z_sum)
    # Each bitset covers bits 0..qz_max (qz_max + 1 bits = (qz_max // 64) + 1 64-bit words).
    words_per_bitset = (qz_max // 64) + 1
    table_cells = (max_k + 1) * (z_sum + 1)
    work = max(1, min(width, z_sum)) * table_cells * words_per_bitset
    if work > remaining_budget:
        raise BudgetLimitError(
            "discrete grid search exceeded max_grid_work budget; increase --max-grid-work"
        )

    dp: list[list[int]] = [[0] * (z_sum + 1) for _ in range(max_k + 1)]
    dp[0][0] = 1
    mask_all = (1 << (qz_max + 1)) - 1

    for val in range(1, min(width, z_sum) + 1):
        val_sq = val * val
        for k in range(1, max_k + 1):
            # Minimum sum at step k that can still reach z_sum using (<= n - k) items <= width.
            s_start = max(val, k, z_sum - (n - k) * width)
            row_prev = dp[k - 1]
            row_cur = dp[k]
            for s_cur in range(s_start, z_sum + 1):
                prev_bits = row_prev[s_cur - val]
                if prev_bits:
                    row_cur[s_cur] |= (prev_bits << val_sq) & mask_all

    combined_bits = 0
    target_width = target_hi - target_lo + 1
    target_mask = (((1 << target_width) - 1) << target_lo) if target_width > 0 else 0
    hit_k = -1
    hit_q = -1
    for k in range(max_k + 1):
        bits = dp[k][z_sum]
        combined_bits |= bits
        matched = bits & target_mask
        if matched and hit_k < 0:
            lowest_bit = matched & -matched
            hit_k = k
            hit_q = lowest_bit.bit_length() - 1

    if hit_k < 0:
        return None, combined_bits, work

    if work + n > remaining_budget:
        raise BudgetLimitError(
            "witness length n exceeds max_grid_work budget; increase --max-grid-work"
        )

    # Reconstruct exact multiset from order-independent 2D reachability table.
    chosen: list[int] = []
    cur_k = hit_k
    cur_s = z_sum
    cur_q = hit_q
    while cur_k > 0:
        found = False
        for val in range(min(width, cur_s), 0, -1):
            val_sq = val * val
            if cur_q >= val_sq and ((dp[cur_k - 1][cur_s - val] >> (cur_q - val_sq)) & 1):
                chosen.append(val)
                cur_k -= 1
                cur_s -= val
                cur_q -= val_sq
                found = True
                break
        if not found:
            raise ArithmeticError("DP witness reconstruction failed")
    zeros = [0] * (n - len(chosen))
    chosen.sort()
    return zeros + chosen, combined_bits, work + n


def _nearest_set_bit_distance_var(
    bits: int,
    base_offset: int,
    s_total: int,
    n: int,
    ddof: int,
    raters: int,
    var_lo: Fraction,
    var_hi: Fraction,
) -> Fraction | None:
    if bits == 0:
        return None
    denom = n * (n - ddof) * raters * raters
    q_cont_lo = (s_total * s_total + denom * var_lo) / n
    q_cont_hi = (s_total * s_total + denom * var_hi) / n
    qz_floor = math.floor(q_cont_lo) - base_offset
    qz_ceil = math.ceil(q_cont_hi) - base_offset

    best_gap: Fraction | None = None
    if qz_floor >= 0:
        lower_part = bits & ((1 << (qz_floor + 1)) - 1)
        if lower_part:
            qz_low = lower_part.bit_length() - 1
            q_val = qz_low + base_offset
            var_val = Fraction(n * q_val - s_total * s_total, denom)
            gap = var_lo - var_val if var_val < var_lo else Fraction(0)
            best_gap = gap
    shift = max(0, qz_ceil)
    upper_part = bits >> shift
    if upper_part:
        lowest = upper_part & -upper_part
        qz_high = shift + (lowest.bit_length() - 1)
        q_val = qz_high + base_offset
        var_val = Fraction(n * q_val - s_total * s_total, denom)
        gap = var_val - var_hi if var_val > var_hi else Fraction(0)
        if best_gap is None or gap < best_gap:
            best_gap = gap
    return best_gap


def check_discrete_grid(
    n: int,
    min_score: int,
    max_score: int,
    mean: str,
    sd: str | None = None,
    *,
    raters: int = 1,
    ddof: int = 0,
    max_grid_work: int = 2_000_000,
) -> DiscreteGridResult:
    """Test discrete integer / multi-rater score feasibility for printed mean (and optional SD).

    Each of `n` items receives `raters` integer scores in `[min_score, max_score]`,
    so item averages lie on `(1 / raters) * Z` within `[min_score, max_score]`.
    Raises `BudgetLimitError` (not `ValueError`) if `max_grid_work` is exceeded.
    """
    _require_int(n, "n", minimum=1)
    _require_int(min_score, "min_score")
    _require_int(max_score, "max_score")
    if min_score >= max_score:
        raise ValueError("min_score must be strictly less than max_score")
    _require_int(raters, "raters", minimum=1)
    _require_int(ddof, "ddof")
    if ddof not in (0, 1):
        raise ValueError("ddof must be 0 or 1")
    _require_int(max_grid_work, "max_grid_work", minimum=1)

    mean_lo, mean_hi = _interval(mean)
    if sd is not None:
        if n <= ddof:
            raise ValueError("n must exceed ddof when sd is provided")
        sd_lo, sd_hi = _sd_interval(sd)
    else:
        sd_lo = sd_hi = None

    low_item = min_score * raters
    high_item = max_score * raters
    width = high_item - low_item
    denom_mean = n * raters

    min_total = n * low_item
    max_total = n * high_item
    sum_lo = max(min_total, math.ceil(mean_lo * denom_mean))
    sum_hi = min(max_total, math.floor(mean_hi * denom_mean))
    mean_compat = sum_lo <= sum_hi

    if not mean_compat:
        cand_sums = [
            s_cand
            for s_cand in (
                math.floor(mean_hi * denom_mean),
                math.ceil(mean_lo * denom_mean),
                min_total,
                max_total,
            )
            if min_total <= s_cand <= max_total
        ]
        best_s = cand_sums[0]
        best_dist: Fraction | None = None
        for s_cand in cand_sums:
            lat_mean = Fraction(s_cand, denom_mean)
            if lat_mean < mean_lo:
                dist = mean_lo - lat_mean
            elif lat_mean > mean_hi:
                dist = lat_mean - mean_hi
            else:
                dist = Fraction(0)
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best_s = s_cand
        if best_dist is None:
            raise ArithmeticError("no candidate lattice sum found")
        return DiscreteGridResult(
            n=n,
            min_score=min_score,
            max_score=max_score,
            raters=raters,
            ddof=ddof,
            mean_lower=mean_lo,
            mean_upper=mean_hi,
            sd_lower=sd_lo,
            sd_upper=sd_hi,
            sum_lower=sum_lo,
            sum_upper=sum_hi,
            mean_compatible=False,
            compatible=False,
            mean_gap=best_dist,
            nearest_lattice_mean=Fraction(best_s, denom_mean),
            variance_gap=None,
            witness_sum=None,
            witness_scores=None,
        )

    center_mean = Fraction(mean)
    preferred_sum = round(center_mean * denom_mean)
    if preferred_sum < sum_lo:
        preferred_sum = sum_lo
    elif preferred_sum > sum_hi:
        preferred_sum = sum_hi

    if sd_lo is None or sd_hi is None:
        if n > max_grid_work:
            raise BudgetLimitError(
                "witness length n exceeds max_grid_work budget; increase --max-grid-work"
            )
        z_sum = preferred_sum - min_total
        z_vec = _build_balanced_vector(n, z_sum)
        scores = tuple(Fraction(z_val + low_item, raters) for z_val in z_vec)
        return DiscreteGridResult(
            n=n,
            min_score=min_score,
            max_score=max_score,
            raters=raters,
            ddof=ddof,
            mean_lower=mean_lo,
            mean_upper=mean_hi,
            sd_lower=None,
            sd_upper=None,
            sum_lower=sum_lo,
            sum_upper=sum_hi,
            mean_compatible=True,
            compatible=True,
            mean_gap=Fraction(0),
            nearest_lattice_mean=Fraction(preferred_sum, denom_mean),
            variance_gap=None,
            witness_sum=preferred_sum,
            witness_scores=scores,
        )

    # Joint (mean, sd) feasibility search across feasible integer totals S.
    num_sums = sum_hi - sum_lo + 1
    if num_sums > max_grid_work:
        raise BudgetLimitError(
            "discrete grid search exceeded max_grid_work budget; increase --max-grid-work"
        )
    work_used = num_sums
    var_lo = sd_lo * sd_lo
    var_hi = sd_hi * sd_hi
    var_scale = n * (n - ddof) * raters * raters

    ordered_sums = sorted(
        range(sum_lo, sum_hi + 1),
        key=lambda s_val: (abs(s_val - preferred_sum), s_val),
    )
    best_var_gap: Fraction | None = None

    for s_val in ordered_sums:
        z_sum = s_val - min_total
        base_q = 2 * low_item * z_sum + n * low_item * low_item
        qz_min = _qz_min_value(n, z_sum)
        qz_max = _qz_max_value(n, width, z_sum)

        q_req_lo = math.ceil((s_val * s_val + var_scale * var_lo) / n)
        q_req_hi = math.floor((s_val * s_val + var_scale * var_hi) / n)
        target_lo = max(qz_min, q_req_lo - base_q)
        target_hi = min(qz_max, q_req_hi - base_q)

        if (target_lo - z_sum) & 1:
            target_lo += 1
        if (target_hi - z_sum) & 1:
            target_hi -= 1

        if target_lo > target_hi:
            raw_lo = q_req_lo - base_q
            raw_hi = q_req_hi - base_q
            if raw_hi < qz_min:
                var_min = Fraction(n * (qz_min + base_q) - s_val * s_val, var_scale)
                cand_gap = var_min - var_hi
            elif raw_lo > qz_max:
                var_max = Fraction(n * (qz_max + base_q) - s_val * s_val, var_scale)
                cand_gap = var_lo - var_max
            else:
                _, bits, dp_work = _exact_dp_shifted_search(
                    n, width, z_sum, qz_max, 1, 0, max_grid_work - work_used
                )
                work_used += dp_work
                cand_gap = _nearest_set_bit_distance_var(
                    bits, base_q, s_val, n, ddof, raters, var_lo, var_hi
                )
            if cand_gap is not None and (best_var_gap is None or cand_gap < best_var_gap):
                best_var_gap = cand_gap
            continue

        greedy_hit, greedy_work = _greedy_shifted_search(
            n, width, z_sum, qz_min, qz_max, target_lo, target_hi, max_grid_work - work_used
        )
        work_used += greedy_work
        if greedy_hit is not None:
            scores = tuple(Fraction(z_val + low_item, raters) for z_val in greedy_hit)
            return DiscreteGridResult(
                n=n,
                min_score=min_score,
                max_score=max_score,
                raters=raters,
                ddof=ddof,
                mean_lower=mean_lo,
                mean_upper=mean_hi,
                sd_lower=sd_lo,
                sd_upper=sd_hi,
                sum_lower=sum_lo,
                sum_upper=sum_hi,
                mean_compatible=True,
                compatible=True,
                mean_gap=Fraction(0),
                nearest_lattice_mean=Fraction(s_val, denom_mean),
                variance_gap=Fraction(0),
                witness_sum=s_val,
                witness_scores=scores,
            )

        dp_hit, bits, dp_work = _exact_dp_shifted_search(
            n, width, z_sum, qz_max, target_lo, target_hi, max_grid_work - work_used
        )
        work_used += dp_work
        if dp_hit is not None:
            scores = tuple(Fraction(z_val + low_item, raters) for z_val in dp_hit)
            return DiscreteGridResult(
                n=n,
                min_score=min_score,
                max_score=max_score,
                raters=raters,
                ddof=ddof,
                mean_lower=mean_lo,
                mean_upper=mean_hi,
                sd_lower=sd_lo,
                sd_upper=sd_hi,
                sum_lower=sum_lo,
                sum_upper=sum_hi,
                mean_compatible=True,
                compatible=True,
                mean_gap=Fraction(0),
                nearest_lattice_mean=Fraction(s_val, denom_mean),
                variance_gap=Fraction(0),
                witness_sum=s_val,
                witness_scores=scores,
            )

        cand_gap = _nearest_set_bit_distance_var(
            bits, base_q, s_val, n, ddof, raters, var_lo, var_hi
        )
        if cand_gap is not None and (best_var_gap is None or cand_gap < best_var_gap):
            best_var_gap = cand_gap

    return DiscreteGridResult(
        n=n,
        min_score=min_score,
        max_score=max_score,
        raters=raters,
        ddof=ddof,
        mean_lower=mean_lo,
        mean_upper=mean_hi,
        sd_lower=sd_lo,
        sd_upper=sd_hi,
        sum_lower=sum_lo,
        sum_upper=sum_hi,
        mean_compatible=True,
        compatible=False,
        mean_gap=Fraction(0),
        nearest_lattice_mean=Fraction(preferred_sum, denom_mean),
        variance_gap=best_var_gap,
        witness_sum=None,
        witness_scores=None,
    )


def _parse_cli_int(text: str, flag: str, *, signed: bool = False) -> int:
    pattern = _SIGNED_INT if signed else _UNSIGNED_INT
    if not pattern.fullmatch(text):
        kind = "integer" if signed else "nonnegative integer"
        raise ValueError(f"expected a {kind} for {flag}")
    digits = len(text.lstrip("+-"))
    if digits > MAX_DECIMAL_DIGITS:
        raise BudgetLimitError(
            f"{flag} ({digits} digits) exceeds supported {MAX_DECIMAL_DIGITS}-digit limit"
        )
    return int(text)


def _parse_cli_partition(tokens: list[str]) -> tuple[str, list[tuple[int, str, str]]]:
    if len(tokens) < 3:
        raise ValueError(
            "expected --partition LABEL N1 MEAN1 SD1 N2 MEAN2 SD2 [...] "
            "(or LABEL N1,MEAN1,SD1 N2,MEAN2,SD2 [...])"
        )
    label = tokens[0]
    rest = tokens[1:]
    if all(item.count(",") == 2 for item in rest):
        groups_comma: list[tuple[int, str, str]] = []
        for item in rest:
            n_str, mean_str, sd_str = item.split(",")
            groups_comma.append((_parse_cli_int(n_str, "--partition n"), mean_str, sd_str))
        return label, groups_comma
    if len(rest) < 6 or len(rest) % 3 != 0:
        raise ValueError(
            "expected --partition LABEL followed by two or more (N MEAN SD) triples"
        )
    groups_flat: list[tuple[int, str, str]] = []
    for idx in range(0, len(rest), 3):
        n_val = _parse_cli_int(rest[idx], "--partition n")
        groups_flat.append((n_val, rest[idx + 1], rest[idx + 2]))
    return label, groups_flat


def _json_d(res: StandardizedDResult) -> dict[str, object]:
    return {
        "all_compatible": res.all_compatible,
        "any_compatible": res.any_compatible,
        "check": "d",
        "compatible": res.compatible,
        "compatible_formulas": list(res.compatible_formulas),
        "delta": [str(res.delta_lower), str(res.delta_upper)],
        "formulas": {
            item.formula: {
                "compatible": item.compatible,
                "gap": str(item.gap) if item.gap is not None else None,
                "lower": str(item.lower),
                "signed_square_gap": (
                    str(item.signed_square_gap) if item.signed_square_gap is not None else None
                ),
                "signed_square_reachable": [
                    str(item.signed_square_lower),
                    str(item.signed_square_upper),
                ],
                "upper": str(item.upper),
                "witness": [str(v) for v in item.witness] if item.witness is not None else None,
            }
            for item in res.formulas
        },
        "incompatible_formulas": list(res.incompatible_formulas),
        "n1": res.n1,
        "n2": res.n2,
        "reported": (
            [str(res.reported_lower), str(res.reported_upper)]
            if res.reported_lower is not None and res.reported_upper is not None
            else None
        ),
    }


def _json_sstot(res: PartitionSstotResult) -> dict[str, object]:
    return {
        "check": "sstot",
        "compatible": res.compatible,
        "ddof": res.ddof,
        "gap": str(res.gap),
        "lower_partition": res.lower_partition,
        "overlap": [str(res.overlap_lower), str(res.overlap_upper)] if res.compatible else None,
        "partition_witnesses": (
            [
                (
                    {
                        "label": w.label,
                        "means": [str(x) for x in w.means],
                        "sds": [str(x) for x in w.sds],
                        "ss_tot": str(w.ss_tot),
                    }
                    if w is not None
                    else None
                )
                for w in res.partition_witnesses
            ]
            if res.partition_witnesses is not None
            else None
        ),
        "partitions": [
            {
                "group_count": pb.group_count,
                "label": pb.label,
                "lower_witness": {
                    "means": [str(x) for x in pb.lower_witness[0]],
                    "sds": [str(x) for x in pb.lower_witness[1]],
                },
                "ss_between": [str(pb.ss_between_lower), str(pb.ss_between_upper)],
                "ss_tot": [str(pb.ss_tot_lower), str(pb.ss_tot_upper)],
                "ss_within": [str(pb.ss_within_lower), str(pb.ss_within_upper)],
                "total_n": pb.total_n,
                "upper_witness": {
                    "means": [str(x) for x in pb.upper_witness[0]],
                    "sds": [str(x) for x in pb.upper_witness[1]],
                },
            }
            for pb in res.partitions
        ],
        "shared_witness": res.shared_witness,
        "total_n": res.total_n,
        "upper_partition": res.upper_partition,
        "witness_status": res.witness_status,
        "witnesses": (
            [
                {
                    "label": w.label,
                    "means": [str(x) for x in w.means],
                    "sds": [str(x) for x in w.sds],
                    "ss_tot": str(w.ss_tot),
                }
                for w in res.witnesses
            ]
            if res.witnesses is not None
            else None
        ),
    }


def _json_grid(res: DiscreteGridResult) -> dict[str, object]:
    return {
        "check": "grid",
        "compatible": res.compatible,
        "ddof": res.ddof,
        "max_score": res.max_score,
        "mean": [str(res.mean_lower), str(res.mean_upper)],
        "mean_compatible": res.mean_compatible,
        "mean_gap": str(res.mean_gap),
        "min_score": res.min_score,
        "n": res.n,
        "nearest_lattice_mean": str(res.nearest_lattice_mean),
        "raters": res.raters,
        "sd": (
            [str(res.sd_lower), str(res.sd_upper)]
            if res.sd_lower is not None and res.sd_upper is not None
            else None
        ),
        "sum_bounds": [res.sum_lower, res.sum_upper],
        "variance_gap": str(res.variance_gap) if res.variance_gap is not None else None,
        "witness_scores": (
            [str(x) for x in res.witness_scores] if res.witness_scores is not None else None
        ),
        "witness_sum": res.witness_sum,
    }


def _format_d_output(res_d: StandardizedDResult, as_json: bool) -> str:
    if as_json:
        return json.dumps(_json_d(res_d), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    if res_d.compatible is None:
        header = "bounds"
    else:
        header = "compatible" if res_d.compatible else "incompatible"
    lines = [header]
    for item in res_d.formulas:
        if item.compatible is None:
            lines.append(f"{item.formula}: [{item.lower}, {item.upper}]")
        else:
            verdict = "compatible" if item.compatible else "incompatible"
            lines.append(
                f"{item.formula}: {verdict} [{item.lower}, {item.upper}] "
                f"gap={item.gap} signed_square_gap={item.signed_square_gap}"
            )
    return "\n".join(lines)


def _format_sstot_output(res_ss: PartitionSstotResult, as_json: bool) -> str:
    if as_json:
        return json.dumps(_json_sstot(res_ss), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    status = "compatible" if res_ss.compatible else "incompatible"
    lines = [
        status,
        f"total_n: {res_ss.total_n} (ddof={res_ss.ddof})",
        f"lower: {res_ss.overlap_lower} ({res_ss.lower_partition})",
        f"upper: {res_ss.overlap_upper} ({res_ss.upper_partition})",
        f"gap: {res_ss.gap}",
    ]
    if res_ss.compatible:
        lines.append(f"shared_witness: {res_ss.shared_witness}")
        lines.append(f"witness_status: {res_ss.witness_status}")
    for pb in res_ss.partitions:
        lines.append(f"{pb.label}: [{pb.ss_tot_lower}, {pb.ss_tot_upper}]")
    return "\n".join(lines)


def _format_grid_output(res_g: DiscreteGridResult, as_json: bool) -> str:
    if as_json:
        return json.dumps(_json_grid(res_g), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)
    status = "compatible" if res_g.compatible else "incompatible"
    lines = [
        status,
        f"mean_compatible: {res_g.mean_compatible}",
        f"sum_bounds: [{res_g.sum_lower}, {res_g.sum_upper}]",
        f"nearest_lattice_mean: {res_g.nearest_lattice_mean}",
        f"mean_gap: {res_g.mean_gap}",
    ]
    if res_g.variance_gap is not None:
        lines.append(f"variance_gap: {res_g.variance_gap}")
    if res_g.witness_sum is not None:
        lines.append(f"witness_sum: {res_g.witness_sum}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=_CLI_DESCRIPTION, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)

    p_d = sub.add_parser(
        "d",
        help="check two-group standardized mean difference under display rounding",
        description="Compute exact rounding bounds on two-group standardized mean differences.",
        allow_abbrev=False,
    )
    p_d.add_argument(
        "--group1",
        nargs=3,
        required=True,
        metavar=("N1", "MEAN1", "SD1"),
        help="group 1 count, printed mean, and printed SD",
    )
    p_d.add_argument(
        "--group2",
        nargs=3,
        required=True,
        metavar=("N2", "MEAN2", "SD2"),
        help="group 2 count, printed mean, and printed SD",
    )
    p_d.add_argument("--reported", help="optional printed effect size to test")
    p_d.add_argument(
        "--formula",
        choices=(*FORMULAS, "all"),
        default="all",
        help="standardization formula to evaluate (default: all)",
    )
    p_d.add_argument("--json", action="store_true", help="emit deterministic JSON")

    p_ss = sub.add_parser(
        "sstot",
        help="check cross-partition total sum of squares (SS_tot) compatibility",
        description="Intersect exact reachable SS_tot intervals across partitions of N items.",
        allow_abbrev=False,
    )
    p_ss.add_argument(
        "--partition",
        nargs="+",
        action="append",
        required=True,
        metavar="TOKEN",
        help="LABEL N1 MEAN1 SD1 N2 MEAN2 SD2 [...] (repeat for each partition)",
    )
    p_ss.add_argument(
        "--ddof",
        default="1",
        help="within-group SD degrees of freedom offset: 1 (sample, default) or 0 (population)",
    )
    p_ss.add_argument(
        "--max-groups",
        default="12",
        help="maximum groups allowed per partition (2..20, default: 12)",
    )
    p_ss.add_argument("--json", action="store_true", help="emit deterministic JSON")

    p_grid = sub.add_parser(
        "grid",
        help="check discrete integer / multi-rater score lattice feasibility",
        description="Test whether printed mean (and optional SD) are realizable on an integer rating grid.",
        allow_abbrev=False,
    )
    p_grid.add_argument("--n", required=True, help="number of rated items")
    p_grid.add_argument("--min-score", required=True, help="minimum integer score per rater")
    p_grid.add_argument("--max-score", required=True, help="maximum integer score per rater")
    p_grid.add_argument("--mean", required=True, help="printed mean decimal")
    p_grid.add_argument("--sd", help="optional printed SD decimal")
    p_grid.add_argument("--raters", default="1", help="integer ratings averaged per item (default: 1)")
    p_grid.add_argument(
        "--ddof",
        default="0",
        help="SD degrees of freedom offset: 0 (population, default) or 1 (sample)",
    )
    p_grid.add_argument(
        "--max-grid-work",
        default="2000000",
        help="maximum DP/search work budget before failing fast (default: 2000000)",
    )
    p_grid.add_argument("--json", action="store_true", help="emit deterministic JSON")

    args = parser.parse_args(argv)
    res_d: StandardizedDResult | None = None
    res_ss: PartitionSstotResult | None = None
    res_g: DiscreteGridResult | None = None
    try:
        if args.command == "d":
            n1 = _parse_cli_int(args.group1[0], "--group1 N1")
            n2 = _parse_cli_int(args.group2[0], "--group2 N2")
            res_d = check_standardized_d(
                n1,
                args.group1[1],
                args.group1[2],
                n2,
                args.group2[1],
                args.group2[2],
                args.reported,
                formula=args.formula,
            )
        elif args.command == "sstot":
            ddof_ss = _parse_cli_int(args.ddof, "--ddof")
            if ddof_ss not in (0, 1):
                raise ValueError("--ddof must be 0 or 1")
            max_grp = _parse_cli_int(args.max_groups, "--max-groups")
            parsed_parts = [_parse_cli_partition(tokens) for tokens in args.partition]
            res_ss = check_partition_sstot(
                parsed_parts,
                ddof=ddof_ss,
                max_groups=max_grp,
            )
        else:
            n_val = _parse_cli_int(args.n, "--n")
            min_sc = _parse_cli_int(args.min_score, "--min-score", signed=True)
            max_sc = _parse_cli_int(args.max_score, "--max-score", signed=True)
            raters_val = _parse_cli_int(args.raters, "--raters")
            ddof_g = _parse_cli_int(args.ddof, "--ddof")
            if ddof_g not in (0, 1):
                raise ValueError("--ddof must be 0 or 1")
            max_work = _parse_cli_int(args.max_grid_work, "--max-grid-work")
            res_g = check_discrete_grid(
                n_val,
                min_sc,
                max_sc,
                args.mean,
                args.sd,
                raters=raters_val,
                ddof=ddof_g,
                max_grid_work=max_work,
            )
    except BudgetLimitError as exc:
        print(f"{parser.prog}: budget limit exceeded: {exc}", file=sys.stderr)
        return 3
    except (ValueError, ZeroDivisionError) as exc:
        parser.error(str(exc))

    try:
        if res_d is not None:
            output = _format_d_output(res_d, args.json)
        elif res_ss is not None:
            output = _format_sstot_output(res_ss, args.json)
        elif res_g is not None:
            output = _format_grid_output(res_g, args.json)
        else:
            raise ArithmeticError("unreachable command dispatch")
    except ValueError as exc:
        print(
            f"{parser.prog}: output serialization limit exceeded: {exc}",
            file=sys.stderr,
        )
        return 3

    print(output)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    raise SystemExit(main())
