# Stage 3C verified x86-64 ELF: Snell-Descartes half-chord refraction (`snell_io`)

**20 December 2026 · A self-contained, statically linked x86-64 Linux (AVX2) executable (`snell_io.elf`, `79,664` bytes, `ET_DYN`, zero `PT_INTERP`, entry `0x3320`, SHA-256 `88f1dd50af0c85bd8d3b11f93d6e0e2e47a2009db78dee7e364b842cb4289919`) passed `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict (--no-fallback) -> RattlePublish` on `anthropics/rattle@3237c149` (zero axioms, all 5 project actions `cacheHit = false`), matched exact `Fraction` Descartes refraction across 65,792 4D-grid/stress frames + 10,000 irregular-write pipe frames + a 3:2 glass-to-air (`R = 240`) reversibility & TIR sweep + 12 edge/truncation/`/dev/full` cases across two distinct x86-64 Linux hosts with AVX2, and rejected 5 targeted negative controls inside `RattleTheorem`.**

[Receipt](receipt.json) · [Five selected actions](actions.selected.json) · [Positive build log](positive.txt) · [Build-host benchmark](benchmark.json) · [Bare-metal Linux replay & benchmark](baremetal_replay.json) · [Package README](../../../kernel/snell_io/README.md)

## Protocol & examples

`snell_io` streams 4-byte frames `[n1: u8, n2: u8, h1: u8, radius: u8]` from stdin (`fd 0`) in 4,096-byte chunks (`1,024` frames) with `0..3`-byte cross-read carry preservation, writing four bytes `[status, num_lo, num_hi, den]` per frame to stdout (`fd 1`): `[1, num_lo, num_hi, n2]` iff the ray is valid (`0 < n1, 0 < n2, 0 < radius, h1 <= radius`) and transmits ($\sin\theta_2 = \frac{n_1 (h_1/R)}{n_2} \le 1$ in $\mathbb{Q}$, returning the exact unreduced refracted half-chord $h_2 = (n_1 h_1)/n_2$ with `num = num_lo + 256*num_hi = n1*h1`), `[2, 0, 0, 0]` iff the ray is valid and undergoes total internal reflection ($\sin\theta_2 > 1$ in $\mathbb{Q}$), and `[0, 0, 0, 0]` iff the frame is out of domain.

| Input frame `(n1, n2, h1, radius)` | Exact $\sin\theta_2$ in $\mathbb{Q}$ | Exact Descartes decision | Output bytes | Exit status |
| --- | --- | --- | --- | ---: |
| `(3, 4, 87, 100)` | `261/400` | Transmits (`h2 = 261/4`, no truncation to `65`) | `01 05 01 04` | `0` |
| `(25, 7, 7, 25)` | `1` | Critical grazing transmits (`h2 = 175/7 = 25`; `f64` `(n1*(h1/R))/n2` gives `1.0000000000000002 > 1`) | `01 af 00 07` | `0` |
| `(25, 7, 8, 25)` | `8/7` | Total internal reflection (`+1` past critical) | `02 00 00 00` | `0` |
| `(255, 255, 255, 255)` | `1` | Max `u16` optical moment (`65,025 <= 65,535`, `h2 = 65025/255 = 255`) | `01 01 fe ff` | `0` |
| `(3, 2, 71, 100)` | `213/200` | Total internal reflection (glass → air) | `02 00 00 00` | `0` |
| `(1, 0, 0, 1)` | `n2 = 0` | Out of domain (`status = 0`) | `00 00 00 00` | `0` |
| `(3, 4, 101, 100)` | `h1 > R` | Out of domain (`status = 0`) | `00 00 00 00` | `0` |
| Valid 4-byte frame + `1..3` trailing bytes | Truncated stream | Flushes complete frame, rejects dangling tail | `01 05 01 04` | `1` |
| Valid 4-byte frame → `/dev/full` | Write failure | Reports `WriteFailed` | — | `2` |

## What was checked

