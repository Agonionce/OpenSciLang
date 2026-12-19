# Rattle kernel · Boyle's Isothermal Ideal-Gas Law (Featured Task #23)

**Status: Rattle/AnTT library build (`openscilang_boyle`, `proved = True`, zero axioms) PASSED on pinned `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, and all 5 paired semantic negative-control mutants exited 1 in `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).** Full receipts, control report, mutated sources, and sanitized diagnostics are recorded in [`evidence/rattle/boyle-classics/`](../../evidence/rattle/boyle-classics/README.md) (compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, matching upstream's `20261219T083506Z` clean source bootstrap). An independent `-O`-safe Python exact `fractions.Fraction` oracle (`python3 -O kernel/boyle/negative_control_boyle.py --python-only`) checks all 25 rows of Boyle's 1662 p. 60 Compression Table, all 28,561 quadruples in `[0..12]^4`, all 4,913 triples in `[0..16]^3`, and all 5 semantic mutants.

This isolated subpackage formalizes Featured Task #23 (`boyle-source`) without modifying the five pinned DC-circuit files in [`kernel/`](../).

## Primary source & physical modeling scope

- **Primary source**: R. Boyle, *A Defence of the Doctrine touching the Spring and Weight of the Air* (London, 1662), Part II, Chap. V, p. 60 (*A Table of the Condensation of the Air*, cross-referenced against the EEBO-TCP A28956 transcription audited in [`contributions/boyle-source/condensation-table.json`](../../contributions/boyle-source/condensation-table.json)):
  - 25 rows of enclosed air volume $A \in \{48, 46, \dots, 12\}$ quarter-inch tube divisions and absolute mercury pressure $D = B + C$ recorded to $1/16$ inch of mercury ($C = 29\frac{1}{8}\text{ in Hg} = 466/16$).
  - Theoretical Column $E$ computes $E^* = P_1 V_1 / V_2$ under reciprocal proportion.
  - Scaling pressure by $16$ ($P_{16} = 16 D \in [466, 1881]$) makes all 25 rows exact integers in `u16 × u16`, with first-row reference product $K_0 = 466 \times 48 = 22{,}368$.
  - Relative deviations across all 25 rows span $[-3/3728, +23/1864] \approx [-0.08047\%, +1.23391\%]$ (`A=15` to `A=34`), so all 25 rows pass exact `1/80 = 1.25%` tolerance (`19/25` pass `1.0%`), whereas `0/25` gauge-only rows (`B` omitting atmospheric pressure `C`) pass.
- **Caller assumptions**: constant temperature, fixed amount of gas (no leakage or trapped-air accession), uniform glass-tube cross-section, absolute pressure $D = B + C$ (not gauge pressure $B$), and ideal-gas regime.

## Anti-cheating specification & zero-axiom proof architecture

1. **[`specs/Lib.antt`](specs/Lib.antt)** states the exact rational Boyle relations directly in `native.Rat.ℚ`:
   - `boyle_predicted_p2 p1 v1 v2 = (nat p1 *ℚ nat v1) /ℚ nat v2` (theoretical Column $E^*$),
   - `BoyleExactRat`: strict positivity (`0 < p1, v1, p2, v2`) and `nat p1 *ℚ nat v1 ≡ nat p2 *ℚ nat v2`,
   - **`BoyleWithinTolRat`** (anti-cheating): `ValidBoylePair` and two-sided `abs (nat p2 -ℚ boyle_predicted_p2 p1 v1 v2) ≤ℚ boyle_predicted_p2 p1 v1 v2 /ℚ nat 80` (never pre-writing the cleared-denominator constants `79` or `81`),
   - **`PredictedExceedsInitial`** (anti-cheating): `ValidBoyleTriple` and `nat p1 <ℚ boyle_predicted_p2 p1 v1 v2` (never pre-writing `v2 < v1`),
   - `BoyleWithinTolNat` (cleared-denominator `79*(p1*v1) ≤ 80*(p2*v2) ≤ 81*(p1*v1)`) and `ExactBoylePrediction` (exact rational Column $E^*$ output pair without truncation).
2. **[`proofs/Lib.antt`](proofs/Lib.antt)** proves all properties with **zero axioms**:
   - **Exact equivalence, symmetry & transitivity**: `boyle_exact_iff_nat`, `boyle_exact_iff_pred`, `boyle_exact_sym`, `boyle_exact_trans`.
   - **Inverse-proportionality monotonicity**: `boyle_inverse_mono_le`, `boyle_inverse_mono_strict` ($V_2 < V_1 \iff P_1 < P_2$), `boyle_equal_vol_iff_equal_press`, `boyle_pred_antitone` ($V_2 < V_2' \implies E^*(V_2') < E^*(V_2)$), and `predicted_exceeds_iff_fields` ($P_1 < E^* \iff V_2 < V_1$).
   - **Two-sided `abs` tolerance equivalence**: `boyle_within_tol_iff_nat` derives `79*(p1*v1) ≤ 80*(p2*v2) ≤ 81*(p1*v1)` from `abs (P2 - E*) ≤ E* / 80` in `native.Rat` by handling both `p1*v1 ≤ p2*v2` (upper branch) and `p2*v2 < p1*v1` (lower branch) cleanly without truncated natural subtraction.
   - **Overflow bounds & primary 1662 witnesses**: `pv_bound_u32` ($65{,}535^2 = 4{,}294{,}836{,}225 < 2^{32}$), `tol_scaled_bound_u64` ($81 \times 65{,}535^2 = 347{,}881{,}734{,}225 \ll 2^{64}$), exact halving `(466,48,932,24)` & quartering `(466,48,1864,12)`, Boyle observed negative-branch row `A=15` `(466,48,1490,15)`, max positive-branch row `A=34` `(466,48,666,34)`, row `A=12` `(466,48,1881,12)`, sharp upper rejection `(466,48,667,34)`, gauge rejections `(0,48,23,46)` & `(466,48,23,46)`, and non-integer Column $E^*$ `A=42 -> 3728/7`.
