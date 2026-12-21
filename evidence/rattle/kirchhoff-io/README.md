# Evidence Bundle: Dual-Profile Verified Kirchhoff's Laws & Wheatstone Bridge (`kirchhoff_io` & `kirchhoff_io.o3`)

Reproducible build, dual-profile verdict, dual-host 65,792-frame replay, Kirchhoff 1845 Annalen Bd. 64 witness closure, PR `#476` Finding #5 closure, 7-control rejection, and Throughput + Peak RSS benchmark evidence for [kernel/kirchhoff_io](../../../kernel/kirchhoff_io/) (`Refs #21`). Upstream Apache-2.0 Rattle standard-library attribution notices for the redistributed ELF fixtures are included in [NOTICE.txt](NOTICE.txt).

## Toolchain & Artifacts

- Upstream Rattle pin: `3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--define=checked=off --incompatible_strict_action_env --sandbox_default_allow_network=false --jobs=6`)
- Compiler SHA-256: `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`
- Shared `RattleTheorem` artifact SHA-256 (identical across both profiles): `c2f961736471f0ff14f13c6ec827049a56f35e8a284e595a58d17a999a5c9bce`
- Scalar verified ELF (`kirchhoff_io.elf`, `o3=False`, `fallback=False`, `0644`, `ET_DYN`, zero `PT_INTERP`, x86-64-v3 Linux — uses `avx2` + BMI1 `tzcnt`):
  - SHA-256: `6431543d88e12eac7c82979e004cb555a7df2cc403a8af256864438dcdcea514` (`83,976` bytes, entry `0x3ea0`)
- Optimized verified ELF (`kirchhoff_io_o3.elf`, `o3=True, whole_program=True`, `fallback=False`, `0644`, `ET_DYN`, zero `PT_INTERP`, x86-64-v3 Linux — uses `avx2`, BMI1 `tzcnt`, and BMI2 `mulx`):
  - SHA-256: `215ad606bc44b997817849b5fd5928d74740fdbf00dec301a017bb7f7c53459d` (`63,528` bytes, entry `0x3d40`)
- Dual-host byte-identical replay (build host Linux `6.18.58.1-microsoft-standard-WSL2` + bare-metal Linux `7.0.0-48-generic`, both x86-64-v3):
  - 65,792-frame corpus (`57,658` valid params / `8,134` strictly rejected zero/unexcited, `29,495` KCL-ok, `19,255` KVL-ok, `20,683` battery-ok, `15,377` balanced-rat, `9,354` strict-null-balanced, `37,326` wrong-Loop-2-sign divergent):
    - `corpus_input_sha256`: `b90f0864ab8c792bbbf6f3327838b58641d859346f404064efbc312d804f0d3f`
    - `corpus_output_sha256`: `4d9218934961d20bb7071fe7c8842ce9cea33b7270276f9a71c524af90d353cc`
  - Primary Kirchhoff 1845 & PR `#476` witness output SHA-256: `d0d1c28e18ac690c18f25bad584505bcf31ea8c7318f661def818f510421cc33`
  - Full replay transcript SHA-256 (identical for scalar ELF & O3 ELF on both hosts): `3506899d404854f90b66a00e9d287cf30f4445bcceea4491e69186bca9a438c9`

## Primary Kirchhoff (1845) & PR `#476` Finding #5 Witness Closure (Live Dual-ELF Replay)

