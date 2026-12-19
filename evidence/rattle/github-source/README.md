# Rebuilding the circuit on another host

On 19 December 2026 UTC, a standard GitHub-hosted Ubuntu 24.04 runner started with a fresh checkout of [OpenSciLang e5b8290](https://github.com/Ephemeral6/OpenSciLang/tree/e5b8290a1aa32615fd2a38c71087e7b07abca2d9) and [Rattle 3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). The [public job](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50507746237/job/155844964569) took 4 h 11 min 41 s. It used no supplied compiler or restored project build cache. The [workflow](https://github.com/Ephemeral6/OpenSciLang/blob/e5b8290a1aa32615fd2a38c71087e7b07abca2d9/.github/workflows/rattle-source.yml) checks out source, downloads build tools and dependencies and calls bootstrap.sh without a compiler argument. It then checks both proofs before comparing the runtime ELF with the repository fixture.

| Independent check | Result on hosted Linux |
| --- | --- |
| [Bootstrap stages](stages.txt) | Stages 4 and 5 and the installed compiler matched byte for byte. The compiler digest matched the [local rebuild](../circuit14/cold/). |
| [Library](library.json) | Same four inputs, compiler digest and Bazel 9.3.1 as the local build. |
| [Fixed program](fixed.json) | Matching program theorem and ELF digests. The 78,976-byte ELF returned 14. The wrong argument and false guarantee both failed. |
| [Runtime program](runtime.json) | Matching program theorem and ELF digests. The 79,584-byte ELF also matched the local file byte for byte. A repeated resistor, wrong byte order and false success all failed. |
| Execution | 1,488 full frames, 3 short reads, 1 trailing-byte case and 1 failed write matched the [local transcript](../circuit-io/receipt.json). |

The proof covers three byte inputs under the [I/O contract](../../../kernel/runtime/specs/Lib.antt). The program can block. Output is valid only after a full read and successful write. It does not establish a physical law, verify the compiler itself or show that every machine can reproduce this run. The earlier [hosted replay](../circuit-io/hosted-replay.json) ran a supplied ELF. This build regenerated it. Only the compiler's final digest, selected inputs and outputs, program theorem digests and execution results are compared across hosts. Intermediate paths, timestamps, action logs and host kernels differ.

## Evidence

[Job metadata](job.json) is a selected set of fields from GitHub's job API. [Stage lines](stages.txt) are timestamped excerpts from that job. The three JSON receipts are parsed from the successive printed JSON objects at the end of its log. The drivers retain their original event labels. The receipts are unsigned. Hashes of build logs and action traces describe files on the ephemeral host, which are not included. [Checksums](SHA256SUMS) cover the published data.

From the repository root, run the following offline check. It compares saved records without running the compiler or either ELF.

```sh
python -B -m unittest discover -s tests -p test_hosted_source.py
```

## 中文摘要

GitHub 标准 Ubuntu 托管机从源码重建了 Rattle，复查电路库和两个程序的证明。编译器、两个程序的定理和机器码摘要均与本地结果一致。固定程序返回 14，运行时程序的 1,493 项执行记录一致，5 项故意引入的错误都被拒绝。

证明覆盖三个独立字节的全部 16,777,216 种组合。读写可能阻塞，须完整读入并成功写出才可采用四字节结果。实际运行是抽样和边界检查。结论依赖上游信任假设与所选规格，不能据此声称编译器本身已经证明或真实电路已经实测。
