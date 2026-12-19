# Stage 3 verified x86-64 ELF: Einstein collinear velocity addition (`velocity_io`)

**19 December 2026 · A self-contained, statically linked x86-64 Linux executable (`velocity_io.elf`, `79,680` bytes, `ET_DYN`, zero `PT_INTERP`, entry `0x3260`, SHA-256 `c87549c52fff7773fc163a2ded3330a6f605434a6269ada7998524909c379c38`) passed `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict (--no-fallback) -> RattlePublish` on `anthropics/rattle@3237c149` (zero axioms, all 5 project actions `cacheHit = false`), matched exact `Fraction` Einstein (1905/1920 §5) on all 65,536 `(p, q)` pairs plus 10,000 odd-chunk pipe pairs and 11 edge cases across two distinct x86-64 Linux hosts, and rejected 4 targeted negative controls inside `RattleTheorem`.**

[Receipt](receipt.json) · [Five selected actions](actions.selected.json) · [Positive build log](positive.txt) · [Build-host benchmark](benchmark.json) · [Bare-metal Linux replay & benchmark](baremetal_replay.json) · [Package README](../../../kernel/velocity_io/README.md)

## Protocol & examples

`velocity_io` streams unsigned byte pairs `(p, q)` from stdin (`fd 0`, speeds $a = p/256$, $b = q/256$ in units of $c$) in 4,096-byte chunks with 1-byte cross-read carry, writing two bytes `[flag, sum]` per pair to stdout (`fd 1`): `[1, p + q]` iff $|G - E| \le E / 1000$ in $\mathbb{Q}$, else `[0, 0]`.

| Input bytes `(p, q)` | Speeds `(a, b)` | Exact Einstein §5 decision | Output bytes | Exit status |
| --- | --- | --- | --- | ---: |
| `00 00` | `(0, 0)` | Accepted (`G = E = 0`, no `0/0`) | `01 00` | `0` |
| `05 0d` | `(5/256, 13/256)` | Accepted (`p*q = 65`) | `01 12` | `0` |
| `06 0b` | `(6/256, 11/256)` | Rejected (`p*q = 66`) | `00 00` | `0` |
| `c0 c0` | `(3/4, 3/4)` | Rejected (`G = 1.5c > c`, `E = 0.96c`) | `00 00` | `0` |
| `05 0d 06` | Truncated odd stream | Flushes `(5, 13)`, rejects dangling `06` | `01 12` | `1` |
| `05 0d` → `/dev/full` | Write failure | Reports `WriteFailed` | — | `2` |

## What was checked

1. **Anti-cheating proof chain (zero axioms)**:
   - [`core/specs/Lib.antt`](../../../kernel/velocity_io/core/specs/Lib.antt) and [`app/specs/Lib.antt`](../../../kernel/velocity_io/app/specs/Lib.antt) never mention `65` or `66`; the stream specification `encode_pairs` uses `native.Rat` directly (`|G - E| <= E / 1000`).
   - [`actions.selected.json`](actions.selected.json) records all 5 fresh project actions (`cacheHit: false`, `exitCode: 0`, compiler SHA-256 `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`, Bazel `9.3.1`, `--define=checked=off`, `--no-fallback`, `--checked-logic`).
   - [`velocity_io.elf`](velocity_io.elf) is stored as a non-executable (`0644`) fixture in Git, byte-identical to `.verdict`; see [`NOTICE.txt`](NOTICE.txt) for upstream Rattle/musl/AnTT notices.
2. **Four paired semantic negative controls (all rejected in `RattleTheorem`, exit `1`)**:

| Deliberate mutation | Expected failure | Recorded diagnostic |
| --- | --- | --- |
| `threshold_66`: `<= 65` → `<= 66` in `core/src/lib.rt` | `openscilang_velocity_core` `classical_within_budget` return goals (line 36) | [`threshold_66.txt`](threshold_66.txt) |
| `swap_output`: swap `[1, sum]` → `[sum, 1]` in `app/src/main.rt` | `velocity_io` `encode_chunk` loop invariant (`app/proofs/Lib.antt:68-69`, concrete counterexamples `2 != 1`, `1 != 0`) | [`swap_output.txt`](swap_output.txt) |
| `status_truncated`: return `Ok(())` on `carry = 1` at EOF | `velocity_io` `stream_velocity` exit proof (`app/proofs/Lib.antt:166`, `IsDone` vs `Truncated`) | [`status_truncated.txt`](status_truncated.txt) |
| `claim`: change `may_panic = false` → `true` in `Guarantee.antt` | `velocity_io` whole-program guarantee (`app/proofs/Guarantee.antt:25`, `claim = refl`) | [`claim.txt`](claim.txt) |

3. **Exhaustive 65,536-pair & cross-host bare-metal replay**:
   - All 65,536 `(p, q)` pairs (131,072 bytes stdin → 131,072 bytes stdout; 795 accepted, 64,741 rejected; output SHA-256 `488a1a721d2697ce493a728f0a797f460adf43e877b62b0ff4d02bf106da9e5c`), plus 10,000 pairs fed over a real OS pipe in odd chunk sizes (`1, 3, 5, 17, 4095, 1, 4097, 255` bytes to exercise cross-read `carry = 1`), plus 10 single/empty/truncated frames and `/dev/full` write failure.
   - Replayed on both the build host (`6.18.58.1-microsoft-standard-WSL2`, Intel x86-64) and a separate native bare-metal Linux host (`7.0.0-48-generic`, AMD x86-64, `env={}`): identical transcript SHA-256 `6c47a2f78bf05494edf3736111cbc60ee27fccb9240aa0309045e0bc8f85e661`.

