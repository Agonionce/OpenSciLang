# Stage 3D verified x86-64 ELF: Galileo odd-number law & uniform-acceleration kinematics (`galileo_io`)

**20 December 2026 · A self-contained, statically linked x86-64 Linux (AVX2) executable (`galileo_io.elf`, `79,672` bytes, `ET_DYN`, zero `PT_INTERP`, entry `0x3340`, SHA-256 `b1a7f20957752e7de6906faa1709767296af34cf45a04602b7ec00c64ef767bc`) passed `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict (--no-fallback) -> RattlePublish` on `anthropics/rattle@3237c149` (zero axioms, all 5 project actions `cacheHit = false`), matched exact `Fraction` kinematics across 65,792 4D-grid/stress frames + 10,000 irregular-write pipe frames + 256-step rest & moving-start Galileo sweeps (+ exact `u32::MAX` crossing) + 12 edge/truncation/`/dev/full` cases across two distinct x86-64 Linux hosts with AVX2, and rejected 5 targeted negative controls inside `RattleTheorem`.**

[Receipt](receipt.json) · [Five selected actions](actions.selected.json) · [Positive build log](positive.txt) · [Build-host benchmark](benchmark.json) · [Bare-metal Linux replay & benchmark](baremetal_replay.json) · [Package README](../../../kernel/galileo_io/README.md)

## Protocol & examples

