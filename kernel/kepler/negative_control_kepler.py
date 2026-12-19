"""Paired negative controls and exact Fraction oracle for the Kepler third-law kernel.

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
TARGET = "openscilang_kepler"

T_MAX = 3300
A_MAX = 1900
TOL_DEN = 200
U64_MAX = (1 << 64) - 1

PINNED = {
    "BUILD.bazel": "8bb5b59e7607005f0a4d86a8d25a55a79ae00aaa3a1c03f1976cd909cd8f2437",
    "src/lib.rt": "717b9f842291084ec1ff4de326ba841ba6014ec32c2f956a9d58f90f59385a95",
    "specs/Lib.antt": "f7a9e71efb25c1259f0f1423f753dcbfdfae6d3ddb4b43a6e450ced78542884d",
    "proofs/Lib.antt": "adcbb027b55c8d3a972b83795a539158f29f56db6f70684b42f6cf24976a5e0e",
    "verify_kepler.py": "67480448f3a528c2073cbf86747dcabe793bc7153c4459b63b07331702b82672",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_kepler.py bit-for-bit identical.
MUTANTS = {
    "drop_positivity_guard": {
        "before": (
            b"    if t1 == 0 || a1 == 0 || t2 == 0 || a2 == 0 {\n"
            b"        false\n"
            b"    } else {\n"
            b"        kepler_cross_term(t1, a2) == kepler_cross_term(t2, a1)\n"
            b"    }"
        ),
        "after": b"    kepler_cross_term(t1, a2) == kepler_cross_term(t2, a1)",
        "expected_obligation": (
            "kepler_exact_match return goal KeplerExactRat (vacuously accepts "
            "zero-period/zero-axis inputs (0, 0, t2, a2) where 0 == 0)"
        ),
        "witness": [0, 0, 1461, 1000],
    },
    "swap_exponents": {
        "before": (
            b"    let t_sq: u64 = t64 * t64;\n"
            b"    let a_cb: u64 = (a64 * a64) * a64;\n"
            b"    t_sq * a_cb"
        ),
        "after": (
            b"    let t_cb: u64 = (t64 * t64) * t64;\n"
            b"    let a_sq: u64 = a64 * a64;\n"
            b"    t_cb * a_sq"
        ),
        "expected_obligation": (
            "kepler_cross_term return goal (computes T^3 * a^2 instead of T^2 * a^3, "
            "failing Kepler 1619 Item XI (27, 9, 8, 4): 27^3*4^2 = 314,928 != 8^3*9^2 = 41,472)"
        ),
        "witness": [27, 9, 8, 4],
    },
    "relax_tolerance_bound": {
        "before": b"        199u64 * lhs <= 200u64 * rhs && 200u64 * rhs <= 201u64 * lhs",
        "after": b"        199u64 * lhs <= 200u64 * rhs && 200u64 * rhs <= 202u64 * lhs",
        "expected_obligation": (
            "kepler_within_tolerance return goals KeplerWithinTolRat / KeplerWithinTolNat "
            "(relaxes upper tolerance from 1/200 = 0.50% to 2/200 = 1.00%)"
        ),
        "witness": [2000, 1, 2007, 1],
    },
    "narrow_u32_cross": {
        "before": (
            b"    let t64: u64 = t as u64;\n"
            b"    let a64: u64 = a as u64;\n"
            b"    let t_sq: u64 = t64 * t64;\n"
            b"    let a_cb: u64 = (a64 * a64) * a64;\n"
            b"    t_sq * a_cb"
        ),
        "after": (
            b"    let t32: u32 = t;\n"
            b"    let a32: u32 = a as u32;\n"
            b"    let t_sq: u32 = t32 * t32;\n"
            b"    let a_cb: u32 = (a32 * a32) * a32;\n"
            b"    (t_sq * a_cb) as u64"
        ),
        "expected_obligation": (
            "kepler_cross_term overflow_mul obligations in u32 ((a^3) < 2^32 fails at a=1626 "
            "and (t^2 * a^3) < 2^32 fails at e.g. (100, 100) -> 10^10 >= 2^32)"
        ),
        "witness": [100, 100],
    },
    "drop_u64_domain_cap": {
        "before": (
            b"    if t1 == 0 || a1 == 0 || t2 == 0 || a2 == 0\n"
            b"        || t1 > 3300 || a1 > 1900 || t2 > 3300 || a2 > 1900"
        ),
        "after": b"    if t1 == 0 || a1 == 0 || t2 == 0 || a2 == 0",
        "expected_obligation": (
            "kepler_checked_cross_u64 call requires obligation on kepler_cross_term "
            "(fails to guard T <= 3300, a <= 1900, exposing u64 overflow e.g. Uranus-Neptune (60190, 19189))"
        ),
        "witness": [60190, 30070, 30687, 19189],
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
            raise ValueError(f"Kepler kernel input changed from pinned digest: {name}")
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

def exact_kepler_ratio(t, a):
    return Fraction(t * t, a * a * a)


def exact_kepler_equal(t1, a1, t2, a2):
    if t1 <= 0 or a1 <= 0 or t2 <= 0 or a2 <= 0:
        return False
    return exact_kepler_ratio(t1, a1) == exact_kepler_ratio(t2, a2)


def exact_kepler_within_tol(t1, a1, t2, a2):
    if t1 <= 0 or a1 <= 0 or t2 <= 0 or a2 <= 0:
        return False
    k1 = exact_kepler_ratio(t1, a1)
    k2 = exact_kepler_ratio(t2, a2)
    return abs(k2 - k1) <= k1 / TOL_DEN


def impl_kepler_cross_term(t, a):
    check(0 <= t <= T_MAX and 0 <= a <= A_MAX, f"out of safe u64 box: {(t, a)}")
    val = (t * t) * (a * a * a)
    check(val <= U64_MAX, f"u64 overflow at {(t, a)}")
    return val


def impl_kepler_exact_match(t1, a1, t2, a2):
    if t1 == 0 or a1 == 0 or t2 == 0 or a2 == 0:
        return False
    return impl_kepler_cross_term(t1, a2) == impl_kepler_cross_term(t2, a1)


def impl_kepler_within_tolerance(t1, a1, t2, a2):
    if t1 == 0 or a1 == 0 or t2 == 0 or a2 == 0:
        return False
    lhs = impl_kepler_cross_term(t1, a2)
    rhs = impl_kepler_cross_term(t2, a1)
    check(201 * lhs <= U64_MAX and 200 * rhs <= U64_MAX, "u64 scaled overflow")
    return (199 * lhs <= 200 * rhs) and (200 * rhs <= 201 * lhs)


def impl_kepler_checked_cross_u64(t1, a1, t2, a2):
    if (t1 == 0 or a1 == 0 or t2 == 0 or a2 == 0
            or t1 > T_MAX or a1 > A_MAX or t2 > T_MAX or a2 > A_MAX):
        return None
    return (impl_kepler_cross_term(t1, a2), impl_kepler_cross_term(t2, a1))


def reference_audit():
    """Verify Kepler 1619, Solar System, Galilean moons, u64 wrap witnesses, and mutants."""
    # 1. Exact safe u64 bounds & explicit overflow witnesses.
    max_cross = (T_MAX ** 2) * (A_MAX ** 3)
    max_scaled = (TOL_DEN + 1) * max_cross
    check(max_cross == 74694510000000000 < (1 << 57) < (1 << 64), "unexpected max_cross")
    check(max_scaled == 15013596510000000000 <= U64_MAX, "unexpected max_scaled")
    outside_scaled = (TOL_DEN + 1) * (3700 ** 2) * (1900 ** 3)
    check(outside_scaled == 18873841710000000000 > U64_MAX, "outside box must overflow u64")

    # Uranus-Neptune 75-bit u64 wraparound from same-center-boundary.json §5.
    un_lhs = (60190 ** 2) * (19189 ** 3)
    un_rhs = (30687 ** 2) * (30070 ** 3)
    check(un_lhs == 25597981167156455710900 and un_lhs.bit_length() == 75, "Uranus-Neptune lhs mismatch")
    check(un_rhs == 25604078554299674367000 and un_rhs.bit_length() == 75, "Uranus-Neptune rhs mismatch")
    check(un_lhs > U64_MAX and un_rhs > U64_MAX, "Uranus-Neptune must overflow u64")
    check(exact_kepler_within_tol(60190, 30070, 30687, 19189), "exact Uranus-Neptune obeys 1/200")
    check(impl_kepler_checked_cross_u64(60190, 30070, 30687, 19189) is None,
          "runtime u64 gate must reject 75-bit Uranus-Neptune")
    un_wrap_lhs = un_lhs % (1 << 64)
    un_wrap_rhs = un_rhs % (1 << 64)
    check(un_wrap_lhs == 12347136921307619508 and un_wrap_rhs == 18444524064526275608,
          "u64 wraparound residue mismatch")

    # 2. Primary historical & astronomical systems (all inside T <= 3300, a <= 1900).
    # Kepler 1619 Item XI exact integers: (27, 9) and (8, 4).
    check(impl_kepler_exact_match(27, 9, 8, 4), "Kepler 1619 (27,9,8,4) must match exactly")
    check(impl_kepler_checked_cross_u64(27, 9, 8, 4) == (46656, 46656), "46,656 cross mismatch")
    # 3-body exact transitivity witness: (1,1), (8,4), (27,9), (64,16).
    for (t1, a1, t2, a2, t3, a3) in ((1, 1, 8, 4, 27, 9), (8, 4, 27, 9, 64, 16)):
        check(impl_kepler_exact_match(t1, a1, t2, a2)
              and impl_kepler_exact_match(t2, a2, t3, a3)
              and impl_kepler_exact_match(t1, a1, t3, a3),
              "3-planet transitivity failed")

    # Inner terrestrial planets in (0.25 d, mAU).
    inner = (("Mercury", 352, 387), ("Venus", 899, 723), ("EMB", 1461, 1000), ("Mars", 2748, 1524))
    inner_pairs_pass = 0
    for i in range(len(inner)):
        for j in range(i + 1, len(inner)):
            _, t1, a1 = inner[i]
            _, t2, a2 = inner[j]
            check(impl_kepler_within_tolerance(t1, a1, t2, a2), f"inner pair failed {inner[i]} {inner[j]}")
            inner_pairs_pass += 1

    # Outer giant planets in (0.05 yr, 0.02 AU).
    outer = (("Jupiter", 237, 260), ("Saturn", 589, 477), ("Uranus", 1680, 959), ("Neptune", 3296, 1503))
    outer_pairs_pass = 0
    for i in range(len(outer)):
        for j in range(i + 1, len(outer)):
            _, t1, a1 = outer[i]
            _, t2, a2 = outer[j]
            check(impl_kepler_within_tolerance(t1, a1, t2, a2), f"outer pair failed {outer[i]} {outer[j]}")
            outer_pairs_pass += 1

    # Galilean moons of Jupiter in (0.01 d, 10^3 km).
    galilean = (("Io", 177, 422), ("Europa", 355, 671), ("Ganymede", 715, 1070), ("Callisto", 1669, 1883))
    galilean_pairs_pass = 0
    for i in range(len(galilean)):
        for j in range(i + 1, len(galilean)):
            _, t1, a1 = galilean[i]
            _, t2, a2 = galilean[j]
            check(impl_kepler_within_tolerance(t1, a1, t2, a2),
                  f"Galilean pair failed {galilean[i]} {galilean[j]}")
            galilean_pairs_pass += 1

    # Cross-central-body Moon failure: Earth (1461, 1000) vs Moon (109, 3) in (0.25 d, mAU).
    check(not impl_kepler_within_tolerance(1461, 1000, 109, 3), "Earth-Moon must be rejected")
    # Zero-input vacuity rejection.
    check(not impl_kepler_exact_match(0, 0, 1461, 1000), "zero-input vacuity must be rejected")
    check(not impl_kepler_within_tolerance(0, 0, 1461, 1000), "zero-input tol must be rejected")

    # 3. Exhaustive [0..10]^4 cube (14,641 quadruples) checking exact & tol specs + monotonicity + mutants.
    cube_max = 10
    cube_total = cube_valid = cube_exact = cube_tol = 0
    m_drop_pos = m_swap_exp = m_relax_tol = 0
    for t1 in range(cube_max + 1):
        for a1 in range(cube_max + 1):
            for t2 in range(cube_max + 1):
                for a2 in range(cube_max + 1):
                    cube_total += 1
                    ref_eq = exact_kepler_equal(t1, a1, t2, a2)
                    ref_tol = exact_kepler_within_tol(t1, a1, t2, a2)
                    got_eq = impl_kepler_exact_match(t1, a1, t2, a2)
                    got_tol = impl_kepler_within_tolerance(t1, a1, t2, a2)
                    check(got_eq == ref_eq, f"exact mismatch at {(t1, a1, t2, a2)}")
                    check(got_tol == ref_tol, f"tol mismatch at {(t1, a1, t2, a2)}")
                    if t1 > 0 and a1 > 0 and t2 > 0 and a2 > 0:
                        cube_valid += 1
                        if got_eq:
                            cube_exact += 1
                            check(got_tol, f"exact implies tol failed at {(t1, a1, t2, a2)}")
                            check((a1 < a2) == (t1 < t2), f"strict mono failed at {(t1, a1, t2, a2)}")
                        if got_tol:
                            cube_tol += 1
                    # Mutant 1: drop_positivity_guard
                    dp = ((t1 * t1) * (a2 ** 3)) == ((t2 * t2) * (a1 ** 3))
                    if dp != ref_eq:
                        m_drop_pos += 1
                    # Mutant 2: swap_exponents on positive exact match
                    se = (t1 > 0 and a1 > 0 and t2 > 0 and a2 > 0
                          and ((t1 ** 3) * (a2 ** 2)) == ((t2 ** 3) * (a1 ** 2)))
                    if se != ref_eq:
                        m_swap_exp += 1
                    # Mutant 3: relax_tolerance_bound
                    if t1 > 0 and a1 > 0 and t2 > 0 and a2 > 0:
                        lhs = (t1 ** 2) * (a2 ** 3)
                        rhs = (t2 ** 2) * (a1 ** 3)
                        rt = (199 * lhs <= 200 * rhs) and (200 * rhs <= 202 * lhs)
                    else:
                        rt = False
                    if rt != ref_tol:
                        m_relax_tol += 1

    # Check relax_tolerance_bound on its concrete witness (2000, 1, 2007, 1):
    # K2/K1 = 4,028,049 / 4,000,000 = 1.00701225 lies strictly inside (201/200, 202/200].
    check(not exact_kepler_within_tol(2000, 1, 2007, 1), "(2000,1,2007,1) must fail 1/200")
    check(200 * (2007 ** 2) <= 202 * (2000 ** 2), "(2000,1,2007,1) passes relaxed 2/200")
    check(m_drop_pos > 0 and m_swap_exp > 0, "mutants must diverge on cube")

    return {
        "scope": (
            "Exact Python Fraction oracle for Kepler (1619) Item XI, all 4 inner planets, "
            "all 4 outer giant planets, all 4 Galilean moons, cross-body Moon rejection, "
            "75-bit Uranus-Neptune u64 wraparound, [0..10]^4 cube (14,641 quadruples), "
            "and all 5 semantic mutants. Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "t_max": T_MAX,
        "a_max": A_MAX,
        "tol_den": TOL_DEN,
        "max_safe_cross_u64": max_cross,
        "max_safe_scaled_201_u64": max_scaled,
        "outside_scaled_3700_1900": outside_scaled,
        "uranus_neptune_lhs_75bit": un_lhs,
        "uranus_neptune_rhs_75bit": un_rhs,
        "uranus_neptune_u64_wrap_lhs": un_wrap_lhs,
        "uranus_neptune_u64_wrap_rhs": un_wrap_rhs,
        "inner_planet_pairs_pass": inner_pairs_pass,
        "outer_planet_pairs_pass": outer_pairs_pass,
        "galilean_moon_pairs_pass": galilean_pairs_pass,
        "cube_quadruples": cube_total,
        "cube_valid": cube_valid,
        "cube_exact": cube_exact,
        "cube_within_tol": cube_tol,
        "mutant_mismatches": {
            "drop_positivity_guard_on_cube": m_drop_pos,
            "swap_exponents_on_cube": m_swap_exp,
            "relax_tolerance_bound_on_cube": m_relax_tol,
            "relax_tolerance_witness_2000_2007_ratio": f"{2007**2}/{2000**2}",
            "narrow_u32_cross_witness_100_100": (100 ** 2) * (100 ** 3),
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_kepler_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_kepler.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_kepler.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_kepler.py"},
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
            and receipt.get("event") == "local_kepler_library_build_passed"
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
        out = Path(mkdtemp(prefix="kepler-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_kepler.py"],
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
