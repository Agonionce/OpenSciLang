"""Exhaustive 4D grid, Galileo odd-number/t^2 & u32-overflow sweep, odd-chunk pipe replay, and benchmark for Stage 3D galileo_io ELF.

Every frame is checked independently against Python `fractions.Fraction` kinematics
s(t) = v0 * t + (1/2) * a * t^2 (without using (2k + 1) in the oracle). All checks use
explicit runtime validation (no bare `assert`) so behavior is identical under `python3 -O`.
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


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises AVX2 in /proc/cpuinfo (required by Rattle ELFs)."""
    try:
        cpuinfo = Path("/proc/cpuinfo").read_text("utf-8", errors="replace")
    except OSError:
        return False
    for line in cpuinfo.splitlines():
        if line.startswith("flags") and ":" in line:
            if "avx2" in line.split(":", 1)[1].split():
                return True
    return False


def _require_x86_64_avx2():
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(has_avx2(), "Rattle-compiled x86-64 ELF requires a CPU with AVX2 support")


def exact_galileo_fraction(v0: int, a: int, dt: int, k: int) -> tuple[int, int]:
    """Independent exact rational oracle for Galileo kinematics [v0, a, dt, k] -> (status, 2*ds_k).

    Computes s(t) = v0*t + (1/2)*a*t^2 directly in Q without embedding (2*k + 1).
      status 1: v0 == 0 and s(dt) - s(0) > 0 in Q (Galileo's odd-number law holds non-degenerately)
      status 2: v0 > 0 and s(dt) - s(0) > 0 in Q (rest premise fails for k > 0)
      status 0: s(dt) - s(0) <= 0 in Q (degenerate dt == 0 or v0 == a == 0)
    """
    half = Fraction(1, 2)
    t0 = k * dt
    t1 = (k + 1) * dt
    s0 = Fraction(v0 * t0) + half * Fraction(a * t0 * t0)
    s1 = Fraction(v0 * t1) + half * Fraction(a * t1 * t1)
    step0 = Fraction(v0 * dt) + half * Fraction(a * dt * dt)
    ds = s1 - s0
    doubled_q = 2 * ds
    require(doubled_q.denominator == 1 and doubled_q.numerator >= 0, "Expected non-negative integer 2*ds")
    doubled = doubled_q.numerator
    require(doubled <= 8473212675, f"Doubled step exceeded u40 bound: {doubled}")
    if step0 <= 0:
        require(doubled == 0, f"Expected 0 doubled step on degenerate frame {(v0, a, dt, k)}")
        return (0, 0)
    return (1 if v0 == 0 else 2, doubled)


def pack_output(status: int, doubled: int) -> bytes:
    return bytes((
        status,
        doubled & 0xFF,
        (doubled >> 8) & 0xFF,
        (doubled >> 16) & 0xFF,
        (doubled >> 24) & 0xFF,
        (doubled >> 32) & 0xFF,
    ))


def unpack_output(chunk: bytes) -> tuple[int, int]:
    require(len(chunk) == 6, "Expected 6-byte output frame")
    status = chunk[0]
    val = chunk[1] | (chunk[2] << 8) | (chunk[3] << 16) | (chunk[4] << 24) | (chunk[5] << 32)
    return (status, val)


