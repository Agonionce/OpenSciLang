# Stage 2/3 Dual-Profile Verified Kepler's Harmonic Third Law (`kepler_io` & `kepler_io.o3`)

*Featured Task `#26` (`kepler-model`) · Primary source: J. Kepler, Harmonices Mundi Libri V (Linz, 1619), Lib. V, Cap. III, Items VIII & XI (pp. 189–190)*

This package delivers two independently compiled, machine-checked Stage 3 x86-64 Linux ELF executables built from the **exact same Rattle source, anti-cheating `native.Rat` specifications, and zero-axiom AnTT proofs**:

- `kepler_io` (`proved = True`, `fallback = False`, `o3 = False`) → `evidence/rattle/kepler-io/kepler_io.elf` (`83,880` bytes, entry `0x38b0`)
- `kepler_io.o3` (`proved = True`, `fallback = False`, `o3 = True`, `whole_program = True`) → `evidence/rattle/kepler-io/kepler_io_o3.elf` (`63,520` bytes, entry `0x3b50`)

Both binaries share the exact same verified `RattleTheorem` artifact (`7c1f0adb5ea19248c4da87da4510a33bbd1f2447799be24e9ca8c51db9623836`), enforce `#![never_panics]` with an independent `Guarantee.antt` (`claim = refl`) whole-program check, and produce **byte-for-byte identical output** on every frame across two distinct x86-64-v3 Linux hosts.

## Mathematical & Anti-Cheating Architecture

