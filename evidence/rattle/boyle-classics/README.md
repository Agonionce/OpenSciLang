# Boyle isothermal gas-law Rattle library build record

**19 December 2026 · Local library build (`openscilang_boyle`, `proved = True`, zero axioms) passed twice on an x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`, Bazel `9.3.1`). All 5 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Boyle kernel README](../../../kernel/boyle/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_boyle.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, matching upstream's `20261219T083506Z` clean source bootstrap). Only 1–3 lines of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/boyle/src/lib.rt)) | All 25 Boyle 1662 p. 60 rows & `u16^4` bounds | [First build](verify.log.txt) (`2.245s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) (`1.416s`, 9 actions) exited `0` |
| `allow_zero_volume` | Drop `v1 == 0 \|\| v2 == 0` in `boyle_within_tolerance` ([mutant](control/mutant_allow_zero_volume.rt)) | `(466, 0, 100, 0)` | Exit `1` in `RattleTheorem` (`1.100s`): `boyle_within_tolerance` line 43 `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_allow_zero_volume.stderr.public.txt)) |
| `invert_monotonicity` | `v2 < v1` → `v1 < v2` in `boyle_compression_raises_pressure` ([mutant](control/mutant_invert_monotonicity.rt)) | `(466, 48, 24)` | Exit `1` in `RattleTheorem` (`1.322s`): `boyle_compression_raises_pressure` line 57 `goal returns` (`PredictedExceedsInitial`) ([log](control/mutant_invert_monotonicity.stderr.public.txt)) |
| `relax_tolerance_bound` | `<= 81u64 * pv1` → `<= 82u64 * pv1` ([mutant](control/mutant_relax_tolerance_bound.rt)) | `(466, 48, 667, 34)` (`+1.386%`) | Exit `1` in `RattleTheorem` (`1.120s`): `boyle_within_tolerance` line 43 `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_relax_tolerance_bound.stderr.public.txt)) |
| `narrow_u32_tol_mul` | `u64` tolerance products → `u32` ([mutant](control/mutant_narrow_u32_tol_mul.rt)) | `(10000, 6000, 10000, 6000)` (`81*6e7 >= 2^32`) | Exit `1` in `RattleTheorem` (`1.124s`): `boyle_within_tolerance` line 42 `goal overflow_mul-pv1`, `overflow_mul-pv2`, `overflow_mul-pv2-then-pv1-pv2`, `overflow_mul-pv1-then-pv1-pv2` `< (2 ^ 32)` ([log](control/mutant_narrow_u32_tol_mul.stderr.public.txt)) |
| `truncate_int_div` | `Some((pv, v2))` → `Some((pv / v2, 1u16))` ([mutant](control/mutant_truncate_int_div.rt)) | `(466, 48, 42)` (`532/1 != 3728/7`) | Exit `1` in `RattleTheorem` (`1.119s`): `boyle_predict_pressure` line 77 `goal returns` (`ExactBoylePrediction`; `div_by_zero` passed) ([log](control/mutant_truncate_int_div.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 5 mutant runs shared a single x86-64 Linux host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`, zero axioms, zero `--define=checked=take`) on the `u16^4` integer-scaled representation; it does not emit a whole-program executable verdict or test empirical gas-law measurements beyond the recorded Boyle 1662 p. 60 table audit.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including AnTT's elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped compiler binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The five `control/mutant_*.stderr.public.txt` logs replace the local build checkout path prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
