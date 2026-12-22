"""Exhaustive 4D grid, Boyle 1662 p. 60 table & boundary sweep, irregular-write pipe replay, and benchmark for Stage 3E boyle_io ELF.

Every frame is checked independently against Python `fractions.Fraction` exact Boyle
rational relations (|P2 - E*| <= E* / 80 and P1 < E* where E* = P1 * V1 / V2, without
pre-clearing denominators to 79/81). All checks use explicit runtime validation (no bare
`assert`) so behavior is identical under `python3 -O`.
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


# R. Boyle, A Defence of the Doctrine touching the Spring and Weight of the Air (1662),
# Part II, Chap. V, p. 60 Compression Table (transcribed verbatim from EEBO-TCP A28956 /
# contributions/boyle-source/condensation-table.json):
#   (A_divisions, printed_gauge_B16, printed_total_D16), with atmospheric C16 = 466 (29 1/8 in Hg).
# Note: 5 transcribed rows (A in {28, 17, 16, 15, 13}) have historical column-arithmetic
# discrepancies D16 != B16 + 466 (both transcribed D16 and reconstructed B16 + 466 pass 25/25
# within 1/80). Exact modern reciprocal proportion E* = P1*V1/V2 also differs slightly from
# Boyle's printed Column E (e.g. A=42 prints 33 1/7 vs exact 33 2/7).
BOYLE_1662_C16 = 466
BOYLE_1662_COMP_ROWS = (
    (48, 0, 466),
    (46, 23, 489),
    (44, 45, 511),
    (42, 70, 536),
    (40, 99, 565),
    (38, 126, 592),
    (36, 162, 628),
    (34, 200, 666),
    (32, 241, 707),
    (30, 287, 753),
    (28, 338, 805),
    (26, 403, 869),
    (24, 475, 941),
    (23, 515, 981),
    (22, 559, 1025),
    (21, 607, 1073),
    (20, 665, 1131),
    (19, 720, 1186),
    (18, 780, 1246),
    (17, 859, 1324),
    (16, 930, 1406),
    (15, 1023, 1490),
    (14, 1141, 1607),
    (13, 1259, 1724),
    (12, 1415, 1881),
)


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


def exact_boyle_fraction(p1: int, v1: int, p2: int, v2: int) -> tuple[int, int, int, int]:
    """Independent exact rational oracle for Boyle state pair (p1, v1, p2, v2) in u16^4.

    Evaluates E* = (P1 * V1) / V2, |P2 - E*| <= E* / 80, and P1 < E* directly in Q.
    Returns (status, comp, num, den).
    """
    if p1 == 0 or v1 == 0 or p2 == 0 or v2 == 0:
        return (0, 0, 0, 0)
    e_star = Fraction(p1 * v1, v2)
    within = abs(Fraction(p2) - e_star) <= e_star / 80
    status = 1 if within else 2
    comp = 1 if Fraction(p1) < e_star else 0
    return (status, comp, p1 * v1, v2)


def pack_input(p1: int, v1: int, p2: int, v2: int) -> bytes:
    return struct.pack("<HHHH", p1, v1, p2, v2)


def pack_output(status: int, comp: int, num: int, den: int) -> bytes:
    return struct.pack("<BBIH", status, comp, num, den)


def unpack_output(chunk: bytes) -> tuple[int, int, int, int]:
    require(len(chunk) == 8, "Expected 8-byte output frame")
    return struct.unpack("<BBIH", chunk)


def _extra_stress_frames() -> list[tuple[int, int, int, int]]:
    """Curated 256-frame Boyle 1662, exact 1/80 f64-boundary, and u32-overflow (>2^32) stress corpus."""
    frames: list[tuple[int, int, int, int]] = []
    # 1. All 25 Boyle 1662 p. 60 absolute-pressure rows (25 frames, all status=1):
    for a_div, _, d16 in BOYLE_1662_COMP_ROWS:
        frames.append((466, 48, d16, a_div))
    # 2. All 25 Boyle 1662 gauge-only rows B16 omitting C=466 (25 frames: row 0 -> status=0, rows 1..24 -> status=2):
    for a_div, b16, _ in BOYLE_1662_COMP_ROWS:
        frames.append((466, 48, b16, a_div))
    # 3. 100 exact 1/80 non-dyadic boundary frames (m = 1..50, v2 in {81, 79}) where exact Q
    #    has |P2 - E*| == E* / 80 (status=1), while IEEE-754 f64 fabs(p2 - e*) <= e* / 80.0
    #    misclassifies 60 frames as status=2:
    for m in range(1, 51):
        frames.append((80 * m, 1, m, 81))
        frames.append((80 * m, 1, m, 79))
    # 4. 80 large u16 x u16 frames where 81 * (p * v) > u32::MAX (4,294,967,295), triggering
    #    silent 32-bit wraparound in naive u32 tolerance checks:
    for i in range(40):
        p = 10000 + 1200 * i
        v = 6000 + 800 * i
        # Within tolerance (exact P1*V1 == P2*V2)
        frames.append((p, v, p, v))
        # Outside tolerance (+2.5%)
        p_out = min(65535, (p * 41) // 40)
        frames.append((p, v, p_out, v))
    # 5. 26 sharp boundary, extreme u16 max (65,535^2 = 4,294,836,225), and zero-guard frames:
    edges = [
        (466, 48, 666, 34),    # Boyle A=34 (+1.2339%, passes 1/80)
        (466, 48, 667, 34),    # Sharp upper rejection (+1.3859%, fails 1/80)
        (466, 48, 1490, 15),   # Boyle A=15 (-0.0805%, passes 1/80)
        (466, 48, 932, 24),    # Exact halving
        (466, 48, 1864, 12),   # Exact quartering
        (466, 48, 536, 42),    # Non-integer Column E* = 3728/7
        (65535, 65535, 65535, 65535),  # Max u32 pv = 4,294,836,225, 81*pv = 347,881,734,225
        (65535, 65535, 65535, 65534),  # Max compression within 1/80
        (65535, 65534, 65535, 65535),  # Max expansion within 1/80
        (65535, 65535, 60000, 65535),  # Max u32 pv outside tolerance
        (65535, 1, 65535, 1),
        (1, 65535, 1, 65535),
        (800, 100, 810, 100),  # Exact +1/80 boundary
        (800, 100, 811, 100),  # Just above +1/80
        (800, 100, 790, 100),  # Exact -1/80 boundary
        (800, 100, 789, 100),  # Just below -1/80
        (0, 48, 466, 48),      # p1 = 0
        (466, 0, 466, 48),     # v1 = 0
        (466, 48, 0, 48),      # p2 = 0 (gauge atmospheric row)
        (466, 48, 466, 0),     # v2 = 0
        (0, 0, 0, 0),
        (65535, 0, 65535, 65535),
        (65535, 65535, 0, 65535),
        (65535, 65535, 65535, 0),
        (10000, 6000, 10000, 6000),  # 81*6e7 = 4.86e9 > 2^32
        (10000, 6000, 10125, 6000),  # Exact +1/80 at u32-overflow scale
    ]
    frames.extend(edges)
    require(len(frames) == 256, f"Expected 256 stress frames, got {len(frames)}")
    return frames


def build_corpus() -> dict:
    """Build 65,792-frame corpus: exhaustive [0..15]^4 (65,536) + 256 Boyle/boundary/overflow frames."""
    inp = bytearray()
    out = bytearray()
    within = 0
    outside = 0
    invalid = 0
    comp_raises = 0

    def push(p1: int, v1: int, p2: int, v2: int):
        nonlocal within, outside, invalid, comp_raises
        inp.extend(pack_input(p1, v1, p2, v2))
        st, cp, num, den = exact_boyle_fraction(p1, v1, p2, v2)
        if st == 1:
            within += 1
        elif st == 2:
            outside += 1
        else:
            invalid += 1
        if cp == 1:
            comp_raises += 1
        out.extend(pack_output(st, cp, num, den))

    for p1 in range(16):
        for v1 in range(16):
            for p2 in range(16):
                for v2 in range(16):
                    push(p1, v1, p2, v2)

    for p1, v1, p2, v2 in _extra_stress_frames():
        push(p1, v1, p2, v2)

    frames = len(inp) // 8
    require(frames == 65792, f"Expected 65,792 corpus frames, got {frames}")
    require(len(out) == 8 * frames, "Output byte count mismatch")
    require(within + outside + invalid == frames, "Status partition mismatch")
    inp_bytes = bytes(inp)
    out_bytes = bytes(out)
    return {
        "frames": frames,
        "within_tol": within,
        "outside_tol": outside,
        "invalid": invalid,
        "compression_raises": comp_raises,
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
    """Feed bytes over an OS pipe using attempted irregular chunk sizes (covering 1..7 remainders)."""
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
    pattern = (1, 2, 3, 5, 7, 9, 13, 19, 4095, 1, 4097, 251)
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


def _boyle_1662_sweep_replay(exe: Path) -> dict:
    """Verify all 25 Boyle 1662 p. 60 absolute rows, 25 gauge-only rows, sharp A=34, and exact 1/80 boundaries."""
    # 1. All 25 Boyle 1662 absolute-pressure rows (466, 48, D16, A) -> 25/25 status=1
    abs_in = b"".join(pack_input(466, 48, d16, a_div) for a_div, _, d16 in BOYLE_1662_COMP_ROWS)
    res_abs = _run_elf(exe, abs_in)
    require(res_abs.returncode == 0 and res_abs.stderr == b"", "Boyle 1662 absolute sweep failed")
    require(len(res_abs.stdout) == 8 * 25, "Boyle absolute output length mismatch")
    abs_pass = 0
    comp_count = 0
    for idx, (a_div, _, d16) in enumerate(BOYLE_1662_COMP_ROWS):
        st, cp, num, den = unpack_output(res_abs.stdout[8 * idx : 8 * (idx + 1)])
        require(st == 1, f"Boyle row {idx} (A={a_div}, D16={d16}) expected status=1, got {st}")
        require(cp == (1 if a_div < 48 else 0), f"Boyle row {idx} comp mismatch")
        require((num, den) == (22368, a_div), f"Boyle row {idx} exact Column E* mismatch: {(num, den)}")
        abs_pass += 1
        comp_count += cp
    require(abs_pass == 25 and comp_count == 24, "Expected 25/25 Boyle rows passing and 24 compressed")

    # 2. All 25 Boyle 1662 gauge-only rows (466, 48, B16, A) -> 0/25 within tolerance (1 invalid + 24 outside)
    gauge_in = b"".join(pack_input(466, 48, b16, a_div) for a_div, b16, _ in BOYLE_1662_COMP_ROWS)
    res_gauge = _run_elf(exe, gauge_in)
    require(res_gauge.returncode == 0 and res_gauge.stderr == b"", "Boyle 1662 gauge sweep failed")
    require(len(res_gauge.stdout) == 8 * 25, "Boyle gauge output length mismatch")
    gauge_inv = 0
    gauge_out = 0
    for idx, (a_div, b16, _) in enumerate(BOYLE_1662_COMP_ROWS):
        st, cp, num, den = unpack_output(res_gauge.stdout[8 * idx : 8 * (idx + 1)])
        if b16 == 0:
            require((st, cp, num, den) == (0, 0, 0, 0), "Gauge row 0 (B=0) expected all zeros")
            gauge_inv += 1
        else:
            exp_cp = 1 if a_div < 48 else 0
            require((st, cp, num, den) == (2, exp_cp, 22368, a_div),
                    f"Gauge row {idx} (A={a_div}) mismatch: got {(st, cp, num, den)}")
            gauge_out += 1
    require(gauge_inv == 1 and gauge_out == 24, "Expected 0/25 gauge rows within tolerance")

    # 3. Sharp A=34 upper boundary + exact 1/80 f64-failing boundary + max u32 pv witnesses
    witnesses = [
        (466, 48, 666, 34, 1, 1, 22368, 34),           # A=34 observed (+1.2339%)
        (466, 48, 667, 34, 2, 1, 22368, 34),           # A=34 +1/16 in Hg (+1.3859%)
        (80, 1, 1, 81, 1, 0, 80, 81),                  # Exact +1/80 boundary (f64 fails!)
        (80, 1, 1, 79, 1, 0, 80, 79),                  # Exact -1/80 boundary (f64 fails!)
        (10000, 6000, 10000, 6000, 1, 0, 60000000, 6000),  # 81*6e7 > u32::MAX
        (65535, 65535, 65535, 65535, 1, 0, 4294836225, 65535),  # Max u16 x u16
    ]
    wit_in = b"".join(pack_input(*w[:4]) for w in witnesses)
    res_wit = _run_elf(exe, wit_in)
    require(res_wit.returncode == 0 and res_wit.stderr == b"", "Witness replay failed")
    require(len(res_wit.stdout) == 8 * len(witnesses), "Witness output length mismatch")
    for idx, w in enumerate(witnesses):
        got = unpack_output(res_wit.stdout[8 * idx : 8 * (idx + 1)])
        require(got == w[4:], f"Witness {idx} mismatch: got {got}, exp {w[4:]}")

    trace = sha256(res_abs.stdout + res_gauge.stdout + res_wit.stdout).hexdigest()
    return {
        "boyle_1662_abs_passed": abs_pass,
        "boyle_1662_abs_compressed": comp_count,
        "boyle_1662_gauge_passed": 0,
        "boyle_1662_gauge_invalid": gauge_inv,
        "boyle_1662_gauge_outside": gauge_out,
        "sharp_a34_666_pass_667_fail": True,
        "exact_1_80_f64_boundary_80_1_1_81_pass": True,
        "max_u16_pv_product": 4294836225,
        "trace_sha256": trace,
    }


def check(exe: Path, expected_elf_sha256: str | None = None) -> dict:
    """Replay exhaustive 4D Boyle corpus, irregular-write pipe, Boyle 1662 sweep, and 1..7 truncation/error cases."""
    _require_x86_64_avx2()
    require(exe.is_file() and not exe.is_symlink(), f"Refusing missing or symlink executable: {exe}")
    elf_hash = sha256(exe.read_bytes()).hexdigest()
    if expected_elf_sha256 is not None:
        require(elf_hash == expected_elf_sha256, f"ELF SHA-256 mismatch: {elf_hash}")

    trace = sha256()
    trace.update(b"boyle_io_stage3e_v1\x00")

    # 1. Exhaustive [0..15]^4 + 256 Boyle/boundary/overflow frames (65,792 total).
    corpus = build_corpus()
    res = _run_elf(exe, corpus["inp"])
    require(res.returncode == 0 and res.stderr == b"", f"Corpus replay failed: rc={res.returncode}")
    require(res.stdout == corpus["out"], "Corpus output mismatch against exact Fraction oracle")
    trace.update(b"corpus65792\x00" + sha256(res.stdout).digest())

    # 2. 10,000-frame OS pipe test (80,000 bytes spanning >19 internal 4,096-byte buffers).
    odd_frames = 10000
    odd_in = corpus["inp"][: 8 * odd_frames]
    odd_out = corpus["out"][: 8 * odd_frames]
    _run_odd_chunk_pipe(exe, odd_in, odd_out)
    trace.update(b"oddpipe10000\x00" + sha256(odd_out).digest())

    # 3. Boyle 1662 p. 60 absolute & gauge tables + sharp & extreme witnesses.
    sweep = _boyle_1662_sweep_replay(exe)
    trace.update(b"boyle_1662_sweep\x00" + bytes.fromhex(sweep["trace_sha256"]))

    # 4. Edge & truncation suite: empty stream, flagship frames, and ALL 1..7 dangling byte lengths.
    valid_frame = pack_input(466, 48, 666, 34)
    valid_out = pack_output(*exact_boyle_fraction(466, 48, 666, 34))
    max_frame = pack_input(65535, 65535, 65535, 65535)
    max_out = pack_output(*exact_boyle_fraction(65535, 65535, 65535, 65535))
    zero_frame = pack_input(466, 48, 0, 48)
    zero_out = pack_output(*exact_boyle_fraction(466, 48, 0, 48))
    edge_cases = [
        ("empty", b"", b"", 0),
        ("single_boyle_a34", valid_frame, valid_out, 0),
        ("single_u16_max", max_frame, max_out, 0),
        ("single_gauge_zero", zero_frame, zero_out, 0),
        ("two_mixed", valid_frame + max_frame, valid_out + max_out, 0),
    ]
    for rem_len in range(1, 8):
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
        "corpus_within_tol": corpus["within_tol"],
        "corpus_outside_tol": corpus["outside_tol"],
        "corpus_invalid": corpus["invalid"],
        "corpus_compression_raises": corpus["compression_raises"],
        "corpus_input_sha256": corpus["inp_sha256"],
        "corpus_output_sha256": corpus["out_sha256"],
        "odd_pipe_frames": odd_frames,
        "boyle_1662_sweep": sweep,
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
    uint8_t out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 8;
        size_t consumed = 8 * frames;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; i++) {
            size_t p = 8 * i;
            uint16_t p1 = (uint16_t)(in_buf[p] | ((uint16_t)in_buf[p + 1] << 8));
            uint16_t v1 = (uint16_t)(in_buf[p + 2] | ((uint16_t)in_buf[p + 3] << 8));
            uint16_t p2 = (uint16_t)(in_buf[p + 4] | ((uint16_t)in_buf[p + 5] << 8));
            uint16_t v2 = (uint16_t)(in_buf[p + 6] | ((uint16_t)in_buf[p + 7] << 8));
            uint8_t st = 0, cp = 0;
            uint32_t num = 0;
            uint16_t den = 0;
            if (p1 && v1 && p2 && v2) {
                uint64_t pv1 = (uint64_t)p1 * (uint64_t)v1;
                uint64_t pv2 = (uint64_t)p2 * (uint64_t)v2;
                st = (79ULL * pv1 <= 80ULL * pv2 && 80ULL * pv2 <= 81ULL * pv1) ? 1 : 2;
                cp = (v2 < v1) ? 1 : 0;
                num = (uint32_t)pv1;
                den = v2;
            }
            out_buf[p] = st;
            out_buf[p + 1] = cp;
            out_buf[p + 2] = (uint8_t)(num & 0xFFu);
            out_buf[p + 3] = (uint8_t)((num >> 8) & 0xFFu);
            out_buf[p + 4] = (uint8_t)((num >> 16) & 0xFFu);
            out_buf[p + 5] = (uint8_t)((num >> 24) & 0xFFu);
            out_buf[p + 6] = (uint8_t)(den & 0xFFu);
            out_buf[p + 7] = (uint8_t)((den >> 8) & 0xFFu);
        }
        if (frames > 0 && write_all(out_buf, consumed) != 0) return 2;
        for (size_t i = 0; i < rem; i++) in_buf[i] = in_buf[consumed + i];
        carry = rem;
    }
}
"""

