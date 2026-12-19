"""Paired negative controls, exact Fraction oracle, and sine-mode benchmark for Stage 2 heat diffusion.

Never certifies a failed build automatically: a nonzero Rattle exit returns
`review_required` (exit code 2 for the full 4-mutant suite; exit code 3 for an
explicit `--mutants` subset) so an independent reviewer inspects the exact
proof obligation that failed. CLI usage errors exit with code 64 (EX_USAGE)
so they never collide with review-required exit codes.
"""

import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

PACKAGE = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_heat"

PINNED = {
    "BUILD.bazel": "7bacceb46b4e2f6feaa87d23fccb7ab7c1659eba67e01d9e455d2f1f93d0c3c2",
    "src/lib.rt": "98f880ead9cdbedf52ed9711d3530a675ecf594c050696d8a49ce2fadd0a98e7",
    "specs/Lib.antt": "9d5a95bfde4455a5287327e97a41c1e5059219b87d2991f7233be8e32ef27529",
    "proofs/Lib.antt": "a677aaf44450da1907103c37c8f370dcc770a6bdb0980ecef73f8d70dd756355",
    "verify_heat.py": "a49f753395a964a250994be2e1da1a1fade275c65d2f593efbcd96c29181287d",
}

# Each semantic mutant modifies 1-2 lines in src/lib.rt while keeping
# BUILD.bazel, specs/Lib.antt, proofs/Lib.antt, and verify_heat.py identical.
MUTANTS = {
    "relax_cfl": {
        "before": b"2u32 * r_num <= r_den",
        "after": b"r_num <= r_den",
        "expected_obligation": (
            "cfl_stable return goal (accepts unstable r in (1/2, 1], e.g. (3, 1, 2) with r = 3/4)"
        ),
        "witness": {"alpha": 3, "dt": 1, "dx": 2},
    },
    "allow_zero_dx": {
        "before": b"if dx == 0 {\n        false",
        "after": b"if dx == 0 && (alpha != 0 || dt != 0) {\n        false",
        "expected_obligation": (
            "cfl_stable return goal at zero spacing (0, 0, 0) violating 0 < dx "
            "and enabling division by r_den = 0 in ftcs_interior_step"
        ),
        "witness": {"alpha": 0, "dt": 0, "dx": 0},
    },
    "stencil_wrong_neighbor": {
        "before": b"r_num * (u_right as u32)",
        "after": b"r_num * (u_left as u32)",
        "expected_obligation": (
            "ftcs_interior_step return goal (HalfUlpClose and ftcs_round_step equality) "
            "broken on asymmetric stencils, e.g. (alpha=1, dt=1, dx=2, ul=0, uc=0, ur=100)"
        ),
        "witness": {"alpha": 1, "dt": 1, "dx": 2, "u_left": 0, "u_center": 0, "u_right": 100},
    },
    "break_dirichlet_bc": {
        "before": b"    } else if is_boundary {\n        Some(0)",
        "after": b"    } else if is_boundary {\n        Some(u_center)",
        "expected_obligation": (
            "step_dirichlet_node return goal (cond is_boundary (next = 0) ...) "
            "broken when boundary node has nonzero u_center, e.g. u_center = 100"
        ),
        "witness": {
            "is_boundary": True, "alpha": 1, "dt": 1, "dx": 2,
            "u_left": 0, "u_center": 100, "u_right": 0,
        },
    },
}


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def snapshot():
    files = {}
    for name, expected in PINNED.items():
        path = PACKAGE / name
        if path.is_symlink() or path.resolve(strict=True) != path:
            raise ValueError(f"Refusing symlink in {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Stage 2 input changed from pinned digest: {name}")
        files[name] = data
    for name, spec in MUTANTS.items():
        if files["src/lib.rt"].count(spec["before"]) != 1:
            raise ValueError(f"Expected exactly one match in src/lib.rt for mutant {name}")
    return files


def mutate(files, mutant_name):
    if mutant_name not in MUTANTS:
        raise ValueError(f"Unknown mutant: {mutant_name}")
    spec = MUTANTS[mutant_name]
    copy = dict(files)
    src = copy["src/lib.rt"]
    if src.count(spec["before"]) != 1:
        raise ValueError(f"Mutant {mutant_name} target not unique in src/lib.rt")
    copy["src/lib.rt"] = src.replace(spec["before"], spec["after"], 1)
    return copy


