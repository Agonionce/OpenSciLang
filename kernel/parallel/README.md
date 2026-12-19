# Rattle kernel · Exact Rational Parallel Resistors & Series Springs (Featured Tasks #19 & #20)

**Status: Rattle/AnTT library build (`openscilang_parallel`, `proved = True`, zero axioms) PASSED on pinned `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, and all 4 paired semantic negative-control mutants exited 1 in `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).** Full receipts, control report, mutated sources, and sanitized diagnostics are recorded in [`evidence/rattle/parallel-classics/`](../../evidence/rattle/parallel-classics/README.md) (compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, matching upstream's `20261219T083506Z` clean source bootstrap). An independent `-O`-safe Python exact `fractions.Fraction` oracle (`python3 -O kernel/parallel/negative_control_parallel.py --python-only`) exhaustively checks all 65,536 `u8 × u8` pairs, 4,096 positive 3-branch associativity triples, exact `u16` voltage overflow counts (`15,243,854` triples), and all Featured #19/#20 benchmarks.

This isolated subpackage formalizes Featured Tasks #20 (`parallel-model`) and #19 (`spring-compose`) without modifying the five pinned DC-circuit files in [`kernel/`](../).

## Primary sources & algebraic isomorphism (#20 & #19)

- **Parallel resistors (#20, `parallel-model`)**: OpenStax, *University Physics Volume 2* (2016), [§10.2 Resistors in Series and Parallel](https://openstax.org/books/university-physics-volume-2/pages/10-2-resistors-in-series-and-parallel), Equation 10.3:
  $$R_P = \left(\frac{1}{R_1} + \frac{1}{R_2}\right)^{-1}$$
  under equal branch potential drop ($V_1 = V_2 = V$, negligible lead resistance) and node current conservation ($I = I_1 + I_2$), with $R_P$ strictly smaller than the smallest positive individual resistance. Example 10.3 ($1.00\,\Omega \parallel 2.00\,\Omega \parallel 2.00\,\Omega = 0.50\,\Omega$) already exhibits non-integer rational closure.
- **Series Hookean springs (#19, `spring-compose`)**: R. Hooke, *Lectures de Potentia Restitutiva, or of Spring* (London, 1678), pp. [1]–[4] (*Ut tensio sic vis*); modern series composition of massless ideal linear springs under equal tension $F$ adds compliances $c_{\mathrm{eq}} = c_1 + c_2 = 1/k_1 + 1/k_2$, yielding the exact same harmonic-sum law for effective stiffness $k_{\mathrm{eq}} = (1/k_1 + 1/k_2)^{-1}$.
- **Domain & short-circuit convention**:
  - `r1, r2: u8`: non-negative integer resistances ($\Omega$) or spring stiffnesses ($\text{N/m}$).
  - `ParallelDefined r1 r2 := 0 < r1 + r2`: excludes only the indeterminate double short `(0, 0)` (where `0/0` is undefined and ideal branch currents are non-unique). A single ideal short (`r1 = 0, r2 > 0` or `r1 > 0, r2 = 0`) under prescribed finite total current $I$ yields exact $0\,\Omega$ ($0 / (r_1 + r_2) = 0$) and $V = 0\,\text{V}$.
  - Caller assumptions: steady-state DC ohmic linearity, zero-resistance leads (equal branch voltage), or massless collinear linear springs below the proportional limit without rotational degrees of freedom, plus caller-tracked physical units.

## Anti-cheating specification & zero-axiom proof architecture

1. **[`specs/Lib.antt`](specs/Lib.antt)** states the unsimplified harmonic-sum law directly in `native.Rat.ℚ`:
   - `inv_sum_rat r1 r2 = inv (nat r1) +ℚ inv (nat r2)` (aliased `series_compliance_rat`),
   - `harmonic_eq_rat r1 r2 = inv (inv_sum_rat r1 r2)` (OpenStax Eq. 10.3 directly, aliased `series_stiffness_rat`; neither `r1 * r2` nor `r1 + r2` appears here),
   - `ReciprocalLawRat r1 r2 req`: positive `r1, r2, req` with `inv req ≡ inv (nat r1) +ℚ inv (nat r2)`,
   - `ParallelDefined r1 r2 := 0 < r1 + r2`, `ClearedParallelEq`, `ParallelRatPair` (unfoldable: combines cleared-denominator equation, `ReciprocalLawRat`, strict monotonicity `< min(r1, r2)`, and single-short zero absorption), and `ParallelVoltagePair` (unfoldable: exact rational terminal voltage $V = I \cdot R_P$ with `u32` numerator and positive `u16` denominator).
2. **[`proofs/Lib.antt`](proofs/Lib.antt)** proves all algebraic, physical, and overflow properties with **zero axioms**:
   - **Harmonic-sum equivalence & uniqueness**: `inv_sum_eq_slash`, `harmonic_eq_formula` (`(1/r1 + 1/r2)^(-1) = (r1*r2)/(r1+r2)`), `reciprocal_law_iff_formula`, `reciprocal_law_unique`.
   - **Strict monotonicity**: `harmonic_pos`, `harmonic_lt_left`, `harmonic_lt_right`, `harmonic_lt_min` ($R_{\mathrm{eq}} < \min(R_1, R_2)$ for all positive inputs).
   - **Commutativity & associativity**: `harmonic_comm`, `cleared_ratio_comm`, `harmonic_assoc` (3-branch associativity in `ℚ`), and `harmonic_three_formula` (explicit 3-branch closed form `(r1*r2*r3) // (r1*r2 + r2*r3 + r3*r1)`).
   - **Series vs. parallel separation**: `four_parallel_le_series_sq` ($4 R_1 R_2 \le (R_1 + R_2)^2$), `four_harmonic_le_series_rat` ($4 R_P \le R_S$), and `harmonic_lt_series_rat` ($R_P < R_S$ for all positive inputs).
   - **Integer non-closure**: `witness_nonclosure_1_1` proves `harmonic_eq_rat 1 1 ≡ 1 // 2` AND `(n : ℕ) → ¬ (harmonic_eq_rat 1 1 ≡ nat n)`.
   - **Short-circuit laws & safe overflow bounds**: `single_short_left`, `single_short_right`, `double_short_excluded`, `parallel_num_bound_u16` (`<= 65,025`), `parallel_den_bound_u16` (`<= 510`), and `voltage_num_bound_u32` (`i * r1 * r2 <= 16,581,375 < 2^24 < 2^32`).
   - **Primary benchmarks**: `witness_resistors_3_6` (`3 ∥ 6 = 2 Ω`, `3 A -> 6 V`), `witness_resistors_1_255_pos` (`1 ∥ 255 = 255/256 > 0`), `witness_openstax_example_10_3` (`1 ∥ 2 ∥ 2 = 1/2`), `witness_springs_100_250` (`k_eq = 500/7 N/m`, `c_eq = 7/500 m/N = 14 mm/N`), and `witness_springs_200_500` (`k_eq = 1000/7 N/m`).
3. **[`src/lib.rt`](src/lib.rt)** implements three `#[total]` functions:
   - `parallel_defined(r1: u8, r2: u8) -> bool` (`(result ≡ true) ↔ specs.ParallelDefined r1 r2`)
   - `parallel_exact(r1: u8, r2: u8) -> Option<(u16, u16)>` (`Some` satisfies `ParallelRatPair`, `None` satisfies `¬ ParallelDefined`)
   - `parallel_voltage_exact(current: u8, r1: u8, r2: u8) -> Option<(u32, u16)>` (`Some` satisfies `ParallelVoltagePair`, `None` satisfies `¬ ParallelDefined`).

## Trust base audit (`anthropics/rattle@3237c149`)

- Zero `axiom` declarations in `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, or upstream `antt/lib/` and `rattle/library/core/specs/`.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel alone; it includes (non-exhaustively): AnTT's kernel, elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR semantics, program-logic definitions, theorem statements, and stdlib contracts (`//bazel:checked_logic`); the driver, bootstrapped `rattle` binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256 (plus x86-64/Linux machine-model assumptions for whole-program executables). A library build alone also skips whole-program verdict checks.

## Paired negative controls

Run the `-O`-safe Python exact `Fraction` oracle (no Rattle required):

```sh
python3 -O kernel/parallel/negative_control_parallel.py --python-only
```

With a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout on x86-64 Linux with AVX2:

```sh
python3 kernel/parallel/verify_parallel.py ../rattle
python3 kernel/parallel/negative_control_parallel.py ../rattle --output ../parallel-control-run
```

| Mutant | Mutation in `src/lib.rt` | Exact-oracle mismatches | Expected Rattle obligation |
| --- | --- | --- | --- |
| `truncate_int_div` | `Some((num, den))` → `Some((num / den, 1u16))` | 64,494 positive pairs (509 collapse to `0`, first `(1, 1)`) | `parallel_exact` line 54 `goal returns` (`div_by_zero` passes) |
| `series_sum_confusion` | `Some((num, den))` → `Some((den, 1u16))` | 65,535 defined pairs (first `(0, 1)`; `(3, 6) -> 9 != 2`) | `parallel_exact` line 54 `goal returns` |
| `allow_zero_denominator` | `r1 != 0 \|\| r2 != 0` → `true` | 1 pair: double short `(0, 0)` | `parallel_defined` line 29 `goal returns` |
| `narrow_u16_voltage` | `u32` product → `((current as u16) * prod) as u32` | 15,243,854 positive triples (first `(2, 129, 255)`) | `parallel_voltage_exact` line 75 `goal overflow_mul-num` |

Exit code summary: `0` for `--python-only` oracle & pin check; `2` (`review_required`) when the positive baseline passes and all 4 mutants exit nonzero; `3` (`review_required_subset`) for an explicit `--mutants` subset run; `1` for baseline/setup failure or `unexpected_mutant_success`; `64` (`EX_USAGE`) for CLI errors (never colliding with `2`/`3`).

## AI-assistance disclosure

This parallel-resistor / series-spring kernel subpackage (`kernel/parallel/`), its AnTT specifications and zero-axiom proofs, its negative-control tooling, its unit tests, and its evidence documentation were drafted with AI assistance (Gemini) and verified against OpenStax §10.2 and Hooke (1678) primary references, an exhaustive 65,536-pair `-O`-safe Python exact `Fraction` oracle, and a real clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler build (`evidence/rattle/parallel-classics/`). Independent human review of the recorded `review_required` diagnostics and clean-host reproduction remain essential.
