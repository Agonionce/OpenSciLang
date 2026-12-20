[返回总览 / Overview](README.md) · [核验说明 / Methods](methods.md)

# 8　10、2、36 号铁加入量与 21 号的交互 / Fe amounts for 10, 2 and 36 and interactions with 21

**判定。** 复现模型及解释图 2b 时，10、2、36 号分别保留 **0.88、0.30、0.20**。其中 10 和 36 的数值冲突较大。2 号只差 0.01，图示负载和 TON 仍支持原表，但 Fe/Hf 留下一条需要追查的线索。逐字引用 S8 时保留 **0.65、0.29、0.30 μmol**，并列标注分歧。实际加入量有待同批次计量记录裁定。

**Verdict.** Use **0.88, 0.30 and 0.20** for 10, 2 and 36 respectively when reproducing the model or interpreting Figure 2b. The discrepancies are larger for 10 and 36. For 2, the difference is just 0.01. Both the plotted loading and TON favor the archive, with a numerical clue from Fe/Hf still open. Preserve **0.65, 0.29 and 0.30 μmol** when quoting S8 and flag the discrepancy. Actual amounts require matched batch records.

[铁量与区间 / Amounts](fe-interactions/amounts.csv) · [逐组对照 / Paired outputs](fe-interactions/endpoints.csv) · [树路径 / Tree examples](fe-interactions/examples.csv) · [核验说明 / Methods](methods.md)

## 8.1　先核对分子和分母 / Checking identities and denominators

以 CAS、结构和 SMILES 对齐[作者最早公开原表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv)、[历史负载](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv)和[原论文图 2b](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=4)。表 S7 在[第 68 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=68)和[第 69 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=69)给出名称及 CAS。三例都在 [S8 第 71 页](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=71)。消解核磁谱可核身份与修饰剂，不直接测量 Fe。这里的模型号从 1 开始，表头另占 CSV 第一行。

CAS, structure and SMILES align the earliest data, historical loading and Figure 2b. Table S7 identifies the compounds. All three S8 entries are on page 71. Digestion NMR helps identify the modifiers. It does not quantify the Fe dose. Model sample numbers start at one, and the CSV includes a header.

