# The first OpenSciLang circuit library build

**19 December 2026 · Local library checks passed twice. A [later run](../circuit14/cold/) rebuilt Rattle from source on the same host. Cross-host reproduction remains open.**

[Original receipt](receipt.json) · [Build log](verify.log.txt) · [Control report](control/report.json) · [Failing goal](control/negative.stderr.public.txt#L11-L21) · [Reproduce on Linux](../../../kernel/README.md#reproduce-on-linux)

The integer circuit model takes a current and two resistances. It promises to return the current times the sum of the resistances. We changed one character in the implementation, leaving the specification, proof terms, build rule and compiler unchanged.

| Implementation | Example at 2 A, 3 Ω and 4 Ω | Observed build result |
|---|---|---|
| [Original](https://github.com/Ephemeral6/OpenSciLang/blob/4a5de7821f07e80e93ef281d03ebe2722ab236f7/kernel/src/lib.rt#L22-L26) · `series(r1, r2)` | 2 × (3 + 4) = 14 V | [First build](verify.log.txt) and [repeat](control/positive.stderr.txt) exited 0 |
| [Deliberate error](control/mutant.rt#L25) · `series(r1, r1)` | 2 × (3 + 3) = 12 V | Exit 1 in `RattleTheorem`, at the `circuit` return obligation on line 25 |

The voltages illustrate the mistake by arithmetic. The checker worked with the symbolic contract. Its diagnostic shows that the second argument to `series` was bound to the first resistance. The contract still required the original second resistance. The same mistake is invisible when the two resistances are equal.

### What passed

The build used [OpenSciLang 4a5de78](https://github.com/Ephemeral6/OpenSciLang/tree/4a5de7821f07e80e93ef281d03ebe2722ab236f7/kernel), [Rattle 3237c149](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56), Bazel 9.3.1 and x86-64 Linux under WSL2. Bootstrap started at 08:35:06 UTC. Stages 4 and 5 matched byte for byte at 11:05:10. The library build completed at 11:07:12 after 22 Bazel actions.

- The [library rule](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bazel/rules.bzl#L216-L226) requested proof checks for `series`, `voltage` and `circuit`. The [typing step](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bazel/proofs.bzl#L250-L277) consumed the library theorem. [Artifact digests](library.sha256) include both files. The empty test harness theorem adds no test coverage.
- Both runs shared one host, compiler and Bazel cache. The [control record](control/report.json) retains `review_required`. The failure was localized to the intended proof obligation. A human reviewer should inspect that diagnostic and independently rebuild the original and mutant on a clean host.
- The [bootstrap log](bootstrap.public.txt) records three native extensions, skipped items and 11 uncompiled functions during Stage 1. The compiler itself has no theorem. The [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) still need independent review. This run provides no standalone executable verdict or physical measurement.

### Check the record

Run `sha256sum -c SHA256SUMS` in this directory to compare the published files with the [manifest](SHA256SUMS). The unchanged JSON receipt and control report retain the original hashes. [Compiler digests](bootstrap.sha256), the first build log, the [repeat receipt](control/positive.stdout.txt) and the repeat log retain their original bytes. The three files named `*.public.txt` replace the local working directory with `$BUILD_ROOT`, including the [environment](environment.public.txt). Their public hashes therefore differ from the original hashes. The full local audit used the original files and compiler. Reproduction instructions are in the [build guide](../../../kernel/README.md) and [negative control protocol](../../../docs/negative-control.md).

## 首次电路库构建记录

2026 年 12 月 19 日，理想直流串联电路库在同一台 Linux 主机两次通过 Rattle 的库级契约检查。原版把两个不同电阻相加。只把第二个实参从 `r2` 改成 `r1`，构建就因第 25 行返回值不符合原规格而失败。上表的 14 V 和 12 V 是说明差异的算例。两只电阻相等时，单靠这个数值对照会漏检。

[原始回执](receipt.json)记录了源文件、编译器和构建日志的摘要。[负对照](control/report.json)仍保留人工复核状态。两次构建共用主机和缓存，欢迎在干净环境中[独立重做](../../../kernel/README.md)。三个公开日志副本的本地路径经过替换，公开文件使用本目录的校验清单。编译器本身、公理与信任假设仍需审查。这次库级构建只覆盖模型指定的整数域和库契约。[后续验证](../circuit14/cold/)覆盖了固定输入的 x86-64 程序，跨主机复现和电路实测仍待完成。
