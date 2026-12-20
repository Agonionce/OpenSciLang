"""Stage 3 dual-profile Kirchhoff's Circuit Laws & Wheatstone Bridge replay,
Kirchhoff 1845 Annalen Bd. 64 historical witness verification, PR #476 Finding #5
closure checks, 65,792-frame corpus oracle, odd-chunk OS pipe / truncation / /dev/full
checks, and Throughput + Peak RSS benchmarks for `kirchhoff_io` (`o3=False`) and
`kirchhoff_io.o3` (`o3=True, whole_program=True`).

Every frame is validated independently against Python `fractions.Fraction` exact rational
Kirchhoff equations (`I_k = i_k / denom`, `E = emf / denom`, `w1 / w2 == w3 / w4`),
without pre-clearing denominators. All checks use explicit runtime validation (zero bare
`assert`) so behavior is byte-identical under `python3 -B -I` and `python3 -B -I -O`.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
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


IN_FRAME_BYTES = 40
OUT_FRAME_BYTES = 33
CURATED_FRAMES = 256
STRESS_FRAMES = 65536
TOTAL_CORPUS_FRAMES = CURATED_FRAMES + STRESS_FRAMES  # 65,792

FLAG_VALID_PARAMS = 0x01
FLAG_KCL_OK = 0x02
FLAG_KVL_OK = 0x04
FLAG_BATTERY_OK = 0x08
FLAG_BALANCED_RAT = 0x10
FLAG_STRICT_NULL_BAL = 0x20
FLAG_WRONG_SIGN_DIFF = 0x40


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises the x86-64-v3 flags (avx2, bmi1, bmi2)
    used by the compiled Rattle ELFs (`kirchhoff_io.elf` and `kirchhoff_io_o3.elf`)."""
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
    ib: int, i1: int, i2: int, i3: int, i4: int, i5: int,
    denom: int, rb: int,
    w1: int, w2: int, w3: int, w4: int, w5: int,
    emf: int,
) -> bytes:
    return struct.pack(
        "<6h2H5Ii",
        ib, i1, i2, i3, i4, i5,
        denom, rb,
        w1, w2, w3, w4, w5,
        emf,
    )


def unpack_input(chunk: bytes) -> tuple[int, ...]:
    require(len(chunk) == IN_FRAME_BYTES, f"Expected {IN_FRAME_BYTES}-byte input frame")
    return struct.unpack("<6h2H5Ii", chunk)


def pack_output(flags: int, l1: int, l2: int, l2w: int, bat: int) -> bytes:
    return struct.pack("<B4q", flags, l1, l2, l2w, bat)


def unpack_output(chunk: bytes) -> tuple[int, int, int, int, int]:
    require(len(chunk) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES}-byte output frame")
    return struct.unpack("<B4q", chunk)


def exact_kirchhoff_fraction(
    ib: int, i1: int, i2: int, i3: int, i4: int, i5: int,
    denom: int, rb: int,
    w1: int, w2: int, w3: int, w4: int, w5: int,
    emf: int,
) -> tuple[int, int, int, int, int]:
    """Independent exact rational oracle directly in Python `fractions.Fraction`.

    Evaluates all 4 KCL nodes, both inner KVL loops (+I5*w5), battery KVL,
    Wheatstone balance ratio `w1/w2 == w3/w4`, null-galvanometer theorem, and
    wrong-sign Loop-2 discrepancy directly on rational currents `I_k = i_k / denom`.
    """
    l1 = i1 * w1 + i5 * w5 - i3 * w3
    l2 = i2 * w2 + i5 * w5 - i4 * w4
    l2w = i2 * w2 - i5 * w5 - i4 * w4
    bat = i1 * w1 - i2 * w2 + ib * rb - emf

    res5_ok = w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0 and w5 > 0
    valid_params = denom > 0 and res5_ok and ib != 0

    if denom > 0:
        Ib = Fraction(ib, denom)
        I1 = Fraction(i1, denom)
        I2 = Fraction(i2, denom)
        I3 = Fraction(i3, denom)
        I4 = Fraction(i4, denom)
        I5 = Fraction(i5, denom)
        E = Fraction(emf, denom)

        kcl_rat = (
            (I1 + I2 - I5 == 0)
            and (I3 + I4 + I5 == 0)
            and (Ib - I1 - I3 == 0)
            and (Ib + I2 + I4 == 0)
        )
        l1_rat = I1 * w1 + I5 * w5 - I3 * w3
        l2_rat = I2 * w2 + I5 * w5 - I4 * w4
        l2w_rat = I2 * w2 - I5 * w5 - I4 * w4
        bat_rat = I1 * w1 - I2 * w2 + Ib * rb

        kcl_ok = valid_params and kcl_rat
        kvl_ok = valid_params and (l1_rat == 0) and (l2_rat == 0)
        bat_ok = valid_params and (bat_rat == E)
        bal_ok = res5_ok and (Fraction(w1, w2) == Fraction(w3, w4))
        null_bal = kcl_ok and kvl_ok and (I5 == 0)
        wrong_diff = valid_params and (l2w_rat != l2_rat)

        # Cross-check the proved bidirectional Wheatstone theorem on every consistent state:
        if kcl_ok and kvl_ok:
            require(
                (I5 == 0) == bal_ok,
                f"Bidirectional Wheatstone theorem mismatch on {(ib, i1, i2, i3, i4, i5, denom, w1, w2, w3, w4, w5)}",
            )
    else:
        kcl_ok = False
        kvl_ok = False
        bat_ok = False
        bal_ok = False
        null_bal = False
        wrong_diff = False

    flags = (
        (FLAG_VALID_PARAMS if valid_params else 0)
        | (FLAG_KCL_OK if kcl_ok else 0)
        | (FLAG_KVL_OK if kvl_ok else 0)
        | (FLAG_BATTERY_OK if bat_ok else 0)
        | (FLAG_BALANCED_RAT if bal_ok else 0)
        | (FLAG_STRICT_NULL_BAL if null_bal else 0)
        | (FLAG_WRONG_SIGN_DIFF if wrong_diff else 0)
    )
    return flags, l1, l2, l2w, bat


