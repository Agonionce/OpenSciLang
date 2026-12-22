# Stage 2/3 Dual-Profile Verified Kirchhoff's Circuit Laws & Wheatstone Bridge (`kirchhoff_io` & `kirchhoff_io.o3`)

Additive Rattle/AnTT package delivering **dual proved x86-64-v3 Linux streaming executables** (`kirchhoff_io` at `o3=False` and `kirchhoff_io.o3` at `o3=True, whole_program=True`, compiled from identical source, specifications, and zero-axiom proofs) for Kirchhoff's two laws and the Wheatstone bridge (G. Kirchhoff, *Annalen der Physik und Chemie*, Bd. 64, 1845, pp. 513–514 & Taf. V Fig. 4; Featured Task `#21`, `kirchhoff-source`). Directly closes community audit PR `#476` Finding #5 in compiled machine code without modifying any existing repository files.

## What Is Proved (Zero Axioms, Pure `native.Rat` Specifications)

1. **PR `#476` Finding #5 Closure (`ValidBridgeResistors5` & `ValidBridgeParams`)** in [core/specs/Lib.antt](core/specs/Lib.antt):
   - Enforces strict positivity `0 < w1, w2, w3, w4, w5` across all five bridge branches (rejecting vacuous `w = (0,0,0,0,0)` and shorted galvanometer `w5 = 0`), strict `0 < denom`, and non-trivial excitation `ib != 0` (rejecting vacuous zero-current states on unbalanced bridges such as `i = 0` on `w = (10, 21, 15, 30, 5)`).
2. **Exact Signed Rational Branch Laws Directly in `native.Rat` (`ℚ`)**:
   - Models physical signed branch currents `I_k = i_k / denom ∈ ℚ` (`int_over_nat`) and battery EMF `E = emf / denom ∈ ℚ` directly in `native.Rat`, without pre-clearing denominators inside the specification predicates (`BridgeKclRat`, `BridgeKvlRat`, `BatteryKvlRat`, `BridgeBalancedRat`, `BridgeTransposeRat`, `StrictBridgeStateRat`, `StrictNullBalancedRat`, `Loop2WrongDiffRat`, and `bridge_flags_spec`).
   - Proves with zero axioms in [core/proofs/Lib.antt](core/proofs/Lib.antt):
     - Exact ring-and-order integer isomorphism `to_ni` and signed rational homomorphism `int_over_nat` (`+ℚ`, `-ℚ`, `*ℚ nat`, `≡ 𝟘 ↔ ≡ pos 0`),
     - Kirchhoff's rank-`(n - 1)` 4-node KCL redundancy (`node_b_from_other_three_kcl`, `bridge_kcl_rat_iff_int`) and single-loop Ohm reduction (`single_loop_ohm_reduction`),
     - Loop KVL inner-to-outer cancellation, Kirchhoff (1845, p. 514) node-potential telescoping, and the exact `-2 * I5 * w5` discrepancy of the erroneous Loop-2 sign (`wrong_loop2_sign_gap_rat`, yielding `-30/3203 V` in `ℚ` on `w2 = 21`),
     - **Tellegen passive no-self-excitation theorem (`passive_zero_battery_forces_all_zero_rat`)**: under `ValidBridgeResistors5` + `BridgeKclRat` + `BridgeKvlRat`, `Ib = 0` forces `I1 = I2 = I3 = I4 = I5 = 0`,
     - **Full bidirectional Wheatstone bridge theorem (`wheatstone_null_iff_balanced_rat`)**: under `StrictBridgeStateRat` (`denom > 0`, `w1..w5 > 0`, `Ib != 0`, KCL, KVL), `BridgeBalancedRat w1 w2 w3 w4` (`w1/w2 = w3/w4` in `ℚ`) holds **if and only if** `I5 = 0` in `ℚ`!
3. **Overflow-Free `i64` / `u64` Arithmetic & Exact Two's-Complement Wire Codecs**:
   - Supports signed `i16` current numerators (`-32768..=32767`), unsigned `u16` common denominator & `rb`, unsigned `u32` resistances (`0..=4,294,967,295`), and signed `i32` scaled EMF, computing all KVL residuals in exact `i64` (`|res| < 2^49 << 2^63`, eliminating 32-bit wrap-to-zero at `-2^32`) and Wheatstone balance in exact `u64` (eliminating both `f32` and `f64` ratio false positives at `2^27` scale as well as `f64` KCL/KVL false negatives on non-dyadic denominators like `3203`).
4. **Dual-Profile Verified Streaming Executables** ([app/BUILD.bazel](app/BUILD.bazel), [app/src/main.rt](app/src/main.rt)):
   - Both `kirchhoff_io` (`o3 = False`) and `kirchhoff_io.o3` (`o3 = True, whole_program = True`) are built with `proved = True, fallback = False`, zero axioms, `#[never_panics]`, and an independent [app/proofs/Guarantee.antt](app/proofs/Guarantee.antt) claim.
   - Input frame (40 bytes): `[ib, i1, i2, i3, i4, i5: 6 x i16 LE, denom: u16 LE, rb: u16 LE, w1..w5: 5 x u32 LE, emf: i32 LE]`.
   - Output frame (33 bytes): `[flags: u8, loop1_res: i64 LE, loop2_res: i64 LE, loop2_wrong_res: i64 LE, battery_res: i64 LE]`.
   - Exit codes: `0` clean EOF on 40-byte boundary, `1` read error or 1..39 truncated trailing bytes, `2` stdout write error.

## Commands

```bash
# Offline pin check, anti-cheating audit, and exact 65,792-frame Fraction oracle (-O safe):
python3 -B -I kernel/kirchhoff_io/verify_kirchhoff_io.py --python-only
python3 -B -I -O kernel/kirchhoff_io/verify_kirchhoff_io.py --python-only

# Full dual-profile build, replay, benchmark, and 7 RattleTheorem negative controls (inside isolated Rattle checkout):
python3 -B -I kernel/kirchhoff_io/verify_kirchhoff_io.py /path/to/rattle --output /path/to/evidence --benchmark

# Live dual-ELF replay and unit tests (x86-64-v3 Linux):
OPENSCILANG_REPLAY_KIRCHHOFF_IO=1 python3 -B -m unittest tests/test_kirchhoff_io.py -v
```

## Trusted Computing Base (TCB) & Scope Caveats

- Formal guarantees hold modulo the Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT proof checker, Linux x86-64 syscall semantics, and x86-64-v3 CPU execution (`avx2` + BMI1 `tzcnt` in both ELFs, BMI2 `mulx` in `kirchhoff_io_o3.elf`; both binaries are static `ET_DYN` ELFs with zero `PT_INTERP` and zero libc). Upstream Apache-2.0 stdlib attribution notices ship in [evidence/rattle/kirchhoff-io/NOTICE.txt](../../evidence/rattle/kirchhoff-io/NOTICE.txt).
- Physical steady-state lumped-circuit assumptions (negligible displacement current, lumped contact EMF without distributed Faraday magnetic induction, fixed reference orientation matching Taf. V Fig. 4) lie outside the discrete rational contract, as documented in [contributions/kirchhoff-source/annalen-p513-two-laws.json](../../contributions/kirchhoff-source/annalen-p513-two-laws.json).
- Drafted with AI assistance and verified directly via isolated Rattle/AnTT builds, 7 mutually distinguishable `RattleTheorem` negative controls, and dual-host (WSL2 + bare-metal Linux x86-64-v3) execution.
