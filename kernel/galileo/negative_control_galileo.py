"""Collect paired Galileo kinematics Rattle builds for review, or run offline checks."""

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

KERNEL = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_galileo"
EX_USAGE = 64
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1

PINNED = {
    "BUILD.bazel": "65a798bac42499ec5132ec95c278bbf4ea0d8aecb6c5b3d016aff98928b244ee",
    "src/lib.rt": "9a88b553289ce23e386095d2daf6944c95bc939d4a2bf4c875b6a58e14ec12e1",
    "specs/Lib.antt": "28780726b433c72fee32d5d93aa734fa83779d64bd0f34fcc5b205c09eebf5fd",
    "proofs/Lib.antt": "626ef9582184f209efb5a2ac846f3be549ebcc9c1644edfa1f84635774e8cae2",
    "verify_galileo.py": "c6a8bb3eb892e4d5295aa6b08d193e15303956eb7645b37585d42955777c5db5",
}

MUTANTS = {
    "wrong_odd_factor": {
        "before": b"let odd_factor = 2 * (k as u64) + 1;",
        "after": b"let odd_factor = 2 * (k as u64) + 2;",
        "expected_obligation": "odd_step_doubled postcondition (even 2*k+2 != odd 2*k+1)",
    },
    "drop_v0_term": {
        "before": b"2 * v * time + acc * (time * time)",
        "after": b"acc * (time * time)",
        "expected_obligation": "doubled_displacement postcondition (missing 2*v0*t term)",
    },
    "allow_nonzero_v0": {
        "before": b"v0 == 0 && dt1 > 0 && dt1 == dt2 && a1 > 0 && a1 == a2",
        "after": b"dt1 > 0 && dt1 == dt2 && a1 > 0 && a1 == a2",
        "expected_obligation": "galileo_premises_hold postcondition (missing v0 == 0 rest guard)",
    },
    "left_euler_drift": {
        "before": b"(v_start + v_end) * step",
        "after": b"2 * v_start * step",
        "expected_obligation": "trapezoid_step_doubled postcondition (left-Euler misses a*dt^2)",
    },
    "u32_overflow_narrow": {
        "before": (
            b"let first_step = (a as u64) * ((dt as u64) * (dt as u64));\n"
            b"    let odd_factor = 2 * (k as u64) + 1;\n"
            b"    odd_factor * first_step"
        ),
        "after": (
            b"let first_step = (a as u32) * ((dt as u32) * (dt as u32));\n"
            b"    let odd_factor = 2 * (k as u32) + 1;\n"
            b"    (odd_factor * first_step) as u64"
        ),
        "expected_obligation": (
            "odd_step_doubled u32 multiplication overflow "
            "(511 * 255^3 = 8,473,082,625 > 4,294,967,295)"
        ),
    },
}


class _ControlArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EX_USAGE, f"{self.prog}: error: {message}\n")


def _check(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def _strip_antt_comments(text):
    return "\n".join(line.split("--", 1)[0] for line in text.splitlines())


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"Duplicate JSON key: {key}")
        out[key] = value
    return out


