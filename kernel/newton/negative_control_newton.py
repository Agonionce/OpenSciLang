"""Collect paired Newton parallelogram Rattle builds for review, or run offline checks."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

KERNEL = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_newton"
EX_USAGE = 64
I16_MIN = -(1 << 15)
I16_MAX = (1 << 15) - 1
I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
I64_MAX = (1 << 63) - 1

PINNED = {
    "BUILD.bazel": "2a69b779da1cc6a104bdf7cbd00f00f770ebd34b0fe7e0646a99325535c5f6b4",
    "src/lib.rt": "2760a22251487f0e8768df6e70ca7c7199c0f38ffed80faf803d3e1db5294731",
    "specs/Lib.antt": "6945c5c516d882129f3d534f9d04ecfaddcc24bccdd8050f2d553fabc7105511",
    "proofs/Lib.antt": "c12b340ff1d4c374faef90dccda8238acdb8dd1860c4298e3ff9467165d77d37",
    "verify_newton.py": "aee2d3313df9d5655e655a652189f11eb4943b49682d441695fa33dc1a538c15",
}

MUTANTS = {
    "drop_y_component": {
        "before": b"x64 * x64 + y64 * y64",
        "after": b"x64 * x64",
        "expected_obligation": "norm_sq postcondition (dropping y^2 projection bug)",
    },
    "drop_cross_term": {
        "before": b"norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)",
        "after": b"norm_sq(vx, vy) + norm_sq(wx, wy)",
        "expected_obligation": "resultant_norm_sq postcondition (unconditional Pythagoras drops 2*v.w)",
    },
    "wrong_dot_sign": {
        "before": b"norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)",
        "after": b"norm_sq(vx, vy) + norm_sq(wx, wy) - 2 * dot_product(vx, vy, wx, wy)",
        "expected_obligation": "resultant_norm_sq postcondition (computes |v - w|^2 instead of |v + w|^2)",
    },
    "scalar_sum_conflation": {
        "before": b"norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)",
        "after": (
            b"norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * ((vx as i64) * (wy as i64) + (vy as i64) * (wx as i64))"
        ),
        "expected_obligation": (
            "resultant_norm_sq postcondition (cross-axis scalar product yields 49 = (3+4)^2 != 25 on (3,0)+(0,4))"
        ),
    },
    "i32_overflow_narrow": {
        "before": (
            b"let x64 = x as i64;\n"
            b"    let y64 = y as i64;\n"
            b"    x64 * x64 + y64 * y64"
        ),
        "after": (
            b"let x32 = x as i32;\n"
            b"    let y32 = y as i32;\n"
            b"    (x32 * x32 + y32 * y32) as i64"
        ),
        "expected_obligation": (
            "norm_sq i32 addition overflow ((-32768)^2 + (-32768)^2 = 2,147,483,648 = i32::MAX + 1)"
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


def run_python_only():
    """Verify exact 2D signed vector geometry, anti-cheating invariants, and mutant witnesses."""
    files = snapshot()

    # 1. Zero-axiom and anti-cheating checks.
    axiom_re = re.compile(r"\b(postulate|axiom)\b")
    for rel in ("specs/Lib.antt", "proofs/Lib.antt"):
        code_only = _strip_antt_comments(files[rel].decode("utf-8"))
        _check(axiom_re.search(code_only) is None, f"Unexpected axiom/postulate in {rel}")
    build_text = files["BUILD.bazel"].decode("utf-8")
    _check("proved = True" in build_text, "BUILD.bazel must set proved = True")
    _check("axioms" not in build_text, "BUILD.bazel must not declare axioms")

    spec_code = _strip_antt_comments(files["specs/Lib.antt"].decode("utf-8"))
    _check("pos 2 *ℤ dot" not in spec_code, "Anti-cheating violation in specs/Lib.antt")

    # 2. Exhaustive signed 2D grid check of all geometric identities.
    grid_checked = 0
    for vx in range(-3, 4):
        for vy in range(-3, 4):
            for wx in range(-3, 4):
                for wy in range(-3, 4):
                    grid_checked += 1
                    rx, ry = vx + wx, vy + wy
                    dx, dy = vx - wx, vy - wy
                    nv = vx * vx + vy * vy
                    nw = wx * wx + wy * wy
                    nr = rx * rx + ry * ry
                    nd = dx * dx + dy * dy
                    dt = vx * wx + vy * wy
                    cr = vx * wy - vy * wx
                    _check(nr == nv + nw + 2 * dt, "Law of cosines identity failed")
                    _check(nr + nd == 2 * (nv + nw), "Parallelogram law failed")
                    _check(nv * nw == dt * dt + cr * cr, "Lagrange identity failed")
                    _check((nr == nv + nw) == (dt == 0), "Pythagoras iff orthogonal failed")
                    _check(dt * dt <= nv * nw, "Cauchy-Schwarz inequality failed")
                    if cr != 0:
                        _check(dt * dt < nv * nw, "Strict non-collinear Cauchy-Schwarz failed")

    # 3. Initial-rest drift biconditional (formalizing initial-rest.json).
    drift_checked = 0
    for u in range(-2, 3):
        for a in range(-2, 3):
            for b in range(-2, 3):
                for t in (-2, -1, 1, 2):
                    drift_checked += 1
                    s_a = t * (u + a)
                    s_b = t * (u + b)
                    j = t * (u + a + b)
                    _check(s_a + s_b == j + t * u, "Initial drift gap failed")
                    _check((s_a + s_b == j) == (u == 0), "Initial rest iff failed")

    # 4. Canonical witnesses & exact signed bounds.
    w_orth = (3 + 0) ** 2 + (0 + 4) ** 2
    _check(w_orth == 25 and w_orth < (3 + 4) ** 2, "3-4-5 witness failed")
    w_oblique = (3 + 2) ** 2 + (0 + 2) ** 2
    _check(w_oblique == 29 and w_oblique != (3 * 3 + 0) + (2 * 2 + 2 * 2), "Oblique witness failed")
    w_opp = (3 + (-3)) ** 2 + (0 + 0) ** 2
    _check(w_opp == 0 and w_opp < (3 + 3) ** 2, "Opposing witness failed")

    max_norm_sq = I16_MIN * I16_MIN + I16_MIN * I16_MIN
    max_resultant_norm_sq = (2 * I16_MIN) ** 2 + (2 * I16_MIN) ** 2
    _check(max_norm_sq == 2147483648 and max_norm_sq == I32_MAX + 1, "i32 norm_sq boundary")
    _check(
        max_resultant_norm_sq == 8589934592 and max_resultant_norm_sq <= I64_MAX,
        "i64 resultant_norm_sq bound",
    )

    # 5. Concrete distinguishing counterexample for each of the 5 mutants.
    _check(3 * 3 != 3 * 3 + 4 * 4, "drop_y_component witness")
    _check((3 * 3 + 2 * 2 + 2 * 2) != w_oblique, "drop_cross_term witness")
    _check((3 * 3 + 2 * 2 + 2 * 2 - 2 * 6) != w_oblique, "wrong_dot_sign witness")
    _check(
        (3 * 3 + 0 * 0) + (0 * 0 + 4 * 4) + 2 * (3 * 4 + 0 * 0) == 49 and 49 != w_orth,
        "scalar_sum_conflation witness",
    )
    _check(max_norm_sq > I32_MAX, "i32_overflow_narrow witness")

    summary = {
        "event": "newton_python_oracle_passed",
        "rattle_pin": UPSTREAM,
        "target": TARGET,
        "grid_checked": grid_checked,
        "drift_checked": drift_checked,
        "mutants": sorted(MUTANTS),
        "max_bounds": {
            "norm_sq_i16": max_norm_sq,
            "i32_max": I32_MAX,
            "resultant_norm_sq_i16": max_resultant_norm_sq,
        },
        "witnesses": {
            "orthogonal_3_4_5": {"resultant_norm_sq": w_orth, "scalar_sum_sq": 49},
            "oblique_3_0_and_2_2": {"resultant_norm_sq": w_oblique, "sum_norm_sq": 17},
            "opposing_3_0_and_neg3_0": {"resultant_norm_sq": w_opp, "scalar_sum_sq": 36},
        },
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_newton_ctrl_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_newton.py", str(root)],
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
            k: hashlib.sha256(v).hexdigest() for k, v in files.items() if k != "verify_newton.py"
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
        help="Run offline exact integer oracle and static checks without Rattle",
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
        out = Path(mkdtemp(prefix="newton-negative-", dir=out))

    sanitized_cmd = ["python3", "kernel/newton/negative_control_newton.py", "$RATTLE_ROOT"]
    if args.output is not None:
        sanitized_cmd.extend(["--output", "$OUT_DIR"])
    if args.mutants is not None:
        sanitized_cmd.extend(["--mutants", ",".join(selected)])

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_newton.py"],
        "runner_sha256": digest(Path(__file__)),
        "all_mutants": all_mutants,
        "mutants_requested": selected,
        "full_suite": selected == all_mutants,
        "command": sanitized_cmd,
        "reference_examples": {
            "orthogonal_3_4_5": {"v": [3, 0], "w": [0, 4], "resultant_norm_sq": 25, "scalar_sum_sq": 49},
            "oblique_3_0_and_2_2": {"v": [3, 0], "w": [2, 2], "resultant_norm_sq": 29, "sum_norm_sq": 17},
            "opposing_3_0_and_neg3_0": {"v": [3, 0], "w": [-3, 0], "resultant_norm_sq": 0, "scalar_sum_sq": 36},
            "i32_overflow": {"x": -32768, "y": -32768, "exact_norm_sq": 2147483648, "i32_max": I32_MAX},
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
