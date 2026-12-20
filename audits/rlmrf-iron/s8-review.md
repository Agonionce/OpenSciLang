[返回总览 / Overview](README.md) · [核验说明 / Methods](methods.md)

# 5　补充表 S8 的 11 处差异 / Eleven discrepancies in Table S8

**建议保留两套来源值。** 复查原模型时沿用作者数据文件，转述实验时并列 S8。六处铁数值均无法用末位取整解释，五处修饰比缺少可唯一复算的积分底稿。现有产率分组、已归档的预测、证据等级和待独立复核状态均保留。[第 6 节](refit-section.md)另列改用 S8 后的分数和入选特征。

**Keep both readings.** Use the archived data to interpret the original models and show S8 alongside it when discussing measurements. Rounding cannot explain any of the six Fe gaps on a common scale. The five modifier ratios cannot be uniquely reconstructed from the published spectra. Retain the recorded yield classes, predictions, grades and review states. See [Section 6](refit-section.md) for conditional refits and feature selection.

[11 例逐项对照 / Case ledger](s8-11.csv) · [消解谱读数 / Spectrum readings](s8-spectra.csv) · [原文与矩阵 / Rule links](s8-links.csv) · [32 种修饰比组合 / Ratio scenarios](s8-scenarios.csv)

**来源对齐。** 以 [S7](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=68) 的 CAS、原表结构和逐折样本号对齐 [S8 第 70](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=70)、[71](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71)、[72](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=72) 页。下列斜线左侧是留出折编号，右侧是补充表序号。2025-03-11 的[原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv)、[目标表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/all_targets.csv)、[描述符表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/del_and_exp_features.csv)与后续固定版本逐文件一致。三份表同源。全部 36 行 SBU/mol 和 modifier/SBU 互为倒数，该倒数列不提供新测量。S8 缺修饰比的 15 号未插值。

The first number is the holdout ID and the second is the SI index. The three March 11 files match the later archive byte for byte. Repeated values and reciprocal columns do not supply independent measurements. No S8 value was imputed for sample 15.

## 5.1　铁加入量 / Fe added

S8 标的是 Fe 加入量（μmol），数据字段 Fe_loading 的表头没有单位，图 2b 与[早期负载文件](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/catalyst_loading.csv)表示比例。取另外 30 行作对照，把 S8 加入量除以历史负载小数，所得数值中位数为 400。即便允许每行 ±0.005 μmol，30 行共用系数的交集也只在 **398.519–401.481**。六个疑点各自允许的区间均与它分离。这不排除不同批次、投料与测定量差异或不同底物基准。没有逐例分母和 ICP-OES 原始记录，不能直接改 S8。

S8 gives μmol of Fe added. The data header does not specify a unit, and historical loading is a fraction. The 30 comparison rows allow a common numerical factor of 398.519–401.481 after rounding. None of the six rows fits it. The comparison cannot establish identical batches, quantities or substrate amounts. The last column below holds raw yield fixed and substitutes the S8 amount at scale 400. Its values are diagnostic only.

