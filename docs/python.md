# OpenSciLang for Python

[Try the browser calculator](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [Run the notebook](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/reconstruct.ipynb) · [Source](https://github.com/Ephemeral6/OpenSciLang) · [中文](#中文)

**Every score reads 1.00. Could the classifier still have made 98 mistakes?** Reconstruct the exact number of compatible binary confusion matrices from a printed classification report, including the best and worst error counts. For three classes [check which class gets the errors](#three-classes). Use Python 3.11 or later. The package has no runtime dependencies and makes no network requests.

## Install and try

In a Python 3.11+ virtual environment, install from the [project index](https://ephemeral6.github.io/OpenSciLang/simple/openscilang/) and reproduce the synthetic example. The index serves the original [GitHub Release](https://github.com/Ephemeral6/OpenSciLang/releases/tag/v0.5.0) wheels and their SHA-256 hashes. The `-i` flag applies to this command only. In a notebook use `%pip` instead of `python -m pip`.

```sh
python -m pip install -i https://ephemeral6.github.io/OpenSciLang/simple openscilang==0.5.0
python -m openscilang reconstruct --demo
```

Expect 2,500 compatible matrices and 0 to 98 errors. To pin the exact wheel for a replication, save the [versioned requirements file](https://ephemeral6.github.io/OpenSciLang/simple/openscilang/0.5.0.txt) alongside your experiment, verify the hash against [SHA256SUMS.txt](https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.5.0/SHA256SUMS.txt) and run `python -m pip install --no-index --require-hashes -r 0.5.0.txt`. From a source checkout use `python -m pip install .`.

## Reconstruct a report

```python
from openscilang import reconstruct

text = """              precision  recall  f1-score  support
           A       1.00    1.00      1.00     9999
           B       1.00    1.00      1.00     9999
    accuracy                         1.00    19998
   macro avg       1.00    1.00      1.00    19998
weighted avg       1.00    1.00      1.00    19998"""

result = reconstruct(text)
print(result.count, result.min_errors, result.max_errors)  # 2500 0 98
print(result.worst)  # ((9950, 49), (49, 9950))
```

The example is synthetic. At two decimal places each recall can be as low as 0.995. Each class can have at most 49 errors. With 49 in both classes every displayed score still rounds to 1.00. Correcting any error cannot lower any score. Hence all 50 × 50 choices fit.

## Precision and recall without a full report

[Run the handwritten digits notebook](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/digits.ipynb) · [Try the same inputs in a browser](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/python/899/0.94/0.92/-/-)

In our nearest-neighbor test on 899 handwritten digits, the positive class is 8. Precision prints as 0.94 and recall as 0.92. Can the classifier have made exactly 13 mistakes?

```python
from openscilang import from_precision_recall

r = from_precision_recall(899, "0.94", "0.92", mode="python")
print(r.count, r.distinct)  # 21259 tables, 117 distinct correct counts
print(r.is_possible(886), r.is_possible(887))  # False True
print(r.witness(887))  # one possible set of counts
s = from_precision_recall(899, "0.94", "0.92", actual=88, mode="python")
assert s.count == 1 and s.best == (81, 5, 7, 806)  # TP, FP, FN, TN
```

Use strings to preserve trailing zeros. The default `mode="rounded"` admits both midpoint ties. It gives 21,357 tables here. The other 98 have recall 37/40, which prints as 0.93 with Python float formatting. Use `mode="exact"` only for exact ratios. A percent sign requests percent units at the printed precision. In Python mode, that uses the `%` format, which can differ at ties from formatting the original fraction with `f`.

Input must describe one unweighted binary test at one threshold with both true classes present. Precision is zero when nothing is predicted positive. Use `actual` for TP + FN, `accuracy` for the optional printed overall score. Supply 2 to 1,000,000 cases and up to six decimal places. `witness(k)` raises `ValueError` if no table has exactly k correct predictions. The replay URL includes the numerical inputs and mode. It omits the requested witness.

```sh
openscilang accuracy --n 899 --precision 0.94 --recall 0.92 --python-format --correct 887 --json
openscilang accuracy --demo --correct 69 --check
```

The second command exits 1 because 69 correct is impossible for the built-in 100-case example. With `--check`, incompatible inputs or an unattainable probe exit 1. Malformed input exits 2. The `count` field always describes the whole set before the probe. Large counts are exact Python integers. Use a lossless JSON reader for counts beyond 2^53.

## Use a real report

If you already use scikit-learn, pass the **text** returned by [classification_report](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.classification_report.html). A dictionary of floats loses the displayed precision. Preserve the published zeros. Ask for more printed digits only if you have the underlying predictions.

```python
from sklearn.metrics import classification_report
from openscilang import reconstruct

y_true = [0]*20 + [1]*20
y_pred = [0]*18 + [1]*2 + [0]*3 + [1]*17
report = classification_report(y_true, y_pred, digits=2, zero_division=0)
result = reconstruct(report)
assert result.status == "compatible"
assert result.count == 1 and result.worst == ((18, 2), (3, 17))
```

| Field | Meaning |
| --- | --- |
| `status` | `compatible`, `incompatible` or `unresolved` |
| `count` | An exact Python integer, zero for a contradiction, `None` for unresolved |
| `supports` | Actual class sizes A, B in input order |
| `min_errors`, `max_errors` | Attainable endpoints, or `None` without a witness |
| `best`, `worst` | Example matrices attaining the endpoints. Rows are actual and columns predicted in A, B order. Equal totals can have different matrices. |
| `reason` | A constraint excluding the rectangle, `joint` for a combined contradiction, `budget` for the search limit, otherwise `None` |

Use `result.as_dict()` for a JSON-compatible record. It excludes class names. Calling `result.replay_url()` or `result.replay_url("zh")` builds a string locally. Replay URLs contain scores, supports and their precision. Anyone with the link can read those numbers. Keep sensitive reports private. A modified link is a different input.

## Three classes

The [three-class experiment](https://ephemeral6.github.io/OpenSciLang/three-classes.html?lang=en) has 11 tables with 30 errors apiece. Which other class got the mistakes?

```python
from openscilang import reconstruct_three

report = """A 0.9000 0.9000 0.9000 100
B 0.9000 0.9000 0.9000 100
C 0.9000 0.9000 0.9000 100"""
r = reconstruct_three(report)
assert (r.count, r.min_errors, r.max_errors) == (11, 30, 30)
print(r.min[0][1], r.max[0][1])  # 0 10
print(r.witness(0, 1, "max"))  # ((90, 10, 0), (0, 90, 10), (10, 0, 90))
```

Use zero-based indices in report order. Rows are actual classes and columns are predicted classes. Each entry of `min` or `max` is attainable separately. Use `witness` to get a whole matrix for one cell, or `best` and `worst` for total errors. For incompatible or unresolved reports both grids are `None` and `witness` raises `ValueError`.

```sh
openscilang reconstruct --classes 3 --demo --cell 0 1
openscilang reconstruct report.txt --classes 3 --cell 0 1 --check --json
```

The CLI defaults to two classes. With `--classes 3`, JSON uses `openscilang.three.v1`. For a compatible report `--cell` adds `cell.min_witness` and `cell.max_witness`. Both modes use the same exit codes. The [three-class algorithm](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/three-classes.md) budgets 100,000 coordinate choices across diagonal and column totals. A single interval can cover 100,000,001 matrices. If the budget runs out, the solver returns `unresolved` and discards all partial counts and bounds.

## Command line and CI

For binary reports [use the GitHub Action](https://github.com/Ephemeral6/OpenSciLang/tree/main/actions/classification-report) to require a reproducible error count or a unique confusion matrix before publication. It reads the report directly, without a Python installation.

```sh
openscilang reconstruct --demo
openscilang reconstruct report.txt --json --check
openscilang reconstruct - --lang zh < report.txt
```

Read a UTF-8 file or stdin, at most 16 KiB. Add `--link` only for public data. In Python, preserve integer precision when reading the JSON. Very large counts can exceed the exact integer range of JavaScript numbers.

| Exit | What happened |
| --- | --- |
| 0 | Completed. Without `--check`, read the status even on success. |
| 1 | `--check` found no compatible table. The command still emits its result. |
| 2 | Invalid input, command or file. The Python API raises `ValueError` for malformed text or `TypeError` for non-text input. |
| 3 | Unresolved. Do not count this as a contradiction. |

Use the same commands with `python -m openscilang` or the [standalone archive](https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.5.0/openscilang.pyz). With [uvx](https://docs.astral.sh/uv/guides/tools/), run a single command without installing in your project.

```sh
uvx --default-index https://ephemeral6.github.io/OpenSciLang/simple openscilang@0.5.0 reconstruct --demo
```

For a known table and two reported metrics use `openscilang audit --demo`. For a paper without a suggested answer use `openscilang source`. The [offline guide](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/lab.md) covers the agent skill and the three warm-ups.

## Scope of full-report reconstruction

Assume a single unweighted test, all two or three classes present and undefined precision set to zero. The solver checks the supplied per-class scores and optional accuracy, macro and support-weighted averages. It accepts either nearest midpoint independently for each score. Some compatible tables may rely on different tie choices. A witness cannot establish the original counts, and an inconsistency cannot establish its cause. Check folds, weights, missing classes, intermediate rounding and transcription before drawing conclusions.

Class sizes are limited to one billion each and scores to nine decimal places. In the binary solver, if the corners cannot settle a case and the sum of the two error-range widths exceeds 100,000, the result is unresolved. See the [proof, format and independent checks](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/classification-report.md).

## 中文

在 Python 3.11 及以上版本的虚拟环境里，从[项目官网](https://ephemeral6.github.io/OpenSciLang/simple/openscilang/)安装并复算合成示例。安装命令只在本次使用该索引。预期得到 2,500 张相容矩阵，错误总数最少 0 个，最多 98 个。

```sh
python -m pip install -i https://ephemeral6.github.io/OpenSciLang/simple openscilang==0.5.0
python -m openscilang reconstruct --demo
```

复现实验时，可保存[固定版本和校验值的依赖文件](https://ephemeral6.github.io/OpenSciLang/simple/openscilang/0.5.0.txt)，对照[发布清单](https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.5.0/SHA256SUMS.txt)核对 SHA-256 后，运行 `python -m pip install --no-index --require-hashes -r 0.5.0.txt`。

只有正类精确率、召回率和测试集大小时，使用 `from_precision_recall(899, "0.94", "0.92", mode="python")`。保留显示的小数位。手写数字示例有 21,259 张相容矩阵、117 种正确数。默认模式允许两端中点，另有 98 张表相容。用 `actual=88` 补充正类总数后只剩一张。用 `is_possible(886)` 检查某个正确数，用 `witness(887)` 构造可达示例。仅适用于同一阈值下的一次无权重二分类，要求两类均有真实样本。最多 100 万例，分数最多六位小数。没有预测为正时精确率按零处理。[在浏览器中复算](https://ephemeral6.github.io/OpenSciLang/zh/precision-recall.html#pr1/python/899/0.94/0.92/-/-)

[GitHub Action](https://github.com/Ephemeral6/OpenSciLang/tree/main/actions/classification-report#中文) 可直接在发布前检查报告精度，要求错误总数或整张混淆矩阵能被唯一确定。

包发布在 GitHub Releases，运行时不依赖第三方库。已有 scikit-learn 的用户可把 `classification_report(..., digits=2, zero_division=0)` 返回的文本直接交给 `reconstruct`。请保留原文小数位，避免使用浮点数字典。

```sh
python -m openscilang reconstruct --demo --lang zh
python -m openscilang reconstruct report.txt --check --lang zh
python -m openscilang reconstruct --classes 3 --demo --cell 0 1 --lang zh
```

`count` 是相容矩阵数量，`min_errors` 和 `max_errors` 是错误总数的两个可达极值。矩阵中行是真实类别，列是预测类别，A、B 按输入顺序排列。示例中每类有 9,999 个样本。两位小数全部显示 1.00 时有 2,500 张相容矩阵，最多错 98 次。如果原文实际显示的是三位小数 1.000，则只剩 25 张，最多错 8 次。

三分类请使用 `reconstruct_three(text)`。三分类示例有 11 张相容矩阵，错误总数都是 30，但第一类错判成第二类的次数从 0 到 10 都有可能。用 `r.witness(0, 1, "max")` 可取到一张实现上界的矩阵。下标从 0 开始。`r.min` 和 `r.max` 描述各格单独的范围，多个极值未必能同时达到。确定相容后再访问这些值。对角线与列和搜索合计最多尝试十万次坐标选择，超限时不返回部分答案。[三分类推导与控制实验](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/three-classes.md#中文)

只适用于单次无权重二分类或三分类测试，无预测时该类精确率按零处理。各项分数独立允许最近舍入的两个中点。无解只说明在这些假设下数据不相容。加 `--check` 后退出码 1 代表无解，2 为输入错误，3 为超出计算上限、暂未判定。默认不生成分享链接。显式使用 `--link` 或 `result.replay_url("zh")` 会把分数和样本数写入链接，请勿公开敏感数据。

[在浏览器里复核](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [推导与限制](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/classification-report.md#中文)
