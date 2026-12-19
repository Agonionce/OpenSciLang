# Rattle kernel · Snell-Descartes Half-Chord Refraction (Featured Task #24)

**Status: Rattle/AnTT library build (`openscilang_snell`, `proved = True`, zero axioms) PASSED on pinned `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, and all 5 paired semantic negative-control mutants exited 1 in `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).** Full receipts, control report, mutated sources, and sanitized diagnostics are recorded in [`evidence/rattle/snell-classics/`](../../evidence/rattle/snell-classics/README.md) (compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, matching upstream's `20261219T083506Z` clean source bootstrap). An independent `-O`-safe Python exact `fractions.Fraction` oracle (`python3 -O kernel/snell/negative_control_snell.py --python-only`) also checks all 65,536 `u8 × u8` optical moments, all 83,521 quadruples in `[0..16]^4`, Descartes's `R = 100` benchmark suites, and both critical-angle floating-point witnesses.

This isolated subpackage formalizes Featured Task #24 (`snell-model`) without modifying the five pinned DC-circuit files in [`kernel/`](../).

## Primary historical source & modeling scope

- **Primary source**: R. Descartes, *La Dioptrique*, Discours second (1637; verified verbatim against *Œuvres de Descartes*, éd. Cousin, t. V, Paris, Levrault, 1824, Wikisource `Page:Œuvres_de_Descartes,_éd._Cousin,_tome_V.djvu/27`–`32`, printed pp. 23–28; zero occurrences of `sinus` across those six pages):
  - **p. 25 (`djvu/29`)**: inclination is measured by perpendicular half-chords $AH, IG$ on a common circle centered at the point of incidence $B$, not by angle ratios (*"celle qui est entre les lignes AH et IG, ou semblables, demeure la même en toutes les réfractions qui sont causées par les mêmes corps"*).
  - **p. 23 (`djvu/27`) & p. 25 (`djvu/29`)**: normal incidence ($h_1 = 0$) passes undeflected ($h_2 = 0$); when the refracted vertical line $FE$ fails to intersect the circle $AD$, no refracted trajectory exists (p. 23 proves this for a ball *balle* rebounding from water or cloth; applying the same circle-intersection bound to optical total internal reflection is a modern corollary of p. 25's statement *"l’action de la lumière suit en ceci les mêmes lois que le mouvement de cette balle"*).
  - **p. 28 (`djvu/32`)**: optical reversibility (*"celui qui reviendra de I vers B doit aussi se détourner de B vers A"*).
- **Discrete exact representation (`u8^4`)**:
  - `n1, n2: u8` with `0 < n1`, `0 < n2`: positive integer optical-index ratio $n_1 : n_2$ (dimensionless).
  - `radius: u8` with `0 < radius`: positive Descartes circle radius $R > 0$ (excluding $R = 0$ avoids a degenerate circle and $0/0$ in $\sin\theta_1 = h_1/R$).
  - `h1: u8` with `0 <= h1 <= radius`: incident half-chord $AH$.
  - Output: exact rational half-chord $h_2 = (n_1 h_1, n_2) \in \mathbb{Q}$ (`Option<(u16, u16)>`) with positive denominator and no integer truncation.
- **Caller assumptions**: isotropic, homogeneous, non-dispersive transparent media, planar interface, single-wavelength scalar index ratio, and geometric-optics ray geometry (excluding birefringence, dispersion, absorption, diffraction, and Fresnel intensities).

## Anti-cheating specification & zero-axiom proof architecture

1. **[`specs/Lib.antt`](specs/Lib.antt)** defines three distinct solvability layers without cheating:
   - **`SnellExistsRat`** (pure existential geometric solvability in `native.Rat.ℚ`): valid domain (`0 < n1`, `0 < n2`, `0 < radius`, `h1 ≤ radius`) AND there exists $h_2 \in \mathbb{Q}$ with $0 \le h_2 \le R$ satisfying Descartes's law $n_1 h_1 = n_2 h_2$ in $\mathbb{Q}$. Neither the inequality $n_1 h_1 \le n_2 R$ nor division appears here.
   - **`SnellTransmitsRat`** (exact rational sine bounds in `native.Rat.ℚ`): positive media/circle with $\sin\theta_1 = h_1 / R \le 1$ and $\sin\theta_2 = (n_1 \cdot (h_1 / R)) / n_2 \le 1$.
   - **`SnellTransmitsNat`** (cleared-denominator natural-number domain): `ValidIncident` and $n_1 h_1 \le n_2 R$.
   - **`TotalInternalReflectionRat`**: `ValidIncident` and $1 < \sin\theta_2$ in $\mathbb{Q}$.
   - **`ExactRefractedPair`**: positive denominator $d > 0$, $p / d = (n_1 h_1) / n_2$ in $\mathbb{Q}$, exact `SnellRelationRat`, and $p / d \le R$ (ruling out integer-division truncation).
2. **[`proofs/Lib.antt`](proofs/Lib.antt)** proves all properties with **zero axioms**:
   - **Solvability equivalences**: `snell_exists_iff_nat`, `snell_rat_iff_nat`, `snell_exists_iff_rat`, `tir_iff_nat`, `tir_implies_no_solution`, and `valid_dichotomy` (every valid incident ray either transmits or undergoes TIR).
   - **Critical boundary & medium ordering**: `grazing_iff_critical` ($h_2 = R \iff n_1 h_1 = n_2 R$), `critical_transmits`, `above_critical_is_tir` (sharp $+1$ increment above any exact critical half-chord immediately triggers TIR), `rarer_to_denser_always_transmits` ($n_1 \le n_2 \implies$ always transmits), and `tir_implies_denser_to_rarer` (TIR $\implies n_2 < n_1$).
   - **Uniqueness, normal incidence & reversibility**: `snell_unique`, `normal_incidence` ($h_1 = 0 \implies h_2 = 0$), `refracted_roundtrip_rat`, `snell_reversible_nat`, and `snell_reversible_rat` (recovering both directions in $\mathbb{Q}$).
   - **Overflow safety & non-vacuity witnesses**: `moment_bound` ($255 \times 255 = 65{,}025 \le 65{,}535$), air→water `(3, 4, 87, 100)` yielding exact `261/4` while proving truncated `65` violates `SnellRelationRat`, glass→air `(3, 2, 71, 100)` TIR and sharp `66`/`67` boundary, critical grazing `(13, 11, 11, 13)` and portable IEEE-754 witness `(25, 7, 7, 25)` (where `25.0 * (7.0 / 25.0) / 7.0 = 1.0000000000000002` throws `math.asin` `ValueError` on every IEEE-754 platform), plus explicit invalid-input rejections (`n2 = 0`, `R = 0`, `h1 > R`).
3. **[`src/lib.rt`](src/lib.rt)** implements four `#[total]` functions:
   - `optical_moment(n: u8, h: u8) -> u16` (`ensures { result ≡ n * h }`)
   - `snell_transmits(n1, n2, h1, radius) -> bool` with three biconditional (`↔`) postconditions anchored to `SnellExistsRat`, `SnellTransmitsRat`, and `SnellTransmitsNat`
   - `snell_is_tir(n1, n2, h1, radius) -> bool` with biconditional (`↔`) postcondition anchored to `TotalInternalReflectionRat`
   - `snell_refract_exact(n1, n2, h1, radius) -> Option<(u16, u16)>` returning `Some((n1 * h1, n2))` satisfying `ExactRefractedPair` iff `SnellExistsRat` holds, and `None` otherwise.

## Trust base audit (`anthropics/rattle@3237c149`)

- Zero `axiom` declarations in `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, or upstream `antt/lib/` and `rattle/library/core/specs/`.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel alone; it includes (non-exhaustively): AnTT's kernel, elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end (source-to-MIR lowering and contract parsing); MIR semantics, program-logic definitions, theorem statements, and stdlib contracts (`//bazel:checked_logic`); the driver, bootstrapped `rattle` binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256 (plus x86-64/Linux machine-model assumptions for whole-program executables). A library build alone also skips whole-program verdict checks.

## Paired negative controls

Run the `-O`-safe Python exact `Fraction` oracle (no Rattle required):

```sh
python3 -O kernel/snell/negative_control_snell.py --python-only
```

With a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout on x86-64 Linux with AVX2:

```sh
python3 kernel/snell/verify_snell.py ../rattle
python3 kernel/snell/negative_control_snell.py ../rattle --output ../snell-control-run
```

| Mutant | Mutation in `src/lib.rt` | `[0..16]^4` cube mismatches | Expected Rattle obligation |
| --- | --- | --- | --- |
| `relax_tir_bound` | `<= optical_moment(n2, radius)` → `+ 1` | 143 (first `[2, 1, 1, 1]`; also `(3, 2, 67, 100)`) | `snell_transmits` line 46 return goals (`overflow_add` passes) |
| `allow_zero_n2` | Drop `n2 == 0 \|\|` in `snell_transmits` | 256 (first `[1, 0, 0, 1]`) | `snell_transmits` line 46 return goals |
| `swap_indices` | Swap `n1` and `n2` in moment comparison | 17,952 (first `[1, 2, 1, 1]`; also `(3, 2, 71, 100)`) | `snell_transmits` line 46 return goals |
| `truncate_int_div` | `Some((n1*h1, n2))` → `Some(((n1*h1)/n2, 1))` | 19,796 (first `[1, 2, 1, 1]`; also `(3, 4, 87, 100)`) | `snell_refract_exact` line 81 `goal returns` (`div_by_zero` passes) |
| `narrow_u8_mul` | `(n as u16) * (h as u16)` → `(n * h) as u16` | 271 on cube (63,568 `u8` overflows; e.g. `(16, 16)`) | `optical_moment` line 25 `goal overflow_mul-result` |

Exit code summary: `0` for `--python-only` oracle & pin check; `2` (`review_required`) when the positive baseline passes and all 5 mutants exit nonzero; `3` (`review_required_subset`) for an explicit `--mutants` subset run; `1` for baseline/setup failure or `unexpected_mutant_success`; `64` (`EX_USAGE`) for CLI errors (never colliding with `2`/`3`).

## AI-assistance disclosure

This Snell-Descartes kernel subpackage (`kernel/snell/`), its AnTT specifications and zero-axiom proofs, its negative-control tooling, its unit tests, and its evidence documentation were drafted with AI assistance (Gemini) and verified against primary Cousin (1824) Wikisource transcriptions of Descartes's *La Dioptrique*, an independent `-O`-safe Python exact `Fraction` oracle, and a real clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler build (`evidence/rattle/snell-classics/`). Independent human review of the recorded `review_required` diagnostics and clean-host reproduction remain essential.
