# 串联电路负对照

**2026 年 12 月 19 日，同机隔离环境从源码重建 Rattle 后，再次在第 25 行拒绝了错误接线。** [重建后的正例](../evidence/rattle/circuit14/cold/library/positive.stderr.txt)与[负例](../evidence/rattle/circuit14/cold/library/negative.stderr.txt)使用同一编译器。这组库级对照的跨主机构建与独立人工复核仍待完成。另见[运行时版的跨主机执行记录](../evidence/rattle/circuit-io/hosted-replay.json)。

首轮的 [正例](../evidence/rattle/20261219T083506Z/control/positive.stderr.txt)退出 0。[负例](../evidence/rattle/20261219T083506Z/control/negative.stderr.public.txt#L11-L21)退出 1，Rattle 在第 25 行无法证明 `circuit` 的返回契约。[控制记录](../evidence/rattle/20261219T083506Z/control/report.json)保留 `review_required`，仍需人工独立复核。

 这项实验检查验证器能否发现错误接线。它只涉及理想直流电路库。参见[构建前提](../kernel/README.md)与[上游对库证明的限制](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL_DETAILS.md)。

在独立、干净、已完成自举的 x86-64 Linux 环境中执行。使用单独的 Rattle 工作区，避免与其他构建共享缓存。路径参数指向上游仓库根目录。

```sh
python3 kernel/negative_control.py ../rattle
```

[实验脚本](../kernel/negative_control.py)固定 [4a5de78](https://github.com/Ephemeral6/OpenSciLang/tree/4a5de7821f07e80e93ef281d03ebe2722ab236f7/kernel) 的四个输入文件与验证器的 SHA-256。先在临时目录构建原版，检查退出码、回执、上游提交和编译器摘要。通过后在另一份副本中仅将 `circuit` 的 `series(r1, r2)` 改成 `series(r1, r1)`，重新执行相同验证器。两个版本共用同一份契约。

用 2 A、3 Ω、4 Ω 手算，正确电压为 2 × (3 + 4) = 14 V，错误版本为 2 × (3 + 3) = 12 V。两个电阻相等时，这个错误会被掩盖。手算给出反例，构建本身不会执行这组输入。

## 如何复核

记录默认保存在 `.runs/negative-*/`，也可用 `--output` 指定尚不存在的目录。`report.json` 保存状态、摘要及已执行步骤的退出码。每次调用分别保存原始标准输出和错误日志。第二轮的源文件另存为 `mutant.rt`。

- 退出码 2 表示 `review_required`。请检查 `positive.stdout` 和两轮的 `.stderr` 文件，核对警告、公理和工具链。确认只有实现摘要变化，并定位到 `circuit` 的返回值无法满足 `specs.circuit i r1 r2` 的证明义务，才可由独立复核者记录为检出。
- 下载失败、语法错误、超时、内存不足或无法定位到上述义务都应记录为证据不足。脚本不会自动把非零退出码认定为检出。
- 退出码 1 表示实验前提不成立、执行异常或错误版本意外通过。若出现 `unexpected_mutant_success`，暂停采信，优先检查证明是否启用、规格是否与实现独立、构建是否使用了预期输入。

此脚本不自动判定检出，不发布回执。分享前请检查日志中的本地路径和个人信息。
