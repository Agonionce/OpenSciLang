# Series & Parallel Hookean Spring Composition Rattle/AnTT Kernel (`kernel/spring/`)

Isolated Rattle/AnTT verified library package (`openscilang_spring`, `proved = True`, zero axioms) formalizing both **series** and **parallel** Hookean spring composition (R. Hooke, *Lectures de Potentia Restitutiva, or of Spring*, London, 1678, pp. [1]–[4]; OpenStax *College Physics 2e* §16.1 Eq. 16.1; Featured Task `#19`, `spring-compose`).

Complements `kernel/hooke/` (`#18`, single-spring proportionality & elastic yield limit) and extends `kernel/parallel/` (`#19`/`#20`, which already covers the `u8` series-spring harmonic stiffness law, stiffness witnesses, and AM-HM stiffness bound with electrical short-circuit `0`) to full `u16` stiffnesses, strict zero-stiffness rejection, the `u8` compliance-sum interface with exact `1000/k` unit conversion, parallel springs, series/parallel stretch and load sharing, static elastic energy conservation, and rigid-bar mechanics — without modifying any existing kernel package, any of the five pinned DC-circuit files (`python3 kernel/audit.py --inputs-only`), or any of the 14 existing `kernel/science/` targets (`python3 -IB kernel/science/audit.py`).

## Physical Scope & Modeling Choices

Building on `contributions/spring-compose/compliance-sum.json` (§1–§8):

- **Compliance-sum integer interface (§5, §8)**:
  - Series compliance sum `c_eq = c1 + c2` (`u8 -> u16`, max `510 <= 65,535`, rejecting zero compliance `c1 == 0 || c2 == 0`).
  - Series stretch `x = F * (c1 + c2)` (`u8 -> u32`, max `255 * 510 = 130,050 > 65,535`, overflowing `u16`, fitting `u32`).
  - Exact stiffness-to-compliance unit conversion `c (mm/N) = 1000 / k (N/m)` (`ExactComplianceMmPerN`: `(c // 1000) ≡ inv (nat k)` in `native.Rat`, proving `k = 1` and `k = 2` admit no `u8` compliance, leaving 12 admissible divisors in `1..=255` plus `500, 1000` in `u16`).
