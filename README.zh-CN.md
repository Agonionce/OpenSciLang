# OpenSciLang

[English](README.md) · **[复算图 9](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/nearest/2938/2475/150227)** · [文档](docs/README.md) · [Agent 技能](#agent-技能) · [多 Agent 演示](#带上自己的-agent) · [参与贡献](CONTRIBUTING.md)

**OpenSciLang 把论文中的科学命题变成可复算的实验。** 在浏览器里核对计算，或只给 Agent 原文，再检查它的推导。

[![同一张混淆矩阵能得到 99.02% 的准确率和 0.97 的真技能统计量吗？点击试答图 9。](art/social/figure9-quiz.png)](https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=zh#m1/nearest/2938/2475/150227)

## 复算论文图 9

一篇[系外行星检测论文](https://doi.org/10.3390/axioms12040348)用 30 万条模拟光变曲线测试模型。图 9 给出了这四个计数。

| 图 9 | 预测无凌星 | 预测有凌星 |
| --- | ---: | ---: |
| 实际无凌星 | 149,310 | **463** |
| 实际有凌星 | **2,475** | 147,752 |

假设判定阈值相同、每条样本等权。用命中率减去误报率得到真技能统计量（TSS），最后再舍入。**[先猜，再看计算 →](https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=zh#m1/nearest/2938/2475/150227)**

**[在浏览器复算图 9](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/nearest/2938/2475/150227)**　·　**[只给 Agent 原文和任务](https://ephemeral6.github.io/OpenSciLang/prompts/paper-zh.txt)**

**用 Python 复算同一张表。** 在 Python 3.11 及以上版本的虚拟环境中，从[项目软件包索引](https://ephemeral6.github.io/OpenSciLang/simple/openscilang/)安装。

```sh
python -m pip install -i https://ephemeral6.github.io/OpenSciLang/simple openscilang==0.5.0
python -m openscilang audit --demo --lang zh
```

程序还会判断，固定两类样本数后，是否存在能同时满足两项指标的计数表。[换成自己的表](docs/lab.md#paper)

<details>
<summary>查看复算、下界证明与对照实验</summary>

假设两项指标使用同一阈值、每条样本等权，最后才舍入。即使把允许的最多 2,955 个错误全放进较小的类别，TSS 仍高于 0.975。改变类别比例后，两项指标就能同时成立。[查看假设与证明](audits/transit-metrics/zh.md)

[![图 9 的 TSS 约为 0.980434。固定两类样本数时，最低也有 0.980270。改变类别比例后，可以达到 0.97。](art/transit-zh.svg)](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#test)

[在浏览器里复算图 9 →](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/nearest/2938/2475/150227) · [固定两类样本数，求最低 TSS](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/nearest/2955/0/150227) · [改变类别比例的合成对照](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#m1/nearest/2940/2940/98000)

可以[把互动题嵌入课程网页](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#embed)，也可以[在 Colab 中复核证明](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/figure9.ipynb)。在分数旁点**保存图片**就能放进课件，扫码可复现同一组计数和舍入规则。

**复核同一篇论文。** 两个独立的 Agent 分别选择了[损失函数和轨道重建](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#independent)。复算后，再对照[贡献者对凌日时长的分析](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html#record=exoplanet-c4f1b6670ac4/table1-radius-mismatch)。

</details>

部分复核使用了 AI 辅助。引用前请查看[投稿原文与署名](https://ephemeral6.github.io/OpenSciLang/zh/community.html)，并独立复算。

**[两条路径都给出 −360 pm，跟对了波谷吗？](https://ephemeral6.github.io/OpenSciLang/zh/six-checks.html#frames/900)** 在合成光谱里试试 [@UknownPerson 的反例](https://github.com/Ephemeral6/OpenSciLang/pull/479)。再把偏移量改成 780 pm，跳过中间一帧看看。[更多社区实验](https://ephemeral6.github.io/OpenSciLang/zh/community.html#lab=1)

## 选择实验

**[让两个 Agent 盲读同三篇 arXiv 论文](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#daily)** · 从 Hugging Face Daily Papers 选取三篇，或[复现固定题单](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#set/1/2612.23707v1,2612.22924v1,2612.27739v1)。双方都读初版，自行选取要检验的主张。勾选「对照两个 Agent 的首答」，逐篇粘贴 A、B 的原答。可以把六份首答存成一份 Markdown，也可以[生成两份独立评审页](casebook/RUN.md#复核两个-agent)。

做完第 3 篇，试试[复算两份 Agent 首答](https://ephemeral6.github.io/OpenSciLang/zh/bsm.html)，再用 [Python 独立核对](casebook/bsm/#中文)。

| 你想做什么 | 从这里开始 |
| --- | --- |
| 核对手边的论文 | [DOI 或 arXiv](https://ephemeral6.github.io/OpenSciLang/zh/paper.html) · [BibTeX 或 RIS](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris) · [九篇论文题单](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html) |
| 组织课堂或读书会 | [三篇论文共读](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455) · [课堂讲义](lesson/#中文) · [两根圆杆](https://ephemeral6.github.io/OpenSciLang/zh/rods.html) |
| 找一个反例 | [消失的维度](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#x024) · [速度合成](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#velocity) · [阈值边界](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#threshold) |
| 检查分类报告 | [二分类](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [三分类](https://ephemeral6.github.io/OpenSciLang/zh/three-classes.html) · [Python 接口](docs/python.md#中文) · [同样错了 9 个，报告还对吗？](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html#matrix) · [试跑 PR 检查](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html#ci) |
| 复核 Agent 的答卷 | [测试自己的 Agent](https://ephemeral6.github.io/OpenSciLang/zh/agent.html) · [比较两份解答](https://ephemeral6.github.io/OpenSciLang/zh/replay.html) · [余辉证明](https://ephemeral6.github.io/OpenSciLang/zh/afterglow.html) |

**[实验与复现指南](docs/guide.zh-CN.md)** · [项目官网](https://ephemeral6.github.io/OpenSciLang/zh/) · [仓库目录](docs/README.md#repository-map) · [GitHub](https://github.com/Ephemeral6/OpenSciLang)

<details>
<summary>五级科学挑战</summary>

| 等级 | 选题 | 需要提交的证据 |
| --- | --- | --- |
| L1 | [三道入门题](https://ephemeral6.github.io/OpenSciLang/zh/research.html#starter) | 给出反例，或判断网格内不存在反例 |
| L2 | [整数校准](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pulse-lock) · [舍入边界](https://ephemeral6.github.io/OpenSciLang/zh/research.html#adc-window) | 证明最优值可达，说明端点能否取到 |
| L3 | [混合样本](https://ephemeral6.github.io/OpenSciLang/zh/research.html#mixed-samples) · [传质顺序](https://ephemeral6.github.io/OpenSciLang/zh/research.html#tank-order) | 构造多种解释，设计能区分它们的实验 |
| L4 | [变刚度弹簧](https://ephemeral6.github.io/OpenSciLang/zh/research.html#switched-oscillator) · [周期网格](https://ephemeral6.github.io/OpenSciLang/zh/research.html#entropy-flux) | 提交精确证书，证明整个无穷域上的最优性 |
| L5 | [行星凌星](https://ephemeral6.github.io/OpenSciLang/zh/research.html#transit) · [OPERA 计时](https://ephemeral6.github.io/OpenSciLang/zh/research.html#opera) · [脉冲星轨道衰减](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pulsar) · [GW170817](https://ephemeral6.github.io/OpenSciLang/zh/gw170817.html) · [双中子星盘质量](https://ephemeral6.github.io/OpenSciLang/zh/bns-disk.html) | 定位原文、建立模型、尝试证伪、提供对照和可独立复算的数据 |

[更多 L5 论文与评审标准](docs/guide.zh-CN.md#研究挑战)

</details>

<details>
<summary>使用 uvx 在本机复算分类报告</summary>

用 [uvx](https://docs.astral.sh/uv/guides/tools/) 复算两类各 9,999 个样本的合成报告。所有分数都显示 1.00，仍有 2,500 张相容矩阵，错误数从 0 到 98。[用 pip 安装](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html#python)

```sh
uvx --default-index https://ephemeral6.github.io/OpenSciLang/simple openscilang@0.5.0 reconstruct --demo
```

</details>

**试一次论文盲审**　[潮位真的上涨了 199 毫米吗？](https://ephemeral6.github.io/OpenSciLang/zh/dublin.html) 先把[纯题面](https://ephemeral6.github.io/OpenSciLang/prompts/dublin-zh.txt)交给 Agent。再移动标尺零点，证明哪些偏移量会让中间两年读数下降、四年拟合线却上升。

## Agent 技能

先查看 [openscilang 技能源码](skills/openscilang/)，再在项目目录里任选一条命令。安装用 Node.js，离线复算用 Python 3.11 及以上版本。[手动安装与移除](docs/lab.md#install) · [含 MCP 工具的插件](plugins/)

敏感报告可直接在对话之外[用本机终端复算](docs/lab.md#local-reports)。当前独立技能不会把分数写入网址。

**Codex**

```sh
npx skills add https://ephemeral6.github.io/OpenSciLang --skill openscilang --agent codex
```

**Claude Code**

```sh
npx skills add https://ephemeral6.github.io/OpenSciLang --skill openscilang --agent claude-code
```

**更多客户端**　[GitHub Copilot](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=github-copilot#skill) · [Cursor](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=cursor#skill) · [Gemini CLI](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=gemini-cli#skill) · [OpenCode](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=opencode#skill)

如果在 Gemini CLI 中还需要六个本地 MCP 工具，可以直接安装 [Gemini 扩展](plugins/#gemini-cli-扩展)。扩展已包含技能，任选一种安装方式即可。

新开对话，发送「用 openscilang 技能运行 `audit --demo --json`。从图 9 的四个计数推导准确率与 TSS，检查舍入能否解释报告值。」[复制完整题面并核对结果](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9#skill)

<details>
<summary>插件与 MCP 接入</summary>

[先在本机试用 MCP](https://ephemeral6.github.io/OpenSciLang/zh/research.html?example=probe&check=local#mcp)。完整解压自检包，用 Node.js 20 或更高版本运行 `node check.cjs zh`。本地服务应列出 6 个工具、返回两个 L3 题号并保留 arXiv 版本号。无需编辑器和模型，客户端连接另行验证。

[已接入 MCP？](https://ephemeral6.github.io/OpenSciLang/zh/research.html?example=reference#mcp) 让 Agent 调用 `audit_reference`，传入 `{"reference":"1109.4897v2","lang":"zh"}`，只返回 `input`。可换成自己的 DOI 或带版本的 arXiv 编号，题库外的论文也能出题。

- **安装插件**　[Codex CLI](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=codex-plugin&example=probe#mcp) · [Claude Code](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=claude-plugin&example=probe#mcp) · [源码与卸载方法](plugins/#中文)。内含两个技能与六个只读 MCP 工具。已有 OpenSciLang MCP 时请只保留一种接入方式。

需要 Node.js 20+。用 Git 安装时，在下方选一组命令。也可[下载固定版本 0.3.0 插件 ZIP](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.3.0/openscilang-plugin-0.3.0.zip)，按[校验与本地安装说明](https://github.com/Ephemeral6/OpenSciLang/releases/tag/plugin-0.3.0)操作。

**Claude Code**

```sh
claude plugin install openscilang --marketplace Ephemeral6/OpenSciLang
```

**Codex CLI**

```sh
codex plugin marketplace add Ephemeral6/OpenSciLang
codex plugin add openscilang@ephemeral6
```

重新打开客户端，试试「调用 OpenSciLang 的 `list_challenges` 列出 L3 题号」。应返回 `mixed-samples` 与 `tank-order`。[核对安装与卸载](plugins/#中文)

**单独配置 MCP**　[VS Code](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=copilot&example=probe#mcp) · [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=cursor&example=probe#mcp) · [Docker](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=docker&example=probe#mcp) · [让 Agent 证明 L4 周期网格题](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=codex&example=proof#mcp) · [接入指南](mcp/#中文)

</details>

## 带上自己的 Agent

**[拿自己的论文清单考 Agent](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris)**。导入书目，每篇打印一张扫码题卡，或[把首答交给两位读者独立评审](casebook/RUN.md#用自选论文组题)，对照原文出处、隐含假设、竞争解释、对照实验和复算过程。

**反例能传到最后负责证明的 Agent 手里吗？** 在仓库根目录用 Python 3.11 或更高版本演练[串联电路任务](https://ephemeral6.github.io/OpenSciLang/zh/#task-circuit-proof)。五种角色分工完成七项任务，无需安装依赖。

```sh
python swarm.py brief circuit-proof
python swarm.py run --demo --workers 3 --task circuit-proof
```

打开命令输出目录中的 `draft-circuit-proof.json`，检查 `draft.artifact` 是否列出了反例任务 `voltage-attack`。演示使用模板，不调用模型、不上传、不认领，也不验证证明。加上 `--lang en` 可将英文任务发给各个角色。

[接入自己的 Agent](docs/agents.md) · [查看 Rattle 验证记录](https://ephemeral6.github.io/OpenSciLang/zh/#rattle) · [技能示例](https://ephemeral6.github.io/OpenSciLang/zh/research.html#skill)

**[14 个 Rattle 科学计算目标完成跨主机源码复现](evidence/rattle/kernel-review/)** · [GitHub 托管机](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50576926014/job/156061293183)从源码重建编译器、12 个库和 2 个程序。14 项主定理和 2 份机器码的摘要均与本机一致，68 个错误变体均在预期的定理检查步骤被拒绝。检查范围限于给定契约，物理模型仍需实证检验。

## 参与一次复核

库仑扭秤的第三组读数能通过 5% 容差检验吗？[对照三份投稿](https://ephemeral6.github.io/OpenSciLang/zh/community.html#task/coulomb-source)，看看各自用哪些角度做了计算。下载复核单可保留原文链接和确切版本。

[第一次参与，纸笔即可](https://ephemeral6.github.io/OpenSciLang/zh/first.html)。选一个命题，注明原文位置，给出输入、计算过程和适用范围。[查看投稿指南](CONTRIBUTING.md)或[浏览已有投稿](contributions/)。

[引用软件](https://ephemeral6.github.io/OpenSciLang/zh/#cite) · [维护手册](docs/maintenance.md) · [订阅实验](https://ephemeral6.github.io/OpenSciLang/zh/#experiments) · [自动检查](https://github.com/Ephemeral6/OpenSciLang/actions/workflows/checks.yml) · [Rattle 构建说明](kernel/README.md) · [下载](https://github.com/Ephemeral6/OpenSciLang/releases/latest)

项目自有源代码采用 [Apache License 2.0](LICENSE)。第三方论文、引文、数据和元数据各自遵循原始来源的许可条款。
