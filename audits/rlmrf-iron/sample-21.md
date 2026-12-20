[返回总览 / Overview](README.md) · [核验说明 / Methods](methods.md)

# 7　21 号铁加入量与三例预测 / Sample 21 and its influence on three predictions

**建议。** 复现模型和解释论文图 2b 时保留 **0.45**。这是最早公开的 Fe_loading 数值，与历史负载和图示吻合。引用补充表 S8 时保留 **0.36 μmol** 并标明分歧。若假定各行共用同一计量基准，0.45 μmol 更符合整套记录。现有材料不足以确认这一批实际加了多少铁。建议登记为“来源数值冲突，待核原始计量”，暂不把任何一处定为笔误。

**Recommendation.** Retain **0.45** for model reproduction and interpretation of Figure 2b. It is the earliest archived Fe_loading value and agrees with the historical fraction and the figure. Quote **0.36 μmol** when citing Table S8 and flag the discrepancy. Under a shared denominator, 0.45 μmol is more consistent with the records. The actual amount for this batch remains unresolved. Keep both values pending a matched measurement record.

[36 行来源核对 / Source checks](sample-21/provenance-36.csv) · [配对结果 / Paired outcomes](sample-21/endpoints.csv) · [64 种背景 / Contexts](sample-21/paired-64.csv) · [核验说明 / Methods](methods.md)

## 7.1　核实编号、单位和来源 / Identity, units and provenance

21 号是 **4-甲酰基苯甲酸**，CAS 619-66-9。它在作者 CSV 第 22 行（含表头）、[表 S7 第 22 项](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=69)、[表 S8 第 22 项](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71)、[图 S57](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=83)和[图 2b 第 6 行第 6 列](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=4)相互对应。S8 第 21 项是另一化合物 5-甲酰基水杨酸，对应模型 20 号。S8 第 23 项才是模型 22 号。

Sample 21 is **4-formylbenzoic acid**, CAS 619-66-9. It matches CSV line 22 including the header, entry 22 in Tables S7 and S8, Figure S57 and the bottom-right cell of Figure 2b. S8 entry 21 is 5-formylsalicylic acid, model sample 20. S8 entry 23 is model sample 22.

