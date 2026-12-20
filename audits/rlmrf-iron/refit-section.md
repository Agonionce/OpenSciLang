[返回总览 / Overview](README.md) · [核验说明 / Methods](methods.md)

# 6　S8 替换后的配对重训 / Paired refits with S8 values

**结论。** 把 11 处争议值全部按 S8 代入，单规则模型的产率分类准确率由 **82.56% 降到 76.89%**，下降 **5.67 个百分点**。50 个种子下每次都少判对 1 至 3 个样本。损失都来自 **22、24、25 号**。19、28 号的产率预测始终正确。换组发生在修饰比上。原目录中 22 条同源猜想保留原命题、证据等级和待独立复核状态。

**Finding.** Substituting all eleven disputed S8 entries reduced single-rule yield accuracy from **82.56% to 76.89%** (−5.67 percentage points). Each of the 50 seeds lost one to three correct calls, all on **22, 24 and 25**. Yield predictions for 19 and 28 stayed correct. Their class swap concerns modifier/SBU. Retain the claims, evidence grades and unreviewed status of all 22 related entries.

[11 项单独替换与撤回 / Individual changes](refit/changes-11.csv) · [配对准确率 / Accuracy](refit/accuracy.csv) · [逐样本 / Samples](refit/samples.csv) · [22 条规则 / Catalog](refit/catalog-22.csv) · [核验说明 / Methods](methods.md)

## 6.1　替换边界 / What changed

以[数据原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/data.csv)的 36 行为准，按 SMILES 回接各折冻结的规则值。O 为归档。F 仅代入 2、6、10、21、29、36 号铁加入量。M 仅代入 12、16、19、20、23 号修饰比。R19 只改 19 号的 0.65 → 2.40。S 为 F 和 M 合用。except19 在 S 中撤回 19 号。沿用第 5 节的逐项读数。保留 15 号原值，不填补 S8 缺列，也不从争议数值反推产率、Fe/Hf 或 TON。

O uses the 36 archived rows, joined by SMILES to each fold’s frozen rule values. F changes only Fe for 2, 6, 10, 21, 29 and 36. M changes only modifier/SBU for 12, 16, 19, 20 and 23. R19 changes only the ratio of 19 from 0.65 to 2.40. S applies both F and M. The except19 run reverses only 19 in S. We retained the archive value for 15 and did not infer yield, Fe/Hf or TON from disputed values.

**条件性。** 这里假定 S8 的 μmol 数字可直接代入未标单位的 Fe_loading，并将 5 个修饰比按表值读入。两套来源仍存分歧。本次没有重新生成语言模型规则，也没有新增测量。产率阈值沿用全体 36 例的中位数 42.62771415%，严格高于才判高，18 高、18 低。各次重训用相同样本顺序和配对种子。

**Conditional interpretation.** The experiment assumes numerical comparability of S8 Fe amounts in μmol with the unlabeled Fe_loading field, and takes the five S8 ratios at face value. The source conflict remains open. No new measurements or language-model rules were generated. Yield above the full-sample median of 42.62771415% is high. The same 18 high and 18 low outcomes, sample order and paired seeds were used throughout the yield fits.

## 6.2　产率准确率 / Yield accuracy

