# Kirchhoff's Circuit Laws & Wheatstone Bridge Rattle/AnTT Kernel (`kernel/kirchhoff/`)

Isolated Rattle/AnTT verified library package (`openscilang_kirchhoff`, `proved = True`, zero axioms) formalizing Gustav Kirchhoff's two circuit laws and Wheatstone bridge balance proof from *Annalen der Physik und Chemie*, Bd. 64 (1845), No. 4, pp. 513–514 and Taf. V, Fig. 4 (Featured Task `#21`, `kirchhoff-source`).

The five pinned DC-circuit files in `kernel/` are untouched (`python3 kernel/audit.py --inputs-only`).

## Historical Source & Sign Conventions

Following the page-verified transcription in `contributions/kirchhoff-source/annalen-p513-two-laws.json` (Zenodo CC0 scan of *Annalen* Bd. 64, pp. 497–514, Taf. V Fig. 4):

- **Fixed branch reference arrows (Taf. V Fig. 4)**:
  - Branch 1: `A -> C` (`w1`, `i1`)
  - Branch 2: `B -> C` (`w2`, `i2`)
  - Branch 3: `A -> D` (`w3`, `i3`)
  - Branch 4: `B -> D` (`w4`, `i4`)
  - Branch 5: `C -> D` (`w5`, `i5`, galvanometer convention)
  - Battery branch: `B -> A` (`rb`, `emf`, `ib`)
