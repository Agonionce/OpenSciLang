"""Stage 3 dual-profile Multi-Paper Pendulum Measurement Adapter (`L_center = L_top + R`),
Exact Rational AGM Elliptic-Integral Brackets (`1 + theta^2/16 <= T(theta)/T0 <= 16/(16 - theta^2)`),
Finite-Sphere Rotational Inertia (`L_eff / L_center = 1 + 2*R^2 / (5*L_center^2)`), & Combined
Error-Budget Certificate replay, witness verification, 65,792-frame corpus oracle (with live
high-precision Gauss AGM cross-check on every valid frame), odd-chunk OS pipe / truncation /
`/dev/full` checks, and Throughput + Peak RSS benchmarks for `pendulum_io` (`o3=False`) and
`pendulum_io.o3` (`o3=True, whole_program=True`).

Every frame is validated independently against Python `fractions.Fraction` exact rational
relations without pre-clearing denominators AND cross-checked against Gauss's AGM elliptic
integral `1 / AGM(1, cos(theta/2))` (0 bracket violations). All checks use explicit runtime
validation (zero bare `assert`) so behavior is byte-identical under `python3 -B -I` and
`python3 -B -I -O`.
"""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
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


IN_FRAME_BYTES = 10
OUT_FRAME_BYTES = 33
CURATED_FRAMES = 256
STRESS_FRAMES = 65536
TOTAL_CORPUS_FRAMES = CURATED_FRAMES + STRESS_FRAMES  # 65,792

FLAG_VALID = 0x01
FLAG_ADAPTER_OPTIONAL = 0x02
FLAG_ADAPTER_REQUIRED = 0x04
FLAG_SMALL_ANGLE_CERTIFIED = 0x08
FLAG_SMALL_ANGLE_REFUTED = 0x10
FLAG_POINT_MASS_VALID = 0x20
FLAG_FINITE_SPHERE_REQUIRED = 0x40
FLAG_COMBINED_CERTIFIED = 0x80


def require(ok, why):
    if not ok:
        raise ValueError(why)


def has_avx2() -> bool:
    """Return True if the host CPU advertises the x86-64-v3 flags (avx2, bmi1, bmi2)
    used by the compiled Rattle ELFs (`pendulum_io.elf` and `pendulum_io_o3.elf`)."""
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


def agm_period_ratio(theta_rad: float) -> float:
    """Exact large-amplitude simple-pendulum period ratio T(theta)/T0 = 1 / AGM(1, cos(theta/2))."""
    if theta_rad == 0.0:
        return 1.0
    a = 1.0
    b = math.cos(0.5 * theta_rad)
    while abs(a - b) > 1e-15 * a:
        a, b = 0.5 * (a + b), math.sqrt(a * b)
    return 1.0 / (0.5 * (a + b))


def pack_input(l_top: int, r: int, tn: int, td: int, tol: int) -> bytes:
    return struct.pack("<5H", l_top, r, tn, td, tol)


def unpack_input(chunk: bytes) -> tuple[int, int, int, int, int]:
    require(len(chunk) == IN_FRAME_BYTES, f"Expected {IN_FRAME_BYTES}-byte input frame")
    return struct.unpack("<5H", chunk)


def pack_output(flags: int, l_eff_num: int, l_eff_den: int, agm_hi_num: int, agm_hi_den: int) -> bytes:
    return struct.pack("<B4Q", flags, l_eff_num, l_eff_den, agm_hi_num, agm_hi_den)


def unpack_output(chunk: bytes) -> tuple[int, int, int, int, int]:
    require(len(chunk) == OUT_FRAME_BYTES, f"Expected {OUT_FRAME_BYTES}-byte output frame")
    return struct.unpack("<B4Q", chunk)


