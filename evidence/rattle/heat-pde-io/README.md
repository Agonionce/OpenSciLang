# Evidence Bundle: Dual-Profile Verified Whole-Rod 1D Heat PDE Solver (`heat_pde_io` & `heat_pde_io.o3`)

Reproducible build, dual-profile verdict, dual-host replay, analytical convergence, 8-control rejection, and Throughput + Peak RSS benchmark evidence for [kernel/heat_pde_io](../../../kernel/heat_pde_io/). Upstream Apache-2.0 Rattle standard-library attribution notices for the redistributed ELF fixtures are included in [NOTICE.txt](NOTICE.txt).

## Toolchain & Artifacts

- Upstream Rattle pin: `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--define=checked=off --incompatible_strict_action_env --sandbox_default_allow_network=false --jobs=6`)
- Compiler SHA-256: `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`
- Shared `RattleTheorem` artifact SHA-256 (identical across both profiles): `64df7b5fad16a3103de6dfb5d731d19876b9954856ee6c67caae310a1218cb7a`
- Scalar verified ELF (`heat_pde_io.elf`, `o3=False`, `fallback=False`, `0644`, `ET_DYN`, zero `PT_INTERP`, x86-64-v3 Linux — uses `avx2` + BMI1 `tzcnt`):
  - SHA-256: `6b25425a5b619e9ac40f75d2d8c279c9444fc4ad6cef7fc150d730fbd0210d0b` (`84,152` bytes, entry `0x3860`)
- Optimized verified ELF (`heat_pde_io_o3.elf`, `o3=True, whole_program=True`, `fallback=False`, `0644`, `ET_DYN`, zero `PT_INTERP`, x86-64-v3 Linux — uses `avx2`, BMI1 `tzcnt`, and BMI2 `mulx`):
  - SHA-256: `eeffa43c2fa3e9e5d28ba4cdac61d7c351cdbfc1eb051a75e95e89948a87b0e6` (`67,624` bytes, entry `0x4a40`)
- Dual-host byte-identical replay (build host Linux `6.18.58.1-microsoft-standard-WSL2` + bare-metal Linux `7.0.0-48-generic`, both x86-64-v3):
  - 256-frame corpus (`208` valid / `48` strictly rejected, `249,314` interior node-steps):
    - `corpus_input_sha256`: `7812efb0ecb9a4d3da9217d95f7cc8c5d45765ad07600406180cec257339c88c`
    - `corpus_output_sha256`: `34954c917f16e62b1630e0cc7fb57a8f5eae75bab7474181fa297eefdbad9877`
  - Convergence + PR `#476` witness trace SHA-256: `ec74b7ea83ee83e6a6699a631ce930ea7c1162bd75d398709e2c1e3c8b7f49bd`
  - Full replay transcript SHA-256 (identical for scalar ELF & O3 ELF on both hosts): `bdf50652565e490a6f95f15002db39d4ed1e44061f5011123b26d5ce14e193d5`

## Flagship Sine-Mode Analytical Convergence (`S = 1,000,000`, Live Dual-ELF Replay)

Every point executes in a single verified whole-rod multi-step frame (zero unverified host stepping) and separates exact discretization error (`|u_rat - u_exact| / S`) from exact `Fraction` rounding error (`|u_elf - u_rat| / S`). Here `u_rat` starts from the integer-quantized `init_rod` (so initial-condition quantization `<= 5e-7` is folded into `Discretization l_∞`, matching `RodErrWithinSteps`). Rounding stays strictly below discretization across all `N = 4..64` with clean second-order spatial convergence (no `N = 14 / 24` rounding crossover; the `2.280` order at `r = 1/4, N = 64` reflects partial sign cancellation where `Total < Discretization`):

