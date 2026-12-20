#!/usr/bin/env python3
"""Live replay, independent exact-integer oracle, and dual-host Throughput + Peak RSS
benchmark for Stage 3 dual-profile `newton_io` & `newton_io.o3` executables
(Featured Task #8 `newton-source`; Newton's *Principia* Book I, Axioms, or Laws of
Motion, Corollary I; Latin 1687/1713/1726 ABDC & Motte 1729 Vol. 1 p. 21).

No bare `assert` statements are used so output is byte-identical under `-B -I` and `-B -I -O`.
"""

import argparse
from hashlib import sha256
import json
import math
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
IN_STRUCT = struct.Struct("<7h")
OUT_STRUCT = struct.Struct("<B4Q")

FLAG_VALID = 0x01
FLAG_ORTHOGONAL = 0x02
FLAG_ACUTE = 0x04
FLAG_OBTUSE = 0x08
FLAG_COLLINEAR = 0x10
FLAG_CCW = 0x20
FLAG_INITIAL_REST = 0x40
FLAG_STRICT_SCALAR_GAP = 0x80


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
        "Live newton_io ELF replay requires an x86-64-v3 Linux host (avx2, bmi1, bmi2).",
    )


def pack_input(vx: int, vy: int, wx: int, wy: int, ux: int, uy: int, t: int) -> bytes:
    return IN_STRUCT.pack(vx, vy, wx, wy, ux, uy, t)


def pack_output(
    flags: int, res_norm_sq: int, diff_norm_sq: int, cross_sq: int, drift_gap_sq: int
) -> bytes:
    return OUT_STRUCT.pack(flags, res_norm_sq, diff_norm_sq, cross_sq, drift_gap_sq)


def unpack_output(frame: bytes) -> tuple[int, int, int, int, int]:
    require(len(frame) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES} output bytes, got {len(frame)}")
    return OUT_STRUCT.unpack(frame)


def exact_newton_oracle(
    vx: int, vy: int, wx: int, wy: int, ux: int, uy: int, t: int
) -> tuple[int, int, int, int, int]:
    """Independent arbitrary-precision integer oracle for Newton Corollary I 2D composition
    and initial-rest inertial displacement drift (`initial-rest.json`)."""
    if t <= 0:
        return 0, 0, 0, 0, 0

    nv = vx * vx + vy * vy
    nw = wx * wx + wy * wy
    dot = vx * wx + vy * wy
    cross = vx * wy - vy * wx

    # Componentwise resultant & difference squared norms (independently cross-checked
    # against law-of-cosines, parallelogram law, and Lagrange's identity).
    res_sq = (vx + wx) * (vx + wx) + (vy + wy) * (vy + wy)
    diff_sq = (vx - wx) * (vx - wx) + (vy - wy) * (vy - wy)
    cross_sq = cross * cross

    require(res_sq == nv + nw + 2 * dot, "Law-of-cosines invariant failed")
    require(diff_sq == nv + nw - 2 * dot, "Conjugate law-of-cosines invariant failed")
    require(res_sq + diff_sq == 2 * (nv + nw), "Parallelogram law failed")
    require(nv * nw == dot * dot + cross_sq, "Lagrange identity failed")

    # Inertial side vs joint displacement drift gap (`initial-rest.json`):
    # side_v = t*(u + v), side_w = t*(u + w), joint = t*(u + v + w)
    gap_x = (t * (ux + vx) + t * (ux + wx)) - t * (ux + vx + wx)
    gap_y = (t * (uy + vy) + t * (uy + wy)) - t * (uy + vy + wy)
    drift_sq = gap_x * gap_x + gap_y * gap_y
    require(drift_sq == (t * ux) ** 2 + (t * uy) ** 2, "Initial-rest drift identity failed")

    orth = dot == 0
    acute = dot > 0
    obtuse = dot < 0
    require(int(orth) + int(acute) + int(obtuse) == 1, "Angle trichotomy violation")

    collinear = cross == 0
    ccw = cross > 0
    initial_rest = (ux == 0) and (uy == 0)
    strict_gap = (cross != 0) or (dot < 0)

    flags = (
        FLAG_VALID
        | (FLAG_ORTHOGONAL if orth else 0)
        | (FLAG_ACUTE if acute else 0)
        | (FLAG_OBTUSE if obtuse else 0)
        | (FLAG_COLLINEAR if collinear else 0)
        | (FLAG_CCW if ccw else 0)
        | (FLAG_INITIAL_REST if initial_rest else 0)
        | (FLAG_STRICT_SCALAR_GAP if strict_gap else 0)
    )
    return flags, res_sq, diff_sq, cross_sq, drift_sq


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _u16_to_i16(u: int) -> int:
    u &= 0xFFFF
    return u - 65536 if u >= 32768 else u


