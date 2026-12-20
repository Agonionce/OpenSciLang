# Which class gets the mistakes?

[Try the three-class experiment](https://ephemeral6.github.io/OpenSciLang/three-classes.html?lang=en) · [中文](#中文) · [Binary reports](classification-report.md)

Of 100 examples of A, a model gets 90 right. **How many of the other ten does it call B?** Even a report with *exact* precision, recall, F1 and accuracy can leave every answer from 0 to 10 open.

## Two models with identical reports

Each row below is a true class and each column a predicted class, in A, B, C order. Compare these synthetic models on the same 300 labels.

```text
          Model 1              Model 2
          A   B   C            A   B   C
      A  90  10   0        A  90   0  10
      B   0  90  10        B  10  90   0
      C  10   0  90        C   0  10  90
```

The mistakes go around the cycle in opposite directions. Each row and column sums to 100. All three diagonal entries are 90. Every class therefore has precision, recall and F1 equal to 9/10. Accuracy and both averages are also 9/10.

Run this with [OpenSciLang for Python](python.md#install-and-try) and scikit-learn. Paste the printed [classification report](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.classification_report.html) into the experiment. Keep the trailing zeros.

```python
from sklearn.metrics import classification_report, confusion_matrix

labels = list("ABC")
truth = [label for label in labels for _ in range(100)]

def report(x):
    rows = [[90, x, 10-x], [10-x, 90, x], [x, 10-x, 90]]
    pred = [label for row in rows for label, count in zip(labels, row)
            for _ in range(count)]
    assert confusion_matrix(truth, pred, labels=labels).tolist() == rows
    return classification_report(truth, pred, labels=labels, digits=4, zero_division=0)

reports = [report(x) for x in range(11)]
assert len(set(reports)) == 1
print(reports[0])

# With OpenSciLang 0.4.0 or newer
from openscilang import reconstruct_three
result = reconstruct_three(reports[0])
assert result.count == 11
assert result.witness(0, 1, "max")[0] == (90, 10, 0)
```

**Why exactly 11?** Recall printed as 0.9000 forces 90 correct out of 100. With 90 correct, the nearest other precision values are 90/101 and 90/99. Both fall outside [0.89995, 0.90005], so each predicted total must be 100. Once A sends `x` mistakes to B, the row and column totals force every other cell as in the code. All integers from 0 through 10 work. Even infinitely many decimal places would leave these same 11 tables. A single additional count, A → B, would identify the whole table here.

## Counting all compatible tables

Use one unweighted test, one label per example and all three classes. The last four columns are precision, recall, F1 and actual support. Each support is a positive integer at most 10⁹. Scores have up to nine decimal places. Optional `accuracy`, `macro avg` and `weighted avg` rows must use the total support.

For each class let `n` be its actual count, `m` its predicted count and `d` its correct count. Test every feasible combination of these integer totals with `0 ≤ d ≤ min(n,m)` and `Σm = Σn`.

- Recall is `d/n`, precision is `d/m` (zero if `m = 0`), and F1 is `2d/(n+m)`. Accuracy is `Σd/Σn`. Compute macro and support-weighted means from the exact ratios before testing the displayed summaries.
- For a decimal `k/s` with `s = 10^places`, a ratio `u/v` with positive denominator fits exactly when `(2k−1)v ≤ 2su ≤ (2k+1)v`. Integer comparisons include both midpoints independently. A particular floating-point formatter may resolve ties differently.

Fix a surviving set of totals. Write `r = n−d` for outgoing errors and `c = m−d` for incoming errors, indexed by class. Set `x` to the A → B count. Filling the other cells from their row and column sums gives

```text
             predicted A          predicted B      predicted C
actual A     dA                   x                rA−x
actual B     rA+rB−cC−x           dB               cC−rA+x
actual C     rC−cB+x              cB−x             dC

L = max(0, rA−cC, cB−rC)
U = min(rA, rA+rB−cC, cB)
```

The sum for column A follows from `Σr = Σc`. Nonnegativity of the six error cells is exactly `L ≤ x ≤ U`. Add `max(0, U−L+1)` to the count. Each table determines its own totals and its own `x`, so there is no double counting.

Every cell is affine in `x`. Compare both endpoints of every nonempty interval to obtain each cell’s attainable minimum and maximum. **Different cells can reach their extremes in different tables.** For example, A → B and A → C cannot both be 10 in the example above.

A zero count rules out the report under these assumptions. Check weights, missing classes, averages across folds and zero-division rules. The [solver](../web/reports/three-core.js) budgets 100,000 candidate coordinate choices across the diagonal and predicted-total searches. One interval can cover millions of tables. Exceeding the budget returns **unresolved** and discards all partial counts and bounds. Run the [independent tests](../tests/three.test.js) with `node --test tests/three.test.js`.

## Proof challenge · Three billion examples

Give each class 10⁹ examples. Every score is 0.9 printed with the same number of decimal places, including accuracy and both averages. How many decimal places are necessary and sufficient to determine every correct count and predicted total? How many tables remain? Prove both answers without enumerating tables.

<details>
<summary>Solution and a counterexample with one fewer decimal place</summary>

Let `N = 10⁹`. At nine places the half-unit is `1/(2N)`. Recall forces `d = 9N/10`, since changing the numerator by one changes recall by `1/N`. For positive `m ≠ N`, precision differs from 0.9 by at least `0.9/(N+1) > 1/(2N)`, with equality in the first bound at `m = N+1`. Zero predictions are impossible. Thus `m = N` for every class. The interval is `[0, N/10]`, giving **100,000,001 tables**.

At eight places, start with all of A’s mistakes going to B. Redirect just one to C. The correct counts and recalls stay fixed. The changed predicted totals are `N−1` and `N+1`. Precision changes by at most `0.9/(N−1)` and F1 by at most `0.9/(2N−1)`. Both are below the half-unit `5/N`. The averages remain inside the same band and accuracy is unchanged. This works at every coarser precision too, so **nine places are necessary**.

</details>

## 中文

[打开三分类实验](https://ephemeral6.github.io/OpenSciLang/zh/three-classes.html) · [二分类报告](classification-report.md#中文)

A 类的 100 个样本中有 90 个判对。**剩下 10 个里，多少被判成 B？** 即使知道精确率、召回率、F1 和准确率的精确值，答案仍可能是从 0 到 10 的任意整数。

[安装 Python 包](python.md#中文)后运行 `python -m openscilang reconstruct --classes 3 --demo --cell 0 1 --lang zh`，或把原始报告文本传给 `reconstruct_three(text)`。

### 为什么恰好有 11 张表？

上面两张合成表中，行是真实类别，列是预测类别，顺序均为 A、B、C。第一套模型把 A 错判成 B、B 错判成 C、C 错判成 A。第二套模型的错误方向完全相反。每行和每列之和均为 100，对角线均为 90。所有类别的三项分数、准确率、宏平均和加权平均都恰好是 9/10。

运行上方 Python 代码，将打印出的报告粘贴到实验中，保留末尾的零。召回率 0.9000 对应的正确数只能是 90。精确率允许区间为 [0.89995, 0.90005]，相邻的 90/101 和 90/99 均在区间外，因此每列总数只能是 100。给定 A → B 的错误数 `x` 后，行列和就确定了其余各格。代码中的 11 张表都符合要求。再多小数位也无法区分它们，补报一个 A → B 计数却可以。

### 一般三分类报告的复核方法

假设同一次等权测试，每个样本只有一个标签，报告覆盖全部三个类别。每类最后四列依次是精确率、召回率、F1 和真实样本数。每类样本数为 1 至 10 亿的整数，分数最多九位小数。可附准确率、宏平均和加权平均，各汇总行的样本数须为总数。

设某类的真实数、预测数、正确数分别为 `n、m、d`。检查满足 `0 ≤ d ≤ min(n,m)` 和 `Σm = Σn` 的可行整数组合。召回率为 `d/n`，精确率为 `d/m`（无预测时取零），F1 为 `2d/(n+m)`，准确率为 `Σd/Σn`。对各类的精确分数分别取算术平均、按真实样本数加权平均，再核对报告。

若显示了 `p` 位小数，取 `s = 10^p`，把显示值写成 `k/s`。精确比值 `u/v`（分母为正）需满足 `(2k−1)v ≤ 2su ≤ (2k+1)v`。每项独立允许两个舍入中点。具体浮点格式化程序可能采用不同的中点规则。

固定一组可行总数。记每类被错判为其他类的数量为 `r = n−d`，其他类被错判为该类的数量为 `c = m−d`。令 `x` 为 A → B 的错误数。根据各行总数及 B、C 两列的总数依次填出上方通式，A 列总数由 `Σr = Σc` 保证。六个非对角格均非负，恰好等价于

```text
max(0, rA−cC, cB−rC) ≤ x ≤ min(rA, rA+rB−cC, cB)
```

每张表唯一确定各项总数和 `x`。因此累加各区间内的整数个数就能精确计数。每格都是 `x` 的一次函数或常数，检查所有非空区间的两端即可得到每格的最小值和最大值。**各格极值可能来自不同的表。** 例如本例中，A → B 和 A → C 无法同时达到 10。

无解时，请复查样本权重、遗漏类别、跨折平均和零分母规则。[求解器](../web/reports/three-core.js)在搜索各类正确数和预测数时，合计最多尝试 10 万次单个坐标的取值。一个区间就能覆盖数百万张表。超过预算时返回**暂未判定**，丢弃全部局部计数和界限。在仓库根目录运行 `node --test tests/three.test.js` 可独立核验。

### 证明题 · 30 亿个样本

每类 10 亿个样本，所有分数均为 0.9，显示相同的小数位数，含准确率和两种平均。最少保留几位小数才能确定每一类的正确数和预测数？此时还有多少张表？请给出无需穷举的证明。

<details>
<summary>查看证明和少一位小数时的反例</summary>

令 `N = 10⁹`。保留九位小数的半个末位单位为 `1/(2N)`。召回率的分子每变动 1，分数就改变 `1/N`，故正确数只能为 `9N/10`。预测数 `m` 必为正。若 `m ≠ N`，精确率与 0.9 的差至少为 `0.9/(N+1) > 1/(2N)`，最接近的情况出现在 `m = N+1`。因此每列恰有 N 个样本。代入上式得 `0 ≤ x ≤ N/10`，共有 **100,000,001 张表**。

保留八位时，从 A 的错误全部指向 B 的解出发，只把其中一次错判改为 C。正确数、召回率和准确率均不变，两列预测数变为 `N−1` 和 `N+1`。精确率最多变化 `0.9/(N−1)`，F1 最多变化 `0.9/(2N−1)`，都小于八位小数允许的半个末位单位 `5/N`，各项平均仍在区间内。保留更少位数时反例也成立，故最少需要**九位小数**。

</details>
