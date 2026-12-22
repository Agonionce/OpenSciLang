#!/usr/bin/env python3
"""Independent live replay, `fractions.Fraction` oracle, and dual-host Throughput + Peak RSS
benchmark harness for `kernel/spring_io` (`spring_io` at o3=False and `spring_io.o3` at
o3=True, whole_program=True; Featured Task #19 `spring-compose`).

Wire protocol (`10 B -> 33 B`):
  Input  (<5H):  k1, k2, force, load_a, beam_l
  Output (<B4Q): flags, k_ser_num, k_ser_den, x_load_num, x_load_den

Zero bare `assert` statements; identical output under `python3 -B -I` and `python3 -B -I -O`.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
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

IN_FRAME_BYTES = 10
OUT_FRAME_BYTES = 33
BEAM_L_MAX = 16383

FLAG_VALID = 1
FLAG_SERIES_INT = 2
FLAG_ADM_U8 = 4
FLAG_RATIO_EQ4 = 8
FLAG_LEVEL_BAR = 16
FLAG_TILTS_SPRING1 = 32
FLAG_TILTS_SPRING2 = 64
FLAG_WITHIN_10PCT = 128


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def has_avx2() -> bool:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        return False
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text("utf-8", errors="ignore")
    except OSError:
        return False
    for line in cpuinfo.splitlines():
        if line.startswith("flags"):
            tokens = set(line.split(":", 1)[1].split())
            return {"avx2", "bmi1", "bmi2"}.issubset(tokens)
    return False


def _require_x86_64_v3() -> None:
    require(
        sys.platform == "linux" and platform.machine() == "x86_64" and has_avx2(),
        "Live spring_io ELF execution requires x86-64-v3 Linux (AVX2, BMI1, BMI2)",
    )


def pack_input(k1: int, k2: int, force: int, load_a: int, beam_l: int) -> bytes:
    return struct.pack("<5H", k1, k2, force, load_a, beam_l)


def unpack_input(frame: bytes) -> tuple[int, int, int, int, int]:
    return struct.unpack("<5H", frame)


def pack_output(flags: int, k_ser_num: int, k_ser_den: int, x_load_num: int, x_load_den: int) -> bytes:
    return struct.pack("<B4Q", flags, k_ser_num, k_ser_den, x_load_num, x_load_den)


def unpack_output(frame: bytes) -> tuple[int, int, int, int, int]:
    return struct.unpack("<B4Q", frame)


def exact_spring_fraction(
    k1: int, k2: int, force: int, load_a: int, beam_l: int
) -> tuple[int, int, int, int, int]:
    """Independent exact `fractions.Fraction` oracle directly implementing the anti-cheating
    `native.Rat` specifications in `core/specs/Lib.antt`."""
    valid = (k1 > 0 and k2 > 0 and force > 0 and beam_l > 0 and beam_l <= BEAM_L_MAX and load_a <= beam_l)
    if not valid:
        return 0, 0, 0, 0, 0

    fk1 = Fraction(k1)
    fk2 = Fraction(k2)
    ff = Fraction(force)
    alpha = Fraction(load_a, beam_l)
    one_m_a = Fraction(beam_l - load_a, beam_l)

    c_ser = Fraction(1, k1) + Fraction(1, k2)
    k_ser = Fraction(1) / c_ser
    x_ser = ff * c_ser
    x_par = ff / (fk1 + fk2)

    s_int = (k_ser.denominator == 1)
    c1 = Fraction(1000, k1)
    c2 = Fraction(1000, k2)
    adm_u8 = (
        c1.denominator == 1 and 1 <= c1.numerator <= 255
        and c2.denominator == 1 and 1 <= c2.numerator <= 255
    )
    ratio = x_ser / x_par
    require(ratio >= 4, f"AM-GM ratio >= 4 violated at {(k1, k2)}")
    ratio_eq4 = (ratio == 4)

    x1 = (ff * one_m_a) / fk1
    x2 = (ff * alpha) / fk2
    x_load = one_m_a * x1 + alpha * x2
    require(x_load >= x_par, f"Eccentric deflection < parallel at {(k1, k2, force, load_a, beam_l)}")

    level_bar = (x1 == x2)
    tilts1 = (x2 < x1)
    tilts2 = (x1 < x2)
    require((1 if level_bar else 0) + (1 if tilts1 else 0) + (1 if tilts2 else 0) == 1,
            "Rigid-bar trichotomy violated")
    within_10 = (x_load <= Fraction(11, 10) * x_par)

    b = beam_l - load_a
    k_ser_num = k1 * k2
    k_ser_den = k1 + k2
    x_load_num = force * (k2 * b * b + k1 * load_a * load_a)
    x_load_den = (k1 * k2) * (beam_l * beam_l)
    require(Fraction(k_ser_num, k_ser_den) == k_ser, "k_ser fraction mismatch")
    require(Fraction(x_load_num, x_load_den) == x_load, "x_load fraction mismatch")

    flags = (
        FLAG_VALID
        | (FLAG_SERIES_INT if s_int else 0)
        | (FLAG_ADM_U8 if adm_u8 else 0)
        | (FLAG_RATIO_EQ4 if ratio_eq4 else 0)
        | (FLAG_LEVEL_BAR if level_bar else 0)
        | (FLAG_TILTS_SPRING1 if tilts1 else 0)
        | (FLAG_TILTS_SPRING2 if tilts2 else 0)
        | (FLAG_WITHIN_10PCT if within_10 else 0)
    )
    return flags, k_ser_num, k_ser_den, x_load_num, x_load_den


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _curated_specs() -> list[tuple[int, int, int, int, int]]:
    """Build 256 curated spring-compose (#19), compliance-sum.json, eccentric-bar,
    u32 wraparound, f32 rounding, and IEEE-754 f64 exact-tie witnesses."""
    specs: list[tuple[int, int, int, int, int]] = []

    # 0..13: Named primary-source (`compliance-sum.json` §§IV-VII) & numerical-failure witnesses
    specs.append((200, 500, 10, 5, 7))            # 0: Primary §IV/§VII level bar (a=5/7 m, c=5,2 mm/N, k_ser=1000/7; f64 gives x1 != x2!)
    specs.append((200, 500, 10, 1, 2))            # 1: Primary §VII midpoint breakdown (a=1/2 m -> x1=25>x2=10 mm, x_load=17.5 mm = 1.225*x_par!)
    specs.append((100, 250, 10, 5, 7))            # 2: §VI u8 unit-trap pair (100, 250 N/m -> 10, 4 mm/N, ratio=49/10; f64 gives x1 != x2!)
    specs.append((100, 100, 10, 1, 2))            # 3: Equal-stiffness sharpness: k_ser=50 int, u8 adm, exact ratio=4, level bar, <=10% (0x9f)
    specs.append((200, 500, 10, 6, 7))            # 4: Exact +10% deflection boundary tilting toward spring 2 (x_load = 110/7 = 1.1*100/7 mm!)
    specs.append((200, 500, 10, 4, 7))            # 5: Exact +10% deflection boundary tilting toward spring 1 (x_load = 110/7 = 1.1*100/7 mm!)
    specs.append((15, 6, 10, 1, 7))               # 6: IEEE-754 f64 exact +10% tie trap: exact 11/21 == 1.1*(10/21), f64 > 1.1*x_par!
    specs.append((10, 15, 10, 3, 5))              # 7: IEEE-754 f64 exact integer-stiffness trap: 1/(1/10+1/15)=6, f64=5.999999999999999!
    specs.append((2, 500, 10, 1, 2))              # 8: k1=2 divides 1000 (c1=500 > 255) -> NOT u8 admissible (`compliance-sum.json` §V!)
    specs.append((50000, 60000, 50000, 6000, 10000))  # 9: u32 wrap trap: x_load_den=3e17, x_load_num=1.38e17, 10*diff^2=3.6e16 >> 2^32!
    specs.append((65535, 65535, 65535, 0, 16383)) # 10: Max u16/beam_l domain corner: 10*diff^2 = 1.15e19 < 2^64 (exact u64 safe!)
    specs.append((0, 500, 10, 1, 2))              # 11: Zero stiffness k1=0 rejected (0x00)
    specs.append((200, 500, 10, 8, 7))            # 12: Load past bar end load_a > beam_l rejected (0x00)
    specs.append((200, 500, 10, 1, 16384))        # 13: beam_l > 16383 rejected (0x00)

    # 14..27: Domain boundary & exact-tie edge cases
    specs.append((200, 0, 10, 1, 2))              # k2=0 invalid
    specs.append((200, 500, 0, 1, 2))             # force=0 invalid
    specs.append((200, 500, 10, 0, 0))            # beam_l=0 invalid
    specs.append((0, 0, 0, 0, 0))                 # all zeros invalid
    specs.append((1, 1, 1, 0, 1))                 # minimal valid (load at spring 1, k1=1 -> c1=1000 > 255!)
    specs.append((1, 1, 1, 1, 1))                 # load at spring 2
    specs.append((4, 250, 10, 125, 127))          # smallest & largest u8-admissible stiffnesses (c1=250, c2=4)
    specs.append((13, 156, 10, 12, 13))           # f64 int-stiffness trap (k_ser=12, f64=11.999999999999998)
    specs.append((14, 182, 10, 13, 14))           # f64 int-stiffness trap (k_ser=13, f64=13.000000000000002)
    specs.append((20, 30, 10, 3, 5))              # f64 int-stiffness trap (k_ser=12, f64=11.999999999999998)
    specs.append((33, 88, 10, 8, 11))             # f64 int-stiffness trap (k_ser=24, f64=23.999999999999996)
    specs.append((10, 4, 10, 1, 7))               # f64 within-10% tie trap
    specs.append((6, 15, 10, 4, 7))               # f64 within-10% tie trap
    specs.append((5, 2, 10, 1, 7))                # exact +10% boundary tie (exact 11/7 == 1.1*(10/7))

    # Exact level-bar f64 traps across all 12 u8-admissible stiffnesses
    adm12 = (4, 5, 8, 10, 20, 25, 40, 50, 100, 125, 200, 250)
    for i, k1 in enumerate(adm12):
        for k2 in adm12[i:]:
            g = _gcd(k1, k2)
            l_exact = (k1 + k2) // g
            a_exact = k2 // g
            if l_exact <= BEAM_L_MAX and len(specs) < 120:
                specs.append((k1, k2, 10, a_exact, l_exact))

    # Exact +10% tie family: k1 = 5*s, k2 = 2*s, a = 1*m, L = 7*m (or k1=2*s, k2=5*s, a=4*m, L=7*m)
    for s in range(1, 50):
        if len(specs) >= 200:
            break
        specs.append((5 * s, 2 * s, 10 + s, 1, 7))
        if len(specs) < 200:
            specs.append((2 * s, 5 * s, 10 + s, 4, 7))

    # Exact integer series stiffness family: k1 = m*(p+q), k2 = m*p*q? No: k1 = m*(p+q)/... -> k1 = m*p*(p+q), k2 = m*q*(p+q) -> k_ser = m*p*q!
    for p in range(1, 14):
        for q in range(p, 14):
            if len(specs) >= 256:
                break
            k1 = p * (p + q)
            k2 = q * (p + q)
            specs.append((k1, k2, 25, q, p + q))

    require(len(specs) == 256, f"Expected 256 curated specs, got {len(specs)}")
    return specs


def _gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a


def _corpus_specs() -> list[tuple[int, int, int, int, int]]:
    """Deterministic 65,792-frame corpus: 256 curated + 65,536 structured & seeded frames."""
    specs = _curated_specs()
    # 16,384 structured frames covering exact level-bar ties, +10% ties, integer k_ser,
    # 12 u8-admissible stiffnesses, and u32 overflow regimes
    adm12 = (4, 5, 8, 10, 20, 25, 40, 50, 100, 125, 200, 250)
    for idx in range(16384):
        kind = idx & 7
        if kind == 0:
            # Level-bar exact ties with non-power-of-two L (triggers f64 x1 != x2!)
            L = 3 + (idx % 200)
            a = 1 + ((idx // 7) % (L - 1))
            m = 1 + ((idx // 13) % 250)
            k1 = (L - a) * m
            k2 = a * m
            f = 1 + (idx % 500)
            specs.append((k1, k2, f, a, L))
        elif kind == 1:
            # Exact +10% ties: (5*s, 2*s, f, 1*m, 7*m) or (2*s, 5*s, f, 4*m, 7*m)
            s = 1 + (idx % 5000)
            m = 1 + ((idx // 17) % 100)
            f = 1 + (idx % 1000)
            if (idx >> 3) & 1:
                specs.append((5 * s, 2 * s, f, m, 7 * m))
            else:
                specs.append((2 * s, 5 * s, f, 4 * m, 7 * m))
        elif kind == 2:
            # Integer series stiffnesses: k1 = m*p*(p+q), k2 = m*q*(p+q) -> k_ser = m*p*q
            p = 1 + (idx % 11)
            q = 1 + ((idx // 11) % 11)
            m = 1 + ((idx // 121) % 200)
            k1 = min(65535, m * p * (p + q))
            k2 = min(65535, m * q * (p + q))
            L = p + q
            a = q if (idx & 8) else (idx % (L + 1))
            specs.append((k1, k2, 10 + (idx % 100), a, L))
        elif kind == 3:
            # Admissible u8 compliance pairs with eccentric bar sweep
            k1 = adm12[idx % 12]
            k2 = adm12[(idx // 12) % 12]
            L = 1 + (idx % 100)
            a = (idx // 3) % (L + 1)
            specs.append((k1, k2, 1 + (idx % 255), a, L))
        elif kind == 4:
            # Large u16 values triggering u32 overflow in k1*k2*L^2 and 10*diff^2
            k1 = 10000 + (idx % 55536)
            k2 = 10000 + ((idx * 7) % 55536)
            f = 5000 + ((idx * 13) % 60536)
            L = 2000 + (idx % 14384)
            a = (idx * 31) % (L + 1)
            specs.append((k1, k2, f, a, L))
        elif kind == 5:
            # Equal-stiffness pairs (ratio == 4) with varied load positions
            k = 1 + (idx % 65535)
            L = 2 + (idx % 1000)
            a = (L // 2) if (idx & 8) else ((idx * 5) % (L + 1))
            specs.append((k, k, 1 + (idx % 5000), a, L))
        elif kind == 6:
            # Near-boundary +/- 1 tilts around exact level bar
            L = 5 + (idx % 500)
            a = 1 + ((idx // 5) % (L - 1))
            m = 1 + ((idx // 11) % 100)
            k1 = (L - a) * m
            k2 = a * m
            a_off = max(0, min(L, a + (1 if (idx & 8) else -1)))
            specs.append((k1, k2, 1 + (idx % 1000), a_off, L))
        else:
            # Invalid-domain edge mix (k1=0, k2=0, f=0, L=0, L>16383, a>L)
            sub = (idx >> 3) % 6
            if sub == 0:
                specs.append((0, 1 + (idx % 1000), 10, 1, 2))
            elif sub == 1:
                specs.append((1 + (idx % 1000), 0, 10, 1, 2))
            elif sub == 2:
                specs.append((100, 200, 0, 1, 2))
            elif sub == 3:
                specs.append((100, 200, 10, 0, 0))
            elif sub == 4:
                specs.append((100, 200, 10, 1, 16384 + (idx % 40000)))
            else:
                L = 1 + (idx % 1000)
                specs.append((100, 200, 10, L + 1 + (idx % 100), L))

    # 49,152 deterministic splitmix64 frames
    state = 0x519A5E19C0FFEE19
    for _ in range(49152):
        state, w0 = _splitmix64(state)
        state, w1 = _splitmix64(state)
        k1 = w0 & 0xFFFF
        k2 = (w0 >> 16) & 0xFFFF
        force = (w0 >> 32) & 0xFFFF
        beam_l = (w0 >> 48) & 0xFFFF
        if (w1 & 7) != 0:
            # Bias 7/8 of random stream into valid domain
            k1 = 1 + (k1 % 65535)
            k2 = 1 + (k2 % 65535)
            force = 1 + (force % 65535)
            beam_l = 1 + (beam_l % BEAM_L_MAX)
            load_a = ((w1 >> 16) & 0xFFFF) % (beam_l + 1)
        else:
            load_a = (w1 >> 16) & 0xFFFF
        specs.append((k1, k2, force, load_a, beam_l))

    require(len(specs) == 65792, f"Expected 65,792 corpus specs, got {len(specs)}")
    return specs


def build_corpus() -> dict:
    """Build deterministic 65,792-frame corpus and exact `fractions.Fraction` reference output,
    plus verify the `compliance-sum.json` 1..255 non-integer closure count (64,494 / 65,025)."""
    # Verify compliance-sum.json §V exhaustive u8 closure counts directly
    non_int_255 = sum(1 for a in range(1, 256) for b in range(1, 256) if (a * b) % (a + b) != 0)
    adm_u8_1000 = [k for k in range(1, 256) if 1000 % k == 0 and 1 <= (1000 // k) <= 255]
    require(non_int_255 == 64494, f"Expected 64,494 non-integer u8 series stiffnesses, got {non_int_255}")
    require(adm_u8_1000 == [4, 5, 8, 10, 20, 25, 40, 50, 100, 125, 200, 250],
            f"Unexpected 12 admissible u8 compliance stiffnesses: {adm_u8_1000}")

    specs = _corpus_specs()
    inp = bytearray()
    out = bytearray()
    counts = {
        "valid": 0,
        "invalid": 0,
        "series_stiffness_int": 0,
        "admissible_u8_compliance": 0,
        "ratio_eq4": 0,
        "level_bar": 0,
        "tilts_spring1": 0,
        "tilts_spring2": 0,
        "within_10pct_parallel": 0,
    }
    for sp in specs:
        inp.extend(pack_input(*sp))
        flags, kn, kd, xn, xd = exact_spring_fraction(*sp)
        out.extend(pack_output(flags, kn, kd, xn, xd))
        if flags & FLAG_VALID:
            counts["valid"] += 1
            if flags & FLAG_SERIES_INT:
                counts["series_stiffness_int"] += 1
            if flags & FLAG_ADM_U8:
                counts["admissible_u8_compliance"] += 1
            if flags & FLAG_RATIO_EQ4:
                counts["ratio_eq4"] += 1
            if flags & FLAG_LEVEL_BAR:
                counts["level_bar"] += 1
            if flags & FLAG_TILTS_SPRING1:
                counts["tilts_spring1"] += 1
            if flags & FLAG_TILTS_SPRING2:
                counts["tilts_spring2"] += 1
            if flags & FLAG_WITHIN_10PCT:
                counts["within_10pct_parallel"] += 1
        else:
            counts["invalid"] += 1

    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": len(specs),
        "inp": inp_bytes,
        "out": out_bytes,
        "counts": counts,
        "u8_non_integer_series_pairs": non_int_255,
        "u8_admissible_stiffness_count": len(adm_u8_1000),
        "corpus_input_sha256": sha256(inp_bytes).hexdigest(),
        "corpus_output_sha256": sha256(out_bytes).hexdigest(),
    }


def run_binary(executable: Path, data: bytes) -> tuple[int, bytes, bytes]:
    res = subprocess.run([str(executable)], input=data, capture_output=True, check=False)
    return res.returncode, res.stdout, res.stderr


def run_irregular_chunks(executable: Path, data: bytes, chunk_sizes: tuple[int, ...]) -> bytes:
    """Stream input in irregular chunk sizes across OS pipes to test carry & partial reads."""
    with subprocess.Popen(
        [str(executable)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        require(proc.stdin is not None and proc.stdout is not None and proc.stderr is not None,
                "Expected pipes")
        out_chunks: list[bytes] = []
        err_chunks: list[bytes] = []

        def drain(stream, bucket):
            while True:
                buf = stream.read(4096)
                if not buf:
                    break
                bucket.append(buf)

        t_out = threading.Thread(target=drain, args=(proc.stdout, out_chunks))
        t_err = threading.Thread(target=drain, args=(proc.stderr, err_chunks))
        t_out.start()
        t_err.start()

        pos = 0
        idx = 0
        while pos < len(data):
            sz = chunk_sizes[idx % len(chunk_sizes)]
            proc.stdin.write(data[pos : pos + sz])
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
    """Verify all 14 spring-compose (#19) & numerical-failure witnesses on the live ELF."""
    named = [
        ("compliance_200_500_level_5_7", (200, 500, 10, 5, 7)),
        ("compliance_200_500_midpoint_tilt1", (200, 500, 10, 1, 2)),
        ("compliance_100_250_u8_trap_level", (100, 250, 10, 5, 7)),
        ("equal_100_100_ratio4_all_pass", (100, 100, 10, 1, 2)),
        ("exact_10pct_boundary_tilt2", (200, 500, 10, 6, 7)),
        ("exact_10pct_boundary_tilt1", (200, 500, 10, 4, 7)),
        ("f64_exact_10pct_tie_15_6_1_7", (15, 6, 10, 1, 7)),
        ("f64_exact_int_stiffness_10_15", (10, 15, 10, 3, 5)),
        ("non_u8_admissible_k1_2_c500", (2, 500, 10, 1, 2)),
        ("u32_wrap_50k_60k_beam10k", (50000, 60000, 50000, 6000, 10000)),
        ("max_domain_corner_65535_16383", (65535, 65535, 65535, 0, 16383)),
        ("zero_k1_rejected", (0, 500, 10, 1, 2)),
        ("load_past_beam_end_rejected", (200, 500, 10, 8, 7)),
        ("beam_l_over_16383_rejected", (200, 500, 10, 1, 16384)),
    ]
    inp = b"".join(pack_input(*sp) for _, sp in named)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(named) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(named):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_spring_fraction(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "k_ser_num": got[1],
            "k_ser_den": got[2],
            "x_load_num": got[3],
            "x_load_den": got[4],
        }

    require(records["compliance_200_500_level_5_7"]["flags_hex"] == "0x95"
            and records["compliance_200_500_level_5_7"]["k_ser_num"] == 100000
            and records["compliance_200_500_level_5_7"]["k_ser_den"] == 700,
            "compliance_200_500_level_5_7 mismatch")
    require(records["compliance_200_500_midpoint_tilt1"]["flags_hex"] == "0x25"
            and records["compliance_200_500_midpoint_tilt1"]["x_load_num"] == 7000
            and records["compliance_200_500_midpoint_tilt1"]["x_load_den"] == 400000,
            "compliance_200_500_midpoint_tilt1 mismatch")
    require(records["equal_100_100_ratio4_all_pass"]["flags_hex"] == "0x9f",
            "equal_100_100_ratio4_all_pass mismatch")
    require((int(records["f64_exact_10pct_tie_15_6_1_7"]["flags_hex"], 16) & FLAG_WITHIN_10PCT) != 0,
            "f64_exact_10pct_tie_15_6_1_7 must set WITHIN_10PCT")
    require((unpack_output(_expected_f64_frame(15, 6, 10, 1, 7))[0] & FLAG_WITHIN_10PCT) == 0,
            "IEEE-754 f64 must fail WITHIN_10PCT on (15, 6, 10, 1, 7)")
    require((int(records["f64_exact_int_stiffness_10_15"]["flags_hex"], 16) & FLAG_SERIES_INT) != 0,
            "f64_exact_int_stiffness_10_15 must set SERIES_INT")
    require((unpack_output(_expected_f64_frame(10, 15, 10, 3, 5))[0] & FLAG_SERIES_INT) == 0,
            "IEEE-754 f64 must fail SERIES_INT on (10, 15, 10, 3, 5)")
    require((unpack_output(_expected_f64_frame(200, 500, 10, 5, 7))[0] & FLAG_LEVEL_BAR) == 0,
            "IEEE-754 f64 must fail LEVEL_BAR on (200, 500, 10, 5, 7)")
    require((unpack_output(_expected_f64_frame(100, 250, 10, 5, 7))[0] & FLAG_LEVEL_BAR) == 0,
            "IEEE-754 f64 must fail LEVEL_BAR on (100, 250, 10, 5, 7)")
    require((int(records["non_u8_admissible_k1_2_c500"]["flags_hex"], 16) & FLAG_ADM_U8) == 0,
            "k1=2 (c=500 > 255) must clear ADM_U8")
    require(records["zero_k1_rejected"]["flags_hex"] == "0x00", "zero_k1_rejected")
    require(records["load_past_beam_end_rejected"]["flags_hex"] == "0x00", "load_past_beam_end_rejected")
    require(records["beam_l_over_16383_rejected"]["flags_hex"] == "0x00", "beam_l_over_16383_rejected")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `spring_io` ELF."""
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

    pipe_n = 512
    pipe_in = corpus["inp"][: pipe_n * IN_FRAME_BYTES]
    pipe_exp = corpus["out"][: pipe_n * OUT_FRAME_BYTES]
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 7, 9, 11, 29, 53, 4001))
    require(pipe_out == pipe_exp, "Odd-chunk OS pipe streaming mismatch")

    prefix_in = corpus["inp"][: 3 * IN_FRAME_BYTES]
    prefix_exp = corpus["out"][: 3 * OUT_FRAME_BYTES]
    for rem in range(1, IN_FRAME_BYTES):
        rc_t1, out_t1, err_t1 = run_binary(executable, corpus["inp"][:rem])
        require(rc_t1 == 1 and out_t1 == b"" and err_t1 == b"", f"Standalone truncation {rem} failed: rc={rc_t1}")
        rc_t2, out_t2, err_t2 = run_binary(executable, prefix_in + corpus["inp"][:rem])
        require(rc_t2 == 1 and out_t2 == prefix_exp and err_t2 == b"", f"Prefixed truncation {rem} failed: rc={rc_t2}")

    dev_full_checked = False
    if Path("/dev/full").exists():
        with open("/dev/full", "wb") as full_out:
            res_f = subprocess.run(
                [str(executable)],
                input=corpus["inp"][: 400 * IN_FRAME_BYTES],
                stdout=full_out,
                stderr=subprocess.PIPE,
                check=False,
            )
        require(res_f.returncode == 2 and res_f.stderr == b"",
                f"/dev/full write error check failed: rc={res_f.returncode}, err={res_f.stderr!r}")
        dev_full_checked = True

    transcript = sha256(
        b"spring_io_v1:"
        + witness_summary["witness_output_sha256"].encode("ascii")
        + b":"
        + corpus["corpus_input_sha256"].encode("ascii")
        + b":"
        + corpus["corpus_output_sha256"].encode("ascii")
        + b":pipe_ok:trunc_1_9_ok:dev_full_ok"
    ).hexdigest()

    return {
        "elf_sha256": elf_sha,
        "corpus_frames": corpus["frames"],
        "corpus_counts": corpus["counts"],
        "u8_non_integer_series_pairs": corpus["u8_non_integer_series_pairs"],
        "u8_admissible_stiffness_count": corpus["u8_admissible_stiffness_count"],
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
        "witness_summary": witness_summary,
        "pipe_frames_checked": pipe_n,
        "truncation_remainders_checked": list(range(1, IN_FRAME_BYTES)),
        "dev_full_exit2_checked": dev_full_checked,
        "transcript_sha256": transcript,
    }


# ── C baselines & isolated Peak RSS (`fork+execve+wait4`) benchmark harness

C_RSS_HARNESS_SOURCE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) return 99;
    const char *rss_path = argv[1];
    pid_t pid = fork();
    if (pid < 0) return 98;
    if (pid == 0) {
        execv(argv[2], &argv[2]);
        _exit(97);
    }
    int status = 0;
    struct rusage ru;
    if (wait4(pid, &status, 0, &ru) < 0) return 96;
    FILE *fp = fopen(rss_path, "w");
    if (!fp) return 95;
    fprintf(fp, "%ld\n", ru.ru_maxrss);
    fclose(fp);
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    return 94;
}
"""

C_EXACT_U64_SOURCE = r"""
#include <stdint.h>
#include <unistd.h>

static inline uint16_t u16le(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static inline void put_u64le(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; i++) {
        p[i] = (uint8_t)(v & 0xFFu);
        v >>= 8;
    }
}

static int write_all(const uint8_t *buf, size_t n) {
    size_t off = 0;
    while (off < n) {
        ssize_t w = write(1, buf + off, n - off);
        if (w <= 0) return -1;
        off += (size_t)w;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000];
    uint8_t out_buf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *ip = in_buf + i * 10;
            uint8_t *op = out_buf + i * 33;
            uint16_t k1 = u16le(ip + 0);
            uint16_t k2 = u16le(ip + 2);
            uint16_t force = u16le(ip + 4);
            uint16_t load_a = u16le(ip + 6);
            uint16_t beam_l = u16le(ip + 8);
            uint8_t flags = 0;
            uint64_t kn = 0, kd = 0, xn = 0, xd = 0;
            if (k1 > 0 && k2 > 0 && force > 0 && beam_l > 0 && beam_l <= 16383u && load_a <= beam_l) {
                uint64_t k1q = k1, k2q = k2, fq = force, aq = load_a, lq = beam_l;
                uint64_t bq = (uint64_t)(beam_l - load_a);
                flags |= 1u;
                kn = k1q * k2q;
                kd = k1q + k2q;
                uint64_t qs = kn / kd;
                if (qs * kd == kn) flags |= 2u;
                uint64_t c1 = 1000ull / k1q;
                uint64_t c2 = 1000ull / k2q;
                if (c1 >= 1ull && c1 <= 255ull && c1 * k1q == 1000ull
                    && c2 >= 1ull && c2 <= 255ull && c2 * k2q == 1000ull) {
                    flags |= 4u;
                }
                if (k1 == k2) flags |= 8u;
                uint64_t t1 = aq * k1q;
                uint64_t t2 = bq * k2q;
                if (t1 == t2) flags |= 16u;
                if (t1 < t2) flags |= 32u;
                if (t2 < t1) flags |= 64u;
                uint64_t diff = (t1 >= t2) ? (t1 - t2) : (t2 - t1);
                xn = fq * (k2q * (bq * bq) + k1q * (aq * aq));
                xd = kn * (lq * lq);
                if (10ull * (diff * diff) <= xd) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, kn);
            put_u64le(op + 9, kd);
            put_u64le(op + 17, xn);
            put_u64le(op + 25, xd);
        }
        if (frames > 0 && write_all(out_buf, frames * 33) < 0) return 2;
        size_t rem = total - consumed;
        for (size_t j = 0; j < rem; j++) in_buf[j] = in_buf[consumed + j];
        carry = rem;
    }
}
"""

C_WRAPPING_U32_SOURCE = r"""
#include <stdint.h>
#include <unistd.h>

static inline uint16_t u16le(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static inline void put_u64le(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; i++) {
        p[i] = (uint8_t)(v & 0xFFu);
        v >>= 8;
    }
}

static int write_all(const uint8_t *buf, size_t n) {
    size_t off = 0;
    while (off < n) {
        ssize_t w = write(1, buf + off, n - off);
        if (w <= 0) return -1;
        off += (size_t)w;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000];
    uint8_t out_buf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *ip = in_buf + i * 10;
            uint8_t *op = out_buf + i * 33;
            uint16_t k1 = u16le(ip + 0);
            uint16_t k2 = u16le(ip + 2);
            uint16_t force = u16le(ip + 4);
            uint16_t load_a = u16le(ip + 6);
            uint16_t beam_l = u16le(ip + 8);
            uint8_t flags = 0;
            uint32_t kn = 0, kd = 0, xn = 0, xd = 0;
            if (k1 > 0 && k2 > 0 && force > 0 && beam_l > 0 && beam_l <= 16383u && load_a <= beam_l) {
                uint32_t k1w = k1, k2w = k2, fw = force, aw = load_a, lw = beam_l;
                uint32_t bw = (uint32_t)(beam_l - load_a);
                flags |= 1u;
                kn = k1w * k2w;
                kd = k1w + k2w;
                uint32_t qs = kn / kd;
                if (qs * kd == kn) flags |= 2u;
                uint32_t c1 = 1000u / k1w;
                uint32_t c2 = 1000u / k2w;
                if (c1 >= 1u && c1 <= 255u && c1 * k1w == 1000u
                    && c2 >= 1u && c2 <= 255u && c2 * k2w == 1000u) {
                    flags |= 4u;
                }
                if (k1 == k2) flags |= 8u;
                uint32_t t1 = aw * k1w;
                uint32_t t2 = bw * k2w;
                if (t1 == t2) flags |= 16u;
                if (t1 < t2) flags |= 32u;
                if (t2 < t1) flags |= 64u;
                uint32_t diff = (t1 >= t2) ? (t1 - t2) : (t2 - t1);
                xn = fw * (k2w * (bw * bw) + k1w * (aw * aw));
                xd = kn * (lw * lw);
                if (10u * (diff * diff) <= xd) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, (uint64_t)kn);
            put_u64le(op + 9, (uint64_t)kd);
            put_u64le(op + 17, (uint64_t)xn);
            put_u64le(op + 25, (uint64_t)xd);
        }
        if (frames > 0 && write_all(out_buf, frames * 33) < 0) return 2;
        size_t rem = total - consumed;
        for (size_t j = 0; j < rem; j++) in_buf[j] = in_buf[consumed + j];
        carry = rem;
    }
}
"""

C_FLOAT_TEMPLATE = r"""
#include <math.h>
#include <stdint.h>
#include <unistd.h>

static inline uint16_t u16le(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static inline void put_u64le(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; i++) {
        p[i] = (uint8_t)(v & 0xFFu);
        v >>= 8;
    }
}

static int write_all(const uint8_t *buf, size_t n) {
    size_t off = 0;
    while (off < n) {
        ssize_t w = write(1, buf + off, n - off);
        if (w <= 0) return -1;
        off += (size_t)w;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000];
    uint8_t out_buf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *ip = in_buf + i * 10;
            uint8_t *op = out_buf + i * 33;
            uint16_t k1 = u16le(ip + 0);
            uint16_t k2 = u16le(ip + 2);
            uint16_t force = u16le(ip + 4);
            uint16_t load_a = u16le(ip + 6);
            uint16_t beam_l = u16le(ip + 8);
            uint8_t flags = 0;
            uint64_t kn = 0, kd = 0, xn = 0, xd = 0;
            if (k1 > 0 && k2 > 0 && force > 0 && beam_l > 0 && beam_l <= 16383u && load_a <= beam_l) {
                uint64_t k1q = k1, k2q = k2, fq = force, aq = load_a, lq = beam_l;
                uint64_t bq = (uint64_t)(beam_l - load_a);
                flags |= 1u;
                kn = k1q * k2q;
                kd = k1q + k2q;
                xn = fq * (k2q * (bq * bq) + k1q * (aq * aq));
                xd = kn * (lq * lq);

                FTYPE fk1 = (FTYPE)k1;
                FTYPE fk2 = (FTYPE)k2;
                FTYPE ff = (FTYPE)force;
                FTYPE c_ser = ((FTYPE)1.0 / fk1) + ((FTYPE)1.0 / fk2);
                FTYPE k_ser = (FTYPE)1.0 / c_ser;
                if (k_ser == floor(k_ser)) flags |= 2u;

                FTYPE c1 = (FTYPE)1000.0 / fk1;
                FTYPE c2 = (FTYPE)1000.0 / fk2;
                if (c1 >= (FTYPE)1.0 && c1 <= (FTYPE)255.0 && c1 == floor(c1)
                    && c2 >= (FTYPE)1.0 && c2 <= (FTYPE)255.0 && c2 == floor(c2)) {
                    flags |= 4u;
                }

                FTYPE x_ser = ff * c_ser;
                FTYPE x_par = ff / (fk1 + fk2);
                if ((x_ser / x_par) == (FTYPE)4.0) flags |= 8u;

                FTYPE alpha = (FTYPE)load_a / (FTYPE)beam_l;
                FTYPE oma = (FTYPE)1.0 - alpha;
                FTYPE x1 = (ff * oma) / fk1;
                FTYPE x2 = (ff * alpha) / fk2;
                if (x1 == x2) flags |= 16u;
                if (x2 < x1) flags |= 32u;
                if (x1 < x2) flags |= 64u;

                FTYPE x_load = oma * x1 + alpha * x2;
                if (x_load <= ((FTYPE)1.1 * x_par)) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, kn);
            put_u64le(op + 9, kd);
            put_u64le(op + 17, xn);
            put_u64le(op + 25, xd);
        }
        if (frames > 0 && write_all(out_buf, frames * 33) < 0) return 2;
        size_t rem = total - consumed;
        for (size_t j = 0; j < rem; j++) in_buf[j] = in_buf[consumed + j];
        carry = rem;
    }
}
"""


def _expected_u32_wrapping_frame(k1: int, k2: int, force: int, load_a: int, beam_l: int) -> bytes:
    m32 = 0xFFFFFFFF
    flags = 0
    kn = kd = xn = xd = 0
    if k1 > 0 and k2 > 0 and force > 0 and beam_l > 0 and beam_l <= BEAM_L_MAX and load_a <= beam_l:
        b = (beam_l - load_a) & m32
        flags |= 1
        kn = (k1 * k2) & m32
        kd = (k1 + k2) & m32
        qs = kn // kd
        if ((qs * kd) & m32) == kn:
            flags |= 2
        c1 = 1000 // k1
        c2 = 1000 // k2
        if 1 <= c1 <= 255 and ((c1 * k1) & m32) == 1000 and 1 <= c2 <= 255 and ((c2 * k2) & m32) == 1000:
            flags |= 4
        if k1 == k2:
            flags |= 8
        t1 = (load_a * k1) & m32
        t2 = (b * k2) & m32
        if t1 == t2:
            flags |= 16
        if t1 < t2:
            flags |= 32
        if t2 < t1:
            flags |= 64
        diff = (t1 - t2) if t1 >= t2 else (t2 - t1)
        xn = (force * (((k2 * ((b * b) & m32)) & m32) + ((k1 * ((load_a * load_a) & m32)) & m32))) & m32
        xd = (kn * ((beam_l * beam_l) & m32)) & m32
        if ((10 * ((diff * diff) & m32)) & m32) <= xd:
            flags |= 128
    return pack_output(flags, kn, kd, xn, xd)


def _expected_f64_frame(k1: int, k2: int, force: int, load_a: int, beam_l: int) -> bytes:
    flags = 0
    kn = kd = xn = xd = 0
    if k1 > 0 and k2 > 0 and force > 0 and beam_l > 0 and beam_l <= BEAM_L_MAX and load_a <= beam_l:
        b = beam_l - load_a
        flags |= 1
        kn = k1 * k2
        kd = k1 + k2
        xn = force * (k2 * (b * b) + k1 * (load_a * load_a))
        xd = kn * (beam_l * beam_l)

        fk1, fk2, ff = float(k1), float(k2), float(force)
        c_ser = (1.0 / fk1) + (1.0 / fk2)
        k_ser = 1.0 / c_ser
        if k_ser == float(int(k_ser)):
            flags |= 2
        c1 = 1000.0 / fk1
        c2 = 1000.0 / fk2
        if 1.0 <= c1 <= 255.0 and c1 == float(int(c1)) and 1.0 <= c2 <= 255.0 and c2 == float(int(c2)):
            flags |= 4
        x_ser = ff * c_ser
        x_par = ff / (fk1 + fk2)
        if (x_ser / x_par) == 4.0:
            flags |= 8
        alpha = float(load_a) / float(beam_l)
        oma = 1.0 - alpha
        x1 = (ff * oma) / fk1
        x2 = (ff * alpha) / fk2
        if x1 == x2:
            flags |= 16
        if x2 < x1:
            flags |= 32
        if x1 < x2:
            flags |= 64
        x_load = oma * x1 + alpha * x2
        if x_load <= (1.1 * x_par):
            flags |= 128
    return pack_output(flags, kn, kd, xn, xd)


def _count_frame_mismatches(got: bytes, exp: bytes) -> tuple[int, int]:
    require(len(got) == len(exp), "Output length mismatch")
    n = len(exp) // OUT_FRAME_BYTES
    frame_mis = 0
    flag_mis = 0
    for i in range(n):
        g = got[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES]
        e = exp[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES]
        if g != e:
            frame_mis += 1
        if g[0] != e[0]:
            flag_mis += 1
    return frame_mis, flag_mis


def _time_binary_with_rss(
    harness_bin: Path, executable: Path, inp: bytes, expected_out: bytes, trials: int, tmp: Path
) -> dict:
    rss_file = tmp / f"{executable.name}.rss"

    def run_once() -> tuple[float, int, bytes]:
        t0 = time.perf_counter()
        res = subprocess.run(
            [str(harness_bin), str(rss_file), str(executable)],
            input=inp,
            capture_output=True,
            check=False,
        )
        dt = time.perf_counter() - t0
        require(res.returncode == 0 and res.stderr == b"",
                f"Benchmark binary {executable.name} failed: rc={res.returncode}, err={res.stderr!r}")
        rss_kib = int(rss_file.read_text("ascii").strip())
        return dt, rss_kib, res.stdout

    _, _, warm_out = run_once()
    require(warm_out == expected_out, f"Warmup stdout mismatch on {executable.name}")

    times: list[float] = []
    rss_vals: list[int] = []
    for _ in range(trials):
        dt, rss_kib, out = run_once()
        require(out == expected_out, f"Timed trial stdout mismatch on {executable.name}")
        times.append(dt)
        rss_vals.append(rss_kib)

    frames = len(inp) // IN_FRAME_BYTES
    med_s = statistics.median(times)
    fps = frames / med_s
    return {
        "trials": trials,
        "frames_per_trial": frames,
        "median_ms": round(med_s * 1000.0, 3),
        "min_ms": round(min(times) * 1000.0, 3),
        "max_ms": round(max(times) * 1000.0, 3),
        "median_frames_per_sec": round(fps, 1),
        "median_million_frames_per_sec": round(fps / 1e6, 3),
        "peak_rss_kib_median": int(statistics.median(rss_vals)),
        "peak_rss_kib_max": max(rss_vals),
    }


def _measure_python_rss_and_speed(harness_bin: Path, tmp: Path, mode: str, trials: int) -> dict:
    """Measure Python in-process throughput and isolated Peak RSS via the C fork+execve+wait4 harness."""
    rss_file = tmp / f"py_{mode}_rss.txt"
    pkg_dir = str(Path(__file__).resolve().parent)
    code = f"""
import json, statistics, sys, time
sys.path.insert(0, {pkg_dir!r})
import replay_spring_io as rs
specs = rs._corpus_specs()
def run_one():
    if {mode!r} == "f64":
        return b"".join(rs._expected_f64_frame(*sp) for sp in specs)
    return b"".join(rs.pack_output(*rs.exact_spring_fraction(*sp)) for sp in specs)
out0 = run_one()
ts = []
for _ in range({trials}):
    t0 = time.perf_counter()
    out = run_one()
    dt = time.perf_counter() - t0
    if out != out0:
        raise ValueError("Python benchmark non-determinism")
    ts.append(dt)
med = statistics.median(ts)
print(json.dumps({{
    "trials": {trials},
    "frames_per_trial": len(specs),
    "median_ms": round(med * 1000.0, 3),
    "median_million_frames_per_sec": round((len(specs) / med) / 1e6, 5),
}}))
"""
    res = subprocess.run(
        [str(harness_bin), str(rss_file), sys.executable, "-B", "-I", "-c", code],
        capture_output=True, text=True, check=True,
    )
    require(res.stderr == "", f"Python {mode} benchmark emitted stderr: {res.stderr!r}")
    data = json.loads(res.stdout)
    data["peak_rss_kib"] = int(rss_file.read_text("ascii").strip())
    return data


def benchmark(executable: Path, executable_o3: Path | None = None, repeats: int = 8, trials: int = 5) -> dict:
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
            ("c_o2_f32", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=float"], ["-lm"]),
            ("c_o2_f64", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=double"], ["-lm"]),
        ):
            src_p = tmp / f"{tag}.c"
            bin_p = tmp / tag
            src_p.write_text(src, encoding="utf-8")
            subprocess.run([gcc, *cflags, str(src_p), "-o", str(bin_p), *ldflags], check=True)
            c_bins[tag] = bin_p

        rc_u32, c_u32_out, err_u32 = run_binary(c_bins["c_o2_u32"], single_in)
        require(rc_u32 == 0 and err_u32 == b"" and c_u32_out == u32_single_out,
                "C u32 wrapping stream diverged from Python model")
        rc_f64, c_f64_out, err_f64 = run_binary(c_bins["c_o2_f64"], single_in)
        require(rc_f64 == 0 and err_f64 == b"" and c_f64_out == f64_single_out,
                "C f64 stream diverged from Python f64 model")
        rc_f32, c_f32_out, err_f32 = run_binary(c_bins["c_o2_f32"], single_in)
        require(rc_f32 == 0 and err_f32 == b"" and len(c_f32_out) == len(single_out),
                "C f32 stream failed")
        f32_mis, f32_flag_mis = _count_frame_mismatches(c_f32_out, single_out)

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
                "1/(1/k1+1/k2), 1000/k, x_ser/x_par == 4, x1 vs x2 with alpha = a/L, and "
                "x_load <= 1.1*x_par directly in floating point; exact u64 diagnostic fields "
                "emitted to isolate pure FP flag misclassifications."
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
            ("c_o2_f32_stream", "c_o2_f32", c_f32_out * repeats, f32_mis, f32_flag_mis),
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Compiled spring_io ELF (o3=False)")
    parser.add_argument("--o3", type=Path, help="Optional compiled spring_io.o3 ELF (o3=True, whole_program=True)")
    parser.add_argument("--benchmark", action="store_true", help="Also run Throughput + Peak RSS benchmarks")
    parser.add_argument("--output", type=Path, help="Write JSON report to file")
    args = parser.parse_args(argv)

    rep = check(args.executable)
    payload: dict = {"replay": rep}
    if args.o3 is not None:
        rep_o3 = check(args.o3)
        require(rep["transcript_sha256"] == rep_o3["transcript_sha256"],
                "Dual-profile O3 ELF transcript diverged from scalar ELF")
        payload["replay_o3"] = rep_o3
        payload["dual_profile_byte_identical"] = True
    if args.benchmark:
        payload["benchmark"] = benchmark(args.executable, executable_o3=args.o3)

    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
