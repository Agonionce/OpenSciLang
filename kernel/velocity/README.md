# Rattle kernel · Stage 1: Classical vs. Relativistic Collinear Velocity Addition

**Status: Rattle/AnTT library build (`openscilang_velocity`, `proved = True`, zero axioms) PASSED on pinned `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`, and all 4 paired semantic negative-control mutants exited 1 in `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).** Full receipts, control report, mutated sources, and sanitized diagnostics are recorded in [`evidence/rattle/velocity-stage1/`](../../evidence/rattle/velocity-stage1/README.md) (compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, matching upstream's `20261219T083506Z` clean source bootstrap). All 65,536 grid pairs, algebraic identities, overflow bounds, and semantic negative controls are also independently checked in Python with exact `fractions.Fraction` arithmetic (`python3 kernel/velocity/negative_control_velocity.py --python-only`, active even under `python3 -O`). Independent clean-host reproduction and human inspection of the saved diagnostics remain welcome.

This subpackage implements Stage 1 of [`docs/flagship.md`](../../docs/flagship.md) (Issue #9) without modifying the five pinned DC-circuit files in [`kernel/`](../).

## Scope & primary source

- **Primary source**: A. Einstein, *On the Electrodynamics of Moving Bodies* (1920 English edition of the 1905 paper), [§5 Addition-Theorem of Velocities](https://en.wikisource.org/wiki/On_the_Electrodynamics_of_Moving_Bodies), collinear case (`Page:SahaElectrodynamics.djvu/17`–`18`):
  $$U = \frac{v + w}{1 + \frac{v w}{c^2}}.$$
  In units of $c$, let $a = v/c$ be the speed of inertial frame $k$ relative to $K$ along $+x$ and $b = w/c$ be the speed of a particle relative to $k$ along the same axis and sense ($0 \le a, b < 1$). Then $E(a, b) = (a + b)/(1 + ab)$ and $G(a, b) = a + b$.
- **Project modeling choices**: finite $u8 \times u8$ grid $a = p/256$, $b = q/256$ ($p, q \in \{0, \dots, 255\}$) and relative-error budget $|G - E| \le E/1000$, stated without dividing by $E$ so the origin $(0, 0)$ (where $G = E = 0$) has no $0/0$ singularity.
- **Caller assumptions**: inertial frames, aligned collinear axes, same direction, dimensionless units of $c$, and physical appropriateness of the $1/1000$ error budget. Opposite-direction, non-collinear, $|a| = 1$, and empirical data validation are outside this kernel.

## Anti-cheating specification & proof architecture

1. **[`specs/Lib.antt`](specs/Lib.antt)** never mentions the derived integer cutoff `65`. It states the unsimplified Einstein §5 model in two independent forms:
   - **Exact rational (`native.Rat.ℚ`)**: `galilean_rat a b = a +ℚ b`, `einstein_rat a b = (a +ℚ b) /ℚ (𝟙 +ℚ a *ℚ b)`, `EinsteinRatWithinBudget p q = abs (G - E) ≤ℚ E /ℚ nat 1000`, and `SubluminalRat p q = E <ℚ 𝟙`.
   - **Cleared-denominator natural (`Prim.Native.Nat.ℕ`)**: over the strictly positive common denominator $C(p, q) = 256(65536 + pq)$, `galilean_num p q = (p + q)(65536 + pq)`, `einstein_num p q = (p + q) · 65536`, and the two-sided subtraction-free inequality `WithinBudget p q`: $999 E_{\text{num}} \le 1000 G_{\text{num}} \land 1000 G_{\text{num}} \le 1001 E_{\text{num}}$ (plus `WithinBudgetDiff` $1000(G_{\text{num}} - E_{\text{num}}) \le E_{\text{num}}$ and `Subluminal` $E_{\text{num}} < C$).
2. **[`proofs/Lib.antt`](proofs/Lib.antt)** derives the integer rule from the specs without axioms:
   - `einstein_rat_iff_nat`: proves `EinsteinRatWithinBudget p q ↔ WithinBudget p q` directly in `native.Rat` (proving `diff_eq_einstein_ab`: $G - E = E \cdot a \cdot b$ and $|G - E| = G - E$ along the way).
   - `within_budget_iff_diff`: proves the subtraction-free two-sided spec equals `WithinBudgetDiff` (using `diff_num_eq` and `omega`; `einstein_le_galilean` separately establishes $E_{\text{num}} \le G_{\text{num}}$).
   - `within_budget_iff_product` and `within_budget_iff_criterion`: case-split on `eq-zero-or-pos (p + q)` to handle the origin $(0, 0)$ without division and cancel the positive factor $(p + q)$ otherwise, deriving `WithinBudget p q ↔ (p = 0 ∨ q = 0 ∨ p * q ≤ 65) ↔ p * q ≤ 65`.
   - Overflow safety: `product_bound` ($p, q \le 255 \implies pq \le 65025 \le 65535$) and `sum_bound_of_product` ($p, q \le 255 \land pq \le 65 \implies p + q \le 255$, with sharp interior bound `interior_sum_bound`: $p, q > 0 \land pq \le 65 \implies p + q \le 66$).
   - Physical & non-vacuity theorems: `subluminal_nat` / `einstein_subluminal_rat` (formalizing Einstein §5's $v = c - \chi, w = c - \lambda \implies U < c$ proof), symmetry `within_budget_comm`, and explicit boundary proofs at `(0, 0)`, `(5, 13)`, `(1, 65)` (pass) and `(6, 11)`, `(1, 66)`, `(192, 192)` (fail, with $G = 1.5c > c$ and $E = 0.96c < c$ at `(192, 192)`).
3. **[`src/lib.rt`](src/lib.rt)** implements three `#[total]` functions:
   - `speed_product(p: u8, q: u8) -> u16` (`ensures { result ≡ p * q }`)
   - `classical_within_budget(p: u8, q: u8) -> bool` with **biconditional (`↔`)** postconditions linking directly to `specs.EinsteinRatWithinBudget p q` and `specs.WithinBudget p q` (eliminating one-sided `always_false` / `always_true` vacuity).
   - `classical_add_checked(p: u8, q: u8) -> Option<u8>` returning `Some(p + q)` (directly in `u8` without overflow, justified by the selector's contract) if and only if `specs.EinsteinRatWithinBudget p q` holds, and `None` otherwise.

## Trust base audit (`anthropics/rattle@3237c149`)

Static inspection of the pinned upstream checkout confirms:
- Zero `axiom` declarations in `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `antt/lib/`, or `rattle/library/core/specs/` (`Prim.Axiom.lem` and `Prim.Axiom.ac` are not used).
- `std.Univalence` (used by `native.Nat` via `native.Str.nat_univalent` and `std.Sip`) is proved constructively from Cartesian cubical V-types, not postulated.
- Unsigned Rattle integer types (`u8`, `u16`) are modeled in contracts as mathematical natural numbers `Prim.Native.Nat.ℕ` with range facts (`x < 2 ^ w`), and arithmetic/narrowing casts generate explicit overflow proof obligations (`overflow_mul`, `overflow_add`, `cast`).
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`THREAT_MODEL_DETAILS.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md), the trusted computing base is **not** limited to the AnTT kernel alone; it includes (non-exhaustively): AnTT's kernel, elaborator, cache, and native `nat` evaluator contract (`antt/docs/native-extensions.md`); Rattle's unverified front end (source-to-MIR lowering and contract parsing); MIR semantics, program-logic definitions, theorem statements, and standard-library contracts (`//bazel:checked_logic`); the driver, bootstrapped `rattle` executable, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256 (plus x86-64/Linux machine-model assumptions for whole-program executables). A library build alone also skips whole-program verdict checks.

