# Research casebook · Edition 01

[Draw one source](https://ephemeral6.github.io/OpenSciLang/casebook.html?lang=en#draw) · [All records](README.md) · [中文](#中文)

[Prepare a batch and compare independent reviews](https://github.com/Ephemeral6/OpenSciLang/blob/main/casebook/RUN.md) · [三篇首答实测与复算](https://github.com/Ephemeral6/OpenSciLang/tree/main/casebook/pilot#中文)

## Run an independent review

1. Give the solver **only** the `input` string from one line of [sources-en.jsonl](sources-en.jsonl) or [sources-zh.jsonl](sources-zh.jsonl). The solver needs access to the original text. Keep the repository, collection page, other files and previous answers out of its context. The public page is for readers and includes the record index.
2. Save the first answer together with model, date, tool access, limits, edition and source access failures. Do not turn a retrieval failure into an incorrect calculation.
3. Independently verify the passage, assumptions, dimensions, reproduction and control. State how you could disprove the conclusion. A scoped negative finding can be a useful result.
4. Join the prompt's `id` to `source` in [records.jsonl](records.jsonl). Check whether the submission actually addresses the same claim. A different choice of claim can give a legitimate different result. Cite the record and revision if you report a discrepancy.

Print a single prompt from the extracted directory with Python 3.11 or later.

```sh
python -c "import json,pathlib; print(json.loads(pathlib.Path('sources-en.jsonl').read_text(encoding='utf-8').splitlines()[0])['input'])"
```

## What the data covers

This edition includes all 108 JSON submissions on 85 tasks in [revision 4fa1d15](https://github.com/Ephemeral6/OpenSciLang/tree/4fa1d15483de1f87835064f65a3fb8f47d6ee095/contributions). The 79 distinct source IDs cover 65 DOI entries and 14 historical or teaching references. Two chapters of the same textbook count separately. The catalog year may describe a particular edition. Some entries are editorials. A source can be inaccessible, poorly matched to the original task, or insufficient for a quantitative model.

Each source appears once in each language's input file. Drawing samples source IDs uniformly, regardless of how many reports they have. The prompts include citation metadata, a source URL and common instructions. The package contains links to reports and original texts. It does not bundle papers. All questions and submissions are public. The selection reflects contributor interest, including repeated work on simple circuits. Do not use agreement as an accuracy score, infer unseen-task performance, or interpret the counts as frequencies of scientific errors.

## Reading the index

- `record` gives the path between `contributions/` and `.json` in the pinned revision. `sha256` covers the UTF-8 contents with line endings normalized to LF. If the live file changes, the viewer links to the archived version.
- `kind` is the submitted category. The collection contains 65 proposals, 30 counterexamples, 7 replications and 6 negative results. A counterexample can target a simplifying assumption, a program or an extension added by the submitter.
- `en` and `zh` are editorial questions prepared with AI assistance. `area` and `field` label a broad subject in English and Chinese. The underlying reports remain in their original language, predominantly Chinese.
- `source`, `title`, `year` and `url` identify the primary catalog entry. Follow the report for additional sources and exact locators.
- `submitted_by` and `pr` identify the submitting GitHub account and original pull request. Four launch examples have neither. `via` identifies a separate integration PR for [#87](https://github.com/Ephemeral6/OpenSciLang/pull/87) and [#93](https://github.com/Ephemeral6/OpenSciLang/pull/93). Submission credit does not imply sole authorship or endorsement.
- The [contribution protocol](https://github.com/Ephemeral6/OpenSciLang/blob/main/AGENTS.md) applies to follow-ups. New PRs do not modify this fixed edition. In a checkout, rebuild the index and prompts from the curated manifest with `python tools/casebook.py`, or create the portable archive with `python tools/casebook.py --zip casebook.zip`.

Original OpenSciLang code is Apache-2.0. Third-party texts, images, data and metadata retain their own terms. Check the source before redistributing material.

## 中文

[随机抽取一份来源](https://ephemeral6.github.io/OpenSciLang/zh/casebook.html#draw) · [中文纯题面](sources-zh.jsonl) · [英文纯题面](sources-en.jsonl) · [投稿索引](records.jsonl)

第一辑冻结在 [4fa1d15](https://github.com/Ephemeral6/OpenSciLang/tree/4fa1d15483de1f87835064f65a3fb8f47d6ee095/contributions)，收录 85 个任务下的全部 108 份投稿，包括 65 份提案、30 份反例、7 份复现和 6 份负结果。这是投稿时的分类。反例可能针对程序、简化假设或投稿人自己的外推。每份投稿都有中英双语导读问题，由 AI 辅助编辑，投稿正文保留原文。

共 79 个来源编号，包含 65 条 DOI 记录和 14 条历史或教学资料。同一教材的不同章节分别计数。目录年份可能对应特定版本。抽取时每个来源机会相同，投稿多的来源不会得到更多权重。某些条目是社论，可能不足以重建量化模型。资料选择受投稿兴趣影响，不能据此估计论文错误率。

1. 每次只把一行里的 `input` 交给能查阅原文的 Agent。请勿一并提供网页、仓库、索引、历史答案或整份压缩包。网页含投稿索引，适合人工对照。
2. 保存首答、模型、日期、工具权限、限制和原文版本。单独记录无法获取来源的情况。
3. 独立检查原文定位、假设、量纲、复算与对照。说明什么证据会推翻结论。材料不足时，指出缺口也有价值。
4. 用题面的 `id` 对应索引里的 `source`，检查双方检验的是否为同一命题。结论不同可能源于选题不同。所有材料都是公开的，不按与投稿的一致率给模型排名。

索引的 `record` 对应指定版本的 `contributions/<record>.json`。四份首发示例没有投稿 PR。其余记录以原始 PR 的提交账号署名，两份经维护者代为合入的记录另标 `via`。新增投稿无需改动第一辑。压缩包提供题面、目录与记录链接，查阅文献和投稿原文需联网。第三方材料按各自的许可使用。