def _curated_specs() -> list[tuple[int, int, int, int, int, int, int]]:
    """Build 256 curated newton-source (#8), Principia Corollary I, ABDC, initial-rest,
    i32/u32 wraparound, f32 false-orthogonality, and IEEE-754 f64 cancellation witnesses."""
    specs: list[tuple[int, int, int, int, int, int, int]] = []

    # 0..13: Named primary-source (`contributions/newton-source/`) & numerical-failure witnesses
    specs.append((3, 0, 0, 4, 0, 0, 1))                               # 0: Principia 3-4-5 orthogonal (`motte-corollary-i.json`)
    specs.append((3, 0, 2, 2, 0, 0, 1))                               # 1: Oblique 29 != 17 (`latin-editions.json`)
    specs.append((3, 0, -3, 0, 0, 0, 1))                              # 2: Opposing cancellation 0 < 36 (collinear + strict scalar gap)
    specs.append((3, 4, 6, 8, 0, 0, 1))                               # 3: Co-directional sharp triangle equality (15 == 5 + 10, no gap)
    specs.append((2, 0, 0, 4, 1, 0, 1))                               # 4: `initial-rest.json` §III counterexample u=(1,0) -> drift_sq=1
    specs.append((4, 0, -1, -3, 0, 0, 2))                             # 5: Clockwise obtuse parallelogram (dot=-4, cross=-12)
    specs.append((-32768, -32768, 0, 0, 0, 0, 1))                     # 6: i32::MAX+1 norm_sq = 2,147,483,648 boundary
    specs.append((-32768, -32768, -32768, -32768, 0, 0, 1))           # 7: u32 wrap-to-zero res_sq = 8,589,934,592 = 2^33 & i32 dot flip!
    specs.append((-32768, 32767, -32768, -32768, -32768, -32768, 32767))  # 8: Max u64 cross_sq=4.61e18 & drift_sq=2.31e18
    specs.append((32767, 1, 32766, 1, 0, 0, 1))                       # 9: IEEE-754 f64 cancellation trap: cross=1, f64 clears STRICT_SCALAR_GAP!
    specs.append((32767, 32766, 32766, 32765, 0, 0, 1))               # 10: IEEE-754 f64 large-diagonal cancellation trap: cross=-1!
    specs.append((16385, 16384, 16385, -16386, 0, 0, 1))              # 11: IEEE-754 f32 false-orthogonality trap: exact dot=+1, f32 dot==0!
    specs.append((3, 0, 0, 4, 0, 0, 0))                               # 12: Zero duration t=0 rejected (0x00)
    specs.append((3, 0, 0, 4, 0, 0, -5))                              # 13: Negative duration t=-5 rejected (0x00)

    # 14..31: Edge cases (zero vectors, axis-aligned, i16 min/max, initial drift y-only, t=-32768)
    specs.append((0, 0, 0, 0, 0, 0, 1))
    specs.append((0, 0, 5, -12, 0, 0, 1))
    specs.append((5, -12, 0, 0, 0, 1, 3))                             # uy != 0 drift only
    specs.append((32767, 32767, 32767, 32767, 32767, 32767, 32767))
    specs.append((-32768, 0, 0, -32768, 0, 0, 1))
    specs.append((32767, 0, 0, -32768, 0, 0, 1))
    specs.append((1, 0, 0, 1, 0, 0, -32768))                          # t = i16::MIN rejected
    specs.append((1, 0, 0, 1, 0, 0, -1))                              # t = -1 rejected
    specs.append((32767, -32768, -32768, 32767, 0, 0, 1))             # anti-parallel large opposing
    specs.append((16385, 16385, 16385, -16385, 0, 0, 1))              # exact orthogonal large
    specs.append((16385, 16384, 16384, -16385, 0, 0, 1))              # exact orthogonal asymmetric
    specs.append((23171, 23171, 23171, 23171, 0, 0, 1))               # dot = 1,073,790,482, res_sq = 4.295e9 > u32::MAX
    specs.append((30000, 1, 29999, 1, 0, 0, 1))                       # f64 cancellation family
    specs.append((32000, 3, 31999, 3, 0, 0, 1))                       # f64 cancellation family
    specs.append((25000, 2, 24999, 2, 0, 0, 1))                       # f64 cancellation family
    specs.append((16386, 16384, 16385, -16387, 0, 0, 1))              # f32 dot trap
    specs.append((20001, 20000, 20000, -20001, 0, 0, 1))              # exact orthogonal
    specs.append((20001, 20000, 20001, -20002, 0, 0, 1))              # exact dot = +1, f32 dot == 0

    # Near-collinear large vectors triggering IEEE-754 f64 sqrt cancellation (cross = +/- 1..3)
    for k in range(1, 113):
        a = 32767 - k
        specs.append((a, 1, a - 1, 1, 0, 0, 1 + (k % 17)))
        if len(specs) < 256:
            specs.append((a, a - 1, a - 1, a - 2, k % 3, (k + 1) % 3, 1 + (k % 9)))
        if len(specs) >= 256:
            break

    while len(specs) < 256:
        idx = len(specs)
        a = 16385 + (idx - 200) * 17
        specs.append((a, a - 1, a, -(a + 1), 0, 0, 1))

    require(len(specs) == 256, f"Expected 256 curated specs, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int, int, int, int]]:
    """Build deterministic 65,792-frame corpus (256 curated + 16,384 structured + 49,152 splitmix64)."""
    specs = list(_curated_specs())

    # 16,384 structured slices across all 8 flags, quadrants, near-collinear f64 traps,
    # f32 dot traps, u32/i32 overflow regimes, initial-rest vs drifting frames, and t <= 0
    for idx in range(16384):
        kind = idx & 7
        if kind == 0:
            # Near-collinear large pairs (cross = +/-1..4) triggering IEEE-754 f64 gap collapse
            a = 15000 + (idx % 17760)
            b = 1 + ((idx >> 3) % 5)
            sgn = 1 if (idx & 8) else -1
            specs.append((a, b, a - 1, b, 0, 0, 1 + (idx % 100)))
        elif kind == 1:
            # Large near-orthogonal pairs triggering IEEE-754 f32 dot false-orthogonality
            base = 16385 + ((idx >> 3) % 16000)
            delta = (idx >> 6) % 3  # 0 => exact orth, 1/2 => near orth
            specs.append((base, base - 1, base, -(base + 1) + delta, 0, 0, 1 + (idx % 50)))
        elif kind == 2:
            # Exact collinear pairs (co-directional & opposing)
            px = -200 + (idx % 401)
            py = -200 + ((idx * 7) % 401)
            k1 = 1 + ((idx >> 3) % 60)
            k2 = (1 + ((idx >> 6) % 60)) * (1 if (idx & 16) else -1)
            specs.append((px * k1, py * k1, px * k2, py * k2, 0, 0, 1 + (idx % 1000)))
        elif kind == 3:
            # Exact orthogonal pairs (-vy, vx) * scale
            vx = -300 + (idx % 601)
            vy = -300 + ((idx * 13) % 601)
            s = 1 + ((idx >> 3) % 50)
            if idx & 8:
                s = -s
            ux = 0 if (idx & 16) else (-100 + (idx % 201))
            uy = 0 if (idx & 16) else (-100 + ((idx * 3) % 201))
            specs.append((vx, vy, -vy * s, vx * s, ux, uy, 1 + (idx % 1000)))
        elif kind == 4:
            # High-magnitude i16 corner / i32+u32 overflow sweep
            vals = (-32768, -32767, -25000, -16385, 16385, 25000, 32766, 32767)
            vx = vals[idx % 8]
            vy = vals[(idx >> 3) % 8]
            wx = vals[(idx >> 6) % 8]
            wy = vals[(idx >> 9) % 8]
            ux = vals[(idx >> 11) % 8] if (idx & 16) else 0
            uy = vals[(idx >> 12) % 8] if (idx & 32) else 0
            t = 1 + (idx % 32767)
            specs.append((vx, vy, wx, wy, ux, uy, t))
        elif kind == 5:
            # Initial-rest & small-integer grid (including `initial-rest.json` neighborhood)
            vx = -16 + (idx % 33)
            vy = -16 + ((idx >> 3) % 33)
            wx = -16 + ((idx >> 6) % 33)
            wy = -16 + ((idx >> 9) % 33)
            ux = 0 if (idx & 8) else (-4 + ((idx >> 4) % 9))
            uy = 0 if (idx & 16) else (-4 + ((idx >> 7) % 9))
            specs.append((vx, vy, wx, wy, ux, uy, 1 + (idx % 20)))
        elif kind == 6:
            # Full-range large diagonal pairs with small cross
            a = 20000 + (idx % 12760)
            specs.append((a, a - 1, a - 1, a - 2, 0, 0, 1 + (idx % 30)))
        else:
            # Non-positive durations (t = 0, -1, ..., -32768)
            t = 0 if (idx & 8) else -(1 + (idx % 32768))
            specs.append((
                _u16_to_i16(idx * 257),
                _u16_to_i16(idx * 521),
                _u16_to_i16(idx * 769),
                _u16_to_i16(idx * 1031),
                _u16_to_i16(idx * 17),
                _u16_to_i16(idx * 31),
                t,
            ))

    # 49,152 deterministic splitmix64 full-range signed i16 frames
    state = 0x1687ABDC1729C001
    for _ in range(49152):
        state, w0 = _splitmix64(state)
        state, w1 = _splitmix64(state)
        vx = _u16_to_i16(w0)
        vy = _u16_to_i16(w0 >> 16)
        wx = _u16_to_i16(w0 >> 32)
        wy = _u16_to_i16(w0 >> 48)
        ux = 0 if ((w1 & 3) == 0) else _u16_to_i16(w1 >> 8)
        uy = 0 if ((w1 & 3) == 0) else _u16_to_i16(w1 >> 24)
        # 7/8 positive duration, 1/8 non-positive duration
        if (w1 & 7) != 0:
            t = 1 + ((w1 >> 40) % 32767)
        else:
            t = -((w1 >> 40) % 32769)
        specs.append((vx, vy, wx, wy, ux, uy, t))

    require(len(specs) == 65792, f"Expected 65,792 corpus specs, got {len(specs)}")
    return specs


def build_corpus() -> dict:
    """Build deterministic 65,792-frame corpus and exact integer oracle output,
    plus verify the `initial-rest.json` exhaustive 31,250-case check directly."""
    # Cross-check `contributions/newton-source/initial-rest.json` §VI exhaustive 31,250 grid
    rest_cases = 0
    for ux in range(-2, 3):
        for uy in range(-2, 3):
            for ax in range(-2, 3):
                for ay in range(-2, 3):
                    for bx in range(-2, 3):
                        for by in range(-2, 3):
                            for t in (1, 2):
                                flags, res_sq, _, _, drift_sq = exact_newton_oracle(ax, ay, bx, by, ux, uy, t)
                                require((drift_sq == 0) == (ux == 0 and uy == 0), "initial-rest grid mismatch")
                                require(bool(flags & FLAG_INITIAL_REST) == (ux == 0 and uy == 0), "rest flag mismatch")
                                if ux == 0 and uy == 0:
                                    rest_cases += 1
                                    na = ax * ax + ay * ay
                                    nb = bx * bx + by * by
                                    require((res_sq == na + nb) == bool(flags & FLAG_ORTHOGONAL), "pythagoras grid mismatch")
    require(rest_cases == 1250, f"Expected 1,250 rest cases in 31,250 grid, got {rest_cases}")

    specs = _corpus_specs()
    inp = bytearray()
    out = bytearray()
    counts = {
        "valid": 0,
        "invalid": 0,
        "orthogonal": 0,
        "acute": 0,
        "obtuse": 0,
        "collinear": 0,
        "ccw_oriented": 0,
        "initial_rest": 0,
        "strict_scalar_add_gap": 0,
    }
    for sp in specs:
        inp.extend(pack_input(*sp))
        flags, rsq, dsq, csq, gsq = exact_newton_oracle(*sp)
        out.extend(pack_output(flags, rsq, dsq, csq, gsq))
        if flags & FLAG_VALID:
            counts["valid"] += 1
            if flags & FLAG_ORTHOGONAL:
                counts["orthogonal"] += 1
            if flags & FLAG_ACUTE:
                counts["acute"] += 1
            if flags & FLAG_OBTUSE:
                counts["obtuse"] += 1
            if flags & FLAG_COLLINEAR:
                counts["collinear"] += 1
            if flags & FLAG_CCW:
                counts["ccw_oriented"] += 1
            if flags & FLAG_INITIAL_REST:
                counts["initial_rest"] += 1
            if flags & FLAG_STRICT_SCALAR_GAP:
                counts["strict_scalar_add_gap"] += 1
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
        "initial_rest_grid_cases": 31250,
        "initial_rest_grid_rest_cases": rest_cases,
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


def _i32_from_u32(u: int) -> int:
    u &= 0xFFFFFFFF
    return u - 0x100000000 if u >= 0x80000000 else u


def _expected_u32_wrapping_frame(
    vx: int, vy: int, wx: int, wy: int, ux: int, uy: int, t: int
) -> bytes:
    """Exact model of naive wrapping 32-bit C arithmetic (well-defined uint32_t wrap
    reinterpreted as signed two's-complement int32_t for dot/cross sign checks)."""
    m32 = 0xFFFFFFFF
    flags = 0
    rsq = dsq = csq = gsq = 0
    if t > 0:
        uvx, uvy, uwx, uwy = vx & m32, vy & m32, wx & m32, wy & m32
        uux, uuy, ut = ux & m32, uy & m32, t & m32
        nv = ((uvx * uvx) + (uvy * uvy)) & m32
        nw = ((uwx * uwx) + (uwy * uwy)) & m32
        dot_u = ((uvx * uwx) + (uvy * uwy)) & m32
        cr_u = ((uvx * uwy) - (uvy * uwx)) & m32
        dot_s = _i32_from_u32(dot_u)
        cr_s = _i32_from_u32(cr_u)
        rsq = (nv + nw + ((2 * dot_u) & m32)) & m32
        dsq = (nv + nw - ((2 * dot_u) & m32)) & m32
        csq = (cr_u * cr_u) & m32
        tx = (ut * uux) & m32
        ty = (ut * uuy) & m32
        gsq = ((tx * tx) + (ty * ty)) & m32
        flags = (
            FLAG_VALID
            | (FLAG_ORTHOGONAL if dot_s == 0 else 0)
            | (FLAG_ACUTE if dot_s > 0 else 0)
            | (FLAG_OBTUSE if dot_s < 0 else 0)
            | (FLAG_COLLINEAR if cr_s == 0 else 0)
            | (FLAG_CCW if cr_s > 0 else 0)
            | (FLAG_INITIAL_REST if (ux == 0 and uy == 0) else 0)
            | (FLAG_STRICT_SCALAR_GAP if (cr_s != 0 or dot_s < 0) else 0)
        )
    return pack_output(flags, rsq, dsq, csq, gsq)


def _expected_f64_frame(
    vx: int, vy: int, wx: int, wy: int, ux: int, uy: int, t: int
) -> bytes:
    """Exact model of IEEE-754 double evaluation (with -ffp-contract=off):
    uses sqrt(x*x+y*y) triangle-inequality check for STRICT_SCALAR_GAP while keeping
    exact u64 payloads to isolate pure floating-point flag misclassifications."""
    flags = 0
    rsq = dsq = csq = gsq = 0
    if t > 0:
        # Exact diagnostic u64 payloads
        rsq = (vx + wx) ** 2 + (vy + wy) ** 2
        dsq = (vx - wx) ** 2 + (vy - wy) ** 2
        cr_exact = vx * wy - vy * wx
        csq = cr_exact * cr_exact
        gsq = (t * ux) ** 2 + (t * uy) ** 2

        fvx, fvy, fwx, fwy = float(vx), float(vy), float(wx), float(wy)
        dot = fvx * fwx + fvy * fwy
        cross = fvx * fwy - fvy * fwx
        rx, ry = fvx + fwx, fvy + fwy
        mag_r = math.sqrt(rx * rx + ry * ry)
        mag_v = math.sqrt(fvx * fvx + fvy * fvy)
        mag_w = math.sqrt(fwx * fwx + fwy * fwy)
        strict_gap = mag_r < (mag_v + mag_w)

        flags = (
            FLAG_VALID
            | (FLAG_ORTHOGONAL if dot == 0.0 else 0)
            | (FLAG_ACUTE if dot > 0.0 else 0)
            | (FLAG_OBTUSE if dot < 0.0 else 0)
            | (FLAG_COLLINEAR if cross == 0.0 else 0)
            | (FLAG_CCW if cross > 0.0 else 0)
            | (FLAG_INITIAL_REST if (ux == 0 and uy == 0) else 0)
            | (FLAG_STRICT_SCALAR_GAP if strict_gap else 0)
        )
    return pack_output(flags, rsq, dsq, csq, gsq)


def _f32(x: float) -> float:
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _expected_f32_frame(
    vx: int, vy: int, wx: int, wy: int, ux: int, uy: int, t: int
) -> bytes:
    """Exact model of IEEE-754 float (f32) evaluation with -ffp-contract=off."""
    flags = 0
    rsq = dsq = csq = gsq = 0
    if t > 0:
        rsq = (vx + wx) ** 2 + (vy + wy) ** 2
        dsq = (vx - wx) ** 2 + (vy - wy) ** 2
        cr_exact = vx * wy - vy * wx
        csq = cr_exact * cr_exact
        gsq = (t * ux) ** 2 + (t * uy) ** 2

        fvx, fvy, fwx, fwy = _f32(float(vx)), _f32(float(vy)), _f32(float(wx)), _f32(float(wy))
        dot = _f32(_f32(fvx * fwx) + _f32(fvy * fwy))
        cross = _f32(_f32(fvx * fwy) - _f32(fvy * fwx))
        rx, ry = _f32(fvx + fwx), _f32(fvy + fwy)
        mag_r = _f32(math.sqrt(_f32(_f32(rx * rx) + _f32(ry * ry))))
        mag_v = _f32(math.sqrt(_f32(_f32(fvx * fvx) + _f32(fvy * fvy))))
        mag_w = _f32(math.sqrt(_f32(_f32(fwx * fwx) + _f32(fwy * fwy))))
        strict_gap = mag_r < _f32(mag_v + mag_w)

        flags = (
            FLAG_VALID
            | (FLAG_ORTHOGONAL if dot == 0.0 else 0)
            | (FLAG_ACUTE if dot > 0.0 else 0)
            | (FLAG_OBTUSE if dot < 0.0 else 0)
            | (FLAG_COLLINEAR if cross == 0.0 else 0)
            | (FLAG_CCW if cross > 0.0 else 0)
            | (FLAG_INITIAL_REST if (ux == 0 and uy == 0) else 0)
            | (FLAG_STRICT_SCALAR_GAP if strict_gap else 0)
        )
    return pack_output(flags, rsq, dsq, csq, gsq)


NAMED_WITNESSES: list[tuple[str, tuple[int, int, int, int, int, int, int]]] = [
    ("principia_3_4_5_orthogonal", (3, 0, 0, 4, 0, 0, 1)),
    ("latin_editions_oblique_29_ne_17", (3, 0, 2, 2, 0, 0, 1)),
    ("opposing_cancellation_3_neg3", (3, 0, -3, 0, 0, 0, 1)),
    ("codirectional_sharp_triangle", (3, 4, 6, 8, 0, 0, 1)),
    ("initial_rest_counterexample_u10", (2, 0, 0, 4, 1, 0, 1)),
    ("clockwise_obtuse_abdc", (4, 0, -1, -3, 0, 0, 2)),
    ("i32_overflow_boundary_neg32768", (-32768, -32768, 0, 0, 0, 0, 1)),
    ("u32_wrap_zero_double_min", (-32768, -32768, -32768, -32768, 0, 0, 1)),
    ("max_cross_sq_and_drift_u64", (-32768, 32767, -32768, -32768, -32768, -32768, 32767)),
    ("f64_near_collinear_cancellation", (32767, 1, 32766, 1, 0, 0, 1)),
    ("f64_near_collinear_large_diag", (32767, 32766, 32766, 32765, 0, 0, 1)),
    ("f32_dot_false_orthogonality", (16385, 16384, 16385, -16386, 0, 0, 1)),
    ("zero_duration_rejected", (3, 0, 0, 4, 0, 0, 0)),
    ("negative_duration_rejected", (3, 0, 0, 4, 0, 0, -5)),
]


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
        exp = exact_newton_oracle(*sp)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "res_norm_sq": got[1],
            "diff_norm_sq": got[2],
            "cross_sq": got[3],
            "drift_gap_sq": got[4],
        }

    # Mechanical verification of exact witness properties & claimed u32/f32/f64 failures
    require(records["principia_3_4_5_orthogonal"]["flags_hex"] == "0xe3"
            and records["principia_3_4_5_orthogonal"]["res_norm_sq"] == 25,
            "principia_3_4_5_orthogonal mismatch")
    require(records["latin_editions_oblique_29_ne_17"]["flags_hex"] == "0xe5"
            and records["latin_editions_oblique_29_ne_17"]["res_norm_sq"] == 29,
            "latin_editions_oblique_29_ne_17 mismatch")
    require(records["opposing_cancellation_3_neg3"]["flags_hex"] == "0xd9"
            and records["opposing_cancellation_3_neg3"]["res_norm_sq"] == 0,
            "opposing_cancellation_3_neg3 mismatch")
    require(records["codirectional_sharp_triangle"]["flags_hex"] == "0x55",
            "codirectional_sharp_triangle must clear STRICT_SCALAR_GAP")
    require(records["initial_rest_counterexample_u10"]["flags_hex"] == "0xa3"
            and records["initial_rest_counterexample_u10"]["drift_gap_sq"] == 1,
            "initial_rest_counterexample_u10 mismatch")
    require(records["clockwise_obtuse_abdc"]["flags_hex"] == "0xc9"
            and records["clockwise_obtuse_abdc"]["cross_sq"] == 144,
            "clockwise_obtuse_abdc mismatch")
    require(records["i32_overflow_boundary_neg32768"]["res_norm_sq"] == 2147483648,
            "i32::MAX+1 boundary mismatch")
    require(records["u32_wrap_zero_double_min"]["res_norm_sq"] == 8589934592,
            "2^33 u32 wrap boundary mismatch")
    # Mechanically assert u32 wraps res_norm_sq -> 0 and flips ACUTE -> OBTUSE on double min
    u32_dmin = unpack_output(_expected_u32_wrapping_frame(-32768, -32768, -32768, -32768, 0, 0, 1))
    require(u32_dmin[1] == 0 and (u32_dmin[0] & FLAG_OBTUSE) != 0 and (u32_dmin[0] & FLAG_ACUTE) == 0,
            "u32 double-min wrap failure check failed")
    require(records["max_cross_sq_and_drift_u64"]["cross_sq"] == 4611545282012774400
            and records["max_cross_sq_and_drift_u64"]["drift_gap_sq"] == 2305702273872822272,
            "max_cross_sq_and_drift_u64 mismatch")
    # Mechanically assert IEEE-754 f64 fails STRICT_SCALAR_GAP on BOTH near-collinear witnesses
    require((int(records["f64_near_collinear_cancellation"]["flags_hex"], 16) & FLAG_STRICT_SCALAR_GAP) != 0,
            "f64_near_collinear_cancellation must set STRICT_SCALAR_GAP")
    f64_nc1 = unpack_output(_expected_f64_frame(32767, 1, 32766, 1, 0, 0, 1))
    require((f64_nc1[0] & FLAG_STRICT_SCALAR_GAP) == 0,
            "IEEE-754 f64 must fail STRICT_SCALAR_GAP on (32767, 1, 32766, 1)")
    require((int(records["f64_near_collinear_large_diag"]["flags_hex"], 16) & FLAG_STRICT_SCALAR_GAP) != 0,
            "f64_near_collinear_large_diag must set STRICT_SCALAR_GAP")
    f64_nc2 = unpack_output(_expected_f64_frame(32767, 32766, 32766, 32765, 0, 0, 1))
    require((f64_nc2[0] & FLAG_STRICT_SCALAR_GAP) == 0,
            "IEEE-754 f64 must fail STRICT_SCALAR_GAP on (32767, 32766, 32766, 32765)")
    # Mechanically assert IEEE-754 f32 falsely marks (16385, 16384)+(16385, -16386) as ORTHOGONAL
    require((int(records["f32_dot_false_orthogonality"]["flags_hex"], 16) & FLAG_ACUTE) != 0
            and (int(records["f32_dot_false_orthogonality"]["flags_hex"], 16) & FLAG_ORTHOGONAL) == 0,
            "f32_dot_false_orthogonality exact must be ACUTE, not ORTHOGONAL")
    f32_orth = unpack_output(_expected_f32_frame(16385, 16384, 16385, -16386, 0, 0, 1))
    require((f32_orth[0] & FLAG_ORTHOGONAL) != 0 and (f32_orth[0] & FLAG_ACUTE) == 0,
            "IEEE-754 f32 must falsely classify (16385, 16384)+(16385, -16386) as ORTHOGONAL")
    require(records["zero_duration_rejected"]["flags_hex"] == "0x00", "zero_duration_rejected")
    require(records["negative_duration_rejected"]["flags_hex"] == "0x00", "negative_duration_rejected")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `newton_io` ELF."""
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
    require(out_c == corpus["out"], "Full 65,792-frame corpus output mismatch against exact oracle")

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
        b"newton_io_v1:"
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
        "initial_rest_grid_cases": corpus["initial_rest_grid_cases"],
        "initial_rest_grid_rest_cases": corpus["initial_rest_grid_rest_cases"],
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

C_EXACT_I64_SOURCE = r"""
#include <stdint.h>
#include <unistd.h>

