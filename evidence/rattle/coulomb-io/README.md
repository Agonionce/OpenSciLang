# Stage 3 Dual-Profile Evidence Bundle: `coulomb_io` & `coulomb_io.o3` (`Refs #25`)

Reproducible build, theorem, verdict, negative-control, dual-host replay, and Throughput + Peak RSS benchmark evidence for `kernel/coulomb_io` (`coulomb_io` at `o3=False` and `coulomb_io.o3` at `o3=True, whole_program=True`), built against `anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` (`bazel 9.3.1`, `--no-fallback`, `--checked-logic`, `cacheHit = false` on all 8 project actions).

---

## 1. Key Cryptographic Digests & Binary Properties

| Artifact / Record | Size / Details | SHA-256 |
|---|---|---|
| Rattle compiler (`build/rattle`) | `rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56` | `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0` |
| Shared `RattleTheorem` (`coulomb_io.theorem` == `coulomb_io.o3.theorem`) | Identical theorem artifact for both profiles | `5b35af871e96c74afecfe159b330ddec51d367cfacd4c59835d700df769cdd0d` |
| `coulomb_io.elf` (`o3=False`) | `83,888` B, `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x3860`, mode `0644` | `59f17623298be7b69308e002cc2911dfe8b29795b3650ae715e2051a85e46c95` |
| `coulomb_io_o3.elf` (`o3=True, whole_program=True`) | `63,520` B (`-24.3%`), `ET_DYN` x86-64, 0 `PT_INTERP`, entry `0x3a10`, mode `0644` | `b2d4b9821a5b67f51fdac399bf556288dcf4f946bfd9b5230e1234d695b5c4fd` |
| `corpus_in` (`65,792` frames, `921,088` B) | 256 curated + 65,536 structured/seeded frames | `9ee1ecd790cd2d5357b7b7151e479d8f54178d8263e6c327845ab7f3a59dee21` |
| `corpus_out` (`65,792` frames, `2,171,136` B) | Independent `fractions.Fraction` oracle | `9ec6ca2e339b61a6d6fe7ecbeafceb77fbe973fdeda4ad2547b9f21a8bdade0a` |
| `witness_out` (`14` named witnesses, `462` B) | Coulomb 1785, micrometer trap, image bound, `u32`/`f64` | `766a4f7bb84c03e66daeea88de9468c944c50f6ce1dd34fb05f9717d9bfbb85e` |
| Dual-host replay `transcript` | Identical across both ELFs & both Linux hosts | `73b89ec7e8f808b44df404cb4a5860b3e2a41a680548e8a85d71de80d1fc72ea` |
| `NOTICE.txt` | Apache-2.0 Rattle stdlib notices | `3d6073ba6c61dc2b941c500a99c0bad46403b09af75bc5d0120094a5497c457c` |

Verify all 16 checksummed bundle files with `sha256sum -c SHA256SUMS`.

---

## 2. x86-64-v3 ISA Disassembly (`objdump -d`)

Both ELFs require an **x86-64-v3** Linux host (CPU flags `avx2`, `bmi1`, `bmi2`; gated by `replay_coulomb_io.has_avx2()`). Splitting `objdump -d` disassembly lines on `"\t"` yields exact instruction counts:

- **`coulomb_io.elf` (`o3=False`)**: `42` VEX instructions (`38` excluding `vzeroupper`), of which `5` are strictly-AVX2 (`vpbroadcastq` x1, `vpcmpeqq` x4; remaining `33` are AVX1 `vmovups` x29, `vmovmskpd` x4), plus `1` BMI1 (`tzcnt`) and `0` BMI2.
- **`coulomb_io_o3.elf` (`o3=True, whole_program=True`)**: `85` VEX instructions (`80` excluding `vzeroupper`), of which `7` are strictly-AVX2 (`vpbroadcastq` x3, `vpcmpeqq` x4; remaining `73` are AVX1 `vmovups` x65, `vmovmskpd` x4, `vmovq` x2, `vpshufd` x2), plus `1` BMI1 (`tzcnt`) and `1` BMI2 (`mulx`).

---

## 3. Named Witnesses Verified on Both Live ELFs

All 14 named witnesses emit byte-identical output on `coulomb_io.elf` and `coulomb_io_o3.elf` across both hosts and match Python `fractions.Fraction`:

