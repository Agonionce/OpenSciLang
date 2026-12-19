"""Paired negative controls and exact Fraction oracle for the Snell-Descartes kernel.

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
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

PACKAGE = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
TARGET = "openscilang_snell"

PINNED = {
    "BUILD.bazel": "578f83753ecdbe533e2d8c8e25b45579c4fba2850d8d6c3fe5d6c17afe3dae78",
    "src/lib.rt": "a94b1cfc4a7cc27bc5098d1052b99f2bb422111be41c829b5c61480c8ad41d2e",
    "specs/Lib.antt": "59b546d41b64ffe0f0aa3347016194a1fa1e693288a38a41d3d70b730f867614",
    "proofs/Lib.antt": "8047d194c4cd27920c3f345a85a731a8900a05117a1816c6d4e5c61d49a9a4f6",
    "verify_snell.py": "9afc3c9df1586b7b557373de5d416f22dc1d904d2c4ac93e4bf9ef5306e82a7f",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_snell.py bit-for-bit identical.
MUTANTS = {
    "relax_tir_bound": {
        "before": b"optical_moment(n1, h1) <= optical_moment(n2, radius)",
        "after": b"optical_moment(n1, h1) <= optical_moment(n2, radius) + 1",
        "expected_obligation": (
            "snell_transmits return goals (falsely accepts TIR inputs with "
            "n1*h1 = n2*radius + 1, e.g. (3, 2, 67, 100) and (2, 1, 1, 1))"
        ),
        "witness": [3, 2, 67, 100],
    },
    "allow_zero_n2": {
        "before": (
            b"ensures cleared { (result \xe2\x89\xa1 true) \xe2\x86\x94 specs.SnellTransmitsNat n1 n2 h1 radius }\n"
            b"{\n"
            b"    if n1 == 0 || n2 == 0 || radius == 0 || h1 > radius {"
        ),
        "after": (
            b"ensures cleared { (result \xe2\x89\xa1 true) \xe2\x86\x94 specs.SnellTransmitsNat n1 n2 h1 radius }\n"
            b"{\n"
            b"    if n1 == 0 || radius == 0 || h1 > radius {"
        ),
        "expected_obligation": (
            "snell_transmits return goals (falsely accepts zero medium-2 index "
            "at normal incidence, e.g. (1, 0, 0, 1))"
        ),
        "witness": [1, 0, 0, 1],
    },
    "swap_indices": {
        "before": b"optical_moment(n1, h1) <= optical_moment(n2, radius)",
        "after": b"optical_moment(n2, h1) <= optical_moment(n1, radius)",
        "expected_obligation": (
            "snell_transmits return goals (swaps n1/n2: falsely transmits glass->air "
            "TIR (3, 2, 71, 100) and rejects valid air->water (3, 4, 87, 100))"
        ),
        "witness": [3, 2, 71, 100],
    },
    "truncate_int_div": {
        "before": b"Some((optical_moment(n1, h1), n2 as u16))",
        "after": b"Some((optical_moment(n1, h1) / (n2 as u16), 1u16))",
        "expected_obligation": (
            "snell_refract_exact return goal ExactRefractedPair (truncates non-integer "
            "half-chords, e.g. (3, 4, 87, 100) gives 65/1 != 261/4)"
        ),
        "witness": [3, 4, 87, 100],
    },
    "narrow_u8_mul": {
        "before": b"(n as u16) * (h as u16)",
        "after": b"(n * h) as u16",
        "expected_obligation": (
            "optical_moment overflow_mul obligation ((n * h) < 2^8 fails at e.g. (16, 16))"
        ),
        "witness": [16, 16],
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
            raise ValueError(f"Snell kernel input changed from pinned digest: {name}")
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

def exact_snell_spec(n1, n2, h1, radius):
    """Evaluate Descartes's half-chord refraction model exactly in Q."""
    valid = (n1 > 0) and (n2 > 0) and (radius > 0) and (h1 <= radius)
    if not valid:
        return {
            "valid": False,
            "transmits": False,
            "tir": False,
            "h2": None,
            "sin1": None,
            "sin2": None,
        }
    sin1 = Fraction(h1, radius)
    sin2 = Fraction(n1, n2) * sin1
    h2 = Fraction(n1 * h1, n2)
    transmits = sin2 <= 1
    tir = sin2 > 1
    return {
        "valid": True,
        "transmits": transmits,
        "tir": tir,
        "h2": h2 if transmits else None,
        "sin1": sin1,
        "sin2": sin2,
    }