| Regime | `N` | `M` | Discretization `l_∞` | Rounding `l_∞` | Max ULP / Proved `M/2` | Total `l_∞` | Obs. Order |
|---|---:|---:|---:|---:|---:|---:|---:|
| `r = 1/4`, `t = 1/16` | 4 | 4 | `8.8514e-3` | `8.750e-7` | `0.875 / 2.0` | `8.8505e-3` | — |
| `r = 1/4`, `t = 1/16` | 8 | 16 | `2.1567e-3` | `1.245e-6` | `1.245 / 8.0` | `2.1555e-3` | `2.038` |
| `r = 1/4`, `t = 1/16` | 16 | 64 | `5.3580e-4` | `1.082e-6` | `1.082 / 32.0` | `5.3549e-4` | `2.009` |
| `r = 1/4`, `t = 1/16` | 32 | 256 | `1.3377e-4` | `1.931e-6` | `1.931 / 128.0` | `1.3349e-4` | `2.004` |
| `r = 1/4`, `t = 1/16` | 64 | 1024 | `3.3437e-5` | `1.138e-5` | `11.383 / 512.0` | `2.7486e-5` | `2.280` |
| `r = 1/2`, `t = 1/16` | 4 | 2 | `3.9641e-2` | `5.000e-7` | `0.500 / 1.0` | `3.9641e-2` | — |
| `r = 1/2`, `t = 1/16` | 8 | 8 | `8.8514e-3` | `8.750e-7` | `0.875 / 4.0` | `8.8505e-3` | `2.163` |
| `r = 1/2`, `t = 1/16` | 16 | 32 | `2.1567e-3` | `2.114e-6` | `2.114 / 16.0` | `2.1555e-3` | `2.038` |
| `r = 1/2`, `t = 1/16` | 32 | 128 | `5.3580e-4` | `2.235e-6` | `2.235 / 64.0` | `5.3549e-4` | `2.009` |
| `r = 1/2`, `t = 1/16` | 64 | 512 | `1.3377e-4` | `1.835e-6` | `1.835 / 256.0` | `1.3549e-4` | `1.983` |

## PR `#476` Adversarial Witness Closure (Live Dual-ELF Replay)

- Checkerboard `[0, 1, 0, 1, 0]` (`r = 1/4`, 1 step): decays to `[0, 0, 0, 0, 0]` (`L1: 2 -> 0`, eliminating `+50%` ties-up growth).
- Parabolic profiles `u_j = j(N - j)` (`r = 1/4`, 1 step): strict L1 decay across all tested grids (`N=4: 10->8`, `N=8: 84->80`, `N=16: 680->672`, `N=32: 5456->5440`, `N=64: 43680->43648`).
- Strict rejection (`status = 0`, zero output): `alpha = 0`, `dt = 0`, `dx = 0`, incoherent initial boundaries (`u[0] = 200` or `u[N] = 200`), and Nyquist violation (`r = 3/4`).

## Dual-Host Throughput & Peak RSS Benchmarks

Workload: `20 x 256 = 5,120` frames (`4,986,280` interior node-steps per trial; 1 warmup + 5 timed trials, full stdout & empty stderr validated outside timer). C baselines use fair pointer-swap ping-pong with `-ffp-contract=off`. Peak RSS (`ru_maxrss` KiB) measured via minimal `fork()+execve()+wait4()` harness.

| Implementation | WSL2 Median | WSL2 M node-steps/s | WSL2 Peak RSS | Bare-Metal Median | Bare-Metal M node-steps/s | Bare-Metal Peak RSS | Mismatches / 256 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Verified Rattle `heat_pde_io.o3` (`o3=True, whole_program=True`)** | **18.419 ms** | **270.71** | **256 KiB** | **22.373 ms** | **222.87** | **192 KiB** | **0** |
| **Verified Rattle `heat_pde_io` (`o3=False`)** | 31.276 ms | 159.43 | **256 KiB** | 44.060 ms | 113.17 | **192 KiB** | **0** |
| Unverified `gcc -O3` C (`u64` exact ping-pong) | 28.410 ms | 175.51 | 1,356 KiB | 41.288 ms | 120.77 | 1,336 KiB | 0 |
| Unverified `gcc -O2` C (`u64` exact ping-pong) | 28.153 ms | 177.11 | 1,356 KiB | 37.658 ms | 132.41 | 1,336 KiB | 0 |
| Unverified `gcc -O2` C (`u32` wrapping intermediates) | 26.496 ms | 188.19 | 1,356 KiB | 41.539 ms | 120.04 | 1,336 KiB | **19** |
| Unverified `gcc -O2` C (`f32` IEEE-754) | 10.814 ms | 461.07 | 1,928 KiB | 17.510 ms | 284.77 | 1,852 KiB | **74** |
| Unverified `gcc -O2` C (`f64` IEEE-754) | 9.575 ms | 520.76 | 1,920 KiB | 17.221 ms | 289.55 | 2,016 KiB | **15** |
| Python `float` (in-process, 1x corpus, no IPC) | 22.424 ms | 11.12 | 22,164 KiB | 28.680 ms | 8.69 | 21,968 KiB | **15** |
| Python `Fraction` (in-process, 1x corpus, no IPC) | 484.695 ms | 0.51 | 22,308 KiB | 537.620 ms | 0.46 | 22,256 KiB | 0 |