def solve_wheatstone_exact(
    w1: int, w2: int, w3: int, w4: int, w5: int, rb: int = 1, emf_v: Fraction = Fraction(2)
) -> tuple[int, int, int, int, int, int, int, int, int, int, int, int, int, int] | None:
    """Solve exact rational Kirchhoff bridge currents for positive resistors `(w1..w5, rb, emf_v)`
    and clear to exact common integer denominator `denom` if it fits wire types."""
    g1, g2, g3, g4, g5 = Fraction(1, w1), Fraction(1, w2), Fraction(1, w3), Fraction(1, w4), Fraction(1, w5)
    # Nodes A, C, D with V_B = 0.
    if rb > 0:
        gb = Fraction(1, rb)
        M = [
            [g1 + g3 + gb, -g1, -g3],
            [-g1, g1 + g2 + g5, -g5],
            [-g3, -g5, g3 + g4 + g5],
        ]
        rhs = [emf_v * gb, Fraction(0), Fraction(0)]
        for c in range(3):
            piv = M[c][c]
            for r in range(3):
                if r != c:
                    fac = M[r][c] / piv
                    M[r] = [a - fac * b for a, b in zip(M[r], M[c])]
                    rhs[r] -= fac * rhs[c]
        vA, vC, vD = rhs[0] / M[0][0], rhs[1] / M[1][1], rhs[2] / M[2][2]
        Ib = (emf_v - vA) * gb
    else:
        vA = emf_v
        M = [
            [g1 + g2 + g5, -g5],
            [-g5, g3 + g4 + g5],
        ]
        rhs = [vA * g1, vA * g3]
        det = M[0][0] * M[1][1] - M[0][1] * M[1][0]
        vC = (rhs[0] * M[1][1] - M[0][1] * rhs[1]) / det
        vD = (M[0][0] * rhs[1] - rhs[0] * M[1][0]) / det
        Ib = (vA - vC) * g1 + (vA - vD) * g3

    I1 = (vA - vC) * g1
    I2 = -vC * g2
    I3 = (vA - vD) * g3
    I4 = -vD * g4
    I5 = (vC - vD) * g5

    rats = (Ib, I1, I2, I3, I4, I5, emf_v)
    denom = 1
    for q in rats:
        denom = math.lcm(denom, q.denominator)
    vals = [int(q * denom) for q in rats]
    ib, i1, i2, i3, i4, i5, emf_num = vals
    if not (1 <= denom <= 65535):
        return None
    if not all(-32768 <= v <= 32767 for v in (ib, i1, i2, i3, i4, i5)):
        return None
    if not (-2147483648 <= emf_num <= 2147483647):
        return None
    return (ib, i1, i2, i3, i4, i5, denom, rb, w1, w2, w3, w4, w5, emf_num)


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _curated_specs() -> list[tuple[int, ...]]:
    """Build 256 curated historical Kirchhoff 1845, PR #476 Finding #5, i32 wrap, and f32/f64 witnesses."""
    specs: list[tuple[int, ...]] = []

    # 0: Kirchhoff 1845 Annalen Bd. 64 balanced bridge: w=(10,20,15,30,5), E=2V, r=1Ohm, denom=95 -> flags=0x3F
    specs.append((10, 6, -6, 4, -4, 0, 95, 1, 10, 20, 15, 30, 5, 190))
    # 1: Kirchhoff 1845 unbalanced w2=21: denom=3203, loop2_wrong_res=-30 (-30/3203 V) -> flags=0x4F
    specs.append((331, 198, -195, 133, -136, 3, 3203, 1, 10, 21, 15, 30, 5, 6406))
    # 2: Arrow-transcription flip trap (i2=+6 instead of -6): node C = 12/95 A != 0
    specs.append((10, 6, 6, 4, -4, 0, 95, 1, 10, 20, 15, 30, 5, 190))
    # 3: Single-loop Ohm reduction witness: K=10V, w=2+3=5Ohm, I=2A (symmetric balanced bridge, rb=0)
    specs.append((4, 2, -2, 2, -2, 0, 1, 0, 2, 3, 2, 3, 5, 10))

    # 4..10: PR #476 Finding #5 strict rejection witnesses
    specs.append((10, 6, -6, 4, -4, 0, 95, 1, 0, 0, 0, 0, 0, 190))      # vacuous w=(0,0,0,0,0) -> 0x00
    specs.append((10, 6, -6, 4, -4, 0, 95, 1, 10, 20, 15, 30, 0, 190))  # shorted w5=0 -> 0x00
    specs.append((10, 6, -6, 4, -4, 0, 95, 1, 0, 20, 0, 30, 5, 190))    # zero arms w1=w3=0 -> 0x00
    specs.append((10, 6, -6, 4, -4, 0, 95, 1, 10, 0, 15, 0, 5, 190))    # zero arms w2=w4=0 -> 0x00
    specs.append((0, 0, 0, 0, 0, 0, 1, 1, 10, 21, 15, 30, 5, 0))        # zero-current unbalanced -> 0x00
    specs.append((0, 0, 0, 0, 0, 0, 1, 1, 10, 20, 15, 30, 5, 0))        # zero-current balanced -> 0x10 only
    specs.append((10, 6, -6, 4, -4, 0, 0, 1, 10, 20, 15, 30, 5, 190))   # zero denom -> 0x00

    # 11..15: i32 wrap-to-zero (-2^32) and extreme i64/u32 signed witnesses
    # Exact -2^32 on Loop 1: -32768*65535 + (-32768)*65535 - 2*32768 = -4,294,967,296 (wraps to 0 in 32-bit!)
    specs.append((-32766, -32768, 0, 2, 32766, -32768, 1, 1, 65535, 1, 32768, 1, 65535, 0))
    # Exact -2^32 on BOTH Loop 1 and Loop 2 simultaneously!
    specs.append((1, -32768, -32768, 2, 2, -32768, 1, 1, 65535, 65535, 32768, 32768, 65535, 0))
    # Exact +2^32 wrap on Loop 1: 32767*65536 + 32767*65536 - (-2)*65536 = 65536 * 65536 = +4,294,967,296!
    specs.append((32765, 32767, 0, -2, -32765, 32767, 1, 1, 65536, 1, 65536, 1, 65536, 0))
    # Extreme u32::MAX resistors with i16::MIN/MAX currents (near 2^49 signed i64 residual)
    specs.append((-32768, -32768, 32767, 32767, -32768, -32768, 65535, 65535,
                  4294967295, 4294967295, 4294967295, 4294967295, 4294967295, -2147483648))
    specs.append((32767, 32767, -32768, -32768, 32767, 32767, 65535, 65535,
                  4294967295, 4294967295, 4294967295, 4294967295, 4294967295, 2147483647))

    # 16..27: IEEE-754 f64 AND f32 Wheatstone false-positive witnesses (unbalanced in Q, equal in f64/f32!)
    for shift in (27, 28, 29, 30, 31):
        base = 1 << shift
        specs.append((1, 1, -1, 0, 0, 0, 1, 1, base + 1, base, base + 3, base + 2, 5, 0))
        specs.append((1, 1, -1, 0, 0, 0, 1, 1, base + 5, base + 4, base + 7, base + 6, 5, 0))
    # f32 false positives at smaller scales (2^13..2^16)
    for base in (8192, 16384):
        specs.append((1, 1, -1, 0, 0, 0, 1, 1, base + 1, base, base + 3, base + 2, 5, 0))

    # 28..75: Exact rational Kirchhoff bridge sweep across w2 = 1..50 (balanced & unbalanced)
    for w2 in range(1, 55):
        solved = solve_wheatstone_exact(10, w2, 15, 30, 5, rb=1, emf_v=Fraction(2))
        if solved is not None and len(specs) < 84:
            specs.append(solved)

    # 84..140: Exact balanced bridges at diverse scales (including large u32 common multiples)
    for k in range(1, 30):
        w1, w2, w3, w4, w5 = 3 * k, 5 * k, 6 * k, 10 * k, 7 * k
        solved = solve_wheatstone_exact(w1, w2, w3, w4, w5, rb=1, emf_v=Fraction(3))
        if solved is not None and len(specs) < 120:
            specs.append(solved)
    # Exact balanced bridges at u32 scale (> 2^27, testing exact u64 cross-product)
    for mult in (10000000, 30000000, 70000000, 100000000, 110000000):
        # Balanced with i5=0, i1=3, i2=-3, i3=2, i4=-2, ib=5, w=(2*m, 4*m, 3*m, 6*m, m), rb=0, emf=18*m
        if 6 * mult <= 0xFFFFFFFF and 18 * mult <= 0x7FFFFFFF:
            specs.append((5, 3, -3, 2, -2, 0, 1, 0, 2 * mult, 4 * mult, 3 * mult, 6 * mult, mult, 18 * mult))
            specs.append((5, 3, -3, 2, -2, 0, 1, 0, 2 * mult, 4 * mult + 1, 3 * mult, 6 * mult, mult, 18 * mult))

    # Fill remainder up to exactly CURATED_FRAMES = 256 with negative excitation, sign-flipped,
    # non-dyadic denominator, and KCL-broken/KVL-broken edge cases.
    rng = 0x51A1C4C4B01D2026
    while len(specs) < CURATED_FRAMES:
        idx = len(specs)
        rng, r1 = _splitmix64(rng)
        rng, r2 = _splitmix64(rng)
        if idx % 4 == 0:
            # Negative EMF / reversed battery current exact bridge
            w1 = 2 + (r1 % 17)
            w2 = 2 + ((r1 >> 8) % 19)
            w3 = 2 + ((r1 >> 16) % 17)
            w4 = 2 + ((r1 >> 24) % 19)
            w5 = 1 + ((r1 >> 32) % 11)
            solved = solve_wheatstone_exact(w1, w2, w3, w4, w5, rb=1 + (r2 % 3), emf_v=Fraction(-2))
            if solved is not None:
                specs.append(solved)
                continue
        if idx % 4 == 1:
            # Exact balanced KCL+KVL with reversed battery current and non-dyadic denom
            d = int(3 + (r1 % 5000))
            k = int(1 + (r2 % 500))
            m1, m2 = int(1 + (r1 >> 16) % 20), int(1 + (r2 >> 16) % 20)
            # i1=m2, i2=-m2, i3=m1, i4=-m1, i5=0, ib=m1+m2; w=(m1*k, m1*k*2, m2*k, m2*k*2, 5)
            ib = -(m1 + m2)
            i1, i2, i3, i4, i5 = -m2, m2, -m1, m1, 0
            w1, w2, w3, w4, w5 = m1 * k, m1 * k * 2, m2 * k, m2 * k * 2, 5
            emf = i1 * w1 - i2 * w2 + ib * 1
            specs.append((ib, i1, i2, i3, i4, i5, d, 1, w1, w2, w3, w4, w5, emf))
            continue
        if idx % 4 == 2:
            # Break exactly one KCL node (Node A, C, or D) on Kirchhoff's balanced bridge
            di = 1 if (r1 & 1) == 0 else -1
            mode = int((r1 >> 1) % 3)
            ib, i1, i2, i3, i4, i5 = 10, 6, -6, 4, -4, 0
            if mode == 0:
                ib += di
            elif mode == 1:
                i1 += di
            else:
                i3 += di
            specs.append((ib, i1, i2, i3, i4, i5, 95, 1, 10, 20, 15, 30, 5, 190))
            continue
        # Otherwise near-balanced f64 pair with nonzero currents
        base = (1 << 27) + int(r1 & 0xFFFF)
        specs.append((10, 6, -6, 4, -4, 0, 95, 1, base + 1, base, base + 3, base + 2, 5, 190))

    require(len(specs) == CURATED_FRAMES, f"Expected {CURATED_FRAMES} curated frames, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, ...]]:
    """Deterministic 65,792-frame corpus (256 curated + 65,536 systematic/seeded stress frames)."""
    specs = _curated_specs()
    # Pre-cache 64 exact solved bridges (balanced & unbalanced) so 65,536 stress frames mix
    # exact physical solutions, f64/f32 ratio near-misses, i32 wrap traps, and random fuzz.
    solved_pool: list[tuple[int, ...]] = []
    for w1, w2, w3, w4, w5 in (
        (10, 20, 15, 30, 5),
        (10, 21, 15, 30, 5),
        (10, 19, 15, 30, 5),
        (6, 12, 9, 18, 4),
        (6, 13, 9, 18, 4),
        (7, 14, 11, 22, 3),
        (7, 15, 11, 22, 3),
        (5, 8, 10, 16, 2),
        (5, 9, 10, 16, 2),
        (12, 18, 8, 12, 7),
        (12, 17, 8, 12, 7),
        (4, 10, 6, 15, 5),
        (4, 11, 6, 15, 5),
        (9, 15, 3, 5, 6),
        (9, 16, 3, 5, 6),
        (14, 21, 10, 15, 9),
    ):
        for emf_v in (Fraction(2), Fraction(-2), Fraction(3), Fraction(5, 2)):
            s = solve_wheatstone_exact(w1, w2, w3, w4, w5, rb=1, emf_v=emf_v)
            if s is not None:
                solved_pool.append(s)
    require(len(solved_pool) >= 32, "Expected >= 32 exact solved bridge templates")

    rng = 0x1845A44A1E464513
    n_pool = len(solved_pool)
    for idx in range(STRESS_FRAMES):
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        bucket = idx & 7
        if bucket in (0, 1):
            # Exact physical bridge solution (with occasional resistance scaling & denom scaling)
            base_s = solved_pool[x % n_pool]
            scale_d = 1 + int((y & 7))
            if base_s[6] * scale_d <= 65535 and abs(base_s[13]) * 1 <= 2147483647:
                # Multiply denom only? No, keep I_k = i_k/denom exact by scaling denom AND scaling i_k, emf by scale_k!
                scale_k = 1 + int((y >> 4) & 3)
                if (
                    all(-32768 <= v * scale_k <= 32767 for v in base_s[:6])
                    and base_s[6] * scale_k <= 65535
                    and -2147483648 <= base_s[13] * scale_k <= 2147483647
                ):
                    specs.append((
                        base_s[0] * scale_k, base_s[1] * scale_k, base_s[2] * scale_k,
                        base_s[3] * scale_k, base_s[4] * scale_k, base_s[5] * scale_k,
                        base_s[6] * scale_k, base_s[7],
                        base_s[8], base_s[9], base_s[10], base_s[11], base_s[12],
                        base_s[13] * scale_k,
                    ))
                    continue
            specs.append(base_s)
        elif bucket == 2:
            # Perturbed Kirchhoff bridge (tests single-field KCL/KVL/battery rejection)
            base_s = list(solved_pool[x % n_pool])
            field = int((y) % 14)
            delta = 1 if ((y >> 8) & 1) == 0 else -1
            if field < 6:
                v = base_s[field] + delta
                base_s[field] = max(-32768, min(32767, v))
            elif field < 8:
                base_s[field] = max(0, min(65535, base_s[field] + delta))
            elif field < 13:
                base_s[field] = max(0, min(0xFFFFFFFF, base_s[field] + delta))
            else:
                base_s[field] = max(-2147483648, min(2147483647, base_s[field] + delta))
            specs.append(tuple(base_s))
        elif bucket == 3:
            # High-precision u32 Wheatstone ratio stress (balanced & near-balanced f64 traps)
            shift = 27 + int(x & 3)
            base = (1 << shift) + int((x >> 4) & 0xFFFFFF)
            if (y & 1) == 0 and base + 3 <= 0xFFFFFFFF:
                w1, w2, w3, w4 = base + 1, base, base + 3, base + 2
            else:
                # Exact balanced u32 quad: (a*k, b*k, a*m, b*m)
                a = 1 + int((x >> 8) & 0xFFF)
                b = 1 + int((x >> 20) & 0xFFF)
                k = 1 + int((y >> 8) & 0x7FFFF)
                m = 1 + int((y >> 28) & 0x7FFFF)
                w1, w2, w3, w4 = a * k, b * k, a * m, b * m
                if max(w1, w2, w3, w4) > 0xFFFFFFFF:
                    w1, w2, w3, w4 = a, b, a * 2, b * 2
            w5 = 1 + int((y >> 48) & 0xFFFF)
            ib = int(((x >> 32) & 0xFF) - 128) or 1
            specs.append((ib, ib, -ib, 0, 0, 0, 1 + int(x & 0xFF), 1, w1, w2, w3, w4, w5, 0))
        elif bucket == 4:
            # i32 overflow / wrap stress (large i16 * large u16/u32)
            i1 = -32768 if (x & 1) else 32767
            i3 = int(((x >> 1) & 0xFFFF) - 32768)
            i5 = -32768 if (x & 2) else 32767
            i2 = int(((y) & 0xFFFF) - 32768)
            i4 = int(((y >> 16) & 0xFFFF) - 32768)
            ib = int(((y >> 32) & 0xFFFF) - 32768)
            w1 = 1 + int((x >> 16) & 0xFFFFFFFF)
            w2 = 1 + int((y >> 16) & 0xFFFFFFFF)
            w3 = 1 + int((x >> 24) & 0xFFFFFFFF)
            w4 = 1 + int((y >> 24) & 0xFFFFFFFF)
            w5 = 1 + int((x >> 8) & 0xFFFFFFFF)
            emf = int(((x ^ y) & 0xFFFFFFFF) - 0x80000000)
            specs.append((ib, i1, i2, i3, i4, i5, 1 + int(y & 0xFFF), int((x >> 48) & 0xFFFF),
                          w1 & 0xFFFFFFFF or 1, w2 & 0xFFFFFFFF or 1, w3 & 0xFFFFFFFF or 1,
                          w4 & 0xFFFFFFFF or 1, w5 & 0xFFFFFFFF or 1, emf))
        elif bucket == 5:
            # Zero-guard / degenerate input stress (zeros in denom, ib, or any w1..w5)
            zmask = int(x & 0x7F)
            ib = 0 if (zmask & 1) else (1 + int((x >> 8) & 0xFF))
            denom = 0 if (zmask & 2) else (1 + int((x >> 16) & 0xFF))
            ws = [0 if (zmask & (4 << j)) else (1 + int((y >> (8 * j)) & 0xFF)) for j in range(5)]
            specs.append((ib, 0, 0, 0, 0, 0, denom, 1, ws[0], ws[1], ws[2], ws[3], ws[4], 0))
        else:
            # General full-range deterministic fuzz
            ib = int((x & 0xFFFF) - 32768)
            i1 = int(((x >> 16) & 0xFFFF) - 32768)
            i2 = int(((x >> 32) & 0xFFFF) - 32768)
            i3 = int(((x >> 48) & 0xFFFF) - 32768)
            i4 = int((y & 0xFFFF) - 32768)
            i5 = int(((y >> 16) & 0xFFFF) - 32768)
            denom = int((y >> 32) & 0xFFFF)
            rb = int((y >> 48) & 0xFFFF)
            w1 = int((x * 3) & 0xFFFF)
            w2 = int((y * 5) & 0xFFFF)
            w3 = int(((x ^ y) * 7) & 0xFFFF)
            w4 = int(((x + y) * 11) & 0xFFFF)
            w5 = int(((x >> 3) ^ (y >> 5)) & 0xFFFF)
            emf = int(((x ^ (y >> 1)) & 0xFFFFFFFF) - 0x80000000)
            specs.append((ib, i1, i2, i3, i4, i5, denom, rb, w1, w2, w3, w4, w5, emf))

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
        "valid_params": 0,
        "kcl_ok": 0,
        "kvl_ok": 0,
        "battery_ok": 0,
        "balanced_rat": 0,
        "strict_null_balanced": 0,
        "wrong_sign_diff": 0,
        "rejected_zero_or_unexcited": 0,
    }
    for sp in specs:
        in_parts.append(pack_input(*sp))
        flags, l1, l2, l2w, bat = exact_kirchhoff_fraction(*sp)
        out_parts.append(pack_output(flags, l1, l2, l2w, bat))
        if flags & FLAG_VALID_PARAMS:
            counts["valid_params"] += 1
        else:
            counts["rejected_zero_or_unexcited"] += 1
        if flags & FLAG_KCL_OK:
            counts["kcl_ok"] += 1
        if flags & FLAG_KVL_OK:
            counts["kvl_ok"] += 1
        if flags & FLAG_BATTERY_OK:
            counts["battery_ok"] += 1
        if flags & FLAG_BALANCED_RAT:
            counts["balanced_rat"] += 1
        if flags & FLAG_STRICT_NULL_BAL:
            counts["strict_null_balanced"] += 1
        if flags & FLAG_WRONG_SIGN_DIFF:
            counts["wrong_sign_diff"] += 1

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
    """Verify primary Kirchhoff 1845 Annalen Bd. 64 witnesses, PR #476 Finding #5 rejections,
    i32 wrap-to-zero witness, and f64 ratio false-positive witness against the live ELF."""
    named = [
        ("kirchhoff_1845_balanced_95", (10, 6, -6, 4, -4, 0, 95, 1, 10, 20, 15, 30, 5, 190)),
        ("kirchhoff_1845_unbalanced_w2_21_3203", (331, 198, -195, 133, -136, 3, 3203, 1, 10, 21, 15, 30, 5, 6406)),
        ("kirchhoff_1845_direction_flip_12_95", (10, 6, 6, 4, -4, 0, 95, 1, 10, 20, 15, 30, 5, 190)),
        ("kirchhoff_1845_ohm_single_loop", (4, 2, -2, 2, -2, 0, 1, 0, 2, 3, 2, 3, 5, 10)),
        ("pr476_vacuous_zero_resistors", (10, 6, -6, 4, -4, 0, 95, 1, 0, 0, 0, 0, 0, 190)),
        ("pr476_shorted_galvanometer_w5_0", (10, 6, -6, 4, -4, 0, 95, 1, 10, 20, 15, 30, 0, 190)),
        ("pr476_zero_current_unbalanced", (0, 0, 0, 0, 0, 0, 1, 1, 10, 21, 15, 30, 5, 0)),
        ("pr476_zero_current_balanced", (0, 0, 0, 0, 0, 0, 1, 1, 10, 20, 15, 30, 5, 0)),
        ("zero_denom_rejected", (10, 6, -6, 4, -4, 0, 0, 1, 10, 20, 15, 30, 5, 190)),
        ("i32_wrap_to_zero_neg_2_pow_32", (-32766, -32768, 0, 2, 32766, -32768, 1, 1, 65535, 1, 32768, 1, 65535, 0)),
        ("f64_u32_ratio_false_positive", (1, 1, -1, 0, 0, 0, 1, 1, (1 << 27) + 1, 1 << 27, (1 << 27) + 3, (1 << 27) + 2, 5, 0)),
    ]
    inp = b"".join(pack_input(*sp) for _, sp in named)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(named) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(named):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_kirchhoff_fraction(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "loop1_res": got[1],
            "loop2_res": got[2],
            "loop2_wrong_res": got[3],
            "battery_res": got[4],
        }

    # Assert key primary-source & PR #476 invariants explicitly
    require(records["kirchhoff_1845_balanced_95"]["flags_hex"] == "0x3f", "Balanced 1845 flags != 0x3f")
    require(records["kirchhoff_1845_unbalanced_w2_21_3203"]["flags_hex"] == "0x4f", "Unbalanced w2=21 flags != 0x4f")
    require(records["kirchhoff_1845_unbalanced_w2_21_3203"]["loop2_wrong_res"] == -30, "Wrong Loop-2 != -30")
    require(records["pr476_vacuous_zero_resistors"]["flags_hex"] == "0x00", "w=0 not rejected")
    require(records["pr476_shorted_galvanometer_w5_0"]["flags_hex"] == "0x00", "w5=0 not rejected")
    require(records["pr476_zero_current_unbalanced"]["flags_hex"] == "0x00", "zero-current unbalanced not rejected")
    require(records["pr476_zero_current_balanced"]["flags_hex"] == "0x10", "zero-current balanced flags != 0x10")
    require(records["zero_denom_rejected"]["flags_hex"] == "0x00", "denom=0 not rejected")
    require(records["i32_wrap_to_zero_neg_2_pow_32"]["loop1_res"] == -4294967296, "i32 wrap residual != -2^32")
    require((int(records["f64_u32_ratio_false_positive"]["flags_hex"], 16) & FLAG_BALANCED_RAT) == 0, "f64 trap accepted")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `kirchhoff_io` ELF."""
    _require_x86_64_v3()
    raw_elf = executable.read_bytes()
    elf_sha = sha256(raw_elf).hexdigest()
    if expected_sha256 is not None:
        require(elf_sha == expected_sha256, f"ELF SHA mismatch: {elf_sha} != {expected_sha256}")

    # 1. Empty stream -> exit 0, empty stdout/stderr
    rc0, out0, err0 = run_binary(executable, b"")
    require(rc0 == 0 and out0 == b"" and err0 == b"", f"Empty input failed: rc={rc0}")

    # 2. Primary historical & adversarial witnesses
    witness_summary = check_witnesses(executable)

    # 3. Full 65,792-frame corpus
    corpus = build_corpus()
    rc_c, out_c, err_c = run_binary(executable, corpus["inp"])
    require(rc_c == 0 and err_c == b"", f"Corpus failed: rc={rc_c}, err={err_c!r}")
    require(out_c == corpus["out"], "Full 65,792-frame corpus output mismatch against Fraction oracle")

    # 4. Odd-chunk OS pipe test spanning 40-byte frame & 4000-byte buffer boundaries (first 512 frames)
    pipe_n = 512
    pipe_in = corpus["inp"][: pipe_n * IN_FRAME_BYTES]
    pipe_exp = corpus["out"][: pipe_n * OUT_FRAME_BYTES]
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 7, 13, 39, 41, 100, 4001))
    require(pipe_out == pipe_exp, "Odd-chunk OS pipe streaming mismatch")

    # 5. All 39 truncation lengths (1..39): standalone AND after 3 valid frames -> exit 1
    prefix_in = corpus["inp"][: 3 * IN_FRAME_BYTES]
    prefix_exp = corpus["out"][: 3 * OUT_FRAME_BYTES]
    for rem in range(1, IN_FRAME_BYTES):
        rc_t1, out_t1, err_t1 = run_binary(executable, corpus["inp"][:rem])
        require(rc_t1 == 1 and out_t1 == b"" and err_t1 == b"", f"Standalone truncation {rem} failed: rc={rc_t1}")
        rc_t2, out_t2, err_t2 = run_binary(executable, prefix_in + corpus["inp"][:rem])
        require(rc_t2 == 1 and out_t2 == prefix_exp and err_t2 == b"", f"Prefixed truncation {rem} failed: rc={rc_t2}")

    # 6. /dev/full stdout write failure -> exit 2
    dev_full_checked = False
    if Path("/dev/full").exists():
        with open("/dev/full", "wb") as full_out:
            res_f = subprocess.run(
                [str(executable)],
                input=corpus["inp"][: 100 * IN_FRAME_BYTES],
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


# ---- C baselines (exact i64/u64, wrapping i32/u32, IEEE-754 f32, IEEE-754 f64) & RSS harness ----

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

C_EXACT_I64_SOURCE = r"""
#include <stdint.h>
#include <string.h>
#include <unistd.h>

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static int16_t rd_i16(const uint8_t *p) {
    return (int16_t)rd_u16(p);
}
static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static int32_t rd_i32(const uint8_t *p) {
    return (int32_t)rd_u32(p);
}
static void wr_i64(uint8_t *p, int64_t v) {
    uint64_t u = (uint64_t)v;
    for (int i = 0; i < 8; i++) p[i] = (uint8_t)((u >> (8 * i)) & 0xFFu);
}

