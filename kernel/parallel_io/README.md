# `kernel/parallel_io` — Stage 2/3 Dual-Profile Verified Exact Rational Parallel-Resistor Network, Current Divider, Power Conservation & Short-Circuit Guard Kernel (`Refs #20`)

This package delivers a formally verified, standalone x86-64 Linux streaming executable (`parallel_io`) for **exact rational parallel-resistor networks** built from a single set of `native.Rat` specifications and zero-axiom AnTT proofs into **two proved native ELF profiles**:

- **`app:parallel_io`** (`o3 = False`, `proved = True`, `fallback = False`) — scalar proved binary;
- **`app:parallel_io.o3`** (`o3 = True`, `whole_program = True`, `proved = True`, `fallback = False`) — whole-program optimized proved binary.

Both binaries share the exact same `RattleTheorem` digest and produce byte-for-byte identical outputs across all 14 named historical/adversarial witnesses, the 65,792-frame corpus, irregular-pipe streaming tests, truncated-tail error checks (`exit 1`), and `/dev/full` write-error checks (`exit 2`).

---

## 1. Physical Model & Primary Sources

- **OpenStax**, *University Physics Volume 2* (2016), **§10.2** (*Resistors in Series and Parallel*):
  - *Resistors in Parallel* & **Equation 10.3**: resistors connected across the same pair of nodes by continuous wires of negligible resistance share the same potential drop (`V1 = V2 = V`), satisfy nodal current conservation (`I = I1 + I2`), obey the reciprocal resistance law `R_p = (1/R1 + 1/R2)^(-1)` (generalized to three branches `R_{p3} = (1/R1 + 1/R2 + 1/R3)^(-1)`), and satisfy strict monotonicity `R_p < min(R1, R2)` for positive resistances;
  - **Example 10.3**: `1.00 Ω || 2.00 Ω || 2.00 Ω = 0.50 Ω` (inherently rational, non-integer resistance);
  - *Check Your Understanding 10.2* (in the *Resistors in Series* subsection): informal characterization of an ideal short as a zero-resistance wire placed across a component (adapted here to the 0 Ω parallel-branch boundary under prescribed finite total current).
