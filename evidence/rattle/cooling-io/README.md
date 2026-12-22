# Stage 3 Dual-Profile Evidence Bundle: `cooling_io` & `cooling_io.o3` (`Refs #27`)

Reproducible build, theorem, verdict, negative-control, dual-host replay, and Throughput + Peak RSS benchmark evidence for `kernel/cooling_io` (`cooling_io` at `o3=False` and `cooling_io.o3` at `o3=True, whole_program=True`), built against `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--no-fallback`, `--checked-logic`, `cacheHit = false` on all 8 project actions).

---

## 1. Key Cryptographic Digests & Binary Properties

| Artifact / Record | Size / Details | SHA-256 |
|---|---|---|
| Rattle compiler (`build/rattle`) | `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Shared `RattleTheorem` (`cooling_io.theorem` == `cooling_io.o3.theorem`) | Identical theorem artifact for both profiles | `43abce58b5b7e6f4f340c1d95d1e1ab4ecda234c4a90487e07c65809240fd71d` |
| `cooling_io.elf` (`o3=False`) | `83,816` B, `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x37d0`, mode `0644` | `385089dbba39aabbeddd8b3b570a363954d0128f6f71b144ed40932df67451e0` |
| `cooling_io_o3.elf` (`o3=True, whole_program=True`) | `63,520` B (`-24.2%`), `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x39b0`, mode `0644` | `4e94fd615162ecc1199f1ed8e218d8dca3519f412f13e2b32f1840df05d0a2a9` |
| `corpus_in` (`65,792` frames, `1,579,008` B) | 256 curated + 65,536 structured/seeded frames | `86f32c9f540531cf72fbbf204bb62069e7f9f69ada0c757e07f83a2ea329b4b6` |
| `corpus_out` (`65,792` frames, `2,171,136` B) | Independent `fractions.Fraction` oracle | `e922bf10eb012ce88bd517a6be7f3f0b91703a34c68b8404e6181cf96407fb19` |
| `witness_out` (`15` named witnesses, `495` B) | Historical, Error B/C, $T^4$, `u32`/`f64` witnesses | `1802526cab1debd24dff7c6c09a30795af4d977fcd7ae5c3e87f7d308749b3ee` |
| Dual-host replay `transcript` | Identical across both ELFs & both Linux hosts | `3f88b7428fba191e9ea8a16bd877b8f8190549d2632781fcb3da8d4b3627e049` |
| `NOTICE.txt` | Apache-2.0 Rattle stdlib notices | `54e4812610e1f54929f81c428c54b9867fbe464210d02a371d42ec5c5d4d67f1` |

Verify all 16 checksummed bundle files with `sha256sum -c SHA256SUMS`.

---

## 2. x86-64-v3 ISA Disassembly (`objdump -d`)

Both ELFs require an **x86-64-v3** Linux host (CPU flags `avx2`, `bmi1`, `bmi2`; gated by `replay_cooling_io.has_avx2()`). Splitting `objdump -d` disassembly lines on `"\t"` yields exact instruction counts:

- **`cooling_io.elf` (`o3=False`)**: `42` VEX instructions (`38` excluding `vzeroupper`), of which `5` are strictly-AVX2 (`vpbroadcastq` x1, `vpcmpeqq` x4; remaining `33` are AVX1 `vmovups` x29, `vmovmskpd` x4), plus `1` BMI1 (`tzcnt`) and `0` BMI2.
- **`cooling_io_o3.elf` (`o3=True, whole_program=True`)**: `89` VEX instructions (`84` excluding `vzeroupper`), of which `7` are strictly-AVX2 (`vpbroadcastq` x3, `vpcmpeqq` x4; remaining `77` are AVX1 `vmovups` x69, `vmovmskpd` x4, `vmovq` x2, `vpshufd` x2 on `%xmm`), plus `1` BMI1 (`tzcnt`) and `1` BMI2 (`mulx`).

---

## 3. Named Witnesses Verified on Both Live ELFs

All 15 named witnesses emit byte-identical output on `cooling_io.elf` and `cooling_io_o3.elf` across both hosts and match Python `fractions.Fraction`:

| Witness | Input `(t0, t1, t2, ta, kn, kd, T_K, Ta_K)` | `flags` | `d1_sq` vs `d0_d2` | `rad_num / rad_lim` (int K) | Notes |
|---|---|---|---|---|---|
| `minimal_geometric_4_2_1` | `(4, 2, 1, 0, 1, 2, 293, 283)` | `0x23` | `4 == 4` | `95,580,288 / 90,660,748` (`1.05x`) | `cooling-attack` §II minimal geometric witness |
| `newton_1701_table_192_96_48` | `(192, 96, 48, 0, 1, 2, 293, 283)` | `0x23` | `9,216 == 9,216` | `1.05x` | Newton (1701) pp. 824–827 printed $12 \cdot 2^{g-1}$ ($g=5,4,3$) |
| `linear_counterexample_4_2_0` | `(4, 2, 0, 0, 1, 2, 293, 283)` | `0x30` | `4` vs `0` | `1.05x` | Linear decay hits ambient (`d2 = 0`), fails `ValidExcessTriple` |
| `am_gm_positive_linear_5_3_1` | `(5, 3, 1, 0, 1, 2, 323, 283)` | `0x39` | `9 > 5` | `1.23x` | Positive linear -> `SubGeometric + Linear` (AM-GM) |
| `error_b_ambient_celsius_100_60_40` | `(100, 60, 40, 20, 1, 2, 373, 293)` | `0x23` | `1,600 == 1,600` | `1.49x` | Error B (`°C`): geometric above `Ta = 20` |
| `error_b_ambient_kelvin_373_333_313` | `(373, 333, 313, 293, 1, 2, 373, 293)` | `0x23` | `1,600 == 1,600` | `1.49x` | Error B (`+273 K`): byte-identical to Celsius |
| `error_b_unshifted_fails_100_60_40` | `(100, 60, 40, 0, 1, 2, 373, 293)` | `0x25` | `3,600 < 4,000` | `1.49x` | Forgetting `Ta = 20` breaks geometric -> Radiative |
| `iron_slab_1000c_radiative_29x` | `(1000, 482, 334, 10, 1, 100, 1273, 283)` | `0xa5` | `222,784 < 320,760` | `2,646,161,608 / 90,660,748` (`29.19x`) | RK4 iron slab (`h=10, dt=200 s`); `29.15x` at `283.15 K` |
| `error_c_euler_freeze_1_1_antimony` | `(904, 600, 505, 283, 1, 1, 904, 283)` | `0xc5` | `100,489 < 137,862` | `11.75x` | Sb `631 °C` (`11.74x` at `283.15 K`) + Euler `k*dt = 1` |
| `error_c_euler_oscillate_3_2_lead` | `(600, 505, 450, 283, 3, 2, 600, 283)` | `0xc5` | `49,284 < 52,939` | `4.29x` | Pb `327 °C` (`4.28x` at `283.15 K`) + Euler `k*dt = 3/2` |
| `error_c_euler_diverge_5_2_tin` | `(505, 400, 350, 283, 5, 2, 505, 283)` | `0xc5` | `13,689 < 14,874` | `2.91x` | Sn `232 °C` (`2.91x` at `283.15 K`) + Euler `k*dt = 5/2` |
| `u32_wrap_65536_and_1024k` | `(262144, 131072, 65536, 0, 1, 2, 2048, 1024)` | `0xa3` | `17,179,869,184` | `16,106,127,360 / 4,294,967,296` (`3.75x`) | Both `65536^2` and `4 * 1024^3` wrap modulo `2^32` in `u32` |
| `cassini_f45_f44_f43_radiative_f64_trap` | `(F45, F44, F43, 0, 1, 2, 505, 283)` | `0xa5` | `d0*d2 - d1^2 = +1` | `2.91x` | Exact Radiative; IEEE-754 `f64` misclassifies as Geometric |
| `cassini_f46_f45_f44_subgeo_f64_trap` | `(F46, F45, F44, 0, 1, 2, 505, 283)` | `0xa9` | `d1^2 - d0*d2 = +1` | `2.91x` | Exact SubGeometric; IEEE-754 `f64` misclassifies as Geometric |
| `am_gm_2pow28_f64_violation` | `(2^28+2, 2^28+1, 2^28, 0, 1, 2, 323, 283)` | `0x39` | `d1^2 - d0*d2 = +1` | `1.23x` | Exact `SubGeo + Linear`; `f64` outputs `Geo + Linear` (violates AM-GM!) |

---

## 4. Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames/trial (`12,632,064 B -> 17,369,088 B`, 5 timed trials after warmup; Python references run 1x corpus = `65,792` frames, 5 trials for `float`, 3 for `Fraction`). Full stdout bytes (including exact expected faulty streams for `u32`/`f32`/`f64`) and empty stderr are verified on warmup and every trial outside the timer. Peak RSS is measured via a compiled `fork+execve+wait4` `ru_maxrss` C harness (eliminating Python's parent RSS floor). All ratios are rounded with `ROUND_HALF_UP`.

### Host A — WSL2 x86-64-v3 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `cooling_io.o3` (`o3=True, whole_program=True`, proved)** | **14.706** | **35.790** | **256** | **0** |
| Rattle `cooling_io` (`o3=False`, proved) | 22.646 | 23.242 | 256 | 0 |
| C `gcc -O2` exact `u64` | 12.043 | 43.705 | 1,352 | 0 |
| C `gcc -O3` exact `u64` | 10.815 | 48.668 | 1,352 | 0 |
| C `gcc -O2` naive wrapping `u32` | 12.473 | 42.197 | 1,352 | **61,525** (`25,330` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 18.452 | 28.525 | 1,352 | **27,485** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 13.989 | 37.624 | 1,352 | **9,986** |
| Python `float` (`f64`, in-process, `65,792` frames) | 32.618 | 2.0171 | 45,280 | **9,986** |
| Python `fractions.Fraction` (in-process, `65,792` frames) | 184.222 | 0.35713 | 59,392 | 0 |

- **WSL2 summary**: `cooling_io.o3` delivers **`1.54x`** speedup over `cooling_io` (`o3=False`) while keeping identical `256 KiB` Peak RSS (`5.3x` lower than `gcc -O2`/`-O3` at `1,352 KiB`, `176.9x` lower than Python `float`, `232.0x` lower than Python `Fraction`). Relative to unverified C exact `u64`, `cooling_io.o3` reaches `0.82x` of `gcc -O2` and `0.74x` of `gcc -O3`, while running `17.7x` faster than Python `float` and `100.2x` faster than Python `Fraction`.

### Host B — Bare-Metal Linux x86-64-v3 (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `cooling_io.o3` (`o3=True, whole_program=True`, proved)** | **17.007** | **30.949** | **192** | **0** |
| Rattle `cooling_io` (`o3=False`, proved) | 29.189 | 18.032 | 192 | 0 |
| C `gcc -O2` exact `u64` | 17.274 | 30.470 | 1,336 | 0 |
| C `gcc -O3` exact `u64` | 16.987 | 30.985 | 1,512 | 0 |
| C `gcc -O2` naive wrapping `u32` | 18.261 | 28.822 | 1,336 | **61,525** (`25,330` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 25.376 | 20.741 | 1,512 | **27,485** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 15.704 | 33.516 | 1,512 | **9,986** |
| Python `float` (`f64`, in-process, `65,792` frames) | 37.851 | 1.7382 | 45,036 | **9,986** |
| Python `fractions.Fraction` (in-process, `65,792` frames) | 209.928 | 0.31340 | 59,376 | 0 |

- **Bare-metal summary**: `cooling_io.o3` delivers **`1.72x`** speedup over `cooling_io` (`o3=False`) at `192 KiB` Peak RSS (`7.0x` lower than `gcc -O2` at `1,336 KiB`, `7.9x` lower than `gcc -O3` at `1,512 KiB`, `234.6x` lower than Python `float`, `309.3x` lower than Python `Fraction`). Against unverified C exact `u64`, `cooling_io.o3` matches `gcc -O2` (`1.02x`) and ties `gcc -O3` (`1.00x`, `30.949` vs `30.985 M frames/s`), while running `17.8x` faster than Python `float` and `98.8x` faster than Python `Fraction`.

---

## 5. Eight Mutually Distinct `RattleTheorem` Negative Controls

Every control fails specifically inside `RattleTheorem` (exit `1`) on its exact file, line, and proof goal (`tests/test_cooling_io.py` enforces all `8 x 7 = 56` pairwise cross-swaps plus altered-line/goal rejections):

1. `allow_zero_d2_geometric.txt`: relaxes `ta < t2` to `ta <= t2` -> fails `core/src/lib.rt:30:1`, `goal returns, line 36` (`valid_excess_triple`).
2. `drop_ambient_subtraction.txt`: skips subtracting `ta` in `is_geometric_above_ambient` (Error B) -> fails `core/src/lib.rt:42:1`, `goal returns, line 52`.
3. `flip_radiative_inequality.txt`: reverses `<` in `is_radiative_above_ambient` -> fails `core/src/lib.rt:61:1`, `goal returns, line 74`.
4. `relax_euler_monotone_to_1.txt`: relaxes `k_num < k_den` to `k_num <= k_den` (Error C instant freeze) -> fails `core/src/lib.rt:119:1`, `goal returns, line 125` (`is_euler_monotone`).
5. `wrong_rad_limit_coeff.txt`: corrupts `4 * ta^3` to `2 * ta^3` -> fails `core/src/lib.rt:155:1`, `goal returns, line 159` (`rad_small_excess_u64`).
6. `swap_endian.txt`: swaps bytes in `decode_u16_le` -> fails `core/src/lib.rt:233:1`, `goal returns, line 236` with explicit counterexample `b0 = 1, b1 = 0`.
7. `status_truncated.txt`: returns `Ok(())` instead of `Err(1)` on trailing truncated bytes -> fails `app/proofs/Lib.antt:398:37` (`result-Result-make-Ok` vs `IsDone`).
8. `claim.txt`: flips `may_panic = false` to `may_panic = true` -> fails `app/proofs/Guarantee.antt:25:9` (`claim = refl`, `true` expected vs `false` found).
