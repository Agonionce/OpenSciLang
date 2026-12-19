# Stage 1 velocity-addition Rattle library build record

**19 December 2026 · Local library build (`openscilang_velocity`, `proved = True`, zero axioms) passed twice on an independent x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c149` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`). All 4 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Stage 1 README](../../../kernel/velocity/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_velocity.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, byte-for-byte identical to upstream's `20261219T083506Z` build on a different host/OS/GCC). Only 1–2 lines of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/velocity/src/lib.rt)) | All 65,536 pairs | [First build](verify.log.txt) (`1.427s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) exited `0` |
| `threshold_66` | `<= 65` → `<= 66` ([mutant](control/mutant_threshold_66.rt)) | `(6, 11)` (`p*q = 66`) | Exit `1` in `RattleTheorem`: `classical_within_budget` `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_threshold_66.stderr.public.txt)) |
| `reject_origin` | `p == 0 \|\| q == 0 { true` → `p == 0 && q == 0 { false` ([mutant](control/mutant_reject_origin.rt)) | `(0, 0)` | Exit `1` in `RattleTheorem`: `classical_within_budget` `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_reject_origin.stderr.public.txt)) |
| `break_symmetry` | `speed_product(p, q)` → `speed_product(p, p)` ([mutant](control/mutant_break_symmetry.rt)) | `(1, 66)` | Exit `1` in `RattleTheorem`: `classical_within_budget` `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_break_symmetry.stderr.public.txt)) |
| `narrow_u8_mul` | `(p as u16) * (q as u16)` → `(p * q) as u16` ([mutant](control/mutant_narrow_u8_mul.rt)) | `(16, 16)` (`p*q = 256`) | Exit `1` in `RattleTheorem`: `speed_product` `goal overflow_mul-result: (args.p * args.q) < (2 ^ 8)` ([log](control/mutant_narrow_u8_mul.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 4 mutant runs shared one host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`) on the finite $u8 \times u8$ grid; it does not emit a whole-program executable verdict or test empirical kinematics measurements.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including the unverified Rattle front end, elaborator/cache, native `nat` evaluator, MIR/logic/stdlib contracts, bootstrapped compiler binary, and Bazel build rules/caches).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The four `control/mutant_*.stderr.public.txt` logs replace the local build directory prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
