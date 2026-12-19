# Coulomb inverse-square torsion-balance Rattle library build record

**19 December 2026 · Local library build (`openscilang_coulomb`, `proved = True`, zero axioms) passed twice on an x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`, Bazel `9.3.1`). All 5 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Coulomb kernel README](../../../kernel/coulomb/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_coulomb.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, matching upstream's `20261219T083506Z` clean source bootstrap). Only 1–3 lines of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/coulomb/src/lib.rt)) | Coulomb 1785 Trials 1–2 (`46,656` / `373,248`), Trial 3 5%-rejection (`10.88%` low), safe `u32`/`u64` bounds | [First build](verify.log.txt) (`1.393s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) (`1.397s`, 9 actions) exited `0` |
| `allow_zero_distance` | Drop `d1 == 0 \|\| d2 == 0` guard in `coulomb_exact_match` ([mutant](control/mutant_allow_zero_distance.rt)) | `(36, 0, 144, 0)` | Exit `1` in `RattleTheorem` (`2.784s`): `coulomb_exact_match` line 53 `goal returns` (`CoulombExactRat`) ([log](control/mutant_allow_zero_distance.stderr.public.txt)) |
| `linear_instead_of_square` | Compute `t64 * d64` instead of `t64 * (d64 * d64)` in `coulomb_product_u64` ([mutant](control/mutant_linear_instead_of_square.rt)) | `(36, 36, 144, 18)` (`1,296 != 2,592`) | Exit `1` in `RattleTheorem` (`1.438s`): `coulomb_product_u64` line 28 `goal returns` (`result ≡ tau * (d * d)`) ([log](control/mutant_linear_instead_of_square.stderr.public.txt)) |
| `relax_tolerance` | `<= 21u64 * lhs` → `<= 22u64 * lhs` in `coulomb_within_tolerance` ([mutant](control/mutant_relax_tolerance.rt)) | `(20, 1, 22, 1)` (`+10% > 5%`) | Exit `1` in `RattleTheorem` (`1.717s`): `coulomb_within_tolerance` line 72 `goal returns` (`CoulombWithinTolRat`) & `goal returns-clause-cleared` (`CoulombWithinTolNat`); all `overflow_mul` goals passed ([log](control/mutant_relax_tolerance.stderr.public.txt)) |
| `invert_monotonicity` | Flip `d2 < d1` → `d1 < d2` in `coulomb_closer_higher_torsion` ([mutant](control/mutant_invert_monotonicity.rt)) | `(36, 36, 144, 18)` | Exit `1` in `RattleTheorem` (`1.233s`): `coulomb_closer_higher_torsion` line 82 `goal returns` (`CoulombExactRat × (tau1 < tau2)`) ([log](control/mutant_invert_monotonicity.stderr.public.txt)) |
| `narrow_overflow` | Compute `t * (d * d)` in `u32` inside `coulomb_product_u64` ([mutant](control/mutant_narrow_overflow.rt)) | `(5000, 1000)` (`5,000,000,000 >= 2^32`) | Exit `1` in `RattleTheorem` (`1.287s`): `coulomb_product_u64` line 28 `goal overflow_mul-result-2` `< (2 ^ 32)` (`returns` passed) ([log](control/mutant_narrow_overflow.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 5 mutant runs shared a single x86-64 Linux host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`, zero axioms, zero `--define=checked=take`) on integer-scaled torsion/distance inputs; it does not emit a whole-program executable verdict or model physical error sources (charge leakage, chord/cosine-lever geometry above ~25–30°, finite-ball induction, zero-point drift) audited in `contributions/coulomb-source/three-trials-exponent.json`.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including AnTT's elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped compiler binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The five `control/mutant_*.stderr.public.txt` logs replace the local build checkout path prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
