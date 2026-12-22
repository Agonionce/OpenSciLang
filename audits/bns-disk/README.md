# Can the same predictions give both scores?

[Try the challenge](https://ephemeral6.github.io/OpenSciLang/bns-disk.html?lang=en) · [中文实验](https://ephemeral6.github.io/OpenSciLang/zh/bns-disk.html) · [Task for an agent](../../prompts/bns-disk-en.txt) · [给 Agent 的题面](../../prompts/bns-disk-zh.txt)

[Darc et al., arXiv:2511.08784v1](https://arxiv.org/abs/2511.08784v1) use symbolic regression to predict disk mass after a binary neutron star merger. Check [Table 1 and equation (3), p. 4](https://arxiv.org/pdf/2511.08784v1#page=4) and [equation (11), p. 8](https://arxiv.org/pdf/2511.08784v1#page=8). We fix this edition throughout.

## Recalculate from the source

1. From the [Nedora et al. data record](https://doi.org/10.5281/zenodo.4283517) download `summary_table.csv`. Keep the bytes unchanged. The Python check expects SHA-256 `0c623e197803c2f894d4ad5c1759b3aef95860dce2565a45107a3eab3321ff1e`.
2. In a checkout of this repository, run the following with Python 3.11 or later. Adjust the path to your download. The final command runs the page comparison with Node.js 20+.

```sh
python tools/bns_disk_benchmark.py --csv summary_table.csv --json
python tools/bns_disk_benchmark.py --json
python -m unittest discover -s tests -p test_bns_lab.py
```

The first run checks the original file. The second uses a [local excerpt](../../tools/bns_disk_benchmark.py). The [page builder](../../tools/bns_lab.py) keeps the decimal strings from that excerpt. Compare the first two entries in `models`. The benchmark also tests BIC, which lies outside this two-score experiment.

Keep each row with a recorded disk mass in file order. Order each stellar pair by mass with star 1 lighter, swapping compactness with its star. Keep catalog order for ties. The browser uses C₁ (dimensionless), M₁, M₂ and disk mass y (solar masses). There are 119 rows, 53 with equal masses and 66 with q = M₁/M₂ < 1. Section 2 includes equal masses in its ranges while the footnote uses a strict inequality. The sample includes calibration cases according to the paper. A pooled score alone cannot measure generalization to unseen cases.

## Reproduce one row

Row 70, counting from one in this filtered table, has C₁ = 0.18926 and M₁ = M₂ = 1.6. Equation (11) gives |0.1126/0.18926 − 0.6026| − 0.0177 ≈ −0.010049 solar masses. Taking its absolute value and setting it to zero give different squared errors against the recorded 0.0007. In this sample all eight negative outputs of (11) and all seven of (3) occur at q = 1. This observation concerns the printed fits and the retained rows.

## Test every possible prediction vector

For the same targets and predictions with equal weights, define MSE as the mean of squared residuals and R² as one minus their sum divided by the centered sum of squares of the targets. Then

```text
V = (n × sum(y²) − sum(y)²) / n²
MSE = V × (1 − R²)
```

On all 119 rows V ≈ 0.006950435557 M☉². For nearest rounding at six decimal places allow ±0.0000005 around each score, including both ties. Convert the R² interval to MSE with the upper R² endpoint first. The [browser test](../../web/experiments/bns-model.js) compares exact integer numerators before displaying rounded bounds.

| Table 1 row | Printed MSE | Printed R² | MSE implied by R², approximate | Overlap |
| --- | ---: | ---: | --- | --- |
| [PySR_Free_Core (11)](https://ephemeral6.github.io/OpenSciLang/bns-disk.html?lang=en#lab/11/raw/all) | 0.003340 | 0.520834 | 0.0033304089 – 0.0033304159 | No |
| [PyOperon (3)](https://ephemeral6.github.io/OpenSciLang/bns-disk.html?lang=en#lab/3/abs/all) | 0.002697 | 0.611964 | 0.0026970157 – 0.0026970227 | Yes |

For (11), the smallest permissible MSE is 0.0033395. The gap rules out a common vector under these assumptions, even with unrounded coefficients. For (3), taking absolute values after evaluating the printed expression with angles in radians gives a concrete match to both printed scores. This control shows one possible calculation. The actual scoring procedure, weights, evaluation rows and preprocessing require confirmation from the authors or their code. Neither outcome establishes a physical law.

## What if the evaluation rows are unknown?

Run `python audits/bns-disk/check.py` without a CSV. The two models can make different predictions. If they use the same targets with equal weights, their target variance V must agree. Each model must also use its own predictions consistently across both metrics. For printed values m and r and half-width h = 0.0000005, both denominators below are positive. Monotonicity in m and r gives

```text
(m − h) / (1 − r + h) ≤ V ≤ (m + h) / (1 − r − h)

PySR_Free_Core    [6679/958333, 6681/958331]
PyOperon          [5393/776073, 5395/776071]
```

The first lower bound exceeds the second upper bound. No single choice of evaluation targets can reconcile both rows under these assumptions. Without the archive this argument cannot isolate which row differs or explain why. A separate AI reader derived this additional check from the paper and data before seeing the project solutions.

## 中文复核要点

下载上面的原始 CSV，用第一条命令核对文件，再与内置数据比对。仅保留有盘质量记录的行，将较轻星排在前面，等质量时保留原顺序。网页的复算单列出样本原序号、输入、原始预测和处理后的预测，便于逐行核查。用质量比筛选时，本节表格仍检验全部 119 行。

若两项指标对同一组预测和目标等权打分，均方误差必定等于目标的总体方差乘以 1 − R²。允许末位向两边各浮动半个单位，式（11）的两个区间仍无交集。对照式（3），给原始预测取绝对值后确实能重现两个分数。这只能说明存在一种可行处理，作者实际采用的流程仍待核实。

不下载数据也能做一次交叉核对。运行 `python audits/bns-disk/check.py`，用每行的 MSE 和 R² 反推允许的目标方差。模型可以各自给出不同预测，但同一行的两项评分必须用相同预测。两个模型若共用同一批等权目标，方差应相同。两个区间不相交，说明在这些条件下两行无法同时成立。仅靠这一步还不能判断具体哪一行有出入。

## Table 1

From the repository root, run `python -m audits.bns-disk.table`. The [12 printed pairs](https://arxiv.org/pdf/2511.08784v1#page=4) suffice. Keep six decimals in both MSE and 1 − R², including the final zero in 0.401490 for row 3. Use the [common scale check](../../docs/common-scale.md) with the same equally weighted targets, standard centered R² and the same predictions for both scores within each row.

The unique largest group has 10 rows. Rows 2 and 6 set the bounds [5501/791465, 6059/871671] in squared solar masses. Row 3 lies below every other interval and row 9 above every other interval. This identifies a conflict under these assumptions. It cannot establish which targets, averaging method or predictions were actually used.

在仓库根目录运行上述命令，只用表 1 的 12 对印数。每行的两项指标须采用同一组预测，各行共用相同的等权目标值和标准中心化 R²。第 3 行的 1 − R² 应写作 0.401490，去掉末尾零会放宽区间。唯一的最大相容组包含 10 行，第 2 行和第 6 行决定下界与上界。第 3 行的区间低于其余所有行，第 9 行高于其余所有行。印数只能检验这些前提下的相容性，无法辨认实际评分流程。

## Credits and data terms

- [@Monkeypox966, #318](https://github.com/Ephemeral6/OpenSciLang/pull/318) explored negative predictions and calibration overlap for equation (3).
- [@GavinNull, #519](https://github.com/Ephemeral6/OpenSciLang/pull/519) contributed the six-equation benchmark, the data excerpt and consistency checks. The bilingual browser adaptation and additional tests used AI assistance.
- [Mapping dynamical ejecta and disk masses from numerical relativity simulations of neutron star mergers](https://doi.org/10.5281/zenodo.4283517) by Vsevolod Nedora, Federico Schianchi, Sebastiano Bernuzzi, David Radice, Boris Daszuta, Andrea Endrizzi, Albino Perego, Aviral Prakash and Francesco Zappa. Selected rows and columns, reordered star pairs and decimal formatting are adaptations. The data remain under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
