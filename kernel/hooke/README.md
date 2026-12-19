# Hooke's Law of Elasticity & Elastic Yield Limit Rattle/AnTT Kernel (`kernel/hooke/`)

Isolated Rattle/AnTT verified library package (`openscilang_hooke`, `proved = True`, zero axioms) formalizing Robert Hooke's 1678 law of spring (*Lectures de Potentia Restitutiva, or of Spring*, London, 1678, pp. [1]–[4]: *"Ut tensio, sic vis; That is, The Power of any Spring is in the same proportion with the Tension thereof"*), augmented with the modern proportional / elastic yield boundary (OpenStax University Physics Vol. 1 §12.4), superposition, quadratic elastic potential energy `U = (1/2) k x^2`, and zero-baseline tare subtraction (Featured Task `#18`, `hooke-source`).

The five pinned DC-circuit files in `kernel/` are untouched (`python3 kernel/audit.py --inputs-only`).

## Historical Source & Scope

Building on `contributions/hooke-source/ut-tensio-sic-vis.json`:

- **Primary Hooke (1678) examples**:
  - Helical spring weights `1..8` producing extensions `1..8` spaces (pp. [1], [3]–[4]).
  - Watch-spring wheel: `1, 2, ..., 5` drachms moving `10, 20, ..., 50` degrees (pp. [2]–[3]).
- **Failure Mode A (zero-baseline / scale-pan tare subtraction)**: Hooke p. [1] specifies measuring beyond unloaded self-weight length, while p. [3] fastens a scale pan first. Measuring raw total lengths (`110 mm`, `120 mm` with `L0 = 100 mm`) distorts the ratio to `120/110 ≈ 1.0909 ≠ 2`, and omitting pan tare (`15 mm`, `25 mm`) distorts it to `1.667 ≠ 2`. Subtracting `l0` first recovers exact ratio `2` and is invariant under any baseline offset `+ s`.
- **Failure Mode B (elastic proportional limit `x_yield`)**: Hooke pp. [1]–[4] do not state an upper limit. Following OpenStax §12.4 and `ut-tensio-sic-vis.json`'s 20-ft steel-wire example (`x_yield = 7.62 mm` → scaled `762`), elastic 4 kg extension `608 <= 762` is accepted, while 1.5x-yield extrapolation `1143 > 762` is formally rejected rather than linearly extrapolated.

## Anti-Cheating Specification & Zero-Axiom Proofs

- **`specs/Lib.antt`**:
  - `HookeProportionalRat` (`unfoldable`, anti-cheating): states `ValidElasticPair x1 x2 x_yield × (0 < f1) × (0 < f2) × ((f1 // x1) ≡ (f2 // x2))` directly in `native.Rat`, without writing `f1 * x2 ≡ f2 * x1`.
  - `ElasticEnergyRat` (`unfoldable`, anti-cheating): states `nat u ≡ (1 // 2) *ℚ nat (k * (x * x))` directly in `native.Rat`, without writing `2 * u ≡ k * (x * x)`.
  - `HookeAboveZeroBaselineRat` (`unfoldable`): enforces `l0 < l1`, `l0 < l2` and applies `HookeProportionalRat` to `(l1 - l0, l2 - l0)`.
- **`proofs/Lib.antt`** (zero axioms):
  - Exact rational-to-natural equivalences (`hooke_proportional_iff_nat`, `elastic_energy_iff_nat`).
  - Past-yield rejection (`past_yield_x1_rejected`, `past_yield_x2_rejected`, `past_yield_energy_rejected`) and zero-extension / zero-force rejection (`zero_x1/x2/f1/f2_rejected`).
  - Superposition (`hooke_superposition_eq`, `hooke_superposition_proportional`), symmetry (`hooke_symmetry`), 3-load transitivity (`hooke_transitivity`), strict monotonicity (`hooke_strict_mono`: `x1 < x2 ↔ f1 < f2`), uniqueness (`hooke_unique_force`: `x1 ≡ x2 ↔ f1 ≡ f2`), quadratic energy scaling (`energy_quadruples_on_double_ext`: `U(2x) = 4 * U(x)`), and baseline-shift invariance (`hooke_baseline_shift_invariant`).
  - Exact overflow bounds (`u16_mul_u32_bound`, `hooke_two_energy_u64_bound`, `energy_u_upper_bound`, `hooke_superposition_u32_bound`) plus all primary historical and boundary witnesses.
- **`src/lib.rt`** (7 `#[total]` functions):
  - `hooke_force_u32`, `hooke_two_energy_u64`, `hooke_proportional`, `hooke_elastic_energy_matches`, `hooke_checked_force`, `hooke_superposition_force`, `hooke_above_baseline`.

## Reproducing Locally

1. **Pure-Python exact `Fraction` oracle (works on any OS, no Rattle required)**:
   ```bash
   python3 -I kernel/hooke/negative_control_hooke.py --python-only
   python3 -O -I kernel/hooke/negative_control_hooke.py --python-only
   python3 -m unittest tests/test_hooke_kernel.py -v
   ```
2. **Real Rattle build & 6-mutant negative control (x86-64 Linux with bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`)**:
   ```bash
   python3 kernel/hooke/verify_hooke.py /path/to/rattle
   python3 kernel/hooke/negative_control_hooke.py /path/to/rattle --output /tmp/hooke-control
   ```
3. **Published evidence verification**:
   ```bash
   (cd evidence/rattle/hooke-classics && sha256sum -c SHA256SUMS)
   ```

## Scope & Trust Model

Per upstream `rattle/docs/THREAT_MODEL.md`, the trusted computing base is non-exhaustively wider than the AnTT kernel (AnTT elaborator/cache/native-nat evaluator, Rattle frontend, MIR/stdlib contracts, bootstrapped compiler binary + AnTT/musl libraries, and Bazel rules/caches/SHA-256). Nonlinear elastic behavior above the proportionality limit, plasticity/permanent set, material-specific yield limits, and whole-program executable verdicts remain outside the integer library contract.
