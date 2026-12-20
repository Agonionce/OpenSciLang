"""Stage 3 dual-profile Coulomb 1785 Torsion-Balance Inverse-Square Verification,
Power-Law Discrimination (1/r vs 1/r^2 vs 1/r^3), Finite-Sphere Dipole Image-Charge
Residual Bound, & Zero-Point Gate replay, historical witness verification, 65,792-frame
corpus oracle, odd-chunk OS pipe / truncation / `/dev/full` checks, and Throughput +
Peak RSS benchmarks for `coulomb_io` (`o3=False`) and `coulomb_io.o3` (`o3=True,
whole_program=True`; Featured Task `#25`, `coulomb-source`).

Every frame is validated independently against Python `fractions.Fraction` exact rational
relations (`tau2` vs `tau1 * (d1/d2)^2`, 5% tolerance `|tau2 - pred| <= pred / 20`,
`1/r` and `1/r^3` power-law bounds, `4 * (a/s)^3 <= 1/100`, and `zero_err / tau1 <= 1/20`),
without pre-clearing denominators. All checks use explicit runtime validation (zero bare
`assert`) so behavior is byte-identical under `python3 -B -I` and `python3 -B -I -O`.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import platform
import shutil
import statistics
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time


IN_FRAME_BYTES = 14
OUT_FRAME_BYTES = 33
CURATED_FRAMES = 256
STRESS_FRAMES = 65536
TOTAL_CORPUS_FRAMES = CURATED_FRAMES + STRESS_FRAMES  # 65,792

FLAG_VALID_TORSION = 0x01
FLAG_COULOMB_EXACT = 0x02
FLAG_COULOMB_TOL5 = 0x04
FLAG_STEEPER_INV_R = 0x08
FLAG_SHALLOWER_INV_R3 = 0x10
FLAG_SPHERES_NON_OVERLAP = 0x20
FLAG_IMAGE_RESIDUAL_1PCT = 0x40
FLAG_ZERO_POINT_5PCT = 0x80


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises the x86-64-v3 flags (avx2, bmi1, bmi2)
    used by the compiled Rattle ELFs (`coulomb_io.elf` and `coulomb_io_o3.elf`)."""
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text("utf-8", errors="replace")
    except OSError:
        return False
    required = {"avx2", "bmi1", "bmi2"}
    for line in cpuinfo.splitlines():
        if line.startswith("flags") and ":" in line:
            flags = set(line.split(":", 1)[1].split())
            if required.issubset(flags):
                return True
    return False


def _require_x86_64_v3():
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(has_avx2(), "Rattle-compiled x86-64 ELF requires a CPU with AVX2, BMI1, and BMI2 (x86-64-v3)")


def pack_input(
    mic1: int, d1: int, mic2: int, d2: int,
    a_rad: int, s_sep: int, zero_err: int,
) -> bytes:
    return struct.pack("<7H", mic1, d1, mic2, d2, a_rad, s_sep, zero_err)


def unpack_input(chunk: bytes) -> tuple[int, int, int, int, int, int, int]:
    require(len(chunk) == IN_FRAME_BYTES, f"Expected {IN_FRAME_BYTES}-byte input frame")
    return struct.unpack("<7H", chunk)


def pack_output(flags: int, prod1: int, prod2: int, img_num: int, img_den: int) -> bytes:
    return struct.pack("<B4Q", flags, prod1, prod2, img_num, img_den)


def unpack_output(chunk: bytes) -> tuple[int, int, int, int, int]:
    require(len(chunk) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES}-byte output frame")
    return struct.unpack("<B4Q", chunk)


