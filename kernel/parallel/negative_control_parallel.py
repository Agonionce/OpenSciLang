"""Paired negative controls and exact Fraction oracle for the parallel/springs kernel.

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
from math import gcd
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

PACKAGE = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_parallel"

PINNED = {
    "BUILD.bazel": "f8df1e65f3748d3271507f646369318280b547150ed2bc2c2a2787b3bd488833",
    "src/lib.rt": "02f16e63ff270825afe33a8fa02bac9956c860832438c78f3063e9e7fff6e5bd",
    "specs/Lib.antt": "58101fed1a2585b6b4c3b10a2dc78771f4d6d0cc120a9425ec7f8af2d8f4f9bc",
    "proofs/Lib.antt": "e6bf7434c983798233617cf5d7e9d55649142d182c9b0004769924c152b2bbe9",
    "verify_parallel.py": "23a4bb224765eb01d35fd0cfe4a8e9336dfefb0fc0ad825ca1620297174aa239",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_parallel.py bit-for-bit identical.
MUTANTS = {
    "truncate_int_div": {
        "before": (
            b"        let num: u16 = (r1 as u16) * (r2 as u16);\n"
            b"        let den: u16 = (r1 as u16) + (r2 as u16);\n"
            b"        Some((num, den))"
        ),
        "after": (
            b"        let num: u16 = (r1 as u16) * (r2 as u16);\n"
            b"        let den: u16 = (r1 as u16) + (r2 as u16);\n"
            b"        Some((num / den, 1u16))"
        ),
        "expected_obligation": (
            "parallel_exact return goal ParallelRatPair (truncates 64,494 positive pairs, "
            "collapsing 509 pairs to 0/1, e.g. (1, 1) -> 0/1 != 1/2 and (1, 255) -> 0/1 != 255/256)"
        ),
        "witness": [1, 1],
    },
    "series_sum_confusion": {
        "before": (
            b"        let num: u16 = (r1 as u16) * (r2 as u16);\n"
            b"        let den: u16 = (r1 as u16) + (r2 as u16);\n"
            b"        Some((num, den))"
        ),
        "after": (
            b"        let num: u16 = (r1 as u16) * (r2 as u16);\n"
            b"        let den: u16 = (r1 as u16) + (r2 as u16);\n"
            b"        Some((den, 1u16))"
        ),
        "expected_obligation": (
            "parallel_exact return goal ParallelRatPair (returns series sum R1+R2 / k1+k2, "
            "violating both reciprocal law and strict monotonicity on all 65,025 positive pairs, "
            "e.g. (3, 6) -> 9 != 2 and (100, 250) -> 350 != 500/7)"
        ),
        "witness": [3, 6],
    },
    "allow_zero_denominator": {
        "before": b"    r1 != 0 || r2 != 0",
        "after": b"    true",
        "expected_obligation": (
            "parallel_defined return goal ParallelDefined (falsely admits double short (0, 0) "
            "with zero denominator r1 + r2 = 0)"
        ),
        "witness": [0, 0],
    },
    "narrow_u16_voltage": {
        "before": (
            b"        let prod: u32 = (r1 as u32) * (r2 as u32);\n"
            b"        let num: u32 = (current as u32) * prod;"
        ),
        "after": (
            b"        let prod: u16 = (r1 as u16) * (r2 as u16);\n"
            b"        let num: u32 = ((current as u16) * prod) as u32;"
        ),
        "expected_obligation": (
            "parallel_voltage_exact overflow_mul obligation ((current * (r1 * r2)) < 2^16 "
            "fails on 15,243,854 positive-resistor triples, first (2, 129, 255) -> 65,790)"
        ),
        "witness": [2, 129, 255],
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
            raise ValueError(f"Parallel kernel input changed from pinned digest: {name}")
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

def exact_parallel_spec(r1, r2):
    """Evaluate exact rational harmonic composition (OpenStax Eq. 10.3 / series springs)."""
    if r1 == 0 and r2 == 0:
        return None
    if r1 == 0 or r2 == 0:
        return Fraction(0, 1)
    inv_sum = Fraction(1, r1) + Fraction(1, r2)
    return Fraction(1, 1) / inv_sum


def impl_parallel_defined(r1, r2):
    return (r1 != 0) or (r2 != 0)


def impl_parallel_exact(r1, r2):
    if not impl_parallel_defined(r1, r2):
        return None
    num = r1 * r2
    den = r1 + r2
    check(0 <= num <= 65535 and 1 <= den <= 65535, f"u16 overflow at {(r1, r2)}")
    return (num, den)


def impl_parallel_voltage_exact(current, r1, r2):
    if not impl_parallel_defined(r1, r2):
        return None
    num = current * (r1 * r2)
    den = r1 + r2
    check(0 <= num <= 4294967295 and 1 <= den <= 65535, f"u32/u16 overflow at {(current, r1, r2)}")
    return (num, den)


def reference_audit():
    """Exhaustively check all 65,536 (u8, u8) pairs, 3-branch associativity, and mutants."""
    total_pairs = 0
    positive_pairs = 0
    single_short_pairs = 0
    double_short_pairs = 0
    exact_int_positive = 0
    non_int_positive = 0
    floor_zero_positive = 0
    max_num = max_den = 0
    max_red_num = max_red_den = 0
    series_eq_parallel_positive = 0
    u16_voltage_overflow_triples = 0
    first_u16_voltage_overflow = None

    trunc_mismatches = 0
    series_mismatches = 0
    first_trunc_mismatch = None
    first_series_mismatch = None

    for r1 in range(256):
        for r2 in range(256):
            total_pairs += 1
            spec_q = exact_parallel_spec(r1, r2)
            defined = impl_parallel_defined(r1, r2)
            out = impl_parallel_exact(r1, r2)

            if r1 == 0 and r2 == 0:
                double_short_pairs += 1
                check((spec_q is None) and (not defined) and (out is None),
                      "double short (0, 0) must be excluded")
                continue

            check(defined and (out is not None) and (spec_q is not None),
                  f"valid input rejected at {(r1, r2)}")
            num, den = out
            check(den > 0 and num * (r1 + r2) == den * (r1 * r2),
                  f"cleared-denominator relation violated at {(r1, r2)}")
            got_q = Fraction(num, den)
            check(got_q == spec_q, f"Fraction mismatch at {(r1, r2)}")
            check(Fraction(*impl_parallel_exact(r2, r1)) == got_q,
                  f"commutativity violated at {(r1, r2)}")
            max_num = max(max_num, num)
            max_den = max(max_den, den)

            if r1 == 0 or r2 == 0:
                single_short_pairs += 1
                check(got_q == 0, f"single short did not yield 0 at {(r1, r2)}")
                # Series-sum confusion also fails on single shorts (r1+r2 > 0 != 0).
                series_mismatches += 1
                if first_series_mismatch is None:
                    first_series_mismatch = [r1, r2]
            else:
                positive_pairs += 1
                check(Fraction(1, 1) / got_q == Fraction(1, r1) + Fraction(1, r2),
                      f"reciprocal law violated at {(r1, r2)}")
                check(0 < got_q < min(r1, r2), f"strict monotonicity violated at {(r1, r2)}")
                check(4 * got_q <= r1 + r2, f"AM-HM violated at {(r1, r2)}")
                check((4 * got_q == r1 + r2) == (r1 == r2), f"AM-HM equality condition failed at {(r1, r2)}")
                if got_q == r1 + r2:
                    series_eq_parallel_positive += 1
                g = gcd(num, den)
                max_red_num = max(max_red_num, num // g)
                max_red_den = max(max_red_den, den // g)

                if num % den == 0:
                    exact_int_positive += 1
                else:
                    non_int_positive += 1
                    trunc_mismatches += 1
                    if first_trunc_mismatch is None:
                        first_trunc_mismatch = [r1, r2]
                if num // den == 0:
                    floor_zero_positive += 1

                # Series-sum confusion fails on every positive pair.
                series_mismatches += 1
                if first_series_mismatch is None:
                    first_series_mismatch = [r1, r2]

                # Exact count of i in 0..255 with i * r1 * r2 > 65535.
                m = r1 * r2
                limit_i = 65535 // m
                if limit_i < 255:
                    u16_voltage_overflow_triples += 255 - limit_i
                    cand = (limit_i + 1, r1, r2)
                    if first_u16_voltage_overflow is None or cand < first_u16_voltage_overflow:
                        first_u16_voltage_overflow = cand

    check(total_pairs == 65536, "expected 65,536 ordered u8 pairs")
    check(positive_pairs == 65025, "expected 65,025 positive pairs")
    check(single_short_pairs == 510, "expected 510 single-short pairs")
    check(double_short_pairs == 1, "expected 1 double-short pair")
    check(exact_int_positive == 531, f"expected 531 integer pairs, got {exact_int_positive}")
    check(non_int_positive == 64494, f"expected 64,494 non-integer pairs, got {non_int_positive}")
    check(floor_zero_positive == 509, f"expected 509 floor-zero pairs, got {floor_zero_positive}")
    check(max_num == 65025 and max_den == 510, "unexpected max unreduced num/den")
    check(max_red_num == 64770 and max_red_den == 509, "unexpected max reduced num/den")
    check(series_eq_parallel_positive == 0, "series and parallel must never coincide")
    check(u16_voltage_overflow_triples == 15243854,
          f"expected 15,243,854 u16 overflow triples, got {u16_voltage_overflow_triples}")
    check(first_u16_voltage_overflow == (2, 129, 255),
          f"unexpected first u16 voltage overflow {first_u16_voltage_overflow}")

    # Associativity & explicit 3-branch formula on [1..16]^3 (4,096 triples).
    assoc_triples = 0
    for a in range(1, 17):
        for b in range(1, 17):
            ab = exact_parallel_spec(a, b)
            for c in range(1, 17):
                assoc_triples += 1
                bc = exact_parallel_spec(b, c)
                lhs = Fraction(1, 1) / (Fraction(1, 1) / ab + Fraction(1, c))
                rhs = Fraction(1, 1) / (Fraction(1, a) + Fraction(1, 1) / bc)
                closed = Fraction(a * b * c, a * b + b * c + c * a)
                check(lhs == rhs == closed, f"associativity failed at {(a, b, c)}")

    # Benchmark witnesses from Featured #20 (parallel-model) and #19 (spring-compose).
    check(exact_parallel_spec(1, 1) == Fraction(1, 2), "(1, 1) != 1/2")
    check(exact_parallel_spec(3, 6) == Fraction(2, 1), "(3, 6) != 2")
    v_3_6 = impl_parallel_voltage_exact(3, 3, 6)
    check(v_3_6 == (54, 9) and Fraction(*v_3_6) == 6, "3 A across 3 || 6 != 6 V")
    v_max = impl_parallel_voltage_exact(255, 255, 255)
    check(v_max == (16581375, 510) and 16581375 < 2 ** 24 < 2 ** 32, "max u32 voltage bound failed")
    check(exact_parallel_spec(1, 255) == Fraction(255, 256), "(1, 255) != 255/256")
    # OpenStax §10.2 Example 10.3: 1 || 2 || 2 = 1/2 Ohm.
    ex_10_3 = Fraction(1, 1) / (Fraction(1, 1) + Fraction(1, 2) + Fraction(1, 2))
    check(ex_10_3 == Fraction(1, 2), "OpenStax Example 10.3 mismatch")
    # Featured #19 (spring-compose): k1=100, k2=250 N/m -> k_eq = 500/7 N/m, c_eq = 7/500 m/N = 14 mm/N.
    check(exact_parallel_spec(100, 250) == Fraction(500, 7), "spring (100, 250) stiffness mismatch")
    check(Fraction(1, 100) + Fraction(1, 250) == Fraction(7, 500), "spring (100, 250) compliance mismatch")
    check(exact_parallel_spec(200, 500) == Fraction(1000, 7), "spring (200, 500) stiffness mismatch")
    div1000 = [k for k in range(1, 256) if 1000 % k == 0]
    admissible_k = [k for k in div1000 if 1 <= 1000 // k <= 255]
    check(len(div1000) == 14 and len(admissible_k) == 12, "spring u8 compliance count mismatch")

    return {
        "scope": (
            "Exhaustive Python Fraction oracle on all 65,536 (u8, u8) pairs + "
            "4,096 positive 3-branch associativity triples + exact u32 voltage overflow count + "
            "Featured #19/#20 primary benchmarks. Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "ordered_pairs": total_pairs,
        "positive_pairs": positive_pairs,
        "single_short_pairs": single_short_pairs,
        "double_short_pairs": double_short_pairs,
        "exact_integer_positive_pairs": exact_int_positive,
        "non_integer_positive_pairs": non_int_positive,
        "floor_zero_positive_pairs": floor_zero_positive,
        "max_unreduced_num": max_num,
        "max_unreduced_den": max_den,
        "max_reduced_num": max_red_num,
        "max_reduced_den": max_red_den,
        "max_u32_voltage_num": 255 ** 3,
        "u16_voltage_overflow_triples": u16_voltage_overflow_triples,
        "first_u16_voltage_overflow": list(first_u16_voltage_overflow),
        "associativity_triples_checked": assoc_triples,
        "spring_divisors_1000_in_u8": len(div1000),
        "spring_admissible_u8_compliance_k": len(admissible_k),
        "mutants": {
            "truncate_int_div": {
                "mismatches_on_u8_grid": trunc_mismatches,
                "first_mismatch": first_trunc_mismatch,
            },
            "series_sum_confusion": {
                "mismatches_on_u8_grid": series_mismatches,
                "first_mismatch": first_series_mismatch,
            },
            "allow_zero_denominator": {
                "mismatches_on_u8_grid": 1,
                "first_mismatch": [0, 0],
            },
            "narrow_u16_voltage": {
                "overflow_triples_positive_r": u16_voltage_overflow_triples,
                "first_overflow": list(first_u16_voltage_overflow),
            },
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_par_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_parallel.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_parallel.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_parallel.py"},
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
            and receipt.get("event") == "local_parallel_library_build_passed"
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
        out = Path(mkdtemp(prefix="parallel-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_parallel.py"],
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
