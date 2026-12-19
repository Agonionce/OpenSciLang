# Stage 3B verified x86-64 ELF: 1D homogeneous rod heat diffusion (`heat_io`)

**19 December 2026 · A self-contained, statically linked x86-64 Linux executable (`heat_io.elf`, `79,656` bytes, `ET_DYN`, zero `PT_INTERP`, entry `0x3380`, SHA-256 `90499293158c07c4287f922cb3747f802c0941ba5f69ee29ae57ac10b3b083b0`) passed `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict (--no-fallback) -> RattlePublish` on `anthropics/rattle@3237c149` (zero axioms, all 5 project actions `cacheHit = false`), matched exact `Fraction` 1D explicit FTCS across 33,038 CFL-grid/stress frames + 10,000 odd-chunk pipe frames + a 40-step fundamental sine-mode PDE trajectory (+ Nyquist refusal) + 23 edge/truncation/`/dev/full` cases across two distinct x86-64 Linux hosts, and rejected 5 targeted negative controls inside `RattleTheorem`.**

[Receipt](receipt.json) · [Five selected actions](actions.selected.json) · [Positive build log](positive.txt) · [Build-host benchmark](benchmark.json) · [Bare-metal Linux replay & benchmark](baremetal_replay.json) · [Package README](../../../kernel/heat_io/README.md)

## Protocol & examples

`heat_io` streams 10-byte frames `[alpha: u8, dt: u8, dx: u8, is_boundary: u8, ul: u16 LE, uc: u16 LE, ur: u16 LE]` from stdin (`fd 0`) in 4,090-byte chunks (`409` frames) with `0..9`-byte cross-read carry preservation, writing three bytes `[status, u_next_lo, u_next_hi]` per frame to stdout (`fd 1`): `[1, lo, hi]` iff $\Delta x > 0$ and $r = (\alpha\,\Delta t)/\Delta x^2 \le 1/2$ in $\mathbb{Q}$ (giving `0` when `is_boundary != 0`, else the nearest-integer FTCS stencil update within `1/2` ULP and obeying the discrete min/max principle), otherwise `[0, 0, 0]`.

| Input frame `(alpha, dt, dx, bnd, ul, uc, ur)` | Fourier number $r$ | Exact FTCS decision | Output bytes | Exit status |
| --- | --- | --- | --- | ---: |
| `(1, 1, 2, 0, 1000, 2000, 3000)` | `1/4` | Accepted interior (`u_next = 2000`) | `01 d0 07` | `0` |
| `(127, 255, 255, 0, 65535, 65535, 65535)` | `127/255` | Accepted max `u32` (`4,261,445,887 < 2^32`, `u_next = 65535`) | `01 ff ff` | `0` |
| `(1, 1, 2, 1, 100, 200, 300)` | `1/4` | Accepted Dirichlet boundary (`u_next = 0`) | `01 00 00` | `0` |
| `(1, 1, 1, 0, 1000, 2000, 3000)` | `1` | Rejected (`r > 1/2` unstable CFL) | `00 00 00` | `0` |
| `(1, 1, 0, 1, 100, 200, 300)` | `dx = 0` | Rejected globally even at boundary | `00 00 00` | `0` |
| Valid 10-byte frame + `1..9` trailing bytes | Truncated stream | Flushes complete frame, rejects dangling tail | `01 d0 07` | `1` |
| Valid 10-byte frame → `/dev/full` | Write failure | Reports `WriteFailed` | — | `2` |

## What was checked

1. **Anti-cheating proof chain (zero axioms)**:
   - [`core/specs/Lib.antt`](../../../kernel/heat_io/core/specs/Lib.antt) specifies `CflStableRat`, `ftcs_step_rat`, `HalfUlpClose`, and `mode_amp_rat` directly in `native.Rat` ($\mathbb{Q}$); [`app/specs/Lib.antt`](../../../kernel/heat_io/app/specs/Lib.antt) defines `cfl_stable_b` directly in `native.Rat` without mentioning `CflStableNat`.
   - [`actions.selected.json`](actions.selected.json) records all 5 fresh project actions (`cacheHit: false`, `exitCode: 0`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, `--define=checked=off`, `--no-fallback`, `--checked-logic`).
   - [`heat_io.elf`](heat_io.elf) is stored as a non-executable (`0644`) fixture in Git, byte-identical to `.verdict`; see [`NOTICE.txt`](NOTICE.txt) for upstream Rattle/musl/AnTT notices.
