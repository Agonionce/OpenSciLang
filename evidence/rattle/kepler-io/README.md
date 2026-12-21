# Stage 3 Dual-Profile Evidence Bundle: `kepler_io` & `kepler_io.o3` (`Refs #26`)

Machine-checked Stage 3 evidence for **Kepler's Harmonic Third Law (`T^2 / a^3 = const`)**, compiled from identical Rattle source (`kernel/kepler_io/`), anti-cheating `native.Rat` specifications, and zero-axiom AnTT proofs under `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--define=checked=off --incompatible_strict_action_env --sandbox_default_allow_network=false`).

## Artifact Manifest & Key Cryptographic Digests

| Artifact / Pin | Size / Entry | SHA-256 |
|---|---|---|
| Rattle compiler (`build/rattle`) | `rattle@3237c149` | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Shared `RattleTheorem` (`kepler_io` & `kepler_io.o3`) | identical across both profiles | `7c1f0adb5ea19248c4da87da4510a33bbd1f2447799be24e9ca8c51db9623836` |
| `kepler_io.elf` (`o3=False`, `proved=True`, `fallback=False`) | `83,880` B · `0x38b0` · `ET_DYN` · `0 PT_INTERP` | `1e9ade9552b3e807d04ec4b0223a41bb6ded74a4c7f0944d1de32fa1d9834022` |
| `kepler_io_o3.elf` (`o3=True`, `whole_program=True`) | `63,520` B · `0x3b50` · `ET_DYN` · `0 PT_INTERP` | `ade2f8a60aa06f32aa5236da272f1d0244b031ff928aae36848bab084ccf8085` |
| 65,792-frame corpus input (`789,504` B) | `256` curated + `65,536` stress | `00c4a384883f61753abdad68854a393c22401bf125196739ebbbc18eb14b5597` |
| 65,792-frame corpus exact output (`1,644,800` B) | Python `Fraction` oracle match | `06e760b3396b4faa57d8315030bf620611fca2df0b72541d7dbb534627212b71` |
| 14-witness batch output (`350` B) | historical + failure witnesses | `6ba25c313ee11610ea0ec519e09cc2579563779c53cdcfadf5b862f3414dd383` |
| Dual-host replay transcript (`WSL2` == `bare-metal`) | byte-identical scalar == O3 | `2b1082668f62dbe3ab92fa015d487c743cf40856fffabc770bc554888d721a74` |

- **x86-64-v3 ISA Footprint (`objdump -d`)**:
  - `kepler_io.elf` (`o3=False`): `42` VEX instructions (`38` excluding `4` `vzeroupper`), including `5` strictly-AVX2 256-bit integer instructions (`1` `vpbroadcastq`, `4` `vpcmpeqq` on `%ymm`) plus `1` BMI1 (`tzcnt`).
  - `kepler_io_o3.elf` (`o3=True, whole_program=True`): `85` VEX instructions (`80` excluding `5` `vzeroupper`), including `7` strictly-AVX2 256-bit integer instructions (`3` `vpbroadcastq`, `4` `vpcmpeqq` on `%ymm`) plus `1` BMI1 (`tzcnt`) and `1` BMI2 (`mulx`).
  - Live execution is gated on `{"avx2", "bmi1", "bmi2"}` in `/proc/cpuinfo`.
- **Fresh Action Chain (`actions.selected.json`)**: all `8` project actions (`core` theorem/typing, scalar theorem/verdict/publish, O3 whole-program theorem/verdict/publish) have `cacheHit = false`, `exitCode = 0`, `--no-fallback`, and `--checked-logic`; `kepler_io.o3` adds `-O3 --whole-program`.
- **Attribution**: Apache-2.0 runtime attribution for `anthropics/rattle` is recorded in [`NOTICE.txt`](./NOTICE.txt) and hashed in [`SHA256SUMS`](./SHA256SUMS).

## Astronomical Catalogs & Named Witnesses (Verified Live on Both ELFs)

