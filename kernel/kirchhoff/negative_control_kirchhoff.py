"""Paired negative controls and exact Fraction oracle for Kirchhoff's Circuit Laws kernel.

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
TARGET = "openscilang_kirchhoff"

I16_MIN = -(1 << 15)
I16_MAX = (1 << 15) - 1
U16_MAX = (1 << 16) - 1
I32_MIN = -(1 << 31)
I32_MAX = (1 << 31) - 1
U32_MAX = (1 << 32) - 1
I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1

PINNED = {
    "BUILD.bazel": "571ba781a41134b11ed06a854bef10a6b61ed72eeb1695041a4570330038e84a",
    "src/lib.rt": "a55fa5bbed9c4341e763dfd1322c1af5b7467de464cc590aa82237cfb39bb40d",
    "specs/Lib.antt": "6d0a492fc3dc99d27e3c77e2628685823e4c522f92d6ecb7c3c31cce6a3efd31",
    "proofs/Lib.antt": "3cb6c571cfd7c8065f4b7edc82a18c39a3afca092a46d8fc1343c4aa2717c2ed",
    "verify_kirchhoff.py": "e2194598086e5b9af164352fc2c159c9fe54e04a64428119964f1e2faf258b01",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_kirchhoff.py bit-for-bit identical.
MUTANTS = {
    "drop_kcl_branch": {
        "before": b"    let node_c = (i1 as i32) + (i2 as i32) - (i5 as i32);",
        "after": b"    let node_c = (i1 as i32) + (i2 as i32);",
        "expected_obligation": (
            "bridge_kcl_balanced return goal BridgeKclHolds (omits galvanometer branch -i5 "
            "at Node C, breaking unbalanced KCL on w2=21 (331,198,-195,133,-136,3) and "
            "falsely accepting non-conserving (10,6,-6,4,-4,1))"
        ),
        "witness": [331, 198, -195, 133, -136, 3],
    },
    "wrong_kvl_galv_sign": {
        "before": (
            b"    (i2 as i64) * (w2 as i64) + (i5 as i64) * (w5 as i64) - (i4 as i64) * (w4 as i64)"
        ),
        "after": (
            b"    (i2 as i64) * (w2 as i64) - (i5 as i64) * (w5 as i64) - (i4 as i64) * (w4 as i64)"
        ),
        "expected_obligation": (
            "kvl_bridge_loop2_residual return goal kvl_loop2_res (flips +i5*w5 to -i5*w5 "
            "in Loop 2 B->C->D->B: passes silently at balance i5=0, fails on w2=21 with "
            "false residual -30/3203 V, scaled witness (-195,-136,3,21,30,5) -> -30 != 0)"
        ),
        "witness": [-195, -136, 3, 21, 30, 5],
    },
    "allow_zero_resistor": {
        "before": (
            b"    if w1 == 0 || w2 == 0 || w3 == 0 || w4 == 0 {\n"
            b"        false\n"
            b"    } else {\n"
            b"        (w1 as u32) * (w4 as u32) == (w2 as u32) * (w3 as u32)\n"
            b"    }"
        ),
        "after": (
            b"    (w1 as u32) * (w4 as u32) == (w2 as u32) * (w3 as u32)"
        ),
        "expected_obligation": (
            "wheatstone_balanced return goals BridgeBalancedRat and BridgeBalancedNat "
            "(vacuously accepts zero-resistor tuple (0, 20, 0, 30) where 0*30 == 20*0)"
        ),
        "witness": [0, 20, 0, 30],
    },
    "wrong_bridge_cross_product": {
        "before": b"        (w1 as u32) * (w4 as u32) == (w2 as u32) * (w3 as u32)",
        "after": b"        (w1 as u32) * (w3 as u32) == (w2 as u32) * (w4 as u32)",
        "expected_obligation": (
            "wheatstone_balanced return goals BridgeBalancedRat and BridgeBalancedNat "
            "(checks adjacent product w1*w3 == w2*w4 instead of cross-product w1*w4 == w2*w3, "
            "rejecting Kirchhoff balanced bridge (10,20,15,30) and accepting unbalanced (10,15,30,20))"
        ),
        "witness": [10, 20, 15, 30],
    },
    "narrow_kvl_overflow": {
        "before": (
            b"    (i1 as i64) * (w1 as i64) + (i5 as i64) * (w5 as i64) - (i3 as i64) * (w3 as i64)"
        ),
        "after": (
            b"    ((i1 as i32) * (w1 as i32) + (i5 as i32) * (w5 as i32) - (i3 as i32) * (w3 as i32)) as i64"
        ),
        "expected_obligation": (
            "kvl_bridge_loop1_residual signed i32 overflow goal (individual products fit i32, "
            "but 3-term sum reaches 6,442,352,640 > i32::MAX; witness (30000,0,30000,50000,1,50000) "
            "-> 3,000,000,000 > 2,147,483,647)"
        ),
        "witness": [30000, 0, 30000, 50000, 1, 50000],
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


def solve_kirchhoff_bridge(w1, w2, w3, w4, w5, emf=Fraction(2), rb=Fraction(1)):
    """Exact Gaussian-elimination nodal solver matching Kirchhoff (1845, Taf. V Fig. 4).

    Branches: 1: A->C, 2: B->C, 3: A->D, 4: B->D, 5: C->D; battery B->A with EMF and rb.
    Ground reference: V_B = 0.
    """
    edges = {
        1: ("A", "C"), 2: ("B", "C"), 3: ("A", "D"), 4: ("B", "D"), 5: ("C", "D"),
    }
    w = {1: Fraction(w1), 2: Fraction(w2), 3: Fraction(w3), 4: Fraction(w4), 5: Fraction(w5)}
    g = {k: Fraction(1) / v for k, v in w.items()}
    nodes = ["A", "C", "D"]
    mat = [[Fraction(0)] * 3 for _ in nodes]
    rhs = [Fraction(0)] * 3
    for k, (p, q) in edges.items():
        for x, y in ((p, q), (q, p)):
            if x in nodes:
                i = nodes.index(x)
                mat[i][i] += g[k]
                if y in nodes:
                    mat[i][nodes.index(y)] -= g[k]
    mat[0][0] += Fraction(1) / rb
    rhs[0] += emf / rb
    for c in range(3):
        piv = mat[c][c]
        check(piv != 0, "Singular bridge conductance matrix")
        for r in range(3):
            if r != c:
                fac = mat[r][c] / piv
                mat[r] = [a - fac * b for a, b in zip(mat[r], mat[c])]
                rhs[r] -= fac * rhs[c]
    pot = {name: rhs[i] / mat[i][i] for i, name in enumerate(nodes)}
    pot["B"] = Fraction(0)
    cur = {k: (pot[p] - pot[q]) * g[k] for k, (p, q) in edges.items()}
    ib = (emf - pot["A"]) / rb
    return pot, cur, ib


def exact_wheatstone_balanced(w1, w2, w3, w4):
    if w1 <= 0 or w2 <= 0 or w3 <= 0 or w4 <= 0:
        return False
    return Fraction(w1, w2) == Fraction(w3, w4)


def impl_wheatstone_balanced(w1, w2, w3, w4):
    if w1 == 0 or w2 == 0 or w3 == 0 or w4 == 0:
        return False
    return w1 * w4 == w2 * w3


def reference_audit():
    # 1. Exact bit-width bounds
    min_drop = I16_MIN * U16_MAX
    max_drop = I16_MAX * U16_MAX
    max_3term_kvl = 3 * abs(min_drop)
    overflow_witness = 30000 * 50000 + 30000 * 50000 - 0 * 1
    check(I32_MIN <= min_drop and max_drop <= I32_MAX, "single i16*u16 drop must fit i32")
    check(max_3term_kvl > I32_MAX and max_3term_kvl <= I64_MAX, "3-term KVL overflows i32, fits i64")
    check(overflow_witness == 3_000_000_000 and overflow_witness > I32_MAX, "overflow witness > i32::MAX")
    check(U16_MAX * U16_MAX == 4_294_836_225 <= U32_MAX, "u16*u16 fits u32")

    # 2. Kirchhoff (1845) Taf. V Fig. 4 balanced (w2=20) & unbalanced (w2=21) bridges
    pot_bal, cur_bal, ib_bal = solve_kirchhoff_bridge(10, 20, 15, 30, 5)
    check(pot_bal == {"A": Fraction(36, 19), "C": Fraction(24, 19), "D": Fraction(24, 19), "B": Fraction(0)},
          "balanced potentials mismatch")
    check(cur_bal == {1: Fraction(6, 95), 2: Fraction(-6, 95), 3: Fraction(4, 95), 4: Fraction(-4, 95), 5: Fraction(0)},
          "balanced currents mismatch")
    check(ib_bal == Fraction(2, 19), "balanced battery current mismatch")
    check(exact_wheatstone_balanced(10, 20, 15, 30), "(10,20,15,30) must be balanced")
    # Verify exact scaled integer KCL/KVL at common denominator 95
    s_bal = {k: int(v * 95) for k, v in cur_bal.items()}
    sb_bal = int(ib_bal * 95)
    check((sb_bal, s_bal[1], s_bal[2], s_bal[3], s_bal[4], s_bal[5]) == (10, 6, -6, 4, -4, 0),
          "scaled balanced tuple mismatch")
    check(s_bal[1] + s_bal[2] - s_bal[5] == 0, "bal Node C")
    check(s_bal[3] + s_bal[4] + s_bal[5] == 0, "bal Node D")
    check(sb_bal - s_bal[1] - s_bal[3] == 0, "bal Node A")
    check(sb_bal + s_bal[2] + s_bal[4] == 0, "bal Node B")
    check(s_bal[1] * 10 + s_bal[5] * 5 - s_bal[3] * 15 == 0, "bal Loop 1")
    check(s_bal[2] * 20 + s_bal[5] * 5 - s_bal[4] * 30 == 0, "bal Loop 2")
    check(s_bal[1] * 10 - s_bal[2] * 20 + sb_bal * 1 - 190 == 0, "bal battery loop")
    # Direction-flip trap: I_AC + I_CB = 12/95 != 0
    dir_flip = cur_bal[1] - cur_bal[2]
    check(dir_flip == Fraction(12, 95), "direction-flip residual must be 12/95")

    pot_unb, cur_unb, ib_unb = solve_kirchhoff_bridge(10, 21, 15, 30, 5)
    check(pot_unb == {"A": Fraction(6075, 3203), "C": Fraction(4095, 3203), "D": Fraction(4080, 3203), "B": Fraction(0)},
          "unbalanced potentials mismatch")
    check(cur_unb == {
        1: Fraction(198, 3203), 2: Fraction(-195, 3203), 3: Fraction(133, 3203),
        4: Fraction(-136, 3203), 5: Fraction(3, 3203),
    }, "unbalanced currents mismatch")
    check(ib_unb == Fraction(331, 3203), "unbalanced battery current mismatch")
    check(not exact_wheatstone_balanced(10, 21, 15, 30), "(10,21,15,30) must be unbalanced")
    s_unb = {k: int(v * 3203) for k, v in cur_unb.items()}
    sb_unb = int(ib_unb * 3203)
    check((sb_unb, s_unb[1], s_unb[2], s_unb[3], s_unb[4], s_unb[5]) == (331, 198, -195, 133, -136, 3),
          "scaled unbalanced tuple mismatch")
    check(s_unb[1] + s_unb[2] - s_unb[5] == 0, "unb Node C")
    check(s_unb[3] + s_unb[4] + s_unb[5] == 0, "unb Node D")
    check(sb_unb - s_unb[1] - s_unb[3] == 0, "unb Node A")
    check(sb_unb + s_unb[2] + s_unb[4] == 0, "unb Node B")
    check(s_unb[1] * 10 + s_unb[5] * 5 - s_unb[3] * 15 == 0, "unb Loop 1")
    check(s_unb[2] * 21 + s_unb[5] * 5 - s_unb[4] * 30 == 0, "unb Loop 2")
    check(s_unb[1] * 10 - s_unb[2] * 21 + sb_unb * 1 - 6406 == 0, "unb battery loop")
    # Erroneous Loop-2 sign (-I5*w5) false residual: 0 on w2=20, -30/3203 V on w2=21
    buggy_bal = cur_bal[2] * 20 - cur_bal[5] * 5 - cur_bal[4] * 30
    buggy_unb = cur_unb[2] * 21 - cur_unb[5] * 5 - cur_unb[4] * 30
    check(buggy_bal == 0 and buggy_unb == Fraction(-30, 3203), "buggy Loop-2 sign residual mismatch")

    # Single-loop Ohm reduction: K = 10, w = 2 + 3 -> S = 2
    check(Fraction(10, 2 + 3) == Fraction(2), "single-loop Ohm reduction mismatch")

    # 3. Exhaustive [0..10]^4 Wheatstone bridge cube (14,641 quadruples)
    cube_max = 10
    cube_total = cube_valid = cube_bal = 0
    m_zero_r = m_wrong_cross = 0
    for w1 in range(cube_max + 1):
        for w2 in range(cube_max + 1):
            for w3 in range(cube_max + 1):
                for w4 in range(cube_max + 1):
                    cube_total += 1
                    ref = exact_wheatstone_balanced(w1, w2, w3, w4)
                    got = impl_wheatstone_balanced(w1, w2, w3, w4)
                    check(got == ref, f"bridge balance mismatch at {(w1, w2, w3, w4)}")
                    if w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0:
                        cube_valid += 1
                        if got:
                            cube_bal += 1
                            check(exact_wheatstone_balanced(w3, w4, w1, w2), "swap symmetry failed")
                            check(Fraction(w1, w3) == Fraction(w2, w4), "transpose ratio failed")
                    # Mutant 3: allow_zero_resistor
                    zr = (w1 * w4 == w2 * w3)
                    if zr != ref:
                        m_zero_r += 1
                    # Mutant 4: wrong_bridge_cross_product
                    wc = (w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0 and (w1 * w3 == w2 * w4))
                    if wc != ref:
                        m_wrong_cross += 1

    check(m_zero_r > 0 and m_wrong_cross > 0, "bridge mutants must diverge on cube")

    # 4. Small signed current grid [-3..3]^3 for rank-(n-1) KCL & Loop-2 sign mutant divergence
    kcl_grid = 0
    m_drop_kcl = 0
    m_wrong_galv = 0
    for i1 in range(-3, 4):
        for i2 in range(-3, 4):
            for i5 in range(-3, 4):
                kcl_grid += 1
                # Pick i3 = 1, i4 = -1 - i5, ib = i1 + 1 so Node D & Node A hold
                i3 = 1
                i4 = -1 - i5
                ib = i1 + 1
                true_kcl = (i1 + i2 - i5 == 0)
                if true_kcl:
                    check(ib + i2 + i4 == 0, "rank-(n-1) Node B redundancy failed")
                mut_kcl = (i1 + i2 == 0)
                if mut_kcl != true_kcl:
                    m_drop_kcl += 1
                if (i2 * 2 + i5 * 5 - i4 * 3) != (i2 * 2 - i5 * 5 - i4 * 3):
                    m_wrong_galv += 1

    check(m_drop_kcl > 0 and m_wrong_galv > 0, "KCL and Loop-2 mutants must diverge")

    return {
        "scope": (
            "Exact Python Fraction nodal solver and oracle for Kirchhoff (1845, Bd. 64, "
            "pp. 513-514 & Taf. V Fig. 4) balanced (w2=20) and unbalanced (w2=21) Wheatstone "
            "bridges, rank-(n-1) KCL redundancy, Loop-2 sign-bug discrepancy (-30/3203 V), "
            "i32/i64/u32 bit-width bounds, [0..10]^4 bridge cube (14,641 quadruples), "
            "and all 5 semantic mutants. Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "bounds": {
            "single_drop_i16_u16_min": min_drop,
            "single_drop_i16_u16_max": max_drop,
            "max_3term_kvl_magnitude": max_3term_kvl,
            "i32_overflow_witness_value": overflow_witness,
            "u16_sq_max": U16_MAX * U16_MAX,
        },
        "kirchhoff_1845": {
            "balanced_w2_20_denom": 95,
            "balanced_currents_scaled": [s_bal[1], s_bal[2], s_bal[3], s_bal[4], s_bal[5], sb_bal],
            "balanced_direction_flip_residual": str(dir_flip),
            "unbalanced_w2_21_denom": 3203,
            "unbalanced_currents_scaled": [s_unb[1], s_unb[2], s_unb[3], s_unb[4], s_unb[5], sb_unb],
            "unbalanced_i5": str(cur_unb[5]),
            "buggy_loop2_balanced_residual": str(buggy_bal),
            "buggy_loop2_unbalanced_residual": str(buggy_unb),
            "single_loop_ohm_current": "2",
        },
        "bridge_cube_quadruples": cube_total,
        "bridge_cube_valid": cube_valid,
        "bridge_cube_balanced": cube_bal,
        "kcl_signed_grid": kcl_grid,
        "mutant_mismatches": {
            "drop_kcl_branch_on_grid": m_drop_kcl,
            "wrong_kvl_galv_sign_on_grid": m_wrong_galv,
            "allow_zero_resistor_on_cube": m_zero_r,
            "wrong_bridge_cross_product_on_cube": m_wrong_cross,
            "narrow_kvl_overflow_witness": overflow_witness,
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_kirchhoff_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_kirchhoff.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_kirchhoff.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_kirchhoff.py"},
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
            and receipt.get("event") == "local_kirchhoff_library_build_passed"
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
        out = Path(mkdtemp(prefix="kirchhoff-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_kirchhoff.py"],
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
