# Stage 3 Dual-Profile Evidence Bundle: `pendulum_io` & `pendulum_io.o3`

Reproducible build, theorem, verdict, negative-control, dual-host replay, and Throughput + Peak RSS benchmark evidence for `kernel/pendulum_io` (`pendulum_io` at `o3=False` and `pendulum_io.o3` at `o3=True, whole_program=True`), built against `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--no-fallback`, `--checked-logic`, `cacheHit = false` on all 8 project actions).

---

## 1. Key Cryptographic Digests & Binary Properties

| Artifact / Record | Size / Details | SHA-256 |
|---|---|---|
| Rattle compiler (`build/rattle`) | `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Shared `RattleTheorem` (`pendulum_io.theorem` == `pendulum_io.o3.theorem`) | Identical theorem artifact for both profiles | `ad83d4854ce94bf1a58547bc4ce050918b7d55b6ce2b629fc726c4cb4fdd17d5` |
| `pendulum_io.elf` (`o3=False`) | `83,896` B, `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x39b0`, mode `0644` | `402dd54afe090e711eb7743cca4c545b95aa60df206a6c3263cc4e45ce6eea16` |
| `pendulum_io_o3.elf` (`o3=True, whole_program=True`) | `63,528` B (`-24.3%`), `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x3a20`, mode `0644` | `edfa55b4cf8f399ea7cfa925db74e591978d1878ef376f227d781a68cc8da727` |
| `corpus_in` (`65,792` frames, `657,920` B) | 256 curated + 65,536 structured/seeded frames | `c61e5bfa114e4390ed244e1dd510aebda4471c88503a1ef5a88f6439408f9a60` |
| `corpus_out` (`65,792` frames, `2,171,136` B) | Independent `fractions.Fraction` + live Gauss AGM oracle (`0` bracket violations) | `2e31ae38e8a0075225e4cd9ed234a54c2f306becb60abdd4d1323b9eca6f6980` |
| `witness_out` (`14` named witnesses, `462` B) | Adapter trap, AGM brackets, finite-sphere, compounding, `u32`/`f64` | `3862498b1daceba7d0de42724890cd7e069583a316d1085534131f39f898a91c` |
| Dual-host replay `transcript` | Identical across both ELFs & both Linux hosts | `465548d8708798aa0627b61eadb9b594fc15776bef44a04c1bafbf2386d43e90` |
| `NOTICE.txt` | Apache-2.0 Rattle stdlib notices | `48bf6ada082e84fa994759489dd8c6c696d599063eff306db20dede20873ad2b` |

Verify all 16 checksummed bundle files with `sha256sum -c SHA256SUMS`.

---

## 2. x86-64-v3 ISA Disassembly (`objdump -d`)

Both ELFs require an **x86-64-v3** Linux host (CPU flags `avx2`, `bmi1`, `bmi2`; gated by `replay_pendulum_io.has_avx2()`). Splitting `objdump -d` disassembly lines on `"\t"` yields exact instruction counts:

- **`pendulum_io.elf` (`o3=False`)**: `42` VEX instructions (`38` excluding `vzeroupper`), of which `5` are strictly-AVX2 (`vpbroadcastq` x1, `vpcmpeqq` x4; remaining `33` are AVX1 `vmovups` x29, `vmovmskpd` x4), plus `1` BMI1 (`tzcnt`) and `0` BMI2.
- **`pendulum_io_o3.elf` (`o3=True, whole_program=True`)**: `85` VEX instructions (`80` excluding `vzeroupper`), of which `7` are strictly-AVX2 (`vpbroadcastq` x3, `vpcmpeqq` x4; remaining `73` are AVX1 `vmovups` x65, `vmovmskpd` x4, `vmovq` x2, `vpshufd` x2), plus `1` BMI1 (`tzcnt`) and `1` BMI2 (`mulx`).

---

## 3. Named Witnesses Verified on Both Live ELFs

All 14 named witnesses emit byte-identical output on `pendulum_io.elf` and `pendulum_io_o3.elf` across both hosts and match Python `fractions.Fraction` + Gauss AGM:

| Witness | Input `(l_top, r, tn, td, tol)` | `flags` | `l_eff_num / l_eff_den` | `agm_hi_num / agm_hi_den` | Notes |
|---|---|---|---|---|---|
| `small_angle_small_bob_pass` | `(1000, 5, 87, 1000, 100)` | `0xab` | `5,050,175 / 5,050,125` | `16,000,000 / 15,992,431` | `~5°` + tiny bob: adapter optional, small-angle + point-mass + combined all PASS |
| `adapter_trap_500_25_5deg` | `(500, 25, 87, 1000, 100)` | `0xad` | `1,379,375 / 1,378,125` | `16,000,000 / 15,992,431` | Omitting `+R` (using `L_top` instead of `L_center = L_top + R`) causes `2.41%` omission error (`+2.47%` period ratio, `ADAPTER_REQUIRED`) while combined post-adapter PASSES |
| `large_angle_60deg_point_ok` | `(1000, 5, 1047, 1000, 100)` | `0x33` | `5,050,175 / 5,050,125` | `16,000,000 / 14,903,791` | Galileo (1638) `60°` arc: `SMALL_ANGLE_REFUTED` (`+7.32%`), point-mass OK |
| `finite_sphere_short_bob_5deg` | `(150, 50, 87, 1000, 100)` | `0x4d` | `205,000 / 200,000` (`1.025`) | `16,000,000 / 15,992,431` | Nelson & Olsson `R/L_c = 0.25`: `FINITE_SPHERE_REQUIRED` (`+1.24% > 1%`) even at `5°` |
| `both_violated_45deg_short_bob` | `(150, 50, 785, 1000, 100)` | `0x55` | `205,000 / 200,000` (`1.025`) | `16,000,000 / 15,383,775` | `45°` + `R/L_c = 0.25`: adapter, large-angle AGM, AND finite-sphere all required |
| `compounding_boundary_18deg_r35` | `(165, 35, 314, 1000, 100)` | `0x2d` | `202,450 / 200,000` | `16,000,000 / 15,901,404` | SA (`+0.62%`) and PM (`+0.61%`) each pass `1%`, but combined (`+1.23%`) clears `COMBINED_CERTIFIED` |
| `bracket_boundary_band_22p86deg` | `(1000, 0, 399, 1000, 100)` | `0x23` | `5,000,000 / 5,000,000` | `16,000,000 / 15,840,799` | Inside the `0.114°` (`22.805°`–`22.918°`) undecided band: neither certified nor refuted |
| `max_valid_angle_1p57_rad` | `(1000, 0, 157, 100, 100)` | `0x33` | `5,000,000 / 5,000,000` | `160,000 / 135,351` | Max admitted angle `1.57 rad` (`89.954° < pi/2`): exact rational bracket holds |
| `u32_wrap_l_eff_and_agm_hi` | `(30000, 10000, 1000, 20000, 100)` | `0x4d` | `8,200,000,000 / 8,000,000,000` | `6,400,000,000 / 6,399,000,000` | `l_eff_num = 8.2e9`, `agm_hi_num = 6.4e9`, `2*r^2*tol^2 = 2e12` all overflow `u32` (`2^32`) |
| `f64_exact_sa_tie_4_6_tol35` | `(1000, 0, 4, 6, 35)` | `0x2b` | `5,000,000 / 5,000,000` | `576 / 560` (`36/35`) | Exact `16/(16-(4/6)^2) == 36/35 == 1 + 1/35`: certified, while IEEE-754 `f64` overflows by `+2.22e-16` |
| `f64_exact_adapter_tie_121_23_tol11` | `(121, 23, 0, 1, 11)` | `0xab` | `104,738 / 103,680` | `16 / 16` | Exact `144/121 == (1 + 1/11)^2`: optional, while IEEE-754 `f64` overflows by `+2.22e-16` |
| `zero_l_top_rejected` | `(0, 50, 1, 10, 100)` | `0x00` | `0 / 0` | `0 / 0` | Rejects degenerate zero string length `l_top = 0` |
| `over_half_pi_rejected` | `(1000, 0, 158, 100, 100)` | `0x00` | `0 / 0` | `0 / 0` | Rejects `theta0 = 1.58 > 1.57` outside proved `< pi/2` domain |
| `zero_theta_den_and_tol_rejected` | `(1000, 0, 1, 0, 0)` | `0x00` | `0 / 0` | `0 / 0` | Rejects zero denominators `theta_den = 0` and `tol_den = 0` |

---

## 4. Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames/trial (`5,263,360 B -> 17,369,088 B`, 5 timed trials after warmup; Python references run 1x corpus = `65,792` frames, 5 trials for `float`, 3 for `Fraction`). Full stdout bytes (including exact expected faulty streams for `u32`/`f32`/`f64`) and empty stderr are verified on warmup and every trial outside the timer. Peak RSS for ALL binaries and isolated Python workers is measured via a compiled `fork+execve+wait4` `ru_maxrss` C harness (eliminating parent Python's RSS high-water floor). All ratios are rounded with `ROUND_HALF_UP`.

### Host A — WSL2 x86-64-v3 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `pendulum_io.o3` (`o3=True, whole_program=True`, proved)** | **12.902** | **40.795** | **256** | **0** |
| Rattle `pendulum_io` (`o3=False`, proved) | 27.652 | 19.034 | 256 | 0 |
| C `gcc -O2` exact `u64` | 15.796 | 33.321 | 1,356 | 0 |
| C `gcc -O3` exact `u64` | 12.947 | 40.653 | 1,356 | 0 |
| C `gcc -O2` naive wrapping `u32` | 13.744 | 38.295 | 1,356 | **43,165** (`35,536` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 17.653 | 29.815 | 1,356 | **1,723** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 14.346 | 36.690 | 1,356 | **691** |
| Python `float` (`f64`, isolated child, `65,792` frames) | 29.806 | 2.20732 | 53,780 | **691** |
| Python `fractions.Fraction` (isolated child, `65,792` frames) | 554.140 | 0.11873 | 53,676 | 0 |

- **WSL2 summary**: `pendulum_io.o3` delivers **`2.14x`** speedup over `pendulum_io` (`o3=False`) at identical `256 KiB` Peak RSS (`5.3x` lower than `gcc -O2` and `gcc -O3` at `1,356 KiB`, `210.1x` lower than Python `float`, `209.7x` lower than Python `Fraction`). Relative to unverified C exact `u64`, `pendulum_io.o3` achieves `1.22x` of `gcc -O2` and `1.00x` parity with `gcc -O3` (`min 12.609 ms`, `max 16.281 ms` vs `gcc -O3` `min 8.905 ms`, `max 13.439 ms`), while running `18.5x` faster than Python `float` and `343.6x` faster than Python `Fraction`.

### Host B — Bare-Metal Linux x86-64-v3 (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `pendulum_io.o3` (`o3=True, whole_program=True`, proved)** | **16.385** | **32.122** | **192** | **0** |
| Rattle `pendulum_io` (`o3=False`, proved) | 20.569 | 25.589 | 192 | 0 |
| C `gcc -O2` exact `u64` | 17.283 | 30.454 | 1,448 | 0 |
| C `gcc -O3` exact `u64` | 14.309 | 36.783 | 1,512 | 0 |
| C `gcc -O2` naive wrapping `u32` | 14.891 | 35.345 | 1,448 | **43,165** (`35,536` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 15.445 | 34.078 | 1,336 | **1,723** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 16.881 | 31.179 | 1,336 | **691** |
| Python `float` (`f64`, isolated child, `65,792` frames) | 35.171 | 1.87062 | 53,876 | **691** |
| Python `fractions.Fraction` (isolated child, `65,792` frames) | 611.473 | 0.10760 | 53,872 | 0 |

- **Bare-metal summary**: `pendulum_io.o3` delivers **`1.26x`** speedup over `pendulum_io` (`o3=False`) at `192 KiB` Peak RSS (`7.5x` lower than `gcc -O2` at `1,448 KiB`, `7.9x` lower than `gcc -O3` at `1,512 KiB`, `280.6x` lower than Python `float` and Python `Fraction`). Relative to unverified C exact `u64`, `pendulum_io.o3` achieves `1.05x` of `gcc -O2` and `0.87x` of `gcc -O3` (`min 11.086 ms`, `max 21.896 ms` vs `gcc -O3` `min 12.572 ms`, `max 18.691 ms`), while running `17.2x` faster than Python `float` and `298.5x` faster than Python `Fraction`.

---

## 5. Eight Mutually Distinct `RattleTheorem` Negative Controls

Every control fails specifically inside `RattleTheorem` (exit `1`) on its exact file, line, and proof goal (`tests/test_pendulum_io.py` enforces all `8 x 7 = 56` pairwise cross-swaps plus altered-line/goal rejections):

1. `allow_large_theta_beyond_half_pi.txt`: relaxes `157 * td` (`1.57 rad < pi/2`) to `200 * td` (`2.0 rad`) in `valid_pendulum_input` -> fails `core/src/lib.rt:10:1`, `goal returns, line 16` (`valid_pendulum_input`).
2. `drop_small_angle_bound.txt`: replaces `(tq + 1) * tn^2 <= 16 * td^2` with weaker `tq * tn^2 <= 16 * td^2` (lower instead of upper AGM bound) in `is_small_angle_certified` -> fails `core/src/lib.rt:48:1`, `goal returns, line 58` (`is_small_angle_certified`).
3. `ignore_finite_sphere_inertia.txt`: changes `2 * r^2 * tol^2` (`2/5` solid-sphere inertia) to `0 * r^2 * tol^2` (dropping finite-sphere inertia) in `is_point_mass_valid` -> fails `core/src/lib.rt:76:1`, `goal returns, line 88` (`is_point_mass_valid`).
4. `relax_combined_half_tol.txt`: relaxes half-tolerance `ht = 2*tq + 1` to full tolerance `ht = tq` in `is_combined_certified` -> fails `core/src/lib.rt:108:1`, `goal returns, line 124` (`is_combined_certified`).
5. `omit_bob_radius_adapter.txt`: drops `+ (r as u64)` from `l_c = l_top + r` in `l_eff_num_u64` -> fails `core/src/lib.rt:128:1`, `goal returns, line 137` (`l_eff_num_u64`).
6. `swap_endian.txt`: swaps bytes in `decode_u16_le` -> fails `core/src/lib.rt:201:1`, `goal returns, line 204` with explicit counterexample `b0 = 1, b1 = 0`.
7. `status_truncated.txt`: returns `Ok(())` instead of `Err(1)` on trailing truncated bytes -> fails `app/proofs/Lib.antt:371:37` (`result-Result-make-Ok` vs `IsDone`).
8. `claim.txt`: flips `may_panic = false` to `may_panic = true` -> fails `app/proofs/Guarantee.antt:24:9` (`claim = refl`, `true` expected vs `false` found).

---

## 6. Provenance, TCB Caveats, & AI-Assistance Disclosure

- **Primary sources**: G. Galilei (*Discorsi*, 1638, First Day), C. Huygens (*Horologium Oscillatorium*, 1673, Parts I & IV), R. A. Nelson & M. G. Olsson (*Am. J. Phys.* 54(2), pp. 112–121, 1986), and OpenStax *University Physics Volume 1* Section 15.4 ("Pendulums": simple & physical pendulums).
- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and x86-64-v3 host hardware. The formal proof covers the discrete rational measurement-adapter, rational AGM-bracket, finite-sphere parallel-axis inertia, half-tolerance compositional bound, and streaming byte protocol; transcendental AGM bracketing is cross-checked numerically to `1e-15` across all `57,230` valid corpus frames in `replay_pendulum_io.py`, and environmental residuals (buoyancy, air drag, wire mass/stretch, pivot compliance) and non-x86-64 architectures lie outside the proved scope.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` + Gauss AGM replay on two x86-64-v3 Linux hosts, and 8 negative controls.