| Catalog / Witness | Pairs / Inputs `(t1, a1, t2, a2)` | Exact Result (`flags`) | Notes |
|---|---|---|---|
| Kepler (1619) *Harmonices Mundi* Item XI | `(27, 9, 8, 4)` | `0x0f`, `c1 = c2 = 46,656` | Exact integer ratio from Lib. V, Cap. III, Item XI (`K1 = K2 = 1`) |
| Saturn–Earth (modern JPL Table 1, `0.01 yr, 0.005 AU`) | `(2945, 1907, 100, 200)` | `0x6d`, `diff = 33,303,570,000` | Passes `0.50%` & `1.00%`; flags `u32` cube overflow (`1907 >= 1626`) |
| Classical 6 Planets (Mercury–Saturn, modern JPL Table 1, `0.01 yr, 0.005 AU`) | `15` pairs (`Mercury..Saturn`) | `7/15` ≤ `0.50%`, `11/15` ≤ `1.00%` | All `5` Saturn pairs flag `u32` overflow; 4 Mercury/Venus cross-pairs reach `1.11%–1.27%` from coarse `0.01 yr` rounding |
| Inner Terrestrial Planets (modern JPL Table 1, `0.25 d, mAU`) | `6` pairs (`Mercury..Mars`) | `6/6` ≤ `0.50%` (`6/6` ≤ `1.00%`) | Finer `0.25 d` resolution eliminates coarse Mercury/Venus quantization |
| Outer Giant Planets (modern JPL Table 1, `0.05 yr, 0.02 AU`) | `6` pairs (`Jupiter..Neptune`, Uranus `a = 959`) | `6/6` ≤ `0.50%` (`6/6` ≤ `1.00%`) | Includes Jupiter `(237, 260)` vs Neptune `(3296, 1503)` (`0x1d`) |
| Galilean Moons of Jupiter (`0.01 d, 10^3 km`) | `6` pairs (`Io..Callisto`) | `6/6` ≤ `0.50%` (`6/6` ≤ `1.00%`) | All `3` Callisto (`a = 1883`) pairs set the cube-overflow bit `0x40`. Ganymede–Callisto gives `0x6d` since `715² × 1883³ = 3413210269544075` exceeds `1669² × 1070³ = 3412432004123000` |
| TRAPPIST-1 Exoplanets (`0.01 d, 5e-5 AU`) | `21` pairs (`b..h`) | `20/21` ≤ `0.50%`, `21/21` ≤ `1.00%` | Includes TRAPPIST-1 e–f `(610, 585, 921, 770)` (`0x2d`) |
| Cross-Body Earth–Moon | `(1461, 1000, 109, 3)` | `0x11` (`safe + lt` only) | Rejects different central mass (`Sun` vs `Earth`) |
| 75-bit Uranus–Neptune (`days, mAU`) | `(30687, 19189, 60190, 30070)` | `0x00` (`c1 = c2 = 0`) | Uranus `(30687 d, 19189 mAU)` vs Neptune `(60190 d, 30070 mAU)`; both cross-products are `75` bits (`> 2^64`) and rejected outside safe `u64` box |
| Zero-Input Vacuity | `(0, 0, 1461, 1000)` | `0x00` | Zero period / semi-major axis rejected |
| `u32` Cube Boundary `1625` vs `1626` | `(100,1625,100,1625)` vs `(100,1626,100,1625)` | `0x0f` vs `0x5d` | Exact boundary `1625^3 <= 2^32 - 1 < 1626^3` |
| `f64` 0.50% Boundary | `(201, 201, 200, 200)` | `0x1d` (`tol200 = 1`) | Exact `|K2 - K1| = K1/200` in `ℚ`; IEEE-754 `f64` returns FALSE |
| `f64` 1.00% Boundary | `(101, 101, 100, 100)` | `0x19` (`tol100 = 1`) | Exact `|K2 - K1| = K1/100` in `ℚ`; IEEE-754 `f64` returns FALSE |
| `f32` Exact Boundary | `(125, 175, 343, 343)` | `0x0f` (`exact = 1`) | Exact `K1 = K2 = 1/343` in `ℚ`; IEEE-754 `f32` returns FALSE |

Corpus breakdown (`65,792` frames): `57,590` in-box (`8,202` rejected out-of-box/zero), `8,257` exact, `20,057` within `0.50%`, `30,386` within `1.00%`, `23,250` `K1 < K2`, `26,083` `K2 < K1`, `20,128` triggering `u32` cube overflow (`a >= 1626`). All `11` truncation lengths (`1..11`, standalone and prefixed) exited `1`, odd-chunk OS pipes matched byte-for-byte, and `/dev/full` exited `2` on both ELFs.

## Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames/trial (`6,316,032` B stdin → `13,158,400` B stdout), `5` timed trials + `1` warmup; full stdout bytes and empty stderr verified outside the timer on every trial. Peak RSS measured via `fork + execve + wait4` (`ru_maxrss` KiB); RSS ratios rounded to 1 decimal place using standard half-up rounding (`ROUND_HALF_UP`). Python rows run `1x` (`65,792` frames) in-process with isolated child RSS measurement. IEEE-754 `f32`/`f64` C baselines compiled with `-ffp-contract=off`.

### Host 1 — WSL2 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | RSS vs Rattle O3 | Mismatches / 65,792 |
|---|---:|---:|---:|---:|---:|
| **Rattle `kepler_io.o3` (`o3=True, whole_program=True`)** | **17.303** | **30.419** | **256** | **1.0x** | **0** |
| Rattle `kepler_io` (`o3=False`) | 22.944 | 22.940 | 256 | 1.0x | 0 |
| `gcc -O2` C (`u64` exact stream) | 16.472 | 31.953 | 1,352 | 5.3x | 0 |
| `gcc -O3` C (`u64` exact stream) | 11.636 | 45.235 | 1,352 | 5.3x | 0 |
| `gcc -O2` C (`u32` wrapping stream) | 17.169 | 30.655 | 1,352 | 5.3x | 57,288 (44,224 flags) |
| `gcc -O2 -ffp-contract=off` C (`f32`) | 17.699 | 29.738 | 1,352 | 5.3x | 5,829 |
| `gcc -O2 -ffp-contract=off` C (`f64`) | 16.721 | 31.478 | 1,352 | 5.3x | 4,369 |
| Python `f64` (in-process, `1x` corpus) | 20.987 | 3.1349 | 36,868 | 144.0x | 4,369 |
| Python `Fraction` (in-process, `1x` corpus) | 227.665 | 0.2890 | 49,208 | 192.2x | 0 |

