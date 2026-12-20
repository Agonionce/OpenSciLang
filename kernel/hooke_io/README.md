# `kernel/hooke_io` — Stage 2/3 Dual-Profile Verified Hooke's Law, Tare Subtraction, Yield Limit, Tolerance & Elastic Energy Kernel (`Refs #18`)

This package delivers a formally verified, standalone x86-64 Linux streaming executable (`hooke_io`) for **Hooke's Law of Elasticity** (*Ut tensio sic vis*) built from a single set of `native.Rat` specifications and zero-axiom AnTT proofs into **two proved native ELF profiles**:

- **`app:hooke_io`** (`o3 = False`, `proved = True`, `fallback = False`) — scalar proved binary;
- **`app:hooke_io.o3`** (`o3 = True`, `whole_program = True`, `proved = True`, `fallback = False`) — whole-program optimized proved binary.

Both binaries share the exact same `RattleTheorem` digest and produce byte-for-byte identical outputs across all named historical/adversarial witnesses, the 65,792-frame corpus, irregular-pipe streaming tests, truncated-tail error checks (`exit 1`), and `/dev/full` write-error checks (`exit 2`).

---

## 1. Physical Model & Primary Sources

- **Robert Hooke**, *Lectures de Potentia Restitutiva, or of Spring. Explaining the Power of Springing Bodies* (London: John Martyn, 1678), pp. [1]–[4]: linear force–extension proportionality (*Ut tensio sic vis*), zero-baseline tare subtraction for self-weight and scale pan (`x = L - L0`, pp. [1], [3]), demonstrated on helical wire (1–8 spaces under 1–8 weights) and watch-balance spiral spring (10°–50° angular deflection proportional to force).
- **OpenStax**, *University Physics Volume 1* (2016):
  - **§12.4** (*Elasticity and Plasticity*): proportionality / linearity and elastic yield boundary (`x <= x_yield`);
  - **§12.3 Table 12.1**: Young's modulus of steel (`E = 20.0 × 10^10 Pa`, used in `ut-tensio-sic-vis.json`'s steel-wire witness);
  - **§8.1** (*Potential Energy of a System*, Eq. 8.7): elastic potential energy `U(x) = (1/2) k x^2 = (1/2) F x`.
- **Repository context** (`Refs #18`, `hooke-source`; `contributions/hooke-source/ut-tensio-sic-vis.json`): addresses Failure Mode A (raw un-tared total-length distortion `F1/L1 != F2/L2` when `L0 > 0`), proportional yield-limit enforcement (`L1 - L0 <= x_yield` and `L2 - L0 <= x_yield`), exact rational relative stiffness tolerance bands (`±tol_pct%` without IEEE-754 boundary rounding errors), superposition safety (`x1 + x2 <= x_yield`), and `u64`-widened exact elastic potential energy avoiding `u32` cubic wrap (`65535^3 = 281,462,092,005,375`).

---

## 2. Binary Wire Protocol (`14 B -> 33 B`, Little-Endian)

Each input record is **14 bytes** (`<7H`, seven unsigned 16-bit integers):

| Byte Offset | Field | Meaning |
|---|---|---|
| `0..2` | `f1: u16` | Reference load $F_1$ (must satisfy $F_1 > 0$) |
| `2..4` | `l1: u16` | Total length $L_1$ under load $F_1$ (must satisfy $L_0 < L_1$ and $L_1 - L_0 \le x_{\text{yield}}$) |
| `4..6` | `f2: u16` | Comparison load $F_2$ (must satisfy $F_2 > 0$) |
| `6..8` | `l2: u16` | Total length $L_2$ under load $F_2$ (must satisfy $L_0 < L_2$ and $L_2 - L_0 \le x_{\text{yield}}$) |
| `8..10` | `l0: u16` | Unloaded zero-baseline tare length $L_0$ |
| `10..12` | `x_yield: u16` | Proportional / elastic yield extension limit $x_{\text{yield}}$ |
| `12..14` | `tol_pct: u16` | Relative stiffness tolerance percentage (`0 <= tol_pct <= 50`) |

