# OpenSciLang for Python

[Try the browser calculator](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [Run the notebook](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/reconstruct.ipynb) · [Source](https://github.com/Ephemeral6/OpenSciLang) · [中文](#中文)

**Every score reads 1.00. Could the classifier still have made 98 mistakes?** Reconstruct the exact number of compatible binary confusion matrices from a printed classification report, including the best and worst error counts. Use Python 3.11 or later. The package has no runtime dependencies and makes no network requests.

## Install and try

Install the versioned wheel from [GitHub Releases](https://github.com/Ephemeral6/OpenSciLang/releases/tag/v0.3.0) in a virtual environment. In a notebook use `%pip` instead of `python -m pip`. From a local checkout you can also run `python -m pip install .`.

```sh
python -m pip install https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.3.0/openscilang-0.3.0-py3-none-any.whl
```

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

## Command line and CI

[Use the GitHub Action](https://github.com/Ephemeral6/OpenSciLang/tree/main/actions/classification-report) to require a reproducible error count or a unique confusion matrix before publication. It reads the report directly, without a Python installation.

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

Use the same commands with `python -m openscilang` or the [standalone archive](https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.3.0/openscilang.pyz). With [uvx](https://docs.astral.sh/uv/guides/tools/), run a single command without installing in your project.

```sh
uvx --from https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.3.0/openscilang-0.3.0-py3-none-any.whl openscilang reconstruct --demo
```

For a known table and two reported metrics use `openscilang audit --demo`. For a paper without a suggested answer use `openscilang source`. The [offline guide](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/lab.md) covers the agent skill and the three warm-ups.

## Scope

Assume a single unweighted binary test, both classes present and undefined precision set to zero. The solver checks the supplied per-class scores and optional accuracy, macro and support-weighted averages. It accepts either nearest midpoint independently for each score. Some compatible tables may rely on different tie choices. A witness cannot establish the original counts, and an inconsistency cannot establish its cause. Check folds, weights, missing classes, intermediate rounding and transcription before drawing conclusions.

Class sizes are limited to one billion each and scores to nine decimal places. If the corners cannot settle a case and the sum of the two error-range widths exceeds 100,000, the result is unresolved. See the [proof, format and independent checks](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/classification-report.md).

## 中文

[GitHub Action](https://github.com/Ephemeral6/OpenSciLang/tree/main/actions/classification-report#中文) 可直接在发布前检查报告精度，要求错误总数或整张混淆矩阵能被唯一确定。

在虚拟环境中使用上方安装命令，需要 Python 3.11 或更高版本。包发布在 GitHub Releases，运行时不依赖第三方库。已有 scikit-learn 的用户可把 `classification_report(..., digits=2, zero_division=0)` 返回的文本直接交给 `reconstruct`。请保留原文小数位，避免使用浮点数字典。

```sh
python -m openscilang reconstruct --demo --lang zh
python -m openscilang reconstruct report.txt --check --lang zh
```

`count` 是相容矩阵数量，`min_errors` 和 `max_errors` 是错误总数的两个可达极值。矩阵中行是真实类别，列是预测类别，A、B 按输入顺序排列。示例中每类有 9,999 个样本。两位小数全部显示 1.00 时有 2,500 张相容矩阵，最多错 98 次。如果原文实际显示的是三位小数 1.000，则只剩 25 张，最多错 8 次。

只适用于单次无权重二分类测试，无预测时该类精确率按零处理。各项分数独立允许最近舍入的两个中点。无解只说明在这些假设下数据不相容。加 `--check` 后退出码 1 代表无解，2 为输入错误，3 为超出计算上限、暂未判定。默认不生成分享链接。显式使用 `--link` 或 `result.replay_url("zh")` 会把分数和样本数写入链接，请勿公开敏感数据。

[在浏览器里复核](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [推导与限制](https://github.com/Ephemeral6/OpenSciLang/blob/main/docs/classification-report.md#中文)