| Witness | Input Summary | Verified Output (`flags`, `l1`, `l2`, `l2_wrong`, `bat`) | Significance |
|---|---|---|---|
| Kirchhoff 1845 balanced (`denom = 95`) | `w=(10,20,15,30,5)`, `I=(10,6,-6,4,-4,0)/95`, `E=190/95` | `0x3f`, `0`, `0`, `0`, `0` | All strict KCL/KVL/battery/balance/null-galv bits set; `-I5*w5` bug hides at `I5 = 0` |
| Kirchhoff 1845 unbalanced (`w2 = 21`, `denom = 3203`) | `w=(10,21,15,30,5)`, `I=(331,198,-195,133,-136,3)/3203`, `E=6406/3203` | `0x4f`, `0`, `0`, `-30`, `0` | Exact `-30/3203 V` wrong-Loop-2 discrepancy detected (`0x40`); `f64` gives false negative (`-1.11e-16`) |
| Arrow-transcription flip trap | Balanced bridge with `i2 = +6` (flipped B→C) | `0x11`, `0`, `240`, `240`, `-240` | Node C = `12/95 A != 0`; `kcl_ok = kvl_ok = bat_ok = 0` |
| Ohm single-loop reduction | `w=(2,3,2,3,5)`, `ib=4, i=(2,-2,2,-2,0)`, `rb=0, emf=10` | `0x3f`, `0`, `0`, `0`, `0` | Matches `contributions/ohm-source` `10/(2+3) = 2 A` |
| PR `#476` Finding #5: `w = (0,0,0,0,0)` | Vacuous zero resistors with Kirchhoff currents | `0x00`, `0`, `0`, `0`, `-180` | Strictly rejected (`valid_params = kcl = kvl = bal = 0`) |
| PR `#476` Finding #5: shorted `w5 = 0` | `w=(10,20,15,30,0)` with balanced currents | `0x00`, `0`, `0`, `0`, `0` | Strictly rejected by `ValidBridgeResistors5` |
| PR `#476` Finding #5: zero-current unbalanced | `i=(0,0,0,0,0,0)` on `w=(10,21,15,30,5)` | `0x00`, `0`, `0`, `0`, `0` | Strictly rejected (`ib == 0` violates `ValidBridgeParams`) |
| Zero-current balanced resistors | `i=(0,0,0,0,0,0)` on `w=(10,20,15,30,5)` | `0x10`, `0`, `0`, `0`, `0` | `balanced_rat = 1`, while `valid_params = kcl = kvl = strict_null_bal = 0` |
| Zero denominator | `denom = 0` with Kirchhoff balanced currents | `0x00`, `0`, `0`, `0`, `0` | Strictly rejected (`0 < denom` required) |
| `i32` wrap-to-zero `-2^32` | `i1=i5=-32768, w1=w5=65535, i3=2, w3=32768` | `0x43`, `-4294967296`, `-2147483646`, `2147418114`, `-2147483646` | Wrapping 32-bit Loop-1 KVL yields `0`; verified `i64` gives `-2^32` and rejects |
| `f64` `u32` ratio false positive | `w=(2^27+1, 2^27, 2^27+3, 2^27+2, 5)` | `0x03`, `134217729`, `-134217728`, `-134217728`, `268435458` | `f64` `(w1/w2 == w3/w4)` is `True`, exact `w1*w4 - w2*w3 = 2 != 0` (`balanced_rat = 0`) |

## Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames (`21,053,440` B input, `17,369,088` B output per trial; 1 warmup + 5 timed trials, full stdout & empty stderr validated outside timer). Float C baselines compiled with `-ffp-contract=off` evaluating rational currents `I_k = i_k / denom`, left-associated KCL/KVL sums, and direct `w1 / w2 == w3 / w4`. Peak RSS (`ru_maxrss` KiB) measured via minimal `fork()+execve()+wait4()` harness.

| Implementation | WSL2 Median | WSL2 M frames/s | WSL2 Peak RSS | Bare-Metal Median | Bare-Metal M frames/s | Bare-Metal Peak RSS | Mismatches / 65,792 |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Verified Rattle `kirchhoff_io.o3` (`o3=True, whole_program=True`)** | **14.567 ms** | **36.133** | **256 KiB** | **28.538 ms** | **18.443** | **192 KiB** | **0** |
| **Verified Rattle `kirchhoff_io` (`o3=False`)** | 29.958 ms | 17.569 | **256 KiB** | 34.786 ms | 15.131 | **192 KiB** | **0** |
| Unverified `gcc -O3` C (`i64`/`u64` exact stream) | 35.210 ms | 14.948 | 1,356 KiB | 18.427 ms | 28.563 | 1,448 KiB | 0 |
| Unverified `gcc -O2` C (`i64`/`u64` exact stream) | 17.284 ms | 30.453 | 1,356 KiB | 21.812 ms | 24.130 | 1,336 KiB | 0 |
| Unverified `gcc -O2` C (`i32`/`u32` wrapping stream) | 17.142 ms | 30.705 | 1,356 KiB | 26.082 ms | 20.180 | 1,336 KiB | **22,342** |
| Unverified `gcc -O2` C (`f32` IEEE-754) | 17.528 ms | 30.027 | 1,356 KiB | 22.582 ms | 23.308 | 1,336 KiB | **26,500** |
| Unverified `gcc -O2` C (`f64` IEEE-754) | 17.731 ms | 29.685 | 1,356 KiB | 28.469 ms | 18.488 | 1,444 KiB | **21,689** |
| Python `float` (in-process, 1x corpus, no IPC) | 46.998 ms | 1.400 | 52,140 KiB | 53.522 ms | 1.229 | 52,808 KiB | **21,689** |
| Python `Fraction` (in-process, 1x corpus, no IPC) | 820.165 ms | 0.080 | 67,976 KiB | 952.589 ms | 0.069 | 68,128 KiB | 0 |

