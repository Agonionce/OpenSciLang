# How many mistakes can a rounded report hide?

[中文](#中文) · [Browser calculator](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [Python](../../docs/python.md) · [Source](index.cjs)

This GitHub Action checks the text of a binary scikit-learn classification report **before you publish it**. It counts all compatible confusion matrices and reports the smallest and largest possible error totals. It can fail a check when rounding leaves too much uncertainty.

### Try the same predictions at different precision

In this synthetic example both classes have 9,999 examples. All predictions are correct. How much can a reader infer from just the printed scores?

| Decimal places | Possible matrices | Possible total errors, min to max | Error span |
| --- | ---: | ---: | ---: |
| [2](examples/digits-2.txt) | 2,500 | 0–98 | 98 |
| 3 | 25 | 0–8 | 8 |
| [4](examples/digits-4.txt) | 1 | 0–0 | 0 |

A span of zero fixes the total. It says nothing about whether that total is good. In [another report](examples/same-total.txt), the only two feasible matrices are `[[121,2],[7,121]]` and `[[120,3],[6,122]]`. Both make nine mistakes. Only `require-unique` distinguishes this case from a single matrix.

## Add a check to your repository

**[Preview the three rules and download a workflow](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#ci)**. Try a synthetic report or paste your own into the calculator. The YAML contains only fixed configuration. Your report stays in the browser.

Save this [workflow](examples/check-report.yml) as `.github/workflows/check-report.yml` and commit `evaluation/report.txt` alongside it. If your CI already produces the report, use just the second step after generation in the same job.

```yaml
name: Check classification report
on:
  pull_request:
  merge_group:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  check:
    name: OpenSciLang report precision
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: Ephemeral6/OpenSciLang/actions/classification-report@f3b43812122bd5b481d383762fc40144b683d128
        id: audit
        with:
          report: evaluation/report.txt
          max-error-span: '0'
```

Try [digits-2.txt](examples/digits-2.txt) to see the check fail, then replace it with [digits-4.txt](examples/digits-4.txt). The example requires a fixed error total. Omit `max-error-span` to report ambiguity without failing on it. Keep `include-replay` off for private data.

The example runs on every pull request, on [merge queue checks](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#merge_group) and manually from the default branch. It checks the report even on a docs-only change. A missing report fails. Before requiring **OpenSciLang report precision**, check a passing report on the base branch and verify a pull request. A workflow-level [path filter](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onpushpull_requestpull_request_targetpathspaths-ignore) can leave a required check pending on unrelated changes.

To generate a fresh report with scikit-learn, pass your actual labels and predictions. Use the original data when increasing precision. Appending zeros to an existing display changes the claim.

```python
from pathlib import Path
from sklearn.metrics import classification_report

def save_report(y_true, y_pred, digits=4):
    report = classification_report(y_true, y_pred, digits=digits, zero_division=0)
    target = Path("evaluation/report.txt")
    target.parent.mkdir(exist_ok=True)
    target.write_text(report, encoding="utf-8")

# Synthetic data for the table above
labels = [0] * 9999 + [1] * 9999
save_report(labels, labels)
```

### Inputs and results

| Input | Default | Behavior |
| --- | --- | --- |
| `report` | Required | A regular UTF-8 text file up to 16 KiB inside the workspace. Use a relative path without symlinks or parent steps. |
| `max-error-span` | No limit | Fail when maximum errors minus minimum errors exceeds this nonnegative integer (up to 2 billion). |
| `require-unique` | `false` | Fail unless exactly one integer table fits. |
| `include-replay` | `false` | Make the numeric report shareable from the job summary and the `replay-url` output. |

The action writes a job summary and string outputs. For the workflow above use `steps.audit.outputs.status`, `policy`, `count`, `min-errors`, `max-errors`, `error-span` and `replay-url`. Counts can exceed JavaScript's safe integer range. Missing values are empty strings.

| Status | Policy | Step outcome |
| --- | --- | --- |
| `compatible` | `passed` or `failed` | Success only when the configured limits hold. |
| `incompatible` | `not-evaluated` | Failure. No integer table fits. Check transcription and assumptions. |
| `unresolved` | `not-evaluated` | Failure. The search limit was reached. Compatibility remains unknown. |
| `invalid` | `not-evaluated` | Failure. Check file, format and options. |

### Scope and privacy

Assumes one unweighted binary test with both classes present and undefined precision set to zero. Printed scores are nearest-rounded intervals with either tie allowed independently. Cross-validation averages, weighted samples, truncation and multilabel reports need separate treatment. The action checks the text only. See the [method and limits](../../docs/classification-report.md).

The action uses the GitHub runner's Node.js 24 runtime and the same [solver](../../web/reports/report-core.js) as the browser. It needs no npm or Python installation, makes no network requests itself, and never posts comments. The runner still fetches the action and checkout. The summary includes aggregate results. Names and raw report text are excluded. Replay URLs disclose the scores, supports and precision to anyone with the link. Use only public data for replay. Keep private inputs out of public checkouts and logs.

## 中文

在发布 scikit-learn 二分类报告前，检查读者仅凭显示出来的分数，能把错误总数确定到什么范围。[浏览器试算](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [可复制工作流](examples/check-report.yml)

1. [在浏览器试跑三种规则](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html#ci)。将工作流保存为 `.github/workflows/check-report.yml`，与 `evaluation/report.txt` 一起提交。如果已有生成报告的作业，直接在同一作业中加入上面的第二步即可。
2. 先用[两位小数样例](examples/digits-2.txt)。尽管所有分数都是 1.00，错误总数可以从 0 到 98，无法通过示例设置的 `max-error-span: '0'`。换成[四位小数样例](examples/digits-4.txt)就能通过。实际使用时请用原始预测重新生成报告，不要直接补零。
3. 删除 `max-error-span` 可只观察歧义。若要求整张混淆矩阵唯一，设置 `require-unique: 'true'`。[这个样例](examples/same-total.txt)有两张可行矩阵，都错 9 个，因此错误总数确定，矩阵仍有歧义。

检查假定同一批样本、两类均存在、样本等权，未定义精确率按零处理，每项最近舍入独立包含两个中点。输入限工作区内 16 KiB 以内的 UTF-8 普通文件。无解、输入错误或超过求解预算都会使步骤失败。请查看 `status` 区分三者，不能把超预算当作发现矛盾。相容性和精度要求分别记录在 `status`、`policy`。

示例会检查每个拉取请求和合并队列中的候选提交，也能在默认分支手动运行。即使只改文档也会检查报告，缺少报告会失败。将 **OpenSciLang report precision** 设为必需检查前，请先确认目标分支的报告能通过，再试一个拉取请求。工作流级别的路径过滤可能让无关改动一直等待必需检查。

默认只展示汇总结果，不展示类别名称和原文。开启 `include-replay` 会把分数、支持数及显示精度放入复算链接，只适用于公开数据。
