# Rounded classification reports and compatible confusion matrices

[Explore the results](https://ephemeral6.github.io/OpenSciLang/rounding.html?lang=en) · [中文实验](https://ephemeral6.github.io/OpenSciLang/zh/rounding.html) · [中文说明](#中文) · [Python package](../docs/python.md)

**Can two tables have the same classification report even at full precision?** With three classes and four examples per class, 2,057 of 3,375 ordered confusion matrices share their exact scores with another matrix. Of the 1,961 distinct exact reports, 643 have multiple explanations. This exhaustive synthetic study counts each matrix once. It makes no estimate for deployed classifiers.

## Get the data

[Download the 1.0.0 snapshot](https://github.com/Ephemeral6/OpenSciLang/releases/download/rounding-1.0.0/OpenSciLang-Rounding-1.0.0.zip) for the original tables, keys and generator. For a live Python example, use the in-memory loader below. It also works in long Windows project paths.

| File | Rows | Use |
| --- | ---: | --- |
| [reports.jsonl](https://ephemeral6.github.io/OpenSciLang/rounding/reports.jsonl) | 5,978 | Inputs only. Each row has `id`, `classes`, `digits` and the text `report`. Preserve trailing zeros. |
| [answers.jsonl](https://ephemeral6.github.io/OpenSciLang/rounding/answers.jsonl) | 5,978 | Join by `id`. Both `half_even` and `both_ties` contain `count`, `min_errors` and `max_errors`. |
| [tables.jsonl](https://ephemeral6.github.io/OpenSciLang/rounding/tables.jsonl) | 3,456 | Every original `matrix`, its `reports` mapping decimal places to half-even IDs, and an `unrounded` group ID for identical exact scores. |
| [summary.json](https://ephemeral6.github.io/OpenSciLang/rounding/summary.json) | 10 designs | Counts by class count and precision, including two unrounded baselines. |
| [croissant.json](https://ephemeral6.github.io/OpenSciLang/rounding/croissant.json) | 2 record sets | Machine-readable fields, joins and SHA-256 digests for reports and answers. |

Load the 1.37 MB input file into memory with [Hugging Face Datasets](https://huggingface.co/docs/datasets/package_reference/main_classes#datasets.Dataset.from_list). Install `datasets` in the active environment. Python handles the HTTPS request directly, avoiding optional HTTP dependencies and long cache paths.

```python
import json
from urllib.request import urlopen
from datasets import Dataset

url = "https://ephemeral6.github.io/OpenSciLang/rounding/reports.jsonl"
with urlopen(url, timeout=30) as stream:
    reports = Dataset.from_list([json.loads(line) for line in stream])
assert len(reports) == 5978
print(reports[0]["report"])
```

For local files, replace `urlopen(url, timeout=30)` with `open("reports.jsonl", "rb")`. No train/test split is defined. The same matrix contributes at four precisions. The keys are public, so avoid using these scores to measure unseen generalization.

With [MLCommons Croissant](https://docs.mlcommons.org/croissant/), read the reports and answers as separate record sets.

```python
import mlcroissant as mlc

study = mlc.Dataset("https://ephemeral6.github.io/OpenSciLang/rounding/croissant.json")
print(next(iter(study.records(record_set="reports"))))
print(next(iter(study.records(record_set="answers"))))
```

## Why the ambiguity survives

Actual classes are rows and predictions are columns. For a class with support n, predicted count m and d correct, recall is d/n, precision is d/m (zero for m = 0) and F1 is 2d/(n+m). Report accuracy and macro and support-weighted averages use exact scores. The two matrices below share all row sums, column sums and diagonal entries.

```text
     A B C            A B C
 A   3 0 1        A   3 1 0
 B   1 3 0        B   0 3 1
 C   0 1 3        C   1 0 3
```

All scores are 3/4. Each class sends one error to another and receives one. With three labels there are only two directions for this cycle. This pair accounts for both ambiguous tables among the 56 with exactly three mistakes. When d is zero the scores can also conceal m. **Even restricting to the 1,000 tables with a positive diagonal in every row leaves 405 with a matching exact report.**

## Reproduce with the standard library

From the repository root run `python tools/report_corpus.py --check`. The [generator](../tools/report_corpus.py) enumerates integer row compositions, using eight examples in each of two classes or four in each of three classes. It evaluates scores as fractions and constructs the keys independently of both inverse solvers. To count exact matches directly from the data, run this in the directory containing the downloads.

```python
from collections import Counter
import json

with open("tables.jsonl", encoding="utf-8") as f:
    rows = [t for t in map(json.loads, f) if len(t["matrix"]) == 3]
groups = Counter(t["unrounded"] for t in rows)
print(len(rows), len(groups))                              # 3375 1961
print(sum(n > 1 for n in groups.values()))                # 643
print(sum(n for n in groups.values() if n > 1))           # 2057
positive = [t for t in rows if all(t["matrix"][i][i] for i in range(3))]
print(len(positive), sum(groups[t["unrounded"]] > 1 for t in positive))  # 1000 405
```

`half_even` rounds exact rational scores to 0, 1, 2 or 4 decimal places, with exact midpoints going to the even integer in the last place. Each distinct display at each precision gets one row. `both_ties` tests the same displays but accepts either rounding midpoint independently at each score. These candidate sets can overlap. For instance, a tie at 0.25 can fit 0.2 or 0.3 at one decimal. OpenSciLang's inverse solvers use this second convention. A floating-point formatter may differ from either exact model.

`ambiguous_tables` counts generating matrices whose half-even display admits multiple candidates under the selected rule. `ambiguous_reports` counts those displays once each. The `fixed_error_ambiguous_*` subsets have multiple compatible matrices with one common number of mistakes.

## 中文

[下载固定版本](https://github.com/Ephemeral6/OpenSciLang/releases/download/rounding-1.0.0/OpenSciLang-Rounding-1.0.0.zip)。安装 `datasets` 后，可以用上方示例直接读入内存。若本地已有文件，改用 `with open("reports.jsonl", "rb") as stream:`。这样可以避开额外的 HTTP 依赖和 Windows 上的长缓存路径。

每类 4 个样本的三分类实验穷举了 3,375 张有序矩阵。即使保留精确分数，2,057 张仍与其他矩阵得到相同报告。按不同报告计数，1,961 份中有 643 份对应多张矩阵。每张矩阵权重相同，包含准确率很低的情况，不能用这个比例推算真实模型的歧义率。

从 `reports.jsonl` 取原始文本，按 `id` 关联 `answers.jsonl`。每份答案都提供相容矩阵数量和错误总数上下界。`half_even` 用精确分数计算，遇中点取偶。`both_ties` 是网页和 Python 求解器采用的规则，对每项分数独立接受两个舍入中点。实际浮点软件可能有差异。用 `tables.jsonl` 可以追溯具体矩阵。精确分数组编号只用于分组，不是报告文件里的行号。

## Citation

OpenSciLang contributors (2026). [Rounded classification reports and compatible confusion matrices](https://ephemeral6.github.io/OpenSciLang/rounding.html). Version 1.0.0. Synthetic data and code under [Apache-2.0](../LICENSE). Cite the Git commit used for an exact snapshot.
