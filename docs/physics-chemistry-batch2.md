# 第二批物理与化学条目复核记录

来源快照为 2026-12-19。第二批选取 50 条来源记录，按 48 组展示。32 条物理模型来自穷举符号回归，18 条化学主张来自语言模型。该清单用于整理来源与设计复核任务，所有条目均待独立科学复核。

[第二批逐条名单](physics-chemistry-batch2.csv) · [首批清单](physics-chemistry-pilot.csv) · [目录说明](conjectures.md)

| 来源与定位 | 剩余 | 推荐 | 并看 | 对照 | 暂缓 | 推荐记录的来源证据 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [HSC 星系团暗物质晕](https://arxiv.org/pdf/2601.05203v1#page=10) | 18 | 17 | 0 | 1 | 0 | 弱引力透镜数据拟合 |
| [SPARC 星系径向加速度](https://arxiv.org/pdf/2301.04368v2#page=8) | 10 | 10 | 0 | 0 | 0 | 星系观测拟合，可对照两端斜率 |
| [宇宙膨胀史](https://arxiv.org/pdf/2211.11461v2#page=9) | 7 | 5 | 0 | 2 | 0 | 宇宙计时器或超新星数据拟合 |
| [FLEX](https://arxiv.org/abs/2611.40689) | 73 | 9 | 0 | 15 | 49 | 分子层面的专家盲评，机理待检验 |
| [AstroAgents](https://arxiv.org/abs/2503.23170) | 142 | 5 | 2 | 0 | 135 | 可对照作者公开的部分输入峰表 |
| [RLMRF](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/) | 60 | 4 | 14 | 0 | 42 | 规则特征及其在样本上的编码 |
| **合计** | **310** | **50** | **16** | **18** | **226** | **全部待独立复核** |

“并看”指和已有条目或本批代表一起核查，保留原始文本的适用范围。“对照”收纳基础模型或模型提名与人工判断分歧较大的例子。“暂缓”表示尚缺可追溯数据、范围过宽或存在具体疑点。上述三类本轮均不新增独立记录。暂缓条目按规则筛查，尚未逐一完成科学审稿。

## 物理学的 32 条记录如何归为 30 组

三批均由穷举符号回归（ESR）搜索，建议分类为经验模型，沿用拟合排序状态。描述长度同时考虑拟合表现与模型复杂度。论文给出的排名不能用来标注某个物理机理成立。

**HSC，17 条、15 组。** 取表 1 前十、表 2 的 38、49、50、53 和表 3 的 21、22、32。表 2 第 54 名是共享归一化的单幂律，留作对照。对象为 149 个星系团，输入是投影半径约 0.3–3 h⁻¹ Mpc 的弱透镜资料，表中三维密度以 10¹² M☉ Mpc⁻³ 为单位。它和首批站内的暗物质晕分布函数有不同的预测量。

- 第 7、10 名在半径及参数为正时同属半径乘指数项的函数族。第 50、53 名可通过取共享底数的倒数互换。只在展示层归组，参数限制、先验、得分和编号分别保存。
- [表 3 第二行](https://arxiv.org/pdf/2601.05203v1#page=11)印为第 9 名。表 1 第 9、10 名的总长度均舍入为 853.2，不能单靠总长度判断。表 3 该行的公式、复杂度 7 和残差 623.76 均对应表 1 第 10 名。明细修正了上次索引的交叉引用，保留原表印刷编号。第 9 名本身继续独立保留。
- 第 6 名外推到中心会产生空洞。第 21 名需检查量纲和远端的逆半径尾项。第 32 名需检查外区反增或负密度。用这些条目提示模型失效范围。

**SPARC，10 条、10 组。** 取观测表 1 第 1–10 名，排除模拟表与作者另列的参照关系。样本为 147 个星系的 2,696 个观测点。自变量为重子加速度，因变量为观测加速度，均以 10⁻¹⁰ m s⁻² 归一化。每条附上[表 B1 的极限斜率](https://arxiv.org/pdf/2301.04368v2#page=15)，站内可重点比较低、高加速度下的外推偏差。

**膨胀史，5 条、5 组。** 取表 I 第 2、3、5 名和表 II 第 1、5 名。自变量为 1 加红移，因变量为哈勃参数的平方，单位为 km² s⁻² Mpc⁻²。表 I、II 第 2、3 名同形，分别保留宇宙计时器与 Pantheon+ 的参数。固定二次幂与自由幂律留作对照。与第一批 CosmoGen 的暗能量密度模型分开。

## 化学的 18 条记录有哪些证据

### FLEX 的 9 条解释涉及 8 种分子

73 条 P4 生成记录按候选编号归到 56 个分子。用候选编号和结构串与[图 4 身份表](https://github.com/AI4QC/FLEX/blob/4605fff16a2378ef3a188ed457557915bda4731d/LLM_Virtual_Screening/data/source_data/panels/F4_a_identities.csv)比对，均未匹配本图的实测对象。[五名专家盲评](https://github.com/AI4QC/FLEX/blob/4605fff16a2378ef3a188ed457557915bda4731d/LLM_Virtual_Screening/results/second_round/expert_review/README.md)评估分子，不能据此推断他们同意某条模型解释。

本轮采用编辑筛选条件，要求[第二轮分子评分](https://github.com/AI4QC/FLEX/blob/4605fff16a2378ef3a188ed457557915bda4731d/LLM_Virtual_Screening/results/comparisons/expert_review/data/scores.csv)至少 3 票接受、结构精确匹配、提议与结构相符。达到票数门槛的 9 个分子均恰好 3 票。[VS_C17720 的提议](https://github.com/AI4QC/FLEX/blob/4605fff16a2378ef3a188ed457557915bda4731d/LLM_Virtual_Screening/results/second_round/rankings/model_prompt_top20.csv#L389)将 OCF₃ 称作邻位，按芳腈基准检查结构为间位，留待核查。余下 8 个分子保留 9 条。

- VS_C01838 同时保留 [Claude 的剂量假说](https://github.com/AI4QC/FLEX/blob/4605fff16a2378ef3a188ed457557915bda4731d/LLM_Virtual_Screening/results/second_round/rankings/model_prompt_top20.csv#L310)和 [GPT 的界面组分假说](https://github.com/AI4QC/FLEX/blob/4605fff16a2378ef3a188ed457557915bda4731d/LLM_Virtual_Screening/results/second_round/rankings/model_prompt_top20.csv#L336)。二者使用不同对照，测量终点也不同。
- VS_C01306、VS_C02881、VS_C03424 涉及配位、聚合与有机层形成。VS_C07258、VS_C14142、VS_C09311 涉及不饱和酯，VS_C08370 涉及环砜形成双层膜。
- 另有 6 种分子被至少 3 个模型提名，但专家接受票均不足半数，所涉及的 15 条完整假说留作分歧对照。提名票以 P4 全部前二十名单计算，含未给出完整假说的行。

### AstroAgents 的 5 条均可追到公开输入

在[作者的输入片段](https://github.com/amirgroup-codes/AstroAgents/blob/aed4c7e8b9abc24759444e7d957d4a7d4a0b89c6/prompt.txt#L56-L64)只能看到编号 1–9 的峰。优先选择能对应这些峰且可提出不同解释的 Gemini 记录。均不套用论文的汇总专家评分。尚需原始谱图、检测限及空白样本核实。

| 原始迭代号与条目序号 | 可核对的主张 | 对照峰 |
| --- | --- | --- |
| 0 的第 7 项、7 的第 6 项 | 甲苯分布能否由蚀变造成损失，或由较大有机物分解产生？两种解释共用观察。 | 7 |
| 3 的第 1 项 | 两种甲基萘异构体共现能否指向相似的母体过程？ | 2、8 |
| 6 的第 6 项 | Orgueil 中的小分子芳烃来自后期生成还是地球污染？ | 1、2、8 |
| 8 的第 1 项 | 陨石与地球页岩共有的萘和 2-甲基萘能否反映相似的保存过程？ | 1、2 |

**给首批维护者的提示。** [第一批的 Gemini 第 1 轮第 4 项](https://github.com/amirgroup-codes/AstroAgents/blob/aed4c7e8b9abc24759444e7d957d4a7d4a0b89c6/results_gemini_flash2/accumulated_hypothesis_iteration_1.txt#L20)和[论文表 2 示例 3](https://arxiv.org/pdf/2503.23170v1#page=8)都提到 Orgueil 中的甲苯，输入片段峰 7 未列 Orgueil。样品简介中的 LEW 85331 与峰表的 LEW 85311 也需对照。公开片段不完整，不能据此认定未检出或推翻来源结论。第二批使用峰 7 时只按表内列出的样品解释。现有记录未改动。

### RLMRF 的 4 条保留命中范围和反例

核对 [o1 规则原文及矩阵](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/tree/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1)和 [SHAP 特征表](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/rule_selection_o1/o1_rules_SHAP_value/mean_shap_values.csv)。每折将 35 行训练矩阵和 1 行留出矩阵按所属样本文件连接，再按分子结构对齐。60 条剩余规则产生 40 种不同的 36 例编码，其中 3 种也出现在首批。在这组样本上输出相同，只能提示合并复查，推广范围仍需按原话判断。

| 代表记录 | 可检验关联 | 来源样本的覆盖与限制 |
| --- | --- | --- |
| `rlmrf-8-7` | 含氟烷基链与低产率 | 七条相关规则均只标记样本 15、30。这两个样本均为低产率。 |
| `rlmrf-10-7` | 多个醚键与低产率 | 标记 12、34，均为低产率。和包括酸酐结构的宽松匹配分开。 |
| `rlmrf-12-1` | α-氨基二羧酸与高产率 | 标记 1、3，均为高产率。另一折 10-1 对分子大小另有限制。 |
| `rlmrf-19-4` | 含氮杂环与羧基共存可能伴随高产率 | 标记 6 个样本，其中 5 个为高产率。[第 13 个样本](https://github.com/Wang-Group/Reasoning-Language-Model-as-Rule-Finder/blob/66cee5ac0d371d78e16ff625de4d83f211c11bd0/results/LLM_pipeline_outputs/yield_o1/19/train_set.csv#L14)是应同时展示的低产率反例。 |

以上仅描述原数据内部的对应关系。特征方向来自规则与矩阵，SHAP 均值的正负不能直接解释为产率方向。60 条中有 17 条在对应折的 `best_selected_train_mtx.csv` 未见同名列，其中包括 10-7 和 12-1。这两条可标注“生成规则，见 SHAP 表”，避免表述为最终模型采用。其余两条有同名列。仍需核对特征选择阶段。

## 复查清单的方法

1. 对原始 375 条按稳定编号扣除首批 65 条，逐一比对现有目录。310 个编号无重复，和已收录编号没有交集。上次另列的材料预测和编号不明的规则未加入分母。论文按所引版本和 PDF 摘要核对，仓库文件按固定提交和文件对象校验。没有执行外部研究代码。
2. 第二批 CSV 应有 50 条，按“展示组”计数应为 48。纳入第二批后，目录由 340 条、334 组增至 390 条、382 组。物理 68 条、化学 52 条、生物学 270 条。
3. CSV 的“原始记录”指向原文或作者输出。“证据定位”指向相关表格。“同组或对照”可含首批编号，不能直接用作等价关系。RLMRF 的“36例编码”按第 1–36 折的留出样本排列，↑、↓、·分别表示矩阵的 +1、−1、0。复算时取 `best_train_matrix.csv` 和 `best_test_matrix.csv`，按同目录 `train_set.csv` 和 `test_set.csv` 行序连接，按 SMILES 对齐。
4. 中英文短标题与核查提示是导读，引用前需复读对应原文。所有建议的项目复核状态均为 `unreviewed`。本轮未重新拟合数据、复现实验或做独立科学验证。


## 本地复查

```sh
python -m unittest discover -s tests -p test_conjectures.py
node --test tests/conjectures.test.js
python swarm.py list --track hsc-halo --unique
python swarm.py list --track flex --status molecule
python swarm.py brief astroagents-gemini-7-six
python swarm.py brief rlmrf-19-4
```

测试把两个批次的编号逐条与目录核对，检查新增的来源、定位、证据链接、展示组和项目复核状态。对照原始数据时以清单中的固定仓库版本为准。表格里“同组或对照”也包括仅供比较的记录，只有“展示组”决定归并关系。

### 复算两组参数换写

令 r 为正的半径数值，a、b 分别表示正参数 θ₀、θ₁。第 7 名可化为 r / (b·aʳ)，等于第 10 名交换 a、b 后的形式。第 50 名的指数为 b⁻ʳ，等于第 53 名取共享底数 1/b 后的指数。若调整参数定义，需同时调整取值范围，各行的原始排序仍单列。

下面每组取 72 组数值，合计 144 次比较。它检查参数换写，不评价拟合优劣。最后的两个反例检查可以排除将第 9 名误并入第 10 名，或把第 49 名误作第 50 名的同一写法。

```python
from itertools import product
from math import isclose

radii = (0.03, 0.1, 0.3, 1, 2, 3)
for r, a, b in product(radii, (0.3, 1.2, 2), (0.5, 0.8, 1.1, 1.6)):
    assert isclose((r**(1/r) / a)**r / b, r / (b * a**r), rel_tol=1e-11)
    assert isclose((r/a)**(b**(-r)), (r/a)**((1/b)**r), rel_tol=1e-11)

r, a, b = 2, 1.2, 1.6
assert not isclose((a**r * b / r)**(-r), r / (a * b**r))
assert not isclose((r*a)**(-1 / b**r), (r/a)**(b**(-r)))
```
