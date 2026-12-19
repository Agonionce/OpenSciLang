"""Paired negative controls and exact Fraction oracle for Hooke's Law of Elasticity kernel.

Never certifies a failed build automatically: a nonzero Rattle exit returns
`review_required` (exit code 2 for the full 6-mutant suite; exit code 3 for an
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
TARGET = "openscilang_hooke"

U16_MAX = (1 << 16) - 1
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1
ENERGY_U_MAX = 140_731_046_002_688

PINNED = {
    "BUILD.bazel": "220f87df4133bca67902e83b7e66a5e0dda5719620141b40f727a8de21f6ae40",
    "src/lib.rt": "501e314390a8ccd9079302c352b72aa3138104daad9bc45c33912dd3827beb04",
    "specs/Lib.antt": "26520e3d5f5d73287482cf2a54af6a85aca883156b63f6986e6e120d6c861a02",
    "proofs/Lib.antt": "03c324a6c610dd88940dc940afa65a589554e7578f8506065741892f89b2ec9b",
    "verify_hooke.py": "43fa0c7a02fdf7152666f803f3c14356be0f8a26fa7feb2a8ace290f2d630d8f",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_hooke.py bit-for-bit identical.
MUTANTS = {
    "ignore_yield_limit": {
        "before": b"    if f1 > 0 && f2 > 0 && x1 > 0 && x2 > 0 && x1 <= x_yield && x2 <= x_yield {",
        "after": b"    if f1 > 0 && f2 > 0 && x1 > 0 && x2 > 0 {",
        "expected_obligation": (
            "hooke_proportional return goals HookeProportionalRat and HookeProportionalNat "
            "(ignores elastic proportional limit x_yield, accepting past-yield steel-wire "
            "extrapolation (1, 152, 15, 1143, 762) where x2 = 1143 > 762)"
        ),
        "witness": [1, 152, 15, 1143, 762],
    },
    "drop_half_in_energy": {
        "before": b"        2u64 * u == hooke_two_energy_u64(k, x)",
        "after": b"        u == hooke_two_energy_u64(k, x)",
        "expected_obligation": (
            "hooke_elastic_energy_matches return goals ElasticEnergyRat and ElasticEnergyNat "
            "(omits the 1/2 factor in U = (1/2)kx^2, rejecting exact U=80 and accepting U=160 "
            "on witness (k=10, x=4, x_yield=10))"
        ),
        "witness": [10, 4, 10, 80],
    },
    "allow_zero_extension": {
        "before": b"    if f1 > 0 && f2 > 0 && x1 > 0 && x2 > 0 && x1 <= x_yield && x2 <= x_yield {",
        "after": b"    if f1 > 0 && f2 > 0 && x1 <= x_yield && x2 <= x_yield {",
        "expected_obligation": (
            "hooke_proportional return goals HookeProportionalRat and HookeProportionalNat "
            "(drops x1 > 0 && x2 > 0 guard, vacuously accepting zero-extension tuple "
            "(10, 0, 20, 0, 100) where 10*0 == 20*0)"
        ),
        "witness": [10, 0, 20, 0, 100],
    },
    "wrong_cross_ratio": {
        "before": b"        (f1 as u32) * (x2 as u32) == (f2 as u32) * (x1 as u32)",
        "after": b"        (f1 as u32) * (x1 as u32) == (f2 as u32) * (x2 as u32)",
        "expected_obligation": (
            "hooke_proportional return goals HookeProportionalRat and HookeProportionalNat "
            "(checks inverse product f1*x1 == f2*x2 instead of Hooke proportionality "
            "f1*x2 == f2*x1, rejecting Hooke 1678 watch-wheel witness (1, 10, 5, 50, 50))"
        ),
        "witness": [1, 10, 5, 50, 50],
    },
    "narrow_u16_energy": {
        "before": (
            b"    let k64 = k as u64;\n"
            b"    let x64 = x as u64;\n"
            b"    k64 * (x64 * x64)"
        ),
        "after": b"    (k * (x * x)) as u64",
        "expected_obligation": (
            "hooke_two_energy_u64 overflow_mul goals in u16 (computes k * x^2 in u16 before "
            "widening, overflowing u16 on witness (k=10, x=100) -> 100,000 > 65,535 while returns passes)"
        ),
        "witness": [10, 100],
    },
    "forget_baseline_subtraction": {
        "before": b"        hooke_proportional(f1, l1 - l0, f2, l2 - l0, x_yield)",
        "after": b"        hooke_proportional(f1, l1, f2, l2, x_yield)",
        "expected_obligation": (
            "hooke_above_baseline return goal HookeAboveZeroBaselineRat (formalizes Failure Mode A: "
            "omitting unloaded/pan baseline l0=100 fails on total lengths (1, 110, 2, 120, 100, 50) "
            "where extensions (10, 20) satisfy Hooke but raw lengths give 120/110 != 2)"
        ),
        "witness": [1, 110, 2, 120, 100, 50],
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
        got = hashlib.sha256(data).hexdigest()
        if got != expected:
            raise ValueError(f"Pinned digest mismatch for {name}: {got} != {expected}")
        files[name] = data
    return files


def mutate(files, name):
    spec = MUTANTS[name]
    source = files["src/lib.rt"]
    count = source.count(spec["before"])
    if count != 1:
        raise ValueError(f"Mutant {name} expected 1 target occurrence in src/lib.rt, found {count}")
    mutated = dict(files)
    mutated["src/lib.rt"] = source.replace(spec["before"], spec["after"], 1)
    if mutated["src/lib.rt"] == source:
        raise ValueError(f"Mutant {name} left src/lib.rt unchanged")
    return mutated


# ---- Independent -O-safe exact Fraction oracle ----

def check(condition, message):
    """Explicit invariant check immune to `python3 -O` assert stripping."""
    if not condition:
        raise ValueError(message)


def exact_hooke_proportional(f1, x1, f2, x2, x_yield):
    if not (f1 > 0 and f2 > 0 and 0 < x1 <= x_yield and 0 < x2 <= x_yield):
        return False
    return Fraction(f1, x1) == Fraction(f2, x2)


def exact_elastic_energy(k, x, x_yield, u):
    if not (k > 0 and 0 < x <= x_yield):
        return False
    return Fraction(u) == Fraction(1, 2) * k * x * x


def exact_above_baseline(f1, l1, f2, l2, l0, x_yield):
    if not (l0 < l1 and l0 < l2):
        return False
    return exact_hooke_proportional(f1, l1 - l0, f2, l2 - l0, x_yield)


def impl_checked_force(k, x, x_yield):
    if k > 0 and 0 < x <= x_yield:
        return k * x
    return None


def impl_superposition_force(k, x1, x2, x_yield):
    if k > 0 and x1 > 0 and x2 > 0 and x1 + x2 <= x_yield:
        return k * x1 + k * x2
    return None


def reference_audit():
    # 1. Exact bit-width bounds
    u16_sq_max = U16_MAX * U16_MAX
    u16_cube_max = U16_MAX ** 3
    overflow_energy = 10 * 100 * 100
    check(u16_sq_max == 4_294_836_225 <= U32_MAX, "u16*u16 must fit u32")
    check(u16_cube_max == 281_462_092_005_375 <= U64_MAX, "k*x^2 must fit u64")
    check(2 * ENERGY_U_MAX >= u16_cube_max and 2 * ENERGY_U_MAX <= U64_MAX, "ENERGY_U_MAX safe")
    check(overflow_energy == 100_000 > U16_MAX, "10*100^2 must overflow u16")

    # 2. Primary Hooke (1678, pp. [1]-[4]) & ut-tensio-sic-vis.json witnesses
    check(exact_hooke_proportional(1, 1, 2, 2, 8), "Hooke 1678 1:1 = 2:2 spaces")
    check(exact_hooke_proportional(2, 2, 8, 8, 8), "Hooke 1678 2:2 = 8:8 spaces")
    check(exact_hooke_proportional(1, 10, 5, 50, 50), "Hooke 1678 watch wheel 10..50 deg")
    # Failure Mode B: 20-ft steel wire yield boundary (x_yield = 762 -> 7.62 mm)
    check(exact_hooke_proportional(1, 152, 4, 608, 762), "4 kg elastic load within yield")
    check(not exact_hooke_proportional(1, 152, 15, 1143, 762), "1.5x yield load rejected")
    check(impl_checked_force(6442, 608, 762) == 6442 * 608, "checked force inside yield")
    check(impl_checked_force(6442, 1143, 762) is None, "checked force past yield returns None")
    check(impl_superposition_force(10, 3, 4, 10) == 70, "superposition inside yield")
    check(impl_superposition_force(10, 6, 6, 10) is None, "superposition past yield returns None")
    # Failure Mode A: baseline zero-length / pan tare subtraction
    check(exact_above_baseline(1, 110, 2, 120, 100, 50), "subtracted (10,20) satisfies Hooke")
    check(exact_above_baseline(1, 210, 2, 220, 200, 50), "shifted baseline (+100) invariant")
    check(not exact_hooke_proportional(1, 110, 2, 120, 200), "raw total lengths (110,120) fail")
    check(not exact_hooke_proportional(1, 15, 2, 25, 50), "un-tared pan lengths (15,25) fail")
    # Elastic potential energy U = (1/2)kx^2 and quadratic scaling U(2x) = 4*U(x)
    check(exact_elastic_energy(10, 4, 10, 80), "U = (1/2)*10*4^2 = 80")
    check(exact_elastic_energy(10, 8, 10, 320), "U(2x) = 4*U(x) = 320")
    check(not exact_elastic_energy(10, 4, 10, 160), "dropped 1/2 factor U=160 rejected")
    check(not exact_elastic_energy(10, 12, 10, 720), "past-yield energy rejected")
    # Zero extension rejected
    check(not exact_hooke_proportional(10, 0, 20, 0, 100), "zero extension rejected")

    # 3. Exhaustive [0..8]^4 cube at x_yield = 6 (6,561 quadruples) checking proportionality & mutants
    cube_max = 8
    x_yield = 6
    cube_total = cube_valid = cube_prop = 0
    m_ignore_yield = m_zero_ext = m_wrong_cross = 0
    for f1 in range(cube_max + 1):
        for x1 in range(cube_max + 1):
            for f2 in range(cube_max + 1):
                for x2 in range(cube_max + 1):
                    cube_total += 1
                    ref = exact_hooke_proportional(f1, x1, f2, x2, x_yield)
                    got = (f1 > 0 and f2 > 0 and 0 < x1 <= x_yield and 0 < x2 <= x_yield
                           and f1 * x2 == f2 * x1)
                    check(got == ref, f"Hooke proportionality mismatch at {(f1, x1, f2, x2)}")
                    if f1 > 0 and f2 > 0 and 0 < x1 <= x_yield and 0 < x2 <= x_yield:
                        cube_valid += 1
                        if got:
                            cube_prop += 1
                            check((x1 < x2) == (f1 < f2), "strict monotonicity failed")
                            check((x1 == x2) == (f1 == f2), "uniqueness failed")
                    # Mutant 1: ignore_yield_limit
                    mi = (f1 > 0 and f2 > 0 and x1 > 0 and x2 > 0 and f1 * x2 == f2 * x1)
                    if mi != ref:
                        m_ignore_yield += 1
                    # Mutant 3: allow_zero_extension
                    mz = (f1 > 0 and f2 > 0 and x1 <= x_yield and x2 <= x_yield and f1 * x2 == f2 * x1)
                    if mz != ref:
                        m_zero_ext += 1
                    # Mutant 4: wrong_cross_ratio (f1*x1 == f2*x2)
                    mw = (f1 > 0 and f2 > 0 and 0 < x1 <= x_yield and 0 < x2 <= x_yield
                          and f1 * x1 == f2 * x2)
                    if mw != ref:
                        m_wrong_cross += 1

    # Mutant 2: drop_half_in_energy on (k, x) in [1..10]^2, x_yield = 8
    m_drop_half = 0
    for k in range(1, 11):
        for x in range(1, 9):
            two_u = k * x * x
            if two_u % 2 == 0:
                u_true = two_u // 2
                if (u_true == two_u) != exact_elastic_energy(k, x, 8, u_true):
                    m_drop_half += 1
            if (two_u == two_u) != exact_elastic_energy(k, x, 8, two_u):
                m_drop_half += 1

    # Mutant 6: forget_baseline_subtraction on l0 in [1..4], extensions in [1..6], x_yield=10
    m_baseline = 0
    for l0 in range(1, 5):
        for f1 in range(1, 5):
            for x1 in range(1, 7):
                for f2 in range(1, 5):
                    for x2 in range(1, 7):
                        l1, l2 = l0 + x1, l0 + x2
                        if exact_above_baseline(f1, l1, f2, l2, l0, 10) != exact_hooke_proportional(f1, l1, f2, l2, 10):
                            m_baseline += 1

    check(m_ignore_yield > 0 and m_drop_half > 0 and m_zero_ext > 0
          and m_wrong_cross > 0 and m_baseline > 0,
          "all 5 boolean mutants must diverge from exact oracle")

    return {
        "scope": (
            "Exact Python Fraction oracle for Hooke (1678, De Potentia Restitutiva, "
            "pp. [1]-[4], Ut tensio, sic vis) proportionality, elastic yield limit, "
            "superposition, U = (1/2)kx^2 energy, baseline-shift invariance (Failure Mode A), "
            "u16/u32/u64 bounds, [0..8]^4 cube at x_yield=6 (6,561 quadruples), and all 6 "
            "semantic mutants. Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "bounds": {
            "u16_sq_max": u16_sq_max,
            "u16_cube_max": u16_cube_max,
            "energy_u_max": ENERGY_U_MAX,
            "u16_energy_overflow_10_100": overflow_energy,
        },
        "hooke_1678": {
            "helical_spaces_1_2_8_valid": True,
            "watch_wheel_10_50_deg_valid": True,
            "steel_wire_x_yield_scaled": 762,
            "steel_wire_4kg_x608_elastic": True,
            "steel_wire_past_yield_x1143_rejected": True,
            "baseline_l0_100_subtracted_valid": True,
            "baseline_raw_110_120_rejected": True,
            "baseline_pan_15_25_rejected": True,
            "energy_k10_x4_u80_valid": True,
            "energy_k10_x4_u160_rejected": True,
        },
        "cube_quadruples": cube_total,
        "cube_x_yield": x_yield,
        "cube_valid": cube_valid,
        "cube_proportional": cube_prop,
        "mutant_mismatches": {
            "ignore_yield_limit_on_cube": m_ignore_yield,
            "drop_half_in_energy_on_grid": m_drop_half,
            "allow_zero_extension_on_cube": m_zero_ext,
            "wrong_cross_ratio_on_cube": m_wrong_cross,
            "narrow_u16_energy_witness_10_100": overflow_energy,
            "forget_baseline_subtraction_on_grid": m_baseline,
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_hooke_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_hooke.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_hooke.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_hooke.py"},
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
            and receipt.get("event") == "local_hooke_library_build_passed"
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
        out = Path(mkdtemp(prefix="hooke-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_hooke.py"],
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