static inline int16_t i16le(const uint8_t *p) {
    uint16_t u = (uint16_t)p[0] | ((uint16_t)p[1] << 8);
    return (int16_t)u;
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
            int64_t vx = i16le(ip + 0);
            int64_t vy = i16le(ip + 2);
            int64_t wx = i16le(ip + 4);
            int64_t wy = i16le(ip + 6);
            int64_t ux = i16le(ip + 8);
            int64_t uy = i16le(ip + 10);
            int64_t t  = i16le(ip + 12);
            uint8_t flags = 0;
            uint64_t rsq = 0, dsq = 0, csq = 0, gsq = 0;
            if (t > 0) {
                int64_t nv = vx * vx + vy * vy;
                int64_t nw = wx * wx + wy * wy;
                int64_t dot = vx * wx + vy * wy;
                int64_t cr = vx * wy - vy * wx;
                int64_t tx = t * ux;
                int64_t ty = t * uy;
                rsq = (uint64_t)(nv + nw + 2 * dot);
                dsq = (uint64_t)(nv + nw - 2 * dot);
                csq = (uint64_t)(cr * cr);
                gsq = (uint64_t)(tx * tx + ty * ty);
                flags = 1u;
                if (dot == 0) flags |= 2u;
                if (dot > 0) flags |= 4u;
                if (dot < 0) flags |= 8u;
                if (cr == 0) flags |= 16u;
                if (cr > 0) flags |= 32u;
                if (ux == 0 && uy == 0) flags |= 64u;
                if (cr != 0 || dot < 0) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, rsq);
            put_u64le(op + 9, dsq);
            put_u64le(op + 17, csq);
            put_u64le(op + 25, gsq);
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

static inline int16_t i16le(const uint8_t *p) {
    uint16_t u = (uint16_t)p[0] | ((uint16_t)p[1] << 8);
    return (int16_t)u;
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
            int16_t vx = i16le(ip + 0);
            int16_t vy = i16le(ip + 2);
            int16_t wx = i16le(ip + 4);
            int16_t wy = i16le(ip + 6);
            int16_t ux = i16le(ip + 8);
            int16_t uy = i16le(ip + 10);
            int16_t t  = i16le(ip + 12);
            uint8_t flags = 0;
            uint32_t rsq = 0, dsq = 0, csq = 0, gsq = 0;
            if (t > 0) {
                uint32_t uvx = (uint32_t)(int32_t)vx;
                uint32_t uvy = (uint32_t)(int32_t)vy;
                uint32_t uwx = (uint32_t)(int32_t)wx;
                uint32_t uwy = (uint32_t)(int32_t)wy;
                uint32_t uux = (uint32_t)(int32_t)ux;
                uint32_t uuy = (uint32_t)(int32_t)uy;
                uint32_t ut  = (uint32_t)(int32_t)t;
                uint32_t nv = uvx * uvx + uvy * uvy;
                uint32_t nw = uwx * uwx + uwy * uwy;
                uint32_t dot_u = uvx * uwx + uvy * uwy;
                uint32_t cr_u  = uvx * uwy - uvy * uwx;
                int32_t dot_s = (int32_t)dot_u;
                int32_t cr_s  = (int32_t)cr_u;
                rsq = nv + nw + 2u * dot_u;
                dsq = nv + nw - 2u * dot_u;
                csq = cr_u * cr_u;
                uint32_t tx = ut * uux;
                uint32_t ty = ut * uuy;
                gsq = tx * tx + ty * ty;
                flags = 1u;
                if (dot_s == 0) flags |= 2u;
                if (dot_s > 0) flags |= 4u;
                if (dot_s < 0) flags |= 8u;
                if (cr_s == 0) flags |= 16u;
                if (cr_s > 0) flags |= 32u;
                if (ux == 0 && uy == 0) flags |= 64u;
                if (cr_s != 0 || dot_s < 0) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, (uint64_t)rsq);
            put_u64le(op + 9, (uint64_t)dsq);
            put_u64le(op + 17, (uint64_t)csq);
            put_u64le(op + 25, (uint64_t)gsq);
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

static inline int16_t i16le(const uint8_t *p) {
    uint16_t u = (uint16_t)p[0] | ((uint16_t)p[1] << 8);
    return (int16_t)u;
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
            int64_t vx = i16le(ip + 0);
            int64_t vy = i16le(ip + 2);
            int64_t wx = i16le(ip + 4);
            int64_t wy = i16le(ip + 6);
            int64_t ux = i16le(ip + 8);
            int64_t uy = i16le(ip + 10);
            int64_t t  = i16le(ip + 12);
            uint8_t flags = 0;
            uint64_t rsq = 0, dsq = 0, csq = 0, gsq = 0;
            if (t > 0) {
                int64_t nv = vx * vx + vy * vy;
                int64_t nw = wx * wx + wy * wy;
                int64_t dot_e = vx * wx + vy * wy;
                int64_t cr_e = vx * wy - vy * wx;
                int64_t tx = t * ux;
                int64_t ty = t * uy;
                rsq = (uint64_t)(nv + nw + 2 * dot_e);
                dsq = (uint64_t)(nv + nw - 2 * dot_e);
                csq = (uint64_t)(cr_e * cr_e);
                gsq = (uint64_t)(tx * tx + ty * ty);

                FTYPE fvx = (FTYPE)vx, fvy = (FTYPE)vy;
                FTYPE fwx = (FTYPE)wx, fwy = (FTYPE)wy;
                FTYPE dot = fvx * fwx + fvy * fwy;
                FTYPE cr = fvx * fwy - fvy * fwx;
                FTYPE rx = fvx + fwx, ry = fvy + fwy;
                FTYPE mag_r = FSQRT(rx * rx + ry * ry);
                FTYPE mag_v = FSQRT(fvx * fvx + fvy * fvy);
                FTYPE mag_w = FSQRT(fwx * fwx + fwy * fwy);

                flags = 1u;
                if (dot == (FTYPE)0.0) flags |= 2u;
                if (dot > (FTYPE)0.0) flags |= 4u;
                if (dot < (FTYPE)0.0) flags |= 8u;
                if (cr == (FTYPE)0.0) flags |= 16u;
                if (cr > (FTYPE)0.0) flags |= 32u;
                if (ux == 0 && uy == 0) flags |= 64u;
                if (mag_r < (mag_v + mag_w)) flags |= 128u;
            }
            op[0] = flags;
            put_u64le(op + 1, rsq);
            put_u64le(op + 9, dsq);
            put_u64le(op + 17, csq);
            put_u64le(op + 25, gsq);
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
import replay_newton_io as rn
specs = rn._corpus_specs()
def run_one():
    if {mode!r} == "f64":
        return b"".join(rn._expected_f64_frame(*sp) for sp in specs)
    return b"".join(rn.pack_output(*rn.exact_newton_oracle(*sp)) for sp in specs)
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
    """Benchmark scalar ELF, O3 whole-program ELF, C gcc -O2/-O3 exact i64, naive u32/i32 wrap,
    IEEE-754 f32/f64, and Python f64/exact-int for BOTH Throughput AND Peak RSS memory."""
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
            ("c_o2_i64", C_EXACT_I64_SOURCE, ["-O2"], []),
            ("c_o3_i64", C_EXACT_I64_SOURCE, ["-O3"], []),
            ("c_o2_u32", C_WRAPPING_U32_SOURCE, ["-O2"], []),
            ("c_o2_f32", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=float", "-DFSQRT=sqrtf"], ["-lm"]),
            ("c_o2_f64", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=double", "-DFSQRT=sqrt"], ["-lm"]),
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
                "dot, cross, and sqrt(|v+w|^2) < sqrt(|v|^2) + sqrt(|w|^2) directly in "
                "floating point; exact u64 diagnostic fields emitted to isolate pure FP "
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
            ("c_o2_i64_exact_stream", "c_o2_i64", big_out, 0, 0),
            ("c_o3_i64_exact_stream", "c_o3_i64", big_out, 0, 0),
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
        py_exact = _measure_python_rss_and_speed(harness_bin, tmp, "exact", trials=5)
        py_exact["mismatched_frames_in_single_corpus"] = 0
        result["python_f64_in_process"] = py_f64
        result["python_exact_int_in_process"] = py_exact
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Compiled newton_io ELF (o3=False)")
    parser.add_argument("--o3", type=Path, help="Optional compiled newton_io.o3 ELF (o3=True, whole_program=True)")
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