## Paired negative controls

Run the independent Python exact-`Fraction` oracle (65,536 pairs, no Rattle required):

```sh
python3 kernel/velocity/negative_control_velocity.py --python-only
```

With a clean bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` checkout on x86-64 Linux with AVX2:

```sh
python3 kernel/velocity/verify_velocity.py ../rattle
python3 kernel/velocity/negative_control_velocity.py ../rattle --output ../velocity-control-run
```

The paired negative-control runner builds the positive baseline first, then runs four targeted semantic mutants of `src/lib.rt` (each modifying 1–2 lines, zero syntax errors) against unchanged `specs/Lib.antt` and `proofs/Lib.antt`:

| Mutant | Mutation in `src/lib.rt` | Exact-oracle mismatches (65,536 grid) | Expected Rattle obligation |
| --- | --- | --- | --- |
| `threshold_66` | `<= 65` → `<= 66` | 8 false positives (`p*q = 66`, e.g. `(6, 11)`) | `classical_within_budget` return goal |
| `reject_origin` | `if p == 0 \|\| q == 0 { true` → `if p == 0 && q == 0 { false` | 1 false negative at origin `(0, 0)` | `classical_within_budget` return goal |
| `break_symmetry` | `speed_product(p, q) <= 65` → `speed_product(p, p) <= 65` | 1,866 FP + 110 FN (e.g. `(1, 66)`, `(9, 1)`) | `classical_within_budget` return goal |
| `narrow_u8_mul` | `(p as u16) * (q as u16)` → `(p * q) as u16` | 63,568 `u8` overflows (16,869 wrapping FP, e.g. `(2, 128)`) | `speed_product` `overflow_mul` goal |

Exit code summary: `0` for `--python-only` oracle & pin check; `2` (`review_required`) when the positive baseline passes and all 4 mutants exit nonzero; `3` (`review_required_subset`) for an explicit `--mutants` subset run; `1` for baseline/setup failure or `unexpected_mutant_success`; `64` (`EX_USAGE`) for CLI argument errors (never colliding with `2`/`3`). For exit `2` or `3`, a human reviewer must inspect the saved `.stderr` logs and `report.json` to confirm each failure is the expected proof obligation rather than a syntax, sandbox, or toolchain error.

## AI-assistance disclosure

This Stage 1 kernel subpackage (`kernel/velocity/`), its AnTT specifications and proofs, its negative-control tooling, and its unit tests were drafted with AI assistance (Gemini) and verified both against primary Wikisource editions of Einstein (1905 / 1920 §5), an exhaustive 65,536-pair Python `Fraction` oracle, and a real clean-source-bootstrapped `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` compiler build (`evidence/rattle/velocity-stage1/`). Independent human review of the recorded `review_required` diagnostics and clean-host reproduction remain essential.