| Witness | Input `(mic1, d1, mic2, d2, a, s, ze)` | `flags` | `prod1` vs `prod2` | `img_num / img_den` | Notes |
|---|---|---|---|---|---|
| `coulomb_1785_trials_1_2_no_pretwist` | `(0, 72, 252, 36, 15, 297, 6)` | `0x7f` | `373,248 == 373,248` | `1,350,000 / 26,198,073` (`0.05%`) | Trials 1–2 (`0.5°` units): exact $1/r^2$, `zp5%` FAIL (`3/36 = 8.33%`) |
| `coulomb_1785_trials_1_2_pretwisted` | `(72, 72, 540, 36, 15, 150, 6)` | `0xff` | `746,496 == 746,496` | `1,350,000 / 3,375,000` (`0.40%`) | Footnote 1 pre-twist (`tau1 = 72°`): all 8 bits pass (`zp = 4.17%`) |
| `coulomb_1785_trial3_raw_a10` | `(0, 72, 1134, 17, 10, 71, 6)` | `0x39` | `373,248` vs `332,639` | `400,000 / 357,911` (`1.12%`) | Raw Trial 3 (`a = 1.0`): `tol5` FAIL (`-10.88%`), `img1%` FAIL, `1 < n < 3` PASS |
| `coulomb_1785_trial3_raw_a15` | `(0, 72, 1134, 17, 15, 71, 6)` | `0x39` | `373,248` vs `332,639` | `1,350,000 / 357,911` (`3.77%`) | Raw Trial 3 (`a = 1.5`): `3.77%` dipole image deficit (`> 1%`) |
| `coulomb_1785_micrometer_only_trap_2_3` | `(252, 36, 1134, 17, 10, 71, 6)` | `0xb9` | `373,248` vs `332,639` | `400,000 / 357,911` (`1.12%`) | Micrometer-only gives `289/288 (+0.35%)`; true `tau = mic + d` rejects (`-10.88%`) |
| `coulomb_1785_ideal_9deg_576deg` | `(252, 36, 1134, 18, 10, 75, 6)` | `0xff` | `373,248 == 373,248` | `400,000 / 421,875` (`0.95%`) | Coulomb p. 574 ideal `9° / 576°` Trial 3: exact $1/r^2$, `img1%` PASS |
| `coulomb_1785_trials_1_2_degrees` | `(0, 36, 126, 18, 1, 30, 1)` | `0xff` | `46,656 == 46,656` | `400 / 27,000` (`0.01%`) | Integer-degree Trials 1–2 (`36 * 36^2 = 144 * 18^2 = 46,656`) |
| `exact_inv_r_boundary` | `(0, 100, 150, 50, 10, 74, 5)` | `0xf1` | `1,000,000` vs `500,000` | `400,000 / 405,224` (`0.99%`) | Exact $1/r$ tie (`tau2 = 150 + 50 = 200`, `tau2*d2 == tau1*d1 == 10,000`): `STEEPER_INV_R` cleared (`0`) |
| `exact_inv_r3_boundary` | `(0, 100, 750, 50, 10, 73, 5)` | `0xa9` | `1,000,000` vs `2,000,000` | `400,000 / 389,017` (`1.03%`) | Exact $1/r^3$ tie (`tau2 = 800`): `SHALLOWER_INV_R3` cleared (`0`) |
| `u32_wrap_5000_1000_and_a1000` | `(4000, 1000, 19500, 500, 1000, 7400, 250)` | `0xff` | `5,000,000,000 == 5,000,000,000` | `400,000,000,000 / 405,224,000,000` | Both `prod1 = 5e9` and `img_num = 4e11` overflow `u32` (`2^32`) |
| `f64_exact_r2_trap_391_340` | `(9, 391, 189, 340, 10, 100, 20)` | `0xff` | `61,152,400 == 61,152,400` | `400,000 / 1,000,000` (`0.40%`) | Exact $400 (391/340)^2 = 529$; IEEE-754 `f64` gives `528.9999999999999` |
| `f64_exact_r2_trap_378_280` | `(22, 378, 449, 280, 10, 100, 20)` | `0xff` | `57,153,600 == 57,153,600` | `400,000 / 1,000,000` (`0.40%`) | Exact $400 (378/280)^2 = 729$; IEEE-754 `f64` gives `729.0000000000001` |
| `f64_exact_r3_tie_trap_7980_7600` | `(20, 7980, 1661, 7600, 10, 100, 400)` | `0xed` | `509,443,200,000` vs `534,915,360,000` | `400,000 / 1,000,000` (`0.40%`) | Exact $8000 (7980/7600)^3 = 9261$; IEEE-754 `f64` falsely sets `< 1/r^3` |
| `zero_d_and_touching_spheres_rejected` | `(0, 0, 126, 18, 10, 20, 0)` | `0x00` | `0` vs `0` | `400,000 / 8,000` | Rejects `d1 = 0` singularity and touching spheres (`2*10 == 20`) |

