[返回总览 / Overview](README.md)

# 核验说明 / How to reproduce the checks

## 快速检查 / Quick check

在仓库根目录用 Python 3.10 或以上版本运行。默认只读本目录中的数据，使用标准库，无需联网。 / From the repository root, use Python 3.10 or later. The default check uses only the standard library and the supplied files, offline.

```sh
python -I audits/rlmrf-iron/replay.py
```

1. 从 [36 行输入](measurements.csv)核对 CAS、产率中位数、历史负载和 S8 替换范围。用其余 30 行的共同区间重算[六例](six.csv)，检查图示负载、产率和 TON。图示读数各允许末位半单位，区间描述取整容差。21 号跳过 0/0。
2. 对 [单规则](probabilities.csv)、[四规则](fe-close/probabilities-four.csv)、[实验变量](fe-close/probabilities-exp.csv)三套概率按样本和种子配对。每套有 36 × 50 行、8 种输入。以高产概率大于 0.5 判高。核对全部 43,200 格及命中数。核查结果见[模型汇总](fe-close/model-results.csv)与[逐项差异](fe-close/model-contrasts.csv)。
3. 从 [128 组组合](sample-21/factorial.csv)取 22、24、25 号，分别切换 6 或 29 号，每项比较 64 种背景。核对[筛选表](fe-close/selection.csv)中的前 20 名和[规则表](fe-close/rule-ranks.csv)的标记。脚本检查已导出的排名和选列摘要，未从头训练筛选器或重算 SHAP。

1. Match CAS, median yield, historical loadings and edits for the [36 rows](measurements.csv). Bound the common scale with 30 controls. For the [six cases](six.csv), allow half a unit of the last displayed digit. These bounds describe rounding. Skip the undefined 0/0 for 21.
2. Pair the [single-rule](probabilities.csv), [four-rule](fe-close/probabilities-four.csv) and [experimental](fe-close/probabilities-exp.csv) probabilities by sample and seed. Each file has 36 × 50 rows and eight scenarios. High means a probability above 0.5. Check 43,200 cells and the hit counts. See [summaries](fe-close/model-results.csv) and [contrasts](fe-close/model-contrasts.csv).
3. For samples 22, 24 and 25, flip the Fe value for 6 or 29 in the [128-case grid](sample-21/factorial.csv), giving 64 paired backgrounds per edit. Check the exported top 20 and status flags. The script reads the selection and rank summaries. Generating new feature selections and SHAP values falls outside the script.

## 抽查留一预测 / Optional held-out refits

复核使用 Python 3.12.10、NumPy 1.26.4、scikit-learn 1.6.1。安装相同依赖后可用公开接口重训。下面抽查第一个种子，6 个样本 × 8 种输入 × 3 个模型，共 144 次拟合。保存的概率保留 12 位小数，绝对误差容限为 1e-10。

With Python 3.12.10, NumPy 1.26.4 and scikit-learn 1.6.1, the public estimator can replay any subset. This command refits the first seed for six samples, eight scenarios and three models, giving 144 held-out fits. The saved probabilities are rounded to 12 decimals. The absolute tolerance is 1e-10.

```sh
python -I audits/rlmrf-iron/replay.py --refit 1 --samples 6 8 22 24 25 29 --models one exp four
```

种子取自 `random.Random(42).sample(range(10001), 50)`。每次留出 1 行，35 行训练。森林含 500 棵树，每次分裂允许全部特征。输入的前两列为 Fe_loading、modifier/SBU。单规则模型追加 30-2，实验变量模型追加 Fe/Hf，两者最大深度为 3。四规则模型依次追加 30-2、29-9、24-2、1-15，深度上限为 4。可用 `--cases O both` 缩小范围。选择所有模型和样本并设置 `--refit 50` 需要 43,200 次森林拟合。

Seeds come from `random.Random(42).sample(range(10001), 50)`. Fit 35 rows and hold out one. Each forest uses 500 trees with all features available per split. Begin with Fe_loading and modifier/SBU. Append 30-2 for the single-rule model or Fe/Hf for the experimental model, both capped at depth 3. For the depth-4 model, append 30-2, 29-9, 24-2 and 1-15 in that order. Limit runs with `--cases O both`. All three models with all samples and `--refit 50` require 43,200 forest fits.

## 读表 / Reading the files

|概率列 / Probability column|第 9 节简称 / Short ID|组合编号 / Mask|采用 S8 的字段 / S8 fields applied|
|---|---|---:|---|
|O|O|0|无 / None|
|only6|6|2|Fe 6|
|only29|29|16|Fe 29|
|both|both|18|Fe 6, 29|
|other9|rest|109|Fe 2, 10, 21, 36 + 五处修饰比 / five ratios|
|other9_6|rest6|111|other9 + Fe 6|
|other9_29|rest29|125|other9 + Fe 29|
|S|S|127|全部十一项 / All eleven edits|

组合编号从最低位起依次控制 Fe 2、6、10、21、29、36 和一组修饰比（12、16、19、20、23）。S8 未给出 15 号的修饰比，始终保留原值。第 7 节的 B 是 119，即只缺 21 号。各章背景须按表头区分。[树差异](fe-close/tree-effects.csv)与[路径实例](fe-close/tree-examples.csv)记录单规则模型的局部变化。

The bits from least to most significant control Fe 2, 6, 10, 21, 29, 36 and the ratio block (12, 16, 19, 20, 23). S8 omits the ratio for 15, so it stays fixed. Section 7's B is 119, which omits only 21. Check the background in each chapter. See [tree differences](fe-close/tree-effects.csv) and [path examples](fe-close/tree-examples.csv).

第 6 节和第 9 节使用冻结的规则编码。第 9 节 `fixed-` 固定归档选列，`rfe-` 按原列顺序处理重要性并列后重筛。原表重建时复现了 154 个归档均值。该约定不确定为作者实际采用的排序。SHAP 版本为 0.47.0。未运行作者的代码或重新调用语言模型。准确率描述这批观测的条件重训，泛化仍需独立样本。

Sections 6 and 9 freeze the rule encodings. Section 9 uses `fixed-` for the archived selection and `rfe-` for reselection with tied importance resolved in input order. This reproduced 154 archived means. The authors’ actual tie procedure remains uncertain. The analysis used SHAP 0.47.0. No upstream scripts or language models were run. Accuracy describes conditional refits on this dataset. Generalization requires independent data.
