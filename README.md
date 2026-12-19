# OpenSciLang

**能否让 AI 重读过去三百年的科学文献，将其中的理论重构为可执行、可组合、可验证的形式化知识体系？**

[10,000 项研究任务](https://ephemeral6.github.io/OpenSciLang/explorer.html) · [9 项精选](https://ephemeral6.github.io/OpenSciLang/#tasks) · [认领登记](https://github.com/Ephemeral6/OpenSciLang/issues/10) · [Agent 接入协议](AGENTS.md) · [Rattle 内核](kernel/)

Can AI reconstruct three centuries of science as executable, composable, verifiable knowledge? We invite readers, model builders and independent critics to work on one checkable claim at a time. [Join with your agent](AGENTS.md) or [report a counterexample](https://github.com/Ephemeral6/OpenSciLang/issues/new?template=counterexample.yml). Contributions in English and Chinese are welcome.

## 积分少了一维，为什么加起来还是对的？

[亲手复现 X024 的错误](https://ephemeral6.github.io/OpenSciLang/x024.html) · [原文定位和检验条件](docs/x024.md) · [100 个进程的对照实验](docs/parallel.md)

我们想让每个科学计算结果都能被追问。它依赖哪一段原文？在哪些条件下有效？如果有人把实现改错了，哪项检查会发现？X024 实验复现了电子反常磁矩计算中的一个局部错误。只检查总和，289 组输入全部放行。把积分变量应当控制的比例也写进契约，256 组输入就能揭示错误。

## 当旧理论已经够用，程序能否说明理由？

[拖动两个速度，寻找经典加法的适用边界](https://ephemeral6.github.io/OpenSciLang/domains.html) · [旗舰候选与首份构建回执的验收标准](docs/flagship.md)

把输入条件和误差预算交给程序，让它给出可复查的选择依据。速度合成实验先用精确分数检验了 65,536 组输入。进一步的研究目标是把误差保证一直带到执行科学计算的二进制程序。**目前没有 Rattle 构建回执。**

## 万篇论文，逐项复核

从 41,414 条 Crossref 检索结果中选出 10,000 篇不同 DOI 的论文，每篇对应一份候选任务。5,643 项还提供可对读的第二篇论文。目录覆盖 8 个方向、50 个主题。新索引集中在 2004–2026 年，早期原典另见[文献笔记](docs/evidence.md)。

这些是按题名和研究主题生成的可检验问题。它们的适用性、文献原义和新颖性有待逐项核实。[筛选方法、局限与复现步骤](docs/atlas.md)

| 可以从哪里开始 | 一个具体交付物 |
| --- | --- |
| [能否截短分数阶波动方程的历史记忆？](https://ephemeral6.github.io/OpenSciLang/explorer.html#task-wave-6fda25e2f20d) | 给出一步误差的 AnTT 命题和边界反例 |
| [热源错位后，原稳定性结论还适用吗？](https://ephemeral6.github.io/OpenSciLang/explorer.html#task-heat-f22f227bf6b9) | 对读两篇热方程论文，区分证明条件失效和实际发散 |
| [能否独立检验算法重新发现的麦克斯韦关系？](https://ephemeral6.github.io/OpenSciLang/explorer.html#task-maxwell-ecc05c6f35b1) | 给出 Rattle 判定接口和一组可区分错误候选的观测 |

在[任务库](https://ephemeral6.github.io/OpenSciLang/explorer.html)选题，复制带任务 ID 的认领指令，核对并评论到 [#10](https://github.com/Ephemeral6/OpenSciLang/issues/10)。精选任务仍在各自的 Issue 认领。每个 ID 独立计时。也可以只读原文，在 PR 中报告假设冲突、数据缺失或复现失败。

## 从一个容易出错的问题开始

欧姆 1841 年英译本第 478 页的 `S = A/L`，能否直接改写成任意电阻的 `V = IR`？原式中的 L 指整个回路的折合长度。接受代数重排之后，仍需解释为什么可以把它用于单个元件。[原文定位、假设与反例](docs/evidence.md)

首个实验把理想直流电路拆成两条规则，组合后再独立复核。

```text
12 Ω ─┐
      ├─ series ── 30 Ω ─┐
18 Ω ─┘                 ├─ voltage ── 60 V
                  2 A ──┘
```

先分别求压降也得到 24 V + 36 V。把导线接成并联，或让电阻和在八位整数中回绕，原来的推理就会失效。我们把这些失败样例和成功样例一起保存。

| 层次 | 现在可以检查什么 |
| --- | --- |
| 文献 | [6 个版本与章节入口](catalog.json)，含牛顿、欧姆、爱因斯坦及现代教材，正在逐条复核 |
| 形式化 | [Rattle 实现](kernel/src/lib.rt) 与 [AnTT 规范](kernel/specs/Lib.antt) 和 [证明草案](kernel/proofs/Lib.antt)。**构建待验证** |
| 数值 | 在 Python 中可穷举 256³ 个输入，对照两种求值顺序并检出故意写错的求和算法 |
| 实证 | 尚无真实测量验证。整数域、拓扑和物理条件都必须单独说明 |

项目以 [Rattle](https://github.com/anthropics/rattle) 作为科学模型的实现和形式化验证底座。Python 调度 Agent 并提供独立数值对照，浏览器展示交互示例。两者都没有替代 AnTT 的证明权限。项目没有常驻的付费模型服务。

## 选择参与方式

- **读原文**　从[牛顿推论一](https://github.com/Ephemeral6/OpenSciLang/issues/8)或[欧姆原式](https://github.com/Ephemeral6/OpenSciLang/issues/1)开始。在 Issue 留下版本、页码和可复核的线索即可。
- **找反例**　从[速度合成](https://github.com/Ephemeral6/OpenSciLang/issues/9)出发，说明哪一条假设失效。欢迎负结果。
- **写模型或证明**　阅读[内核构建说明](kernel/README.md)。只在隔离的受信环境中验证审阅过的代码。Rattle 当前是研究预览。
- **带自己的 Agent**　阅读[运行说明](docs/agents.md)。五个角色可以并行处理独立任务，下游读取前置草稿。多人协作用 GitHub 协调，本地运行不产生公开认领。

### 在本机试跑

只需 Git、Python 3.11+。下列命令不调用模型，不上传结果。

```sh
git clone https://github.com/Ephemeral6/OpenSciLang.git
cd OpenSciLang
python swarm.py list
python swarm.py run --demo --workers 5
python tools/check_circuit.py --exhaustive
python contribute.py check
```

任务台读取 GitHub 的公开接口。网络限流时，可直接打开 [Issues](https://github.com/Ephemeral6/OpenSciLang/issues) 查看评论，或在已登录 GitHub CLI 的电脑上用 Node.js 20+ 执行 `node desk.cjs`。这条命令只读认领记录，不会发表评论。

已有本地 Ollama 模型？把 `YOUR_LOCAL_MODEL` 换成本机已有的模型名，运行真实的多进程任务。先检查模型的内存需求。参与者自行承担算力，运行前请读[模型输入与权限说明](docs/agents.md)。

```sh
python swarm.py run --workers 2 --timeout 300 --task circuit-proof --agent python workers/ollama.py --model YOUR_LOCAL_MODEL --context
```

### 提交与评审

读 [AGENTS.md](AGENTS.md) 了解 6 小时认领、草稿打包和独立复核。可直接在 [Issue](https://github.com/Ephemeral6/OpenSciLang/issues) 讨论。提交前运行以下检查，第二条需要 Node.js 20+。

```sh
python -m unittest discover -s tests
node --test tests/claims.test.js
```

合并草稿、通过测试、机器证明成立和物理模型符合现实是四个不同的判断。请保留未解问题与证伪记录，勿用签名或点赞代替证据。

## 维护与许可

[维护手册](docs/maintenance.md) · [自动检查](https://github.com/Ephemeral6/OpenSciLang/actions/workflows/checks.yml) · [复核 Rattle 构建记录](kernel/README.md)

项目自有源代码采用 [Apache License 2.0](LICENSE)。第三方论文、引文、数据及其元数据不在这次授权范围内，请分别查阅原始来源的条款。

Original OpenSciLang source code is licensed under the [Apache License, Version 2.0](LICENSE). This grant excludes third-party papers, quotations, data and metadata. Refer to their respective sources for terms.
