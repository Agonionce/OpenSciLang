# A 20-minute paper audit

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

[学生练习](https://ephemeral6.github.io/OpenSciLang/lesson/transit-zh.html) · [教师讲义](https://ephemeral6.github.io/OpenSciLang/lesson/guide-zh.html)

适合学过比例和舍入的学生，备好计算器。建议用 20 分钟从一张真实论文中的分类表出发，先复算，再证明所有误报与漏报分配的界限，构造对照，最后写出结论的适用范围。

上表可下载 A4 与美式 Letter 两种纸型。只把学生卷、学生链接或教师页上的二维码发给学生。学生页面不含答案，整套材料公开可查。离开或切换语言前，请保存本地文本或打印作答。页面不会上传或自动保存答案。空白卷为一页，长答案可能另起一页。

收卷后可以[投屏复算](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html)，再试[只差一个阳性的边界题](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#one-sample)。教师讲义中的对照表为合成数据。[查看原文定位与完整推导](../audits/transit-metrics/zh.md)

## Rebuild

Edit `tools/transit_lesson.py`, `tools/lesson.css` and the two lesson scripts. Run `python tools/transit_lesson.py` at the repo root and check the results with `python tools/transit_lesson.py --check`. The PNGs encode the two public student URLs. The script embeds each QR in its guide. Both worksheets use the counts in `audits/transit-metrics/figure9.json`.

For updated PDFs, open each page in Chrome with a blank form. Print at 100% scale with backgrounds on and headers and footers off. Use A4 for the matching filename and US Letter for the `-letter.pdf` suffix. Check the single-page layout, test each QR and rerun `python -m unittest discover -s tests -p test_transit_lesson.py` before publishing.
