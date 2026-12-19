# Parallel resistors & series springs Rattle library build record

**19 December 2026 · Local library build (`openscilang_parallel`, `proved = True`, zero axioms) passed twice on an x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`, Bazel `9.3.1`). All 4 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Parallel kernel README](../../../kernel/parallel/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_parallel.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, matching upstream's `20261219T083506Z` clean source bootstrap). Only 1–2 lines of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/parallel/src/lib.rt)) | All 65,536 `u8^2` pairs + `u8^3` voltage bounds | [First build](verify.log.txt) (`3.289s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) (`1.378s`, 9 actions) exited `0` |
| `truncate_int_div` | `Some((num, den))` → `Some((num / den, 1u16))` ([mutant](control/mutant_truncate_int_div.rt)) | `(1, 1)` (`0/1 != 1/2`), `(1, 255)` (`0/1 != 255/256`) | Exit `1` in `RattleTheorem` (`2.011s`): `parallel_exact` line 54 `goal returns` (`ParallelRatPair`; `div_by_zero` passed) ([log](control/mutant_truncate_int_div.stderr.public.txt)) |
| `series_sum_confusion` | `Some((num, den))` → `Some((den, 1u16))` ([mutant](control/mutant_series_sum_confusion.rt)) | `(3, 6)` (`9 != 2`), `(100, 250)` (`350 != 500/7`) | Exit `1` in `RattleTheorem` (`1.071s`): `parallel_exact` line 54 `goal returns` (`ParallelRatPair`) ([log](control/mutant_series_sum_confusion.stderr.public.txt)) |
| `allow_zero_denominator` | `r1 != 0 \|\| r2 != 0` → `true` ([mutant](control/mutant_allow_zero_denominator.rt)) | `(0, 0)` (double short `0/0`) | Exit `1` in `RattleTheorem` (`1.058s`): `parallel_defined` line 29 `goal returns`: `(true ≡ true) ↔ specs.ParallelDefined r1 r2` ([log](control/mutant_allow_zero_denominator.stderr.public.txt)) |
| `narrow_u16_voltage` | `u32` product → `((current as u16) * prod) as u32` ([mutant](control/mutant_narrow_u16_voltage.rt)) | `(2, 129, 255)` (`65,790 >= 2^16`) | Exit `1` in `RattleTheorem` (`1.279s`): `parallel_voltage_exact` line 75 `goal overflow_mul-num: (args.current * prod.result) < (2 ^ 16)` ([log](control/mutant_narrow_u16_voltage.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 4 mutant runs shared a single x86-64 Linux host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`, zero axioms, zero `--define=checked=take`) on the finite `u8^2` / `u8^3` parameter domains; it does not emit a whole-program executable verdict or test empirical circuit/spring measurements.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including AnTT's elaborator, cache, and native `nat` evaluator contract; Rattle's unverified front end; MIR/logic/stdlib contract definitions; the driver, bootstrapped compiler binary, and linked AnTT/musl libraries; and Bazel build rules, caches, and SHA-256).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The four `control/mutant_*.stderr.public.txt` logs replace the local build checkout path prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