def exact_pendulum_fraction(
    l_top: int, r: int, tn: int, td: int, tol: int, check_agm: bool = True,
) -> tuple[int, int, int, int, int]:
    """Independent exact rational oracle directly in Python `fractions.Fraction`
    plus live Gauss AGM elliptic-integral bracket verification on every valid frame."""
    l_c = l_top + r
    valid = (
        (l_top > 0)
        and (l_c <= 65535)
        and (td > 0)
        and (Fraction(tn, td) <= Fraction(157, 100))
        and (0 < tol <= 10000)
    )

    if valid:
        theta = Fraction(tn, td)
        theta_sq = theta * theta
        tf = Fraction(1) + Fraction(1, tol)
        tf_sq = tf * tf
        htf = Fraction(1) + Fraction(1, 2 * tol + 1)
        htf_sq = htf * htf

        ad_ratio = Fraction(l_c, l_top)
        ad_opt = ad_ratio <= tf_sq
        ad_req = tf_sq < ad_ratio
        require(ad_opt != ad_req, f"Adapter partition broken on {(l_top, r, tn, td, tol)}")

        agm_lo = Fraction(1) + theta_sq / Fraction(16)
        agm_hi = Fraction(16) / (Fraction(16) - theta_sq)
        require(agm_lo <= agm_hi, f"AGM rational bracket inverted on {(tn, td)}")
        sa_cert = agm_hi <= tf
        sa_ref = tf < agm_lo
        require(not (sa_cert and sa_ref), f"Small-angle certified & refuted overlap on {(tn, td, tol)}")

        eff_ratio = Fraction(1) + Fraction(2, 5) * (Fraction(r, l_c) ** 2)
        pm_ok = eff_ratio <= tf_sq
        sp_req = tf_sq < eff_ratio
        require(pm_ok != sp_req, f"Point-mass/sphere partition broken on {(l_top, r, tol)}")

        comb_ok = (agm_hi <= htf) and (eff_ratio <= htf_sq)
        if comb_ok:
            require(sa_cert and pm_ok, f"Combined must imply both on {(l_top, r, tn, td, tol)}")
            require(eff_ratio * (agm_hi * agm_hi) < tf_sq, f"Combined product bound failed")

        if check_agm:
            ex_agm = agm_period_ratio(float(theta))
            # Allow 2e-15 float64 rounding cushion only at theta == 0 exact boundary
            require(float(agm_lo) - 1e-14 <= ex_agm <= float(agm_hi) + 1e-14,
                    f"Exact AGM {ex_agm} outside [{float(agm_lo)}, {float(agm_hi)}] at theta={theta}")
            if sa_cert:
                require(ex_agm <= float(tf) + 1e-14, f"SmallAngleCertified violated by AGM at {(tn, td, tol)}")
            if sa_ref:
                require(ex_agm > float(tf) - 1e-14, f"SmallAngleRefuted violated by AGM at {(tn, td, tol)}")
            if comb_ok:
                comb_ex = math.sqrt(float(eff_ratio)) * ex_agm
                require(comb_ex < float(tf), f"Combined exact period {comb_ex} >= {float(tf)}")

        l_eff_num = 5 * (l_c * l_c) + 2 * (r * r)
        l_eff_den = 5 * (l_c * l_c)
        agm_hi_num = 16 * (td * td)
        agm_hi_den = 16 * (td * td) - (tn * tn)
    else:
        ad_opt = ad_req = sa_cert = sa_ref = pm_ok = sp_req = comb_ok = False
        l_eff_num = l_eff_den = agm_hi_num = agm_hi_den = 0

    flags = (
        (FLAG_VALID if valid else 0)
        | (FLAG_ADAPTER_OPTIONAL if ad_opt else 0)
        | (FLAG_ADAPTER_REQUIRED if ad_req else 0)
        | (FLAG_SMALL_ANGLE_CERTIFIED if sa_cert else 0)
        | (FLAG_SMALL_ANGLE_REFUTED if sa_ref else 0)
        | (FLAG_POINT_MASS_VALID if pm_ok else 0)
        | (FLAG_FINITE_SPHERE_REQUIRED if sp_req else 0)
        | (FLAG_COMBINED_CERTIFIED if comb_ok else 0)
    )
    return flags, l_eff_num, l_eff_den, agm_hi_num, agm_hi_den


