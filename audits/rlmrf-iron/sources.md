[返回总览 / Overview](README.md) · [核验说明 / Methods](methods.md)

# 1　铁负载单位 / Iron loading units

Lin 等（2025）[图 2b，PDF 第 4 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=4)与[图注原始符号](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_0010.jpg)均为 ‱（U+2031）。[正文 §2.12](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/#sec2.12) 以底物为参照定义 Fe 负载。[§2.1](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/#sec2.1) 产率相对 DBAD，周转数 TON 按 Fe 计。每一万份中的一份为 0.01%。如 22‱ = 0.22% = 2.2‰，写作 22‰ 就变成 2.2%。图上数字、产率百分数与 TON 均照录，不对原始数据整列缩放。

Lin et al. label the figure in parts per ten thousand. One unit is 0.01%. The article defines loading relative to substrate, yield relative to DBAD and turnover per Fe. Keep the printed numbers, yield percentages and TON. A printed 22 converts to 0.22%, whereas the old reading implies 2.2%.

**11、22 号对照**　11 号与 22 号在图中均标为 22‱（约 0.22%）。二者产率分别为 6.6% 和 65%，每个 SBU 的修饰剂数分别为 3.00 和 2.30。按原始产率及整数 TON 反推，负载约为 22.055‱ 与 21.516‱。若只有 TON 存在整位舍入，两区间约为 21.694–22.429‱、21.480–21.551‱，并不相交。因此只能说在相同图示精度下观察到不同产率，不能据此排除负载差异或确认配位机理。

**Samples 11 and 22.** Samples 11 and 22 both display 22‱ (about 0.22%). Their yields are 6.6% and 65% and their modifier/SBU ratios are 3.00 and 2.30. Raw yields and integer TON imply about 22.055‱ and 21.516‱. Allowing for rounding of TON gives disjoint intervals of 21.694–22.429‱ and 21.480–21.551‱. Their equal printed loadings do not establish equal exposure or a coordination mechanism.

|原表样本 / Sample|2|5|11|20|21|22|24|
|---|---:|---:|---:|---:|---:|---:|---:|
|图示 / Printed (‱)|7.5|5.5|22|9.5|11|22|11|
|正确换算 / Correct (%)|0.075|0.055|0.22|0.095|0.11|0.22|0.11|
|原分组 / Yield|高 H|高 H|低 L|低 L|低 L|高 H|低 L|

# 2　涉及哪些记录？ / Which records are affected?

[目录快照](https://github.com/Ephemeral6/OpenSciLang/blob/d0e9d8e9bbaf06c40c940a0dd6ac3cb39a917fdd/conjectures.json)共 52 条化学记录。旧稿中 30-2、14-9 的七例对照曾将 ‱ 误写成 ‰。更正单位会把那次误读的负载缩小到十分之一，保留作者原始数字。另有 14 条规则在这七例中有非零编码，其余 6 条同源规则均为零。非零标记只能说明编码涉及该行。另 30 条来自其他研究，本次只核对与这组数据的依赖关系。

The snapshot includes 52 chemistry records. In an earlier comparison for 30-2 and 14-9, reading ‱ as ‰ inflated the interpreted loadings tenfold. The correction retains the printed numbers. Fourteen additional rules have nonzero flags in these seven rows. The other six from this study have none. A flag only identifies a coded row. The 30 records from other sources were screened for dependencies only.

|范围 / Scope|条数 / Count|记录 / IDs|
|---|---:|---|
|旧稿直接引用 / Directly cited|2|[30-2](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/30/best_rules.txt#L18-L31), [14-9](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/14/best_rules.txt#L67-L71)|
|仅与七例有交集 / Other rules sharing ≥1 of seven|14|1-15, 3-1, 3-2, 7-2, 8-5, 10-2, 10-8, 11-3, 12-4, 19-5, 23-6, 24-2, 29-9, 32-14|
|同源但未标记七例 / Same study, no flag on seven|6|8-7, 10-7, 12-1, 12-6, 14-5, 19-4|
|来源不同 / Different studies|30|cothinker (1), chemnav (6), flex (15), astroagents (8)|

[22 条同源规则](refit/catalog-22.csv)中，18 条有特征入选记录、2 条有 SHAP 记录、2 条有编码记录。均待独立复核。 / Of the 22 rules from this study, 18 have feature selection records, two have SHAP records and two have encoding records. All await independent review.

# 3　20、35 号逐项判定 / Field-by-field findings

**建议只在复核稿中标注两个候选更正。** 20 号最可疑的是周转数 TON，35 号最可疑的是负载。35 号的判断更直接，单看图内数字就有矛盾。20 号需依靠原表和历史负载定位。两例的精确产率都能按印刷精度复现图中百分数。保留图中原值以便追溯，不把反算值写回实验表。

**Proposed local annotations.** The evidence points to TON for 20 and loading for 35. The internal contradiction is stronger for 35. Both published yields round correctly. The printed values remain in the record alongside the proposed readings.

|样本 / Sample|论文图 2b / Printed|作者早期表 / Historical loading|保留的产率 / Raw yield|最可能的勘误 / Proposed reading|
|---|---|---|---|---|
|[20](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv#L21) · 第 4 行第 6 格 / R4C6|20%, 9.5‱, TON 205|[0.00095 = 9.5‱](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/catalyst_loading.csv#L21)|20.342965%|**TON 205 → 约 214**|
|[35](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv#L36) · 第 4 行第 3 格 / R4C3|27%, 7.3‱, TON 390|[约 0.00070 = 7.0‱](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/catalyst_loading.csv#L36)|27.3189562%|**7.3‱ → 约 7.0‱（0.070%）**|

## 3.1　怎样确认旧表的行号 / Identifying the historical rows

[作者公开的原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv)在首次出现后连续 21 个版本内容一致。另有一张只有一列的[负载表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/catalyst_loading.csv)，从[最早可见版本](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/commit/c3321d8633b252cddac5e8f4ae85cf1c400f70b2)到 2025-03-11 连续 17 个版本内容相同，随后[移除](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/commit/da380cd75a3bd931b5e66d556806eb865f771617)。文件移除本身不能说明作者改正或撤回了数据。[文件历史与指纹](samples-20-35/file-history.json)只跟踪与核查有关的六份表。

负载表没有 CAS 或结构。先排除 20、35，用另外 34 行估算数值关系，Fe_loading 除以旧表负载小数的中位数为 400。按此关系，原顺序 36 行全部对应，29 种 Fe_loading 数值中 0.38 与 0.28 各只出现一次。另用带 SMILES 的[同期分组表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data_yield.csv)逐行核对名称、结构和产率标签。其 yield 列是二元分组，不能当成连续产率，另一列是只用 Fe 负载得到的预测。400 在这里是数据间的换算系数，不能单独证明每次实验的底物用量。

**反算不需要先假定 400。** 按同一 DBAD 和 Fe 基准，TON 等于原始产率小数除以旧表负载小数。两例以外的 34 个图示负载均可由旧表取整复现。除去 21 号的 0/0，33 个对照的整数 TON 全部复现。[36 例历史对照表](loading-history-36.csv)保留旧表原字符串、行号、匹配数、两种算法及来源链接。

The authors’ original data file is unchanged across 21 revisions. A separate one-column loading file was stable for 17 revisions and later removed. Its removal does not establish why. The loading file has no compound IDs. Excluding 20 and 35, the median ratio of raw Fe_loading to historical loading fraction is 400. The relation holds in all 36 positions. Each focal Fe value occurs once. A contemporaneous file cross-checks the row order by name and SMILES and supplies binary yield classes, not continuous measurements. The factor 400 is an empirical scale.

The key calculation uses raw yield fraction divided directly by historical loading fraction on the same substrate and Fe basis. All 34 other printed loadings and all 33 nonzero control TON values are reproduced at printed precision. Row 21 is excluded from the inverse check because both yield and TON are zero. These files come from the same study. They strengthen the transcription diagnosis without providing experimental replication.

## 3.2　20 号 · 5-甲酰基水杨酸 / 5-Formylsalicylic acid

CAS 616-76-2 对应 [S7 第 21 项](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=69)、[S8 第 21 项](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71)，Fe 加入量 0.38 μmol。[原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv#L21)的 Fe_loading 数值为 0.38，单位未标。图示负载和历史负载均为 9.5‱。

- 保留原始产率和历史负载，0.20342965 ÷ 0.00095 = **214.1365**。印刷 TON 205 的常规取整范围是 204.5–205.5，两者不相容。
- 若保留 205 和原始产率，负载应在 **9.899–9.948‱**，与图中 9.5‱ 的 9.45–9.55‱ 无交集。若保留 205 和历史负载，中心产率为 19.475%，与原始产率相差约 0.868 个百分点。
- 只看图中三个舍入数，仍有小段取值区间相容。精确产率和早期负载共同指向 TON。S8 的修饰剂/SBU 为 0.6，图与原表为 0.50，这项差异仍待核实，未纳入 TON 计算。

The SI assigns CAS 616-76-2 to entry 21 and reports 0.38 μmol Fe added. Raw yield and historical loading give **214.1365** turnovers. Keeping TON 205 would require 9.899–9.948‱ at the raw yield, outside the printed interval, or a central yield of 19.475% at the archived loading. Rounding of the figure alone is inconclusive. The archived values make TON the leading suspect. The 0.6 versus 0.50 modifier/SBU difference remains a separate issue.

## 3.3　35 号 · Nε-乙酰-L-赖氨酸 / Nε-Acetyl-L-lysine

CAS 692-04-6 对应 [S7 第 36 项](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=70)、[S8 第 36 项](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=72)，Fe 加入量 0.28 μmol。[原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv#L36)的 Fe_loading 数值为 0.28，图与 S8 修饰比均为 0.8。

- 0.273189562 ÷ 0.00070 = **390.2708**，能复现图示 390。反过来，原始产率和整数 TON 给出的负载范围为 **6.996–7.014‱**，与历史值 7.0‱ 相容。图中 7.3‱ 的取整区间为 7.25–7.35‱。
- 保留图示负载时，按原始产率反算 TON 约 **374.23**。若保留图中 7.3‱ 和 390，反推中心产率为 28.47%，即便两项都允许取整，产率也在 28.23875%–28.70175%，与印刷的 27% 无交集。左侧两格 25、33 号确实都从 7.25‱ 取整到 7.3‱。相邻数字相同只是线索，不能断言发生了复制错误。

SI entry 36 gives 0.28 μmol Fe added for CAS 692-04-6. Historical loading and raw yield reproduce **390.2708**. The inferred loading interval of 6.996–7.014‱ includes 7.0‱ and excludes the printed 7.3‱. Keeping 7.3‱ implies TON 374.23 at the raw yield. Keeping both printed centers implies 28.47% yield, incompatible with 27% even after rounding. Adjacent samples 25 and 33 legitimately round to 7.3‱. Any copying explanation remains speculative.

## 3.4　哪些证据能定案 / What remains unresolved

[图 S56](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=82)、[图 S71](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=90) 是材料消解后的氢谱。[图 S75](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=92) 是正戊醇胺化产物谱，未分别标出 20、35 号对应的产物定量积分。[公开审稿回复第 12 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_002.pdf#page=12)的更正涉及图 S3 的位点选择性。本次未找到两例的原始产物积分、未舍入的 Fe 与 DBAD 投料记录或 TON 计算底稿，不能据此宣布作者正式勘误。20 号优先追查 TON 引用的分母和行号，35 号优先核对制图所用的负载单元格。

Figures S56 and S71 concern digested material. Figure S75 does not give separate product integrations for the two modifiers. The correction on page 12 of the public review file concerns site selectivity in S3. Sample-specific product integrations, unrounded Fe and DBAD amounts, and the original TON worksheet were not located. The proposed corrections remain provisional.

## 3.5　对九条猜想的影响 / Nine linked rules

|样本 / Sample|归档完整矩阵标低 / Archived low flags|本折留出结果 / Actual holdout|
|---|---|---|
|20|3-2, 8-5, 10-8, 11-3, 12-4, 14-9, 29-9, 32-14|[实测低、判低](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/loo_out_log.txt#L58-L59)，[选列](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/20/best_selected_test_mtx.csv#L1-L2)中第 3、4 列非零 / low, predicted low, two active columns|
|35|[14-5](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/14/best_rules.txt#L39-L44)|[实测低、判低](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/loo_out_log.txt#L103-L104)，[入选六列全零](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/35/best_selected_test_mtx.csv#L1-L2) / low, predicted low, six inactive columns|

[逐条证据与矩阵行](impact-9.csv)中九处均为训练例，只有 29-9 未进入对应折的选列矩阵。20 号不能区分 14-9 所讨论的直连与仅共存。35 号不能单独证明 14-5 所说的酰胺和配位机理。即便只按两项图示中心值重构产率，19.475% 与 28.47% 仍低于原中位数 42.62771415%。两项拟更正均不会改变 TON 大于 600 的名单。九条均保留“模型特征入选、待独立复核”。

All nine flags are training observations. Eight appear in the corresponding selected matrices, with 29-9 the exception. Neither holdout isolates the disputed rules. The alternatives leave both yields below the original median and neither TON approaches 600. Keep all nine as selected model features awaiting independent review. The linkage claim in 14-9 and the coordination explanation in 14-5 gain no independent support.

**取整与全图对照。** 用连续产率和图示 TON 反推图示负载，按末位半单位检查相容性。35 个非零例中，27 个中心值直接吻合，6 个计入双向舍入后相容，20、35 号不相容。按千分号则 35 个都不相容。21 号的负载按图保留，不能用 0/0 反推。取整区间不代表实验测量误差。

**Rounding.** Checking the printed loadings against raw yields and printed TON gives 27 direct matches, six more within half-unit rounding bounds and the two exceptions above. The per-thousand reading fits none of the 35 nonzero cases. Rounding bounds do not measure experimental uncertainty.

# 4　验证结论与边界 / Validation and limits

- **分组保持。** [原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv)和[目标表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/all_targets.csv)按五字段唯一对应。36 个图示产率按印刷精度全部匹配。按[§2.3](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/#sec2.3)高于中位数 42.62771415% 判高，仍为 18 高、18 低。仅作敏感性检查，即便暂用图示负载与 TON 区间相乘反推产率，低组最高上界为 40.16775%（25），高组最低下界为 45.6225%（7）。两处待核例均不跨组。
- **原预测保持。** 30-2 的 22 号实测高，两轮文字均举高例，归档第 [1 轮](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/30/final_output.txt#L176-L212)标低、第 [2 轮](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/30/final_output.txt#L636-L672)标高。整组验证分别为 [16/35、20/35](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/30/Iter_Accuracy_log.txt#L1-L3)。14-9 的 20、21 号两轮均低，仍无法辨别醛基直连与仅共存。第 14 折第 8、9 轮整组验证分别为 [27/35、23/35](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/14/Iter_Accuracy_log.txt#L15-L17)。外层[留出日志](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/loo_out_log.txt#L58-L65)中 20、21、22 依次判低、高、低，只有 20 命中。全 36 折该日志命中 22 次，不能当作单条规则准确率。
- **输入未变。** [选列代码文本](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/rule_selection_o1/Selection_of_iterative_GPT_rules.ipynb#L148-L183)确实读取 Fe_loading 和 modifier/SBU。[30-2 单规则分析](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/direct_rule_generation/accuracies_with_stds/o1_1rule_statistics.py#L125-L157)用原始产率分组，并从数据表读取协变量。[SHAP 分析](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/drawing/SHAP_analysis.ipynb#L53-L54)也区分输入和产率标签。[描述符表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/del_and_exp_features.csv)、原表和目标表的 Fe_loading 全部一致。旧表符号未进入上述输入。逐列核过 22 个归档向量、SHAP 均值和前 20 名次。这里保留归档结果，另见第 6 节的配对重训。
- **不要混用字段。** [表 S8](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=70) 的 Fe 加入量单位是 μmol，Fe_loading 表头没有标出单位。两者数值不同的样本为 2、6、10、21、29、36。修饰比超出舍入差异的是 12、16、19、20、23，15 在 S8 缺值。另有 S7/S8 第 2 项未进 36 行表。以上均保留。把 Fe_loading 数值乘 25 后，36 格中有 35 格按常规四舍五入吻合，仅样本 35 例外。按 400 × 原始产率小数 ÷ Fe_loading 取整，36 个 TON 中有 35 个吻合，仅样本 20 例外。这两种写法来自同一个经验比例，只供排查，不能确认该字段的单位或底物实际用量。

**Yield classes.** All 36 figure yields match the raw data at printed precision. The original median of 42.62771415% still gives 18 high and 18 low. Even if yield were reconstructed from the printed loading and TON intervals, the largest upper bound for the low group is 40.16775% and the smallest lower bound for the high group is 45.6225%. Neither open discrepancy changes class.

**Predictions.** Sample 22 stays high experimentally. Under 30-2, identical high examples in prose accompany a low-to-high flag change in rounds 1 and 2. The full sets score 16/35 and 20/35. For 14-9, 20 and 21 stay low in both rounds and cannot distinguish direct attachment from coexistence. Fold 14 scores 27/35 and 23/35 in rounds 8 and 9. Of the three outer holdouts 20–22 only 20 was correct. The archived log gives 22/36 overall, a whole-model result.

**Inputs.** Feature selection and the single-rule analysis use numerical Fe_loading. The three source tables agree on those values. The local caption error never enters that data path. Archived vectors, SHAP means and list positions were checked against saved files. No upstream code was run. Section 6 separately examines conditional refits.

**Quantities.** S8 reports added Fe in μmol. The model field has no unit in its header. Six numerical differences, five modifier-ratio disagreements and one missing ratio remain open. S7/S8 entry 2 has no modeled row. A diagnostic scale factor of 25 reproduces the printed loading for 35 of 36 rows after rounding, missing 35. Its algebraic counterpart for TON, 400 × yield fraction / raw Fe_loading, misses 20. This shared numerical pattern cannot establish units or a substrate amount.
