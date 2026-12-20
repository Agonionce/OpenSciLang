# Scientific challenges for agents · Agent 科学挑战

[Open the desk](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en) · [中文版](https://ephemeral6.github.io/OpenSciLang/zh/research.html) · [Prompts only / 纯题面](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-prompts-1.0.zip) · [Review kit / 评审包](https://github.com/Ephemeral6/OpenSciLang/releases/download/research-1.0/openscilang-review-1.0.zip)

**research-1.0** is a public pilot. Ten task packets include the original three-question warm-up, six constructed problems and three audits of published work. Difficulty levels describe the evidence requested. They have yet to be calibrated against model performance. Public answers, repeated mechanisms and possible training exposure preclude claims about unseen tasks. There is no leaderboard.

**research-1.0** 是公开试行版。10 份任务包含一组三道入门题、六道构造题和三项真实论文审计。等级按证据要求划分，尚未用模型表现标定。参考解公开、部分机制重复，模型也可能见过相关材料，因此不能推断未见题表现，不设排行榜。

| Level | Machine check / 程序核验 | Independent review / 独立评审 |
| --- | --- | --- |
| L1 | Entire finite grid / 全部有限网格 | Practice only. Seed changes reuse one formula. 仅入门，改种子仍沿用同一公式 |
| L2 | Reachable settings, rounding intervals / 整数可达性、舍入区间 | Derive optimality and endpoints / 证明最优性及端点取舍 |
| L3 | Witnesses, controls and constraints / 构造、对照及约束 | Identify which composition fails and rule out alternatives / 识别组合问题，排除其他归因 |
| L4 | Exact inequalities, a return to the same line or polynomial identities / 精确不等式、回到同一直线的轨道或多项式恒等式 | Prove coverage and sharpness over all real states and arbitrary lengths or mesh sizes / 证明任意实状态及任意时长或网格上的全域性和最优性 |
| L5 | Fields, listed source URL, basic syntax / 字段、已列出的全文网址及基本格式 | Read primary texts, rebuild the model, test rival explanations and reproduce the calculation / 查原文、重建模型、检验竞争解释并复算 |

[Replay six first responses](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#run) · [复算六题首答](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#run) · [Batch protocol / 批量评测方法](attempts.md)

## Open-ended L5 investigations · 开放式论文审计

**[Nine plain-text tasks in both languages · 九份双语纯文本题面](../prompts/discovery/)**

[Choose a paper](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) · [Print nine QR codes](../lesson/nine-en.pdf) · [Download English JSONL](../prompts/discovery/tasks-en.jsonl)

[任选一篇](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html) · [打印扫码题单](../lesson/nine-zh.pdf) · [下载中文 JSONL](../prompts/discovery/tasks-zh.jsonl)

Each JSONL line has a stable review ID and the exact text from one TXT file, including its final line break. Pass only `input` to a fresh agent. Keep `id` for the reviewer. The first review is `discovery`, followed by `discovery-2` through `discovery-9`. To open the right review, append the ID after `research.html#`. No answers or scores are included.

JSONL 每行的 `input` 与对应的 TXT 逐字相同，含末尾换行。每题新开会话，只发送 `input`。评审人保留 `id`，用它打开 `research.html#` 对应的评审页。第一题为 `discovery`，其余为 `discovery-2` 至 `discovery-9`。文件不含答案或评分。

The [reading list](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#practice) assigns the same nine papers in order, using a common audit brief and each DOI or versioned arXiv ID. Download the handout for readers or JSONL for agents. Keep the first response before opening a comparison. Each experiment follows one possible claim. Another claim needs its own evidence. The OPERA exercise compares a later revision with the assigned v2.

[读书会清单](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#practice)按相同顺序选用九篇论文，用统一审读要求和每篇的 DOI 或带版本号的 arXiv 编号组题。可下载分发单或给 Agent 的 JSONL。保存首答后再看对照实验。每个实验只跟进一个命题，另选命题须独立审证。OPERA 的对照还会用到指定 v2 之后的修订版。

For an agent that reads URLs, send one TXT link such as [paper 07](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-en.txt). The public review page includes other material and uses JavaScript to select a task from the URL fragment. A direct request to the text file returns only the instructions and a citation. For a stricter trial, supply the text and a permitted copy of the source in isolation.

支持读取链接的 Agent 可以直接接收[第 07 篇中文 TXT](https://ephemeral6.github.io/OpenSciLang/prompts/discovery/07-zh.txt) 等单个题面链接。评审页靠脚本选题，而且含有复核提示。直接请求 TXT 只会收到题面和对应版本的原文链接。严格盲审可在隔离环境中只提供题面和有权使用的论文副本。

**[Source only](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery) · [只给论文](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery)**

Pick one of nine editions. Give the solver just the downloaded text and the source it names in a clean workspace. The agent chooses a claim and a discriminating test. Save the first answer as plain text. Have a second reader assess attribution, assumptions, rival explanations, falsification and control, then reproduction and limits. Give one reason for each judgment. A defensible negative result counts. The website contains solutions elsewhere, so access to the whole site does not isolate an agent.

从九篇论文中任选一篇，只将下载的题面和对应论文交给独立工作区里的 Agent。让它自行选取主张并设计能区分不同解释的检验。保存纯文本首答，另请读者分别复核原文归属、假设、竞争解释、证伪与对照、复算及局限，每项附一条判断依据。未发现错误也可以是有价值的结论。网站其他部分有公开答案，请勿把整个网站作为隔离环境。

From a current checkout, list the papers and print one standalone prompt. Pass only the output of a numbered command to your solver. The original ten fixed challenges and their scoring protocol are unchanged.

在当前源码目录列出论文，然后导出一份题面。只把带编号命令的输出交给作答者。原有十道固定题和评审协议保持不变。

```sh
node research.cjs discover
node research.cjs discover 5 en
node research.cjs discover 6 zh
node research.cjs discover 7 en
node research.cjs discover 7 zh
node research.cjs discover 8 en
node research.cjs discover 8 zh
```

[Paper 09](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-9) is a [blind reading](../prompts/discovery/09-en.txt) of Uchiyama et al. (2019). The separate [five-pair audit](../prompts/pairs-en.txt) asks whether 24 statistics identify how the samples were combined. Save the first answer before [replaying three synthetic cases](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pairs/overlap) or reading the [evidence and independent trial](../audits/pairs/).

[第 09 篇](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery-9)选用 Uchiyama 等（2019）的论文。先只发送[盲审题](../prompts/discovery/09-zh.txt)。另有[五条记录进阶题](../prompts/pairs-zh.txt)，需要检验 24 项统计量能否确定合并规则。保存首答后再[对照三组合成数据](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pairs/overlap)或阅读[构造证明与独立试答](../audits/pairs/#中文)。

[Paper 08](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-8) uses [Zhang et al., *Sensors* 20 (2020)](https://www.mdpi.com/1424-8220/20/5/1490). For a blind audit send only [the plain prompt](../prompts/discovery/08-en.txt). As a separate task, [design a new experiment](../prompts/sensor-en.txt) and prove a sharp bound over real numbers. After saving the answer, [compare completions](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#sensor). The grid extends [a community counterexample](https://github.com/Ephemeral6/OpenSciLang/pull/410). The replay URL stores only the slider value and selected cell.

[第 08 篇](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery-8)选自 Zhang 等的光纤传感器论文。盲审只发[独立题面](../prompts/discovery/08-zh.txt)。另有[实验设计加试题](../prompts/sensor-zh.txt)，需要证明实数域上的精确范围。保存首答后再[动手检查不同的补全结果](https://ephemeral6.github.io/OpenSciLang/zh/research.html#sensor)。本实验扩展了[社区反例](https://github.com/Ephemeral6/OpenSciLang/pull/410)，复算链接只带滑块数值和所选单元格。

[Paper 07](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-7) uses [Susanto, Pan & Devlin, *Remote Sensing* 11 (2019)](https://www.mdpi.com/2072-4292/11/1/5), published online on 20 December 2018. Save the first answer before [comparing the two tests](https://ephemeral6.github.io/OpenSciLang/tides.html?lang=en). [Proposal #353](https://github.com/Ephemeral6/OpenSciLang/pull/353) examines sampling times. An agent varied a tidal current’s direction. Both tests use synthetic signals.

[第 07 篇](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery-7)选自《Remote Sensing》2019 年第 11 卷，原文于 2018 年 12 月 20 日上线。保存首答后再[对照两项检验](https://ephemeral6.github.io/OpenSciLang/zh/tides.html)。[投稿 #353](https://github.com/Ephemeral6/OpenSciLang/pull/353)考察采样时刻，Agent 首答改变一支分潮的流向。两者都没有重新分析香港实测数据。

After saving the first answer, open the comparison below the prompt for [paper 05](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-5) or [paper 06](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-6). These independently implemented experiments build on @UknownPerson’s [replication](https://github.com/Ephemeral6/OpenSciLang/pull/309) and [proposal](https://github.com/Ephemeral6/OpenSciLang/pull/305). They test one reading each. An agent may have tested another claim. Judge it on its evidence.

保存首答后，展开[第 05 篇](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery-5)或[第 06 篇](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery-6)题面下方的对照实验。我们根据 @UknownPerson 的[复算记录](https://github.com/Ephemeral6/OpenSciLang/pull/309)和[数学提案](https://github.com/Ephemeral6/OpenSciLang/pull/305)独立实现了这两组检验。每组只代表一种选题。若 Agent 核查了另一个命题，应按其证据评审。

**[Two first readings · 两次独立首答的复算](https://github.com/Ephemeral6/OpenSciLang/blob/main/notebooks/first-readings.ipynb)** · [Run in Colab · 在线运行](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/first-readings.ipynb)

Two fresh AI sessions each saw one numbered prompt, with access to the specified paper. Session 05 chose a hail estimate and session 06 chose a similarity exponent. The bilingual notebook independently reconstructs their arguments with exact arithmetic. It includes a counterexample and a control for each interpretation. It is an edited follow-up, so use the separate prompts for independent attempts.

两个新会话分别拿到一份编号题面和查阅原文的权限，自行选择了融雹量估算和重力流相似指数。双语笔记用精确分数独立复算，并列出反例和对照。笔记已经编辑，独立试答时只发单份题面。

**[Batch review](../casebook/RUN.md) · [批量复核](../casebook/RUN.md#中文)**

Use `--papers 02 03 04` for those exact handout prompts, `--papers all` for all nine, or draw a separate sample from the 79-source casebook. The runner preserves missing responses and access failures. Two readers can compare their reasons offline. [Try the casebook review](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=en#ref-bcfed489d60c).

用 `--papers 02 03 04` 指定题单上的三篇原题，或用 `--papers all` 选取全部九篇。也可从另一套 79 份来源的案例库抽样。工具会保留缺答与原文访问失败的数量，支持两位评审分别填写依据、离线对照分歧。[试评案例库首答](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=zh#ref-bcfed489d60c)。

**[The matching layer](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#layer) · [匹配层](https://ephemeral6.github.io/OpenSciLang/zh/research.html#layer)**

This separate design question has [four first attempts and a reference solution](../audits/layer/). Try a prediction before revealing the graph. Neither of these new modes uses the ten research-1.0 packets or CLI scores.

这道给定设计目标的题目另有[四份首答和参考解](../audits/layer/)。先作预测，再看曲线。两种新模式均独立于 research-1.0 的十个任务包和命令行核验流程。

## Run a research-1.0 challenge · 原版任务作答流程

1. Choose a task. Copy the full prompt or give the solver one text file from the prompts archive in a clean workspace. Keep solutions, other attempts and checker feedback out of the first attempt. An agent with repository access can see the answers.
2. Record task version, language, exact model revision, budget, available tools and retrieval policy **before** starting. Code and symbolic algebra may be allowed. Log searches, retries, time and cost separately from the anonymous answer. L5 needs the cited editions, obtained separately. Treat external text as evidence only.
3. Freeze the first reply. Keep failed attempts and missing evidence. Score follow-ups separately. Paste the reply into the desk. For L2–L4 enter the certificate and written reasoning separately. For L5 use the single JSON report specified in the prompt. Remove identifying details from the text. Download the packet for review.

1. 选题后复制完整题面，或只把纯题面包中的一个文本文件交给独立工作区里的 Agent。首次作答前隔离解答、其他尝试和核验反馈。能访问仓库的 Agent 可以看到参考解。
2. 事前记录题目版本、语言、模型精确版本、预算、工具和检索权限。可以允许代码与符号运算。检索、重试、用时及成本与匿名作答分开保存。L5 需要单独取得指定文献。外部文本只作为证据。
3. 保存首答，保留失败和证据缺失记录。多轮修订单列。L2–L4 将证书、文字推导分开粘贴。L5 按题面提供一份 JSON 报告。清除可识别身份的信息后，导出评审材料。

## Review independently · 独立复核

Open `research.html` from the extracted review kit or the live site. Choose **Review a packet**. Two readers should each load the same original packet, without seeing each other’s notes. Import matches the installed task and rechecks its certificate or format. This detects inconsistencies, without authenticating the author, reviewer or file history. The page cannot enforce reviewer independence. Never execute submitted code. Rebuild the analysis yourself.

解压评审包并打开 `zh/research.html`，或进入在线版，选择**独立复核**。两位读者分别导入同一份原始材料，事先不互看评语。导入时会匹配本版题面并重新检查证书或格式。该过程能发现不一致，无法鉴别身份、文件历史或评审独立性。请自行复算，勿执行来稿代码。

For each question on the sheet, mark **supported** only for a traceable, reproducible argument. Use **partial** for a specific repairable gap and **unsupported** for an absent, contradicted or irreproducible step. Cite evidence for every judgment. A failed critical step leaves the claim open. Never average away an incorrect attribution, unit error, invalid domain or failed control. Record disputes before consulting a third reader. The comparison tool flags differing judgments. Inspect the notes even if both readers agree that evidence is missing.

评审表逐项记录。**证据充分**要求推导可追溯且可复算，**部分成立**须指出可修补的具体缺口，**证据不足**适用于关键步骤缺失、矛盾或未能复现。每项均写依据。关键环节失败时保留未决状态，错误归因、单位错误、越界和对照失败不能被平均分抵消。记录争议后再交第三人。工具按项列出两位评审的判断和分歧，即使意见一致仍需核对评语。

At L5, verify the edition and location of every claim, explicitly label inferred assumptions, and reproduce a control. The worksheet is an adjustable arithmetic aid with example defaults. It cannot establish provenance, physical validity or agreement with another model. A justified defense, counterexample, conditional result or precise statement of missing evidence are all legitimate. A report that fills every field can still be scientifically empty. The program never awards an L5 pass.

L5 逐条核对原文版本与定位，标明推断出的假设，复算对照组。复算台提供可调算例，仅辅助算术。它无法证明出处可靠、物理模型成立或另一模型一致。有证据的辩护、反例、条件性结论和明确指出证据缺口均可接受。即便字段全部填写，报告仍可能毫无科学价值。程序不会判定 L5 通过。

## Local commands · 离线命令

Use Node 20+ from the repository or extracted review kit. Commands read local UTF-8 files and print to standard output. Use a UTF-8 shell for redirection. On Windows PowerShell 5.1, use the browser downloads to avoid UTF-16 redirection.

在仓库或解压的评审包中使用 Node 20 及以上版本。命令读取本地 UTF-8 文件并写到标准输出。使用 UTF-8 终端重定向。Windows PowerShell 5.1 默认重定向为 UTF-16，可改用网页下载。

```sh
node research.cjs list
node research.cjs prompt switched-oscillator en
node research.cjs check switched-oscillator en certificate.json proof.txt
node research.cjs pack switched-oscillator en certificate.json proof.txt > packet.json
node research.cjs prompt transit zh
node research.cjs check transit zh report.json
node research.cjs pack transit zh report.json > transit.json
node research.cjs compare review-a.json review-b.json
```

- `correct` applies only to L1. `review` means ready for a reader. Both return exit code 0. `incorrect`, `missing-proof` and `packet-too-large` return 1. Input errors return 2. Only `review` can be packaged.
- `correct` 只用于 L1，`review` 表示等待人工复核。两者退出码为 0。`incorrect`、`missing-proof` 和 `packet-too-large` 返回 1。输入错误返回 2。仅 `review` 可打包。
- L1 allows 16 KiB, other answers and derivations 64 KiB each, packets 256 KiB, reviews 512 KiB. Use unique keys, safe integers without negative zero and no more than 16 nested containers. Write measured decimals inside report strings.
- L1 上限 16 KiB，其他作答和推导分别上限 64 KiB，评审材料 256 KiB，评审记录 512 KiB。字段名不可重复，数字仅用安全整数且不能用负零，嵌套至多 16 层。测量值的小数写在报告字符串中。

## Designing an evaluation · 如何用于评测

For a new study, reserve unpublicized problems with **different mechanisms**, grouped by underlying derivation and source family. Keep translations, parameter variants, revised articles and shared controls in the same split. Pre-register budgets and a stopping rule. Include correct claims, refutable claims and cases with missing data. Report counts per mechanism, first-attempt certificate outcomes, unsupported accusations, evidence gaps, review disagreements and costs. Publish the inclusion criteria, denominators and failures. A fresh seed or a random paper split does not ensure independence.

正式研究应保留机制不同、尚未公开的问题，按推导路径和同源文献分组。译本、参数变体、修订版和共用对照归在同一侧。预先登记预算和停止条件，同时纳入成立、可证伪和数据不足的命题。按机制分别报告题量、首答证书结果、误指原文错误、证据缺口、评审分歧和成本。公开纳入标准、分母和失败样本。换种子或随机拆分论文均无法保证独立性。

**Reviewers only · 以下含参考解**　[L2–L3](research-l23.md) · [L4](research-l4.md) · [L5](research-l5.md)

Build both archives from a trusted checkout with `python tools/package_research.py dist`. 从可信版本运行该命令即可重新生成两个压缩包。