static int write_all_fd(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000];
    uint8_t out_buf[3300];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 40;
        size_t consumed = frames * 40;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 40 * f;
            uint8_t *q = out_buf + 33 * f;
            int16_t ib = rd_i16(p + 0);
            int16_t i1 = rd_i16(p + 2);
            int16_t i2 = rd_i16(p + 4);
            int16_t i3 = rd_i16(p + 6);
            int16_t i4 = rd_i16(p + 8);
            int16_t i5 = rd_i16(p + 10);
            uint16_t denom = rd_u16(p + 12);
            uint16_t rb = rd_u16(p + 14);
            uint32_t w1 = rd_u32(p + 16);
            uint32_t w2 = rd_u32(p + 20);
            uint32_t w3 = rd_u32(p + 24);
            uint32_t w4 = rd_u32(p + 28);
            uint32_t w5 = rd_u32(p + 32);
            int32_t emf = rd_i32(p + 36);

            int64_t l1 = (int64_t)i1 * (int64_t)w1 + (int64_t)i5 * (int64_t)w5 - (int64_t)i3 * (int64_t)w3;
            int64_t l2 = (int64_t)i2 * (int64_t)w2 + (int64_t)i5 * (int64_t)w5 - (int64_t)i4 * (int64_t)w4;
            int64_t l2w = (int64_t)i2 * (int64_t)w2 - (int64_t)i5 * (int64_t)w5 - (int64_t)i4 * (int64_t)w4;
            int64_t bat = (int64_t)i1 * (int64_t)w1 - (int64_t)i2 * (int64_t)w2 + (int64_t)ib * (int64_t)rb - (int64_t)emf;

            int res5 = (w1 > 0 && w2 > 0 && w3 > 0 && w4 > 0 && w5 > 0);
            int valid = (denom > 0 && res5 && ib != 0);
            int kcl = valid
                && ((int32_t)i1 + (int32_t)i2 - (int32_t)i5 == 0)
                && ((int32_t)i3 + (int32_t)i4 + (int32_t)i5 == 0)
                && ((int32_t)ib - (int32_t)i1 - (int32_t)i3 == 0);
            int kvl = valid && (l1 == 0) && (l2 == 0);
            int bat_ok = valid && (bat == 0);
            int bal = (denom > 0 && res5 && ((uint64_t)w1 * (uint64_t)w4 == (uint64_t)w2 * (uint64_t)w3));
            int null_bal = kcl && kvl && (i5 == 0);
            int wrong_diff = valid && (l2w != l2);

            q[0] = (uint8_t)(
                (valid ? 1 : 0) | (kcl ? 2 : 0) | (kvl ? 4 : 0) | (bat_ok ? 8 : 0)
                | (bal ? 16 : 0) | (null_bal ? 32 : 0) | (wrong_diff ? 64 : 0)
            );
            wr_i64(q + 1, l1);
            wr_i64(q + 9, l2);
            wr_i64(q + 17, l2w);
            wr_i64(q + 25, bat);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 33) < 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""

