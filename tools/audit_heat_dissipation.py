"""Minimal offline counterexample auditor for kernel/heat r = 1/4 ties-up FTCS.

See docs/heat-dissipation.md for the derivation. This script checks source
snippets and replays four rounding examples in Python
using pure stdlib and explicit runtime checks (no bare assert; -I -O safe).
"""

import argparse
from fractions import Fraction
import json
from pathlib import Path

U8_MAX, U16_MAX = 255, 65535
KERNEL_SNIPPETS = (
    "let r_num: u32 = (alpha as u32) * (dt as u32);",
    "let r_den: u32 = (dx as u32) * (dx as u32);",
    "let w_center: u32 = r_den - 2u32 * r_num;",
    "r_num * (u_left as u32) + w_center * (u_center as u32) + r_num * (u_right as u32);",
    "let rounded: u32 = (num + r_den / 2u32) / r_den;",
    "Some(rounded as u16)",
    "Some(0)",
)


def _require(cond, message):
    if not cond:
        raise RuntimeError(message)


def verify_kernel_stencil_source(repo_root=None):
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parents[1]
    src = (root / "kernel" / "heat" / "src" / "lib.rt").read_text(encoding="utf-8")
    for snippet in KERNEL_SNIPPETS:
        _require(snippet in src, f"Missing expected kernel/heat/src/lib.rt snippet: {snippet}")
    return True


def _validate_params(alpha, dt, dx):
    if any(type(v) is not int for v in (alpha, dt, dx)):
        raise ValueError("alpha, dt, dx must be plain ints")
    if not (0 <= alpha <= U8_MAX and 0 <= dt <= U8_MAX and 1 <= dx <= U8_MAX):
        raise ValueError("alpha, dt must be in u8 and dx in 1..255")
    if 2 * alpha * dt > dx * dx:
        raise ValueError("CFL violated: 2 * alpha * dt > dx^2")


