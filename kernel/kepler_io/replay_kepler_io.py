"""Stage 3 dual-profile Kepler's Harmonic Third Law (`T^2 / a^3 = const`) replay,
Kepler (1619) *Harmonices Mundi* Item XI, modern JPL Table 1 classical 6-planet /
inner / outer Solar System, Galilean moons, & TRAPPIST-1 exoplanet witness verification,
65,792-frame corpus oracle, odd-chunk OS pipe / truncation / `/dev/full` checks, and
Throughput + Peak RSS benchmarks for `kepler_io` (`o3=False`) and `kepler_io.o3`
(`o3=True, whole_program=True`; Featured Task `#26`).

Every frame is validated independently against Python `fractions.Fraction` exact rational
orbital constants `K = Fraction(t * t, a ** 3)` without pre-clearing denominators.
All checks use explicit runtime validation (zero bare `assert`) so behavior is
byte-identical under `python3 -B -I` and `python3 -B -I -O`.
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


IN_FRAME_BYTES = 12
OUT_FRAME_BYTES = 25
CURATED_FRAMES = 256
STRESS_FRAMES = 65536
TOTAL_CORPUS_FRAMES = CURATED_FRAMES + STRESS_FRAMES  # 65,792

T_MAX = 3300
A_MAX = 2000
U32_MAX = 0xFFFFFFFF

FLAG_SAFE_DOMAIN = 0x01
FLAG_EXACT_RAT = 0x02
FLAG_TOL_200 = 0x04
FLAG_TOL_100 = 0x08
FLAG_LT_RAT = 0x10
FLAG_GT_RAT = 0x20
FLAG_U32_CUBE_OVERFLOW = 0x40


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises the x86-64-v3 flags (avx2, bmi1, bmi2)
    used by the compiled Rattle ELFs (`kepler_io.elf` and `kepler_io_o3.elf`)."""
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


def pack_input(t1: int, a1: int, t2: int, a2: int) -> bytes:
    return struct.pack("<IHIH", t1, a1, t2, a2)


def unpack_input(chunk: bytes) -> tuple[int, int, int, int]:
    require(len(chunk) == IN_FRAME_BYTES, f"Expected {IN_FRAME_BYTES}-byte input frame")
    return struct.unpack("<IHIH", chunk)


def pack_output(flags: int, c1: int, c2: int, abs_diff: int) -> bytes:
    return struct.pack("<B3Q", flags, c1, c2, abs_diff)


def unpack_output(chunk: bytes) -> tuple[int, int, int, int]:
    require(len(chunk) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES}-byte output frame")
    return struct.unpack("<B3Q", chunk)


def exact_kepler_fraction(t1: int, a1: int, t2: int, a2: int) -> tuple[int, int, int, int]:
    """Independent exact rational oracle directly in Python `fractions.Fraction`.

    Computes `K1 = Fraction(t1*t1, a1**3)` and `K2 = Fraction(t2*t2, a2**3)` directly
    in Q without pre-clearing denominators, checks trichotomy and implication chains,
    and checks naive `u32` cube overflow `a^3 > 2^32 - 1`.
    """
    safe = (0 < t1 <= T_MAX) and (0 < a1 <= A_MAX) and (0 < t2 <= T_MAX) and (0 < a2 <= A_MAX)
    if not safe:
        return 0, 0, 0, 0

    k1 = Fraction(t1 * t1, a1 * a1 * a1)
    k2 = Fraction(t2 * t2, a2 * a2 * a2)
    diff_k = abs(k2 - k1)

    exact = k1 == k2
    tol200 = diff_k <= k1 / 200
    tol100 = diff_k <= k1 / 100
    lt = k1 < k2
    gt = k2 < k1
    u32_ovf = (a1 * a1 * a1 > U32_MAX) or (a2 * a2 * a2 > U32_MAX)

    # Cross-check proved algebraic laws directly in Q:
    require(int(exact) + int(lt) + int(gt) == 1, f"Trichotomy violated on {(t1, a1, t2, a2)}")
    if exact:
        require(tol200 and tol100, f"Exact -> tol chain violated on {(t1, a1, t2, a2)}")
    if tol200:
        require(tol100, f"Tol200 -> Tol100 chain violated on {(t1, a1, t2, a2)}")

    c1 = (t1 * t1) * (a2 * a2 * a2)
    c2 = (t2 * t2) * (a1 * a1 * a1)
    abs_diff = abs(c1 - c2)

    flags = (
        FLAG_SAFE_DOMAIN
        | (FLAG_EXACT_RAT if exact else 0)
        | (FLAG_TOL_200 if tol200 else 0)
        | (FLAG_TOL_100 if tol100 else 0)
        | (FLAG_LT_RAT if lt else 0)
        | (FLAG_GT_RAT if gt else 0)
        | (FLAG_U32_CUBE_OVERFLOW if u32_ovf else 0)
    )
    return flags, c1, c2, abs_diff


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


# Primary astrophysical catalogs inside the safe u64 domain (0 < T <= 3300, 0 < a <= 2000):
# Classical 6 planets (Mercury-Saturn): modern JPL Table 1 quantized to (0.01 yr, 0.005 AU).
CLASSICAL_6_JPL_TABLE1 = [
    ("Mercury", 24, 77),
    ("Venus", 62, 145),
    ("Earth", 100, 200),
    ("Mars", 188, 305),
    ("Jupiter", 1186, 1041),
    ("Saturn", 2945, 1907),
]

