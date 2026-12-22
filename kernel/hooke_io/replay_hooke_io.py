#!/usr/bin/env python3
"""Live replay, independent `fractions.Fraction` oracle, and dual-host Throughput + Peak RSS
benchmark for Stage 3 dual-profile `hooke_io` & `hooke_io.o3` executables
(Featured Task #18 `hooke-source`; R. Hooke, *Lectures de Potentia Restitutiva, or of Spring*,
London, 1678, pp. [1]-[4]; OpenStax *University Physics Vol. 1* §12.4).

No bare `assert` statements are used so output is byte-identical under `-B -I` and `-B -I -O`.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import select
import shutil
import statistics
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

IN_FRAME_BYTES = 14
OUT_FRAME_BYTES = 33
IN_STRUCT = struct.Struct("<7H")
OUT_STRUCT = struct.Struct("<B4Q")

FLAG_VALID = 0x01
FLAG_EXACT = 0x02
FLAG_WITHIN_TOL = 0x04
FLAG_SUPERPOS_SAFE = 0x08
FLAG_RAW_DISTORTED = 0x10
FLAG_STIFFENING = 0x20
FLAG_SOFTENING = 0x40
FLAG_ENERGY_QUAD = 0x80


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def has_avx2() -> bool:
    """Return True iff the Linux x86-64 host advertises x86-64-v3 flags (avx2, bmi1, bmi2)."""
    if sys.platform != "linux" or platform.machine() != "x86_64":
        return False
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text("utf-8", errors="ignore")
    except OSError:
        return False
    for line in cpuinfo.splitlines():
        if line.startswith("flags"):
            flags = set(line.split(":", 1)[1].split())
            return {"avx2", "bmi1", "bmi2"}.issubset(flags)
    return False


def _require_x86_64_v3() -> None:
    require(
        has_avx2(),
        "Live hooke_io ELF replay requires an x86-64-v3 Linux host (avx2, bmi1, bmi2).",
    )


def pack_input(
    f1: int, l1: int, f2: int, l2: int, l0: int, x_yield: int, tol_pct: int
) -> bytes:
    return IN_STRUCT.pack(f1, l1, f2, l2, l0, x_yield, tol_pct)


def pack_output(
    flags: int, two_u1: int, two_u2: int, u_pred_num: int, u_pred_den: int
) -> bytes:
    return OUT_STRUCT.pack(flags, two_u1, two_u2, u_pred_num, u_pred_den)


def unpack_output(frame: bytes) -> tuple[int, int, int, int, int]:
    require(len(frame) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES} output bytes, got {len(frame)}")
    return OUT_STRUCT.unpack(frame)


def exact_hooke_fraction(
    f1: int, l1: int, f2: int, l2: int, l0: int, x_yield: int, tol_pct: int
) -> tuple[int, int, int, int, int]:
    """Independent exact `fractions.Fraction` oracle evaluating all 8 Hooke predicates
    and elastic potential energy directly in Q."""
    if not (
        f1 > 0
        and f2 > 0
        and l0 < l1
        and l0 < l2
        and (l1 - l0) <= x_yield
        and (l2 - l0) <= x_yield
        and tol_pct <= 50
    ):
        return 0, 0, 0, 0, 0

    x1 = l1 - l0
    x2 = l2 - l0
    k1 = Fraction(f1, x1)
    k2 = Fraction(f2, x2)

    exact_prop = k1 == k2
    stiffening = k1 < k2
    softening = k2 < k1
    require(int(exact_prop) + int(stiffening) + int(softening) == 1, "Stiffness trichotomy violation")

    lo_bound = Fraction(100 - tol_pct, 100) * k1
    hi_bound = Fraction(100 + tol_pct, 100) * k1
    within_tol = (lo_bound <= k2) and (k2 <= hi_bound)

    superpos_safe = (x1 + x2) <= x_yield
    raw_distorted = Fraction(f1, l1) != Fraction(f2, l2)
    energy_quad = (x2 == 2 * x1) and (f2 == 2 * f1)

    two_u1 = f1 * x1
    two_u2 = f2 * x2
    u_pred_num = f1 * (x2 * x2)
    u_pred_den = 2 * x1
    require(Fraction(u_pred_num, u_pred_den) == Fraction(1, 2) * k1 * (x2 * x2),
            "Predicted energy rational identity failed")
    if exact_prop:
        require(Fraction(u_pred_num, u_pred_den) == Fraction(1, 2) * two_u2,
                "Exact proportionality predicted-energy consistency failed")
    if energy_quad:
        require(Fraction(1, 2) * two_u2 == 4 * Fraction(1, 2) * two_u1,
                "4x energy scaling invariant failed")

    flags = (
        FLAG_VALID
        | (FLAG_EXACT if exact_prop else 0)
        | (FLAG_WITHIN_TOL if within_tol else 0)
        | (FLAG_SUPERPOS_SAFE if superpos_safe else 0)
        | (FLAG_RAW_DISTORTED if raw_distorted else 0)
        | (FLAG_STIFFENING if stiffening else 0)
        | (FLAG_SOFTENING if softening else 0)
        | (FLAG_ENERGY_QUAD if energy_quad else 0)
    )
    return flags, two_u1, two_u2, u_pred_num, u_pred_den


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a


NAMED_WITNESSES: list[tuple[str, tuple[int, int, int, int, int, int, int]]] = [
    ("hooke_1678_helical_1_2_spaces", (1, 1, 2, 2, 0, 8, 5)),
    ("hooke_1678_watch_wheel_10_50deg", (1, 10, 5, 50, 0, 50, 5)),
    ("steel_wire_elastic_4kg_inside_yield", (1, 152, 4, 608, 0, 762, 5)),
    ("steel_wire_past_yield_1143_rejected", (1, 152, 15, 1143, 0, 762, 5)),
    ("baseline_failure_a_tare_100mm", (1, 110, 2, 120, 100, 50, 5)),
    ("baseline_failure_a_pan_untared_15_25", (1, 15, 2, 25, 0, 50, 5)),
    ("f64_exact_upper_5pct_tie_9_35", (9, 35, 27, 100, 0, 200, 5)),
    ("f64_exact_lower_5pct_tie_3_17", (3, 17, 57, 340, 0, 500, 5)),
    ("f32_false_proportionality_5000", (5000, 4999, 5001, 5000, 0, 10000, 5)),
    ("u32_energy_overflow_65535_cube", (65535, 65535, 65535, 65535, 0, 65535, 5)),
    ("u32_tol_wrap_flag_flip_60k", (60000, 50000, 60000, 50000, 0, 60000, 5)),
    ("below_tare_l1_le_l0_rejected", (10, 100, 20, 120, 100, 50, 5)),
    ("zero_force_f1_rejected", (0, 110, 20, 120, 100, 50, 5)),
    ("tol_pct_over_50_rejected", (1, 10, 2, 20, 0, 50, 51)),
]


def _curated_specs() -> list[tuple[int, int, int, int, int, int, int]]:
    """Build 256 curated Hooke 1678, steel-wire yield, tare Failure Mode A,
    u32 wraparound, f32 false-proportionality, and IEEE-754 f64 exact-tie witnesses."""
    specs: list[tuple[int, int, int, int, int, int, int]] = [sp for _, sp in NAMED_WITNESSES]

    # 14..29: Edge cases & boundary transitions
    specs.append((1, 1, 1, 1, 0, 1, 0))                     # minimal valid with tol=0
    specs.append((1, 2, 2, 3, 1, 2, 0))                     # minimal non-zero tare l0=1, x1=1, x2=2
    specs.append((10, 104, 20, 108, 100, 10, 0))            # exact Hooke + 4x energy with l0=100
    specs.append((10, 100, 10, 100, 0, 100, 50))            # max tol_pct = 50
    specs.append((1, 10, 1, 10, 0, 9, 5))                   # x1 > x_yield rejected
    specs.append((1, 10, 0, 20, 0, 50, 5))                  # f2=0 rejected
    specs.append((1, 110, 2, 99, 100, 50, 5))               # l2 < l0 rejected
    specs.append((0, 0, 0, 0, 0, 0, 0))                     # all zeros rejected
    specs.append((5, 19, 21, 76, 0, 100, 5))                # f64 upper +5% tie trap
    specs.append((10, 19, 21, 38, 0, 100, 5))               # f64 upper +5% tie trap
    specs.append((18, 35, 27, 50, 0, 100, 5))               # f64 upper +5% tie trap
    specs.append((6, 17, 57, 170, 0, 200, 5))               # f64 lower -5% tie trap
    specs.append((9, 11, 171, 220, 0, 300, 5))              # f64 lower -5% tie trap
    specs.append((6000, 5999, 6001, 6000, 0, 12000, 5))     # f32 false-proportionality trap
    specs.append((10000, 9999, 10001, 10000, 0, 20000, 5))  # f32 false-proportionality trap
    specs.append((50000, 60000, 50000, 60000, 0, 65000, 5)) # u32 wraparound

    # Exact +/- 5% and +/- 10% boundary tie families (triggering IEEE-754 f64 failures)
    for tol in (5, 10):
        for f1 in range(1, 30):
            for x1 in range(1, 30):
                if len(specs) >= 210:
                    break
                for sign in (1, -1):
                    num = (100 + sign * tol) * f1
                    den = 100 * x1
                    g = _gcd(num, den)
                    f2, x2 = num // g, den // g
                    l0 = (f1 + x1) % 25
                    if f2 <= 65535 and x2 + l0 <= 65535 and x1 + l0 <= 65535 and len(specs) < 210:
                        xy = min(65535, max(x1, x2) + 50)
                        specs.append((f1, x1 + l0, f2, x2 + l0, l0, xy, tol))

    # Near-exact f32 proportionality traps (f1*x2 - f2*x1 = +/- 1)
    idx = 0
    while len(specs) < 256:
        a = 4500 + idx * 37
        specs.append((a, a - 1, a + 1, a, 0, 65535, 5))
        idx += 1

    require(len(specs) == 256, f"Expected 256 curated specs, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int, int, int, int]]:
    """Build deterministic 65,792-frame corpus (256 curated + 16,384 structured + 49,152 splitmix64)."""
    specs = list(_curated_specs())

    # 16,384 structured slices spanning exact Hooke, +/- tol boundary ties, f32 false-proportionality,
    # tare Failure Mode A, 4x energy doubling, u32 overflow, and invalid domain rejections
    for idx in range(16384):
        kind = idx & 7
        if kind == 0:
            # Exact tolerance boundary ties (tol in 1..25) triggering IEEE-754 f64 rejections
            tol = 1 + ((idx >> 3) % 25)
            f1 = 1 + ((idx >> 5) % 90)
            x1 = 1 + ((idx >> 7) % 90)
            sign = 1 if (idx & 8) else -1
            num = (100 + sign * tol) * f1
            den = 100 * x1
            g = _gcd(num, den)
            f2, x2 = num // g, den // g
            l0 = (idx >> 9) % 50
            if f2 <= 65535 and x2 + l0 <= 65535 and x1 + l0 <= 65535:
                xy = min(65535, max(x1, x2) + (idx % 200))
                specs.append((f1, x1 + l0, f2, x2 + l0, l0, xy, tol))
            else:
                specs.append((9, 35, 27, 100, 0, 200, 5))
        elif kind == 1:
            # Near-exact f32 proportionality traps (|f1*x2 - f2*x1| == 1)
            a = 4100 + (idx % 12000)
            l0 = (idx >> 4) % 500
            specs.append((a, a - 1 + l0, a + 1, a + l0, l0, min(65535, a + 1000), 5))
        elif kind == 2:
            # Exact Hooke proportionality & 4x energy doubling with nonzero tare l0
            k_n = 1 + ((idx >> 3) % 40)
            k_d = 1 + ((idx >> 6) % 40)
            m1 = 1 + ((idx >> 9) % 15)
            m2 = 2 * m1 if (idx & 8) else (1 + ((idx >> 10) % 25))
            f1, x1 = k_n * m1, k_d * m1
            f2, x2 = k_n * m2, k_d * m2
            l0 = (idx >> 4) % 300
            xy = min(65535, x1 + x2 if (idx & 16) else max(x1, x2))
            specs.append((f1, x1 + l0, f2, x2 + l0, l0, xy, 5))
        elif kind == 3:
            # Large u16 values triggering u32 multiplication & cubic energy overflow
            f1 = 20000 + (idx % 45535)
            x1 = 15000 + ((idx * 7) % 50000)
            f2 = 20000 + ((idx * 13) % 45535)
            x2 = 15000 + ((idx * 17) % 50000)
            specs.append((f1, x1, f2, x2, 0, 65535, 5 + (idx % 20)))
        elif kind == 4:
            # Stiffening vs softening deviations around tolerance band
            f1 = 10 + (idx % 500)
            x1 = 10 + ((idx * 3) % 500)
            f2 = max(1, f1 + (-25 + (idx % 51)))
            x2 = max(1, x1 + (-25 + ((idx * 5) % 51)))
            l0 = (idx >> 3) % 200
            specs.append((f1, x1 + l0, f2, x2 + l0, l0, max(x1, x2) + 100, 1 + (idx % 30)))
        elif kind == 5:
            # Steel-wire & Hooke 1678 neighborhood
            m1 = 1 + (idx % 8)
            m2 = 1 + ((idx >> 3) % 8)
            step = 1 + ((idx >> 6) % 200)
            l0 = (idx >> 9) % 200
            x1, x2 = m1 * step, m2 * step
            xy = 762 if (idx & 8) else max(x1, x2) + 10
            if x1 + l0 <= 65535 and x2 + l0 <= 65535:
                specs.append((m1, x1 + l0, m2, x2 + l0, l0, xy, 5))
            else:
                specs.append((1, 152, 4, 608, 0, 762, 5))
        elif kind == 6:
            # Exact doubling with varied tare & yield limits
            f1 = 1 + (idx % 30000)
            x1 = 1 + ((idx * 11) % 20000)
            l0 = (idx >> 3) % 5000
            specs.append((f1, x1 + l0, 2 * f1, 2 * x1 + l0, l0, min(65535, 3 * x1), 5))
        else:
            # Invalid domain edge mix (f1=0, f2=0, l1<=l0, l2<=l0, x1>xy, x2>xy, tol>50)
            sub = (idx >> 3) % 7
            if sub == 0:
                specs.append((0, 110, 20, 120, 100, 50, 5))
            elif sub == 1:
                specs.append((10, 110, 0, 120, 100, 50, 5))
            elif sub == 2:
                specs.append((10, 100, 20, 120, 100 + (idx % 10), 50, 5))
            elif sub == 3:
                specs.append((10, 110, 20, 100, 100 + (idx % 10), 50, 5))
            elif sub == 4:
                specs.append((10, 200, 20, 120, 100, 50, 5))
            elif sub == 5:
                specs.append((10, 110, 20, 250, 100, 50, 5))
            else:
                specs.append((10, 110, 20, 120, 100, 50, 51 + (idx % 1000)))

    # 49,152 deterministic splitmix64 frames
    state = 0x1678C31105577001
    for _ in range(49152):
        state, w0 = _splitmix64(state)
        state, w1 = _splitmix64(state)
        if (w1 & 7) != 0:
            # 7/8 biased into valid elastic domain
            l0 = (w0 >> 48) % 10000
            max_x = 65535 - l0
            x_yield = 1 + ((w1 >> 8) % max_x)
            x1 = 1 + ((w0 & 0xFFFF) % x_yield)
            x2 = 1 + (((w0 >> 16) & 0xFFFF) % x_yield)
            f1 = 1 + (((w0 >> 32) & 0xFFFF) % 65535)
            f2 = 1 + (((w1 >> 24) & 0xFFFF) % 65535)
            tol_pct = (w1 >> 40) % 51
            specs.append((f1, l0 + x1, f2, l0 + x2, l0, x_yield, tol_pct))
        else:
            specs.append((
                w0 & 0xFFFF,
                (w0 >> 16) & 0xFFFF,
                (w0 >> 32) & 0xFFFF,
                (w0 >> 48) & 0xFFFF,
                (w1 >> 8) & 0xFFFF,
                (w1 >> 24) & 0xFFFF,
                (w1 >> 40) & 0xFFFF,
            ))

    require(len(specs) == 65792, f"Expected 65,792 corpus specs, got {len(specs)}")
    return specs


def build_corpus() -> dict:
    """Build deterministic 65,792-frame corpus and exact `fractions.Fraction` reference output."""
    specs = _corpus_specs()
    inp = bytearray()
    out = bytearray()
    counts = {
        "valid": 0,
        "invalid": 0,
        "exact_proportional": 0,
        "within_tolerance": 0,
        "superposition_safe": 0,
        "raw_length_distorted": 0,
        "stiffening": 0,
        "softening": 0,
        "energy_quadruple_scale": 0,
    }
    for sp in specs:
        inp.extend(pack_input(*sp))
        flags, u1, u2, upn, upd = exact_hooke_fraction(*sp)
        out.extend(pack_output(flags, u1, u2, upn, upd))
        if flags & FLAG_VALID:
            counts["valid"] += 1
            if flags & FLAG_EXACT:
                counts["exact_proportional"] += 1
            if flags & FLAG_WITHIN_TOL:
                counts["within_tolerance"] += 1
            if flags & FLAG_SUPERPOS_SAFE:
                counts["superposition_safe"] += 1
            if flags & FLAG_RAW_DISTORTED:
                counts["raw_length_distorted"] += 1
            if flags & FLAG_STIFFENING:
                counts["stiffening"] += 1
            if flags & FLAG_SOFTENING:
                counts["softening"] += 1
            if flags & FLAG_ENERGY_QUAD:
                counts["energy_quadruple_scale"] += 1
        else:
            counts["invalid"] += 1

    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": len(specs),
        "inp": inp_bytes,
        "out": out_bytes,
        "corpus_input_sha256": sha256(inp_bytes).hexdigest(),
        "corpus_output_sha256": sha256(out_bytes).hexdigest(),
        "counts": counts,
    }


def run_binary(executable: Path, data: bytes) -> tuple[int, bytes, bytes]:
    res = subprocess.run([str(executable)], input=data, capture_output=True, check=False)
    return res.returncode, res.stdout, res.stderr


def run_irregular_chunks(executable: Path, data: bytes, chunk_sizes: tuple[int, ...]) -> bytes:
    """Feed input through a real OS pipe in odd non-frame-aligned chunk sizes to test carry logic."""
    with subprocess.Popen(
        [str(executable)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    ) as proc:
        require(proc.stdin is not None and proc.stdout is not None and proc.stderr is not None, "Pipe creation failed")
        in_fd = proc.stdin.fileno()
        out_fd = proc.stdout.fileno()
        os.set_blocking(in_fd, False)
        os.set_blocking(out_fd, False)

        pos = 0
        step = 0
        chunks_out: list[bytes] = []
        stdin_open = True
        while stdin_open or out_fd is not None:
            rlist = [out_fd] if out_fd is not None else []
            wlist = [in_fd] if stdin_open else []
            rready, wready, _ = select.select(rlist, wlist, [], 5.0)
            require(bool(rready or wready), "Timed out draining irregular-chunk pipe")
            if out_fd in rready:
                blk = os.read(out_fd, 65536)
                if blk:
                    chunks_out.append(blk)
                else:
                    out_fd = None
            if stdin_open and in_fd in wready:
                want = chunk_sizes[step % len(chunk_sizes)]
                step += 1
                piece = data[pos : pos + want]
                if not piece:
                    proc.stdin.close()
                    stdin_open = False
                else:
                    try:
                        wrote = os.write(in_fd, piece)
                        pos += wrote
                    except BlockingIOError:
                        pass
                    if pos >= len(data):
                        proc.stdin.close()
                        stdin_open = False

        err = proc.stderr.read()
        rc = proc.wait(timeout=10.0)
    require(rc == 0 and err == b"", f"Irregular chunk run failed: rc={rc}, err={err!r}")
    return b"".join(chunks_out)


def _expected_u32_wrapping_frame(
    f1: int, l1: int, f2: int, l2: int, l0: int, x_yield: int, tol_pct: int
) -> bytes:
    """Exact model of naive wrapping 32-bit unsigned C arithmetic."""
    m32 = 0xFFFFFFFF
    flags = 0
    u1 = u2 = upn = upd = 0
    if f1 > 0 and f2 > 0 and l0 < l1 and l0 < l2 and (l1 - l0) <= x_yield and (l2 - l0) <= x_yield and tol_pct <= 50:
        x1 = (l1 - l0) & m32
        x2 = (l2 - l0) & m32
        p1 = (f1 * x2) & m32
        p2 = (f2 * x1) & m32
        lo_num = (100 - tol_pct) & m32
        hi_num = (100 + tol_pct) & m32
        u1 = (f1 * x1) & m32
        u2 = (f2 * x2) & m32
        upn = (f1 * ((x2 * x2) & m32)) & m32
        upd = (2 * x1) & m32
        flags = (
            FLAG_VALID
            | (FLAG_EXACT if p1 == p2 else 0)
            | (FLAG_WITHIN_TOL if (((lo_num * p1) & m32) <= ((100 * p2) & m32) and ((100 * p2) & m32) <= ((hi_num * p1) & m32)) else 0)
            | (FLAG_SUPERPOS_SAFE if ((x1 + x2) & m32) <= x_yield else 0)
            | (FLAG_RAW_DISTORTED if ((f1 * l2) & m32) != ((f2 * l1) & m32) else 0)
            | (FLAG_STIFFENING if p1 < p2 else 0)
            | (FLAG_SOFTENING if p2 < p1 else 0)
            | (FLAG_ENERGY_QUAD if (x2 == ((2 * x1) & m32) and f2 == ((2 * f1) & m32)) else 0)
        )
    return pack_output(flags, u1, u2, upn, upd)


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _expected_f32_frame(
    f1: int, l1: int, f2: int, l2: int, l0: int, x_yield: int, tol_pct: int
) -> bytes:
    """Exact model of IEEE-754 float (f32) evaluation with -ffp-contract=off."""
    flags = 0
    u1 = u2 = upn = upd = 0
    if f1 > 0 and f2 > 0 and l0 < l1 and l0 < l2 and (l1 - l0) <= x_yield and (l2 - l0) <= x_yield and tol_pct <= 50:
        x1 = l1 - l0
        x2 = l2 - l0
        u1 = f1 * x1
        u2 = f2 * x2
        upn = f1 * (x2 * x2)
        upd = 2 * x1

        k1 = _f32(_f32(float(f1)) / _f32(float(x1)))
        k2 = _f32(_f32(float(f2)) / _f32(float(x2)))
        ftol = _f32(_f32(float(tol_pct)) / _f32(100.0))
        lo_b = _f32(_f32(_f32(1.0) - ftol) * k1)
        hi_b = _f32(_f32(_f32(1.0) + ftol) * k1)
        rk1 = _f32(_f32(float(f1)) / _f32(float(l1)))
        rk2 = _f32(_f32(float(f2)) / _f32(float(l2)))

        flags = (
            FLAG_VALID
            | (FLAG_EXACT if k1 == k2 else 0)
            | (FLAG_WITHIN_TOL if (lo_b <= k2 and k2 <= hi_b) else 0)
            | (FLAG_SUPERPOS_SAFE if (x1 + x2) <= x_yield else 0)
            | (FLAG_RAW_DISTORTED if rk1 != rk2 else 0)
            | (FLAG_STIFFENING if k1 < k2 else 0)
            | (FLAG_SOFTENING if k2 < k1 else 0)
            | (FLAG_ENERGY_QUAD if (x2 == 2 * x1 and f2 == 2 * f1) else 0)
        )
    return pack_output(flags, u1, u2, upn, upd)


def _expected_f64_frame(
    f1: int, l1: int, f2: int, l2: int, l0: int, x_yield: int, tol_pct: int
) -> bytes:
    """Exact model of IEEE-754 double (f64) evaluation with -ffp-contract=off."""
    flags = 0
    u1 = u2 = upn = upd = 0
    if f1 > 0 and f2 > 0 and l0 < l1 and l0 < l2 and (l1 - l0) <= x_yield and (l2 - l0) <= x_yield and tol_pct <= 50:
        x1 = l1 - l0
        x2 = l2 - l0
        u1 = f1 * x1
        u2 = f2 * x2
        upn = f1 * (x2 * x2)
        upd = 2 * x1

        k1 = float(f1) / float(x1)
        k2 = float(f2) / float(x2)
        ftol = float(tol_pct) / 100.0
        lo_b = (1.0 - ftol) * k1
        hi_b = (1.0 + ftol) * k1
        rk1 = float(f1) / float(l1)
        rk2 = float(f2) / float(l2)

        flags = (
            FLAG_VALID
            | (FLAG_EXACT if k1 == k2 else 0)
            | (FLAG_WITHIN_TOL if (lo_b <= k2 and k2 <= hi_b) else 0)
            | (FLAG_SUPERPOS_SAFE if (x1 + x2) <= x_yield else 0)
            | (FLAG_RAW_DISTORTED if rk1 != rk2 else 0)
            | (FLAG_STIFFENING if k1 < k2 else 0)
            | (FLAG_SOFTENING if k2 < k1 else 0)
            | (FLAG_ENERGY_QUAD if (x2 == 2 * x1 and f2 == 2 * f1) else 0)
        )
    return pack_output(flags, u1, u2, upn, upd)


def check_witnesses(executable: Path) -> dict:
    """Verify 14 named primary-source and numerical-failure witnesses on the live ELF
    and mechanically confirm every claimed u32/f32/f64 failure witness."""
    inp = b"".join(pack_input(*sp) for _, sp in NAMED_WITNESSES)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(NAMED_WITNESSES) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(NAMED_WITNESSES):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_hooke_fraction(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "two_u1": got[1],
            "two_u2": got[2],
            "u_pred_num": got[3],
            "u_pred_den": got[4],
        }

    require(records["hooke_1678_helical_1_2_spaces"]["flags_hex"] == "0x8f", "hooke_1678_helical_1_2_spaces")
    require(records["hooke_1678_watch_wheel_10_50deg"]["flags_hex"] == "0x07", "hooke_1678_watch_wheel_10_50deg")
    require(records["steel_wire_elastic_4kg_inside_yield"]["flags_hex"] == "0x0f", "steel_wire_elastic")
    require(records["steel_wire_past_yield_1143_rejected"]["flags_hex"] == "0x00", "steel_wire_past_yield")
    require(records["baseline_failure_a_tare_100mm"]["flags_hex"] == "0x9f", "baseline_failure_a_tare_100mm")
    require(records["baseline_failure_a_pan_untared_15_25"]["flags_hex"] == "0x39", "baseline_failure_a_pan_untared")

    # Mechanical enforcement of EVERY claimed f64, f32, and u32 witness failure
    require((int(records["f64_exact_upper_5pct_tie_9_35"]["flags_hex"], 16) & FLAG_WITHIN_TOL) != 0,
            "f64_exact_upper_5pct_tie_9_35 must set WITHIN_TOL")
    f64_hi = unpack_output(_expected_f64_frame(9, 35, 27, 100, 0, 200, 5))
    require((f64_hi[0] & FLAG_WITHIN_TOL) == 0, "IEEE-754 f64 must fail WITHIN_TOL on (9, 35, 27, 100, 0, 200, 5)")

    require((int(records["f64_exact_lower_5pct_tie_3_17"]["flags_hex"], 16) & FLAG_WITHIN_TOL) != 0,
            "f64_exact_lower_5pct_tie_3_17 must set WITHIN_TOL")
    f64_lo = unpack_output(_expected_f64_frame(3, 17, 57, 340, 0, 500, 5))
    require((f64_lo[0] & FLAG_WITHIN_TOL) == 0, "IEEE-754 f64 must fail WITHIN_TOL on (3, 17, 57, 340, 0, 500, 5)")

    require((int(records["f32_false_proportionality_5000"]["flags_hex"], 16) & FLAG_SOFTENING) != 0
            and (int(records["f32_false_proportionality_5000"]["flags_hex"], 16) & FLAG_EXACT) == 0,
            "f32_false_proportionality_5000 exact must be SOFTENING, not EXACT")
    f32_fp = unpack_output(_expected_f32_frame(5000, 4999, 5001, 5000, 0, 10000, 5))
    require((f32_fp[0] & FLAG_EXACT) != 0 and (f32_fp[0] & FLAG_SOFTENING) == 0,
            "IEEE-754 f32 must falsely classify (5000, 4999, 5001, 5000) as EXACT")

    require(records["u32_energy_overflow_65535_cube"]["u_pred_num"] == 281462092005375, "u32_energy_overflow")
    u32_cube = unpack_output(_expected_u32_wrapping_frame(65535, 65535, 65535, 65535, 0, 65535, 5))
    require(u32_cube[3] != 281462092005375, "u32 must wrap 65535^3")

    require((int(records["u32_tol_wrap_flag_flip_60k"]["flags_hex"], 16) & FLAG_WITHIN_TOL) != 0, "u32_tol_wrap exact")
    u32_tol = unpack_output(_expected_u32_wrapping_frame(60000, 50000, 60000, 50000, 0, 60000, 5))
    require((u32_tol[0] & FLAG_WITHIN_TOL) == 0, "u32 must wrap tolerance comparison and flip WITHIN_TOL on 60k")

    require(records["below_tare_l1_le_l0_rejected"]["flags_hex"] == "0x00", "below_tare_l1_le_l0_rejected")
    require(records["zero_force_f1_rejected"]["flags_hex"] == "0x00", "zero_force_f1_rejected")
    require(records["tol_pct_over_50_rejected"]["flags_hex"] == "0x00", "tol_pct_over_50_rejected")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `hooke_io` ELF."""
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
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 7, 13, 15, 29, 53, 4033))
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
                input=corpus["inp"][: 288 * IN_FRAME_BYTES],
                stdout=full_out,
                stderr=subprocess.PIPE,
                check=False,
            )
        require(res_f.returncode == 2 and res_f.stderr == b"",
                f"/dev/full write error check failed: rc={res_f.returncode}, err={res_f.stderr!r}")
        dev_full_checked = True

    transcript = sha256(
        b"hooke_io_v1:"
        + witness_summary["witness_output_sha256"].encode("ascii")
        + b":"
        + corpus["corpus_input_sha256"].encode("ascii")
        + b":"
        + corpus["corpus_output_sha256"].encode("ascii")
        + b":"
        + sha256(pipe_out).hexdigest().encode("ascii")
    ).hexdigest()

    return {
        "corpus_frames": corpus["frames"],
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
        "corpus_counts": corpus["counts"],
        "witness_summary": witness_summary,
        "irregular_pipe_frames": pipe_n,
        "truncated_tail_lengths_tested": list(range(1, IN_FRAME_BYTES)),
        "dev_full_exit_2_checked": dev_full_checked,
        "transcript_sha256": transcript,
    }


