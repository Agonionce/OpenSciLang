# Stage 2/3 Dual-Profile Evidence for `parallel_io` (`Refs #20`)

This directory stores the reproducible Rattle/AnTT build receipt, Bazel selected action log, dual-profile (`o3 = False` and `o3 = True, whole_program = True`) verified x86-64 Linux ELF binaries, 9 paired `RattleTheorem` negative-control logs, two-host replay & throughput/Peak-RSS benchmarks, Apache-2.0 runtime license notice, and `SHA256SUMS` manifest for [`kernel/parallel_io/`](../../../kernel/parallel_io/).

---

## 1. Provenance & Dual-Profile Verdict Chain

- **Compiler pin**: `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`compiler_sha256`: `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`), `bazel 9.3.1`, flags `--define=checked=off --incompatible_strict_action_env --sandbox_default_allow_network=false`.
- **Fresh non-cached action chain (`actions.selected.json`)**: 8 actions (`RattleTheorem` + `RattleTyping` on `core:openscilang_parallel_core`; `RattleTheorem` + `RattleVerdict` + `RattlePublish` on both `app:parallel_io` and `app:parallel_io.o3`), all with `cacheHit = false`, `exitCode = 0`, and `--no-fallback`.
- **Shared theorem identity**: both `parallel_io.elf` and `parallel_io_o3.elf` prove the **exact same** `RattleTheorem` digest (`439ebca22763a2ce21179571d61d9cb2cf5ee0f77ded4a484e9871ea1ee66759`, zero axioms).

| Artifact | Profile | Size (B) | Entry | Type / `PT_INTERP` | Disasm Insns (`objdump -d`) | VEX `v*` / `%ymm` / BMI | SHA-256 |
|---|---|---:|---|---|---:|---|---|
| `parallel_io.elf` | `o3=False` | `83,824` | `0x36b0` | `ET_DYN` (PIE) / none | `13,356` | `42` / `38` / `1` | `fc563c23ef25d259653a736493b481069637c45d9a2b34a9f42951474ff60fb0` |
| `parallel_io_o3.elf` | `o3=True, whole_program=True` | `63,528` | `0x3890` | `ET_DYN` (PIE) / none | `9,538` | `85` / `68` / `2` | `e9bc33300af429a4ca395c046c2e292046715c48f46765414a2400ed1d5023b8` |

Both binaries are stored non-executable (`0644`) as static repository fixtures and target x86-64-v3 (AVX2 + BMI) Linux.

---

## 2. Two-Host Byte-Identical Replay & 14 Named Witnesses

Both `parallel_io.elf` and `parallel_io_o3.elf` were replayed independently on **Host A** (WSL2 `6.18.58.1-microsoft-standard-WSL2`, `receipt.json` + `benchmark.json`) and **Host B** (bare-metal Linux `7.0.0-48-generic`, `baremetal_replay.json`):

- **Pinned 65,792-frame corpus** (`64,399` defined, `1,393` double-short rejected; `61,687` both positive + `2,712` single short; `14,015` integer-closed, `5,877` floor-collapses-to-zero, `9,003` AM-HM sharp 4×, `41,207` ideal zero-lead valid, `10,539` 3-branch sub-unit):
  - `corpus_input_sha256`: `c2560859082934dc8a961d09b2fb7818f15f938c88a65d1f6e26b0e61b79e037`
  - `corpus_output_sha256`: `3c976cefc8c0fd76fc6715d48268f94316844299ad0a7a4580941e794f348127`
- **Combined replay transcript** (empty EOF + 14 named witnesses `0bd98542...` + 65,792-frame corpus + 512-frame irregular-pipe chunking + all 9 truncated-tail lengths `1..9` -> `exit 1` + `/dev/full` -> `exit 2`):
  - `transcript_sha256`: `261b3cc31162995ecaa959bf17c4d5f681a8d7f6534db0f1f80641173f6a8cf1` (identical for both profiles on both hosts).

### Named Witness Table (`14` Witnesses)

| Witness | Input `(r1, r2, r3, current, lead_r)` | `flags` | `rp_num / rp_den` | `v_num` | `p_num` | Physical / Numerical Role |
|---|---|---|---:|---:|---:|---|
| `canonical_resistors_3_6_3a` | `(3, 6, 0, 3, 0)` | `0x4b` | `18 / 9` | `54` | `162` | Canonical integer-closed pair: `3 || 6 = 2 Ω`, `3 A -> 6 V`, `P = 18 W` |
| `nonclosure_1_1_half_ohm` | `(1, 1, 0, 2, 0)` | `0x73` | `1 / 2` | `2` | `4` | Minimal non-integer pair `1 || 1 = 1/2 Ω` (`0x10` floor-zero, `0x20` AM-HM sharp 4×) |
| `floor_zero_1_255_short_illusion` | `(1, 255, 0, 255, 0)` | `0x53` | `255 / 256` | `65,025` | `16,581,375` | `1 || 255 = 255/256 Ω < 1`; naive integer floor fakes a `0 Ω` short |
| `openstax_example_10_3_1_2_2` | `(1, 2, 2, 1, 0)` | `0xd3` | `2 / 3` | `2` | `2` | OpenStax Vol. 2 Ex. 10.3: 3-branch `1 || 2 || 2 = 1/2 Ω <= 1` (`0x80` set) |
| `lead_resistance_premise_fail_3_6_1` | `(3, 6, 0, 3, 1)` | `0x0b` | `18 / 9` | `54` | `162` | `rational-closure.json` §VI: `lead_r = 1 Ω` breaks equal voltage (`0x40` cleared) |
| `single_short_left_0_6_3a` | `(0, 6, 0, 3, 0)` | `0x45` | `0 / 6` | `0` | `0` | Single left short under finite `3 A`: `R_p = 0, V = 0, P = 0` (`0x04` set) |
| `single_short_right_6_0_3a` | `(6, 0, 0, 3, 0)` | `0x45` | `0 / 6` | `0` | `0` | Symmetric single right short under finite `3 A` (`0x04` set) |
| `double_short_0_0_rejected` | `(0, 0, 0, 3, 0)` | `0x00` | `0 / 0` | `0` | `0` | Indeterminate double short `(0, 0)` rejected (all-zero output) |
| `f64_int_closed_fail_10_15` | `(10, 15, 0, 5, 0)` | `0x4b` | `150 / 25` | `750` | `3,750` | Exact `10 || 15 = 6 Ω`; IEEE-754 `f64` computes `5.999999999999999` (clears `0x08`) |
| `f64_am_hm_sharp4_fail_49_49` | `(49, 49, 0, 2, 0)` | `0x63` | `2,401 / 98` | `4,802` | `9,604` | Exact `4*(49 || 49) = 98`; IEEE-754 `f64` computes `98.00000000000001` (clears `0x20`) |
| `f64_three_branch_unit_fail_2_3_6` | `(2, 3, 6, 1, 0)` | `0xc3` | `6 / 5` | `6` | `6` | Exact `2 || 3 || 6 = 1 Ω <= 1`; IEEE-754 `f64` computes `1.0000000000000002 > 1` (clears `0x80`) |
| `f32_am_hm_sharp4_fail_7_7` | `(7, 7, 0, 1, 0)` | `0x63` | `49 / 14` | `49` | `49` | Exact `4*(7 || 7) = 14`; IEEE-754 `f32` clears `0x20` while `f64` passes |
| `u16_voltage_wrap_first_2_129_255` | `(129, 255, 0, 2, 0)` | `0x43` | `32,895 / 384` | `65,790` | `131,580` | First `u16` voltage numerator wrap (`65,790 > 65,535`) from `rational-closure.json` |
| `u32_quartic_power_max_65535` | `(65535, 65535, 65535, 65535, 0)` | `0x63` | `4,294,836,225 / 131,070` | `281,462,092,005,375` | `18,445,618,199,572,250,625` | `65535^4 <= u64::MAX` exact in `u64`; `u32` wraps `v_num`/`p_num` (`196,607` / `4,294,705,153`) & falsely sets `0x80` (`0xe3` vs `0x63`) |

---

## 3. Dual-Host Throughput & Peak RSS Benchmarks

Each native binary processes `526,336` frames/trial (`8 × 65,792` corpus frames = `5,263,360 B` in, `17,369,088 B` out, 5 trials after warmup), validating full stdout bytes and empty stderr outside the timer. Peak RSS is measured via an isolated compiled C `fork+execve+wait4` `ru_maxrss` harness (KiB) so parent Python's RSS never contaminates native binary measurements.

### Host A — WSL2 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB, med / max) | Corpus Mismatches (Flag) |
|---|---:|---:|---:|---:|
| **`parallel_io.elf` (Rattle `o3=False`, proved)** | `14.823` | `35.508` | **`256` / `256`** | **`0` (`0`)** |
| **`parallel_io_o3.elf` (Rattle `o3=True, whole_program`, proved)** | **`10.353`** | **`50.841`** | **`256` / `256`** | **`0` (`0`)** |
| C `gcc -O2` exact `u64` | `11.713` | `44.936` | `1,352` / `1,352` | `0` (`0`) |
| C `gcc -O3` exact `u64` | `9.484` | `55.498` | `1,352` / `1,352` | `0` (`0`) |
| C `gcc -O2` naive `u32` wrapping | `12.277` | `42.873` | `1,352` / `1,352` | `53,299` (`8,339`) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | `14.062` | `37.430` | `1,940` / `1,944` | `3,817` (`3,817`) |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | `14.178` | `37.123` | `1,916` / `1,932` | `4,632` (`4,632`) |
| Python `float` (65,792 frames/trial, 5 trials) | `18.204` | `3.614` | `38,680` | `4,632` |
| Python `Fraction` (65,792 frames/trial, 3 trials) | `172.739` | `0.381` | `38,620` | `0` |

- **Host A ratios** (`ROUND_HALF_UP`): `parallel_io_o3.elf` achieves **`1.43×` (`+43.2%`)** over scalar `parallel_io.elf`, **`1.13×` (`113.1%`)** over `gcc -O2` exact `u64`, **`0.92×` (`91.6%`)** of `gcc -O3` exact `u64`, **`14.07×`** over Python `float`, and **`133.49×`** over Python `Fraction`, at **`5.28×`** lower Peak RSS than glibc C and **`150.9×`** lower Peak RSS than Python `Fraction`.

### Host B — Bare-Metal Linux (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB, med / max) | Corpus Mismatches (Flag) |
|---|---:|---:|---:|---:|
| **`parallel_io.elf` (Rattle `o3=False`, proved)** | `16.786` | `31.356` | **`192` / `192`** | **`0` (`0`)** |
| **`parallel_io_o3.elf` (Rattle `o3=True, whole_program`, proved)** | **`14.887`** | **`35.355`** | **`192` / `192`** | **`0` (`0`)** |
| C `gcc -O2` exact `u64` | `15.083` | `34.895` | `1,336` / `1,336` | `0` (`0`) |
| C `gcc -O3` exact `u64` | `14.144` | `37.213` | `1,508` / `1,512` | `0` (`0`) |
| C `gcc -O2` naive `u32` wrapping | `14.343` | `36.697` | `1,444` / `1,512` | `53,299` (`8,339`) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | `16.532` | `31.838` | `1,844` / `2,024` | `3,817` (`3,817`) |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | `22.779` | `23.106` | `2,016` / `2,056` | `4,632` (`4,632`) |
| Python `float` (65,792 frames/trial, 5 trials) | `20.240` | `3.251` | `38,676` | `4,632` |
| Python `Fraction` (65,792 frames/trial, 3 trials) | `195.999` | `0.336` | `38,844` | `0` |

- **Host B ratios** (`ROUND_HALF_UP`): `parallel_io_o3.elf` achieves **`1.13×` (`+12.8%`)** over scalar `parallel_io.elf`, **`1.01×` (`101.3%`)** over `gcc -O2` exact `u64`, **`0.95×` (`95.0%`)** of `gcc -O3` exact `u64`, **`10.88×`** over Python `float`, and **`105.32×`** over Python `Fraction`, at **`6.96×`–`7.85×`** lower Peak RSS than glibc C and **`202.3×`** lower Peak RSS than Python `Fraction`.

---

## 4. Nine Mutually Distinct `RattleTheorem` Negative Controls

Every mutation is rejected with `exit 1` during `RattleTheorem` checking (each verified with distinct file/line/goal markers and `9 × 8 = 72` pairwise cross-swap rejection checks in `tests/test_parallel_io.py`):

| Control | Mutated File & Defect | Exact Rejected `RattleTheorem` Goal / Location |
|---|---|---|
| `allow_double_short_0_0` | `core/src/lib.rt`: weakens `r1 > 0` to `r1 >= 0` | `core/src/lib.rt:11:1` · `goal returns, line 14` (`r1 = 0, r2 = 0`) |
| `wrong_int_closed_floor_only` | `core/src/lib.rt`: relaxes `q * s == p` to `q * s <= p` | `core/src/lib.rt:38:1` · `goal returns, line 48` (`is_parallel_int_closed-returns`) |
| `relax_floor_zero_le` | `core/src/lib.rt`: relaxes `p < s` to `p <= s` | `core/src/lib.rt:55:1` · `goal returns, line 64` (`is_floor_collapses_to_zero-returns`) |
| `wrong_sharp4_factor_2` | `core/src/lib.rt`: replaces `4 * p == s * s` with `2 * p == s * s` | `core/src/lib.rt:71:1` · `goal returns, line 80` (`is_series_parallel_sharp4-returns`) |
| `drop_lead_zero_check` | `core/src/lib.rt`: drops `lead_r == 0u16` premise check | `core/src/lib.rt:86:1` · `goal returns, line 89` (`lead_r = 1`) |
| `narrow_u32_power_overflow` | `core/src/lib.rt`: narrows quartic `i_sq * p` to `u32` | `core/src/lib.rt:185:1` · `goal overflow_mul-result, line 191` (`p_num_u64-overflow_mul-result`) |
| `swap_endian` | `core/src/lib.rt`: decodes big-endian `b1 + 256*b0` | `core/src/lib.rt:199:1` · `goal returns, line 202` (`b0 = 1, b1 = 0`) |
| `status_truncated` | `app/src/main.rt`: returns `Ok(())` on truncated tail | `app/proofs/Lib.antt:361:37` (`result-Result-make-Ok` / `IsDone`) |
| `claim` | `app/proofs/Guarantee.antt`: flips `may_panic = true` | `app/proofs/Guarantee.antt:24:9` (`claim = refl`) |