C_WRAPPING_I32_SOURCE = r"""
#include <stdint.h>
#include <string.h>
#include <unistd.h>

static uint16_t rd_u16(const uint8_t *p) { return (uint16_t)p[0] | ((uint16_t)p[1] << 8); }
static int16_t rd_i16(const uint8_t *p) { return (int16_t)rd_u16(p); }
static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static int32_t rd_i32(const uint8_t *p) { return (int32_t)rd_u32(p); }
static void wr_i64(uint8_t *p, int64_t v) {
    uint64_t u = (uint64_t)v;
    for (int i = 0; i < 8; i++) p[i] = (uint8_t)((u >> (8 * i)) & 0xFFu);
}
static int write_all_fd(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000];
    uint8_t out_buf[3300];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 40;
        size_t consumed = frames * 40;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 40 * f;
            uint8_t *q = out_buf + 33 * f;
            int16_t ib = rd_i16(p + 0), i1 = rd_i16(p + 2), i2 = rd_i16(p + 4);
            int16_t i3 = rd_i16(p + 6), i4 = rd_i16(p + 8), i5 = rd_i16(p + 10);
            uint16_t denom = rd_u16(p + 12), rb = rd_u16(p + 14);
            uint32_t w1 = rd_u32(p + 16), w2 = rd_u32(p + 20), w3 = rd_u32(p + 24);
            uint32_t w4 = rd_u32(p + 28), w5 = rd_u32(p + 32);
            int32_t emf = rd_i32(p + 36);

            /* Naive 32-bit wrapping modular arithmetic (defined via uint32_t). */
            int32_t l1 = (int32_t)((uint32_t)(int32_t)i1 * w1 + (uint32_t)(int32_t)i5 * w5 - (uint32_t)(int32_t)i3 * w3);
            int32_t l2 = (int32_t)((uint32_t)(int32_t)i2 * w2 + (uint32_t)(int32_t)i5 * w5 - (uint32_t)(int32_t)i4 * w4);
            int32_t l2w = (int32_t)((uint32_t)(int32_t)i2 * w2 - (uint32_t)(int32_t)i5 * w5 - (uint32_t)(int32_t)i4 * w4);
            int32_t bat = (int32_t)((uint32_t)(int32_t)i1 * w1 - (uint32_t)(int32_t)i2 * w2 + (uint32_t)(int32_t)ib * (uint32_t)rb - (uint32_t)emf);

            int res5 = (w1 > 0 && w2 > 0 && w3 > 0 && w4 > 0 && w5 > 0);
            int valid = (denom > 0 && res5 && ib != 0);
            int kcl = valid
                && ((int32_t)i1 + (int32_t)i2 - (int32_t)i5 == 0)
                && ((int32_t)i3 + (int32_t)i4 + (int32_t)i5 == 0)
                && ((int32_t)ib - (int32_t)i1 - (int32_t)i3 == 0);
            int kvl = valid && (l1 == 0) && (l2 == 0);
            int bat_ok = valid && (bat == 0);
            int bal = (denom > 0 && res5 && ((uint32_t)(w1 * w4) == (uint32_t)(w2 * w3)));
            int null_bal = kcl && kvl && (i5 == 0);
            int wrong_diff = valid && (l2w != l2);

            q[0] = (uint8_t)(
                (valid ? 1 : 0) | (kcl ? 2 : 0) | (kvl ? 4 : 0) | (bat_ok ? 8 : 0)
                | (bal ? 16 : 0) | (null_bal ? 32 : 0) | (wrong_diff ? 64 : 0)
            );
            wr_i64(q + 1, (int64_t)l1);
            wr_i64(q + 9, (int64_t)l2);
            wr_i64(q + 17, (int64_t)l2w);
            wr_i64(q + 25, (int64_t)bat);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 33) < 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""

C_FLOAT_TEMPLATE = r"""
#include <stdint.h>
#include <string.h>
#include <unistd.h>

