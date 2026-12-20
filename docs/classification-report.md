# Reconstruct a binary confusion matrix from a rounded report

[Try it in your browser](https://ephemeral6.github.io/OpenSciLang/classification-report.html?lang=en) · [中文工具](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [中文说明](#中文)

Paste the text returned by [scikit-learn's classification_report](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.classification_report.html) with two observed classes. The solver also accepts a small hand-transcribed table. The last four columns on each class row must be precision, recall, F1 and support, separated by whitespace. Preserve the decimal places. Class labels may contain spaces. These are synthetic examples.

```text
              precision    recall  f1-score   support
  sky background   0.86      0.90      0.88        20
  candidate star   0.89      0.85      0.87        20
        accuracy                       0.88        40
       macro avg   0.88      0.88      0.87        40
    weighted avg   0.88      0.88      0.87        40
```

This leaves just one matrix, `[[18,2],[3,17]]`. Rows are actual, columns predicted. Class A is the first row and B is the second. Change the reported accuracy to 0.99 and no table fits. The two recalls already force exactly five mistakes.

In Python, run `from openscilang import reconstruct` and pass the printed text to `reconstruct(report)`. [Install the wheel](python.md) · [Compare the same predictions at two, three and four decimals](../notebooks/reconstruct.ipynb)

## Meaning of the result

- Use a single unweighted test set with one label per example. Both classes must have at least one actual example. A class with no predictions gets precision zero. Check the original [zero-division policy and averaging definitions](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_recall_fscore_support.html). Macro averages give equal weight to the two classes. Weighted averages use their actual supports. Averages are formed from exact scores before rounding.
- Each value is treated as an independent decimal rounding interval. For example, 0.80 admits [0.795, 0.805]. Both midpoints are included for every score. Agreement may require different tie choices. This is a conservative test of decimal compatibility. It does not emulate a particular binary floating-point formatter or truncation.
- The count is the number of distinct integer tables. Best and worst refer to **total errors**, and can tie even if the tables differ. The checker does not claim that every intermediate integer is attainable. It cannot authenticate a report or recover individual samples.
- If no table fits, check copied digits, missing classes, test sets, thresholds, sample weights, cross-validation, averaging and the definition of an undefined metric before drawing conclusions. For multiple folds and broader score families see the separate [mlscorecheck project](https://github.com/FalseNegativeLab/mlscorecheck).
- The parser accepts a header, two distinct class rows and optional `accuracy`, `macro avg` and `weighted avg` rows. Summary supports must equal the total. Reserved summary names cannot serve as class labels. Nonnegative decimal scores may have up to nine places. Each class may have up to one billion examples. Integer-valued supports such as 20.0 are allowed. The text box holds at most 16,384 characters. Use the plain report with sufficient precision, without row wrapping or thousands separators.
- The computation runs locally. Copying a challenge produces a numeric report with anonymous class labels and no answer. Markdown and replay links include the scores and supports. The fragment is readable and editable. It is neither secret nor a signed record. Share only public figures, and save the actual evidence separately.

## Why the count is exact

Let a and b be the actual class sizes. The unknowns x and y are the respective errors.

```text
             predicted A    predicted B
actual A         a − x           x
actual B           y           b − y
```

For class A, precision is (a − x)/(a − x + y), recall is (a − x)/a and F1 is 2(a − x)/(2a − x + y). Swap classes and error counts for B. Accuracy is 1 − (x + y)/(a + b). Each ratio is nonincreasing in each error coordinate, including the zero-prediction convention. The same property holds for fixed nonnegative weighted sums.

1. For a printed value k/s with s a power of ten, test an exact ratio u/v by comparing 2su with (2k − 1)v and (2k + 1)v using integer arithmetic. A score at a rounding boundary is included.
2. Recall gives closed integer ranges for x and y directly. For instance, if class A recall must lie in [l,h], intersect [ceil(a(1 − h)), floor(a(1 − l))] with [0,a].
3. The least-error corner maximizes every score. The greatest-error corner minimizes every score. These corners can rule out all matrices or certify the entire rectangle. In the latter case multiply the numbers of possible counts along the two axes.
4. Otherwise, at each x the upper score limits impose a minimum y. The lower limits impose a maximum y. As x increases, neither boundary can move to the right. Start both pointers at the high end and move them only downward. Each x contributes the length of the intersection, counting both endpoints. Its first and last y give the extreme totals for that x.
5. The sweep takes linear time in the **sum** of the two range widths and constant auxiliary space. For responsiveness a combined width above 100,000 steps returns unresolved unless the corners already suffice. No incomplete search is reported as a contradiction.

The [implementation](../web/reports/report-core.js) uses BigInt for decimal comparisons, ratios and solution counts. Index coordinates stay within the exact integer range of JavaScript numbers.

## Reproduce the checks

```sh
node --test tests/report.test.js
python tools/check_reports.py
```

The [dependency-free suite](../tests/report.test.js) compares the solver with every small matrix for class sizes 1 through 9 and tests all 13 score positions. The [optional Python check](../tools/check_reports.py) uses scikit-learn, Python fractions and Node.js. With scikit-learn 1.10.0 it exercises 258 actual reports on synthetic labels, 13 mixed-precision variants and 13 single-score changes. It compares the count and both endpoints to exhaustive enumeration. Neither test runs a model.

## 中文

[打开复核工具](https://ephemeral6.github.io/OpenSciLang/zh/classification-report.html) · [Python 版](python.md#中文) · [比较两位、三位和四位小数的实验](../notebooks/reconstruct.ipynb)

粘贴二分类报告，每类一行，最后四列依次是精确率、召回率、F1 和真实样本数。类别名可带空格。可附加准确率、宏平均和加权平均，工具会核验所有提供的分数。保留小数末尾的零。

两个类别的错误数分别记为 x 和 y，真实样本数为 a 和 b。按行是真实类别、列是预测类别的约定，矩阵为 `[[a−x,x],[y,b−y]]`。上面的例子唯一对应 `[[18,2],[3,17]]`，所以改成准确率 0.99 后一定无解。

假设是同一次无权重测试，每个样本只有一个类别。无预测时该类精确率按零处理。对每项分数独立包含两个最近舍入中点，例如 0.80 允许 [0.795, 0.805]。这个检验可能接受需要不同中点规则的结果。无解时应先核查抄录、精度、样本权重、跨折平均和零分母处理。

先由召回率求出两类错误数的整数范围。每个指标都随任一错误数增加而不增，因此只看两个对角就可能排除所有解，或证明整块范围内的矩阵都成立。其余情况按 x 扫描。固定 x 时，各项分数上界共同给出 y 的下界，各项分数下界共同给出 y 的上界。随着 x 增加，两个边界都只能向小值移动。逐行累加区间中的整数点数，并记录错误总数最小和最大的矩阵。扫描量与两个区间的宽度之和成正比。

每类支持 1 至 10 亿个真实样本，分数最多九位小数。若两个区间宽度之和大于十万且不能用对角直接判定，工具返回暂未判定。复算链接包含数值，可被他人读取和修改。请勿分享敏感数据。
