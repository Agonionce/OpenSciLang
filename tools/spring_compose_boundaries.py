"""Exact checks for Featured Issue #19 (spring-compose).

Compare the project exercise with distributed self-weight, three contact laws
and rounding at intermediate steps. All checks use rational arithmetic.
Run with python3 -I, optionally with -O or --json. No Rattle build is run.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from fractions import Fraction
from itertools import pairwise, product
import json
import sys
from typing import Any, NamedTuple


def require(condition: bool, message: str) -> None:
    """Explicit invariant check active under both normal and -O execution."""
    if not condition:
        raise ValueError(message)


def q_pair(value: Fraction) -> dict[str, str | float]:
    """Return both exact rational text and decimal approximation."""
    return {"exact": str(value), "approx": round(float(value), 6)}


def riemann_heavy_stretch(
    stiffness: Fraction,
    weight: Fraction,
    bottom_tension: Fraction,
    segments: int,
    rule: str,
) -> Fraction:
    """Discretize a uniform vertical spring into N equal segments."""
    require(stiffness > 0 and weight >= 0 and bottom_tension >= 0, "invalid spring parameters")
    require(segments >= 1, "segments must be positive")
    seg_k = stiffness * segments
    seg_w = weight / segments
    if rule == "left":
        offset = Fraction(0)
    elif rule == "midpoint":
        offset = Fraction(1, 2)
    elif rule == "right":
        offset = Fraction(1)
    else:
        raise ValueError(f"unknown Riemann rule: {rule}")
    total = Fraction(0)
    for idx in range(segments):
        tension = bottom_tension + (idx + offset) * seg_w
        total += tension / seg_k
    return total


def single_heavy_stretch(stiffness: Fraction, weight: Fraction, bottom_tension: Fraction) -> Fraction:
    """Extension from the stress-free length, with uniform weight and compliance."""
    require(stiffness > 0 and weight >= 0 and bottom_tension >= 0, "invalid spring parameters")
    return (bottom_tension + weight / 2) / stiffness


def heavy_series_stretch(
    k_top: Fraction,
    w_top: Fraction,
    k_bot: Fraction,
    w_bot: Fraction,
    end_load: Fraction,
) -> Fraction:
    """Total elongation of two uniform vertical springs stacked top -> bottom."""
    return single_heavy_stretch(k_top, w_top, end_load + w_bot) + single_heavy_stretch(
        k_bot, w_bot, end_load
    )


class HeavyPotential(NamedTuple):
    elastic: Fraction
    spring_gravity: Fraction
    load: Fraction

    @property
    def gravitational(self) -> Fraction:
        return self.spring_gravity + self.load

    @property
    def total(self) -> Fraction:
        return self.elastic + self.gravitational


def heavy_series_potential(
    k_top: Fraction,
    w_top: Fraction,
    k_bot: Fraction,
    w_bot: Fraction,
    force: Fraction,
    x_top: Fraction,
    x_bot: Fraction,
) -> HeavyPotential:
    """Potential at prescribed extensions, relative to the undeformed vertical stack.

    For material fraction u measured up from the bottom, extension per du is
    e(u) = x + W(u - 1/2)/k. Integrate k e²/2 and -W u e separately. The
    lower spring also descends bodily by x_top. The end load is a dead weight.
    """
    spread = (w_top**2 / k_top + w_bot**2 / k_bot) / 24
    elastic = (k_top * x_top**2 + k_bot * x_bot**2) / 2 + spread
    gravity = -(w_top * x_top + w_bot * x_bot) / 2 - 2 * spread - w_bot * x_top
    return HeavyPotential(elastic, gravity, -force * (x_top + x_bot))


def check_heavy_equilibrium(
    k_top: Fraction, w_top: Fraction, k_bot: Fraction, w_bot: Fraction, force: Fraction
) -> HeavyPotential:
    """Check the force-balance solution by varying the two extensions independently."""
    x = single_heavy_stretch(k_top, w_top, force + w_bot)
    y = single_heavy_stretch(k_bot, w_bot, force)

    def potential(xt: Fraction, xb: Fraction) -> HeavyPotential:
        return heavy_series_potential(k_top, w_top, k_bot, w_bot, force, xt, xb)

    state = potential(x, y)
    # Centered differences give exact derivatives for this quadratic, for any h.
    h = Fraction(1, 1000)
    for dx, dy, stiffness in ((h, Fraction(0), k_top), (Fraction(0), h, k_bot)):
        plus = potential(x + dx, y + dy).total
        minus = potential(x - dx, y - dy).total
        require((plus - minus) / (2 * h) == 0, f"nonzero potential gradient along {(dx, dy)}")
        require(plus - 2 * state.total + minus == stiffness * h**2, "wrong potential curvature")
    require(state.total == -state.elastic, "dead-load energy balance failed")
    return state


def heavy_energy_balance(loaded: HeavyPotential, unloaded: HeavyPotential) -> dict[str, str]:
    """Separate the change during loading from the potential of the final dead load."""
    du = loaded.elastic - unloaded.elastic
    dg = loaded.spring_gravity - unloaded.spring_gravity
    require(du + dg == Fraction(9, 20), "quasistatic 0 to 9 N work mismatch")
    return {
        "elastic_j": str(loaded.elastic),
        "spring_gravity_j": str(loaded.spring_gravity),
        "load_potential_j": str(loaded.load),
        "total_gravity_j": str(loaded.gravitational),
        "total_potential_j": str(loaded.total),
        "unloaded_elastic_j": str(unloaded.elastic),
        "elastic_change_j": str(du),
        "spring_gravity_change_j": str(dg),
        "work_0_to_9n_j": str(du + dg),
    }


def heavy_parallel_state(
    k1: Fraction,
    w1: Fraction,
    k2: Fraction,
    w2: Fraction,
    end_load: Fraction,
) -> dict[str, Fraction]:
    """Two bilateral vertical springs sharing a guided displacement from equal free lengths.

    The guide maintains equal end displacement without carrying vertical load.
    """
    require(k1 > 0 and k2 > 0 and w1 >= 0 and w2 >= 0 and end_load >= 0, "invalid parallel state")
    x = (end_load + (w1 + w2) / 2) / (k1 + k2)
    t1 = k1 * x - w1 / 2
    t2 = k2 * x - w2 / 2
    require(t1 + t2 == end_load, "parallel equilibrium mismatch")
    return {"x_m": x, "t1_n": t1, "t2_n": t2}


def preload_series_stretch(
    k1: Fraction,
    f0_1: Fraction,
    k2: Fraction,
    f0_2: Fraction,
    force: Fraction,
) -> tuple[Fraction, Fraction, Fraction]:
    """Return (x1, x2, x_total) for close-wound tension springs in series."""
    require(k1 > 0 and k2 > 0 and f0_1 >= 0 and f0_2 >= 0 and force >= 0, "invalid preload state")
    x1 = max(Fraction(0), force - f0_1) / k1
    x2 = max(Fraction(0), force - f0_2) / k2
    return x1, x2, x1 + x2


def preload_series_energy(
    k1: Fraction,
    f0_1: Fraction,
    k2: Fraction,
    f0_2: Fraction,
    force: Fraction,
) -> tuple[Fraction, Fraction, Fraction]:
    """Increase in elastic energy relative to the closed state, E_i = F0_i * x_i + k_i * x_i^2 / 2."""
    x1, x2, _ = preload_series_stretch(k1, f0_1, k2, f0_2, force)
    e1 = f0_1 * x1 + k1 * x1 * x1 / 2
    e2 = f0_2 * x2 + k2 * x2 * x2 / 2
    return e1, e2, e1 + e2


def check_piecewise_energy(
    knots: list[Fraction],
    displacement: Callable[[Fraction], Fraction],
    stored: Fraction,
) -> tuple[Fraction, Fraction]:
    """Integrate F dx and x dF separately, splitting at every change of slope.

    Their sum telescopes to Fx even if a knot is missing. Use the independent
    spring energy as U(x) in the Legendre identity to detect that mistake.
    """
    points = [(f, displacement(f)) for f in knots]
    require(points[0] == (0, 0), "energy reference must be the origin")
    work = Fraction(0)
    complementary = Fraction(0)
    for (f0, x0), (f1, x1) in pairwise(points):
        require(f0 < f1 and x0 <= x1, "expected increasing force and nondecreasing travel")
        work += (f0 + f1) * (x1 - x0) / 2
        complementary += (x0 + x1) * (f1 - f0) / 2
    force, x = points[-1]
    require(complementary == force * x - stored, f"Legendre identity failed at {force} N")
    require(work == stored, f"stored energy mismatch at {force} N")
    return work, complementary


def bottoming_series_compression(
    k1: Fraction,
    x_max1: Fraction,
    k2: Fraction,
    x_max2: Fraction,
    force: Fraction,
) -> tuple[Fraction, Fraction, Fraction]:
    """Compression springs in series with rigid solid-height stops."""
    require(k1 > 0 and k2 > 0 and x_max1 > 0 and x_max2 > 0 and force >= 0, "invalid bottoming state")
    x1 = min(force / k1, x_max1)
    x2 = min(force / k2, x_max2)
    return x1, x2, x1 + x2


def unequal_gap_parallel_force(
    k1: Fraction,
    k2: Fraction,
    gap: Fraction,
    x: Fraction,
) -> tuple[Fraction, Fraction, Fraction]:
    """Return (F1, F2, F_total) when spring 2 engages after gap delta."""
    require(k1 > 0 and k2 > 0 and gap >= 0 and x >= 0, "invalid parallel gap state")
    f1 = k1 * x
    f2 = k2 * max(Fraction(0), x - gap)
    return f1, f2, f1 + f2


def unequal_gap_parallel_disp(
    k1: Fraction,
    k2: Fraction,
    gap: Fraction,
    force: Fraction,
) -> Fraction:
    """Inverse of unequal_gap_parallel_force for F >= 0."""
    require(k1 > 0 and k2 > 0 and gap >= 0 and force >= 0, "invalid parallel gap load")
    engage_force = k1 * gap
    if force <= engage_force:
        return force / k1
    return (force + k2 * gap) / (k1 + k2)


def floor_series(a: int, b: int) -> int:
    """Compose integer stiffnesses and floor the result in the chosen unit.

    For positive a,b the result is zero iff (a-1)(b-1) < 1, i.e. min(a,b)=1.
    A triple containing 1 gives zero in either grouping: a first pair with 1
    produces 0, and a final pair with 1 produces 0 even if its partner is 0.
    All other positive triples have positive intermediates. No grouping of
    three positive inputs ever calls floor_series(0, 0).
    """
    require(a >= 0 and b >= 0 and a + b > 0, "invalid stiffness inputs")
    return (a * b) // (a + b)


def section_benchmark() -> dict[str, dict[str, int | str]]:
    """Issue #19 supplies k=(120, 360) N/m and F=9 N for this ideal control."""
    k1, k2, force = Fraction(120), Fraction(360), Fraction(9)
    c1, c2 = 1 / k1, 1 / k2
    c_s = c1 + c2
    k_s = 1 / c_s
    x1, x2 = force * c1, force * c2
    x_s = x1 + x2
    e1 = force * force / (2 * k1)
    e2 = force * force / (2 * k2)
    e_s = force * force / (2 * k_s)
    require(k_s == 90 and c_s == Fraction(1, 90) and x_s == Fraction(1, 10), "series benchmark failed")
    require(x1 == Fraction(3, 40) and x2 == Fraction(1, 40), "component stretches failed")
    require(e1 == Fraction(27, 80) and e2 == Fraction(9, 80) and e1 + e2 == e_s == Fraction(9, 20), "energy failed")
    require(k1 * x1 * x1 / 2 == e1 and k2 * x2 * x2 / 2 == e2, "hooke energy form failed")

    k_add = k1 + k2
    x_add = force / k_add
    ratio = x_s / x_add
    f1_p, f2_p = k1 * x_add, k2 * x_add
    e1_p = k1 * x_add * x_add / 2
    e2_p = k2 * x_add * x_add / 2
    e_p = force * force / (2 * k_add)
    require(k_add == 480 and x_add == Fraction(3, 160), "parallel benchmark failed")
    require(ratio == Fraction(16, 3) and ratio >= 4, "series/add ratio failed")
    require(f1_p == Fraction(9, 4) and f2_p == Fraction(27, 4) and f1_p + f2_p == force, "parallel load failed")
    require(e1_p + e2_p == e_p == Fraction(27, 320), "parallel energy failed")

    return {
        "inputs": {"k1_n_per_m": 120, "k2_n_per_m": 360, "force_n": 9},
        "series": {
            "c1_m_per_n": str(c1),
            "c2_m_per_n": str(c2),
            "c1_mm_per_n": str(c1 * 1000),
            "c2_mm_per_n": str(c2 * 1000),
            "c_s_m_per_n": str(c_s),
            "c_s_mm_per_n": str(c_s * 1000),
            "k_s_n_per_m": str(k_s),
            "x1_m": str(x1),
            "x2_m": str(x2),
            "x_s_m": str(x_s),
            "e1_j": str(e1),
            "e2_j": str(e2),
            "e_total_j": str(e_s),
        },
        "wrong_stiffness_sum": {
            "k_add_n_per_m": str(k_add),
            "x_add_m": str(x_add),
            "ratio_x_s_over_x_add": str(ratio),
        },
        "parallel_equal_extension": {
            "k_p_n_per_m": str(k_add),
            "x_p_m": str(x_add),
            "f1_n": str(f1_p),
            "f2_n": str(f2_p),
            "e_total_j": str(e_p),
        },
    }


