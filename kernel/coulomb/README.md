# Coulomb Inverse-Square Torsion-Balance Rattle/AnTT Kernel (Featured #25)

Isolated Rattle/AnTT formalization of Coulomb's electrostatic inverse-square law
($\tau_2 = \tau_1 (d_1 / d_2)^2$, cleared-denominator $\tau_1 d_1^2 = \tau_2 d_2^2$)
for Featured Task `#25` (`coulomb-source`). The five pinned DC-circuit files in
`kernel/` are untouched.

## Primary historical source basis

- **Primary source**: C.-A. Coulomb, *Premier Mémoire sur l'Électricité et le
  Magnétisme*, *Mémoires de l'Académie royale des sciences*, 1785 (1789 Paris
  Bachelier offprint, pp. 573–574, Smithsonian/archive.org `mmoiressurllectr00coul`
  scans `n12`–`n13`), building directly on the primary reading audit in
  [`contributions/coulomb-source/three-trials-exponent.json`](../../contributions/coulomb-source/three-trials-exponent.json).
- **Three torsion-balance readings** (total torsion $\tau = \text{micrometer} + d$):
  - **Trial 1**: micrometer `0°`, separation $d_1 = 36°$, total torsion $\tau_1 = 36°$
    (exact half-degree integers `(tau=72, d=72)`).
  - **Trial 2**: micrometer `126°`, separation $d_2 = 18°$, total torsion $\tau_2 = 144°$
    (half-degrees `(288, 36)`): exact inverse-square match
    $36 \cdot 36^2 = 144 \cdot 18^2 = 46{,}656$ (`373,248` in half-degrees).
  - **Trial 3**: micrometer `567°`, separation $d_3 = 8.5°$, total torsion
    $\tau_3 = 575.5°$ (half-degrees `(1151, 17)`; printed `576° = 4 × 144°` on
    p. 574): exact product $1151 \cdot 17^2 = 332{,}639$ vs `373,248`
    ($575.5 \cdot 8.5^2 = 41{,}579.875$ vs `46,656`, ratio `332639/373248 = 0.8912`,
    **10.88% low** relative to $\tau_{3,\text{pred}} = 186{,}624/289 \approx 645.7578°$;
    rounded `576°` at `8.5°` is **10.80% low**), while ideal half-distance `9°`
    at `576°` `(1152, 18)` matches `373,248` exactly.

## Anti-cheating specifications and zero-axiom proofs

All specifications live in [`specs/Lib.antt`](specs/Lib.antt) and all proofs
live in [`proofs/Lib.antt`](proofs/Lib.antt) (`proved = True`, zero axioms,
zero `--define=checked=take`):

1. **Anti-cheating rational specifications in `native.Rat` (`ℚ`)**:
   - `inv_sq_scale d1 d2 = (d1 // d2) *ℚ (d1 // d2)` and
     `coulomb_pred_tau tau1 d1 d2 = nat tau1 *ℚ inv_sq_scale d1 d2` compute
     $\tau_{2,\text{pred}} = \tau_1 (d_1 / d_2)^2 \in \mathbb{Q}$ directly.
   - `CoulombExactRat tau1 d1 tau2 d2` requires strict positivity
     `ValidCoulombPair` ($0 < \tau_1, d_1, \tau_2, d_2$) and
     `nat tau2 ≡ coulomb_pred_tau tau1 d1 d2` directly in `native.Rat` without
     pre-writing the cleared-denominator product $\tau_1 d_1^2 = \tau_2 d_2^2$.
   - `CoulombWithinTolRat tau1 d1 tau2 d2` states the two-sided rational relative
     tolerance
     `abs (nat tau2 -ℚ coulomb_pred_tau tau1 d1 d2) ≤ℚ coulomb_pred_tau tau1 d1 d2 /ℚ nat 20`
     ($1/20 = 5.0\%$) directly in `native.Rat` without writing `19` or `21`.