- **Full `u16` stiffness-domain exact rational composition (§3, §4, §6)**:
  - Covers the flagship `k1 = 200, k2 = 500 N/m, F = 10 N` pair natively (which exceeded `kernel/parallel`'s `u8` input range) as well as the `u8` unit-error pair `k1 = 100, k2 = 250 N/m, F = 10 N`.
  - Rejects zero stiffness (`k1 == 0 || k2 == 0`): unlike an ideal electrical short, a zero-stiffness spring has undefined compliance `1/0` and cannot transmit static tension.
  - Series stiffness `k_s = (1/k1 + 1/k2)^(-1)` as `(u32, u32)` (`65535^2 = 4,294,836,225 < 2^32`) and series stretch `x_s = F/k1 + F/k2` as `(u64, u32)` (`65535 * 131070 = 8,589,672,450 > 2^32 - 1`, requiring `u64` numerator).
  - Parallel stiffness `k_p = k1 + k2` (`u16 -> u32`, max `131,070`), equal-displacement parallel stretch `x_p = F / (k1 + k2)` (`k1*x + k2*x = F`), and exact load sharing `(F1, F2) = (F*k1/(k1+k2), F*k2/(k1+k2))` (`F1 + F2 = F` and `F1/k1 = F2/k2`).
- **Error A (AM-HM separation), Energy Conservation, and Rigid-Bar Tilt (§4, §6, §7)**:
  - Proves `4 * k_s <= k_p` in `native.Rat` with exact equality `4 * k_s == k_p ↔ k1 == k2` for `k1, k2 > 0` (`four_series_eq_parallel_rat_iff`, `am_hm_eq_iff`), and `4 * x_p <= x_s` in `native.Rat` for all `F >= 0` (`four_parallel_stretch_le_series_stretch_rat`). For positive stiffnesses, `x_s - 4 x_p = F (k1 - k2)^2 / (k1 k2 (k1 + k2))`. Thus equality holds iff F is zero or the stiffnesses coincide. This last equivalence is a separate algebraic consequence. The stretch underestimation ratio `x_s / x_p >= 4` requires `F > 0`, giving `49/10 = 4.9x` on `(200, 500)` and `(100, 250)`.
  - Proves exact elastic potential energy conservation `E1 + E2 = E_eq` directly in `native.Rat` for both series and parallel compositions.
  - Formalizes §7's massless rigid bar with load at `a = p/q` in `(0, 1)`: pure parallel translation (`x1 = x2`) holds iff `(1 - a)/k1 = a/k2`, and Cauchy-Schwarz proves `bar_compliance_rat k1 k2 p q >= inv (nat (k1 + k2))` in `native.Rat` (`bar_compliance_ge_parallel_rat`) with exact equality in `native.Rat` iff `RigidBarPureTranslationRat k1 k2 p q` (`bar_compliance_eq_parallel_rat_iff`, plus cleared-`ℕ` `bar_compliance_eq_iff_no_tilt_nat`).

## Anti-Cheating Specifications & Zero-Axiom Proofs

- **`specs/Lib.antt`** (`7` `unfoldable` predicates total: `6` unsimplified-law anti-cheating `native.Rat` specs + `ParallelStiffnessSpec` directly stating `nat k_eq ≡ nat k1 +ℚ nat k2`):
  - `ExactComplianceMmPerN`: `(c // 1000) ≡ inv (nat k)` (without writing `k * c`).
  - `SeriesStiffnessRat`: `(0 < k1) × (0 < k2) × (0 < num) × (0 < den) × (inv (num // den) ≡ inv (nat k1) +ℚ inv (nat k2))` (without writing `k1 * k2` or `k1 + k2`).
  - `SeriesStretchRat`: `(num // den) ≡ (f // k1) +ℚ (f // k2)` (without clearing denominators).
  - `ParallelStretchRat`: `nat k1 *ℚ (num // den) +ℚ nat k2 *ℚ (num // den) ≡ nat f` (without writing `k1 + k2`).
  - `ParallelLoadShareRat`: `(f1n // den) +ℚ (f2n // den) ≡ nat f` and `(f1n // den) *ℚ inv (nat k1) ≡ (f2n // den) *ℚ inv (nat k2)`.
  - `RigidBarPureTranslationRat`: `((a_den - a_num) // a_den) *ℚ inv (nat k1) ≡ (a_num // a_den) *ℚ inv (nat k2)`.
  - `ParallelStiffnessSpec`: `(0 < k1) × (0 < k2) × (nat k_eq ≡ nat k1 +ℚ nat k2) × (k1 < k_eq) × (k2 < k_eq)`.
- **`proofs/Lib.antt`** (zero axioms):
  - Overflow bounds (`u8_sum_bound_u16`, `u8_stretch_bound_u32`, `u16_mul_bound_u32`, `u16_sum_bound_u32`, `u16_series_stretch_num_bound_u64`), bidirectional equivalences (`compliance_conversion_iff`, `rigid_bar_no_tilt_iff`), one-directional construction lemmas (`series_stiffness_rat_of_pos`, `series_stretch_rat_of_pos`, `parallel_stiffness_of_pos`, `parallel_stretch_rat_of_pos`, `parallel_load_share_of_pos`), uniqueness (`series_stiffness_rat_unique`), `compliance_interface_exact_bridge`, `compliance_k1_not_u8`, `compliance_k2_not_u8`, `four_series_le_parallel_rat`, `four_series_eq_parallel_rat_iff`, `four_parallel_stretch_le_series_stretch_rat`, `am_hm_eq_iff`, strict upper bound `series_stiffness_lt_min` (`k_s < min(k1, k2) <= max(k1, k2) < k_p`), `series_energy_conservation_rat`, `parallel_energy_conservation_rat`, `bar_compliance_ge_parallel_rat`, `bar_compliance_eq_parallel_rat_iff`, `bar_compliance_eq_iff_no_tilt_nat`, and primary witnesses `witness_flagship_200_500`, `witness_u8_unit_error_100_250`, `witness_overflow_u16_and_u32`.
- **`src/lib.rt`** (9 `#[total]` functions):
  - `series_compliance_checked`, `series_stretch_compliance_u32`, `compliance_matches_stiffness`, `series_spring_stiffness_exact`, `series_spring_stretch_exact`, `parallel_spring_stiffness_u32`, `parallel_spring_stretch_exact`, `parallel_load_share_exact`, `bar_no_tilt_point`.

## Reproducing Locally

1. **Pure-Python exact `Fraction` oracle (works on any OS, no Rattle required)**:
   ```bash
   python3 -I kernel/spring/negative_control_spring.py --python-only
   python3 -O -I kernel/spring/negative_control_spring.py --python-only
   python3 -m unittest tests/test_spring_kernel.py -v
   ```
2. **Real Rattle build & 6-mutant negative control (x86-64 Linux with bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`)**:
   ```bash
   python3 kernel/spring/verify_spring.py /path/to/rattle
   python3 kernel/spring/negative_control_spring.py /path/to/rattle --output /tmp/spring-control
   ```
3. **Published evidence verification**:
   ```bash
   (cd evidence/rattle/spring-classics && sha256sum -c SHA256SUMS)
   ```

## Scope & Trust Model

Per upstream `rattle/docs/THREAT_MODEL.md`, the trusted computing base is non-exhaustively wider than the AnTT kernel (AnTT elaborator/cache/native-nat evaluator, Rattle frontend, MIR/stdlib contracts, bootstrapped compiler binary + AnTT/musl libraries, and Bazel rules/caches/SHA-256). Geometric nonlinearity under finite bar tilt, spring mass/dynamics, preload, material nonlinearity beyond the proportional limit, caller-tracked unit consistency, and whole-program executable verdicts remain outside the integer library contract.