def section_self_weight() -> dict[str, object]:
    """(a) Vertical heavy springs under uniform gravity."""
    k1, k2, force = Fraction(120), Fraction(360), Fraction(9)
    w1, w2 = Fraction(6), Fraction(6)

    # Cross-check continuum formula against exact Fraction Riemann sums.
    riemann_rows = []
    closed_1 = single_heavy_stretch(k1, w1, force + w2)
    closed_2 = single_heavy_stretch(k2, w2, force)
    for n in range(1, 17):
        left_1 = riemann_heavy_stretch(k1, w1, force + w2, n, "left")
        mid_1 = riemann_heavy_stretch(k1, w1, force + w2, n, "midpoint")
        right_1 = riemann_heavy_stretch(k1, w1, force + w2, n, "right")
        require(mid_1 == closed_1, f"midpoint mismatch for spring 1 at N={n}")
        require(mid_1 - left_1 == right_1 - mid_1 == w1 / (2 * n * k1), f"quadrature error at N={n}")
        mid_2 = riemann_heavy_stretch(k2, w2, force, n, "midpoint")
        require(mid_2 == closed_2, f"midpoint mismatch for spring 2 at N={n}")
        riemann_rows.append(
            {
                "n": n,
                "spring1_left_m": str(left_1),
                "spring1_midpoint_m": str(mid_1),
                "spring1_right_m": str(right_1),
                "spring1_closed_m": str(closed_1),
                "spring2_midpoint_m": str(mid_2),
            }
        )

    dl_12 = heavy_series_stretch(k1, w1, k2, w2, force)
    dl_21 = heavy_series_stretch(k2, w2, k1, w1, force)
    diff = dl_12 - dl_21
    formula_diff = (k2 * w2 - k1 * w1) / (k1 * k2)
    require(dl_12 == Fraction(11, 60) and dl_21 == Fraction(3, 20), "equal-weight stretches failed")
    require(diff == formula_diff == Fraction(1, 30), "order difference formula failed")

    # Verify order difference is independent of end load F and tangent compliance is 1/90.
    dl_12_0 = heavy_series_stretch(k1, w1, k2, w2, Fraction(0))
    dl_21_0 = heavy_series_stretch(k2, w2, k1, w1, Fraction(0))
    require(dl_12_0 == Fraction(1, 12) and dl_21_0 == Fraction(1, 20), "unloaded hanging lengths failed")
    require(dl_12 - dl_12_0 == dl_21 - dl_21_0 == Fraction(1, 10), "tare stretch failed")
    for f_test in (Fraction(0), Fraction(3), Fraction(9), Fraction(25, 2)):
        a0 = heavy_series_stretch(k1, w1, k2, w2, f_test)
        b0 = heavy_series_stretch(k2, w2, k1, w1, f_test)
        require(a0 - b0 == formula_diff, "order difference varied with F")
        if f_test > 0:
            require(f_test / a0 < 90 and f_test / b0 < 90, "apparent F/X ratio must be below 90")
        for df in (Fraction(1, 7), Fraction(1), Fraction(3)):
            a1 = heavy_series_stretch(k1, w1, k2, w2, f_test + df)
            b1 = heavy_series_stretch(k2, w2, k1, w1, f_test + df)
            require((a1 - a0) / df == Fraction(1, 90), "tangent compliance 1->2 failed")
            require((b1 - b0) / df == Fraction(1, 90), "tangent compliance 2->1 failed")

    apparent_12 = force / dl_12
    apparent_21 = force / dl_21
    eq_secant_12 = force / (dl_12 - dl_12_0)
    eq_secant_21 = force / (dl_21 - dl_21_0)
    require(apparent_12 == Fraction(540, 11) and apparent_21 == Fraction(60), "apparent ratios failed")
    require(eq_secant_12 == eq_secant_21 == 90, "equilibrium-to-equilibrium secant failed")

    p12 = check_heavy_equilibrium(k1, w1, k2, w2, force)
    p21 = check_heavy_equilibrium(k2, w2, k1, w1, force)
    p12_zero = check_heavy_equilibrium(k1, w1, k2, w2, Fraction(0))
    p21_zero = check_heavy_equilibrium(k2, w2, k1, w1, Fraction(0))
    require(p12 == (Fraction(47, 30), Fraction(-89, 60), Fraction(-33, 20)), "1->2 potential")
    require(p21 == (Fraction(16, 15), Fraction(-47, 60), Fraction(-27, 20)), "2->1 potential")
    # Each order puts the same two tension profiles on different compliances.
    strain_difference = p12.elastic - p21.elastic
    require(strain_difference == (force + w1) * diff == Fraction(1, 2), "strain energy difference")
    # With half of each weight at each end, the massless springs carry 18 and 12 N.
    lumped12 = 18**2 / (2 * k1) + 12**2 / (2 * k2)
    lumped21 = 18**2 / (2 * k2) + 12**2 / (2 * k1)
    lumped_loss = p12.elastic - lumped12
    require(lumped_loss == p21.elastic - lumped21 == Fraction(1, 60), "lumped energy correction")

    # Commutativity-restored control: k1*W1 == k2*W2 == 1080.
    wc1, wc2 = Fraction(9), Fraction(3)
    require(k1 * wc1 == k2 * wc2 == 1080, "control balance failed")
    ctrl_12 = heavy_series_stretch(k1, wc1, k2, wc2, force)
    ctrl_21 = heavy_series_stretch(k2, wc2, k1, wc1, force)
    ctrl_12_0 = heavy_series_stretch(k1, wc1, k2, wc2, Fraction(0))
    ctrl_21_0 = heavy_series_stretch(k2, wc2, k1, wc1, Fraction(0))
    require(ctrl_12 == ctrl_21 == Fraction(1, 6), "balanced control failed")
    require(ctrl_12_0 == ctrl_21_0 == Fraction(1, 15), "balanced unloaded failed")
    require(ctrl_12 - ctrl_12_0 == Fraction(1, 10), "balanced tare stretch failed")
    ctrl_eq_secant = force / (ctrl_12 - ctrl_12_0)
    require(ctrl_eq_secant == 90, "balanced equilibrium secant failed")

    # A common guided displacement requires bilateral springs at small loads.
    par_0 = heavy_parallel_state(k1, w1, k2, w2, Fraction(0))
    par_6 = heavy_parallel_state(k1, w1, k2, w2, Fraction(6))
    par_9 = heavy_parallel_state(k1, w1, k2, w2, force)
    require(par_0["x_m"] == Fraction(1, 80), "parallel unloaded x failed")
    require(par_0["t1_n"] == Fraction(-3, 2) and par_0["t2_n"] == Fraction(3, 2), "parallel unloaded forces failed")
    require(par_6["x_m"] == Fraction(1, 40) and par_6["t1_n"] == 0 and par_6["t2_n"] == 6, "slack threshold failed")
    require(
        par_9 == {"x_m": Fraction(1, 32), "t1_n": Fraction(3, 4), "t2_n": Fraction(33, 4)},
        "parallel loaded state failed",
    )
    require((par_9["x_m"] - par_0["x_m"]) / force == Fraction(1, 480), "parallel tangent compliance failed")

    return {
        "baseline_caveat": (
            "Measure each order from its own hanging equilibrium at F = 0 to obtain "
            "the same incremental compliance of 1/90 m/N."
        ),
        "idealization_limits": (
            "Weight and compliance are uniform per unit free length. The springs remain "
            "vertical and linear throughout."
        ),
        "riemann_cross_check_n1_to_16": riemann_rows,
        "equal_weight_counterexample": {
            "w1_n": 6,
            "w2_n": 6,
            "force_n": 9,
            "order_1_over_2_dl_m": q_pair(dl_12),
            "order_1_over_2_unloaded_m": str(dl_12_0),
            "order_1_over_2_tare_stretch_m": str(dl_12 - dl_12_0),
            "order_1_over_2_load_over_total_extension_n_per_m": q_pair(apparent_12),
            "order_2_over_1_dl_m": q_pair(dl_21),
            "order_2_over_1_unloaded_m": str(dl_21_0),
            "order_2_over_1_tare_stretch_m": str(dl_21 - dl_21_0),
            "order_2_over_1_load_over_total_extension_n_per_m": q_pair(apparent_21),
            "equilibrium_secant_0_to_9n_n_per_m": str(eq_secant_12),
            "order_diff_12_minus_21_m": q_pair(diff),
            "order_1_over_2_energy": heavy_energy_balance(p12, p12_zero),
            "order_2_over_1_energy": heavy_energy_balance(p21, p21_zero),
            "elastic_diff_12_minus_21_j": str(strain_difference),
            "elastic_energy_omitted_by_lumping_j": str(lumped_loss),
            "tangent_compliance_m_per_n": "1/90",
            "tangent_stiffness_n_per_m": "90",
        },
        "commutativity_restored_control": {
            "w1_n": 9,
            "w2_n": 3,
            "k1_w1_eq_k2_w2": 1080,
            "force_n": 9,
            "order_1_over_2_dl_m": q_pair(ctrl_12),
            "order_2_over_1_dl_m": q_pair(ctrl_21),
            "order_diff_m": "0",
            "unloaded_m": str(ctrl_12_0),
            "load_over_total_extension_at_9n_n_per_m": str(force / ctrl_12),
            "equilibrium_secant_0_to_9n_n_per_m": str(ctrl_eq_secant),
        },
        "parallel_heavy_springs": {
            "w1_n": 6,
            "w2_n": 6,
            "tangent_stiffness_n_per_m": "480",
            "unloaded_x_m": str(par_0["x_m"]),
            "unloaded_t1_n": str(par_0["t1_n"]),
            "unloaded_t2_n": str(par_0["t2_n"]),
            "spring1_zero_tension_load_n": "6",
            "at_9n_x_m": str(par_9["x_m"]),
            "at_9n_t1_n": str(par_9["t1_n"]),
            "at_9n_t2_n": str(par_9["t2_n"]),
            "slack_note": (
                "At F=0 the bottom quarter of spring 1 is compressed, with -3/2 N at "
                "the bottom and +9/2 N at the top. For F<6 N the straight solution "
                "is inadmissible for a tension-only spring."
            ),
        },
    }