def _extra_stress_frames() -> list[tuple[int, int, int, int]]:
    """Curated 256-frame Galileo physics, u32-overflow (>2^32), and degenerate stress corpus."""
    frames: list[tuple[int, int, int, int]] = []
    # 1. Exact u32::MAX (4,294,967,295) crossing & extreme u64 (>2^32) frames (128 frames):
    #    For (0, 255, 255, k), 2*ds = (2k+1)*16,581,375 crosses 2^32 between k=129 and k=130.
    for k in range(128, 256):
        frames.append((0, 255, 255, k))
    # 2. Moving-start u32::MAX crossing & max u40 frames (64 frames):
    for k in range(192, 256):
        frames.append((255, 255, 255, k))
    # 3. Canonical Galileo rest vs non-zero v0 trajectories (32 frames):
    for k in range(16):
        frames.append((0, 10, 1, k))
    for k in range(16):
        frames.append((7, 10, 1, k))
    # 4. High-dt / high-a / constant-velocity / degenerate edge frames (32 frames):
    edges = [
        (0, 0, 0, 0), (0, 0, 255, 255), (255, 0, 0, 255), (0, 255, 0, 255),
        (255, 255, 0, 255), (1, 0, 1, 0), (1, 0, 255, 255), (255, 0, 255, 255),
        (0, 1, 255, 255), (0, 255, 1, 255), (0, 255, 255, 0), (0, 255, 255, 1),
        (1, 255, 255, 129), (1, 255, 255, 130), (1, 255, 255, 255), (255, 255, 255, 0),
        (0, 200, 200, 255), (0, 200, 255, 200), (0, 255, 200, 200), (100, 200, 200, 255),
        (0, 128, 255, 255), (0, 129, 255, 255), (0, 255, 181, 255), (0, 255, 182, 255),
        (17, 0, 19, 255), (0, 17, 19, 255), (17, 19, 23, 255), (0, 254, 254, 254),
        (254, 254, 254, 254), (0, 255, 255, 127), (255, 1, 255, 255), (128, 128, 128, 128),
    ]
    frames.extend(edges)
    require(len(frames) == 256, f"Expected 256 stress frames, got {len(frames)}")
    return frames


def build_corpus() -> dict:
    """Build 65,792-frame corpus: exhaustive [0..15]^4 (65,536) + 256 curated stress/u32-overflow frames."""
    inp = bytearray()
    out = bytearray()
    rest_odd = 0
    moving_v0 = 0
    degenerate = 0
    gt_u32 = 0

    def push(v0: int, a: int, dt: int, k: int):
        nonlocal rest_odd, moving_v0, degenerate, gt_u32
        inp.extend((v0, a, dt, k))
        st, val = exact_galileo_fraction(v0, a, dt, k)
        if st == 1:
            rest_odd += 1
        elif st == 2:
            moving_v0 += 1
        else:
            degenerate += 1
        if val > 0xFFFFFFFF:
            gt_u32 += 1
        out.extend(pack_output(st, val))

    for v0 in range(16):
        for a in range(16):
            for dt in range(16):
                for k in range(16):
                    push(v0, a, dt, k)

    for v0, a, dt, k in _extra_stress_frames():
        push(v0, a, dt, k)

    frames = len(inp) // 4
    require(frames == 65792, f"Expected 65,792 corpus frames, got {frames}")
    require(len(out) == 6 * frames, "Output byte count mismatch")
    require(rest_odd + moving_v0 + degenerate == frames, "Status partition mismatch")
    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": frames,
        "rest_odd_law": rest_odd,
        "moving_nonzero_v0": moving_v0,
        "degenerate": degenerate,
        "exceeds_u32_frames": gt_u32,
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
    """Feed bytes over a real OS pipe in irregular chunk sizes exercising all remainders 0..3."""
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
    # Chunk sizes exercise every carry remainder 0..3, frames==0 accumulation, and >4096/6144 wrap.
    pattern = (1, 2, 3, 5, 7, 11, 17, 4095, 1, 4097, 253)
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


