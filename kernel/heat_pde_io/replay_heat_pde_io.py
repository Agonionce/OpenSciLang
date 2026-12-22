"""Whole-rod multi-step 1D heat PDE replay, sine-mode convergence sweep, PR #476 witness checks,
irregular-chunk pipe verification, and dual-profile Throughput + Peak RSS benchmarks for
`heat_pde_io` (o3=False) and `heat_pde_io.o3` (o3=True, whole_program=True).

Every frame is validated independently against Python `fractions.Fraction` exact FTCS
evolution (strict CFL `alpha > 0, dt > 0, dx > 0, (alpha * dt) / dx^2 <= 1/2` and exact
round-half-to-even `round(Fraction(...))`, without pre-clearing denominators or duplicating
bit-level tie logic). All checks use explicit runtime validation (zero bare `assert`) so
behavior is byte-identical under `python3 -B -I` and `python3 -B -I -O`.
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


IN_FRAME_BYTES = 266
OUT_FRAME_BYTES = 261
ROD_SLOTS = 65
MAX_INTERVALS = 64
MAX_STEPS = 1024
U32_MAX = 0xFFFFFFFF


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises the x86-64-v3 flags (avx2, bmi1, bmi2)
    used by the compiled Rattle ELFs (`heat_pde_io.elf` and `heat_pde_io_o3.elf`)."""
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


def _require_x86_64_avx2():
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(has_avx2(), "Rattle-compiled x86-64 ELF requires a CPU with AVX2, BMI1, and BMI2 (x86-64-v3)")


def pad_rod(nodes: list[int], tail_fill: int = 0) -> tuple[int, ...]:
    require(len(nodes) <= ROD_SLOTS, f"Too many rod nodes: {len(nodes)}")
    padded = list(nodes) + [tail_fill] * (ROD_SLOTS - len(nodes))
    for v in padded:
        require(0 <= v <= U32_MAX, f"Rod value out of u32 range: {v}")
    return tuple(padded)


def pack_input(
    alpha: int,
    dt: int,
    dx: int,
    n_intervals: int,
    steps: int,
    init_rod: tuple[int, ...] | list[int],
) -> bytes:
    require(len(init_rod) == ROD_SLOTS, f"Expected {ROD_SLOTS} rod slots, got {len(init_rod)}")
    return struct.pack("<BBBBH65I", alpha, dt, dx, n_intervals, steps, *init_rod)


def unpack_input(chunk: bytes) -> tuple[int, int, int, int, int, tuple[int, ...]]:
    require(len(chunk) == IN_FRAME_BYTES, f"Expected {IN_FRAME_BYTES}-byte input frame")
    fields = struct.unpack("<BBBBH65I", chunk)
    return fields[0], fields[1], fields[2], fields[3], fields[4], fields[5:]


def pack_output(status: int, out_rod: tuple[int, ...] | list[int]) -> bytes:
    require(len(out_rod) == ROD_SLOTS, f"Expected {ROD_SLOTS} output rod slots")
    return struct.pack("<B65I", status, *out_rod)


def unpack_output(chunk: bytes) -> tuple[int, tuple[int, ...]]:
    require(len(chunk) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES}-byte output frame")
    fields = struct.unpack("<B65I", chunk)
    return fields[0], fields[1:]


def exact_heat_pde_fraction(
    alpha: int,
    dt: int,
    dx: int,
    n_intervals: int,
    steps: int,
    init_rod: tuple[int, ...],
) -> tuple[int, tuple[int, ...]]:
    """Independent exact rational oracle for whole-rod multi-step 1D FTCS with round-half-to-even.

    Evaluates strict physical CFL (alpha > 0, dt > 0, dx > 0, (alpha * dt) / (dx^2) <= 1/2)
    and exact midpoint round-half-to-even directly via Python `fractions.Fraction` and `round()`.
    """
    require(len(init_rod) == ROD_SLOTS, "Expected 65 rod slots")
    if (
        alpha <= 0
        or dt <= 0
        or dx <= 0
        or n_intervals < 2
        or n_intervals > MAX_INTERVALS
        or steps < 1
        or steps > MAX_STEPS
    ):
        return (0, (0,) * ROD_SLOTS)
    r = Fraction(alpha * dt, dx * dx)
    if r > Fraction(1, 2):
        return (0, (0,) * ROD_SLOTS)
    if init_rod[0] != 0 or init_rod[n_intervals] != 0:
        return (0, (0,) * ROD_SLOTS)

    wc = Fraction(1, 1) - 2 * r
    cur = [init_rod[j] if j <= n_intervals else 0 for j in range(ROD_SLOTS)]
    for _ in range(steps):
        nxt = [0] * ROD_SLOTS
        for j in range(1, n_intervals):
            exact_val = r * cur[j - 1] + wc * cur[j] + r * cur[j + 1]
            # Python's round(Fraction) is exact round-half-to-even in Q.
            nxt[j] = int(round(exact_val))
        cur = nxt
    return (1, tuple(cur))


def exact_rational_ftcs_trajectory(
    alpha: int,
    dt: int,
    dx: int,
    n_intervals: int,
    steps: int,
    init_rod: tuple[int, ...],
) -> list[Fraction]:
    """Exact unrounded rational whole-rod FTCS evolution in Q (length n_intervals + 1)."""
    r = Fraction(alpha * dt, dx * dx)
    wc = Fraction(1, 1) - 2 * r
    cur = [Fraction(init_rod[j]) if 0 < j < n_intervals else Fraction(0) for j in range(n_intervals + 1)]
    for _ in range(steps):
        nxt = [Fraction(0)] * (n_intervals + 1)
        for j in range(1, n_intervals):
            nxt[j] = r * cur[j - 1] + wc * cur[j] + r * cur[j + 1]
        cur = nxt
    return cur


def sine_init_rod(n_intervals: int, scale: int) -> tuple[int, ...]:
    """Fundamental Dirichlet sine-mode initial rod u_j = round(scale * sin(pi * j / N))."""
    nodes = [0] * (n_intervals + 1)
    for j in range(1, n_intervals):
        # Folded symmetry + exact Niven value at j == N/2.
        if 2 * j == n_intervals:
            nodes[j] = scale
        else:
            k = min(j, n_intervals - j)
            nodes[j] = int(round(scale * math.sin(math.pi * k / n_intervals)))
    return pad_rod(nodes)


def parabolic_init_rod(n_intervals: int, mult: int = 1) -> tuple[int, ...]:
    """PR #476 parabolic freeze-trap profile u_j = mult * j * (N - j)."""
    nodes = [mult * j * (n_intervals - j) for j in range(n_intervals + 1)]
    return pad_rod(nodes)


