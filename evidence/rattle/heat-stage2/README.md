# Stage 2 1D heat-diffusion (FTCS) Rattle library build record

**19 December 2026 · Local library build (`openscilang_heat`, `proved = True`, zero axioms) passed twice on an independent x86-64 Linux host using a clean source bootstrap of `anthropics/rattle@3237c149` (Stage 4 == Stage 5 == `build/rattle`, SHA-256 `f33002fb...`). All 4 paired semantic negative-control mutants exited 1 inside `RattleTheorem` on their exact expected proof obligations (`status = review_required`, exit code `2`).**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Repeat receipt](control/positive.stdout.txt) · [Stage 2 README](../../../kernel/heat/README.md)

## Observed build results

Every run used the exact same pinned `BUILD.bazel`, `specs/Lib.antt`, `proofs/Lib.antt`, `verify_heat.py`, Bazel `9.3.1`, and bootstrapped `rattle` compiler (`f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, byte-for-byte identical to upstream's `20261219T083506Z` build on a different host/OS/GCC). Only 1–2 lines of `src/lib.rt` changed per mutant:

| Run | Mutation in `src/lib.rt` | Witness | Observed `RattleTheorem` result |
| --- | --- | --- | --- |
| Positive baseline | Unchanged ([`src/lib.rt`](../../../kernel/heat/src/lib.rt)) | 5,229 CFL triples, 15,680 corners, sine-mode benchmark | [First build](verify.log.txt) (`1.458s`, 9 Bazel actions) and [repeat](control/positive.stderr.txt) exited `0` |
| `relax_cfl` | `2u32 * r_num <= r_den` → `r_num <= r_den` ([mutant](control/mutant_relax_cfl.rt)) | `(alpha=3, dt=1, dx=2)` ($r = 3/4$) | Exit `1` in `RattleTheorem`: `cfl_stable` `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_relax_cfl.stderr.public.txt)) |
| `allow_zero_dx` | `if dx == 0 {` → `if dx == 0 && (alpha != 0 \|\| dt != 0) {` ([mutant](control/mutant_allow_zero_dx.rt)) | `(alpha=0, dt=0, dx=0)` | Exit `1` in `RattleTheorem`: `cfl_stable` `goal returns` & `goal returns-clause-cleared` ([log](control/mutant_allow_zero_dx.stderr.public.txt)) |
| `stencil_wrong_neighbor` | `r_num * (u_right as u32)` → `r_num * (u_left as u32)` ([mutant](control/mutant_stencil_wrong_neighbor.rt)) | `(1, 1, 2, 0, 0, 100)` (`0` vs `25`) | Exit `1` in `RattleTheorem`: `ftcs_interior_step` `goal returns` ([log](control/mutant_stencil_wrong_neighbor.stderr.public.txt)) |
| `break_dirichlet_bc` | `Some(0)` → `Some(u_center)` ([mutant](control/mutant_break_dirichlet_bc.rt)) | Boundary node `u_center = 100` | Exit `1` in `RattleTheorem`: `step_dirichlet_node` `goal returns` ([log](control/mutant_break_dirichlet_bc.stderr.public.txt)) |

## Scope, honesty & trust caveats

- Both positive builds and all 4 mutant runs shared one host, compiler binary, and Bazel cache. `control/report.json` retains `status: "review_required"` (exit code `2`) so an independent human reviewer inspects each mutant diagnostic and can reproduce the build on a clean host.
- This is a library-level proof build (`proved = True`) for a stateless single-node FTCS kernel; it does not emit a whole-program executable verdict, implement a mutable whole-grid time-marching loop in `src/lib.rt`, or replace empirical thermal measurements.
- Per upstream [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md), the trusted computing base is non-exhaustively wider than the AnTT kernel (including the unverified Rattle front end, elaborator/cache, native `nat` evaluator, MIR/logic/stdlib contracts, bootstrapped compiler binary, and Bazel build rules/caches).

## Check the record

Run `sha256sum -c SHA256SUMS` in this directory. `receipt.json`, `verify.log.txt`, `control/report.json`, `control/positive.stdout.txt`, `control/positive.stderr.txt`, `control/mutant_*.rt`, and `control/mutant_*.stdout.txt` retain their exact original bytes. The four `control/mutant_*.stderr.public.txt` logs replace the local build directory prefix with `$BUILD_ROOT`; their public SHA-256 digests therefore differ from the unredacted `logs_sha256` entries inside `control/report.json`.