INNER_PLANETS_QUARTER_DAY_MAU = [
    ("Mercury", 352, 387),
    ("Venus", 899, 723),
    ("Earth", 1461, 1000),
    ("Mars", 2748, 1524),
]

# Outer giant planets (modern JPL Table 1 quantized to 0.05 yr, 0.02 AU; Uranus 19.189 AU -> 959).
OUTER_PLANETS_TWENTIETH_YR = [
    ("Jupiter", 237, 260),
    ("Saturn", 589, 477),
    ("Uranus", 1680, 959),
    ("Neptune", 3296, 1503),
]

GALILEAN_MOONS_CENTIDAY_KKM = [
    ("Io", 177, 422),
    ("Europa", 355, 671),
    ("Ganymede", 715, 1070),
    ("Callisto", 1669, 1883),
]

TRAPPIST1_CENTIDAY_5E5_AU = [
    ("b", 151, 231),
    ("c", 242, 316),
    ("d", 405, 445),
    ("e", 610, 585),
    ("f", 921, 770),
    ("g", 1235, 937),
    ("h", 1877, 1238),
]


def _curated_specs() -> list[tuple[int, int, int, int]]:
    """Build 256 curated primary-source Kepler 1619, Solar System, Galilean, TRAPPIST-1,
    domain-boundary, u32 cube-overflow, f32 exact-failure, and f64 tolerance-boundary witnesses."""
    specs: list[tuple[int, int, int, int]] = []

    # 0: Kepler (1619) Lib. V Cap. III Item XI exact ratio (27, 9) vs (8, 4) -> 46,656
    specs.append((27, 9, 8, 4))
    # 1: Modern JPL Table 1 Saturn vs Earth in (0.01 yr, 0.005 AU): within 0.50%/1.00% AND u32 cube overflow (1907 >= 1626)
    specs.append((2945, 1907, 100, 200))
    # 2: Inner planets Earth vs Mars in (0.25 d, mAU): within 0.50%
    specs.append((1461, 1000, 2748, 1524))
    # 3: Outer giants Jupiter vs Neptune in (0.05 yr, 0.02 AU): within 0.50%
    specs.append((237, 260, 3296, 1503))
    # 4: Galilean moons Io vs Callisto in (0.01 d, 10^3 km): within 0.50% AND u32 cube overflow (1883 >= 1626)
    specs.append((177, 422, 1669, 1883))
    # 5: TRAPPIST-1 exoplanets e vs f in (0.01 d, 5e-5 AU): within 1.00%
    specs.append((610, 585, 921, 770))
    # 6: Cross-central-body Earth-Sun vs Moon-Earth: rejected (K1 < K2, fails both tolerances)
    specs.append((1461, 1000, 109, 3))
    # 7: 75-bit Uranus (30687 d, 19189 mAU) vs Neptune (60190 d, 30070 mAU) wraparound: rejected outside safe u64 box
    specs.append((30687, 19189, 60190, 30070))
    # 8: Scaled tolerance overflow edge (T = 3500 > 3300, a = 2000): rejected outside safe box
    specs.append((3500, 2000, 3500, 2000))
    # 9..12: Zero-input vacuity rejections
    specs.append((0, 0, 1461, 1000))
    specs.append((27, 0, 8, 4))
    specs.append((27, 9, 0, 4))
    specs.append((27, 9, 8, 0))
    # 13..15: Exact u32 cube-overflow threshold 1625 vs 1626
    specs.append((100, 1625, 100, 1625))
    specs.append((100, 1626, 100, 1625))
    specs.append((100, 1625, 100, 1626))
    # 16..18: Extreme safe-box corners (max c1 = 8.712e16, max 201*c1 = 1.751112e19 < 2^64)
    specs.append((3300, 2000, 3300, 2000))
    specs.append((3300, 1, 1, 2000))
    specs.append((1, 2000, 3300, 1))
    # 19..22: Box-edge just-outside rejections (T = 3301, a = 2001)
    specs.append((3301, 2000, 100, 200))
    specs.append((3300, 2001, 100, 200))
    specs.append((100, 200, 3301, 2000))
    specs.append((100, 200, 3300, 2001))

    # All 15 unordered pairs of Classical 6 planets (modern JPL Table 1, 23..37)
    for i in range(len(CLASSICAL_6_JPL_TABLE1)):
        for j in range(i + 1, len(CLASSICAL_6_JPL_TABLE1)):
            _, t1, a1 = CLASSICAL_6_JPL_TABLE1[i]
            _, t2, a2 = CLASSICAL_6_JPL_TABLE1[j]
            specs.append((t1, a1, t2, a2))

    # All 6 pairs of inner planets (38..43)
    for i in range(len(INNER_PLANETS_QUARTER_DAY_MAU)):
        for j in range(i + 1, len(INNER_PLANETS_QUARTER_DAY_MAU)):
            _, t1, a1 = INNER_PLANETS_QUARTER_DAY_MAU[i]
            _, t2, a2 = INNER_PLANETS_QUARTER_DAY_MAU[j]
            specs.append((t1, a1, t2, a2))

    # All 6 pairs of outer giants (44..49)
    for i in range(len(OUTER_PLANETS_TWENTIETH_YR)):
        for j in range(i + 1, len(OUTER_PLANETS_TWENTIETH_YR)):
            _, t1, a1 = OUTER_PLANETS_TWENTIETH_YR[i]
            _, t2, a2 = OUTER_PLANETS_TWENTIETH_YR[j]
            specs.append((t1, a1, t2, a2))

    # All 6 pairs of Galilean moons (50..55)
    for i in range(len(GALILEAN_MOONS_CENTIDAY_KKM)):
        for j in range(i + 1, len(GALILEAN_MOONS_CENTIDAY_KKM)):
            _, t1, a1 = GALILEAN_MOONS_CENTIDAY_KKM[i]
            _, t2, a2 = GALILEAN_MOONS_CENTIDAY_KKM[j]
            specs.append((t1, a1, t2, a2))

    # All 21 pairs of TRAPPIST-1 exoplanets (56..76)
    for i in range(len(TRAPPIST1_CENTIDAY_5E5_AU)):
        for j in range(i + 1, len(TRAPPIST1_CENTIDAY_5E5_AU)):
            _, t1, a1 = TRAPPIST1_CENTIDAY_5E5_AU[i]
            _, t2, a2 = TRAPPIST1_CENTIDAY_5E5_AU[j]
            specs.append((t1, a1, t2, a2))

    # Exact f64 0.50% boundary false-negative witnesses: |K2 - K1| == K1 / 200 in Q (77..136)
    # Family: t1 = 201*v, a1 = 201*u, t2 = 200*v, a2 = 200*u  =>  K2/K1 = 201/200 (exact +0.50%)
    for u in range(1, 10):
        for v in range(1, 7):
            if 201 * v <= T_MAX and 201 * u <= A_MAX and len(specs) < 120:
                specs.append((201 * v, 201 * u, 200 * v, 200 * u))
    # Lower 0.50% boundary: t1 = 199*v, a1 = 199*u, t2 = 200*v, a2 = 200*u => K2/K1 = 199/200 (exact -0.50%)
    for u in range(1, 7):
        for v in range(1, 4):
            if 200 * v <= T_MAX and 200 * u <= A_MAX and len(specs) < 140:
                specs.append((199 * v, 199 * u, 200 * v, 200 * u))

    # Exact f64 1.00% boundary false-negative witnesses: |K2 - K1| == K1 / 100 in Q (140..190)
    for u in range(1, 10):
        for v in range(1, 7):
            if 101 * v <= T_MAX and 101 * u <= A_MAX and len(specs) < 175:
                specs.append((101 * v, 101 * u, 100 * v, 100 * u))
    for u in range(1, 8):
        for v in range(1, 4):
            if 100 * v <= T_MAX and 100 * u <= A_MAX and len(specs) < 195:
                specs.append((99 * v, 99 * u, 100 * v, 100 * u))

    # Exact f32 exact-equality false-negative witnesses: (m^3*t0, m^2*a0) vs (n^3*t0, n^2*a0) (195..256)
    f32_seeds = [
        (125, 175, 343, 343),
        (27, 99, 125, 275),
        (64, 112, 343, 343),
        (27, 63, 343, 343),
        (27, 117, 125, 325),
        (64, 144, 343, 441),
        (125, 225, 343, 441),
        (216, 252, 343, 343),
    ]
    for tup in f32_seeds:
        if len(specs) < CURATED_FRAMES:
            specs.append(tup)
    for m in range(2, 11):
        for n in range(m + 1, 12):
            for t0 in (1, 2, 3):
                for a0 in (5, 7, 11, 13):
                    t1, a1 = (m ** 3) * t0, (m ** 2) * a0
                    t2, a2 = (n ** 3) * t0, (n ** 2) * a0
                    if t2 <= T_MAX and a2 <= A_MAX and len(specs) < CURATED_FRAMES:
                        specs.append((t1, a1, t2, a2))

    require(len(specs) == CURATED_FRAMES, f"Expected {CURATED_FRAMES} curated frames, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int]]:
    """Deterministic 65,792-frame corpus (256 curated + 65,536 structured/seeded stress frames)."""
    specs = _curated_specs()

    # Exact resonant & tolerance-boundary pools so the 65,536 stress frames thoroughly cover
    # exact K1=K2, 0.50%/1.00% boundaries (exposing f64/f32 rounding), u32 cube overflow (>1625),
    # out-of-box rejection, and full-range fuzz.
    rng = 0x16194A4D041CE511
    for idx in range(STRESS_FRAMES):
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        bucket = idx & 7
        if bucket == 0:
            # Exact resonant integer Kepler pairs: (m^3 * t0, m^2 * a0) vs (n^3 * t0, n^2 * a0)
            m = 1 + int(x % 9)
            n = 1 + int((x >> 8) % 9)
            max_t0 = max(1, T_MAX // (max(m, n) ** 3))
            max_a0 = max(1, A_MAX // (max(m, n) ** 2))
            t0 = 1 + int((y) % max_t0)
            a0 = 1 + int((y >> 16) % max_a0)
            specs.append(((m ** 3) * t0, (m ** 2) * a0, (n ** 3) * t0, (n ** 2) * a0))
        elif bucket == 1:
            # Exact f64 0.50% boundary (201/200 and 199/200) and +/-1 ULP neighbors
            u = 1 + int(x % 9)
            v = 1 + int((x >> 8) % 16)
            mode = int((y) & 3)
            if mode == 0:
                specs.append((201 * v, 201 * u, 200 * v, 200 * u))
            elif mode == 1:
                specs.append((199 * v, 199 * u, 200 * v, 200 * u))
            elif mode == 2:
                specs.append((201 * v, 201 * u, 200 * v + 1, 200 * u))
            else:
                specs.append((199 * v, 199 * u, 200 * v - 1 if 200 * v > 1 else 1, 200 * u))
        elif bucket == 2:
            # Exact f64 1.00% boundary (101/100 and 99/100) and +/-1 neighbors
            u = 1 + int(x % 19)
            v = 1 + int((x >> 8) % 32)
            mode = int((y) & 3)
            if mode == 0:
                specs.append((101 * v, 101 * u, 100 * v, 100 * u))
            elif mode == 1:
                specs.append((99 * v, 99 * u, 100 * v, 100 * u))
            elif mode == 2:
                specs.append((101 * v, 101 * u, 100 * v + 1, 100 * u))
            else:
                specs.append((99 * v, 99 * u, 100 * v - 1 if 100 * v > 1 else 1, 100 * u))
        elif bucket == 3:
            # High-semi-major-axis u32 cube-overflow regime (a in [1620..2000], T in [1..3300])
            a1 = 1620 + int(x % 381)
            a2 = 1620 + int((x >> 16) % 381)
            t1 = 1 + int(y % T_MAX)
            # Pick t2 near exact Kepler prediction for a2 so many pass tol200/tol100 too
            t2_est = int(round(t1 * ((a2 / a1) ** 1.5)))
            delta = int(((y >> 32) % 11) - 5)
            t2 = max(1, min(T_MAX, t2_est + delta))
            specs.append((t1, a1, t2, a2))
        elif bucket == 4:
            # Near-Kepler astronomical pairs across the full safe box
            a1 = 1 + int(x % A_MAX)
            a2 = 1 + int((x >> 16) % A_MAX)
            t1 = 1 + int(y % T_MAX)
            t2_est = int(round(t1 * ((a2 / a1) ** 1.5)))
            delta = int(((y >> 32) % 9) - 4)
            t2 = max(1, min(T_MAX, t2_est + delta))
            specs.append((t1, a1, t2, a2))
        elif bucket == 5:
            # Out-of-box & zero-input rejections (0, >3300, >2000, u32/u16 extremes)
            mode = int(x & 7)
            if mode == 0:
                specs.append((0, 1 + int(y % A_MAX), 1 + int((y >> 16) % T_MAX), 1 + int((y >> 32) % A_MAX)))
            elif mode == 1:
                specs.append((1 + int(y % T_MAX), 0, 1 + int((y >> 16) % T_MAX), 1 + int((y >> 32) % A_MAX)))
            elif mode == 2:
                specs.append((3301 + int(y % 100000), 1 + int((y >> 16) % A_MAX), 100, 200))
            elif mode == 3:
                specs.append((100, 2001 + int(y % 60000), 100, 200))
            elif mode == 4:
                specs.append((100, 200, 3301 + int(y % 100000), 200))
            elif mode == 5:
                specs.append((100, 200, 100, 2001 + int(y % 60000)))
            elif mode == 6:
                specs.append((int(x & 0xFFFFFFFF), int((x >> 32) & 0xFFFF), int(y & 0xFFFFFFFF), int((y >> 32) & 0xFFFF)))
            else:
                specs.append((0, 0, 0, 0))
        else:
            # Uniform safe-box stress frames
            t1 = 1 + int(x % T_MAX)
            a1 = 1 + int((x >> 16) % A_MAX)
            t2 = 1 + int(y % T_MAX)
            a2 = 1 + int((y >> 16) % A_MAX)
            specs.append((t1, a1, t2, a2))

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
        "safe_domain": 0,
        "rejected_out_of_box_or_zero": 0,
        "exact_rat": 0,
        "within_tol_200": 0,
        "within_tol_100": 0,
        "lt_rat": 0,
        "gt_rat": 0,
        "u32_cube_overflow_risk": 0,
    }
    for sp in specs:
        in_parts.append(pack_input(*sp))
        flags, c1, c2, diff = exact_kepler_fraction(*sp)
        out_parts.append(pack_output(flags, c1, c2, diff))
        if flags & FLAG_SAFE_DOMAIN:
            counts["safe_domain"] += 1
        else:
            counts["rejected_out_of_box_or_zero"] += 1
        if flags & FLAG_EXACT_RAT:
            counts["exact_rat"] += 1
        if flags & FLAG_TOL_200:
            counts["within_tol_200"] += 1
        if flags & FLAG_TOL_100:
            counts["within_tol_100"] += 1
        if flags & FLAG_LT_RAT:
            counts["lt_rat"] += 1
        if flags & FLAG_GT_RAT:
            counts["gt_rat"] += 1
        if flags & FLAG_U32_CUBE_OVERFLOW:
            counts["u32_cube_overflow_risk"] += 1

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
                blk = stream.read(19)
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
    """Verify Kepler (1619) Item XI, modern JPL Table 1 classical 6-planet Saturn-Earth,
    inner/outer Solar System, Galilean Callisto-Io, TRAPPIST-1 e-f, cross-body Moon rejection,
    75-bit Uranus-Neptune wraparound rejection, u32 cube boundary, and f32/f64 failure witnesses."""
    named = [
        ("kepler_1619_item_xi", (27, 9, 8, 4)),
        ("jpl_classical_saturn_earth", (2945, 1907, 100, 200)),
        ("solar_earth_mars_inner", (1461, 1000, 2748, 1524)),
        ("solar_jupiter_neptune_outer", (237, 260, 3296, 1503)),
        ("galilean_io_callisto", (177, 422, 1669, 1883)),
        ("trappist1_e_f", (610, 585, 921, 770)),
        ("cross_body_earth_moon_rejected", (1461, 1000, 109, 3)),
        ("u64_75bit_uranus_neptune_rejected", (30687, 19189, 60190, 30070)),
        ("zero_vacuity_rejected", (0, 0, 1461, 1000)),
        ("u32_cube_boundary_1625_safe", (100, 1625, 100, 1625)),
        ("u32_cube_boundary_1626_overflow", (100, 1626, 100, 1625)),
        ("f64_tol200_boundary_201_200", (201, 201, 200, 200)),
        ("f64_tol100_boundary_101_100", (101, 101, 100, 100)),
        ("f32_exact_boundary_125_175_343", (125, 175, 343, 343)),
    ]
    inp = b"".join(pack_input(*sp) for _, sp in named)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(named) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(named):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_kepler_fraction(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "c1": got[1],
            "c2": got[2],
            "abs_diff": got[3],
        }

    # Explicit physical & numerical assertions:
    require(records["kepler_1619_item_xi"]["flags_hex"] == "0x0f"
            and records["kepler_1619_item_xi"]["c1"] == 46656
            and records["kepler_1619_item_xi"]["abs_diff"] == 0,
            "Kepler 1619 Item XI witness mismatch")
    require((int(records["jpl_classical_saturn_earth"]["flags_hex"], 16) & (FLAG_TOL_100 | FLAG_U32_CUBE_OVERFLOW))
            == (FLAG_TOL_100 | FLAG_U32_CUBE_OVERFLOW),
            "JPL Saturn-Earth must pass 1.00% and flag u32 cube overflow")
    require((int(records["galilean_io_callisto"]["flags_hex"], 16) & (FLAG_TOL_200 | FLAG_U32_CUBE_OVERFLOW))
            == (FLAG_TOL_200 | FLAG_U32_CUBE_OVERFLOW),
            "Galilean Io-Callisto must pass 0.50% and flag u32 cube overflow")
    require((int(records["trappist1_e_f"]["flags_hex"], 16) & FLAG_TOL_100) == FLAG_TOL_100,
            "TRAPPIST-1 e-f must pass 1.00%")
    require(records["cross_body_earth_moon_rejected"]["flags_hex"] == "0x11",
            "Cross-body Earth-Moon must flag safe+lt only (0x11)")
    require(records["u64_75bit_uranus_neptune_rejected"]["flags_hex"] == "0x00"
            and records["u64_75bit_uranus_neptune_rejected"]["c1"] == 0,
            "75-bit Uranus-Neptune must be rejected (0x00)")
    require(records["zero_vacuity_rejected"]["flags_hex"] == "0x00",
            "Zero-pair input must be rejected (0x00)")
    require((int(records["u32_cube_boundary_1625_safe"]["flags_hex"], 16) & FLAG_U32_CUBE_OVERFLOW) == 0,
            "a=1625 must not trigger u32 cube overflow")
    require((int(records["u32_cube_boundary_1626_overflow"]["flags_hex"], 16) & FLAG_U32_CUBE_OVERFLOW) != 0,
            "a=1626 must trigger u32 cube overflow")
    require((int(records["f64_tol200_boundary_201_200"]["flags_hex"], 16) & FLAG_TOL_200) != 0,
            "(201,201,200,200) must pass exact 0.50% tolerance in Q")
    require((int(records["f64_tol100_boundary_101_100"]["flags_hex"], 16) & FLAG_TOL_100) != 0,
            "(101,101,100,100) must pass exact 1.00% tolerance in Q")
    require((int(records["f32_exact_boundary_125_175_343"]["flags_hex"], 16) & FLAG_EXACT_RAT) != 0,
            "(125,175,343,343) must pass exact equality in Q")

    # Verify all pairwise catalog checks directly on the live ELF:
    catalog_summary = {}
    for cat_name, bodies, expected_tol200, expected_tol100 in (
        ("classical_6_jpl_table1", CLASSICAL_6_JPL_TABLE1, 7, 11),
        ("inner_planets_4", INNER_PLANETS_QUARTER_DAY_MAU, 6, 6),
        ("outer_planets_4", OUTER_PLANETS_TWENTIETH_YR, 6, 6),
        ("galilean_moons_4", GALILEAN_MOONS_CENTIDAY_KKM, 6, 6),
        ("trappist1_7", TRAPPIST1_CENTIDAY_5E5_AU, 20, 21),
    ):
        pairs = []
        for i in range(len(bodies)):
            for j in range(i + 1, len(bodies)):
                pairs.append((bodies[i][1], bodies[i][2], bodies[j][1], bodies[j][2]))
        c_in = b"".join(pack_input(*p) for p in pairs)
        rc_cat, c_out, c_err = run_binary(executable, c_in)
        require(rc_cat == 0 and c_err == b"", f"Catalog {cat_name} failed")
        require(len(c_out) == len(pairs) * OUT_FRAME_BYTES, f"Catalog {cat_name} length mismatch")
        passed_200 = 0
        passed_100 = 0
        u32_ovf_pairs = 0
        for idx, p in enumerate(pairs):
            got = unpack_output(c_out[idx * OUT_FRAME_BYTES : (idx + 1) * OUT_FRAME_BYTES])
            exp = exact_kepler_fraction(*p)
            require(got == exp, f"Catalog {cat_name} pair {p} mismatch")
            if got[0] & FLAG_TOL_200:
                passed_200 += 1
            if got[0] & FLAG_TOL_100:
                passed_100 += 1
            if got[0] & FLAG_U32_CUBE_OVERFLOW:
                u32_ovf_pairs += 1
        require(passed_200 == expected_tol200,
                f"Catalog {cat_name} tol200 count {passed_200} != {expected_tol200}")
        require(passed_100 == expected_tol100,
                f"Catalog {cat_name} tol100 count {passed_100} != {expected_tol100}")
        catalog_summary[cat_name] = {
            "pairs": len(pairs),
            "passed_tol_200": passed_200,
            "passed_tol_100": passed_100,
            "u32_cube_overflow_pairs": u32_ovf_pairs,
        }

    return {
        "witnesses": records,
        "catalogs": catalog_summary,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `kepler_io` ELF."""
    _require_x86_64_v3()
    raw_elf = executable.read_bytes()
    elf_sha = sha256(raw_elf).hexdigest()
    if expected_sha256 is not None:
        require(elf_sha == expected_sha256, f"ELF SHA mismatch: {elf_sha} != {expected_sha256}")

    # 1. Empty stream -> exit 0, empty stdout/stderr
    rc0, out0, err0 = run_binary(executable, b"")
    require(rc0 == 0 and out0 == b"" and err0 == b"", f"Empty input failed: rc={rc0}")

    # 2. Primary historical, astrophysical & numerical witnesses
    witness_summary = check_witnesses(executable)

    # 3. Full 65,792-frame corpus
    corpus = build_corpus()
    rc_c, out_c, err_c = run_binary(executable, corpus["inp"])
    require(rc_c == 0 and err_c == b"", f"Corpus failed: rc={rc_c}, err={err_c!r}")
    require(out_c == corpus["out"], "Full 65,792-frame corpus output mismatch against Fraction oracle")

    # 4. Odd-chunk OS pipe test spanning 12-byte frame & 4032-byte buffer boundaries (first 512 frames)
    pipe_n = 512
    pipe_in = corpus["inp"][: pipe_n * IN_FRAME_BYTES]
    pipe_exp = corpus["out"][: pipe_n * OUT_FRAME_BYTES]
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 5, 7, 11, 13, 29, 4033))
    require(pipe_out == pipe_exp, "Odd-chunk OS pipe streaming mismatch")

    # 5. All 11 truncation lengths (1..11): standalone AND after 3 valid frames -> exit 1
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
                input=corpus["inp"][: 336 * IN_FRAME_BYTES],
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
static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static void wr_u64(uint8_t *p, uint64_t u) {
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
    uint8_t in_buf[4032];
    uint8_t out_buf[8400];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 12;
        size_t consumed = frames * 12;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 12 * f;
            uint8_t *q = out_buf + 25 * f;
            uint32_t t1 = rd_u32(p + 0);
            uint16_t a1 = rd_u16(p + 4);
            uint32_t t2 = rd_u32(p + 6);
            uint16_t a2 = rd_u16(p + 10);
            uint8_t flags = 0;
            uint64_t c1 = 0, c2 = 0, diff = 0;
            if (t1 > 0 && a1 > 0 && t2 > 0 && a2 > 0 && t1 <= 3300 && a1 <= 2000 && t2 <= 3300 && a2 <= 2000) {
                uint64_t t1_64 = (uint64_t)t1, a1_64 = (uint64_t)a1;
                uint64_t t2_64 = (uint64_t)t2, a2_64 = (uint64_t)a2;
                c1 = (t1_64 * t1_64) * ((a2_64 * a2_64) * a2_64);
                c2 = (t2_64 * t2_64) * ((a1_64 * a1_64) * a1_64);
                diff = (c1 <= c2) ? (c2 - c1) : (c1 - c2);
                flags = 1u;
                if (c1 == c2) flags |= 2u;
                if (199ull * c1 <= 200ull * c2 && 200ull * c2 <= 201ull * c1) flags |= 4u;
                if (99ull * c1 <= 100ull * c2 && 100ull * c2 <= 101ull * c1) flags |= 8u;
                if (c1 < c2) flags |= 16u;
                if (c2 < c1) flags |= 32u;
                if (a1 >= 1626u || a2 >= 1626u) flags |= 64u;
            }
            q[0] = flags;
            wr_u64(q + 1, c1);
            wr_u64(q + 9, c2);
            wr_u64(q + 17, diff);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 25) != 0) return 2;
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
static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static void wr_u64(uint8_t *p, uint64_t u) {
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
    uint8_t in_buf[4032];
    uint8_t out_buf[8400];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 12;
        size_t consumed = frames * 12;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 12 * f;
            uint8_t *q = out_buf + 25 * f;
            uint32_t t1 = rd_u32(p + 0);
            uint16_t a1 = rd_u16(p + 4);
            uint32_t t2 = rd_u32(p + 6);
            uint16_t a2 = rd_u16(p + 10);
            uint8_t flags = 0;
            uint32_t c1 = 0, c2 = 0, diff = 0;
            if (t1 > 0 && a1 > 0 && t2 > 0 && a2 > 0 && t1 <= 3300 && a1 <= 2000 && t2 <= 3300 && a2 <= 2000) {
                uint32_t a1_32 = (uint32_t)a1, a2_32 = (uint32_t)a2;
                c1 = (t1 * t1) * ((a2_32 * a2_32) * a2_32);
                c2 = (t2 * t2) * ((a1_32 * a1_32) * a1_32);
                diff = (c1 <= c2) ? (c2 - c1) : (c1 - c2);
                flags = 1u;
                if (c1 == c2) flags |= 2u;
                if (199u * c1 <= 200u * c2 && 200u * c2 <= 201u * c1) flags |= 4u;
                if (99u * c1 <= 100u * c2 && 100u * c2 <= 101u * c1) flags |= 8u;
                if (c1 < c2) flags |= 16u;
                if (c2 < c1) flags |= 32u;
                if (a1 >= 1626u || a2 >= 1626u) flags |= 64u;
            }
            q[0] = flags;
            wr_u64(q + 1, (uint64_t)c1);
            wr_u64(q + 9, (uint64_t)c2);
            wr_u64(q + 17, (uint64_t)diff);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 25) != 0) return 2;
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

static uint16_t rd_u16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}
static uint32_t rd_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static void wr_u64(uint8_t *p, uint64_t u) {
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
    uint8_t in_buf[4032];
    uint8_t out_buf[8400];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 12;
        size_t consumed = frames * 12;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 12 * f;
            uint8_t *q = out_buf + 25 * f;
            uint32_t t1 = rd_u32(p + 0);
            uint16_t a1 = rd_u16(p + 4);
            uint32_t t2 = rd_u32(p + 6);
            uint16_t a2 = rd_u16(p + 10);
            uint8_t flags = 0;
            uint64_t c1 = 0, c2 = 0, diff = 0;
            if (t1 > 0 && a1 > 0 && t2 > 0 && a2 > 0 && t1 <= 3300 && a1 <= 2000 && t2 <= 3300 && a2 <= 2000) {
                uint64_t t1_64 = (uint64_t)t1, a1_64 = (uint64_t)a1;
                uint64_t t2_64 = (uint64_t)t2, a2_64 = (uint64_t)a2;
                c1 = (t1_64 * t1_64) * ((a2_64 * a2_64) * a2_64);
                c2 = (t2_64 * t2_64) * ((a1_64 * a1_64) * a1_64);
                diff = (c1 <= c2) ? (c2 - c1) : (c1 - c2);
                __FTYPE__ t1f = (__FTYPE__)t1, a1f = (__FTYPE__)a1;
                __FTYPE__ t2f = (__FTYPE__)t2, a2f = (__FTYPE__)a2;
                __FTYPE__ k1 = (t1f * t1f) / ((a1f * a1f) * a1f);
                __FTYPE__ k2 = (t2f * t2f) / ((a2f * a2f) * a2f);
                __FTYPE__ dk = k2 - k1;
                if (dk < (__FTYPE__)0) dk = -dk;
                flags = 1u;
                if (k1 == k2) flags |= 2u;
                if (dk <= k1 / (__FTYPE__)200) flags |= 4u;
                if (dk <= k1 / (__FTYPE__)100) flags |= 8u;
                if (k1 < k2) flags |= 16u;
                if (k2 < k1) flags |= 32u;
                if (a1 >= 1626u || a2 >= 1626u) flags |= 64u;
            }
            q[0] = flags;
            wr_u64(q + 1, c1);
            wr_u64(q + 9, c2);
            wr_u64(q + 17, diff);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 25) != 0) return 2;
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
        t1, a1, t2, a2 = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        flags = 0
        c1 = c2 = diff = 0
        if 0 < t1 <= T_MAX and 0 < a1 <= A_MAX and 0 < t2 <= T_MAX and 0 < a2 <= A_MAX:
            c1 = _u32(_u32(t1 * t1) * _u32(_u32(a2 * a2) * a2))
            c2 = _u32(_u32(t2 * t2) * _u32(_u32(a1 * a1) * a1))
            diff = _u32(c2 - c1) if c1 <= c2 else _u32(c1 - c2)
            flags = 1
            if c1 == c2:
                flags |= 2
            if _u32(199 * c1) <= _u32(200 * c2) <= _u32(201 * c1):
                flags |= 4
            if _u32(99 * c1) <= _u32(100 * c2) <= _u32(101 * c1):
                flags |= 8
            if c1 < c2:
                flags |= 16
            if c2 < c1:
                flags |= 32
            if a1 >= 1626 or a2 >= 1626:
                flags |= 64
        frame = pack_output(flags, c1, c2, diff)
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
    f200 = _f32(200.0)
    f100 = _f32(100.0)
    for idx in range(n):
        t1, a1, t2, a2 = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        flags = 0
        c1 = c2 = diff = 0
        if 0 < t1 <= T_MAX and 0 < a1 <= A_MAX and 0 < t2 <= T_MAX and 0 < a2 <= A_MAX:
            c1 = (t1 * t1) * (a2 * a2 * a2)
            c2 = (t2 * t2) * (a1 * a1 * a1)
            diff = abs(c1 - c2)
            t1f, a1f = _f32(float(t1)), _f32(float(a1))
            t2f, a2f = _f32(float(t2)), _f32(float(a2))
            k1 = _f32(_f32(t1f * t1f) / _f32(_f32(a1f * a1f) * a1f))
            k2 = _f32(_f32(t2f * t2f) / _f32(_f32(a2f * a2f) * a2f))
            dk = _f32(k2 - k1)
            if dk < 0.0:
                dk = _f32(-dk)
            flags = 1
            if k1 == k2:
                flags |= 2
            if dk <= _f32(k1 / f200):
                flags |= 4
            if dk <= _f32(k1 / f100):
                flags |= 8
            if k1 < k2:
                flags |= 16
            if k2 < k1:
                flags |= 32
            if a1 >= 1626 or a2 >= 1626:
                flags |= 64
        frame = pack_output(flags, c1, c2, diff)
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
        t1, a1, t2, a2 = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        flags = 0
        c1 = c2 = diff = 0
        if 0 < t1 <= T_MAX and 0 < a1 <= A_MAX and 0 < t2 <= T_MAX and 0 < a2 <= A_MAX:
            c1 = (t1 * t1) * (a2 * a2 * a2)
            c2 = (t2 * t2) * (a1 * a1 * a1)
            diff = abs(c1 - c2)
            t1f, a1f = float(t1), float(a1)
            t2f, a2f = float(t2), float(a2)
            k1 = (t1f * t1f) / ((a1f * a1f) * a1f)
            k2 = (t2f * t2f) / ((a2f * a2f) * a2f)
            dk = k2 - k1
            if dk < 0.0:
                dk = -dk
            flags = 1
            if k1 == k2:
                flags |= 2
            if dk <= k1 / 200.0:
                flags |= 4
            if dk <= k1 / 100.0:
                flags |= 8
            if k1 < k2:
                flags |= 16
            if k2 < k1:
                flags |= 32
            if a1 >= 1626 or a2 >= 1626:
                flags |= 64
        frame = pack_output(flags, c1, c2, diff)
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
            "IEEE-754 f32/f64 C baselines compiled with -ffp-contract=off using direct harmonic ratio "
            "K = (T*T)/((a*a)*a) and |K2 - K1| <= K1/200, K1/100; exact u64 c1/c2/abs_diff emitted so "
            "mismatches isolate pure floating-point classification errors."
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
            executable_scalar, workload_out_exact, "kepler_io (o3=False)"
        )
        if executable_o3 is not None:
            out["verified_rattle_elf_o3_whole_program"] = time_binary(
                executable_o3, workload_out_exact, "kepler_io.o3 (o3=True, whole_program=True)"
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
            for t1, a1, t2, a2 in specs:
                flags = 0
                c1 = c2 = diff = 0
                if 0 < t1 <= T_MAX and 0 < a1 <= A_MAX and 0 < t2 <= T_MAX and 0 < a2 <= A_MAX:
                    c1 = (t1 * t1) * (a2 * a2 * a2)
                    c2 = (t2 * t2) * (a1 * a1 * a1)
                    diff = abs(c1 - c2)
                    t1f, a1f = float(t1), float(a1)
                    t2f, a2f = float(t2), float(a2)
                    k1 = (t1f * t1f) / ((a1f * a1f) * a1f)
                    k2 = (t2f * t2f) / ((a2f * a2f) * a2f)
                    dk = k2 - k1
                    if dk < 0.0:
                        dk = -dk
                    flags = 1
                    if k1 == k2:
                        flags |= 2
                    if dk <= k1 / 200.0:
                        flags |= 4
                    if dk <= k1 / 100.0:
                        flags |= 8
                    if k1 < k2:
                        flags |= 16
                    if k2 < k1:
                        flags |= 32
                    if a1 >= 1626 or a2 >= 1626:
                        flags |= 64
                res.append((flags, c1, c2, diff))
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
            "import replay_kepler_io as m; "
            "inp = m.build_corpus_input_only(); "
            "m._expected_f64_stream(inp, bytes(len(inp) // 12 * 25))\n",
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
            return [exact_kepler_fraction(*sp) for sp in specs]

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
            "import replay_kepler_io as m; m.build_corpus()\n",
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
    parser.add_argument("executable", type=Path, help="Compiled kepler_io (o3=False) ELF")
    parser.add_argument("--o3-executable", type=Path, help="Compiled kepler_io.o3 (o3=True, whole_program=True) ELF")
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