typedef __FTYPE__ real_t;

static uint16_t rd_u16(const uint8_t *p) { return (uint16_t)p[0] | ((uint16_t)p[1] << 8); }
static int16_t rd_i16(const uint8_t *p) { return (int16_t)rd_u16(p); }
static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static int32_t rd_i32(const uint8_t *p) { return (int32_t)rd_u32(p); }
static void wr_i64(uint8_t *p, int64_t v) {
    uint64_t u = (uint64_t)v;
    for (int i = 0; i < 8; i++) p[i] = (uint8_t)((u >> (8 * i)) & 0xFFu);
}
static int write_all_fd(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000];
    uint8_t out_buf[3300];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 40;
        size_t consumed = frames * 40;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 40 * f;
            uint8_t *q = out_buf + 33 * f;
            int16_t ib = rd_i16(p + 0), i1 = rd_i16(p + 2), i2 = rd_i16(p + 4);
            int16_t i3 = rd_i16(p + 6), i4 = rd_i16(p + 8), i5 = rd_i16(p + 10);
            uint16_t denom = rd_u16(p + 12), rb = rd_u16(p + 14);
            uint32_t w1 = rd_u32(p + 16), w2 = rd_u32(p + 20), w3 = rd_u32(p + 24);
            uint32_t w4 = rd_u32(p + 28), w5 = rd_u32(p + 32);
            int32_t emf = rd_i32(p + 36);

            int64_t l1_i = (int64_t)i1 * (int64_t)w1 + (int64_t)i5 * (int64_t)w5 - (int64_t)i3 * (int64_t)w3;
            int64_t l2_i = (int64_t)i2 * (int64_t)w2 + (int64_t)i5 * (int64_t)w5 - (int64_t)i4 * (int64_t)w4;
            int64_t l2w_i = (int64_t)i2 * (int64_t)w2 - (int64_t)i5 * (int64_t)w5 - (int64_t)i4 * (int64_t)w4;
            int64_t bat_i = (int64_t)i1 * (int64_t)w1 - (int64_t)i2 * (int64_t)w2 + (int64_t)ib * (int64_t)rb - (int64_t)emf;

            int res5 = (w1 > 0 && w2 > 0 && w3 > 0 && w4 > 0 && w5 > 0);
            int valid = (denom > 0 && res5 && ib != 0);
            int kcl = 0, kvl = 0, bat_ok = 0, bal = 0, null_bal = 0, wrong_diff = 0;
            if (denom > 0) {
                real_t d = (real_t)denom;
                real_t Ib = (real_t)ib / d;
                real_t I1 = (real_t)i1 / d;
                real_t I2 = (real_t)i2 / d;
                real_t I3 = (real_t)i3 / d;
                real_t I4 = (real_t)i4 / d;
                real_t I5 = (real_t)i5 / d;
                real_t E = (real_t)emf / d;
                real_t W1 = (real_t)w1, W2 = (real_t)w2, W3 = (real_t)w3, W4 = (real_t)w4, W5 = (real_t)w5;
                real_t l1_f = (I1 * W1 + I5 * W5) - I3 * W3;
                real_t l2_f = (I2 * W2 + I5 * W5) - I4 * W4;
                real_t l2w_f = (I2 * W2 - I5 * W5) - I4 * W4;
                real_t bat_f = (I1 * W1 - I2 * W2) + Ib * (real_t)rb;
                kcl = valid
                    && ((I1 + I2) - I5 == (real_t)0)
                    && ((I3 + I4) + I5 == (real_t)0)
                    && ((Ib - I1) - I3 == (real_t)0)
                    && ((Ib + I2) + I4 == (real_t)0);
                kvl = valid && (l1_f == (real_t)0) && (l2_f == (real_t)0);
                bat_ok = valid && (bat_f == E);
                bal = res5 && ((W1 / W2) == (W3 / W4));
                null_bal = kcl && kvl && (I5 == (real_t)0);
                wrong_diff = valid && (l2w_f != l2_f);
            }
            q[0] = (uint8_t)(
                (valid ? 1 : 0) | (kcl ? 2 : 0) | (kvl ? 4 : 0) | (bat_ok ? 8 : 0)
                | (bal ? 16 : 0) | (null_bal ? 32 : 0) | (wrong_diff ? 64 : 0)
            );
            wr_i64(q + 1, l1_i);
            wr_i64(q + 9, l2_i);
            wr_i64(q + 17, l2w_i);
            wr_i64(q + 25, bat_i);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 33) < 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""


