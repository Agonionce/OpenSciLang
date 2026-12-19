"""Exhaustive 65,536-pair replay and honest throughput benchmark for the Stage 3 velocity_io ELF.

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
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time


def require(ok, reason):
    """Explicit runtime check immune to `python3 -O`."""
    if not ok:
        raise ValueError(reason)


def exact_all_pairs_oracle():
    """Evaluate Einstein (1905/1920 §5) collinear addition exactly in Q for all 65,536 pairs."""
    inp = bytearray(131072)
    out = bytearray(131072)
    hits = 0
    idx = 0
    for p in range(256):
        a = Fraction(p, 256)
        for q in range(256):
            b = Fraction(q, 256)
            g = a + b
            e = (a + b) / (1 + a * b)
            inp[idx] = p
            inp[idx + 1] = q
            if abs(g - e) <= e / 1000:
                out[idx] = 1
                out[idx + 1] = p + q
                hits += 1
            else:
                out[idx] = 0
                out[idx + 1] = 0
            idx += 2
    require(hits == 795, f"Unexpected accepted pair count: {hits}")
    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return inp_bytes, out_bytes, sha256(out_bytes).hexdigest()


def _run_odd_chunk_pipe(exe: Path, inp_bytes: bytes, expected_out: bytes):
    """Feed bytes over a real OS pipe in odd-sized chunks to exercise cross-read carry=1."""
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
    # Odd chunk sizes including 1, 3, 5, 4095, 4097 force odd-byte carry across read() calls.
    pattern = (1, 3, 5, 17, 4095, 1, 4097, 255)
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


def check(exe: Path, expected: str):
    """Replay all 65,536 pairs, odd-chunk pipe carry, flagship frames, and error edge cases."""
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable digest")

    inp_all, out_all, all_pairs_sha256 = exact_all_pairs_oracle()
    trace = sha256()

    # 1. Exhaustive 65,536-pair single-stream execution.
    proc_all = subprocess.run([exe], input=inp_all, capture_output=True, env={}, timeout=15)
    require(proc_all.returncode == 0 and proc_all.stderr == b"",
            f"All-pairs run failed: rc={proc_all.returncode}")
    require(proc_all.stdout == out_all, "All-pairs output mismatch against exact Fraction oracle")
    trace.update(b"all65536\x00" + proc_all.stdout)

    # 2. Odd-chunk pipe replay (exercises carry=1 across partial read() boundaries).
    odd_slice_in = inp_all[:20000]  # 10,000 pairs spanning multiple 4096-byte chunks
    odd_slice_out = out_all[:20000]
    _run_odd_chunk_pipe(exe, odd_slice_in, odd_slice_out)
    trace.update(b"oddpipe10000\x00" + sha256(odd_slice_out).digest())

    # 3. Single-frame flagship cases, empty stream, and truncated odd-byte frames.
    def test_case(tag: bytes, frame: bytes, exp_code: int, exp_out: bytes):
        proc = subprocess.run([exe], input=frame, capture_output=True, env={}, timeout=5)
        require((proc.returncode, proc.stdout, proc.stderr) == (exp_code, exp_out, b""),
                f"Unexpected result for {tag!r}: rc={proc.returncode} out={proc.stdout.hex()}")
        trace.update(tag + bytes([len(frame)]) + frame + bytes([exp_code]) + proc.stdout)

    single_cases = (
        (b"empty", b"", 0, b""),
        (b"origin", bytes((0, 0)), 0, bytes((1, 0))),
        (b"pass_5_13", bytes((5, 13)), 0, bytes((1, 18))),
        (b"pass_1_65", bytes((1, 65)), 0, bytes((1, 66))),
        (b"fail_6_11", bytes((6, 11)), 0, bytes((0, 0))),
        (b"fail_1_66", bytes((1, 66)), 0, bytes((0, 0))),
        (b"fail_192_192", bytes((192, 192)), 0, bytes((0, 0))),
        (b"fail_255_255", bytes((255, 255)), 0, bytes((0, 0))),
        (b"trunc_1", bytes((5,)), 1, b""),
        (b"trunc_3", bytes((5, 13, 6)), 1, bytes((1, 18))),
    )
    for tag, frame, code, expected_out in single_cases:
        test_case(tag, frame, code, expected_out)

    # 4. Write failure on /dev/full -> exit 2, empty stderr.
    with open("/dev/full", "wb", buffering=0) as sink:
        proc_full = subprocess.run([exe], input=bytes((5, 13)), stdout=sink,
                                   stderr=subprocess.PIPE, env={}, timeout=5)
    require(proc_full.returncode == 2 and not proc_full.stderr,
            f"Expected write error exit 2, got {proc_full.returncode}")
    trace.update(b"full\x02")

    require(sha256(exe.read_bytes()).hexdigest() == expected, "Executable changed during replay")
    return {
        "all_pairs_count": 65536,
        "all_pairs_accepted": 795,
        "all_pairs_output_sha256": all_pairs_sha256,
        "odd_pipe_pairs": 10000,
        "single_and_edge_cases": len(single_cases),
        "write_error_cases": 1,
        "transcript_sha256": trace.hexdigest(),
        "elf_sha256": expected,
    }


_C_REF_INT = r"""
#include <unistd.h>
#include <stdint.h>
int main(void) {
    uint8_t in_buf[4096], out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t even = (total / 2) * 2;
        for (size_t i = 0; i < even; i += 2) {
            uint16_t p = in_buf[i], q = in_buf[i + 1];
            if (p == 0 || q == 0 || (uint16_t)(p * q) <= 65u) {
                out_buf[i] = 1;
                out_buf[i + 1] = (uint8_t)(p + q);
            } else {
                out_buf[i] = 0;
                out_buf[i + 1] = 0;
            }
        }
        size_t off = 0;
        while (off < even) {
            ssize_t w = write(1, out_buf + off, even - off);
            if (w <= 0) return 2;
            off += (size_t)w;
        }
        if (even < total) { in_buf[0] = in_buf[even]; carry = 1; } else { carry = 0; }
    }
}
"""

_C_REF_F64 = r"""
#include <unistd.h>
#include <stdint.h>
#include <math.h>
int main(void) {
    uint8_t in_buf[4096], out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t even = (total / 2) * 2;
        for (size_t i = 0; i < even; i += 2) {
            double a = (double)in_buf[i] / 256.0;
            double b = (double)in_buf[i + 1] / 256.0;
            double g = a + b;
            double e = (a + b) / (1.0 + a * b);
            if (fabs(g - e) <= e * 0.001) {
                out_buf[i] = 1;
                out_buf[i + 1] = (uint8_t)(in_buf[i] + in_buf[i + 1]);
            } else {
                out_buf[i] = 0;
                out_buf[i + 1] = 0;
            }
        }
        size_t off = 0;
        while (off < even) {
            ssize_t w = write(1, out_buf + off, even - off);
            if (w <= 0) return 2;
            off += (size_t)w;
        }
        if (even < total) { in_buf[0] = in_buf[even]; carry = 1; } else { carry = 0; }
    }
}
"""


def _time_stream_binary(exe: Path, payload: bytes, expected_out: bytes, trials: int):
    # Warmup
    p = subprocess.run([exe], input=payload, capture_output=True, env={}, timeout=30)
    require(p.returncode == 0 and p.stdout == expected_out and not p.stderr,
            f"Benchmark correctness mismatch on {exe.name}")
    times = []
    for _ in range(trials):
        t0 = time.perf_counter()
        p = subprocess.run([exe], input=payload, capture_output=True, env={}, timeout=30)
        dt = time.perf_counter() - t0
        require(p.returncode == 0 and len(p.stdout) == len(expected_out), "Benchmark run failed")
        times.append(dt)
    pairs = len(payload) // 2
    med = statistics.median(times)
    return {
        "pairs_per_trial": pairs,
        "trials": trials,
        "median_ms": round(med * 1000.0, 3),
        "min_ms": round(min(times) * 1000.0, 3),
        "max_ms": round(max(times) * 1000.0, 3),
        "median_ns_per_pair": round(med * 1e9 / pairs, 2),
        "median_million_pairs_per_sec": round(pairs / med / 1e6, 2),
    }


def benchmark(exe: Path, expected: str, repeats: int = 50, trials: int = 5):
    """Measure verified ELF throughput vs C -O2 integer/f64 streams and Python float/Fraction."""
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable digest")
    inp_65k, out_65k, _ = exact_all_pairs_oracle()
    payload = inp_65k * repeats
    expected_out = out_65k * repeats

    report = {
        "methodology": (
            "Streaming binary measurements (verified Rattle ELF and optional C -O2 references) "
            "include process startup and full stdin/stdout pipe I/O over identical 4096-byte "
            "chunk framing (repeats * 65,536 pairs per trial, 1 warmup + N timed trials, env={}). "
            "Python float and exact Fraction timings run in-process over 65,536 pairs with no IPC."
        ),
        "elf_sha256": expected,
        "platform_release": platform.release(),
        "machine": platform.machine(),
        "verified_rattle_elf": _time_stream_binary(exe, payload, expected_out, trials),
    }

    gcc = shutil.which("gcc")
    if gcc:
        with TemporaryDirectory(prefix="vel_bench_c_") as tmp:
            tdir = Path(tmp)
            for label, code in (("c_o2_integer_stream", _C_REF_INT),
                                ("c_o2_f64_stream", _C_REF_F64)):
                src = tdir / f"{label}.c"
                bin_path = tdir / label
                src.write_text(code, encoding="utf-8")
                subprocess.run([gcc, "-O2", str(src), "-o", str(bin_path)], check=True)
                report[label] = _time_stream_binary(bin_path, payload, expected_out, trials)

    # In-process Python float reference (65,536 pairs)
    py_float_times = []
    for _ in range(trials):
        t0 = time.perf_counter()
        hits = 0
        for p in range(256):
            a = p / 256.0
            for q in range(256):
                b = q / 256.0
                g = a + b
                e = (a + b) / (1.0 + a * b)
                if abs(g - e) <= e * 0.001:
                    hits += 1
        dt = time.perf_counter() - t0
        require(hits == 795, f"Python float hits mismatch: {hits}")
        py_float_times.append(dt)
    med_f = statistics.median(py_float_times)
    report["python_f64_in_process"] = {
        "pairs_per_trial": 65536,
        "trials": trials,
        "median_ms": round(med_f * 1000.0, 3),
        "median_ns_per_pair": round(med_f * 1e9 / 65536, 2),
        "median_million_pairs_per_sec": round(65536 / med_f / 1e6, 4),
    }

    # In-process Python exact Fraction reference (65,536 pairs, 3 trials)
    py_frac_times = []
    for _ in range(min(3, trials)):
        t0 = time.perf_counter()
        exact_all_pairs_oracle()
        py_frac_times.append(time.perf_counter() - t0)
    med_q = statistics.median(py_frac_times)
    report["python_fraction_in_process"] = {
        "pairs_per_trial": 65536,
        "trials": len(py_frac_times),
        "median_ms": round(med_q * 1000.0, 3),
        "median_ns_per_pair": round(med_q * 1e9 / 65536, 2),
        "median_million_pairs_per_sec": round(65536 / med_q / 1e6, 5),
    }
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Path to compiled velocity_io ELF")
    parser.add_argument("--expected-sha256", required=True, help="Expected ELF SHA-256")
    parser.add_argument("--benchmark", action="store_true", help="Also run throughput benchmark")
    parser.add_argument("--repeats", type=int, default=50, help="65,536-pair repeats per benchmark trial")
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