C_REF_U32_TOL_SOURCE = r"""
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
    uint8_t out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 8;
        size_t consumed = 8 * frames;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; i++) {
            size_t p = 8 * i;
            uint16_t p1 = (uint16_t)(in_buf[p] | ((uint16_t)in_buf[p + 1] << 8));
            uint16_t v1 = (uint16_t)(in_buf[p + 2] | ((uint16_t)in_buf[p + 3] << 8));
            uint16_t p2 = (uint16_t)(in_buf[p + 4] | ((uint16_t)in_buf[p + 5] << 8));
            uint16_t v2 = (uint16_t)(in_buf[p + 6] | ((uint16_t)in_buf[p + 7] << 8));
            uint8_t st = 0, cp = 0;
            uint32_t num = 0;
            uint16_t den = 0;
            if (p1 && v1 && p2 && v2) {
                uint32_t pv1 = (uint32_t)p1 * (uint32_t)v1;
                uint32_t pv2 = (uint32_t)p2 * (uint32_t)v2;
                st = (79u * pv1 <= 80u * pv2 && 80u * pv2 <= 81u * pv1) ? 1 : 2;
                cp = (v2 < v1) ? 1 : 0;
                num = pv1;
                den = v2;
            }
            out_buf[p] = st;
            out_buf[p + 1] = cp;
            out_buf[p + 2] = (uint8_t)(num & 0xFFu);
            out_buf[p + 3] = (uint8_t)((num >> 8) & 0xFFu);
            out_buf[p + 4] = (uint8_t)((num >> 16) & 0xFFu);
            out_buf[p + 5] = (uint8_t)((num >> 24) & 0xFFu);
            out_buf[p + 6] = (uint8_t)(den & 0xFFu);
            out_buf[p + 7] = (uint8_t)((den >> 8) & 0xFFu);
        }
        if (frames > 0 && write_all(out_buf, consumed) != 0) return 2;
        for (size_t i = 0; i < rem; i++) in_buf[i] = in_buf[consumed + i];
        carry = rem;
    }
}
"""

