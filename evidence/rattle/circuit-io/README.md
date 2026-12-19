# A circuit with runtime inputs

A single x86-64 Linux executable reads three unsigned bytes from standard input. In order, they are the whole current in amperes and two whole resistances in ohms. On success it writes **four bytes** in little-endian order for the voltage in volts, then exits 0. The largest output is 130,050. No argument is compiled into the program.

| Input bytes | Voltage | Output bytes |
| --- | ---: | --- |
| `02 03 04` | 14 | `0e 00 00 00` |
| `01 01 ff` | 256 | `00 01 00 00` |
| `ff ff ff` | 130050 | `02 fc 01 00` |

## What was checked

The [pure function](../../../kernel/runtime/src/main.rt) is total. It calls the circuit library, then encodes the result. The independent [I/O specification](../../../kernel/runtime/specs/Lib.antt) defines the reply using the actual bytes read and natural-number arithmetic. The [proof](../../../kernel/runtime/proofs/Lib.antt) relates the read and write calls to that reply. An [equality](../../../kernel/runtime/proofs/Guarantee.antt) checks the generated main guarantee. All 256³ triples are in scope. The program makes a single read of up to three bytes and at most one write. On a short or failed read it returns 1. A short or failed write returns 2 and may have written a prefix. Extra input is outside the frame. I/O can block. The main guarantee makes no termination claim.

The local [build](positive.txt) produced a [receipt](receipt.json). Trace the library theorem, typing, program theorem, verdict and publication in [five selected actions](actions.selected.json). They all ran without cache hits. Other actions may reuse dependencies. The verifier required `--no-fallback` and compared the verdict and published bytes directly. The [stored ELF](circuit_io.elf) is a non-executable test fixture in Git. Verify [SHA256SUMS](SHA256SUMS) and review the sources before any execution. See the [upstream notices](NOTICE.txt) and [license](../../../LICENSE).

| Deliberate change | Rejection |
| --- | --- |
| Feed the first resistance into both arguments | [Response contract](call.txt) |
| Encode volts in big-endian order | [Response contract](endian.txt) |
| Report a failed read as success | [Exit contract proof](status.txt) |

The [runtime tests](../../../kernel/replay_runtime.py) independently add the two voltage drops for 1,488 frames and check three short reads, trailing data and a failed write. These are sampled executions. They do not establish the universal statement. That relies on the proof, the upstream [backend theorem and trust assumptions](../circuit14/#scope-and-trust), and the fidelity of the chosen specification. The records are unsigned. Original log hashes are in the receipt. The manifest covers the redacted public copies. This result makes no claim about a measured circuit, non-integer values, performance or the correctness of the compiler itself.

## Execution on another host

On 19 December 2026 the [GitHub-hosted Ubuntu job](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50505908560/job/155839284553) ran the pinned x86-64 image on Linux 7.0.0-1020-azure. The [recorded transcript](hosted-replay.json) matches the local WSL2 run for all 1,488 full frames and five edge cases. The CI log contains a `CIRCUIT_IO_REPLAY` line with the run and temporary merge commit. The ELF and transcript digests are compared against fixed values in the [test](../../../tests/test_runtime.py). That replay used the existing ELF. A [separate hosted source build](../github-source/) later regenerated the compiler and both program proofs, with matching digests. The original [fixed 14 V example](../circuit14/) is a different executable.

## Repeat the build

Follow the [pinned Linux setup](../../../kernel/README.md#reproduce-on-linux). From a trusted checkout in isolation, use a new directory for each run.

```sh
python3 -I kernel/verify_runtime.py ../rattle --output ../runtime-evidence
```

This builds and runs a new executable. Compare its theorem and ELF digests and the execution transcript with the receipt. Staged BUILD hashes vary with the fresh package names. The [hosted runtime test](../../../tests/test_runtime.py) uses the recorded ELF and an independently pinned digest. It checks execution only. It does not build the compiler or replay the proofs.

## 中文摘要

程序在运行时读取三个字节，依次表示电流和两个电阻，每项为 0–255 的整数。正确读写时，输出四字节小端电压值，最大为 130050 V。程序只读一次。输入不足或读取失败返回 1，写入不足或失败返回 2，写出失败时应丢弃残缺结果。输入末尾多出的字节不属于本帧。程序允许阻塞。

证明覆盖全部 16,777,216 种三元组。实跑检查另取 1,488 组完整输入和五种边界情形。三个故意错误分别在返回值或退出契约上被拦截。在 [GitHub 免费托管的 Ubuntu 主机](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50505908560/job/155839284553) 上复跑同一份 ELF，全部 1,493 个场景的结果摘要与本机一致。编译器自举和程序证明仍在本机完成。
