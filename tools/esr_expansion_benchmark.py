"""Unified 5-model benchmark for ESR cosmic expansion histories (arXiv:2211.11461v2).

Audits all five conjectures in catalog collection ``esr-expansion`` (p. 9,
Table I: 32 cosmic chronometers; Table II: 1,590 Pantheon+ supernovae) against
the published flat-LCDM baselines in log-space (overflow-safe through z = 1100).
All figures are conditional on treating Table I-II rounded maximum-likelihood
coefficients as exact; display-rounding sensitivity checks are also reported.
Pure stdlib, zero bare asserts, safe under ``python -I -O``.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
import json
import math
from typing import Any

LN10 = math.log(10.0)
OBS_GRID_POINTS = 401
# Adopted benchmark comparison windows [0, z_obs_max] (not raw observational ranges:
# 32 CC span 0.07 <= z <= 1.965, Moresco et al. Table 1; Pantheon+ spans ~0.001 <= z <= 2.26, Brout et al.).
BENCHMARK_WINDOW_MAX: dict[str, float] = {"CC": 2.0, "Pantheon+": 2.26}


@dataclass(frozen=True)
class FitSpec:
    task_id: str
    model_key: str
    formula: str
    dataset: str
    table: str
    rank: int
    complexity_printed: int
    complexity_tree: int
    n_unique_ops: int
    theta0: float
    theta1: float | None
    dl: tuple[float, float, float, float]  # (residuals, function, parameter, total)
    unit_covariant: bool
    high_z_regime: str


LCDM_BASELINES: dict[str, FitSpec] = {
    "CC": FitSpec("lcdm-cc", "lcdm", "theta_0 + theta_1*x^3", "CC", "Table I", 39,
                  9, 9, 4, 3164.02, 1481.71, (7.28, 12.48, 3.76, 23.51), True, "matter-x^3"),
    "Pantheon+": FitSpec("lcdm-pantheon", "lcdm", "theta_0 + theta_1*x^3", "Pantheon+", "Table II", 37,
                         9, 9, 4, 3591.09, 1773.63, (701.85, 12.48, 8.81, 723.13), True, "matter-x^3"),
}

ESR_FITS: tuple[FitSpec, ...] = (
    FitSpec("esr-expansion-i-2", "i-2", "|theta_0|^(x^theta_1)", "CC", "Table I", 2,
            5, 5, 3, 3982.43, 0.22, (7.97, 5.49, 5.24, 18.70), False, "stretched-exp-blowup"),
    FitSpec("esr-expansion-i-2", "i-2", "|theta_0|^(x^theta_1)", "Pantheon+", "Table II", 2,
            9, 5, 3, 5280.11, 0.16, (705.11, 5.49, 8.41, 719.01), False, "stretched-exp-blowup"),
    FitSpec("esr-expansion-i-3", "i-3", "theta_0*|theta_1|^(-x)", "CC", "Table I", 3,
            5, 5, 4, 1414.43, 0.31, (7.57, 6.93, 5.58, 20.08), True, "exponential-blowup"),
    FitSpec("esr-expansion-i-3", "i-3", "theta_0*|theta_1|^(-x)", "Pantheon+", "Table II", 3,
            5, 5, 4, 1694.95, 0.32, (701.79, 6.93, 10.33, 719.05), True, "exponential-blowup"),
    FitSpec("esr-expansion-i-5", "i-5", "x^2*(theta_0 + x)", "CC", "Table I", 5,
            7, 7, 4, 3881.85, None, (8.36, 9.70, 2.53, 20.60), False, "unit-locked-x^3-deficit"),
    FitSpec("esr-expansion-ii-1", "ii-1", "theta_0*x^x", "Pantheon+", "Table II", 1,
            5, 5, 4, 5345.02, None, (706.18, 6.93, 5.11, 718.22), True, "super-exp-x^x-blowup"),
    FitSpec("esr-expansion-ii-5", "ii-5", "|theta_0|^(|theta_1|^x)", "Pantheon+", "Table II", 5,
            5, 5, 3, 1898.47, 1.14, (701.88, 5.49, 12.64, 720.02), False, "double-exp-blowup"),
)

_PUBLISHED_SPECS: frozenset[FitSpec] = frozenset((*LCDM_BASELINES.values(), *ESR_FITS))


def _derive_high_z_regime(spec: FitSpec) -> str:
    """Derive the qualitative high-z asymptotic regime purely from (model_key, theta0, theta1)."""
    if not is_strictly_positive_domain(spec):
        raise ValueError(f"non-positive y(x) parameter domain for {spec.task_id}")
    k, t0, t1 = spec.model_key, spec.theta0, spec.theta1
    if k == "lcdm" and t1 is not None:
        return "constant-de-sitter" if t1 == 0.0 else "matter-x^3"
    if k == "i-2" and t1 is not None:
        if t1 == 0.0 or abs(t0) == 1.0:
            return "constant-de-sitter"
        if t1 < 0.0:
            return "asymptotic-de-sitter"
        if abs(t0) > 1.0:
            if t1 < 1.0:
                return "stretched-exp-blowup"
            if t1 == 1.0:
                return "exponential-blowup"
            return "super-exponential-blowup"
        if t1 < 1.0:
            return "stretched-exp-decay"
        if t1 == 1.0:
            return "exponential-decay"
        return "super-exponential-decay"
    if k == "i-3" and t1 is not None:
        if abs(t1) == 1.0:
            return "constant-de-sitter"
        return "exponential-blowup" if abs(t1) < 1.0 else "exponential-decay"
    if k == "i-5":
        return "unit-locked-x^3-deficit"
    if k == "ii-1":
        return "super-exp-x^x-blowup"
    if k == "ii-5" and t1 is not None:
        if t1 == 0.0 or abs(t0) == 1.0 or abs(t1) == 1.0:
            return "constant-de-sitter"
        if abs(t1) < 1.0:
            return "asymptotic-de-sitter"
        return "double-exp-blowup" if abs(t0) > 1.0 else "double-exp-decay"
    raise ValueError(f"unknown model_key: {k}")


def lambert_w0_from_log(log_z: float) -> float:
    """Solve w + ln(w) = log_z for w > 0 in log-space (overflow-free for large z)."""
    if not math.isfinite(log_z) or log_z <= 1.0:
        raise ValueError("lambert_w0_from_log requires finite log_z > 1.0")
    w = log_z - math.log(log_z)
    for _ in range(60):
        dw = (w + math.log(w) - log_z) / (1.0 + 1.0 / w)
        w -= dw
        if abs(dw) <= 1e-15 * max(1.0, abs(w)):
            return w
    raise RuntimeError("lambert_w0_from_log did not converge in log-space")


def lambert_w0(z: float) -> float:
    """Principal branch W0(z) for finite z >= 0 (overflow-free up to ~1e308)."""
    if not math.isfinite(z) or z < 0.0:
        raise ValueError("lambert_w0 requires finite z >= 0")
    if z == 0.0:
        return 0.0
    if z > 100.0:
        return lambert_w0_from_log(math.log(z))
    w = math.log(1.0 + z) if z > 1.0 else z / (1.0 + z)
    for _ in range(60):
        ew = math.exp(w)
        f, fp, fpp = w * ew - z, ew * (w + 1.0), ew * (w + 2.0)
        dw = f / (fp - f * fpp / (2.0 * fp))
        w -= dw
        if abs(dw) <= 1e-15 * max(1.0, abs(w)):
            return w
    raise RuntimeError("lambert_w0 did not converge")


def is_strictly_positive_domain(spec: FitSpec) -> bool:
    """Return True iff parameters are finite and y(x) > 0 for all physical x > 0."""
    k, t0, t1 = spec.model_key, spec.theta0, spec.theta1
    if k not in ("i-2", "i-3", "i-5", "ii-1", "ii-5", "lcdm"):
        raise ValueError(f"unknown model_key: {k}")
    if not math.isfinite(t0) or (t1 is not None and not math.isfinite(t1)):
        return False
    if k == "i-2":
        return abs(t0) > 0.0 and t1 is not None
    if k == "ii-5":
        return abs(t0) > 0.0 and t1 is not None
    if k == "i-3":
        return t0 > 0.0 and t1 is not None and abs(t1) > 0.0
    if k == "i-5":
        return t0 >= 0.0
    if k == "ii-1":
        return t0 > 0.0
    return t1 is not None and t0 >= 0.0 and t1 >= 0.0 and (t0 > 0.0 or t1 > 0.0)


def evaluate_log(spec: FitSpec, x: float) -> tuple[float, float]:
    """Return (ln y(x), s(x) = d ln y / d ln x) for finite x > 0.

    Raises ValueError for invalid x or parameter domains and OverflowError when
    float64 log-space evaluation overflows (for published ii-5, s = x * ln(1.14)
    * ln(y) overflows first at x ~ 5351.5822, before ln(y) at x ~ 5401.5928 and
    1.14^x at x ~ 5417.0200).
    """
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError("x = 1 + z must be finite and strictly positive")
    if not is_strictly_positive_domain(spec):
        raise ValueError(f"non-positive y(x) parameter domain for {spec.task_id}")
    k, t0, t1 = spec.model_key, spec.theta0, spec.theta1
    try:
        if k == "i-2" and t1 is not None:
            if t1 == 0.0:
                ln_y, s = math.log(abs(t0)), 0.0
            elif abs(t0) == 1.0:
                ln_y, s = 0.0, 0.0
            else:
                ln_t0 = math.log(abs(t0))
                log_abs_lny = math.log(abs(ln_t0)) + t1 * math.log(x)
                ln_y = math.copysign(math.exp(log_abs_lny), ln_t0)
                s = math.copysign(math.exp(math.log(abs(t1)) + log_abs_lny), t1 * ln_t0)
        elif k == "i-3" and t1 is not None:
            if abs(t1) == 1.0:
                ln_y, s = math.log(t0), 0.0
            else:
                lam = -math.log(abs(t1))
                ln_y, s = math.log(t0) + lam * x, lam * x
        elif k == "i-5":
            ln_x = math.log(x)
            if t0 == 0.0:
                ln_y, s = 3.0 * ln_x, 3.0
            else:
                ln_t0 = math.log(t0)
                m = max(ln_t0, ln_x)
                ln_y = 2.0 * ln_x + m + math.log1p(math.exp(-abs(ln_t0 - ln_x)))
                if ln_x >= ln_t0:
                    s = 2.0 + 1.0 / (1.0 + math.exp(ln_t0 - ln_x))
                else:
                    e_pos = math.exp(ln_x - ln_t0)
                    s = 2.0 + e_pos / (1.0 + e_pos)
        elif k == "ii-1":
            ln_y = math.log(t0) + x * math.log(x)
            s = x * (1.0 + math.log(x))
        elif k == "ii-5" and t1 is not None:
            if t1 == 0.0 or abs(t0) == 1.0:
                ln_y, s = 0.0, 0.0
            elif abs(t1) == 1.0:
                ln_y, s = math.log(abs(t0)), 0.0
            else:
                ln_t0 = math.log(abs(t0))
                ln_t1 = math.log(abs(t1))
                ln_abs_y_log = math.log(abs(ln_t0)) + x * ln_t1
                ln_y = math.copysign(math.exp(ln_abs_y_log), ln_t0)
                ln_abs_s = ln_abs_y_log + math.log(x) + math.log(abs(ln_t1))
                s = math.copysign(math.exp(ln_abs_s), ln_t0 * ln_t1)
        elif k == "lcdm" and t1 is not None:
            if t0 == 0.0:
                ln_y, s = math.log(t1) + 3.0 * math.log(x), 3.0
            elif t1 == 0.0:
                ln_y, s = math.log(t0), 0.0
            else:
                ln_a = math.log(t0)
                ln_b = math.log(t1) + 3.0 * math.log(x)
                if ln_b >= ln_a:
                    e_neg = math.exp(ln_a - ln_b)
                    ln_y = ln_b + math.log1p(e_neg)
                    s = 3.0 / (1.0 + e_neg)
                else:
                    diff = ln_b - ln_a
                    e_pos = math.exp(diff)
                    ln_y = ln_a + math.log1p(e_pos)
                    s = math.exp(math.log(3.0) + diff) / (1.0 + e_pos)
        else:
            raise ValueError(f"unknown model_key: {k}")
    except OverflowError as exc:
        raise OverflowError(f"log-space evaluation overflowed for {k} at x={x}") from exc
    if not (math.isfinite(ln_y) and math.isfinite(s)):
        raise OverflowError(f"non-finite log-space result for {k} at x={x}")
    return ln_y, s


def exact_x_for_slope(spec: FitSpec, target_s: float) -> float | None:
    """Solve s(x) = target_s analytically on x > 0, or return None if unattainable.

    Raises ValueError for non-positive/non-finite target_s, invalid parameter
    domains, or degenerate constant-slope models where s(x) == target_s holds
    identically on all x > 0 (e.g. target_s == 3 for i-5(theta0=0) or pure-matter
    LCDM). Constant models with s(x) == 0 everywhere (LCDM theta1 == 0, i-2 with
    theta1 == 0 or |theta0| == 1, i-3 with |theta1| == 1, ii-5 with theta1 == 0,
    |theta0| == 1, or |theta1| == 1) have no positive-slope solution and return None.
    """
    if not math.isfinite(target_s) or target_s <= 0.0:
        raise ValueError("target_s must be finite and positive")
    if not is_strictly_positive_domain(spec):
        raise ValueError(f"non-positive y(x) parameter domain for {spec.task_id}")
    k, t0, t1 = spec.model_key, spec.theta0, spec.theta1
    try:
        if k == "i-2" and t1 is not None:
            if t1 == 0.0 or abs(t0) == 1.0:
                return None
            if t1 < 0.0 or abs(t0) < 1.0:
                raise ValueError("i-2 slope inversion requires theta1 > 0 and |theta0| > 1")
            ln_x = (math.log(target_s) - math.log(t1) - math.log(math.log(abs(t0)))) / t1
            x_val = math.exp(ln_x)
        elif k == "i-3" and t1 is not None:
            lam = -math.log(abs(t1))
            if lam <= 0.0:
                return None
            x_val = target_s / lam
        elif k == "i-5":
            if t0 == 0.0:
                if target_s == 3.0:
                    raise ValueError("degenerate constant slope s(x) == 3 for i-5(theta0=0); no unique root")
                return None
            if not (2.0 < target_s < 3.0):
                return None
            x_val = t0 * ((target_s - 2.0) / (3.0 - target_s))
        elif k == "ii-1":
            if target_s > 100.0:
                w = lambert_w0_from_log(1.0 + math.log(target_s))
                x_val = target_s / w
            else:
                x_val = math.exp(lambert_w0(math.e * target_s) - 1.0)
        elif k == "ii-5" and t1 is not None:
            if t1 == 0.0 or abs(t0) == 1.0 or abs(t1) == 1.0:
                return None
            if abs(t0) < 1.0 or abs(t1) < 1.0:
                raise ValueError("ii-5 slope inversion requires |theta0| > 1 and |theta1| > 1")
            ln_t0 = math.log(abs(t0))
            ln_t1 = math.log(abs(t1))
            ln_z = math.log(target_s) - math.log(ln_t0)
            if ln_z < -37.0:
                x_val = math.exp(ln_z - math.log(ln_t1))
            elif ln_z > 4.6:
                x_val = lambert_w0_from_log(ln_z) / ln_t1
            else:
                x_val = lambert_w0(math.exp(ln_z)) / ln_t1
        elif k == "lcdm" and t1 is not None:
            if t0 == 0.0:
                if target_s == 3.0:
                    raise ValueError("degenerate constant slope s(x) == 3 for pure-matter lcdm; no unique root")
                return None
            if t1 == 0.0 or not (0.0 < target_s < 3.0):
                return None
            ln_x = (math.log(t0) - math.log(t1) + math.log(target_s) - math.log(3.0 - target_s)) / 3.0
            x_val = math.exp(ln_x)
        else:
            raise ValueError(f"unknown model_key: {k}")
    except OverflowError as exc:
        raise OverflowError(f"slope inversion overflowed for {k} at target_s={target_s}") from exc
    if not math.isfinite(x_val) or x_val <= 0.0:
        raise OverflowError(
            f"positive root underflowed/overflowed float64 range for {k} at target_s={target_s}"
        )
    return x_val


def _future_and_phantom(spec: FitSpec) -> tuple[bool, float | None, float, float, float]:
    """Return (has_phantom, phantom_x_max, w_eff_min, H_future, w_eff_future).

    Here ``w_eff_min`` is the infimum of ``w_eff(x)`` on ``x > 0``: attained at
    ``x = exp(-2)`` for ``ii-1``, and an unattained infimum approached as
    ``x -> 0+`` for models without an interior minimum.
    Valid for the published positive-domain parameter regimes and constant de Sitter
    boundaries (i-2: |t0|>1, t1>0 or constant; i-3: t0>0, 0<|t1|<=1; i-5: t0>=0;
    ii-1: t0>0; ii-5: |t0|>1, |t1|>1 or constant; lcdm: t0,t1>=0).
    Raises ValueError outside those regimes.
    """
    if not is_strictly_positive_domain(spec):
        raise ValueError(f"non-positive y(x) parameter domain for {spec.task_id}")
    k, t0, t1 = spec.model_key, spec.theta0, spec.theta1
    if k == "ii-1":
        return True, math.exp(-1.0), -1.0 - math.exp(-2.0) / 3.0, math.sqrt(t0), -1.0
    if k == "i-2":
        if t1 == 0.0:
            return False, None, -1.0, math.sqrt(abs(t0)), -1.0
        if abs(t0) == 1.0:
            return False, None, -1.0, 1.0, -1.0
        if t1 is None or t1 < 0.0 or abs(t0) < 1.0:
            raise ValueError("i-2 future/phantom diagnostic requires |theta0| > 1 and theta1 > 0")
        return False, None, -1.0, 1.0, -1.0
    if k == "i-3":
        if t1 is None or not (0.0 < abs(t1) <= 1.0):
            raise ValueError("i-3 future/phantom diagnostic requires 0 < |theta1| <= 1")
        return False, None, -1.0, math.sqrt(t0), -1.0
    if k == "i-5":
        w_fut = -1.0 / 3.0 if t0 > 0.0 else 0.0
        return False, None, w_fut, 0.0, w_fut
    if k == "ii-5":
        if t1 == 0.0 or abs(t0) == 1.0:
            return False, None, -1.0, 1.0, -1.0
        if t1 is not None and abs(t1) == 1.0:
            return False, None, -1.0, math.sqrt(abs(t0)), -1.0
        if t1 is None or abs(t0) < 1.0 or abs(t1) < 1.0:
            raise ValueError("ii-5 future/phantom diagnostic requires |theta0| > 1 and |theta1| > 1")
        return False, None, -1.0, math.sqrt(abs(t0)), -1.0
    if k == "lcdm":
        w_fut = -1.0 if t0 > 0.0 else 0.0
        return False, None, w_fut, math.sqrt(t0), w_fut
    raise ValueError(f"unknown model_key: {k}")


def exact_i3_stationary_extrema(dataset: str) -> dict[str, Any]:
    """Solve lambda*x^3 - 3*x^2 + lambda*A/B = 0 for both interior extrema of H_{i-3}/H_{LCDM}.

    Compares both interior stationary points (local maximum and local minimum of R = H_{i-3}/H_{LCDM})
    and both adopted benchmark comparison window endpoints (z = 0 and z_obs_max; CC: [0, 2],
    Pantheon+: [0, 2.26]) to establish the exact maximum relative deviation |R(z) - 1| on
    [0, z_obs_max]. Raw observational ranges are 0.07 <= z <= 1.965 for the 32 CC points
    (Moresco et al. Table 1) and ~0.001 <= z <= 2.26 for Pantheon+ (Brout et al.).
    """
    if dataset not in LCDM_BASELINES:
        raise ValueError(f"unknown dataset: {dataset}")
    spec = next(s for s in ESR_FITS if s.model_key == "i-3" and s.dataset == dataset)
    base = LCDM_BASELINES[dataset]
    if spec.theta1 is None or base.theta1 is None or base.theta1 <= 0.0:
        raise ValueError("invalid parameters for i-3 vs LCDM stationary-point analysis")
    lam = -math.log(abs(spec.theta1))
    ratio_ab = base.theta0 / base.theta1
    z_obs_max = BENCHMARK_WINDOW_MAX[dataset]
    x_obs_max = 1.0 + z_obs_max

    def poly(x: float) -> float:
        return lam * (x ** 3) - 3.0 * (x ** 2) + lam * ratio_ab

    x_turn = 2.0 / lam
    if poly(x_turn) >= 0.0:
        raise ValueError(f"no distinct interior stationary points for i-3 on {dataset}")

    def _bisect_root(lo: float, hi: float) -> float:
        f_lo = poly(lo)
        for _ in range(90):
            mid = 0.5 * (lo + hi)
            f_mid = poly(mid)
            if f_mid * f_lo <= 0.0:
                hi = mid
            else:
                lo, f_lo = mid, f_mid
        return 0.5 * (lo + hi)

    x_int_max = _bisect_root(0.0, x_turn)
    hi_min = x_turn
    while poly(hi_min) <= 0.0:
        hi_min *= 2.0
    x_int_min = _bisect_root(x_turn, hi_min)

    def _point(location: str, x_val: float) -> dict[str, Any]:
        h_ratio = math.exp(0.5 * (evaluate_log(spec, x_val)[0] - evaluate_log(base, x_val)[0]))
        return {
            "location": location,
            "z": x_val - 1.0,
            "h_ratio": h_ratio,
            "abs_rel_dev": abs(h_ratio - 1.0),
        }

    pt_z0 = _point("z=0", 1.0)
    pt_max = _point("interior_max", x_int_max)
    pt_min = _point("interior_min", x_int_min)
    pt_zobs = _point(f"z={z_obs_max:g}", x_obs_max)

    candidates = [pt_z0, pt_zobs]
    if 1.0 <= x_int_max <= x_obs_max:
        candidates.append(pt_max)
    if 1.0 <= x_int_min <= x_obs_max:
        candidates.append(pt_min)
    best = max(candidates, key=lambda c: c["abs_rel_dev"])

    return {
        "dataset": dataset,
        "z_obs_max": z_obs_max,
        "interior_max": pt_max,
        "interior_min": pt_min,
        "endpoints": {"z_0": pt_z0, "z_obs_max": pt_zobs},
        "exact_max_rel_dev": best,
    }


def _sampled_max_rel_dev(spec: FitSpec, base: FitSpec, z_obs_max: float) -> float:
    return max(
        abs(math.exp(0.5 * (evaluate_log(spec, 1.0 + z_obs_max * i / (OBS_GRID_POINTS - 1))[0]
                            - evaluate_log(base, 1.0 + z_obs_max * i / (OBS_GRID_POINTS - 1))[0])) - 1.0)
        for i in range(OBS_GRID_POINTS)
    )


def audit_fit(spec: FitSpec) -> dict[str, Any]:
    """Compute unified kinematics, energy-condition, high-z, and MDL diagnostics."""
    base = LCDM_BASELINES[spec.dataset]
    ln_y0, s0 = evaluate_log(spec, 1.0)
    x_tr, x_dec = exact_x_for_slope(spec, 2.0), exact_x_for_slope(spec, 6.0)
    q0 = -1.0 + 0.5 * s0
    z_tr = None if x_tr is None else x_tr - 1.0
    if spec.model_key == "lcdm" and spec.theta1 is not None:
        # q0 = (B/2 - A)/(A + B). Scale by an exact power of two so
        # neither a large sum nor subtraction of rounded logs changes its sign.
        scale = math.frexp(max(spec.theta0, spec.theta1))[1]
        a, b = math.ldexp(spec.theta0, -scale), math.ldexp(spec.theta1, -scale)
        q0 = (0.5 * b - a) / (a + b)
        if b > 0 and b / 4 < a < b:
            # z_tr = (2 A / B)^(1/3) - 1, including the zero-redshift limit.
            z_tr = math.expm1(math.log1p((2 * a - b) / b) / 3)
    has_phantom, phantom_x_max, w_min, h_fut, w_fut = _future_and_phantom(spec)
    z_obs_max = BENCHMARK_WINDOW_MAX[spec.dataset]
    ln_y_obs, s_obs = evaluate_log(spec, 1.0 + z_obs_max)
    ln_y_obs_b, _ = evaluate_log(base, 1.0 + z_obs_max)
    sampled_max = _sampled_max_rel_dev(spec, base, z_obs_max)
    ln_y_cmb, s_cmb = evaluate_log(spec, 1101.0)
    ln_y_cmb_b, _ = evaluate_log(base, 1101.0)
    x_bbn = 1.0e9 + 1.0
    ln_y_bbn_b, _ = evaluate_log(base, x_bbn)
    log10_h_bbn_b = 0.5 * ln_y_bbn_b / LN10
    if spec.model_key == "ii-5" and spec.theta1 is not None:
        if spec.theta1 == 0.0 or abs(spec.theta0) == 1.0:
            log10_h_bbn: float | None = -log10_h_bbn_b
            bbn_lg_lg_y: float | None = None
            bbn_lg_lg_r: float | None = None
        else:
            log10_t0 = math.log(abs(spec.theta0)) / LN10
            if abs(spec.theta1) == 1.0:
                log10_y_bbn = log10_t0
                log10_h_bbn = 0.5 * log10_y_bbn - log10_h_bbn_b
                bbn_lg_lg_y = math.log10(log10_y_bbn) if log10_y_bbn > 0.0 else None
                bbn_lg_lg_r = math.log10(log10_h_bbn) if log10_h_bbn > 0.0 else None
            else:
                bbn_lg_lg_y = math.log10(log10_t0) + x_bbn * math.log10(abs(spec.theta1))
                try:
                    half_log10_y = math.exp(math.log(0.5 * log10_t0) + x_bbn * math.log(abs(spec.theta1)))
                except OverflowError:
                    log10_h_bbn = None
                    bbn_lg_lg_r = bbn_lg_lg_y - math.log10(2.0)
                else:
                    log10_h_bbn = half_log10_y - log10_h_bbn_b
                    bbn_lg_lg_r = math.log10(log10_h_bbn) if log10_h_bbn > 0.0 else None
    else:
        ln_y_bbn, _ = evaluate_log(spec, x_bbn)
        log10_y_bbn = ln_y_bbn / LN10
        log10_h_bbn = 0.5 * (ln_y_bbn - ln_y_bbn_b) / LN10
        bbn_lg_lg_y = math.log10(log10_y_bbn) if log10_y_bbn > 0.0 else None
        bbn_lg_lg_r = math.log10(log10_h_bbn) if log10_h_bbn > 0.0 else None
    is_published_fit = spec in _PUBLISHED_SPECS
    dl_res, dl_fn, dl_par, dl_tot = spec.dl
    high_z_regime = _derive_high_z_regime(spec)
    return {
        "task_id": spec.task_id, "model_key": spec.model_key, "formula": spec.formula,
        "dataset": spec.dataset, "table": spec.table, "rank": spec.rank if is_published_fit else None,
        "H0_km_s_Mpc": math.exp(0.5 * ln_y0), "q0": q0, "w_eff_0": -1.0 + s0 / 3.0,
        "accelerates_at_z0": q0 < 0.0,
        "z_tr": z_tr, "z_dec": None if x_dec is None else x_dec - 1.0,
        "positive_for_all_x_gt_0": is_strictly_positive_domain(spec),
        "has_phantom_regime": has_phantom, "phantom_x_max": phantom_x_max, "w_eff_min": w_min,
        "H_future_km_s_Mpc": h_fut, "w_eff_future": w_fut, "z_obs_max": z_obs_max,
        "h_ratio_at_z_obs_max": math.exp(0.5 * (ln_y_obs - ln_y_obs_b)),
        "w_eff_at_z_obs_max": -1.0 + s_obs / 3.0,
        "sampled_max_rel_dev": sampled_max,
        "sampled_max_rel_dev_grid": f"{OBS_GRID_POINTS}-point uniform grid",
        "log10_h_ratio_cmb_z1100": 0.5 * (ln_y_cmb - ln_y_cmb_b) / LN10,
        "w_eff_cmb_z1100": -1.0 + s_cmb / 3.0,
        "log10_h_ratio_bbn_z1e9": log10_h_bbn,
        "bbn_z1e9_log10_log10_r": bbn_lg_lg_r,
        "bbn_z1e9_log10_log10_y": bbn_lg_lg_y,
        "dl_total": dl_tot if is_published_fit else None,
        "dl_delta_vs_lcdm": (dl_tot - base.dl[3]) if is_published_fit else None,
        "dl_sum_residual": ((dl_res + dl_fn + dl_par) - dl_tot) if is_published_fit else None,
        "function_dl_expected": spec.complexity_tree * math.log(spec.n_unique_ops),
        "complexity_misprint": spec.complexity_printed != spec.complexity_tree,
        "unit_covariant": spec.unit_covariant, "high_z_regime": high_z_regime,
    }


def rounding_sensitivity_checks() -> dict[str, Any]:
    """Display-rounding sensitivity checks for 2-decimal printed coefficients.

    These are printed-coefficient rounding checks, not statistical confidence intervals.
    """
    ii2 = next(s for s in ESR_FITS if s.model_key == "i-2" and s.dataset == "Pantheon+")
    i3_cc = next(s for s in ESR_FITS if s.model_key == "i-3" and s.dataset == "CC")
    ii5 = next(s for s in ESR_FITS if s.model_key == "ii-5" and s.dataset == "Pantheon+")
    cc_base = LCDM_BASELINES["CC"]
    ln_y_cmb_pp = evaluate_log(LCDM_BASELINES["Pantheon+"], 1101.0)[0]

    def _z_tr(spec: FitSpec) -> float:
        x_tr = exact_x_for_slope(spec, 2.0)
        if x_tr is None:
            raise RuntimeError(f"expected finite z_tr for {spec.task_id}")
        return x_tr - 1.0

    def _log10_h_cmb(spec: FitSpec) -> float:
        return 0.5 * (evaluate_log(spec, 1101.0)[0] - ln_y_cmb_pp) / LN10

    i3_cc_pert = replace(i3_cc, theta1=0.3051)
    return {
        "note": "Display-rounding sensitivity checks on printed Table I-II ML coefficients; not statistical confidence intervals.",
        "II-2_theta1_range": {
            "theta1_0.155_z_tr": _z_tr(replace(ii2, theta1=0.155)),
            "theta1_0.160_z_tr": _z_tr(ii2),
            "theta1_0.165_z_tr": _z_tr(replace(ii2, theta1=0.165)),
        },
        "I-3_theta1_0.3051": {
            "theta1": 0.3051,
            "h_ratio_z2": math.exp(0.5 * (evaluate_log(i3_cc_pert, 3.0)[0] - evaluate_log(cc_base, 3.0)[0])),
            "sampled_max_rel_dev": _sampled_max_rel_dev(i3_cc_pert, cc_base, 2.0),
        },
        "II-5_theta1_range": {
            "theta1_1.135_log10_h_cmb": _log10_h_cmb(replace(ii5, theta1=1.135)),
            "theta1_1.140_log10_h_cmb": _log10_h_cmb(ii5),
            "theta1_1.145_log10_h_cmb": _log10_h_cmb(replace(ii5, theta1=1.145)),
        },
    }


def run_benchmark() -> dict[str, Any]:
    """Run the complete 5-model + flat-LCDM benchmark."""
    return {
        "source": "arXiv:2211.11461v2 (Bartlett, Desmond & Ferreira, 2023-05-29, p. 9 Tables I & II)",
        "units": {"x": "1 + z (dimensionless)", "y": "H(z)^2 [km^2 s^-2 Mpc^-2]"},
        "coefficient_assumption": "Conditional on treating Table I-II rounded maximum-likelihood coefficients as exact.",
        "obs_grid": (
            f"{OBS_GRID_POINTS}-point uniform grid on adopted benchmark comparison window "
            "[0, z_obs_max] (CC [0, 2], Pantheon+ [0, 2.26]; raw ranges: CC 0.07<=z<=1.965, "
            "Pantheon+ ~0.001<=z<=2.26)"
        ),
        "baselines": [audit_fit(LCDM_BASELINES[k]) for k in ("CC", "Pantheon+")],
        "models": [audit_fit(spec) for spec in ESR_FITS],
        "i3_exact_extrema": {
            "CC": exact_i3_stationary_extrema("CC"),
            "Pantheon+": exact_i3_stationary_extrema("Pantheon+"),
        },
        "rounding_sensitivity": rounding_sensitivity_checks(),
    }


def _fmt(val: float | None, fmt_spec: str) -> str:
    return "NONE" if val is None else format(val, fmt_spec)


def format_table(report: dict[str, Any]) -> str:
    header = (f"{'Dataset':9s} {'Task':18s} {'H0':>7s} {'q0':>8s} {'w0':>8s} "
              f"{'z_tr':>8s} {'z_DEC':>9s} {'H/Hl(obs)':>9s} {'MaxDev401':>9s} "
              f"{'lgH/Hl(1100)':>12s} {'H_fut':>7s} {'Phant':>5s}")
    rows = [
        str(report["source"]),
        f"Note: {report['coefficient_assumption']} MaxDev401 = sampled_max_rel_dev ({report['obs_grid']}).",
        header,
        "-" * len(header),
    ]
    for item in [*report["baselines"], *report["models"]]:
        rows.append(
            f"{item['dataset']:9s} {item['task_id']:18s} {item['H0_km_s_Mpc']:7.3f} "
            f"{item['q0']:+8.4f} {item['w_eff_0']:+8.4f} {_fmt(item['z_tr'], '.4f'):>8s} "
            f"{_fmt(item['z_dec'], '.2f'):>9s} {item['h_ratio_at_z_obs_max']:9.4f} "
            f"{item['sampled_max_rel_dev']:9.4f} {item['log10_h_ratio_cmb_z1100']:+12.3e} "
            f"{item['H_future_km_s_Mpc']:7.2f} {'YES' if item['has_phantom_regime'] else 'no':>5s}"
        )
    ex_cc = report["i3_exact_extrema"]["CC"]
    ex_pp = report["i3_exact_extrema"]["Pantheon+"]
    ii5_rep = next(item for item in report["models"] if item["model_key"] == "ii-5")
    rs = report["rounding_sensitivity"]
    rows.extend([
        f"II-5 BBN (z=1e9): lg(lg R)={ii5_rep['bbn_z1e9_log10_log10_r']:.8f}, "
        f"lg(lg y)={ii5_rep['bbn_z1e9_log10_log10_y']:.8f}",
        f"CC i-3 exact extrema: interior max z={ex_cc['interior_max']['z']:.6f} (R={ex_cc['interior_max']['h_ratio']:.6f}), "
        f"interior min z={ex_cc['interior_min']['z']:.6f} (R={ex_cc['interior_min']['h_ratio']:.6f}), "
        f"exact max |R-1|={ex_cc['exact_max_rel_dev']['abs_rel_dev']:.7f} at {ex_cc['exact_max_rel_dev']['location']}",
        f"Pantheon+ i-3 exact extrema: interior max z={ex_pp['interior_max']['z']:.6f} (R={ex_pp['interior_max']['h_ratio']:.6f}), "
        f"interior min z={ex_pp['interior_min']['z']:.6f} (R={ex_pp['interior_min']['h_ratio']:.6f}), "
        f"exact max |R-1|={ex_pp['exact_max_rel_dev']['abs_rel_dev']:.7f} at {ex_pp['exact_max_rel_dev']['location']}",
        f"Rounding sensitivity (not CIs): II-2 z_tr[{rs['II-2_theta1_range']['theta1_0.155_z_tr']:.3f}..{rs['II-2_theta1_range']['theta1_0.165_z_tr']:.3f}], "
        f"I-3(0.3051) R(2)={rs['I-3_theta1_0.3051']['h_ratio_z2']:.4f}, "
        f"II-5 lgR(1100)[{rs['II-5_theta1_range']['theta1_1.135_log10_h_cmb']:.2e}..{rs['II-5_theta1_range']['theta1_1.145_log10_h_cmb']:.2e}]",
    ])
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit strict JSON (allow_nan=False).")
    args = parser.parse_args(argv)
    report = run_benchmark()
    print(json.dumps(report, indent=2, allow_nan=False) if args.json else format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