C_REF_F64_SOURCE = r"""
#include <math.h>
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
    uint8_t out_buf[4096];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 8;
        size_t consumed = 8 * frames;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; i++) {
            size_t p = 8 * i;
            uint16_t p1 = (uint16_t)(in_buf[p] | ((uint16_t)in_buf[p + 1] << 8));
            uint16_t v1 = (uint16_t)(in_buf[p + 2] | ((uint16_t)in_buf[p + 3] << 8));
            uint16_t p2 = (uint16_t)(in_buf[p + 4] | ((uint16_t)in_buf[p + 5] << 8));
            uint16_t v2 = (uint16_t)(in_buf[p + 6] | ((uint16_t)in_buf[p + 7] << 8));
            uint8_t st = 0, cp = 0;
            uint32_t num = 0;
            uint16_t den = 0;
            if (p1 && v1 && p2 && v2) {
                double e_star = ((double)p1 * (double)v1) / (double)v2;
                st = (fabs((double)p2 - e_star) <= e_star / 80.0) ? 1 : 2;
                cp = ((double)p1 < e_star) ? 1 : 0;
                num = (uint32_t)p1 * (uint32_t)v1;
                den = v2;
            }
            out_buf[p] = st;
            out_buf[p + 1] = cp;
            out_buf[p + 2] = (uint8_t)(num & 0xFFu);
            out_buf[p + 3] = (uint8_t)((num >> 8) & 0xFFu);
            out_buf[p + 4] = (uint8_t)((num >> 16) & 0xFFu);
            out_buf[p + 5] = (uint8_t)((num >> 24) & 0xFFu);
            out_buf[p + 6] = (uint8_t)(den & 0xFFu);
            out_buf[p + 7] = (uint8_t)((den >> 8) & 0xFFu);
        }
        if (frames > 0 && write_all(out_buf, consumed) != 0) return 2;
        for (size_t i = 0; i < rem; i++) in_buf[i] = in_buf[consumed + i];
        carry = rem;
    }
}
"""