def _s32(x: int) -> int:
    x &= 0xFFFFFFFF
    return x - 0x100000000 if x >= 0x80000000 else x


def _expected_i32_stream(inp: bytes, exact_out: bytes) -> tuple[bytes, int]:
    out = bytearray()
    mismatches = 0
    n = len(inp) // IN_FRAME_BYTES
    for idx in range(n):
        ib, i1, i2, i3, i4, i5, denom, rb, w1, w2, w3, w4, w5, emf = unpack_input(
            inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES]
        )
        l1 = _s32((i1 * w1) + (i5 * w5) - (i3 * w3))
        l2 = _s32((i2 * w2) + (i5 * w5) - (i4 * w4))
        l2w = _s32((i2 * w2) - (i5 * w5) - (i4 * w4))
        bat = _s32((i1 * w1) - (i2 * w2) + (ib * rb) - emf)
        res5 = w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0 and w5 > 0
        valid = denom > 0 and res5 and ib != 0
        kcl = valid and (i1 + i2 - i5 == 0) and (i3 + i4 + i5 == 0) and (ib - i1 - i3 == 0)
        kvl = valid and l1 == 0 and l2 == 0
        bat_ok = valid and bat == 0
        bal = denom > 0 and res5 and (((w1 * w4) & 0xFFFFFFFF) == ((w2 * w3) & 0xFFFFFFFF))
        null_bal = kcl and kvl and i5 == 0
        wrong_diff = valid and l2w != l2
        flags = (
            (1 if valid else 0) | (2 if kcl else 0) | (4 if kvl else 0) | (8 if bat_ok else 0)
            | (16 if bal else 0) | (32 if null_bal else 0) | (64 if wrong_diff else 0)
        )
        frame = pack_output(flags, l1, l2, l2w, bat)
        out.extend(frame)
        if frame != exact_out[idx * OUT_FRAME_BYTES : (idx + 1) * OUT_FRAME_BYTES]:
            mismatches += 1
    return bytes(out), mismatches


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _expected_f32_stream(inp: bytes, exact_out: bytes) -> tuple[bytes, int, int]:
    out = bytearray()
    mismatches = 0
    flag_mismatches = 0
    n = len(inp) // IN_FRAME_BYTES
    for idx in range(n):
        ib, i1, i2, i3, i4, i5, denom, rb, w1, w2, w3, w4, w5, emf = unpack_input(
            inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES]
        )
        l1_i = i1 * w1 + i5 * w5 - i3 * w3
        l2_i = i2 * w2 + i5 * w5 - i4 * w4
        l2w_i = i2 * w2 - i5 * w5 - i4 * w4
        bat_i = i1 * w1 - i2 * w2 + ib * rb - emf
        res5 = w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0 and w5 > 0
        valid = denom > 0 and res5 and ib != 0
        if denom > 0:
            d = _f32(float(denom))
            Ib = _f32(_f32(float(ib)) / d)
            I1 = _f32(_f32(float(i1)) / d)
            I2 = _f32(_f32(float(i2)) / d)
            I3 = _f32(_f32(float(i3)) / d)
            I4 = _f32(_f32(float(i4)) / d)
            I5 = _f32(_f32(float(i5)) / d)
            E = _f32(_f32(float(emf)) / d)
            W1, W2, W3, W4, W5 = _f32(float(w1)), _f32(float(w2)), _f32(float(w3)), _f32(float(w4)), _f32(float(w5))
            l1_f = _f32(_f32(_f32(I1 * W1) + _f32(I5 * W5)) - _f32(I3 * W3))
            l2_f = _f32(_f32(_f32(I2 * W2) + _f32(I5 * W5)) - _f32(I4 * W4))
            l2w_f = _f32(_f32(_f32(I2 * W2) - _f32(I5 * W5)) - _f32(I4 * W4))
            bat_f = _f32(_f32(_f32(I1 * W1) - _f32(I2 * W2)) + _f32(Ib * _f32(float(rb))))
            kcl = (
                valid
                and _f32(_f32(I1 + I2) - I5) == 0.0
                and _f32(_f32(I3 + I4) + I5) == 0.0
                and _f32(_f32(Ib - I1) - I3) == 0.0
                and _f32(_f32(Ib + I2) + I4) == 0.0
            )
            kvl = valid and l1_f == 0.0 and l2_f == 0.0
            bat_ok = valid and bat_f == E
            bal = res5 and (_f32(W1 / W2) == _f32(W3 / W4))
            null_bal = kcl and kvl and I5 == 0.0
            wrong_diff = valid and l2w_f != l2_f
        else:
            kcl = kvl = bat_ok = bal = null_bal = wrong_diff = False
        flags = (
            (1 if valid else 0) | (2 if kcl else 0) | (4 if kvl else 0) | (8 if bat_ok else 0)
            | (16 if bal else 0) | (32 if null_bal else 0) | (64 if wrong_diff else 0)
        )
        frame = pack_output(flags, l1_i, l2_i, l2w_i, bat_i)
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
    for idx in range(n):
        ib, i1, i2, i3, i4, i5, denom, rb, w1, w2, w3, w4, w5, emf = unpack_input(
            inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES]
        )
        l1_i = i1 * w1 + i5 * w5 - i3 * w3
        l2_i = i2 * w2 + i5 * w5 - i4 * w4
        l2w_i = i2 * w2 - i5 * w5 - i4 * w4
        bat_i = i1 * w1 - i2 * w2 + ib * rb - emf
        res5 = w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0 and w5 > 0
        valid = denom > 0 and res5 and ib != 0
        if denom > 0:
            d = float(denom)
            Ib, I1, I2, I3, I4, I5 = ib / d, i1 / d, i2 / d, i3 / d, i4 / d, i5 / d
            E = emf / d
            W1, W2, W3, W4, W5 = float(w1), float(w2), float(w3), float(w4), float(w5)
            l1_f = (I1 * W1 + I5 * W5) - I3 * W3
            l2_f = (I2 * W2 + I5 * W5) - I4 * W4
            l2w_f = (I2 * W2 - I5 * W5) - I4 * W4
            bat_f = (I1 * W1 - I2 * W2) + Ib * float(rb)
            kcl = (
                valid
                and ((I1 + I2) - I5 == 0.0)
                and ((I3 + I4) + I5 == 0.0)
                and ((Ib - I1) - I3 == 0.0)
                and ((Ib + I2) + I4 == 0.0)
            )
            kvl = valid and l1_f == 0.0 and l2_f == 0.0
            bat_ok = valid and bat_f == E
            bal = res5 and ((W1 / W2) == (W3 / W4))
            null_bal = kcl and kvl and I5 == 0.0
            wrong_diff = valid and l2w_f != l2_f
        else:
            kcl = kvl = bat_ok = bal = null_bal = wrong_diff = False
        flags = (
            (1 if valid else 0) | (2 if kcl else 0) | (4 if kvl else 0) | (8 if bat_ok else 0)
            | (16 if bal else 0) | (32 if null_bal else 0) | (64 if wrong_diff else 0)
        )
        frame = pack_output(flags, l1_i, l2_i, l2w_i, bat_i)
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
    across scalar ELF, O3 ELF, gcc -O2/-O3 C baselines (i64 exact, i32 wrap, f32, f64), and Python."""
    _require_x86_64_v3()
    corpus = build_corpus()
    workload_in = corpus["inp"] * repeats
    workload_out_exact = corpus["out"] * repeats
    total_frames = corpus["frames"] * repeats

    exp_i32_one, i32_mis_one = _expected_i32_stream(corpus["inp"], corpus["out"])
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
            "IEEE-754 f32/f64 C baselines compiled with -ffp-contract=off using rational current "
            "evaluation I_k = i_k / denom, left-associated KCL/KVL sums, and direct ratio w1/w2 == w3/w4."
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
            executable_scalar, workload_out_exact, "kirchhoff_io (o3=False)"
        )
        if executable_o3 is not None:
            out["verified_rattle_elf_o3_whole_program"] = time_binary(
                executable_o3, workload_out_exact, "kirchhoff_io.o3 (o3=True, whole_program=True)"
            )

        c_specs = [
            ("c_o2_i64_exact_stream", C_EXACT_I64_SOURCE, ["-O2"], workload_out_exact, 0),
            ("c_o3_i64_exact_stream", C_EXACT_I64_SOURCE, ["-O3"], workload_out_exact, 0),
            ("c_o2_i32_wrapping_stream", C_WRAPPING_I32_SOURCE, ["-O2"], exp_i32_one * repeats, i32_mis_one),
            ("c_o2_f32_stream", C_FLOAT_TEMPLATE.replace("__FTYPE__", "float"), ["-O2", "-ffp-contract=off"], exp_f32_one * repeats, f32_mis_one),
            ("c_o2_f64_stream", C_FLOAT_TEMPLATE.replace("__FTYPE__", "double"), ["-O2", "-ffp-contract=off"], exp_f64_one * repeats, f64_mis_one),
        ]
        for name, src, flags, exp_out, mis_one in c_specs:
            src_path = tdir / f"{name}.c"
            bin_path = tdir / name
            src_path.write_text(src, encoding="utf-8")
            subprocess.run([cc, *flags, str(src_path), "-o", str(bin_path)], check=True)
            stats = time_binary(bin_path, exp_out, name)
            stats["mismatched_frames_in_single_corpus"] = mis_one
            out[name] = stats

        # Python in-process references (1x corpus = 65,792 frames, no IPC) + clean isolated child Peak RSS.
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
            for ib, i1, i2, i3, i4, i5, denom, rb, w1, w2, w3, w4, w5, emf in specs:
                l1_i = i1 * w1 + i5 * w5 - i3 * w3
                l2_i = i2 * w2 + i5 * w5 - i4 * w4
                l2w_i = i2 * w2 - i5 * w5 - i4 * w4
                bat_i = i1 * w1 - i2 * w2 + ib * rb - emf
                res5 = w1 > 0 and w2 > 0 and w3 > 0 and w4 > 0 and w5 > 0
                valid = denom > 0 and res5 and ib != 0
                if denom > 0:
                    d = float(denom)
                    Ib, I1, I2, I3, I4, I5 = ib / d, i1 / d, i2 / d, i3 / d, i4 / d, i5 / d
                    E = emf / d
                    W1, W2, W3, W4, W5 = float(w1), float(w2), float(w3), float(w4), float(w5)
                    l1_f = (I1 * W1 + I5 * W5) - I3 * W3
                    l2_f = (I2 * W2 + I5 * W5) - I4 * W4
                    l2w_f = (I2 * W2 - I5 * W5) - I4 * W4
                    bat_f = (I1 * W1 - I2 * W2) + Ib * float(rb)
                    kcl = (
                        valid
                        and ((I1 + I2) - I5 == 0.0)
                        and ((I3 + I4) + I5 == 0.0)
                        and ((Ib - I1) - I3 == 0.0)
                        and ((Ib + I2) + I4 == 0.0)
                    )
                    kvl = valid and l1_f == 0.0 and l2_f == 0.0
                    bat_ok = valid and bat_f == E
                    bal = res5 and ((W1 / W2) == (W3 / W4))
                    null_bal = kcl and kvl and I5 == 0.0
                    wrong_diff = valid and l2w_f != l2_f
                else:
                    kcl = kvl = bat_ok = bal = null_bal = wrong_diff = False
                flags = (
                    (1 if valid else 0) | (2 if kcl else 0) | (4 if kvl else 0) | (8 if bat_ok else 0)
                    | (16 if bal else 0) | (32 if null_bal else 0) | (64 if wrong_diff else 0)
                )
                res.append((flags, l1_i, l2_i, l2w_i, bat_i))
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
            "import replay_kirchhoff_io as m; "
            "inp = m.build_corpus_input_only(); "
            "m._expected_f64_stream(inp, bytes(len(inp) // 40 * 33))\n",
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
            return [exact_kirchhoff_fraction(*sp) for sp in specs]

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
            "import replay_kirchhoff_io as m; m.build_corpus()\n",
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
    parser.add_argument("executable", type=Path, help="Compiled kirchhoff_io (o3=False) ELF")
    parser.add_argument("--o3-executable", type=Path, help="Compiled kirchhoff_io.o3 (o3=True, whole_program=True) ELF")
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