def _kinematics_sweep_replay(exe: Path) -> dict:
    """Verify Galileo's 1:3:5:... odd-number law, cumulative t^2 sum, v0>0 deficit, and u32 overflow crossing."""
    # 1. 256-step rest free-fall trajectory (v0=0, a=10, dt=1, k=0..255)
    rest_in = bytearray()
    for k in range(256):
        rest_in.extend((0, 10, 1, k))
    res_rest = _run_elf(exe, bytes(rest_in))
    require(res_rest.returncode == 0 and res_rest.stderr == b"", "Rest trajectory sweep failed")
    require(len(res_rest.stdout) == 6 * 256, "Rest trajectory output length mismatch")
    first_step = None
    cum_doubled = 0
    for k in range(256):
        st, val = unpack_output(res_rest.stdout[6 * k : 6 * (k + 1)])
        require(st == 1, f"Expected status 1 on rest step k={k}, got {st}")
        if k == 0:
            first_step = val
            require(first_step == 10, f"Expected first doubled step 10, got {first_step}")
        require(val == (2 * k + 1) * first_step, f"Odd-number law violated at k={k}")
        cum_doubled += val
        require(cum_doubled == 10 * (k + 1) * (k + 1), f"t^2 cumulative law violated at k={k}")
    require(cum_doubled == 655360, f"Expected cumulative 2*s(256) = 655360, got {cum_doubled}")

    # 2. 256-step non-zero v0 trajectory (v0=7, a=10, dt=1, k=0..255)
    mov_in = bytearray()
    for k in range(256):
        mov_in.extend((7, 10, 1, k))
    res_mov = _run_elf(exe, bytes(mov_in))
    require(res_mov.returncode == 0 and res_mov.stderr == b"", "Moving-start trajectory sweep failed")
    require(len(res_mov.stdout) == 6 * 256, "Moving-start trajectory output length mismatch")
    mov_first = None
    strict_failures = 0
    for k in range(256):
        st, val = unpack_output(res_mov.stdout[6 * k : 6 * (k + 1)])
        require(st == 2, f"Expected status 2 on moving step k={k}, got {st}")
        if k == 0:
            mov_first = val
            require(mov_first == 24, f"Expected moving first doubled step 24, got {mov_first}")
        deficit = (2 * k + 1) * mov_first - val
        require(deficit == 4 * k * 7 * 1, f"Exact v0>0 gap identity failed at k={k}")
        if k > 0:
            require(deficit > 0, f"Expected strict odd-law failure for k={k}")
            strict_failures += 1
    require(strict_failures == 255, f"Expected 255 strict v0>0 failures, got {strict_failures}")

    # 3. Exact u32::MAX (4,294,967,295) boundary crossing and u40 maxima
    ovf_frames = [
        (0, 255, 255, 129, 1, 4294576125),
        (0, 255, 255, 130, 1, 4327738875),
        (0, 255, 255, 255, 1, 8473082625),
        (255, 255, 255, 255, 2, 8473212675),
    ]
    ovf_in = b"".join(bytes(f[:4]) for f in ovf_frames)
    res_ovf = _run_elf(exe, ovf_in)
    require(res_ovf.returncode == 0 and res_ovf.stderr == b"", "u32 overflow witness check failed")
    require(len(res_ovf.stdout) == 6 * len(ovf_frames), "u32 overflow witness output length mismatch")
    for idx, (_, _, _, _, exp_st, exp_val) in enumerate(ovf_frames):
        st, val = unpack_output(res_ovf.stdout[6 * idx : 6 * (idx + 1)])
        require((st, val) == (exp_st, exp_val), f"Overflow witness {idx} mismatch: {(st, val)}")

    trace = sha256(res_rest.stdout + res_mov.stdout + res_ovf.stdout).hexdigest()
    return {
        "rest_steps_verified": 256,
        "rest_cumulative_doubled_256": cum_doubled,
        "moving_v0_strict_odd_failures": strict_failures,
        "u32_crossing_k129_lt_2p32": 4294576125,
        "u32_crossing_k130_gt_2p32": 4327738875,
        "max_rest_odd_doubled": 8473082625,
        "max_moving_trap_doubled": 8473212675,
        "trace_sha256": trace,
    }