def _count_frame_mismatches(actual: bytes, expected: bytes) -> int:
    if actual == expected:
        return 0
    mismatches = 0
    for pos in range(0, len(expected), 8):
        if actual[pos : pos + 8] != expected[pos : pos + 8]:
            mismatches += 1
    return mismatches


def _expected_u32_tol_stream(inp: bytes) -> tuple[bytes, int]:
    """Build exact expected output stream for wrapping 32-bit tolerance C reference."""
    out = bytearray()
    overflowed = 0
    for p1, v1, p2, v2 in struct.iter_unpack("<HHHH", inp):
        if p1 == 0 or v1 == 0 or p2 == 0 or v2 == 0:
            out.extend(pack_output(0, 0, 0, 0))
            continue
        pv1 = p1 * v1
        pv2 = p2 * v2
        if 81 * pv1 >= (1 << 32) or 80 * pv2 >= (1 << 32):
            overflowed += 1
        u32_pv1 = pv1 & 0xFFFFFFFF
        u32_pv2 = pv2 & 0xFFFFFFFF
        lhs = (79 * u32_pv1) & 0xFFFFFFFF
        mid = (80 * u32_pv2) & 0xFFFFFFFF
        rhs = (81 * u32_pv1) & 0xFFFFFFFF
        st = 1 if (lhs <= mid and mid <= rhs) else 2
        cp = 1 if v2 < v1 else 0
        out.extend(pack_output(st, cp, u32_pv1, v2))
    return bytes(out), overflowed