def section_piecewise() -> dict[str, object]:
    """(b) Preload initial tension, solid-height bottoming, and unequal free lengths."""
    k1, k2, force = Fraction(120), Fraction(360), Fraction(9)
    f0_1, f0_2 = Fraction(3), Fraction(6)
    zero = Fraction(0)

    # 1. Initial tension in series.
    def preload(f: Fraction) -> Fraction:
        return preload_series_stretch(k1, f0_1, k2, f0_2, f)[2]

    x5 = preload(Fraction(5))
    x1, x2, x9 = preload_series_stretch(k1, f0_1, k2, f0_2, force)
    require(preload(Fraction(2)) == preload(f0_1) == 0, "preload closed regime failed")
    require(x5 == Fraction(1, 60) and preload(f0_2) == Fraction(1, 40), "first opening failed")
    require(
        (x1, x2, x9) == (Fraction(1, 20), Fraction(1, 120), Fraction(7, 120)),
        "extensions after both springs open",
    )
    require(x9 == (force - Fraction(15, 4)) / 90, "preload affine offset failed")
    require(preload_series_stretch(k2, f0_2, k1, f0_1, force)[2] == x9, "preload order failed")

    energy5 = preload_series_energy(k1, f0_1, k2, f0_2, Fraction(5))
    work5, star5 = check_piecewise_energy([zero, f0_1, Fraction(5)], preload, energy5[2])
    require((work5, star5) == (Fraction(1, 15), Fraction(1, 60)), "preload F=5 energy failed")
    preload_energy = preload_series_energy(k1, f0_1, k2, f0_2, force)
    work_preload, star_preload = check_piecewise_energy([zero, f0_1, f0_2, force], preload, preload_energy[2])
    require(preload_energy == (Fraction(3, 10), Fraction(1, 16), Fraction(29, 80)), "preload F=9 energy split failed")
    require(star_preload == Fraction(13, 80), "preload complementary energy failed")

    # 2. Series compression-spring bottoming.
    x_max1, x_max2 = Fraction(1, 40), Fraction(1, 20)
    f_b1, f_b2 = k1 * x_max1, k2 * x_max2
    require((f_b1, f_b2) == (3, 18), "bottoming thresholds failed")
    cb_3 = bottoming_series_compression(k1, x_max1, k2, x_max2, Fraction(3))
    cb_9 = bottoming_series_compression(k1, x_max1, k2, x_max2, force)
    require(cb_3 == (Fraction(1, 40), Fraction(1, 120), Fraction(1, 30)), "bottoming at 3 N failed")
    require(cb_9 == (Fraction(1, 40), Fraction(1, 40), Fraction(1, 20)), "bottoming at 9 N failed")
    require((cb_9[2] - cb_3[2]) / (force - f_b1) == Fraction(1, 360), "bottomed tangent compliance failed")
    require(cb_9[2] != force / 90 and cb_9[2] != Fraction(1, 24), "bottoming control failed")

    def compression(f: Fraction) -> Fraction:
        return bottoming_series_compression(k1, x_max1, k2, x_max2, f)[2]

    e_bot_1 = k1 * cb_9[0]**2 / 2
    e_bot_2 = k2 * cb_9[1]**2 / 2
    require(e_bot_1 == Fraction(3, 80) and e_bot_2 == Fraction(9, 80), "bottoming energy split failed")
    w_bot_9, star_bot = check_piecewise_energy([zero, f_b1, force], compression, e_bot_1 + e_bot_2)
    require((w_bot_9, star_bot) == (Fraction(3, 20), Fraction(3, 10)), "bottoming energy failed")
    locked = (k1 * x_max1**2 + k2 * x_max2**2) / 2
    require(compression(f_b2) == compression(Fraction(21)) == Fraction(3, 40), "second stop failed")
    _, star_18 = check_piecewise_energy([zero, f_b1, f_b2], compression, locked)
    _, star_21 = check_piecewise_energy([zero, f_b1, f_b2, Fraction(21)], compression, locked)
    require(
        (locked, star_18, star_21) == (Fraction(39, 80), Fraction(69, 80), Fraction(87, 80)),
        "locked compression energy failed",
    )

    # 3. Parallel unequal free lengths.
    gap = Fraction(1, 100)
    f_gap = unequal_gap_parallel_force(k1, k2, gap, gap)[2]
    x_gap_9 = unequal_gap_parallel_disp(k1, k2, gap, force)
    f_gap_9 = unequal_gap_parallel_force(k1, k2, gap, x_gap_9)
    x_ideal_p = force / (k1 + k2)
    require(f_gap == Fraction(6, 5), "gap engagement force failed")
    require(x_gap_9 == Fraction(21, 800), "gap displacement at 9 N failed")
    require(f_gap_9 == (Fraction(63, 20), Fraction(117, 20), force), "gap force split at 9 N failed")
    require(x_gap_9 / x_ideal_p == Fraction(7, 5), "gap ratio vs ideal failed")

    def gap_displacement(f: Fraction) -> Fraction:
        return unequal_gap_parallel_disp(k1, k2, gap, f)

    e_gap_1 = k1 * x_gap_9 * x_gap_9 / 2
    e_gap_2 = k2 * (x_gap_9 - gap)**2 / 2
    require(e_gap_1 == Fraction(1323, 32000) and e_gap_2 == Fraction(1521, 32000), "gap energy split failed")
    w_gap_9, star_gap = check_piecewise_energy([zero, f_gap, force], gap_displacement, e_gap_1 + e_gap_2)
    require((w_gap_9, star_gap) == (Fraction(711, 8000), Fraction(1179, 8000)), "gap energy failed")

    return {
        "series_preload": {
            "k1_n_per_m": 120,
            "f0_1_n": 3,
            "k2_n_per_m": 360,
            "f0_2_n": 6,
            "regimes": {
                "0_to_3_n": {"compliance_m_per_n": "0", "x_at_3n_m": "0", "ideal_x_at_3n_m": "1/30"},
                "3_to_6_n": {
                    "tangent_stiffness_n_per_m": "120",
                    "x_at_5n_m": q_pair(x5),
                    "energy_at_5n_j": str(energy5[2]),
                    "complementary_energy_at_5n_j": str(star5),
                    "ideal_x_at_5n_m": "1/18",
                },
                "above_6_n": {
                    "tangent_stiffness_n_per_m": "90",
                    "affine_formula": "(F - 15/4) / 90",
                    "x_at_9n_m": q_pair(x9),
                    "x1_at_9n_m": str(x1),
                    "x2_at_9n_m": str(x2),
                    "secant_at_9n_n_per_m": q_pair(force / x9),
                    "e1_at_9n_j": str(preload_energy[0]),
                    "e2_at_9n_j": str(preload_energy[1]),
                    "e_total_at_9n_j": str(preload_energy[2]),
                    "work_integral_0_to_9n_j": str(work_preload),
                    "complementary_energy_at_9n_j": str(star_preload),
                    "ideal_x_at_9n_m": "1/10",
                    "ideal_energy_at_9n_j": "9/20",
                },
            },
        },
        "series_bottoming": {
            "k1_n_per_m": 120,
            "x_max1_m": "1/40",
            "f_bottom1_n": "3",
            "k2_n_per_m": 360,
            "x_max2_m": "1/20",
            "f_bottom2_n": "18",
            "x_at_3n_m": str(cb_3[2]),
            "tangent_stiffness_between_3_and_18n_n_per_m": str(k2),
            "travel_limit_m": str(x_max1 + x_max2),
            "locked_energy_j": str(locked),
            "complementary_energy_at_18n_j": str(star_18),
            "complementary_energy_at_21n_j": str(star_21),
            "x1_at_9n_m": str(cb_9[0]),
            "x2_at_9n_m": str(cb_9[1]),
            "x_at_9n_m": q_pair(cb_9[2]),
            "secant_at_9n_n_per_m": str(force / cb_9[2]),
            "incremental_x_3_to_9n_m": str(cb_9[2] - cb_3[2]),
            "e1_at_9n_j": str(e_bot_1),
            "e2_at_9n_j": str(e_bot_2),
            "e_total_at_9n_j": str(e_bot_1 + e_bot_2),
            "work_integral_0_to_9n_j": str(w_bot_9),
            "complementary_energy_at_9n_j": str(star_bot),
            "ideal_x_at_9n_m": "1/10",
            "series_equilibrium_note": (
                "The first spring carries 3 N and its stop carries 6 N. "
                "The second spring carries their sum, 9 N."
            ),
        },
        "parallel_unequal_free_lengths": {
            "k1_n_per_m": 120,
            "k2_n_per_m": 360,
            "gap_m": "1/100",
            "engagement_force_n": str(f_gap),
            "tangent_stiffness_before_gap_n_per_m": "120",
            "tangent_stiffness_after_gap_n_per_m": "480",
            "affine_force_after_gap": "480*x - 18/5",
            "x_at_9n_m": q_pair(x_gap_9),
            "f1_at_9n_n": str(f_gap_9[0]),
            "f2_at_9n_n": str(f_gap_9[1]),
            "secant_at_9n_n_per_m": q_pair(force / x_gap_9),
            "ideal_parallel_x_at_9n_m": q_pair(x_ideal_p),
            "ratio_x_over_ideal_parallel": str(x_gap_9 / x_ideal_p),
            "e1_at_9n_j": str(e_gap_1),
            "e2_at_9n_j": str(e_gap_2),
            "e_total_at_9n_j": str(e_gap_1 + e_gap_2),
            "work_integral_0_to_9n_j": str(w_gap_9),
            "complementary_energy_at_9n_j": str(star_gap),
            "ideal_parallel_energy_at_9n_j": str(force * force / (2 * (k1 + k2))),
        },
    }