def check(exe: Path, expected_elf_sha256: str | None = None) -> dict:
    """Replay exhaustive 4D Galileo corpus, odd-chunk pipe, kinematics sweep, and truncation/error cases."""
    _require_x86_64_avx2()
    require(exe.is_file() and not exe.is_symlink(), f"Refusing missing or symlink executable: {exe}")
    elf_hash = sha256(exe.read_bytes()).hexdigest()
    if expected_elf_sha256 is not None:
        require(elf_hash == expected_elf_sha256, f"ELF SHA-256 mismatch: {elf_hash}")

    trace = sha256()
    trace.update(b"galileo_io_stage3d_v1\x00")

    # 1. Exhaustive [0..15]^4 + 256 stress/u32-overflow frames (65,792 total).
    corpus = build_corpus()
    res = _run_elf(exe, corpus["inp"])
    require(res.returncode == 0 and res.stderr == b"", f"Corpus replay failed: rc={res.returncode}")
    require(res.stdout == corpus["out"], "Corpus output mismatch against exact Fraction oracle")
    trace.update(b"corpus65792\x00" + sha256(res.stdout).digest())

    # 2. 10,000-frame real OS pipe test with irregular chunk sizes spanning multiple 4096/6144 buffers.
    odd_frames = 10000
    odd_in = corpus["inp"][: 4 * odd_frames]
    odd_out = corpus["out"][: 6 * odd_frames]
    _run_odd_chunk_pipe(exe, odd_in, odd_out)
    trace.update(b"oddpipe10000\x00" + sha256(odd_out).digest())

    # 3. Galileo odd-numbers / t^2 cumulative sum / v0>0 gap / u32-overflow sweep.
    sweep = _kinematics_sweep_replay(exe)
    trace.update(b"kinematics_sweep\x00" + bytes.fromhex(sweep["trace_sha256"]))

    # 4. Edge & truncation suite: empty stream, flagship frames, and all 1..3 dangling byte lengths.
    valid_frame = bytes((0, 10, 1, 3))
    valid_out = pack_output(*exact_galileo_fraction(0, 10, 1, 3))  # status 1, 70
    ovf_frame = bytes((0, 255, 255, 255))
    ovf_out = pack_output(*exact_galileo_fraction(0, 255, 255, 255))  # status 1, 8473082625
    deg_frame = bytes((0, 255, 0, 255))
    deg_out = pack_output(*exact_galileo_fraction(0, 255, 0, 255))  # status 0, 0
    edge_cases = [
        ("empty", b"", b"", 0),
        ("single_rest", valid_frame, valid_out, 0),
        ("single_u64_max", ovf_frame, ovf_out, 0),
        ("single_degenerate", deg_frame, deg_out, 0),
        ("two_mixed", valid_frame + ovf_frame, valid_out + ovf_out, 0),
    ]
    for rem_len in range(1, 4):
        tail = bytes(range(1, rem_len + 1))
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
        "corpus_rest_odd_law": corpus["rest_odd_law"],
        "corpus_moving_nonzero_v0": corpus["moving_nonzero_v0"],
        "corpus_degenerate": corpus["degenerate"],
        "corpus_exceeds_u32_frames": corpus["exceeds_u32_frames"],
        "corpus_input_sha256": corpus["inp_sha256"],
        "corpus_output_sha256": corpus["out_sha256"],
        "odd_pipe_frames": odd_frames,
        "kinematics_sweep": sweep,
        "edge_and_truncation_cases": len(edge_cases),
        "write_error_cases": write_errors,
        "transcript_sha256": trace.hexdigest(),
    }


C_REF_U64_SOURCE = r"""
#include <stdint.h>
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

int main(void) {
    uint8_t in_buf[4096];
    uint8_t out_buf[6144];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 4;
        size_t consumed = 4 * frames;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; i++) {
            uint64_t v0 = in_buf[4 * i];
            uint64_t a = in_buf[4 * i + 1];
            uint64_t dt = in_buf[4 * i + 2];
            uint64_t k = in_buf[4 * i + 3];
            uint8_t st;
            uint64_t val;
            if (dt == 0 || (v0 == 0 && a == 0)) {
                st = 0;
                val = 0;
            } else if (v0 == 0) {
                st = 1;
                val = (2 * k + 1) * (a * (dt * dt));
            } else {
                st = 2;
                uint64_t vs = v0 + a * (k * dt);
                uint64_t ve = vs + a * dt;
                val = (vs + ve) * dt;
            }
            out_buf[6 * i] = st;
            out_buf[6 * i + 1] = (uint8_t)(val & 0xFFu);
            out_buf[6 * i + 2] = (uint8_t)((val >> 8) & 0xFFu);
            out_buf[6 * i + 3] = (uint8_t)((val >> 16) & 0xFFu);
            out_buf[6 * i + 4] = (uint8_t)((val >> 24) & 0xFFu);
            out_buf[6 * i + 5] = (uint8_t)((val >> 32) & 0xFFu);
        }
        if (frames > 0 && write_all(out_buf, 6 * frames) != 0) return 2;
        for (size_t i = 0; i < rem; i++) in_buf[i] = in_buf[consumed + i];
        carry = rem;
    }
}
"""

