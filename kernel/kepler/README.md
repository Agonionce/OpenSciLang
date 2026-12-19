# Kepler Harmonic Third-Law Rattle/AnTT Kernel (Featured #26)

Isolated Rattle/AnTT formalization of Kepler's harmonic third law
($T_1^2 / a_1^3 = T_2^2 / a_2^3$) for Featured Task `#26` (`kepler-model`).
The five pinned DC-circuit files in `kernel/` are untouched.

## Primary historical and modern source basis

- **Primary source**: Johannes Kepler, *Harmonices Mundi Libri V* (Linz, 1619),
  Lib. V, Cap. III (*Summa doctrinae astronomicae*), Item VIII (pp. 189–190,
  Smithsonian/archive.org scans `n280`–`n281`: *"proportio quae est inter
  binorum quorumcunque Planetarum tempora periodica, sit praecise sesquialtera
  proportionis mediarum distantiarum, id est Orbium ipsorum"*) and Item XI
  (exact integer witness $T_1 = 27, T_2 = 8, a_1 = 9, a_2 = 4 \Rightarrow
  27^2 \cdot 4^3 = 8^2 \cdot 9^3 = 46{,}656$), building directly on the primary
  audit in [`contributions/kepler-model/same-center-boundary.json`](../../contributions/kepler-model/same-center-boundary.json).
- **Modern multi-system benchmarks & overflow witness**: JPL Approximate
  Positions of the Planets (Table 1) and NSSDC Fact Sheets (inner terrestrial
  planets, outer giant planets, Galilean moons of Jupiter, Earth–Moon
  cross-central-body counterexample, and the 75-bit Uranus–Neptune `u64`
  wraparound witness documented in `same-center-boundary.json`).

## Anti-cheating specifications and zero-axiom proofs

All specifications live in [`specs/Lib.antt`](specs/Lib.antt) and all proofs
live in [`proofs/Lib.antt`](proofs/Lib.antt) (`proved = True`, zero axioms,
zero `--define=checked=take`):

1. **Anti-cheating rational specifications in `native.Rat` (`ℚ`)**:
   - `kepler_ratio t a = (t * t) // (a * a * a)` represents $K = T^2 / a^3 \in \mathbb{Q}$.
   - `KeplerExactRat t1 a1 t2 a2` requires strict positivity
     `ValidKeplerPair t1 a1 t2 a2` ($0 < t_1, a_1, t_2, a_2$) and
     `kepler_ratio t1 a1 ≡ kepler_ratio t2 a2` directly in `native.Rat` without
     pre-writing the cross-multiplied equation $T_1^2 a_2^3 = T_2^2 a_1^3$.
   - `KeplerWithinTolRat t1 a1 t2 a2` states the two-sided rational relative
     tolerance
     `abs (kepler_ratio t2 a2 -ℚ kepler_ratio t1 a1) ≤ℚ kepler_ratio t1 a1 /ℚ nat 200`
     ($1/200 = 0.50\%$) directly in `native.Rat` without writing the
     cleared-denominator constants `199` or `201`.
2. **Proved theorems (`proofs/Lib.antt`, zero axioms)**:
   - Exact equivalence `kepler_exact_iff_nat` / `kepler_exact_iff_fields`:
     `KeplerExactRat` $\leftrightarrow$ strict positivity $\times$
     $(T_1^2 a_2^3 = T_2^2 a_1^3)$.
   - Two-sided `abs` equivalence `kepler_within_tol_iff_nat` /
     `kepler_tol_rat_iff_fields`: `KeplerWithinTolRat` $\leftrightarrow$
     `KeplerWithinTolNat`
     ($199 \cdot (T_1^2 a_2^3) \le 200 \cdot (T_2^2 a_1^3) \le 201 \cdot (T_1^2 a_2^3)$),
     plus `kepler_exact_implies_within_tol`.
   - Algebraic structure & strict monotonicity: symmetry (`kepler_exact_sym`),
     3-planet transitivity (`kepler_exact_trans`), zero-input vacuity
     elimination (`zero_pair_excluded`, `zero_semi_major_excluded`), and
     strict monotonicity `kepler_mono_strict` ($a_1 < a_2 \leftrightarrow T_1 < T_2$),
     `kepler_mono_le`, and `kepler_equal_a_iff_t`.
   - Exact safe `u64` box (`T_MAX = 3300`, `A_MAX = 1900`, `TOL_DEN = 200`):
     `kepler_cross_bound_u64` proves $T^2 a^3 \le 74{,}694{,}510{,}000{,}000{,}000 < 2^{57} < 2^{64}$
     and `kepler_scaled_bound_u64` proves
     $201 \cdot T^2 a^3 \le 15{,}013{,}596{,}510{,}000{,}000{,}000 < 2^{64} - 1$,
     paired with formal `u64` overflow witnesses
     `witness_u64_wrap_uranus_neptune` (75-bit Uranus–Neptune
     $60190^2 \cdot 19189^3 = 25{,}597{,}981{,}167{,}156{,}455{,}710{,}900 > 2^{64}-1$)
     and `witness_u64_scaled_wrap_outside_box`
     ($201 \cdot 3700^2 \cdot 1900^3 = 18{,}873{,}841{,}710{,}000{,}000{,}000 > 2^{64}-1$).
   - Concrete witnesses: Kepler 1619 Item XI (`27, 9, 8, 4`), terrestrial
     Earth–Mars (`1461, 1000, 2748, 1524`), outer giant Jupiter–Neptune
     (`237, 260, 3296, 1503`), Galilean moons Io–Callisto (`177, 422, 1669, 1883`),
     cross-body Moon rejection (`1461, 1000, 109, 3`), and zero-input vacuity
     rejection (`0, 0, 1461, 1000`).
3. **Total Rattle implementation (`src/lib.rt`, four `#[total]` functions)**:
   - `kepler_cross_term(t: u32, a: u16) -> u64`
   - `kepler_exact_match(t1: u32, a1: u16, t2: u32, a2: u16) -> bool`
   - `kepler_within_tolerance(t1: u32, a1: u16, t2: u32, a2: u16) -> bool`
   - `kepler_checked_cross_u64(t1: u32, a1: u16, t2: u32, a2: u16) -> Option<(u64, u64)>`
     (total runtime-checked entry point with no caller `requires`, returning
     `None` for zero inputs or inputs outside `T <= 3300, a <= 1900` such as
     75-bit Uranus–Neptune).

## Running offline and on a bootstrapped Rattle checkout

- **Offline `-O`-safe exact Fraction oracle & pin check**:
  ```bash
  python3 -O kernel/kepler/negative_control_kepler.py --python-only
  ```
- **Real Rattle library build** (requires x86-64 Linux with AVX2 and
  `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` bootstrapped per
  [`kernel/README.md`](../README.md)):
  ```bash
  python3 kernel/kepler/verify_kepler.py /path/to/rattle
  ```
- **Paired 5-mutant semantic negative control** (exits `2` with
  `status = "review_required"` on the full 5-mutant suite, `3` for `--mutants`
  subsets, and `64` on CLI usage errors):
  ```bash
  python3 kernel/kepler/negative_control_kepler.py /path/to/rattle --output /tmp/kepler-control
  ```

## Published evidence and trust boundaries

Sanitized real-compiler build receipts, logs, mutant diffs, and `SHA256SUMS`
are published in [`evidence/rattle/kepler-classics/`](../../evidence/rattle/kepler-classics/README.md).

- **Physical scope**: two bound elliptical orbits around the **same** central
  body with negligible orbiting mass ($m \ll M$), negligible multi-body
  perturbations, and caller-matched positive integer units for $T$ and $a$ are
  caller assumptions outside the integer contract.
- **Trusted computing base**: per upstream
  [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md),
  the TCB is non-exhaustively wider than the AnTT kernel (including AnTT's
  elaborator, cache, and native `nat` evaluator contract; Rattle's unverified
  front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped
  compiler binary, and linked AnTT/musl libraries; and Bazel rules, caches,
  and SHA-256). A library build does not perform whole-program executable
  verdict checking or hardware execution.