def floor_example(a: int, b: int, c: int) -> dict[str, object]:
    ab, bc = floor_series(a, b), floor_series(b, c)
    return {
        "triple": [a, b, c],
        "fl_ab": ab,
        "fl_bc": bc,
        "lhs_fl_ab_c": floor_series(ab, c),
        "rhs_fl_a_bc": floor_series(a, bc),
        "exact_series_n_per_m": str(1 / (Fraction(1, a) + Fraction(1, b) + Fraction(1, c))),
    }


def floor_series_sweep() -> dict[str, object]:
    """Check the zero criterion and measure grouping errors on ordered triples."""
    values = range(1, 31)
    failures = positive = zero_intermediate = zero_failures = 0
    examples = {}
    for a, b, c in product(values, repeat=3):
        ab, bc = floor_series(a, b), floor_series(b, c)
        left, right = floor_series(ab, c), floor_series(a, bc)
        has_zero = ab == 0 or bc == 0
        require(has_zero == (min(a, b, c) == 1), "zero-intermediate criterion failed")
        if has_zero:
            zero_intermediate += 1
            zero_failures += left != right
            require(left == right == 0, "a unit input must collapse both groupings")
        # Rounding the inner pair loses less than one unit before the final floor.
        once = (a * b * c) // (a * b + b * c + c * a)
        require(0 <= once - left <= 1 and 0 <= once - right <= 1, "one-unit bound failed")
        if left == right:
            continue
        failures += 1
        if failures == 1:
            examples["first_lex_witness"] = floor_example(a, b, c)
        if left > 0 and right > 0:
            positive += 1
            if positive == 1:
                examples["first_positive_outputs_witness"] = floor_example(a, b, c)

    require(zero_intermediate == 30**3 - 29**3 and zero_failures == 0, "zero counts failed")
    require((failures, positive) == (6890, 5074), "floor-series counts failed")
    return {
        "domain": "[1..30]^3",
        "total_triples": len(values)**3,
        "non_associative_triples": failures,
        "positive_outputs_non_associative_triples": positive,
        "zero_intermediate_triples": zero_intermediate,
        "zero_intermediate_non_associative_triples": zero_failures,
        **examples,
    }