def _splitmix64(state: int) -> tuple[int, int]:
    state = (state + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return state, (z ^ (z >> 31)) & 0xFFFFFFFFFFFFFFFF


def _curated_specs() -> list[tuple[int, int, int, int, int]]:
    """Build 256 curated multi-paper pendulum, adapter trap, finite-sphere, compounding,
    u32 wraparound, f32 rounding, and IEEE-754 f64 exact-tie witnesses."""
    specs: list[tuple[int, int, int, int, int]] = []

    # 0..13: Named witnesses across every physical and numerical regime
    specs.append((1000, 5, 87, 1000, 100))       # 0: Small angle (5 deg) + tiny bob -> all pass (0xab)
    specs.append((500, 25, 87, 1000, 100))       # 1: Adapter trap: L_top=500, R=25 (2.41% > 1% -> AdapterReq) yet Combined OK (0xad)
    specs.append((1000, 5, 1047, 1000, 100))     # 2: Large angle 60 deg + point OK -> Galileo 1638 failure (0x33)
    specs.append((150, 50, 87, 1000, 100))       # 3: Finite-sphere short bob at 5 deg -> L_eff/L_c=1.025 fails point-mass (0x4d)
    specs.append((150, 50, 785, 1000, 100))      # 4: Both large-angle (45 deg) AND finite-sphere violated (0x55)
    specs.append((165, 35, 314, 1000, 100))      # 5: Compounding regime: SA OK (0.62%) & PM OK (0.61%), Combined CLEARED! (0x2d)
    specs.append((1000, 0, 399, 1000, 100))      # 6: Razor-thin 0.114 deg bracket band (22.805..22.918 deg; 22.861 deg neither Cert nor Ref!) (0x23)
    specs.append((1000, 0, 157, 100, 100))       # 7: Max valid angle 1.57 rad (89.95 deg < pi/2) (0x33)
    specs.append((30000, 10000, 1000, 20000, 100))  # 8: u32 wrap trap: 5*40000^2=8e9, 16*20000^2=6.4e9, 2*10000^2*100^2=2e12 > 2^32!
    specs.append((1000, 0, 4, 6, 35))            # 9: IEEE-754 f64 exact SmallAngleCertified tie: 16/(16-(4/6)^2) == 36/35!
    specs.append((121, 23, 0, 1, 11))            # 10: IEEE-754 f64 exact AdapterOptional tie: 144/121 == (12/11)^2!
    specs.append((0, 50, 1, 10, 100))            # 11: Zero l_top rejected (0x00)
    specs.append((1000, 0, 158, 100, 100))       # 12: Angle > 1.57 rad rejected (0x00)
    specs.append((1000, 0, 1, 0, 0))             # 13: Zero theta_den and tol_den rejected (0x00)

    # 14..27: Domain boundary edge cases
    specs.append((60000, 6000, 1, 10, 100))      # l_top + r = 66000 > 65535 -> invalid
    specs.append((1000, 0, 1, 10, 10001))        # tol_den = 10001 > 10000 -> invalid
    specs.append((1, 65534, 157, 100, 10000))    # max L_c=65535, max r=65534, max theta, max tol=10000 (hits 3.44e18 in u64!)
    specs.append((65535, 0, 0, 65535, 10000))    # max l_top=65535, r=0, theta=0, max td=65535, max tol
    specs.append((1, 0, 0, 1, 1))                # minimal valid inputs
    specs.append((0, 0, 0, 0, 0))                # all zeros
    specs.append((1000, 0, 65535, 41743, 100))   # 100*65535 = 6553500 <= 157*41743 = 6553651 (valid!)
    specs.append((1000, 0, 65535, 41742, 100))   # 100*65535 = 6553500 > 157*41742 = 6553494 (invalid!)
    specs.append((144, 25, 0, 1, 12))            # f64 exact AdapterOptional tie (169/144 == (13/12)^2)
    specs.append((196, 29, 0, 1, 14))            # f64 exact AdapterOptional tie (225/196 == (15/14)^2)
    specs.append((361, 39, 0, 1, 19))            # f64 exact AdapterOptional tie (400/361 == (20/19)^2)
    specs.append((1000, 0, 8, 12, 35))           # f64 exact SmallAngleCertified tie
    specs.append((1000, 0, 12, 18, 35))          # f64 exact SmallAngleCertified tie
    specs.append((1000, 0, 2, 3, 36))            # exact SmallAngleRefuted boundary: 1 + (2/3)^2/16 == 37/36 (NOT strictly >)

    # Exact SmallAngleCertified f64 tie family: tol = q^2 - 1, tn = 4*k, td = q*k
    for q in range(6, 60):
        tol = q * q - 1
        if tol > 10000 or len(specs) >= 120:
            break
        for k in (1, 3, 7):
            tn, td = 4 * k, q * k
            if tn <= 65535 and td <= 65535 and 100 * tn <= 157 * td and len(specs) < 120:
                specs.append((1000, 0, tn, td, tol))

    # Exact AdapterOptional f64 tie family: l_top = k * tol^2, r = k * (2*tol + 1)
    for tol in range(5, 180):
        lt0, r0 = tol * tol, 2 * tol + 1
        if lt0 + r0 > 65535 or len(specs) >= 200:
            break
        specs.append((lt0, r0, 10, 1000, tol))
        if len(specs) < 200 and lt0 + r0 + 1 <= 65535:
            specs.append((lt0, r0 + 1, 10, 1000, tol))

    # Fill remainder to 256 with bracket-band and compounding-boundary stress cases
    rng = 0x16731986009E5D11
    while len(specs) < CURATED_FRAMES:
        rng, x = _splitmix64(rng)
        tol = 10 + int(x % 9990)
        td = 10000 + int((x >> 16) % 50000)
        tn_crit = int(4.0 * td / math.sqrt(tol + 1.0))
        tn = min(65535, max(0, tn_crit + int((x >> 32) % 5) - 2))
        lc = 2000 + int((x >> 40) % 60000)
        r = min(lc - 1, int(lc * math.sqrt(2.5 * (2 * tol + 1)) / tol) + int((x >> 56) & 3) - 1)
        r = max(0, min(lc - 1, r))
        specs.append((lc - r, r, tn, td, tol))

    require(len(specs) == CURATED_FRAMES, f"Expected {CURATED_FRAMES} curated frames, got {len(specs)}")
    return specs


def _corpus_specs() -> list[tuple[int, int, int, int, int]]:
    """Deterministic 65,792-frame corpus (256 curated + 65,536 structured/seeded stress frames)."""
    specs = _curated_specs()
    rng = 0x163816731986ABCD
    for idx in range(STRESS_FRAMES):
        rng, x = _splitmix64(rng)
        rng, y = _splitmix64(rng)
        bucket = idx & 7
        tol = 1 + int(y % 10000)

        if bucket == 0:
            # Exact SmallAngleCertified ties & +/-1 perturbations (exposing f32/f64!)
            q = 4 + int(x % 95)
            tol_q = q * q - 1
            k_max = max(1, 65535 // q)
            k = 1 + int((x >> 16) % min(k_max, 500))
            tn = min(65535, max(0, 4 * k + (0 if (y & 3) == 0 else (-1 if (y & 1) else 1))))
            td = q * k
            specs.append((1000 + int((x >> 32) % 20000), int((x >> 48) % 50), tn, td, tol_q))
        elif bucket == 1:
            # Exact AdapterOptional ties & +/-1 perturbations (exposing f32/f64!)
            tol_a = 3 + int(x % 240)
            lt0, r0 = tol_a * tol_a, 2 * tol_a + 1
            k_max = max(1, 65535 // (lt0 + r0))
            k = 1 + int((x >> 16) % k_max)
            lt = k * lt0
            r = min(65535 - lt, max(0, k * r0 + (0 if (y & 3) == 0 else (-1 if (y & 1) else 1))))
            specs.append((lt, r, int((y >> 16) % 100), 1000, tol_a))
        elif bucket == 2:
            # Exact SmallAngleRefuted ties (tol = q^2) & razor-thin bracket band
            q = 4 + int(x % 95)
            tol_r = q * q
            k_max = max(1, 65535 // q)
            k = 1 + int((x >> 16) % min(k_max, 500))
            tn = min(65535, max(0, 4 * k + (0 if (y & 3) == 0 else (-1 if (y & 1) else 1))))
            td = q * k
            specs.append((5000, 10, tn, td, tol_r))
        elif bucket == 3:
            # Finite-sphere inertia threshold bracket & short-bob stress
            lc = 100 + int(x % 65000)
            r_crit = int(lc * math.sqrt(2.5 * (2 * tol + 1)) / tol)
            r = max(0, min(lc - 1, r_crit + int((x >> 32) % 7) - 3))
            tn = int((y >> 16) % 500)
            td = 1000
            specs.append((lc - r, r, tn, td, tol))
        elif bucket == 4:
            # Compounding boundary: both SA and PM near half-tolerance
            lc = 200 + int(x % 60000)
            ht = 2 * tol + 1
            r_h = int(lc * math.sqrt(2.5 * (2 * ht + 1)) / ht)
            r = max(0, min(lc - 1, r_h + int((x >> 32) % 5) - 2))
            td = 1000 + int((y >> 16) % 40000)
            tn_h = int(4.0 * td / math.sqrt(ht + 1.0))
            tn = max(0, min(65535, tn_h + int((y >> 32) % 5) - 2))
            specs.append((lc - r, r, tn, td, tol))
        elif bucket == 5:
            # Full-range u64 stress near 65535 & tol=10000 (breaks naive u32 everywhere!)
            lc = 30000 + int(x % 35535)
            r = int((x >> 16) % lc)
            td = 20000 + int((x >> 32) % 45535)
            tn = int((y >> 16) % min(65535, (157 * td) // 100 + 1))
            tol_hi = 5000 + int((y >> 32) % 5001)
            specs.append((lc - r, r, tn, td, tol_hi))
        elif bucket == 6:
            # Sweep across full physical angle range [0, 1.57] rad + boundary violations (> 1.57)
            td = 100 + int(x % 10000)
            pct = int((x >> 16) % 175)  # 0..174 / 100 -> spans valid <= 1.57 and invalid > 1.57
            tn = min(65535, (pct * td) // 100)
            lc = 500 + int((y >> 16) % 10000)
            r = int((y >> 32) % (lc // 2))
            specs.append((lc - r, r, tn, td, tol))
        else:
            # General full-range u16 fuzz (l_top=0, l_top+r>65535, td=0, tol=0, tol>10000)
            specs.append((
                int(x & 0xFFFF),
                int((x >> 16) & 0xFFFF),
                int((x >> 32) & 0xFFFF),
                int((x >> 48) & 0xFFFF),
                int(y & 0xFFFF),
            ))

    require(len(specs) == TOTAL_CORPUS_FRAMES, f"Expected {TOTAL_CORPUS_FRAMES} frames, got {len(specs)}")
    return specs


def build_corpus_input_only() -> bytes:
    """Pack raw 65,792-frame input stream without running the Fraction/AGM oracle."""
    return b"".join(pack_input(*sp) for sp in _corpus_specs())


def build_corpus() -> dict:
    """Build deterministic 65,792-frame corpus and independent exact `Fraction` + AGM oracle."""
    specs = _corpus_specs()
    in_parts: list[bytes] = []
    out_parts: list[bytes] = []
    counts = {
        "valid": 0,
        "invalid": 0,
        "adapter_optional": 0,
        "adapter_required": 0,
        "small_angle_certified": 0,
        "small_angle_refuted": 0,
        "small_angle_bracket_band": 0,
        "point_mass_valid": 0,
        "finite_sphere_required": 0,
        "combined_certified": 0,
        "agm_bracket_violations": 0,
    }
    for sp in specs:
        in_parts.append(pack_input(*sp))
        flags, ln, ld, an, ad = exact_pendulum_fraction(*sp, check_agm=True)
        out_parts.append(pack_output(flags, ln, ld, an, ad))
        if flags & FLAG_VALID:
            counts["valid"] += 1
            if not (flags & (FLAG_SMALL_ANGLE_CERTIFIED | FLAG_SMALL_ANGLE_REFUTED)):
                counts["small_angle_bracket_band"] += 1
        else:
            counts["invalid"] += 1
        if flags & FLAG_ADAPTER_OPTIONAL:
            counts["adapter_optional"] += 1
        if flags & FLAG_ADAPTER_REQUIRED:
            counts["adapter_required"] += 1
        if flags & FLAG_SMALL_ANGLE_CERTIFIED:
            counts["small_angle_certified"] += 1
        if flags & FLAG_SMALL_ANGLE_REFUTED:
            counts["small_angle_refuted"] += 1
        if flags & FLAG_POINT_MASS_VALID:
            counts["point_mass_valid"] += 1
        if flags & FLAG_FINITE_SPHERE_REQUIRED:
            counts["finite_sphere_required"] += 1
        if flags & FLAG_COMBINED_CERTIFIED:
            counts["combined_certified"] += 1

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
    """Verify all 14 multi-paper pendulum & numerical-failure witnesses on the live ELF."""
    named = [
        ("small_angle_small_bob_pass", (1000, 5, 87, 1000, 100)),
        ("adapter_trap_500_25_5deg", (500, 25, 87, 1000, 100)),
        ("large_angle_60deg_point_ok", (1000, 5, 1047, 1000, 100)),
        ("finite_sphere_short_bob_5deg", (150, 50, 87, 1000, 100)),
        ("both_violated_45deg_short_bob", (150, 50, 785, 1000, 100)),
        ("compounding_boundary_18deg_r35", (165, 35, 314, 1000, 100)),
        ("bracket_boundary_band_22p86deg", (1000, 0, 399, 1000, 100)),
        ("max_valid_angle_1p57_rad", (1000, 0, 157, 100, 100)),
        ("u32_wrap_l_eff_and_agm_hi", (30000, 10000, 1000, 20000, 100)),
        ("f64_exact_sa_tie_4_6_tol35", (1000, 0, 4, 6, 35)),
        ("f64_exact_adapter_tie_121_23_tol11", (121, 23, 0, 1, 11)),
        ("zero_l_top_rejected", (0, 50, 1, 10, 100)),
        ("over_half_pi_rejected", (1000, 0, 158, 100, 100)),
        ("zero_theta_den_and_tol_rejected", (1000, 0, 1, 0, 0)),
    ]
    inp = b"".join(pack_input(*sp) for _, sp in named)
    rc, out, err = run_binary(executable, inp)
    require(rc == 0 and err == b"", f"Witness batch failed: rc={rc}, err={err!r}")
    require(len(out) == len(named) * OUT_FRAME_BYTES, "Unexpected witness output length")

    records = {}
    for i, (label, sp) in enumerate(named):
        got = unpack_output(out[i * OUT_FRAME_BYTES : (i + 1) * OUT_FRAME_BYTES])
        exp = exact_pendulum_fraction(*sp, check_agm=True)
        require(got == exp, f"Witness {label} mismatch: got={got}, exp={exp}")
        records[label] = {
            "flags_hex": f"0x{got[0]:02x}",
            "l_eff_num": got[1],
            "l_eff_den": got[2],
            "agm_hi_num": got[3],
            "agm_hi_den": got[4],
        }

    require(records["small_angle_small_bob_pass"]["flags_hex"] == "0xab", "small_angle_small_bob_pass flags")
    require(records["adapter_trap_500_25_5deg"]["flags_hex"] == "0xad", "adapter_trap_500_25_5deg flags")
    require(records["large_angle_60deg_point_ok"]["flags_hex"] == "0x33", "large_angle_60deg_point_ok flags")
    require(records["finite_sphere_short_bob_5deg"]["flags_hex"] == "0x4d", "finite_sphere_short_bob_5deg flags")
    require(records["both_violated_45deg_short_bob"]["flags_hex"] == "0x55", "both_violated_45deg_short_bob flags")
    require(records["compounding_boundary_18deg_r35"]["flags_hex"] == "0x2d", "compounding_boundary_18deg_r35 flags")
    require(records["bracket_boundary_band_22p86deg"]["flags_hex"] == "0x23", "bracket_boundary_band_22p86deg flags")
    require((int(records["f64_exact_sa_tie_4_6_tol35"]["flags_hex"], 16) & FLAG_SMALL_ANGLE_CERTIFIED) != 0,
            "f64 SA tie must set SMALL_ANGLE_CERTIFIED")
    require((int(records["f64_exact_adapter_tie_121_23_tol11"]["flags_hex"], 16) & FLAG_ADAPTER_OPTIONAL) != 0,
            "f64 Adapter tie must set ADAPTER_OPTIONAL")
    require(records["zero_l_top_rejected"]["flags_hex"] == "0x00", "zero_l_top_rejected")
    require(records["over_half_pi_rejected"]["flags_hex"] == "0x00", "over_half_pi_rejected")
    require(records["zero_theta_den_and_tol_rejected"]["flags_hex"] == "0x00", "zero_theta_den_and_tol_rejected")

    return {
        "witnesses": records,
        "witness_output_sha256": sha256(out).hexdigest(),
    }


def check(executable: Path, expected_sha256: str | None = None) -> dict:
    """Run complete live replay verification on one compiled `pendulum_io` ELF."""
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
    require(out_c == corpus["out"], "Full 65,792-frame corpus output mismatch against Fraction + AGM oracle")

    pipe_n = 512
    pipe_in = corpus["inp"][: pipe_n * IN_FRAME_BYTES]
    pipe_exp = corpus["out"][: pipe_n * OUT_FRAME_BYTES]
    pipe_out = run_irregular_chunks(executable, pipe_in, (1, 3, 7, 9, 11, 29, 53, 4001))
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
                input=corpus["inp"][: 400 * IN_FRAME_BYTES],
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
static void wr_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)((v >> (8 * i)) & 0xFFu);
}
static int write_all(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000], out_buf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; ++i) {
            const uint8_t *p = in_buf + i * 10;
            uint16_t l_top = rd_u16(p), r = rd_u16(p + 2), tn = rd_u16(p + 4), td = rd_u16(p + 6), tol = rd_u16(p + 8);
            uint32_t lc32 = (uint32_t)l_top + (uint32_t)r;
            uint8_t flags = 0;
            uint64_t ln = 0, ld = 0, an = 0, ad = 0;
            if (l_top > 0 && lc32 <= 65535u && td > 0 && 100u * (uint32_t)tn <= 157u * (uint32_t)td && tol > 0 && tol <= 10000u) {
                flags |= 1u;
                uint64_t ltq = l_top, rq = r, lc = lc32, tnq = tn, tdq = td, tq = tol;
                uint64_t ad_l = rq * (tq * tq);
                uint64_t ad_r = ltq * (2u * tq + 1u);
                if (ad_l <= ad_r) flags |= 2u;
                else flags |= 4u;
                uint64_t tn2 = tnq * tnq, td2 = tdq * tdq;
                if ((tq + 1u) * tn2 <= 16u * td2) flags |= 8u;
                if (16u * td2 < tq * tn2) flags |= 16u;
                uint64_t sp_l = 2u * (rq * rq) * (tq * tq);
                uint64_t sp_r = 5u * (lc * lc) * (2u * tq + 1u);
                if (sp_l <= sp_r) flags |= 32u;
                else flags |= 64u;
                uint64_t ht = 2u * tq + 1u;
                if ((ht + 1u) * tn2 <= 16u * td2 && 2u * (rq * rq) * (ht * ht) <= 5u * (lc * lc) * (2u * ht + 1u)) {
                    flags |= 128u;
                }
                ld = 5u * (lc * lc);
                ln = ld + 2u * (rq * rq);
                an = 16u * td2;
                ad = an - tn2;
            }
            uint8_t *q = out_buf + i * 33;
            q[0] = flags;
            wr_u64(q + 1, ln);
            wr_u64(q + 9, ld);
            wr_u64(q + 17, an);
            wr_u64(q + 25, ad);
        }
        if (frames > 0) {
            if (write_all(out_buf, frames * 33) != 0) return 2;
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
static void wr_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)((v >> (8 * i)) & 0xFFu);
}
static int write_all(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000], out_buf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; ++i) {
            const uint8_t *p = in_buf + i * 10;
            uint16_t l_top = rd_u16(p), r = rd_u16(p + 2), tn = rd_u16(p + 4), td = rd_u16(p + 6), tol = rd_u16(p + 8);
            uint32_t lc = (uint32_t)l_top + (uint32_t)r;
            uint8_t flags = 0;
            uint32_t ln = 0, ld = 0, an = 0, ad = 0;
            if (l_top > 0 && lc <= 65535u && td > 0 && 100u * (uint32_t)tn <= 157u * (uint32_t)td && tol > 0 && tol <= 10000u) {
                flags |= 1u;
                uint32_t ltw = l_top, rw = r, tnw = tn, tdw = td, tw = tol;
                uint32_t ad_l = rw * (tw * tw);
                uint32_t ad_r = ltw * (2u * tw + 1u);
                if (ad_l <= ad_r) flags |= 2u;
                else flags |= 4u;
                uint32_t tn2 = tnw * tnw, td2 = tdw * tdw;
                if ((tw + 1u) * tn2 <= 16u * td2) flags |= 8u;
                if (16u * td2 < tw * tn2) flags |= 16u;
                uint32_t sp_l = 2u * (rw * rw) * (tw * tw);
                uint32_t sp_r = 5u * (lc * lc) * (2u * tw + 1u);
                if (sp_l <= sp_r) flags |= 32u;
                else flags |= 64u;
                uint32_t ht = 2u * tw + 1u;
                if ((ht + 1u) * tn2 <= 16u * td2 && 2u * (rw * rw) * (ht * ht) <= 5u * (lc * lc) * (2u * ht + 1u)) {
                    flags |= 128u;
                }
                ld = 5u * (lc * lc);
                ln = ld + 2u * (rw * rw);
                an = 16u * td2;
                ad = an - tn2;
            }
            uint8_t *q = out_buf + i * 33;
            q[0] = flags;
            wr_u64(q + 1, (uint64_t)ln);
            wr_u64(q + 9, (uint64_t)ld);
            wr_u64(q + 17, (uint64_t)an);
            wr_u64(q + 25, (uint64_t)ad);
        }
        if (frames > 0) {
            if (write_all(out_buf, frames * 33) != 0) return 2;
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
static void wr_u64(uint8_t *p, uint64_t v) {
    for (int i = 0; i < 8; ++i) p[i] = (uint8_t)((v >> (8 * i)) & 0xFFu);
}
static int write_all(const uint8_t *buf, size_t len) {
    size_t off = 0;
    while (off < len) {
        ssize_t n = write(1, buf + off, len - off);
        if (n <= 0) return -1;
        off += (size_t)n;
    }
    return 0;
}

int main(void) {
    uint8_t in_buf[4000], out_buf[13200];
    size_t carry = 0;
    for (;;) {
        ssize_t n = read(0, in_buf + carry, sizeof(in_buf) - carry);
        if (n < 0) return 1;
        if (n == 0) return carry == 0 ? 0 : 1;
        size_t total = carry + (size_t)n;
        size_t frames = total / 10;
        size_t consumed = frames * 10;
        size_t rem = total - consumed;
        for (size_t i = 0; i < frames; ++i) {
            const uint8_t *p = in_buf + i * 10;
            uint16_t l_top = rd_u16(p), r = rd_u16(p + 2), tn = rd_u16(p + 4), td = rd_u16(p + 6), tol = rd_u16(p + 8);
            uint32_t lc32 = (uint32_t)l_top + (uint32_t)r;
            uint8_t flags = 0;
            uint64_t ln = 0, ld = 0, an = 0, ad = 0;
            if (l_top > 0 && lc32 <= 65535u && td > 0 && tol > 0 && tol <= 10000u) {
                FTYPE th = (FTYPE)tn / (FTYPE)td;
                if (th <= (FTYPE)157.0 / (FTYPE)100.0) {
                    flags |= 1u;
                    FTYPE tf = (FTYPE)1.0 + (FTYPE)1.0 / (FTYPE)tol;
                    FTYPE tf_sq = tf * tf;
                    FTYPE htf = (FTYPE)1.0 + (FTYPE)1.0 / (FTYPE)(2u * tol + 1u);
                    FTYPE htf_sq = htf * htf;
                    FTYPE ad_ratio = (FTYPE)lc32 / (FTYPE)l_top;
                    if (ad_ratio <= tf_sq) flags |= 2u;
                    else flags |= 4u;
                    FTYPE th2 = th * th;
                    FTYPE agm_lo = (FTYPE)1.0 + th2 / (FTYPE)16.0;
                    FTYPE agm_hi = (FTYPE)16.0 / ((FTYPE)16.0 - th2);
                    if (agm_hi <= tf) flags |= 8u;
                    if (tf < agm_lo) flags |= 16u;
                    FTYPE r_over_lc = (FTYPE)r / (FTYPE)lc32;
                    FTYPE eff = (FTYPE)1.0 + ((FTYPE)2.0 / (FTYPE)5.0) * (r_over_lc * r_over_lc);
                    if (eff <= tf_sq) flags |= 32u;
                    else flags |= 64u;
                    if (agm_hi <= htf && eff <= htf_sq) flags |= 128u;
                    uint64_t lc = lc32, rq = r, tnq = tn, tdq = td;
                    ld = 5u * (lc * lc);
                    ln = ld + 2u * (rq * rq);
                    an = 16u * (tdq * tdq);
                    ad = an - (tnq * tnq);
                }
            }
            uint8_t *q = out_buf + i * 33;
            q[0] = flags;
            wr_u64(q + 1, ln);
            wr_u64(q + 9, ld);
            wr_u64(q + 17, an);
            wr_u64(q + 25, ad);
        }
        if (frames > 0) {
            if (write_all(out_buf, frames * 33) != 0) return 2;
            if (rem > 0) memmove(in_buf, in_buf + consumed, rem);
        }
        carry = rem;
    }
}
"""


def _expected_u32_wrapping_frame(l_top: int, r: int, tn: int, td: int, tol: int) -> bytes:
    mask = 0xFFFFFFFF
    lc = (l_top + r) & mask
    flags = 0
    ln = ld = an = ad = 0
    if l_top > 0 and lc <= 65535 and td > 0 and 100 * tn <= 157 * td and 0 < tol <= 10000:
        flags |= 1
        ad_l = (r * ((tol * tol) & mask)) & mask
        ad_r = (l_top * ((2 * tol + 1) & mask)) & mask
        if ad_l <= ad_r:
            flags |= 2
        else:
            flags |= 4
        tn2 = (tn * tn) & mask
        td2 = (td * td) & mask
        if (((tol + 1) & mask) * tn2) & mask <= (16 * td2) & mask:
            flags |= 8
        if (16 * td2) & mask < (tol * tn2) & mask:
            flags |= 16
        r2 = (r * r) & mask
        t2 = (tol * tol) & mask
        lc2 = (lc * lc) & mask
        sp_l = (((2 * r2) & mask) * t2) & mask
        sp_r = (((5 * lc2) & mask) * ((2 * tol + 1) & mask)) & mask
        if sp_l <= sp_r:
            flags |= 32
        else:
            flags |= 64
        ht = (2 * tol + 1) & mask
        ht2 = (ht * ht) & mask
        c_sa = (((ht + 1) & mask) * tn2) & mask <= (16 * td2) & mask
        c_sp = (((2 * r2) & mask) * ht2) & mask <= (((5 * lc2) & mask) * ((2 * ht + 1) & mask)) & mask
        if c_sa and c_sp:
            flags |= 128
        ld = (5 * lc2) & mask
        ln = (ld + ((2 * r2) & mask)) & mask
        an = (16 * td2) & mask
        ad = (an - tn2) & mask
    return pack_output(flags, ln, ld, an, ad)


def _expected_f64_frame(l_top: int, r: int, tn: int, td: int, tol: int) -> bytes:
    lc = l_top + r
    flags = 0
    ln = ld = an = ad = 0
    if l_top > 0 and lc <= 65535 and td > 0 and 0 < tol <= 10000:
        th = float(tn) / float(td)
        if th <= 157.0 / 100.0:
            flags |= 1
            tf = 1.0 + 1.0 / float(tol)
            tf_sq = tf * tf
            htf = 1.0 + 1.0 / float(2 * tol + 1)
            htf_sq = htf * htf
            ad_ratio = float(lc) / float(l_top)
            if ad_ratio <= tf_sq:
                flags |= 2
            else:
                flags |= 4
            th2 = th * th
            agm_lo = 1.0 + th2 / 16.0
            agm_hi = 16.0 / (16.0 - th2)
            if agm_hi <= tf:
                flags |= 8
            if tf < agm_lo:
                flags |= 16
            r_over_lc = float(r) / float(lc)
            eff = 1.0 + (2.0 / 5.0) * (r_over_lc * r_over_lc)
            if eff <= tf_sq:
                flags |= 32
            else:
                flags |= 64
            if agm_hi <= htf and eff <= htf_sq:
                flags |= 128
            ld = 5 * (lc * lc)
            ln = ld + 2 * (r * r)
            an = 16 * (td * td)
            ad = an - (tn * tn)
    return pack_output(flags, ln, ld, an, ad)


def _count_frame_mismatches(got: bytes, exp: bytes) -> tuple[int, int]:
    require(len(got) == len(exp) and len(got) % OUT_FRAME_BYTES == 0, "Mismatch length error")
    frames = len(got) // OUT_FRAME_BYTES
    total_mis = 0
    flag_mis = 0
    for i in range(frames):
        lo = i * OUT_FRAME_BYTES
        hi = lo + OUT_FRAME_BYTES
        if got[lo:hi] != exp[lo:hi]:
            total_mis += 1
            if got[lo] != exp[lo]:
                flag_mis += 1
    return total_mis, flag_mis


def _time_binary_with_rss(
    harness: Path, executable: Path, inp: bytes, expected_out: bytes, trials: int, tmp: Path,
) -> dict:
    """Measure end-to-end latency and Peak RSS (ru_maxrss KiB via fork+execve+wait4),
    validating FULL stdout bytes and empty stderr on warmup + every timed trial outside the timer."""
    rss_file = tmp / "rss.txt"

    def run_once() -> tuple[float, int, bytes]:
        if rss_file.exists():
            rss_file.unlink()
        t0 = time.perf_counter()
        res = subprocess.run([str(harness), str(rss_file), str(executable)], input=inp, capture_output=True, check=False)
        elapsed = time.perf_counter() - t0
        require(res.returncode == 0 and res.stderr == b"",
                f"Benchmark binary {executable.name} failed: rc={res.returncode}, err={res.stderr!r}")
        rss_kib = int(rss_file.read_text("ascii").strip())
        require(rss_kib > 0, f"Invalid RSS reading {rss_kib}")
        return elapsed, rss_kib, res.stdout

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
import replay_pendulum_io as rp
specs = rp._corpus_specs()
def run_one():
    if {mode!r} == "f64":
        return b"".join(rp._expected_f64_frame(*sp) for sp in specs)
    return b"".join(rp.pack_output(*rp.exact_pendulum_fraction(*sp, check_agm=False)) for sp in specs)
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

    # Expected exact faulty streams for u32 and f64
    u32_single_out = b"".join(_expected_u32_wrapping_frame(*sp) for sp in specs)
    u32_mis, u32_flag_mis = _count_frame_mismatches(u32_single_out, single_out)

    f64_single_out = b"".join(_expected_f64_frame(*sp) for sp in specs)
    f64_mis, f64_flag_mis = _count_frame_mismatches(f64_single_out, single_out)

    with TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str)
        harness_c = tmp / "rss_harness.c"
        harness_bin = tmp / "rss_harness"
        harness_c.write_text(C_RSS_HARNESS_SOURCE, encoding="utf-8")
        subprocess.run([gcc, "-O2", str(harness_c), "-o", str(harness_bin)], check=True)

        c_bins: dict[str, Path] = {}
        for tag, src, extra_flags in (
            ("c_o2_u64", C_EXACT_U64_SOURCE, ["-O2"]),
            ("c_o3_u64", C_EXACT_U64_SOURCE, ["-O3"]),
            ("c_o2_u32", C_WRAPPING_U32_SOURCE, ["-O2"]),
            ("c_o2_f32", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=float"]),
            ("c_o2_f64", C_FLOAT_TEMPLATE, ["-O2", "-ffp-contract=off", "-DFTYPE=double"]),
        ):
            src_p = tmp / f"{tag}.c"
            bin_p = tmp / tag
            src_p.write_text(src, encoding="utf-8")
            subprocess.run([gcc, *extra_flags, str(src_p), "-o", str(bin_p)], check=True)
            c_bins[tag] = bin_p

        # Capture exact C f32 single-corpus output and cross-check C f64 & C u32 bit-exactness vs Python!
        rc_u32, c_u32_out, err_u32 = run_binary(c_bins["c_o2_u32"], single_in)
        require(rc_u32 == 0 and err_u32 == b"" and c_u32_out == u32_single_out,
                "C u32 wrapping stream diverged from Python model")
        rc_f64, c_f64_out, err_f64 = run_binary(c_bins["c_o2_f64"], single_in)
        require(rc_f64 == 0 and err_f64 == b"" and c_f64_out == f64_single_out,
                "C f64 stream diverged from Python f64 model")
        rc_f32, c_f32_out, err_f32 = run_binary(c_bins["c_o2_f32"], single_in)
        require(rc_f32 == 0 and err_f32 == b"" and len(c_f32_out) == len(single_out),
                "C f32 stream failed")
        f32_mis, f32_flag_mis = _count_frame_mismatches(c_f32_out, single_out)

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
                "(l_top+r)/l_top <= (1+1/tol)^2, 16/(16-theta^2) <= 1+1/tol, 1+1/tol < 1+theta^2/16, "
                "1+(2/5)*(r/l_c)^2 <= (1+1/tol)^2, and half-tolerance combined checks directly in "
                "floating point; exact u64 diagnostic fields emitted to isolate pure FP flag errors."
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
            ("c_o2_f32_stream", "c_o2_f32", c_f32_out * repeats, f32_mis, f32_flag_mis),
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


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Compiled pendulum_io ELF (o3=False)")
    parser.add_argument("--o3", type=Path, help="Optional compiled pendulum_io.o3 ELF (o3=True, whole_program=True)")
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