def exact_coulomb_fraction(
    mic1: int, d1: int, mic2: int, d2: int,
    a_rad: int, s_sep: int, zero_err: int,
) -> tuple[int, int, int, int, int]:
    """Independent exact rational oracle directly in Python `fractions.Fraction`.

    Enforces total torsion `tau = mic + d` and evaluates every predicate directly in Q
    without pre-clearing denominators, cross-checking the proved power-law bracketing
    theorem (`CoulombExactRat` with `d2 < d1` implies `1 < n < 3`) on every frame.
    """
    tau1 = mic1 + d1
    tau2 = mic2 + d2
    valid = (d1 > 0) and (d2 > 0) and (tau1 <= 65535) and (tau2 <= 65535)

    if valid:
        ratio = Fraction(d1, d2)
        pred_r1 = Fraction(tau1) * ratio
        pred_r2 = Fraction(tau1) * (ratio * ratio)
        pred_r3 = Fraction(tau1) * (ratio * ratio * ratio)
        exact = Fraction(tau2) == pred_r2
        tol5 = abs(Fraction(tau2) - pred_r2) <= pred_r2 / Fraction(20)
        closer = d2 < d1
        steeper_r1 = closer and (pred_r1 < Fraction(tau2))
        shallower_r3 = closer and (Fraction(tau2) < pred_r3)
        if exact:
            require(tol5, f"Exact inverse-square must satisfy 5% tolerance on {(mic1, d1, mic2, d2)}")
            if closer:
                require(steeper_r1 and shallower_r3,
                        f"Exact inverse-square closer pair must bracket 1 < n < 3 on {(mic1, d1, mic2, d2)}")
        zp_5pct = Fraction(zero_err, tau1) <= Fraction(1, 20)
        prod1 = tau1 * d1 * d1
        prod2 = tau2 * d2 * d2
    else:
        exact = tol5 = steeper_r1 = shallower_r3 = zp_5pct = False
        prod1 = prod2 = 0

    non_overlap = (s_sep > 0) and (2 * a_rad < s_sep)
    if non_overlap:
        u = Fraction(a_rad, s_sep)
        img_1pct = Fraction(4) * (u * u * u) <= Fraction(1, 100)
    else:
        img_1pct = False

    img_num = 400 * (a_rad * a_rad * a_rad)
    img_den = s_sep * s_sep * s_sep

    flags = (
        (FLAG_VALID_TORSION if valid else 0)
        | (FLAG_COULOMB_EXACT if exact else 0)
        | (FLAG_COULOMB_TOL5 if tol5 else 0)
        | (FLAG_STEEPER_INV_R if steeper_r1 else 0)
        | (FLAG_SHALLOWER_INV_R3 if shallower_r3 else 0)
        | (FLAG_SPHERES_NON_OVERLAP if non_overlap else 0)
        | (FLAG_IMAGE_RESIDUAL_1PCT if img_1pct else 0)
        | (FLAG_ZERO_POINT_5PCT if zp_5pct else 0)
    )
    return flags, prod1, prod2, img_num, img_den


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _curated_specs() -> list[tuple[int, int, int, int, int, int, int]]:
    """Build 256 curated Coulomb (1785, pp. 573-576), micrometer-only trap, image-charge
    finite-sphere, zero-point pre-twist, u32 wraparound, f32 rounding, and IEEE-754 f64
    rational-division failure witnesses."""
    specs: list[tuple[int, int, int, int, int, int, int]] = []

    # 0..13: Named primary-source Coulomb (1785, pp. 573-576) & numerical-failure witnesses
    specs.append((0, 72, 252, 36, 15, 297, 6))        # 0: Coulomb 1785 Trials 1-2 (no pre-twist; exact 373248; zp5% FAIL 3/36=8.33%)
    specs.append((72, 72, 540, 36, 15, 150, 6))       # 1: Coulomb Footnote 1 pre-twisted Trials 1-2 (tau1=72 deg -> zp5% PASS 4.17%)
    specs.append((0, 72, 1134, 17, 10, 71, 6))        # 2: Coulomb 1785 raw Trial 3 (575.5 deg @ 8.5 deg, a=1.0, s=7.1 -> tol5 FAIL, img1% FAIL, 1<n<3 PASS!)
    specs.append((0, 72, 1134, 17, 15, 71, 6))        # 3: Coulomb 1785 raw Trial 3 (a=1.5, s=7.1 -> 3.77% image residual FAIL)
    specs.append((252, 36, 1134, 17, 10, 71, 6))      # 4: Micrometer-only trap Trials 2-3 (true tau 332639/373248=-10.88% FAIL vs mic-only 289/288=+0.35%!)
    specs.append((252, 36, 1134, 18, 10, 75, 6))      # 5: Ideal Trial 3 (9 deg / 576 deg -> exact 373248, img1% PASS 400000 <= 421875, all 8 bits 0xff!)
    specs.append((0, 36, 126, 18, 1, 30, 1))          # 6: Coulomb Trials 1-2 in integer degrees (46656 == 46656, 1/36 < 5%)
    specs.append((0, 100, 150, 50, 10, 74, 5))        # 7: Exact 1/r boundary (tau2 = 150+50 = 200 = tau1*(d1/d2) -> NOT steeper than 1/r!)
    specs.append((0, 100, 750, 50, 10, 73, 5))        # 8: Exact 1/r^3 boundary (tau2 = 800 = tau1*(d1/d2)^3 -> NOT shallower than 1/r^3; 400*10^3 > 73^3)
    specs.append((4000, 1000, 19500, 500, 1000, 7400, 250))  # 9: u32 wrap trap: 5000*1000^2 = 5e9 > 2^32 and 400*1000^3 = 4e11 > 2^32!
    specs.append((9, 391, 189, 340, 10, 100, 20))     # 10: IEEE-754 f64 exact 1/r^2 trap: 400*(391/340)^2 = 529 (f64 gives 528.9999999999999 != 529!)
    specs.append((22, 378, 449, 280, 10, 100, 20))    # 11: IEEE-754 f64 exact 1/r^2 trap: 400*(378/280)^2 = 729 (f64 gives 729.0000000000001 != 729!)
    specs.append((20, 7980, 1661, 7600, 10, 100, 400))# 12: IEEE-754 f64 exact 1/r^3 tie trap: 8000*(7980/7600)^3 = 9261 (f64 falsely sets <1/r^3!)
    specs.append((0, 0, 126, 18, 10, 20, 0))          # 13: Zero-distance singularity (d1=0) + touching spheres (2*10 == 20) -> both rejected!

    # 14..27: Zero / overflow / touching / boundary edge cases
    specs.append((36, 0, 144, 0, 10, 19, 0))          # d1=0, d2=0, overlapping spheres 2*10 > 19
    specs.append((0, 36, 126, 0, 0, 0, 0))            # d2=0, s_sep=0
    specs.append((60000, 6000, 100, 100, 0, 1, 0))    # mic1+d1 = 66000 > 65535 (invalid torsion)
    specs.append((100, 100, 60000, 6000, 0, 1, 0))    # mic2+d2 = 66000 > 65535 (invalid torsion)
    specs.append((0, 65535, 0, 65535, 65535, 65535, 65535))  # max u16 everywhere (overlapping spheres, valid torsion, exact 1/r^2, d2==d1)
    specs.append((65534, 1, 65534, 1, 0, 65535, 3276))       # tau=65535, d=1, zp 20*3276=65520 <= 65535
    specs.append((65534, 1, 65534, 1, 0, 65535, 3277))       # zp 20*3277=65540 > 65535
    specs.append((0, 1, 0, 1, 0, 1, 0))                      # minimal valid point charges
    specs.append((0, 0, 0, 0, 0, 0, 0))                      # all zeros
    specs.append((0, 36, 0, 72, 10, 74, 1))                  # farther trial 2 (d2 > d1 -> closer=False, neither >1/r nor <1/r^3)
    specs.append((1, 483, 67, 462, 100, 737, 24))            # f64 exact 1/r^2 trap (484*(483/462)^2 = 529) + image boundary 400*100^3 <= 737^3
    specs.append((1, 483, 67, 462, 100, 736, 25))            # image boundary 400*100^3 > 736^3 (fails)
    specs.append((41, 7959, 1681, 7580, 10, 100, 400))       # f64 exact 1/r^3 tie trap
    specs.append((4010, 3990, 5461, 3800, 10, 100, 400))     # f64 exact 1/r^3 tie trap

    # Exact 1/r^2 families with IEEE-754 f64/f32 division traps (tau1 = q^2, tau2 = p^2, d1 = g*p, d2 = g*q)
    for q in range(20, 48):
        p = q + 3
        p2, q2 = p * p, q * q
        g = min(q2 // p, 65535 // p)
        if g >= 1 and len(specs) < 120:
            d1, d2 = g * p, g * q
            if d1 <= q2 and d2 <= p2:
                specs.append((q2 - d1, d1, p2 - d2, d2, 10, 74, q2 // 20))
                if len(specs) < 120:
                    specs.append((q2 - d1, d1, p2 - d2, d2, 10, 73, q2 // 20 + 1))

    # Exact 1/r^3 tie families (tau1 = q^3, tau2 = p^3, d1 = g*p, d2 = g*q)
    for q in range(15, 39):
        p = q + 1
        p3, q3 = p ** 3, q ** 3
        if p3 > 65535:
            continue
        g = min(q3 // p, 65535 // p)
        if g >= 1 and len(specs) < 190:
            d1, d2 = g * p, g * q
            if d1 <= q3 and d2 <= p3:
                specs.append((q3 - d1, d1, p3 - d2, d2, 15, 111, q3 // 20))
                if len(specs) < 190 and p3 - d2 >= 1:
                    specs.append((q3 - d1, d1, p3 - d2 - 1, d2, 15, 110, q3 // 20))

    # Fill remainder to 256 with exact 5% tolerance boundaries (19/20 and 21/20) and image-charge threshold brackets
    rng = 0x1785C00108B73574
    while len(specs) < CURATED_FRAMES:
        idx = len(specs)
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        if idx % 2 == 0:
            # Exact 19/20 or 21/20 boundary on 1/r^2
            d2 = 10 + int(x % 40)
            d1 = 2 * d2
            k = 10 + int((x >> 16) % 100)
            t1 = 20 * k  # d1 <= 100, t1 >= 200
            if t1 < d1:
                t1 = d1 + 20
            # pred = 4 * t1; 19/20 * pred = 4 * 19 * (t1/20)
            t2_base = 4 * t1
            delta = (t2_base // 20) + (0 if (y & 1) == 0 else 1)
            t2 = t2_base + (delta if (y & 2) else -delta)
            if d2 <= t2 <= 65535 and d1 <= t1 <= 65535:
                specs.append((t1 - d1, d1, t2 - d2, d2, 20, 147 + int(y & 1), t1 // 20))
        else:
            # Large u64 cube stress near 65535^4
            d1 = 50000 + int(x % 15000)
            d2 = d1 - 1 - int((x >> 16) % 2000)
            t1 = d1 + int((y) % (65535 - d1 + 1))
            t2 = d2 + int((y >> 16) % (65535 - d2 + 1))
            a_r = 1000 + int((x >> 32) % 6000)
            s_s = min(65535, int(a_r * 7.368) + int((y >> 32) & 3) - 1)
            specs.append((t1 - d1, d1, t2 - d2, d2, a_r, max(1, s_s), t1 // 20))

    require(len(specs) == CURATED_FRAMES, f"Expected {CURATED_FRAMES} curated frames, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int, int, int, int]]:
    """Deterministic 65,792-frame corpus (256 curated + 65,536 structured/seeded stress frames)."""
    specs = _curated_specs()
    rng = 0x1785BACE11E85734
    for idx in range(STRESS_FRAMES):
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        bucket = idx & 7
        a_rad = int((y) % 4000)
        s_sep = int((y >> 16) % 30000)
        zero_err = int((y >> 32) % 1000)

        if bucket == 0:
            # Exact inverse-square pairs (tau1 = k*q^2, tau2 = k*p^2, d1 = g*p, d2 = g*q) exposing f32/f64
            q = 2 + int((x) % 40)
            p = q + 1 + int((x >> 8) % 25)
            p2, q2 = p * p, q * q
            k_max = max(1, 65535 // p2)
            k = 1 + int((x >> 16) % k_max)
            t1, t2 = k * q2, k * p2
            g_max = min(t1 // p, 65535 // p)
            if g_max >= 1:
                g = 1 + int((x >> 32) % g_max)
                d1, d2 = g * p, g * q
                specs.append((t1 - d1, d1, t2 - d2, d2, a_rad, max(1, s_sep), t1 // 20 + int(y & 1)))
            else:
                specs.append((0, 72, 252, 36, 15, 297, 6))
        elif bucket == 1:
            # Near-exact 5% tolerance boundary (around 19/20 and 21/20 of tau1*(d1/d2)^2)
            d2 = 5 + int((x) % 200)
            d1 = d2 + 1 + int((x >> 16) % 300)
            t1 = d1 + int((x >> 32) % min(5000, 65535 - d1 + 1))
            pred_num = t1 * d1 * d1
            pred_den = d2 * d2
            factor = 19 if (y & 1) == 0 else 21
            t2 = (factor * pred_num) // (20 * pred_den) + int((y >> 1) & 1) - (1 if (y & 4) else 0)
            t2 = max(d2, min(65535, t2))
            specs.append((t1 - d1, d1, t2 - d2, d2, a_rad, max(1, s_sep), zero_err))
        elif bucket == 2:
            # Exact 1/r^3 ties and +/-1 perturbations (exposing f64 and u32 cube wrap!)
            q = 5 + int((x) % 34)
            p = q + 1
            p3, q3 = p ** 3, q ** 3
            k_max = max(1, 65535 // p3)
            k = 1 + int((x >> 16) % k_max)
            t1, t2 = k * q3, k * p3
            g_max = min(t1 // p, 65535 // p)
            if g_max >= 1:
                g = 1 + int((x >> 32) % g_max)
                d1, d2 = g * p, g * q
                t2_p = min(65535, max(d2, t2 + (0 if (y & 3) == 0 else (-1 if (y & 1) else 1))))
                specs.append((t1 - d1, d1, t2_p - d2, d2, a_rad, max(1, s_sep), zero_err))
            else:
                specs.append((20, 7980, 1661, 7600, 10, 100, 400))
        elif bucket == 3:
            # 1/r boundary and intermediate exponent 1 < n < 3 (like Coulomb Trial 3 n ~ 1.92)
            d2 = 10 + int((x) % 500)
            d1 = d2 + 1 + int((x >> 16) % 1000)
            t1 = d1 + int((x >> 32) % 4000)
            t2_r1 = (t1 * d1) // d2
            t2_r2 = (t1 * d1 * d1) // (d2 * d2)
            t2 = min(65535, max(d2, t2_r1 + int((y >> 40) % max(1, min(65535, t2_r2) - t2_r1 + 5)) - 1))
            specs.append((t1 - d1, d1, t2 - d2, d2, 10 + int(x & 31), 50 + int((y >> 48) % 300), zero_err))
        elif bucket == 4:
            # Finite-sphere image-charge 1% threshold bracket (s ~ 7.368 * a) + overlapping spheres
            a_r = 1 + int((x) % 8500)
            s_crit = int(a_r * (400.0 ** (1.0 / 3.0)))
            if (y & 7) == 0:
                s_s = min(65535, max(0, 2 * a_r - int((y >> 8) & 3)))  # touching/overlapping
            else:
                s_s = min(65535, max(1, s_crit + int((y >> 8) % 5) - 2))
            specs.append((0, 72, 252, 36, a_r, s_s, 6))
        elif bucket == 5:
            # High-scale u64 stress near 65535^4 (breaks u32 and f32)
            d1 = 30000 + int((x) % 35535)
            d2 = max(1, d1 - 1 - int((x >> 16) % 15000))
            t1 = d1 + int((x >> 32) % (65535 - d1 + 1))
            t2 = d2 + int((y >> 32) % (65535 - d2 + 1))
            specs.append((t1 - d1, d1, t2 - d2, d2, 1000 + int(x % 7000), 10000 + int(y % 55000), t1 // 20))
        elif bucket == 6:
            # Zero-point 5% boundary (20 * zero_err around tau1) & micrometer-only traps
            d1 = 10 + int((x) % 400)
            mic1 = int((x >> 16) % 2000)
            t1 = mic1 + d1
            ze = t1 // 20 + int((y) % 3) - 1
            d2 = max(1, d1 // 2)
            t2 = min(65535, max(d2, 4 * t1))
            specs.append((mic1, d1, t2 - d2, d2, a_rad, max(1, s_sep), max(0, ze)))
        else:
            # General full-range u16 fuzz (including d1=0, d2=0, mic+d > 65535, d2 >= d1, s_sep=0)
            specs.append((
                int(x & 0xFFFF),
                int((x >> 16) & 0xFFFF),
                int((x >> 32) & 0xFFFF),
                int((x >> 48) & 0xFFFF),
                int(y & 0xFFFF),
                int((y >> 16) & 0xFFFF),
                int((y >> 32) & 0xFFFF),
            ))

    require(len(specs) == TOTAL_CORPUS_FRAMES, f"Expected {TOTAL_CORPUS_FRAMES} frames, got {len(specs)}")
    return specs


def build_corpus_input_only() -> bytes:
    """Pack raw 65,792-frame input stream without running the Fraction oracle."""
    return b"".join(pack_input(*sp) for sp in _corpus_specs())


def build_corpus() -> dict:
    """Build deterministic 65,792-frame corpus and independent exact `Fraction` oracle output."""
    specs = _corpus_specs()
    in_parts: list[bytes] = []
    out_parts: list[bytes] = []
    counts = {
        "valid_torsion": 0,
        "invalid_torsion": 0,
        "coulomb_exact": 0,
        "coulomb_tol5": 0,
        "steeper_inv_r": 0,
        "shallower_inv_r3": 0,
        "power_law_bracket_1_to_3": 0,
        "spheres_non_overlap": 0,
        "image_residual_1pct": 0,
        "zero_point_5pct": 0,
    }
    for sp in specs:
        in_parts.append(pack_input(*sp))
        flags, prod1, prod2, img_num, img_den = exact_coulomb_fraction(*sp)
        out_parts.append(pack_output(flags, prod1, prod2, img_num, img_den))
        if flags & FLAG_VALID_TORSION:
            counts["valid_torsion"] += 1
        else:
            counts["invalid_torsion"] += 1
        if flags & FLAG_COULOMB_EXACT:
            counts["coulomb_exact"] += 1
        if flags & FLAG_COULOMB_TOL5:
            counts["coulomb_tol5"] += 1
        if flags & FLAG_STEEPER_INV_R:
            counts["steeper_inv_r"] += 1
        if flags & FLAG_SHALLOWER_INV_R3:
            counts["shallower_inv_r3"] += 1
        if (flags & (FLAG_STEEPER_INV_R | FLAG_SHALLOWER_INV_R3)) == (FLAG_STEEPER_INV_R | FLAG_SHALLOWER_INV_R3):
            counts["power_law_bracket_1_to_3"] += 1
        if flags & FLAG_SPHERES_NON_OVERLAP:
            counts["spheres_non_overlap"] += 1
        if flags & FLAG_IMAGE_RESIDUAL_1PCT:
            counts["image_residual_1pct"] += 1
        if flags & FLAG_ZERO_POINT_5PCT:
            counts["zero_point_5pct"] += 1

    inp = b"".join(in_parts)
    out = b"".join(out_parts)
    return {
        "inp": inp,
        "out": out,
        "frames": len(specs),
        "counts": counts,
        "corpus_input_sha256": sha256(inp).hexdigest(),
        "corpus_output_sha256": sha256(out).hexdigest(),
    }


def run_binary(executable: Path, inp: bytes) -> tuple[int, bytes, bytes]:
    res = subprocess.run([str(executable)], input=inp, capture_output=True, check=False)
    return res.returncode, res.stdout, res.stderr


def run_irregular_chunks(executable: Path, inp: bytes, chunk_sizes: tuple[int, ...]) -> bytes:
    with subprocess.Popen(
        [str(executable)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        require(proc.stdin is not None and proc.stdout is not None and proc.stderr is not None, "Pipe error")
        out_chunks: list[bytes] = []
        err_chunks: list[bytes] = []

        def reader(stream, sink):
            while True:
                blk = stream.read(29)
                if not blk:
                    break
                sink.append(blk)

        t_out = threading.Thread(target=reader, args=(proc.stdout, out_chunks))
        t_err = threading.Thread(target=reader, args=(proc.stderr, err_chunks))
        t_out.start()
        t_err.start()

        pos = 0
        idx = 0
        while pos < len(inp):
            sz = chunk_sizes[idx % len(chunk_sizes)]
            proc.stdin.write(inp[pos : pos + sz])
            proc.stdin.flush()
            pos += sz
            idx += 1
        proc.stdin.close()

        t_out.join()
        t_err.join()
        rc = proc.wait()
        err = b"".join(err_chunks)
    require(rc == 0 and err == b"", f"Irregular chunk run failed: rc={rc}, err={err!r}")
    return b"".join(out_chunks)


def check_witnesses(executable: Path) -> dict:
    """Verify Coulomb (1785, pp. 573-576), micrometer-only trap, image-charge,
    zero-point pre-twist, u32 wrap, and IEEE-754 f64 witnesses on the live ELF."""
    named = [
        ("coulomb_1785_trials_1_2_no_pretwist", (0, 72, 252, 36, 15, 297, 6)),
        ("coulomb_1785_trials_1_2_pretwisted", (72, 72, 540, 36, 15, 150, 6)),
        ("coulomb_1785_trial3_raw_a10", (0, 72, 1134, 17, 10, 71, 6)),
        ("coulomb_1785_trial3_raw_a15", (0, 72, 1134, 17, 15, 71, 6)),
        ("coulomb_1785_micrometer_only_trap_2_3", (252, 36, 1134, 17, 10, 71, 6)),
        ("coulomb_1785_ideal_9deg_576deg", (252, 36, 1134, 18, 10, 75, 6)),
        ("coulomb_1785_trials_1_2_degrees", (0, 36, 126, 18, 1, 30, 1)),
        ("exact_inv_r_boundary", (0, 100, 150, 50, 10, 74, 5)),
        ("exact_inv_r3_boundary", (0, 100, 750, 50, 10, 73, 5)),
        ("u32_wrap_5000_1000_and_a1000", (4000, 1000, 19500, 500, 1000, 7400, 250)),
        ("f64_exact_r2_trap_391_340", (9, 391, 189, 340, 10, 100, 20)),
        ("f64_exact_r2_trap_378_280", (22, 378, 449, 280, 10, 100, 20)),
        ("f64_exact_r3_tie_trap_7980_7600", (20, 7980, 1661, 7600, 10, 100, 400)),
        ("zero_d_and_touching_spheres_rejected", (0, 0, 126, 18, 10, 20, 0)),
    ]
    inp = b"".join(pack_input(*sp) for _, sp in named)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(named) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(named):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_coulomb_fraction(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "prod1": got[1],
            "prod2": got[2],
            "img_num": got[3],
            "img_den": got[4],
        }

    # Explicit physical & numerical checks:
    require(records["coulomb_1785_trials_1_2_no_pretwist"]["flags_hex"] == "0x7f"
            and records["coulomb_1785_trials_1_2_no_pretwist"]["prod1"] == 373248,
            "Trials 1-2 no pre-twist mismatch")
    require(records["coulomb_1785_trials_1_2_pretwisted"]["flags_hex"] == "0xff"
            and records["coulomb_1785_trials_1_2_pretwisted"]["prod1"] == 746496,
            "Trials 1-2 pre-twisted mismatch")
    require(records["coulomb_1785_trial3_raw_a10"]["flags_hex"] == "0x39"
            and records["coulomb_1785_trial3_raw_a10"]["prod2"] == 332639,
            "Raw Trial 3 (a=1.0) mismatch")
    require(records["coulomb_1785_micrometer_only_trap_2_3"]["flags_hex"] == "0xb9"
            and records["coulomb_1785_micrometer_only_trap_2_3"]["prod1"] == 373248
            and records["coulomb_1785_micrometer_only_trap_2_3"]["prod2"] == 332639,
            "Micrometer-only trap Trials 2-3 mismatch")
    require(records["coulomb_1785_ideal_9deg_576deg"]["flags_hex"] == "0xff",
            "Ideal 9 deg / 576 deg mismatch")
    require((int(records["exact_inv_r_boundary"]["flags_hex"], 16) & FLAG_STEEPER_INV_R) == 0
            and records["exact_inv_r_boundary"]["prod2"] == 500000,
            "Exact 1/r tie (tau2=200, prod2=500000) must not set STEEPER_INV_R")
    require((int(records["exact_inv_r3_boundary"]["flags_hex"], 16) & FLAG_SHALLOWER_INV_R3) == 0,
            "Exact 1/r^3 must not set SHALLOWER_INV_R3")
    require((int(records["f64_exact_r2_trap_391_340"]["flags_hex"], 16) & FLAG_COULOMB_EXACT) != 0,
            "Exact 1/r^2 f64 trap (391/340) must set COULOMB_EXACT")
    require((int(records["f64_exact_r3_tie_trap_7980_7600"]["flags_hex"], 16) & FLAG_SHALLOWER_INV_R3) == 0,
            "Exact 1/r^3 f64 tie trap (7980/7600) must not set SHALLOWER_INV_R3")
    require(records["zero_d_and_touching_spheres_rejected"]["flags_hex"] == "0x00",
            "Zero d1 and touching spheres must produce flags 0x00")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `coulomb_io` ELF."""
    _require_x86_64_v3()
    raw_elf = executable.read_bytes()
    elf_sha = sha256(raw_elf).hexdigest()
    if expected_sha256 is not None:
        require(elf_sha == expected_sha256, f"ELF SHA mismatch: {elf_sha} != {expected_sha256}")

    rc0, out0, err0 = run_binary(executable, b"")
    require(rc0 == 0 and out0 == b"" and err0 == b"", f"Empty input failed: rc={rc0}")

    witness_summary = check_witnesses(executable)

    corpus = build_corpus()
    rc_c, out_c, err_c = run_binary(executable, corpus["inp"])
    require(rc_c == 0 and err_c == b"", f"Corpus failed: rc={rc_c}, err={err_c!r}")
    require(out_c == corpus["out"], "Full 65,792-frame corpus output mismatch against Fraction oracle")

    # Odd-chunk OS pipe test spanning 14-byte frame & 4032-byte buffer boundaries (first 512 frames)
    pipe_n = 512
    pipe_in = corpus["inp"][: pipe_n * IN_FRAME_BYTES]
    pipe_exp = corpus["out"][: pipe_n * OUT_FRAME_BYTES]
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 5, 13, 15, 29, 53, 4033))
    require(pipe_out == pipe_exp, "Odd-chunk OS pipe streaming mismatch")

    # All 13 truncation lengths (1..13): standalone AND after 3 valid frames -> exit 1
    prefix_in = corpus["inp"][: 3 * IN_FRAME_BYTES]
    prefix_exp = corpus["out"][: 3 * OUT_FRAME_BYTES]
    for rem in range(1, IN_FRAME_BYTES):
        rc_t1, out_t1, err_t1 = run_binary(executable, corpus["inp"][:rem])
        require(rc_t1 == 1 and out_t1 == b"" and err_t1 == b"", f"Standalone truncation {rem} failed: rc={rc_t1}")
        rc_t2, out_t2, err_t2 = run_binary(executable, prefix_in + corpus["inp"][:rem])
        require(rc_t2 == 1 and out_t2 == prefix_exp and err_t2 == b"", f"Prefixed truncation {rem} failed: rc={rc_t2}")

    # /dev/full stdout write failure -> exit 2
    dev_full_checked = False
    if Path("/dev/full").exists():
        with open("/dev/full", "wb") as full_out:
            res_f = subprocess.run(
                [str(executable)],
                input=corpus["inp"][: 288 * IN_FRAME_BYTES],
                stdout=full_out,
                stderr=subprocess.PIPE,
                check=False,
            )
        require(res_f.returncode == 2 and res_f.stderr == b"", f"/dev/full expected exit 2, got {res_f.returncode}")
        dev_full_checked = True

    transcript = sha256(
        corpus["out"] + witness_summary["witness_output_sha256"].encode("ascii") + pipe_out
    ).hexdigest()

    return {
        "elf_sha256": elf_sha,
        "corpus_frames": corpus["frames"],
        "corpus_counts": corpus["counts"],
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
        "witness_summary": witness_summary,
        "irregular_pipe_frames": pipe_n,
        "truncation_lengths_checked": IN_FRAME_BYTES - 1,
        "dev_full_exit2_checked": dev_full_checked,
        "transcript_sha256": transcript,
    }


# ---- C baselines (exact u64, naive u32 wrap, IEEE-754 f32, IEEE-754 f64) & RSS harness ----

C_RSS_HARNESS_SOURCE = r"""
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) return 64;
    const char *rss_path = argv[1];
    pid_t pid = fork();
    if (pid < 0) return 125;
    if (pid == 0) {
        execv(argv[2], &argv[2]);
        _exit(127);
    }
    int status = 0;
    struct rusage ru;
    while (wait4(pid, &status, 0, &ru) < 0) {
        if (errno != EINTR) return 126;
    }
    FILE *f = fopen(rss_path, "w");
    if (f) {
        fprintf(f, "%ld\n", ru.ru_maxrss);
        fclose(f);
    }
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    return 1;
}
"""

C_EXACT_U64_SOURCE = r"""
#include <stdint.h>
#include <string.h>
#include <unistd.h>

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void wr_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)((v >> (8 * i)) & 0xFFu);
}
static int write_all(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4032], out_buf[9504];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 14;
        size_t consumed = frames * 14;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; ++i) {
            const uint8_t *p = in_buf + i * 14;
            uint16_t mic1 = rd_u16(p), d1 = rd_u16(p + 2), mic2 = rd_u16(p + 4), d2 = rd_u16(p + 6);
            uint16_t a_rad = rd_u16(p + 8), s_sep = rd_u16(p + 10), ze = rd_u16(p + 12);
            uint32_t t1 = (uint32_t)mic1 + (uint32_t)d1;
            uint32_t t2 = (uint32_t)mic2 + (uint32_t)d2;
            uint8_t flags = 0;
            uint64_t prod1 = 0, prod2 = 0;
            if (d1 > 0 && d2 > 0 && t1 <= 65535u && t2 <= 65535u) {
                flags |= 1u;
                uint64_t d1q = (uint64_t)d1, d2q = (uint64_t)d2;
                prod1 = (uint64_t)t1 * (d1q * d1q);
                prod2 = (uint64_t)t2 * (d2q * d2q);
                if (prod1 == prod2) flags |= 2u;
                if (19u * prod1 <= 20u * prod2 && 20u * prod2 <= 21u * prod1) flags |= 4u;
                if (d2 < d1) {
                    if ((uint64_t)t1 * d1q < (uint64_t)t2 * d2q) flags |= 8u;
                    if ((uint64_t)t2 * (d2q * (d2q * d2q)) < (uint64_t)t1 * (d1q * (d1q * d1q))) flags |= 16u;
                }
                if (20u * (uint32_t)ze <= t1) flags |= 128u;
            }
            uint64_t aq = (uint64_t)a_rad, sq = (uint64_t)s_sep;
            uint64_t img_num = 400u * (aq * (aq * aq));
            uint64_t img_den = sq * (sq * sq);
            if (s_sep > 0 && 2u * (uint32_t)a_rad < (uint32_t)s_sep) {
                flags |= 32u;
                if (img_num <= img_den) flags |= 64u;
            }
            uint8_t *q = out_buf + i * 33;
            q[0] = flags;
            wr_u64(q + 1, prod1);
            wr_u64(q + 9, prod2);
            wr_u64(q + 17, img_num);
            wr_u64(q + 25, img_den);
        }
        if (frames > 0) {
            if (write_all(out_buf, frames * 33) != 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""

C_WRAPPING_U32_SOURCE = r"""
#include <stdint.h>
#include <string.h>
#include <unistd.h>

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void wr_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)((v >> (8 * i)) & 0xFFu);
}
static int write_all(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4032], out_buf[9504];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 14;
        size_t consumed = frames * 14;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; ++i) {
            const uint8_t *p = in_buf + i * 14;
            uint16_t mic1 = rd_u16(p), d1 = rd_u16(p + 2), mic2 = rd_u16(p + 4), d2 = rd_u16(p + 6);
            uint16_t a_rad = rd_u16(p + 8), s_sep = rd_u16(p + 10), ze = rd_u16(p + 12);
            uint32_t t1 = (uint32_t)mic1 + (uint32_t)d1;
            uint32_t t2 = (uint32_t)mic2 + (uint32_t)d2;
            uint8_t flags = 0;
            uint32_t prod1 = 0, prod2 = 0;
            if (d1 > 0 && d2 > 0 && t1 <= 65535u && t2 <= 65535u) {
                flags |= 1u;
                uint32_t d1w = (uint32_t)d1, d2w = (uint32_t)d2;
                prod1 = t1 * (d1w * d1w);
                prod2 = t2 * (d2w * d2w);
                if (prod1 == prod2) flags |= 2u;
                if (19u * prod1 <= 20u * prod2 && 20u * prod2 <= 21u * prod1) flags |= 4u;
                if (d2 < d1) {
                    if (t1 * d1w < t2 * d2w) flags |= 8u;
                    if (t2 * (d2w * (d2w * d2w)) < t1 * (d1w * (d1w * d1w))) flags |= 16u;
                }
                if (20u * (uint32_t)ze <= t1) flags |= 128u;
            }
            uint32_t aw = (uint32_t)a_rad, sw = (uint32_t)s_sep;
            uint32_t img_num = 400u * (aw * (aw * aw));
            uint32_t img_den = sw * (sw * sw);
            if (s_sep > 0 && 2u * (uint32_t)a_rad < (uint32_t)s_sep) {
                flags |= 32u;
                if (img_num <= img_den) flags |= 64u;
            }
            uint8_t *q = out_buf + i * 33;
            q[0] = flags;
            wr_u64(q + 1, (uint64_t)prod1);
            wr_u64(q + 9, (uint64_t)prod2);
            wr_u64(q + 17, (uint64_t)img_num);
            wr_u64(q + 25, (uint64_t)img_den);
        }
        if (frames > 0) {
            if (write_all(out_buf, frames * 33) != 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""

C_FLOAT_TEMPLATE = r"""
#include <math.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void wr_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)((v >> (8 * i)) & 0xFFu);
}
static int write_all(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4032], out_buf[9504];
    size_t carry = 0;
    const __FTYPE__ f4 = (__FTYPE__)4.0;
    const __FTYPE__ f20 = (__FTYPE__)20.0;
    const __FTYPE__ f100 = (__FTYPE__)100.0;
    const __FTYPE__ f1 = (__FTYPE__)1.0;
    const __FTYPE__ tol_1pct = f1 / f100;
    const __FTYPE__ tol_5pct = f1 / f20;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 14;
        size_t consumed = frames * 14;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; ++i) {
            const uint8_t *p = in_buf + i * 14;
            uint16_t mic1 = rd_u16(p), d1 = rd_u16(p + 2), mic2 = rd_u16(p + 4), d2 = rd_u16(p + 6);
            uint16_t a_rad = rd_u16(p + 8), s_sep = rd_u16(p + 10), ze = rd_u16(p + 12);
            uint32_t t1 = (uint32_t)mic1 + (uint32_t)d1;
            uint32_t t2 = (uint32_t)mic2 + (uint32_t)d2;
            uint8_t flags = 0;
            uint64_t prod1 = 0, prod2 = 0;
            if (d1 > 0 && d2 > 0 && t1 <= 65535u && t2 <= 65535u) {
                flags |= 1u;
                uint64_t d1q = (uint64_t)d1, d2q = (uint64_t)d2;
                prod1 = (uint64_t)t1 * (d1q * d1q);
                prod2 = (uint64_t)t2 * (d2q * d2q);
                __FTYPE__ ft1 = (__FTYPE__)t1, ft2 = (__FTYPE__)t2;
                __FTYPE__ r = (__FTYPE__)d1 / (__FTYPE__)d2;
                __FTYPE__ r2 = r * r;
                __FTYPE__ pred2 = ft1 * r2;
                if (ft2 == pred2) flags |= 2u;
                __FTYPE__ diff = ft2 >= pred2 ? (ft2 - pred2) : (pred2 - ft2);
                if (diff <= pred2 / f20) flags |= 4u;
                if (d2 < d1) {
                    __FTYPE__ pred1 = ft1 * r;
                    __FTYPE__ r3 = r2 * r;
                    __FTYPE__ pred3 = ft1 * r3;
                    if (pred1 < ft2) flags |= 8u;
                    if (ft2 < pred3) flags |= 16u;
                }
                if (((__FTYPE__)ze / ft1) <= tol_5pct) flags |= 128u;
            }
            uint64_t aq = (uint64_t)a_rad, sq = (uint64_t)s_sep;
            uint64_t img_num = 400u * (aq * (aq * aq));
            uint64_t img_den = sq * (sq * sq);
            if (s_sep > 0 && 2u * (uint32_t)a_rad < (uint32_t)s_sep) {
                flags |= 32u;
                __FTYPE__ u = (__FTYPE__)a_rad / (__FTYPE__)s_sep;
                __FTYPE__ u3 = (u * u) * u;
                if (f4 * u3 <= tol_1pct) flags |= 64u;
            }
            uint8_t *q = out_buf + i * 33;
            q[0] = flags;
            wr_u64(q + 1, prod1);
            wr_u64(q + 9, prod2);
            wr_u64(q + 17, img_num);
            wr_u64(q + 25, img_den);
        }
        if (frames > 0) {
            if (write_all(out_buf, frames * 33) != 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""


def _u32(v: int) -> int:
    return v & 0xFFFFFFFF


def _f32(v: float) -> float:
    return struct.unpack("<f", struct.pack("<f", v))[0]


def _expected_u32_stream(inp: bytes, exact_out: bytes) -> tuple[bytes, int, int]:
    out = bytearray()
    mismatches = 0
    flag_mismatches = 0
    n = len(inp) // IN_FRAME_BYTES
    for idx in range(n):
        mic1, d1, mic2, d2, a_rad, s_sep, ze = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        t1 = mic1 + d1
        t2 = mic2 + d2
        flags = 0
        prod1 = prod2 = 0
        if d1 > 0 and d2 > 0 and t1 <= 65535 and t2 <= 65535:
            flags |= 1
            prod1 = _u32(t1 * _u32(d1 * d1))
            prod2 = _u32(t2 * _u32(d2 * d2))
            if prod1 == prod2:
                flags |= 2
            if _u32(19 * prod1) <= _u32(20 * prod2) and _u32(20 * prod2) <= _u32(21 * prod1):
                flags |= 4
            if d2 < d1:
                if _u32(t1 * d1) < _u32(t2 * d2):
                    flags |= 8
                if _u32(t2 * _u32(d2 * _u32(d2 * d2))) < _u32(t1 * _u32(d1 * _u32(d1 * d1))):
                    flags |= 16
            if _u32(20 * ze) <= t1:
                flags |= 128
        img_num = _u32(400 * _u32(a_rad * _u32(a_rad * a_rad)))
        img_den = _u32(s_sep * _u32(s_sep * s_sep))
        if s_sep > 0 and 2 * a_rad < s_sep:
            flags |= 32
            if img_num <= img_den:
                flags |= 64
        frame = pack_output(flags, prod1, prod2, img_num, img_den)
        out.extend(frame)
        if frame != exact_out[idx * OUT_FRAME_BYTES : (idx + 1) * OUT_FRAME_BYTES]:
            mismatches += 1
        if flags != exact_out[idx * OUT_FRAME_BYTES]:
            flag_mismatches += 1
    return bytes(out), mismatches, flag_mismatches


def _expected_f32_stream(inp: bytes, exact_out: bytes) -> tuple[bytes, int, int]:
    out = bytearray()
    mismatches = 0
    flag_mismatches = 0
    n = len(inp) // IN_FRAME_BYTES
    f4 = _f32(4.0)
    f20 = _f32(20.0)
    f100 = _f32(100.0)
    f1 = _f32(1.0)
    tol_1pct = _f32(f1 / f100)
    tol_5pct = _f32(f1 / f20)
    for idx in range(n):
        mic1, d1, mic2, d2, a_rad, s_sep, ze = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        t1 = mic1 + d1
        t2 = mic2 + d2
        flags = 0
        prod1 = prod2 = 0
        if d1 > 0 and d2 > 0 and t1 <= 65535 and t2 <= 65535:
            flags |= 1
            prod1 = t1 * d1 * d1
            prod2 = t2 * d2 * d2
            ft1 = _f32(float(t1))
            ft2 = _f32(float(t2))
            r = _f32(_f32(float(d1)) / _f32(float(d2)))
            r2 = _f32(r * r)
            pred2 = _f32(ft1 * r2)
            if ft2 == pred2:
                flags |= 2
            diff = _f32(ft2 - pred2) if ft2 >= pred2 else _f32(pred2 - ft2)
            if diff <= _f32(pred2 / f20):
                flags |= 4
            if d2 < d1:
                pred1 = _f32(ft1 * r)
                r3 = _f32(r2 * r)
                pred3 = _f32(ft1 * r3)
                if pred1 < ft2:
                    flags |= 8
                if ft2 < pred3:
                    flags |= 16
            if _f32(_f32(float(ze)) / ft1) <= tol_5pct:
                flags |= 128
        img_num = 400 * (a_rad * a_rad * a_rad)
        img_den = s_sep * s_sep * s_sep
        if s_sep > 0 and 2 * a_rad < s_sep:
            flags |= 32
            u = _f32(_f32(float(a_rad)) / _f32(float(s_sep)))
            u3 = _f32(_f32(u * u) * u)
            if _f32(f4 * u3) <= tol_1pct:
                flags |= 64
        frame = pack_output(flags, prod1, prod2, img_num, img_den)
        out.extend(frame)
        if frame != exact_out[idx * OUT_FRAME_BYTES : (idx + 1) * OUT_FRAME_BYTES]:
            mismatches += 1
        if flags != exact_out[idx * OUT_FRAME_BYTES]:
            flag_mismatches += 1
    return bytes(out), mismatches, flag_mismatches


def _expected_f64_stream(inp: bytes, exact_out: bytes) -> tuple[bytes, int, int]:
    out = bytearray()
    mismatches = 0
    flag_mismatches = 0
    n = len(inp) // IN_FRAME_BYTES
    tol_1pct = 1.0 / 100.0
    tol_5pct = 1.0 / 20.0
    for idx in range(n):
        mic1, d1, mic2, d2, a_rad, s_sep, ze = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        t1 = mic1 + d1
        t2 = mic2 + d2
        flags = 0
        prod1 = prod2 = 0
        if d1 > 0 and d2 > 0 and t1 <= 65535 and t2 <= 65535:
            flags |= 1
            prod1 = t1 * d1 * d1
            prod2 = t2 * d2 * d2
            ft1 = float(t1)
            ft2 = float(t2)
            r = float(d1) / float(d2)
            r2 = r * r
            pred2 = ft1 * r2
            if ft2 == pred2:
                flags |= 2
            diff = (ft2 - pred2) if ft2 >= pred2 else (pred2 - ft2)
            if diff <= pred2 / 20.0:
                flags |= 4
            if d2 < d1:
                pred1 = ft1 * r
                r3 = r2 * r
                pred3 = ft1 * r3
                if pred1 < ft2:
                    flags |= 8
                if ft2 < pred3:
                    flags |= 16
            if (float(ze) / ft1) <= tol_5pct:
                flags |= 128
        img_num = 400 * (a_rad * a_rad * a_rad)
        img_den = s_sep * s_sep * s_sep
        if s_sep > 0 and 2 * a_rad < s_sep:
            flags |= 32
            u = float(a_rad) / float(s_sep)
            u3 = (u * u) * u
            if 4.0 * u3 <= tol_1pct:
                flags |= 64
        frame = pack_output(flags, prod1, prod2, img_num, img_den)
        out.extend(frame)
        if frame != exact_out[idx * OUT_FRAME_BYTES : (idx + 1) * OUT_FRAME_BYTES]:
            mismatches += 1
        if flags != exact_out[idx * OUT_FRAME_BYTES]:
            flag_mismatches += 1
    return bytes(out), mismatches, flag_mismatches


def _run_with_rss_harness(harness: Path, executable: Path, inp: bytes, tdir: Path) -> tuple[int, bytes, bytes, float, int]:
    rss_file = tdir / "rss.txt"
    t0 = time.perf_counter()
    res = subprocess.run([str(harness), str(rss_file), str(executable)], input=inp, capture_output=True, check=False)
    elapsed = time.perf_counter() - t0
    rss_kib = int(rss_file.read_text("ascii").strip())
    return res.returncode, res.stdout, res.stderr, elapsed, rss_kib


def _measure_python_worker_rss_kib(harness: Path, code: str, tdir: Path) -> int:
    rss_file = tdir / "py_rss.txt"
    res = subprocess.run([str(harness), str(rss_file), sys.executable, "-B", "-I", "-c", code],
                         capture_output=True, check=False)
    require(res.returncode == 0 and res.stderr == b"", f"Python RSS worker failed: rc={res.returncode}, err={res.stderr!r}")
    return int(rss_file.read_text("ascii").strip())


def benchmark(
    executable_scalar: Path,
    executable_o3: Path | None = None,
    repeats: int = 8,
    trials: int = 5,
) -> dict:
    """Measure Throughput (M frames/s & frames/s) AND Peak RSS (ru_maxrss KiB via fork+execve+wait4)
    across scalar ELF, O3 ELF, gcc -O2/-O3 C baselines (u64 exact, u32 wrap, f32, f64), and Python."""
    _require_x86_64_v3()
    corpus = build_corpus()
    workload_in = corpus["inp"] * repeats
    workload_out_exact = corpus["out"] * repeats
    total_frames = corpus["frames"] * repeats

    exp_u32_one, u32_mis_one, u32_flag_mis = _expected_u32_stream(corpus["inp"], corpus["out"])
    exp_f32_one, f32_mis_one, _ = _expected_f32_stream(corpus["inp"], corpus["out"])
    exp_f64_one, f64_mis_one, _ = _expected_f64_stream(corpus["inp"], corpus["out"])

    out: dict = {
        "platform": platform.release(),
        "machine": platform.machine(),
        "repeats": repeats,
        "trials": trials,
        "frames_per_trial": total_frames,
        "input_bytes_per_trial": len(workload_in),
        "output_bytes_per_trial": len(workload_out_exact),
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
        "rss_measurement_method": "fork+execve+wait4 ru_maxrss KiB (eliminates Python parent RSS floor)",
        "float_eval_note": (
            "IEEE-754 f32/f64 C baselines compiled with -ffp-contract=off using direct rational division "
            "r = d1/d2, pred2 = t1*r^2, |t2-pred2| <= pred2/20, pred1 < t2, t2 < pred3, 4*(a/s)^3 <= 1/100, "
            "and zero_err/t1 <= 1/20; exact u64 diagnostic fields emitted so mismatches isolate pure "
            "floating-point classification errors."
        ),
    }

    with TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        cc = shutil.which("gcc") or shutil.which("cc")
        require(cc is not None, "C compiler (gcc/cc) required for RSS harness and C baselines")

        harness_c = tdir / "rss_harness.c"
        rss_harness = tdir / "rss_harness"
        harness_c.write_text(C_RSS_HARNESS_SOURCE, encoding="utf-8")
        subprocess.run([cc, "-O2", str(harness_c), "-o", str(rss_harness)], check=True)

        def time_binary(exe: Path, expected_stdout: bytes, label: str) -> dict:
            rc_w, out_w, err_w, _, _ = _run_with_rss_harness(rss_harness, exe, workload_in, tdir)
            require(rc_w == 0 and err_w == b"", f"{label} warmup failed: rc={rc_w}, err={err_w!r}")
            require(out_w == expected_stdout, f"{label} warmup stdout mismatch")
            times: list[float] = []
            rss_vals: list[int] = []
            for _ in range(trials):
                rc, got_out, got_err, elapsed, rss_kib = _run_with_rss_harness(rss_harness, exe, workload_in, tdir)
                require(rc == 0 and got_err == b"", f"{label} trial failed: rc={rc}, err={got_err!r}")
                require(got_out == expected_stdout, f"{label} trial stdout mismatch")
                times.append(elapsed)
                rss_vals.append(rss_kib)
            med = statistics.median(times)
            return {
                "trials": trials,
                "frames_per_trial": total_frames,
                "median_ms": round(med * 1000.0, 3),
                "min_ms": round(min(times) * 1000.0, 3),
                "max_ms": round(max(times) * 1000.0, 3),
                "median_million_frames_per_sec": round((total_frames / med) / 1e6, 3),
                "median_frames_per_sec": round(total_frames / med, 1),
                "peak_rss_kib_median": int(statistics.median(rss_vals)),
                "peak_rss_kib_max": max(rss_vals),
            }

        out["verified_rattle_elf_scalar"] = time_binary(
            executable_scalar, workload_out_exact, "coulomb_io (o3=False)"
        )
        if executable_o3 is not None:
            out["verified_rattle_elf_o3_whole_program"] = time_binary(
                executable_o3, workload_out_exact, "coulomb_io.o3 (o3=True, whole_program=True)"
            )

        c_specs = [
            ("c_o2_u64_exact_stream", C_EXACT_U64_SOURCE, ["-O2"], workload_out_exact, 0, 0),
            ("c_o3_u64_exact_stream", C_EXACT_U64_SOURCE, ["-O3"], workload_out_exact, 0, 0),
            ("c_o2_u32_wrapping_stream", C_WRAPPING_U32_SOURCE, ["-O2"], exp_u32_one * repeats, u32_mis_one, u32_flag_mis),
            ("c_o2_f32_stream", C_FLOAT_TEMPLATE.replace("__FTYPE__", "float"), ["-O2", "-ffp-contract=off"], exp_f32_one * repeats, f32_mis_one, f32_mis_one),
            ("c_o2_f64_stream", C_FLOAT_TEMPLATE.replace("__FTYPE__", "double"), ["-O2", "-ffp-contract=off"], exp_f64_one * repeats, f64_mis_one, f64_mis_one),
        ]
        for name, src, flags, exp_out, mis_one, flag_mis in c_specs:
            src_path = tdir / f"{name}.c"
            bin_path = tdir / name
            src_path.write_text(src, encoding="utf-8")
            subprocess.run([cc, *flags, str(src_path), "-o", str(bin_path)], check=True)
            stats = time_binary(bin_path, exp_out, name)
            stats["mismatched_frames_in_single_corpus"] = mis_one
            stats["flag_mismatches_in_single_corpus"] = flag_mis
            out[name] = stats

        # Python in-process references (1x corpus = 65,792 frames) + isolated child Peak RSS.
        specs = _corpus_specs()
        f64_single = [
            unpack_output(exp_f64_one[OUT_FRAME_BYTES * i : OUT_FRAME_BYTES * (i + 1)])
            for i in range(corpus["frames"])
        ]
        exact_single = [
            unpack_output(corpus["out"][OUT_FRAME_BYTES * i : OUT_FRAME_BYTES * (i + 1)])
            for i in range(corpus["frames"])
        ]

        def py_f64_run():
            res = []
            tol_1pct = 1.0 / 100.0
            tol_5pct = 1.0 / 20.0
            for mic1, d1, mic2, d2, a_rad, s_sep, ze in specs:
                t1 = mic1 + d1
                t2 = mic2 + d2
                flags = 0
                prod1 = prod2 = 0
                if d1 > 0 and d2 > 0 and t1 <= 65535 and t2 <= 65535:
                    flags |= 1
                    prod1 = t1 * d1 * d1
                    prod2 = t2 * d2 * d2
                    ft1, ft2 = float(t1), float(t2)
                    r = float(d1) / float(d2)
                    r2 = r * r
                    pred2 = ft1 * r2
                    if ft2 == pred2:
                        flags |= 2
                    diff = (ft2 - pred2) if ft2 >= pred2 else (pred2 - ft2)
                    if diff <= pred2 / 20.0:
                        flags |= 4
                    if d2 < d1:
                        pred1 = ft1 * r
                        r3 = r2 * r
                        pred3 = ft1 * r3
                        if pred1 < ft2:
                            flags |= 8
                        if ft2 < pred3:
                            flags |= 16
                    if (float(ze) / ft1) <= tol_5pct:
                        flags |= 128
                img_num = 400 * (a_rad * a_rad * a_rad)
                img_den = s_sep * s_sep * s_sep
                if s_sep > 0 and 2 * a_rad < s_sep:
                    flags |= 32
                    u = float(a_rad) / float(s_sep)
                    u3 = (u * u) * u
                    if 4.0 * u3 <= tol_1pct:
                        flags |= 64
                res.append((flags, prod1, prod2, img_num, img_den))
            return res

        warm_f64 = py_f64_run()
        require(warm_f64 == f64_single, "Python f64 warmup mismatch")
        py_f64_samples = []
        for _ in range(trials):
            t0 = time.perf_counter()
            got = py_f64_run()
            py_f64_samples.append(time.perf_counter() - t0)
            require(got == f64_single, "Python f64 trial mismatch")
        py_f64_med = statistics.median(py_f64_samples)
        py_f64_rss = _measure_python_worker_rss_kib(
            rss_harness,
            f"import sys; sys.path.insert(0, {str(Path(__file__).resolve().parent)!r}); "
            "import replay_coulomb_io as m; "
            "inp = m.build_corpus_input_only(); "
            "m._expected_f64_stream(inp, bytes(len(inp) // 14 * 33))\n",
            tdir,
        )
        out["python_f64_in_process"] = {
            "trials": trials,
            "frames_per_trial": corpus["frames"],
            "median_ms": round(py_f64_med * 1000.0, 3),
            "median_million_frames_per_sec": round((corpus["frames"] / py_f64_med) / 1e6, 4),
            "mismatched_frames_in_single_corpus": f64_mis_one,
            "peak_rss_kib": py_f64_rss,
        }

        def py_frac_run():
            return [exact_coulomb_fraction(*sp) for sp in specs]

        warm_frac = py_frac_run()
        require(warm_frac == exact_single, "Python Fraction warmup mismatch")
        py_frac_samples = []
        for _ in range(3):
            t0 = time.perf_counter()
            got = py_frac_run()
            py_frac_samples.append(time.perf_counter() - t0)
            require(got == exact_single, "Python Fraction trial mismatch")
        py_frac_med = statistics.median(py_frac_samples)
        py_frac_rss = _measure_python_worker_rss_kib(
            rss_harness,
            f"import sys; sys.path.insert(0, {str(Path(__file__).resolve().parent)!r}); "
            "import replay_coulomb_io as m; m.build_corpus()\n",
            tdir,
        )
        out["python_fraction_in_process"] = {
            "trials": 3,
            "frames_per_trial": corpus["frames"],
            "median_ms": round(py_frac_med * 1000.0, 3),
            "median_million_frames_per_sec": round((corpus["frames"] / py_frac_med) / 1e6, 5),
            "mismatched_frames_in_single_corpus": 0,
            "peak_rss_kib": py_frac_rss,
        }

    return out


class _ReplayArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(64, f"{self.prog}: error: {message}\n")


def main(argv=None):
    parser = _ReplayArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Compiled coulomb_io (o3=False) ELF")
    parser.add_argument("--o3-executable", type=Path, help="Compiled coulomb_io.o3 (o3=True, whole_program=True) ELF")
    parser.add_argument("--expected-sha256", help="Expected SHA-256 of scalar ELF")
    parser.add_argument("--expected-o3-sha256", help="Expected SHA-256 of O3 ELF")
    parser.add_argument("--benchmark", action="store_true", help="Also run Throughput + Peak RSS benchmark")
    parser.add_argument("--repeats", type=int, default=8, help="Corpus repetitions per benchmark trial")
    parser.add_argument("--trials", type=int, default=5, help="Timed trials per implementation")
    parser.add_argument("--output", type=Path, help="Optional JSON output path")
    args = parser.parse_args(argv)

    rep_s = check(args.executable, args.expected_sha256)
    result: dict = {"replay": rep_s}
    if args.o3_executable is not None:
        rep_o = check(args.o3_executable, args.expected_o3_sha256)
        require(
            rep_s["transcript_sha256"] == rep_o["transcript_sha256"]
            and rep_s["corpus_output_sha256"] == rep_o["corpus_output_sha256"],
            "Dual-profile scalar vs O3 replay transcripts diverged!",
        )
        result["replay_o3"] = rep_o
        result["dual_profile_byte_identical"] = True
    if args.benchmark:
        result["benchmark"] = benchmark(
            args.executable,
            executable_o3=args.o3_executable,
            repeats=args.repeats,
            trials=args.trials,
        )
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