- **Repository context** (`Refs #20`, `parallel-model`; `contributions/parallel-model/rational-closure.json` and `kernel/parallel/`):
  - **Integer non-closure**: among `65,025` positive pairs `(r1, r2) ∈ [1, 255]^2`, only `531` yield integer `R_p`, while `509` satisfy `R_p < 1 Ω` (e.g., `1 || 1 = 1/2`, `1 || 255 = 255/256`), where naive integer floor division fakes a `0 Ω` short;
  - **Double-short exclusion vs. single ideal short**: under prescribed finite total current `I`, a single `0 Ω` branch yields `R_p = 0, V = 0, P = 0` (`ParallelDefined`), whereas double short `(0, 0)` has indeterminate branch current sharing and `0/0` and is rejected;
  - **Series vs. parallel topology separation**: proved AM-HM inequality `4 * R_p <= R_s` with equality iff `r1 = r2` (`R_p < R_s` strictly for all positive inputs);
  - **Equal-voltage connecting-lead premise** (`rational-closure.json` §VI): bit `0x40` indicates that the pair is defined and the connecting lead is ideal. As a correction to the physical interpretation in `core/src/lib.rt` line 84, a nonzero lead can still have zero voltage drop at zero current. The frame payload always describes the ideal pair without the lead. For 3 Ω and 6 Ω at 3 A it encodes 6 V. Including 1 Ω in series with the first resistor would instead yield a total resistance of 12/5 Ω and a terminal voltage of 7.2 V. The two complete branches still share the same terminal voltage.
  - **Wide `u64` voltage & quartic power conservation**: `v_num = I * r1 * r2` (up to `65535^3 = 281,462,092,005,375`, avoiding `u16` wrap on `15,243,854` `u8^3` triples and `u32` wrap) and `p_num = I^2 * r1 * r2` (up to `65535^4 = 18,445,618,199,572,250,625 <= 2^64 - 1`, exact in `u64` while overflowing `u32` and exceeding IEEE-754 `f64`'s `2^53` exact integer ceiling).

---

## 2. Binary Wire Protocol (`10 B -> 33 B`, Little-Endian)

Each input record is **10 bytes** (`<5H`, five unsigned 16-bit integers):

| Byte Offset | Field | Meaning |
|---|---|---|
| `0..2` | `r1: u16` | Branch 1 resistance $R_1$ ($\Omega$, `0..65535`) |
| `2..4` | `r2: u16` | Branch 2 resistance $R_2$ ($\Omega$, `0..65535`; `r1 + r2 > 0` excludes double short `(0, 0)`) |
| `4..6` | `r3: u16` | Optional branch 3 resistance $R_3$ ($\Omega$, `0..65535`; `r3 > 0` enables 3-branch Eq. 10.3 check) |
| `6..8` | `current: u16` | Prescribed total source current $I$ (A, `0..65535`) |
| `8..10` | `lead_r: u16` | Series connecting-lead resistance on branch 1 ($\Omega$, `0..65535`; `0` = ideal zero-resistance wire) |

Each output record is **33 bytes** (`<B4Q`, one `flags` byte + four little-endian `u64` diagnostics; all zero bytes on rejected double short `r1 == 0 && r2 == 0`):

| Byte Offset | Field | Exact `native.Rat` / Arithmetic Specification |
|---|---|---|
| `0` | `flags: u8` | Bitmask of 8 verified `native.Rat` predicates (see table below) |
| `1..9` | `rp_num: u64` | Exact numerator $r_1 r_2$ of $R_p$ (`0` on double short; max `4,294,836,225`) |
| `9..17` | `rp_den: u64` | Exact positive denominator $r_1 + r_2$ of $R_p$ (`0` on double short; max `131,070`) |
| `17..25` | `v_num: u64` | Exact numerator $I r_1 r_2$ of terminal voltage $V = I R_p$ over `rp_den` (`0` on double short; max `281,462,092,005,375`) |
| `25..33` | `p_num: u64` | Exact numerator $I^2 r_1 r_2$ of total dissipated power $P = I^2 R_p = V^2/R_1 + V^2/R_2$ over `rp_den` (`0` on double short; max `18,445,618,199,572,250,625`) |

### Verified `flags` Bitmask (`native.Rat` Specifications)

| Bit | Mask | Spec Predicate | Meaning (`harmonic_eq_rat r1 r2 = (1/r1 + 1/r2)^(-1)`) |
|---|---|---|---|
| 0 | `0x01` | `ParallelDefined` | `0 < r1 + r2` (rejects indeterminate double short `(0, 0)`) |
| 1 | `0x02` | `BothPositive` | `0 < r1 ∧ 0 < r2` (strict reciprocal-law & monotonicity domain) |
| 2 | `0x04` | `SingleShort` | `(r1 = 0 ∧ 0 < r2) ∨ (0 < r1 ∧ r2 = 0)` (single ideal short -> `R_p = V = P = 0`) |
| 3 | `0x08` | `ParallelIntClosedRat` | `BothPositive ∧ ∃ m : ℕ, harmonic_eq_rat r1 r2 ≡ nat m` |
| 4 | `0x10` | `FloorCollapsesToZeroRat` | `BothPositive ∧ harmonic_eq_rat r1 r2 <ℚ 𝟙` (integer floor fakes `0 Ω` short) |
| 5 | `0x20` | `SeriesParallelSharp4Rat` | `BothPositive ∧ nat 4 *ℚ harmonic_eq_rat r1 r2 ≡ nat (r1 + r2)` (exact AM-HM equality `r1 = r2`) |
| 6 | `0x40` | `EqualVoltageLeadValid` | `ParallelDefined ∧ lead_r = 0` (ideal zero-resistance connecting wire premise) |
| 7 | `0x80` | `ThreeBranchSubUnitRat` | `BothPositive ∧ 0 < r3 ∧ harmonic_three_rat r1 r2 r3 ≤ℚ 𝟙` (3-branch Eq. 10.3 `R_{p3} <= 1 Ω`) |

Streaming I/O processes up to **400 frames per batch** (`IN_BUF = 4000` bytes, `OUT_BUF = 13200` bytes, carry tail `<= 9` bytes), exiting `0` on clean EOF, `1` on truncated trailing bytes (`1..9` bytes), and `2` on write failure (e.g., `/dev/full`).

---

## 3. Formal Verification Scope (`core/proofs/Lib.antt` & `app/proofs/`)

All 46 `pub` theorems and witnesses in `core/proofs/Lib.antt` plus all streaming I/O proofs in `app/proofs/` check under Rattle/AnTT with **zero axioms** (`proved = True`, `fallback = False`):

- **Overflow safety bounds (`u64` widening through quartic `65535^4`)**: `u16_mul_u64_bound`, `u16_sum_u64_bound`, `u16_cube_u64_bound`, `u16_quartic_u64_bound`, `flag_bit_bound`.
- **Anti-cheating `native.Rat` reciprocal & harmonic-sum laws**: `double_short_excluded`, `inv_inv_of_pos`, `inv_sum_mk`, `inv_sum_eq_slash`, `harmonic_eq_mk`, `harmonic_eq_formula`, `inv_sum_pos`, `harmonic_pos`, `inv_harmonic_eq`, `reciprocal_law_iff_formula`, `reciprocal_law_unique`.
- **Strict monotonicity, symmetry, associativity & 3-branch Eq. 10.3**: `harmonic_lt_left`, `harmonic_comm`, `harmonic_lt_right`, `harmonic_lt_min`, `harmonic_assoc`, `harmonic_three_formula`.
- **AM-HM series vs. parallel separation & exact equality characterization**: `four_parallel_le_series_sq`, `four_harmonic_le_series_rat`, `harmonic_lt_series_rat`, `series_parallel_sharp4_iff_eq_branches`.
- **Terminal voltage, current divider (KCL + equal voltage), exact power conservation & short-circuit laws**: `terminal_voltage_rat_eq`, `branch_current_divider_laws`, `power_conservation_rat`, `single_short_left`, `single_short_right`, `both_pos_disjoint_single_short`, `parallel_defined_dichotomy`, `lead_resistance_breaks_equal_voltage`.
- **Anti-cheating `native.Rat` ↔ cleared-denominator & boolean decision bridges**: `parallel_int_closed_iff_nat`, `floor_collapses_zero_iff_nat`, `sharp4_iff_nat`, `three_branch_sub_unit_iff_nat`, `parallel_defined_b_true`, `parallel_defined_b_false`.
- **Formalized in-proof witnesses**: `witness_nonclosure_1_1`, `witness_resistors_3_6_and_lead_failure`, `witness_floor_zero_1_255`, `witness_openstax_example_10_3`, `witness_f64_reciprocal_traps`, `witness_u16_u32_overflow_bounds`.
- **End-to-end streaming I/O trace guarantee (`app/proofs/`)**: proves `may_panic = false`, `no_alloc` runtime safety, exact chunk-invariant decoding/encoding, and exit-code soundness (`0` / `1` / `2`).

---

## 4. TCB & AI-Assistance Disclosure

- **Trusted Computing Base (TCB)**:
  - The formal guarantee relies on the Rattle compiler (`rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`), the AnTT proof checker, LLVM lowering (including `-O3` whole-program passes for `parallel_io.o3`), the Apache-2.0 Rattle runtime (`rattle/rattle/lib/runtime`), and the Linux x86-64 kernel syscall interface.
  - Physical applicability outside the integer wire contract — including steady-state DC ohmic linearity, temperature independence, actual parallel circuit topology, zero contact/wire resistance whenever `lead_r = 0`, finite prescribed current excitation on single-short branches (rather than a conflicting nonzero ideal voltage source), and consistent caller-tracked units ($\Omega$, A, V, W) — remains an external modeling assumption not verified by the integer proofs.
  - Both compiled ELF binaries target x86-64-v3 (AVX2 + BMI) Linux and are rejected on CPUs lacking AVX2 by `replay_parallel_io.py`.
- **AI-Assistance Disclosure**:
  - The Rattle implementation, AnTT specifications and proofs, verification/replay scripts, documentation, and test suite in this package were authored with AI coding assistance and mechanically verified via pinned Rattle/AnTT builds (`--no-fallback`, zero axioms), 9 paired `RattleTheorem` negative controls, independent two-host ELF replay, and automated unit tests.

---

## 5. Reproducing Offline Checks & Full Verification

```bash
# Portable offline audit (no Rattle compiler required):
python3 -B -I kernel/parallel_io/verify_parallel_io.py --python-only

# Replay both checked-in ELFs on x86-64 AVX2 Linux (with Throughput + Peak RSS benchmarks):
python3 -B -I kernel/parallel_io/replay_parallel_io.py \
  evidence/rattle/parallel-io/parallel_io.elf \
  --o3 evidence/rattle/parallel-io/parallel_io_o3.elf --benchmark

# Run the unit test suite (set OPENSCILANG_REPLAY_PARALLEL_IO=1 on x86-64 AVX2 Linux for live ELF replay):
OPENSCILANG_REPLAY_PARALLEL_IO=1 python3 -B -W error::ResourceWarning -m unittest -v tests/test_parallel_io.py
```

Full dual-host evidence, receipts, ISA disassembly counts, benchmark comparisons, and all 9 negative-control logs live in [`evidence/rattle/parallel-io/README.md`](../../evidence/rattle/parallel-io/README.md).