1. **First-Principles `native.Rat` (`ℚ`) Specifications (`core/specs/Lib.antt`)**:
   - `kepler_ratio t a = (t * t) // ((a * a) * a)` directly in `native.Rat`.
   - `SafeKeplerU64 t1 a1 t2 a2`: `0 < t1, t2 ≤ 3300` and `0 < a1, a2 ≤ 2000`. Inside this box, the exact cross-product `T^2 * a^3 <= 3300^2 * 2000^3 = 87,120,000,000,000,000 < 2^57` (exceeding IEEE-754 `f64`'s 53-bit significand and naive `u32` cubing at `a >= 1626`), while `201 * (T^2 * a^3) <= 17,511,120,000,000,000,000 < 2^64 - 1`.
   - `KeplerExactRat`, `KeplerWithinTol200Rat` (`|K2 - K1| <= K1 / 200`, 0.50%), `KeplerWithinTol100Rat` (`|K2 - K1| <= K1 / 100`, 1.00%), `KeplerLtRat` (`K1 < K2`), `KeplerGtRat` (`K2 < K1`), and `kepler_flags_spec` are stated **directly in `native.Rat`** without pre-clearing denominators or writing `199`, `201`, `99`, `101`, or `1626` inside `core/specs/Lib.antt`.
   - `U32CubeOverflowRisk` is stated directly as `(4294967295 < a1^3) ⊎ (4294967295 < a2^3)`; AnTT constructively proves `u32_cube_overflow_iff : (U32_MAX_NAT < a^3) ↔ (1626 ≤ a)`.

2. **Constructive Zero-Axiom Theorems (`core/proofs/Lib.antt`)**:
   - Parameterized rational tolerance equivalence `slash_tol_iff` proving `|p2/d2 - p1/d1| <= (p1/d1) / (t + 1) ↔ t*(p1*d2) <= (t+1)*(p2*d1) <= (t+2)*(p1*d2)` for arbitrary `t : ℕ` (instantiated at `t = 199` for 0.50% and `t = 99` for 1.00%), plus `slash_eq_iff_cross` and `slash_lt_iff_cross`.
   - Implication chain (`Exact → Tol200 → Tol100`), rational trichotomy (`Exact / Lt / Gt`), symmetry, 3-planet transitivity, zero-input vacuity exclusion, strict monotonicity (`a1 < a2 ↔ T1 < T2`, `a1 ≤ a2 ↔ T1 ≤ T2`, `a1 = a2 ↔ T1 = T2`), and explicit `u64` overflow witnesses outside the box: the Uranus `(30687 d, 19189 mAU)` vs Neptune `(60190 d, 30070 mAU)` 75-bit cross-term `T_Neptune^2 * a_Uranus^3 = 60190^2 * 19189^3` (`witness_u64_wrap_uranus_neptune`) and scaled edge `(3500, 2000)` (`201 * 3500^2 * 2000^3 > 2^64 - 1`).
   - Machine-checked witnesses covering Kepler (1619) Item XI `(27, 9, 8, 4)`, modern JPL Table 1 Saturn–Earth `(2945, 1907, 100, 200)`, Earth–Mars `(1461, 1000, 2748, 1524)`, Jupiter–Neptune `(237, 260, 3296, 1503)`, Galilean Io–Callisto `(177, 422, 1669, 1883)`, TRAPPIST-1 e–f `(610, 585, 921, 770)`, cross-body Earth–Moon rejection `(1461, 1000, 109, 3)`, `f64` 0.50% boundary `(201, 201, 200, 200)`, `f32` exact boundary `(125, 175, 343, 343)`, and `u32` cube boundary `1625 / 1626`.

## Binary Wire Protocol (`app/src/main.rt` & `app/specs/Lib.antt`)

- **Input stream (fd 0)**: sequence of `12`-byte little-endian frames (`336`-frame / `4,032`-byte buffer):
  `[0..4] t1: u32 LE`, `[4..6] a1: u16 LE`, `[6..10] t2: u32 LE`, `[10..12] a2: u16 LE`.
- **Output stream (fd 1)**: sequence of `25`-byte little-endian frames (`8,400`-byte buffer):
  - `[0] flags: u8`:
    - `0x01`: `SafeKeplerU64` (`0 < t1, t2 <= 3300` and `0 < a1, a2 <= 2000`)
    - `0x02`: `SafeKeplerExactRat` (`K1 == K2` in `ℚ`)
    - `0x04`: `SafeKeplerTol200Rat` (`|K2 - K1| <= K1 / 200` in `ℚ`, 0.50%)
    - `0x08`: `SafeKeplerTol100Rat` (`|K2 - K1| <= K1 / 100` in `ℚ`, 1.00%)
    - `0x10`: `SafeKeplerLtRat` (`K1 < K2` in `ℚ`)
    - `0x20`: `SafeKeplerGtRat` (`K2 < K1` in `ℚ`)
    - `0x40`: `U32CubeOverflowRisk` (`a1^3 > u32::MAX` or `a2^3 > u32::MAX`)
  - `[1..9] c1: u64 LE` (`t1^2 * a2^3` inside safe box, else `0`)
  - `[9..17] c2: u64 LE` (`t2^2 * a1^3` inside safe box, else `0`)
  - `[17..25] abs_diff: u64 LE` (`|c1 - c2|` inside safe box, else `0`)
- **Exit codes**: `0` clean EOF at 12-byte boundary; `1` stdin read error or `1..11` trailing truncated bytes; `2` stdout write error (e.g., `/dev/full`).

## Verification & Replay Commands

```bash
# 1. Offline anti-cheating, pin, and 65,792-frame Fraction oracle check (no Rattle required):
python3 -B -I kernel/kepler_io/verify_kepler_io.py --python-only

# 2. Full Stage 3 dual-profile build, replay, benchmark, and 8 RattleTheorem controls:
python3 -B -I kernel/kepler_io/verify_kepler_io.py /path/to/rattle --output /tmp/kepler-out --benchmark

# 3. Live dual-ELF replay + Throughput & Peak RSS benchmark (x86-64-v3 Linux):
OPENSCILANG_REPLAY_KEPLER_IO=1 python3 -B -m unittest tests/test_kepler_io.py -v
```

## TCB Caveats & Scope Boundaries

- **Trusted Computing Base**: verification trusts the Rattle compiler/verifier (`anthropics/rattle@3237c149`, SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`), the AnTT proof checker, Bazel 9.3.1 action execution, and the Linux kernel/hardware executing the compiled x86-64-v3 (`AVX2`, `BMI1`, `BMI2`) ELF.
- **Physical scope**: Kepler's harmonic third law `T^2 / a^3 = const` assumes a two-body test-mass approximation (`M_body << M_central`) around a **shared central body**; barycentric `(M + m)` corrections, planetary perturbations, and coarse integer-unit quantization (e.g., Mercury/Venus at `0.01 yr` vs `0.25 d` resolution) produce real residuals that the tolerance flags quantify rather than hide.
- **Notice & License**: runtime components linked from `anthropics/rattle` carry Apache-2.0 attribution in `evidence/rattle/kepler-io/NOTICE.txt`.
- **AI-assistance disclosure**: specifications, AnTT proofs, streaming code, test harnesses, and documentation were authored with AI assistance and independently verified via fresh `--no-fallback` Rattle verdicts, 8 negative controls, and dual-host execution against an independent Python `fractions.Fraction` oracle.