# ---- Independent exact-Fraction oracle mirroring kernel/heat/{specs,src} ----

def exact_cfl_rat(alpha, dt, dx):
    if dx <= 0:
        return False
    return Fraction(alpha * dt, dx * dx) <= Fraction(1, 2)


def exact_cfl_nat(alpha, dt, dx):
    return dx > 0 and 2 * (alpha * dt) <= dx * dx


def exact_ftcs_rat(alpha, dt, dx, ul, uc, ur):
    r = Fraction(alpha * dt, dx * dx)
    return r * ul + (1 - 2 * r) * uc + r * ur


def impl_cfl_stable(alpha, dt, dx):
    if dx == 0:
        return False
    r_num = alpha * dt
    r_den = dx * dx
    if r_num >= 2**32 or r_den >= 2**32 or 2 * r_num >= 2**32:
        raise OverflowError("u32 overflow in cfl_stable")
    return 2 * r_num <= r_den


def impl_ftcs_interior_step(alpha, dt, dx, ul, uc, ur):
    if not impl_cfl_stable(alpha, dt, dx):
        return None
    r_num = alpha * dt
    r_den = dx * dx
    w_center = r_den - 2 * r_num
    if w_center < 0:
        raise ArithmeticError("u32 underflow in w_center")
    t1 = r_num * ul
    t2 = w_center * uc
    t3 = r_num * ur
    num = t1 + t2 + t3
    biased = num + (r_den // 2)
    if biased >= 2**32:
        raise OverflowError(f"u32 overflow in biased numerator: {biased}")
    rounded = biased // r_den
    if not (0 <= rounded <= 65535):
        raise OverflowError(f"u16 cast overflow: {rounded}")
    return rounded


def impl_step_dirichlet_node(is_boundary, alpha, dt, dx, ul, uc, ur):
    if not impl_cfl_stable(alpha, dt, dx):
        return None
    if is_boundary:
        return 0
    return impl_ftcs_interior_step(alpha, dt, dx, ul, uc, ur)


def _require(condition, message):
    """Explicit runtime check immune to `python3 -O` assert stripping."""
    if not condition:
        raise RuntimeError(message)


def sine_mode_benchmark():
    """Verify 1D homogeneous rod fundamental sine mode on N in {8, 16, 32} at r in {1/4, 1/2}.

    Continuous PDE: du/dt = alpha * d^2 u / dx^2, alpha = 1, L = 1,
    u(0, t) = u(1, t) = 0, u(x, 0) = sin(pi * x),
    u_exact(x, t) = exp(-pi^2 * t) * sin(pi * x) (evaluated via binary64 math.sin/exp).

    Separates three distinct error components:
      1. Discretization error: exact continuous-IC FTCS vs analytical PDE solution.
      2. Fixed-point rounding error: integer u16 kernel (scale S = 10000) vs exact
         rational FTCS on the same quantized IC (proved bound <= M / (2 * S);
         including IC quantization <= (M + 1) / (2 * S)).
      3. IEEE-754 binary64 rounding error: f64 FTCS vs exact rational FTCS on the
         exact same binary64 IC values (bound <= ((1 + gamma_3)^M - 1) * U_0,
         where gamma_3 = 3 * u / (1 - 3 * u), u = 2^-53, exact dyadic r in {1/4, 1/2}).
    """
    scale = 10000
    target_t = 0.05
    u_mach_frac = Fraction(1, 2 ** 53)
    gamma3_frac = (3 * u_mach_frac) / (1 - 3 * u_mach_frac)

    configs = [
        {"r_label": "1/4", "alpha": 1, "dt_int": 1, "dx_int": 2, "r_frac": Fraction(1, 4)},
        {"r_label": "1/2", "alpha": 1, "dt_int": 2, "dx_int": 2, "r_frac": Fraction(1, 2)},
    ]
    rows = []
    for cfg in configs:
        r_frac = cfg["r_frac"]
        r_f = float(r_frac)
        w_f = 1.0 - 2.0 * r_f
        _require(
            Fraction.from_float(r_f) == r_frac and Fraction.from_float(w_f) == 1 - 2 * r_frac,
            f"Non-exact dyadic coefficient for r={cfg['r_label']}",
        )
        alpha_i, dt_i, dx_i = cfg["alpha"], cfg["dt_int"], cfg["dx_int"]
        _require(impl_cfl_stable(alpha_i, dt_i, dx_i), f"CFL failed for r={cfg['r_label']}")

        for n in (8, 16, 32):
            dx = 1.0 / n
            dt = r_f * dx * dx
            steps = max(1, round(target_t / dt))
            t_final = steps * dt

            u_exact_0 = [0.0 if j in (0, n) else math.sin(math.pi * j / n) for j in range(n + 1)]
            u_fixed = [0 if j in (0, n) else int(round(scale * u_exact_0[j])) for j in range(n + 1)]
            u_rat_from_qic = [Fraction(v, scale) for v in u_fixed]
            u_f64 = list(u_exact_0)
            u_rat_from_f64_ic = [Fraction.from_float(v) for v in u_f64]
            u0_f64_max = max(abs(v) for v in u_rat_from_f64_ic)

            max_u_fixed_ever = max(u_fixed)
            min_u_fixed_ever = min(u_fixed)
            for _ in range(steps):
                # Fixed-point integer kernel step
                nxt_fixed = [0] * (n + 1)
                for j in range(n + 1):
                    is_b = (j == 0 or j == n)
                    ul = 0 if is_b else u_fixed[j - 1]
                    uc = u_fixed[j]
                    ur = 0 if is_b else u_fixed[j + 1]
                    val = impl_step_dirichlet_node(is_b, alpha_i, dt_i, dx_i, ul, uc, ur)
                    _require(val is not None, f"Unexpected None at r={cfg['r_label']}, N={n}, j={j}")
                    nxt_fixed[j] = val
                _require(
                    max(nxt_fixed) <= max(u_fixed) and min(nxt_fixed) >= min(u_fixed),
                    f"Discrete max/min principle violated at r={cfg['r_label']}, N={n}",
                )
                u_fixed = nxt_fixed
                max_u_fixed_ever = max(max_u_fixed_ever, max(u_fixed))
                min_u_fixed_ever = min(min_u_fixed_ever, min(u_fixed))

                # Exact rational FTCS from quantized IC
                nxt_rq = [Fraction(0)] * (n + 1)
                for j in range(1, n):
                    nxt_rq[j] = (
                        r_frac * u_rat_from_qic[j - 1]
                        + (1 - 2 * r_frac) * u_rat_from_qic[j]
                        + r_frac * u_rat_from_qic[j + 1]
                    )
                u_rat_from_qic = nxt_rq

                # IEEE-754 binary64 FTCS
                nxt_f64 = [0.0] * (n + 1)
                for j in range(1, n):
                    nxt_f64[j] = r_f * u_f64[j - 1] + w_f * u_f64[j] + r_f * u_f64[j + 1]
                u_f64 = nxt_f64

                # Exact rational FTCS from the exact same binary64 IC values
                nxt_rf = [Fraction(0)] * (n + 1)
                for j in range(1, n):
                    nxt_rf[j] = (
                        r_frac * u_rat_from_f64_ic[j - 1]
                        + (1 - 2 * r_frac) * u_rat_from_f64_ic[j]
                        + r_frac * u_rat_from_f64_ic[j + 1]
                    )
                u_rat_from_f64_ic = nxt_rf

            # Analytical PDE solution & exact continuous-IC FTCS solution at t_final
            s_mode1 = math.sin(math.pi / (2.0 * n)) ** 2
            g_mode1 = 1.0 - 4.0 * r_f * s_mode1
            _require(abs(g_mode1) <= 1.0, f"Unstable mode-1 amplification {g_mode1}")
            decay_exact = math.exp(-(math.pi ** 2) * t_final)
            decay_ftcs = g_mode1 ** steps

            u_exact_T = [0.0 if j in (0, n) else decay_exact * math.sin(math.pi * j / n)
                         for j in range(n + 1)]
            u_ftcs_cont_T = [0.0 if j in (0, n) else decay_ftcs * math.sin(math.pi * j / n)
                             for j in range(n + 1)]

            disc_err = max(abs(u_ftcs_cont_T[j] - u_exact_T[j]) for j in range(n + 1))
            fixed_round_err = max(abs(Fraction(u_fixed[j], scale) - u_rat_from_qic[j])
                                  for j in range(n + 1))
            fixed_round_bound = Fraction(steps, 2 * scale)
            _require(
                fixed_round_err <= fixed_round_bound,
                f"Fixed-point rounding error {fixed_round_err} exceeded bound {fixed_round_bound}",
            )

            fixed_vs_cont_ftcs = max(abs(u_fixed[j] / scale - u_ftcs_cont_T[j]) for j in range(n + 1))
            fixed_total_round_bound = (steps + 1) / (2.0 * scale)
            _require(
                fixed_vs_cont_ftcs <= fixed_total_round_bound + 1e-12,
                f"Fixed-point vs continuous FTCS error {fixed_vs_cont_ftcs} exceeded {fixed_total_round_bound}",
            )

            fixed_total_err = max(abs(u_fixed[j] / scale - u_exact_T[j]) for j in range(n + 1))
            _require(
                fixed_total_err <= disc_err + fixed_total_round_bound + 1e-12,
                f"Fixed-point total error {fixed_total_err} violated triangle inequality",
            )

            f64_round_err = max(abs(Fraction.from_float(u_f64[j]) - u_rat_from_f64_ic[j])
                                for j in range(n + 1))
            f64_round_bound = ((1 + gamma3_frac) ** steps - 1) * u0_f64_max
            _require(
                f64_round_err <= f64_round_bound,
                f"f64 rounding error {f64_round_err} exceeded Higham bound {f64_round_bound}",
            )

            f64_total_err = max(abs(u_f64[j] - u_exact_T[j]) for j in range(n + 1))
            _require(
                f64_total_err <= disc_err + float(f64_round_bound) + 1e-15,
                f"f64 total error {f64_total_err} violated triangle inequality",
            )

            rows.append({
                "r": cfg["r_label"],
                "N": n,
                "steps": steps,
                "t_final": round(t_final, 8),
                "mode1_amp": round(g_mode1, 10),
                "discretization_err": disc_err,
                "fixed_round_err": float(fixed_round_err),
                "fixed_round_bound": float(fixed_round_bound),
                "fixed_total_err": fixed_total_err,
                "f64_round_err": float(f64_round_err),
                "f64_round_bound": float(f64_round_bound),
                "f64_total_err": f64_total_err,
                "max_principle_held": (max_u_fixed_ever <= scale and min_u_fixed_ever >= 0),
            })

    # Verify O(dx^2) spatial convergence rate (~4x reduction when N doubles) for each r
    convergence = {}
    for r_label in ("1/4", "1/2"):
        sub = [row for row in rows if row["r"] == r_label]
        r_8_16 = sub[0]["discretization_err"] / sub[1]["discretization_err"]
        r_16_32 = sub[1]["discretization_err"] / sub[2]["discretization_err"]
        _require(
            r_8_16 > 3.5 and r_16_32 > 3.8,
            f"O(dx^2) convergence check failed for r={r_label}: {r_8_16}, {r_16_32}",
        )
        convergence[r_label] = {
            "ratio_N8_to_N16": round(r_8_16, 4),
            "ratio_N16_to_N32": round(r_16_32, 4),
        }

    # Unstable CFL blow-up witness: r = 3/4 (alpha=3, dt=1, dx=2), N = 8, mode k = 7
    r_bad = Fraction(3, 4)
    n_bad = 8
    steps_bad = 12
    bad_cfl = impl_cfl_stable(3, 1, 2)
    bad_step = impl_ftcs_interior_step(3, 1, 2, 0, 100, 0)
    kernel_rejected = (not bad_cfl) and (bad_step is None)
    _require(kernel_rejected, "Kernel failed to reject unstable r = 3/4 parameters")
    u_bad = [Fraction(0) if j in (0, n_bad) else Fraction.from_float(math.sin(7 * math.pi * j / n_bad))
             for j in range(n_bad + 1)]
    init_max = float(max(abs(v) for v in u_bad))
    for _ in range(steps_bad):
        nxt = [Fraction(0)] * (n_bad + 1)
        for j in range(1, n_bad):
            nxt[j] = r_bad * u_bad[j - 1] + (1 - 2 * r_bad) * u_bad[j] + r_bad * u_bad[j + 1]
        u_bad = nxt
    final_max = float(max(abs(v) for v in u_bad))
    s_bad = math.sin(7 * math.pi / (2 * n_bad)) ** 2
    g_bad = 1.0 - 4.0 * float(r_bad) * s_bad
    _require(
        abs(g_bad) > 1.8 and final_max > 1000.0 * init_max,
        f"Unstable blow-up witness check failed: g={g_bad}, final_max={final_max}",
    )

    return {
        "scale": scale,
        "target_t": target_t,
        "u_mach": float(u_mach_frac),
        "gamma3": float(gamma3_frac),
        "grid_runs": rows,
        "convergence": convergence,
        "unstable_witness": {
            "params": {"alpha": 3, "dt": 1, "dx": 2, "r": "3/4", "N": n_bad, "mode": 7, "steps": steps_bad},
            "kernel_rejected": kernel_rejected,
            "mode_amp": round(g_bad, 6),
            "initial_linf": round(init_max, 6),
            "final_linf": round(final_max, 3),
            "amplification_ratio": round(final_max / init_max, 3),
        },
    }


def reference_audit():
    """Exhaustive small-grid + u8-corner Fraction audit, mutant divergence, and sine benchmark."""
    dense_triples = [(a, dt, dx) for a in range(17) for dt in range(17) for dx in range(17)]
    corners = (0, 1, 2, 127, 128, 254, 255)
    corner_triples = [(a, dt, dx) for a in corners for dt in corners for dx in corners]
    test_triples = list(dict.fromkeys(dense_triples + corner_triples))

    stencil_corners = (
        (0, 0, 0),
        (65535, 65535, 65535),
        (0, 65535, 0),
        (65535, 0, 65535),
        (0, 0, 65535),
        (65535, 0, 0),
        (1, 32768, 65535),
    )

    cfl_accepted = 0
    cfl_rejected = 0
    zero_dx_rejected = 0
    stencil_cases = 0
    max_biased_num = 0

    for a, dt, dx in test_triples:
        rat_ok = exact_cfl_rat(a, dt, dx)
        nat_ok = exact_cfl_nat(a, dt, dx)
        impl_ok = impl_cfl_stable(a, dt, dx)
        _require(rat_ok == nat_ok == impl_ok, f"CFL mismatch on {(a, dt, dx)}")
        if dx == 0:
            _require(not impl_ok, f"Zero dx unexpectedly accepted on {(a, dt, dx)}")
            zero_dx_rejected += 1
        if impl_ok:
            cfl_accepted += 1
        else:
            cfl_rejected += 1

        if impl_ok:
            # Verify boundary node & corner stencils
            _require(
                impl_step_dirichlet_node(True, a, dt, dx, 123, 456, 789) == 0,
                f"Dirichlet boundary failed on {(a, dt, dx)}",
            )
            for ul, uc, ur in stencil_corners:
                out = impl_ftcs_interior_step(a, dt, dx, ul, uc, ur)
                _require(out is not None, f"Unexpected None on stable {(a, dt, dx)}")
                out_dir = impl_step_dirichlet_node(False, a, dt, dx, ul, uc, ur)
                _require(out_dir == out, f"Interior dispatch mismatch on {(a, dt, dx)}")
                exact = exact_ftcs_rat(a, dt, dx, ul, uc, ur)
                _require(
                    abs(exact - out) <= Fraction(1, 2),
                    f"Half-ULP bound failed on {(a, dt, dx, ul, uc, ur)}",
                )
                _require(
                    min(ul, uc, ur) <= out <= max(ul, uc, ur),
                    f"Min/max principle failed on {(a, dt, dx, ul, uc, ur)}",
                )
                _require(
                    impl_ftcs_interior_step(a, dt, dx, ur, uc, ul) == out,
                    f"Spatial symmetry failed on {(a, dt, dx, ul, uc, ur)}",
                )
                r_num = a * dt
                r_den = dx * dx
                biased = r_num * ul + (r_den - 2 * r_num) * uc + r_num * ur + (r_den // 2)
                max_biased_num = max(max_biased_num, biased)
                stencil_cases += 1
            # Constant equilibrium preservation
            _require(
                impl_ftcs_interior_step(a, dt, dx, 12345, 12345, 12345) == 12345,
                f"Constant preservation failed on {(a, dt, dx)}",
            )
        else:
            _require(
                impl_ftcs_interior_step(a, dt, dx, 0, 100, 0) is None,
                f"Unstable interior step not rejected on {(a, dt, dx)}",
            )
            _require(
                impl_step_dirichlet_node(True, a, dt, dx, 0, 100, 0) is None,
                f"Unstable boundary step not rejected on {(a, dt, dx)}",
            )

    # Exact maximum possible biased numerator across all u8^3 x u16^3:
    # dx=255 -> r_den=65025, ul=uc=ur=65535 -> num=65025*65535, bias=32512
    worst_biased = 65025 * 65535 + 65025 // 2
    _require(worst_biased == 4261445887 < 2**32, f"Unexpected worst biased numerator: {worst_biased}")
    _require(max_biased_num == worst_biased, f"Observed max {max_biased_num} != {worst_biased}")

    # Mutant semantic divergence checks in Python
    relax_cfl_divs = sum(
        1 for a, dt, dx in test_triples
        if (dx > 0 and a * dt <= dx * dx) != exact_cfl_rat(a, dt, dx)
    )
    allow_zero_dx_divs = sum(
        1 for a, dt, dx in test_triples
        if (not (dx == 0 and (a != 0 or dt != 0)) and 2 * a * dt <= dx * dx) != exact_cfl_rat(a, dt, dx)
    )
    _require(
        relax_cfl_divs > 0 and allow_zero_dx_divs == 1,
        f"Unexpected CFL mutant divergences: relax={relax_cfl_divs}, zero_dx={allow_zero_dx_divs}",
    )

    # Witness checks for stencil_wrong_neighbor and break_dirichlet_bc
    w_s = MUTANTS["stencil_wrong_neighbor"]["witness"]
    true_s = impl_ftcs_interior_step(w_s["alpha"], w_s["dt"], w_s["dx"],
                                     w_s["u_left"], w_s["u_center"], w_s["u_right"])
    mut_s = impl_ftcs_interior_step(w_s["alpha"], w_s["dt"], w_s["dx"],
                                    w_s["u_left"], w_s["u_center"], w_s["u_left"])
    _require(
        true_s == 25 and mut_s == 0 and abs(exact_ftcs_rat(1, 1, 2, 0, 0, 100) - mut_s) > Fraction(1, 2),
        f"Unexpected stencil mutant witness: true={true_s}, mut={mut_s}",
    )

    w_b = MUTANTS["break_dirichlet_bc"]["witness"]
    true_b = impl_step_dirichlet_node(w_b["is_boundary"], w_b["alpha"], w_b["dt"], w_b["dx"],
                                      w_b["u_left"], w_b["u_center"], w_b["u_right"])
    _require(true_b == 0 and w_b["u_center"] != 0, "Unexpected Dirichlet mutant witness")

    return {
        "rattle_build_executed": False,
        "cfl_triples_tested": len(test_triples),
        "cfl_accepted": cfl_accepted,
        "cfl_rejected": cfl_rejected,
        "zero_dx_rejected": zero_dx_rejected,
        "stencil_cases_verified": stencil_cases,
        "max_biased_u32_numerator": max_biased_num,
        "u32_limit": 2**32 - 1,
        "mutants_python_divergences": {
            "relax_cfl": relax_cfl_divs,
            "allow_zero_dx": allow_zero_dx_divs,
            "stencil_wrong_neighbor_witness": {"expected": true_s, "mutant": mut_s},
            "break_dirichlet_bc_witness": {"expected": true_b, "mutant": w_b["u_center"]},
        },
        "sine_mode_benchmark": sine_mode_benchmark(),
    }


# ---- Real Rattle negative-control build orchestration ----

def build(root, out, label, files):
    compiler = root / "rattle" / "build" / "rattle"
    before = digest(compiler)
    with TemporaryDirectory(prefix=f"heat-{label}-") as directory:
        stage = Path(directory)
        for name, data in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        result = subprocess.run(
            [sys.executable, "-I", "verify_heat.py", str(root)],
            cwd=stage,
            capture_output=True,
        )
        unchanged = all((stage / name).read_bytes() == data for name, data in files.items())
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    stdout.write_bytes(result.stdout)
    stderr.write_bytes(result.stderr)
    return {
        "command": ["python3", "-I", "verify_heat.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_heat.py"},
        "logs_sha256": {p.name: digest(p) for p in (stdout, stderr)},
    }


def _unique_json_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Repeated JSON key: {key}")
        obj[key] = value
    return obj


def matches_receipt(path, run):
    try:
        receipt = json.loads(path.read_bytes(), object_pairs_hook=_unique_json_pairs)
    except ValueError:
        return False
    return (isinstance(receipt, dict)
            and receipt.get("event") == "local_heat_library_build_passed"
            and receipt.get("rattle") == UPSTREAM
            and receipt.get("target") == TARGET
            and isinstance(receipt.get("bazel"), str) and bool(receipt["bazel"].strip())
            and receipt.get("compiler_sha256") == run["compiler_sha256"]
            and receipt.get("inputs_sha256") == run["inputs_sha256"])


def experiment(root, out, report, mutant_names=None):
    files = snapshot()
    all_mutants = list(MUTANTS.keys())
    selected = all_mutants if mutant_names is None else list(dict.fromkeys(mutant_names))
    full_suite = set(selected) == set(all_mutants)
    report["all_mutants"] = all_mutants
    report["mutants_requested"] = selected
    report["full_suite"] = full_suite

    positive = report["positive"] = build(root, out, "positive", files)
    if (positive["exit_code"] != 0 or not positive["unchanged"]
            or not matches_receipt(out / "positive.stdout", positive)):
        return "baseline_inconclusive"

    report["mutants"] = {}
    for name in selected:
        mutated = mutate(files, name)
        (out / f"mutant_{name}.rt").write_bytes(mutated["src/lib.rt"])
        run = report["mutants"][name] = build(root, out, f"mutant_{name}", mutated)
        run["expected_obligation"] = MUTANTS[name]["expected_obligation"]
        run["witness"] = MUTANTS[name]["witness"]
        if (not run["unchanged"]
                or run["compiler_sha256"] != positive["compiler_sha256"]):
            return "inputs_or_compiler_changed"
        if run["exit_code"] == 0:
            return "unexpected_mutant_success"

    # Never credit a nonzero Bazel exit automatically: a reviewer must confirm
    # each mutant failed on the exact expected proof obligation.
    return "review_required" if full_suite else "review_required_subset"


EXIT_USAGE = 64


class _ControlArgumentParser(argparse.ArgumentParser):
    """Use EX_USAGE (64) for CLI errors so they never collide with exit code 2."""

    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def main(argv=None):
    parser = _ControlArgumentParser(description=__doc__)
    parser.add_argument("checkout", nargs="?", type=Path,
                        help="Bootstrapped Rattle repository root")
    parser.add_argument("--output", type=Path,
                        help="New evidence directory outside Rattle")
    parser.add_argument("--mutants", nargs="+", choices=sorted(MUTANTS),
                        help="Subset of mutants to execute (default: all)")
    parser.add_argument("--python-only", action="store_true",
                        help="Run only the exact Fraction oracle, sine-mode benchmark, and pin check")
    args = parser.parse_args(argv)

    if args.python_only:
        if args.checkout is not None or args.output is not None or args.mutants is not None:
            parser.error("--python-only cannot be combined with checkout, --output, or --mutants")
        snapshot()
        print(json.dumps(reference_audit(), indent=2, sort_keys=True))
        return 0

    if args.checkout is None:
        parser.error("Provide bootstrapped Rattle checkout path, or pass --python-only")

    root = args.checkout.resolve(strict=True)
    out = (args.output or PACKAGE.parents[1] / ".runs").resolve()
    if out.is_relative_to(root):
        parser.error("Keep evidence outside the Rattle checkout")
    if args.output:
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
    else:
        out.mkdir(mode=0o700, exist_ok=True)
        out = Path(mkdtemp(prefix="heat-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_heat.py"],
        "runner_sha256": digest(Path(__file__)),
    }
    try:
        report["status"] = experiment(root, out, report, mutant_names=args.mutants)
    except (OSError, ValueError) as error:
        report.update(status="setup_error", error=str(error))
    path = out / "report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(report["status"], path)
    if report["status"] == "review_required":
        return 2
    if report["status"] == "review_required_subset":
        return 3
    return 1


if __name__ == "__main__":
    sys.exit(main())
