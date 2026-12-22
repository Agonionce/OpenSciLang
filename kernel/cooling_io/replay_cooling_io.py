"""Stage 3 dual-profile Newton's Law of Cooling, Explicit Euler Multi-Step Stability,
& Stefan-Boltzmann T^4 Radiative Departure replay, Newton (1701) & iron-slab ODE
witness verification, 65,792-frame corpus oracle, odd-chunk OS pipe / truncation /
`/dev/full` checks, and Throughput + Peak RSS benchmarks for `cooling_io` (`o3=False`)
and `cooling_io.o3` (`o3=True, whole_program=True`; Featured Task `#27`, `cooling-attack`).

Every frame is validated independently against Python `fractions.Fraction` exact rational
relations (`d1/d0` vs `d2/d1`, `k_num/k_den`, and `rad_factor / (4*Ta^3) >= 2`), without
pre-clearing denominators. All checks use explicit runtime validation (zero bare `assert`)
so behavior is byte-identical under `python3 -B -I` and `python3 -B -I -O`.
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


IN_FRAME_BYTES = 24
OUT_FRAME_BYTES = 33
CURATED_FRAMES = 256
STRESS_FRAMES = 65536
TOTAL_CORPUS_FRAMES = CURATED_FRAMES + STRESS_FRAMES  # 65,792

FLAG_VALID_EXCESS = 0x01
FLAG_GEOMETRIC = 0x02
FLAG_RADIATIVE = 0x04
FLAG_SUB_GEOMETRIC = 0x08
FLAG_LINEAR = 0x10
FLAG_EULER_MONOTONE = 0x20
FLAG_EULER_OVERSHOOT = 0x40
FLAG_RAD_DOMINATED = 0x80


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises the x86-64-v3 flags (avx2, bmi1, bmi2)
    used by the compiled Rattle ELFs (`cooling_io.elf` and `cooling_io_o3.elf`)."""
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
    t0: int, t1: int, t2: int, ta: int,
    k_num: int, k_den: int, t_k: int, ta_k: int,
) -> bytes:
    return struct.pack("<4I4H", t0, t1, t2, ta, k_num, k_den, t_k, ta_k)


def unpack_input(chunk: bytes) -> tuple[int, int, int, int, int, int, int, int]:
    require(len(chunk) == IN_FRAME_BYTES, f"Expected {IN_FRAME_BYTES}-byte input frame")
    return struct.unpack("<4I4H", chunk)


def pack_output(flags: int, d1_sq: int, d0_d2: int, rad_num: int, rad_lim: int) -> bytes:
    return struct.pack("<B4Q", flags, d1_sq, d0_d2, rad_num, rad_lim)


def unpack_output(chunk: bytes) -> tuple[int, int, int, int, int]:
    require(len(chunk) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES}-byte output frame")
    return struct.unpack("<B4Q", chunk)