def section_quantization() -> dict[str, dict[str, Any]]:
    """Compare rounding each compliance, their sum, and intermediate stiffnesses."""
    k1, k2, force = 120, 360, 9
    c1_floor, c2_floor = 1000 // k1, 1000 // k2
    c_exact = Fraction(1000, k1) + Fraction(1000, k2)
    x_floor_mm = force * (c1_floor + c2_floor)
    x_floor_sum_mm = force * (c_exact // 1)
    x_exact_mm = force * c_exact
    rel_err = (x_floor_mm - x_exact_mm) / x_exact_mm
    require((x_floor_mm, x_floor_sum_mm, x_exact_mm) == (90, 99, 100), "floor compliance failed")
    require(rel_err == Fraction(-1, 10), "floor error failed")

    control = floor_example(100, 150, 300)
    require(control["fl_ab"] == 60 and control["fl_bc"] == 100, "control intermediates failed")
    require(control["lhs_fl_ab_c"] == control["rhs_fl_a_bc"] == 50, "exact control failed")
    require(control["exact_series_n_per_m"] == "50", "rational control failed")
    return {
        "issue_19_floor_compliance": {
            "k1_n_per_m": k1,
            "k2_n_per_m": k2,
            "c1_floor_mm_per_n": c1_floor,
            "c2_floor_mm_per_n": c2_floor,
            "c_sum_floor_mm_per_n": c1_floor + c2_floor,
            "exact_c_s_mm_per_n": str(c_exact),
            "exact_k_s_n_per_m": str(1000 / c_exact),
            "predicted_x_at_9n_mm": x_floor_mm,
            "floor_sum_once_x_at_9n_mm": x_floor_sum_mm,
            "exact_x_at_9n_mm": int(x_exact_mm),
            "relative_error": str(rel_err),
        },
        "floor_series_associativity_sweep": floor_series_sweep(),
        "exact_integer_control": control,
    }


def build_report() -> dict[str, Any]:
    return {
        "task": "spring-compose",
        "issue": 19,
        "source": "hooke",
        "rattle_build_executed": False,
        "benchmark": section_benchmark(),
        "self_weight": section_self_weight(),
        "piecewise_nonlinearity": section_piecewise(),
        "quantization": section_quantization(),
    }


def format_text(report: dict[str, Any]) -> str:
    b = report["benchmark"]
    sw = report["self_weight"]
    pw = report["piecewise_nonlinearity"]
    qz = report["quantization"]
    ew = sw["equal_weight_counterexample"]
    energy12, energy21 = ew["order_1_over_2_energy"], ew["order_2_over_1_energy"]
    cc = sw["commutativity_restored_control"]
    par = sw["parallel_heavy_springs"]
    pre = pw["series_preload"]["regimes"]
    bot = pw["series_bottoming"]
    gap = pw["parallel_unequal_free_lengths"]
    fc = qz["issue_19_floor_compliance"]
    swp = qz["floor_series_associativity_sweep"]
    ctrl = qz["exact_integer_control"]
    first = swp["first_lex_witness"]
    positive = swp["first_positive_outputs_witness"]
    return "\n".join(
        [
            "Issue #19 (spring-compose) exact Fraction boundary checks",
            f"rattle_build_executed: {str(report['rattle_build_executed']).lower()}",
            "",
            "[0] Benchmark (k1=120, k2=360 N/m, F=9 N)",
            f"  series: k_s={b['series']['k_s_n_per_m']} N/m, c_s={b['series']['c_s_m_per_n']} m/N, "
            f"x_s={b['series']['x_s_m']} m, E={b['series']['e_total_j']} J",
            f"  wrong k1+k2: k_add={b['wrong_stiffness_sum']['k_add_n_per_m']} N/m, "
            f"x_add={b['wrong_stiffness_sum']['x_add_m']} m, ratio={b['wrong_stiffness_sum']['ratio_x_s_over_x_add']}",
            "",
            "[a] Vertical heavy springs (W1=W2=6 N, F=9 N, Riemann midpoint verified N=1..16)",
            f"  1->2: dL={ew['order_1_over_2_dl_m']['exact']} m, F/dL={ew['order_1_over_2_load_over_total_extension_n_per_m']['exact']} N/m",
            f"  2->1: dL={ew['order_2_over_1_dl_m']['exact']} m, F/dL={ew['order_2_over_1_load_over_total_extension_n_per_m']['exact']} N/m",
            f"  equilibrium secant 0->9 N={ew['equilibrium_secant_0_to_9n_n_per_m']} N/m, "
            f"order diff={ew['order_diff_12_minus_21_m']['exact']} m, tangent compliance={ew['tangent_compliance_m_per_n']} m/N",
            "  U_el, U_grav (springs and load), total potential (J), gradient=(0,0) N",
            f"    1->2: {energy12['elastic_j']}, {energy12['total_gravity_j']}, {energy12['total_potential_j']}",
            f"    2->1: {energy21['elastic_j']}, {energy21['total_gravity_j']}, {energy21['total_potential_j']}",
            f"  elastic difference={ew['elastic_diff_12_minus_21_j']} J, "
            f"work from 0 to 9 N={energy12['work_0_to_9n_j']} J either way",
            f"  control W=(9,3): dL={cc['order_1_over_2_dl_m']['exact']} m, diff={cc['order_diff_m']} m",
            f"  parallel W=(6,6): x(0)={par['unloaded_x_m']} m, T1(0)={par['unloaded_t1_n']} N, T2(0)={par['unloaded_t2_n']} N",
            "",
            "[b] Piecewise-linear preload, bottoming, unequal free lengths",
            f"  preload (F0=3,6): x(5)={pre['3_to_6_n']['x_at_5n_m']['exact']} m, "
            f"x(9)={pre['above_6_n']['x_at_9n_m']['exact']} m, "
            f"U={pre['above_6_n']['e_total_at_9n_j']} J, U*={pre['above_6_n']['complementary_energy_at_9n_j']} J",
            f"  bottoming (x_max1=1/40): x(3)={bot['x_at_3n_m']} m, x(9)={bot['x_at_9n_m']['exact']} m, "
            f"U={bot['e_total_at_9n_j']} J, U*={bot['complementary_energy_at_9n_j']} J",
            f"  locked at 18 N: x={bot['travel_limit_m']} m, U={bot['locked_energy_j']} J, "
            f"U*(18)={bot['complementary_energy_at_18n_j']} J, U*(21)={bot['complementary_energy_at_21n_j']} J",
            f"  parallel gap (delta=1/100): F(delta)={gap['engagement_force_n']} N, "
            f"x(9)={gap['x_at_9n_m']['exact']} m ({gap['ratio_x_over_ideal_parallel']}x ideal), "
            f"U={gap['e_total_at_9n_j']} J, U*={gap['complementary_energy_at_9n_j']} J",
            "",
            "[c] Quantization & floor-series non-associativity",
            f"  #19 floor mm/N: c={fc['c1_floor_mm_per_n']}+{fc['c2_floor_mm_per_n']}={fc['c_sum_floor_mm_per_n']} mm/N "
            f"-> x={fc['predicted_x_at_9n_mm']} mm vs {fc['exact_x_at_9n_mm']} mm ({fc['relative_error']}), "
            f"flooring the sum once gives {fc['floor_sum_once_x_at_9n_mm']} mm",
            f"  [1..30]^3 sweep: {swp['non_associative_triples']} / {swp['total_triples']} non-associative, "
            f"first={first['triple']} -> {first['lhs_fl_ab_c']} vs {first['rhs_fl_a_bc']}",
            f"  zero intermediate: {swp['zero_intermediate_triples']} triples, "
            f"{swp['zero_intermediate_non_associative_triples']} disagreements",
            f"  both outputs positive in {swp['positive_outputs_non_associative_triples']} disagreements",
            f"  first positive outputs: {positive['triple']} -> "
            f"{positive['lhs_fl_ab_c']} vs {positive['rhs_fl_a_bc']}",
            f"  exact control {ctrl['triple']}: lhs={ctrl['lhs_fl_ab_c']} rhs={ctrl['rhs_fl_a_bc']} exact={ctrl['exact_series_n_per_m']}",
        ]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", action="store_true", help="emit deterministic UTF-8 JSON")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    report = build_report()
    if args.json:
        sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write(format_text(report) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
