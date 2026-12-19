"""Paired negative controls and exact Fraction oracle for Newton's Law of Cooling kernel.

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
TARGET = "openscilang_cooling"

U16_MAX = (1 << 16) - 1
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1

PINNED = {
    "BUILD.bazel": "3bd1992dbab46f71fda04c9f78406c06ebe6c0602e94315d47e9a1147f99b159",
    "src/lib.rt": "8d3189e75c47c78f397cfad37798bca9583d27353cdafb7b8d544a9754262d28",
    "specs/Lib.antt": "b41037bccae862754a9a97a82859c7f841f9488626704c6453205eba9e3e2a7c",
    "proofs/Lib.antt": "7a6d8ea390c9de7042a97d25d391944b648f1b1080c4dd4e70d565ff0212db6c",
    "verify_cooling.py": "03509c68a6ebce0e26c79f02d3fddc3b51de6fceabf5252b79429ba9680bfdae",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_cooling.py bit-for-bit identical.
MUTANTS = {
    "conflate_linear_with_geometric": {
        "before": b"        cooling_product_u32(d1, d1) == cooling_product_u32(d0, d2)",
        "after": b"        (d0 as u32) + (d2 as u32) == 2u32 * (d1 as u32)",
        "expected_obligation": (
            "is_geometric_cooling return goals GeometricDecayRat and GeometricDecayNat "
            "(conflates linear decay d0+d2==2*d1 with geometric decay d1/d0==d2/d1, "
            "rejecting Newton's (4,2,1) and falsely accepting linear (5,3,1))"
        ),
        "witness": [4, 2, 1],
    },
    "allow_zero_temp": {
        "before": (
            b"    if d2 > 0 && d2 < d1 && d1 < d0 {\n"
            b"        cooling_product_u32(d0, d2) < cooling_product_u32(d1, d1)"
        ),
        "after": (
            b"    if d2 < d1 && d1 < d0 {\n"
            b"        cooling_product_u32(d0, d2) < cooling_product_u32(d1, d1)"
        ),
        "expected_obligation": (
            "is_sub_geometric_cooling return goals SubGeometricRat and SubGeometricNat "
            "(drops d2 > 0 guard, vacuously accepting Newton's zero-excess linear counterexample "
            "(4, 2, 0) where 4*0 < 2^2 even though d2 = 0 violates StrictDecreasingPos)"
        ),
        "witness": [4, 2, 0],
    },
    "flip_radiative_ineq": {
        "before": b"        cooling_product_u32(d1, d1) < cooling_product_u32(d0, d2)",
        "after": b"        cooling_product_u32(d1, d1) > cooling_product_u32(d0, d2)",
        "expected_obligation": (
            "is_radiative_superlinear_cooling return goals RadiativeSuperLinearRat and "
            "RadiativeSuperLinearNat (flips d1/d0 < d2/d1 to d1/d0 > d2/d1, rejecting "
            "1000 C iron-slab radiative sample (990, 472, 324) and accepting linear (5, 3, 1))"
        ),
        "witness": [990, 472, 324],
    },
    "drop_strict_decreasing": {
        "before": (
            b"    if d2 > 0 && d2 < d1 && d1 < d0 {\n"
            b"        cooling_product_u32(d1, d1) == cooling_product_u32(d0, d2)"
        ),
        "after": (
            b"    if d2 > 0 && d1 > 0 && d0 > 0 {\n"
            b"        cooling_product_u32(d1, d1) == cooling_product_u32(d0, d2)"
        ),
        "expected_obligation": (
            "is_geometric_cooling return goals GeometricDecayRat and GeometricDecayNat "
            "(drops strict decreasing guard d2 < d1 < d0, falsely accepting constant equilibrium "
            "(2, 2, 2) and heating (1, 2, 4) where 2^2 == 1*4)"
        ),
        "witness": [1, 2, 4],
    },
    "narrow_u16_mul": {
        "before": b"    (a as u32) * (b as u32)",
        "after": b"    (a * b) as u32",
        "expected_obligation": (
            "cooling_product_u32 overflow_mul goal in u16 (overwrites widening u16 -> u32, "
            "overflowing u16 on witness (300, 300) -> 90,000 > 65,535 while returns passes)"
        ),
        "witness": [300, 300],
    },
    "forget_ambient_subtraction": {
        "before": b"        is_geometric_cooling(t0 - ta, t1 - ta, t2 - ta)",
        "after": b"        is_geometric_cooling(t0, t1, t2)",
        "expected_obligation": (
            "is_geometric_above_ambient return goal GeometricAboveAmbientRat "
            "(formalizes Error B: omitting ambient subtraction ta fails on (100, 60, 40) at Ta=20 "
            "where excesses (80, 40, 20) are geometric but raw readings satisfy 60^2=3600 != 4000)"
        ),
        "witness": [100, 60, 40, 20],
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


def exact_geometric(d0, d1, d2):
    if not (0 < d2 < d1 < d0):
        return False
    return Fraction(d1, d0) == Fraction(d2, d1)


def exact_radiative(d0, d1, d2):
    if not (0 < d2 < d1 < d0):
        return False
    return Fraction(d1, d0) < Fraction(d2, d1)


def exact_sub_geometric(d0, d1, d2):
    if not (0 < d2 < d1 < d0):
        return False
    return Fraction(d2, d1) < Fraction(d1, d0)


def exact_linear(d0, d1, d2):
    return (0 <= d2 < d1 < d0) and (d0 + d2 == 2 * d1)


def exact_above_ambient(t0, t1, t2, ta):
    if not (ta < t2 < t1 < t0):
        return False
    return exact_geometric(t0 - ta, t1 - ta, t2 - ta)


def rad_factor(t_k, ta_k):
    return (t_k * t_k + ta_k * ta_k) * (t_k + ta_k)


def reference_audit():
    # 1. Exact bit-width bounds
    u16_sq_max = U16_MAX * U16_MAX
    rad_max = rad_factor(U16_MAX, U16_MAX)
    u16_overflow = 300 * 300
    check(u16_sq_max == 4_294_836_225 <= U32_MAX, "u16*u16 must fit u32")
    check(rad_max == 4 * (U16_MAX ** 3) <= U64_MAX, "rad_factor must fit u64")
    check(u16_overflow == 90_000 > U16_MAX, "300*300 must overflow u16")

    # 2. Primary Newton (1701) & three-sample-radiation.json witnesses
    check(exact_geometric(4, 2, 1) and not exact_linear(4, 2, 1), "(4,2,1) geometric not linear")
    check(exact_linear(4, 2, 0) and not exact_geometric(4, 2, 0) and not exact_sub_geometric(4, 2, 0),
          "(4,2,0) linear not geometric/sub-geometric")
    check(exact_linear(5, 3, 1) and exact_sub_geometric(5, 3, 1) and not exact_geometric(5, 3, 1),
          "(5,3,1) positive linear => sub-geometric")
    # Ambient shift invariance (Error B: (100, 60, 40) at Ta=20 vs shifted by +273 K)
    check(exact_above_ambient(100, 60, 40, 20), "(100,60,40) at Ta=20 is geometric")
    check(exact_above_ambient(373, 333, 313, 293), "Kelvin-shifted (+273) is geometric")
    check(not exact_geometric(100, 60, 40), "raw (100,60,40) without Ta subtraction fails geometric")
    # Radiative 1000 C iron-slab ODE witness (h=10, eps=0.8, Ta=10 C, t=0,200,400 s -> (990, 472, 324))
    check(exact_radiative(990, 472, 324) and not exact_geometric(990, 472, 324),
          "(990,472,324) must be radiative super-linear")
    rad_q01 = Fraction(472, 990)
    rad_q12 = Fraction(324, 472)
    rad_back_extrap = Fraction(472 * 472, 324)
    check(rad_q01 < rad_q12 and rad_back_extrap < 990,
          "radiative geometric back-extrapolation must underestimate d0=990")
    # Stefan-Boltzmann radiative magnification at 1000 C (1273 K) vs 10 C (283 K)
    rf_1000 = rad_factor(1273, 283)
    rf_small = 4 * (283 ** 3)
    rf_ratio = Fraction(rf_1000, rf_small)
    check(rf_ratio > 29 and rf_ratio < 30, "1000 C radiative factor must be ~29.19x (>29x)")

    # 3. Exhaustive [0..20]^3 cube (9,261 triples) verifying trichotomy, AM-GM separation, & mutants
    cube_max = 20
    cube_total = cube_strict_pos = 0
    cnt_geo = cnt_rad = cnt_sub = cnt_lin = cnt_lin_pos = 0
    m_conflate = m_zero_t = m_flip_rad = m_drop_dec = 0
    for d0 in range(cube_max + 1):
        for d1 in range(cube_max + 1):
            for d2 in range(cube_max + 1):
                cube_total += 1
                g = exact_geometric(d0, d1, d2)
                r = exact_radiative(d0, d1, d2)
                s = exact_sub_geometric(d0, d1, d2)
                lin = exact_linear(d0, d1, d2)
                # Cleared-denominator parity
                check(g == (0 < d2 < d1 < d0 and d1 * d1 == d0 * d2), "geo parity")
                check(r == (0 < d2 < d1 < d0 and d1 * d1 < d0 * d2), "rad parity")
                check(s == (0 < d2 < d1 < d0 and d0 * d2 < d1 * d1), "sub parity")
                if lin:
                    cnt_lin += 1
                if 0 < d2 < d1 < d0:
                    cube_strict_pos += 1
                    # Strict 3-way trichotomy (exactly one holds)
                    check(int(g) + int(r) + int(s) == 1, f"trichotomy failed at {(d0, d1, d2)}")
                    if g:
                        cnt_geo += 1
                    if r:
                        cnt_rad += 1
                    if s:
                        cnt_sub += 1
                    if lin:
                        cnt_lin_pos += 1
                        # AM-GM strict separation: positive linear => sub-geometric, never geo or rad
                        check(s and (not g) and (not r), f"AM-GM separation failed at {(d0, d1, d2)}")
                # Mutant 1: conflate_linear_with_geometric
                mg = (0 < d2 < d1 < d0 and (d0 + d2 == 2 * d1))
                if mg != g:
                    m_conflate += 1
                # Mutant 2: allow_zero_temp on is_sub_geometric_cooling
                mz = (d2 < d1 < d0 and d0 * d2 < d1 * d1)
                if mz != s:
                    m_zero_t += 1
                # Mutant 3: flip_radiative_ineq
                mf = (0 < d2 < d1 < d0 and d1 * d1 > d0 * d2)
                if mf != r:
                    m_flip_rad += 1
                # Mutant 4: drop_strict_decreasing on is_geometric_cooling
                md = (d2 > 0 and d1 > 0 and d0 > 0 and d1 * d1 == d0 * d2)
                if md != g:
                    m_drop_dec += 1

    # Mutant 6: forget_ambient_subtraction on small ambient grid ta in [1..5], excesses in [1..12]
    m_ambient = 0
    for ta in range(1, 6):
        for d0 in range(1, 13):
            for d1 in range(1, d0):
                for d2 in range(1, d1):
                    t0, t1, t2 = d0 + ta, d1 + ta, d2 + ta
                    if exact_above_ambient(t0, t1, t2, ta) != exact_geometric(t0, t1, t2):
                        m_ambient += 1

    check(m_conflate > 0 and m_zero_t > 0 and m_flip_rad > 0 and m_drop_dec > 0 and m_ambient > 0,
          "all 5 boolean mutants must diverge from exact oracle")

    return {
        "scope": (
            "Exact Python Fraction oracle for Newton (1701, Scala graduum caloris, "
            "Phil. Trans. 22, pp. 824-829) geometric cooling vs linear and Stefan-Boltzmann "
            "radiative super-linear regimes, AM-GM strict separation, ambient-shift invariance "
            "(Error B), u16/u32/u64 bounds, [0..20]^3 cube (9,261 triples), and all 6 semantic "
            "mutants. Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "bounds": {
            "u16_sq_max": u16_sq_max,
            "rad_factor_u16_max": rad_max,
            "u16_overflow_witness_300_300": u16_overflow,
        },
        "newton_1701": {
            "geometric_witness_4_2_1": True,
            "linear_counterexample_4_2_0_geometric": False,
            "linear_pos_5_3_1_sub_geometric": True,
            "ambient_100_60_40_ta20_geometric": True,
            "ambient_raw_100_60_40_geometric": False,
            "radiative_iron_1000c_q01": str(rad_q01),
            "radiative_iron_1000c_q12": str(rad_q12),
            "radiative_iron_1000c_back_extrap_d0_exact": str(rad_back_extrap),
            "radiative_iron_1000c_back_extrap_d0_approx": round(float(rad_back_extrap), 2),
            "rad_factor_1273_283": rf_1000,
            "rad_factor_small_283": rf_small,
            "rad_factor_ratio_1000c_approx": round(float(rf_ratio), 2),
        },
        "cube_triples": cube_total,
        "cube_strict_pos": cube_strict_pos,
        "cube_geometric": cnt_geo,
        "cube_radiative": cnt_rad,
        "cube_sub_geometric": cnt_sub,
        "cube_linear_all": cnt_lin,
        "cube_linear_pos": cnt_lin_pos,
        "mutant_mismatches": {
            "conflate_linear_with_geometric_on_cube": m_conflate,
            "allow_zero_temp_on_cube": m_zero_t,
            "flip_radiative_ineq_on_cube": m_flip_rad,
            "drop_strict_decreasing_on_cube": m_drop_dec,
            "narrow_u16_mul_witness_300_300": u16_overflow,
            "forget_ambient_subtraction_on_grid": m_ambient,
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_cooling_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_cooling.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_cooling.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_cooling.py"},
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
            and receipt.get("event") == "local_cooling_library_build_passed"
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
        out = Path(mkdtemp(prefix="cooling-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_cooling.py"],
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