1. **Anti-cheating proof chain (zero axioms)**:
   - [`core/specs/Lib.antt`](../../../kernel/snell_io/core/specs/Lib.antt) specifies `SnellExistsRat`, `SnellTransmitsRat`, `TotalInternalReflectionRat`, and `ExactRefractedPair` directly in `native.Rat` ($\mathbb{Q}$); [`app/specs/Lib.antt`](../../../kernel/snell_io/app/specs/Lib.antt) defines `valid_incident_b`, `transmits_b`, and `frame_status` directly in `native.Rat` (`rat_leb (sin_incident h1 r) 𝟙` and `rat_leb (sin_refracted n1 n2 h1 r) 𝟙`) without mentioning `SnellTransmitsNat` or `n1 * h1 <= n2 * radius`.
   - [`actions.selected.json`](actions.selected.json) records all 5 fresh project actions (`cacheHit: false`, `exitCode: 0`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, `--define=checked=off`, `--no-fallback`, `--checked-logic`).
   - [`snell_io.elf`](snell_io.elf) is stored as a non-executable (`0644`) fixture in Git, byte-identical to `.verdict`; execution requires **x86-64 Linux with AVX2** (the Rattle runtime executes AVX2 instructions such as `vpbroadcastq` in `rattle_fill`). See [`NOTICE.txt`](NOTICE.txt) for upstream Rattle/musl/AnTT notices.
2. **Five paired semantic negative controls (all rejected in `RattleTheorem`, exit `1`)**:

| Deliberate mutation | Expected failure (`RattleTheorem`) | Recorded diagnostic |
| --- | --- | --- |
| `allow_tir_as_transmit`: `optical_moment(n1, h1) <= optical_moment(n2, radius)` → `true` in `core/src/lib.rt` | `openscilang_snell_core` `snell_transmits` return goals (`line 33`: `returns`, `returns-clause-rat_sine`, `returns-clause-cleared`) | [`allow_tir_as_transmit.txt`](allow_tir_as_transmit.txt) |
| `swap_indices_refract`: `optical_moment(n1, h1)` → `optical_moment(n2, h1)` in `core/src/lib.rt` | `openscilang_snell_core` `snell_refract_exact` return goal (`line 71`, `ExactRefractedPair`) | [`swap_indices_refract.txt`](swap_indices_refract.txt) |
| `swap_endian`: swap `lo`/`hi` output bytes in `app/src/main.rt` | `snell_io` `encode_chunk` loop invariant (both low/high byte goals, `app/proofs/Lib.antt:94-95`) | [`swap_endian.txt`](swap_endian.txt) |
| `status_truncated`: return `Ok(())` on `carry > 0` at EOF in `app/src/main.rt` | `snell_io` `stream_snell` exit proof (`app/proofs/Lib.antt:253`, `IsDone` vs `Truncated`) | [`status_truncated.txt`](status_truncated.txt) |
| `claim`: change `may_panic = false` → `true` in `Guarantee.antt` | `snell_io` whole-program guarantee (`app/proofs/Guarantee.antt:25`, `claim = refl`) | [`claim.txt`](claim.txt) |