- **First Law (KCL, p. 513)**: `I_1 + I_2 + ... + I_μ = 0` at every contact node (currents positive toward the node):
  - Node C: `i1 + i2 - i5 = 0`
  - Node D: `i3 + i4 + i5 = 0`
  - Node A: `ib - i1 - i3 = 0`
  - Node B: `ib + i2 + i4 = 0` (proved redundant from Nodes C, D, A via Kirchhoff's rank-`(n - 1)` identity `node_b_from_other_three_kcl`).
- **Second Law (KVL, pp. 513–514)**: `Σ I_k ω_k = Σ K_k` around every closed loop (currents positive along loop traversal):
  - Inner Loop 1 (`A -> C -> D -> A`): `i1 * w1 + i5 * w5 - i3 * w3 = 0`
  - Inner Loop 2 (`B -> C -> D -> B`): `i2 * w2 + i5 * w5 - i4 * w4 = 0` (traverses branch 5 in the same `C -> D` direction, ruling out the historical `-i5 * w5` sign-reversal bug that passes silently at balance `i5 = 0` and yields a `-30/3203 V` false residual at `w2 = 21`)
  - Outer Loop (`A -> C -> B -> D -> A`): `(i1 * w1 - i2 * w2) - (i3 * w3 - i4 * w4) = 0` (proved equal to Loop 1 − Loop 2)
  - Battery Loop (`A -> C -> B -> A`): `i1 * w1 - i2 * w2 + ib * rb - emf = 0`
- **Wheatstone Bridge Balance (p. 514)**: when `i5 = 0` and excitation `i1 != 0`, KCL + KVL force `w1 / w2 = w3 / w4` (equivalently `(AC):(AD) = (BC):(BD)`).

## Anti-Cheating Specification & Zero-Axiom Proofs

- **`specs/Lib.antt`**:
  - `BridgeBalancedRat` (`unfoldable`, anti-cheating): states `ValidBridgeResistors w1 w2 w3 w4 × ((w1 // w2) ≡ (w3 // w4))` directly in `native.Rat` without writing `w1 * w4 ≡ w2 * w3`.
  - `BridgeTransposeRat` (`unfoldable`): states `((w1 // w3) ≡ (w2 // w4))` directly in `native.Rat`.
  - `BridgeKclHolds` includes all 4 bridge nodes (including Node B); `BridgeKvlHolds` enforces both inner loops with `+i5 * w5`.
- **`proofs/Lib.antt`** (zero axioms):
  - Ring-and-order isomorphism `to_ni : RattleIntegers.Integer.ℤ -> native.Int.ℤ` and integral-domain zero-product lemma `ni_mul_eq_zero`.
  - Kirchhoff's rank-`(n - 1)` KCL redundancy (`node_b_from_other_three_kcl`, `bridge_kcl_iff_three_nodes`) and single-loop Ohm reduction (`single_loop_ohm_reduction`).
  - Inner-to-outer loop cancellation (`outer_loop_from_inner_loops`), telescoping node-potential KVL proofs (`potential_gives_kvl_loop1`, `potential_gives_kvl_loop2`, `potential_gives_battery_loop`, directly formalizing Kirchhoff p. 514's `m_i - n_i l'_i + K_i = m_{i+1}` chain), and the exact `-2 * i5 * w5` discrepancy of the buggy Loop-2 sign (`wrong_loop2_sign_gap`).
  - Anti-cheating rational equivalence (`bridge_balanced_iff_nat`, `bridge_transpose_iff_nat`, `bridge_balanced_iff_transpose`), left-right symmetry (`bridge_swap_sides`), zero-resistor vacuity elimination (`zero_w1..w4_excluded`), and **direct formal derivation of Kirchhoff's p. 514 law (`kirchhoff_p514_derivation`)** from KCL + KVL + `i5 = 0` + `i1 != 0` → `BridgeBalancedRat w1 w2 w3 w4`.
  - Historical witnesses matching `annalen-p513-two-laws.json`: balanced `w = (10, 20, 15, 30, 5)` (denom 95), unbalanced `w2 = 21` (denom 3203), buggy Loop-2 `-30/3203 V` residual, direction-flip `12/95 A` trap, single-loop Ohm `10/(2+3) = 2`, zero-resistor rejection `(0, 20, 0, 30)`, and signed `i32` 3-term KVL overflow witness `3,000,000,000 > i32::MAX`.
- **`src/lib.rt`** (7 `#[total]` functions):
  - `kcl_node3_residual(i1, i2, i3) -> i32`
  - `bridge_kcl_balanced(ib, i1, i2, i3, i4, i5) -> bool` (checks only the 3 independent nodes C, D, A in runtime code while proving all 4 nodes via `bridge_kcl_iff_three_nodes`)
  - `kvl_bridge_loop1_residual(i1, i3, i5, w1, w3, w5) -> i64`
  - `kvl_bridge_loop2_residual(i2, i4, i5, w2, w4, w5) -> i64`
  - `bridge_kvl_satisfied(i1, i2, i3, i4, i5, w1, w2, w3, w4, w5) -> bool`
  - `kvl_battery_loop_residual(i1, i2, ib, w1, w2, rb, emf) -> i64`
  - `wheatstone_balanced(w1, w2, w3, w4) -> bool` (anchored simultaneously to `BridgeBalancedRat` and `BridgeBalancedNat`)

## Reproducing Locally

1. **Pure-Python exact `Fraction` oracle (works on any OS, no Rattle required)**:
   ```bash
   python3 -I kernel/kirchhoff/negative_control_kirchhoff.py --python-only
   python3 -O -I kernel/kirchhoff/negative_control_kirchhoff.py --python-only
   python3 -m unittest tests/test_kirchhoff_kernel.py -v
   ```
2. **Real Rattle build & 5-mutant negative control (x86-64 Linux with bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`)**:
   ```bash
   python3 kernel/kirchhoff/verify_kirchhoff.py /path/to/rattle
   python3 kernel/kirchhoff/negative_control_kirchhoff.py /path/to/rattle --output /tmp/kirchhoff-control
   ```
3. **Published evidence verification**:
   ```bash
   (cd evidence/rattle/kirchhoff-classics && sha256sum -c SHA256SUMS)
   ```

## Scope & Trust Model

Per upstream `rattle/docs/THREAT_MODEL.md`, this library build verifies steady-state integer-scaled KCL/KVL and rational Wheatstone bridge algebra under Rattle/AnTT's trusted computing base (AnTT kernel/elaborator/cache/native-nat contract, Rattle frontend, MIR/stdlib contracts, bootstrapped compiler binary + AnTT/musl libraries, and Bazel rules/caches/SHA-256). Non-steady displacement currents (`C * dV/dt`), distributed Faraday induction (`-dPhi/dt`), physical temperature/contact drift, and whole-program executable verdicts remain outside the library contract.