2. **Five paired semantic negative controls (all rejected in `RattleTheorem`, exit `1`)**:

| Deliberate mutation | Expected failure | Recorded diagnostic |
| --- | --- | --- |
| `relax_cfl`: `<= r_den` → `<= r_den + 1u32` in `core/src/lib.rt` | `openscilang_heat_core` `cfl_stable` return goals (`line 38`, both `CflStableRat` and `CflStableNat`) | [`relax_cfl.txt`](relax_cfl.txt) |
| `stencil_wrong_neighbor`: `r_num * u_right` → `r_num * u_left` in `core/src/lib.rt` | `openscilang_heat_core` `ftcs_interior_step` return goal (`line 81`) | [`stencil_wrong_neighbor.txt`](stencil_wrong_neighbor.txt) |
| `swap_endian`: swap `lo`/`hi` output bytes in `app/src/main.rt` | `heat_io` `encode_chunk` loop invariant (`app/proofs/Lib.antt:135-136`) | [`swap_endian.txt`](swap_endian.txt) |
| `status_truncated`: return `Ok(())` on `carry > 0` at EOF in `app/src/main.rt` | `heat_io` `stream_heat` exit proof (`app/proofs/Lib.antt:297`, `IsDone` vs `Truncated`) | [`status_truncated.txt`](status_truncated.txt) |
| `claim`: change `may_panic = false` → `true` in `Guarantee.antt` | `heat_io` whole-program guarantee (`app/proofs/Guarantee.antt:25`, `claim = refl`) | [`claim.txt`](claim.txt) |

3. **Exhaustive CFL-grid, sine-mode PDE, odd-chunk pipe, & cross-host bare-metal replay**:
   - All `33,038` corpus frames (`32^3 = 32,768` exhaustive `(alpha, dt, dx) in [0..31]^3` grid + `270` extreme `u32`-max, sharp CFL-boundary, non-dyadic, and all `255` non-zero boundary flags; `13,661` accepted, `19,377` rejected; output SHA-256 `be20cbfa108f167e64a1feacd9d7331d7fd6f5690a5ca651cf9999f28fb77482`).
   - `10,000` frames (`100,000` bytes spanning `>24` internal 4,090-byte buffers) fed over a real OS pipe in irregular chunk sizes (`1, 2, 3, 7, 9, 11, 19, 4089, 1, 4091, 4097, 253`) exercising every carry remainder `0..9`.
   - 40-step 1D fundamental sine-mode PDE trajectory (`N = 16`, `r = 1/4`, `U_0 = 10,000`): final midpoint `6,802`, max discrete rounding error `5.3987 ULP <= 20.5 ULP` proved bound, final relative error vs continuous PDE `0.000241`, Nyquist `r = 3/4` batch rejected globally with all-zero responses (trace SHA-256 `ff6eea88854857a5412831c088d95438209ead4c070322382aa4630f8620af6f`).
   - All 9 truncation lengths (`1..9` trailing bytes alone and after a valid frame), empty stream, flagship frames, and `/dev/full` write error (`exit 2`).
   - Replayed on both the build host (`6.18.58.1-microsoft-standard-WSL2`, x86-64) and a separate native bare-metal Linux host (`7.0.0-48-generic`, x86-64, `env={}`): identical transcript SHA-256 `caadf265c8379f15eac7ccfbac2abd456e31734f0b0b1851c0b2fec8bec7434e`.

## Empirical throughput benchmark (honest dual-host reporting)

Streaming binaries process `20 × 33,038 = 660,760` frames (`6.61 MB` stdin + `1.98 MB` stdout) per trial over identical 4,090-byte / 1,227-byte pipe framing (`1` warmup + `5` timed trials, `env={}`, **including** process spawn and 8.59 MB kernel pipe I/O). Python timings run in-process over `33,038` frames without IPC (`5` timed trials for `float`, `3` timed trials for exact `Fraction`). The verified Rattle binary was built with default `proved = True, fallback = False` (without `o3 = True`).

