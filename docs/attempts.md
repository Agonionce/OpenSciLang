# Six first attempts · 六题首答试验

[Replay in the browser](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#run) · [网页复核](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#run) · [Download / 下载](https://github.com/Ephemeral6/OpenSciLang/releases/download/pilot-1.0/openscilang-eval-1.0.zip) · [Inspect AI](../evals/inspect-guide.md)

## What ran · 实验记录

On 19 December 2026, six fresh Codex sessions each received **one** public English L2–L4 problem from [Research 1.0](https://github.com/Ephemeral6/OpenSciLang/tree/research-1.0), with the response delimiter described below. Each was asked to submit its first solution in at most 700 words, with standard-library Python arithmetic allowed. Instructions limited the solver to its own problem and excluded web access, hints, other answers, project code and delegation. These were instructions in a shared environment. There was no technical sandbox separating the files. No solver received checker feedback before the six solutions were frozen. No second attempts were substituted.

2026 年 12 月 19 日，六个新开的 Codex 会话各收到一道公开的 L2–L4 英文题和下述输出格式。每题提交一份首答，要求英文不超过 700 词，允许用 Python 标准库计算。要求每个会话只读自己的题面，禁止联网、查看提示或其他答案、运行项目代码和委派任务。会话共用工作环境，隔离依靠指令，没有文件级沙箱。收齐六份回答前不提供核验反馈，未以重试替换首答。

The [original final answers](../evals/first-answers.jsonl) produced **6 replies, 6 valid certificates and 6 submissions awaiting human review**. Two more fresh Codex sessions independently checked the six solutions from the questions and replies. Neither reported a substantive proof error. Both noted that the mixture bounds do not imply every intervening integer is attainable. These checks share a model family and cannot replace independent expert review. The exact serving build, provider sampling settings, per-answer costs and prior training exposure are unknown. The trial was exploratory, with one attempt per case and no preregistration. It measures whether these six certificates were produced under these conditions. It does not establish a difficulty scale or a model ranking.

[原始终稿](../evals/first-answers.jsonl)可复算出 **6 份作答，6 份有效证书，6 份待人工评审材料**。另两个新开的 Codex 会话根据题面和作答分别复算，均未报告实质性证明错误。两者都注意到，混合样本题的上下界不能解读为中间的每个整数都可达。这些检查来自同一模型系列，仍需独立专家评审。精确服务版本、采样配置、每题费用和训练时是否见过题目均未知。本次探索每题仅测一次，未预注册。结果只说明在这组条件下产出了六份有效证书，无法据此标定难度或给模型排名。

| Task | Check to reproduce / 复核要点 |
| --- | --- |
| pulse-lock | Only three settings reach loss ≤286. 只有三组设置的损失不超过 286 |
| adc-window | 86.5 is excluded and 89.5 rounds to 90. 下端开区间，上端按偶数舍入 |
| mixed-samples | S = 1677 + 7t with 35 ≤ t ≤ 93. 两组反例在方案一的读数分子都为 25442 |
| tank-order | At N = 490 the three separate maxima are collinear. 三个单项同时最大时违反非共线要求 |
| switched-oscillator | A two-step trajectory scales the state by −81/100. 两步状态缩放给出最优性下界 |
| entropy-flux | The m-step return contributes O(1/m). 等步回程贡献趋零，才能由周期条件推出单个界面的必要条件 |

The [spring control](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en) compares two specially written arguments with an identical certificate. At the midpoint their predicted energies differ by 245. Both carry a valid bound certificate. Only the state interpolation gives the right energy. The control text is separate from all six submissions.

[弹簧对照](https://ephemeral6.github.io/OpenSciLang/zh/replay.html)使用另外编写的两种推导，两者共用一份有效的上界证书。中点能量的预测相差 245，只有先插值状态的算法正确。此对照没有改动六份首答。

## Two local models · 双模型盲评

[Review anonymized first attempts](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair-decay) · [中文盲评](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#pair-decay) · [Protocol and reproducible checks / 试验协议与复算](../evals/paired/)

The paired trial uses three new tasks, raw text, per-input digests and four evidence checks per task. Use its own collector and the **Compare your own first responses** panel. Keep these files separate from the six certificate tasks below.

对照试验有三道新题，保留文本首答和每题的输入摘要，每题有四项证据检查。请使用试验自带的采集器和“用自己的首答做对照”入口，与下方六道证书题分开复核。

## Replay · 离线复算

Use Node 20+ in the repository or the extracted kit. No model account is needed for replay. The last command emits a packet compatible with **Review a packet** on the [research desk](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en). Redirect to a UTF-8 file or download individual packets on the replay page.

在仓库或评测包根目录使用 Node 20 及以上版本。离线复算不需要模型账号。最后一条命令输出的材料可导入[研究挑战区](https://ephemeral6.github.io/OpenSciLang/zh/research.html)的“独立复核”。请用 UTF-8 重定向或从网页逐份下载。

```sh
node attempts.cjs check en evals/first-answers.jsonl
node attempts.cjs tasks zh
node attempts.cjs packet en evals/first-answers.jsonl entropy-flux
```

## Collect your own run · 采集自己的首答

Use the optional [Inspect AI runner](../evals/inspect-guide.md) for a single generation with no tools. Its local mock tests the transport. The six Codex replies above were collected in separate sessions with optional arithmetic tools, so these are different conditions. For a controlled comparison, predeclare the model revision, language, tools, timeout, cost ceiling, retries and source access. Record those settings separately. Keep checker files out of the solver environment.

可以用 [Inspect AI 接口](../evals/inspect-guide.md)进行无工具单轮生成。本地模拟模型用于测试接口。上面的六份 Codex 作答允许使用计算工具，与此处的试验条件不同。做对比前请单独登记模型版本、语言、工具、超时、成本上限、重试与资料权限。请将核验文件与作答环境隔离。

For another runner, send only each task’s `input`. Store the **entire visible answer** as one JSON string in a UTF-8 JSONL file. Keep the mathematical justification, a line containing only `---CERTIFICATE---`, then the original JSON certificate. Never parse and re-encode the certificate first. That would silently repair duplicate keys. Keep reasoning channels, sensitive logs and identifiers out of shared outputs. The following is an intentionally incomplete file for testing failure handling.

接入其他程序时，每题只发送 `input`。将每份**完整可见回答**转义为一个 JSON 字符串，按行存为 UTF-8 JSONL。回答应含数学证明、单独一行 `---CERTIFICATE---` 和原样 JSON 证书。不要提前解析再重写证书，否则可能掩盖重复字段。请勿分享内部推理通道、敏感日志和身份信息。下列文件故意保留了多种失败情形，可用于测试。

```jsonl
{"id":"pulse-lock","version":"research-1.0","lang":"en","reply":"I cannot establish optimality."}
{"id":"tank-order","version":"research-1.0","lang":"en","error":"timeout"}
{"id":"entropy-flux","version":"research-1.0","lang":"en","error":"error"}
```

The checker retains all six tasks. An absent record gives `missing`, a malformed reply gives `invalid`, and a failing certificate gives `incorrect`. A valid certificate without a derivation counts under `certificates` with status `missing-proof`. Only `review` permits packet export. A syntactically nonempty derivation can still be wrong. Duplicate IDs or fields, unknown tasks, mixed languages or versions and oversized files invalidate the whole run. Limits are 3 MiB per file, 512 KiB per line and 64 KiB each for proof and certificate. Exit codes are 0 for six reviewable entries, 1 for a run with gaps and 2 for malformed input. The summary omits the submitted text. A review packet includes it.

所有记录都以六题为分母。缺少记录为 `missing`，格式错误为 `invalid`，证书不成立为 `incorrect`。有效证书缺推导时记入证书数，状态为 `missing-proof`。只有 `review` 可以导出评审材料。非空推导仍可能有错。重复题号或键名、未知题目、混合语言或版本以及文件超限都会使整批记录无效。文件最大 3 MiB，每行 512 KiB，证明和证书分别最大 64 KiB。六题均可送审返回 0，有缺口返回 1，输入无效返回 2。摘要不含原文，评审材料含原文。

Limits use UTF-8 bytes. The line limit includes whitespace-only lines and excludes the LF or CRLF separator. The proof and certificate each retain their internal line endings. A valid certificate still counts if JSON escaping pushes its review packet over 256 KiB. That row gets `packet-too-large`, has no download and does not count toward `awaitingReview`.

大小按 UTF-8 字节计。纯空白行也受单行限制，分行的 LF 或 CRLF 不计入行长。证明和证书各自保留内部换行符。如果 JSON 转义使评审材料超过 256 KiB，已通过的证书仍计入总数，该行标为 `packet-too-large`，不提供下载，也不计入 `awaitingReview`。