3. **Exhaustive 4D-grid, optical reversibility/TIR sweep, irregular-write pipe, & cross-host bare-metal replay**:
   - All `65,792` corpus frames (`16^4 = 65,536` exhaustive `[0..15]^4` grid + `256` Descartes, IEEE-754 critical-grazing, `u16`-max `65,025`, and invalid stress frames; `23,652` transmitted, `6,974` TIR, `35,166` out-of-domain; input SHA-256 `493d39239b3a8dd11098300daf995db749bd6661b02c7ecb13b91cee750e0ca5`, output SHA-256 `ec26cf3861135abc7489526e15bd24ca849fc5fbf59d4e34b2a210a7a91c54aa`).
   - `10,000` frames (`40,000` bytes spanning `>9` internal 4,096-byte buffers) fed over an OS pipe using attempted irregular write chunk sizes `(1, 2, 3, 5, 7, 11, 17, 4095, 1, 4097, 253)` (note: OS kernel pipes may coalesce adjacent writes rather than forcing every `read(0)` boundary; arbitrary short-read split boundaries for all `carry ∈ 0..3` are proved statically by `stream_snell`'s `RattleTheorem` invariant).
   - `3:2` glass-to-air optical sweep (`R = 240`, `h1 = 0..240`): `161` transmitted (`h1 = 0..160`), `80` TIR (`h1 = 161..240`), `81` exact-integer reversible round-trip pairs (`(3, 2, h1, 240) -> (2, 3, h2, 240) -> h1`), and deterministic IEEE-754 critical-grazing witness `(25, 7, 7, 25)` transmitted (trace SHA-256 `dbb30f317fd433f56b4ad5f7e41a6d253d3d181b700b74ab3b4317f57b2e0ea2`).
   - All `11` edge/truncation cases (empty stream, flagship frames, all `1..3` trailing partial bytes alone and after a valid frame returning exit `1`) and `/dev/full` write error (`exit 2`).
   - Replayed on both the build host (`6.18.58.1-microsoft-standard-WSL2`, x86-64 AVX2) and a separate native bare-metal Linux host (`7.0.0-48-generic`, x86-64 AVX2, `env={}`): identical transcript SHA-256 `39b601e78bf019d2948d19cd71c321f89e5725f09b9b9769370f0de76dfce7cc`.

## Empirical throughput benchmark (honest dual-host reporting)

Streaming binaries process `10 × 65,792 = 657,920` frames (`2.63 MB` stdin + `2.63 MB` stdout) per trial over identical 4,096-byte / 4,096-byte pipe framing (`1` warmup + `5` timed trials, `env={}`, **including** process spawn and 5.26 MB kernel pipe I/O; full stdout bytes and empty stderr are verified after **every** timed trial outside the timer). Python timings run pure in-process evaluation over pre-unpacked `65,792` frames without IPC or struct packing (`1` warmup + `5` timed trials for `float`, `1` warmup + `3` timed trials for exact `Fraction`). The verified Rattle binary was built with default `proved = True, fallback = False` (without `o3 = True`).

| Implementation | Build host (`6.18.58.1` WSL2, x86-64 AVX2) | Bare-metal Linux (`7.0.0-48-generic`, x86-64 AVX2) | Exact-`Fraction` oracle agreement |
| --- | --- | --- | --- |
| **Verified Rattle ELF (`snell_io.elf`)** | **361.57 M frames/s** (`2.77 ns/frame`, med `1.820 ms`, range `1.721–2.320 ms`) | **171.85 M frames/s** (`5.82 ns/frame`, med `3.828 ms`, range `3.697–4.534 ms`) | **0 mismatches** (`657,920/657,920` every trial) |
| Unverified C (`gcc -O2`) integer stream | 136.66 M frames/s (`7.32 ns/frame`, med `4.814 ms`) | 192.15 M frames/s (`5.20 ns/frame`, med `3.424 ms`) | 0 mismatches (`657,920/657,920` every trial) |
| Unverified C (`gcc -O2`) `f64` stream (`(n1*(h1/R))/n2`) | 229.75 M frames/s (`4.35 ns/frame`, med `2.864 ms`) | 169.15 M frames/s (`5.91 ns/frame`, med `3.889 ms`) | **170 critical-grazing mismatches/trial** |
| Python `float` (in-process, no IPC, `(n1*(h1/R))/n2`) | 25.65 M frames/s (`38.99 ns/frame`, med `2.565 ms` / 65.8k) | 19.26 M frames/s (`51.93 ns/frame`, med `3.417 ms` / 65.8k) | **17 critical-grazing mismatches/corpus** |
| Python exact `Fraction` (in-process, no IPC) | 1.052 M frames/s (`950.26 ns/frame`, med `62.519 ms` / 65.8k) | 0.856 M frames/s (`1,168.49 ns/frame`, med `76.877 ms` / 65.8k) | Oracle |

Takeaway: on the build host (WSL2), the verified ELF outpaced unverified `gcc -O2` integer C (`361.57` vs `136.66 M frames/s`), whereas on native bare-metal Linux (`7.0.0-48-generic`), unverified `gcc -O2` integer C was `1.12×` faster (`192.15` vs `171.85 M frames/s`, consistent with default `proved = True` without `o3 = True`). Across both hosts, the verified binary runs `8.9×–14.1×` faster than in-process Python `float` and `201×–344×` faster than in-process Python `Fraction` while including full process spawn and 5.26 MB kernel pipe I/O. The `17` critical-grazing misclassifications per corpus (`170` per 10× trial, e.g. `(25, 7, 7, 25)` and `(41, 7, 7, 41)` where `n1 * (h1 / R) / n2 = 1.0000000000000002 > 1.0`) are specific to the direct sine-ratio evaluation order `(n1 * (h1 / R)) / n2`; on the same corpus, `(n1 / n2) * (h1 / R)` produces `15` mismatches, `(n1 * h1) / (n2 * R)` produces `0` mismatches on `u8` inputs (since products `<= 65,025` are exact in `f64`), and trigonometric formulations such as `0.13 * sin(asin(0.11 / 0.13)) / 0.11` for `(13, 11, 11, 13)` depend additionally on host `libm` rounding.

## Check the record & caveats

- Run `sha256sum -c SHA256SUMS` in this directory (`SHA256SUMS` covers all 12 files except `SHA256SUMS` and `README.md`, matching `evidence/rattle/circuit-io/`, `evidence/rattle/velocity-io/`, and `evidence/rattle/heat-io/`).
- `receipt.json`, `actions.selected.json`, `benchmark.json`, `baremetal_replay.json`, `positive.txt`, and `snell_io.elf` retain their exact original bytes (`positive.txt` matches `receipt.json["positive"]["log_sha256"]` verbatim). The five negative-control `*.txt` build logs replace the local build directory prefix with `$BUILD_ROOT`; their public digests therefore differ from `log_sha256` in `receipt.json`.
- Scope & TCB caveats follow [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`kernel/snell_io/README.md`](../../../kernel/snell_io/README.md): the compiler itself has no theorem, execution requires x86-64 Linux with AVX2, I/O can block (no termination claim on `main`), and independent clean-host rebuilds remain welcome.

## 中文摘要

本阶段 3C 交付自包含、静态链接的 x86-64 Linux（需 AVX2）可执行文件 `snell_io.elf`（`79,664` 字节，零 `PT_INTERP`，入口 `0x3320`，摘要 `88f1dd50...`），在固定提交 `anthropics/rattle@3237c149`（零公理、`--define=checked=off`、`--no-fallback`）下以 5 个全新 `cacheHit = false` Bazel 动作通过 `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict -> RattlePublish` 全链路验证。流式规格直接以 `native.Rat`（$\mathbb{Q}$）锚定 Descartes 折射半弦律（$\sin\theta_1 = h_1/R \le 1$ 与 $\sin\theta_2 = \frac{n_1 (h_1/R)}{n_2} \le 1$），透射帧以无截断精确分数 `(num_lo, num_hi, den) = (n1*h1, n2)` 输出（`status = 1`），全反射输出 `[2, 0, 0, 0]`，越界非法帧输出 `[0, 0, 0, 0]`，并证明 4,096 字节（1,024 帧）分块读写、`0..3` 字节跨读余留与退出码（`0` 正常结束、`1` 读错或截断残帧、`2` 写错）。在 65,792 帧 4D 穷举/应力语料（输入摘要 `493d3923...`，输出摘要 `ec26cf38...`）、10,000 帧非对齐管道写入测试、`3:2`（`R = 240`）玻璃→空气光路可逆与全反射扫描（含 IEEE-754 临界掠射见证 `(25, 7, 7, 25)`）及全部 `1..3` 字节截断与 `/dev/full` 写错用例上，构建机（WSL2 `6.18.58.1`）与裸机 Linux（`7.0.0-48-generic`）实跑摘要完全一致（`39b601e7...`），5 组语义负对照全部在 `RattleTheorem` 阶段按预期拦截。端到端流式吞吐（每轮计时外全量校验 stdout 与空 stderr）在两台主机分别达 `361.57 M frames/s`（`2.77 ns/frame`）与 `171.85 M frames/s`（`5.82 ns/frame`，裸机上约为未验证 `gcc -O2` 整数流 `192.15 M frames/s` 的 `0.89×`），并规避了直算 `(n1*(h1/R))/n2` 浮点实现的每轮 `170` 处（每语料 `17` 处）临界掠射误判（注：`(n1/n2)*(h1/R)` 产生 `15` 处误差，`(n1*h1)/(n2*R)` 在 `u8` 乘积精确范围内为 `0` 处）。
