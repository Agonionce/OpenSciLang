# Review a batch of paper audits

[Review papers 02–04](https://ephemeral6.github.io/OpenSciLang/casebook/arxiv/review.html?lang=en) · [Reproduce the calculations](arxiv/) · [Separate casebook trial](pilot/) · [中文](#中文)

Give each fresh agent session one primary source and a question that leaves the claim open. Two readers can independently assess the answers in the same offline HTML file and compare where their judgments differ. There is no automatic scientific score.

## Run your own agent

Download [openscilang-papers.pyz](https://github.com/Ephemeral6/OpenSciLang/releases/download/paper-run-2/openscilang-papers.pyz) and use Python 3.11 or newer. From a checkout use `python casebook/run.py` instead. The program works offline and never calls a model. Your agent will need access to the papers.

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

Use `python openscilang-papers.pyz --version` to check for `paper-run-2`. It can still read earlier studies. Review files retain the `paper-run-1` data format so drafts for an unchanged batch still work.

## 中文

[试评第 02–04 题英文首答](https://ephemeral6.github.io/OpenSciLang/casebook/arxiv/review.html?lang=zh) · [复算这次试验](arxiv/#中文) · [另一组案例库试验](pilot/#中文) · [下载离线工具](https://github.com/Ephemeral6/OpenSciLang/releases/download/paper-run-2/openscilang-papers.pyz)

需要 Python 3.11 或更高版本。无需安装依赖。工具本身离线运行，Agent 需要另行取得所选版本的论文。使用仓库源码时将命令开头替换为 `python casebook/run.py`。

```sh
python openscilang-papers.pyz prepare study --lang zh --papers 02 03 04 --model "实际模型及版本" --tools "原文访问与 Python" --budget "每篇一次首答，限时十分钟"
```

按[九篇论文题单](../prompts/discovery/)的编号任选，工具保留输入顺序。将 `--papers 02 03 04` 改为 `--papers all` 即可选取全部九篇。若要从另一套 79 份来源的案例库抽样，改用 `--count 3 --seed 19`。用 `--version` 确认工具为 `paper-run-2`。它能读取旧批次，评审文件仍沿用 `paper-run-1` 格式，相同批次可以载入原来的草稿。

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
