"""Exhaustive 4D grid, optical reversibility/TIR sweep, odd-chunk pipe replay, and benchmark for Stage 3C snell_io ELF.

All checks use explicit runtime validation immune to `python3 -O` assert stripping.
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


def require(ok, reason):
    """Explicit runtime check immune to `python3 -O`."""
    if not ok:
        raise ValueError(reason)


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


def exact_snell_fraction(n1: int, n2: int, h1: int, radius: int) -> tuple[int, int, int]:
    """Evaluate Descartes (1637) half-chord refraction exactly in Q.

    Returns (status, num, den):
      - (0, 0, 0): out of domain (n1 == 0, n2 == 0, radius == 0, or h1/radius > 1)
      - (1, n1*h1, n2): transmitted (sin_theta1 <= 1 and sin_theta2 <= 1 in Q)
      - (2, 0, 0): total internal reflection (valid incident ray with sin_theta2 > 1 in Q)
    """
    if n1 == 0 or n2 == 0 or radius == 0:
        return (0, 0, 0)
    sin1 = Fraction(h1, radius)
    if sin1 > 1:
        return (0, 0, 0)
    sin2 = (n1 * sin1) / n2
    if sin2 <= 1:
        num = n1 * h1
        require(0 <= num <= 65535 and 1 <= n2 <= 255, "Oracle out of u16/u8 bounds")
        require(Fraction(num, n2) <= radius, "Refracted half-chord exceeded radius")
        return (1, num, n2)
    return (2, 0, 0)


def build_corpus():
    """Build deterministic 65,792-frame exhaustive [0..15]^4 + Descartes/IEEE-754 stress corpus."""
    frames = []
    # 1. Exhaustive 4D hypercube: n1, n2, h1, radius in [0..15] (65,536 frames)
    for n1 in range(16):
        for n2 in range(16):
            for h1 in range(16):
                for radius in range(16):
                    frames.append((n1, n2, h1, radius))

    # 2. Curated 256 Descartes (1637), critical-grazing IEEE-754 binary64 failure, TIR,
    #    and max-u16 (255*255 = 65,025) boundary frames.
    stress = [
        # Descartes 1637 air->water (3:4, R=100) incl. non-integer 261/4
        (3, 4, 0, 100),
        (3, 4, 50, 100),
        (3, 4, 87, 100),
        (3, 4, 100, 100),
        # Glass->air (3:2, R=100) sharp TIR boundary 66 vs 67 and ~45 deg h1=71
        (3, 2, 66, 100),
        (3, 2, 67, 100),
        (3, 2, 71, 100),
        # Glass->air (3:2, R=240) exact critical grazing h1=160 (h2=240) vs 159 / 161
        (3, 2, 159, 240),
        (3, 2, 160, 240),
        (3, 2, 161, 240),
        # Diamond->air (242:100, R=242) exact critical grazing vs TIR
        (242, 100, 99, 242),
        (242, 100, 100, 242),
        (242, 100, 101, 242),
        # Extreme u16 optical moments (max 255*255 = 65,025 <= 65,535)
        (255, 255, 255, 255),
        (255, 254, 254, 255),
        (255, 254, 255, 255),  # TIR: 65025 > 64770
        (255, 1, 1, 255),      # exact critical: 255/1 = 255
        (255, 1, 2, 255),      # TIR
        (1, 255, 255, 255),    # rarer->denser: 255/255 = 1
        # Invalid domain sentinels at high byte values
        (0, 255, 100, 255),
        (255, 0, 100, 255),
        (255, 255, 0, 0),
        (3, 4, 101, 100),
        (255, 255, 255, 254),
    ]
    # Add 232 critical-grazing & near-critical pairs (n1, n2, n2, n1) for n1 in 17..248
    # (includes IEEE-754 binary64 failures such as (25, 7, 7, 25) and (41, 7, 7, 41) where
    # naive ((double)n1 * ((double)h1 / (double)r)) / (double)n2 evaluates to > 1.0!)
    n2_cycle = (7, 11, 13, 14, 17, 19, 23, 29)
    for k in range(232):
        n1 = 17 + k
        n2 = n2_cycle[k % len(n2_cycle)]
        if n2 >= n1:
            n2 = 7
        stress.append((n1, n2, n2, n1))
    require(len(stress) == 256, f"Expected 256 stress frames, got {len(stress)}")
    frames.extend(stress)

    inp = bytearray(4 * len(frames))
    out = bytearray(4 * len(frames))
    transmitted = 0
    tir = 0
    invalid = 0
    for i, (n1, n2, h1, radius) in enumerate(frames):
        struct.pack_into("<BBBB", inp, 4 * i, n1, n2, h1, radius)
        status, num, den = exact_snell_fraction(n1, n2, h1, radius)
        struct.pack_into("<BHB", out, 4 * i, status, num, den)
        if status == 1:
            transmitted += 1
        elif status == 2:
            tir += 1
        else:
            invalid += 1
    require(transmitted + tir + invalid == len(frames), "Partition mismatch")

    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": len(frames),
        "transmitted": transmitted,
        "tir": tir,
        "invalid": invalid,
        "inp": inp_bytes,
        "inp_sha256": sha256(inp_bytes).hexdigest(),
        "out": out_bytes,
        "out_sha256": sha256(out_bytes).hexdigest(),
    }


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
    # Chunk sizes exercise every carry remainder 0..3, frames==0 accumulation, and >4096 wrap.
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


def _run_optical_reversibility_and_tir_sweep(exe: Path):
    """Verify glass->air (3:2, R=240) full h1=0..240 sweep, critical transition, and Descartes reversibility."""
    radius = 240
    n1, n2 = 3, 2
    fwd_in = bytearray(4 * (radius + 1))
    for h1 in range(radius + 1):
        struct.pack_into("<BBBB", fwd_in, 4 * h1, n1, n2, h1, radius)
    proc_fwd = subprocess.run([exe], input=bytes(fwd_in), capture_output=True, env={}, timeout=5)
    require(proc_fwd.returncode == 0 and not proc_fwd.stderr and len(proc_fwd.stdout) == 4 * (radius + 1),
            "Optical forward sweep failed")

    trace = sha256()
    trace.update(b"fwd_3_2_240\x00" + proc_fwd.stdout)

    tx_count = 0
    tir_count = 0
    rev_pairs = []
    for h1 in range(radius + 1):
        status, num, den = struct.unpack_from("<BHB", proc_fwd.stdout, 4 * h1)
        exp = exact_snell_fraction(n1, n2, h1, radius)
        require((status, num, den) == exp, f"Forward sweep mismatch at h1={h1}")
        if h1 <= 160:
            require(status == 1 and num == 3 * h1 and den == 2, f"Expected transmit at h1={h1}")
            tx_count += 1
            if num % den == 0:
                rev_pairs.append((h1, num // den))
        else:
            require(status == 2 and num == 0 and den == 0, f"Expected TIR at h1={h1}")
            tir_count += 1

    # Critical grazing h1 = 160 -> h2 = 480 / 2 = 240 == R; h1 = 161 -> TIR
    st160, num160, den160 = struct.unpack_from("<BHB", proc_fwd.stdout, 4 * 160)
    st161, _, _ = struct.unpack_from("<BHB", proc_fwd.stdout, 4 * 161)
    require(st160 == 1 and Fraction(num160, den160) == radius and st161 == 2, "Critical boundary failed")

    # Descartes p. 28 optical reversibility: feed (n2, n1, h2, R) back through ELF
    rev_in = bytearray(4 * len(rev_pairs))
    for idx, (_, h2) in enumerate(rev_pairs):
        struct.pack_into("<BBBB", rev_in, 4 * idx, n2, n1, h2, radius)
    proc_rev = subprocess.run([exe], input=bytes(rev_in), capture_output=True, env={}, timeout=5)
    require(proc_rev.returncode == 0 and not proc_rev.stderr and len(proc_rev.stdout) == 4 * len(rev_pairs),
            "Optical reverse sweep failed")
    trace.update(b"rev_2_3_240\x00" + proc_rev.stdout)

    for idx, (h1, _) in enumerate(rev_pairs):
        status, num, den = struct.unpack_from("<BHB", proc_rev.stdout, 4 * idx)
        require(status == 1 and Fraction(num, den) == h1,
                f"Reversibility failed at h1={h1}: got {num}/{den}")

    # IEEE-754 binary64 critical grazing check: (25, 7, 7, 25) -> status 1, 175/7 = 25
    ieee_in = struct.pack("<BBBB", 25, 7, 7, 25)
    proc_ieee = subprocess.run([exe], input=ieee_in, capture_output=True, env={}, timeout=5)
    require(proc_ieee.returncode == 0 and not proc_ieee.stderr
            and proc_ieee.stdout == struct.pack("<BHB", 1, 175, 7),
            "IEEE-754 critical grazing witness (25, 7, 7, 25) failed")
    trace.update(b"ieee_25_7\x00" + proc_ieee.stdout)

    return {
        "radius": radius,
        "transmitted_h1_0_to_160": tx_count,
        "tir_h1_161_to_240": tir_count,
        "reversible_integer_pairs": len(rev_pairs),
        "ieee754_25_7_critical_transmits": True,
        "trace_sha256": trace.hexdigest(),
    }


def check(exe: Path, expected: str):
    """Replay exhaustive 4D Snell corpus, odd-chunk pipe, optical sweep, and truncation/error cases."""
    _require_x86_64_avx2()
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable digest")

    corpus = build_corpus()
    trace = sha256()

    # 1. Exhaustive 65,792-frame corpus single-stream replay.
    proc_all = subprocess.run([exe], input=corpus["inp"], capture_output=True, env={}, timeout=15)
    require(proc_all.returncode == 0 and proc_all.stderr == b"",
            f"Corpus run failed: rc={proc_all.returncode}")
    require(proc_all.stdout == corpus["out"], "Corpus output mismatch against exact Fraction oracle")
    trace.update(b"corpus\x00" + proc_all.stdout)

    # 2. Odd-chunk pipe replay (10,000 frames = 40,000 bytes spanning ~10 4096-byte buffers).
    odd_frames = 10000
    odd_in = corpus["inp"][: 4 * odd_frames]
    odd_out = corpus["out"][: 4 * odd_frames]
    _run_odd_chunk_pipe(exe, odd_in, odd_out)
    trace.update(b"oddpipe10000\x00" + sha256(odd_out).digest())

    # 3. Optical reversibility, TIR sharp boundary, and IEEE-754 critical grazing sweep.
    sweep = _run_optical_reversibility_and_tir_sweep(exe)
    trace.update(b"sweep\x00" + bytes.fromhex(sweep["trace_sha256"]))

    # 4. Empty stream, flagship transmit/TIR/invalid frames, and ALL 3 truncation lengths (1..3 trailing bytes).
    def test_case(tag: bytes, frame: bytes, exp_code: int, exp_out: bytes):
        proc = subprocess.run([exe], input=frame, capture_output=True, env={}, timeout=5)
        require((proc.returncode, proc.stdout, proc.stderr) == (exp_code, exp_out, b""),
                f"Unexpected result for {tag!r}: rc={proc.returncode} out={proc.stdout.hex()}")
        trace.update(tag + bytes([len(frame)]) + frame + bytes([exp_code]) + proc.stdout)

    tx_frame = struct.pack("<BBBB", 3, 4, 87, 100)       # 261/4 non-integer transmit
    tx_out = struct.pack("<BHB", 1, 261, 4)
    tir_frame = struct.pack("<BBBB", 3, 2, 71, 100)      # glass->air TIR
    tir_out = struct.pack("<BHB", 2, 0, 0)
    inv_frame = struct.pack("<BBBB", 3, 4, 101, 100)     # h1 > R invalid
    inv_out = struct.pack("<BHB", 0, 0, 0)
    max_frame = struct.pack("<BBBB", 255, 255, 255, 255) # 65025/255 max u16 moment
    max_out = struct.pack("<BHB", 1, 65025, 255)

    edge_cases = [
        (b"empty", b"", 0, b""),
        (b"tx_3_4_87", tx_frame, 0, tx_out),
        (b"tir_3_2_71", tir_frame, 0, tir_out),
        (b"inv_h1_gt_r", inv_frame, 0, inv_out),
        (b"u16_max", max_frame, 0, max_out),
    ]
    for rem in range(1, 4):
        edge_cases.append((f"trunc_{rem}".encode("ascii"), tx_frame[:rem], 1, b""))
        edge_cases.append((f"one_plus_{rem}".encode("ascii"), tx_frame + tx_frame[:rem], 1, tx_out))
    for tag, frame, code, expected_out in edge_cases:
        test_case(tag, frame, code, expected_out)

    # 5. Write failure on /dev/full -> exit 2, empty stderr.
    with open("/dev/full", "wb", buffering=0) as sink:
        proc_full = subprocess.run([exe], input=tx_frame, stdout=sink,
                                   stderr=subprocess.PIPE, env={}, timeout=5)
    require(proc_full.returncode == 2 and not proc_full.stderr,
            f"Expected write error exit 2, got {proc_full.returncode}")
    trace.update(b"full\x02")

    require(sha256(exe.read_bytes()).hexdigest() == expected, "Executable changed during replay")
    return {
        "corpus_frames": corpus["frames"],
        "corpus_transmitted": corpus["transmitted"],
        "corpus_tir": corpus["tir"],
        "corpus_invalid": corpus["invalid"],
        "corpus_input_sha256": corpus["inp_sha256"],
        "corpus_output_sha256": corpus["out_sha256"],
        "odd_pipe_frames": odd_frames,
        "optical_sweep": sweep,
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
    uint8_t in_buf[4096], out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 4;
        size_t consumed = frames * 4;
        for (size_t k = 0; k < frames; ++k) {
            size_t p = 4 * k;
            uint16_t n1 = in_buf[p], n2 = in_buf[p + 1], h1 = in_buf[p + 2], r = in_buf[p + 3];
            if (n1 == 0 || n2 == 0 || r == 0 || h1 > r) {
                out_buf[p] = 0; out_buf[p + 1] = 0; out_buf[p + 2] = 0; out_buf[p + 3] = 0;
            } else {
                uint16_t num = (uint16_t)(n1 * h1);
                if (num <= (uint16_t)(n2 * r)) {
                    out_buf[p] = 1;
                    out_buf[p + 1] = (uint8_t)(num & 0xffu);
                    out_buf[p + 2] = (uint8_t)(num >> 8);
                    out_buf[p + 3] = (uint8_t)n2;
                } else {
                    out_buf[p] = 2; out_buf[p + 1] = 0; out_buf[p + 2] = 0; out_buf[p + 3] = 0;
                }
            }
        }
        size_t off = 0;
        while (off < consumed) {
            ssize_t w = write(1, out_buf + off, consumed - off);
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
int main(void) {
    uint8_t in_buf[4096], out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 4;
        size_t consumed = frames * 4;
        for (size_t k = 0; k < frames; ++k) {
            size_t p = 4 * k;
            uint16_t n1 = in_buf[p], n2 = in_buf[p + 1], h1 = in_buf[p + 2], r = in_buf[p + 3];
            if (n1 == 0 || n2 == 0 || r == 0 || h1 > r) {
                out_buf[p] = 0; out_buf[p + 1] = 0; out_buf[p + 2] = 0; out_buf[p + 3] = 0;
            } else {
                double sin1 = (double)h1 / (double)r;
                double sin2 = ((double)n1 * sin1) / (double)n2;
                if (sin2 <= 1.0) {
                    uint16_t num = (uint16_t)(n1 * h1);
                    out_buf[p] = 1;
                    out_buf[p + 1] = (uint8_t)(num & 0xffu);
                    out_buf[p + 2] = (uint8_t)(num >> 8);
                    out_buf[p + 3] = (uint8_t)n2;
                } else {
                    out_buf[p] = 2; out_buf[p + 1] = 0; out_buf[p + 2] = 0; out_buf[p + 3] = 0;
                }
            }
        }
        size_t off = 0;
        while (off < consumed) {
            ssize_t w = write(1, out_buf + off, consumed - off);
            if (w <= 0) return 2;
            off += (size_t)w;
        }
        size_t rem = total - consumed;
        if (frames > 0 && rem > 0) memmove(in_buf, in_buf + consumed, rem);
        carry = rem;
    }
}
"""


