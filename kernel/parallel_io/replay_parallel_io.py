#!/usr/bin/env python3
"""Independent exact `fractions.Fraction` replay, witness verifier, and dual-host
Throughput + Peak RSS benchmark suite for Stage 3 dual-profile `parallel_io`
(`parallel_io.elf` at o3=False and `parallel_io_o3.elf` at o3=True, whole_program=True;
Featured Task #20 `parallel-model`, OpenStax Vol. 2 §10.2 Eq. 10.3).

Wire protocol (little-endian, 10 B -> 33 B):
  Input  (<5H): r1, r2, r3, current, lead_r
  Output (<B4Q): flags, rp_num, rp_den, v_num, p_num
"""

from __future__ import annotations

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
import time


IN_STRUCT = struct.Struct("<5H")
OUT_STRUCT = struct.Struct("<B4Q")
IN_FRAME_BYTES = IN_STRUCT.size     # 10
OUT_FRAME_BYTES = OUT_STRUCT.size   # 33

FLAG_DEFINED = 0x01
FLAG_BOTH_POS = 0x02
FLAG_SINGLE_SHORT = 0x04
FLAG_INT_CLOSED = 0x08
FLAG_FLOOR_ZERO = 0x10
FLAG_SHARP4 = 0x20
FLAG_LEAD_VALID = 0x40
FLAG_THREE_SUB_UNIT = 0x80


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def has_avx2() -> bool:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        return False
    try:
        info = Path("/proc/cpuinfo").read_text("utf-8", errors="ignore")
    except OSError:
        return False
    for line in info.splitlines():
        if line.startswith("flags"):
            toks = set(line.split(":", 1)[1].split())
            return "avx2" in toks and "bmi1" in toks and "bmi2" in toks
    return False


def _require_x86_64_v3() -> None:
    require(
        sys.platform == "linux" and platform.machine() == "x86_64" and has_avx2(),
        "parallel_io compiled ELFs require x86-64-v3 Linux (AVX2 + BMI1/BMI2)",
    )


def pack_input(r1: int, r2: int, r3: int, current: int, lead_r: int) -> bytes:
    return IN_STRUCT.pack(r1, r2, r3, current, lead_r)


def pack_output(flags: int, rp_num: int, rp_den: int, v_num: int, p_num: int) -> bytes:
    return OUT_STRUCT.pack(flags, rp_num, rp_den, v_num, p_num)


def unpack_output(frame: bytes) -> tuple[int, int, int, int, int]:
    require(len(frame) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES} output bytes, got {len(frame)}")
    return OUT_STRUCT.unpack(frame)


def exact_parallel_fraction(
    r1: int, r2: int, r3: int, current: int, lead_r: int
) -> tuple[int, int, int, int, int]:
    """Independent exact `fractions.Fraction` oracle evaluating OpenStax Eq. 10.3,
    current divider, power conservation, short-circuit guard, and lead premise directly in Q."""
    if r1 + r2 == 0:
        return 0, 0, 0, 0, 0

    both_pos = (r1 > 0) and (r2 > 0)
    single_short = ((r1 == 0) and (r2 > 0)) or ((r1 > 0) and (r2 == 0))
    require(both_pos != single_short, "ParallelDefined dichotomy violated")

    rp_num = r1 * r2
    rp_den = r1 + r2
    v_num = current * rp_num
    p_num = (current * current) * rp_num

    if both_pos:
        inv_sum = Fraction(1, r1) + Fraction(1, r2)
        rp = Fraction(1, 1) / inv_sum
        require(rp == Fraction(rp_num, rp_den), "Harmonic formula diverged from reciprocal sum")
        require(rp < min(r1, r2), "Strict monotonicity R_p < min(R1, R2) violated")
        require(4 * rp <= (r1 + r2), "AM-HM bound 4*R_p <= R_s violated")
        v_rat = current * rp
        i1 = Fraction(current * r2, rp_den)
        i2 = Fraction(current * r1, rp_den)
        require(i1 + i2 == current and i1 * r1 == v_rat and i2 * r2 == v_rat, "Current divider law violated")
        p_rat = (current * current) * rp
        require(
            p_rat == Fraction(p_num, rp_den)
            and (v_rat * v_rat) / r1 + (v_rat * v_rat) / r2 == p_rat,
            "Power conservation law violated",
        )
        int_closed = rp.denominator == 1
        floor_zero = rp < Fraction(1, 1)
        sharp4 = (4 * rp) == Fraction(r1 + r2, 1)
        require(sharp4 == (r1 == r2), "AM-HM sharp equality iff r1 == r2 violated")
        if r3 > 0:
            rp3 = Fraction(1, 1) / (inv_sum + Fraction(1, r3))
            three_sub_unit = rp3 <= Fraction(1, 1)
        else:
            three_sub_unit = False
    else:
        require(rp_num == 0 and v_num == 0 and p_num == 0, "Single short must zero R_p, V, P")
        int_closed = False
        floor_zero = False
        sharp4 = False
        three_sub_unit = False

    lead_valid = lead_r == 0

    flags = (
        FLAG_DEFINED
        | (FLAG_BOTH_POS if both_pos else 0)
        | (FLAG_SINGLE_SHORT if single_short else 0)
        | (FLAG_INT_CLOSED if int_closed else 0)
        | (FLAG_FLOOR_ZERO if floor_zero else 0)
        | (FLAG_SHARP4 if sharp4 else 0)
        | (FLAG_LEAD_VALID if lead_valid else 0)
        | (FLAG_THREE_SUB_UNIT if three_sub_unit else 0)
    )
    return flags, rp_num, rp_den, v_num, p_num


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


NAMED_WITNESSES: list[tuple[str, tuple[int, int, int, int, int]]] = [
    ("canonical_resistors_3_6_3a", (3, 6, 0, 3, 0)),
    ("nonclosure_1_1_half_ohm", (1, 1, 0, 2, 0)),
    ("floor_zero_1_255_short_illusion", (1, 255, 0, 255, 0)),
    ("openstax_example_10_3_1_2_2", (1, 2, 2, 1, 0)),
    ("lead_resistance_premise_fail_3_6_1", (3, 6, 0, 3, 1)),
    ("single_short_left_0_6_3a", (0, 6, 0, 3, 0)),
    ("single_short_right_6_0_3a", (6, 0, 0, 3, 0)),
    ("double_short_0_0_rejected", (0, 0, 0, 3, 0)),
    ("f64_int_closed_fail_10_15", (10, 15, 0, 5, 0)),
    ("f64_am_hm_sharp4_fail_49_49", (49, 49, 0, 2, 0)),
    ("f64_three_branch_unit_fail_2_3_6", (2, 3, 6, 1, 0)),
    ("f32_am_hm_sharp4_fail_7_7", (7, 7, 0, 1, 0)),
    ("u16_voltage_wrap_first_2_129_255", (129, 255, 0, 2, 0)),
    ("u32_quartic_power_max_65535", (65535, 65535, 65535, 65535, 0)),
]


