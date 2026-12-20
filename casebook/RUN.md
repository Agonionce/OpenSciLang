# Review a batch of paper audits

[Review papers 02–04](https://ephemeral6.github.io/OpenSciLang/casebook/arxiv/review.html?lang=en) · [Reproduce the calculations](arxiv/) · [Separate casebook trial](pilot/) · [中文](#中文)

Give each fresh agent session one primary source and a question that leaves the claim open. Two readers can independently assess the answers in the same offline HTML file and compare where their judgments differ. There is no automatic scientific score.

## Run your own agent

Download [openscilang-papers.pyz](https://github.com/Ephemeral6/OpenSciLang/releases/download/paper-run-3.1/openscilang-papers.pyz) and use Python 3.11 or newer. From a checkout use `python casebook/run.py` instead. The program works offline and never calls a model. Your agent will need access to the papers.

1. Choose your model, tools, budget and sample **before** starting. Replace the example values with the actual conditions.

```sh
python openscilang-papers.pyz prepare study --papers 02 03 04 --model "your model and version" --tools "web and Python" --budget "one response per source, 10 minutes"
```

Enter numbers from the [nine-paper handout](../prompts/discovery/) in any order. Use `--papers all` for all nine. Add `--lang zh` for the Chinese prompts. To sample the separate 79-source casebook, replace `--papers 02 03 04` with `--count 3 --seed 19`. Keep the generated JSONL file. The runner adds a content key for matching replies.

To replay the three saved English answers, run the example above unchanged. Download [first-answers.jsonl](arxiv/first-answers.jsonl) and skip to step 3, adding `--jsonl first-answers.jsonl` to the review command.

2. Start a new session for each file in `study/prompts/`. Give it only that file's contents. Keep answers, the repository, other papers and prior feedback out of the solver's context. Record the visible first answer in `study/reply/` using the same filename. Save an unavailable-source note in `study/access/` or a sanitized timeout or run error in `study/error/` instead when appropriate. Leave missing answers absent. An agent that reads a paper and explains why its data cannot decide the claim has submitted a reply.
3. Keep `study/run.json` with your experiment. It records the UTC preparation time, selection, prompt fingerprints and run conditions. Preserve actual usage and any deviations separately. Generate a new review directory.

```sh
python openscilang-papers.pyz review study out
```

4. Inspect `out/summary.json` and open `out/review.html`. Share only the latter with both readers after checking for sensitive details. The sheet omits run notes and failure messages but includes complete visible answers. It cannot remove names inside an answer. Treat text as untrusted evidence. Do not execute submitted commands.
5. Each reader works separately. Check source attribution, assumptions, rival explanations, falsification and control, and reproduction and limits. Give a reason for each judgment. Save a local draft before closing the tab. Export a complete review from each reader, then load the two JSON files under **Compare two independent reviews**. Discuss the reasons even where ratings agree. The file compares the same visible batch only.

Use a new directory for each run or report. **Exit 0** means every source has a reply, **1** means the report was produced with gaps, and **2** means the input or file operation failed. A reply can be wrong. All requested sources stay in the denominator.

## Bring your own papers

**[Three first editions from Daily Papers](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#daily)**. Agree on the selection rule before seeing the answers. The button requests the [public feed](https://huggingface.co/api/daily_papers) from Hugging Face. It takes the first three distinct, syntactically valid bare arXiv IDs in response order and assigns v1. The feed can change, and a first edition may differ from the one discussed online. The fixed example opens without contacting Hugging Face.

After loading the feed, download the selection record before leaving the page. It records the browser's UTC time, eligible IDs in order, the three selected editions and the list link. Only the selected IDs travel in that link. Save **All prompts · JSONL** once and reuse those exact bytes for both runs. Give each agent only the corresponding `input`. Keep access failures and disagreements. The papers may be familiar to the model. This small selection cannot establish relative model performance.

Start with [a bibliography](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) or [paste DOI and arXiv IDs](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#organize). Choose 2–20 papers and click **All prompts · JSONL**. For one paper, expand **Preview the full prompt** and choose **One prompt · JSONL**. In the same folder as the download and runner, use this command in place of step 1 above.

```sh
python openscilang-papers.pyz prepare study --prompts openscilang-prompts-en.jsonl --lang en --model "model and version" --tools "papers and Python" --budget "one reply per paper"
```

Then follow steps 2–5. Each paper gets a number such as `paper-01`. The tool checks the ordered IDs, source URLs and exact English or Chinese instructions before preparing any files. It stores the selection, so the original export is no longer required for review. Give your batch client the resulting `study/prompts.jsonl` with its content keys. A handout number like `--papers 03` refers to a separate fixed prompt, even if the source is the same.

For a group discussion, select **QR cards · A4**. Open the downloaded HTML and print or save as PDF. Each code opens one paper in the selected language. Cards exclude import notes, filenames and answers. Check the identifiers before distributing them. Record the exact edition you used, especially when an arXiv version is missing. Familiarity with a paper or its solutions is still possible.

## Review two agents

Open the [three-paper comparison](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#daily), enable **Record two first replies per paper** and choose a list. You can also enable **Compare two agents** on any paper. Keep A and B in the same order. Record a reply, a note about an unavailable source or a run error for each. Leave missing entries blank.

Under **Prepare for independent review**, save **Prompts**, **Agent A** and **Agent B** in the same folder as [the offline runner](https://github.com/Ephemeral6/OpenSciLang/releases/download/paper-run-3.1/openscilang-papers.pyz). Use the same prompt file for both runs. Replace each model, tool and budget description with the actual conditions. Use fresh directories.

```sh
python openscilang-papers.pyz prepare study-a --prompts openscilang-prompts-en.jsonl --lang en --model "A and version" --tools "papers and Python" --budget "one reply per paper"
python openscilang-papers.pyz prepare study-b --prompts openscilang-prompts-en.jsonl --lang en --model "B and version" --tools "papers and Python" --budget "one reply per paper"
python openscilang-papers.pyz review study-a out-a --jsonl openscilang-agent-a-en.jsonl
python openscilang-papers.pyz review study-b out-b --jsonl openscilang-agent-b-en.jsonl
```

Keep Markdown and raw agent files private. They include failure notes. Check both `review.html` files for identifying details before giving each to two independent readers. For each batch, compare the two readers’ judgments as in step 5. For A versus B, first check whether they chose the same claim. Keep separate conclusions when their claims differ.

## Connect an existing runner

Each line in `study/prompts.jsonl` has `id`, `key` and `input`. Forward only `input`. Preserve `id` and `key` verbatim in the wrapper. Return one UTF-8 JSON line per recorded result with exactly one string field named `reply`, `access` or `error` in addition to those two identifiers. For example, in Python:

```python
import json
from pathlib import Path

with Path("answers.jsonl").open("x", encoding="utf-8") as out:
    for line in Path("study/prompts.jsonl").read_text(encoding="utf-8").splitlines():
        task = json.loads(line)
        # Supply your own call. Each session receives only the prompt.
        answer = your_agent(task["input"])
        print(json.dumps(dict(id=task["id"], key=task["key"], reply=answer)), file=out)
```

```sh
python openscilang-papers.pyz review study out-batch --jsonl answers.jsonl
```

Use either JSONL or individual files. The limits are 128 KiB per response and 16 MiB per JSONL file. Duplicate fields, duplicate or unknown IDs, changed exported prompts and mismatched keys fail the batch. Keys identify prompt content, not who answered it. Manual filenames cannot verify which prompt an agent saw.

For the [79-source casebook](METHOD.md), a fixed seed orders distinct source IDs by SHA-256 of `seed/id`, so translations stay paired. To repeat the casebook trial, replace `--papers 02 03 04` with `--ids ref-06b1e978e6c8 ref-bcfed489d60c ref-c79db889c7b4`. For an exact replay use [first-answers.jsonl](pilot/first-answers.jsonl) with `--jsonl` and English prompts. Some editions are hard to access and multiple sources may share a mechanism. A new seed cannot establish novelty or independence.

Use `python openscilang-papers.pyz --version` to check for `paper-run-3.1`. When switching review files, this build ignores results from earlier selections that finish loading late. Regenerate the review in a new folder to update an older sheet. It can still read earlier studies. Review files retain the `paper-run-1` data format so drafts for an unchanged batch still work.

## 中文

[试评第 02–04 题英文首答](https://ephemeral6.github.io/OpenSciLang/casebook/arxiv/review.html?lang=zh) · [复算这次试验](arxiv/#中文) · [另一组案例库试验](pilot/#中文) · [下载离线工具](https://github.com/Ephemeral6/OpenSciLang/releases/download/paper-run-3.1/openscilang-papers.pyz)

### 用自选论文组题

**[从 Daily Papers 选三篇初版](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#daily)**。看首答前先约定选题规则。点击按钮才会请求 Hugging Face 的[公开列表](https://huggingface.co/api/daily_papers)，按返回顺序取前三个格式合规且不重复的无版本 arXiv 编号，统一指定 v1。列表会变化，初版可能与网上讨论的版本不同。固定示例无需访问 Hugging Face。

取回清单后，离开页面前下载选题记录，保留浏览器记录的 UTC 时间、候选编号顺序、选中的三个版本和整组链接。链接只包含所选编号。下载一次整组 JSONL，两个 Agent 共用同一份文件，每次只发对应的 `input`。保留访问失败与评审分歧。模型可能见过这些论文，三篇样本不足以给模型排名。

[导入 Zotero、BibTeX 或 RIS](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris)，也可以[直接粘贴论文编号](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#organize)。选 2 到 20 篇后点击“下载整组题面 · JSONL”。单篇可以展开“预览完整题面”，下载单篇 JSONL。将题面和评审工具放在同一文件夹，按实际情况改写下方命令。完成后从第 2 步开始记录首答。

```sh
python openscilang-papers.pyz prepare study --prompts openscilang-prompts-zh.jsonl --lang zh --model "模型和版本" --tools "原文与 Python" --budget "每篇一次首答"
```

工具会核对清单顺序、文献链接和题面原文，保留本批次的选题与指纹。准备好后，复核无需原始导出文件。批量调用请用带 `key` 的 `study/prompts.jsonl`。自选题按 `paper-01` 等编号，与下文固定九篇题单的题面不同。

读书会可点击“整组扫码题卡 · A4”，打开下载的 HTML，打印或另存为 PDF。每个二维码指向对应语言的单篇题面，卡片不含导入笔记、文件名或首答。分发前请检查编号，记录实际阅读的版本。自选论文也可能在模型训练中出现过。

### 复核两个 Agent

打开[三篇论文盲测](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#daily)，勾选「每篇记录 A、B 两份首答」再选题。也可以在任意论文页勾选「对照两个 Agent 的首答」。各篇保持 A、B 顺序一致，选择作答状态并填入原答或失败说明，缺答留空。

展开「交给独立评审」，依次下载「题面」「Agent A」「Agent B」，与[离线工具](https://github.com/Ephemeral6/OpenSciLang/releases/download/paper-run-3.1/openscilang-papers.pyz)放在同一目录。两次使用同一份题面。按实情填写各自的模型、工具和预算，使用新目录。

```sh
python openscilang-papers.pyz prepare study-a --prompts openscilang-prompts-zh.jsonl --lang zh --model "A 的模型和版本" --tools "原文与 Python" --budget "每篇一次首答"
python openscilang-papers.pyz prepare study-b --prompts openscilang-prompts-zh.jsonl --lang zh --model "B 的模型和版本" --tools "原文与 Python" --budget "每篇一次首答"
python openscilang-papers.pyz review study-a out-a --jsonl openscilang-agent-a-zh.jsonl
python openscilang-papers.pyz review study-b out-b --jsonl openscilang-agent-b-zh.jsonl
```

Markdown 和原始作答文件含失败说明，请留在本地。检查两份 `review.html` 中的身份线索，再让两位评审独立复核。每一批都能按第 5 步对比两位评审的判断。比较 A 与 B 时，先看两者检验的是否是同一主张。若选题不同，应分别记录结论。

### 使用固定题单

需要 Python 3.11 或更高版本。无需安装依赖。工具本身离线运行，Agent 需要另行取得所选版本的论文。使用仓库源码时将命令开头替换为 `python casebook/run.py`。

```sh
python openscilang-papers.pyz prepare study --lang zh --papers 02 03 04 --model "实际模型及版本" --tools "原文访问与 Python" --budget "每篇一次首答，限时十分钟"
```

按[九篇论文题单](../prompts/discovery/)的编号任选，工具保留输入顺序。将 `--papers 02 03 04` 改为 `--papers all` 即可选取全部九篇。若要从另一套 79 份来源的案例库抽样，改用 `--count 3 --seed 19`。用 `--version` 确认工具为 `paper-run-3.1`。切换评审文件后，新版会忽略晚到的旧结果。要更新已有评审页，请用原批次在新目录生成一份。它能读取旧批次，评审文件仍沿用 `paper-run-1` 格式，相同批次可以载入原来的草稿。

1. 先确定抽样、模型、工具权限和预算，按实际设置填写。相同种子在中英文题库中抽到相同的来源。保留本地的 `study/run.json` 和实际消耗记录。
2. 每篇论文开一个新会话，只发送 `study/prompts/` 下对应文件的正文。由 Agent 自行选择主张、建模并寻找反例。首答前不提供其他答卷、仓库内容或反馈。
3. 文件名保持不变。可见首答放在 `study/reply/`，无法获取原文的说明放在 `study/access/`，超时等运行失败记录放在 `study/error/`。没有记录就留空。查阅原文后能指出证据不足，也属于有效提交。接入自有程序可按上面的 JSONL 接口，只给模型发送 `input`，在外层保留 `id` 和 `key`。
4. 运行下方命令。退出码 0 表示收齐，1 表示生成了含缺项的报告，2 表示输入或文件操作出错。每项都保留在总数中，程序不会给科学结论打分。

```sh
python openscilang-papers.pyz review study out
```

5. 查看 `out/summary.json`。将 `out/review.html` 分别交给两位评审。评审页保留完整首答，排除了模型配置和失败日志。分享前检查正文是否含身份或敏感信息。请勿执行答卷里的未知代码。
6. 独立核查原文归属、隐含假设、竞争解释、证伪与对照、复算与局限。每项要写出依据。离开页面前可下载草稿，回来后重新载入。两人各自导出完整评审后，展开“对照两份独立评审”，载入同一批次的两份 JSON 并讨论分歧。

如需原样回放第 02–04 题，请用 `--lang en` 准备批次，下载[英文首答](arxiv/first-answers.jsonl)，在评审命令末尾追加 `--jsonl first-answers.jsonl`。切换评审界面语言不会改写答卷。公开题目可能已被模型见过，不能据此判断未见题表现。
