"""Atlas task wave-6fda25e2f20d: finite-memory truncation of the Caputo derivative.

Primary source:
  F. Iafrate and E. Orsingher, "On the Fractional Wave Equation",
  Mathematics 2020, 8(6), 874 (https://doi.org/10.3390/math8060874),
  Section 1 Equations (1)-(3) (Caputo time-fractional derivative for 1 < nu < 2
  with Cauchy data u(x, 0) = delta(x), u_t(x, 0) = 0).

The paper is analytical/probabilistic and does not analyze finite-memory
truncation or discretization. This script provides an independent stdlib
reference for the piecewise-constant second-derivative discretization of Eq. (3),
its one-step truncation error bound, an exact-integer outward rounding check
and fixed-point evaluator check for nu = 3/2, an alternating-history contrast,
and four counterexamples (C1-C4). No Rattle or AnTT execution.

The original submission records results from a 50-digit Decimal implementation.
The maintained reference brackets the scaled prefactor before rounding. The
floating-point history and quadrature comparisons remain numerical checks.
"""
from fractions import Fraction
from functools import lru_cache
import json
import math

SOURCE = "https://doi.org/10.3390/math8060874"
U16_MAX = 65535
U64_MAX = (1 << 64) - 1


def _require_int(value, name, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        bound = f"[{minimum}, {maximum}]" if maximum is not None else f">= {minimum}"
        raise ValueError(f"{name} must be an integer in {bound}")


def _validate_nu(nu):
    if not (isinstance(nu, (int, float)) and not isinstance(nu, bool) and math.isfinite(nu) and 1.0 < nu < 2.0):
        raise ValueError("nu must satisfy 1 < nu < 2")


def _validate_h(h):
    if not (isinstance(h, (int, float)) and not isinstance(h, bool) and math.isfinite(h) and h > 0.0):
        raise ValueError("h must be a positive finite number")


def caputo_weight(k, nu):
    """IEEE-754 float evaluation of b_k(nu) = (k+1)^(2-nu) - k^(2-nu) for 1 < nu < 2."""
    _require_int(k, "k", 0)
    _validate_nu(nu)
    return _power_gap(k + 1, k, 2.0 - nu)


def _power_gap(hi, lo, alpha):
    """Compute hi**alpha - lo**alpha without subtracting nearly equal powers."""
    if hi == lo:
        return 0.0
    if lo == 0:
        return hi ** alpha
    return lo ** alpha * math.expm1(alpha * math.log1p((hi - lo) / lo))


def prefactor(nu, h):
    """IEEE-754 float evaluation of h^(2-nu) / Gamma(3-nu) for piecewise-constant D^2."""
    _validate_nu(nu)
    _validate_h(h)
    return (h ** (2.0 - nu)) / math.gamma(3.0 - nu)


@lru_cache(maxsize=4)
def _pi_interval(terms):
    """Bracket pi using Machin's identity and even alternating partial sums."""
    def atan_bounds(q):
        # For even terms, the first omitted term bounds the positive remainder.
        low = sum(Fraction((-1)**j, (2*j + 1) * q**(2*j + 1)) for j in range(terms))
        return low, low + Fraction(1, (2*terms + 1) * q**(2*terms + 1))

    a, b = atan_bounds(5)
    c, d = atan_bounds(239)
    return 16*a - 4*d, 16*b - 4*c


def _scaled_prefactor_half(h, scale):
    """Return floor and ceiling of 2 * scale * sqrt(h / pi), or fail closed."""
    # Fraction(h) preserves the exact input, including binary64 subnormals.
    squared_numerator = 4 * Fraction(h) * scale**2
    for terms in (12, 48, 128, 256):
        pi_lo, pi_hi = _pi_interval(terms)
        low = math.isqrt(squared_numerator // pi_hi)
        high = math.isqrt(squared_numerator // pi_lo)
        if high == low:
            # Strict bounds place the true value strictly inside [low, low+1].
            return low, low + 1
    raise ArithmeticError("unable to separate the scaled prefactor from an integer")


def _rounded_caputo_field(value, name):
    """Narrow an exact sum of binary64 factors without silently erasing it."""
    try:
        rounded = float(value)
    except OverflowError as error:
        raise OverflowError(f"floating-point overflow in Caputo {name}") from error
    if not math.isfinite(rounded):
        raise OverflowError(f"floating-point overflow in Caputo {name}")
    if rounded == 0.0 and value:
        raise ArithmeticError(f"floating-point underflow to zero in Caputo {name}")
    return rounded


def full_and_truncated(d2_history, nu, h, window):
    """Evaluate full-history and M-step truncated discrete Caputo sums at step n.

    Domain: n = len(d2_history) >= 1, finite real elements (excluding bool),
    1 <= window <= n, 1 < nu < 2, finite h > 0.
    d2_history[j - 1] is the piecewise-constant approximation D^2_j on [t_{j-1}, t_j]
    for j = 1..n. Retains the most recent `window` subintervals (lags k = 0..window-1).
    Raises if a returned numerical diagnostic overflows or a nonzero one
    would round to zero in binary64. This is not a correctly rounded kernel.
    """
    n = len(d2_history)
    if n < 1:
        raise ValueError("d2_history must be non-empty")
    low, high = 2.0**-400, 2.0**400
    ordinary = True
    for idx, val in enumerate(d2_history):
        if not (isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)):
            raise ValueError(f"d2_history[{idx}] must be a finite real number")
        if ordinary and val != 0 and not low <= abs(val) <= high:
            ordinary = False
    _require_int(window, "window", 1, n)
    c = prefactor(nu, h)
    dropped = d2_history[: n - window]
    max_dropped = max((abs(v) for v in dropped), default=0.0)
    gap = _power_gap(n, window, 2.0 - nu)
    # In the ordinary band, even the weakest nonzero lag (on a Python
    # sequence) and both multiplicative factors leave ample exponent headroom.
    # Outside it, combine the existing float weights and prefactor exactly
    # before rounding; normalizing all terms by one maximum can lose the small
    # survivor when large terms cancel. This does not improve weight accuracy.
    if ordinary and low <= c <= high:
        trunc_sum = math.fsum(caputo_weight(k, nu) * d2_history[n - 1 - k] for k in range(window))
        tail_sum = math.fsum(caputo_weight(k, nu) * d2_history[n - 1 - k] for k in range(window, n))
        trunc_val = c * trunc_sum
        err = c * tail_sum
        full_val = trunc_val + err
        bound = c * max_dropped * gap
        if not all(map(math.isfinite, (trunc_val, err, full_val, bound))):
            raise OverflowError("floating-point overflow in Caputo summation")
        relative = abs(err) / abs(full_val) if full_val != 0.0 else None
        if relative is not None and not math.isfinite(relative):
            raise OverflowError("floating-point overflow in Caputo relative error")
        if relative == 0.0 and err != 0.0:
            raise ArithmeticError("floating-point underflow to zero in Caputo relative error")
        bound_holds = (abs(err) == 0.0) if bound == 0.0 else (abs(err) <= bound * (1.0 + 1e-12))
    else:
        factor = Fraction(c)

        def weighted(lo, hi):
            return factor * sum(
                Fraction(caputo_weight(k, nu)) * Fraction(d2_history[n - 1 - k])
                for k in range(lo, hi)
            )

        tail = weighted(window, n)
        truncated = weighted(0, window)
        full = truncated + tail
        budget = factor * Fraction(max_dropped) * Fraction(gap)
        full_val = _rounded_caputo_field(full, "full value")
        trunc_val = _rounded_caputo_field(truncated, "truncated value")
        err = _rounded_caputo_field(tail, "tail")
        bound = _rounded_caputo_field(budget, "error bound")
        relative = _rounded_caputo_field(abs(tail / full), "relative error") if full else None
        bound_holds = abs(tail) <= budget * Fraction(1.0 + 1e-12)
    return {
        "n": n,
        "window": window,
        "nu": nu,
        "h": h,
        "full": full_val,
        "truncated": trunc_val,
        "truncation_error": err,
        "abs_error": abs(err),
        "error_bound": bound,
        "relative_error": relative,
        "bound_holds": bound_holds,
    }


def quadratic_exact_ratio_half(n, window):
    """Exact rational relative truncation error 1 - sqrt(M/n) when nu=3/2 and n, M are squares."""
    _require_int(n, "n", 1)
    _require_int(window, "window", 1, n)
    rn, rm = math.isqrt(n), math.isqrt(window)
    if rn * rn != n or rm * rm != window:
        raise ValueError("n and window must be perfect squares for an exact rational ratio")
    return Fraction(rn - rm, rn)


def floor_scaled_weight_half(k, scale):
    """Exact integer floor(scale * (sqrt(k+1) - sqrt(k))) without floating-point error.

    For 0 <= q <= scale, q <= scale*(sqrt(k+1) - sqrt(k)) iff
    4 * q^2 * scale^2 * k <= (scale^2 - q^2)^2.
    """
    _require_int(k, "k", 0)
    _require_int(scale, "scale", 1)
    s2 = scale * scale
    lo, hi = 0, scale
    while lo < hi:
        mid = (lo + hi + 1) // 2
        diff = s2 - mid * mid
        if 4 * mid * mid * s2 * k <= diff * diff:
            lo = mid
        else:
            hi = mid - 1
    return lo


def outward_tail_upper_half(n, window, scale):
    """Exact integer outward-rounded tail weight for nu=3/2 on domain 1 <= window <= n.

    Returns 0 when window == n (zero truncation), and ceil(scale*sqrt(n)) - floor(scale*sqrt(M))
    when window < n. Always >= scale * (sqrt(n) - sqrt(M)) with overestimation < 2 ULPs.
    """
    _require_int(n, "n", 1)
    _require_int(window, "window", 1, n)
    _require_int(scale, "scale", 1)
    if window == n:
        return 0
    s2 = scale * scale
    n_hi = math.isqrt(s2 * n - 1) + 1
    m_lo = math.isqrt(s2 * window)
    return n_hi - m_lo


def naive_floor_tail_sum_half(n, window, scale):
    """Exact integer sum_{k=window}^{n-1} floor(scale * b_k(3/2)) on 1 <= window <= n."""
    _require_int(n, "n", 1)
    _require_int(window, "window", 1, n)
    _require_int(scale, "scale", 1)
    return sum(floor_scaled_weight_half(k, scale) for k in range(window, n))


def one_step_error_bound_u64(
    prefactor_hi,
    tail_hi,
    max_dropped_d2,
    window,
    window_weight_hi,
    max_window_d2,
):
    """Python reference for the proposed #[total] Rattle full fixed-point error bound.

    Assumes inputs lie on the exact 1/S_d grid (d_hat_j = S_d * D^2_j in Z),
    |c_hat - S_c * c| <= 1, S_c * c <= prefactor_hi, |w_k - S_w * b_k| <= 1,
    and sum_{k=0}^{window-1} w_k <= window_weight_hi.
    Domain: u16 inputs with 1 <= window <= U16_MAX; output fits strictly inside u64.
    """
    _require_int(window, "window", 1, U16_MAX)
    for val, name in (
        (prefactor_hi, "prefactor_hi"),
        (tail_hi, "tail_hi"),
        (max_dropped_d2, "max_dropped_d2"),
        (window_weight_hi, "window_weight_hi"),
        (max_window_d2, "max_window_d2"),
    ):
        _require_int(val, name, 0, U16_MAX)
    tail_term = tail_hi * max_dropped_d2
    weight_round_term = window * max_window_d2
    inner = tail_term + weight_round_term
    scaled_inner = prefactor_hi * inner
    prefactor_round_term = window_weight_hi * max_window_d2
    return scaled_inner + prefactor_round_term


def fixed_point_check_half(d2_scaled, h, window, scale_c, scale_w, scale_d=1, c_round="ceil"):
    """Evaluate a fixed-point truncated Caputo estimator for nu=3/2 and check the u64 bound.

    d2_scaled holds exact integer-grid values d_hat_j = scale_d * D^2_j for j = 1..n.
    Derived u16 bound inputs (c_hi, tail_hi, max_dropped, window, w_hi, max_window)
    must fit in [0, U16_MAX] (and window >= 1).
    Uses rational enclosures for c_hi/c_hat and integers for weights/tail_hi.
    The returned "sound" flag is a floating-point diagnostic with relative
    tolerance, not a proof. scale_d cancels identically in scaled units.
    """
    n = len(d2_scaled)
    if n < 1:
        raise ValueError("d2_scaled must be non-empty")
    for idx, val in enumerate(d2_scaled):
        if type(val) is not int:
            raise ValueError(f"d2_scaled[{idx}] must be an int")
    _require_int(window, "window", 1, min(n, U16_MAX))
    _require_int(scale_c, "scale_c", 1)
    _require_int(scale_w, "scale_w", 1, U16_MAX)  # The lag-zero weight alone is scale_w.
    _require_int(scale_d, "scale_d", 1)
    _validate_h(h)
    if c_round not in ("ceil", "floor"):
        raise ValueError("c_round must be 'ceil' or 'floor'")

    c_lo, c_hi = _scaled_prefactor_half(h, scale_c)
    c_hat = c_hi if c_round == "ceil" else c_lo

    weights = [floor_scaled_weight_half(k, scale_w) for k in range(window)]
    w_hi = sum(weights)
    tail_hi = outward_tail_upper_half(n, window, scale_w)

    max_dropped = max((abs(v) for v in d2_scaled[: n - window]), default=0)
    max_window = max(abs(v) for v in d2_scaled[n - window :])
    bound_scaled = one_step_error_bound_u64(c_hi, tail_hi, max_dropped, window, w_hi, max_window)

    fp_scaled = c_hat * sum(weights[k] * d2_scaled[n - 1 - k] for k in range(window))
    full_scaled = full_and_truncated(d2_scaled, nu=1.5, h=h, window=window)["full"]
    actual_scaled_error = abs((scale_c * scale_w) * full_scaled - fp_scaled)
    return {
        "c_hi": c_hi,
        "c_hat": c_hat,
        "tail_hi": tail_hi,
        "window_weight_hi": w_hi,
        "actual_scaled_error": actual_scaled_error,
        "bound_scaled": bound_scaled,
        "sound": actual_scaled_error <= bound_scaled * (1.0 + 1e-12) if bound_scaled else actual_scaled_error == 0.0,
    }


def cubic_quadrature_gap(n=4, h=1.0):
    """Compare continuous Caputo D^{3/2}(t^3/6) vs full-history piecewise-constant sum.

    For g(t) = t^3 / 6, g''(s) = s. Exact continuous value at t_n = n*h is
    (1/Gamma(1/2)) * int_0^{t_n} s * (t_n - s)^(-1/2) ds = (4 / (3*sqrt(pi))) * t_n^(3/2).
    Right-endpoint piecewise-constant discretization sets D^2_j = j*h on [t_{j-1}, t_j].
    """
    _require_int(n, "n", 1)
    _validate_h(h)
    t_n = n * h
    continuous_exact = (4.0 / (3.0 * math.sqrt(math.pi))) * (t_n ** 1.5)
    if continuous_exact == 0.0:
        raise ArithmeticError("continuous cubic reference underflowed in binary64")
    if not math.isfinite(continuous_exact):
        raise OverflowError("continuous cubic reference overflowed in binary64")
    d2_right = [j * h for j in range(1, n + 1)]
    discrete_full = full_and_truncated(d2_right, nu=1.5, h=h, window=n)["full"]
    gap = discrete_full - continuous_exact
    return {
        "n": n,
        "h": h,
        "continuous_exact": continuous_exact,
        "discrete_full_right_endpoint": discrete_full,
        "quadrature_gap": gap,
        "relative_gap": abs(gap) / continuous_exact,
    }


def check():
    # C1: smooth quadratic g(t) = t^2 / 2 (D^2_j = 1), nu = 3/2, h = 1.
    c1_small = full_and_truncated([1.0] * 16, nu=1.5, h=1.0, window=4)
    c1_large = full_and_truncated([1.0] * 10000, nu=1.5, h=1.0, window=100)
    ratio_small = quadratic_exact_ratio_half(16, 4)
    ratio_large = quadratic_exact_ratio_half(10000, 100)

    # Alternating contrast: |D^2_j| = 1 does not decay, yet error stays uniformly bounded.
    alt_n10000 = full_and_truncated([(-1.0) ** j for j in range(1, 10001)], nu=1.5, h=1.0, window=100)
    leibniz_bound_m100 = prefactor(1.5, 1.0) * caputo_weight(100, 1.5)

    # C2: impulse in dropped history (D^2_1 = 1, D^2_j = 0 for j >= 2), n = 5, M = 4.
    c2 = full_and_truncated([1.0, 0.0, 0.0, 0.0, 0.0], nu=1.5, h=1.0, window=4)

    # C3: per-term floor collapses divergent tail to 0 at S_w = 100, M = 2500, n = 10000.
    scale = 100
    c3_naive_floor = naive_floor_tail_sum_half(10000, 2500, scale)
    c3_outward = outward_tail_upper_half(10000, 2500, scale)
    c3_exact_scaled = scale * (100 - 50)
    c3_threshold_k2499 = floor_scaled_weight_half(2499, scale)
    c3_threshold_k2500 = floor_scaled_weight_half(2500, scale)

    # C4: full-history piecewise-constant discretization != continuous exact solution on t^3/6.
    c4 = cubic_quadrature_gap(n=4, h=1.0)

    # Fixed-point full bound verification including prefactor rounding term (n=M=1 stress test).
    fp_stress = fixed_point_check_half([10], h=1.0, window=1, scale_c=10, scale_w=1000, scale_d=1, c_round="ceil")

    # Rattle u16^6 -> u64 worst-case overflow check.
    worst_u64 = one_step_error_bound_u64(U16_MAX, U16_MAX, U16_MAX, U16_MAX, U16_MAX, U16_MAX)
    if worst_u64 > U64_MAX:
        raise AssertionError("u16^6 bound overflowed u64")

    return {
        "scope": "Python stdlib numerical & exact-integer reference for wave-6fda25e2f20d. No Rattle or AnTT execution.",
        "source": SOURCE,
        "locator": "Iafrate & Orsingher, Mathematics 2020, 8(6), 874, Section 1 Eqs. (1)-(3)",
        "c1_quadratic_n16_m4": {
            **c1_small,
            "exact_relative_error_fraction": str(ratio_small),
        },
        "c1_quadratic_n10000_m100": {
            **c1_large,
            "exact_relative_error_fraction": str(ratio_large),
            "analytical_full": 200.0 / math.sqrt(math.pi),
            "analytical_truncated": 20.0 / math.sqrt(math.pi),
        },
        "alternating_contrast_n10000_m100": {
            **alt_n10000,
            "leibniz_uniform_bound": leibniz_bound_m100,
        },
        "c2_dropped_impulse_n5_m4": c2,
        "c3_rounding_tail_collapse": {
            "nu": 1.5,
            "scale": scale,
            "window": 2500,
            "n": 10000,
            "floor_weight_at_k2499": c3_threshold_k2499,
            "floor_weight_at_k2500": c3_threshold_k2500,
            "naive_floor_tail_sum": c3_naive_floor,
            "outward_telescoping_bound": c3_outward,
            "exact_scaled_tail_sum": c3_exact_scaled,
        },
        "c4_cubic_full_history_quadrature_gap": c4,
        "fixed_point_prefactor_rounding_check": fp_stress,
        "rattle_u16_max_error_bound": worst_u64,
        "u64_max": U64_MAX,
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