def impl_optical_moment(n, h):
    prod = n * h
    check(0 <= prod <= 65535, f"u16 overflow for {(n, h)}")
    return prod


def impl_snell_transmits(n1, n2, h1, radius):
    if n1 == 0 or n2 == 0 or radius == 0 or h1 > radius:
        return False
    return impl_optical_moment(n1, h1) <= impl_optical_moment(n2, radius)


def impl_snell_is_tir(n1, n2, h1, radius):
    if n1 == 0 or n2 == 0 or radius == 0 or h1 > radius:
        return False
    return impl_optical_moment(n1, h1) > impl_optical_moment(n2, radius)


def impl_snell_refract_exact(n1, n2, h1, radius):
    if impl_snell_transmits(n1, n2, h1, radius):
        return (impl_optical_moment(n1, h1), n2)
    return None


def _eval_mutant_py(name, n1, n2, h1, radius):
    if name == "relax_tir_bound":
        if n1 == 0 or n2 == 0 or radius == 0 or h1 > radius:
            return False, None
        tx = (n1 * h1) <= (n2 * radius + 1)
        return tx, ((n1 * h1, n2) if tx else None)
    if name == "allow_zero_n2":
        if n1 == 0 or radius == 0 or h1 > radius:
            return False, None
        tx = (n1 * h1) <= (n2 * radius)
        return tx, ((n1 * h1, n2) if tx else None)
    if name == "swap_indices":
        if n1 == 0 or n2 == 0 or radius == 0 or h1 > radius:
            return False, None
        tx = (n2 * h1) <= (n1 * radius)
        return tx, ((n1 * h1, n2) if tx else None)
    if name == "truncate_int_div":
        tx = impl_snell_transmits(n1, n2, h1, radius)
        if not tx:
            return False, None
        return True, ((n1 * h1) // n2, 1)
    if name == "narrow_u8_mul":
        # Models unchecked wrapping u8 multiplication inside optical_moment.
        if n1 == 0 or n2 == 0 or radius == 0 or h1 > radius:
            return False, None
        tx = ((n1 * h1) % 256) <= ((n2 * radius) % 256)
        return tx, (((n1 * h1) % 256, n2) if tx else None)
    raise ValueError(f"Unknown mutant: {name}")


def reference_audit():
    """Verify exact Q specs, implementation mirrors, primary witnesses, and mutants."""
    # 1. Exhaustive u8 x u8 moment overflow check (65,536 pairs).
    max_u8_moment = 0
    u8_mul_overflow_pairs = 0
    for n in range(256):
        for h in range(256):
            prod = impl_optical_moment(n, h)
            check(prod == n * h, f"moment mismatch at {(n, h)}")
            if prod > max_u8_moment:
                max_u8_moment = prod
            if prod >= 256:
                u8_mul_overflow_pairs += 1
    check(max_u8_moment == 65025, f"unexpected max moment {max_u8_moment}")
    check(u8_mul_overflow_pairs == 63568, f"unexpected u8 overflow count {u8_mul_overflow_pairs}")

    # 2. Exhaustive 4D cube [0..16]^4 (83,521 quadruples) checking every invariant.
    cube_max = 16
    cube_total = cube_valid = cube_transmits = cube_tir = cube_critical = 0
    cube_nonint_h2 = cube_exact_int_rev = 0
    mutant_cube = {
        name: {"mismatches": 0, "first_mismatch": None}
        for name in MUTANTS
    }

    for n1 in range(cube_max + 1):
        for n2 in range(cube_max + 1):
            for radius in range(cube_max + 1):
                for h1 in range(cube_max + 1):
                    cube_total += 1
                    spec = exact_snell_spec(n1, n2, h1, radius)
                    tx = impl_snell_transmits(n1, n2, h1, radius)
                    tir = impl_snell_is_tir(n1, n2, h1, radius)
                    out = impl_snell_refract_exact(n1, n2, h1, radius)

                    check(tx == spec["transmits"], f"transmits mismatch at {(n1, n2, h1, radius)}")
                    check(tir == spec["tir"], f"tir mismatch at {(n1, n2, h1, radius)}")
                    check(not (tx and tir), f"transmits and tir both true at {(n1, n2, h1, radius)}")
                    if spec["valid"]:
                        cube_valid += 1
                        check(tx != tir, f"dichotomy violated at {(n1, n2, h1, radius)}")
                        if n1 <= n2:
                            check(tx, f"rarer-to-denser failed to transmit at {(n1, n2, h1, radius)}")
                        if tir:
                            cube_tir += 1
                            check(n2 < n1, f"TIR without n2 < n1 at {(n1, n2, h1, radius)}")
                        if tx:
                            cube_transmits += 1
                            check(out is not None, f"missing Some output at {(n1, n2, h1, radius)}")
                            num, den = out
                            check(den > 0, f"zero denominator at {(n1, n2, h1, radius)}")
                            h2q = Fraction(num, den)
                            check(h2q == spec["h2"], f"h2 value mismatch at {(n1, n2, h1, radius)}")
                            check(Fraction(n1) * h1 == Fraction(n2) * h2q,
                                  f"Descartes relation violated at {(n1, n2, h1, radius)}")
                            check(0 <= h2q <= radius, f"h2 out of [0, R] at {(n1, n2, h1, radius)}")
                            # Exact rational round-trip reversibility.
                            check((Fraction(n2) * h2q) / n1 == h1,
                                  f"reversibility failed at {(n1, n2, h1, radius)}")
                            if h2q.denominator != 1:
                                cube_nonint_h2 += 1
                            else:
                                h2_int = h2q.numerator
                                check(impl_snell_transmits(n2, n1, h2_int, radius),
                                      f"integer reversibility failed at {(n1, n2, h1, radius)}")
                                cube_exact_int_rev += 1
                            if h2q == radius:
                                cube_critical += 1
                                check(n1 * h1 == n2 * radius,
                                      f"grazing iff critical failed at {(n1, n2, h1, radius)}")
                                if h1 + 1 <= radius:
                                    check(impl_snell_is_tir(n1, n2, h1 + 1, radius),
                                          f"sharp +1 TIR transition failed at {(n1, n2, h1, radius)}")
                    else:
                        check((not tx) and (not tir) and (out is None),
                              f"invalid input accepted at {(n1, n2, h1, radius)}")

                    # Evaluate all semantic mutants on this quadruple.
                    for name in MUTANTS:
                        m_tx, m_out = _eval_mutant_py(name, n1, n2, h1, radius)
                        ok = (m_tx == tx)
                        if ok and tx:
                            check(m_out is not None, f"internal mutant check error {name}")
                            m_num, m_den = m_out
                            ok = (m_den > 0) and (Fraction(m_num, m_den) == spec["h2"])
                        if not ok:
                            st = mutant_cube[name]
                            st["mismatches"] += 1
                            if st["first_mismatch"] is None:
                                st["first_mismatch"] = [n1, n2, h1, radius]

    # 3. Primary-history Descartes & sine-lines-domain.json benchmark cases.
    # Air -> water (3:4, R=100): all 101 values h1=0..100 transmit; h1=87 -> 261/4.
    air_water_tx = sum(1 for h in range(101) if impl_snell_transmits(3, 4, h, 100))
    check(air_water_tx == 101, f"expected 101 air->water transmissions, got {air_water_tx}")
    check(impl_snell_refract_exact(3, 4, 87, 100) == (261, 4), "air->water h1=87 mismatch")
    check(Fraction(261, 4) != Fraction(65, 1) and 4 * 65 == 260 != 261, "truncation check failed")

    # Glass -> air (3:2, R=100): h1=0..66 transmit (67), h1=67..100 TIR (34); h1=71 (~45 deg) TIR.
    glass_air_tx = [h for h in range(101) if impl_snell_transmits(3, 2, h, 100)]
    glass_air_tir = [h for h in range(101) if impl_snell_is_tir(3, 2, h, 100)]
    check(len(glass_air_tx) == 67 and glass_air_tx[-1] == 66, "glass->air transmission range mismatch")
    check(len(glass_air_tir) == 34 and glass_air_tir[0] == 67, "glass->air TIR range mismatch")
    check(impl_snell_is_tir(3, 2, 71, 100) and impl_snell_refract_exact(3, 2, 71, 100) is None,
          "glass->air h1=71 TIR mismatch")

    # Critical grazing witnesses:
    # (1) (13, 11, 11, 13) from sine-lines-domain.json (note: sin(asin(...)) rounding
    #     is libm-dependent, e.g. 1.0000000000000002 on some libms vs 0.9999999999999999
    #     on others, recorded honestly without asserting a single libm's rounding).
    crit_13_11 = impl_snell_refract_exact(13, 11, 11, 13)
    check(crit_13_11 == (143, 11) and Fraction(*crit_13_11) == 13,
          "critical grazing (13,11,11,13) mismatch")
    check(impl_snell_is_tir(13, 11, 12, 13), "above-critical (13,11,12,13) must be TIR")
    libm_13_11_val = 0.13 * math.sin(math.asin(0.11 / 0.13)) / 0.11
    libm_13_11_err = False
    try:
        math.asin(libm_13_11_val)
    except ValueError:
        libm_13_11_err = True

    # (2) Platform-independent IEEE-754 binary64 arithmetic witness (25, 7, 7, 25):
    #     25.0 * (7.0 / 25.0) / 7.0 uses only correctly rounded IEEE-754 * and /,
    #     always giving 1.0000000000000002 > 1.0 and math.asin ValueError on every
    #     IEEE-754 host, while exact Q gives h2 = 175/7 = 25 = R (valid grazing).
    crit_25_7 = impl_snell_refract_exact(25, 7, 7, 25)
    check(crit_25_7 == (175, 7) and Fraction(*crit_25_7) == 25,
          "critical grazing (25,7,7,25) mismatch")
    check(impl_snell_is_tir(25, 7, 8, 25), "above-critical (25,7,8,25) must be TIR")
    ieee_25_7_val = (25.0 * (7.0 / 25.0)) / 7.0
    ieee_25_7_err = False
    try:
        math.asin(ieee_25_7_val)
    except ValueError:
        ieee_25_7_err = True
    check(ieee_25_7_val > 1.0 and ieee_25_7_err,
          f"expected IEEE-754 binary64 asin domain error at (25, 7), got {ieee_25_7_val!r}")

    # Verify every mutant has a concrete counterexample (including on its declared witness).
    for name, spec_m in MUTANTS.items():
        if name == "narrow_u8_mul":
            n, h = spec_m["witness"]
            check(n * h >= 256, f"narrow_u8_mul witness does not overflow u8: {(n, h)}")
            # Also verify narrow_u8_mul mismatches on the cube (16*16=256 wraps to 0).
            check(mutant_cube[name]["mismatches"] > 0, "narrow_u8_mul had zero cube mismatches")
        else:
            w = spec_m["witness"]
            ref_spec = exact_snell_spec(*w)
            m_tx, m_out = _eval_mutant_py(name, *w)
            mismatch = (m_tx != ref_spec["transmits"]) or (
                m_tx and (m_out[1] == 0 or Fraction(*m_out) != ref_spec["h2"])
            )
            check(mismatch, f"mutant {name} did not diverge on its declared witness {w}")
            check(mutant_cube[name]["mismatches"] > 0, f"mutant {name} had zero cube mismatches")

    return {
        "scope": (
            "Exhaustive Python Fraction oracle on [0..16]^4 (83,521 quadruples) + "
            "all 65,536 u8 x u8 optical moments + Descartes R=100 and (13,11) witnesses. "
            "Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "u8_moment_pairs": 65536,
        "max_u8_moment": max_u8_moment,
        "u8_mul_overflow_pairs": u8_mul_overflow_pairs,
        "cube_bound": cube_max,
        "cube_quadruples": cube_total,
        "cube_valid": cube_valid,
        "cube_transmits": cube_transmits,
        "cube_tir": cube_tir,
        "cube_critical_grazing": cube_critical,
        "cube_noninteger_h2": cube_nonint_h2,
        "cube_integer_reversible": cube_exact_int_rev,
        "air_water_3_4_R100_transmits": air_water_tx,
        "glass_air_3_2_R100_transmits": len(glass_air_tx),
        "glass_air_3_2_R100_tir": len(glass_air_tir),
        "libm_critical_13_11_value": libm_13_11_val,
        "libm_critical_13_11_domain_error": libm_13_11_err,
        "ieee754_critical_25_7_value": ieee_25_7_val,
        "ieee754_critical_25_7_domain_error": ieee_25_7_err,
        "mutants_on_cube": mutant_cube,
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_snell_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_snell.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_snell.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_snell.py"},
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
            and receipt.get("event") == "local_snell_library_build_passed"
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
        out = Path(mkdtemp(prefix="snell-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_snell.py"],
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