| Implementation | Build host (`6.18.58.1` WSL2, x86-64) | Bare-metal Linux (`7.0.0-48-generic`, x86-64) | Exact-`Fraction` oracle agreement |
| --- | --- | --- | --- |
| **Verified Rattle ELF (`heat_io.elf`)** | **166.71 M frames/s** (`6.00 ns/frame`, med `3.964 ms`, range `3.322–5.640 ms`) | **76.76 M frames/s** (`13.03 ns/frame`, med `8.608 ms`, range `8.063–9.164 ms`) | **0 mismatches** (`660,760/660,760`) |
| Unverified C (`gcc -O2`) integer stream | 61.06 M frames/s (`16.38 ns/frame`, med `10.821 ms`) | 74.46 M frames/s (`13.43 ns/frame`, med `8.874 ms`) | 0 mismatches (`660,760/660,760`) |
| Unverified C (`gcc -O2`) `f64` stream | 121.50 M frames/s (`8.23 ns/frame`, med `5.438 ms`) | 76.44 M frames/s (`13.08 ns/frame`, med `8.644 ms`) | **160 exact-tie mismatches/trial** |
| Python `float` (in-process, no IPC) | 18.52 M frames/s (`54.00 ns/frame`, med `1.784 ms` / 33k) | 5.93 M frames/s (`168.57 ns/frame`, med `5.569 ms` / 33k) | — |
| Python exact `Fraction` (in-process, no IPC) | 0.448 M frames/s (`2,231.33 ns/frame`, med `73.719 ms` / 33k) | 0.155 M frames/s (`6,458.01 ns/frame`, med `213.36 ms` / 33k) | Oracle |

Takeaway: on both hosts, the formally verified streaming x86-64 binary matches or exceeds unverified `gcc -O2` streaming C binaries (~6–13 ns/frame end-to-end including process startup and 8.59 MB kernel pipe I/O), runs ~13× faster than in-process Python `float` and ~496× faster than in-process Python `Fraction` on bare-metal Linux, and avoids the `160` exact-tie rounding mismatches per trial observed in naive IEEE-754 `double` C (`c_o2_f64_stream`) on non-dyadic Fourier numbers.

## Check the record & caveats

- Run `sha256sum -c SHA256SUMS` in this directory (`SHA256SUMS` covers all 12 files except `SHA256SUMS` and `README.md`, matching `evidence/rattle/circuit-io/` and `evidence/rattle/velocity-io/`).
- `receipt.json`, `actions.selected.json`, `benchmark.json`, `baremetal_replay.json`, `positive.txt`, and `heat_io.elf` retain their exact original bytes (`positive.txt` matches `receipt.json["positive"]["log_sha256"]` verbatim). The five negative-control `*.txt` build logs replace the local build directory prefix with `$BUILD_ROOT`; their public digests therefore differ from `log_sha256` in `receipt.json`.
- Scope & TCB caveats follow [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`kernel/heat_io/README.md`](../../../kernel/heat_io/README.md): the compiler itself has no theorem, I/O can block (no termination claim on `main`), and independent clean-host rebuilds remain welcome.

## 中文摘要

本阶段 3B 交付自包含、静态链接的 x86-64 Linux 可执行文件 `heat_io.elf`（`79,656` 字节，零 `PT_INTERP`，入口 `0x3380`，摘要 `90499293...`），在固定提交 `anthropics/rattle@3237c149`（零公理、`--define=checked=off`、`--no-fallback`）下以 5 个全新 `cacheHit = false` Bazel 动作通过 `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict -> RattlePublish` 全链路验证。流式规格直接锚定一维齐次杆显式 FTCS 的有理数傅里叶数 CFL 条件 `dx > 0 ∧ (alpha * dt) / dx^2 <= 1/2`（`native.Rat`）、半 ULP 舍入精度（`HalfUlpClose`）、离散极值原理与 `u32` 无溢出上界（`4,261,445,887 < 2^32`），并证明 4,090 字节（409 帧）分块读写、`0..9` 字节跨读余留与退出码（`0` 正常结束、`1` 读错或截断残帧、`2` 写错）。在 33,038 帧穷举/边界语料、10,000 帧非对齐管道测试、40 步一维基频正弦模态 PDE（含 Nyquist `r = 3/4` 全局拒收）及全部 1..9 字节截断与 `/dev/full` 写错用例上，构建机（WSL2 `6.18.58.1`）与裸机 Linux（`7.0.0-48-generic`）实跑摘要完全一致（`caadf265...`），5 组语义负对照全部在 `RattleTheorem` 阶段按预期拦截。端到端流式吞吐在两台主机分别达 `166.71 M frames/s`（`6.00 ns/frame`）与 `76.76 M frames/s`（`13.03 ns/frame`），并规避了未验证双精度浮点 C 实现每轮 `160` 处半整数舍入失配。