|样本 / SI|修饰剂 / Modifier|S8 Fe (μmol)|Fe_loading|历史 → 图示 / Load (‱)|图示 TON|若代入 S8 / Implied TON|
|---|---|---:|---:|---|---:|---:|
|[2 / 9](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv#L3)|4-溴甲基苯甲酸 / 4-(bromomethyl)benzoic acid|0.29|0.30|7.50 → 7.5|929|961.09|
|[6 / 14](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv#L7)|辛酸 / Octanoic acid|0.60|0.69|17.25 → 17|398|458.15|
|[10 / 18](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv#L11)|葡萄糖酸 / Gluconic acid|0.65|0.88|22 → 22|299|404.21|
|[21 / 22](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv#L22)|4-甲酰基苯甲酸 / 4-Formylbenzoic acid|0.36|0.45|11.25 → 11|0|0，不能反推 / no inverse|
|[29 / 33](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv#L30)|4-氧代庚二酸 / 4-Oxoheptanedioic acid|0.16|0.17|4.25 → 4.3|107|113.18|
|[36 / 26](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/data.csv#L37)|8-氨基辛酸 / 8-Aminooctanoic acid|0.30|0.20|5 → 5.0|405|269.81|

- **2、29** 各差 0.01。加入量所允许的比例系数分别为 380.00–393.33、364.71–388.24。29 的 [S7](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=69) 和 S8 漏写 4-氧代，按 CAS 502-50-1、C₇H₁₀O₅ 及[图 S68](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=88)画出的链中酮基对齐。
- **6、10、36** 差异较大。36 的 S8 数值比原字段高 50%，方向与其余五行相反。六行不可能靠同一个倍数统一修复。6、10、29 在本目录 22 个完整规则列上均未触发，仍可作为模型输入行。
- **21** 的产率和 TON 都为零，只能用独立于该除法的历史负载和图示值作核对。21 号样本与 S8 第 21 项对应的 20 号是两条不同记录。
- 固定原始产率时，五个非零例均由历史负载复现整数 TON，代入 S8 后均不复现。反过来，固定图中 TON、用 S8 反推产率，六行取或不取 S8 的 64 种组合都不改变原中位数和任何产率标签。高 TON 名单也不变。

The small differences for 2 and 29 exceed rounding. For 29 the CAS, formula and ketone drawing in S68 resolve the truncated name. Sample 36 differs in the opposite direction from the other five and is 50% higher in S8. For 21, zero divided by zero cannot identify loading. Historical loading reproduces all five nonzero TON values. The S8 substitution reproduces none. Holding printed TON fixed instead, all 64 substitution combinations preserve the yield median and all classes. The list above 600 turnovers is unchanged.

## 5.2　修饰剂分子数与 SBU 之比 / Modifier molecules per SBU

图 2b 的五个数均与原表一致。另一条线索是[材料消解方法](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=72)及各谱图。下表最后两列是基于印刷积分的两种条件估算，不能当成作者测量值。S74 的谱在第 91 页，[图注在第 92 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=92)。

Figure 2b agrees with the archived data for all five ratios. The final two columns are conditional estimates from printed digestion spectra. The plot for S74 precedes its caption by one page.

|样本 / SI|修饰剂 / Modifier|S8|图与原表 / Figure and data|谱图与所取峰 / Peaks|首星 / First|全星 / All|
|---|---|---:|---:|---|---:|---:|
|12 / 7|聚醚酸 / 2-[2-(2-Methoxyethoxy)ethoxy]acetic acid|1.6|2.00|[S43](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=75) a, b, c–e, f|1.57|1.47|
|16 / 3|D-色氨酸 / D-Tryptophan|2.4|2.20|[S42](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=75) a, b|2.45|2.35|
|19 / 20|3-巯基丙酸 / 3-Mercaptopropionic acid|2.4|0.65|[S74](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=91) a, b|2.18|1.88|
|20 / 21|5-甲酰基水杨酸 / 5-Formylsalicylic acid|0.6|0.50|[S56](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=82) a+c, b, d|1.07|1.00|
|23 / 25|烟酸 / Nicotinic acid|2.6|2.20|[S60](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=84) a, c|2.41|2.34|

**如何读表。** 按[正文 §2.1–2.2](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/#sec2.1)的理想式，每个 Hf₆ 节点含两个 TPY。根据[图 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/#fig1)和[同类 TPY 配体的结构名称](https://pubmed.ncbi.nlm.nih.gov/33606532/)估计每个 TPY 有 12 个芳香氢。若最左星峰代表每个配体 2 H，则修饰比估算为 4 × 所选修饰剂积分总和 ÷ 所选氢数 ÷ 该峰积分。若所有星峰合计代表 12 H，则系数改用 24，分母用星峰积分总和。这是为检验选峰敏感性提出的两个假设。作者用均三甲苯作内标，未获得逐样本的原始谱、校准量、积分边界及换算工作表。

**How to read the estimates.** Assume two TPY ligands per Hf₆ node. Divide the sum of the chosen modifier integrals by their proton count. Multiply by 4 and divide by the leftmost starred integral if it represents 2 H per TPY. Alternatively multiply by 24 and divide by all starred integrals if those represent 12 H per TPY. These are sensitivity checks. The reported internal standard was mesitylene. The sample-level calibration and raw integration files were not available for this audit.

**对照暴露了局限。** 在修饰比一致或仅有舍入差异的四例中，[1](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=91)、[13](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=76)、[24](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=84) 至少有一种读法接近表值。但 [2 号 S45](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=76) 的首星积分是 1.00，两种估算约 0.67、0.60，均偏离两张表一致的 0.30。因此不能只凭星峰反推精确数值。

**Control check.** For 1, 13 and 24 at least one reading approaches the tabulated ratio. For 2, both readings (0.67 and 0.60) miss the agreed value 0.30. This failure precludes using the estimates as definitive replacements.

- **12**　按 13 个非交换氢合计，两个读数都偏向 S8 的 1.6。醚链峰重叠。 / Both readings favor the lower S8 value, subject to overlap.
- **16**　只取脂肪区。按首星单看 a、b 各得 2.26、2.55，不能精确区分 2.2 与 2.4。 / The aliphatic estimates vary by peak and cannot resolve the two values reliably.
- **19**　差距最大。两个亚甲基各 2 H，首星法分别约 1.94、2.42，均比 0.65 更接近 S8。信号靠近溶剂和内标，优先复查积分和 SBU 分母。 / Largest gap. Both methylene readings favor the higher range. Check solvent and standard overlap before assigning 2.4.
- **20**　取合并的 a、c 及分开的 b、d 后，两种读法都明显高于两表。不能把醛峰的 0.59 积分直接当作 0.6 分子/SBU。此项不参与第 3 节的 TON 反算。 / Neither reading reproduces the two reported ratios. An integral of 0.59 alone does not establish 0.6 molecules/SBU. The separate TON finding stands.
- **23**　a、c 两个 1 H 峰的印刷积分 1.09 和 1.32 按首星分别给出 2.18 和 2.64，正好偏向不同来源。 / The isolated a and c peaks favor different sources. Peak choice alone can reverse the preference.

## 5.3　哪些结论会变 / Sensitivity of the conclusions

**改变的是另一项分组。** [作者划分逻辑](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/test/dataset_splitting.py#L24-L47)按所选目标严格高于中位数判高。按原始修饰比重算，36 个 modifier/SBU_cla 均与[作者目标文件](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/37285fe8d9b6950afedfb96fa87f06f8b6bee02e/agent/data/all_targets.csv)相符。逐一枚举五行取原值或 S8 的 32 种组合，未替换 19 号的 16 种均无变化。其余 16 种都发生下列变化。

|口径 / Scenario|修饰比分界 / Cutoff|19 号 / Sample 19|28 号 / Sample 28|
|---|---:|---|---|
|原数据 / Original|1.45|0.65 低 / Low|1.50 高 / High|
|代入 19，阈值固定 / Replace 19, keep cutoff|1.45（固定）|2.40 高 / High|1.50 高 / High|
|代入 19，重算阈值 / Replace 19, refit cutoff|1.55|2.40 高 / High|1.50 低 / Low|

**28 号的数值没有改动。** 变化来自中位数两侧的值从 1.40、1.50 变为 1.50、1.60。它在 3-2、14-5、32-14 有非零标记，不能由辅助分组变化推导出这些产率规则翻转。**模型输入的顺序可能改变。** 在数值层面同时代入六个 Fe 值或五个修饰比，在 630 对样本中分别有 21 对或 30 对严格逆序（略去相等值，修饰比按小数点后九位比较）。[特征选择](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/rule_selection_o1/Selection_of_iterative_GPT_rules.ipynb#L148-L183)使用这些输入。第 6 节分别检验了准确率、特征入选和 SHAP 排名。

**A different endpoint changes.** In all 16 of 32 scenarios replacing 19, the recomputed modifier/SBU median rises from 1.45 to 1.55. Sample 19 becomes high and unchanged sample 28 becomes low. With a fixed cutoff only 19 moves. These are auxiliary labels. No yield observation changes. Swapping the six Fe values or the five modifier ratios reverses 21 or 30 strict pairwise orderings out of 630, respectively. Section 6 tests the consequences for accuracy, feature selection and SHAP rankings.

**逐条影响。** 六个铁差异样本关联 10 条非零规则，五个修饰比差异样本关联 11 条，其中 7 条重叠。去重后 14 条共 27 个非零格，其中 21 格也存在于对应折选列。另有 5 处点名但列为零，新增 3 条文字关联。合计 17 条涉及这次核查，不能算成 17 条被证实或被否定的猜想。

|范围 / Scope|编号 / Rule IDs|
|---|---|
|仅铁差异有标记 / Fe only|12-6, 24-2, 30-2|
|两类均有标记 / Both|8-5, 10-8, 11-3, 12-4, 14-9, 29-9, 32-14|
|仅修饰比有标记 / Ratio only|3-2, 10-7, 19-4, 19-5|
|仅原文点名 / Named only|1-15, 3-1, 23-6|
|无上述直接关联 / Neither|7-2, 8-7, 10-2, 12-1, 14-5|

最值得保留的是 19 号反例。3-巯基丙酸实测 68.86%，仍为高产。[19-5](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/19/best_rules.txt#L11) 的[完整测试列](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/19/best_test_matrix.csv#L1-L2)标低，但[入选列](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/19/best_selected_test_mtx.csv#L1-L2)只有 1、4、6，均为零。[23-6](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/23/best_rules.txt#L18-L20) 把 19 列为高产例，原列却为零。[1-15](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/1/best_rules.txt#L197-L207) 把它用作脂肪族对照。11 例在各自留出折共判对 6 例，这不是单条规则准确率。

Ten rules have nonzero flags among the Fe cases and eleven among the modifier cases. Seven overlap. Across 14 distinct rules there are 27 nonzero cells, of which 21 occur in the selected columns. Five further named examples have zero flags, adding three rules. The scope is 17 of 22 rules. Sample 19 remains a high-yield exception to 19-5. Its low flag was absent from the selected test columns. Rule 23-6 names it as high without firing. Rule 1-15 uses it as an aliphatic contrast. Six correct predictions across the eleven holdouts measure whole models only.
