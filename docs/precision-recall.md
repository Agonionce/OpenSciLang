# Can precision and recall determine accuracy?

[Interactive calculator](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en) · [Give an agent the problem alone](../prompts/precision-recall-en.txt) · [中文](#中文) · [Source](../web/reports/precision-core.js)

With 100 test cases, precision and recall each printed as 0.80 allow **37 different confusion matrices**. They produce **18 distinct accuracies**. Two of the possible answers are 66% and 98%. What happens in between?

| Extra information in the same synthetic example | Compatible tables | Possible accuracy |
| --- | ---: | --- |
| [No extra information](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/rounded/100/0.80/0.80/-/-) | 37 | 66%, 67%, then every even percentage from 68% to 98% |
| [Both ratios are exact](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/exact/100/0.80/0.80/-/-) | 16 | Every even percentage from 68% to 98% |
| [Accuracy is 80%](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/rounded/100/0.80/0.80/-/80%25) | 3 | 80% |
| [There are 50 actual positives](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/rounded/100/0.80/0.80/50/-) | 1 | 80% |

## Add a line to a model card

Use **Copy model card line** in any of the three calculators. Paste the line below your evaluation results in Markdown. Open the replay and verify the sample sizes, printed digits and selected classes before publishing. Links expose every numerical input. Keep sensitive results private.

| What you have | Example output on synthetic data |
| --- | --- |
| Precision, recall and test size | Rounded P=0.80, R=0.80 · 37 compatible matrices · 18 possible correct counts out of 100 (min 66, max 98) · [Replay in OpenSciLang](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/rounded/100/0.80/0.80/-/-) |
| Binary report | Rounded report · 2,500 compatible matrices · 0–98 possible errors · [Replay in OpenSciLang](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en#r1/9999,1.00,1.00,1.00/9999,1.00,1.00,1.00/19998,1.00/19998,1.00,1.00,1.00/19998,1.00,1.00,1.00) |
| Three-class report | Rounded report · 11 compatible matrices · Actual B → predicted A · 0–10 · [Replay in OpenSciLang](https://ephemeral6.github.io/OpenSciLang/three-classes.html?lang=en&cell=BA#t1/100,0.9000,0.9000,0.9000/100,0.9000,0.9000,0.9000/100,0.9000,0.9000,0.9000/-/-/-) |

Each link opens a different example. In the first, 69 correct is impossible even though it lies between 66 and 98. In the second, printing every score as 1.00 can conceal 98 mistakes. In the third, the selected cell counts actual B predicted as A. Class letters follow input order and omit the original names.

## A real test with handwritten digits

[Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/digits.ipynb) · [Read the executed notebook](../notebooks/digits.ipynb) · [Give an agent the question](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=digits#skill)

Use the first 898 images from [scikit-learn's digits dataset](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html) for training and the remaining 899 for testing. For each query choose the nearest image by squared pixel distance, resolving ties by the first training index. Treat 8 as positive. This new split of the UCI test data illustrates what a reader can recover. It is unsuitable for ranking classifiers.

| Information | Either nearest tie | Python float formatting |
| --- | ---: | ---: |
| Precision 0.94, recall 0.92 | [21,357](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/rounded/899/0.94/0.92/-/-) | [21,259](https://ephemeral6.github.io/OpenSciLang/precision-recall.html?lang=en#pr1/python/899/0.94/0.92/-/-) |
| Also accuracy 0.99 | 29 | 28 |
| Instead add 88 actual positives | 1 | 1 |

There are 12 actual mistakes. Can there be 13? Write $t,x,y$ for TP, FP, FN. For 13 errors, $x+y=13$. If $x\le5$, precision at most 0.945 requires $t\le85$, while recall at least 0.915 and $y\ge8$ require $t\ge87$. If $x\ge6$, precision at least 0.935 requires $t\ge87$, but recall at most 0.925 and $y\le7$ require $t\le86$. Thus even the inclusive rule excludes 13. The actual counts $(81,5,7,806)$ witness 12.

**Why 98 tables disappear.** Every excluded table has recall 37/40. Binary64 stores this just above 0.925, so Python prints 0.93. Try `format(37/40, ".2f")` and `format(37/40, ".0%")`. The latter scales the float by 100 before rounding and yields 92%. Select the mode that matches the reporting pipeline. Intermediate rounding, float32 and averages need separate checks.

For score scale $s$ and denominator $q$, any ratio unequal to a rounding midpoint is at least $1/(2sq)$ from it. Here $s\le10^8$ and $q\le10^6$, leaving a gap of at least $5\times10^{-15}$ in fraction units. Conversion to binary64 and optional percent scaling together perturb the ratio by less than $3\times10^{-16}$ in those units. Only the midpoint decisions can differ. The Python solver formats each endpoint directly. The browser compares its binary64 value with the exact decimal midpoint, applying ties to even on equality.

Data adapted from [Alpaydin & Kaynak (1998), Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49), UCI, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include a new split, binary labels, predictions and the illustrated mistakes.

## Assumptions and counting algorithm

Use a single, unweighted binary classification table with both true classes present. Scores must use one threshold and the same positive class. Treat precision as zero for an empty predicted positive class. An average across folds, classes or detection thresholds can violate this model. A contradiction is conditional on these assumptions.

Let $t$ be true positives, $x$ false positives and $y$ false negatives. True negatives equal $N-t-x-y$. Precision is $t/(t+x)$, recall is $t/(t+y)$ and accuracy is $1-(x+y)/N$.

A printed score $m/s$ permits the interval $[(2m-1)/(2s),(2m+1)/(2s)]$ clipped to $[0,1]$, including both ties. Thus 0.80 and 80% have $s=100$. For 80.00% the scale is 10,000. Exact mode collapses the interval to a point.

Fix $t$. Inverting each score interval by integer cross multiplication gives independent integer intervals $[a,b]$ for $x$ and $[c,d]$ for $y$. Enforce $1\le t+y\le N-1$, or fix $y$ using the actual positive count. Nonnegative true negatives and any known accuracy cut the rectangle to a band $L\le x+y\le H$. Every integer sum between the feasible extremes occurs. At a feasible sum $e$, pick $x=\max(a,e-d)$ and $y=e-x$.

Write $w=b-a+1$, $h=d-c+1$ and $T(k)=(k+1)(k+2)/2$ for $k\ge0$, zero otherwise. Counting lattice points below a diagonal after shifting the rectangle to the origin gives

$$
F(k)=T(k)-T(k-w)-T(k-h)+T(k-w-h).
$$

The first term counts all nonnegative pairs with sum at most $k$. Subtract the two overflowing strips and add back their intersection. The slice contributes $F(H-a-c)-F(L-1-a-c)$ tables. Add counts with BigInt. Mark each feasible error interval in a difference array to find the distinct attainable totals, which can have gaps across slices.

The browser takes $O(N)$ time and space and accepts $2\le N\le10^6$ with at most six fractional digits. Products for the score bounds never exceed $2\times10^{14}$, and each triangular count stays below $10^{12}$. Only the optional CSV export enumerates individual tables, capped at 10,000. The following proof for the particular pair 0.80, 0.80 avoids a loop over $N$ entirely.

## Which totals can occur for arbitrary N?

**Spoilers for the agent problem.** The two scores lie in $[159/200,161/200]$. For each error count $z\in\{x,y\}$ this requires

$$
159z/41\le t\le161z/39.
$$

Both errors must be positive. For a fixed sum $e$, the most balanced split $x=\lfloor e/2\rfloor$, $y=\lceil e/2\rceil$ minimizes the larger lower bound and maximizes the smaller upper bound. If any split works this one works. Choose $t=\lceil159y/41\rceil$, then check $t\le161x/39$ and $t+e\le N$.

- **Even errors** $e=2k$. For $k\ge1$, $t=4k$ fits the ratio constraints, so the smallest admissible $t$ works whenever $241k\le41N$.
- **Odd errors** $e=2k+1$. The ratio test is $\lceil159(k+1)/41\rceil\le\lfloor161k/39\rfloor$. The left side increases by at most four per step, the right side by at least four. At $k=15$ the test fails ($63>61$). At $k=16$ it passes ($66=66$). Thus $k\ge16$ and the size test is $241k+200\le41N$.

Each permitted $e$ gives one distinct accuracy $1-e/N$. At $N=100$, 33 errors are possible with $(t,x,y,TN)=(66,16,17,1)$, but 31 are impossible. For exact scores the split must be $x=y=k$ and $t=4k$, leaving $\lfloor N/6\rfloor$ accuracies.

```python
def distinct_accuracies(n):
    return 41*n//241 + max(0, (41*n-200)//241 - 15)

assert distinct_accuracies(100) == 18
assert distinct_accuracies(10**60 + 37) == 340248962655601659751037344398340248962655601659751037344394
```

Run `node --test tests/precision-recall.test.js` to compare the general calculator against independent small-table enumeration and the formula above.

## 中文

[打开计算器](https://ephemeral6.github.io/OpenSciLang/zh/precision-recall.html) · [只把中文题面交给 Agent](../prompts/precision-recall-zh.txt)

三个计算器都支持“复制模型卡摘要”。把这一行 Markdown 放在评估结果下方。发布前请点击复算链接，核对样本量、显示精度和所选类别。下面是三组独立的合成示例。

| 已有数据 | 模型卡摘要 |
| --- | --- |
| 精确率、召回率与样本量 | 舍入值 P=0.80，R=0.80 · 37 张相容矩阵 · 100 例中最少正确 66 例、最多 98 例，共 18 种取值 · [在 OpenSciLang 复算](https://ephemeral6.github.io/OpenSciLang/zh/precision-recall.html#pr1/rounded/100/0.80/0.80/-/-) |
| 二分类报告 | 舍入后的报告 · 2,500 张相容矩阵 · 可能的错误数 0–98 · [用 OpenSciLang 复算](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html#r1/9999,1.00,1.00,1.00/9999,1.00,1.00,1.00/19998,1.00/19998,1.00,1.00,1.00/19998,1.00,1.00,1.00) |
| 三分类报告 | 舍入后的报告 · 11 张相容矩阵 · 真实 B、预测 A 的样本数 0–10 · [用 OpenSciLang 复算](https://ephemeral6.github.io/OpenSciLang/zh/three-classes.html?cell=BA#t1/100,0.9000,0.9000,0.9000/100,0.9000,0.9000,0.9000/100,0.9000,0.9000,0.9000/-/-/-) |

同一阈值下，精确率和召回率都显示 0.80。100 个样本有 37 张相容矩阵，却只有 18 种准确率。补充准确率 80% 仍有 3 张表。补充实际正类数 50，则只剩一张。点击“复制模型卡摘要”可把复算链接放进 README，链接包含所有输入数字和小数位，请避免分享敏感数据。

在单次无权重二分类中，要求两个真实类别都出现，预测正类为空时精确率记为零。两项分数都用同一个正类。跨折平均、宏平均和目标检测 AP 不满足这里的前提。无解只排除这些假设下的整数表。

设真阳性、假阳性、假阴性分别为 $t,x,y$。固定 $t$ 后，精确率和召回率分别限制 $x,y$ 的整数范围。加上真阴性非负与已知准确率的约束，就得到一个被两条对角线截出的矩形区域。平移到原点，用上面的 $F$ 公式做两次计数相减，再累加每一层。差分数组记录哪些错误总数至少出现一次。

**加试解答。** 舍入区间为 $[159/200,161/200]$。对 $x,y$ 中任意一个错误数 $z$，都要满足 $159z/41\le t\le161z/39$。总错误数固定时，让两项错误数尽量接近，会同时放宽上下界。故只需取 $x=\lfloor e/2\rfloor$、$y=\lceil e/2\rceil$，构造 $t=\lceil159y/41\rceil$，真阴性取 $N-e-t$。

偶数错误 $2k$ 可达当且仅当 $k\ge1$ 且 $241k\le41N$。奇数错误 $2k+1$ 还要求 $\lceil159(k+1)/41\rceil\le\lfloor161k/39\rfloor$。左端每步至多增加 4，右端每步至少增加 4。在 15 处不成立，在 16 处恰好相等，因此条件为 $k\ge16$ 且 $241k+200\le41N$。两类各自计数再相加即得上面的 Python 公式。若 0.80 为精确值，必须有 $x=y=k$、$t=4k$，可达准确率有 $\lfloor N/6\rfloor$ 种。
