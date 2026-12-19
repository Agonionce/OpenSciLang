# Claude 之外，哪些 AI 猜想值得接入 OpenSciLang？

调研日期为 2026-12-19。这份笔记记录初次选源时的判断。首轮接入了 PySR 和 CoThinker，后续物理与化学的增补、归并依据和复核规则见[科学猜想库](conjectures.md)。

## 1. 可按论文位置收录的候选

下表的数量以出处为单位。公式、命题、实验轮次和对象对应不同的证据，不能相加为“新增未解猜想数”。文中的证明、验证和实验结果均指来源报告。arXiv 条目按预印本处理。

| 学科与系统 | 精确定位与主张 | 建议分类 |
| --- | --- | --- |
| 理论计算机科学 · Gemini 智能体 | [BB(6) 论文](https://arxiv.org/abs/2610.22603)附录 A.1 至 A.11 给出 11 台机器的递推描述。[作者说明](https://www.tomzahavy.com/projects/busy-beavers)和[Lean 仓库](https://github.com/google-deepmind/cryptids)可追踪归约。 | 区分作者已验证的递推规则与论文保留的停机问题。后者按衍生问题另列。 |
| 理论物理 · GPT-5.2 Pro | [单负螺旋度胶子树振幅](https://arxiv.org/abs/2602.12176)式 (39)，需保留特殊半共线运动学条件。[OpenAI 说明](https://openai.com/index/new-result-theoretical-physics/)和论文首页均给出提出、证明和核验分工。 | 从 AI 猜想到证明的案例。 |
| 天体物理 · PySR | [暗物质晕分布函数](https://arxiv.org/abs/2611.35205)第 4.3 节表 2 列出 4 族候选表达式，另有常数基线。表 3 是研究者推广和重新拟合的模型。 | 物理模型候选。限于 30 个纯暗物质模拟晕及球对称、各向同性等前提，需检验跨模拟泛化。 |
| 量子计算 · SCALAR | [论文表 I](https://arxiv.org/abs/2605.10327)给出 C1 至 C7。TxGraffiti 生成关系，大模型协助解释。[仓库](https://github.com/sfeeney1897/SCALAR)有计算输出。 | C1 至 C3 在原样本已有轻微违反，C4 是检查项。C5 至 C7 可做跨数据集复核，先查是否仅反映参数范围。 |
| 催化化学 · CoThinker | [论文](https://arxiv.org/abs/2607.08003)图 2、表 1 和机理讨论。GPT-5.4 在研究者限定的反应网络中提出乙酸盐形成路径的解释，包括一条形成乙烯酮的候选途径。 | 优先收一项机理假说。作者报告了选择性改善，仍要区分产物比例证据与识别微观路径的证据。 |
| 光化学 · ChemNavigator | [论文表 3](https://arxiv.org/abs/2601.17084)给出 Gemini 2.5 Pro 智能体发现的 6 条结构与电子性质关系。[项目仓库](https://github.com/Iman-Peivaste/ChemNavigator)可供追溯。 | 计算规律或重新发现。论文称与已有理论一致。可复核正文的 200 个分子与表 3 每行分组合计 148 个分子的口径。 |
| 材料化学 · SynAgent | [论文图 3](https://arxiv.org/abs/2609.18598)展示 GPT-5.5 智能体通过 18 轮实验修订薄膜有序生长模型。第 1、2、10 轮预测被推翻。 | 一条有时间线的案例，保留失败与修订。原始数据和代码需向作者索取。 |

## 2. 另设候选对象与设计方案

| 来源 | 可引用规模 | 接入边界 |
| --- | --- | --- |
| [NASA ExoMiner++](https://science.nasa.gov/open-science/deep-learning-exoplanets-tess/) | [论文表 16](https://arxiv.org/abs/2502.09790)列出 50 个经人工筛选后新报的 CTOI，附 UID、周期和模型分数。 | 使用 UID 跟踪后续观测。论文的 7,330 个候选信号中有重复及已知对象。 |
| [PyTheus](https://quantum-journal.org/papers/q-2023-12-12-1204/) | 论文用方框编号标出 100 个量子光学设计，附[代码与示例](https://github.com/artificial-scientist-lab/PyTheus)。 | 按光学方案建索引，区分理论设计和实验实现。 |
| [DeepMind GNoME](https://github.com/google-deepmind/materials_discovery/blob/main/DATASET.md) | 官方数据文档列出约 38.1 万个候选晶体结构。以 MaterialId 区分化学式相同的结构。 | 单列计算稳定性预测，记录参考集和计算方法。仓库注明[数据为 CC BY-NC 4.0，代码为 Apache 2.0](https://github.com/google-deepmind/materials_discovery)。不直接混入项目数据包。 |

## 3. 接入方法

1. PySR 依表 2 的行号和复杂度区分四族候选，用于检查模型适用范围。CoThinker 按图 2 和表 1 定位，区分产物选择性的测量与反应机理的证据。
2. 按[目录规范](conjectures.md)登记学科、来源和双语主题。同一文档可用不同的原始定位符索引多条记录。保留同源 HTTPS 检查，独立证据另存链接。
3. 分开记录提议者、AI 角色、主张类型、原站状态、带日期的后续证据和项目复核结论。保留原文的定义域、模型假设与版本。论文里的复核、Lean 文件中的标签和实验结果均不能自动改变项目判断。
4. 首批仅使用可引用的定位信息和自写的中英文短标题。未核实许可的文字、图表和数据不整批转载。来源的注释含 HTML，应按文本处理。此次只检查公开资料与文件元数据，没有执行外部仓库代码。
