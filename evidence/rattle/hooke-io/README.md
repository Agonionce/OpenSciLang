# Stage 2/3 Dual-Profile Evidence for `hooke_io` (`Refs #18`)

This directory stores the reproducible Rattle/AnTT build receipt, Bazel selected action log, dual-profile (`o3 = False` and `o3 = True, whole_program = True`) verified x86-64 Linux ELF binaries, 9 paired `RattleTheorem` negative-control logs, two-host replay & throughput/Peak-RSS benchmarks, Apache-2.0 runtime license notice, and `SHA256SUMS` manifest for [`kernel/hooke_io/`](../../../kernel/hooke_io/).

---

## 1. Provenance & Dual-Profile Verdict Chain

- **Compiler pin**: `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`compiler_sha256`: `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`), `bazel 9.3.1`, flags `--define=checked=off --incompatible_strict_action_env --sandbox_default_allow_network=false`.
- **Fresh non-cached action chain (`actions.selected.json`)**: 8 actions (`RattleTheorem` + `RattleTyping` on `core:openscilang_hooke_core`; `RattleTheorem` + `RattleVerdict` + `RattlePublish` on both `app:hooke_io` and `app:hooke_io.o3`), all with `cacheHit = false`, `exitCode = 0`, and `--no-fallback`.
- **Shared theorem identity**: both `hooke_io.elf` and `hooke_io_o3.elf` prove the **exact same** `RattleTheorem` digest (`ebc352338914842ff1801b96567b9e523bc1f201ef2415e8fd2f15b3c78a8ce2`, zero axioms).

| Artifact | Profile | Size (B) | Entry | Type / `PT_INTERP` | Disasm Insns (`objdump -d`) | VEX `v*` / `%ymm` / BMI | SHA-256 |
|---|---|---:|---|---|---:|---|---|
| `hooke_io.elf` | `o3=False` | `83,872` | `0x3980` | `ET_DYN` (PIE) / none | `13,616` | `42` / `38` / `1` | `04b7e6ebc544ddb3d15b51f24c0834bcde632b050e91c7f79702d504e0648e44` |
| `hooke_io_o3.elf` | `o3=True, whole_program=True` | `67,608` | `0x45d0` | `ET_DYN` (PIE) / none | `10,181` | `85` / `68` / `2` | `0f4531befe5c0b85f7857ac5b507a02e2d422620977a51684de12478af6abf17` |

Both binaries are stored non-executable (`0644`) as static repository fixtures and target x86-64-v3 (AVX2 + BMI) Linux.

---

## 2. Two-Host Byte-Identical Replay & 14 Named Witnesses

Both `hooke_io.elf` and `hooke_io_o3.elf` were replayed independently on **Host A** (WSL2 `6.18.58.1-microsoft-standard-WSL2`, `receipt.json` + `benchmark.json`) and **Host B** (bare-metal Linux `7.0.0-48-generic`, `baremetal_replay.json`):

- **Pinned 65,792-frame corpus** (`57,392` valid, `8,400` invalid; `5,834` exact proportional, `17,137` within tolerance, `31,477` superposition-safe, `57,062` raw-length distorted, `25,035` stiffening, `26,523` softening, `3,108` 4× energy scale):
  - `corpus_input_sha256`: `df3908a87fc53d5115f641e8f506fe989a691af46d5d7a622df8e4b94ed2d85a`
  - `corpus_output_sha256`: `452b3d0717407f67cc7f90045a82a2db10dafc63d421fdca9e50e8b418d75c21`
- **Combined replay transcript** (empty EOF + 14 named witnesses `145c9c83...` + 65,792-frame corpus + 512-frame irregular-pipe chunking + all 13 truncated-tail lengths `1..13` -> `exit 1` + `/dev/full` -> `exit 2`):
  - `transcript_sha256`: `0ddc1792246ed6039910608d5223b20b9612551f01b055af84860f632f2aa0d0` (identical for both profiles on both hosts).

### Named Witness Table (`14` Witnesses)

| Witness | Input `(f1, l1, f2, l2, l0, x_yield, tol)` | `flags` | `two_u1` | `two_u2` | `u_pred_num` / `u_pred_den` | Physical / Numerical Role |
|---|---|---|---:|---:|---|---|
| `hooke_1678_helical_1_2_spaces` | `(1, 1, 2, 2, 0, 8, 5)` | `0x8f` | `1` | `4` | `4 / 2` | Hooke 1678 helical wire 1→2 spaces (`x_yield = 8`), exact 4× energy |
| `hooke_1678_watch_wheel_10_50deg` | `(1, 10, 5, 50, 0, 50, 5)` | `0x07` | `10` | `250` | `2,500 / 20` | Hooke 1678 watch balance 10°→50°, superposition exceeds `x_yield` |
| `steel_wire_elastic_4kg_inside_yield` | `(1, 152, 4, 608, 0, 762, 5)` | `0x0f` | `152` | `2,432` | `369,664 / 304` | Synthetic proportional control inside `7.62 mm` yield. In `0.01 mm` units, `608 = 4 × 152`. Rounding the `6.0893 mm` four-kilogram value in `contributions/hooke-source/ut-tensio-sic-vis.json` independently gives `609`, which is within tolerance but no longer exactly proportional. |
| `steel_wire_past_yield_1143_rejected` | `(1, 152, 15, 1143, 0, 762, 5)` | `0x00` | `0` | `0` | `0 / 0` | Past yield (`1143 > 762`, `11.43 mm > 7.62 mm`) rejected |
| `baseline_failure_a_tare_100mm` | `(1, 110, 2, 120, 100, 50, 5)` | `0x9f` | `10` | `40` | `400 / 20` | Failure Mode A: tare-subtracted exact Hooke (`0x02`), raw total length distorted (`0x10`) |
| `baseline_failure_a_pan_untared_15_25` | `(1, 15, 2, 25, 0, 50, 5)` | `0x39` | `15` | `50` | `625 / 30` | Un-tared 5-unit pan offset appears as stiffening (`k2 > k1`, `0x20`) |
| `f64_exact_upper_5pct_tie_9_35` | `(9, 35, 27, 100, 0, 200, 5)` | `0x3d` | `315` | `2,700` | `90,000 / 70` | Exact upper `+5%` boundary (`k2/k1 = 21/20`); IEEE-754 `f64` falsely rejects `0x04` |
| `f64_exact_lower_5pct_tie_3_17` | `(3, 17, 57, 340, 0, 500, 5)` | `0x5d` | `51` | `19,380` | `346,800 / 34` | Exact lower `-5%` boundary (`k2/k1 = 19/20`); IEEE-754 `f64` falsely rejects `0x04` |
| `f32_false_proportionality_5000` | `(5000, 4999, 5001, 5000, 0, 10000, 5)` | `0x5d` | `24,995,000` | `25,005,000` | `125,000,000,000 / 9,998` | IEEE-754 `f32` collapses distinct `k1 > k2` into false exact equality |
| `u32_energy_overflow_65535_cube` | `(65535, 65535, 65535, 65535, 0, 65535, 5)` | `0x07` | `4,294,836,225` | `4,294,836,225` | `281,462,092,005,375 / 131,070` | `65535^3` overflows `u32` silently; exact in `u64` |
| `u32_tol_wrap_flag_flip_60k` | `(60000, 50000, 60000, 50000, 0, 60000, 5)` | `0x07` | `3,000,000,000` | `3,000,000,000` | `150,000,000,000,000 / 100,000` | `100 * (60000 * 50000)` overflows `u32`, flipping tolerance bit `0x04` |
| `below_tare_l1_le_l0_rejected` | `(10, 100, 20, 120, 100, 50, 5)` | `0x00` | `0` | `0` | `0 / 0` | Non-positive extension `L1 <= L0` rejected |
| `zero_force_f1_rejected` | `(0, 110, 20, 120, 100, 50, 5)` | `0x00` | `0` | `0` | `0 / 0` | Degenerate zero load `F1 = 0` rejected |
| `tol_pct_over_50_rejected` | `(1, 10, 2, 20, 0, 50, 51)` | `0x00` | `0` | `0` | `0 / 0` | Out-of-range `tol_pct > 50` rejected |

---

## 3. Dual-Host Throughput & Peak RSS Benchmarks

Each native binary processes `526,336` frames/trial (`8 × 65,792` corpus frames = `7,368,704 B` in, `17,369,088 B` out, 5 trials after warmup), validating full stdout bytes and empty stderr outside the timer. Peak RSS is measured via an isolated compiled C `fork+execve+wait4` `ru_maxrss` harness (KiB) so parent Python's RSS never contaminates native binary measurements.

### Host A — WSL2 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB, med / max) | Corpus Mismatches (Flag) |
|---|---:|---:|---:|---:|
| **`hooke_io.elf` (Rattle `o3=False`, proved)** | `27.728` | `18.982` | **`256` / `256`** | **`0` (`0`)** |
| **`hooke_io_o3.elf` (Rattle `o3=True, whole_program`, proved)** | **`18.852`** | **`27.919`** | **`256` / `256`** | **`0` (`0`)** |
| C `gcc -O2` exact `u64` | `18.434` | `28.553` | `1,356` / `1,356` | `0` (`0`) |
| C `gcc -O3` exact `u64` | `13.012` | `40.450` | `1,356` / `1,356` | `0` (`0`) |
| C `gcc -O2` naive `u32` wrapping | `16.868` | `31.203` | `1,356` / `1,356` | `47,135` (`11,356`) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | `19.482` | `27.016` | `1,356` / `1,356` | `2,048` (`2,048`) |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | `20.325` | `25.896` | `1,356` / `1,356` | `285` (`285`) |
| Python `float` (65,792 frames/trial, 5 trials) | `26.492` | `2.483` | `57,948` | `285` |
| Python `Fraction` (65,792 frames/trial, 3 trials) | `278.380` | `0.236` | `57,812` | `0` |

- **Host A ratios** (`ROUND_HALF_UP`): `hooke_io_o3.elf` achieves **`1.47×` (`+47.1%`)** over scalar `hooke_io.elf`, **`0.98×` (`97.8%`)** of `gcc -O2` exact `u64`, **`0.69×` (`69.0%`)** of `gcc -O3` exact `u64`, **`11.24×`** over Python `float`, and **`118.13×`** over Python `Fraction`, at **`5.30×`** lower Peak RSS than glibc C and **`225.8×`** lower Peak RSS than Python `Fraction`.

### Host B — Bare-Metal Linux (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB, med / max) | Corpus Mismatches (Flag) |
|---|---:|---:|---:|---:|
| **`hooke_io.elf` (Rattle `o3=False`, proved)** | `22.865` | `23.020` | **`384` / `384`** | **`0` (`0`)** |
| **`hooke_io_o3.elf` (Rattle `o3=True, whole_program`, proved)** | **`17.961`** | **`29.304`** | **`384` / `384`** | **`0` (`0`)** |
| C `gcc -O2` exact `u64` | `21.454` | `24.534` | `1,336` / `1,512` | `0` (`0`) |
| C `gcc -O3` exact `u64` | `16.691` | `31.534` | `1,448` / `1,512` | `0` (`0`) |
| C `gcc -O2` naive `u32` wrapping | `21.788` | `24.157` | `1,444` / `1,512` | `47,135` (`11,356`) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | `17.278` | `30.463` | `1,336` / `1,512` | `2,048` (`2,048`) |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | `19.380` | `27.159` | `1,336` / `1,448` | `285` (`285`) |
| Python `float` (65,792 frames/trial, 5 trials) | `29.939` | `2.198` | `57,864` | `285` |
| Python `Fraction` (65,792 frames/trial, 3 trials) | `322.493` | `0.204` | `57,344` | `0` |

- **Host B ratios** (`ROUND_HALF_UP`): `hooke_io_o3.elf` achieves **`1.27×` (`+27.3%`)** over scalar `hooke_io.elf`, **`1.19×` (`119.4%`)** over `gcc -O2` exact `u64`, **`0.93×` (`92.9%`)** of `gcc -O3` exact `u64`, **`13.34×`** over Python `float`, and **`143.64×`** over Python `Fraction`, at **`3.48×`–`3.77×`** lower Peak RSS than glibc C and **`149.3×`** lower Peak RSS than Python `Fraction`.

---

## 4. Nine Mutually Distinct `RattleTheorem` Negative Controls

Every mutation is rejected with `exit 1` during `RattleTheorem` checking (each verified with distinct file/line/goal markers and `9 × 8 = 72` pairwise cross-swap rejection checks in `tests/test_hooke_io.py`):

| Control | Mutated File & Defect | Exact Rejected `RattleTheorem` Goal / Location |
|---|---|---|
| `ignore_yield_limit` | `core/src/lib.rt`: drops `(l1 - l0) <= x_yield` | `core/src/lib.rt:10:1` · `goal returns, line 20` (`valid_hooke_frame-returns`) |
| `wrong_inverse_ratio` | `core/src/lib.rt`: compares `f1*x1 == f2*x2` | `core/src/lib.rt:26:1` · `goal returns, line 37` (`is_exact_hooke_proportional-returns`) |
| `relax_tolerance_band` | `core/src/lib.rt`: widens upper bound `110 + tol_pct` | `core/src/lib.rt:43:1` · `goal returns, line 58` (`is_within_tolerance-returns`) |
| `forget_baseline_in_energy` | `core/src/lib.rt`: uses raw `l1` instead of `l1 - l0` | `core/src/lib.rt:171:1` · `goal returns, line 180` (`two_u1_u64-returns`) |
| `narrow_u32_energy_overflow` | `core/src/lib.rt`: narrows `f1 * x2^2` to `u32` | `core/src/lib.rt:200:1` · `goal overflow_mul-result-then-valid_hooke_frame, line 207` |
| `drop_half_in_energy_den` | `core/src/lib.rt`: drops factor `2` in `2*(l1 - l0)` | `core/src/lib.rt:215:1` · `goal returns, line 224` (`u_pred_den_u64-returns`) |
| `swap_endian` | `core/src/lib.rt`: decodes big-endian `b1 + 256*b0` | `core/src/lib.rt:229:1` · `goal returns, line 232` (`b0 = 1, b1 = 0`) |
| `status_truncated` | `app/src/main.rt`: returns `Ok(())` on truncated tail | `app/proofs/Lib.antt:351:37` (`result-Result-make-Ok` / `IsDone`) |
| `claim` | `app/proofs/Guarantee.antt`: flips `may_panic = true` | `app/proofs/Guarantee.antt:25:9` (`claim = refl`) |
