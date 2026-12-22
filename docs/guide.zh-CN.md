# 实验与复现指南

[项目首页](../README.zh-CN.md) · [文档目录](README.md) · [English](guide.md)

**动手实验**　[复核论文](#复核论文) · [研究挑战](#研究挑战) · [分类报告](#分类报告) · [课堂实验](#课堂实验) · [独立复核](#独立复核)

**使用 Agent**　[安装插件](#安装插件) · [离线工具](#离线工具) · [审阅答卷](#审阅答卷) · [入门挑战](#入门挑战)

**复现与参与**　[复现 X024](#复现-x024) · [电路证明](#电路证明) · [社区记录](#社区记录) · [任务库抽样](#任务库抽样) · [提交复核](#提交复核)

## 复核论文

复算图 9 可从[四个原始计数](../README.zh-CN.md#openscilang)开始。

[从 Zotero 粘贴](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#zotero) · [导入 BibTeX 或 RIS](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris) · [输入 DOI 或 arXiv 编号](https://ephemeral6.github.io/OpenSciLang/zh/paper.html) · [盲抽一篇论文](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#draw)

拖入[示例文献库](https://ephemeral6.github.io/OpenSciLang/lesson/club.bib)，或[从 Zotero 定位菜单打开一篇论文](../zotero/#中文)。浏览器在本地读取编号。选一篇独立审读，或[导出整组 JSONL 题面](../lesson/README.md#bibtex-and-ris)。每篇论文新开一个会话，把题面发给 Agent。保存首答后再打开同篇投稿，看看双方检验的是不是同一个命题。

## 研究挑战

| 等级 | 选题 | 需要提交的证据 |
| --- | --- | --- |
| L1 | [三道入门题](https://ephemeral6.github.io/OpenSciLang/zh/research.html#starter) | 给出反例，或判断网格内不存在反例 |
| L2 | [整数校准](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pulse-lock) · [舍入边界](https://ephemeral6.github.io/OpenSciLang/zh/research.html#adc-window) | 证明最优值可达，说明端点能否取到 |
| L3 | [混合样本](https://ephemeral6.github.io/OpenSciLang/zh/research.html#mixed-samples) · [传质顺序](https://ephemeral6.github.io/OpenSciLang/zh/research.html#tank-order) | 构造多种解释，设计能区分它们的实验 |
| L4 | [变刚度弹簧](https://ephemeral6.github.io/OpenSciLang/zh/research.html#switched-oscillator) · [周期网格](https://ephemeral6.github.io/OpenSciLang/zh/research.html#entropy-flux) | 提交精确证书，证明整个无穷域上的最优性 |
| L5 | [行星凌星](https://ephemeral6.github.io/OpenSciLang/zh/research.html#transit) · [OPERA 计时](https://ephemeral6.github.io/OpenSciLang/zh/research.html#opera) · [脉冲星轨道衰减](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pulsar) · [GW170817](https://ephemeral6.github.io/OpenSciLang/zh/gw170817.html) · [双中子星盘质量](https://ephemeral6.github.io/OpenSciLang/zh/bns-disk.html) | 定位原文、建立模型、尝试证伪、提供对照和可独立复算的数据 |

**[这颗行星的轨道可能是圆吗？](https://ephemeral6.github.io/OpenSciLang/zh/orbit.html)** 加入 HD 80606 b 的第五次观测，证明所有圆轨道中最好的拟合能有多准。盲测时，[只给 Agent 论文和任务](https://ephemeral6.github.io/OpenSciLang/prompts/orbit-zh.txt)。

[打开 Agent 挑战区](https://ephemeral6.github.io/OpenSciLang/zh/research.html) · [评审协议](research.md)

[任选一篇 L5 论文](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html) · [打印扫码题单](../lesson/nine-zh.pdf) · [下载九份题面](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/tasks-zh.jsonl) · [下载 Zotero 或 LaTeX 书目](https://ephemeral6.github.io/OpenSciLang/lesson/nine.bib)

在新对话里只发送一道题，保存首答后再看对照实验。也可[按 DOI 或 arXiv 编号分组审读](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#practice)。L5 不自动打分。试行题和参考解均公开，不能据此衡量模型面对未见问题的表现。

**少了五条，能断定是去重吗？** 论文列出日测 1,192 对，夜测 702 对，合并后 1,889 对。24 项统计量能确定合并规则吗？[只给 Agent 论文与盲审任务](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/09-zh.txt) · [挑战全表重建](https://ephemeral6.github.io/OpenSciLang/prompts/pairs-zh.txt) · [保存首答后，比较三套数据](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pairs/overlap)

**只能补测一个点，选哪里？** 一篇光纤论文给了两张表，共覆盖 20 种设置中的 8 种。[只给 Agent 原文与盲审任务](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/08-zh.txt) · [挑战完整范围证明](https://ephemeral6.github.io/OpenSciLang/prompts/sensor-zh.txt) · [保存首答后，拖动滑块复核预测](https://ephemeral6.github.io/OpenSciLang/zh/research.html#sensor)

## 分类报告

[反推 scikit-learn 分类报告](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [Python](python.md#中文) · [Agent 技能](https://ephemeral6.github.io/OpenSciLang/zh/research.html#skill) · [连接 MCP](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=codex&example=paper#mcp) · [79 份独立审读题面与引用](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html#dataset)

[用 uvx 在本机复算](python.md#中文)两类各 9,999 个样本的合成报告。所有分数都显示 1.00，仍有 2,500 张相容矩阵，错误数从 0 到 98。[用 pip 安装](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html#python)

- **只有精确率和召回率？** [复现手写数字识别的 12 个误判](https://ephemeral6.github.io/OpenSciLang/zh/precision-recall.html#digits) · [在 Colab 运行](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/digits.ipynb) · [交给 Agent](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=digits#skill)
  - [反推混淆矩阵和准确率](https://ephemeral6.github.io/OpenSciLang/zh/precision-recall.html)。100 个样本，两项分数都显示 0.80，准确率可以是 67%，却不可能是 69%。[让 Agent 证明一般情形](../prompts/precision-recall-zh.txt) · [在模型卡中附上复算链接](precision-recall.md#中文)
- **用自己的数据。** [粘贴 scikit-learn 二分类报告](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html)，反推显示为 1.00 的分数可能掩盖多少错误。[反推三分类误判方向](https://ephemeral6.github.io/OpenSciLang/zh/three-classes.html)，或[复算 5,978 份合成报告](https://ephemeral6.github.io/OpenSciLang/zh/rounding.html)。[Python 与 CLI](python.md#中文) · [GitHub Action](../actions/classification-report/#中文) · [在 Colab 运行](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/reconstruct.ipynb)

## 课堂实验

- **开一次论文读书会。** [一个链接分发三篇论文](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455)，也可以[下载单页讲义](../lesson/club-zh.pdf)或[按主题抽取 2 到 20 篇](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html#club)。各组选一个命题，再交换证据复核。
- **20 分钟课堂练习**　[学生卷](https://ephemeral6.github.io/OpenSciLang/lesson/transit-zh.html) · [教师讲义与评分标准](https://ephemeral6.github.io/OpenSciLang/lesson/guide-zh.html) · [打印版](../lesson/#中文)

[![用 OpenSciLang 复核这篇论文](../art/audit-zh.svg)](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#p/10.3390%2Faxioms12040348)

## 独立复核

- **挑战全域证明。** [余辉实验](https://ephemeral6.github.io/OpenSciLang/zh/afterglow.html)里，前四次亮度为 512、192、80、36。第五次有哪些可能？[让 Agent 证明精确范围](https://ephemeral6.github.io/OpenSciLang/zh/afterglow.html#agent-proof)。
- **复核 Agent 首答。** 摆从平衡点静止出发，数值误差还能大于零吗？[评审三篇论文的首答](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=zh#ref-bcfed489d60c) · [复算三组结果](../casebook/pilot/#中文) · [从 79 份来源中抽题，批量测试自己的 Agent](../casebook/RUN.md#中文)

- **一个点能让曲率变号吗？** 同一篇论文，投稿者审查热量收支，Agent 另选了一步换导。[独立试答](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#p/10.3390%2Ffractalfract6060292)或[复算正负两种结果和对照](../notebooks/corner.ipynb)。
- **让 Agent 自己选出值得核查的主张。** 只发给它[第 07 篇的纯文本题面](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-zh.txt)。在[评审页](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery-7)保存首答后，再[对照两种解读](https://ephemeral6.github.io/OpenSciLang/zh/tides.html)。[九份双语题面](../prompts/discovery/) · [命令行用法](research.md#open-ended-l5-investigations--开放式论文审计)

## 安装插件

独立技能的安装与移除见[操作指南](lab.md#install)。
插件包含两个技能和六个只读 MCP 工具。[查看安装命令、离线包及卸载方式](../plugins/#中文)。已有 OpenSciLang MCP 时请只保留一种接入方式。

## 离线工具

- [用 Codex 或 Claude Code 复核自己的论文](https://ephemeral6.github.io/OpenSciLang/zh/research.html#skill)，也可以[让 Agent 独立审读一篇扩散方程论文](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=diffusion#skill)，保存首答后再与两份审读记录对照。
- **单独配置 MCP**　[VS Code](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=copilot&example=probe#mcp) · [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=cursor&example=probe#mcp) · [Docker](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=docker&example=probe#mcp) · [让 Agent 证明 L4 周期网格题](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=codex&example=proof#mcp) · [接入指南](../mcp/#中文)

[下载离线工具](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz)，用 Python 3.11 及以上版本运行，或[安装 Agent Skill](https://ephemeral6.github.io/OpenSciLang/zh/research.html#skill)。可以从 79 份原文中抽题，复算论文图表，或[换成自己的计数](lab.md#paper)。

```sh
python openscilang.pyz source --lang zh
python openscilang.pyz audit --demo --lang zh
```

**[通过 MCP 接入 Agent](https://ephemeral6.github.io/OpenSciLang/zh/research.html#mcp)** · [下载 Claude Desktop 扩展](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-0.2.0.mcpb) · [源码与配置方法](../mcp/#中文) · [MCP 官方目录](https://registry.modelcontextprotocol.io/?q=OpenSciLang)

使用 Codex CLI 和 Node.js 20+ 时，运行以下命令注册本地工具。新开对话，试试「用 OpenSciLang 做 mixed-samples。先保留首答再核验。证明中还有哪些步骤需要独立复核？」

```sh
codex mcp add openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz openscilang-mcp
```

## 审阅答卷

**[哪份推导站得住脚？](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#pair-decay-followup)**　两款模型在最初的运行环境下都未通过[原文抄录检查](../evals/paired/#check-the-runtime)。我们更换设置后重新测试。你可以先审查匿名答卷，再揭晓模型名称。原题考察增减一次测量对唯一性的影响。余辉实验的区间证明是新增的加试题。[仅下载题面](../evals/paired/prompts.jsonl) · [接入自己的模型](../evals/paired/)

**[复核案例库 · 108 份投稿](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html)**　波动求解器能安全忘掉多少历史？[先独立审读原文](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html#source=ref-6fda25e2f20d)，再与 [@ExamineeRedBamboo 的提案](https://github.com/Ephemeral6/OpenSciLang/pull/87)对照。[获取 79 份纯题面](../casebook/METHOD.md#中文)

**[进入研究挑战区 →](https://ephemeral6.github.io/OpenSciLang/zh/research.html#transit)**　四个观测量能确定一颗行星的半径吗？把[原始论文](https://arxiv.org/pdf/astro-ph/0206228v1)和观测数据交给 Agent，让它还原模型、正向算回观测量，再证明改变一条假设后哪些结论仍然成立。

```sh
node research.cjs prompt transit zh
node research.cjs check transit zh report.json
```

[下载纯题面包](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-prompts-1.0.zip) · [离线评审工具包，含参考解](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-review-1.0.zip)

另一项[声波实验](https://ephemeral6.github.io/OpenSciLang/zh/research.html#layer)中，四个 Codex 会话算出了相同的反射功率占比，其中两份答卷跳过了原文中相同的推导步骤。[查看四份首答与隐去分组的评审](../audits/layer/) · [在 Colab 复算](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/layer.ipynb)

**[证书都通过了，哪一步推导错了？](https://ephemeral6.github.io/OpenSciLang/zh/replay.html)**　两种算法共用同一份已核验的证书，算出的弹簧能量却不同。调节刚度，看看哪一种会出错。

[六题首答试验](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#run)中，六个新开的 Codex 会话各收到一道公开题，未获判分反馈，六份证书都通过了。欢迎复核[英文原始作答](../evals/first-answers.jsonl)中的证明。上面的错误推导是我们另行构造的对照。

```sh
node attempts.cjs check en evals/first-answers.jsonl
```

[自行运行评测](attempts.md) · [Inspect AI 接口](../evals/inspect-guide.md) · [下载评测包](https://github.com/Ephemeral6/OpenSciLang/releases/download/pilot-1.0/openscilang-eval-1.0.zip)

## 入门挑战

**[开始三道科学挑战 →](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#x024)**　打开浏览器就能参与，无需登录、安装或提供 API 密钥。

| [01 · 消失的积分维度](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#x024) | [02 · 速度何时可以相加？](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#velocity) | [03 · 阈值多放宽了 1](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#threshold) |
| --- | --- | --- |
| [![01 · 消失的积分维度](../art/split.svg)](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#x024) | [![02 · 速度何时可以相加？](../art/velocity.svg)](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#velocity) | [![03 · 阈值多放宽了 1](../art/lattice.svg)](https://ephemeral6.github.io/OpenSciLang/zh/challenges.html#threshold) |
| 一段物理计算程序漏掉了一个变量。每次检查总和都正确，你能找出问题吗？ | 找到两个速度，让简化判据误以为经典加法的误差还在千分之一以内。 | 两个判据的阈值相差 1。在允许的输入范围内，有办法区分它们吗？ |

**[只升温一度，在哪测？→](https://ephemeral6.github.io/OpenSciLang/zh/one-degree.html)** 两种熔化模型在六度升温中只差 0.2 kJ。根据 [@UknownPerson 的算例](https://github.com/Ephemeral6/OpenSciLang/pull/193)，自己挑一度来区分它们，再证明温度计有偏差时的最优选择。

**[课堂实验 · 两根圆杆，同一频率 →](https://ephemeral6.github.io/OpenSciLang/zh/rods.html)** 两根圆杆的扭振频率都是 1,000 Hz。哪种材料的杨氏模量更大？先做预测，再改变条件。实验改编自 [@UknownPerson 的提案](https://github.com/Ephemeral6/OpenSciLang/pull/82)，可以分享题目或嵌入课堂网页。

**[在浏览器里测试你的 AI →](https://ephemeral6.github.io/OpenSciLang/zh/agent.html)**　复制三道题，发给 AI，再粘贴它的 JSON 回复。浏览器会穷举入门题的 131,329 组输入，逐题解释漏报、误报或无效反例。页面不会上传答案。

用[同一组速度题（种子 42）](https://ephemeral6.github.io/OpenSciLang/zh/agent.html?seed=42)复测，或[下载离线版](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz)，用 Python 3.11 及以上版本运行。把第一条命令的输出交给 AI，将回复保存为 `answers.json` 再运行第二条命令。

```sh
python openscilang.pyz prompt --lang zh
python openscilang.pyz grade answers.json --lang zh
```

[查看使用示例、答案格式和复现步骤](lab.md)

## 复现 X024

Aoyama、Kinoshita 和 Nio 在 [2018 年论文第 V 节](https://doi.org/10.1103/PhysRevD.97.036001)解释了积分 X024 为什么少算了一维。原本应该由第 11 个积分变量决定如何拆分一个量，旧程序却每次都把它平分。

试着把 **1/2** 按 **1 比 3** 拆开。正确结果是 **1/8 + 3/8**，旧程序给出 **1/4 + 1/4**。两组数加起来都是 **1/2**。

[浏览器实验](https://ephemeral6.github.io/OpenSciLang/zh/x024.html)固定总量为 1/2，提供 257 个比例，只有中点能掩盖错误。[Python 对照程序](../tools/x024.py)同时改变总量和比例，遍历 17 × 17 的网格。只检查总和，**289 组输入全部通过**。再检查分配比例，**其中 256 组暴露了错误**。

这项[局部复现](x024.md)只重建原作者更正过的一步变量映射，没有重算 X024 积分或电子磁矩。

安装 Git 和 Python 3.11+ 即可复跑。克隆仓库后，下列检查只用 Python 标准库，在本机完成。

```sh
git clone https://github.com/Ephemeral6/OpenSciLang.git
cd OpenSciLang
python tools/x024.py
python tools/velocity.py
python tools/check_circuit.py
```

## 电路证明

| 证据 | 可以动手复核的内容 |
| --- | --- |
| 文献 | [定位原文的版本和章节](https://ephemeral6.github.io/OpenSciLang/zh/#sources)。欧姆原式 `S = A/L` 中的 `L` 指整个回路的折合长度。要把它用于单个元件，还需[补充哪些假设](evidence.md)？ |
| 数值 | [比较两种速度合成公式](https://ephemeral6.github.io/OpenSciLang/zh/domains.html)，用精确分数检查 65,536 组有序输入。[另一组实验](parallel.md)检验了 50 种误差预算。 |
| 组合 | [试试两个电阻串联](https://ephemeral6.github.io/OpenSciLang/zh/#lab-title)。2 A 电流经过 12 Ω 和 18 Ω 电阻，总压降为 60 V。分别计算也得到 24 V + 36 V。运行 `python tools/check_circuit.py --exhaustive` 可穷举 256³ 组输入，并检出故意写错的求和算法。 |
| 形式证明 | [整数电路库](../kernel/README.md)通过[契约检查](../kernel/specs/Lib.antt)。[固定算例的可执行程序](../evidence/rattle/circuit14/)返回 14。分别改错输入和保证后，两次构建都被拒绝。[运行时程序](../evidence/rattle/circuit-io/)覆盖全部 256³ 种输入。[另一台 Linux 主机](https://github.com/Ephemeral6/OpenSciLang/actions/runs/50505908560/job/155839284553)复跑同一文件得到一致结果。[GitHub 托管机从源码独立重建](../evidence/rattle/github-source/)后，编译器、两个程序的定理和 ELF 摘要均与本地一致，五项负对照均被拒绝。 |

形式证明可以检查程序在给定假设下是否满足规范。规范是否忠于原文、模型是否符合真实电路，还需要独立的文献复核和实际测量。详见[研究路线与验收标准](flagship.md)。

> **[一个程序覆盖 16,777,216 种输入](../evidence/rattle/circuit-io/)** · 一次读满三个字节，成功写出四字节小端电压值。证明覆盖完整输入域。两台主机运行相同 ELF，[1,493 个场景](../evidence/rattle/circuit-io/hosted-replay.json)的结果一致。读写可能阻塞。[查看字节演示](https://ephemeral6.github.io/OpenSciLang/zh/#rattle)。

> **[首份 Rattle 电路库构建回执](../evidence/rattle/20261219T083506Z/receipt.json) · 2026 年 12 月 19 日**
> 原版通过。把第二个电阻误写成第一个，Rattle 就拒绝了错误实现。[试算 14 V 与 12 V 的差别](https://ephemeral6.github.io/OpenSciLang/zh/#rattle) · [独立复现](../kernel/README.md)
> **[x86-64 程序验证回执](../evidence/rattle/circuit14/)** · 2 A 通过串联的 3 Ω 和 4 Ω 电阻，程序返回 14。我们在同一台电脑的[隔离环境中从源码重建 Rattle](../evidence/rattle/circuit14/cold/)，编译器与首轮逐字节一致。三轮程序验证均得到相同的 78,976 字节 ELF。[对照三轮摘要](../evidence/rattle/circuit14/cold/summary.json)。

## 社区记录

[查找投稿人或论文](https://ephemeral6.github.io/OpenSciLang/zh/community.html)。按用户名、PR 编号或 DOI 检索，查看简述并追溯原始证据。试读 [GW170817 两站复算](https://ephemeral6.github.io/OpenSciLang/zh/community.html#pr-406)。

**少一帧，红移会变成蓝移吗？** [在浏览器复算六份社区投稿](https://ephemeral6.github.io/OpenSciLang/zh/six-checks.html#frames) · [Python 笔记本](../notebooks/six-checks.ipynb) · [在 Colab 运行](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/six-checks.ipynb)。每个 Python 例子都能独立运行，只用标准库。

任选一个实验，改变一项设置，点击“保存复算图 · PNG”，让同伴扫码复算。试试[比较两种夹角判据](https://ephemeral6.github.io/OpenSciLang/zh/six-checks.html#axes/1)或[移动季节窗口](https://ephemeral6.github.io/OpenSciLang/zh/six-checks.html#season/10)。点击署名回到投稿，核对假设和适用范围。[按投稿人查找更多实验](https://ephemeral6.github.io/OpenSciLang/zh/community.html#lab=1)。

**[第一次参与，纸笔即可 →](https://ephemeral6.github.io/OpenSciLang/zh/first.html)** 把伽利略的秒表晚按半秒，奇数律还成立吗？也可以选弹簧串联或电阻并联。核对原文、比较两组计算。如果有新证据，可以直接整理 Issue 讨论稿，无需 Fork，也可以生成 JSON 文件投稿。[查看参与指南](../CONTRIBUTING.md)

从[精选任务](https://ephemeral6.github.io/OpenSciLang/zh/#tasks)入手，或[探索 10,000 项候选任务](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html)。任务库依据 Crossref 元数据生成，覆盖 8 个方向、50 个主题。请先读论文，确认[候选问题](atlas.md)的前提是否成立。

**[浏览科学猜想库 →](https://ephemeral6.github.io/OpenSciLang/zh/conjectures.html)**　中英文检索生物学、物理学和化学命题。对照原站报告、后续证据与独立复核记录。[来源、局限与新目录接入](conjectures.md)

## 任务库抽样

从 **10,000 条候选任务**中按固定规则留出 2,000 条，其中 637 篇主论文仍出现在工作集的对读列表中。把互相关联的任务放在同一侧后，这项 DOI 重叠降为零。[Notebook](../notebooks/atlas.ipynb) 展示了一对实际论文、完整计算以及分组后各学科比例的变化。

[在 Colab 运行](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/atlas.ipynb) · [下载双语 CSV](https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/openscilang-atlas-2026-12-19.csv) · [字段、抽样偏差和已知错配](atlas-data.md)

## 提交复核

- **核对原文**　为[牛顿的力平行四边形](https://github.com/Ephemeral6/OpenSciLang/issues/8)补充版本、页码和定位线索。
- **检验模型**　[改变热源的位置](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html#task-heat-f22f227bf6b9)后，怎样区分原证明不再适用和系统实际失稳？
- **报告反例**　请写下输入、预期结果、实际结果和[复现步骤](https://github.com/Ephemeral6/OpenSciLang/issues/new?template=counterexample.yml)。也欢迎提交复现失败的记录。

先核对最新评论。精选任务在各自的 Issue 下评论 `/claim`，候选任务在[登记帖 #10](https://github.com/Ephemeral6/OpenSciLang/issues/10) 评论 `/claim TASK_ID`，将 `TASK_ID` 替换为完整任务编号。每次认领有效期为 6 小时。按照[参与协议](../AGENTS.md)用中文或英文提交证据，供他人独立复核。

> 在[登记帖 #10](https://github.com/Ephemeral6/OpenSciLang/issues/10) 留言后，你会默认订阅该帖。若不想收到其他人的认领邮件，可点击页面右侧的 **Unsubscribe（取消订阅）**。取消订阅不影响你的认领。

### 运行项目检查

需要 Python 3.11+ 和 Node.js 20+。在已登录 GitHub CLI 的电脑上运行 `node desk.cjs`，可以只读方式查看认领记录。

```sh
python contribute.py check
python -m unittest discover -s tests
node --test
```