C_REF_U32_SOURCE = r"""
#include <stdint.h>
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

int main(void) {
    uint8_t in_buf[4096];
    uint8_t out_buf[6144];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 4;
        size_t consumed = 4 * frames;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; i++) {
            uint32_t v0 = in_buf[4 * i];
            uint32_t a = in_buf[4 * i + 1];
            uint32_t dt = in_buf[4 * i + 2];
            uint32_t k = in_buf[4 * i + 3];
            uint8_t st;
            uint32_t val;
            if (dt == 0 || (v0 == 0 && a == 0)) {
                st = 0;
                val = 0;
            } else if (v0 == 0) {
                st = 1;
                val = (2u * k + 1u) * (a * (dt * dt));
            } else {
                st = 2;
                uint32_t vs = v0 + a * (k * dt);
                uint32_t ve = vs + a * dt;
                val = (vs + ve) * dt;
            }
            out_buf[6 * i] = st;
            out_buf[6 * i + 1] = (uint8_t)(val & 0xFFu);
            out_buf[6 * i + 2] = (uint8_t)((val >> 8) & 0xFFu);
            out_buf[6 * i + 3] = (uint8_t)((val >> 16) & 0xFFu);
            out_buf[6 * i + 4] = (uint8_t)((val >> 24) & 0xFFu);
            out_buf[6 * i + 5] = 0u;
        }
        if (frames > 0 && write_all(out_buf, 6 * frames) != 0) return 2;
        for (size_t i = 0; i < rem; i++) in_buf[i] = in_buf[consumed + i];
        carry = rem;
    }
}
"""


def _count_frame_mismatches(actual: bytes, expected: bytes) -> int:
    if actual == expected:
        return 0
    mismatches = 0
    for pos in range(0, len(expected), 6):
        if actual[pos : pos + 6] != expected[pos : pos + 6]:
            mismatches += 1
    return mismatches


def _expected_u32_wrapped(expected: bytes) -> bytes:
    """Build exact expected output of wrapping 32-bit C stream (status + low 4 bytes + b4=0)."""
    out = bytearray(expected)
    for pos in range(5, len(out), 6):
        out[pos] = 0
    return bytes(out)


def _time_stream_binary(
    exe: Path,
    payload: bytes,
    exact_expected: bytes,
    trials: int,
    trial_expected: bytes | None = None,
) -> tuple[dict, int]:
    """Run 1 warmup + N timed end-to-end streaming invocations (process spawn + full pipe I/O)."""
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
        # Validate exact full stdout and empty stderr on every timed trial outside the timer.
        require(r.returncode == 0 and r.stderr == b"" and r.stdout == want,
                f"Benchmark trial {trial_idx} output mismatch for {exe}")
        samples.append(dt)
    frames = len(payload) // 4
    med = statistics.median(samples)
    return (
        {
            "trials": trials,
            "frames_per_trial": frames,
            "median_ms": round(med * 1000.0, 3),
            "min_ms": round(min(samples) * 1000.0, 3),
            "max_ms": round(max(samples) * 1000.0, 3),
            "median_ns_per_frame": round((med / frames) * 1e9, 2),
            "median_million_frames_per_sec": round((frames / med) / 1e6, 2),
        },
        mismatches,
    )