def _expected_f64_stream(inp: bytes) -> bytes:
    """Build exact expected output stream for IEEE-754 binary64 C reference."""
    out = bytearray()
    for p1, v1, p2, v2 in struct.iter_unpack("<HHHH", inp):
        if p1 == 0 or v1 == 0 or p2 == 0 or v2 == 0:
            out.extend(pack_output(0, 0, 0, 0))
            continue
        e_star = (float(p1) * float(v1)) / float(v2)
        st = 1 if abs(float(p2) - e_star) <= e_star / 80.0 else 2
        cp = 1 if float(p1) < e_star else 0
        out.extend(pack_output(st, cp, p1 * v1, v2))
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
    frames = len(payload) // 8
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
    """Measure end-to-end streaming throughput against C -O2 (u64, u32-overflow, f64) and Python float/Fraction."""
    _require_x86_64_avx2()
    require(exe.is_file() and not exe.is_symlink(), f"Missing executable: {exe}")
    elf_hash = sha256(exe.read_bytes()).hexdigest()
    if expected_elf_sha256 is not None:
        require(elf_hash == expected_elf_sha256, "ELF SHA-256 mismatch before benchmark")

    corpus = build_corpus()
    payload = corpus["inp"] * repeats
    expected = corpus["out"] * repeats
    exp_u32_one, ovf_one = _expected_u32_tol_stream(corpus["inp"])
    exp_f64_one = _expected_f64_stream(corpus["inp"])
    expected_u32 = exp_u32_one * repeats
    expected_f64 = exp_f64_one * repeats
    u32_mis_one = _count_frame_mismatches(exp_u32_one, corpus["out"])
    f64_mis_one = _count_frame_mismatches(exp_f64_one, corpus["out"])
    require(ovf_one == 86 and u32_mis_one == 25 and f64_mis_one == 60,
            f"Unexpected reference mismatch counts: ovf={ovf_one}, u32={u32_mis_one}, f64={f64_mis_one}")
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
            "4096-byte output framing (repeats * 65,792 frames per trial, 1 warmup + N timed trials, "
            "env={}, exact full stdout & empty stderr validated after every trial outside the timer). "
            "Python float (1 warmup + 5 timed trials) and exact Fraction (1 warmup + 3 timed trials) "
            "time pure in-process 4-field tuple evaluation (status, comp, num, den) over pre-unpacked "
            "65,792 frames without 8-byte binary serialization or IPC."
        ),
        "verified_rattle_elf": rattle_stats,
    }

    cc = shutil.which("gcc") or shutil.which("cc")
    if cc is not None:
        with TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            for name, src_code, want_stream, exp_mis, mis_key in (
                ("c_o2_u64_stream", C_REF_U64_SOURCE, expected, 0, None),
                ("c_o2_u32_tol_stream", C_REF_U32_TOL_SOURCE, expected_u32, u32_mis_one * repeats,
                 "u32_tol_overflow_misclassifications_in_trial"),
                ("c_o2_f64_stream", C_REF_F64_SOURCE, expected_f64, f64_mis_one * repeats,
                 "f64_exact_boundary_mismatches_in_trial"),
            ):
                src = tdir / f"{name}.c"
                bin_p = tdir / name
                src.write_text(src_code, encoding="utf-8")
                subprocess.run([cc, "-O2", str(src), "-o", str(bin_p)], check=True)
                stats, mis = _time_stream_binary(
                    bin_p, payload, expected, trials, trial_expected=want_stream
                )
                require(mis == exp_mis, f"{name} expected {exp_mis} mismatches, got {mis}")
                if mis_key is not None:
                    stats[mis_key] = mis
                if name == "c_o2_u32_tol_stream":
                    stats["u32_tol_overflowed_frames_in_trial"] = ovf_one * repeats
                out[name] = stats

    quads = list(struct.iter_unpack("<HHHH", corpus["inp"]))
    exact_tuples = [unpack_output(corpus["out"][8 * i : 8 * (i + 1)]) for i in range(frames_one)]
    f64_tuples = [unpack_output(exp_f64_one[8 * i : 8 * (i + 1)]) for i in range(frames_one)]

    def py_f64_run():
        res = [None] * frames_one
        for idx, (p1, v1, p2, v2) in enumerate(quads):
            if p1 == 0 or v1 == 0 or p2 == 0 or v2 == 0:
                res[idx] = (0, 0, 0, 0)
            else:
                e_star = (float(p1) * float(v1)) / float(v2)
                st = 1 if abs(float(p2) - e_star) <= e_star / 80.0 else 2
                cp = 1 if float(p1) < e_star else 0
                res[idx] = (st, cp, p1 * v1, v2)
        return res

    warm_f64 = py_f64_run()
    require(warm_f64 == f64_tuples, "Python f64 warmup differed from expected f64 tuples")
    f64_mis = sum(1 for a, b in zip(warm_f64, exact_tuples) if a != b)
    require(f64_mis == 60, f"Expected 60 Python f64 mismatches, got {f64_mis}")
    f64_samples = []
    for _ in range(trials):
        t0 = time.perf_counter()
        got = py_f64_run()
        f64_samples.append(time.perf_counter() - t0)
        require(got == f64_tuples, "Python f64 trial differed from expected f64 tuples")
    f64_med = statistics.median(f64_samples)
    out["python_f64_in_process"] = {
        "trials": trials,
        "frames_per_trial": frames_one,
        "median_ms": round(f64_med * 1000.0, 3),
        "median_ns_per_frame": round((f64_med / frames_one) * 1e9, 2),
        "median_million_frames_per_sec": round((frames_one / f64_med) / 1e6, 4),
        "f64_exact_boundary_mismatches_in_corpus": f64_mis,
        "evaluation_formula": "abs(p2 - (p1 * v1) / v2) <= ((p1 * v1) / v2) / 80.0",
        "workload": "in-process 4-field tuple evaluation (status, comp, num, den), no binary packing or IPC",
    }

    def py_frac_run():
        res = [None] * frames_one
        for idx, (p1, v1, p2, v2) in enumerate(quads):
            res[idx] = exact_boyle_fraction(p1, v1, p2, v2)
        return res

    warm_frac = py_frac_run()
    require(warm_frac == exact_tuples, "Python Fraction warmup mismatch vs exact oracle")
    frac_samples = []
    for _ in range(3):
        t0 = time.perf_counter()
        got = py_frac_run()
        frac_samples.append(time.perf_counter() - t0)
        require(got == exact_tuples, "Python Fraction trial mismatch vs exact oracle")
    frac_med = statistics.median(frac_samples)
    out["python_fraction_in_process"] = {
        "trials": 3,
        "frames_per_trial": frames_one,
        "median_ms": round(frac_med * 1000.0, 3),
        "median_ns_per_frame": round((frac_med / frames_one) * 1e9, 2),
        "median_million_frames_per_sec": round((frames_one / frac_med) / 1e6, 5),
        "workload": "in-process 4-field tuple evaluation (status, comp, num, den), no binary packing or IPC",
    }

    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Path to boyle_io ELF executable")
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