`galileo_io` streams 4-byte frames `[v0: u8, a: u8, dt: u8, k: u8]` from stdin (`fd 0`) in 4,096-byte chunks (`1,024` frames) with `0..3`-byte cross-read carry preservation, writing six bytes `[status, b0, b1, b2, b3, b4]` per frame to stdout (`fd 1`, 6,144-byte output buffer), where `(b0..b4)` is the 5-byte little-endian unsigned integer (`u40`) encoding the exact doubled step displacement $2\,\Delta s_k = 2\,s((k+1)\Delta t) - 2\,s(k\,\Delta t)$ (max `8,473,212,675 < 2^40`, exceeding `u32::MAX = 4,294,967,295`): `status = 1` iff $v_0 = 0$ and $\Delta s_0 > 0$ in $\mathbb{Q}$ (Galileo's odd-number law $\Delta s_k = (2k+1)\Delta s_0$ holds strictly; computed via `odd_step_doubled`), `status = 2` iff $v_0 > 0$ and $\Delta s_0 > 0$ in $\mathbb{Q}$ (rest premise fails for $k > 0$; computed via exact `trapezoid_step_doubled`), and `status = 0` iff $\Delta s_0 \le 0$ in $\mathbb{Q}$ (`dt = 0` or `v0 = a = 0`).

| Input frame `(v0, a, dt, k)` | Exact $2\,\Delta s_k$ | Classification | Output bytes (`u40 LE`) | Exit status |
| --- | ---: | --- | --- | ---: |
| `(0, 10, 1, 0)` | `10` | Rest odd-number law (`1×Δs_0`) | `01 0a 00 00 00 00` | `0` |
| `(0, 10, 1, 3)` | `70` | Rest odd-number law (`7×Δs_0`) | `01 46 00 00 00 00` | `0` |
| `(0, 255, 255, 129)` | `4,294,576,125` | Just below `u32::MAX` (`b4 = 0x00`) | `01 fd 07 fa ff 00` | `0` |
| `(0, 255, 255, 130)` | `4,327,738,875` | Just above `u32::MAX` (`b4 = 0x01`, wraps in `u32`) | `01 fb 0d f4 01 01` | `0` |
| `(0, 255, 255, 255)` | `8,473,082,625` | Max rest `odd_step_doubled` (`> u32::MAX`) | `01 01 fb 08 f9 01` | `0` |
| `(7, 10, 1, 3)` | `84` | Non-zero `v0` (`< 7×24 = 168`, gap `4·3·7·1 = 84`) | `02 54 00 00 00 00` | `0` |
| `(255, 255, 255, 255)` | `8,473,212,675` | Max `trapezoid_step_doubled` (`< 2^40`) | `02 03 f7 0a f9 01` | `0` |
| `(0, 255, 0, 10)` | `0` | Degenerate (`dt = 0`, `status = 0`) | `00 00 00 00 00 00` | `0` |
| `(0, 0, 10, 5)` | `0` | Degenerate (`v0 = a = 0`, `status = 0`) | `00 00 00 00 00 00` | `0` |
| Valid 4-byte frame + `1..3` trailing bytes | Truncated stream | Flushes complete frame, rejects dangling tail | `01 46 00 00 00 00` | `1` |
| Valid 4-byte frame → `/dev/full` | Write failure | Reports `WriteFailed` | — | `2` |

## What was checked

1. **Anti-cheating proof chain (zero axioms)**:
   - [`core/specs/Lib.antt`](../../../kernel/galileo_io/core/specs/Lib.antt) specifies the target kinematic predicates `disp_rat v0 a t = v0 * t + (1/2) * a * t^2`, `step_disp_rat`, and `step_doubled_disp` purely as differences `s((k+1)*dt) - s(k*dt)`, omitting `(2*k + 1)` and any trapezoidal dependency (while separately defining comparator definitions `trapezoid_doubled`, `euler_left_doubled`, and `euler_right_doubled` for discretization-bias theorems in `core/proofs/Lib.antt`).
   - [`app/specs/Lib.antt`](../../../kernel/galileo_io/app/specs/Lib.antt) anchors `step0_pos_b` and `frame_status` directly in `native.Rat` (`rat_leb (step_disp_rat v0 a dt 0) (nat 0)`) and defines `frame_doubled` directly as `step_doubled_disp`, with zero mention of `(2*k + 1)` or `trapezoid_doubled`.
   - [`actions.selected.json`](actions.selected.json) records all 5 fresh project actions (`cacheHit: false`, `exitCode: 0`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, `--define=checked=off`, `--no-fallback`, `--checked-logic`).
   - [`galileo_io.elf`](galileo_io.elf) is stored as a non-executable (`0644`) fixture in Git, byte-identical to `.verdict`; execution requires **x86-64 Linux with AVX2** (the Rattle runtime executes AVX2 instructions such as `vpbroadcastq` in `rattle_fill`). See [`NOTICE.txt`](NOTICE.txt) for upstream Rattle/musl/AnTT notices.
2. **Five paired semantic negative controls (all rejected in `RattleTheorem`, exit `1`)**:

| Deliberate mutation | Expected failure (`RattleTheorem`) | Recorded diagnostic |
| --- | --- | --- |
| `wrong_odd_factor`: `2 * (k as u64) + 1` → `2 * (k as u64) + 2` in `core/src/lib.rt` | `openscilang_galileo_core` `odd_step_doubled` return goal (`line 45`, `result ≡ specs.step_doubled_disp 0 a dt k`) | [`wrong_odd_factor.txt`](wrong_odd_factor.txt) |
| `left_euler_drift`: `(v_start + v_end) * step` → `(v_start + v_start) * step` in `core/src/lib.rt` | `openscilang_galileo_core` `trapezoid_step_doubled` return goal (`line 72`, `result ≡ specs.step_doubled_disp v0 a dt k`) | [`left_euler_drift.txt`](left_euler_drift.txt) |
| `swap_endian`: swap `b0`/`b1` output bytes in `app/src/main.rt` | `galileo_io` `encode_chunk` loop invariant (both `byte0`/`byte1` goals, `app/proofs/Lib.antt:100-101`, `(6*k+1)` & `(6*k+2)`) | [`swap_endian.txt`](swap_endian.txt) |
| `status_truncated`: return `Ok(())` on `carry > 0` at EOF in `app/src/main.rt` | `galileo_io` `stream_galileo` exit proof (`app/proofs/Lib.antt:236`, `IsDone` vs `Truncated`) | [`status_truncated.txt`](status_truncated.txt) |
| `claim`: change `may_panic = false` → `true` in `Guarantee.antt` | `galileo_io` whole-program guarantee (`app/proofs/Guarantee.antt:25`, `claim = refl`) | [`claim.txt`](claim.txt) |

3. **Exhaustive 4D-grid, Galileo odd-numbers/$t^2$ & `u32`-overflow sweep, irregular-write pipe, & cross-host bare-metal replay**:
   - All `65,792` corpus frames (`16^4 = 65,536` exhaustive `[0..15]^4` grid + `256` `u32`-overflow, canonical rest/moving, and degenerate stress frames; `3,758` rest odd-number law, `57,693` non-zero `v0`, `4,341` degenerate, including `196` frames exceeding `u32::MAX = 4,294,967,295`; input SHA-256 `14e757914a4f850ae5a954d485f5d61d1215fa516d1d84855cf246da57d1c6b4`, output SHA-256 `21a0ef8c9c727629cc947358393aef3e91fbb913dde40abc7d0c3ac4a33054f4`).
   - `10,000` frames (`40,000` bytes in -> `60,000` bytes out spanning `>9` internal 4,096/6,144-byte buffers) fed over an OS pipe using attempted irregular write chunk sizes `(1, 2, 3, 5, 7, 11, 17, 4095, 1, 4097, 253)` (note: OS kernel pipes may coalesce adjacent writes rather than forcing every `read(0)` boundary; arbitrary short-read split boundaries for all `carry ∈ 0..3` are proved statically by `stream_galileo`'s `RattleTheorem` invariant).
   - Galileo kinematics sweep (`trace_sha256` `3f0278d53dcbaf89d1efb6621968d0c9da2cb461bea25a4553b9e7abc24d2e89`):
     - 256-step rest free-fall (`v0 = 0, a = 10, dt = 1, k = 0..255`): exact odd-number ratio `Δs_k = (2k+1)Δs_0` on all 256 steps and exact cumulative $t^2$ sum `Σ (2·Δs_j) = 10·256^2 = 655,360`;
     - 256-step moving-start (`v0 = 7, a = 10, dt = 1, k = 0..255`): `status = 2` on all 256 steps and exact rest-premise deficit `(2k+1)(2·Δs_0) - 2·Δs_k = 4·k·7·1` (`> 0` on all `255` steps `k = 1..255`);
     - Exact `u32::MAX` crossing: `(0, 255, 255, 129) -> 4,294,576,125` (`b4 = 0`) vs `(0, 255, 255, 130) -> 4,327,738,875` (`b4 = 1`), up to `8,473,082,625` (rest) and `8,473,212,675` (moving).
   - All `11` edge/truncation cases (empty stream, flagship frames, all `1..3` trailing partial bytes alone and after a valid frame returning exit `1`) and `/dev/full` write error (`exit 2`).
   - Replayed on both the build host (`6.18.58.1-microsoft-standard-WSL2`, x86-64 AVX2) and a separate native bare-metal Linux host (`7.0.0-48-generic`, x86-64 AVX2, `env={}`): identical transcript SHA-256 `5df9425d7e49b2a89e34ce4c3e57a97e41834b25f5829bd685ee7c3c9269d73d`.

## Empirical throughput benchmark (honest dual-host reporting)

Streaming binaries process `10 × 65,792 = 657,920` frames (`2.63 MB` stdin + `3.95 MB` stdout = `6.58 MB` total pipe I/O) per trial over identical 4,096-byte / 6,144-byte pipe framing (`1` warmup + `5` timed trials, `env={}`, **including** process spawn and 6.58 MB kernel pipe I/O; exact full stdout bytes and empty stderr are verified after **every** timed trial outside the timer, including exact wrapped-`u32` byte-for-byte validation for `c_o2_u32_stream`). Python timings run pure in-process evaluation over pre-unpacked `65,792` frames without IPC (`1` warmup + `5` timed trials for `float`, `1` warmup + `3` timed trials for exact `Fraction`, with per-frame oracle verification outside the timer). The verified Rattle binary was built with default `proved = True, fallback = False` (without `o3 = True`).

| Implementation | Build host (`6.18.58.1` WSL2, x86-64 AVX2) | Bare-metal Linux (`7.0.0-48-generic`, x86-64 AVX2) | Exact-`Fraction` oracle agreement |
| --- | --- | --- | --- |
| **Verified Rattle ELF (`galileo_io.elf`)** | **257.44 M frames/s** (`3.88 ns/frame`, med `2.556 ms`, range `2.215–3.150 ms`) | **136.51 M frames/s** (`7.33 ns/frame`, med `4.819 ms`, range `3.268–5.822 ms`) | **0 mismatches** (`657,920/657,920` every trial) |
| Unverified C (`gcc -O2`) `u64` integer stream | 331.16 M frames/s (`3.02 ns/frame`, med `1.987 ms`) | 174.01 M frames/s (`5.75 ns/frame`, med `3.781 ms`) | 0 mismatches (`657,920/657,920` every trial) |
| Unverified C (`gcc -O2`) `u32` integer stream | 341.00 M frames/s (`2.93 ns/frame`, med `1.929 ms`) | 152.21 M frames/s (`6.57 ns/frame`, med `4.322 ms`) | **1,960 `u32` wraparound mismatches/trial** (exact wrapped stream verified) |
| Python `float` (`f64`, in-process, no IPC) | 9.48 M frames/s (`105.49 ns/frame`, med `6.940 ms` / 65.8k) | 7.44 M frames/s (`134.44 ns/frame`, med `8.845 ms` / 65.8k) | `0` in `f64` (**211 mismatches/corpus under strict per-op binary32**) |
| Python exact `Fraction` (in-process, no IPC) | 0.312 M frames/s (`3,203.12 ns/frame`, med `210.740 ms` / 65.8k) | 0.263 M frames/s (`3,796.56 ns/frame`, med `249.783 ms` / 65.8k) | Oracle |

Takeaway: on both hosts, unverified `gcc -O2` `u64` C is `1.27×–1.29×` faster than the default non-`o3` verified Rattle ELF (`331.16` vs `257.44 M/s` on WSL2; `174.01` vs `136.51 M/s` on bare-metal Linux), while the verified binary runs `18.4×–27.2×` faster than in-process Python `float` and `518×–825×` faster than in-process exact `Fraction` despite including full process spawn and 6.58 MB kernel pipe I/O. It eliminates all `1,960` silent `u32` wraparound overflows per trial (`196` per corpus) seen in narrow 32-bit integer C and all `211` rounding mismatches per corpus seen under strict non-fused per-operation IEEE-754 single-precision (`binary32`: `2.0 * (s(t1) - s(t0))` with `s(t) = v0*t + 0.5*(a*(t*t))`), which depend on intermediate rounding and subtraction. Crossing $2^{24}$ in the endpoints is neither necessary nor sufficient. The tuple `(0,1,17,241)` gives `139588` instead of `139587` with both endpoints below that threshold. The tuple `(128,128,128,128)` gives the exact `539000832` with both endpoints above it. The observed mismatches include frames whose step displacement itself is below $2^{24}$ (e.g. `(0, 17, 19, 255)` with exact $2\Delta s = 3{,}136{,}007$ vs `binary32` `3,136,032`, and `(17, 19, 23, 255)` with exact $5{,}136{,}843$ vs `binary32` `5,136,832`).

## Check the record & caveats

- Run `sha256sum -c SHA256SUMS` in this directory (`SHA256SUMS` covers all 12 files except `SHA256SUMS` and `README.md`, matching `evidence/rattle/circuit-io/`, `evidence/rattle/velocity-io/`, `evidence/rattle/heat-io/`, and `evidence/rattle/snell-io/`).
- `receipt.json`, `actions.selected.json`, `benchmark.json`, `baremetal_replay.json`, `positive.txt`, and `galileo_io.elf` retain their exact original bytes (`positive.txt` matches `receipt.json["positive"]["log_sha256"]` verbatim). The five negative-control `*.txt` build logs replace the local build directory prefix with `$BUILD_ROOT`; their public digests therefore differ from `log_sha256` in `receipt.json`.
- Scope & TCB caveats follow [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`kernel/galileo_io/README.md`](../../../kernel/galileo_io/README.md): the compiler itself has no theorem, execution requires x86-64 Linux with AVX2, I/O can block (no termination claim on `main`), and independent clean-host rebuilds remain welcome.

## 中文摘要

本阶段 3D 交付自包含、静态链接的 x86-64 Linux（需 AVX2）可执行文件 `galileo_io.elf`（`79,672` 字节，零 `PT_INTERP`，入口 `0x3340`，摘要 `b1a7f209...`），在固定提交 `anthropics/rattle@3237c149`（零公理、`--define=checked=off`、`--no-fallback`）下以 5 个全新 `cacheHit = false` Bazel 动作通过 `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict -> RattlePublish` 全链路验证。目标流式规格直接以 `native.Rat`（$\mathbb{Q}$）的一阶运动学差分 $s((k+1)\Delta t) - s(k\Delta t)$ 锚定（目标规格 `step_disp_rat`/`step_doubled_disp` 与 `app/specs` 均不出现 `(2k+1)` 或梯形依赖），每 4 字节帧 `[v0, a, dt, k]` 输出 6 字节 `[status, b0..b4]`（`u40` 小端精确加倍步位移 $2\Delta s_k$，最大值 `8,473,212,675 > u32::MAX`）：`status = 1` 为静止非退化奇数列分支（调用 `odd_step_doubled`），`status = 2` 为非零初速分支（调用精确梯形积分 `trapezoid_step_doubled`），`status = 0` 为退化零步分支，并证明 4,096/6,144 字节分块读写、`0..3` 字节跨读余留与退出码（`0`/`1`/`2`）。在 65,792 帧 4D 穷举/溢出语料（输入摘要 `14e75791...`，输出摘要 `21a0ef8c...`，含 196 帧超 `u32::MAX`）、10,000 帧非对齐管道写入、256 步静止奇数列与 $t^2$ 累计和（`655,360`）/ 256 步非零初速精确亏空 / `u32::MAX` 跨越检验及截断与 `/dev/full` 用例上，构建机（WSL2 `6.18.58.1`）与裸机 Linux（`7.0.0-48-generic`）实跑摘要完全一致（`5df9425d...`），5 组语义负对照全部在 `RattleTheorem` 阶段按预期拦截。端到端流式吞吐（每轮计时外全量逐字节校验 stdout 与空 stderr）在两台主机分别达 `257.44 M frames/s` 与 `136.51 M frames/s`（未验证 `gcc -O2` `u64` C 约快 `1.27×–1.29×`，而验证程序比进程内 Python `Fraction` 快 `518×–825×` 并彻底消除 32 位整数 C 每轮 `1,960` 次静默回绕与严格逐运算 `binary32` 每语料 `211` 处端点 $s_0, s_1 > 2^{24}$ 引发的舍入失配）。