[单规则统计方法](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/direct_rule_generation/accuracies_with_stds/o1_1rule_statistics.py#L155-L199)用 Fe_loading、modifier/SBU、30-2 三列。每个种子留一法训练 36 次，随机森林 500 棵树，深度上限 3，分裂时考虑所有列。表中 ± 为 50 个种子的总体标准差，差值用未舍入分数计算。1,800 次判定反复使用同一批 36 个样本，不能作为 1,800 份独立实验证据。

The [single-rule model](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/direct_rule_generation/accuracies_with_stds/o1_1rule_statistics.txt) uses Fe_loading, modifier/SBU and 30-2. Each seed has 36 leave-one-out fits, with 500 trees, depth capped at three and all features available at each split. Values after ± are population SDs across seeds. Deltas use unrounded scores. The 1,800 decisions reuse the same 36 observations.

|输入 / Inputs|准确率 / Accuracy ± SD|相对 O / Δ pp|正确 / 1,800|出现翻转的样本 / Any flip vs O|
|---|---:|---:|---:|---|
|O|82.56 ± 1.25%|0.00|1486|—|
|R19|82.17 ± 1.37%|−0.39|1479|25|
|M|82.17 ± 1.37%|−0.39|1479|25|
|F|76.94 ± 1.27%|−5.61|1385|22, 24, 25|
|except19|76.89 ± 1.30%|−5.67|1384|22, 24, 25|
|S|76.89 ± 1.30%|−5.67|1384|22, 24, 25|

**定位失分。** 只改 19 号时，7 个种子把 25 号从低产误判成高产。其余 10 项已代入时再加 19 号，22 号有 2 次改对、2 次改错，净分不变。只改 21 号 Fe（0.45 → 0.36）影响最大，准确率为 78.17%。在 S 中单独撤回它，准确率回到 79.94%，24 号的 50 次错误全部恢复。只改 10 号会使 22 号的正确数从 48 降至 24。仅改 2、21 或 36 中任一项都会影响 25 号。各项作用重叠，不能相加。

**Attribution.** Changing 19 alone turned seven correct low-yield calls on 25 into errors. Adding 19 last corrected two calls on 22 and spoiled two others. The largest single change was Fe for 21 (0.45 → 0.36), giving 78.17% accuracy. Undoing only that edit in S restored 79.94% and all 50 correct calls on 24. Changing only 10 cut correct calls on 22 from 48 to 24. Individual changes to 2, 21 or 36 each affected 25. These effects overlap and are nonadditive.

|样本 / ID|实测产率 / Yield|平均高产概率 O → S / Mean P(high)|正确种子 O → S / Correct out of 50|
|---|---:|---:|---:|
|19|68.86%|0.8887 → 0.9733|50 → 50|
|28|4.91%|0.1193 → 0.1113|50 → 50|
|22|64.55%|0.5508 → 0.5093|48 → 34|
|24|26.95%|0.3752 → 0.6863|50 → 0|
|25|39.61%|0.4860 → 0.6191|38 → 0|

**对照。** 只用 Fe 和修饰比的本地对照由 72.44% 到 73.06%，加 30-2 的表观增益从 10.11 缩至 3.83 个百分点。作者的[三项实验变量模型](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/direct_rule_generation/accuracies_with_stds/exp_statistics.py#L40-L53)另含 Fe/Hf，71.28% → 69.50%。[固定原前四条规则](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/direct_rule_generation/accuracies_with_stds/o1_4rules_statistics.py#L155-L169)的深度 4 模型为 80.94% → 77.78%。S 下按重筛榜改用 30-2、24-2、19-5、1-15 也得 77.78%。沿用原选列只重排再取前四条得到 76.67%。模型优劣顺序对输入和规则组合敏感。

**Controls.** A local two-input Fe and ratio model moved from 72.44% to 73.06%. The apparent gain from adding 30-2 shrank from 10.11 to 3.83 points. The published three-variable specification including Fe/Hf moved from 71.28% to 69.50%. The depth-four model with the original four leading rules moved from 80.94% to 77.78%. The S refit with reselected leaders 30-2, 24-2, 19-5 and 1-15 also scored 77.78%. Reranking the frozen selection and using its top four gave 76.67%. The ordering of models depends on both inputs and rule choice.

## 6.3　19、28 号换组 / The class swap

19 号的修饰比从 0.65 改到 2.40。固定原阈值 1.45 时，只有 19 号从低变高。重算全表中位数为 1.55 后，数值仍为 1.50 的 28 号由高变低。最终产率模型输入的是**连续修饰比**。只改辅助标签不会改变该模型的任何输入、训练标签或预测。19 号的数值变化可以改变树的分裂，28 号在产率模型中的输入没有变。

Replacing 0.65 with 2.40 moves 19 from low to high at the original 1.45 cutoff. Recomputing the median at 1.55 moves 28 from high to low despite its unchanged 1.50 ratio. The yield model consumes the **continuous ratio**. Editing auxiliary labels alone leaves its inputs, training targets and predictions intact. The numerical change for 19 can alter tree splits. The inputs for 28 are unchanged.

**另设本地辅助检验。** [归档目标表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/agent/data/all_targets.csv)有修饰比分组。此处另用 Fe 和 5 个分子描述符预测该分组，排除比值本身、SBU/mol、产率和语言模型规则。模型参数和配对方式同单规则模型。每列分别重训，下表给出 50 个种子的平均准确率。这是本地敏感性对照，不属于论文报告的产率成绩。

**Local auxiliary test.** The target file includes a ratio class. We predicted it separately from Fe plus five molecular descriptors, excluding the ratio, SBU/mol, yield and generated rules. Each column uses a fresh fit with the same forest settings and paired seeds. These are exploratory mean accuracies for the ratio task only.

|辅助输入 / Predictors|原分组 / Original|仅 19 换组 / 19 only|19、28 换组 / Both|
|---|---:|---:|---:|
|原 Fe + 结构 / Archived Fe + structure|54.72%|56.33%|61.44%|
|S8 Fe + 结构 / S8 Fe + structure|55.72%|56.44%|56.94%|
|只用结构 / Structure only|64.50%|62.22%|64.22%|

**把换标签和重训拆开。** 固定 S8 Fe，用旧预测直接对新标签打分，从 55.72% 到 56.50%。再以新标签重训，到 56.94%，重训本身只增加 0.44 个百分点。两次换组前后，其余 34 例平均都判对 19.20 例。最终 19 号判高 50/50，28 号判高 35/50，后者按新标签仅 15/50 正确。若保留原 Fe，单换标签已把 54.72% 提至 60.28%，再训练才到 61.44%。只用结构时方向相反。分数依赖输入和判分口径，无法据此裁定哪套比值正确。

**Rescoring versus refitting.** Holding S8 Fe fixed, scoring the old predictions against the new labels raised accuracy from 55.72% to 56.50%. Refitting raised it a further 0.44 points to 56.94%. The other 34 samples averaged 19.20 hits both before and after the swap. With both edits, 19 was called high 50/50 times and 28 high 35/50 times, giving only 15/50 correct calls for 28. With archived Fe, rescoring alone raised 54.72% to 60.28%, then refitting reached 61.44%. The structure-only change went the other way. These scores cannot settle which measurement is correct. [逐步拆分 / Decomposition](refit/relabel.csv)

## 6.4　两种 SHAP 排名 / Two SHAP rankings

**最终产率模型的三个输入。** 按[作图程序](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/drawing/SHAP_analysis.ipynb#L765-L817)用种子 42，对 36 个留出样本计算高产类别的平均绝对 SHAP 值。Fe 一直居首。只改 19 号就能使另两列换位。

**Three final predictors.** Following the plotting analysis, we averaged the absolute high-class SHAP values across the 36 held-out samples at seed 42. Fe remained first. Changing 19 alone swapped the other two positions.

|输入 / Inputs|Fe_loading|modifier/SBU|30-2|修饰比排在 30-2 之前 / Ratio ahead across 50 seeds|
|---|---:|---:|---:|---:|
|O|0.29479|0.05255|0.05335|47/50|
|R19|0.28662|0.05897|0.05352|50/50|
|S|0.29887|0.07287|0.04802|50/50|

另用准确率试验的 50 个种子复算。原表已有 47 次修饰比居第二，单一种子的换位不能概括全体。种子 42 下，19 号修饰比的局部贡献从 −0.0526 转为 +0.1151，28 号从 +0.0023 转为 −0.0317，两者分类均不变。24 号 Fe 贡献从 +0.0405 变为 +0.2294，同时 30-2 的负贡献减弱，预测转向高产。

Across the 50 accuracy seeds, the ratio was already second in 47 original runs. The seed-42 reversal is seed-sensitive. At seed 42, the local ratio contribution moved from −0.0526 to +0.1151 for 19 and from +0.0023 to −0.0317 for 28, without flipping either prediction. For 24, Fe’s contribution rose from +0.0405 to +0.2294 and the negative contribution of 30-2 weakened, shifting the call to high. [局部贡献 / Local values](refit/local-shap.csv) · [50 种子 / Seed check](refit/final-50.csv)

**候选规则榜。** 依[作者筛选与排序口径](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/rule_selection_o1/Selection_of_iterative_GPT_rules.ipynb#L148-L232)，在各折 35 个训练样本上用分层五折计算高产类别的带符号 SHAP 均值，再[取均值的绝对值](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/rule_selection_o1/Selection_of_iterative_GPT_rules.ipynb#L300-L324)，去掉两个数值变量。榜单按折和列编号，重复编码也各占一位。先固定原选列重算，再从 541 个归档规则列按折重做递归消除交叉验证（RFECV）。以并列重要性按原列顺序淘汰的结果为主，它能重现原 36 折选列和 154 个均值。

**Rule leaderboard.** The selection notebook averages signed high-class SHAP values from stratified five-fold predictions on each fold’s 35 training rows, then ranks by the absolute value of that mean and excludes the two numeric features. Fold-specific columns occupy separate positions even when their encodings coincide. We refit the archived selection first, then reran RFECV within each fold using the 541 frozen rule columns in total. Breaking equal-importance ties in original column order recovered every original selection and all 154 means. We use it for the main reselection comparison.

|情景 / Run|入榜规则列 / Ranked columns|与原前 20 重合 / Top-20 overlap|前四 / First four|
|---|---:|---:|---|
|归档复现 / O|83|20|30-2, 29-9, 24-2, 1-15|
|S 固定选列 / S frozen|83|17|30-2, 24-2, 29-9, 12-6|
|仅改 19 重筛 / R19 reselected|124|14|30-2, 29-9, 24-2, 1-15|
|撤回 19 重筛 / except19 reselected|81|12|30-2, 24-2, 2-14.1, 12-6|
|S 重筛 / S reselected|127|12|30-2, 24-2, 19-5, 1-15|

S 重筛时 24/36 折改变选列。原榜有 18 条目录记录，固定选列后仍有 15 条在前 20，重筛后有 10 条。**并列敏感性。** 本地默认排序在原数据第 24 折选 16 列，归档选 3 列。用公开 RFECV 接口复查，595 个内部判定都与本地默认计算一致。改并列顺序即可复现原榜，无法据此确定作者环境。S 下两种并列处理给出的前 20 成员相同，顺序略变，第四名分别为 1-15 和 12-6。32-14 在两种方式下为第 30 和 63，均在前 20 之外。

Reselection changed 24 of 36 folds under S. Of the 18 catalog entries on the original leaderboard, 15 remained in the frozen top 20 and 10 after reselection. **Tie sensitivity.** Local default sorting chose 16 columns in original fold 24 versus three archived. The public RFECV interface agreed with all 595 internal default decisions. A tie-order change sufficed to reproduce the archive, but the authors’ environment remains unknown. Both tie treatments yielded the same S top-20 membership. Fourth place differed between 1-15 and 12-6. Rule 32-14 ranked 30th or 63rd, outside both lists. [各榜 / Lists](refit/ranking.csv) · [逐折 / Folds](refit/folds.csv) · [SHAP 明细 / Values](refit/shap-detail.csv)

## 6.5　对已有猜想的影响 / Consequences for existing claims

表中为规则榜名次，— 表示该折未选中。数值变化会改变模型解释，不能直接用来判定机理。 / Ranks refer to the rule leaderboard. A dash marks a feature omitted by selection. A change in attribution cannot establish a mechanism.

|规则 / Rule|原榜 / O|S 固定 / Frozen|S 重筛 / Reselected|证据解读 / Reading|
|---|---:|---:|---:|---|
|30-2|1|1|1|仍居首，22 号的低产标记与高产观测抵触。 / Still first. Its low flag on 22 conflicts with observed high yield.|
|29-9|2|3|—|第 29 折只留两项数值变量。原羟基适用范围争议仍在。 / Fold 29 kept only numeric features. The hydroxyl scope dispute remains.|
|24-2|3|2|2|第 24 折评分排除了 24 号。 / Its score excludes sample 24.|
|19-5|9|5|3|19 号仍是反向实例。 / Sample 19 remains discordant.|
|1-15 / 23-6|4 / 11|6 / 9|4 / 9|两列完全相同，19 号文字点名但编码为零。 / Identical vectors. Both name 19 but encode zero.|
|3-2|15|14|—|28 号低产标记仍与观测一致。 / The low flag for 28 still agrees.|
|14-5|6|10|31|28 号方向仍一致，酰胺的因果解释未定。 / The flag agrees for 28. Amide causality is unresolved.|
|32-14|19|15|30|28 号方向仍一致，名次对并列处理敏感。 / Agreement for 28 persists. Rank is tie-sensitive.|
|14-9|14|16|—|直连与共存的区别仍须独立检验。 / Direct attachment versus coexistence remains unresolved.|

**19-5 的名次为何上升。** 19 号是第 19 折留出样本。只改它时，19-5 的均值仍为 0.013734，重筛名次却从 9 变 7。其他十项已替换时，加不加 19 号均为 0.014485，名次从 5 变 3。这两次都是其他列改变了排序。该列在 36 例中仅有 3 个非零标记，其中 2 个方向相符，19 号为 −1 而实测高产。原先语言模型迭代阶段的选列矩阵未保留该列，后续 SHAP 筛选才包含它。19 号留出观察和第 19 折的训练归因须分开读。

**Why 19-5 moved up.** Fold 19 excludes sample 19. Changing only 19 leaves the mean of 19-5 at 0.013734 while its reselected rank moves from 9 to 7. With the other ten edits already in place, its mean stays at 0.014485 while its rank moves from 5 to 3. Other columns drove both moves. Of its three nonzero flags, two agree with yield. The −1 flag on 19 conflicts with high yield. The earlier iterative model’s selected matrix omitted 19-5. The later SHAP stage included it. Its training attribution does not evaluate the held-out observation.

**验证边界。** 三个涉及 28 号的低产标记不随修饰比分组改变。已冻结的 22 列和实测产率标签均未变化，逐例方向一致数完全相同。重筛使 8 条原目录前 20 记录退出榜单，可在来源注释中标明其入选依赖原输入。保留 18 条模型特征入选、2 条 SHAP 记录和 2 条已编码的历史来源等级。其他 30 条来自不同研究。本次不改 52 条记录中的任何验证状态。

**Validation boundary.** The three low flags for 28 survive the auxiliary label swap. All 22 frozen vectors and observed yield classes are unchanged, so their sample-level directional agreements are identical. Eight original catalog entries left the reselected top 20. Their original selection can be annotated as input-sensitive. Preserve the historical grades of 18 selected features, two SHAP records and two encoded rules. The other 30 entries concern different studies. No review status changes across the 52 entries.

规则发现和全局排名已利用这批数据。留一准确率没有把发现、筛选和评估全过程嵌套隔离。36 个样本、重复编码和多种入选路径都限制了外推。作者另一套逐折迭代日志中的 22/36 命中沿用原记录。这里的重训不能更新该日志，也无法替代独立实验。 / Rule discovery and global ranking used this dataset. Leave-one-out accuracy does not nest the entire discovery and selection process. The 36 samples, repeated encodings and alternative selection paths limit generalization. The earlier iterative log’s 22/36 hits remain a separate historical result. These refits neither update that log nor supply independent experimental confirmation.

[原论文 / Article](https://pubs.acs.org/doi/10.1021/acscentsci.5c00561) · [原表与 S8 对照 / Source readings](s8-11.csv) · [原选列与文字 / Earlier matrices and text](s8-links.csv)
