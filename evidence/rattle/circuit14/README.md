# One circuit, three local program checks

**19 December 2026.** A [Rattle program](../../../kernel/machine/src/main.rt) calls the reviewed [integer circuit library](../../../kernel/src/lib.rt) with 2 A, 3 Ω and 4 Ω. Its postcondition fixes the exit status at 14. A separate [AnTT equality](../../../kernel/machine/proofs/Guarantee.antt) pins the generated main guarantee. All three builds reached RattleVerdict. Each published file matched its verdict byte for byte and ran on x86-64 Linux with exit status 14 and empty output streams.

**[Third run from source](cold/)** · A separate environment on the same host rebuilt the compiler and reproduced the same program theorem and ELF. [Three-run comparison](cold/summary.json) · [Program receipt](cold/program/receipt.json) · [First library build](../20261219T083506Z/receipt.json)

| Evidence | First run | Same compiler, isolated replay |
| --- | --- | --- |
| Inputs, staged hashes, execution and controls | [Receipt](first/receipt.json) | [Receipt](replay/receipt.json) |
| Bazel steps and selected input and output digests | [Actions](first/actions.selected.json) | [Actions](replay/actions.selected.json) |
| Build | [Success](first/positive.txt) | [Success](replay/positive.txt) |
| Only change the second resistance to 3 Ω | [Return goal rejected](first/call.txt) | [Return goal rejected](replay/call.txt) |
| Only change the independent guarantee to 15 | [Equality rejected](first/claim.txt) | [Equality rejected](replay/claim.txt) |

The 78,976-byte ELF files have SHA-256 `66b3dba128e587279519d0b173aca4ba14071961f731ae22ba9e927d2f82c3f2`. Their entry point is `0x3010`. The [runner](../../../kernel/verify_machine.py) checks the theorem, typing, verdict and publication actions for the temporary package. Bazel may reuse dependencies. Each run rewrites just the parent package label in the staged machine BUILD file. This explains the different package paths and staged BUILD digests.

## What was independent

The second run used another unprivileged UID, a separate filesystem root, mount and PID namespaces, a fresh checkout and new Bazel output and proof caches. Both environments used the same WSL kernel, processor, read-only system tools and [first compiler](../20261219T083506Z/). After a download stalled, we supplied 43 external dependency files checked against their SHA-256 cache keys. The repeat also rebuilt the [library](library/receipt.json) and [rejected a duplicate resistor](library/negative.stderr.txt) at line 25. The [raw pair report](library/report.json) retains its manual-review status. The [third environment](cold/) started without a Rattle compiler, used its own build outputs and repeated these checks. All three environments shared a physical host and WSL kernel. Replication on another host remains open.

For [PR #80](https://github.com/Ephemeral6/OpenSciLang/pull/80), the original environment produced nine visible [unanswered goals](diagnostics/D0.txt) after removing the default tactic. Three one-change experiments failed on [the return value](diagnostics/N1.txt), [the split-voltage lemma](diagnostics/N2.txt) and [16-bit multiplication](diagnostics/N3.txt).

## Scope and trust

This program checks one constant case. A compiler can fold constants. It makes no universal executable claim for all inputs and no claim about measured voltage. The library has a wider output range than an exit status. Its physical assumptions still require separate review.

The [upstream rules](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/bazel/rules.bzl#L235-L252) link a successful verdict to the published file. The [backend theorem](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/compiler/backend/refinement/README.md) models x86-64-v3 and Linux under runtime assumptions. Resource failures and external interruptions remain possible. The [trust model](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) includes the front end and proof checker. The local compiler, build tools, caches and evidence collector are trusted here. These receipts are unsigned records.

[Rebuild from reviewed sources](../../../kernel/README.md#check-the-fixed-program). [SHA256SUMS](SHA256SUMS) covers the public files except this page and the manifest. Text logs replace local home paths with `$BUILD_ROOT`. Receipt hashes refer to original files. The action extracts keep selected fields from the execution logs. The full traces and executable remain local.

## 中文摘要

三次固定算例都通过了 Rattle 程序验证，生成相同的 x86-64 文件，运行返回 14。第二次复用首轮编译器，第三次在同机隔离环境[从源码重建编译器](cold/)。每轮程序验证均拒绝了两个单独的改动，即把 4 Ω 改成 3 Ω，以及把独立保证改为 15。另一个[库级对照](cold/library/negative.stderr.txt)在第 25 行拒绝了重复使用第一个电阻的实现。结论只覆盖这个固定程序，跨主机复现、任意输入的机器码证明和电路实测仍待完成。