|证据 / Evidence|核读值 / Reading|能说明什么 / Interpretation|
|---|---|---|
|[2025-02-28 数据](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv#L22) · [目标表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/all_targets.csv#L22) · [描述符表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/del_and_exp_features.csv#L22)|Fe_loading 0.45，Fe/Hf 0.116808784|三表相符，Fe_loading 未标单位。 / Same recorded value across three files. No unit in the header.|
|[历史负载](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv#L22) · [行序与分组](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data_yield.csv#L22)|0.001125 = 11.25‱ = 0.1125%|负载文件仅一列。由 36 行顺序和全表比例校验，旧 yield 列是二分类。 / Single-column series checked against all rows. The old yield field is binary.|
|[原文](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=3) · [图 2b](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=4)|11‱，Fe/Hf 0.12，修饰比 1.80，产率 0.0%，TON 0|与历史数值取整相容。产率和 TON 都是零，无法倒推出铁量。 / Compatible after rounding. Zero yield and zero TON do not identify the loading.|
|[S8 标题](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=70) · [续表](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71)|0.36 μmol，修饰比 1.8|明确标注加入量及单位。相邻两行是 0.38 与 0.86 μmol。 / Explicit amount and unit. Neighboring entries are 0.38 and 0.86 μmol.|

**这些记录并非独立测量。** 归档的首个含数据版本至 3 月 11 日，六份数据文件的内容指纹相同。3 月 12 日的版本移除了历史负载与旧分组文件。36 行中，历史负载乘 400 与 Fe_loading 最大差仅 1.6 × 10⁻¹⁶。由此能确定作者记录采用了同一数值比例，不能把三个 CSV 和图示当成多次实验。日期指公开仓库的提交记录。

**Dependence of the evidence.** Six data files had identical content hashes from the first data-bearing revision through March 11. The March 12 revision removed the historical fraction and class files. Across all 36 rows, multiplying the historical fraction by 400 recovers Fe_loading within 1.6 × 10⁻¹⁶. This establishes a common numeric scale. The files and figure do not constitute independent experiments. Dates refer to repository commits. [版本记录 / History](samples-20-35/file-history.json)

**按相同分母核算。** [论文第 7 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=7)将负载定义为铁与底物的相对量。取第 5 节 30 个对照给出的共同系数 398.519–401.481。按 400 μmol 计算，0.45 对应 11.25‱，可显示为 11‱。0.36 对应 9.00‱。即使放宽至末位 ±0.005 μmol 并遍历共同系数，后者也只在 8.842–9.159‱，达不到 11‱ 的取整下限 10.5‱。若保留历史负载 0.001125，0.36 μmol 要求分母为 320 μmol。未找到该行使用 320 μmol 的记录。

**Shared-denominator check.** The paper defines loading relative to substrate. The other 30 matching rows constrain the common scale to 398.519–401.481. At 400 μmol, 0.45 yields 11.25‱, consistent with printed 11‱. The S8 value gives 9.00‱. Allowing ±0.005 μmol and the entire common range gives only 8.842–9.159‱, below the 10.5‱ rounding boundary. At the historical fraction of 0.001125, 0.36 μmol would require a 320 μmol denominator. No such row-specific denominator was found.

**还缺什么。** [正文第 2 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=2)给出的 1.25 mol% TBACl 与[图 S3](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=6)中的 5 μmol 若用同一基准，数值上也给出 400 μmol。但所述催化剂和用量不同，图 2a 的标注又是“1.2 mmol %”，不能据此确定 21 号分母。图 S57 是修饰剂消解核磁谱。Fe/Hf 也只有比例，按两个候选铁量分别需要约 3.852 和 3.082 μmol Hf。缺少同批次的 Fe、Hf 定量底稿、稀释与投料折算、反应分母及批号对应。S8 的加入量与实际负载量是否采用相同口径仍待核实。

**Missing evidence.** Combining 1.25 mol% TBACl on page 2 with 5 μmol in Figure S3 would also give 400 μmol on a common basis. Those passages concern different catalyst preparations and amounts, and Figure 2a prints “1.2 mmol %”. They do not establish the denominator for 21. Figure S57 is a modifier digestion NMR spectrum. The recorded Fe/Hf ratio would require about 3.852 or 3.082 μmol Hf for the respective alternatives. Resolving the discrepancy requires matched Fe and Hf readings, dilution and charge calculations, the reaction denominator and batch identifiers. The relationship between Fe added and Fe loaded remains uncertain.

## 7.2　只改 21 号时，谁的预测会变 / Isolating the effect of 21

沿用第 6 节的单规则产率模型。每次只把 21 号 Fe_loading 从 **0.45 改到 0.36**，其他列和实测标签保持不变。A 表示其余值用原表，B 表示另 10 项已用 S8。每个样本留出时用同一组 50 个随机种子重训。下表的判高次数为 50 次森林预测中的高产次数。22 号实测高，24、25 号实测低。

We used the single-rule yield model from Section 6. Each comparison changes only the Fe input of 21 from **0.45 to 0.36**. A retains the other archived inputs. B applies the other ten S8 edits first. The measured labels and 50 seeds stay fixed for each held-out sample. Counts are high-yield calls out of 50 forests. The observed class is high for 22 and low for 24 and 25.

|留出样本 / Held out|背景 / Context|平均高产概率 / Mean P(high)|判高次数 / High calls|低转高 / Low → high|高转低 / High → low|
|---|---|---:|---:|---:|---:|
|22|A|0.5508 → 0.5475|48 → 48|0|0|
|22|B|0.5148 → 0.5093|39 → 34|3|8|
|24|A|0.3752 → 0.6412|0 → 50|50|0|
|24|B|0.4077 → 0.6863|0 → 50|50|0|
|25|A|0.4860 → 0.5127|12 → 40|28|0|
|25|B|0.6090 → 0.6191|50 → 50|0|0|

**勘误范围。** 第 6 节的 22、24、25 号是全部 11 项同时替换后的失分样本。只改 21 号时，净少判对 79 次，来自 24 号 50 次、25 号 28 次和 14 号 1 次，准确率 82.56% → 78.17%。在 B 中最后加入 21 号时，净少 55 次，来自 24 号 50 次和 22 号 5 次，79.94% → 76.89%。这两种次序的影响量不能相加。

**Scope.** The losses on 22, 24 and 25 in Section 6 describe all eleven substitutions together. Changing 21 alone cost 79 correct calls, 50 on 24, 28 on 25 and one on 14 (82.56% → 78.17%). Changing it last cost 55, with 50 on 24 and a net five on 22 (79.94% → 76.89%). These order-dependent differences cannot be added. [全样本对照 / All samples](refit/samples.csv)

![21 号铁数值与三例高产预测的敏感性 / High-yield calls across Fe values for sample 21](sample-21/sweep.png)

**如何读图。** 横轴仅改变 21 号。蓝线为 A，橙线为 B。每条线取 21 个试算点。24 号两条线重合。0.44 附近的跳变属于这批训练数据的分割结果，不代表化学临界值。 / Only the Fe value for 21 varies on the horizontal axis. Blue denotes A and orange B. Each line samples 21 values. The lines coincide for 24. The jump near 0.44 is a property of these fitted trees, with no established chemical threshold. [试算点 / Grid](sample-21/sweep.csv)

## 7.3　树为什么改变判断 / Why the predictions changed

将另外 5 处 Fe 差异分别取原表或 S8，五个修饰比整体取原表或 S8，共 64 种背景。每种都做 21 号两值对照，固定 30-2 的编码。22、24、25 各自的模型输入未变。每对树使用相同的训练行、种子和自助抽样。下列次数为这些重叠数据的敏感性结果。

We toggled each of the five other Fe edits independently and the five ratio edits as one block, giving 64 backgrounds. Each was paired across the two values of 21. The frozen 30-2 column and all three test vectors remained fixed. Corresponding trees used identical row order, seeds and bootstrap samples. Counts describe sensitivity on reused data. [分组结果 / Grouped contrasts](sample-21/groups.csv)

**24 号，4-甲基苯甲酸。** 21、24 号的 30-2 编码都是 −1，实测都低。留出 24 号后，训练集仍有一个 Fe 为 0.44 的高产样本 27。低产的 21 号从其上方 0.45 移至下方 0.36，改变了按 Fe 分割能得到的高低产比例。64 种背景中全部 3,200 对判定都从正确的低变为错误的高。以 A 中种子 1824 的第 20 棵树为例，根节点阈值从 0.495 降到 0.435。24 号的 0.44 从左支换到右支，叶节点高产比例从 4/9 变为 1。

在 A 中，平均高产概率增加 0.26605，其中 0.24074 来自同时抽到 21、27 号的树。再把 21 号的值仅从 0.4400 改为 0.4399，24 号判高次数便从 0 变为 50。改变输出的 8,252 对树全部抽到这两例。仅抽到 21 号而未抽到 27 号的 5,879 对树在这项微调中均未改变。两端舍入区间内的试算点仍处在跳变两侧。

**24, 4-methylbenzoic acid.** Samples 21 and 24 both carry a −1 flag for 30-2 and both have low observed yield. Holding out 24 leaves high-yield 27 at Fe 0.44. Low-yield 21 moves from above it at 0.45 to below it at 0.36, changing the class mix available to Fe splits. All 3,200 pairs across the 64 backgrounds switched from correct low to incorrect high. In A, tree 20 of seed 1824 moved its root cutoff from 0.495 to 0.435. The unchanged 0.44 for 24 went from left to right and its leaf high fraction rose from 4/9 to 1.

Of the 0.26605 rise in mean high probability in A, 0.24074 came from trees containing both 21 and 27. Moving only 21 from 0.4400 to 0.4399 also took high calls from zero to 50. All 8,252 tree pairs changing output in that narrow comparison contained both samples. None of the 5,879 pairs containing 21 but missing 27 changed in that check. The tested rounding bands remain on opposite sides of the jump. [抽样分层 / Bootstrap groups](sample-21/inbag-summary.csv)

**22 号，4-硝基苯甲酸。** Fe 为 0.86。在 A、B 中，输出有变的配对树都没有在路径首次有效分歧处因 Fe 阈值移动而把 22 号送到另一侧。主要变化发生在同侧训练样本构成及后续分裂。A 中高产概率仅下降 0.00326。10 号保留 0.88 时，32 种背景都没有一次分类翻转。高产的 10 号原为 0.88，高于 22 号。单独把它改到 0.65，就使 22 号判高次数从 48 降至 24。再改 21 号降至 19 次。全部其余差异已代入时，21 号使 8 次改错、3 次改对，净少 5 次正确。

**22, 4-nitrobenzoic acid.** Its Fe value is 0.86. In A and B, no changed tree first diverged by sending 22 across a shifted Fe split. Changes in the training rows on the same side and subsequent splits mattered more. Mean high probability fell by only 0.00326 in A. With sample 10 held at 0.88, none of the 32 contexts produced a class flip. Changing high-yield 10 alone from 0.88 to 0.65 moved it below 22 and cut high calls from 48 to 24. Adding the change to 21 reduced that to 19. With all other edits applied, 21 spoiled eight calls and corrected three, a net loss of five.

**25 号。** Fe 为 0.29。A 中原平均概率 0.4860 接近分类边界。21 号移位后，25 号即使仍走同一侧，也可能与不同的训练样本分到一起。种子 1824 第 18 棵树原先按 Fe ≤ 0.295 直接判低，改后按 Fe ≤ 0.435 再按修饰比 ≤ 0.49 判高。25 号的修饰比一直是 0.40。若 2 和 36 号均保留原 Fe，改变 21 号会多出 22–28 次高产判定。只把 36 号由 0.20 改成 0.30 后，这一增量仅为 1。只要把高产的 2 号从 0.30 改到与 25 号相同的 0.29，32 种背景下 25 号在改变 21 号前后都已判高 50 次。此时概率仍会上升，但错误次数已不会再增加。

**25.** At Fe 0.29 its original mean probability of 0.4860 was near the classification boundary. Moving 21 can change the training rows sharing a branch with 25 even when 25 stays on the same side. Tree 18 of seed 1824 in A initially called low at Fe ≤ 0.295. After the edit it called high via Fe ≤ 0.435 and ratio ≤ 0.49. The ratio for 25 stayed 0.40. With 2 and 36 unchanged, moving 21 added 22–28 high calls. When 36 alone among those two moved from 0.20 to 0.30, it added just one. Once high-yield sample 2 moved from 0.30 to 0.29, matching 25, all 32 such contexts already gave 50 high calls before and after changing 21. Probability still rose but the error count could not rise further. [交互对照 / Interactions](sample-21/interactions.csv) · [树路径实例 / Paths](sample-21/splits.csv)

**判断边界。** 原表的预测表现较好不能证明 0.45 就是实测铁量。21 号本身的实测低产和 8 条非零规则标记均未变。22 号与 30-2 方向不符、24 号与其方向相符、25 号该列为零，三者关系也没有改变。保留全部原命题、来源等级和待复核状态。

**Validation boundary.** Better predictive accuracy on the archive cannot establish the measured Fe amount. The observed low yield and eight nonzero rule flags for 21 are unchanged. Sample 22 still conflicts with 30-2, 24 agrees and 25 has a zero flag. Keep the claims, historical evidence grades and independent-review status unchanged.