def snapshot():
    files = {}
    for name, expected in PINNED.items():
        path = KERNEL / name
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Refusing symlink in {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Pinned input changed: {name}")
        files[name] = data
    for mutant_name, spec in MUTANTS.items():
        count = files["src/lib.rt"].count(spec["before"])
        if count != 1:
            raise ValueError(
                f"Expected exactly 1 match for mutant {mutant_name}, found {count}"
            )
    return files


def _disp_rat(v0, a, t):
    return Fraction(v0) * Fraction(t) + Fraction(1, 2) * Fraction(a) * Fraction(t) * Fraction(t)


def _interval_rat(v0, a, t0, dt):
    return _disp_rat(v0, a, t0 + dt) - _disp_rat(v0, a, t0)


def _step_rat(v0, a, dt, k):
    return _interval_rat(v0, a, k * dt, dt)


def run_python_only():
    """Verify exact Fraction kinematics, anti-cheating invariants, and mutant witnesses."""
    files = snapshot()

    # 1. Zero-axiom and anti-cheating static checks on specs/Lib.antt, proofs/Lib.antt, BUILD.bazel.
    axiom_re = re.compile(r"\b(postulate|axiom)\b")
    for rel in ("specs/Lib.antt", "proofs/Lib.antt"):
        code_only = _strip_antt_comments(files[rel].decode("utf-8"))
        _check(axiom_re.search(code_only) is None, f"Unexpected axiom/postulate in {rel}")
    build_text = files["BUILD.bazel"].decode("utf-8")
    _check("proved = True" in build_text, "BUILD.bazel must set proved = True")
    _check("axioms" not in build_text, "BUILD.bazel must not declare axioms")

    spec_code = _strip_antt_comments(files["specs/Lib.antt"].decode("utf-8"))
    for forbidden in ("2 * k + 1", "2 * k - 1", "2 * n - 1"):
        _check(forbidden not in spec_code, f"Anti-cheating violation in specs/Lib.antt: {forbidden}")

    # 2. Exhaustive small-grid verification of exact rational kinematics & doubled-N bridge.
    grid_checked = 0
    for v0 in range(5):
        for a in range(5):
            for dt in range(1, 5):
                for k in range(5):
                    grid_checked += 1
                    sr = _step_rat(v0, a, dt, k)
                    s2 = (2 * v0 * ((k + 1) * dt) + a * ((k + 1) * dt) ** 2) - (
                        2 * v0 * (k * dt) + a * (k * dt) ** 2
                    )
                    _check(Fraction(2) * sr == Fraction(s2), "Rat/doubled-N mismatch")
                    # Sufficiency from rest
                    if v0 == 0:
                        _check(
                            sr == Fraction(2 * k + 1) * _step_rat(0, a, dt, 0),
                            "Galileo odd-number law failed from rest",
                        )
                    # Exact v0 > 0 gap identity and strict inequality
                    _check(
                        sr + Fraction(2 * k * v0 * dt)
                        == Fraction(2 * k + 1) * _step_rat(v0, a, dt, 0),
                        "Non-zero v0 gap identity failed",
                    )
                    if k > 0:
                        _check(
                            (sr == Fraction(2 * k + 1) * _step_rat(v0, a, dt, 0)) == (v0 == 0),
                            "Rest iff odd-number law failed",
                        )
                    # Discrete integrators
                    v_start = v0 + a * k * dt
                    v_end = v_start + a * dt
                    _check((v_start + v_end) * dt == s2, "Trapezoid exactness failed")
                    _check(2 * v_start * dt + a * dt * dt == s2, "Left-Euler bias identity failed")
                    _check(s2 + a * dt * dt == 2 * v_end * dt, "Right-Euler bias identity failed")

    # 3. Unequal time steps (dt1 != dt2) and piecewise acceleration (a1 != a2) biconditionals.
    unequal_checked = 0
    for a in range(1, 5):
        for dt1 in range(1, 5):
            for dt2 in range(1, 5):
                unequal_checked += 1
                d1 = _interval_rat(0, a, 0, dt1)
                d2 = _interval_rat(0, a, dt1, dt2)
                _check((d2 == Fraction(3) * d1) == (dt1 == dt2), "Equal-dt iff failed")
                _check(
                    Fraction(2) * (d2 - Fraction(3) * d1)
                    == Fraction(a * (dt2 - dt1) * (dt2 + 3 * dt1)),
                    "Unequal-dt gap formula failed",
                )

    piecewise_checked = 0
    for dt in range(1, 5):
        for a1 in range(5):
            for a2 in range(5):
                piecewise_checked += 1
                d1 = _disp_rat(0, a1, dt)
                d2 = _disp_rat(a1 * dt, a2, dt)
                _check((d2 == Fraction(3) * d1) == (a1 == a2), "Constant-acc iff failed")
                _check(
                    Fraction(2) * (d2 - Fraction(3) * d1) == Fraction((a2 - a1) * dt * dt),
                    "Piecewise-acc gap formula failed",
                )
                if a1 > 0:
                    _check(d1 < d2, "Deceleration monotonicity trap failed")

    # 4. Canonical counterexample witnesses matching Featured #22 (galileo-attack).
    pos_ratios = [str(_step_rat(0, 2, 1, k) / _step_rat(0, 2, 1, 0)) for k in range(4)]
    _check(pos_ratios == ["1", "3", "5", "7"], f"Positive ratios mismatch: {pos_ratios}")
    v0_ratios = [str(_step_rat(1, 2, 1, k) / _step_rat(1, 2, 1, 0)) for k in range(4)]
    _check(v0_ratios == ["1", "2", "3", "4"], f"v0>0 ratios mismatch: {v0_ratios}")
    dt_ratio = _interval_rat(0, 2, 1, 2) / _interval_rat(0, 2, 0, 1)
    _check(dt_ratio == Fraction(8), f"Unequal-dt 1:8 witness mismatch: {dt_ratio}")
    drag_d1 = _disp_rat(0, 2, 1)
    drag_d2 = _disp_rat(2, 1, 1)
    _check(drag_d1 == Fraction(1) and drag_d2 == Fraction(5, 2), "Piecewise drag witness mismatch")
    _check(drag_d1 < drag_d2 < Fraction(3) * drag_d1, "Drag monotonicity-trap witness failed")

    # 5. Fixed-width bounds and mutant semantic witness checks.
    max_doubled = 2 * 255 * 255 + 255 * 255 * 255
    max_interval_s1 = 2 * 255 * 510 + 255 * 510 * 510
    max_odd = (2 * 255 + 1) * (255 * 255 * 255)
    max_piecewise = 3 * (255 * 255 * 255)
    max_trap = ((255 + 255 * 255 * 255) + (255 + 255 * 255 * 255 + 255 * 255)) * 255
    _check(max_doubled == 16711425 and max_doubled <= U32_MAX, "doubled_displacement bound")
    _check(max_interval_s1 == 66585600 and max_interval_s1 <= U32_MAX, "interval s1 bound")
    _check(max_odd == 8473082625 and max_odd > U32_MAX and max_odd <= U64_MAX, "odd_step bound")
    _check(max_piecewise == 49744125 and max_piecewise <= U32_MAX, "piecewise_second bound")
    _check(max_trap == 8473212675 and max_trap <= U64_MAX, "trapezoid bound")

    # Verify each of the 5 mutants has a concrete distinguishing counterexample.
    _check((2 * 0 + 2) * (2 * 1 * 1) != (2 * 0 + 1) * (2 * 1 * 1), "wrong_odd_factor witness")
    _check((2 * 1 * 1) != (2 * 1 * 1 + 2 * 1 * 1), "drop_v0_term witness")
    _check((1 > 0 and 1 == 1 and 2 > 0 and 2 == 2) != False, "allow_nonzero_v0 witness")
    _check(2 * 0 * 1 != (0 + 2) * 1, "left_euler_drift witness")
    _check(max_odd > U32_MAX, "u32_overflow_narrow witness")

    summary = {
        "event": "galileo_python_oracle_passed",
        "rattle_pin": UPSTREAM,
        "target": TARGET,
        "grid_checked": grid_checked,
        "unequal_dt_checked": unequal_checked,
        "piecewise_acc_checked": piecewise_checked,
        "mutants": sorted(MUTANTS),
        "max_bounds": {
            "doubled_displacement": max_doubled,
            "interval_s1": max_interval_s1,
            "odd_step_doubled": max_odd,
            "piecewise_second_step_doubled": max_piecewise,
            "trapezoid_step_doubled": max_trap,
        },
        "witnesses": {
            "positive_ratios": pos_ratios,
            "nonzero_v0_ratios": v0_ratios,
            "unequal_dt_1_2_ratio": str(dt_ratio),
            "piecewise_drag_ratio": str(drag_d2 / drag_d1),
        },
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_galileo_ctrl_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_galileo.py", str(root)],
                cwd=stage,
                stdout=receipt,
                stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {
            k: hashlib.sha256(v).hexdigest() for k, v in files.items() if k != "verify_galileo.py"
        },
        "logs_sha256": {p.name: digest(p) for p in (stdout, stderr)},
    }


def matches_receipt(path, run):
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_pairs)
    except (OSError, ValueError):
        return False
    return (
        isinstance(receipt, dict)
        and receipt.get("event") == "local_library_build_passed"
        and receipt.get("target") == TARGET
        and receipt.get("rattle") == UPSTREAM
        and isinstance(receipt.get("bazel"), str)
        and bool(receipt["bazel"].strip())
        and receipt.get("compiler_sha256") == run["compiler_sha256"]
        and receipt.get("inputs_sha256") == run["inputs_sha256"]
    )