3. **[`src/lib.rt`](src/lib.rt)** implements four `#[total]` functions:
   - `pv_product(p: u16, v: u16) -> u32` (`result ≡ p * v`)
   - `boyle_within_tolerance(p1, v1, p2, v2: u16) -> bool` (biconditional `↔` to both `BoyleWithinTolRat` and `BoyleWithinTolNat`)
   - `boyle_compression_raises_pressure(p1, v1, v2: u16) -> bool` (biconditional `↔` to `PredictedExceedsInitial`)
   - `boyle_predict_pressure(p1, v1, v2: u16) -> Option<(u32, u16)>` (`Some` satisfies `ExactBoylePrediction`, `None` satisfies `¬ ValidBoyleTriple`).

## Trust base audit (`anthropics/rattle@3237c149`)

- Zero `axiom` declarations in `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, or upstream `antt/lib/` and `rattle/library/core/specs/`.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel alone; it includes (non-exhaustively): AnTT's kernel, elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR semantics, program-logic definitions, theorem statements, and stdlib contracts (`//bazel:checked_logic`); the driver, bootstrapped `rattle` binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256 (plus x86-64/Linux machine-model assumptions for whole-program executables). A library build alone also skips whole-program verdict checks.

## Paired negative controls

Run the `-O`-safe Python exact `Fraction` oracle (no Rattle required):

```sh
python3 -O kernel/boyle/negative_control_boyle.py --python-only
```

With a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout on x86-64 Linux with AVX2:

```sh
python3 kernel/boyle/verify_boyle.py ../rattle
python3 kernel/boyle/negative_control_boyle.py ../rattle --output ../boyle-control-run
```

| Mutant | Mutation in `src/lib.rt` | Oracle witness / mismatches | Expected Rattle obligation |
| --- | --- | --- | --- |
| `allow_zero_volume` | Drop `v1 == 0 \|\| v2 == 0` guard | 144 on `[0..12]^4` (e.g. `(466, 0, 100, 0)`) | `boyle_within_tolerance` line 43 return goals |
| `invert_monotonicity` | `v2 < v1` → `v1 < v2` | 3,840 on `[0..16]^3` (e.g. `(466, 48, 24)`) | `boyle_compression_raises_pressure` line 57 `goal returns` |
| `relax_tolerance_bound` | `<= 81u64 * pv1` → `<= 82u64 * pv1` | 28 on `[0..12]^4` & `(466, 48, 667, 34)` | `boyle_within_tolerance` line 43 return goals |
| `narrow_u32_tol_mul` | `u64` tolerance products → `u32` | `(10000, 6000, 10000, 6000)` (`81*6e7 >= 2^32`) | `boyle_within_tolerance` line 42 `goal overflow_mul-*` `< 2^32` |
| `truncate_int_div` | `Some((pv, v2))` → `Some((pv / v2, 1u16))` | 2,692 on `[0..16]^3` & Boyle `A=42` (`532/1 != 3728/7`) | `boyle_predict_pressure` line 77 `goal returns` (`div_by_zero` passes) |

Exit code summary: `0` for `--python-only` oracle & pin check; `2` (`review_required`) when the positive baseline passes and all 5 mutants exit nonzero; `3` (`review_required_subset`) for an explicit `--mutants` subset run; `1` for baseline/setup failure or `unexpected_mutant_success`; `64` (`EX_USAGE`) for CLI errors (never colliding with `2`/`3`).

## AI-assistance disclosure

This Boyle isothermal gas-law kernel subpackage (`kernel/boyle/`), its AnTT specifications and zero-axiom proofs, its negative-control tooling, its unit tests, and its evidence documentation were drafted with AI assistance (Gemini) and verified against the audited Boyle (1662 p. 60) compression table, an independent `-O`-safe Python exact `Fraction` oracle, and a real clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler build (`evidence/rattle/boyle-classics/`). Independent human review of the recorded `review_required` diagnostics and clean-host reproduction remain essential.