C_RSS_HARNESS_SOURCE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) return 64;
    const char *rss_path = argv[1];
    pid_t pid = fork();
    if (pid < 0) return 65;
    if (pid == 0) {
        execvp(argv[2], argv + 2);
        _exit(127);
    }
    int status = 0;
    struct rusage ru;
    if (wait4(pid, &status, 0, &ru) < 0) return 66;
    FILE *f = fopen(rss_path, "w");
    if (!f) return 67;
    fprintf(f, "%ld\n", (long)ru.ru_maxrss);
    fclose(f);
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    return 128;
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
    uint8_t in_buf[4032];
    uint8_t out_buf[9504];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 14;
        size_t consumed = frames * 14;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *ip = in_buf + i * 14;
            uint8_t *op = out_buf + i * 33;
            uint16_t f1 = u16le(ip + 0);
            uint16_t l1 = u16le(ip + 2);
            uint16_t f2 = u16le(ip + 4);
            uint16_t l2 = u16le(ip + 6);
            uint16_t l0 = u16le(ip + 8);
            uint16_t xy = u16le(ip + 10);
            uint16_t tol = u16le(ip + 12);
            uint8_t flags = 0;
            uint64_t u1 = 0, u2 = 0, upn = 0, upd = 0;
            if (f1 > 0 && f2 > 0 && l0 < l1 && l0 < l2 && (l1 - l0) <= xy && (l2 - l0) <= xy && tol <= 50u) {
                uint64_t x1 = (uint64_t)(l1 - l0);
                uint64_t x2 = (uint64_t)(l2 - l0);
                uint64_t p1 = (uint64_t)f1 * x2;
                uint64_t p2 = (uint64_t)f2 * x1;
                uint64_t lo_n = (uint64_t)(100u - tol);
                uint64_t hi_n = (uint64_t)(100u + tol);
                u1 = (uint64_t)f1 * x1;
                u2 = (uint64_t)f2 * x2;
                upn = (uint64_t)f1 * (x2 * x2);
                upd = 2ull * x1;
                flags = 1u;
                if (p1 == p2) flags |= 2u;
                if (lo_n * p1 <= 100ull * p2 && 100ull * p2 <= hi_n * p1) flags |= 4u;
                if (x1 + x2 <= (uint64_t)xy) flags |= 8u;
                if ((uint64_t)f1 * (uint64_t)l2 != (uint64_t)f2 * (uint64_t)l1) flags |= 16u;
                if (p1 < p2) flags |= 32u;
                if (p2 < p1) flags |= 64u;
                if (x2 == 2ull * x1 && (uint64_t)f2 == 2ull * (uint64_t)f1) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, u1);
            put_u64le(op + 9, u2);
            put_u64le(op + 17, upn);
            put_u64le(op + 25, upd);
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
    uint8_t in_buf[4032];
    uint8_t out_buf[9504];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 14;
        size_t consumed = frames * 14;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *ip = in_buf + i * 14;
            uint8_t *op = out_buf + i * 33;
            uint16_t f1 = u16le(ip + 0);
            uint16_t l1 = u16le(ip + 2);
            uint16_t f2 = u16le(ip + 4);
            uint16_t l2 = u16le(ip + 6);
            uint16_t l0 = u16le(ip + 8);
            uint16_t xy = u16le(ip + 10);
            uint16_t tol = u16le(ip + 12);
            uint8_t flags = 0;
            uint32_t u1 = 0, u2 = 0, upn = 0, upd = 0;
            if (f1 > 0 && f2 > 0 && l0 < l1 && l0 < l2 && (l1 - l0) <= xy && (l2 - l0) <= xy && tol <= 50u) {
                uint32_t x1 = (uint32_t)(l1 - l0);
                uint32_t x2 = (uint32_t)(l2 - l0);
                uint32_t p1 = (uint32_t)f1 * x2;
                uint32_t p2 = (uint32_t)f2 * x1;
                uint32_t lo_n = (uint32_t)(100u - tol);
                uint32_t hi_n = (uint32_t)(100u + tol);
                u1 = (uint32_t)f1 * x1;
                u2 = (uint32_t)f2 * x2;
                upn = (uint32_t)f1 * (x2 * x2);
                upd = 2u * x1;
                flags = 1u;
                if (p1 == p2) flags |= 2u;
                if (lo_n * p1 <= 100u * p2 && 100u * p2 <= hi_n * p1) flags |= 4u;
                if (x1 + x2 <= (uint32_t)xy) flags |= 8u;
                if ((uint32_t)f1 * (uint32_t)l2 != (uint32_t)f2 * (uint32_t)l1) flags |= 16u;
                if (p1 < p2) flags |= 32u;
                if (p2 < p1) flags |= 64u;
                if (x2 == 2u * x1 && (uint32_t)f2 == 2u * (uint32_t)f1) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, (uint64_t)u1);
            put_u64le(op + 9, (uint64_t)u2);
            put_u64le(op + 17, (uint64_t)upn);
            put_u64le(op + 25, (uint64_t)upd);
        }
        if (frames > 0 && write_all(out_buf, frames * 33) < 0) return 2;
        size_t rem = total - consumed;
        for (size_t j = 0; j < rem; j++) in_buf[j] = in_buf[consumed + j];
        carry = rem;
    }
}
"""

C_FLOAT_TEMPLATE = r"""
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
    uint8_t in_buf[4032];
    uint8_t out_buf[9504];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 14;
        size_t consumed = frames * 14;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *ip = in_buf + i * 14;
            uint8_t *op = out_buf + i * 33;
            uint16_t f1 = u16le(ip + 0);
            uint16_t l1 = u16le(ip + 2);
            uint16_t f2 = u16le(ip + 4);
            uint16_t l2 = u16le(ip + 6);
            uint16_t l0 = u16le(ip + 8);
            uint16_t xy = u16le(ip + 10);
            uint16_t tol = u16le(ip + 12);
            uint8_t flags = 0;
            uint64_t u1 = 0, u2 = 0, upn = 0, upd = 0;
            if (f1 > 0 && f2 > 0 && l0 < l1 && l0 < l2 && (l1 - l0) <= xy && (l2 - l0) <= xy && tol <= 50u) {
                uint64_t x1 = (uint64_t)(l1 - l0);
                uint64_t x2 = (uint64_t)(l2 - l0);
                u1 = (uint64_t)f1 * x1;
                u2 = (uint64_t)f2 * x2;
                upn = (uint64_t)f1 * (x2 * x2);
                upd = 2ull * x1;

                FTYPE k1 = (FTYPE)f1 / (FTYPE)x1;
                FTYPE k2 = (FTYPE)f2 / (FTYPE)x2;
                FTYPE ftol = (FTYPE)tol / (FTYPE)100.0;
                FTYPE lo_b = ((FTYPE)1.0 - ftol) * k1;
                FTYPE hi_b = ((FTYPE)1.0 + ftol) * k1;
                FTYPE rk1 = (FTYPE)f1 / (FTYPE)l1;
                FTYPE rk2 = (FTYPE)f2 / (FTYPE)l2;

                flags = 1u;
                if (k1 == k2) flags |= 2u;
                if (lo_b <= k2 && k2 <= hi_b) flags |= 4u;
                if (x1 + x2 <= (uint64_t)xy) flags |= 8u;
                if (rk1 != rk2) flags |= 16u;
                if (k1 < k2) flags |= 32u;
                if (k2 < k1) flags |= 64u;
                if (x2 == 2ull * x1 && (uint64_t)f2 == 2ull * (uint64_t)f1) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, u1);
            put_u64le(op + 9, u2);
            put_u64le(op + 17, upn);
            put_u64le(op + 25, upd);
        }
        if (frames > 0 && write_all(out_buf, frames * 33) < 0) return 2;
        size_t rem = total - consumed;
        for (size_t j = 0; j < rem; j++) in_buf[j] = in_buf[consumed + j];
        carry = rem;
    }
}
"""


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
import replay_hooke_io as rh
specs = rh._corpus_specs()
def run_one():
    if {mode!r} == "f64":
        return b"".join(rh._expected_f64_frame(*sp) for sp in specs)
    return b"".join(rh.pack_output(*rh.exact_hooke_fraction(*sp)) for sp in specs)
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
        for tag, src, cflags in (
            ("c_o2_u64", C_EXACT_U64_SOURCE, ["-O2"]),
            ("c_o3_u64", C_EXACT_U64_SOURCE, ["-O3"]),
            ("c_o2_u32", C_WRAPPING_U32_SOURCE, ["-O2"]),
            ("c_o2_f32", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=float"]),
            ("c_o2_f64", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=double"]),
        ):
            src_p = tmp / f"{tag}.c"
            bin_p = tmp / tag
            src_p.write_text(src, encoding="utf-8")
            subprocess.run([gcc, *cflags, str(src_p), "-o", str(bin_p)], check=True)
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
                "k1 = f1/x1, k2 = f2/x2, (1 +/- tol/100)*k1, and raw f1/l1 vs f2/l2 directly "
                "in floating point; exact u64 diagnostic fields emitted to isolate pure FP "
                "flag misclassifications."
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
    parser.add_argument("executable", type=Path, help="Compiled hooke_io ELF (o3=False)")
    parser.add_argument("--o3", type=Path, help="Optional compiled hooke_io.o3 ELF (o3=True, whole_program=True)")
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
