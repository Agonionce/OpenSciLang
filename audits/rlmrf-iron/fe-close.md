[返回总览 / Overview](README.md) · [核验说明 / Methods](methods.md)

# 9　6 号与 29 号，六处铁量复核汇总 / Samples 6 and 29 and the six Fe discrepancies

**建议。** 复现模型、解释图 2b 时，6 号沿用 **0.69**，29 号沿用 **0.17**。按 S8 引用加入量时保留 **0.60 和 0.16 μmol**。前两者更符合已发表的负载、产率和周转数。6 号有较宽的数值分隔。29 号需要结合图示负载和未取整产率判断。实际投料仍缺少同批记录，暂不认定哪一张表存在笔误。

**Recommendation.** Use **0.69** for 6 and **0.17** for 29 to reproduce the model and interpret Figure 2b. Preserve **0.60 and 0.16 μmol** when quoting S8. The archive agrees better with the reported loading, yield and turnover number. The gap is wider for 6. The smaller discrepancy for 29 requires checking the printed loading and unrounded yield. The physical charge remains unresolved without matched batch records.

[六例区间 / Six checks](six.csv) · [36 行输入 / Inputs](measurements.csv) · [逐种子概率 / Paired probabilities](probabilities.csv) · [模型对照 / Models](fe-close/model-contrasts.csv) · [22 条规则 / Rules](fe-close/rule-ranks.csv) · [筛选对照 / Selection](fe-close/selection.csv) · [逐样本 / By sample](fe-close/sample-results.csv) · [树路径 / Tree paths](fe-close/tree-examples.csv)

## 9.1　原始编号与名称 / Identifiers and names