### Host 2 — Bare-Metal x86-64 Linux (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | RSS vs Rattle O3 | Mismatches / 65,792 |
|---|---:|---:|---:|---:|---:|
| **Rattle `kepler_io.o3` (`o3=True, whole_program=True`)** | **18.036** | **29.182** | **192** | **1.0x** | **0** |
| Rattle `kepler_io` (`o3=False`) | 23.799 | 22.116 | 192 | 1.0x | 0 |
| `gcc -O2` C (`u64` exact stream) | 20.900 | 25.184 | 1,508 | 7.9x | 0 |
| `gcc -O3` C (`u64` exact stream) | 15.686 | 33.553 | 1,336 | 7.0x | 0 |
| `gcc -O2` C (`u32` wrapping stream) | 18.517 | 28.424 | 1,336 | 7.0x | 57,288 (44,224 flags) |
| `gcc -O2 -ffp-contract=off` C (`f32`) | 18.213 | 28.900 | 1,336 | 7.0x | 5,829 |
| `gcc -O2 -ffp-contract=off` C (`f64`) | 16.562 | 31.780 | 1,336 | 7.0x | 4,369 |
| Python `f64` (in-process, `1x` corpus) | 23.629 | 2.7844 | 37,060 | 193.0x | 4,369 |
| Python `Fraction` (in-process, `1x` corpus) | 253.796 | 0.2592 | 49,116 | 255.8x | 0 |

**Summary**: `kepler_io.o3` speeds up `kepler_io` by **1.33x** on WSL2 (`30.419` vs `22.940` M frames/s) and **1.32x** on bare-metal (`29.182` vs `22.116` M frames/s). Relative to exact `u64` C streams, `kepler_io.o3` is within 5% of `gcc -O2` on WSL2 (`30.419` vs `31.953` M frames/s) and ahead of `gcc -O2` on bare-metal (`29.182` vs `25.184` M frames/s), while `gcc -O3` remains faster on both hosts (`45.235` M frames/s on WSL2; `33.553` M frames/s on bare-metal). Across both hosts, the proved static ELFs run with **0 mismatches** (vs `4,369` for `f64`, `5,829` for `f32`, and `57,288` for wrapping `u32`), **5.3x–7.9x lower Peak RSS** than dynamic glibc C (`1,336–1,508` KiB), and **144.0x–255.8x lower Peak RSS** than Python (`36,868–49,208` KiB).

## 8 Paired `RattleTheorem` Negative Controls (All Exit 1, Mutually Distinct)

| Control Log | Fault Injected | Failing `RattleTheorem` Target & Goal |
|---|---|---|
| `drop_positivity_guard.txt` | Remove `a1 > 0` in `safe_kepler_u64` | `openscilang_kepler_core` · `safe_kepler_u64` (`lib.rt:20:1`, `goal returns, line 27`) |
| `drop_domain_cap.txt` | Remove `a ≤ A_MAX` from `kepler_cross_term` `requires` | `openscilang_kepler_core` · `kepler_cross_term` (`lib.rt:33:1`, `goal overflow_mul-result, line 42`) |
| `swap_cross_product.txt` | Compute `t1^2*a1^3 == t2^2*a2^3` in `kepler_safe_exact` | `openscilang_kepler_core` · `kepler_safe_exact` (`lib.rt:47:1`, `goal returns, line 59`) |
| `relax_tolerance_200.txt` | Relax `201u64 * c1` to `202u64 * c1` in `kepler_safe_tol_200` | `openscilang_kepler_core` · `kepler_safe_tol_200` (`lib.rt:64:1`, `goal returns, line 79`) |
| `wrong_u32_cube_threshold.txt` | Shift `1626` to `1627` in `kepler_u32_cube_overflow` | `openscilang_kepler_core` · `kepler_u32_cube_overflow` (`lib.rt:139:1`, `goal returns, line 149`) |
| `swap_endian.txt` | Swap `b0`/`b1` in `decode_u16_le` | `openscilang_kepler_core` · `decode_u16_le` (`lib.rt:212:1`, `goal returns, line 215`, `b0=1, b1=0`) |
| `status_truncated.txt` | Return `Ok(())` on dangling `1..11` trailing bytes | `kepler_io` · `stream_kepler` (`app/proofs/Lib.antt:369:37`, `IsDone` vs `Truncated`) |
| `claim.txt` | Flip `may_panic = true` in `Guarantee.antt` | `kepler_io` · `Guarantee.antt:25:9` (`claim = refl`) |