2. **Proved theorems (`proofs/Lib.antt`, zero axioms)**:
   - Exact equivalence `coulomb_exact_iff_nat` / `coulomb_exact_iff_fields`:
     `CoulombExactRat` $\leftrightarrow$ strict positivity $\times$
     $(\tau_1 d_1^2 = \tau_2 d_2^2)$.
   - Two-sided `abs` equivalence `coulomb_within_tol_iff_nat` /
     `coulomb_tol_rat_iff_fields`: `CoulombWithinTolRat` $\leftrightarrow$
     `CoulombWithinTolNat`
     ($19 (\tau_1 d_1^2) \le 20 (\tau_2 d_2^2) \le 21 (\tau_1 d_1^2)$),
     plus `coulomb_exact_implies_within_tol`.
   - Algebraic structure & strict inverse-square monotonicity: symmetry
     (`coulomb_exact_sym`), 3-trial transitivity (`coulomb_exact_trans`),
     zero-distance & zero-torsion vacuity elimination (`zero_distance_excluded`,
     `zero_torsion_excluded`), and strict inverse-square monotonicity
     `coulomb_mono_strict` ($d_2 < d_1 \leftrightarrow \tau_1 < \tau_2$),
     `coulomb_mono_le`, `coulomb_equal_d_iff_tau`, and `coulomb_closer_iff`.
   - Exact `u32` and `u64` bounds: `coulomb_prod_u32_bound` proves
     $\tau \le 4000, d \le 1000 \Rightarrow \tau d^2 \le 4{,}000{,}000{,}000 < 2^{32} - 1$
     (paired with formal overflow witness `witness_u32_overflow_outside_box` at
     `(5000, 1000)` $\to 5{,}000{,}000{,}000 > 2^{32} - 1$);
     `coulomb_prod_u64_bound` and `coulomb_scaled_u64_bound` prove full `u16 x u16`
     overflow safety ($21 \cdot 65535^3 = 5{,}910{,}703{,}932{,}112{,}875 < 2^{64} - 1$).
   - Primary Coulomb (1785) witnesses: exact Trials 1–2 (`36, 36, 144, 18` and
     half-deg `72, 72, 288, 36`), ideal `9°` / `576°` (`288, 36, 1152, 18`),
     formal 5%-tolerance rejection of raw Trial 3 (`72, 72, 1151, 17`, `10.88%`
     low) and rounded Trial 3 (`288, 36, 1152, 17`, `10.80%` low), and
     zero-distance rejection (`36, 0, 144, 0`).
3. **Total Rattle implementation (`src/lib.rt`, six `#[total]` functions)**:
   - `coulomb_product_u64(tau: u16, d: u16) -> u64`
   - `coulomb_product_u32(tau: u16, d: u16) -> u32`
   - `coulomb_exact_match(tau1: u16, d1: u16, tau2: u16, d2: u16) -> bool`
   - `coulomb_within_tolerance(tau1: u16, d1: u16, tau2: u16, d2: u16) -> bool`
   - `coulomb_closer_higher_torsion(tau1: u16, d1: u16, tau2: u16, d2: u16) -> bool`
   - `coulomb_checked_product_u32(tau: u16, d: u16) -> Option<u32>`

## Running offline and on a bootstrapped Rattle checkout

- **Offline `-O`-safe exact Fraction oracle & pin check**:
  ```bash
  python3 -O kernel/coulomb/negative_control_coulomb.py --python-only
  ```
- **Real Rattle library build** (requires x86-64 Linux with AVX2 and
  `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` bootstrapped per
  [`kernel/README.md`](../README.md)):
  ```bash
  python3 kernel/coulomb/verify_coulomb.py /path/to/rattle
  ```
- **Paired 5-mutant semantic negative control** (exits `2` with
  `status = "review_required"` on the full 5-mutant suite, `3` for `--mutants`
  subsets, and `64` on CLI usage errors):
  ```bash
  python3 kernel/coulomb/negative_control_coulomb.py /path/to/rattle --output /tmp/coulomb-control
  ```

## Published evidence and trust boundaries

Sanitized real-compiler build receipts, logs, mutant diffs, and `SHA256SUMS`
are published in [`evidence/rattle/coulomb-classics/`](../../evidence/rattle/coulomb-classics/README.md).

- **Physical scope**: constant charge with negligible leakage, point-charge
  limit (without finite-ball induction), arc-to-chord validity below ~25–30°
  (or pre-corrected chord/cosine-lever inputs), known zero-point offset, and
  linear torsion-wire elasticity are caller assumptions outside the integer
  contract.
- **Trusted computing base**: per upstream
  [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md),
  the TCB is non-exhaustively wider than the AnTT kernel (including AnTT's
  elaborator, cache, and native `nat` evaluator contract; Rattle's unverified
  front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped
  compiler binary, and linked AnTT/musl libraries; and Bazel rules, caches,
  and SHA-256). A library build does not perform whole-program executable
  verdict checking or hardware execution.
