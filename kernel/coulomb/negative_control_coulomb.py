"""Paired negative controls and exact Fraction oracle for the Coulomb inverse-square kernel.

Never certifies a failed build automatically: a nonzero Rattle exit returns
`review_required` (exit code 2 for the full 5-mutant suite; exit code 3 for an
explicit `--mutants` subset) so an independent reviewer inspects the exact
proof obligation that failed. CLI usage errors exit with code 64 (EX_USAGE)
so they never collide with review-required exit codes.
"""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

PACKAGE = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_coulomb"

TAU_U32_MAX = 4000
D_U32_MAX = 1000
TOL_DEN = 20
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1

PINNED = {
    "BUILD.bazel": "8d623a1b8335e8673213fa086d0e7f1cee5ac8e4cc69c8b98ab242589718fcac",
    "src/lib.rt": "86ae20409721cef6d5b7d07d827f96e47dbc88047385f3be7d9f27db65494a97",
    "specs/Lib.antt": "ccaa3557915e5266c3e4cfa0b300285081926ca54b046973e5cba88cae74d2d4",
    "proofs/Lib.antt": "3ae9dbe142c69a75f05fb25b35c4ae1fe96a64f10329d9e8d0c286da0128f26a",
    "verify_coulomb.py": "f1c5cf117164b6148859d6b326adb5b56e593ba1322d8e5d17fe3c73c34ca2bd",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_coulomb.py bit-for-bit identical.
MUTANTS = {
    "allow_zero_distance": {
        "before": (
            b"    if tau1 == 0 || d1 == 0 || tau2 == 0 || d2 == 0 {\n"
            b"        false\n"
            b"    } else {\n"
            b"        coulomb_product_u64(tau1, d1) == coulomb_product_u64(tau2, d2)\n"
            b"    }"
        ),
        "after": (
            b"    if tau1 == 0 || tau2 == 0 {\n"
            b"        false\n"
            b"    } else {\n"
            b"        coulomb_product_u64(tau1, d1) == coulomb_product_u64(tau2, d2)\n"
            b"    }"
        ),
        "expected_obligation": (
            "coulomb_exact_match return goal CoulombExactRat (vacuously accepts "
            "zero-distance inputs (36, 0, 144, 0) where 0 == 0)"
        ),
        "witness": [36, 0, 144, 0],
    },
    "linear_instead_of_square": {
        "before": (
            b"    let t64: u64 = tau as u64;\n"
            b"    let d64: u64 = d as u64;\n"
            b"    t64 * (d64 * d64)"
        ),
        "after": (
            b"    let t64: u64 = tau as u64;\n"
            b"    let d64: u64 = d as u64;\n"
            b"    t64 * d64"
        ),
        "expected_obligation": (
            "coulomb_product_u64 return goal (computes linear tau * d instead of "
            "inverse-square tau * d^2, failing Coulomb 1785 Trials 1-2: 36*36=1,296 != 144*18=2,592)"
        ),
        "witness": [36, 36, 144, 18],
    },
    "relax_tolerance": {
        "before": b"        19u64 * lhs <= 20u64 * rhs && 20u64 * rhs <= 21u64 * lhs",
        "after": b"        19u64 * lhs <= 20u64 * rhs && 20u64 * rhs <= 22u64 * lhs",
        "expected_obligation": (
            "coulomb_within_tolerance return goals CoulombWithinTolRat / CoulombWithinTolNat "
            "(relaxes upper tolerance from 1/20 = 5% to 2/20 = 10%)"
        ),
        "witness": [20, 1, 22, 1],
    },
    "invert_monotonicity": {
        "before": b"    coulomb_exact_match(tau1, d1, tau2, d2) && d2 < d1",
        "after": b"    coulomb_exact_match(tau1, d1, tau2, d2) && d1 < d2",
        "expected_obligation": (
            "coulomb_closer_higher_torsion return goal (flips inverse-square monotonicity "
            "d2 < d1 to d1 < d2, contradicting tau1 < tau2 on Coulomb 1785 Trials 1-2 (36,36,144,18))"
        ),
        "witness": [36, 36, 144, 18],
    },
    "narrow_overflow": {
        "before": (
            b"    let t64: u64 = tau as u64;\n"
            b"    let d64: u64 = d as u64;\n"
            b"    t64 * (d64 * d64)"
        ),
        "after": (
            b"    let t32: u32 = tau as u32;\n"
            b"    let d32: u32 = d as u32;\n"
            b"    (t32 * (d32 * d32)) as u64"
        ),
        "expected_obligation": (
            "coulomb_product_u64 overflow_mul obligation in u32 "
            "(tau * d^2 >= 2^32 on unconstrained u16, e.g. (5000, 1000) -> 5,000,000,000)"
        ),
        "witness": [5000, 1000],
    },
}


def check(cond, message):
    """-O-safe assertion helper (never stripped under python3 -O)."""
    if not cond:
        raise RuntimeError(message)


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
            raise ValueError(f"Coulomb kernel input changed from pinned digest: {name}")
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


# ---- Independent Python exact-Fraction oracle ----

def exact_pred_tau(tau1, d1, d2):
    return Fraction(tau1) * (Fraction(d1, d2) ** 2)


def exact_coulomb_equal(tau1, d1, tau2, d2):
    if tau1 <= 0 or d1 <= 0 or tau2 <= 0 or d2 <= 0:
        return False
    return Fraction(tau2) == exact_pred_tau(tau1, d1, d2)


def exact_coulomb_within_tol(tau1, d1, tau2, d2):
    if tau1 <= 0 or d1 <= 0 or tau2 <= 0 or d2 <= 0:
        return False
    pred = exact_pred_tau(tau1, d1, d2)
    return abs(Fraction(tau2) - pred) <= pred / TOL_DEN


def impl_coulomb_product_u64(tau, d):
    check(0 <= tau <= 65535 and 0 <= d <= 65535, f"out of u16: {(tau, d)}")
    val = tau * (d * d)
    check(val <= U64_MAX, f"u64 overflow at {(tau, d)}")
    return val


def impl_coulomb_checked_product_u32(tau, d):
    if tau == 0 or d == 0 or tau > TAU_U32_MAX or d > D_U32_MAX:
        return None
    val = tau * (d * d)
    check(val <= U32_MAX, f"u32 overflow at {(tau, d)}")
    return val


def impl_coulomb_exact_match(tau1, d1, tau2, d2):
    if tau1 == 0 or d1 == 0 or tau2 == 0 or d2 == 0:
        return False
    return impl_coulomb_product_u64(tau1, d1) == impl_coulomb_product_u64(tau2, d2)


def impl_coulomb_within_tolerance(tau1, d1, tau2, d2):
    if tau1 == 0 or d1 == 0 or tau2 == 0 or d2 == 0:
        return False
    lhs = impl_coulomb_product_u64(tau1, d1)
    rhs = impl_coulomb_product_u64(tau2, d2)
    check(21 * lhs <= U64_MAX and 20 * rhs <= U64_MAX, "u64 scaled overflow")
    return (19 * lhs <= 20 * rhs) and (20 * rhs <= 21 * lhs)


def impl_coulomb_closer_higher_torsion(tau1, d1, tau2, d2):
    return impl_coulomb_exact_match(tau1, d1, tau2, d2) and (d2 < d1)


def reference_audit():
    """Verify Coulomb (1785) pp. 573-574 trials, u32/u64 bounds, [0..10]^4 cube, and mutants."""
    # 1. Exact u32 and u64 overflow bounds.
    max_u32_prod = TAU_U32_MAX * (D_U32_MAX ** 2)
    outside_u32_prod = 5000 * (1000 ** 2)
    max_u64_prod = 65535 * (65535 ** 2)
    max_u64_scaled = (TOL_DEN + 1) * max_u64_prod
    check(max_u32_prod == 4000000000 <= U32_MAX, "max_u32_prod mismatch")
    check(outside_u32_prod == 5000000000 > U32_MAX, "outside_u32_prod must overflow u32")
    check(impl_coulomb_checked_product_u32(4000, 1000) == 4000000000, "u32 box edge failed")
    check(impl_coulomb_checked_product_u32(5000, 1000) is None, "u32 gate must reject (5000,1000)")
    check(max_u64_prod == 281462092005375 < (1 << 48) < U64_MAX, "max_u64_prod mismatch")
    check(max_u64_scaled == 5910703932112875 <= U64_MAX, "max_u64_scaled mismatch")

    # 2. Coulomb (1785, pp. 573-574) exact torsion-balance trials.
    # Degrees: Trial 1 (tau=36, d=36), Trial 2 (tau=144, d=18) -> 46,656 exact.
    check(impl_coulomb_product_u64(36, 36) == 46656, "Trial 1 deg product mismatch")
    check(impl_coulomb_product_u64(144, 18) == 46656, "Trial 2 deg product mismatch")
    check(impl_coulomb_exact_match(36, 36, 144, 18), "Trials 1-2 deg must match exactly")
    check(impl_coulomb_closer_higher_torsion(36, 36, 144, 18), "Trial 2 closer => higher torsion")
    check(not impl_coulomb_closer_higher_torsion(144, 18, 36, 36), "Reverse direction false")

    # Half-degrees: Trial 1 (72, 72), Trial 2 (288, 36), Trial 3 raw (1151, 17), rounded (1152, 17), ideal 9 deg (1152, 18).
    p1_hd = impl_coulomb_product_u64(72, 72)
    p2_hd = impl_coulomb_product_u64(288, 36)
    p3_raw = impl_coulomb_product_u64(1151, 17)
    p3_576 = impl_coulomb_product_u64(1152, 17)
    p3_ideal = impl_coulomb_product_u64(1152, 18)
    check(p1_hd == p2_hd == p3_ideal == 373248, "Half-degree exact products must equal 373,248")
    check(p3_raw == 332639 and p3_576 == 332928, "Trial 3 half-degree product mismatch")
    # Exact 3-trial transitivity: (72, 72) ~ (288, 36) ~ (1152, 18)
    check(impl_coulomb_exact_match(72, 72, 288, 36)
          and impl_coulomb_exact_match(288, 36, 1152, 18)
          and impl_coulomb_exact_match(72, 72, 1152, 18),
          "3-trial exact transitivity failed")
    # Trial 3 exact predicted torsion at d = 8.5 deg: 46,656 / 8.5^2 = 186,624 / 289 ~ 645.7578 deg
    pred_tau3_deg = exact_pred_tau(36, 36, Fraction(17, 2))
    check(pred_tau3_deg == Fraction(186624, 289), "Exact Trial 3 predicted torsion mismatch")
    ratio_t3_raw = Fraction(p3_raw, p1_hd)
    ratio_t3_576 = Fraction(p3_576, p1_hd)
    check(ratio_t3_raw == Fraction(332639, 373248) < Fraction(19, 20), "Trial 3 raw < 19/20")
    check(ratio_t3_576 == Fraction(332928, 373248) < Fraction(19, 20), "Trial 3 576 < 19/20")
    check(not impl_coulomb_within_tolerance(72, 72, 1151, 17), "Trial 3 raw must fail 5% tol")
    check(not impl_coulomb_within_tolerance(288, 36, 1151, 17), "Trial 2-3 raw must fail 5% tol")
    check(not impl_coulomb_within_tolerance(288, 36, 1152, 17), "Trial 2-3 576 must fail 5% tol")
    # Zero-distance & zero-torsion rejection
    check(not impl_coulomb_exact_match(36, 0, 144, 0), "zero distance must be rejected")
    check(not impl_coulomb_within_tolerance(36, 0, 144, 0), "zero distance tol must be rejected")
    check(not impl_coulomb_exact_match(0, 36, 0, 18), "zero torsion must be rejected")

    # 3. Exhaustive [0..10]^4 cube (14,641 quadruples) checking exact, tol, monotonicity, & mutants.
    cube_max = 10
    cube_total = cube_valid = cube_exact = cube_tol = cube_closer = 0
    m_zero_d = m_linear = m_relax = m_invert = 0
    for tau1 in range(cube_max + 1):
        for d1 in range(cube_max + 1):
            for tau2 in range(cube_max + 1):
                for d2 in range(cube_max + 1):
                    cube_total += 1
                    ref_eq = exact_coulomb_equal(tau1, d1, tau2, d2)
                    ref_tol = exact_coulomb_within_tol(tau1, d1, tau2, d2)
                    got_eq = impl_coulomb_exact_match(tau1, d1, tau2, d2)
                    got_tol = impl_coulomb_within_tolerance(tau1, d1, tau2, d2)
                    got_cl = impl_coulomb_closer_higher_torsion(tau1, d1, tau2, d2)
                    check(got_eq == ref_eq, f"exact mismatch at {(tau1, d1, tau2, d2)}")
                    check(got_tol == ref_tol, f"tol mismatch at {(tau1, d1, tau2, d2)}")
                    check(got_cl == (ref_eq and (tau1 < tau2)),
                          f"closer_higher_torsion mismatch at {(tau1, d1, tau2, d2)}")
                    if tau1 > 0 and d1 > 0 and tau2 > 0 and d2 > 0:
                        cube_valid += 1
                        if got_eq:
                            cube_exact += 1
                            check(got_tol, f"exact implies tol failed at {(tau1, d1, tau2, d2)}")
                            check((d2 < d1) == (tau1 < tau2),
                                  f"strict inverse-square mono failed at {(tau1, d1, tau2, d2)}")
                        if got_tol:
                            cube_tol += 1
                        if got_cl:
                            cube_closer += 1
                    # Mutant 1: allow_zero_distance
                    zd = (tau1 > 0 and tau2 > 0 and (tau1 * d1 * d1 == tau2 * d2 * d2))
                    if zd != ref_eq:
                        m_zero_d += 1
                    # Mutant 2: linear_instead_of_square
                    lin = (tau1 > 0 and d1 > 0 and tau2 > 0 and d2 > 0
                           and (tau1 * d1 == tau2 * d2))
                    if lin != ref_eq:
                        m_linear += 1
                    # Mutant 3: relax_tolerance (21 -> 22)
                    if tau1 > 0 and d1 > 0 and tau2 > 0 and d2 > 0:
                        lhs = tau1 * d1 * d1
                        rhs = tau2 * d2 * d2
                        rt = (19 * lhs <= 20 * rhs) and (20 * rhs <= 22 * lhs)
                    else:
                        rt = False
                    if rt != ref_tol:
                        m_relax += 1
                    # Mutant 4: invert_monotonicity
                    inv_m = ref_eq and (d1 < d2)
                    if inv_m != (ref_eq and (tau1 < tau2)):
                        m_invert += 1

    check(not exact_coulomb_within_tol(20, 1, 22, 1), "(20,1,22,1) must fail 1/20 tol")
    check(m_zero_d > 0 and m_linear > 0 and m_relax > 0 and m_invert > 0,
          "all 4 cube mutants must diverge from exact oracle")

    return {
        "scope": (
            "Exact Python Fraction oracle for Coulomb (1785, pp. 573-574) torsion-balance "
            "readings (36,36), (18,144), (8.5,575.5) deg (and exact half-degrees), "
            "u32/u64 overflow bounds, [0..10]^4 cube (14,641 quadruples), and all 5 "
            "semantic mutants. Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "tau_u32_max": TAU_U32_MAX,
        "d_u32_max": D_U32_MAX,
        "tol_den": TOL_DEN,
        "max_safe_u32_prod": max_u32_prod,
        "outside_u32_prod_5000_1000": outside_u32_prod,
        "max_safe_u64_prod": max_u64_prod,
        "max_safe_u64_scaled_21": max_u64_scaled,
        "coulomb_1785": {
            "trial1_2_deg_prod": 46656,
            "trial1_2_halfdeg_prod": 373248,
            "trial3_raw_halfdeg_prod": p3_raw,
            "trial3_576_halfdeg_prod": p3_576,
            "trial3_pred_tau_deg_exact": str(pred_tau3_deg),
            "trial3_pred_tau_deg_approx": round(float(pred_tau3_deg), 4),
            "trial3_raw_ratio": str(ratio_t3_raw),
            "trial3_raw_deficit_pct": round((1.0 - float(ratio_t3_raw)) * 100.0, 2),
            "trial3_576_deficit_pct": round((1.0 - float(ratio_t3_576)) * 100.0, 2),
            "trial3_raw_passes_5pct": False,
            "trial3_576_passes_5pct": False,
        },
        "cube_quadruples": cube_total,
        "cube_valid": cube_valid,
        "cube_exact": cube_exact,
        "cube_within_tol": cube_tol,
        "cube_closer_higher": cube_closer,
        "mutant_mismatches": {
            "allow_zero_distance_on_cube": m_zero_d,
            "linear_instead_of_square_on_cube": m_linear,
            "relax_tolerance_on_cube": m_relax,
            "invert_monotonicity_on_cube": m_invert,
            "narrow_overflow_witness_5000_1000": outside_u32_prod,
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_coulomb_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_coulomb.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_coulomb.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_coulomb.py"},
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
            and receipt.get("event") == "local_coulomb_library_build_passed"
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

    return "review_required" if full_suite else "review_required_subset"


EXIT_USAGE = 64


class _ControlArgumentParser(argparse.ArgumentParser):
    """Use EX_USAGE (64) for CLI errors so they never collide with exit code 2/3."""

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
                        help="Run only the exact Python Fraction oracle and pin check")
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
        out = Path(mkdtemp(prefix="coulomb-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_coulomb.py"],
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
