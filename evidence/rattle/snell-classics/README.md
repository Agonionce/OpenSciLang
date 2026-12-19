# Snell-Descartes refraction Rattle library build record

**19 December 2026 · Local library build (`openscilang_snell`, `proved = True`, zero axioms) passed twice on an x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`, Bazel `9.3.1`). All 5 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Snell kernel README](../../../kernel/snell/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_snell.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, matching upstream's `20261219T083506Z` clean source bootstrap). Only 1 line of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/snell/src/lib.rt)) | All valid/TIR/boundary cases | [First build](verify.log.txt) (`1.579s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) (`1.372s`, 9 actions) exited `0` |
| `relax_tir_bound` | `<= optical_moment(n2, radius)` → `<= optical_moment(n2, radius) + 1` ([mutant](control/mutant_relax_tir_bound.rt)) | `(3, 2, 67, 100)` (`201 = 200 + 1`) | Exit `1` in `RattleTheorem` (`1.518s`): `snell_transmits` line 46 `goal returns`, `goal returns-clause-rat_sine`, `goal returns-clause-cleared` (`overflow_add` passed) ([log](control/mutant_relax_tir_bound.stderr.public.txt)) |
| `allow_zero_n2` | Drop `n2 == 0 \|\|` guard in `snell_transmits` ([mutant](control/mutant_allow_zero_n2.rt)) | `(1, 0, 0, 1)` | Exit `1` in `RattleTheorem` (`1.507s`): `snell_transmits` line 46 `goal returns`, `goal returns-clause-rat_sine`, `goal returns-clause-cleared` ([log](control/mutant_allow_zero_n2.stderr.public.txt)) |
| `swap_indices` | `optical_moment(n1, h1) <= optical_moment(n2, radius)` → `optical_moment(n2, h1) <= optical_moment(n1, radius)` ([mutant](control/mutant_swap_indices.rt)) | `(3, 2, 71, 100)` / `(3, 4, 87, 100)` | Exit `1` in `RattleTheorem` (`1.691s`): `snell_transmits` line 46 `goal returns`, `goal returns-clause-rat_sine`, `goal returns-clause-cleared` ([log](control/mutant_swap_indices.stderr.public.txt)) |
| `truncate_int_div` | `Some((optical_moment(n1, h1), n2 as u16))` → `Some((optical_moment(n1, h1) / (n2 as u16), 1u16))` ([mutant](control/mutant_truncate_int_div.rt)) | `(3, 4, 87, 100)` (`65/1 != 261/4`) | Exit `1` in `RattleTheorem` (`1.097s`): `snell_refract_exact` line 81 `goal returns` (`ExactRefractedPair`; `div_by_zero` passed) ([log](control/mutant_truncate_int_div.stderr.public.txt)) |
| `narrow_u8_mul` | `(n as u16) * (h as u16)` → `(n * h) as u16` ([mutant](control/mutant_narrow_u8_mul.rt)) | `(16, 16)` (`256 >= 2^8`) | Exit `1` in `RattleTheorem` (`1.100s`): `optical_moment` line 25 `goal overflow_mul-result: (args.n * args.h) < (2 ^ 8)` ([log](control/mutant_narrow_u8_mul.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 5 mutant runs shared a single x86-64 Linux host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`, zero axioms, zero `--define=checked=take`) on the finite `u8^4` parameter representation; it does not emit a whole-program executable verdict or test empirical optical measurements.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including AnTT's elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped compiler binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The five `control/mutant_*.stderr.public.txt` logs replace the local build checkout path prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