def step_dirichlet(state, alpha=1, dt=1, dx=2, rule="ties-up"):
    """Advance a 1D Dirichlet rod in strict u16 arithmetic mirroring kernel/heat."""
    _validate_params(alpha, dt, dx)
    if len(state) < 3 or any(type(v) is not int or not (0 <= v <= U16_MAX) for v in state):
        raise ValueError("State must have >= 3 plain-int u16 entries (0..65535)")
    r_num, r_den = alpha * dt, dx * dx
    w_center = r_den - 2 * r_num
    out = [0]
    for j in range(1, len(state) - 1):
        num = r_num * state[j - 1] + w_center * state[j] + r_num * state[j + 1]
        if rule == "ties-up":
            nxt = (num + r_den // 2) // r_den
        elif rule == "floor":
            nxt = num // r_den
        elif rule == "half-to-even":
            nxt = int(round(Fraction(num, r_den)))
        else:
            raise ValueError(f"Unknown quantization rule: {rule}")
        out.append(nxt)
    return out + [0]


def step_dirichlet_exact(state, alpha=1, dt=1, dx=2):
    """Advance a 1D Dirichlet rod in exact rational Fraction arithmetic."""
    _validate_params(alpha, dt, dx)
    if len(state) < 3:
        raise ValueError("State must have >= 3 entries")
    r_num, r_den = alpha * dt, dx * dx
    w_center = r_den - 2 * r_num
    vals = [Fraction(v) for v in state]
    return [Fraction(0)] + [
        (r_num * vals[j - 1] + w_center * vals[j] + r_num * vals[j + 1]) / r_den
        for j in range(1, len(vals) - 1)
    ] + [Fraction(0)]


def check_spontaneous_growth():
    u0 = [0, 1, 0, 1, 0]
    u1, u1_rat = step_dirichlet(u0, rule="ties-up"), step_dirichlet_exact(u0)
    u2 = step_dirichlet(u1, rule="ties-up")
    max_err = max(abs(Fraction(a) - b) for a, b in zip(u1, u1_rat))
    sum0, sum1, l2_0, l2_1 = sum(u0), sum(u1), sum(v * v for v in u0), sum(v * v for v in u1)
    _require(u1 == [0, 1, 1, 1, 0] and u2 == u1, "Expected freeze at [0, 1, 1, 1, 0]")
    _require(max(u1) == max(u0) == 1 and max_err == Fraction(1, 2), "Max/ULP check failed")
    _require((sum0, sum1, l2_0, l2_1) == (2, 3, 2, 3), "Expected +50% growth")
    return {
        "u0": u0, "u1": u1, "frozen": True, "max_u1": 1, "max_step_error": str(max_err),
        "sum_before": sum0, "sum_after": sum1, "l2_sq_before": l2_0, "l2_sq_after": l2_1,
        "exact_sum_after": str(sum(u1_rat)), "exact_l2_sq_after": str(sum(v * v for v in u1_rat)),
    }


def check_parabolic_family():
    even_grids = list(range(4, 512, 2))
    for n in even_grids:
        u = [j * (n - j) for j in range(n + 1)]
        for j in range(1, n):
            _require(u[j - 1] + 2 * u[j] + u[j + 1] == 4 * u[j] - 2, f"Identity failed at N={n}")
        _require(step_dirichlet(u, rule="ties-up") == u, f"Parabolic arch failed to freeze at N={n}")
    overflow_rejected = False
    try:
        step_dirichlet([j * (512 - j) for j in range(513)], rule="ties-up")
    except ValueError:
        overflow_rejected = True
    _require(overflow_rejected, "N=512 peak 65536 must overflow u16")
    return {"even_grid_count": len(even_grids), "min_n": 4, "max_n": 510, "max_u16_peak": 255 ** 2, "overflow_n": 512, "overflow_peak": 256 ** 2}


def check_multistep_bound_tightness(grids=(4, 8, 16, 32, 64)):
    results = {}
    for n in grids:
        h, u0 = n // 2, [j * (n - j) for j in range(n + 1)]
        u_fix, u_rat = list(u0), [Fraction(v) for v in u0]
        for k in range(1, h + 1):
            u_fix, u_rat = step_dirichlet(u_fix, rule="ties-up"), step_dirichlet_exact(u_rat)
            err = max(abs(Fraction(a) - b) for a, b in zip(u_fix, u_rat))
            _require(err == Fraction(k, 2), f"Expected exact k/2 at N={n}, k={k}, got {err}")
        u_fix, u_rat = step_dirichlet(u_fix, rule="ties-up"), step_dirichlet_exact(u_rat)
        post_err = abs(Fraction(u_fix[h]) - u_rat[h])
        _require(post_err == Fraction(h + 1, 2) - Fraction(1, 4 ** h), f"Post-arrival mismatch N={n}")
        results[str(n)] = {"exact_tight_steps": h, "peak_exact_ulp": str(Fraction(h, 2)), "post_arrival_ulp": str(post_err)}
    return results


def _evolve_to_freeze(u0, rule, max_steps=500):
    cur, max_err, step1 = list(u0), Fraction(0), None
    for step in range(1, max_steps + 1):
        rat, nxt = step_dirichlet_exact(cur), step_dirichlet(cur, rule=rule)
        max_err = max(max_err, max(abs(Fraction(a) - b) for a, b in zip(nxt, rat)))
        step1 = list(nxt) if step == 1 else step1
        if nxt == cur:
            return {
                "step1": step1, "freeze_step": step - 1, "final_state": cur,
                "final_sum": sum(cur), "final_l2_sq": sum(v * v for v in cur),
                "max_step_error": str(max_err), "within_half_ulp": max_err <= Fraction(1, 2),
            }
        cur = nxt
    raise RuntimeError(f"Did not freeze within {max_steps} steps for rule={rule}")


def compare_quantization_rules(parabolic_n=8):
    cases = {"sawtooth_5": [0, 1, 0, 1, 0], f"parabolic_N{parabolic_n}": [j * (parabolic_n - j) for j in range(parabolic_n + 1)]}
    return {name: {r: _evolve_to_freeze(u0, r) for r in ("ties-up", "floor", "half-to-even")} for name, u0 in cases.items()}


def run_audit(repo_root=None):
    verify_kernel_stencil_source(repo_root)
    return {
        "spontaneous_growth": check_spontaneous_growth(),
        "parabolic_family": check_parabolic_family(),
        "multistep_tightness": check_multistep_bound_tightness(),
        "quantization_comparison": compare_quantization_rules(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify kernel/heat r=1/4 dissipation counterexamples.")
    parser.add_argument("--json", action="store_true", help="Print full JSON report.")
    args = parser.parse_args(argv)
    report = run_audit()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        g, p, t64 = report["spontaneous_growth"], report["parabolic_family"], report["multistep_tightness"]["64"]
        q = report["quantization_comparison"]["parabolic_N8"]
        print("kernel/heat r=1/4 Python replay PASS (source snippets matched, no Rattle execution)")
        print(f"  [0,1,0,1,0] -> {g['u1']}: max={g['max_u1']}, err={g['max_step_error']} ULP, sum {g['sum_before']}->{g['sum_after']} (+50%), L2^2 {g['l2_sq_before']}->{g['l2_sq_after']} (+50%)")
        print(f"  Parabolic u_j=j(N-j): {p['even_grid_count']} even grids N={p['min_n']}..{p['max_n']} frozen (max u16 peak {p['max_u16_peak']}; N={p['overflow_n']} rejected)")
        print(f"  multistep_half_ulp_bound tightness: N=64 attains m/2 for {t64['exact_tight_steps']} steps (peak {t64['peak_exact_ulp']} ULP)")
        print("  Parabolic N=8 (init sum=84) final sums: " + ", ".join(f"{r}={q[r]['final_sum']} (<=1/2 ULP: {q[r]['within_half_ulp']})" for r in ("ties-up", "floor", "half-to-even")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
