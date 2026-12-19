# Newton's Law of Cooling & Radiative Deviation Rattle/AnTT Kernel (`kernel/cooling/`)

Isolated Rattle/AnTT verified library package (`openscilang_cooling`, `proved = True`, zero axioms) formalizing Newton's 1701 geometric-progression law of cooling (*Scala graduum caloris*, *Philosophical Transactions* Vol. 22, pp. 824–829, DOI `10.1098/rstl.1700.0082`), its strict AM-GM separation from linear decay, ambient-temperature shift invariance, and high-temperature Stefan–Boltzmann radiative super-linear deviation (Featured Task `#27`, `cooling-attack`).

The five pinned DC-circuit files in `kernel/` are untouched (`python3 kernel/audit.py --inputs-only`).

## Physical Regimes & Historical Source

Building on the primary-source audit in `contributions/cooling-attack/three-sample-radiation.json`, three equal-interval strictly positive temperature excesses `d0 > d1 > d2 > 0` (`ΔT = T - Ta`) partition cleanly into three mutually exclusive regimes:

1. **Geometric decay (`GeometricDecayRat`, Newton 1701)**: `(d1 // d0) ≡ (d2 // d1)` (`d1^2 = d0 * d2`), corresponding to a constant effective cooling coefficient. Minimal witness: `(4, 2, 1)`.
2. **Radiative / super-linear cooling (`RadiativeSuperLinearRat`)**: `(d1 // d0) <ℚ (d2 // d1)` (`d1^2 < d0 * d2`). Because `h_rad(T) = εσ(T^2 + Ta^2)(T + Ta)` is strictly larger at higher temperature, the hotter first interval loses a **larger fraction** of its excess than the cooler second interval, making the early retention ratio `d1 / d0` strictly **smaller** than `d2 / d1`. Consequently, Newton's backward geometric extrapolation `d0_geom = d1^2 / d2` strictly **underestimates** the true hot excess `d0` — matching the ODE sample `(990, 472, 324)` K from `three-sample-radiation.json` (`1000 °C` iron slab, `h = 10 W/m^2K`, `t = 0, 200, 400 s`, `q01 = 236/495 ≈ 0.477 < 81/118 ≈ 0.686 = q12`, `d0_geom = 55696/81 ≈ 687.6 < 990 K`) and the `631 °C → 390–550 °C` antimony underestimation.
3. **Sub-geometric decay (`SubGeometricRat`)**: `(d2 // d1) <ℚ (d1 // d0)` (`d0 * d2 < d1^2`). By strict AM-GM (`4 * d0 * d2 < (d0 + d2)^2 = 4 * d1^2` since `(d0 - d2)^2 > 0`), **every strictly decreasing positive linear cooling triple** (`d0 + d2 = 2 * d1`, e.g., `(5, 3, 1)`) lies strictly in `SubGeometricRat` and is formally disjoint from BOTH `GeometricDecayRat` and `RadiativeSuperLinearRat`. The minimal linear counterexample `(4, 2, 0)` reaches `d2 = 0`, violating `StrictDecreasingPos` as well.

## Anti-Cheating Specification & Zero-Axiom Proofs

- **`specs/Lib.antt`**:
  - `GeometricDecayRat`, `RadiativeSuperLinearRat`, and `SubGeometricRat` are marked `unfoldable` and defined directly over `native.Rat` ratio comparisons (`d1 // d0` vs `d2 // d1`), without writing cleared-denominator products `d1 * d1` or `d0 * d2` in their bodies.
  - `GeometricAboveAmbientRat` checks `ta < t2 < t1 < t0` and applies `GeometricDecayRat` to the ambient-subtracted excesses `(t0 - ta, t1 - ta, t2 - ta)`.
  - `rad_factor t_k ta_k = (t_k^2 + ta_k^2) * (t_k + ta_k)` and `rad_small_excess_factor ta_k = 4 * ta_k^3`.
- **`proofs/Lib.antt`** (zero axioms):
  - Exact rational-to-natural equivalences (`geometric_decay_iff_nat`, `radiative_superlinear_iff_nat`, `sub_geometric_iff_nat`).
  - Three-way completeness & pairwise disjointness (`cooling_trichotomy`, `radiative_disjoint_geometric`, `geometric_disjoint_sub`, `radiative_disjoint_sub`).
  - Strict AM-GM separation (`strict_am_gm_nat`, `linear_implies_sub_geometric`, `linear_and_geometric_disjoint`, `linear_and_radiative_disjoint`) and zero-excess exclusion (`zero_d2_not_geometric`, `zero_d2_not_sub_geometric`, `zero_d2_not_radiative`).
  - Ambient-shift invariance (`ambient_shift_invariant`: adding any offset `s` to `t0, t1, t2, ta` preserves `GeometricAboveAmbientRat`, formalizing Celsius ↔ Kelvin invariance from Error B).
  - Stefan–Boltzmann radiative coefficient strict monotonicity (`rad_factor_strict_mono`, `rad_factor_exceeds_small_excess`) and `> 29x` 1000 °C magnification (`witness_rad_factor_29x_at_1000c`).
  - Primary witnesses: `(4, 2, 1)`, `(4, 2, 0)`, `(5, 3, 1)`, `(100, 60, 40)` at `Ta = 20`, `(990, 472, 324)` radiative iron slab, and `u16` overflow `(300, 300)`.
- **`src/lib.rt`** (7 `#[total]` functions):
  - `cooling_product_u32`, `is_geometric_cooling`, `is_linear_cooling`, `is_radiative_superlinear_cooling`, `is_sub_geometric_cooling`, `is_geometric_above_ambient`, `radiative_coeff_factor`.

## Reproducing Locally

1. **Pure-Python exact `Fraction` oracle (works on any OS, no Rattle required)**:
   ```bash
   python3 -I kernel/cooling/negative_control_cooling.py --python-only
   python3 -O -I kernel/cooling/negative_control_cooling.py --python-only
   python3 -m unittest tests/test_cooling_kernel.py -v
   ```
2. **Real Rattle build & 6-mutant negative control (x86-64 Linux with bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`)**:
   ```bash
   python3 kernel/cooling/verify_cooling.py /path/to/rattle
   python3 kernel/cooling/negative_control_cooling.py /path/to/rattle --output /tmp/cooling-control
   ```
3. **Published evidence verification**:
   ```bash
   (cd evidence/rattle/cooling-classics && sha256sum -c SHA256SUMS)
   ```

## Scope & Trust Model

Per upstream `rattle/docs/THREAT_MODEL.md`, the trusted computing base is non-exhaustively wider than the AnTT kernel (AnTT elaborator/cache/native-nat evaluator, Rattle frontend, MIR/stdlib contracts, bootstrapped compiler binary + AnTT/musl libraries, and Bazel rules/caches/SHA-256). A library build does not emit a whole-program executable verdict or model physical instrumentation drift, emissivity variation, natural convection `ΔT^(5/4)`, or explicit-Euler step-size stability.
