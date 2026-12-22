# Stage 3 Dual-Profile Evidence Bundle: `newton_io` & `newton_io.o3` (`Refs #8`)

Reproducible build, theorem, verdict, 9-control rejection, dual-host replay, and Throughput + Peak RSS benchmark evidence for `kernel/newton_io` (`newton_io` at `o3=False` and `newton_io.o3` at `o3=True, whole_program=True`), built against `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--no-fallback`, `--checked-logic`, `cacheHit = false` on all 8 project actions).

---

## 1. Key Cryptographic Digests & Binary Properties

| Artifact / Record | Size / Details | SHA-256 |
|---|---|---|
| Rattle compiler (`build/rattle`) | `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Shared `RattleTheorem` (`newton_io.theorem` == `newton_io.o3.theorem`) | Identical theorem artifact for both profiles | `83f896493f02669ea643d996f5e91382960ca5d9dd7606b00670730516222586` |
| `newton_io.elf` (`o3=False`) | `83,816` B, `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x3800`, mode `0644` | `9ee786d0ca3a3c21fcdcd1755fd07132bf06d463ceb04011a67d048845e026b5` |
| `newton_io_o3.elf` (`o3=True, whole_program=True`) | `63,520` B (`-24.2%`), `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x3990`, mode `0644` | `33f5bbae04c9b4e964977313d89cfced7b76b44a8892f0e3231e4306d111a9cd` |
| `corpus_in` (`65,792` frames, `921,088` B) | 256 curated + 16,384 structured + 49,152 seeded frames | `2a033f59bd9d3f181add58df949ff04e5571e15ce8826df44d1f790b0bfb36ac` |
| `corpus_out` (`65,792` frames, `2,171,136` B) | Independent exact-integer oracle | `cc3efadfd99d1740390d67d44036c456bb7a6159d1fa69f59238b3efbf54f703` |
| `witness_out` (`14` named witnesses, `462` B) | Principia Corollary I, `initial-rest`, `i32`/`u32`/`f32`/`f64` | `d284ab62a43a4da0a6a843907b49ee0de4d57d9c98c10eaab8bf6d4c78e1faee` |
| Dual-host replay `transcript` | Identical across both ELFs & both Linux hosts | `7b4c377e0e88d08adbde1789dfda2ba3786f32548da5125b2bbc767624f8e3a5` |
| `NOTICE.txt` | Apache-2.0 Rattle stdlib notices | `669e6e29af048636c311d2063c71253886c74c0ee048d8e16ef54bf4b41e0b58` |

Verify all 17 checksummed bundle files with `sha256sum -c SHA256SUMS`.

---

## 2. x86-64-v3 ISA Disassembly (`objdump -d`)

Both ELFs require an **x86-64-v3** Linux host (CPU flags `avx2`, `bmi1`, `bmi2`; gated by `replay_newton_io.has_avx2()`). Splitting `objdump -d` disassembly lines on `"\t"` yields exact instruction counts:

- **`newton_io.elf` (`o3=False`)**: `42` VEX instructions (`38` excluding `vzeroupper`), of which `5` are strictly-AVX2 (`vpbroadcastq` x1, `vpcmpeqq` x4; remaining `33` are AVX1 `vmovups` x29, `vmovmskpd` x4), plus `1` BMI1 (`tzcnt`) and `0` BMI2.
- **`newton_io_o3.elf` (`o3=True, whole_program=True`)**: `85` VEX instructions (`80` excluding `vzeroupper`), of which `7` are strictly-AVX2 (`vpbroadcastq` x3, `vpcmpeqq` x4; remaining `73` are AVX1 `vmovups` x65, `vmovmskpd` x4, `vmovq` x2, `vpshufd` x2), plus `1` BMI1 (`tzcnt`) and `1` BMI2 (`mulx`).

---

## 3. Named Witnesses Verified on Both Live ELFs

All 14 named witnesses emit byte-identical output on `newton_io.elf` and `newton_io_o3.elf` across both hosts and match the independent exact-integer oracle (and every claimed `u32`/`f32`/`f64` failure below is mechanically enforced in `replay_newton_io.check_witnesses`):

| Witness | Input `(vx, vy, wx, wy, ux, uy, t)` | `flags` | `res_norm_sq` | `diff_norm_sq` | `cross_sq` | `drift_gap_sq` | Notes |
|---|---|---|---:|---:|---:|---:|---|
| `principia_3_4_5_orthogonal` | `(3, 0, 0, 4, 0, 0, 1)` | `0xe3` | `25` | `25` | `144` | `0` | `motte-corollary-i.json` orthogonal 3-4-5 (`25 < 49`, CCW) |
| `latin_editions_oblique_29_ne_17` | `(3, 0, 2, 2, 0, 0, 1)` | `0xe5` | `29` | `5` | `36` | `0` | `latin-editions.json` oblique (`29 != 17 = 3^2 + 8`, acute) |
| `opposing_cancellation_3_neg3` | `(3, 0, -3, 0, 0, 0, 1)` | `0xd9` | `0` | `36` | `0` | `0` | Opposing collinear cancellation (`0 < 36`, sets `STRICT_SCALAR_GAP`) |
| `codirectional_sharp_triangle` | `(3, 4, 6, 8, 0, 0, 1)` | `0x55` | `225` | `25` | `0` | `0` | Co-directional rays (`15 == 5 + 10`, clears `STRICT_SCALAR_GAP`) |
| `initial_rest_counterexample_u10` | `(2, 0, 0, 4, 1, 0, 1)` | `0xa3` | `20` | `20` | `64` | `1` | `initial-rest.json` §III (`u=(1,0)` clears `INITIAL_REST`, drift error `1`) |
| `clockwise_obtuse_abdc` | `(4, 0, -1, -3, 0, 0, 2)` | `0xc9` | `18` | `34` | `144` | `0` | Clockwise (`cross=-12 < 0`, clears `CCW`), obtuse (`dot=-4 < 0`) |
| `i32_overflow_boundary_neg32768` | `(-32768, -32768, 0, 0, 0, 0, 1)` | `0x53` | `2,147,483,648` | `2,147,483,648` | `0` | `0` | Exact `i32::MAX + 1 = 2^31` overflow boundary for single `i16` vector |
| `u32_wrap_zero_double_min` | `(-32768, -32768, -32768, -32768, 0, 0, 1)` | `0x55` | `8,589,934,592` | `0` | `0` | `0` | `2^33` wraps to `0` in `u32` AND `dot = 2^31` flips `ACUTE -> OBTUSE` (`0xd9`)! |
| `max_cross_sq_and_drift_u64` | `(-32768, 32767, -32768, -32768, -32768, -32768, 32767)` | `0xa5` | `4,294,967,297` | `4,294,836,225` | `4,611,545,282,012,774,400` | `2,305,702,273,872,822,272` | Upper `i16` corner: `cross_sq < 2^62`, `drift_gap_sq < 2^61` (exact `u64` safe) |
| `f64_near_collinear_cancellation` | `(32767, 1, 32766, 1, 0, 0, 1)` | `0xe5` | `4,294,574,093` | `1` | `1` | `0` | `cross = 1 != 0` sets `STRICT_SCALAR_GAP`, while IEEE-754 `f64` returns `0x65` (clears gap!) |
| `f64_near_collinear_large_diag` | `(32767, 32766, 32766, 32765, 0, 0, 1)` | `0xc5` | `8,588,886,050` | `2` | `1` | `0` | `cross = -1 != 0`: IEEE-754 `f64` returns `0x45` (clears gap!) and `f32` returns `0x55` (false collinear!) |
| `f32_dot_false_orthogonality` | `(16385, 16384, 16385, -16386, 0, 0, 1)` | `0xc5` | `1,073,872,904` | `1,073,872,900` | `288,300,751,338,602,500` | `0` | Exact `dot = +1` (`ACUTE`), while IEEE-754 `f32` rounds `16385^2` to `268,468,224` -> `dot == 0` (`0xc3`, false `ORTHOGONAL`!) |
| `zero_duration_rejected` | `(3, 0, 0, 4, 0, 0, 0)` | `0x00` | `0` | `0` | `0` | `0` | Rejects zero duration `t = 0` |
| `negative_duration_rejected` | `(3, 0, 0, 4, 0, 0, -5)` | `0x00` | `0` | `0` | `0` | `0` | Rejects negative duration `t = -5` |

---

## 4. Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames/trial (`7,368,704 B -> 17,369,088 B`, 5 timed trials after warmup; Python references run 1x corpus = `65,792` frames, 5 timed trials). Full stdout bytes (including exact expected faulty streams for `u32`/`f32`/`f64`) and empty stderr are verified on warmup and every trial outside the timer. Peak RSS for ALL binaries and isolated Python workers is measured via a compiled `fork+execve+wait4` `ru_maxrss` C harness (eliminating parent Python's RSS high-water floor). All ratios are rounded with `ROUND_HALF_UP`.

### Host A — WSL2 x86-64-v3 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `newton_io.o3` (`o3=True, whole_program=True`, proved)** | **18.008** | **29.229** | **256** | **0** |
| Rattle `newton_io` (`o3=False`, proved) | 22.955 | 22.930 | 256 | 0 |
| C `gcc -O2` exact `i64`/`u64` | 16.141 | 32.608 | 1,356 | 0 |
| C `gcc -O3` exact `i64`/`u64` | 12.715 | 41.394 | 1,356 | 0 |
| C `gcc -O2` naive wrapping `u32`/`i32` | 16.061 | 32.771 | 1,356 | **50,507** (`1` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 18.415 | 28.582 | 1,356 | **5,161** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 15.457 | 34.052 | 1,356 | **3,847** |
| Python `float` (`f64`, isolated child, `65,792` frames) | 35.287 | 1.86449 | 58,568 | **3,847** |
| Python exact `int` oracle (isolated child, `65,792` frames) | 59.475 | 1.10622 | 58,692 | 0 |

- **WSL2 summary**: `newton_io.o3` delivers **`1.27x`** speedup over `newton_io` (`o3=False`) at identical `256 KiB` Peak RSS (`5.3x` lower than `gcc -O2` and `gcc -O3` at `1,356 KiB`, `228.8x` lower than Python `float`, `229.3x` lower than Python exact `int`). Relative to unverified C exact `i64`/`u64`, `newton_io.o3` achieves `0.90x` of `gcc -O2` and `0.71x` of `gcc -O3` (`min 13.963 ms`, `max 18.234 ms` vs `gcc -O3` `min 11.150 ms`, `max 16.498 ms`), while running `15.7x` faster than Python `float` and `26.4x` faster than Python exact `int`.

### Host B — Bare-Metal Linux x86-64-v3 (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `newton_io.o3` (`o3=True, whole_program=True`, proved)** | **20.045** | **26.257** | **384** | **0** |
| Rattle `newton_io` (`o3=False`, proved) | 21.170 | 24.862 | 384 | 0 |
| C `gcc -O2` exact `i64`/`u64` | 19.622 | 26.824 | 1,512 | 0 |
| C `gcc -O3` exact `i64`/`u64` | 17.301 | 30.423 | 1,448 | 0 |
| C `gcc -O2` naive wrapping `u32`/`i32` | 20.370 | 25.839 | 1,448 | **50,507** (`1` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 21.278 | 24.736 | 1,512 | **5,161** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 19.685 | 26.738 | 1,448 | **3,847** |
| Python `float` (`f64`, isolated child, `65,792` frames) | 35.871 | 1.83414 | 58,556 | **3,847** |
| Python exact `int` oracle (isolated child, `65,792` frames) | 58.397 | 1.12663 | 58,848 | 0 |

- **Bare-metal summary**: `newton_io.o3` delivers **`1.06x`** speedup over `newton_io` (`o3=False`) at `384 KiB` Peak RSS (`3.9x` lower than `gcc -O2` at `1,512 KiB`, `3.8x` lower than `gcc -O3` at `1,448 KiB`, `152.5x` lower than Python `float`, `153.3x` lower than Python exact `int`). Relative to unverified C exact `i64`/`u64`, `newton_io.o3` achieves `0.98x` of `gcc -O2` and `0.86x` of `gcc -O3` (`min 19.240 ms`, `max 25.023 ms` vs `gcc -O3` `min 12.039 ms`, `max 22.061 ms`), while running `14.3x` faster than Python `float` and `23.3x` faster than Python exact `int`.

---

## 5. Nine Mutually Distinct `RattleTheorem` Negative Controls

Every control fails specifically inside `RattleTheorem` (exit `1`) on its exact file, line, and proof goal (`tests/test_newton_io.py` enforces all `9 x 8 = 72` pairwise cross-swaps plus altered-line/goal rejections):

1. `allow_nonpos_duration.txt`: relaxes `t > 0` to `t >= 0` in `valid_duration` -> fails `core/src/lib.rt:90:1`, `goal returns, line 96` (`valid_duration`).
2. `drop_cross_term_cosines.txt`: removes `+ 2 * dot_product(vx, vy, wx, wy)` in `resultant_norm_sq` -> fails `core/src/lib.rt:72:1`, `goal returns, line 75` (`resultant_norm_sq`).
3. `swap_sum_diff_sign.txt`: flips `- 2 * dot_product(...)` to `+ 2 * dot_product(...)` in `diff_norm_sq` -> fails `core/src/lib.rt:82:1`, `goal returns, line 85` (`diff_norm_sq`).
4. `i32_overflow_narrow.txt`: narrows `norm_sq` internal arithmetic to `i32` while keeping `-> i64` -> fails `core/src/lib.rt:36:1`, `goal overflow_add-result, line 41` (`InRange (int_sort i32)`, catching `(-32768)^2 + (-32768)^2 = 2^31`).
5. `wrong_initial_rest_drop_uy.txt`: omits `&& uy == 0` in `is_initial_rest` -> fails `core/src/lib.rt:161:1`, `goal returns, line 167` with explicit counterexample `known.args.uy = pos 1`.
6. `wrong_scalar_gap_drop_obtuse.txt`: omits `|| dot_product(...) < 0` in `strict_scalar_add_gap` -> fails `core/src/lib.rt:174:1`, `goal returns, line 180` (`strict_scalar_add_gap`).
7. `swap_endian.txt`: swaps bytes in `decode_u16_le` -> fails `core/src/lib.rt:267:1`, `goal returns, line 270` with explicit counterexample `b0 = 1, b1 = 0`.
8. `status_truncated.txt`: returns `Ok(())` instead of `Err(1)` on trailing truncated bytes -> fails `app/proofs/Lib.antt:353:37` (`result-Result-make-Ok` vs `IsDone`).
9. `claim.txt`: flips `may_panic = false` to `may_panic = true` in `Guarantee.antt` -> fails `app/proofs/Guarantee.antt:25:9` (`claim = refl`, `true` expected vs `false` found).

---

## 6. Provenance, TCB Caveats, & AI-Assistance Disclosure

- **Primary sources**: I. Newton, *Philosophiae Naturalis Principia Mathematica* (Latin 1687 pp. 13–14, 1713 p. 13, 1726 pp. 14–15, cyclic `ABDC`), A. Motte English translation (1729, Vol. 1, p. 21, Pl. I, Fig. I), and merged `contributions/newton-source/{latin-editions,latin-1687-premises,motte-corollary-i,initial-rest,rattle-parallelogram-kernel}.json` (Featured Task `#8`). Zero edits to existing `kernel/newton/`.
- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and x86-64-v3 host hardware. The formal proof covers exact 2D signed integer vector composition, inertial linear superposition, initial-rest drift, and the 14-byte -> 33-byte streaming I/O protocol; nonlinear drag (e.g., quadratic drag), anisotropic resistance, continuous non-collinear force histories (`latin-1687-premises.json`), relativistic velocity composition, and non-x86-64 architectures lie outside the proved scope.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent exact-integer replay on two x86-64-v3 Linux hosts, and 9 negative controls.