Each output record is **33 bytes** (`<B4Q`, one `flags` byte + four little-endian `u64` diagnostics; all zero bytes on invalid frames):

| Byte Offset | Field | Exact `native.Rat` / Arithmetic Specification |
|---|---|---|
| `0` | `flags: u8` | Bitmask of 8 verified `native.Rat` predicates (see table below) |
| `1..9` | `two_u1: u64` | $2 U_1 = F_1 (L_1 - L_0)$ (`0` if invalid) |
| `9..17` | `two_u2: u64` | $2 U_2 = F_2 (L_2 - L_0)$ (`0` if invalid) |
| `17..25` | `u_pred_num: u64` | Numerator $F_1 (L_2 - L_0)^2$ of predicted Load-2 elastic energy $U_{\text{pred}}(x_2) = \frac{1}{2} k_1 x_2^2$ (`0` if invalid; max $65535^3 = 281{,}462{,}092{,}005{,}375$) |
| `25..33` | `u_pred_den: u64` | Denominator $2 (L_1 - L_0)$ of $U_{\text{pred}}(x_2)$ (`0` if invalid) |

### Verified `flags` Bitmask (`native.Rat` Specifications)

| Bit | Mask | Spec Predicate | Meaning (`x1 = l1 - l0`, `x2 = l2 - l0`, `k1 = f1 // x1`, `k2 = f2 // x2`) |
|---|---|---|---|
| 0 | `0x01` | `ValidHookeFrame` | `f1 > 0 ∧ f2 > 0 ∧ l0 < l1 ∧ l0 < l2 ∧ x1 <= x_yield ∧ x2 <= x_yield ∧ tol_pct <= 50` |
| 1 | `0x02` | `ExactHookeProportionalRat` | `ValidHookeFrame ∧ k1 ≡ k2` directly in `native.Rat` |
| 2 | `0x04` | `WithinToleranceRat` | `ValidHookeFrame ∧ ((100 - tol_pct) // 100) *ℚ k1 ≤ℚ k2 ≤ℚ ((100 + tol_pct) // 100) *ℚ k1` |
| 3 | `0x08` | `SuperpositionSafeRat` | `ValidHookeFrame ∧ x1 + x2 <= x_yield` |
| 4 | `0x10` | `RawLengthDistortedRat` | `ValidHookeFrame ∧ ¬ ((f1 // l1) ≡ (f2 // l2))` (un-tared raw length distortion) |
| 5 | `0x20` | `StiffeningDeviationRat` | `ValidHookeFrame ∧ k1 <ℚ k2` |
| 6 | `0x40` | `SofteningDeviationRat` | `ValidHookeFrame ∧ k2 <ℚ k1` |
| 7 | `0x80` | `EnergyQuadrupleScaleRat` | `ValidHookeFrame ∧ x2 ≡ 2 * x1 ∧ f2 ≡ 2 * f1` (exact $4\times$ elastic energy regime) |

Streaming I/O processes up to **288 frames per batch** (`IN_BUF = 4032` bytes, `OUT_BUF = 9504` bytes, carry tail `<= 13` bytes), exiting `0` on clean EOF, `1` on truncated trailing bytes (`1..13` bytes), and `2` on write failure (e.g., `/dev/full`).

---

## 3. Formal Verification Scope (`core/proofs/Lib.antt` & `app/proofs/`)

All proofs check under Rattle/AnTT with **zero axioms** (`proved = True`, `fallback = False`):