def experiment(root, out, report, selected_mutants):
    files = snapshot()
    positive = report["positive"] = build(root, out, "positive", files)
    if (
        positive["exit_code"] != 0
        or not positive["unchanged"]
        or not matches_receipt(out / "positive.stdout", positive)
    ):
        return "baseline_inconclusive"

    results = report["mutants"] = {}
    for name in selected_mutants:
        spec = MUTANTS[name]
        mutated = dict(files)
        mutated["src/lib.rt"] = files["src/lib.rt"].replace(spec["before"], spec["after"])
        (out / f"{name}.rt").write_bytes(mutated["src/lib.rt"])
        run = build(root, out, name, mutated)
        run["expected_obligation"] = spec["expected_obligation"]
        results[name] = run
        if not run["unchanged"] or run["compiler_sha256"] != positive["compiler_sha256"]:
            return "inputs_or_compiler_changed"
        if run["exit_code"] == 0:
            return f"unexpected_mutant_success:{name}"

    return "review_required" if report["full_suite"] else "review_required_subset"


def main(argv=None):
    parser = _ControlArgumentParser(description=__doc__)
    parser.add_argument(
        "checkout",
        nargs="?",
        type=Path,
        help="Bootstrapped anthropics/rattle repository root",
    )
    parser.add_argument("--output", type=Path, help="New evidence directory outside Rattle")
    parser.add_argument(
        "--mutants",
        type=str,
        help=f"Comma-separated subset of mutants ({', '.join(MUTANTS)})",
    )
    parser.add_argument(
        "--python-only",
        action="store_true",
        help="Run offline exact Fraction oracle and static checks without Rattle",
    )
    args = parser.parse_args(argv)

    if args.python_only:
        if args.checkout is not None or args.output is not None or args.mutants is not None:
            parser.error("--python-only cannot be combined with checkout, --output, or --mutants")
        return run_python_only()

    if args.checkout is None:
        parser.error("checkout is required unless --python-only is specified")

    all_mutants = list(MUTANTS)
    if args.mutants is None:
        selected = list(all_mutants)
    else:
        raw = [part.strip() for part in args.mutants.split(",") if part.strip()]
        if not raw:
            parser.error("--mutants must list at least one mutant name")
        unknown = [m for m in raw if m not in MUTANTS]
        if unknown:
            parser.error(f"Unknown mutant(s): {', '.join(unknown)}")
        seen = set()
        selected = []
        for m in raw:
            if m not in seen:
                seen.add(m)
                selected.append(m)

    root = args.checkout.resolve(strict=True)
    out = (args.output or KERNEL.parent / ".runs").resolve()
    if out.is_relative_to(root):
        parser.error("Keep evidence outside the Rattle checkout")
    if args.output:
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
    else:
        out.mkdir(mode=0o700, exist_ok=True)
        out = Path(mkdtemp(prefix="galileo-negative-", dir=out))

    sanitized_cmd = ["python3", "kernel/galileo/negative_control_galileo.py", "$RATTLE_ROOT"]
    if args.output is not None:
        sanitized_cmd.extend(["--output", "$OUT_DIR"])
    if args.mutants is not None:
        sanitized_cmd.extend(["--mutants", ",".join(selected)])

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_galileo.py"],
        "runner_sha256": digest(Path(__file__)),
        "all_mutants": all_mutants,
        "mutants_requested": selected,
        "full_suite": selected == all_mutants,
        "command": sanitized_cmd,
        "reference_examples": {
            "positive_from_rest": {"v0": 0, "a": 2, "dt": 1, "ratios": ["1", "3", "5", "7"]},
            "nonzero_v0": {"v0": 1, "a": 2, "dt": 1, "ratios": ["1", "2", "3", "4"]},
            "unequal_dt": {"v0": 0, "a": 2, "dt1": 1, "dt2": 2, "ratio": "8"},
            "piecewise_drag": {"v0": 0, "a1": 2, "a2": 1, "dt": 1, "ratio": "5/2"},
            "u32_overflow": {"a": 255, "dt": 255, "k": 255, "exact": 8473082625, "u32_max": U32_MAX},
        },
    }
    try:
        report["status"] = experiment(root, out, report, selected)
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