def _curated_specs() -> list[tuple[int, int, int, int, int]]:
    """Build 256 curated parallel-resistor, short-circuit, lead-resistance, u16/u32 wrap,
    f32, and IEEE-754 f64 reciprocal-drift witnesses."""
    specs: list[tuple[int, int, int, int, int]] = [sp for _, sp in NAMED_WITNESSES]

    # Classic textbook integer-closed & non-closed pairs + lead checks
    for tup in (
        (4, 12, 0, 4, 0),
        (5, 20, 0, 5, 0),
        (6, 12, 0, 3, 0),
        (12, 12, 0, 2, 0),
        (2, 2, 0, 1, 0),
        (2, 2, 2, 1, 0),
        (3, 3, 3, 3, 0),
        (4, 6, 0, 5, 0),
        (1, 254, 0, 255, 0),
        (16, 239, 0, 255, 0),
        (253, 255, 0, 255, 0),
        (255, 253, 0, 255, 0),
        (0, 1, 0, 0, 0),
        (1, 0, 0, 0, 0),
        (0, 65535, 65535, 65535, 0),
        (65535, 0, 65535, 65535, 1),
        (0, 0, 10, 0, 0),
        (0, 0, 65535, 65535, 1),
        (65535, 1, 0, 65535, 0),
        (1, 65535, 0, 65535, 0),
        (32768, 32768, 0, 1, 0),
        (60000, 60000, 60000, 50000, 0),
    ):
        specs.append(tup)

    # Dense f64 integer-closed reciprocal traps
    for r1, r2 in (
        (10, 15), (13, 156), (14, 182), (20, 30), (33, 88), (40, 60),
        (66, 176), (70, 126), (80, 120), (100, 150), (132, 352), (140, 252),
        (200, 300), (264, 704), (300, 450), (400, 600),
    ):
        specs.append((r1, r2, 0, 5, 0))
        specs.append((r2, r1, 0, 5, 1))

    # Dense f64 AM-HM sharp4 traps (r1 == r2)
    for r in (
        49, 93, 98, 99, 103, 105, 107, 117, 131, 147, 186, 196, 198, 206,
        210, 214, 234, 262, 294, 372, 392, 396, 412, 420,
    ):
        specs.append((r, r, 0, 3, 0))

    # Dense f32 AM-HM sharp4 traps (many pass f64, fail f32)
    for r in (7, 14, 21, 28, 29, 35, 41, 42, 43, 55, 56, 58, 63, 70, 82, 84):
        specs.append((r, r, 0, 2, 0))

    # Dense 3-branch exact-unit & near-unit triples (including f64 (2,3,6) & permutations)
    for r1, r2, r3 in (
        (2, 3, 6), (2, 6, 3), (3, 2, 6), (3, 6, 2), (6, 2, 3), (6, 3, 2),
        (3, 3, 3), (2, 4, 4), (4, 2, 4), (4, 4, 2), (1, 2, 2), (1, 3, 6),
        (2, 3, 5), (2, 3, 7), (3, 4, 12), (4, 6, 12), (6, 9, 18), (9, 12, 18),
    ):
        specs.append((r1, r2, r3, 4, 0))

    # Fill to exactly 256 curated frames with floor-zero & large-u16 pairs
    k = 1
    while len(specs) < 256:
        if len(specs) % 3 == 0:
            specs.append((1, 2 + k, 2 + (k % 7), 10 + k, 0 if k % 4 else 1))
        elif len(specs) % 3 == 1:
            specs.append((k * 200 + 1, k * 200 + 1, 0, 40000 + k * 50, 0))
        else:
            specs.append((k * 10, k * 15, (k % 12) + 1, 1000 + k * 7, 0))
        k += 1

    require(len(specs) == 256, f"Expected 256 curated frames, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int, int]]:
    """Deterministic 65,792-frame corpus: 256 curated + 65,536 structured + SplitMix64 frames."""
    specs = _curated_specs()
    state = 0x504152414C4C454C  # "PARALLEL"
    for i in range(65536):
        state, w0 = _splitmix64(state)
        state, w1 = _splitmix64(state)
        bucket = i % 16
        if bucket == 0:
            # Double shorts & single shorts
            sub = (w0 >> 4) % 3
            if sub == 0:
                r1, r2 = 0, 0
            elif sub == 1:
                r1, r2 = 0, 1 + (w0 & 0xFFFF)
                if r2 > 65535:
                    r2 = 65535
            else:
                r1, r2 = 1 + (w0 & 0xFFFF), 0
                if r1 > 65535:
                    r1 = 65535
            r3 = w1 & 0xFF
            current = (w1 >> 8) & 0xFFFF
            lead_r = 0 if ((w1 >> 24) & 3) else ((w1 >> 26) & 0xFF) + 1
        elif bucket in (1, 2):
            # Integer-closed pairs: a = g*u*(u+v), b = g*v*(u+v) => a||b = g*u*v
            u = 1 + (w0 & 0x0F)
            v = 1 + ((w0 >> 4) & 0x0F)
            s = u + v
            max_g = max(1, 65535 // max(u * s, v * s))
            g = 1 + ((w0 >> 8) % max_g)
            r1 = g * u * s
            r2 = g * v * s
            r3 = (w1 & 0x0F) if ((w1 >> 4) & 1) else 0
            current = 1 + ((w1 >> 8) & 0xFFFF) % 65535
            lead_r = 0 if ((w1 >> 24) & 1) else 1 + ((w1 >> 25) & 0x1F)
        elif bucket in (3, 4):
            # Equal branches (AM-HM sharp 4x, rich f32 & f64 reciprocal drift)
            r = 1 + (w0 % 65535)
            r1 = r
            r2 = r
            r3 = (1 + ((w0 >> 16) % 24)) if ((w1 & 3) == 0) else 0
            current = 1 + ((w1 >> 8) % 65535)
            lead_r = 0 if ((w1 >> 24) & 3) else 1
        elif bucket == 5:
            # Floor-to-zero sub-unit regime (one branch == 1)
            other = 1 + (w0 % 65535)
            if (w0 >> 16) & 1:
                r1, r2 = 1, other
            else:
                r1, r2 = other, 1
            r3 = 1 + ((w1 >> 0) % 16)
            current = 1 + ((w1 >> 8) % 65535)
            lead_r = 0 if ((w1 >> 24) & 1) else 1 + ((w1 >> 25) & 0x0F)
        elif bucket in (6, 7):
            # 3-branch exact-unit & near-unit regime (incl. (2,3,6) variants)
            sub = w0 % 6
            if sub == 0:
                r1, r2, r3 = 2, 3, 6
            elif sub == 1:
                r1, r2, r3 = 3, 6, 2
            elif sub == 2:
                r1, r2, r3 = 6, 2, 3
            elif sub == 3:
                r1, r2, r3 = 1, 2, 2
            elif sub == 4:
                r1 = 1 + ((w0 >> 8) % 12)
                r2 = 1 + ((w0 >> 16) % 12)
                r3 = 1 + ((w0 >> 24) % 12)
            else:
                r1 = 1 + ((w0 >> 8) % 20)
                r2 = 1 + ((w0 >> 16) % 20)
                r3 = 1 + ((w0 >> 24) % 20)
            current = 1 + ((w1 >> 0) % 500)
            lead_r = 0 if ((w1 >> 16) & 1) else 2
        elif bucket in (8, 9):
            # Large u16 regime testing u32 wrapping on v_num & p_num
            r1 = 30000 + (w0 % 35536)
            r2 = 30000 + ((w0 >> 16) % 35536)
            r3 = 1 + ((w1 >> 0) % 65535)
            current = 30000 + ((w1 >> 16) % 35536)
            lead_r = 0 if ((w1 >> 32) & 1) else 1 + ((w1 >> 33) & 0xFF)
        else:
            # General full-range u16 pairs
            r1 = 1 + (w0 & 0xFFFF) % 65535
            r2 = 1 + ((w0 >> 16) & 0xFFFF) % 65535
            r3 = (1 + ((w0 >> 32) % 255)) if ((w0 >> 48) & 1) else 0
            current = (w1 & 0xFFFF)
            lead_r = 0 if ((w1 >> 16) & 3) else 1 + ((w1 >> 18) & 0x3FF)

        specs.append((r1, r2, r3, current, lead_r))

    require(len(specs) == 65792, f"Expected 65792 corpus frames, got {len(specs)}")
    return specs


def build_corpus() -> dict:
    specs = _corpus_specs()
    in_buf = bytearray(len(specs) * IN_FRAME_BYTES)
    out_buf = bytearray(len(specs) * OUT_FRAME_BYTES)
    counts = {
        "defined": 0,
        "double_short_rejected": 0,
        "both_positive": 0,
        "single_short": 0,
        "int_closed": 0,
        "floor_collapses_zero": 0,
        "sharp4_am_hm": 0,
        "lead_valid": 0,
        "three_branch_sub_unit": 0,
    }
    for idx, (r1, r2, r3, current, lead_r) in enumerate(specs):
        IN_STRUCT.pack_into(in_buf, idx * IN_FRAME_BYTES, r1, r2, r3, current, lead_r)
        flags, rp_num, rp_den, v_num, p_num = exact_parallel_fraction(r1, r2, r3, current, lead_r)
        OUT_STRUCT.pack_into(out_buf, idx * OUT_FRAME_BYTES, flags, rp_num, rp_den, v_num, p_num)
        if flags & FLAG_DEFINED:
            counts["defined"] += 1
        else:
            counts["double_short_rejected"] += 1
        if flags & FLAG_BOTH_POS:
            counts["both_positive"] += 1
        if flags & FLAG_SINGLE_SHORT:
            counts["single_short"] += 1
        if flags & FLAG_INT_CLOSED:
            counts["int_closed"] += 1
        if flags & FLAG_FLOOR_ZERO:
            counts["floor_collapses_zero"] += 1
        if flags & FLAG_SHARP4:
            counts["sharp4_am_hm"] += 1
        if flags & FLAG_LEAD_VALID:
            counts["lead_valid"] += 1
        if flags & FLAG_THREE_SUB_UNIT:
            counts["three_branch_sub_unit"] += 1

    require(counts["defined"] + counts["double_short_rejected"] == len(specs), "Defined partition mismatch")
    require(counts["both_positive"] + counts["single_short"] == counts["defined"], "Positive/short dichotomy mismatch")

    inp = bytes(in_buf)
    out = bytes(out_buf)
    return {
        "frames": len(specs),
        "inp": inp,
        "out": out,
        "corpus_input_sha256": sha256(inp).hexdigest(),
        "corpus_output_sha256": sha256(out).hexdigest(),
        "counts": counts,
    }


def _f32(val: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(val)))[0]


def _expected_u32_wrapping_frame(r1: int, r2: int, r3: int, current: int, lead_r: int) -> bytes:
    """Naive 32-bit unsigned arithmetic wrapping model (mirrors C uint32_t baseline)."""
    if r1 + r2 == 0:
        return pack_output(0, 0, 0, 0, 0)
    M = 0xFFFFFFFF
    both_pos = (r1 > 0) and (r2 > 0)
    single_short = ((r1 == 0) and (r2 > 0)) or ((r1 > 0) and (r2 == 0))
    p = (r1 * r2) & M
    s = (r1 + r2) & M
    if both_pos:
        q = p // s
        int_closed = ((q * s) & M) == p
        floor_zero = p < s
        sharp4 = ((4 * p) & M) == ((s * s) & M)
        if r3 > 0:
            num3 = (p * r3) & M
            den3 = (p + ((r2 * r3) & M) + ((r3 * r1) & M)) & M
            three_sub_unit = num3 <= den3
        else:
            three_sub_unit = False
    else:
        int_closed = False
        floor_zero = False
        sharp4 = False
        three_sub_unit = False
    lead_valid = lead_r == 0
    flags = (
        FLAG_DEFINED
        | (FLAG_BOTH_POS if both_pos else 0)
        | (FLAG_SINGLE_SHORT if single_short else 0)
        | (FLAG_INT_CLOSED if int_closed else 0)
        | (FLAG_FLOOR_ZERO if floor_zero else 0)
        | (FLAG_SHARP4 if sharp4 else 0)
        | (FLAG_LEAD_VALID if lead_valid else 0)
        | (FLAG_THREE_SUB_UNIT if three_sub_unit else 0)
    )
    v_num = (current * p) & M
    p_num = (((current * current) & M) * p) & M
    return pack_output(flags, p, s, v_num, p_num)


def _expected_f32_frame(r1: int, r2: int, r3: int, current: int, lead_r: int) -> bytes:
    """IEEE-754 binary32 reciprocal-sum evaluation (-ffp-contract=off); exact u64 diagnostics
    retained to isolate pure floating-point flag misclassifications."""
    if r1 + r2 == 0:
        return pack_output(0, 0, 0, 0, 0)
    both_pos = (r1 > 0) and (r2 > 0)
    single_short = ((r1 == 0) and (r2 > 0)) or ((r1 > 0) and (r2 == 0))
    if both_pos:
        inv1 = _f32(_f32(1.0) / _f32(r1))
        inv2 = _f32(_f32(1.0) / _f32(r2))
        s2 = _f32(inv1 + inv2)
        rp = _f32(_f32(1.0) / s2)
        int_closed = rp == math.floor(rp)
        floor_zero = rp < _f32(1.0)
        sharp4 = _f32(_f32(4.0) * rp) == _f32(r1 + r2)
        if r3 > 0:
            inv3 = _f32(_f32(1.0) / _f32(r3))
            s3 = _f32(s2 + inv3)
            rp3 = _f32(_f32(1.0) / s3)
            three_sub_unit = rp3 <= _f32(1.0)
        else:
            three_sub_unit = False
    else:
        int_closed = False
        floor_zero = False
        sharp4 = False
        three_sub_unit = False
    lead_valid = lead_r == 0
    flags = (
        FLAG_DEFINED
        | (FLAG_BOTH_POS if both_pos else 0)
        | (FLAG_SINGLE_SHORT if single_short else 0)
        | (FLAG_INT_CLOSED if int_closed else 0)
        | (FLAG_FLOOR_ZERO if floor_zero else 0)
        | (FLAG_SHARP4 if sharp4 else 0)
        | (FLAG_LEAD_VALID if lead_valid else 0)
        | (FLAG_THREE_SUB_UNIT if three_sub_unit else 0)
    )
    p = r1 * r2
    return pack_output(flags, p, r1 + r2, current * p, (current * current) * p)


def _expected_f64_frame(r1: int, r2: int, r3: int, current: int, lead_r: int) -> bytes:
    """IEEE-754 binary64 reciprocal-sum evaluation (-ffp-contract=off); exact u64 diagnostics
    retained to isolate pure floating-point flag misclassifications."""
    if r1 + r2 == 0:
        return pack_output(0, 0, 0, 0, 0)
    both_pos = (r1 > 0) and (r2 > 0)
    single_short = ((r1 == 0) and (r2 > 0)) or ((r1 > 0) and (r2 == 0))
    if both_pos:
        inv1 = 1.0 / float(r1)
        inv2 = 1.0 / float(r2)
        s2 = inv1 + inv2
        rp = 1.0 / s2
        int_closed = rp == math.floor(rp)
        floor_zero = rp < 1.0
        sharp4 = (4.0 * rp) == float(r1 + r2)
        if r3 > 0:
            inv3 = 1.0 / float(r3)
            rp3 = 1.0 / (s2 + inv3)
            three_sub_unit = rp3 <= 1.0
        else:
            three_sub_unit = False
    else:
        int_closed = False
        floor_zero = False
        sharp4 = False
        three_sub_unit = False
    lead_valid = lead_r == 0
    flags = (
        FLAG_DEFINED
        | (FLAG_BOTH_POS if both_pos else 0)
        | (FLAG_SINGLE_SHORT if single_short else 0)
        | (FLAG_INT_CLOSED if int_closed else 0)
        | (FLAG_FLOOR_ZERO if floor_zero else 0)
        | (FLAG_SHARP4 if sharp4 else 0)
        | (FLAG_LEAD_VALID if lead_valid else 0)
        | (FLAG_THREE_SUB_UNIT if three_sub_unit else 0)
    )
    p = r1 * r2
    return pack_output(flags, p, r1 + r2, current * p, (current * current) * p)


def _count_frame_mismatches(actual: bytes, expected: bytes) -> tuple[int, int]:
    require(len(actual) == len(expected), "Mismatch length comparison")
    total_mis = 0
    flag_mis = 0
    for off in range(0, len(expected), OUT_FRAME_BYTES):
        a = actual[off : off + OUT_FRAME_BYTES]
        e = expected[off : off + OUT_FRAME_BYTES]
        if a != e:
            total_mis += 1
            if a[0] != e[0]:
                flag_mis += 1
    return total_mis, flag_mis


def run_binary(executable: Path, data: bytes) -> tuple[int, bytes, bytes]:
    res = subprocess.run([str(executable)], input=data, capture_output=True, check=False)
    return res.returncode, res.stdout, res.stderr


def run_irregular_chunks(executable: Path, payload: bytes, chunk_sizes: list[int]) -> tuple[int, bytes, bytes]:
    with subprocess.Popen(
        [str(executable)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        require(proc.stdin is not None and proc.stdout is not None and proc.stderr is not None, "Pipes missing")
        out_chunks: list[bytes] = []
        off = 0
        idx = 0
        os.set_blocking(proc.stdout.fileno(), False)
        while off < len(payload):
            step = chunk_sizes[idx % len(chunk_sizes)]
            idx += 1
            piece = payload[off : off + step]
            proc.stdin.write(piece)
            proc.stdin.flush()
            off += len(piece)
            try:
                chunk = proc.stdout.read(65536)
                if chunk:
                    out_chunks.append(chunk)
            except BlockingIOError:
                pass
        proc.stdin.close()
        os.set_blocking(proc.stdout.fileno(), True)
        rest = proc.stdout.read()
        if rest:
            out_chunks.append(rest)
        err = proc.stderr.read()
        rc = proc.wait()
        return rc, b"".join(out_chunks), err


def check_witnesses(executable: Path | None = None) -> dict:
    """Verify all 14 named witnesses (mechanically confirming every claimed f64/f32/u32
    baseline failure) and optionally execute them on a compiled ELF."""
    in_buf = bytearray()
    exp_out = bytearray()
    details: dict[str, dict] = {}
    for name, tup in NAMED_WITNESSES:
        in_buf.extend(pack_input(*tup))
        flags, rp_num, rp_den, v_num, p_num = exact_parallel_fraction(*tup)
        frame = pack_output(flags, rp_num, rp_den, v_num, p_num)
        exp_out.extend(frame)
        details[name] = {
            "flags_hex": f"0x{flags:02x}",
            "rp_num": rp_num,
            "rp_den": rp_den,
            "v_num": v_num,
            "p_num": p_num,
        }
        # Mechanically assert every claimed baseline failure witness!
        if name.startswith("f64_"):
            f64_f = _expected_f64_frame(*tup)
            require(f64_f[0] != frame[0], f"Claimed f64 witness {name} did NOT fail f64!")
        if name.startswith("f32_"):
            f32_f = _expected_f32_frame(*tup)
            f64_f = _expected_f64_frame(*tup)
            require(f32_f[0] != frame[0], f"Claimed f32 witness {name} did NOT fail f32!")
            require(f64_f[0] == frame[0], f"Expected f32-only witness {name} to pass f64")
        if name.startswith("u32_"):
            u32_f = _expected_u32_wrapping_frame(*tup)
            require(u32_f != frame, f"Claimed u32 witness {name} did NOT fail u32!")
            require(u32_f[0] != frame[0], f"Expected u32 witness {name} to flip a flag bit as well")

    exp_bytes = bytes(exp_out)
    if executable is not None:
        rc, out, err = run_binary(executable, bytes(in_buf))
        require(rc == 0 and err == b"" and out == exp_bytes, "Named witness replay mismatch")
    return {
        "witness_output_sha256": sha256(exp_bytes).hexdigest(),
        "witnesses": details,
    }


def check(executable: Path, expected_elf_sha256: str | None = None) -> dict:
    """Full end-to-end replay check on a compiled x86-64-v3 ELF."""
    _require_x86_64_v3()
    if expected_elf_sha256 is not None:
        actual_sha = sha256(executable.read_bytes()).hexdigest()
        require(actual_sha == expected_elf_sha256, f"ELF SHA mismatch: {actual_sha}")

    transcript = sha256()

    # 1. Empty EOF -> rc 0, empty stdout/stderr
    rc0, out0, err0 = run_binary(executable, b"")
    require(rc0 == 0 and out0 == b"" and err0 == b"", f"Empty EOF failed: rc={rc0}")
    transcript.update(b"EMPTY:0:")

    # 2. 14 named witnesses
    ws = check_witnesses(executable)
    transcript.update(b"WITNESS:" + ws["witness_output_sha256"].encode("ascii"))

    # 3. Full 65,792-frame corpus
    corpus = build_corpus()
    rc_c, out_c, err_c = run_binary(executable, corpus["inp"])
    require(rc_c == 0 and err_c == b"" and out_c == corpus["out"], "Corpus replay failed")
    transcript.update(b"CORPUS:" + corpus["corpus_output_sha256"].encode("ascii"))

    # 4. Irregular-pipe chunking (512 frames across prime chunk sizes splitting frame boundaries)
    irr_frames = 512
    irr_in = corpus["inp"][: irr_frames * IN_FRAME_BYTES]
    irr_exp = corpus["out"][: irr_frames * OUT_FRAME_BYTES]
    rc_i, out_i, err_i = run_irregular_chunks(executable, irr_in, [1, 2, 3, 5, 7, 11, 13, 17, 29, 53])
    require(rc_i == 0 and err_i == b"" and out_i == irr_exp, "Irregular-pipe replay failed")
    transcript.update(b"IRREGULAR:" + sha256(out_i).hexdigest().encode("ascii"))

    # 5. All 9 truncated tail lengths (1..9 trailing bytes) -> exit 1
    trunc_tested: list[int] = []
    prefix_in = corpus["inp"][: 3 * IN_FRAME_BYTES]
    prefix_exp = corpus["out"][: 3 * OUT_FRAME_BYTES]
    for rem in range(1, IN_FRAME_BYTES):
        rc_t, out_t, err_t = run_binary(executable, prefix_in + bytes(range(rem)))
        require(rc_t == 1 and err_t == b"" and out_t == prefix_exp, f"Truncated tail rem={rem} failed: rc={rc_t}")
        trunc_tested.append(rem)
        transcript.update(f"TRUNC:{rem}:{rc_t}:".encode("ascii"))

    # 6. /dev/full write error -> exit 2
    dev_full_checked = False
    if Path("/dev/full").exists():
        with open("/dev/full", "wb") as df:
            res_f = subprocess.run(
                [str(executable)],
                input=corpus["inp"][: 1024 * IN_FRAME_BYTES],
                stdout=df,
                stderr=subprocess.PIPE,
                check=False,
            )
        require(res_f.returncode == 2 and res_f.stderr == b"", f"/dev/full check failed: rc={res_f.returncode}")
        dev_full_checked = True
        transcript.update(b"DEVFULL:2:")

    return {
        "corpus_counts": corpus["counts"],
        "corpus_frames": corpus["frames"],
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
        "dev_full_exit_2_checked": dev_full_checked,
        "irregular_pipe_frames": irr_frames,
        "transcript_sha256": transcript.hexdigest(),
        "truncated_tail_lengths_tested": trunc_tested,
        "witness_summary": ws,
    }


C_RSS_HARNESS_SOURCE = r"""
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/time.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: rss_harness IN OUT ERR CMD [ARGS...]\n");
        return 64;
    }
    const char *in_path = argv[1];
    const char *out_path = argv[2];
    const char *err_path = argv[3];

    struct timespec t0, t1;
    if (clock_gettime(CLOCK_MONOTONIC, &t0) != 0) return 65;

    pid_t pid = fork();
    if (pid < 0) return 66;
    if (pid == 0) {
        int fd_in = open(in_path, O_RDONLY);
        int fd_out = open(out_path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
        int fd_err = open(err_path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
        if (fd_in < 0 || fd_out < 0 || fd_err < 0) _exit(126);
        if (dup2(fd_in, 0) < 0 || dup2(fd_out, 1) < 0 || dup2(fd_err, 2) < 0) _exit(126);
        close(fd_in);
        close(fd_out);
        close(fd_err);
        execv(argv[4], &argv[4]);
        _exit(127);
    }

    int status = 0;
    struct rusage ru;
    while (wait4(pid, &status, 0, &ru) < 0) {
        if (errno != EINTR) return 67;
    }
    if (clock_gettime(CLOCK_MONOTONIC, &t1) != 0) return 68;
    double dt = (double)(t1.tv_sec - t0.tv_sec) + 1e-9 * (double)(t1.tv_nsec - t0.tv_nsec);
    int code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
    printf("{\"exit_code\": %d, \"wall_s\": %.9f, \"peak_rss_kib\": %ld}\n",
           code, dt, (long)ru.ru_maxrss);
    return 0;
}
"""

C_EXACT_U64_SOURCE = r"""
#include <stdint.h>
#include <unistd.h>

static uint16_t rd16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void wr64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)(v >> (8 * i));
}
static int write_all(const uint8_t *p, size_t n) {
    while (n > 0) {
        ssize_t w = write(1, p, n);
        if (w <= 0) return -1;
        p += (size_t)w;
        n -= (size_t)w;
    }
    return 0;
}

int main(void) {
    uint8_t ibuf[4000];
    uint8_t obuf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t r = read(0, ibuf + carry, sizeof(ibuf) - carry);
        if (r < 0) return 1;
        if (r == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)r;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; ++f) {
            const uint8_t *ip = ibuf + f * 10;
            uint8_t *op = obuf + f * 33;
            uint64_t r1 = rd16(ip + 0);
            uint64_t r2 = rd16(ip + 2);
            uint64_t r3 = rd16(ip + 4);
            uint64_t cur = rd16(ip + 6);
            uint64_t lr = rd16(ip + 8);
            uint8_t flags = 0;
            uint64_t rp_num = 0, rp_den = 0, v_num = 0, p_num = 0;
            if (r1 + r2 > 0) {
                flags |= 0x01u;
                int bp = (r1 > 0 && r2 > 0);
                if (bp) {
                    flags |= 0x02u;
                    uint64_t p = r1 * r2;
                    uint64_t s = r1 + r2;
                    uint64_t q = p / s;
                    if (q * s == p) flags |= 0x08u;
                    if (p < s) flags |= 0x10u;
                    if (4u * p == s * s) flags |= 0x20u;
                    if (r3 > 0) {
                        uint64_t num3 = p * r3;
                        uint64_t den3 = p + r2 * r3 + r3 * r1;
                        if (num3 <= den3) flags |= 0x80u;
                    }
                } else {
                    flags |= 0x04u;
                }
                if (lr == 0) flags |= 0x40u;
                rp_num = r1 * r2;
                rp_den = r1 + r2;
                v_num = cur * rp_num;
                p_num = (cur * cur) * rp_num;
            }
            op[0] = flags;
            wr64(op + 1, rp_num);
            wr64(op + 9, rp_den);
            wr64(op + 17, v_num);
            wr64(op + 25, p_num);
        }
        if (frames > 0 && write_all(obuf, frames * 33) != 0) return 2;
        for (size_t i = 0; i < rem; ++i) ibuf[i] = ibuf[consumed + i];
        carry = rem;
    }
}
"""

C_WRAPPING_U32_SOURCE = r"""
#include <stdint.h>
#include <unistd.h>

static uint16_t rd16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void wr64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)(v >> (8 * i));
}
static int write_all(const uint8_t *p, size_t n) {
    while (n > 0) {
        ssize_t w = write(1, p, n);
        if (w <= 0) return -1;
        p += (size_t)w;
        n -= (size_t)w;
    }
    return 0;
}

int main(void) {
    uint8_t ibuf[4000];
    uint8_t obuf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t r = read(0, ibuf + carry, sizeof(ibuf) - carry);
        if (r < 0) return 1;
        if (r == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)r;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; ++f) {
            const uint8_t *ip = ibuf + f * 10;
            uint8_t *op = obuf + f * 33;
            uint32_t r1 = rd16(ip + 0);
            uint32_t r2 = rd16(ip + 2);
            uint32_t r3 = rd16(ip + 4);
            uint32_t cur = rd16(ip + 6);
            uint32_t lr = rd16(ip + 8);
            uint8_t flags = 0;
            uint32_t rp_num = 0, rp_den = 0, v_num = 0, p_num = 0;
            if (r1 + r2 > 0) {
                flags |= 0x01u;
                int bp = (r1 > 0 && r2 > 0);
                uint32_t p = r1 * r2;
                uint32_t s = r1 + r2;
                if (bp) {
                    flags |= 0x02u;
                    uint32_t q = p / s;
                    if (q * s == p) flags |= 0x08u;
                    if (p < s) flags |= 0x10u;
                    if (4u * p == s * s) flags |= 0x20u;
                    if (r3 > 0) {
                        uint32_t num3 = p * r3;
                        uint32_t den3 = p + r2 * r3 + r3 * r1;
                        if (num3 <= den3) flags |= 0x80u;
                    }
                } else {
                    flags |= 0x04u;
                }
                if (lr == 0) flags |= 0x40u;
                rp_num = p;
                rp_den = s;
                v_num = cur * p;
                p_num = (cur * cur) * p;
            }
            op[0] = flags;
            wr64(op + 1, rp_num);
            wr64(op + 9, rp_den);
            wr64(op + 17, v_num);
            wr64(op + 25, p_num);
        }
        if (frames > 0 && write_all(obuf, frames * 33) != 0) return 2;
        for (size_t i = 0; i < rem; ++i) ibuf[i] = ibuf[consumed + i];
        carry = rem;
    }
}
"""

C_FLOAT_TEMPLATE = r"""
#include <math.h>
#include <stdint.h>
#include <unistd.h>

static uint16_t rd16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static void wr64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)(v >> (8 * i));
}
static int write_all(const uint8_t *p, size_t n) {
    while (n > 0) {
        ssize_t w = write(1, p, n);
        if (w <= 0) return -1;
        p += (size_t)w;
        n -= (size_t)w;
    }
    return 0;
}

int main(void) {
    uint8_t ibuf[4000];
    uint8_t obuf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t r = read(0, ibuf + carry, sizeof(ibuf) - carry);
        if (r < 0) return 1;
        if (r == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)r;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; ++f) {
            const uint8_t *ip = ibuf + f * 10;
            uint8_t *op = obuf + f * 33;
            uint64_t r1 = rd16(ip + 0);
            uint64_t r2 = rd16(ip + 2);
            uint64_t r3 = rd16(ip + 4);
            uint64_t cur = rd16(ip + 6);
            uint64_t lr = rd16(ip + 8);
            uint8_t flags = 0;
            uint64_t rp_num = 0, rp_den = 0, v_num = 0, p_num = 0;
            if (r1 + r2 > 0) {
                flags |= 0x01u;
                int bp = (r1 > 0 && r2 > 0);
                if (bp) {
                    flags |= 0x02u;
                    FTYPE inv1 = (FTYPE)1.0 / (FTYPE)r1;
                    FTYPE inv2 = (FTYPE)1.0 / (FTYPE)r2;
                    FTYPE s2 = inv1 + inv2;
                    FTYPE rp = (FTYPE)1.0 / s2;
                    if (rp == FFLOOR(rp)) flags |= 0x08u;
                    if (rp < (FTYPE)1.0) flags |= 0x10u;
                    if (((FTYPE)4.0 * rp) == (FTYPE)(r1 + r2)) flags |= 0x20u;
                    if (r3 > 0) {
                        FTYPE inv3 = (FTYPE)1.0 / (FTYPE)r3;
                        FTYPE s3 = s2 + inv3;
                        FTYPE rp3 = (FTYPE)1.0 / s3;
                        if (rp3 <= (FTYPE)1.0) flags |= 0x80u;
                    }
                } else {
                    flags |= 0x04u;
                }
                if (lr == 0) flags |= 0x40u;
                rp_num = r1 * r2;
                rp_den = r1 + r2;
                v_num = cur * rp_num;
                p_num = (cur * cur) * rp_num;
            }
            op[0] = flags;
            wr64(op + 1, rp_num);
            wr64(op + 9, rp_den);
            wr64(op + 17, v_num);
            wr64(op + 25, p_num);
        }
        if (frames > 0 && write_all(obuf, frames * 33) != 0) return 2;
        for (size_t i = 0; i < rem; ++i) ibuf[i] = ibuf[consumed + i];
        carry = rem;
    }
}
"""


def _time_binary_with_rss(
    harness: Path, exe: Path, inp: bytes, expected_out: bytes, trials: int, tmp: Path
) -> dict:
    in_p = tmp / "bench.in"
    out_p = tmp / "bench.out"
    err_p = tmp / "bench.err"
    in_p.write_bytes(inp)
    frames = len(inp) // IN_FRAME_BYTES

    # Warmup (validated outside timer)
    w = subprocess.run(
        [str(harness), str(in_p), str(out_p), str(err_p), str(exe)],
        capture_output=True, text=True, check=True,
    )
    w_info = json.loads(w.stdout)
    require(w_info["exit_code"] == 0, f"Warmup exit {w_info['exit_code']} for {exe.name}")
    require(err_p.read_bytes() == b"", f"Warmup stderr non-empty for {exe.name}")
    require(out_p.read_bytes() == expected_out, f"Warmup stdout mismatch for {exe.name}")

    walls: list[float] = []
    rss_vals: list[int] = []
    for _ in range(trials):
        r = subprocess.run(
            [str(harness), str(in_p), str(out_p), str(err_p), str(exe)],
            capture_output=True, text=True, check=True,
        )
        info = json.loads(r.stdout)
        require(info["exit_code"] == 0, f"Trial exit {info['exit_code']} for {exe.name}")
        require(err_p.read_bytes() == b"", f"Trial stderr non-empty for {exe.name}")
        require(out_p.read_bytes() == expected_out, f"Trial stdout mismatch for {exe.name}")
        walls.append(info["wall_s"])
        rss_vals.append(info["peak_rss_kib"])

    med_s = statistics.median(walls)
    fps = frames / med_s
    return {
        "frames_per_trial": frames,
        "max_ms": round(max(walls) * 1000.0, 3),
        "median_frames_per_sec": round(fps, 1),
        "median_million_frames_per_sec": round(fps / 1e6, 3),
        "median_ms": round(med_s * 1000.0, 3),
        "min_ms": round(min(walls) * 1000.0, 3),
        "peak_rss_kib_max": max(rss_vals),
        "peak_rss_kib_median": int(statistics.median(rss_vals)),
        "trials": trials,
    }


def _measure_python_rss_and_speed(harness: Path, tmp: Path, mode: str, trials: int) -> dict:
    script = tmp / f"py_bench_{mode}.py"
    script.write_text(
        f"""
import json, math, statistics, struct, sys, time
from fractions import Fraction
sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})
import replay_parallel_io as rp

specs = rp._corpus_specs()
frames = len(specs)
out_s = rp.OUT_STRUCT

def run_f64():
    buf = bytearray(frames * 33)
    for i, (r1, r2, r3, cur, lr) in enumerate(specs):
        if r1 + r2 == 0:
            out_s.pack_into(buf, i * 33, 0, 0, 0, 0, 0)
            continue
        bp = (r1 > 0) and (r2 > 0)
        flags = 1 | (2 if bp else 4) | (64 if lr == 0 else 0)
        if bp:
            s2 = 1.0 / r1 + 1.0 / r2
            v = 1.0 / s2
            if v == math.floor(v): flags |= 8
            if v < 1.0: flags |= 16
            if 4.0 * v == float(r1 + r2): flags |= 32
            if r3 > 0 and (1.0 / (s2 + 1.0 / r3)) <= 1.0: flags |= 128
        p = r1 * r2
        out_s.pack_into(buf, i * 33, flags, p, r1 + r2, cur * p, cur * cur * p)
    return bytes(buf)

def run_frac():
    buf = bytearray(frames * 33)
    for i, (r1, r2, r3, cur, lr) in enumerate(specs):
        if r1 + r2 == 0:
            out_s.pack_into(buf, i * 33, 0, 0, 0, 0, 0)
            continue
        bp = (r1 > 0) and (r2 > 0)
        flags = 1 | (2 if bp else 4) | (64 if lr == 0 else 0)
        if bp:
            s2 = Fraction(1, r1) + Fraction(1, r2)
            v = Fraction(1, 1) / s2
            if v.denominator == 1: flags |= 8
            if v < 1: flags |= 16
            if 4 * v == r1 + r2: flags |= 32
            if r3 > 0 and (Fraction(1, 1) / (s2 + Fraction(1, r3))) <= 1: flags |= 128
        p = r1 * r2
        out_s.pack_into(buf, i * 33, flags, p, r1 + r2, cur * p, cur * cur * p)
    return bytes(buf)

fn = run_f64 if {mode!r} == "f64" else run_frac
fn()
walls = []
for _ in range({trials}):
    t0 = time.perf_counter()
    fn()
    walls.append(time.perf_counter() - t0)
med = statistics.median(walls)
print(json.dumps({{
    "frames_per_trial": frames,
    "median_ms": round(med * 1000.0, 3),
    "median_million_frames_per_sec": round((frames / med) / 1e6, 5),
    "trials": {trials},
}}))
""",
        encoding="utf-8",
    )
    in_p = tmp / "empty.in"
    out_p = tmp / f"py_{mode}.out"
    err_p = tmp / f"py_{mode}.err"
    in_p.write_bytes(b"")
    r = subprocess.run(
        [str(harness), str(in_p), str(out_p), str(err_p), sys.executable, "-B", "-I", str(script)],
        capture_output=True, text=True, check=True,
    )
    hinfo = json.loads(r.stdout)
    require(hinfo["exit_code"] == 0, f"Python bench {mode} failed: {err_p.read_text('utf-8', errors='ignore')}")
    require(err_p.read_bytes() == b"", f"Python bench {mode} stderr non-empty")
    res = json.loads(out_p.read_text("utf-8"))
    res["peak_rss_kib"] = hinfo["peak_rss_kib"]
    return res


def benchmark(
    executable: Path,
    executable_o3: Path | None = None,
    repeats: int = 8,
    trials: int = 5,
) -> dict:
    """Benchmark scalar ELF, O3 whole-program ELF, C gcc -O2/-O3 exact u64, naive u32 wrap,
    IEEE-754 f32/f64, and Python f64/Fraction for BOTH Throughput AND Peak RSS memory."""
    _require_x86_64_v3()
    gcc = shutil.which("gcc")
    require(gcc is not None, "gcc required for C reference benchmarks")

    corpus = build_corpus()
    specs = _corpus_specs()
    single_in = corpus["inp"]
    single_out = corpus["out"]
    big_in = single_in * repeats
    big_out = single_out * repeats

    u32_single_out = b"".join(_expected_u32_wrapping_frame(*sp) for sp in specs)
    u32_mis, u32_flag_mis = _count_frame_mismatches(u32_single_out, single_out)

    f32_single_out = b"".join(_expected_f32_frame(*sp) for sp in specs)
    f32_mis, f32_flag_mis = _count_frame_mismatches(f32_single_out, single_out)

    f64_single_out = b"".join(_expected_f64_frame(*sp) for sp in specs)
    f64_mis, f64_flag_mis = _count_frame_mismatches(f64_single_out, single_out)

    with TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str)
        harness_c = tmp / "rss_harness.c"
        harness_bin = tmp / "rss_harness"
        harness_c.write_text(C_RSS_HARNESS_SOURCE, encoding="utf-8")
        subprocess.run([gcc, "-O2", str(harness_c), "-o", str(harness_bin)], check=True)

        c_bins: dict[str, Path] = {}
        for tag, src, cflags, ldflags in (
            ("c_o2_u64", C_EXACT_U64_SOURCE, ["-O2"], []),
            ("c_o3_u64", C_EXACT_U64_SOURCE, ["-O3"], []),
            ("c_o2_u32", C_WRAPPING_U32_SOURCE, ["-O2"], []),
            ("c_o2_f32", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=float", "-DFFLOOR=floorf"], ["-lm"]),
            ("c_o2_f64", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=double", "-DFFLOOR=floor"], ["-lm"]),
        ):
            src_p = tmp / f"{tag}.c"
            bin_p = tmp / tag
            src_p.write_text(src, encoding="utf-8")
            subprocess.run([gcc, *cflags, str(src_p), "-o", str(bin_p), *ldflags], check=True)
            c_bins[tag] = bin_p

        rc_u32, c_u32_out, err_u32 = run_binary(c_bins["c_o2_u32"], single_in)
        require(rc_u32 == 0 and err_u32 == b"" and c_u32_out == u32_single_out,
                "C u32 wrapping stream diverged from Python model")
        rc_f32, c_f32_out, err_f32 = run_binary(c_bins["c_o2_f32"], single_in)
        require(rc_f32 == 0 and err_f32 == b"" and c_f32_out == f32_single_out,
                "C f32 stream diverged from Python f32 model")
        rc_f64, c_f64_out, err_f64 = run_binary(c_bins["c_o2_f64"], single_in)
        require(rc_f64 == 0 and err_f64 == b"" and c_f64_out == f64_single_out,
                "C f64 stream diverged from Python f64 model")

        result = {
            "platform": platform.release(),
            "machine": platform.machine(),
            "repeats": repeats,
            "trials": trials,
            "frames_per_trial": len(specs) * repeats,
            "input_bytes_per_trial": len(big_in),
            "output_bytes_per_trial": len(big_out),
            "corpus_input_sha256": corpus["corpus_input_sha256"],
            "corpus_output_sha256": corpus["corpus_output_sha256"],
            "rss_measurement_method": "fork+execve+wait4 ru_maxrss KiB (eliminates Python parent RSS floor)",
            "float_eval_note": (
                "IEEE-754 f32/f64 C baselines compiled with -ffp-contract=off evaluating "
                "R_p = 1/(1/r1 + 1/r2), floor(R_p) == R_p, 4*R_p == r1 + r2, and "
                "R_{p3} = 1/(1/r1 + 1/r2 + 1/r3) <= 1 directly in floating point; "
                "exact u64 diagnostic fields emitted to isolate pure FP flag misclassifications."
            ),
            "verified_rattle_elf_scalar": _time_binary_with_rss(
                harness_bin, executable, big_in, big_out, trials, tmp
            ),
        }
        if executable_o3 is not None:
            result["verified_rattle_elf_o3_whole_program"] = _time_binary_with_rss(
                harness_bin, executable_o3, big_in, big_out, trials, tmp
            )

        for key, tag, exp_stream, mis, fmis in (
            ("c_o2_u64_exact_stream", "c_o2_u64", big_out, 0, 0),
            ("c_o3_u64_exact_stream", "c_o3_u64", big_out, 0, 0),
            ("c_o2_u32_wrapping_stream", "c_o2_u32", u32_single_out * repeats, u32_mis, u32_flag_mis),
            ("c_o2_f32_stream", "c_o2_f32", f32_single_out * repeats, f32_mis, f32_flag_mis),
            ("c_o2_f64_stream", "c_o2_f64", f64_single_out * repeats, f64_mis, f64_flag_mis),
        ):
            rec = _time_binary_with_rss(harness_bin, c_bins[tag], big_in, exp_stream, trials, tmp)
            rec["mismatched_frames_in_single_corpus"] = mis
            rec["flag_mismatches_in_single_corpus"] = fmis
            result[key] = rec

        py_f64 = _measure_python_rss_and_speed(harness_bin, tmp, "f64", trials=5)
        py_f64["mismatched_frames_in_single_corpus"] = f64_mis
        py_frac = _measure_python_rss_and_speed(harness_bin, tmp, "fraction", trials=3)
        py_frac["mismatched_frames_in_single_corpus"] = 0
        result["python_f64_in_process"] = py_f64
        result["python_fraction_in_process"] = py_frac
    return result


def _stage_executable(path: Path, tmp: Path, tag: str) -> Path:
    if os.access(path, os.X_OK):
        return path
    dst = tmp / f"{tag}_{path.name}"
    shutil.copy2(path, dst)
    dst.chmod(0o755)
    return dst


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Compiled parallel_io ELF (o3=False)")
    parser.add_argument("--o3", type=Path, help="Optional compiled parallel_io.o3 ELF (o3=True, whole_program=True)")
    parser.add_argument("--benchmark", action="store_true", help="Also run Throughput + Peak RSS benchmarks")
    parser.add_argument("--output", type=Path, help="Write JSON report to file")
    args = parser.parse_args(argv)

    with TemporaryDirectory() as stage_dir:
        stage = Path(stage_dir)
        exe = _stage_executable(args.executable, stage, "o0")
        exe_o3 = _stage_executable(args.o3, stage, "o3") if args.o3 is not None else None
        rep = check(exe)
        payload: dict = {"replay": rep}
        if exe_o3 is not None:
            rep_o3 = check(exe_o3)
            require(rep["transcript_sha256"] == rep_o3["transcript_sha256"],
                    "Dual-profile O3 ELF transcript diverged from scalar ELF")
            payload["replay_o3"] = rep_o3
            payload["dual_profile_byte_identical"] = True
        if args.benchmark:
            payload["benchmark"] = benchmark(exe, executable_o3=exe_o3)

    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