def exact_cooling_fraction(
    t0: int, t1: int, t2: int, ta: int,
    k_num: int, k_den: int, t_k: int, ta_k: int,
) -> tuple[int, int, int, int, int]:
    """Independent exact rational oracle directly in Python `fractions.Fraction`.

    Evaluates:
      - Ambient-subtracted retention ratios `Fraction(d1, d0)` vs `Fraction(d2, d1)`
      - Linear arithmetic drop `d0 + d2 == 2*d1` (allowing `d2 == 0`)
      - Explicit Euler dimensionless step rate `Fraction(k_num, k_den)` (`0 < r < 1` vs `r >= 1`)
      - Stefan-Boltzmann radiative departure `Fraction(rad_num, rad_lim) >= 2`
    and verifies the proved three-way trichotomy and AM-GM separation theorem on every frame.
    """
    valid_excess = ta < t2 < t1 < t0
    if valid_excess:
        d0, d1, d2 = t0 - ta, t1 - ta, t2 - ta
        r1 = Fraction(d1, d0)
        r2 = Fraction(d2, d1)
        geo = r1 == r2
        rad = r1 < r2
        sub = r2 < r1
        require(int(geo) + int(rad) + int(sub) == 1, f"Trichotomy violated on {(t0, t1, t2, ta)}")
    else:
        geo = rad = sub = False

    linear = (ta <= t2 < t1 < t0) and ((t0 - ta) + (t2 - ta) == 2 * (t1 - ta))
    if linear and valid_excess:
        # Cross-check proved AM-GM Separation Theorem directly in Q:
        require(sub and not geo and not rad, f"AM-GM separation violated on {(t0, t1, t2, ta)}")

    if k_den > 0:
        r_eul = Fraction(k_num, k_den)
        eul_mono = 0 < r_eul < 1
        eul_ovf = r_eul >= 1
    else:
        eul_mono = eul_ovf = False

    rad_num = (t_k * t_k + ta_k * ta_k) * (t_k + ta_k)
    rad_lim = 4 * (ta_k * ta_k * ta_k)
    if 0 < ta_k < t_k:
        rad_dom = Fraction(rad_num, rad_lim) >= 2
    else:
        rad_dom = False

    d1_sq = (t1 - ta) * (t1 - ta) if ta <= t1 else 0
    d0_d2 = (t0 - ta) * (t2 - ta) if (ta <= t0 and ta <= t2) else 0

    flags = (
        (FLAG_VALID_EXCESS if valid_excess else 0)
        | (FLAG_GEOMETRIC if geo else 0)
        | (FLAG_RADIATIVE if rad else 0)
        | (FLAG_SUB_GEOMETRIC if sub else 0)
        | (FLAG_LINEAR if linear else 0)
        | (FLAG_EULER_MONOTONE if eul_mono else 0)
        | (FLAG_EULER_OVERSHOOT if eul_ovf else 0)
        | (FLAG_RAD_DOMINATED if rad_dom else 0)
    )
    return flags, d1_sq, d0_d2, rad_num, rad_lim


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _curated_specs() -> list[tuple[int, int, int, int, int, int, int, int]]:
    """Build 256 curated Newton (1701), Error B/C, iron-slab T^4, Cassini-Fibonacci f64,
    AM-GM f64-violation, f32 rounding, and u32 wraparound witnesses."""
    specs: list[tuple[int, int, int, int, int, int, int, int]] = []

    # 0..13: Named primary-source (Newton 1701 excess law / cooling-attack §II–IV) & numerical-failure witnesses
    specs.append((4, 2, 1, 0, 1, 2, 293, 283))                         # 0: Minimal geometric (4,2,1), Euler 1/2, 20C (293K/283K = 1.05x)
    specs.append((4, 2, 0, 0, 1, 2, 293, 283))                         # 1: Minimal linear counterexample (4,2,0)
    specs.append((5, 3, 1, 0, 1, 2, 323, 283))                         # 2: Positive linear (5,3,1) -> SubGeometric + Linear (AM-GM), 50C (1.23x)
    specs.append((100, 60, 40, 20, 1, 2, 373, 293))                    # 3: Error B ambient-subtracted (100,60,40)@20C -> Geometric
    specs.append((373, 333, 313, 293, 1, 2, 373, 293))                 # 4: Error B Kelvin-shifted (+273) -> identical Geometric!
    specs.append((100, 60, 40, 0, 1, 2, 373, 293))                     # 5: Error B forgetting Ta=20 -> Radiative (3600 < 4000), NOT geometric
    specs.append((1000, 482, 334, 10, 1, 100, 1273, 283))              # 6: 1000C iron-slab RK4 (h=10,dt=200s) -> Radiative + 29.19x dominated (int K)
    specs.append((904, 600, 505, 283, 1, 1, 904, 283))                 # 7: Antimony 631C (11.75x int K) + Euler k*dt = 1 instant freeze
    specs.append((600, 505, 450, 283, 3, 2, 600, 283))                 # 8: Lead 327C (4.29x int K) + Euler k*dt = 3/2 sign-flip overshoot
    specs.append((505, 400, 350, 283, 5, 2, 505, 283))                 # 9: Tin 232C (2.91x int K) + Euler k*dt = 5/2 unstable blow-up
    specs.append((262144, 131072, 65536, 0, 1, 2, 2048, 1024))         # 10: u32 wrap trap: 65536^2 = 2^32 == 0, 4*1024^3 = 2^32 == 0!
    specs.append((1134903170, 701408733, 433494437, 0, 1, 2, 505, 283))# 11: Cassini F45/F44/F43: exact +1 Radiative, f64 says Geometric!
    specs.append((1836311903, 1134903170, 701408733, 0, 1, 2, 505, 283))# 12: Cassini F46/F45/F44: exact -1 SubGeometric, f64 says Geometric!
    specs.append((268435458, 268435457, 268435456, 0, 1, 2, 323, 283)) # 13: AM-GM f64 violation at 2^28: Linear+SubGeo, f64 says Geometric!

    # 14..23: Extra Cassini / Fibonacci & shifted ambient AM-GM f64 traps
    specs.append((2971215073, 1836311903, 1134903170, 0, 1, 2, 1273, 283))
    for sh in (28, 29, 30, 31):
        b = 1 << sh
        specs.append((b + 2, b + 1, b, 0, 1, 2, 323, 283))
        specs.append((b + 102, b + 101, b + 100, 100, 1, 2, 323, 283))
    specs.append((24, 22, 20, 20, 0, 1, 283, 283))  # shifted linear hitting ambient (d2 = 0) + r = 0

    # 24..35: Zero/degenerate edge cases (k_den = 0, ta >= t2, t_k <= ta_k, u32::MAX, u16::MAX)
    specs.append((4, 2, 1, 0, 1, 0, 505, 283))       # k_den = 0 -> both Euler flags 0
    specs.append((4, 2, 1, 0, 0, 10, 505, 283))      # k_num = 0 -> neither monotone nor overshoot
    specs.append((10, 10, 5, 0, 1, 2, 283, 283))     # non-strict t0 == t1
    specs.append((10, 5, 5, 0, 1, 2, 200, 283))      # non-strict t1 == t2, t_k < ta_k
    specs.append((10, 20, 30, 0, 1, 2, 505, 0))      # increasing, ta_k = 0
    specs.append((5, 3, 1, 10, 1, 2, 65535, 65534))  # all readings below ambient
    specs.append((0xFFFFFFFF, 0x80000000, 0x40000000, 0, 65534, 65535, 65535, 1))
    specs.append((0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0, 65535, 65535, 65535, 32767))
    specs.append((0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0xFFFFFFFC, 65535, 1, 65535, 65535))
    specs.append((0, 0, 0, 0, 0, 0, 0, 0))

    # Exact Stefan-Boltzmann 2x threshold bracket around T / Ta = x where (x^2+1)(x+1) = 8 (x ~ 1.4488)
    for ta_k in (200, 283, 300, 500, 1000, 1024, 2000, 5000, 10000, 20000):
        t_lo = int(ta_k * 1.448)
        t_hi = int(ta_k * 1.450)
        specs.append((100, 60, 40, 20, 1, 3, t_lo, ta_k))
        specs.append((100, 60, 40, 20, 2, 3, t_hi, ta_k))

    # Exact ambient-shifted geometric families (p^2*k, p*q*k, q^2*k) + ta across scales (incl. > 2^24 for f32)
    for p, q in ((2, 1), (3, 2), (4, 3), (5, 4), (7, 5), (9, 7), (11, 8), (13, 10)):
        for mult in (1, 17, 1000, 100000, 500000):
            if p * p * mult + 293 <= 0xFFFFFFFF and len(specs) < 140:
                ta = 293
                specs.append((p * p * mult + ta, p * q * mult + ta, q * q * mult + ta, ta, 1, 4, 600, 283))

    # Fill remainder to 256 with near-geometric f64/f32 traps (2^28..2^31 and 2^13..2^24) and Euler boundary cases
    rng = 0x17014E0704C00119
    while len(specs) < CURATED_FRAMES:
        idx = len(specs)
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        if idx % 3 == 0:
            # Linear AM-GM f64 trap at 2^28..2^30
            b = (1 << (28 + int(x & 1))) + int((x >> 4) & 0xFFFFF)
            ta = int((y) & 0xFFFF)
            specs.append((b + 2 + ta, b + 1 + ta, b + ta, ta, 1 + int(x % 5), 2 + int(y % 5), 400 + int(x % 900), 283))
        elif idx % 3 == 1:
            # Near-geometric f32 trap at 2^13..2^16
            b = (1 << (13 + int(x & 3))) + int((x >> 4) & 0xFFF)
            specs.append((b + 2, b + 1, b, 0, 1 + int(x % 10), 1 + int(y % 10), 284 + int(x % 1000), 283))
        else:
            # High-temperature radiative iron-slab curve samples (d0 > d1 > d2 with d1^2 < d0*d2)
            d2 = 50 + int(x % 500)
            d1 = d2 + 20 + int((x >> 16) % 300)
            d0 = (d1 * d1) // d2 + 1 + int(y % 400)
            ta = int((y >> 16) & 0x3FF)
            specs.append((d0 + ta, d1 + ta, d2 + ta, ta, 1 + int(x % 4), 1 + int(y % 4), 500 + int(x % 1000), 283))

    require(len(specs) == CURATED_FRAMES, f"Expected {CURATED_FRAMES} curated frames, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int, int, int, int, int]]:
    """Deterministic 65,792-frame corpus (256 curated + 65,536 structured/seeded stress frames)."""
    specs = _curated_specs()
    rng = 0x17015CA1A68AD005
    for idx in range(STRESS_FRAMES):
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        bucket = idx & 7
        k_num = int(x & 0xFFFF)
        k_den = 1 + int((x >> 16) % 1000) if (idx & 15) != 0 else 0
        ta_k = 100 + int((y) % 2000)
        t_k = ta_k + int((y >> 16) % 2500)
        if bucket == 0:
            # Exact ambient-shifted geometric triples across u32 range (incl. > 2^16 u32 wrap & > 2^24 f32)
            q = 1 + int((x >> 32) % 30)
            p = q + 1 + int((x >> 40) % 30)
            max_m = max(1, (0xE0000000) // (p * p))
            m = 1 + int((y >> 32) % min(max_m, 2000000))
            ta = int((y >> 48) & 0xFFFF)
            specs.append((p * p * m + ta, p * q * m + ta, q * q * m + ta, ta, k_num % (k_den + 2), k_den, t_k, ta_k))
        elif bucket == 1:
            # AM-GM linear f64 violation traps at 2^28..2^30 (SubGeometric + Linear in Q, Geometric in f64!)
            b = (1 << (28 + int(x & 1))) + int((x >> 4) & 0xFFFFFF)
            ta = int((y >> 32) & 0xFFFF)
            specs.append((b + 2 + ta, b + 1 + ta, b + ta, ta, 1 + int(x % 100), 100, t_k, ta_k))
        elif bucket == 2:
            # Near-geometric radiative / sub-geometric +/-1 perturbation traps at 2^27..2^30 (exposing f64!)
            # Start from exact geometric (b+2, b+1, b) or Cassini-like near-equal ratios
            b = (1 << (28 + int(x & 1))) + int((x >> 4) & 0xFFFFFF)
            step = 1 + int((x >> 28) & 3)
            ta = int((y >> 32) & 0xFFF)
            d2 = b
            d1 = b + step
            d0 = b + 2 * step + (1 if (y & 1) else 0)
            specs.append((d0 + ta, d1 + ta, d2 + ta, ta, 1 + int(x % 200), 100, t_k, ta_k))
        elif bucket == 3:
            # f32 near-geometric & linear traps at 2^13..2^17
            b = (1 << (13 + int(x & 3))) + int((x >> 4) & 0x3FFF)
            ta = int((y >> 32) & 0xFF)
            specs.append((b + 2 + ta, b + 1 + ta, b + ta, ta, 1 + int(x % 50), 25, t_k, ta_k))
        elif bucket == 4:
            # High-temperature radiative super-linear triples (d1^2 < d0*d2)
            d2 = 1 + int((x >> 32) % 100000)
            d1 = d2 + 1 + int((x >> 48) % 50000)
            d0 = min(0xEFFFFFFF, (d1 * d1) // d2 + 1 + int((y >> 32) % 100000))
            ta = int((y >> 48) & 0xFFFF)
            specs.append((d0 + ta, d1 + ta, d2 + ta, ta, k_num % 300, 100, 1273, 283))
        elif bucket == 5:
            # Linear decay triples including d2 == 0 boundary (`t2 == ta`)
            ta = int((x >> 32) & 0xFFFF)
            d2 = 0 if (y & 3) == 0 else (1 + int((y >> 32) % 100000))
            step = 1 + int((x >> 48) % 50000)
            specs.append((ta + d2 + 2 * step, ta + d2 + step, ta + d2, ta, 1 + int(x % 150), 100, t_k, ta_k))
        elif bucket == 6:
            # Stefan-Boltzmann 2x threshold boundary & u32 rad_lim wrap (`ta_k >= 1024`)
            ta_k2 = 1000 + int(x % 20000)
            t_k2 = int(ta_k2 * (1.44 + (int(y % 200) * 0.0001)))
            t_k2 = max(1, min(65535, t_k2))
            specs.append((1000, 500, 250, 0, int(x % 100), int(y % 100), t_k2, ta_k2))
        else:
            # General full-range deterministic u32/u16 fuzz (including non-monotone / below-ambient)
            t0 = int(x & 0xFFFFFFFF)
            t1 = int((x >> 32) & 0xFFFFFFFF)
            t2 = int(y & 0xFFFFFFFF)
            ta = int((y >> 32) & 0xFFFFFFFF)
            specs.append((t0, t1, t2, ta, int(x & 0xFFFF), int((x >> 16) & 0xFFFF), int(y & 0xFFFF), int((y >> 16) & 0xFFFF)))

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
        "valid_excess": 0,
        "invalid_excess": 0,
        "geometric": 0,
        "radiative": 0,
        "sub_geometric": 0,
        "linear": 0,
        "euler_monotone": 0,
        "euler_overshoot": 0,
        "rad_dominated": 0,
    }
    for sp in specs:
        in_parts.append(pack_input(*sp))
        flags, d1_sq, d0_d2, rad_num, rad_lim = exact_cooling_fraction(*sp)
        out_parts.append(pack_output(flags, d1_sq, d0_d2, rad_num, rad_lim))
        if flags & FLAG_VALID_EXCESS:
            counts["valid_excess"] += 1
        else:
            counts["invalid_excess"] += 1
        if flags & FLAG_GEOMETRIC:
            counts["geometric"] += 1
        if flags & FLAG_RADIATIVE:
            counts["radiative"] += 1
        if flags & FLAG_SUB_GEOMETRIC:
            counts["sub_geometric"] += 1
        if flags & FLAG_LINEAR:
            counts["linear"] += 1
        if flags & FLAG_EULER_MONOTONE:
            counts["euler_monotone"] += 1
        if flags & FLAG_EULER_OVERSHOOT:
            counts["euler_overshoot"] += 1
        if flags & FLAG_RAD_DOMINATED:
            counts["rad_dominated"] += 1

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
    """Verify Newton (1701), Error B/C, iron-slab T^4, Cassini-Fibonacci f64, AM-GM f64,
    and u32 wraparound witnesses directly on the live compiled ELF."""
    named = [
        ("minimal_geometric_4_2_1", (4, 2, 1, 0, 1, 2, 293, 283)),
        ("newton_1701_table_192_96_48", (192, 96, 48, 0, 1, 2, 293, 283)),
        ("linear_counterexample_4_2_0", (4, 2, 0, 0, 1, 2, 293, 283)),
        ("am_gm_positive_linear_5_3_1", (5, 3, 1, 0, 1, 2, 323, 283)),
        ("error_b_ambient_celsius_100_60_40", (100, 60, 40, 20, 1, 2, 373, 293)),
        ("error_b_ambient_kelvin_373_333_313", (373, 333, 313, 293, 1, 2, 373, 293)),
        ("error_b_unshifted_fails_100_60_40", (100, 60, 40, 0, 1, 2, 373, 293)),
        ("iron_slab_1000c_radiative_29x", (1000, 482, 334, 10, 1, 100, 1273, 283)),
        ("error_c_euler_freeze_1_1_antimony", (904, 600, 505, 283, 1, 1, 904, 283)),
        ("error_c_euler_oscillate_3_2_lead", (600, 505, 450, 283, 3, 2, 600, 283)),
        ("error_c_euler_diverge_5_2_tin", (505, 400, 350, 283, 5, 2, 505, 283)),
        ("u32_wrap_65536_and_1024k", (262144, 131072, 65536, 0, 1, 2, 2048, 1024)),
        ("cassini_f45_f44_f43_radiative_f64_trap", (1134903170, 701408733, 433494437, 0, 1, 2, 505, 283)),
        ("cassini_f46_f45_f44_subgeo_f64_trap", (1836311903, 1134903170, 701408733, 0, 1, 2, 505, 283)),
        ("am_gm_2pow28_f64_violation", (268435458, 268435457, 268435456, 0, 1, 2, 323, 283)),
    ]
    inp = b"".join(pack_input(*sp) for _, sp in named)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(named) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(named):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_cooling_fraction(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "d1_sq": got[1],
            "d0_d2": got[2],
            "rad_num": got[3],
            "rad_lim": got[4],
        }

    # Explicit physical & numerical assertions:
    require(records["minimal_geometric_4_2_1"]["flags_hex"] == "0x23", "Minimal geometric (4,2,1) flags != 0x23")
    require(records["newton_1701_table_192_96_48"]["flags_hex"] == "0x23", "Newton 1701 table (192,96,48) flags != 0x23")
    require(records["linear_counterexample_4_2_0"]["flags_hex"] == "0x30", "Linear (4,2,0) flags != 0x30")
    require(records["am_gm_positive_linear_5_3_1"]["flags_hex"] == "0x39", "Linear (5,3,1) flags != 0x39")
    require(records["error_b_ambient_celsius_100_60_40"] == records["error_b_ambient_kelvin_373_333_313"],
            "Error B Celsius vs Kelvin ambient-shift invariance broken")
    require((int(records["error_b_unshifted_fails_100_60_40"]["flags_hex"], 16) & FLAG_GEOMETRIC) == 0,
            "Unshifted (100,60,40)@0 must not be geometric")
    require(records["iron_slab_1000c_radiative_29x"]["flags_hex"] == "0xa5"
            and records["iron_slab_1000c_radiative_29x"]["rad_num"] > 29 * records["iron_slab_1000c_radiative_29x"]["rad_lim"],
            "1000C iron-slab witness mismatch")
    require((int(records["error_c_euler_freeze_1_1_antimony"]["flags_hex"], 16) & (FLAG_EULER_OVERSHOOT | FLAG_RAD_DOMINATED))
            == (FLAG_EULER_OVERSHOOT | FLAG_RAD_DOMINATED), "Error C k*dt=1 mismatch")
    require((int(records["error_c_euler_oscillate_3_2_lead"]["flags_hex"], 16) & (FLAG_EULER_OVERSHOOT | FLAG_RAD_DOMINATED))
            == (FLAG_EULER_OVERSHOOT | FLAG_RAD_DOMINATED), "Error C k*dt=3/2 mismatch")
    require((int(records["error_c_euler_diverge_5_2_tin"]["flags_hex"], 16) & (FLAG_EULER_OVERSHOOT | FLAG_RAD_DOMINATED))
            == (FLAG_EULER_OVERSHOOT | FLAG_RAD_DOMINATED), "Error C k*dt=5/2 mismatch")
    require(records["cassini_f45_f44_f43_radiative_f64_trap"]["d0_d2"] - records["cassini_f45_f44_f43_radiative_f64_trap"]["d1_sq"] == 1
            and (int(records["cassini_f45_f44_f43_radiative_f64_trap"]["flags_hex"], 16) & FLAG_RADIATIVE) != 0,
            "Cassini F45/F44/F43 radiative trap mismatch")
    require(records["cassini_f46_f45_f44_subgeo_f64_trap"]["d1_sq"] - records["cassini_f46_f45_f44_subgeo_f64_trap"]["d0_d2"] == 1
            and (int(records["cassini_f46_f45_f44_subgeo_f64_trap"]["flags_hex"], 16) & FLAG_SUB_GEOMETRIC) != 0,
            "Cassini F46/F45/F44 sub-geometric trap mismatch")
    require(records["am_gm_2pow28_f64_violation"]["flags_hex"] == "0x39",
            "AM-GM 2^28 triple must be SubGeo + Linear (0x39), NOT Geometric")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `cooling_io` ELF."""
    _require_x86_64_v3()
    raw_elf = executable.read_bytes()
    elf_sha = sha256(raw_elf).hexdigest()
    if expected_sha256 is not None:
        require(elf_sha == expected_sha256, f"ELF SHA mismatch: {elf_sha} != {expected_sha256}")

    # 1. Empty stream -> exit 0, empty stdout/stderr
    rc0, out0, err0 = run_binary(executable, b"")
    require(rc0 == 0 and out0 == b"" and err0 == b"", f"Empty input failed: rc={rc0}")

    # 2. Primary historical, physical & numerical witnesses
    witness_summary = check_witnesses(executable)

    # 3. Full 65,792-frame corpus
    corpus = build_corpus()
    rc_c, out_c, err_c = run_binary(executable, corpus["inp"])
    require(rc_c == 0 and err_c == b"", f"Corpus failed: rc={rc_c}, err={err_c!r}")
    require(out_c == corpus["out"], "Full 65,792-frame corpus output mismatch against Fraction oracle")

    # 4. Odd-chunk OS pipe test spanning 24-byte frame & 4032-byte buffer boundaries (first 512 frames)
    pipe_n = 512
    pipe_in = corpus["inp"][: pipe_n * IN_FRAME_BYTES]
    pipe_exp = corpus["out"][: pipe_n * OUT_FRAME_BYTES]
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 7, 11, 23, 25, 53, 4033))
    require(pipe_out == pipe_exp, "Odd-chunk OS pipe streaming mismatch")

    # 5. All 23 truncation lengths (1..23): standalone AND after 3 valid frames -> exit 1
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
                input=corpus["inp"][: 168 * IN_FRAME_BYTES],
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
    uint8_t out_buf[5544];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 24;
        size_t consumed = frames * 24;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 24 * f;
            uint8_t *q = out_buf + 33 * f;
            uint32_t t0 = rd_u32(p + 0);
            uint32_t t1 = rd_u32(p + 4);
            uint32_t t2 = rd_u32(p + 8);
            uint32_t ta = rd_u32(p + 12);
            uint16_t k_num = rd_u16(p + 16);
            uint16_t k_den = rd_u16(p + 18);
            uint16_t t_k = rd_u16(p + 20);
            uint16_t ta_k = rd_u16(p + 22);
            uint64_t d1_sq = (ta <= t1) ? ((uint64_t)(t1 - ta) * (uint64_t)(t1 - ta)) : 0ull;
            uint64_t d0_d2 = (ta <= t0 && ta <= t2) ? ((uint64_t)(t0 - ta) * (uint64_t)(t2 - ta)) : 0ull;
            uint64_t tk64 = (uint64_t)t_k, tak64 = (uint64_t)ta_k;
            uint64_t rad_num = (tk64 * tk64 + tak64 * tak64) * (tk64 + tak64);
            uint64_t rad_lim = 4ull * (tak64 * (tak64 * tak64));
            uint8_t flags = 0;
            if (ta < t2 && t2 < t1 && t1 < t0) {
                flags |= 1u;
                if (d1_sq == d0_d2) flags |= 2u;
                if (d1_sq < d0_d2) flags |= 4u;
                if (d0_d2 < d1_sq) flags |= 8u;
            }
            if (ta <= t2 && t2 < t1 && t1 < t0) {
                uint64_t d0 = (uint64_t)(t0 - ta), d1 = (uint64_t)(t1 - ta), d2 = (uint64_t)(t2 - ta);
                if (d0 + d2 == 2ull * d1) flags |= 16u;
            }
            if (k_den > 0 && k_num > 0 && k_num < k_den) flags |= 32u;
            if (k_den > 0 && k_num >= k_den) flags |= 64u;
            if (ta_k > 0 && ta_k < t_k && 2ull * rad_lim <= rad_num) flags |= 128u;
            q[0] = flags;
            wr_u64(q + 1, d1_sq);
            wr_u64(q + 9, d0_d2);
            wr_u64(q + 17, rad_num);
            wr_u64(q + 25, rad_lim);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 33) != 0) return 2;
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
    uint8_t out_buf[5544];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 24;
        size_t consumed = frames * 24;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 24 * f;
            uint8_t *q = out_buf + 33 * f;
            uint32_t t0 = rd_u32(p + 0);
            uint32_t t1 = rd_u32(p + 4);
            uint32_t t2 = rd_u32(p + 8);
            uint32_t ta = rd_u32(p + 12);
            uint16_t k_num = rd_u16(p + 16);
            uint16_t k_den = rd_u16(p + 18);
            uint16_t t_k = rd_u16(p + 20);
            uint16_t ta_k = rd_u16(p + 22);
            uint32_t d1_sq = (ta <= t1) ? ((t1 - ta) * (t1 - ta)) : 0u;
            uint32_t d0_d2 = (ta <= t0 && ta <= t2) ? ((t0 - ta) * (t2 - ta)) : 0u;
            uint32_t tk32 = (uint32_t)t_k, tak32 = (uint32_t)ta_k;
            uint32_t rad_num = (tk32 * tk32 + tak32 * tak32) * (tk32 + tak32);
            uint32_t rad_lim = 4u * (tak32 * (tak32 * tak32));
            uint8_t flags = 0;
            if (ta < t2 && t2 < t1 && t1 < t0) {
                flags |= 1u;
                if (d1_sq == d0_d2) flags |= 2u;
                if (d1_sq < d0_d2) flags |= 4u;
                if (d0_d2 < d1_sq) flags |= 8u;
            }
            if (ta <= t2 && t2 < t1 && t1 < t0) {
                uint32_t d0 = (t0 - ta), d1 = (t1 - ta), d2 = (t2 - ta);
                if (d0 + d2 == 2u * d1) flags |= 16u;
            }
            if (k_den > 0 && k_num > 0 && k_num < k_den) flags |= 32u;
            if (k_den > 0 && k_num >= k_den) flags |= 64u;
            if (ta_k > 0 && ta_k < t_k && 2u * rad_lim <= rad_num) flags |= 128u;
            q[0] = flags;
            wr_u64(q + 1, (uint64_t)d1_sq);
            wr_u64(q + 9, (uint64_t)d0_d2);
            wr_u64(q + 17, (uint64_t)rad_num);
            wr_u64(q + 25, (uint64_t)rad_lim);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 33) != 0) return 2;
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
    uint8_t out_buf[5544];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 24;
        size_t consumed = frames * 24;
        size_t rem = total - consumed;
        for (size_t f = 0; f < frames; f++) {
            const uint8_t *p = in_buf + 24 * f;
            uint8_t *q = out_buf + 33 * f;
            uint32_t t0 = rd_u32(p + 0);
            uint32_t t1 = rd_u32(p + 4);
            uint32_t t2 = rd_u32(p + 8);
            uint32_t ta = rd_u32(p + 12);
            uint16_t k_num = rd_u16(p + 16);
            uint16_t k_den = rd_u16(p + 18);
            uint16_t t_k = rd_u16(p + 20);
            uint16_t ta_k = rd_u16(p + 22);
            uint64_t d1_sq = (ta <= t1) ? ((uint64_t)(t1 - ta) * (uint64_t)(t1 - ta)) : 0ull;
            uint64_t d0_d2 = (ta <= t0 && ta <= t2) ? ((uint64_t)(t0 - ta) * (uint64_t)(t2 - ta)) : 0ull;
            uint64_t tk64 = (uint64_t)t_k, tak64 = (uint64_t)ta_k;
            uint64_t rad_num = (tk64 * tk64 + tak64 * tak64) * (tk64 + tak64);
            uint64_t rad_lim = 4ull * (tak64 * (tak64 * tak64));
            uint8_t flags = 0;
            if (ta < t2 && t2 < t1 && t1 < t0) {
                __FTYPE__ d0f = (__FTYPE__)(t0 - ta);
                __FTYPE__ d1f = (__FTYPE__)(t1 - ta);
                __FTYPE__ d2f = (__FTYPE__)(t2 - ta);
                __FTYPE__ r1 = d1f / d0f;
                __FTYPE__ r2 = d2f / d1f;
                flags |= 1u;
                if (r1 == r2) flags |= 2u;
                if (r1 < r2) flags |= 4u;
                if (r2 < r1) flags |= 8u;
            }
            if (ta <= t2 && t2 < t1 && t1 < t0) {
                uint64_t d0 = (uint64_t)(t0 - ta), d1 = (uint64_t)(t1 - ta), d2 = (uint64_t)(t2 - ta);
                if (d0 + d2 == 2ull * d1) flags |= 16u;
            }
            if (k_den > 0) {
                __FTYPE__ re = (__FTYPE__)k_num / (__FTYPE__)k_den;
                if (re > (__FTYPE__)0 && re < (__FTYPE__)1) flags |= 32u;
                if (re >= (__FTYPE__)1) flags |= 64u;
            }
            if (ta_k > 0 && ta_k < t_k) {
                __FTYPE__ tkf = (__FTYPE__)t_k, takf = (__FTYPE__)ta_k;
                __FTYPE__ rf = (tkf * tkf + takf * takf) * (tkf + takf);
                __FTYPE__ rl = (__FTYPE__)4 * (takf * (takf * takf));
                if (rf / rl >= (__FTYPE__)2) flags |= 128u;
            }
            q[0] = flags;
            wr_u64(q + 1, d1_sq);
            wr_u64(q + 9, d0_d2);
            wr_u64(q + 17, rad_num);
            wr_u64(q + 25, rad_lim);
        }
        if (frames > 0) {
            if (write_all_fd(out_buf, frames * 33) != 0) return 2;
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
        t0, t1, t2, ta, k_num, k_den, t_k, ta_k = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        d1_sq = _u32((t1 - ta) * (t1 - ta)) if ta <= t1 else 0
        d0_d2 = _u32((t0 - ta) * (t2 - ta)) if (ta <= t0 and ta <= t2) else 0
        rad_num = _u32(_u32(_u32(t_k * t_k) + _u32(ta_k * ta_k)) * _u32(t_k + ta_k))
        rad_lim = _u32(4 * _u32(ta_k * _u32(ta_k * ta_k)))
        flags = 0
        if ta < t2 < t1 < t0:
            flags |= 1
            if d1_sq == d0_d2:
                flags |= 2
            if d1_sq < d0_d2:
                flags |= 4
            if d0_d2 < d1_sq:
                flags |= 8
        if ta <= t2 < t1 < t0:
            if _u32((t0 - ta) + (t2 - ta)) == _u32(2 * (t1 - ta)):
                flags |= 16
        if k_den > 0 and k_num > 0 and k_num < k_den:
            flags |= 32
        if k_den > 0 and k_num >= k_den:
            flags |= 64
        if 0 < ta_k < t_k and _u32(2 * rad_lim) <= rad_num:
            flags |= 128
        frame = pack_output(flags, d1_sq, d0_d2, rad_num, rad_lim)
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
    for idx in range(n):
        t0, t1, t2, ta, k_num, k_den, t_k, ta_k = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        d1_sq = (t1 - ta) * (t1 - ta) if ta <= t1 else 0
        d0_d2 = (t0 - ta) * (t2 - ta) if (ta <= t0 and ta <= t2) else 0
        rad_num = (t_k * t_k + ta_k * ta_k) * (t_k + ta_k)
        rad_lim = 4 * (ta_k * ta_k * ta_k)
        flags = 0
        if ta < t2 < t1 < t0:
            d0f, d1f, d2f = _f32(float(t0 - ta)), _f32(float(t1 - ta)), _f32(float(t2 - ta))
            r1 = _f32(d1f / d0f)
            r2 = _f32(d2f / d1f)
            flags |= 1
            if r1 == r2:
                flags |= 2
            if r1 < r2:
                flags |= 4
            if r2 < r1:
                flags |= 8
        if ta <= t2 < t1 < t0 and ((t0 - ta) + (t2 - ta) == 2 * (t1 - ta)):
            flags |= 16
        if k_den > 0:
            re = _f32(_f32(float(k_num)) / _f32(float(k_den)))
            if re > 0.0 and re < 1.0:
                flags |= 32
            if re >= 1.0:
                flags |= 64
        if 0 < ta_k < t_k:
            tkf, takf = _f32(float(t_k)), _f32(float(ta_k))
            rf = _f32(_f32(_f32(tkf * tkf) + _f32(takf * takf)) * _f32(tkf + takf))
            rl = _f32(f4 * _f32(takf * _f32(takf * takf)))
            if _f32(rf / rl) >= 2.0:
                flags |= 128
        frame = pack_output(flags, d1_sq, d0_d2, rad_num, rad_lim)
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
        t0, t1, t2, ta, k_num, k_den, t_k, ta_k = unpack_input(inp[idx * IN_FRAME_BYTES : (idx + 1) * IN_FRAME_BYTES])
        d1_sq = (t1 - ta) * (t1 - ta) if ta <= t1 else 0
        d0_d2 = (t0 - ta) * (t2 - ta) if (ta <= t0 and ta <= t2) else 0
        rad_num = (t_k * t_k + ta_k * ta_k) * (t_k + ta_k)
        rad_lim = 4 * (ta_k * ta_k * ta_k)
        flags = 0
        if ta < t2 < t1 < t0:
            r1 = float(t1 - ta) / float(t0 - ta)
            r2 = float(t2 - ta) / float(t1 - ta)
            flags |= 1
            if r1 == r2:
                flags |= 2
            if r1 < r2:
                flags |= 4
            if r2 < r1:
                flags |= 8
        if ta <= t2 < t1 < t0 and ((t0 - ta) + (t2 - ta) == 2 * (t1 - ta)):
            flags |= 16
        if k_den > 0:
            re = float(k_num) / float(k_den)
            if 0.0 < re < 1.0:
                flags |= 32
            if re >= 1.0:
                flags |= 64
        if 0 < ta_k < t_k:
            tkf, takf = float(t_k), float(ta_k)
            rf = (tkf * tkf + takf * takf) * (tkf + takf)
            rl = 4.0 * (takf * (takf * takf))
            if rf / rl >= 2.0:
                flags |= 128
        frame = pack_output(flags, d1_sq, d0_d2, rad_num, rad_lim)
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
            "IEEE-754 f32/f64 C baselines compiled with -ffp-contract=off using direct retention ratios "
            "r1 = d1/d0 vs r2 = d2/d1, Euler step k_num/k_den, and radiative ratio rad_factor/(4*Ta^3) >= 2; "
            "exact u64 diagnostic fields emitted so mismatches isolate pure floating-point classification errors."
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
            executable_scalar, workload_out_exact, "cooling_io (o3=False)"
        )
        if executable_o3 is not None:
            out["verified_rattle_elf_o3_whole_program"] = time_binary(
                executable_o3, workload_out_exact, "cooling_io.o3 (o3=True, whole_program=True)"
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
            for t0, t1, t2, ta, k_num, k_den, t_k, ta_k in specs:
                d1_sq = (t1 - ta) * (t1 - ta) if ta <= t1 else 0
                d0_d2 = (t0 - ta) * (t2 - ta) if (ta <= t0 and ta <= t2) else 0
                rad_num = (t_k * t_k + ta_k * ta_k) * (t_k + ta_k)
                rad_lim = 4 * (ta_k * ta_k * ta_k)
                flags = 0
                if ta < t2 < t1 < t0:
                    r1 = float(t1 - ta) / float(t0 - ta)
                    r2 = float(t2 - ta) / float(t1 - ta)
                    flags |= 1
                    if r1 == r2:
                        flags |= 2
                    if r1 < r2:
                        flags |= 4
                    if r2 < r1:
                        flags |= 8
                if ta <= t2 < t1 < t0 and ((t0 - ta) + (t2 - ta) == 2 * (t1 - ta)):
                    flags |= 16
                if k_den > 0:
                    re = float(k_num) / float(k_den)
                    if 0.0 < re < 1.0:
                        flags |= 32
                    if re >= 1.0:
                        flags |= 64
                if 0 < ta_k < t_k:
                    tkf, takf = float(t_k), float(ta_k)
                    rf = (tkf * tkf + takf * takf) * (tkf + takf)
                    rl = 4.0 * (takf * (takf * takf))
                    if rf / rl >= 2.0:
                        flags |= 128
                res.append((flags, d1_sq, d0_d2, rad_num, rad_lim))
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
            "import replay_cooling_io as m; "
            "inp = m.build_corpus_input_only(); "
            "m._expected_f64_stream(inp, bytes(len(inp) // 24 * 33))\n",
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
            return [exact_cooling_fraction(*sp) for sp in specs]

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
            "import replay_cooling_io as m; m.build_corpus()\n",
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
    parser.add_argument("executable", type=Path, help="Compiled cooling_io (o3=False) ELF")
    parser.add_argument("--o3-executable", type=Path, help="Compiled cooling_io.o3 (o3=True, whole_program=True) ELF")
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