|模型号与化合物 / Sample and modifier|CAS|S7、S8 / NMR|图 2b 行列 / Cell|原表 Fe / Archive|S8 μmol|历史负载 → 图示 / Fraction in ‱ → print|
|---|---|---|---|---:|---:|---:|
|[10](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv#L11) 葡萄糖酸 / Gluconic acid|526-95-4|18 / [S54](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=81)|2 / 3|0.88|0.65|[22 → 22](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv#L11)|
|[2](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv#L3) 4-溴甲基苯甲酸 / 4-(Bromomethyl)benzoic acid|6232-88-8|9 / [S45](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=77)|1 / 2|0.30|0.29|[7.5 → 7.5](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv#L3)|
|[36](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/data.csv#L37) 8-氨基辛酸 / 8-Aminooctanoic acid|1002-57-9|26 / [S61](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/oc5c00561_si_001.pdf#page=85)|5 / 1|0.20|0.30|[5.0 → 5.0](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/c3321d8633b252cddac5e8f4ae85cf1c400f70b2/agent/data/catalyst_loading.csv#L37)|

**两种核算。** 先用原始产率小数乘以假定基准 400 μmol，再除以图中 TON。另做一次宽松检查，只读图上的产率和 TON，分别容许 ±0.5 个百分点及 ±0.5，分母放宽到第 5 节其他 30 行允许的 398.519–401.481 μmol。36 号格内写作“20”，按图注的百分数口径处理。区间列按末位向外取整。两种核算都以 TON、产率和负载使用同一计量基准为前提。

**Two checks.** First multiply the archived fractional yield by the assumed 400 μmol basis and divide by printed TON. Then use only the printed yields and TONs with ±0.5 percentage point and ±0.5 rounding allowances, respectively, and the 398.519–401.481 μmol scale from the 30 comparison rows in Section 5. The bare “20” for 36 follows the figure caption’s percent convention. Bounds are rounded outward. Both checks assume compatible definitions of TON, yield and loading.

|样本 / ID|图示产率、TON / Print|反算 Fe / Implied μmol|仅图示与共同基准 / Figure + scale, μmol|S8 末位范围 / S8 band, μmol|原表、S8 各自推得的 TON / Implied TON|
|---|---|---:|---|---|---|
|10|66%, 299|0.87872|0.8715–0.8945|0.645–0.655|298.56 / 404.21|
|2|70%, 929|0.30002|0.2979–0.3049|0.285–0.295|929.05 / 961.09|
|36|20%, 405|0.19986|0.1916–0.2035|0.295–0.305|404.71 / 269.81|

- **10 号。** S8 的 0.65 与上一项第 17 项相同。第 17 项对应模型 9 号，图中为 16‱、TON 406，与 10 号的 22‱、299 可区分。邻行重复只能提示复查，无法据此认定抄串。 / **10.** S8 repeats 0.65 from entry 17. That row is sample 9, with 16‱ and TON 406 versus 22‱ and 299 for 10. Adjacency suggests a check but cannot establish a copying error.
- **2 号。** 即使容许上述舍入，两个区间仍相隔约 0.003 μmol。另有一个值得保留的巧合，0.29 / 1.08 取九位小数恰好等于记录的 Fe/Hf 0.268518519。若用 0.30，反推 Hf 约 1.11724 μmol。1.08 只是推算值，未找到对应 Hf 原始读数，也没有证据要求 Hf 保留两位小数。不能用这个巧合裁定铁量。 / **2.** The bands still miss by about 0.003 μmol. The ratio 0.29 / 1.08 reproduces Fe/Hf 0.268518519 to nine decimals. Using 0.30 implies about 1.11724 μmol Hf. No matched Hf measurement or two-decimal constraint establishes 1.08. This arithmetic coincidence cannot determine the dose. [全表对照 / Ratio check](fe-interactions/ratio-check.csv)
- **36 号。** 原表的 0.20 对应 5.0‱，S8 的 0.30 对应 7.5‱。若坚持原历史负载又采用 0.30 μmol，分母需为 600 μmol。相邻的 S8 第 27、28 项分别是模型 33、25 号，不能拿它们的 0.29 代替本行。 / **36.** The archive gives 5.0‱ and S8 would give 7.5‱. Retaining the historical fraction and 0.30 μmol together would require a 600 μmol denominator. S8 entries 27 and 28 are samples 33 and 25, each with 0.29, distinct from 36.

[论文对负载的定义](https://pmc-oa-opendata.s3.amazonaws.com/PMC12291106.1/PMC12291106.1.pdf#page=7)是铁相对底物的量。原 CSV 的 Fe_loading 没有标单位。图示和多个文件可能来自同一轮计算，以上是一致性核对。要确定 S8 是否有误，还需每批的底物基准、投料和稀释换算、配对 Fe 与 Hf 定量记录，以及 S8 加入量和模型负载量的对应关系。

The paper defines loading relative to substrate. The Fe_loading column lacks an explicit unit. The figure and files may share upstream calculations. Resolving the experimental discrepancy requires the batch denominator, charge and dilution records, matched Fe and Hf measurements and the mapping from S8 amount added to model loading.

## 8.2　21 号为什么有时改变判定 / Why changing 21 sometimes flips a call

沿用第 6 节 30-2 单规则模型，产率标签和规则列固定。先把第二列列出的样本改为 S8 铁量，其余数值保持原表，再只改 21 号的 0.45 → 0.36。每格用相同 50 个种子。平均概率用于描述模型输出，每个种子的森林独立判高或判低。**22 号实测高产，25 号实测低产**，所以判高次数增加对两者的含义相反。

The single-rule model from Section 6 retains its yield labels and 30-2 column. The second column lists Fe edits already applied to the archive. The arrows change only 21 from 0.45 to 0.36. Each comparison uses the same 50 seeds. Each forest makes its own call before the counts are aggregated. **Observed yield was high for 22 and low for 25**, so a rise in high calls has opposite implications.

|留出 / Held out|预先采用 S8 / Already edited|平均高产概率 / Mean P(high)|判高次数 / High calls of 50|低转高 / Low → high|高转低 / High → low|
|---|---|---|---|---:|---:|
|22|无 / None|0.5508 → 0.5475|48 → 48|0|0|
|22|10|0.4978 → 0.4938|24 → 19|1|6|
|25|无 / None|0.4860 → 0.5127|12 → 40|28|0|
|25|2|0.5808 → 0.5957|50 → 50|0|0|
|25|36|0.5435 → 0.5643|49 → 50|1|0|
|25|2 + 36|0.6043 → 0.6160|50 → 50|0|0|

![三组铁数值与 21 号的交互 / Paired Fe perturbations and sample 21](fe-interactions/interaction.png)

**交互怎样算。** 以 10 号为例，先算 21 号改值对 22 号平均高产概率的影响，再比较 10 号改值前后这个影响相差多少。由 −0.00326 变为 −0.00392，差值仅 −0.00066。高产判定却从净变化 0 次变为净少 5 次。关键是 10 号先把许多种子的预测推到了 0.5 附近。第 7 节 B 同样净少 5 次，但它已改另 10 项，具体为 8 次改错、3 次改对。本表只先改 10 号，具体为 6 次改错、1 次改对。

**Interaction calculation.** Compare the effect of changing 21 on mean high probability before and after the edit to 10. It moved from −0.00326 to −0.00392, a difference of only −0.00066. Yet the net change in high calls moved from zero to five fewer. Editing 10 first put many predictions close to 0.5. Section 7 context B also lost five correct calls, with eight losses and three gains after ten other edits. Editing just 10 first produced six losses and one gain.

**对 25 号，概率变化和错误数要分开。** 21 号的概率效应原为 +0.02674，先改 2 号后为 +0.01496，先改 36 号后为 +0.02079，两项都改后为 +0.01164。最后一种情形，改 21 号前就已 50 次全部误判为高产。错误数不再上升，仍能测出概率变化。

**For 25, probability and error counts diverge.** The effect of 21 was originally +0.02674. It fell to +0.01496 after editing 2, +0.02079 after editing 36 and +0.01164 after editing both. In the last comparison all 50 predictions were already incorrectly high before changing 21. The probability still rose with no further errors possible.

## 8.3　哪些训练样本改变了分裂 / Which training rows changed the splits

以下把同一留出样本、种子和树序号的模型配成四组，分别使用原读数、仅改目标铁量、仅改 21 号、两者都改。每次对比 50 × 500 对树。路径实例另用公开的随机森林接口重算。微调到小数点后四位只用于观察相同读数和排序的影响，实验数据没有这样的已知精度。

We matched each held-out row, seed and tree index under four settings, toggling the focal Fe value and 21. Each contrast uses 50 × 500 paired trees. Examples were refit with the public random-forest interface. Four-decimal probes diagnose ordering and ties. They do not claim experimental precision.

**10 → 22，关键对照为 11 号。** 22 号的 Fe 为 0.86。训练中高产的 10 号从 0.88 降至 0.65，越过低产的 11 号（0.87）。21 号保留 0.45 时，有 1,386 对树改变输出，全部同时抽到 10、11 号。未抽到 11 号的树无一改变。1,207 对树的首个有效分歧是分裂变量改变。种子 1824 的第 8 棵树原先按修饰比分开，22 号走入全高产叶。改后多了 Fe ≤ 0.85 的分裂，最后落到仅有 11 号的低产叶。再把 10 号从 0.8499 微调到 0.8500，该树的阈值由 0.85995 移至 0.86000，恰好改变 22 号的去向。

**10 → 22, with 11 as the key comparison.** The held-out Fe value is 0.86. High-yield 10 moves from 0.88 to 0.65 past low-yield 11 at 0.87. With 21 at 0.45, all 1,386 changed tree outputs came from draws containing both 10 and 11. In 1,207 pairs the first effective difference was the feature used to split. In tree 8 of seed 1824 a ratio split had led 22 to an all-high leaf. After the edit a split at Fe ≤ 0.85 preceded a leaf containing only 11. Nudging 10 from 0.8499 to 0.8500 moved a cutoff in that tree from 0.85995 to 0.86000, changing the branch taken by 22.

**2 → 25，关键对照为 33 号。** 25 号的 Fe 为 0.29。高产的 2 号从 0.30 降到 0.29，与训练中低产的 33 号同值。只看 0.2900 → 0.2901 这一步，改变输出的 2,181 对树全部同时抽到 2、33 号。种子 1824 第 12 棵树在同值时用修饰比 ≤ 0.44 把 25 号送到含高产 2、4 号的叶。解开同值后，Fe ≤ 0.29005 直接把 25 号送入全低产叶。即使两个读数都能显示为 0.29，判高次数也会从 50 降到 36。

**2 → 25, with 33 as the key comparison.** The held-out Fe value is 0.29. Moving high-yield 2 from 0.30 to 0.29 ties it with low-yield 33 in training. For the 0.2900 → 0.2901 probe all 2,181 changed outputs involved both 2 and 33. In tree 12 of seed 1824 the tie led to a ratio split at 0.44 and a leaf containing high-yield 2 and 4. Breaking the tie routed 25 to an all-low leaf at Fe ≤ 0.29005. Both inputs display as 0.29 to two decimals, yet high calls fell from 50 to 36.

**36 → 25，关键对照为 2、4 号。** 36 号本身低产。它从 0.20 移到 0.30，与高产的 2、4 号同值，削弱了按 Fe 单独分开高低产的效果。种子 1824 第 96 棵树原先用 Fe ≤ 0.295 把 25 号送进全低产叶，改后先按 Fe ≤ 0.495，再按修饰比 ≤ 0.44 分到只含 2、4 号的高产叶。只试 0.2999 → 0.3000，25 号的判高次数就从 2 跳到 49。抽到 36 号却没抽到 2、4 号的 2,092 对树在这一步都未改变。

**36 → 25, with 2 and 4 as the key comparisons.** Low-yield 36 moves from 0.20 to 0.30, tying high-yield 2 and 4. Fe alone then separates the classes less cleanly. In tree 96 of seed 1824, Fe ≤ 0.295 initially sent 25 to an all-low leaf. After the move, Fe ≤ 0.495 followed by ratio ≤ 0.44 led to an all-high leaf containing only 2 and 4. The narrow change 0.2999 → 0.3000 raised high calls from two to 49. All 2,092 pairs containing 36 but neither 2 nor 4 retained their outputs in that probe.

**适用范围。** 上述微调实例均固定 21 号为 0.45。按第 7 节全部背景重查，10 与 21 对 22 号的平均概率交互在 −0.00077 至 +0.00002 之间，判高次数交互为 −6 至 0。2、36 号同用 S8 的表面读数时，25 号已全部判高。若两值分别改成同样可显示为 0.29、0.30 的 0.2901 和 0.2999，则改 21 号使 25 号判高次数由 47 到 49。精确同值造成的结果不能推广到所有未取整数据。

**Scope.** The narrow probes above keep 21 at 0.45. Across the full backgrounds of Section 7 the 10-by-21 probability interaction for 22 ranged from −0.00077 to +0.00002, with a high-call interaction between −6 and zero. For 25, the exact S8 readings for 2 and 36 give 50 high calls in both conditions. At 0.2901 and 0.2999, which display identically to two decimals, changing 21 instead moves high calls from 47 to 49. The exact ties need not survive in unrounded measurements.

**猜想状态不变。** 22 号实测高而 30-2 标低，25 号在该列为零。重训改变了分类器对这些样本的判断，未改变实测结果、规则编码或文本适用条件。保留第 6 节的来源等级和待独立复核状态。 / **No change in validation.** Observed yield for 22 remains high against a low 30-2 flag. The flag for 25 remains zero. The refits change classifier output only. Measurements, rule encodings, scope, evidence grades and review states stand.

[96 组配对交互 / Factorial contrasts](fe-interactions/interaction-96.csv) · [抽样对照 / Bootstrap controls](fe-interactions/bootstrap.csv) · [微调与同值 / Near ties](fe-interactions/near-bootstrap.csv) · [联合试算 / Joint grid](fe-interactions/joint.csv)