Key observations:
- `o3=True, whole_program=True` yields `2.06x` (WSL2) / `1.22x` (bare-metal) verified speedup over `o3=False`, reaching `36.13 M frames/s` (WSL2, ahead of all C baselines) and `18.44 M frames/s` (bare-metal) while shrinking the ELF by `24.3%` (`63,528` vs `83,976` bytes) with byte-identical output.
- Zero-libc Rattle ELFs (`192–256 KiB`) use `5.3x`–`7.5x` less Peak RSS than dynamic glibc C binaries (`1,336–1,448 KiB`; `5.3x`–`7.0x` on `1,336–1,356 KiB` runs) and `204x`–`355x` less Peak RSS than Python (`52,140–68,128 KiB`).
- Naive 32-bit wrapping arithmetic (`22,342/65,792`), IEEE-754 `f32` (`26,500/65,792`), and IEEE-754 `f64` (`21,689/65,792`) have the stated numbers of mismatching output frames. The comparison includes residual fields, so a difference need not imply a wrong status. Specific decision errors include `f64` rejecting Kirchhoff's own 1845 `w2 = 21` (`denom = 3203`) bridge via `-1.11e-16` rounding error and falsely accepting `u32` `2^27` near-balanced bridges — while the verified dual-profile ELFs match exact `Fraction` on `65,792 / 65,792` frames.

## Seven `RattleTheorem` Negative Controls (All Exit 1, Pairwise Distinct)

| Control | Target File | Semantic Mutation | Exact Failure Location & Goal |
|---|---|---|---|
| `drop_valid_bridge_resistors` | `core/src/lib.rt` | Replaces `w1..w5 > 0` check with `true` (PR `#476` Finding #5) | `core/src/lib.rt:19` (`valid_bridge_resistors5`, `ValidBridgeResistors5`, counterexample `w = (0,0,0,0,0)`) |
| `allow_zero_excitation` | `core/src/lib.rt` | Drops `&& ib != 0` guard (zero-current unbalanced bridge) | `core/src/lib.rt:28` (`valid_bridge_params`, `ValidBridgeParams`, counterexample `ib = pos 0`) |
| `flip_loop2_galv_sign` | `core/src/lib.rt` | Flips `+ i5*w5` to `- i5*w5` in Loop 2 (Kirchhoff `-30/3203 V` bug) | `core/src/lib.rt:74` (`kvl_bridge_loop2_residual`, `kvl_loop2_res`) |
| `drop_kcl_node_check` | `core/src/lib.rt` | Drops `&& node_a == 0` from `strict_bridge_kcl` | `core/proofs/Lib.antt:1363` (`strict_bridge_kcl-returns`, missing `if-node_a-eq0`) |
| `swap_endian` | `core/src/lib.rt` | Swaps `b0` and `b1` in `decode_u16_le` | `core/src/lib.rt:239` (`decode_u16_le`, `u16_le`, counterexample `b0=1, b1=0`) |
| `status_truncated` | `app/src/main.rt` | Returns `Ok(())` on dangling partial frame | `app/proofs/Lib.antt:443` (`IsDone` vs `Truncated`) |
| `claim` | `app/proofs/Guarantee.antt` | Mutates `may_panic = false` to `true` | `app/proofs/Guarantee.antt:25` (`claim = refl`) |
