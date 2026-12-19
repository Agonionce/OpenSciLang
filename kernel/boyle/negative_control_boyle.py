"""Paired negative controls and exact Fraction oracle for the Boyle gas-law kernel.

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
TARGET = "openscilang_boyle"

PINNED = {
    "BUILD.bazel": "91a8771992ea30dedbf720c4a4aa325e10f65153adb999f0ca5811a1148cd442",
    "src/lib.rt": "b27ae77f49d1f749d05d67aba562ff7e4aedb522e1b47e9af144028d979780f9",
    "specs/Lib.antt": "f7aae0349ad793e6415466319598328b4f5707b258e352834a2596f3902b16ff",
    "proofs/Lib.antt": "db05a64d3fae1d604cd2d2f0f238a7d18e3cb58edc95151c3c5522fd30878fb8",
    "verify_boyle.py": "13c2472334398e7d82e6d170769fbd778dc68bf4b5f8fb551493302fc720ff1b",
}

# Boyle (1662) p. 60 Compression Table: (A divisions, B16 gauge in 1/16 in Hg, D16 abs in 1/16 in Hg).
# Atmospheric pressure C16 = 466 (= 29 1/8 in Hg).
BOYLE_1662_C16 = 466
BOYLE_1662_COMP_ROWS = (
    (48, 0, 466),
    (46, 23, 489),
    (44, 45, 511),
    (42, 70, 536),
    (40, 99, 565),
    (38, 126, 592),
    (36, 162, 628),
    (34, 200, 666),
    (32, 241, 707),
    (30, 287, 753),
    (28, 338, 805),
    (26, 403, 869),
    (24, 475, 941),
    (23, 515, 981),
    (22, 559, 1025),
    (21, 607, 1073),
    (20, 665, 1131),
    (19, 720, 1186),
    (18, 780, 1246),
    (17, 859, 1324),
    (16, 930, 1406),
    (15, 1023, 1490),
    (14, 1141, 1607),
    (13, 1259, 1724),
    (12, 1415, 1881),
)

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_boyle.py bit-for-bit identical.
MUTANTS = {
    "allow_zero_volume": {
        "before": b"    if p1 == 0 || v1 == 0 || p2 == 0 || v2 == 0 {",
        "after": b"    if p1 == 0 || p2 == 0 {",
        "expected_obligation": (
            "boyle_within_tolerance return goals (falsely accepts zero volumes "
            "v1 = v2 = 0 where 0 <= 0 <= 0, e.g. (466, 0, 100, 0))"
        ),
        "witness": [466, 0, 100, 0],
    },
    "invert_monotonicity": {
        "before": b"        v2 < v1",
        "after": b"        v1 < v2",
        "expected_obligation": (
            "boyle_compression_raises_pressure return goal PredictedExceedsInitial "
            "(inverts Boyle's inverse proportionality: claims expansion raises pressure, e.g. (466, 48, 24))"
        ),
        "witness": [466, 48, 24],
    },
    "relax_tolerance_bound": {
        "before": b"        79u64 * pv1 <= 80u64 * pv2 && 80u64 * pv2 <= 81u64 * pv1",
        "after": b"        79u64 * pv1 <= 80u64 * pv2 && 80u64 * pv2 <= 82u64 * pv1",
        "expected_obligation": (
            "boyle_within_tolerance return goals (relaxes upper tolerance from 1/80 = 1.25% "
            "to 2/80 = 2.5%, falsely accepting A=34, D=667/16 at +1.386%)"
        ),
        "witness": [466, 48, 667, 34],
    },
    "narrow_u32_tol_mul": {
        "before": (
            b"        let pv1: u64 = pv_product(p1, v1) as u64;\n"
            b"        let pv2: u64 = pv_product(p2, v2) as u64;\n"
            b"        79u64 * pv1 <= 80u64 * pv2 && 80u64 * pv2 <= 81u64 * pv1"
        ),
        "after": (
            b"        let pv1: u32 = pv_product(p1, v1);\n"
            b"        let pv2: u32 = pv_product(p2, v2);\n"
            b"        79u32 * pv1 <= 80u32 * pv2 && 80u32 * pv2 <= 81u32 * pv1"
        ),
        "expected_obligation": (
            "boyle_within_tolerance overflow_mul obligation (79 * pv1, 80 * pv2, or 81 * pv1 "
            "exceeds 2^32 - 1, e.g. p1 = 10000, v1 = 6000 -> 81 * 6e7 = 4.86e9 >= 2^32)"
        ),
        "witness": [10000, 6000, 10000, 6000],
    },
    "truncate_int_div": {
        "before": b"        Some((pv_product(p1, v1), v2))",
        "after": b"        Some((pv_product(p1, v1) / (v2 as u32), 1u16))",
        "expected_obligation": (
            "boyle_predict_pressure return goal ExactBoylePrediction (truncates non-integer "
            "Column E* values, e.g. Boyle A=42 gives 532/1 != 3728/7)"
        ),
        "witness": [466, 48, 42],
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
            raise ValueError(f"Boyle kernel input changed from pinned digest: {name}")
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

def exact_boyle_within_tol(p1, v1, p2, v2):
    if p1 <= 0 or v1 <= 0 or p2 <= 0 or v2 <= 0:
        return False
    e_star = Fraction(p1 * v1, v2)
    return abs(Fraction(p2) - e_star) <= e_star / 80


def impl_pv_product(p, v):
    prod = p * v
    check(0 <= prod <= 0xFFFFFFFF, f"u32 overflow for {(p, v)}")
    return prod


def impl_boyle_within_tolerance(p1, v1, p2, v2):
    if p1 == 0 or v1 == 0 or p2 == 0 or v2 == 0:
        return False
    pv1 = impl_pv_product(p1, v1)
    pv2 = impl_pv_product(p2, v2)
    check(81 * pv1 <= 0xFFFFFFFFFFFFFFFF and 80 * pv2 <= 0xFFFFFFFFFFFFFFFF, "u64 overflow")
    return (79 * pv1 <= 80 * pv2) and (80 * pv2 <= 81 * pv1)


def impl_boyle_compression_raises_pressure(p1, v1, v2):
    if p1 == 0 or v1 == 0 or v2 == 0:
        return False
    return v2 < v1


def impl_boyle_predict_pressure(p1, v1, v2):
    if p1 == 0 or v1 == 0 or v2 == 0:
        return None
    return (impl_pv_product(p1, v1), v2)


def reference_audit():
    """Audit all 25 Boyle 1662 p. 60 rows + [0..12]^4 exact Q oracle + all 5 mutants."""
    # 1. Exact Boyle 1662 p. 60 compression table (25 rows).
    p0, v0 = BOYLE_1662_C16, 48
    k0 = p0 * v0
    check(k0 == 22368, f"unexpected Boyle k0 = {k0}")

    rows_pass_125pct = 0
    rows_pass_100pct = 0
    rows_gauge_pass = 0
    rows_consistent_bc = 0
    inconsistent_a = []
    min_rel = None
    max_rel = None
    min_a = max_a = None
    nonint_e_star_rows = 0

    for a, b16, d16 in BOYLE_1662_COMP_ROWS:
        ok_tol = impl_boyle_within_tolerance(p0, v0, d16, a)
        check(ok_tol == exact_boyle_within_tol(p0, v0, d16, a), f"tol mismatch at A={a}")
        if ok_tol:
            rows_pass_125pct += 1
        rel = Fraction(d16 * a - k0, k0)
        if abs(rel) <= Fraction(1, 100):
            rows_pass_100pct += 1
        if min_rel is None or rel < min_rel:
            min_rel, min_a = rel, a
        if max_rel is None or rel > max_rel:
            max_rel, max_a = rel, a
        if d16 == b16 + BOYLE_1662_C16:
            rows_consistent_bc += 1
        else:
            inconsistent_a.append(a)
        if impl_boyle_within_tolerance(p0, v0, b16, a):
            rows_gauge_pass += 1
        pred = impl_boyle_predict_pressure(p0, v0, a)
        check(pred == (k0, a), f"predict mismatch at A={a}")
        e_q = Fraction(*pred)
        if e_q.denominator != 1:
            nonint_e_star_rows += 1
        if a < v0:
            check(impl_boyle_compression_raises_pressure(p0, v0, a) and e_q > p0,
                  f"compression monotonicity failed at A={a}")

    check(rows_pass_125pct == 25, f"expected all 25 Boyle rows within 1/80, got {rows_pass_125pct}")
    check(rows_gauge_pass == 0, f"expected 0 gauge rows within 1/80, got {rows_gauge_pass}")
    check(rows_consistent_bc == 20 and inconsistent_a == [28, 17, 16, 15, 13],
          f"unexpected inconsistent rows: {inconsistent_a}")
    check(min_a == 15 and min_rel == Fraction(-3, 3728), f"unexpected min_rel {min_a} {min_rel}")
    check(max_a == 34 and max_rel == Fraction(23, 1864), f"unexpected max_rel {max_a} {max_rel}")
    check(not impl_boyle_within_tolerance(p0, v0, 667, 34), "A=34 D=667/16 must fail 1/80")
    check(Fraction(*impl_boyle_predict_pressure(p0, v0, 42)) == Fraction(3728, 7),
          "A=42 E* mismatch")

    # 2. Exhaustive [0..12]^4 cube (28,561 quadruples) checking specs & mutants.
    cube_max = 12
    cube_total = cube_valid = cube_within_tol = cube_exact = 0
    m_allow_zero = m_relax_tol = 0
    for p1 in range(cube_max + 1):
        for v1 in range(cube_max + 1):
            for p2 in range(cube_max + 1):
                for v2 in range(cube_max + 1):
                    cube_total += 1
                    ref_tol = exact_boyle_within_tol(p1, v1, p2, v2)
                    got_tol = impl_boyle_within_tolerance(p1, v1, p2, v2)
                    check(got_tol == ref_tol, f"tol mismatch on cube {(p1, v1, p2, v2)}")
                    if p1 > 0 and v1 > 0 and p2 > 0 and v2 > 0:
                        cube_valid += 1
                        if got_tol:
                            cube_within_tol += 1
                        if p1 * v1 == p2 * v2:
                            cube_exact += 1
                            check(got_tol, f"exact state failed tolerance at {(p1, v1, p2, v2)}")
                            check((v2 < v1) == (p1 < p2), f"inverse mono failed at {(p1, v1, p2, v2)}")
                    # Mutant: allow_zero_volume
                    az = False if (p1 == 0 or p2 == 0) else (
                        79 * p1 * v1 <= 80 * p2 * v2 <= 81 * p1 * v1
                    )
                    if az != ref_tol:
                        m_allow_zero += 1
                    # Mutant: relax_tolerance_bound
                    rt = False if (p1 == 0 or v1 == 0 or p2 == 0 or v2 == 0) else (
                        79 * p1 * v1 <= 80 * p2 * v2 <= 82 * p1 * v1
                    )
                    if rt != ref_tol:
                        m_relax_tol += 1

    # 3. Exhaustive [0..16]^3 triples (4,913) for monotonicity & prediction mutants.
    m_invert_mono = m_trunc_pred = 0
    for p1 in range(17):
        for v1 in range(17):
            for v2 in range(17):
                valid3 = p1 > 0 and v1 > 0 and v2 > 0
                ref_mono = valid3 and (Fraction(p1 * v1, v2) > p1)
                got_mono = impl_boyle_compression_raises_pressure(p1, v1, v2)
                check(got_mono == ref_mono, f"mono mismatch at {(p1, v1, v2)}")
                inv_mono = valid3 and (v1 < v2)
                if inv_mono != ref_mono:
                    m_invert_mono += 1
                pred = impl_boyle_predict_pressure(p1, v1, v2)
                if valid3:
                    check(pred == (p1 * v1, v2), f"pred mismatch at {(p1, v1, v2)}")
                    if Fraction((p1 * v1) // v2, 1) != Fraction(p1 * v1, v2):
                        m_trunc_pred += 1
                else:
                    check(pred is None, f"invalid triple accepted at {(p1, v1, v2)}")

    # 4. Exact u16^2 / u64 overflow boundary checks.
    max_pv_u32 = 65535 * 65535
    max_scaled_u64 = 81 * max_pv_u32
    check(max_pv_u32 < 2 ** 32 and max_scaled_u64 < 2 ** 64, "u32/u64 bound check failed")
    check(81 * (10000 * 6000) >= 2 ** 32, "narrow_u32_tol_mul witness must exceed 2^32 - 1")
    check(m_allow_zero > 0 and m_relax_tol > 0 and m_invert_mono > 0 and m_trunc_pred > 0,
          "every mutant must have mismatches")

    return {
        "scope": (
            "Exact Python Fraction audit of all 25 Boyle (1662 p. 60) compression rows + "
            "[0..12]^4 cube (28,561 quadruples) + [0..16]^3 triples (4,913) + u32/u64 overflow bounds. "
            "Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "boyle_1662_rows": len(BOYLE_1662_COMP_ROWS),
        "boyle_1662_k0_16th": k0,
        "boyle_1662_within_1_80": rows_pass_125pct,
        "boyle_1662_within_1_100": rows_pass_100pct,
        "boyle_1662_gauge_within_1_80": rows_gauge_pass,
        "boyle_1662_consistent_bc_rows": rows_consistent_bc,
        "boyle_1662_inconsistent_a": inconsistent_a,
        "boyle_1662_noninteger_e_star_rows": nonint_e_star_rows,
        "boyle_1662_min_dev_a": min_a,
        "boyle_1662_min_dev_frac": f"{min_rel.numerator}/{min_rel.denominator}",
        "boyle_1662_max_dev_a": max_a,
        "boyle_1662_max_dev_frac": f"{max_rel.numerator}/{max_rel.denominator}",
        "cube_quadruples": cube_total,
        "cube_valid": cube_valid,
        "cube_exact": cube_exact,
        "cube_within_tol": cube_within_tol,
        "max_u16_pv_u32": max_pv_u32,
        "max_scaled_81_pv_u64": max_scaled_u64,
        "mutant_mismatches": {
            "allow_zero_volume_on_cube": m_allow_zero,
            "relax_tolerance_bound_on_cube": m_relax_tol,
            "invert_monotonicity_on_17_cube": m_invert_mono,
            "truncate_int_div_on_17_cube": m_trunc_pred,
            "narrow_u32_tol_mul_witness_81pv": 81 * 10000 * 6000,
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_boyle_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_boyle.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_boyle.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_boyle.py"},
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
            and receipt.get("event") == "local_boyle_library_build_passed"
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
        out = Path(mkdtemp(prefix="boyle-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_boyle.py"],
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