- **Overflow safety bounds (`u64` widening)**: `u16_mul_u64_bound`, `u16_cube_u64_bound`, `tol_mul_u64_bound`, `flag_bit_bound`.
- **Anti-cheating `native.Rat` ↔ cleared-denominator equivalences**: `hooke_proportional_iff_nat`, `within_tolerance_iff_nat`, `superposition_safe_iff_nat`, `raw_length_distorted_iff_nat`, `stiffening_iff_nat`, `softening_iff_nat`, `energy_quad_iff_nat`, `valid_hooke_b_true`, `valid_hooke_b_false`.
- **Domain boundary exclusions**: `past_yield_x1_excluded`, `past_yield_x2_excluded`, `below_tare_l1_excluded`, `below_tare_l2_excluded`, `zero_f1_excluded`, `zero_f2_excluded`.
- **Algebraic & physical laws in `native.Rat`**:
  - Mutually exclusive and exhaustive stiffness trichotomy: `exact_disjoint_stiffening`, `exact_disjoint_softening`, `stiffening_disjoint_softening`, `stiffness_trichotomy_exhaustive`;
  - Tare-baseline invariance & un-tared distortion law: `hooke_baseline_shift_invariant`, `raw_length_distorted_of_nonzero_tare`;
  - Exact quadratic elastic potential energy & monotonicity: `pred_energy_rat_eq`, `pred_energy_matches_u2`, `energy_quadruples_on_double_load`, `hooke_strict_mono`.
- **Formalized in-proof witnesses**: `witness_hooke_1678_spaces_and_wheel`, `witness_steel_wire_yield_boundary`, `witness_baseline_failure_a`, `witness_f64_5pct_ties`, `witness_u32_energy_overflow`.
- **End-to-end streaming I/O trace guarantee (`app/proofs/`)**: proves `may_panic = false`, `no_alloc` runtime safety, exact chunk-invariant decoding/encoding, and exit-code soundness (`0` / `1` / `2`).

---

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base (TCB)**:
  - The formal guarantee relies on the Rattle compiler (`rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`), the AnTT proof checker, LLVM lowering (including `-O3` whole-program passes for `hooke_io.o3`), the Apache-2.0 Rattle runtime (`rattle/rattle/lib/runtime`), and the Linux x86-64 kernel syscall interface.
  - Physical applicability outside the integer wire contract — including linear-elastic isotropy, absence of hysteresis/creep/plasticity below `x_yield`, quasi-static loading, constant temperature, accurate zero-baseline tare measurement `l0`, and consistent physical units across callers — remains an external modeling assumption not verified by the integer proofs.
  - Both compiled ELF binaries target x86-64-v3 (AVX2 + BMI) Linux and are rejected on CPUs lacking AVX2 by `replay_hooke_io.py`.
- **AI-Assistance Disclosure**:
  - The Rattle implementation, AnTT specifications and proofs, verification/replay scripts, documentation, and test suite in this package were authored with AI coding assistance and mechanically verified via pinned Rattle/AnTT builds (`--no-fallback`, zero axioms), 9 paired `RattleTheorem` negative controls, independent two-host ELF replay, and automated unit tests.

---

## 5. Reproducing Offline Checks & Full Verification

```bash
# Portable offline audit (no Rattle compiler required):
python3 -B -I kernel/hooke_io/verify_hooke_io.py --python-only

# Replay both checked-in ELFs on x86-64 AVX2 Linux (with Throughput + Peak RSS benchmarks):
python3 -B -I kernel/hooke_io/replay_hooke_io.py \
  evidence/rattle/hooke-io/hooke_io.elf \
  --o3 evidence/rattle/hooke-io/hooke_io_o3.elf --benchmark

# Run the unit test suite (set OPENSCILANG_REPLAY_HOOKE_IO=1 on x86-64 AVX2 Linux for live ELF replay):
OPENSCILANG_REPLAY_HOOKE_IO=1 python3 -B -W error::ResourceWarning -m unittest -v tests/test_hooke_io.py
```

Full dual-host evidence, receipts, ISA disassembly counts, benchmark comparisons, and all 9 negative-control logs live in [`evidence/rattle/hooke-io/README.md`](../../evidence/rattle/hooke-io/README.md).
