"""Exhaustive grid, sine-mode PDE, odd-chunk pipe replay, and benchmark for Stage 3B heat_io ELF.

All checks use explicit runtime validation immune to `python3 -O` assert stripping.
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


def require(ok, reason):
    """Explicit runtime check immune to `python3 -O`."""
    if not ok:
        raise ValueError(reason)


def exact_step_fraction(
    alpha: int, dt: int, dx: int, is_boundary: int, ul: int, uc: int, ur: int
) -> tuple[int, int]:
    """Evaluate 1D explicit FTCS step exactly in Q (nearest integer, half-up)."""
    if dx == 0:
        return (0, 0)
    den = dx * dx
    r = Fraction(alpha * dt, den)
    if r > Fraction(1, 2):
        return (0, 0)
    if is_boundary != 0:
        return (1, 0)
    exact = r * ul + (1 - 2 * r) * uc + r * ur
    num = (alpha * dt) * ul + (den - 2 * alpha * dt) * uc + (alpha * dt) * ur
    rounded = (num + den // 2) // den
    require(abs(exact - rounded) <= Fraction(1, 2), "Oracle rounding exceeded 1/2 ULP")
    require(min(ul, uc, ur) <= rounded <= max(ul, uc, ur), "Oracle violated discrete min/max")
    require(0 <= rounded <= 65535, "Oracle out of u16 range")
    return (1, rounded)


def build_corpus():
    """Build deterministic 32,768-frame exhaustive CFL-grid + stress corpus and exact Q oracle."""
    frames = []
    # 1. Exhaustive parameter grid: alpha, dt, dx in [0..31] (32,768 triples)
    #    with deterministic varied u16 temperatures and boundary flags.
    u_patterns = (
        (0, 65535, 0),
        (65535, 0, 65535),
        (10000, 15000, 20000),
        (12345, 54321, 33333),
        (0, 1, 0),
        (65535, 65534, 65535),
        (4096, 8192, 12288),
        (1, 2, 3),
    )
    idx = 0
    for alpha in range(32):
        for dt in range(32):
            for dx in range(32):
                ul, uc, ur = u_patterns[idx & 7]
                # Exercise interior most of the time plus non-zero boundary values 1..255
                bnd = ((idx // 16) % 255 + 1) if (idx % 16 == 15) else 0
                frames.append((alpha, dt, dx, bnd, ul, uc, ur))
                idx += 1

    # 2. Extreme u32-bound, sharp CFL boundary, and all 255 non-zero boundary bytes.
    stress_frames = [
        # Exact attainable u32 maximum: dx=255 -> d=65025, num + d/2 = 4,261,445,887 < 2^32
        (127, 255, 255, 0, 65535, 65535, 65535),
        (127, 255, 255, 0, 0, 65535, 0),
        (127, 255, 255, 0, 65535, 0, 65535),
        (128, 255, 255, 0, 65535, 65535, 65535),  # 2*128*255 = 65280 > 65025 -> unstable
        (1, 2, 2, 0, 1000, 2000, 3000),           # exact r = 1/2
        (1, 2, 2, 0, 0, 1, 1),                    # exact half-integer tie (0.5 -> 1)
        (1, 1, 1, 0, 1000, 2000, 3000),           # r = 1 > 1/2 -> unstable
        (0, 255, 255, 0, 123, 45678, 999),        # r = 0 identity
        (255, 0, 255, 0, 123, 45678, 999),        # r = 0 identity
        (1, 1, 0, 1, 100, 200, 300),              # dx = 0 rejected even with is_boundary = 1
        (1, 1, 1, 1, 100, 200, 300),              # unstable CFL rejected even with is_boundary = 1
        (1, 1, 2, 1, 100, 200, 300),              # stable boundary -> [1, 0, 0]
        (1, 1, 3, 0, 1000, 5000, 9000),           # r = 1/9 non-dyadic
        (2, 2, 3, 0, 0, 65535, 1),                # r = 4/9 near 1/2
        (5, 1, 3, 0, 0, 65535, 1),                # r = 5/9 > 1/2 -> unstable
    ]
    for bnd in range(1, 256):
        stress_frames.append((1, 1, 2, bnd, 1111, 2222, 3333))
    frames.extend(stress_frames)

    inp = bytearray(10 * len(frames))
    out = bytearray(3 * len(frames))
    accepted = 0
    for i, (alpha, dt, dx, bnd, ul, uc, ur) in enumerate(frames):
        struct.pack_into("<BBBBHHH", inp, 10 * i, alpha, dt, dx, bnd, ul, uc, ur)
        status, val = exact_step_fraction(alpha, dt, dx, bnd, ul, uc, ur)
        struct.pack_into("<BH", out, 3 * i, status, val)
        if status == 1:
            accepted += 1

    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": len(frames),
        "accepted": accepted,
        "inp": inp_bytes,
        "out": out_bytes,
        "out_sha256": sha256(out_bytes).hexdigest(),
    }


def _run_odd_chunk_pipe(exe: Path, inp_bytes: bytes, expected_out: bytes):
    """Feed bytes over a real OS pipe in irregular chunk sizes exercising all remainders 0..9."""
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
    # Chunk sizes exercise every carry remainder 0..9, frames==0 accumulation, and >4090 wrap.
    pattern = (1, 2, 3, 7, 9, 11, 19, 4089, 1, 4091, 4097, 253)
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
                pos += len(chunk)
                step += 1
        except OSError as exc:
            write_error.append(exc)
        finally:
            os.close(w_fd)

    t = threading.Thread(target=feeder, daemon=True)
    t.start()
    stdout, stderr = proc.communicate(timeout=15)
    t.join(timeout=5)
    require(not write_error, f"Pipe feeder error: {write_error}")
    require(proc.returncode == 0 and stderr == b"", f"Odd-chunk pipe failed: rc={proc.returncode}")
    require(stdout == expected_out, "Odd-chunk pipe output diverged from exact Fraction oracle")


def _run_sine_mode_pde(exe: Path):
    """Verify multi-step 1D rod fundamental sine-mode decay and Nyquist instability refusal on ELF."""
    n_intervals = 16
    steps = 40
    u0 = 10000
    alpha, dt, dx = 1, 1, 2  # r = 1/4 <= 1/2
    r = Fraction(alpha * dt, dx * dx)

    u = [int(round(u0 * math.sin(math.pi * i / n_intervals))) for i in range(n_intervals + 1)]
    u[0] = 0
    u[n_intervals] = 0
    u_exact_disc = [float(v) for v in u]
    amp = 1.0 - 4.0 * float(r) * (math.sin(math.pi / (2.0 * n_intervals)) ** 2)

    max_disc_err = 0.0
    trace = sha256()

    for step in range(1, steps + 1):
        # Pack all N+1 nodes (including Dirichlet boundaries) into one batch to heat_io.elf.
        payload = bytearray(10 * (n_intervals + 1))
        for i in range(n_intervals + 1):
            is_bnd = 1 if (i == 0 or i == n_intervals) else 0
            ul = 0 if i == 0 else u[i - 1]
            uc = u[i]
            ur = 0 if i == n_intervals else u[i + 1]
            struct.pack_into("<BBBBHHH", payload, 10 * i, alpha, dt, dx, is_bnd, ul, uc, ur)

        proc = subprocess.run([exe], input=bytes(payload), capture_output=True, env={}, timeout=5)
        require(proc.returncode == 0 and not proc.stderr and len(proc.stdout) == 3 * (n_intervals + 1),
                f"Sine-mode step {step} failed")
        trace.update(proc.stdout)

        u_next = []
        for i in range(n_intervals + 1):
            status, val = struct.unpack_from("<BH", proc.stdout, 3 * i)
            is_bnd = 1 if (i == 0 or i == n_intervals) else 0
            ul = 0 if i == 0 else u[i - 1]
            uc = u[i]
            ur = 0 if i == n_intervals else u[i + 1]
            exp_st, exp_val = exact_step_fraction(alpha, dt, dx, is_bnd, ul, uc, ur)
            require((status, val) == (exp_st, exp_val) and status == 1,
                    f"Sine-mode ELF mismatch at step {step} node {i}")
            require(0 <= val <= u0, f"DMP violation at step {step} node {i}: {val}")
            u_next.append(val)
        require(u_next[0] == 0 and u_next[n_intervals] == 0, "Dirichlet boundary violated")
        u = u_next

        # Compare against exact real discrete FTCS propagation (exact sin mode)
        u_exact_disc = [
            0.0 if (i == 0 or i == n_intervals) else u0 * (amp ** step) * math.sin(math.pi * i / n_intervals)
            for i in range(n_intervals + 1)
        ]
        step_err = max(abs(u[i] - u_exact_disc[i]) for i in range(n_intervals + 1))
        # Proved worst-case M-step rounding accumulation bound is step * 0.5 + 0.5 (initial rounding).
        require(step_err <= 0.5 * step + 0.5 + 1e-9, f"Exceeded proved rounding accumulation bound: {step_err}")
        if step_err > max_disc_err:
            max_disc_err = step_err

    # Compare final profile against continuous PDE u_exact(x, t) = U0 * exp(-alpha*(pi/L)^2*t) * sin(pi*x/L)
    # Dimensionless time: alpha * (pi/L)^2 * t = r * steps * (pi / N)^2
    decay_cont = math.exp(-float(r) * steps * (math.pi / n_intervals) ** 2)
    peak_cont = u0 * decay_cont
    max_cont_err = max(
        abs(u[i] - peak_cont * math.sin(math.pi * i / n_intervals))
        for i in range(n_intervals + 1)
    )
    max_cont_rel = max_cont_err / u0

    # Unstable Nyquist check: r = 3/4 > 1/2 (alpha=3, dt=1, dx=2) must be rejected globally.
    nyquist_in = bytearray(10 * (n_intervals + 1))
    for i in range(n_intervals + 1):
        is_bnd = 1 if (i == 0 or i == n_intervals) else 0
        struct.pack_into("<BBBBHHH", nyquist_in, 10 * i, 3, 1, 2, is_bnd, 1000, 2000, 1000)
    proc_bad = subprocess.run([exe], input=bytes(nyquist_in), capture_output=True, env={}, timeout=5)
    require(proc_bad.returncode == 0 and not proc_bad.stderr
            and proc_bad.stdout == bytes(3 * (n_intervals + 1)),
            "Unstable Nyquist batch was not rejected with all-zero responses")
    trace.update(b"nyquist_refused\x00" + proc_bad.stdout)

    return {
        "n_intervals": n_intervals,
        "steps": steps,
        "fourier_r": "1/4",
        "final_midpoint": u[n_intervals // 2],
        "max_err_vs_exact_discrete_ulp": round(max_disc_err, 4),
        "proved_bound_ulp": round(0.5 * steps + 0.5, 1),
        "final_max_err_vs_continuous_pde_rel": round(max_cont_rel, 6),
        "nyquist_r_3_4_rejected": True,
        "trace_sha256": trace.hexdigest(),
    }


def check(exe: Path, expected: str):
    """Replay exhaustive CFL corpus, odd-chunk pipe, sine-mode PDE, and truncation/error cases."""
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable digest")

    corpus = build_corpus()
    trace = sha256()

    # 1. Exhaustive 33,038-frame corpus single-stream replay.
    proc_all = subprocess.run([exe], input=corpus["inp"], capture_output=True, env={}, timeout=15)
    require(proc_all.returncode == 0 and proc_all.stderr == b"",
            f"Corpus run failed: rc={proc_all.returncode}")
    require(proc_all.stdout == corpus["out"], "Corpus output mismatch against exact Fraction oracle")
    trace.update(b"corpus\x00" + proc_all.stdout)

    # 2. Odd-chunk pipe replay (10,000 frames = 100,000 bytes spanning >24 4090-byte buffers).
    odd_frames = 10000
    odd_in = corpus["inp"][: 10 * odd_frames]
    odd_out = corpus["out"][: 3 * odd_frames]
    _run_odd_chunk_pipe(exe, odd_in, odd_out)
    trace.update(b"oddpipe10000\x00" + sha256(odd_out).digest())

    # 3. Multi-step 1D fundamental sine-mode PDE + Nyquist instability check.
    sine = _run_sine_mode_pde(exe)
    trace.update(b"sine\x00" + bytes.fromhex(sine["trace_sha256"]))

    # 4. Empty stream, single flagship frames, and ALL 9 truncation lengths (1..9 trailing bytes).
    def test_case(tag: bytes, frame: bytes, exp_code: int, exp_out: bytes):
        proc = subprocess.run([exe], input=frame, capture_output=True, env={}, timeout=5)
        require((proc.returncode, proc.stdout, proc.stderr) == (exp_code, exp_out, b""),
                f"Unexpected result for {tag!r}: rc={proc.returncode} out={proc.stdout.hex()}")
        trace.update(tag + bytes([len(frame)]) + frame + bytes([exp_code]) + proc.stdout)

    valid_frame = struct.pack("<BBBBHHH", 1, 1, 2, 0, 1000, 2000, 3000)  # r=1/4 -> 2000
    valid_out = struct.pack("<BH", 1, 2000)
    u32_max_frame = struct.pack("<BBBBHHH", 127, 255, 255, 0, 65535, 65535, 65535)
    u32_max_out = struct.pack("<BH", 1, 65535)
    unstable_frame = struct.pack("<BBBBHHH", 1, 1, 1, 0, 1000, 2000, 3000)
    unstable_out = struct.pack("<BH", 0, 0)

    edge_cases = [
        (b"empty", b"", 0, b""),
        (b"valid_r14", valid_frame, 0, valid_out),
        (b"u32_max", u32_max_frame, 0, u32_max_out),
        (b"unstable_r1", unstable_frame, 0, unstable_out),
    ]
    for rem in range(1, 10):
        edge_cases.append((f"trunc_{rem}".encode("ascii"), valid_frame[:rem], 1, b""))
        edge_cases.append((f"one_plus_{rem}".encode("ascii"), valid_frame + valid_frame[:rem], 1, valid_out))
    for tag, frame, code, expected_out in edge_cases:
        test_case(tag, frame, code, expected_out)

    # 5. Write failure on /dev/full -> exit 2, empty stderr.
    with open("/dev/full", "wb", buffering=0) as sink:
        proc_full = subprocess.run([exe], input=valid_frame, stdout=sink,
                                   stderr=subprocess.PIPE, env={}, timeout=5)
    require(proc_full.returncode == 2 and not proc_full.stderr,
            f"Expected write error exit 2, got {proc_full.returncode}")
    trace.update(b"full\x02")

    require(sha256(exe.read_bytes()).hexdigest() == expected, "Executable changed during replay")
    return {
        "corpus_frames": corpus["frames"],
        "corpus_accepted": corpus["accepted"],
        "corpus_output_sha256": corpus["out_sha256"],
        "odd_pipe_frames": odd_frames,
        "sine_mode_pde": sine,
        "edge_and_truncation_cases": len(edge_cases),
        "write_error_cases": 1,
        "transcript_sha256": trace.hexdigest(),
        "elf_sha256": expected,
    }


_C_REF_INT = r"""
#include <unistd.h>
#include <stdint.h>
#include <string.h>
int main(void) {
    uint8_t in_buf[4090], out_buf[1227];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t out_len = frames * 3;
        for (size_t k = 0; k < frames; ++k) {
            size_t ip = 10 * k, op = 3 * k;
            uint32_t a = in_buf[ip], dt = in_buf[ip + 1], dx = in_buf[ip + 2];
            uint8_t bnd = in_buf[ip + 3];
            uint32_t ul = (uint32_t)in_buf[ip + 4] + 256u * (uint32_t)in_buf[ip + 5];
            uint32_t uc = (uint32_t)in_buf[ip + 6] + 256u * (uint32_t)in_buf[ip + 7];
            uint32_t ur = (uint32_t)in_buf[ip + 8] + 256u * (uint32_t)in_buf[ip + 9];
            uint32_t r_num = a * dt, r_den = dx * dx;
            if (dx == 0 || 2u * r_num > r_den) {
                out_buf[op] = 0; out_buf[op + 1] = 0; out_buf[op + 2] = 0;
            } else if (bnd != 0) {
                out_buf[op] = 1; out_buf[op + 1] = 0; out_buf[op + 2] = 0;
            } else {
                uint32_t wc = r_den - 2u * r_num;
                uint32_t num = r_num * ul + wc * uc + r_num * ur;
                uint16_t next = (uint16_t)((num + r_den / 2u) / r_den);
                out_buf[op] = 1;
                out_buf[op + 1] = (uint8_t)(next & 0xffu);
                out_buf[op + 2] = (uint8_t)(next >> 8);
            }
        }
        size_t off = 0;
        while (off < out_len) {
            ssize_t w = write(1, out_buf + off, out_len - off);
            if (w <= 0) return 2;
            off += (size_t)w;
        }
        size_t rem = total - consumed;
        if (frames > 0 && rem > 0) memmove(in_buf, in_buf + consumed, rem);
        carry = rem;
    }
}
"""

_C_REF_F64 = r"""
#include <unistd.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
int main(void) {
    uint8_t in_buf[4090], out_buf[1227];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t out_len = frames * 3;
        for (size_t k = 0; k < frames; ++k) {
            size_t ip = 10 * k, op = 3 * k;
            uint32_t a = in_buf[ip], dt = in_buf[ip + 1], dx = in_buf[ip + 2];
            uint8_t bnd = in_buf[ip + 3];
            uint32_t ul = (uint32_t)in_buf[ip + 4] + 256u * (uint32_t)in_buf[ip + 5];
            uint32_t uc = (uint32_t)in_buf[ip + 6] + 256u * (uint32_t)in_buf[ip + 7];
            uint32_t ur = (uint32_t)in_buf[ip + 8] + 256u * (uint32_t)in_buf[ip + 9];
            if (dx == 0) {
                out_buf[op] = 0; out_buf[op + 1] = 0; out_buf[op + 2] = 0;
                continue;
            }
            double r = ((double)a * (double)dt) / ((double)dx * (double)dx);
            if (r > 0.5) {
                out_buf[op] = 0; out_buf[op + 1] = 0; out_buf[op + 2] = 0;
            } else if (bnd != 0) {
                out_buf[op] = 1; out_buf[op + 1] = 0; out_buf[op + 2] = 0;
            } else {
                double val = r * (double)ul + (1.0 - 2.0 * r) * (double)uc + r * (double)ur;
                uint16_t next = (uint16_t)floor(val + 0.5);
                out_buf[op] = 1;
                out_buf[op + 1] = (uint8_t)(next & 0xffu);
                out_buf[op + 2] = (uint8_t)(next >> 8);
            }
        }
        size_t off = 0;
        while (off < out_len) {
            ssize_t w = write(1, out_buf + off, out_len - off);
            if (w <= 0) return 2;
            off += (size_t)w;
        }
        size_t rem = total - consumed;
        if (frames > 0 && rem > 0) memmove(in_buf, in_buf + consumed, rem);
        carry = rem;
    }
}
"""


def _time_stream_binary(
    exe: Path, payload: bytes, expected_out: bytes, trials: int, strict_match: bool = True
):
    p = subprocess.run([exe], input=payload, capture_output=True, env={}, timeout=30)
    require(p.returncode == 0 and not p.stderr and len(p.stdout) == len(expected_out),
            f"Benchmark run failed on {exe.name}")
    mismatches = 0
    if p.stdout != expected_out:
        if strict_match:
            raise ValueError(f"Exact output mismatch on {exe.name}")
        n_frames = len(expected_out) // 3
        for k in range(n_frames):
            if p.stdout[3 * k : 3 * k + 3] != expected_out[3 * k : 3 * k + 3]:
                mismatches += 1
    times = []
    for _ in range(trials):
        t0 = time.perf_counter()
        p = subprocess.run([exe], input=payload, capture_output=True, env={}, timeout=30)
        dt = time.perf_counter() - t0
        require(p.returncode == 0 and len(p.stdout) == len(expected_out), "Benchmark run failed")
        times.append(dt)
    frames = len(payload) // 10
    med = statistics.median(times)
    row = {
        "frames_per_trial": frames,
        "trials": trials,
        "median_ms": round(med * 1000.0, 3),
        "min_ms": round(min(times) * 1000.0, 3),
        "max_ms": round(max(times) * 1000.0, 3),
        "median_ns_per_frame": round(med * 1e9 / frames, 2),
        "median_million_frames_per_sec": round(frames / med / 1e6, 2),
    }
    if not strict_match:
        row["exact_tie_mismatches_in_trial"] = mismatches
    return row


def benchmark(exe: Path, expected: str, repeats: int = 20, trials: int = 5):
    """Measure verified ELF throughput vs C -O2 integer/f64 streams and Python float/Fraction."""
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable digest")
    corpus = build_corpus()
    payload = corpus["inp"] * repeats
    expected_out = corpus["out"] * repeats
    n_corpus = corpus["frames"]

    report = {
        "methodology": (
            "Streaming binary measurements (verified Rattle ELF and optional C -O2 references) "
            "include process startup and full stdin/stdout pipe I/O over identical 4090-byte "
            "input / 1227-byte output framing (repeats * 33,038 frames per trial, 1 warmup + "
            "N timed trials, env={}). Python float (5 trials) and exact Fraction (3 trials) "
            "timings run in-process over 33,038 frames with no IPC."
        ),
        "elf_sha256": expected,
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "verified_rattle_elf": _time_stream_binary(exe, payload, expected_out, trials, strict_match=True),
    }

    gcc = shutil.which("gcc")
    if gcc:
        with TemporaryDirectory(prefix="heat_bench_c_") as tmp:
            tdir = Path(tmp)
            for label, code, strict in (
                ("c_o2_integer_stream", _C_REF_INT, True),
                ("c_o2_f64_stream", _C_REF_F64, False),
            ):
                src = tdir / f"{label}.c"
                bin_path = tdir / label
                src.write_text(code, encoding="utf-8")
                cmd = [gcc, "-O2", str(src), "-o", str(bin_path)]
                if label == "c_o2_f64_stream":
                    cmd.append("-lm")
                subprocess.run(cmd, check=True)
                report[label] = _time_stream_binary(
                    bin_path, payload, expected_out, trials, strict_match=strict
                )

    # Pre-unpacked corpus tuples for fair in-process Python timing
    unpacked = [struct.unpack_from("<BBBBHHH", corpus["inp"], 10 * i) for i in range(n_corpus)]

    py_float_times = []
    for _ in range(trials):
        t0 = time.perf_counter()
        hits = 0
        for a, dt_v, dx, bnd, ul, uc, ur in unpacked:
            if dx != 0:
                r = (a * dt_v) / (dx * dx)
                if r <= 0.5:
                    hits += 1
                    if bnd == 0:
                        _ = int(math.floor(r * ul + (1.0 - 2.0 * r) * uc + r * ur + 0.5))
        dt_s = time.perf_counter() - t0
        require(hits == corpus["accepted"], f"Python float accepted mismatch: {hits}")
        py_float_times.append(dt_s)
    med_f = statistics.median(py_float_times)
    report["python_f64_in_process"] = {
        "frames_per_trial": n_corpus,
        "trials": trials,
        "median_ms": round(med_f * 1000.0, 3),
        "median_ns_per_frame": round(med_f * 1e9 / n_corpus, 2),
        "median_million_frames_per_sec": round(n_corpus / med_f / 1e6, 4),
    }

    py_frac_times = []
    for _ in range(min(3, trials)):
        t0 = time.perf_counter()
        build_corpus()
        py_frac_times.append(time.perf_counter() - t0)
    med_q = statistics.median(py_frac_times)
    report["python_fraction_in_process"] = {
        "frames_per_trial": n_corpus,
        "trials": len(py_frac_times),
        "median_ms": round(med_q * 1000.0, 3),
        "median_ns_per_frame": round(med_q * 1e9 / n_corpus, 2),
        "median_million_frames_per_sec": round(n_corpus / med_q / 1e6, 5),
    }
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Path to compiled heat_io ELF")
    parser.add_argument("--expected-sha256", required=True, help="Expected ELF SHA-256")
    parser.add_argument("--benchmark", action="store_true", help="Also run throughput benchmark")
    parser.add_argument("--repeats", type=int, default=20, help="Corpus repeats per benchmark trial")
    parser.add_argument("--trials", type=int, default=5, help="Timed trials per benchmark runner")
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
