# 铁加入量如何影响产率预测？ / How do the Fe discrepancies affect yield predictions?

复现 Lin 等人的[图 2b](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=4)和模型时，六例均建议保留[作者最早公开的数据表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv)数值。引用[补充表 S8](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71)时同时保留其 μmol 读数。**6 号取 0.69，29 号取 0.17**，两者都比 S8 更能解释图中数据。实际加入量仍需同批投料与元素定量记录。

For Figure 2b and model reconstruction, use the earliest archived inputs for all six samples, including **0.69 for 6 and 0.17 for 29**. Keep the published S8 amounts alongside them. Resolving the actual dose requires matched batch and elemental analysis records.

|模型号 / Sample|S8 序号 / Entry|原表 / Archived Fe_loading|S8 (μmol)|历史负载 / Historical loading|图示 TON / Reported TON|
|---:|---:|---:|---:|---:|---:|
|2|9|0.30|0.29|7.50‱|929|
|**6**|14|**0.69**|**0.60**|17.25‱|398|
|10|18|0.88|0.65|22.00‱|299|
|21|22|0.45|0.36|11.25‱|0|
|**29**|33|**0.17**|**0.16**|4.25‱|107|
|36|26|0.20|0.30|5.00‱|405|

原表列未标单位。[历史负载小数](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv)乘 400 能还原全部 36 个原表数值。其余 30 行支持共同基准约 398.519–401.481 μmol。两份文件可能源于同一计算。五个非零例均可用历史负载复现图示 TON。21 号产率与 TON 都为零，无法反算。详见[逐例区间](six.csv)。

The archive column lacks a unit. Multiplying archived fractions by 400 reproduces all 36 values. The other 30 rows allow a common scale of roughly 398.519–401.481 μmol. The files may share a calculation. Historical loadings reproduce all five nonzero turnover numbers. Zero yield and zero TON leave 21 without an inverse estimate. See the [bounds](six.csv).

## 如何解读变化 / Interpreting the changes

- **6 与 29。** 在原表和其余九项均改用 S8 两种背景中，单独或同时替换这两项，三种模型的逐次分类都保持不变。在原表单规则模型中，6 号改值使 83/1,800 次预测概率变化，只涉及 6、8 号。重筛后 10-8 和 3-1 互换第 12、13 名。29 号改值未改变三种模型的预测概率，前 20 顺序也不变。
- **全部 11 项。** 单规则模型从 1,486/1,800 降至 1,384/1,800（82.56% → 76.89%），差异集中在 22、24、25 号。19 与 28 交换的是修饰比组别。产率标签没有变化。36 个样本在 50 个随机种子下重复使用。
- **验证结论。** 这项复核解释模型对输入的敏感性。22 条同源化学猜想保留原命题和来源证据等级，均待独立复核。尚无独立实验可以裁决六例实际加入量。

- **6 and 29.** In either background, changing either value or both preserved every class decision in three models. On archived inputs, changing 6 moved 83 of 1,800 single-rule probabilities, confined to samples 6 and 8. Rules 10-8 and 3-1 exchanged ranks 12 and 13 after reselection. Changing 29 preserved reported probabilities in all three models and the top-20 ordering.
- **All eleven edits.** Single-rule accuracy fell from 1,486/1,800 to 1,384/1,800 (82.56% to 76.89%). Losses involved samples 22, 24 and 25. The 19/28 swap affected modifier-ratio groups only. Yield labels stayed fixed. Fifty seeds reuse the same 36 observations.
- **Validation.** The analysis measures model sensitivity. All 22 claims retain their source evidence grades and await independent review. The reviewed records cannot establish actual doses.

## 证据与复算 / Evidence and replay

|章节 / Section|要核对的问题 / Question|
|---|---|
|[1–4　单位、20 和 35 / Units and two outliers](sources.md)|如何区分 ‱ 与 ‰？ / Which symbol is printed, and where do TON and loading disagree?|
|[5　补充表 S8 / Supporting table](s8-review.md)|六处铁量和五处修饰比如何对应？ / Which eleven fields differ?|
|[6　配对重训 / Paired refits](refit-section.md)|哪些准确率、分组和 SHAP 名次依赖输入或并列处理？ / Which results depend on the inputs or tie order?|
|[7　21 号 / Sample 21](sample-21.md)|哪些训练样本影响 22、24、25 号？ / How does 21 affect the three held-out predictions?|
|[8　10、2、36 号 / Samples 10, 2 and 36](fe-interactions.md)|为什么同时替换会改变结论？ / How do the changes interact?|
|[9　6 和 29 号 / Samples 6 and 29](fe-close.md)|29 号名称和取整如何判读？ / How do identity and rounding affect the evidence?|
|[核验说明 / Methods](methods.md) · [复算脚本 / Replay](replay.py)|如何重算区间、检查配对数据及抽查森林？ / How can I check the bounds, paired calls and refits?|

依据 [Lin et al., ACS Central Science (2025)](https://pubs.acs.org/doi/10.1021/acscentsci.5c00561)、[作者归档 / Study archive](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/tree/66cee5ac0d371d78e16ff625de4d83f211c11bd0)及[目录快照 / Catalog snapshot](https://github.com/Ephemeral6/OpenSciLang/blob/d0e9d8e9bbaf06c40c940a0dd6ac3cb39a917fdd/conjectures.json)。这是独立数据复核，未获原作者确认。 / Independent data audit. The authors have not confirmed these interpretations.