def _corpus_specs() -> list[tuple[int, int, int, int, int, tuple[int, ...]]]:
    """Build deterministic 256-frame flagship, PR #476 witness, tie, overflow, and rejection corpus."""
    specs: list[tuple[int, int, int, int, int, tuple[int, ...]]] = []

    # 1. Flagship sine-mode convergence sweep (20 frames, S = 1,000,000):
    #    10 exact dyadic t = 1/16 = 0.0625 frames (N = 4,8,16,32,64; r = 1/4 and r = 1/2)
    #    10 PR #476 target t = 0.05 frames (N = 4,8,16,32,64; r = 1/4 and r = 1/2)
    s_flag = 1_000_000
    for n_int, m_q, m_h in ((4, 4, 2), (8, 16, 8), (16, 64, 32), (32, 256, 128), (64, 1024, 512)):
        rod = sine_init_rod(n_int, s_flag)
        specs.append((1, 1, 2, n_int, m_q, rod))  # r = 1/4, t = 0.0625
        specs.append((1, 2, 2, n_int, m_h, rod))  # r = 1/2, t = 0.0625
    for n_int, m_q, m_h in ((4, 3, 2), (8, 13, 6), (16, 51, 26), (32, 205, 102), (64, 819, 410)):
        rod = sine_init_rod(n_int, s_flag)
        specs.append((1, 1, 2, n_int, m_q, rod))  # r = 1/4, t ~ 0.05
        specs.append((1, 2, 2, n_int, m_h, rod))  # r = 1/2, t ~ 0.05

    # 2. PR #476 adversarial stagnation, round-half-to-even ties, f64/f32/u32 divergence witnesses (40 frames):
    #    2a. Checkerboard [0, 1, 0, 1, 0] -> [0, 0, 0, 0, 0] (3 frames)
    cb = pad_rod([0, 1, 0, 1, 0])
    specs.append((1, 1, 2, 4, 1, cb))
    specs.append((1, 1, 2, 4, 2, cb))
    specs.append((1, 1, 2, 4, 10, cb))
    #    2b. Parabolic profiles u_j = j*(N-j) for N = 4, 6, 8, 12, 16, 32, 64 (14 frames)
    for n_int in (4, 6, 8, 12, 16, 32, 64):
        p_rod = parabolic_init_rod(n_int)
        specs.append((1, 1, 2, n_int, 1, p_rod))
        specs.append((1, 1, 2, n_int, max(2, n_int // 2), p_rod))
    #    2c. High-precision u32 & full u32::MAX / dx=255 u64-intermediate stress (9 frames, >2^32 in u32)
    specs.append((1, 1, 2, 16, 32, sine_init_rod(16, 10_000_000)))
    specs.append((1, 2, 2, 16, 16, sine_init_rod(16, 10_000_000)))
    specs.append((1, 1, 2, 8, 8, sine_init_rod(8, 1_000_000_000)))
    specs.append((1, 1, 255, 4, 5, pad_rod([0, U32_MAX, U32_MAX, U32_MAX, 0])))
    specs.append((127, 255, 255, 8, 10, pad_rod([0, U32_MAX, 3_000_000_000, U32_MAX, 2_000_000_000, U32_MAX, 1_000_000_000, U32_MAX, 0])))
    specs.append((1, 1, 255, 4, 1, pad_rod([0, 4_000_000_000, 4_294_967_295, 4_000_000_000, 0])))
    specs.append((127, 255, 255, 4, 1, pad_rod([0, 100_000_000, 200_000_000, 100_000_000, 0])))
    specs.append((50, 100, 100, 6, 4, pad_rod([0, 500_000_000, 1_500_000_000, 2_500_000_000, 1_500_000_000, 500_000_000, 0])))
    specs.append((1, 1, 2, 4, 3, pad_rod([0, 100, 200, 100, 0], tail_fill=999_999)))  # Nonzero inactive tail zeroed!
    #    2d. Exact midpoint ties where IEEE-754 f64 diverges from exact round-half-to-even (10 frames)
    f64_tie_rods = [
        (1, 1, 6, 4, 1, pad_rod([0, 8, 1, 12, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 17, 1, 3, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 25, 2, 33, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 29, 2, 29, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 34, 2, 24, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 1_000_017, 1_000_000, 1_000_037, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 1_000_018, 1_000_000, 1_000_036, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 1_000_019, 1_000_000, 1_000_035, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 1_000_022, 1_000_000, 1_000_032, 0])),
        (1, 1, 6, 4, 1, pad_rod([0, 1_000_023, 1_000_000, 1_000_031, 0])),
    ]
    specs.extend(f64_tie_rods)
    #    2e. Exact even-vs-odd tie parity tests & near-tie +/-1 numerator tests (4 frames)
    specs.append((1, 1, 2, 4, 1, pad_rod([0, 1, 2, 1, 0])))   # num=6/4=1.5 -> even 2
    specs.append((1, 1, 2, 4, 1, pad_rod([0, 2, 1, 2, 0])))   # num=6/4=1.5 -> even 2
    specs.append((1, 1, 2, 4, 1, pad_rod([0, 3, 2, 3, 0])))   # num=10/4=2.5 -> even 2
    specs.append((1, 1, 2, 4, 1, pad_rod([0, 3, 4, 3, 0])))   # num=14/4=3.5 -> even 4

    # 3. Strict physical rejection, CFL violation, domain & Dirichlet coherence checks (48 frames, ALL status=0):
    base_rod = sine_init_rod(8, 10_000)
    rejects: list[tuple[int, int, int, int, int, tuple[int, ...]]] = [
        # Degenerate alpha == 0 (8 frames)
        (0, 1, 2, 4, 1, pad_rod([0, 10, 20, 10, 0])),
        (0, 2, 2, 8, 5, base_rod),
        (0, 10, 10, 16, 10, sine_init_rod(16, 1000)),
        (0, 255, 255, 64, 1024, sine_init_rod(64, 1000)),
        (0, 1, 1, 2, 1, pad_rod([0, 1, 0])),
        (0, 0, 2, 4, 1, pad_rod([0, 10, 20, 10, 0])),
        (0, 0, 0, 4, 1, pad_rod([0, 10, 20, 10, 0])),
        (0, 5, 10, 4, 100, pad_rod([0, 1, 2, 1, 0])),
        # Degenerate dt == 0 (8 frames)
        (1, 0, 2, 4, 1, pad_rod([0, 10, 20, 10, 0])),
        (2, 0, 2, 8, 5, base_rod),
        (10, 0, 10, 16, 10, sine_init_rod(16, 1000)),
        (255, 0, 255, 64, 1024, sine_init_rod(64, 1000)),
        (1, 0, 1, 2, 1, pad_rod([0, 1, 0])),
        (5, 0, 10, 4, 100, pad_rod([0, 1, 2, 1, 0])),
        (100, 0, 200, 8, 2, base_rod),
        (1, 0, 0, 4, 1, pad_rod([0, 10, 20, 10, 0])),
        # Zero dx (4 frames)
        (1, 1, 0, 4, 1, pad_rod([0, 10, 20, 10, 0])),
        (2, 3, 0, 8, 4, base_rod),
        (255, 255, 0, 64, 1, sine_init_rod(64, 1000)),
        (1, 1, 0, 2, 1, pad_rod([0, 1, 0])),
        # Unstable CFL r > 1/2 (10 frames)
        (3, 1, 2, 4, 1, pad_rod([0, 10, 20, 10, 0])),          # r = 3/4
        (1, 3, 2, 8, 10, base_rod),                            # r = 3/4
        (1, 1, 1, 4, 1, pad_rod([0, 10, 20, 10, 0])),          # r = 1
        (2, 3, 3, 4, 5, pad_rod([0, 10, 20, 10, 0])),          # r = 2/3
        (5, 5, 7, 8, 5, base_rod),                             # r = 25/49 > 1/2
        (129, 1, 16, 8, 1, base_rod),                          # 258 > 256 (sharp boundary!)
        (128, 255, 255, 8, 1, base_rod),                       # 2*32640 = 65280 > 65025
        (255, 255, 255, 4, 1, pad_rod([0, 1, 2, 1, 0])),       # r = 1
        (10, 10, 14, 8, 2, base_rod),                          # 200 > 196
        (51, 1, 10, 8, 2, base_rod),                           # 102 > 100
        # Invalid n_intervals (6 frames)
        (1, 1, 2, 0, 1, pad_rod([0])),
        (1, 1, 2, 1, 1, pad_rod([0, 0])),
        (1, 1, 2, 65, 1, pad_rod([0] * 65)),
        (1, 1, 2, 66, 1, pad_rod([0] * 65)),
        (1, 1, 2, 128, 1, pad_rod([0] * 65)),
        (1, 1, 2, 255, 1, pad_rod([0] * 65)),
        # Invalid steps (4 frames)
        (1, 1, 2, 4, 0, pad_rod([0, 10, 20, 10, 0])),
        (1, 1, 2, 8, 1025, base_rod),
        (1, 1, 2, 8, 2048, base_rod),
        (1, 1, 2, 8, 65535, base_rod),
        # Incoherent initial Dirichlet boundaries u[0] != 0 or u[N] != 0 (8 frames, PR #476 Finding #4!)
        (1, 1, 2, 4, 1, pad_rod([200, 100, 200, 100, 0])),
        (1, 1, 2, 4, 1, pad_rod([0, 100, 200, 100, 200])),
        (1, 1, 2, 4, 1, pad_rod([1, 0, 0, 0, 0])),
        (1, 1, 2, 4, 1, pad_rod([0, 0, 0, 0, 1])),
        (1, 1, 2, 4, 1, pad_rod([16409, 200, 200, 200, 16409])),
        (1, 2, 2, 8, 5, pad_rod([1, 100, 200, 300, 400, 300, 200, 100, 0])),
        (1, 2, 2, 8, 5, pad_rod([0, 100, 200, 300, 400, 300, 200, 100, 1])),
        (1, 1, 2, 64, 10, pad_rod([0] * 64 + [42])),
    ]
    require(len(rejects) == 48, f"Expected 48 reject frames, got {len(rejects)}")
    specs.extend(rejects)

    # 4. Systematic multi-regime valid/boundary CFL & mesh grid (148 frames):
    cfl_bank = [
        (1, 1, 2),      # r = 1/4
        (1, 2, 2),      # r = 1/2 (sharp boundary)
        (1, 1, 3),      # r = 1/9 (non-dyadic)
        (2, 2, 3),      # r = 4/9 (near 1/2, non-dyadic)
        (1, 1, 5),      # r = 1/25
        (3, 4, 5),      # r = 12/25
        (1, 1, 7),      # r = 1/49
        (4, 6, 7),      # r = 24/49 (just below 1/2)
        (128, 1, 16),   # r = 1/2 (sharp pass!)
        (127, 255, 255),# r = 127/255 (sharp pass at max dx!)
        (3, 5, 10),     # r = 3/20
        (7, 7, 14),     # r = 1/4
        (1, 1, 10),     # r = 1/100
        (50, 1, 10),    # r = 1/2
        (5, 3, 6),      # r = 5/12
        (2, 1, 4),      # r = 1/8
        (7, 3, 12),     # r = 7/48
        (11, 5, 15),    # r = 11/45
        (13, 7, 20),    # r = 91/400
    ]
    n_bank = (2, 3, 4, 5, 7, 8, 12, 16, 24, 32, 48, 64)
    step_bank = (1, 2, 3, 4, 5, 7, 8, 15, 16, 25, 31, 32, 50, 64)
    for idx in range(148):
        alpha, dt, dx = cfl_bank[idx % len(cfl_bank)]
        n_int = n_bank[(idx * 5) % len(n_bank)]
        steps = step_bank[(idx * 3 + 1) % len(step_bank)]
        mode = idx % 4
        if mode == 0:
            # Multi-scale sine profile
            scale = 1000 * (1 + (idx % 7) * 500)
            rod = sine_init_rod(n_int, scale)
        elif mode == 1:
            # Asymmetric triangular / impulse profile
            nodes = [0] * (n_int + 1)
            peak = 1 + (idx % (n_int - 1))
            for j in range(1, n_int):
                dist = abs(j - peak)
                nodes[j] = max(0, (500_000 + idx * 13_337) - dist * 40_000)
            rod = pad_rod(nodes)
        elif mode == 2:
            # High-frequency alternating profile
            nodes = [0] + [(100_000 + 7919 * idx) if (j % 2 == 1) else (333 * j) for j in range(1, n_int)] + [0]
            rod = pad_rod(nodes)
        else:
            # Large u32 scale (> 2^25 to exercise f32 & u32-overflow sensitivity)
            nodes = [0] * (n_int + 1)
            for j in range(1, n_int):
                nodes[j] = (25_000_000 * j * (n_int - j)) // max(1, (n_int * n_int) // 4)
                nodes[j] = min(U32_MAX, nodes[j])
            rod = pad_rod(nodes)
        specs.append((alpha, dt, dx, n_int, steps, rod))

    require(len(specs) == 256, f"Expected 256 corpus frames, got {len(specs)}")
    return specs


def build_corpus() -> dict:
    """Build deterministic 256-frame corpus and exact Fraction expected output stream."""
    specs = _corpus_specs()
    inp = bytearray()
    out = bytearray()
    valid_count = 0
    invalid_count = 0
    total_interior_node_steps = 0

    for alpha, dt, dx, n_int, steps, init_rod in specs:
        inp.extend(pack_input(alpha, dt, dx, n_int, steps, init_rod))
        st, out_rod = exact_heat_pde_fraction(alpha, dt, dx, n_int, steps, init_rod)
        if st == 1:
            valid_count += 1
            total_interior_node_steps += (n_int - 1) * steps
        else:
            invalid_count += 1
        out.extend(pack_output(st, out_rod))

    frames = len(specs)
    require(len(inp) == IN_FRAME_BYTES * frames, "Input corpus byte length mismatch")
    require(len(out) == OUT_FRAME_BYTES * frames, "Output corpus byte length mismatch")
    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": frames,
        "valid_frames": valid_count,
        "invalid_frames": invalid_count,
        "total_interior_node_steps": total_interior_node_steps,
        "inp": inp_bytes,
        "inp_sha256": sha256(inp_bytes).hexdigest(),
        "out": out_bytes,
        "out_sha256": sha256(out_bytes).hexdigest(),
    }


def _run_elf(exe: Path, data: bytes) -> subprocess.CompletedProcess:
    return subprocess.run(
        [exe],
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={},
    )


def _run_odd_chunk_pipe(exe: Path, inp_bytes: bytes, expected_out: bytes):
    """Feed bytes over an OS pipe using irregular chunk sizes spanning 1..265 remainders and multiple 4256-byte buffers."""
    r_fd, w_fd = os.pipe()
    proc = subprocess.Popen(
        [exe],
        stdin=r_fd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env={},
        close_fds=True,
    )
    os.close(r_fd)
    pattern = (1, 2, 5, 13, 64, 133, 265, 266, 267, 509, 4255, 1, 4257, 199)
    write_error = []

    def feeder():
        try:
            pos = 0
            step = 0
            n = len(inp_bytes)
            while pos < n:
                chunk_len = pattern[step % len(pattern)]
                chunk = inp_bytes[pos : pos + chunk_len]
                view = memoryview(chunk)
                while view:
                    written = os.write(w_fd, view)
                    view = view[written:]
                pos += chunk_len
                step += 1
        except OSError as exc:
            write_error.append(exc)
        finally:
            try:
                os.close(w_fd)
            except OSError:
                pass

    thread = threading.Thread(target=feeder, daemon=True)
    thread.start()
    stdout, stderr = proc.communicate()
    thread.join()
    require(not write_error, f"Odd-chunk feeder error: {write_error}")
    require(proc.returncode == 0 and stderr == b"", f"Odd-chunk pipe failed: rc={proc.returncode}")
    require(stdout == expected_out, "Odd-chunk pipe output mismatch")


def _convergence_and_adversarial_replay(exe: Path) -> dict:
    """Verify flagship sine-mode analytical convergence (N=4..64, S=10^6) and ALL PR #476 witnesses on live ELF."""
    s_flag = 1_000_000
    sweep_rows = []
    trace = sha256()

    # 1. Exact dyadic t = 1/16 = 0.0625 sweep at S = 1,000,000 for r = 1/4 and r = 1/2 across N = 4, 8, 16, 32, 64.
    for regime, alpha, dt, dx, pairs in (
        ("r_quarter_t0p0625", 1, 1, 2, ((4, 4), (8, 16), (16, 64), (32, 256), (64, 1024))),
        ("r_half_t0p0625", 1, 2, 2, ((4, 2), (8, 8), (16, 32), (32, 128), (64, 512))),
        ("r_quarter_t0p05", 1, 1, 2, ((4, 3), (8, 13), (16, 51), (32, 205), (64, 819))),
        ("r_half_t0p05", 1, 2, 2, ((4, 2), (8, 6), (16, 26), (32, 102), (64, 410))),
    ):
        prev_total = None
        for n_int, steps in pairs:
            init_rod = sine_init_rod(n_int, s_flag)
            frame_in = pack_input(alpha, dt, dx, n_int, steps, init_rod)
            res = _run_elf(exe, frame_in)
            require(res.returncode == 0 and res.stderr == b"", f"Sweep {regime} N={n_int} failed")
            st, out_rod = unpack_output(res.stdout)
            require(st == 1, f"Sweep {regime} N={n_int} expected status=1")
            require(out_rod[0] == 0 and out_rod[n_int] == 0, "Dirichlet boundary violated")
            require(all(out_rod[j] == 0 for j in range(n_int + 1, ROD_SLOTS)), "Inactive tail not zero")
            init_max = max(init_rod[: n_int + 1])
            require(all(0 <= out_rod[j] <= init_max for j in range(ROD_SLOTS)), "Max principle violated")

            u_rat = exact_rational_ftcs_trajectory(alpha, dt, dx, n_int, steps, init_rod)
            max_ulp = max(abs(Fraction(out_rod[j]) - u_rat[j]) for j in range(n_int + 1))
            require(max_ulp <= Fraction(steps, 2),
                    f"Theorem M/2 ULP bound violated: {max_ulp} > {steps}/2")

            t_actual = (alpha * dt / (dx * dx)) * steps / (n_int * n_int)
            decay = math.exp(-(math.pi ** 2) * t_actual)
            u_exact = [decay * math.sin(math.pi * j / n_int) for j in range(n_int + 1)]
            disc_err = max(abs(float(u_rat[j]) / s_flag - u_exact[j]) for j in range(n_int + 1))
            round_err = float(max_ulp) / s_flag
            total_err = max(abs(out_rod[j] / s_flag - u_exact[j]) for j in range(n_int + 1))
            require(total_err <= disc_err + round_err + 1e-15, "Triangle inequality violated")
            order = None if prev_total is None else round(math.log2(prev_total / total_err), 3)
            prev_total = total_err
            trace.update(res.stdout)
            sweep_rows.append({
                "regime": regime,
                "n_intervals": n_int,
                "steps": steps,
                "t_actual": round(t_actual, 8),
                "scale": s_flag,
                "max_rounding_err_ulp": round(float(max_ulp), 6),
                "proved_bound_ulp": steps / 2.0,
                "discretization_err_linf": round(disc_err, 9),
                "rounding_err_linf": round(round_err, 9),
                "total_err_linf": round(total_err, 9),
                "rounding_below_discretization": round_err < disc_err,
                "observed_order": order,
            })

    # 2. PR #476 Adversarial Witnesses on live ELF:
    #    2a. Checkerboard [0, 1, 0, 1, 0] -> [0, 0, 0, 0, 0] (L1 2 -> 0, L2^2 2 -> 0, ZERO spontaneous growth!)
    cb_in = pack_input(1, 1, 2, 4, 1, pad_rod([0, 1, 0, 1, 0]))
    cb_res = _run_elf(exe, cb_in)
    require(cb_res.returncode == 0 and cb_res.stderr == b"", "Checkerboard witness failed")
    cb_st, cb_out = unpack_output(cb_res.stdout)
    require(cb_st == 1 and cb_out[:5] == (0, 0, 0, 0, 0), f"Checkerboard did not decay to 0: {cb_out[:5]}")
    trace.update(cb_res.stdout)

    #    2b. Parabolic profiles u_j = j*(N-j) at r=1/4 for N = 4, 8, 16, 32, 64 -> strict L1 decay (NO freeze!)
    parabolic_decayed = {}
    for n_int in (4, 8, 16, 32, 64):
        p_init = parabolic_init_rod(n_int)
        p_in = pack_input(1, 1, 2, n_int, 1, p_init)
        p_res = _run_elf(exe, p_in)
        require(p_res.returncode == 0 and p_res.stderr == b"", f"Parabolic N={n_int} failed")
        p_st, p_out = unpack_output(p_res.stdout)
        l1_before = sum(p_init[: n_int + 1])
        l1_after = sum(p_out[: n_int + 1])
        require(p_st == 1 and l1_after < l1_before,
                f"Parabolic N={n_int} failed to decay: L1 {l1_before} -> {l1_after}")
        parabolic_decayed[f"N={n_int}"] = {"l1_before": l1_before, "l1_after": l1_after}
        trace.update(p_res.stdout)

    #    2c. Degenerate alpha=0 / dt=0, incoherent initial boundary u[0]!=0, and Nyquist r=3/4 ALL rejected (status=0)
    reject_checks = [
        ("zero_alpha", pack_input(0, 1, 2, 4, 1, pad_rod([0, 10, 20, 10, 0]))),
        ("zero_dt", pack_input(1, 0, 2, 4, 1, pad_rod([0, 10, 20, 10, 0]))),
        ("zero_dx", pack_input(1, 1, 0, 4, 1, pad_rod([0, 10, 20, 10, 0]))),
        ("incoherent_bc_left", pack_input(1, 1, 2, 4, 1, pad_rod([200, 100, 200, 100, 0]))),
        ("incoherent_bc_right", pack_input(1, 1, 2, 4, 1, pad_rod([0, 100, 200, 100, 200]))),
        ("nyquist_r_three_quarters", pack_input(3, 1, 2, 4, 1, pad_rod([0, 10, 20, 10, 0]))),
    ]
    for label, frame_in in reject_checks:
        r = _run_elf(exe, frame_in)
        require(r.returncode == 0 and r.stderr == b"", f"Reject witness {label} crashed")
        st, out_rod = unpack_output(r.stdout)
        require(st == 0 and out_rod == (0,) * ROD_SLOTS, f"Reject witness {label} was not cleanly rejected")
        trace.update(r.stdout)

    return {
        "flagship_sine_sweep": sweep_rows,
        "checkerboard_0_1_0_1_0_to_zero": True,
        "parabolic_profiles_strict_decay": parabolic_decayed,
        "all_6_adversarial_rejects_status_0": True,
        "trace_sha256": trace.hexdigest(),
    }


def check(exe: Path, expected_elf_sha256: str | None = None) -> dict:
    """Replay 256-frame corpus, irregular pipe, convergence sweep, PR #476 witnesses, truncation & /dev/full checks."""
    _require_x86_64_avx2()
    require(exe.is_file() and not exe.is_symlink(), f"Refusing missing or symlink executable: {exe}")
    elf_hash = sha256(exe.read_bytes()).hexdigest()
    if expected_elf_sha256 is not None:
        require(elf_hash == expected_elf_sha256, f"ELF SHA-256 mismatch: {elf_hash}")

    trace = sha256()
    trace.update(b"heat_pde_io_stage3_dual_v1\x00")

    # 1. Full 256-frame corpus against independent Fraction oracle.
    corpus = build_corpus()
    res = _run_elf(exe, corpus["inp"])
    require(res.returncode == 0 and res.stderr == b"", f"Corpus replay failed: rc={res.returncode}")
    require(res.stdout == corpus["out"], "Corpus output mismatch against exact Fraction oracle")
    trace.update(b"corpus256\x00" + sha256(res.stdout).digest())

    # 2. Irregular-chunk OS pipe test (64 frames = 17,024 bytes spanning 4 internal 4256-byte buffers).
    odd_frames = 64
    odd_in = corpus["inp"][: IN_FRAME_BYTES * odd_frames]
    odd_out = corpus["out"][: OUT_FRAME_BYTES * odd_frames]
    _run_odd_chunk_pipe(exe, odd_in, odd_out)
    trace.update(b"oddpipe64\x00" + sha256(odd_out).digest())

    # 3. Flagship convergence sweep + PR #476 adversarial witness verification.
    sweep = _convergence_and_adversarial_replay(exe)
    trace.update(b"convergence_and_witnesses\x00" + bytes.fromhex(sweep["trace_sha256"]))

    # 4. Edge & truncation cases (empty, single valid, single rejected, partial frames across 1..265 bytes).
    valid_frame = pack_input(1, 1, 2, 4, 4, sine_init_rod(4, 1_000_000))
    valid_out = pack_output(*exact_heat_pde_fraction(1, 1, 2, 4, 4, sine_init_rod(4, 1_000_000)))
    max_rod = pad_rod([0, U32_MAX, U32_MAX, U32_MAX, 0])
    max_frame = pack_input(1, 1, 255, 4, 2, max_rod)
    max_out = pack_output(*exact_heat_pde_fraction(1, 1, 255, 4, 2, max_rod))
    zero_alpha_frame = pack_input(0, 1, 2, 4, 1, pad_rod([0, 10, 20, 10, 0]))
    zero_alpha_out = pack_output(0, (0,) * ROD_SLOTS)

    edge_cases = [
        ("empty", b"", b"", 0),
        ("single_valid_sine", valid_frame, valid_out, 0),
        ("single_u32_max_dx255", max_frame, max_out, 0),
        ("single_zero_alpha_reject", zero_alpha_frame, zero_alpha_out, 0),
        ("two_mixed", valid_frame + max_frame, valid_out + max_out, 0),
    ]
    for rem_len in (1, 2, 5, 6, 64, 133, 260, 265):
        tail = bytes((i % 251) + 1 for i in range(rem_len))
        edge_cases.append((f"trunc_only_{rem_len}", tail, b"", 1))
        edge_cases.append((f"trunc_after_valid_{rem_len}", valid_frame + tail, valid_out, 1))

    for label, inp_data, exp_out, exp_rc in edge_cases:
        r = _run_elf(exe, inp_data)
        require(
            r.returncode == exp_rc and r.stdout == exp_out and r.stderr == b"",
            f"Edge case {label} failed: rc={r.returncode} (exp {exp_rc}), len={len(r.stdout)}",
        )
        trace.update(f"{label}:{exp_rc}\x00".encode("ascii") + r.stdout)

    # 5. Write error (/dev/full -> exit 2).
    write_errors = 0
    dev_full = Path("/dev/full")
    if dev_full.exists():
        with dev_full.open("wb") as sink:
            r_full = subprocess.run(
                [exe], input=valid_frame, stdout=sink, stderr=subprocess.PIPE, env={}
            )
        require(r_full.returncode == 2 and r_full.stderr == b"",
                f"/dev/full write error expected rc=2, got {r_full.returncode}")
        write_errors = 1
        trace.update(b"dev_full:2\x00")

    return {
        "elf_sha256": elf_hash,
        "corpus_frames": corpus["frames"],
        "corpus_valid_frames": corpus["valid_frames"],
        "corpus_invalid_frames": corpus["invalid_frames"],
        "corpus_total_interior_node_steps": corpus["total_interior_node_steps"],
        "corpus_input_sha256": corpus["inp_sha256"],
        "corpus_output_sha256": corpus["out_sha256"],
        "odd_pipe_frames": odd_frames,
        "convergence_and_witnesses": sweep,
        "edge_and_truncation_cases": len(edge_cases),
        "write_error_cases": write_errors,
        "transcript_sha256": trace.hexdigest(),
    }


# Minimal fork()+execve()+wait4() Peak RSS harness (writes child ru_maxrss KiB to argv[1]
# while preserving child stdin, stdout, stderr, and exit status untouched).
C_RSS_HARNESS_SOURCE = r"""
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc < 3) return 125;
    const char *rss_path = argv[1];
    pid_t pid = fork();
    if (pid < 0) return 126;
    if (pid == 0) {
        char *empty_env[1] = {NULL};
        execve(argv[2], argv + 2, empty_env);
        _exit(127);
    }
    int status = 0;
    struct rusage ru;
    if (wait4(pid, &status, 0, &ru) < 0) return 126;
    FILE *fp = fopen(rss_path, "wb");
    if (!fp) return 124;
    fprintf(fp, "%ld\n", ru.ru_maxrss);
    fclose(fp);
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    return 126;
}
"""

_C_COMMON_STREAM_PRELUDE = r"""
#include <math.h>
#include <stdint.h>
#include <string.h>
#include <unistd.h>

static int write_all(const uint8_t *buf, size_t n) {
    size_t off = 0;
    while (off < n) {
        ssize_t w = write(1, buf + off, n - off);
        if (w <= 0) return -1;
        off += (size_t)w;
    }
    return 0;
}

static uint32_t read_u32_le(const uint8_t *p) {
    return (uint32_t)p[0]
         | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16)
         | ((uint32_t)p[3] << 24);
}

static void write_u32_le(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)((v >> 8) & 0xFFu);
    p[2] = (uint8_t)((v >> 16) & 0xFFu);
    p[3] = (uint8_t)((v >> 24) & 0xFFu);
}
"""

_C_COMMON_STREAM_MAIN = r"""
int main(void) {
    uint8_t in_buf[4256];
    uint8_t out_buf[4176];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 266;
        size_t consumed = 266 * frames;
        size_t out_len = 261 * frames;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; i++) {
            const uint8_t *src = in_buf + 266 * i;
            uint8_t *dst = out_buf + 261 * i;
            uint8_t alpha = src[0];
            uint8_t dt = src[1];
            uint8_t dx = src[2];
            uint8_t n_int = src[3];
            uint16_t steps = (uint16_t)(src[4] | ((uint16_t)src[5] << 8));
            uint32_t init[65];
            uint32_t out[65];
            for (size_t j = 0; j < 65; j++) init[j] = read_u32_le(src + 6 + 4 * j);
            uint8_t st = solve_rod(alpha, dt, dx, n_int, steps, init, out);
            dst[0] = st;
            for (size_t j = 0; j < 65; j++) write_u32_le(dst + 1 + 4 * j, out[j]);
        }
        if (frames > 0 && write_all(out_buf, out_len) != 0) return 2;
        for (size_t i = 0; i < rem; i++) in_buf[i] = in_buf[consumed + i];
        carry = rem;
    }
}
"""

C_REF_U64_EXACT_SOURCE = _C_COMMON_STREAM_PRELUDE + r"""
static uint8_t solve_rod(
    uint8_t alpha, uint8_t dt, uint8_t dx, uint8_t n_int, uint16_t steps,
    const uint32_t init[65], uint32_t out[65]
) {
    if (alpha == 0 || dt == 0 || dx == 0 || n_int < 2 || n_int > 64 || steps == 0 || steps > 1024) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    uint64_t r_num = (uint64_t)alpha * (uint64_t)dt;
    uint64_t r_den = (uint64_t)dx * (uint64_t)dx;
    if (2ULL * r_num > r_den || init[0] != 0 || init[n_int] != 0) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    uint64_t wc = r_den - 2ULL * r_num;
    uint32_t buf_a[65];
    uint32_t buf_b[65];
    memset(buf_a, 0, sizeof(buf_a));
    memset(buf_b, 0, sizeof(buf_b));
    for (size_t j = 1; j < n_int; j++) buf_a[j] = init[j];
    uint32_t *cur = buf_a;
    uint32_t *nxt = buf_b;
    for (uint16_t t = 0; t < steps; t++) {
        nxt[0] = 0;
        for (size_t j = 1; j < n_int; j++) {
            uint64_t num = r_num * (uint64_t)cur[j - 1]
                         + wc * (uint64_t)cur[j]
                         + r_num * (uint64_t)cur[j + 1];
            uint64_t q = num / r_den;
            uint64_t rem = num - q * r_den;
            uint64_t two_rem = 2ULL * rem;
            if (two_rem > r_den || (two_rem == r_den && (q & 1ULL))) q += 1ULL;
            nxt[j] = (uint32_t)q;
        }
        nxt[n_int] = 0;
        uint32_t *tmp = cur; cur = nxt; nxt = tmp;
    }
    memcpy(out, cur, 65 * sizeof(uint32_t));
    return 1;
}
""" + _C_COMMON_STREAM_MAIN

C_REF_U32_OVERFLOW_SOURCE = _C_COMMON_STREAM_PRELUDE + r"""
static uint8_t solve_rod(
    uint8_t alpha, uint8_t dt, uint8_t dx, uint8_t n_int, uint16_t steps,
    const uint32_t init[65], uint32_t out[65]
) {
    if (alpha == 0 || dt == 0 || dx == 0 || n_int < 2 || n_int > 64 || steps == 0 || steps > 1024) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    uint32_t r_num = (uint32_t)alpha * (uint32_t)dt;
    uint32_t r_den = (uint32_t)dx * (uint32_t)dx;
    if (2u * r_num > r_den || init[0] != 0 || init[n_int] != 0) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    uint32_t wc = r_den - 2u * r_num;
    uint32_t buf_a[65];
    uint32_t buf_b[65];
    memset(buf_a, 0, sizeof(buf_a));
    memset(buf_b, 0, sizeof(buf_b));
    for (size_t j = 1; j < n_int; j++) buf_a[j] = init[j];
    uint32_t *cur = buf_a;
    uint32_t *nxt = buf_b;
    for (uint16_t t = 0; t < steps; t++) {
        nxt[0] = 0;
        for (size_t j = 1; j < n_int; j++) {
            uint32_t num = r_num * cur[j - 1] + wc * cur[j] + r_num * cur[j + 1];
            uint32_t q = num / r_den;
            uint32_t rem = num - q * r_den;
            uint32_t two_rem = 2u * rem;
            if (two_rem > r_den || (two_rem == r_den && (q & 1u))) q += 1u;
            nxt[j] = q;
        }
        nxt[n_int] = 0;
        uint32_t *tmp = cur; cur = nxt; nxt = tmp;
    }
    memcpy(out, cur, 65 * sizeof(uint32_t));
    return 1;
}
""" + _C_COMMON_STREAM_MAIN

C_REF_F32_SOURCE = _C_COMMON_STREAM_PRELUDE + r"""
static uint8_t solve_rod(
    uint8_t alpha, uint8_t dt, uint8_t dx, uint8_t n_int, uint16_t steps,
    const uint32_t init[65], uint32_t out[65]
) {
    if (alpha == 0 || dt == 0 || dx == 0 || n_int < 2 || n_int > 64 || steps == 0 || steps > 1024) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    uint64_t r_num = (uint64_t)alpha * (uint64_t)dt;
    uint64_t r_den = (uint64_t)dx * (uint64_t)dx;
    if (2ULL * r_num > r_den || init[0] != 0 || init[n_int] != 0) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    float r = (float)r_num / (float)r_den;
    float wc = 1.0f - 2.0f * r;
    uint32_t buf_a[65];
    uint32_t buf_b[65];
    memset(buf_a, 0, sizeof(buf_a));
    memset(buf_b, 0, sizeof(buf_b));
    for (size_t j = 1; j < n_int; j++) buf_a[j] = init[j];
    uint32_t *cur = buf_a;
    uint32_t *nxt = buf_b;
    for (uint16_t t = 0; t < steps; t++) {
        nxt[0] = 0;
        for (size_t j = 1; j < n_int; j++) {
            float val = (r * (float)cur[j - 1] + wc * (float)cur[j]) + r * (float)cur[j + 1];
            double rval = nearbyint((double)val);
            if (rval <= 0.0) nxt[j] = 0u;
            else if (rval >= 4294967295.0) nxt[j] = 4294967295u;
            else nxt[j] = (uint32_t)rval;
        }
        nxt[n_int] = 0;
        uint32_t *tmp = cur; cur = nxt; nxt = tmp;
    }
    memcpy(out, cur, 65 * sizeof(uint32_t));
    return 1;
}
""" + _C_COMMON_STREAM_MAIN

C_REF_F64_SOURCE = _C_COMMON_STREAM_PRELUDE + r"""
static uint8_t solve_rod(
    uint8_t alpha, uint8_t dt, uint8_t dx, uint8_t n_int, uint16_t steps,
    const uint32_t init[65], uint32_t out[65]
) {
    if (alpha == 0 || dt == 0 || dx == 0 || n_int < 2 || n_int > 64 || steps == 0 || steps > 1024) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    uint64_t r_num = (uint64_t)alpha * (uint64_t)dt;
    uint64_t r_den = (uint64_t)dx * (uint64_t)dx;
    if (2ULL * r_num > r_den || init[0] != 0 || init[n_int] != 0) {
        memset(out, 0, 65 * sizeof(uint32_t));
        return 0;
    }
    double r = (double)r_num / (double)r_den;
    double wc = 1.0 - 2.0 * r;
    uint32_t buf_a[65];
    uint32_t buf_b[65];
    memset(buf_a, 0, sizeof(buf_a));
    memset(buf_b, 0, sizeof(buf_b));
    for (size_t j = 1; j < n_int; j++) buf_a[j] = init[j];
    uint32_t *cur = buf_a;
    uint32_t *nxt = buf_b;
    for (uint16_t t = 0; t < steps; t++) {
        nxt[0] = 0;
        for (size_t j = 1; j < n_int; j++) {
            double val = (r * (double)cur[j - 1] + wc * (double)cur[j]) + r * (double)cur[j + 1];
            double rval = nearbyint(val);
            if (rval <= 0.0) nxt[j] = 0u;
            else if (rval >= 4294967295.0) nxt[j] = 4294967295u;
            else nxt[j] = (uint32_t)rval;
        }
        nxt[n_int] = 0;
        uint32_t *tmp = cur; cur = nxt; nxt = tmp;
    }
    memcpy(out, cur, 65 * sizeof(uint32_t));
    return 1;
}
""" + _C_COMMON_STREAM_MAIN


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _expected_u32_overflow_stream(inp: bytes) -> bytes:
    """Exact expected output stream for wrapping 32-bit intermediate C reference."""
    out = bytearray()
    for pos in range(0, len(inp), IN_FRAME_BYTES):
        alpha, dt, dx, n_int, steps, init = unpack_input(inp[pos : pos + IN_FRAME_BYTES])
        r_num = alpha * dt
        r_den = dx * dx
        if (
            alpha == 0 or dt == 0 or dx == 0 or n_int < 2 or n_int > MAX_INTERVALS
            or steps == 0 or steps > MAX_STEPS or 2 * r_num > r_den
            or init[0] != 0 or init[n_int] != 0
        ):
            out.extend(pack_output(0, (0,) * ROD_SLOTS))
            continue
        wc = (r_den - 2 * r_num) & U32_MAX
        cur = [init[j] if j <= n_int else 0 for j in range(ROD_SLOTS)]
        for _ in range(steps):
            nxt = [0] * ROD_SLOTS
            for j in range(1, n_int):
                num = (((r_num * cur[j - 1]) & U32_MAX) + ((wc * cur[j]) & U32_MAX)) & U32_MAX
                num = (num + ((r_num * cur[j + 1]) & U32_MAX)) & U32_MAX
                q = num // r_den
                rem = (num - ((q * r_den) & U32_MAX)) & U32_MAX
                two_rem = (2 * rem) & U32_MAX
                if two_rem > r_den or (two_rem == r_den and (q & 1)):
                    q = (q + 1) & U32_MAX
                nxt[j] = q
            cur = nxt
        out.extend(pack_output(1, cur))
    return bytes(out)


def _expected_f32_stream(inp: bytes) -> bytes:
    """Exact expected output stream for IEEE-754 binary32 (-ffp-contract=off) C reference."""
    out = bytearray()
    for pos in range(0, len(inp), IN_FRAME_BYTES):
        alpha, dt, dx, n_int, steps, init = unpack_input(inp[pos : pos + IN_FRAME_BYTES])
        r_num = alpha * dt
        r_den = dx * dx
        if (
            alpha == 0 or dt == 0 or dx == 0 or n_int < 2 or n_int > MAX_INTERVALS
            or steps == 0 or steps > MAX_STEPS or 2 * r_num > r_den
            or init[0] != 0 or init[n_int] != 0
        ):
            out.extend(pack_output(0, (0,) * ROD_SLOTS))
            continue
        r = _f32(_f32(float(r_num)) / _f32(float(r_den)))
        wc = _f32(_f32(1.0) - _f32(_f32(2.0) * r))
        cur = [init[j] if j <= n_int else 0 for j in range(ROD_SLOTS)]
        for _ in range(steps):
            nxt = [0] * ROD_SLOTS
            for j in range(1, n_int):
                t1 = _f32(r * _f32(float(cur[j - 1])))
                t2 = _f32(wc * _f32(float(cur[j])))
                t3 = _f32(r * _f32(float(cur[j + 1])))
                val = _f32(_f32(t1 + t2) + t3)
                rval = round(float(val))
                nxt[j] = 0 if rval <= 0 else (U32_MAX if rval >= U32_MAX else int(rval))
            cur = nxt
        out.extend(pack_output(1, cur))
    return bytes(out)


def _expected_f64_stream(inp: bytes) -> bytes:
    """Exact expected output stream for IEEE-754 binary64 (-ffp-contract=off) C reference."""
    out = bytearray()
    for pos in range(0, len(inp), IN_FRAME_BYTES):
        alpha, dt, dx, n_int, steps, init = unpack_input(inp[pos : pos + IN_FRAME_BYTES])
        r_num = alpha * dt
        r_den = dx * dx
        if (
            alpha == 0 or dt == 0 or dx == 0 or n_int < 2 or n_int > MAX_INTERVALS
            or steps == 0 or steps > MAX_STEPS or 2 * r_num > r_den
            or init[0] != 0 or init[n_int] != 0
        ):
            out.extend(pack_output(0, (0,) * ROD_SLOTS))
            continue
        r = float(r_num) / float(r_den)
        wc = 1.0 - 2.0 * r
        cur = [init[j] if j <= n_int else 0 for j in range(ROD_SLOTS)]
        for _ in range(steps):
            nxt = [0] * ROD_SLOTS
            for j in range(1, n_int):
                val = (r * float(cur[j - 1]) + wc * float(cur[j])) + r * float(cur[j + 1])
                rval = round(val)
                nxt[j] = 0 if rval <= 0 else (U32_MAX if rval >= U32_MAX else int(rval))
            cur = nxt
        out.extend(pack_output(1, cur))
    return bytes(out)


def _count_frame_mismatches(actual: bytes, expected: bytes) -> int:
    if actual == expected:
        return 0
    mismatches = 0
    for pos in range(0, len(expected), OUT_FRAME_BYTES):
        if actual[pos : pos + OUT_FRAME_BYTES] != expected[pos : pos + OUT_FRAME_BYTES]:
            mismatches += 1
    return mismatches


def _measure_peak_rss_kib(
    rss_harness: Path | None,
    exe: Path,
    payload: bytes,
    want: bytes,
    rss_trials: int,
    tmp_dir: Path,
) -> dict:
    """Measure exact child Peak RSS (ru_maxrss KiB) across rss_trials, validating full stdout & empty stderr."""
    samples: list[int] = []
    rss_file = tmp_dir / "rss_kib.txt"
    for idx in range(rss_trials):
        if rss_file.exists():
            rss_file.unlink()
        if rss_harness is not None:
            r = subprocess.run(
                [rss_harness, rss_file, exe],
                input=payload,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={},
            )
            require(r.returncode == 0 and r.stderr == b"" and r.stdout == want,
                    f"Peak RSS trial {idx} output mismatch for {exe}")
            kib = int(rss_file.read_text("ascii").strip())
        else:
            proc = subprocess.Popen(
                [exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env={}
            )
            out_b, err_b = proc.communicate(payload)
            require(proc.returncode == 0 and err_b == b"" and out_b == want,
                    f"Fallback Peak RSS trial {idx} output mismatch for {exe}")
            kib = 0
        require(kib > 0, f"Invalid non-positive Peak RSS measurement: {kib}")
        samples.append(kib)
    return {
        "rss_trials": rss_trials,
        "peak_rss_kib_median": int(statistics.median(samples)),
        "peak_rss_kib_min": min(samples),
        "peak_rss_kib_max": max(samples),
    }


def _time_stream_binary(
    exe: Path,
    payload: bytes,
    exact_expected: bytes,
    node_steps_per_trial: int,
    trials: int,
    rss_harness: Path | None,
    tmp_dir: Path,
    trial_expected: bytes | None = None,
) -> tuple[dict, int]:
    """Run 1 warmup + N timed streaming invocations + dedicated Peak RSS measurements."""
    want = exact_expected if trial_expected is None else trial_expected
    r0 = _run_elf(exe, payload)
    require(r0.returncode == 0 and r0.stderr == b"" and r0.stdout == want,
            f"Benchmark warmup output mismatch for {exe}")
    mismatches = _count_frame_mismatches(r0.stdout, exact_expected)
    samples = []
    for trial_idx in range(trials):
        t0 = time.perf_counter()
        r = _run_elf(exe, payload)
        dt = time.perf_counter() - t0
        require(r.returncode == 0 and r.stderr == b"" and r.stdout == want,
                f"Benchmark trial {trial_idx} output mismatch for {exe}")
        samples.append(dt)
    frames = len(payload) // IN_FRAME_BYTES
    med = statistics.median(samples)
    rss = _measure_peak_rss_kib(rss_harness, exe, payload, want, max(3, min(trials, 5)), tmp_dir)
    return (
        {
            "trials": trials,
            "frames_per_trial": frames,
            "interior_node_steps_per_trial": node_steps_per_trial,
            "median_ms": round(med * 1000.0, 3),
            "min_ms": round(min(samples) * 1000.0, 3),
            "max_ms": round(max(samples) * 1000.0, 3),
            "median_us_per_frame": round((med / frames) * 1e6, 2),
            "median_frames_per_sec": round(frames / med, 1),
            "median_million_node_steps_per_sec": round((node_steps_per_trial / med) / 1e6, 2),
            **rss,
        },
        mismatches,
    )


def _measure_python_worker_rss_kib(rss_harness: Path | None, code: str, tmp_dir: Path) -> int:
    """Measure isolated Python interpreter Peak RSS (ru_maxrss KiB) executing `code`."""
    script = tmp_dir / "py_rss_worker.py"
    script.write_text(code, encoding="utf-8")
    rss_file = tmp_dir / "py_rss_kib.txt"
    if rss_harness is not None:
        r = subprocess.run(
            [rss_harness, rss_file, sys.executable, "-B", "-I", str(script)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        require(r.returncode == 0 and r.stderr == b"", f"Python RSS worker failed: {r.stderr}")
        return int(rss_file.read_text("ascii").strip())
    return 0


def benchmark(
    exe_scalar: Path,
    exe_o3: Path,
    expected_scalar_sha256: str | None = None,
    expected_o3_sha256: str | None = None,
    repeats: int = 20,
    trials: int = 5,
) -> dict:
    """Measure Throughput AND Peak RSS Memory across BOTH proved Rattle ELFs (o3=False vs o3=True, whole_program=True),
    gcc -O2/-O3 C references (u64 exact, u32 overflow, f32, f64), and Python float / Fraction."""
    _require_x86_64_avx2()
    for p, label in ((exe_scalar, "scalar"), (exe_o3, "o3")):
        require(p.is_file() and not p.is_symlink(), f"Missing {label} executable: {p}")
    scalar_hash = sha256(exe_scalar.read_bytes()).hexdigest()
    o3_hash = sha256(exe_o3.read_bytes()).hexdigest()
    if expected_scalar_sha256 is not None:
        require(scalar_hash == expected_scalar_sha256, "Scalar ELF SHA-256 mismatch")
    if expected_o3_sha256 is not None:
        require(o3_hash == expected_o3_sha256, "O3 ELF SHA-256 mismatch")
    require(scalar_hash != o3_hash, "Expected distinct scalar and O3 ELF binaries")

    corpus = build_corpus()
    payload = corpus["inp"] * repeats
    expected = corpus["out"] * repeats
    node_steps_trial = corpus["total_interior_node_steps"] * repeats

    exp_u32_one = _expected_u32_overflow_stream(corpus["inp"])
    exp_f32_one = _expected_f32_stream(corpus["inp"])
    exp_f64_one = _expected_f64_stream(corpus["inp"])
    u32_mis_one = _count_frame_mismatches(exp_u32_one, corpus["out"])
    f32_mis_one = _count_frame_mismatches(exp_f32_one, corpus["out"])
    f64_mis_one = _count_frame_mismatches(exp_f64_one, corpus["out"])
    require(u32_mis_one > 0 and f32_mis_one > 0 and f64_mis_one > 0,
            f"Expected nonzero divergences for u32/f32/f64: u32={u32_mis_one}, f32={f32_mis_one}, f64={f64_mis_one}")

    out: dict = {
        "scalar_elf_sha256": scalar_hash,
        "o3_elf_sha256": o3_hash,
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "avx2": True,
        "repeats": repeats,
        "corpus_frames": corpus["frames"],
        "corpus_interior_node_steps": corpus["total_interior_node_steps"],
        "methodology": (
            "All streaming binaries (verified Rattle o3=False ELF, verified Rattle o3=True "
            "whole_program=True ELF, and gcc -O2/-O3 C references compiled with -ffp-contract=off "
            "for deterministic IEEE-754 rounding) run under identical 4256-byte input / 4176-byte "
            "output streaming framing (repeats * 256 whole-rod multi-step frames per trial, "
            "1 warmup + N timed trials, env={}, exact full stdout & empty stderr validated after "
            "every trial outside the timer). Peak RSS (ru_maxrss KiB) is measured per-binary via "
            "a minimal C fork()+execve()+wait4() harness (avoiding Python's ~10 MiB parent-fork "
            "RSS inheritance floor) while validating exact full stdout and empty stderr."
        ),
    }

    cc = shutil.which("gcc") or shutil.which("cc")
    with TemporaryDirectory() as tmp:
        tdir = Path(tmp)
        rss_harness = None
        if cc is not None:
            h_src = tdir / "rss_harness.c"
            h_bin = tdir / "rss_harness"
            h_src.write_text(C_RSS_HARNESS_SOURCE, encoding="utf-8")
            subprocess.run([cc, "-O2", str(h_src), "-o", str(h_bin)], check=True)
            rss_harness = h_bin

        scalar_stats, scalar_mis = _time_stream_binary(
            exe_scalar, payload, expected, node_steps_trial, trials, rss_harness, tdir
        )
        require(scalar_mis == 0, f"Scalar Rattle ELF had {scalar_mis} mismatches")
        o3_stats, o3_mis = _time_stream_binary(
            exe_o3, payload, expected, node_steps_trial, trials, rss_harness, tdir
        )
        require(o3_mis == 0, f"O3 Rattle ELF had {o3_mis} mismatches")
        out["verified_rattle_elf_scalar"] = scalar_stats
        out["verified_rattle_elf_o3_whole_program"] = o3_stats
        out["o3_over_scalar_speedup"] = round(scalar_stats["median_ms"] / o3_stats["median_ms"], 3)

        if cc is not None:
            c_targets = (
                ("c_o2_u64_exact_stream", "-O2", C_REF_U64_EXACT_SOURCE, expected, 0, None),
                ("c_o3_u64_exact_stream", "-O3", C_REF_U64_EXACT_SOURCE, expected, 0, None),
                ("c_o2_u32_overflow_stream", "-O2", C_REF_U32_OVERFLOW_SOURCE,
                 exp_u32_one * repeats, u32_mis_one * repeats, "u32_overflow_mismatched_frames_in_trial"),
                ("c_o2_f32_stream", "-O2", C_REF_F32_SOURCE,
                 exp_f32_one * repeats, f32_mis_one * repeats, "f32_mismatched_frames_in_trial"),
                ("c_o2_f64_stream", "-O2", C_REF_F64_SOURCE,
                 exp_f64_one * repeats, f64_mis_one * repeats, "f64_tie_mismatched_frames_in_trial"),
            )
            for name, opt_flag, src_code, want_stream, exp_mis, mis_key in c_targets:
                src = tdir / f"{name}.c"
                bin_p = tdir / name
                src.write_text(src_code, encoding="utf-8")
                subprocess.run(
                    [cc, opt_flag, "-ffp-contract=off", str(src), "-o", str(bin_p), "-lm"],
                    check=True,
                )
                stats, mis = _time_stream_binary(
                    bin_p, payload, expected, node_steps_trial, trials, rss_harness, tdir,
                    trial_expected=want_stream,
                )
                require(mis == exp_mis, f"{name} expected {exp_mis} mismatches, got {mis}")
                if mis_key is not None:
                    stats[mis_key] = mis
                    stats["mismatched_frames_in_single_corpus"] = exp_mis // repeats
                out[name] = stats

        # Python in-process references (1 corpus = 256 frames, no IPC/packing) + isolated child Peak RSS.
        specs = _corpus_specs()
        exact_single = [unpack_output(corpus["out"][OUT_FRAME_BYTES * i : OUT_FRAME_BYTES * (i + 1)])
                        for i in range(corpus["frames"])]
        f64_single = [unpack_output(exp_f64_one[OUT_FRAME_BYTES * i : OUT_FRAME_BYTES * (i + 1)])
                      for i in range(corpus["frames"])]

        def py_f64_run():
            res = []
            for alpha, dt, dx, n_int, steps, init in specs:
                r_num = alpha * dt
                r_den = dx * dx
                if (
                    alpha == 0 or dt == 0 or dx == 0 or n_int < 2 or n_int > MAX_INTERVALS
                    or steps == 0 or steps > MAX_STEPS or 2 * r_num > r_den
                    or init[0] != 0 or init[n_int] != 0
                ):
                    res.append((0, (0,) * ROD_SLOTS))
                    continue
                r = float(r_num) / float(r_den)
                wc = 1.0 - 2.0 * r
                cur = [init[j] if j <= n_int else 0 for j in range(ROD_SLOTS)]
                for _ in range(steps):
                    nxt = [0] * ROD_SLOTS
                    for j in range(1, n_int):
                        val = (r * float(cur[j - 1]) + wc * float(cur[j])) + r * float(cur[j + 1])
                        rval = round(val)
                        nxt[j] = 0 if rval <= 0 else (U32_MAX if rval >= U32_MAX else int(rval))
                    cur = nxt
                res.append((1, tuple(cur)))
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
            "import replay_heat_pde_io as m; "
            "inp = b''.join(m.pack_input(*sp) for sp in m._corpus_specs()); "
            "m._expected_f64_stream(inp)\n",
            tdir,
        )
        out["python_f64_in_process"] = {
            "trials": trials,
            "frames_per_trial": corpus["frames"],
            "interior_node_steps_per_trial": corpus["total_interior_node_steps"],
            "median_ms": round(py_f64_med * 1000.0, 3),
            "median_million_node_steps_per_sec": round((corpus["total_interior_node_steps"] / py_f64_med) / 1e6, 4),
            "f64_tie_mismatched_frames_in_corpus": f64_mis_one,
            "peak_rss_kib": py_f64_rss,
        }

        def py_frac_run():
            return [exact_heat_pde_fraction(*sp) for sp in specs]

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
            "import replay_heat_pde_io as m; m.build_corpus()\n",
            tdir,
        )
        out["python_fraction_in_process"] = {
            "trials": 3,
            "frames_per_trial": corpus["frames"],
            "interior_node_steps_per_trial": corpus["total_interior_node_steps"],
            "median_ms": round(py_frac_med * 1000.0, 3),
            "median_million_node_steps_per_sec": round((corpus["total_interior_node_steps"] / py_frac_med) / 1e6, 5),
            "peak_rss_kib": py_frac_rss,
        }

    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Path to compiled heat_pde_io ELF (scalar)")
    parser.add_argument("--o3-executable", type=Path, help="Path to compiled heat_pde_io.o3 ELF")
    parser.add_argument("--expected-sha256", help="Optional expected SHA-256 of scalar ELF")
    parser.add_argument("--expected-o3-sha256", help="Optional expected SHA-256 of O3 ELF")
    parser.add_argument("--benchmark", action="store_true", help="Run throughput + Peak RSS benchmark")
    parser.add_argument("--repeats", type=int, default=20, help="Corpus repetitions per benchmark trial")
    parser.add_argument("--trials", type=int, default=5, help="Timed trials per binary")
    parser.add_argument("--output", type=Path, help="Optional JSON output file")
    args = parser.parse_args(argv)

    rep_scalar = check(args.executable, args.expected_sha256)
    result: dict = {
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "avx2": has_avx2(),
        "replay": rep_scalar,
    }
    if args.o3_executable is not None:
        rep_o3 = check(args.o3_executable, args.expected_o3_sha256)
        require(rep_o3["transcript_sha256"] == rep_scalar["transcript_sha256"],
                "Dual-profile O3 ELF transcript diverged from scalar ELF!")
        require(rep_o3["corpus_output_sha256"] == rep_scalar["corpus_output_sha256"],
                "Dual-profile O3 ELF corpus output diverged from scalar ELF!")
        result["replay_o3"] = rep_o3
        result["dual_profile_byte_identical"] = True
        if args.benchmark:
            result["benchmark"] = benchmark(
                args.executable,
                args.o3_executable,
                expected_scalar_sha256=args.expected_sha256,
                expected_o3_sha256=args.expected_o3_sha256,
                repeats=args.repeats,
                trials=args.trials,
            )
    elif args.benchmark:
        parser.error("--benchmark requires --o3-executable to compare both verified profiles")

    text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.output is not None:
        args.output.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
