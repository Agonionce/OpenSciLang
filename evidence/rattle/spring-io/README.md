# Stage 3 Dual-Profile Evidence Bundle: `spring_io` & `spring_io.o3` (`Refs #19`)

Reproducible build, theorem, verdict, negative-control, dual-host replay, and Throughput + Peak RSS benchmark evidence for `kernel/spring_io` (`spring_io` at `o3=False` and `spring_io.o3` at `o3=True, whole_program=True`), built against `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--no-fallback`, `--checked-logic`, `cacheHit = false` on all 8 project actions).

---

## 1. Key Cryptographic Digests & Binary Properties

| Artifact / Record | Size / Details | SHA-256 |
|---|---|---|
| Rattle compiler (`build/rattle`) | `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Shared `RattleTheorem` (`spring_io.theorem` == `spring_io.o3.theorem`) | Identical theorem artifact for both profiles | `b132c7fe5c2c50f36a34402fc8b04002bdd681debac873c9e31c8905bf2ba648` |
| `spring_io.elf` (`o3=False`) | `83,880` B, `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x38b0`, mode `0644` | `f7526bda669fec5485406320d948ca2d6237574d385ee3bceb03119cc533ede6` |
| `spring_io_o3.elf` (`o3=True, whole_program=True`) | `63,520` B (`-24.3%`), `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x3a80`, mode `0644` | `4c88024ecd64985ed8daba621554f14132a4182f388ebd111e67e039459c0770` |
| `corpus_in` (`65,792` frames, `657,920` B) | 256 curated + 65,536 structured/seeded frames | `a2f12255f8a9091f7c02a1fdc5094870be5148de5a0bd761f6931ea5eab16b19` |
| `corpus_out` (`65,792` frames, `2,171,136` B) | Independent `fractions.Fraction` oracle | `0b937be1d2b5b3ea975f1f1f75b50194d06fdd5b40511118dffafa560b3bc24e` |
| `witness_out` (`14` named witnesses, `462` B) | `compliance-sum.json` §§IV–VII, eccentric bar, `u32`/`f64` | `266334329578ca3c294949075702192a192d9702a59d8a1d96f6fb35fe6ded04` |
| Dual-host replay `transcript` | Identical across both ELFs & both Linux hosts | `b776d277d9e5d760dd46c0282361344ea3b94c014d2ace1dbdcc99f42cc36f44` |
| `NOTICE.txt` | Apache-2.0 Rattle stdlib notices | `712e4bd77f6c10b2f841c7d5417bd1001ae793d84cbb21fbbb10ed24e763c5ad` |

Verify all 16 checksummed bundle files with `sha256sum -c SHA256SUMS`.

---

## 2. x86-64-v3 ISA Disassembly (`objdump -d`)

Both ELFs require an **x86-64-v3** Linux host (CPU flags `avx2`, `bmi1`, `bmi2`; gated by `replay_spring_io.has_avx2()`). Splitting `objdump -d` disassembly lines on `"\t"` yields exact instruction counts:

- **`spring_io.elf` (`o3=False`)**: `42` VEX instructions (`38` excluding `vzeroupper`), of which `5` are strictly-AVX2 (`vpbroadcastq` x1, `vpcmpeqq` x4; remaining `33` are AVX1 `vmovups` x29, `vmovmskpd` x4), plus `1` BMI1 (`tzcnt`) and `0` BMI2.
- **`spring_io_o3.elf` (`o3=True, whole_program=True`)**: `85` VEX instructions (`80` excluding `vzeroupper`), of which `7` are strictly-AVX2 (`vpbroadcastq` x3, `vpcmpeqq` x4; remaining `73` are AVX1 `vmovups` x65, `vmovmskpd` x4, `vmovq` x2, `vpshufd` x2), plus `1` BMI1 (`tzcnt`) and `1` BMI2 (`mulx`).

---

## 3. Named Witnesses Verified on Both Live ELFs

All 14 named witnesses emit byte-identical output on `spring_io.elf` and `spring_io_o3.elf` across both hosts and match Python `fractions.Fraction`:

| Witness | Input `(k1, k2, F, a, L)` | `flags` | `k_ser_num / k_ser_den` | `x_load_num / x_load_den` | Notes |
|---|---|---|---|---|---|
| `compliance_200_500_level_5_7` | `(200, 500, 10, 5, 7)` | `0x95` | `100,000 / 700` (`1000/7`) | `70,000 / 4,900,000` (`100/7` mm) | §IV/§VII level bar (`a = 5/7`): `u8` adm `(5,2)`, non-int `k_ser`, exact `LEVEL_BAR` (`f64` gives `x1 != x2`!) |
| `compliance_200_500_midpoint_tilt1` | `(200, 500, 10, 1, 2)` | `0x25` | `100,000 / 700` | `7,000 / 400,000` (`17.5` mm) | §VII midpoint breakdown: tilts to spring 1 (`25` vs `10` mm), `x_load = 1.225 * x_par > 1.10 * x_par` |
| `compliance_100_250_u8_trap_level` | `(100, 250, 10, 5, 7)` | `0x95` | `25,000 / 350` (`500/7`) | `35,000 / 1,225,000` (`200/7` mm) | §VI `u8` unit-trap pair `(10, 4 mm/N)`: mis-adding stiffness understates series stretch to `10/49` of the true value |
| `equal_100_100_ratio4_all_pass` | `(100, 100, 10, 1, 2)` | `0x9f` | `10,000 / 200` (`50`) | `2,000 / 40,000` (`50` mm) | Equal-stiffness sharpness: integer `k_ser = 50`, `u8` adm, exact `RATIO_EQ4`, `LEVEL_BAR`, `<= 10%` |
| `exact_10pct_boundary_tilt2` | `(200, 500, 10, 6, 7)` | `0xc5` | `100,000 / 700` | `77,000 / 4,900,000` (`110/7` mm) | Exact `+10%` tie (`x_load = 1.1 * x_par`) tilting toward spring 2 (`TILTS_SPRING2 | WITHIN_10PCT`) |
| `exact_10pct_boundary_tilt1` | `(200, 500, 10, 4, 7)` | `0xa5` | `100,000 / 700` | `77,000 / 4,900,000` (`110/7` mm) | Exact `+10%` tie (`x_load = 1.1 * x_par`) tilting toward spring 1 (`TILTS_SPRING1 | WITHIN_10PCT`) |
| `f64_exact_10pct_tie_15_6_1_7` | `(15, 6, 10, 1, 7)` | `0xa1` | `90 / 21` (`30/7`) | `2,310 / 4,410` (`11/21` m) | Exact `11/21 == (11/10)*(10/21)` passes `WITHIN_10PCT`, while IEEE-754 `f64` exceeds `1.1 * x_par` (`0.523809523809524 > 0.5238095238095238`) |
| `f64_exact_int_stiffness_10_15` | `(10, 15, 10, 3, 5)` | `0x93` | `150 / 25` (`6`) | `1,500 / 3,750` (`0.4` m) | Exact integer `k_ser = 6` passes `SERIES_INT`, while IEEE-754 `f64` gives `5.999999999999999` |
| `non_u8_admissible_k1_2_c500` | `(2, 500, 10, 1, 2)` | `0x21` | `1,000 / 502` | `5,020 / 4,000` | `k1 = 2` divides `1000` (`c1 = 500 > 255`) -> `ADM_U8` cleared (`compliance-sum.json` §V) |
| `u32_wrap_50k_60k_beam10k` | `(50000, 60000, 50000, 6000, 10000)` | `0xc1` | `3,000,000,000 / 110,000` | `1.38e17 / 3.00e17` | `x_load_den = 3e17`, `x_load_num = 1.38e17`, and `10*diff^2 = 3.6e16` all massively overflow `u32` |
| `max_domain_corner_65535_16383` | `(65535, 65535, 65535, 0, 16383)` | `0x29` | `4,294,836,225 / 131,070` | `1,152,745,591,604,609,025 / same` | Maximum domain corner: `10*diff^2 = 1.153e19 < 2^64` (proved overflow-free `u64`) |
| `zero_k1_rejected` | `(0, 500, 10, 1, 2)` | `0x00` | `0 / 0` | `0 / 0` | Rejects degenerate zero stiffness `k1 = 0` |
| `load_past_beam_end_rejected` | `(200, 500, 10, 8, 7)` | `0x00` | `0 / 0` | `0 / 0` | Rejects out-of-span load position `load_a = 8 > beam_l = 7` |
| `beam_l_over_16383_rejected` | `(200, 500, 10, 1, 16384)` | `0x00` | `0 / 0` | `0 / 0` | Rejects `beam_l = 16384 > 16383` outside proved `u64` domain |

---

## 4. Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames/trial (`5,263,360 B -> 17,369,088 B`, 5 timed trials after warmup; Python references run 1x corpus = `65,792` frames, 5 trials for `float`, 3 for `Fraction`). Full stdout bytes (including exact expected faulty streams for `u32`/`f32`/`f64`) and empty stderr are verified on warmup and every trial outside the timer. Peak RSS for ALL binaries and isolated Python workers is measured via a compiled `fork+execve+wait4` `ru_maxrss` C harness (eliminating parent Python's RSS high-water floor). All ratios are rounded with `ROUND_HALF_UP`.

### Host A — WSL2 x86-64-v3 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `spring_io.o3` (`o3=True, whole_program=True`, proved)** | **18.189** | **28.938** | **256** | **0** |
| Rattle `spring_io` (`o3=False`, proved) | 25.002 | 21.052 | 256 | 0 |
| C `gcc -O2` exact `u64` | 19.066 | 27.606 | 1,352 | 0 |
| C `gcc -O3` exact `u64` | 13.139 | 40.059 | 1,352 | 0 |
| C `gcc -O2` naive wrapping `u32` | 15.508 | 33.939 | 1,352 | **53,280** (`24,248` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 23.603 | 22.300 | 1,924 | **3,554** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 22.299 | 23.604 | 1,916 | **3,590** |
| Python `float` (`f64`, isolated child, `65,792` frames) | 31.240 | 2.10601 | 54,664 | **3,590** |
| Python `fractions.Fraction` (isolated child, `65,792` frames) | 549.456 | 0.11974 | 54,696 | 0 |

- **WSL2 summary**: `spring_io.o3` delivers **`1.37x`** speedup over `spring_io` (`o3=False`) at identical `256 KiB` Peak RSS (`5.3x` lower than `gcc -O2` and `gcc -O3` at `1,352 KiB`, `213.5x` lower than Python `float`, `213.7x` lower than Python `Fraction`). Relative to unverified C exact `u64`, `spring_io.o3` reaches `1.05x` of `gcc -O2` and `0.72x` of `gcc -O3` (`min 14.322 ms`, `max 18.511 ms` vs `gcc -O3` `min 11.726 ms`, `max 16.063 ms`), while running `13.7x` faster than Python `float` and `241.7x` faster than Python `Fraction`.

### Host B — Bare-Metal Linux x86-64-v3 (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `spring_io.o3` (`o3=True, whole_program=True`, proved)** | **18.098** | **29.083** | **192** | **0** |
| Rattle `spring_io` (`o3=False`, proved) | 26.012 | 20.234 | 192 | 0 |
| C `gcc -O2` exact `u64` | 19.769 | 26.624 | 1,336 | 0 |
| C `gcc -O3` exact `u64` | 17.242 | 30.526 | 1,444 | 0 |
| C `gcc -O2` naive wrapping `u32` | 17.854 | 29.480 | 1,488 | **53,280** (`24,248` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 22.093 | 23.824 | 1,876 | **3,554** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 19.060 | 27.615 | 2,032 | **3,590** |
| Python `float` (`f64`, isolated child, `65,792` frames) | 33.493 | 1.96435 | 54,072 | **3,590** |
| Python `fractions.Fraction` (isolated child, `65,792` frames) | 600.619 | 0.10954 | 54,336 | 0 |

- **Bare-metal summary**: `spring_io.o3` delivers **`1.44x`** speedup over `spring_io` (`o3=False`) at `192 KiB` Peak RSS (`7.0x` lower than `gcc -O2` at `1,336 KiB`, `7.5x` lower than `gcc -O3` at `1,444 KiB`, `281.6x` lower than Python `float`, `283.0x` lower than Python `Fraction`). Relative to unverified C exact `u64`, `spring_io.o3` achieves `1.09x` of `gcc -O2` and `0.95x` of `gcc -O3` (`min 15.392 ms`, `max 24.337 ms` vs `gcc -O3` `min 11.969 ms`, `max 21.353 ms`), while running `14.8x` faster than Python `float` and `265.5x` faster than Python `Fraction`.

---

## 5. Eight Mutually Distinct `RattleTheorem` Negative Controls

Every control fails specifically inside `RattleTheorem` (exit `1`) on its exact file, line, and proof goal (`tests/test_spring_io.py` enforces all `8 x 7 = 56` pairwise cross-swaps plus altered-line/goal rejections):

1. `allow_zero_stiffness.txt`: relaxes `k1 > 0` to `k1 >= 0` in `valid_spring_system` -> fails `core/src/lib.rt:12:1`, `goal returns, line 15` (`valid_spring_system`).
2. `wrong_series_add_stiffness.txt`: replaces `q * den == num` with `true` in `is_series_stiffness_int` -> fails `core/src/lib.rt:19:1`, `goal returns, line 31` (`is_series_stiffness_int`).
3. `allow_u16_compliance_500.txt`: relaxes `c1 <= 255u64` to `c1 <= 500u64` in `is_admissible_u8_compliance` -> fails `core/src/lib.rt:35:1`, `goal returns, line 48` (`is_admissible_u8_compliance`).
4. `assume_midpoint_level.txt`: replaces `aq * k1q == bq * k2q` with `aq == bq` in `is_level_bar_load` -> fails `core/src/lib.rt:63:1`, `goal returns, line 74` (`is_level_bar_load`).
5. `relax_10pct_to_20pct.txt`: weakens `10u64 * (diff * diff)` to `5u64 * (diff * diff)` in `is_load_within_10pct_parallel` -> fails `core/src/lib.rt:108:1`, `goal returns, line 125` (`is_load_within_10pct_parallel`).
6. `swap_endian.txt`: swaps bytes in `decode_u16_le` -> fails `core/src/lib.rt:204:1`, `goal returns, line 207` with explicit counterexample `b0 = 1, b1 = 0`.
7. `status_truncated.txt`: returns `Ok(())` instead of `Err(1)` on trailing truncated bytes -> fails `app/proofs/Lib.antt:371:37` (`result-Result-make-Ok` vs `IsDone`).
8. `claim.txt`: flips `may_panic = false` to `may_panic = true` -> fails `app/proofs/Guarantee.antt:24:9` (`claim = refl`, `true` expected vs `false` found).

---

## 6. Provenance, TCB Caveats, & AI-Assistance Disclosure

- **Primary sources**: R. Hooke (*Lectures de Potentia Restitutiva, or of Spring*, 1678, pp. [1]–[4]), OpenStax *College Physics 2e* Section 16.1, OpenStax *University Physics Volume 2* Section 10.2, and merged `contributions/spring-compose/compliance-sum.json` (Featured Task `#19`). Zero file overlap with open Stage-2 PR `#448` (`kernel/spring/`).
- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and x86-64-v3 host hardware. The formal proof covers the discrete rational linear-spring composition, compliance admissibility, small-angle massless rigid-bar equilibrium, and streaming byte protocol; elastic yielding, spring mass/vibration, large-rotation bar geometry, and non-x86-64 architectures lie outside the proved scope.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` replay on two x86-64-v3 Linux hosts, and 8 negative controls.