Key observations:
- `o3=True, whole_program=True` yields `1.70x` (WSL2) / `1.97x` (bare-metal) verified speedup over `o3=False` and `1.54x`–`1.85x` over unverified `gcc -O3` `u64` exact (due to loop-invariant Barrett reciprocal hoisting via BMI2 `mulx` for the per-frame denominator `r_den = dx^2`) while keeping byte-identical output and `20%` smaller ELF size (`67,624` vs `84,152` bytes).
- Zero-libc Rattle ELFs (`192–256 KiB`) use `5.3x`–`10.5x` less Peak RSS across all dynamic glibc C binaries (`1,336–2,016 KiB`; `5.3x`–`7.0x` vs `1,336–1,356 KiB` integer C binaries) and `86.6x`–`115.9x` less Peak RSS than Python (`21,968–22,308 KiB`).
- IEEE-754 `f32`/`f64` divergence counts (`74/256` and `15/256`) are measured for the left-associated stencil evaluation order `(r * cur[j - 1] + (1 - 2 * r) * cur[j]) + r * cur[j + 1]` compiled with `-ffp-contract=off`. Because floating-point midpoint rounding depends on algebraic evaluation order, alternative reassociations produce different `f64` divergence counts on this corpus (e.g., `cur[j] + r * (cur[j - 1] - 2 * cur[j] + cur[j + 1])` gives `0/256`, while `r * (cur[j - 1] + cur[j + 1]) + (1 - 2 * r) * cur[j]` gives `8/256`); the exact integer `u64` kernel is invariant to reassociation and never suffers rounding-order drift. Naive `u32` intermediates silently overflow on `19/256` frames.

## Eight `RattleTheorem` Negative Controls (All Exit 1)

| Control | Target File | Semantic Mutation | Failure Location |
|---|---|---|---|
| `allow_zero_alpha_or_dt` | `core/src/lib.rt` | Drops `alpha == 0 \|\| dt == 0` guard | `strict_cfl_stable` (`if-dx-eq0.value ≡ leb (2 * r_num.result) r_den.result`, `StrictCflStableRat`/`Nat`) |
| `relax_cfl` | `core/src/lib.rt` | Relaxes `2*r_num <= r_den` to `<= r_den + 1` | `strict_cfl_stable` (`after-if-alpha-eq0.value ≡ leb (2 * r_num.result) (r_den.result + 1)`, `StrictCflStableRat`/`Nat`) |
| `wrong_ties_up_rounding` | `core/src/lib.rt` | Rounds even midpoint ties up (`q + 1`) | `core/proofs/Lib.antt:1333,1387` (`ftcs_round_even_unchecked` cast/returns -> `ftcs_round_even_step` / `RoundHalfEvenRat`) |
| `break_dirichlet_bc` | `core/src/lib.rt` | Sets `next[0] = 1` instead of `0` | `core/proofs/Lib.antt:1514` (`step_rod_once-loop-j-init`) |
| `stencil_wrong_neighbor` | `core/src/lib.rt` | Swaps `cur[j - 1]` and `cur[j]` | `core/proofs/Lib.antt:1527` (`step_rod_once-loop-j-preserved`) |
| `swap_endian` | `app/src/main.rt` | Swaps `b0`/`b1` output byte order | `app/proofs/Lib.antt:148` (`encode_rod_out`) |
| `status_truncated` | `app/src/main.rt` | Returns `Ok(())` on dangling partial frame | `app/proofs/Lib.antt:481` (`IsDone` vs `Truncated`) |
| `claim` | `app/proofs/Guarantee.antt` | Mutates `may_panic = false` to `true` | `app/proofs/Guarantee.antt:25` (`claim = refl`) |