|样本 / ID|化合物 / Modifier|原始记录 / Original records|图 2b 行列 / Cell|产率、负载、TON / Yield, loading, TON|
|---|---|---|---|---|
|6|辛酸 / Octanoic acid, CAS 124-07-2|[S7 #14](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=68) · [S8 #14](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71) · [S50](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=79) · [原表第 7 行](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv#L7)|1 / 4|69%, 17‱, 398|
|29|4-氧代庚二酸 / 4-Oxoheptanedioic acid, CAS 502-50-1|[S7 #33](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=69) · [S8 #33](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=72) · [S68](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=88) · [原表第 30 行](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv#L30)|6 / 4|4.5%, 4.3‱, 107|

**29 号的名称也需勘误。** S7、S8 和 S68 图题写作 “Heptanedioic acid”，省略了 4 位酮基。[图 2b](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=4)和 S68 的结构均画出该羰基，S7 给出 C₇H₁₀O₅ 和 CAS 502-50-1，与[早期样本名称](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data_yield.csv#L30)、SMILES 及 [PubChem CID 95084](https://pubchem.ncbi.nlm.nih.gov/compound/95084)一致。[未取代庚二酸](https://pubchem.ncbi.nlm.nih.gov/compound/385)是 C₇H₁₂O₄。检索时建议同时保留原文写法和规范名称。该名称问题不要求重编码已有结构。

**Name discrepancy for 29.** S7, S8 and the S68 caption say “Heptanedioic acid” and omit the 4-oxo group. Figure 2b and the S68 drawing show the ketone. The formula C₇H₁₀O₅, CAS number, early name, SMILES and PubChem record agree. Unsubstituted heptanedioic acid has formula C₇H₁₂O₄. Preserve the printed name for lookup and use the oxo name for identification. The archived structure already includes the ketone.

## 9.2　不依赖准确率的计量核算 / Measurement checks independent of accuracy

按[最早的历史负载](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv)与[原始产率](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv)计算，TON 等于产率小数除以负载小数，这一步无需先假定底物用量。将铁量和负载相互换算时再使用 30 个对照样本支持的共同基准 398.519–401.481 μmol。表中反算中心值取 400。原表 Fe_loading 未标单位，文件与图示可能源自同一计算。

The early fractional yield divided by the historical loading fraction gives TON without first assuming a substrate amount. Converting between Fe and loading then uses the 398.519–401.481 μmol scale supported by 30 controls, centered at 400. The model column lacks a unit. The files and figure may share calculations.

|样本 / ID|原始产率小数 / Yield|历史负载 / Fraction|原表、S8 / Archive, S8|由产率和图示 TON 反算 / Implied μmol|原表、S8 各自给出 TON / TON at 400|
|---|---:|---:|---|---:|---|
|6|0.687228122|[0.001725](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv#L7)|0.69 / 0.60|0.69068|398.39 / 458.15|
|29|0.045271477|[0.000425](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv#L30)|0.17 / 0.16|0.16924|106.52 / 113.18|

- **6 号。** 17.25‱ 可显示为 17‱，S8 对应 15‱。只用图示 69% 和 398，各容许末位半单位误差，铁量区间约 0.68503–0.70196 μmol，与 0.595–0.605 分离。沿用历史负载同时接受 S8 需要约 347.83 μmol 的分母。 / **6.** The archival 17.25‱ rounds to 17‱. S8 gives 15‱. Printed yield and TON with half-unit tolerances imply about 0.68503–0.70196 μmol, clear of the S8 band. S8 at the historical fraction would require a denominator near 347.83 μmol.
- **29 号。** 图示 4.5% 的容差是 ±0.05 个百分点。仅此读数与整数 TON 给出的区间约 0.164968–0.171525 μmol，和 S8 的 0.155–0.165 仍有约 0.000032 μmol 重叠。换用另外两组读数可以缩小范围。用原始产率和 TON 得 0.167828–0.170663。单用图示负载 4.3‱ 的取整范围得 0.169370–0.174644。两者均容纳 0.17 且排除 S8 区间。若实际分母不同，0.16 与历史负载对应约 376.47 μmol。 / **29.** The printed 4.5% allows ±0.05 percentage point. Its TON interval gives 0.164968–0.171525 μmol, overlapping the S8 band by about 0.000032 μmol. The unrounded yield plus TON narrows this to 0.167828–0.170663. Using only the printed loading gives 0.169370–0.174644. Each admits 0.17 and excludes the S8 band. With a different denominator, 0.16 and the historical loading would imply about 376.47 μmol.

两个样本的 Fe/Hf 均只提供比例。S50、S68 是修饰剂消解核磁谱。要确认绝对铁量，还需同批 ICP-OES 中 Fe 和 Hf 的定量、稀释和称样记录、反应分母及样本批号。 / Neither Fe/Hf ratio fixes an absolute amount. S50 and S68 concern digested modifiers. A determination requires matched Fe and Hf quantification, dilution and sample mass records, reaction denominator and batch identifiers.

## 9.3　预测、排名和验证 / Predictions, ranks and validation

先在原表上只改 6、只改 29、两项全改。再从其余九项已按 S8 替换的背景重复这三种对照。每种规格均以相同 50 个种子逐一留出 36 个样本。每个背景内，三种模型的每次分类都与各自基线一致。表格两列的差异来自其余九项。

We changed 6 alone, 29 alone and both together on two backgrounds, the archive and the other nine S8 edits. Each specification used the same 50 seeds and 36 leave-one-out queries. Every class prediction matched its own background for all three models. The two columns differ because of the other nine edits.

|产率模型 / Yield model|原表背景 / Archived background|其余九项采用 S8 / Other nine applied|
|---|---:|---:|
|Fe、修饰比、30-2 / Single rule|1,486 / 1,800 · 82.56%|1,384 / 1,800 · 76.89%|
|原榜前四规则加 Fe 与修饰比 / Original top four + Fe and ratio|1,457 / 1,800 · 80.94%|1,400 / 1,800 · 77.78%|
|Fe、修饰比、Fe/Hf / Experimental inputs|1,283 / 1,800 · 71.28%|1,251 / 1,800 · 69.50%|

**6 号只改变部分概率。** 原表单规则模型中，1,800 次预测有 83 次概率变化，仅涉及 6 和 8。6 号自身平均高产概率 0.99327 → 0.99178，留出它时只有测试值变化。8 号为 0.97091 → 0.98485，留出它时 6 号在训练集内。以种子 3582 的第 308 棵树为例，Fe 分界从 0.55 移至 0.525，8 号的 0.54 改走另一侧。两例仍各 50 次判高。29 号在单规则模型中的平均高产概率保持 0.03971，50 次均判低。单改 29 号，三种规格均未出现可测的概率变化。

**6 changes some probabilities.** On the archived background, 83 of 1,800 single-rule probabilities changed, confined to 6 and 8. The average for 6 went from 0.99327 to 0.99178 as only its held-out value changed. For 8 it rose from 0.97091 to 0.98485 with 6 in training. Tree 308 of seed 3582 moved its Fe cutoff from 0.55 to 0.525 across the unchanged 0.54 of 8. Both samples stayed high on every seed. Sample 29 remained low on all seeds with mean high probability 0.03971. Changing 29 alone produced no measurable probability change in the three specifications.

**对 22、24、25 号的复核。** 复用第 7 节的 128 种组合。对每个留出样本，6 和 29 各自在 64 种背景、每种 50 个种子下配对，单规则预测概率和分类均相同。因此两项均不能解释先前这三个样本的失分。 / **Rechecking 22, 24 and 25.** In the 128-case grid of Section 7, toggling either 6 or 29 across 64 backgrounds and 50 seeds per query left both probabilities and classes identical. Neither edit explains the earlier losses on these three samples.

**重筛与 SHAP。** 沿用第 6 节按原列顺序处理并列的重要性。各背景内 36 折均保留原选列，前 20 成员不变。原表上改 6 号或同时改两项时，3-1 从第 13 升至第 12，10-8 从第 12 降至第 13。单改 29 号时前 20 顺序不变。其余九项已代入时，重筛榜第 7、8 名的 8-8.1 和 12-12.1 因 6 号互换。30-2 一直居首。单规则留出概率与按折在训练集内重算的 SHAP 均值来自不同拟合。

**Reselection and SHAP.** Using Section 6’s stable tie order, every within-background comparison retained the selected columns in all 36 folds and the same top-20 members. On the archived background, changing 6 or both moved 3-1 up from 13 to 12 and 10-8 down from 12 to 13. The 29-only edit kept the top 20 in order. With the other nine edits already applied, 8-8.1 and 12-12.1 exchanged seventh and eighth place after changing 6 in the reselected list. Rule 30-2 remained first. Within-fold SHAP values and single-rule held-out probabilities come from different fits.

**规则适用范围。** 两例在 22 个目录规则的冻结列中都是零。[第 12 折规则 5 与 6](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/12/best_rules.txt#L19-L25)将辛酸列在无额外极性基团的规则 5。目录收录的是 12-6。29 号虽含酮基和两个羧基，但[该列编码](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/12/best_rule_code.txt#L105-L124)要求连续六个亚甲基和特定极性模式。29 号不具备这段连续链。零标记不能用作对文字命题的反证或验证。另一个未收录的[第 30 折规则 8](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/30/best_rules.txt#L93-L98)点名了 29 号，不应归给 30-2。

**Rule scope.** Both samples have zero flags in all 22 frozen catalog columns. Fold 12 cites octanoic acid under Rule 5. The catalog uses Rule 6. Sample 29 has a ketone and two carboxyl groups but lacks the six consecutive methylene groups required by the encoded pattern. A zero flag supplies no directional test of the verbal claim. A separate uncataloged Rule 8 in fold 30 names 29. That mention does not belong to 30-2.

## 9.4　六例合看 / Overall decision

六个模型输入都保留早期原值。五个非零例同时符合历史负载和取整后的 TON。21 号因 0/0 只能依赖负载与来源链。第 6 节全部代入后下降的 5.67 个百分点仍需按背景解释，不能把各例的影响相加。样本很少，模型发现规则、选列和评估使用同一批观测。本次保留 22 条同源猜想的原命题、来源等级和待独立复核状态。

Retain all six archived inputs for replay. Five nonzero cases match both historical loading and rounded TON. Sample 21 has no inverse at 0/0 and relies on the loading record. The 5.67-point decline under all edits is context-dependent. Individual effects cannot be added. The small dataset was reused for discovery, selection and evaluation. All 22 claims keep their original wording, historical evidence grades and unreviewed status.