def benchmark(exe: Path, expected_elf_sha256: str | None = None, repeats: int = 10, trials: int = 5) -> dict:
    """Measure end-to-end streaming throughput against C -O2 (u64 & wrapping u32) and Python float/Fraction."""
    _require_x86_64_avx2()
    require(exe.is_file() and not exe.is_symlink(), f"Missing executable: {exe}")
    elf_hash = sha256(exe.read_bytes()).hexdigest()
    if expected_elf_sha256 is not None:
        require(elf_hash == expected_elf_sha256, "ELF SHA-256 mismatch before benchmark")

    corpus = build_corpus()
    payload = corpus["inp"] * repeats
    expected = corpus["out"] * repeats
    expected_u32 = _expected_u32_wrapped(expected)
    frames_one = corpus["frames"]

    rattle_stats, rattle_mis = _time_stream_binary(exe, payload, expected, trials)
    require(rattle_mis == 0, f"Verified Rattle ELF had {rattle_mis} mismatches!")

    out: dict = {
        "elf_sha256": elf_hash,
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "methodology": (
            "Streaming binary measurements (verified Rattle ELF and optional C -O2 references) "
            "include process startup and full stdin/stdout pipe I/O over identical 4096-byte input / "
            "6144-byte output framing (repeats * 65,792 frames per trial, 1 warmup + N timed trials, "
            "env={}, exact full stdout & empty stderr validated after every trial outside the timer). "
            "Python float (1 warmup + 5 timed trials) and exact Fraction (1 warmup + 3 timed trials) "
            "time pure in-process evaluation over pre-unpacked 65,792 frames with no IPC."
        ),
        "verified_rattle_elf": rattle_stats,
    }

    cc = shutil.which("gcc") or shutil.which("cc")
    if cc is not None:
        with TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            c_u64_src = tdir / "ref_u64.c"
            c_u64_bin = tdir / "ref_u64"
            c_u64_src.write_text(C_REF_U64_SOURCE, encoding="utf-8")
            subprocess.run([cc, "-O2", str(c_u64_src), "-o", str(c_u64_bin)], check=True)
            c_u64_stats, c_u64_mis = _time_stream_binary(c_u64_bin, payload, expected, trials)
            require(c_u64_mis == 0, f"C u64 reference had {c_u64_mis} mismatches")
            out["c_o2_u64_stream"] = c_u64_stats

            c_u32_src = tdir / "ref_u32.c"
            c_u32_bin = tdir / "ref_u32"
            c_u32_src.write_text(C_REF_U32_SOURCE, encoding="utf-8")
            subprocess.run([cc, "-O2", str(c_u32_src), "-o", str(c_u32_bin)], check=True)
            c_u32_stats, c_u32_mis = _time_stream_binary(
                c_u32_bin, payload, expected, trials, trial_expected=expected_u32
            )
            require(c_u32_mis == corpus["exceeds_u32_frames"] * repeats,
                    f"Expected {corpus['exceeds_u32_frames'] * repeats} u32 wrap mismatches, got {c_u32_mis}")
            c_u32_stats["u32_overflow_mismatches_in_trial"] = c_u32_mis
            out["c_o2_u32_stream"] = c_u32_stats

    # In-process Python float (f64) and exact Fraction timings over one 65,792-frame corpus.
    quads = list(struct.iter_unpack("BBBB", corpus["inp"]))
    exact_vals = [unpack_output(corpus["out"][6 * i : 6 * (i + 1)])[1] for i in range(frames_one)]

    def py_f64_run():
        vals = [0] * frames_one
        for idx, (v0, a, dt, k) in enumerate(quads):
            if dt != 0 and (v0 != 0 or a != 0):
                t0 = float(k * dt)
                t1 = float((k + 1) * dt)
                ds = (v0 * t1 + 0.5 * a * t1 * t1) - (v0 * t0 + 0.5 * a * t0 * t0)
                vals[idx] = int(round(2.0 * ds))
        return vals

    def _f32(x: float) -> float:
        return struct.unpack("<f", struct.pack("<f", x))[0]

    def py_strict_f32_mismatches():
        """Strict per-operation non-fused IEEE-754 binary32 evaluation of 2*(s(t1) - s(t0))."""
        mis = 0
        for idx, (v0, a, dt, k) in enumerate(quads):
            exp_val = exact_vals[idx]
            t0 = _f32(_f32(float(k)) * _f32(float(dt)))
            t1 = _f32(_f32(float(k + 1)) * _f32(float(dt)))
            s0 = _f32(_f32(_f32(float(v0)) * t0) + _f32(_f32(0.5) * _f32(_f32(float(a)) * _f32(t0 * t0))))
            s1 = _f32(_f32(_f32(float(v0)) * t1) + _f32(_f32(0.5) * _f32(_f32(float(a)) * _f32(t1 * t1))))
            val_f32 = int(round(_f32(_f32(2.0) * _f32(s1 - s0))))
            if val_f32 != exp_val:
                mis += 1
        return mis

    warm_f64 = py_f64_run()
    f64_mis = sum(1 for a, b in zip(warm_f64, exact_vals) if a != b)
    require(f64_mis == 0, f"Unexpected Python f64 mismatches: {f64_mis}")
    f64_samples = []
    for _ in range(trials):
        t0 = time.perf_counter()
        got = py_f64_run()
        f64_samples.append(time.perf_counter() - t0)
        require(got == exact_vals, "Python f64 trial mismatch vs exact oracle")
    f64_med = statistics.median(f64_samples)
    out["python_f64_in_process"] = {
        "trials": trials,
        "frames_per_trial": frames_one,
        "median_ms": round(f64_med * 1000.0, 3),
        "median_ns_per_frame": round((f64_med / frames_one) * 1e9, 2),
        "median_million_frames_per_sec": round((frames_one / f64_med) / 1e6, 4),
        "f64_mismatches_in_corpus": f64_mis,
        "strict_binary32_mismatches_in_corpus": py_strict_f32_mismatches(),
        "strict_binary32_order": "non-fused per-op binary32: 2.0 * (s(t1) - s(t0)) with s(t) = v0*t + 0.5*(a*(t*t))",
    }

    def py_frac_run():
        vals = [0] * frames_one
        for idx, (v0, a, dt, k) in enumerate(quads):
            _, val = exact_galileo_fraction(v0, a, dt, k)
            vals[idx] = val
        return vals

    warm_frac = py_frac_run()
    require(warm_frac == exact_vals, "Python Fraction warmup mismatch vs exact oracle")
    frac_samples = []
    for _ in range(3):
        t0 = time.perf_counter()
        got = py_frac_run()
        frac_samples.append(time.perf_counter() - t0)
        require(got == exact_vals, "Python Fraction trial mismatch vs exact oracle")
    frac_med = statistics.median(frac_samples)
    out["python_fraction_in_process"] = {
        "trials": 3,
        "frames_per_trial": frames_one,
        "median_ms": round(frac_med * 1000.0, 3),
        "median_ns_per_frame": round((frac_med / frames_one) * 1e9, 2),
        "median_million_frames_per_sec": round((frames_one / frac_med) / 1e6, 5),
    }

    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Path to galileo_io ELF executable")
    parser.add_argument("--expected-sha256", help="Require executable SHA-256 to match")
    parser.add_argument("--benchmark", action="store_true", help="Also run throughput benchmark")
    parser.add_argument("--repeats", type=int, default=10, help="Corpus repeats per benchmark trial")
    parser.add_argument("--trials", type=int, default=5, help="Number of timed benchmark trials")
    args = parser.parse_args(argv)

    result = {"replay": check(args.executable, args.expected_sha256)}
    if args.benchmark:
        result["benchmark"] = benchmark(
            args.executable, args.expected_sha256, repeats=args.repeats, trials=args.trials
        )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
