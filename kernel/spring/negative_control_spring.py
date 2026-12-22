"""Paired negative controls and exact Fraction oracle for Series & Parallel Hookean Spring Composition kernel.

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
TARGET = "openscilang_spring"

U8_MAX = (1 << 8) - 1
U16_MAX = (1 << 16) - 1
U32_MAX = (1 << 32) - 1
U64_MAX = (1 << 64) - 1

PINNED = {
    "BUILD.bazel": "33234875030a7eea84e88eaa3bb471cdb052ff5f3930786257d24a07f4e051fc",
    "src/lib.rt": "1b5d598c05e83317da9f20128e59e68decb07a93f5bf9b5ea1b933bab668c690",
    "specs/Lib.antt": "4c06536e44e5b39c5dd8a888f5b5a04d7f5e2420ac5e7c93f72ec2611648018c",
    "proofs/Lib.antt": "ccc700ced419025d30ae3e6405ce8abd833f172a27be36efef1bfaa94e3a7793",
    "verify_spring.py": "0725b4c262c57caa828276a3d86dadf9ef16a180766c3ce3e3dd657a9c27f676",
}

# Each semantic mutant modifies only src/lib.rt while keeping BUILD.bazel,
# specs/Lib.antt, proofs/Lib.antt, and verify_spring.py bit-for-bit identical.
MUTANTS = {
    "wrong_series_add_stiffness": {
        "before": (
            b"        let num: u32 = (k1 as u32) * (k2 as u32);\n"
            b"        let den: u32 = (k1 as u32) + (k2 as u32);\n"
            b"        Some((num, den))"
        ),
        "after": (
            b"        let num: u32 = (k1 as u32) + (k2 as u32);\n"
            b"        let den: u32 = 1u32;\n"
            b"        Some((num, den))"
        ),
        "expected_obligation": (
            "series_spring_stiffness_exact return goal SeriesStiffnessRat "
            "(Error A from compliance-sum.json §6: adding stiffnesses k1 + k2 in series "
            "instead of harmonic compliance sum gives 700 N/m vs 1000/7 N/m on (200, 500))"
        ),
        "witness": [200, 500],
    },
    "wrong_parallel_equal_load_split": {
        "before": (
            b"        let f1n: u32 = (f as u32) * (k1 as u32);\n"
            b"        let f2n: u32 = (f as u32) * (k2 as u32);\n"
            b"        let den: u32 = (k1 as u32) + (k2 as u32);\n"
            b"        Some((f1n, f2n, den))"
        ),
        "after": (
            b"        let f1n: u32 = f as u32;\n"
            b"        let f2n: u32 = f as u32;\n"
            b"        let den: u32 = 2u32;\n"
            b"        Some((f1n, f2n, den))"
        ),
        "expected_obligation": (
            "parallel_load_share_exact return goal ParallelLoadShareRat "
            "(splits force 50/50 like a midpoint-loaded tilting bar: preserves F1 + F2 == F "
            "but violates equal extension F1/k1 == F2/k2 on witness (F=10, k1=200, k2=500))"
        ),
        "witness": [10, 200, 500],
    },
    "allow_zero_stiffness": {
        "before": (
            b"    if k1 > 0 && k2 > 0 {\n"
            b"        let num: u32 = (k1 as u32) * (k2 as u32);\n"
            b"        let den: u32 = (k1 as u32) + (k2 as u32);"
        ),
        "after": (
            b"    if k1 > 0 || k2 > 0 {\n"
            b"        let num: u32 = (k1 as u32) * (k2 as u32);\n"
            b"        let den: u32 = (k1 as u32) + (k2 as u32);"
        ),
        "expected_obligation": (
            "series_spring_stiffness_exact return goal SeriesStiffnessRat "
            "(resistor-short confusion: allowing k1 = 0 or k2 = 0 violates 0 < k1, 0 < k2 "
            "and undefined compliance 1/0 on witness (0, 500))"
        ),
        "witness": [0, 500],
    },
    "wrong_bar_midpoint_assumption": {
        "before": (
            b"        let rem: u32 = (a_den - a_num) as u32;\n"
            b"        rem * (k2 as u32) == (a_num as u32) * (k1 as u32)"
        ),
        "after": (
            b"        2u32 * (a_num as u32) == (a_den as u32)"
        ),
        "expected_obligation": (
            "bar_no_tilt_point return goal RigidBarPureTranslationRat "
            "(compliance-sum.json §7 midpoint error: assumes geometric midpoint a = 1/2 "
            "never tilts, accepting tilting midpoint (200, 500, 1, 2) and rejecting pure "
            "translation point (200, 500, 5, 7))"
        ),
        "witness": [200, 500, 1, 2],
    },
    "narrow_u16_compliance_stretch": {
        "before": (
            b"        let c_eq: u32 = (c1 as u32) + (c2 as u32);\n"
            b"        Some((f as u32) * c_eq)"
        ),
        "after": (
            b"        let c_eq: u16 = (c1 as u16) + (c2 as u16);\n"
            b"        Some(((f as u16) * c_eq) as u32)"
        ),
        "expected_obligation": (
            "series_stretch_compliance_u32 overflow_mul-result goal in u16 as sole open error "
            "(compliance-sum.json §5: F*(c1+c2) reaches 255*510 = 130,050 > 65,535; "
            "overflows u16 on witness (200, 200, 200) -> 80,000)"
        ),
        "witness": [200, 200, 200],
    },
    "narrow_u32_series_stretch_num": {
        "before": (
            b"        let sum: u64 = (k1 as u64) + (k2 as u64);\n"
            b"        let num: u64 = (f as u64) * sum;"
        ),
        "after": (
            b"        let sum: u32 = (k1 as u32) + (k2 as u32);\n"
            b"        let num: u64 = ((f as u32) * sum) as u64;"
        ),
        "expected_obligation": (
            "series_spring_stretch_exact overflow_mul-num goal in u32 as sole open error "
            "(F*(k1+k2) reaches 65,535*131,070 = 8,589,672,450 > 2^32 - 1; "
            "overflows u32 on witness (40000, 60000, 60000) -> 4,800,000,000)"
        ),
        "witness": [40000, 60000, 60000],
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


def exact_compliance_matches(k, c):
    if not (k > 0 and 0 < c <= U8_MAX):
        return False
    return Fraction(c, 1000) == Fraction(1, k)


def exact_series_stiffness(k1, k2):
    if not (k1 > 0 and k2 > 0):
        return None
    return Fraction(1, Fraction(1, k1) + Fraction(1, k2))


def exact_series_stretch(f, k1, k2):
    if not (k1 > 0 and k2 > 0):
        return None
    return Fraction(f, k1) + Fraction(f, k2)


def exact_parallel_stiffness(k1, k2):
    if not (k1 > 0 and k2 > 0):
        return None
    return Fraction(k1 + k2)


def exact_parallel_stretch(f, k1, k2):
    if not (k1 > 0 and k2 > 0):
        return None
    return Fraction(f, k1 + k2)


def exact_parallel_load_share(f, k1, k2):
    if not (k1 > 0 and k2 > 0):
        return None
    f1 = Fraction(f * k1, k1 + k2)
    f2 = Fraction(f * k2, k1 + k2)
    check(f1 + f2 == Fraction(f), "parallel force sum")
    check(f1 / k1 == f2 / k2, "parallel equal extension")
    return (f1, f2)


def exact_bar_no_tilt(k1, k2, a_num, a_den):
    if not (k1 > 0 and k2 > 0 and 0 < a_num < a_den):
        return False
    a = Fraction(a_num, a_den)
    return (1 - a) / k1 == a / k2


def exact_bar_compliance(k1, k2, a_num, a_den):
    a = Fraction(a_num, a_den)
    return (1 - a) ** 2 / k1 + a ** 2 / k2


def reference_audit():
    # 1. Exact bit-width & overflow bounds
    u8_sum_max = U8_MAX + U8_MAX
    u8_stretch_max = U8_MAX * u8_sum_max
    u16_mul_max = U16_MAX * U16_MAX
    u16_sum_max = U16_MAX + U16_MAX
    u16_stretch_num_max = U16_MAX * u16_sum_max
    check(u8_sum_max == 510 <= U16_MAX, "u8+u8 fits u16")
    check(u8_stretch_max == 130_050 > U16_MAX and u8_stretch_max <= U32_MAX, "u8 stretch overflows u16, fits u32")
    check(u16_mul_max == 4_294_836_225 <= U32_MAX, "u16*u16 fits u32")
    check(u16_sum_max == 131_070 > U16_MAX and u16_sum_max <= U32_MAX, "u16+u16 overflows u16, fits u32")
    check(u16_stretch_num_max == 8_589_672_450 > U32_MAX and u16_stretch_num_max <= U64_MAX,
          "f*(k1+k2) overflows u32, fits u64")
    w_u16_ovf = 200 * (200 + 200)
    w_u32_ovf = 40_000 * (60_000 + 60_000)
    check(w_u16_ovf == 80_000 > U16_MAX, "u16 witness overflows u16")
    check(w_u32_ovf == 4_800_000_000 > U32_MAX, "u32 witness overflows u32")

    # 2. Primary witnesses from contributions/spring-compose/compliance-sum.json §4-§7
    # Flagship: k1 = 200 N/m (c1 = 5 mm/N), k2 = 500 N/m (c2 = 2 mm/N), F = 10 N
    check(exact_compliance_matches(200, 5) and exact_compliance_matches(500, 2), "200->5, 500->2")
    ks_200_500 = exact_series_stiffness(200, 500)
    xs_200_500 = exact_series_stretch(10, 200, 500)
    kp_200_500 = exact_parallel_stiffness(200, 500)
    xp_200_500 = exact_parallel_stretch(10, 200, 500)
    f1_200_500, f2_200_500 = exact_parallel_load_share(10, 200, 500)
    check(ks_200_500 == Fraction(1000, 7), "k_s(200,500) = 1000/7")
    check(xs_200_500 == Fraction(7, 100) and xs_200_500 * 1000 == 70, "x_s = 70 mm")
    check(kp_200_500 == 700 and xp_200_500 == Fraction(1, 70) and xp_200_500 * 1000 == Fraction(100, 7),
          "k_p = 700, x_p = 100/7 mm")
    check(f1_200_500 == Fraction(20, 7) and f2_200_500 == Fraction(50, 7), "F1=20/7, F2=50/7")
    check(xp_200_500 / xs_200_500 == Fraction(10, 49), "x_p/x_s = 10/49")
    # Energy conservation in both series and parallel
    e_s_parts = Fraction(1, 2) * 10 * Fraction(10, 200) + Fraction(1, 2) * 10 * Fraction(10, 500)
    e_s_tot = Fraction(1, 2) * 10 * xs_200_500
    check(e_s_parts == e_s_tot == Fraction(7, 20), "series energy 7/20 J")
    e_p_parts = Fraction(1, 2) * f1_200_500 * xp_200_500 + Fraction(1, 2) * f2_200_500 * xp_200_500
    e_p_tot = Fraction(1, 2) * 10 * xp_200_500
    check(e_p_parts == e_p_tot == Fraction(1, 14), "parallel energy 1/14 J")
    # Rigid bar §7
    check(exact_bar_no_tilt(200, 500, 5, 7), "a=5/7 pure translation")
    check(not exact_bar_no_tilt(200, 500, 1, 2), "a=1/2 midpoint tilts")
    c_bar_5_7 = exact_bar_compliance(200, 500, 5, 7)
    c_bar_mid = exact_bar_compliance(200, 500, 1, 2)
    check(c_bar_5_7 == Fraction(1, 700) and c_bar_mid == Fraction(7, 4000), "bar compliances")
    check(10 * c_bar_mid * 1000 == Fraction(35, 2) and c_bar_mid > c_bar_5_7, "midpoint 17.5 mm > 100/7 mm")

    # §6 u8 unit-error demo: k1 = 100 (c1 = 10), k2 = 250 (c2 = 4), F = 10 N
    check(exact_compliance_matches(100, 10) and exact_compliance_matches(250, 4), "100->10, 250->4")
    check(exact_series_stiffness(100, 250) == Fraction(500, 7), "k_s(100,250) = 500/7")
    check(exact_series_stretch(10, 100, 250) * 1000 == 140, "x_s(10,100,250) = 140 mm")
    check(exact_parallel_stretch(10, 100, 250) * 1000 == Fraction(200, 7), "x_p(10,100,250) = 200/7 mm")
    check(exact_parallel_stretch(10, 100, 250) / exact_series_stretch(10, 100, 250) == Fraction(10, 49),
          "100/250 ratio = 10/49")

    # 3. Exhaustive [1..255] exact 1000/k compliance conversion & [1..255]^2 non-closure + AM-HM
    div1000_u8 = [k for k in range(1, U8_MAX + 1) if 1000 % k == 0]
    adm_u8 = [k for k in div1000_u8 if exact_compliance_matches(k, 1000 // k)]
    adm_u16 = [k for k in range(1, 1001) if 1000 % k == 0 and 1 <= 1000 // k <= U8_MAX]
    check(len(div1000_u8) == 14 and len(adm_u8) == 12, "14 divisors, 12 u8-admissible in 1..255")
    check(set(div1000_u8) - set(adm_u8) == {1, 2}, "only k=1,2 exceed u8")
    check(len(adm_u16) == 14 and set(adm_u16) - set(adm_u8) == {500, 1000}, "u16 adds 500, 1000")

    non_int_pairs = 0
    am_hm_eq_count = 0
    min_ratio = None
    for k1 in range(1, U8_MAX + 1):
        for k2 in range(1, U8_MAX + 1):
            if (k1 * k2) % (k1 + k2) != 0:
                non_int_pairs += 1
            num_r = (k1 + k2) * (k1 + k2)
            den_r = k1 * k2
            check(num_r >= 4 * den_r, "AM-HM >= 4")
            if num_r == 4 * den_r:
                check(k1 == k2, "AM-HM equality iff k1 == k2")
                am_hm_eq_count += 1
            r = Fraction(num_r, den_r)
            if min_ratio is None or r < min_ratio:
                min_ratio = r
    check(non_int_pairs == 64_494, "64,494 / 65,025 non-integer series stiffness pairs")
    check(am_hm_eq_count == 255 and min_ratio == 4, "exact 255 diagonal equalities, min ratio 4")

    # 4. Mutant divergence checks on finite grids
    # Grid [0..10]^2 for series stiffness, parallel load share, zero stiffness
    m_series_add = m_zero_stiff = m_equal_split = 0
    for k1 in range(11):
        for k2 in range(11):
            ref_ks = exact_series_stiffness(k1, k2)
            if k1 > 0 and k2 > 0:
                if Fraction(k1 + k2, 1) != ref_ks:
                    m_series_add += 1
                # parallel load share at f = 6
                f1, f2 = exact_parallel_load_share(6, k1, k2)
                if (Fraction(6, 2), Fraction(6, 2)) != (f1, f2):
                    m_equal_split += 1
            # allow_zero_stiffness accepts (0, k2) and (k1, 0) for positive other
            if (k1 > 0 or k2 > 0) != (k1 > 0 and k2 > 0):
                m_zero_stiff += 1

    # Rigid-bar grid: k1, k2 in [1..8], 0 < p < q <= 8 (checking Cauchy-Schwarz + midpoint mutant)
    bar_checked = bar_no_tilt_hits = m_bar_midpoint = 0
    for k1 in range(1, 9):
        for k2 in range(1, 9):
            c_par = Fraction(1, k1 + k2)
            for q in range(2, 9):
                for p in range(1, q):
                    bar_checked += 1
                    c_bar = exact_bar_compliance(k1, k2, p, q)
                    no_tilt = exact_bar_no_tilt(k1, k2, p, q)
                    check(c_bar >= c_par, "rigid bar compliance >= parallel compliance")
                    check((c_bar == c_par) == no_tilt, "equality iff no tilt")
                    if no_tilt:
                        bar_no_tilt_hits += 1
                    if (2 * p == q) != no_tilt:
                        m_bar_midpoint += 1

    check(m_series_add == 100 and m_zero_stiff == 20 and m_equal_split == 90 and m_bar_midpoint > 0,
          "all 4 semantic mutants must diverge on grid")

    return {
        "scope": (
            "Exact Python Fraction oracle for series & parallel Hookean spring composition "
            "(compliance-sum u8/u16/u32 interface, exact 1000/k conversion, u16 stiffness-domain "
            "series/parallel stiffness, stretch & load sharing, [1..255]^2 non-closure & AM-HM "
            "equality characterization, elastic energy conservation, massless rigid-bar Cauchy-Schwarz "
            "no-tilt theorem, and all 6 semantic mutants). Independent of Rattle execution."
        ),
        "rattle_build_executed": False,
        "bounds": {
            "u8_sum_max": u8_sum_max,
            "u8_stretch_max": u8_stretch_max,
            "u16_mul_max": u16_mul_max,
            "u16_sum_max": u16_sum_max,
            "u16_stretch_num_max": u16_stretch_num_max,
            "u16_compliance_overflow_200_200_200": w_u16_ovf,
            "u32_series_stretch_overflow_40k_60k_60k": w_u32_ovf,
        },
        "compliance_1000_divisors": {
            "u8_divisors_1_to_255": len(div1000_u8),
            "u8_admissible_1_to_255": len(adm_u8),
            "u8_excluded_gt_255": [1, 2],
            "u16_admissible_total": len(adm_u16),
        },
        "u8_stiffness_grid_255x255": {
            "total_pairs": 255 * 255,
            "non_integer_series_pairs": non_int_pairs,
            "min_am_hm_ratio": int(min_ratio),
            "am_hm_equality_diagonal_count": am_hm_eq_count,
        },
        "witnesses": {
            "flagship_200_500_ks": "1000/7",
            "flagship_200_500_xs_mm": 70,
            "flagship_200_500_xp_mm": "100/7",
            "flagship_200_500_energy_series_j": "7/20",
            "flagship_200_500_bar_mid_mm": "35/2",
            "flagship_200_500_bar_5_7_no_tilt": True,
            "flagship_200_500_bar_1_2_no_tilt": False,
            "u8_100_250_xs_mm": 140,
            "u8_100_250_xp_mm": "200/7",
            "stretch_ratio_xp_over_xs": "10/49",
        },
        "rigid_bar_grid": {
            "checked": bar_checked,
            "no_tilt_hits": bar_no_tilt_hits,
        },
        "mutant_mismatches": {
            "wrong_series_add_stiffness_on_grid": m_series_add,
            "wrong_parallel_equal_load_split_on_grid": m_equal_split,
            "allow_zero_stiffness_on_grid": m_zero_stiff,
            "wrong_bar_midpoint_assumption_on_grid": m_bar_midpoint,
            "narrow_u16_compliance_stretch_witness": w_u16_ovf,
            "narrow_u32_series_stretch_num_witness": w_u32_ovf,
        },
    }


# ---- Real Rattle paired negative-control runner ----

def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_spring_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify_spring.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "command": ["python3", "-I", "verify_spring.py", "<rattle_root>"],
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify_spring.py"},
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
            and receipt.get("event") == "local_spring_library_build_passed"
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
        out = Path(mkdtemp(prefix="spring-negative-", dir=out))

    report = {
        "rattle": UPSTREAM,
        "target": TARGET,
        "verifier_sha256": PINNED["verify_spring.py"],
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
