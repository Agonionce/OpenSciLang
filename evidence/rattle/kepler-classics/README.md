# Kepler harmonic third-law Rattle library build record

**19 December 2026 · Local library build (`openscilang_kepler`, `proved = True`, zero axioms) passed twice on an x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`, Bazel `9.3.1`). All 5 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Kepler kernel README](../../../kernel/kepler/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_kepler.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, matching upstream's `20261219T083506Z` clean source bootstrap). Only 1–5 lines of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/kepler/src/lib.rt)) | Kepler 1619 Item XI, inner/outer planets, Galilean moons, safe `u64` box | [First build](verify.log.txt) (`3.671s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) (`1.377s`, 9 actions) exited `0` |
| `drop_positivity_guard` | Drop `if t1 == 0 \|\| a1 == 0 \|\| t2 == 0 \|\| a2 == 0` in `kepler_exact_match` ([mutant](control/mutant_drop_positivity_guard.rt)) | `(0, 0, 1461, 1000)` | Exit `1` in `RattleTheorem` (`1.438s`): `kepler_exact_match` line 45 `goal returns` (`KeplerExactRat`) ([log](control/mutant_drop_positivity_guard.stderr.public.txt)) |
| `swap_exponents` | Compute `t^3 * a^2` instead of `t^2 * a^3` in `kepler_cross_term` ([mutant](control/mutant_swap_exponents.rt)) | `(27, 9, 8, 4)` (`314,928 != 41,472`) | Exit `1` in `RattleTheorem` (`1.986s`): `kepler_cross_term` line 31 `goal overflow_mul-result` & `goal returns` ([log](control/mutant_swap_exponents.stderr.public.txt)) |
| `relax_tolerance_bound` | `<= 201u64 * lhs` → `<= 202u64 * lhs` in `kepler_within_tolerance` ([mutant](control/mutant_relax_tolerance_bound.rt)) | `(2000, 1, 2007, 1)` (`+0.701%`) | Exit `1` in `RattleTheorem` (`1.380s`): `kepler_within_tolerance` line 73 `goal returns` (`KeplerWithinTolRat`) & `goal returns-clause-cleared` (`KeplerWithinTolNat`); all `overflow_mul` goals passed ([log](control/mutant_relax_tolerance_bound.stderr.public.txt)) |
| `narrow_u32_cross` | Compute `t_sq`, `a_cb`, `t_sq * a_cb` in `u32` instead of `u64` ([mutant](control/mutant_narrow_u32_cross.rt)) | `(100, 100)` (`10^10 >= 2^32`) | Exit `1` in `RattleTheorem` (`1.523s`): `kepler_cross_term` line 30 `goal overflow_mul-a_cb-2` & line 31 `goal overflow_mul-result` `< (2 ^ 32)` (`t_sq` and `returns` passed) ([log](control/mutant_narrow_u32_cross.stderr.public.txt)) |
| `drop_u64_domain_cap` | Drop `t1 > 3300 \|\| a1 > 1900 \|\| t2 > 3300 \|\| a2 > 1900` in `kepler_checked_cross_u64` ([mutant](control/mutant_drop_u64_domain_cap.rt)) | `(60190, 30070, 30687, 19189)` (75-bit `u64` wrap) | Exit `1` in `RattleTheorem` (`1.217s`): `kepler_checked_cross_u64` line 92 `goal kepler_cross_term-requires` (SMT counterexample `t1 = 3301`) & `goal kepler_cross_term-else-a2-eq0-requires` (`t2 = 3301`), line 93 `goal returns` ([log](control/mutant_drop_u64_domain_cap.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 5 mutant runs shared a single x86-64 Linux host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`, zero axioms, zero `--define=checked=take`) on the `T <= 3,300, a <= 1,900` safe `u64` integer-scaled representation; it does not emit a whole-program executable verdict or test empirical ephemeris perturbations beyond the recorded Kepler 1619, Solar System, and Galilean satellite benchmark suites.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including AnTT's elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped compiler binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The five `control/mutant_*.stderr.public.txt` logs replace the local build checkout path prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