---

## 4. Dual-Host Throughput & Peak RSS Benchmarks

Workload: `8 x 65,792 = 526,336` frames/trial (`7,368,704 B -> 17,369,088 B`, 5 timed trials after warmup; Python references run 1x corpus = `65,792` frames, 5 trials for `float`, 3 for `Fraction`). Full stdout bytes (including exact expected faulty streams for `u32`/`f32`/`f64`) and empty stderr are verified on warmup and every trial outside the timer. Peak RSS is measured via a compiled `fork+execve+wait4` `ru_maxrss` C harness (eliminating Python's parent RSS floor). All ratios are rounded with `ROUND_HALF_UP`.

### Host A — WSL2 x86-64-v3 (`6.18.58.1-microsoft-standard-WSL2`, `benchmark.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `coulomb_io.o3` (`o3=True, whole_program=True`, proved)** | **13.781** | **38.194** | **256** | **0** |
| Rattle `coulomb_io` (`o3=False`, proved) | 27.075 | 19.440 | 256 | 0 |
| C `gcc -O2` exact `u64` | 13.391 | 39.306 | 1,356 | 0 |
| C `gcc -O3` exact `u64` | 12.658 | 41.580 | 1,356 | 0 |
| C `gcc -O2` naive wrapping `u32` | 16.992 | 30.975 | 1,356 | **62,259** (`40,015` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 15.005 | 35.077 | 1,356 | **4,757** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 16.420 | 32.055 | 1,356 | **4,529** |
| Python `float` (`f64`, in-process, `65,792` frames) | 25.853 | 2.5448 | 43,784 | **4,529** |
| Python `fractions.Fraction` (in-process, `65,792` frames) | 423.838 | 0.15523 | 57,540 | 0 |

- **WSL2 summary**: `coulomb_io.o3` delivers **`1.96x`** speedup over `coulomb_io` (`o3=False`) while keeping identical `256 KiB` Peak RSS (`5.3x` lower than `gcc -O2` and `gcc -O3` at `1,356 KiB`, `171.0x` lower than Python `float`, `224.8x` lower than Python `Fraction`). Relative to unverified C exact `u64`, `coulomb_io.o3` reaches `0.97x` of `gcc -O2` and `0.92x` of `gcc -O3`, while running `15.0x` faster than Python `float` and `246.0x` faster than Python `Fraction`.

### Host B — Bare-Metal Linux x86-64-v3 (`7.0.0-48-generic`, `baremetal_replay.json`)

| Implementation | Median (ms) | Throughput (M frames/s) | Peak RSS (KiB) | Corpus Mismatches (`/ 65,792`) |
|---|---:|---:|---:|---:|
| **Rattle `coulomb_io.o3` (`o3=True, whole_program=True`, proved)** | **17.843** | **29.498** | **192** | **0** |
| Rattle `coulomb_io` (`o3=False`, proved) | 18.582 | 28.325 | 192 | 0 |
| C `gcc -O2` exact `u64` | 20.453 | 25.733 | 1,336 | 0 |
| C `gcc -O3` exact `u64` | 18.482 | 28.478 | 1,448 | 0 |
| C `gcc -O2` naive wrapping `u32` | 18.202 | 28.917 | 1,336 | **62,259** (`40,015` flag) |
| C `gcc -O2` IEEE-754 `f32` (`-ffp-contract=off`) | 17.201 | 30.599 | 1,444 | **4,757** |
| C `gcc -O2` IEEE-754 `f64` (`-ffp-contract=off`) | 19.566 | 26.900 | 1,336 | **4,529** |
| Python `float` (`f64`, in-process, `65,792` frames) | 31.357 | 2.0981 | 44,232 | **4,529** |
| Python `fractions.Fraction` (in-process, `65,792` frames) | 459.510 | 0.14318 | 58,184 | 0 |

- **Bare-metal summary**: `coulomb_io.o3` delivers **`1.04x`** speedup over `coulomb_io` (`o3=False`) at `192 KiB` Peak RSS (`7.0x` lower than `gcc -O2` at `1,336 KiB`, `7.5x` lower than `gcc -O3` at `1,448 KiB`, `230.4x` lower than Python `float`, `303.0x` lower than Python `Fraction`). Relative to unverified C exact `u64`, `coulomb_io.o3` achieves `1.15x` of `gcc -O2` and `1.04x` of `gcc -O3` in this median run (`min 16.738 ms`, `max 19.734 ms` vs `gcc -O3` `min 15.162 ms`, `max 20.281 ms`), while running `14.1x` faster than Python `float` and `206.0x` faster than Python `Fraction`.

---

## 5. Eight Mutually Distinct `RattleTheorem` Negative Controls

Every control fails specifically inside `RattleTheorem` (exit `1`) on its exact file, line, and proof goal (`tests/test_coulomb_io.py` enforces all `8 x 7 = 56` pairwise cross-swaps plus altered-line/goal rejections):

1. `allow_zero_d.txt`: drops `d1 > 0` in `valid_torsion_pair` -> fails `core/src/lib.rt:46:1`, `goal returns, line 54` (`valid_torsion_pair`).
2. `use_mic_only.txt`: replaces `tau = mic + d` with micrometer-only `mic` in `is_coulomb_exact` -> fails `core/src/lib.rt:59:1`, `goal returns, line 71` (`is_coulomb_exact`).
3. `relax_tol_5pct.txt`: relaxes `19..21 / 20` (`±5%`) to `18..22 / 20` (`±10%`) -> fails `core/src/lib.rt:76:1`, `goal returns, line 90` (`is_coulomb_within_tol5`).
4. `flip_inv_r3_ineq.txt`: relaxes strict `<` to `<=` in `is_shallower_than_inv_r3` -> fails `core/src/lib.rt:112:1`, `goal returns, line 124` (`is_shallower_than_inv_r3`).
5. `wrong_image_coeff.txt`: corrupts dipole image coefficient `400 * a^3` (`4 * (a/s)^3 <= 1/100`) to `200 * a^3` -> fails `core/src/lib.rt:140:1`, `goal returns, line 144` (`img_num_u64`).
6. `swap_endian.txt`: swaps bytes in `decode_u16_le` -> fails `core/src/lib.rt:240:1`, `goal returns, line 243` with explicit counterexample `b0 = 1, b1 = 0`.
7. `status_truncated.txt`: returns `Ok(())` instead of `Err(1)` on trailing truncated bytes -> fails `app/proofs/Lib.antt:391:37` (`result-Result-make-Ok` vs `IsDone`).
8. `claim.txt`: flips `may_panic = false` to `may_panic = true` -> fails `app/proofs/Guarantee.antt:25:9` (`claim = refl`, `true` expected vs `false` found).

---

## 6. Provenance, TCB Caveats, & AI-Assistance Disclosure

- **Primary source & upstream attribution**: Historical torsion-balance readings follow C.-A. Coulomb, *Premier Mémoire sur l'Électricité et le Magnétisme* (*Mém. Acad. Roy. Sci.*, 1785 vol., printed 1788; Paris: Chez Bachelier 1789 offprint collection, pp. 573–576; Internet Archive `mmoiressurllectr00coul`), audited in merged `contributions/coulomb-source/three-trials-exponent.json`. Independent open PR `#527` also highlighted the `289/288` micrometer-only trap on Trials 2–3; this package independently proves `tau = mic + d` in zero-axiom `native.Rat` specifications and compiles dual Stage 3 x86-64 ELFs.
- **Trusted Computing Base**: Rattle compiler (`anthropics/rattle@3237c1496bb7566637d2bacf51c67d8c984d4e56`), AnTT kernel, LLVM/Cranelift code generator, Bazel action sandbox, Linux kernel syscall interface (`read`/`write`), and x86-64-v3 host hardware. The formal proof covers the discrete rational/integer torsion-balance, power-law bracketing, leading-order `4*(a/s)^3` conducting-sphere image residual, zero-point gate, and streaming byte protocol; it does not prove continuous electrostatics, full multi-term capacitance series beyond leading `(a/s)^3`, wire-linearity physics, or non-x86-64 architectures.
- **AI-Assistance Disclosure**: Specifications, zero-axiom proofs, streaming implementation, replay/benchmark harnesses, and documentation were authored with AI assistance and mechanically checked by `RattleTheorem`, `RattleVerdict --no-fallback --checked-logic`, independent `fractions.Fraction` replay on two x86-64-v3 Linux hosts, and 8 negative controls.
