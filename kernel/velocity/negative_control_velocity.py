"""Paired negative controls and exact Fraction oracle for the Stage 1 velocity kernel.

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
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

PACKAGE = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_velocity"

PINNED = {
    "BUILD.bazel": "c0ee0541dfedaad76728091b2580674d8ae7da4f3ef572e4f22e253994a0466b",
    "src/lib.rt": "551e826bae092c717f279dcd5f43c478f3968eff0097449993c1cce0bd7786f6",
    "specs/Lib.antt": "26e7df8fe9f010d0e12710b05c77aa98760c09513920fd950ad764e4a5b7d3f9",
    "proofs/Lib.antt": "525b8d5221b9e06c713c32963a6d524b92b35cfe3969ff36b522138d1c2ab80e",
    "verify_velocity.py": "89fc6e4a5271f2597e6c460fc886971a404a06b6252d99a6c0095941347ebd18",
}

# Each semantic mutant changes only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_velocity.py bit-for-bit identical.
MUTANTS = {
    "threshold_66": {
        "before": b"speed_product(p, q) <= 65",
        "after": b"speed_product(p, q) <= 66",
        "expected_obligation": "classical_within_budget return goal (8 pairs with p*q = 66, e.g. (6, 11))",
        "witness": [6, 11],
    },
    "reject_origin": {
        "before": b"if p == 0 || q == 0 {\n        true",
        "after": b"if p == 0 && q == 0 {\n        false",
        "expected_obligation": "classical_within_budget return goal at origin (0, 0)",
        "witness": [0, 0],
    },
    "break_symmetry": {
        "before": b"speed_product(p, q) <= 65",
        "after": b"speed_product(p, p) <= 65",
        "expected_obligation": "classical_within_budget return goal on asymmetric pairs (e.g. (1, 66), (9, 1))",
        "witness": [1, 66],
    },
    "narrow_u8_mul": {
        "before": b"(p as u16) * (q as u16)",
        "after": b"(p * q) as u16",
        "expected_obligation": "speed_product overflow_mul obligation (p * q >= 256, e.g. (16, 16))",
        "witness": [16, 16],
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
            raise ValueError(f"Stage 1 input changed from pinned digest: {name}")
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


# ---- Independent Python exact-Fraction oracle (65,536 u8 x u8 inputs) ----

def exact_einstein_spec(p, q):
    """Evaluate Einstein (1905/1920 §5) collinear addition exactly in Q."""
    a, b = Fraction(p, 256), Fraction(q, 256)
    g = a + b
    e = (a + b) / (1 + a * b)
    within_rat = abs(g - e) <= e / 1000
    return g, e, within_rat


def cleared_nat_spec(p, q):
    """Evaluate the exact cleared-denominator natural-number inequalities."""
    common_den = 256 * (65536 + p * q)
    g_num = (p + q) * (65536 + p * q)
    e_num = (p + q) * 65536
    within_two_sided = (999 * e_num <= 1000 * g_num) and (1000 * g_num <= 1001 * e_num)
    within_diff = 1000 * (g_num - e_num) <= e_num
    subluminal = e_num < common_den
    return common_den, g_num, e_num, within_two_sided, within_diff, subluminal


def impl_speed_product(p, q):
    prod = p * q
    if not (0 <= prod <= 65535):
        raise OverflowError(f"u16 overflow for {(p, q)}")
    return prod


def impl_classical_within_budget(p, q):
    if p == 0 or q == 0:
        return True
    return impl_speed_product(p, q) <= 65


def impl_classical_add_checked(p, q):
    if impl_classical_within_budget(p, q):
        total = p + q
        if not (0 <= total <= 255):
            raise OverflowError(f"u8 overflow for {(p, q)}")
        return total
    return None


def _eval_mutant_py(name, p, q):
    if name == "threshold_66":
        return True if (p == 0 or q == 0) else (p * q <= 66)
    if name == "reject_origin":
        return False if (p == 0 and q == 0) else (p * q <= 65)
    if name == "break_symmetry":
        return True if (p == 0 or q == 0) else (p * p <= 65)
    if name == "narrow_u8_mul":
        # Models unchecked wrapping u8 multiplication: (p * q) mod 256 <= 65.
        return True if (p == 0 or q == 0) else ((p * q) % 256 <= 65)
    raise ValueError(f"Unknown mutant: {name}")


def reference_audit():
    """Exhaustively check all 65,536 (u8, u8) pairs against exact Fraction arithmetic."""
    total = hits = axis_hits = interior_hits = 0
    max_product = 0
    max_checked_sum = 0
    max_interior_sum = 0
    u8_mul_overflow_pairs = 0

    mutant_stats = {
        name: {
            "false_positives": 0,
            "false_negatives": 0,
            "first_false_positive": None,
            "first_false_negative": None,
            "all_mismatches_sample": [],
        }
        for name in MUTANTS
    }

    for p in range(256):
        for q in range(256):
            total += 1
            a, b = Fraction(p, 256), Fraction(q, 256)
            g, e, within_rat = exact_einstein_spec(p, q)
            common_den, g_num, e_num, within_two_sided, within_diff, subluminal = cleared_nat_spec(p, q)

            # Physical and algebraic invariants from Einstein §5.
            if not (0 <= e < 1 and subluminal):
                raise AssertionError(f"Subluminality violated at {(p, q)}")
            if not (g >= e and g_num >= e_num):
                raise AssertionError(f"G >= E violated at {(p, q)}")
            if g - e != e * a * b:
                raise AssertionError(f"G - E = E*a*b identity violated at {(p, q)}")
            if not (within_rat == within_two_sided == within_diff):
                raise AssertionError(f"Spec formulations disagree at {(p, q)}")
            if within_rat != ((p == 0) or (q == 0) or (p * q <= 65)):
                raise AssertionError(f"Derived disjunction disagrees at {(p, q)}")
            if within_rat != (p * q <= 65):
                raise AssertionError(f"Derived product rule disagrees at {(p, q)}")

            # Positive implementation checks (including overflow checks).
            prod = impl_speed_product(p, q)
            if prod != p * q:
                raise AssertionError(f"speed_product mismatch at {(p, q)}")
            max_product = max(max_product, prod)
            if p * q >= 256:
                u8_mul_overflow_pairs += 1

            selected = impl_classical_within_budget(p, q)
            if selected != within_rat:
                raise AssertionError(f"classical_within_budget mismatch at {(p, q)}")

            checked_sum = impl_classical_add_checked(p, q)
            if within_rat:
                hits += 1
                if p == 0 or q == 0:
                    axis_hits += 1
                else:
                    interior_hits += 1
                    max_interior_sum = max(max_interior_sum, p + q)
                if checked_sum != p + q:
                    raise AssertionError(f"classical_add_checked mismatch at {(p, q)}")
                max_checked_sum = max(max_checked_sum, checked_sum)
            else:
                if checked_sum is not None:
                    raise AssertionError(f"Expected None outside budget at {(p, q)}")

            # Evaluate all semantic mutants against the exact Einstein §5 spec.
            for name, stat in mutant_stats.items():
                got = _eval_mutant_py(name, p, q)
                if got and not within_rat:
                    stat["false_positives"] += 1
                    if stat["first_false_positive"] is None:
                        stat["first_false_positive"] = [p, q]
                    if len(stat["all_mismatches_sample"]) < 10:
                        stat["all_mismatches_sample"].append([p, q])
                elif not got and within_rat:
                    stat["false_negatives"] += 1
                    if stat["first_false_negative"] is None:
                        stat["first_false_negative"] = [p, q]
                    if len(stat["all_mismatches_sample"]) < 10:
                        stat["all_mismatches_sample"].append([p, q])

    # Vacuity check on one-sided contracts vs biconditional (<->).
    vacuity = {
        "always_false_passes_one_sided_soundness": True,
        "always_false_biconditional_violations": hits,
        "always_true_passes_one_sided_completeness": True,
        "always_true_biconditional_violations": total - hits,
    }

    return {
        "scope": "Exhaustive Python Fraction oracle on u8 x u8 (65,536 pairs). Independent of Rattle execution.",
        "rattle_build_executed": False,
        "ordered_pairs": total,
        "accepted_total": hits,
        "accepted_axes": axis_hits,
        "accepted_interior": interior_hits,
        "rejected_total": total - hits,
        "max_u8_product": max_product,
        "max_checked_u8_sum": max_checked_sum,
        "max_interior_u8_sum": max_interior_sum,
        "u8_mul_overflow_pairs": u8_mul_overflow_pairs,
        "mutants": mutant_stats,
        "vacuity_controls": vacuity,
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_vel_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_velocity.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_velocity.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_velocity.py"},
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
            and receipt.get("event") == "local_velocity_library_build_passed"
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
                        help="Run only the exhaustive 65,536-pair Python Fraction oracle and pin check")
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
        out = Path(mkdtemp(prefix="velocity-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_velocity.py"],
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