## Empirical throughput benchmark (honest dual-host reporting)

Streaming binaries process `50 × 65,536 = 3,276,800` pairs (`6.55 MB` stdin + `6.55 MB` stdout) per trial over identical 4,096-byte pipe framing (`1` warmup + `5` timed trials, `env={}`, **including** process spawn and 13.1 MB kernel pipe I/O). Python timings run in-process over `65,536` pairs without IPC (`5` timed trials for `float`, `3` timed trials for exact `Fraction`). The verified Rattle binary was built with default `proved = True, fallback = False` (without `o3 = True`).

| Implementation | Build host (`6.18.58.1` WSL2, Intel x86-64) | Bare-metal Linux (`7.0.0-48-generic`, AMD x86-64) |
| --- | --- | --- |
| **Verified Rattle ELF (`velocity_io.elf`)** | **421.50 M pairs/s** (`2.37 ns/pair`, med `7.774 ms`, range `4.961–9.972 ms`) | **218.15 M pairs/s** (`4.58 ns/pair`, med `15.021 ms`, range `12.043–21.940 ms`) |
| Unverified C (`gcc -O2`) integer stream | 252.39 M pairs/s (`3.96 ns/pair`, med `12.983 ms`) | 269.08 M pairs/s (`3.72 ns/pair`, med `12.178 ms`) |
| Unverified C (`gcc -O2`) `f64` Einstein stream | 563.49 M pairs/s (`1.77 ns/pair`, med `5.815 ms`) | 195.09 M pairs/s (`5.13 ns/pair`, med `16.796 ms`) |
| Python `float` Einstein (in-process, no IPC) | 18.70 M pairs/s (`53.49 ns/pair`, med `3.505 ms` / 65k) | 4.80 M pairs/s (`208.38 ns/pair`, med `13.656 ms` / 65k) |
| Python exact `Fraction` Einstein (in-process, no IPC) | 0.363 M pairs/s (`2,756.81 ns/pair`, med `180.67 ms` / 65k) | 0.130 M pairs/s (`7,716.99 ns/pair`, med `505.74 ms` / 65k) |

Takeaway: the formally verified streaming x86-64 binary operates in the same ~2–5 ns/pair band as unverified `gcc -O2` streaming C binaries (trailing C `f64` (`-O2`) on Intel WSL2 and C integer (`-O2`) on AMD bare-metal Linux, while remaining ~45× faster than in-process Python `float` and ~1,680× faster than in-process Python `Fraction` on bare-metal Linux). Because both ELF and C measurements include process startup and 13.1 MB kernel pipe I/O, they reflect end-to-end streaming cost rather than isolated CPU loop cycles.

## Check the record & caveats

- Run `sha256sum -c SHA256SUMS` in this directory (`SHA256SUMS` covers all files except `SHA256SUMS` and `README.md`, matching `evidence/rattle/circuit-io/`).
- `receipt.json`, `actions.selected.json`, `benchmark.json`, `baremetal_replay.json`, `positive.txt`, and `velocity_io.elf` retain their exact original bytes (`positive.txt` matches `receipt.json["positive"]["log_sha256"]` verbatim). The four negative-control `*.txt` build logs replace the local build directory prefix with `$BUILD_ROOT`; their public digests therefore differ from `log_sha256` in `receipt.json`.
- Scope & TCB caveats follow [`rattle/docs/THREAT_MODEL.md`](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and [`kernel/velocity_io/README.md`](../../../kernel/velocity_io/README.md): the compiler itself has no theorem, I/O can block (no termination claim on `main`), and independent clean-host rebuilds remain welcome.

## 中文摘要

本阶段 3 交付自包含、静态链接的 x86-64 Linux 可执行文件 `velocity_io.elf`（`79,680` 字节，零 `PT_INTERP`，入口 `0x3260`，摘要 `c87549c5...`），在固定提交 `anthropics/rattle@3237c149`（零公理、`--define=checked=off`、`--no-fallback`）下以 5 个全新 `cacheHit = false` Bazel 动作通过 `RattleTheorem -> RattleTyping -> RattleTheorem -> RattleVerdict -> RattlePublish` 全链路验证。流式规格直接锚定爱因斯坦 1905/1920 §5 有理数不等式 `|G - E| <= E / 1000`（规格中绝不出现 65 或 66），并证明 4,096 字节分块读写与跨读 1 字节奇偶进位及退出码（`0` 正常结束、`1` 读错或奇数截断、`2` 写错）。在全部 65,536 组 `(p, q)` 输入、10,000 组奇数分块管道测试及 11 组边界用例上，构建机（WSL2 Intel）与裸机 Linux（AMD `7.0.0-48-generic`）的实跑摘要完全一致（`6c47a2f7...`），且 4 组语义负对照全部在 `RattleTheorem` 阶段因预期证明义务被拦截。端到端流式吞吐在两台主机分别达 `421.5 M pairs/s`（`2.37 ns/pair`）与 `218.2 M pairs/s`（`4.58 ns/pair`），与未验证 `gcc -O2` 同量级。