def _count_frame_mismatches(actual: bytes, expected: bytes) -> int:
    if actual == expected:
        return 0
    mismatches = 0
    for k in range(len(expected) // 4):
        if actual[4 * k : 4 * k + 4] != expected[4 * k : 4 * k + 4]:
            mismatches += 1
    return mismatches


def _time_stream_binary(
    exe: Path, payload: bytes, expected_out: bytes, trials: int, strict_match: bool = True
):
    p = subprocess.run([exe], input=payload, capture_output=True, env={}, timeout=30)
    require(p.returncode == 0 and not p.stderr and len(p.stdout) == len(expected_out),
            f"Benchmark warmup failed on {exe.name}")
    warmup_mismatches = _count_frame_mismatches(p.stdout, expected_out)
    if strict_match:
        require(warmup_mismatches == 0, f"Exact output mismatch on {exe.name} warmup")
    times = []
    for trial_idx in range(trials):
        t0 = time.perf_counter()
        p = subprocess.run([exe], input=payload, capture_output=True, env={}, timeout=30)
        dt = time.perf_counter() - t0
        # Validate full stdout and empty stderr on every timed trial outside the timer.
        require(p.returncode == 0 and not p.stderr and len(p.stdout) == len(expected_out),
                f"Benchmark trial {trial_idx} failed on {exe.name}")
        if strict_match:
            require(p.stdout == expected_out, f"Exact output mismatch on {exe.name} trial {trial_idx}")
        else:
            trial_mm = _count_frame_mismatches(p.stdout, expected_out)
            require(trial_mm == warmup_mismatches,
                    f"Non-deterministic mismatch count on {exe.name} trial {trial_idx}: {trial_mm}")
        times.append(dt)
    frames = len(payload) // 4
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
        row["critical_grazing_mismatches_in_trial"] = warmup_mismatches
    return row


def benchmark(exe: Path, expected: str, repeats: int = 10, trials: int = 5):
    """Measure verified ELF throughput vs C -O2 integer/f64 streams and Python float/Fraction."""
    _require_x86_64_avx2()
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable digest")
    corpus = build_corpus()
    payload = corpus["inp"] * repeats
    expected_out = corpus["out"] * repeats
    n_corpus = corpus["frames"]

    report = {
        "methodology": (
            "Streaming binary measurements (verified Rattle ELF and optional C -O2 references) "
            "include process startup and full stdin/stdout pipe I/O over identical 4096-byte "
            "input / 4096-byte output framing (repeats * 65,792 frames per trial, 1 warmup + "
            "N timed trials, env={}, full stdout & empty stderr validated after every trial "
            "outside the timer). Python float (1 warmup + 5 timed trials) and exact Fraction "
            "(1 warmup + 3 timed trials) time pure in-process evaluation over pre-unpacked "
            "65,792 frames with no IPC or struct packing."
        ),
        "elf_sha256": expected,
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "verified_rattle_elf": _time_stream_binary(exe, payload, expected_out, trials, strict_match=True),
    }

    gcc = shutil.which("gcc")
    if gcc:
        with TemporaryDirectory(prefix="snell_bench_c_") as tmp:
            tdir = Path(tmp)
            for label, code, strict in (
                ("c_o2_integer_stream", _C_REF_INT, True),
                ("c_o2_f64_stream", _C_REF_F64, False),
            ):
                src = tdir / f"{label}.c"
                bin_path = tdir / label
                src.write_text(code, encoding="utf-8")
                subprocess.run([gcc, "-O2", str(src), "-o", str(bin_path)], check=True)
                report[label] = _time_stream_binary(
                    bin_path, payload, expected_out, trials, strict_match=strict
                )

    unpacked = [struct.unpack_from("<BBBB", corpus["inp"], 4 * i) for i in range(n_corpus)]

    def _run_py_float():
        statuses = bytearray(n_corpus)
        for idx, (n1, n2, h1, r) in enumerate(unpacked):
            if n1 == 0 or n2 == 0 or r == 0 or h1 > r:
                statuses[idx] = 0
            else:
                statuses[idx] = 1 if (n1 * (h1 / r)) / n2 <= 1.0 else 2
        return statuses

    warm_f = _run_py_float()
    py_float_mismatches = sum(
        1 for idx, st in enumerate(warm_f) if st != corpus["out"][4 * idx]
    )
    py_float_times = []
    for _ in range(trials):
        t0 = time.perf_counter()
        got = _run_py_float()
        dt_s = time.perf_counter() - t0
        require(got == warm_f, "Non-deterministic Python float evaluation")
        py_float_times.append(dt_s)
    med_f = statistics.median(py_float_times)
    report["python_f64_in_process"] = {
        "frames_per_trial": n_corpus,
        "trials": trials,
        "median_ms": round(med_f * 1000.0, 3),
        "median_ns_per_frame": round(med_f * 1e9 / n_corpus, 2),
        "median_million_frames_per_sec": round(n_corpus / med_f / 1e6, 4),
        "critical_grazing_mismatches_in_corpus": py_float_mismatches,
        "evaluation_order": "(n1 * (h1 / r)) / n2",
    }

    def _run_py_fraction():
        out_status = bytearray(n_corpus)
        for idx, (n1, n2, h1, r) in enumerate(unpacked):
            st, _, _ = exact_snell_fraction(n1, n2, h1, r)
            out_status[idx] = st
        return out_status

    warm_q = _run_py_fraction()
    require(all(st == corpus["out"][4 * idx] for idx, st in enumerate(warm_q)),
            "Python Fraction warmup mismatch")
    py_frac_times = []
    for _ in range(min(3, trials)):
        t0 = time.perf_counter()
        got = _run_py_fraction()
        dt_s = time.perf_counter() - t0
        require(got == warm_q, "Python Fraction trial mismatch")
        py_frac_times.append(dt_s)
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
    parser.add_argument("executable", type=Path, help="Path to compiled snell_io ELF")
    parser.add_argument("--expected-sha256", required=True, help="Expected ELF SHA-256")
    parser.add_argument("--benchmark", action="store_true", help="Also run throughput benchmark")
    parser.add_argument("--repeats", type=int, default=10, help="Corpus repeats per benchmark trial")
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
