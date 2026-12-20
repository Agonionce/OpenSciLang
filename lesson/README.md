# Paper audits for the classroom

## Nine independent investigations · 九篇论文独立审读

[English A4 handout](nine-en.pdf) · [中文 A4 题单](nine-zh.pdf) · [Choose a paper](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en) · [在线选题](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html)

[Download the nine references](https://ephemeral6.github.io/OpenSciLang/lesson/nine.bib) for Zotero or LaTeX. The BibTeX entries follow the handout order, with six journal DOIs and three versioned arXiv papers. Keep those versions when citing the exercise. For example, paper 03 uses [OPERA v2](https://arxiv.org/abs/1109.4897v2). Drop the file into the [reading list](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) to reopen the same editions.

[下载九篇原文书目](https://ephemeral6.github.io/OpenSciLang/lesson/nine.bib)，可导入 Zotero 或用于 LaTeX。BibTeX 按题单顺序列出六篇期刊论文的 DOI 和三篇预印本的 arXiv 版本号。引用时请保留题面指定版本，例如第 03 题用的是 [OPERA 第 2 版](https://arxiv.org/abs/1109.4897v2)。把文件拖入[读书会清单](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris)，可以重新打开同一组原文。

Assign one square to each pair. The QR code and clickable tile open the same unhinted prompt. Give one reader the original paper and let the other run an agent with only the prompt. Save the first response, then check the source, assumptions and one control together. The printed text has no solutions. Internet access is needed to open the prompts and papers.

每组按编号选一个方格。扫码或点击都能打开同一份题面。一人独立读原文，另一人只把题面发给 Agent。保存首答后，合查原文位置、假设和一个对照。题单无解答，打开题面和论文需要联网。

To rebuild the handouts with the optional Python `qrcode` package installed, run `python tools/print_audits.py build/handouts` from the project root. Print each resulting HTML to a single A4 portrait PDF with browser headers and footers off. Verify all nine links and scan all nine codes in each edition before replacing the published PDFs.

## Journal club · 论文读书会

[Make your own cards](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) from a Zotero, BibTeX or RIS export. Choose **QR cards · A4**, open the local HTML, then print or save as PDF. Give each reader a numbered card. Scan to get the task, record a claim and assumption on paper, then trade cards and try to disprove the other reader's interpretation. [Review agent replies on the same list](../casebook/RUN.md#bring-your-own-papers).

[用自己的书目制作题卡](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris)。导入文献，点击“整组扫码题卡 · A4”，打开本地 HTML 打印或存成 PDF。每人按编号领一张，扫码看题，记下命题和假设，再交换题卡，尝试推翻对方的解读。[用同一组题评审 Agent 首答](../casebook/RUN.md#用自选论文组题)。

[Open three papers](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455) · [Print the A4 handout](club-en.pdf) · [Editable HTML](club-en.html) · [打开三篇论文](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#set/1/10.3390%2Faxioms12040348,10.5194%2Facp-19-5005-2019,10.3390%2Fmath10142455) · [中文 A4 讲义](club-zh.pdf) · [可编辑网页版](club-zh.html)

Give each group a number. Share the same link or project the QR code. Ask students to choose a claim and save their first answer before comparing work. Swap with a second reader. For examples after the activity, see [the planet detector](../audits/transit-metrics/) and [the soil and gravity-current notebook](../notebooks/first-readings.ipynb). Students can legitimately choose different claims.

给各组指定编号，共用一个链接或二维码。学生自选命题，先保存首答，再交换复核。课后可对照[行星探测实验](../audits/transit-metrics/zh.md)和[降雨与重力流复算笔记](../notebooks/first-readings.ipynb)。选题不同不代表作答错误。

[Build a list by topic](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#club) · [按主题组题](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html#club) · [List selection method](../docs/atlas-data.md)

To reprint the editable sheets, keep `club.css` in the same folder. Print at 100% on A4 with background graphics on and browser headers off. The QR encodes the same URL as the link around it. If the selection changes, update both.

### BibTeX and RIS

[Import your references](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) · [导入参考文献](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris) · [BibTeX](club.bib) · [RIS](club.ris)

1. Drop in a UTF-8 file up to 2 MiB or paste BibTeX. The three sample papers match the handout. The browser reads the file locally. Only identifiers you select go into the share link, in file order.
2. Check the editions. RIS uses `DO`. BibTeX prefers a literal `doi` in braces or quotes, then an `eprint` with `archivePrefix` or `eprinttype` set to `arXiv`. If none of those fields are present, a single `url` like `https://arxiv.org/abs/astro-ph/0206228v1` preserves the edition. Without a version suffix, enter the exact ID yourself. The reader skips unsupported records and does not expand macros. An unclosed field may hide later entries.
3. Pick 2–20 papers and create a list. **All prompts · JSONL** saves one task per line, without responses, submission links or grading keys. For one paper use the plain text download. Keep the frozen prompts with the run, assign one fresh session per paper and record any source access failures. These are open research questions for independent review.

1. 拖入不超过 2 MiB 的 UTF-8 文件或粘贴 BibTeX。两份示例文件与讲义使用相同的三篇论文。文件在本机读取，分享链接只含按原文件顺序排列的所选编号。
2. 核对版本。RIS 读取 `DO`。BibTeX 优先读取花括号或双引号内的 `doi`，其次读取 `archivePrefix` 或 `eprinttype` 标明 `arXiv` 的 `eprint`。若以上字段都没有，可从唯一的 `url` 字段读取带版本号的摘要页链接，如 `https://arxiv.org/abs/astro-ph/0206228v1`。若缺少版本号，请手动输入完整编号。工具跳过不支持的记录，不展开宏。未闭合的字段可能导致后续条目被跳过。
3. 选 2 到 20 篇生成清单，点 **下载整组题面 · JSONL**。每行一题，不含首答、投稿链接或评分答案。单篇任务可下载纯文本。请保留实际使用的题面，每篇新开会话，记录原文访问失败的情况。结论需独立复核。

Read the exported file with [Inspect AI](https://inspect.aisi.org.uk/datasets.html). This only loads the prompts locally. Use `zh` for the Chinese download.

用 Inspect AI 在本地读入题面。中文文件名将 `en` 换成 `zh`。这一步不会调用模型。

```python
from inspect_ai.dataset import json_dataset

papers = json_dataset("openscilang-prompts-en.jsonl")
for paper in papers:
    print(paper.id, paper.input.splitlines()[0])
```

## A 20-minute paper audit

[Start with a vote](https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=en#m1/nearest/2938/2475/150227) before showing the worksheet. Each reader sees the scores after answering. Votes stay in the browser. Ask the group to change the class balance and explain why their answer changes.

To reuse the exercise, [choose a table and copy the quiz](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#embed). Paste HTML into a course page, the Jupyter snippet into a Python cell or the Markdown link into a README. Embeds need internet and permission to load frames from GitHub Pages. A direct link is included. [Open the bilingual notebook in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/figure9.ipynb) or [download it](../notebooks/figure9.ipynb) and skip the optional online quiz for offline calculation.

[Open the student worksheet](https://ephemeral6.github.io/OpenSciLang/lesson/transit-en.html) · [Open the teacher guide](https://ephemeral6.github.io/OpenSciLang/lesson/guide-en.html) · [中文](#中文)

Can the same confusion matrix give both scores in a planet detection paper? Students need ratios, rounding and a calculator. They compute two scores, reason about all possible allocations of errors and build their own counterexample to an overbroad conclusion.

| Give out only the student copy | For instructors, includes solutions |
| --- | --- |
| [A4 worksheet](transit-en.pdf) · [US Letter worksheet](transit-en-letter.pdf) | [A4 guide](guide-en.pdf) · [US Letter guide](guide-en-letter.pdf) |
| [中文学生卷 A4](transit-zh.pdf) · [Letter](transit-zh-letter.pdf) | [中文教师讲义 A4](guide-zh.pdf) · [Letter](guide-zh-letter.pdf) |

1. Distribute the worksheet link, the QR in the guide, or a student PDF. The student HTML files have no solution or link to the guide. All materials are public. This is an open exercise.
2. Students can save a text file or print their responses. The worksheet does not upload or store answers. Save before closing the tab or switching languages. Long answers can take extra printed pages.
3. After collecting answers, [project the experiment](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en) and try the [one-sample extension](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#one-sample) based on [@Monkeypox966’s replication](https://github.com/Ephemeral6/OpenSciLang/pull/246). The guide includes a 10-point rubric and suggested timing.

[Original paper](https://doi.org/10.3390/axioms12040348) · [Transcription, assumptions and proof](../audits/transit-metrics/). The counts are from Figure 9. The alternative table in the guide is synthetic. The timing is a suggested allocation.

## 中文

发练习前先[请每人独立判断](https://ephemeral6.github.io/OpenSciLang/web/reports/figure9.html?lang=zh#m1/nearest/2938/2475/150227)，作答后才显示计算。选择只在当前页面生效。再换一张表，请大家解释改变类别比例为什么会改变结论。

[选好计数和舍入规则，复制题卡](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#embed)。HTML 可贴进课程网页，Jupyter 代码可放进 Python 单元格，Markdown 链接可放进 README。嵌入需要联网，并允许加载 GitHub Pages 页面，也可使用附带的直达链接。[用 Colab 打开双语笔记本](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/figure9.ipynb)或[下载笔记本](../notebooks/figure9.ipynb)，跳过可选的在线题卡即可离线复算。

[学生练习](https://ephemeral6.github.io/OpenSciLang/lesson/transit-zh.html) · [教师讲义](https://ephemeral6.github.io/OpenSciLang/lesson/guide-zh.html)

适合学过比例和舍入的学生，备好计算器。建议用 20 分钟从一张真实论文中的分类表出发，先复算，再证明所有误报与漏报分配的界限，构造对照，最后写出结论的适用范围。

上表可下载 A4 与美式 Letter 两种纸型。只把学生卷、学生链接或教师页上的二维码发给学生。学生页面不含答案，整套材料公开可查。离开或切换语言前，请保存本地文本或打印作答。页面不会上传或自动保存答案。空白卷为一页，长答案可能另起一页。

收卷后可以[投屏复算](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html)，再试[只差一个阳性的边界题](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#one-sample)。教师讲义中的对照表为合成数据。[查看原文定位与完整推导](../audits/transit-metrics/zh.md)

## Rebuild

Edit `tools/transit_lesson.py`, `tools/lesson.css` and the two lesson scripts. Run `python tools/transit_lesson.py` at the repo root and check the results with `python tools/transit_lesson.py --check`. The PNGs encode the two public student URLs. The script embeds each QR in its guide. Both worksheets use the counts in `audits/transit-metrics/figure9.json`.

For updated PDFs, open each page in Chrome with a blank form. Print at 100% scale with backgrounds on and headers and footers off. Use A4 for the matching filename and US Letter for the `-letter.pdf` suffix. Check the single-page layout, test each QR and rerun `python -m unittest discover -s tests -p test_transit_lesson.py` before publishing.
