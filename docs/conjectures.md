# 科学猜想库 · Scientific conjectures

[中文检索](https://ephemeral6.github.io/OpenSciLang/zh/conjectures.html) · [Browse in English](https://ephemeral6.github.io/OpenSciLang/conjectures.html?lang=en) · [JSON](../conjectures.json)

## 收录范围

2026-12-19 的来源快照共 390 条记录，按命题归为 382 组。生物学有 270 条，物理学有 68 条，化学有 52 条。每条都可查阅原始出处、生成考据任务书。目录保留未通过筛选的候选模型，方便对照论文的选择标准。见[调研笔记](conjecture-sources.md)、[物理与化学首批清单](physics-chemistry-pilot.csv)、[第二批清单](physics-chemistry-batch2.csv)及[第二批复核依据](physics-chemistry-batch2.md)。

| 学科 | 来源 | 记录 | 收录边界 |
| --- | --- | ---: | --- |
| 物理学 | [PySR](https://arxiv.org/abs/2611.35205) | 4 | 第 4.3 节表 2 的四族候选，保留通过和未通过筛选的各两族。常数基线、表 3 的推广及重新拟合不计入。 |
| 物理学 | [CosmoGen](https://arxiv.org/abs/2509.15453v2) | 20 | 表 2 的暗能量密度公式。第 5 行另有表 3 的贝叶斯比较，作者报告略倾向于 ΛCDM。 |
| 物理学 | [PyOperon / PySR](https://arxiv.org/abs/2511.08784v1) | 6 | 双中子星并合后吸积盘质量拟合，式 (3) 和附录 B 式 (11)–(15)。表 1 的误差来自数值模拟。 |
| 物理学 | [LLM4SMEFT](https://arxiv.org/abs/2608.04100v2) | 6 | 表 4 的六组算符。一次运行可能给出多个组合，出现频率不能解释为成立概率。 |
| 物理学 | [ESR · HSC](https://arxiv.org/pdf/2601.05203v1#page=10) | 17 | 149 个星系团的弱引力透镜数据。表 1 前十、表 2 四种全局参数模型、表 3 三种补充剖面。 |
| 物理学 | [ESR · SPARC](https://arxiv.org/pdf/2301.04368v2#page=8) | 10 | 观测表 1 前十名，附表 B1 核查高低加速度极限。 |
| 物理学 | [ESR · H(z)](https://arxiv.org/pdf/2211.11461v2#page=9) | 5 | 宇宙计时器与超新星的膨胀史模型。表 I、II 共有的第 2、3 名保留两处定位。 |
| 化学 | [CoThinker](https://arxiv.org/abs/2607.08003) | 1 | 图 2、表 1 关联的乙烯酮路径假说。作者报告的选择性变化只为路径提供间接证据。 |
| 化学 | [ChemNavigator](https://arxiv.org/abs/2601.17084v1) | 6 | 表 3、4 中的光催化结构与性质关联。胺类仅 5 个样本，单列为初步结果。 |
| 化学 | [FLEX](https://arxiv.org/abs/2611.40689v2) | 15 | 6 条对应图 4 的实测分子，另 9 条仅关联分子盲评。F027 的原始文本写作环酯，论文与实验身份表记为酸酐，详情保留差异。 |
| 化学 | [AstroAgents](https://arxiv.org/abs/2503.23170v1) | 8 | 表 2 示例 1、3、4 保留专家评分。另有 5 条可以核对公开输入峰表，未匹配逐项专家评分。 |
| 化学 | [RLMRF](https://pmc.ncbi.nlm.nih.gov/articles/PMC12291106/) | 22 | SHAP 前 20 名中可回查的 18 条规则，以及另外 4 条可逐样本核对的规则。后者中 2 条未在对应折的选列矩阵中找到同名列。 |
| 生物学 | [Claude](https://conjectures.claude.com/genome-gazing) | 270 | Genome Gazing 首批目录，保留原始链接、编号、导读和练习。 |

RLMRF 的 22 条化学记录另有[铁负载、表 S8 与产率模型的双语复核](../audits/rlmrf-iron/README.md)。复核区分了图示读数、模型输入和实际加入量，保留原证据等级与待复核状态。

## 同一命题的多条记录

首批物理与化学增补 65 条、59 组。第二批增补 50 条、48 组，其中 32 条物理模型归为 30 组，18 条化学记录有不同的可检验主张。网页默认先筛选再归并，切换到“逐条显示原始记录”可查看全部命中项。点击详情内的同组链接能打开对应原始编号。命令行默认逐条列出，使用 `--unique` 时按组列出。组数用于浏览，不能据此推断科学发现的数量。

- **HSC** 第 7、10 名在正参数区间互换参数后同形，第 50、53 名的共享底数互为倒数。原始参数和分数不共享。FLEX 的 VS_C01838 分别比较剂量和膜组分，AstroAgents 对峰 7 分别讨论损失和生成，均保留为独立问题。
- **CosmoGen** 仅在尺度因子 a 和参数 D 为正、分母非零且可按当今密度归一化时比较函数族。第 2、20 行的分母可化为 a^a − k·a，第 8、10、16 行可化为 k·a − ln a，第 12、17 行可改用同一个正底数参数。三组各自保留每行的拟合值、得分和来源，参数范围与先验仍需分别检查。
- **RLMRF** 将 8-5、12-4、14-9 三条规则放在同组，对照芳香羧酸中的甲酰基与低产率的关系。原规则的适用范围可能有差别。3-2 和 10-2 对对位羟基的预测相反，分开保留。

## 如何读验证状态

- **原站状态**按所引版本登记。没有登记进展时用 `unreported`。模型的 `retained` 与 `excluded` 仅描述论文筛选结果。实验支持和间接支持用 `support` 和 `indirect` 区分。
- **证据与相关资料**可指向原始论文或后续研究。例如，CoThinker 条目链接到论文图 2 与表 1，可对照候选机理、计算和选择性测量。
- **物理与化学首批来源状态**按论文实际提供的证据标注。物理学有 19 条拟合排序、1 条贝叶斯比较、6 条模拟拟合、6 条生成频率记录。化学有 5 条计算关联、1 条小样本初步结果、6 条相关测量、3 条专家评分、18 条模型特征入选。相关测量只覆盖报告中的实验指标，模型特征的重要性也不能单独证明因果关系。
- **第二批来源状态**含 32 条描述长度排序、9 条分子盲评、5 条可核对输入峰表、2 条可核对选列编码、2 条仅确认 SHAP 表和完整规则矩阵。来源证据的范围以各条导读为准。
- **项目复核**默认为 `unreviewed`。当前 390 条均待独立复核。同组记录不共享复核结论。复核者需要说明核对的是哪个版本、哪些假设以及结论适用的范围。来源报告、投稿和自动测试都不会更新项目的判断。

Each record separates the source assessment, follow-up links and independent review. Numbers count catalog entries, including negative results and historical claims. Read the original statement and check its domain before using a label as evidence.

## Claude 首批目录

2026-12-19 快照收录 Anthropic 于 2026-12-17 发布的 [Claude Conjectures 首批目录 Genome Gazing](https://conjectures.claude.com/genome-gazing)。Anthropic 的科学家与 Claude 智能体共同参与了筛选和整理。[技术报告图 1](https://assets.claude.com/2f8597c2309bb90e3d0ff585508583bc4a045f3b.pdf#page=3)记录了 270 条入选猜想。[公告](https://www.anthropic.com/conjectures)和[目录说明](https://conjectures.claude.com/about)介绍了筛选过程、实验进展和更新方式。

从目录的 270 个条目链接取得原始地址，逐一核对链接目标的标题与目录项，并从 URL 提取编号。编号从 1 到 324，中间有空缺。按编号排序后仍保留原 URL。保存的是链接、来源信息和 OpenSciLang 撰写的双语短标题，不包含原站全文、插图、序列或实验方案。短标题和七个主题由 AI 辅助整理，可能省略限定条件，引用时请查阅原文的准确范围和最新版本。

[31](https://conjectures.claude.com/genome-gazing/31)、[32](https://conjectures.claude.com/genome-gazing/32)、[33](https://conjectures.claude.com/genome-gazing/33)、[34](https://conjectures.claude.com/genome-gazing/34) 的页面在采集时明确标注实验支持。缺少此字段只表示本快照没有登记相应标注。原站可能修订条目，发布者的初步结果可能仅覆盖部分命题。项目尚未独立复核这些猜想。

The 2026-12-19 snapshot links to all 270 entries in Anthropic's first collection. The AI-assisted bilingual labels and topics are editorial aids. Cite the dated original for the precise claim. A publisher report records the source's assessment at capture time. An absent report leaves that assessment unknown. Independent review remains open for every entry.

## 从原图到练习

在浏览器中打开猜想库，可按原编号、项目 ID 或中英文关键词查找。选择 Claude 来源，再用阅读选项查看 10 条精选导读和 3 道练习。所有示例都基于公开图注或摘要中的汇总数字，仅检验推理的一步。

| 原始位置 | 页面检查 | 证据边界 |
| --- | --- | --- |
| [22 · 图 3a](https://conjectures.claude.com/genome-gazing/22) | 斑马鲨样本中两类转录本丰度为 4,080 与 141 TPM。计入假设增量 x 后，占比为 4080 / (4080 + 141 + x)。x 为 3,939 时恰好一半。 | TPM 表示每百万转录本数，增量是假设值。丰度无法确定嗅觉功能。 |
| [233 · 图 1b–c](https://conjectures.claude.com/genome-gazing/233) | 两次估计涉及 10 人与另外 5 人，来自同一数据集。 | 受试者没有重叠，外部数据复现仍待检验。 |
| [273 · 图 1b](https://conjectures.claude.com/genome-gazing/273) | 72 / 104 约为 69.2%。未匹配随机对照最高为 55%，按共同丢失筛选的对照最高为 92%。 | 分析纳入第六个关联较弱的基因。这里比较两个对照的最大值，无法据此确定共同丢失的成因。 |

## 本地使用

```sh
python swarm.py list --track claude-gg --search "shark GPR139" --json
python swarm.py list --field chemistry --kind mechanism --status indirect
python swarm.py list --field physics --status excluded --review unreviewed --json
python swarm.py list --track cosmogen --unique
python swarm.py list --field chemistry --status measured
python swarm.py list --track hsc-halo --unique
python swarm.py list --track flex --status molecule
python swarm.py brief rlmrf-19-4
python swarm.py brief cosmogen-16
python swarm.py brief flex-gpt-vs-c04130
python swarm.py brief cothinker-ketene
python swarm.py brief pysr-ratio
python swarm.py brief claude-gg-22
python swarm.py run --demo --task claude-gg-22
python contribute.py check
python tools/check_genome_gazing.py
```

CLI 使用与网页相同的 JSON。每条生成一项 reader 考据任务，草稿要区分观察、推断、发布者报告和独立证据。网页和任务书不会自动下载原文。这组任务不使用 Atlas 的 #10 登记处，也不会加入默认批次。演示输出不能投稿。不同读者的复核、反例或负结果可依[投稿格式](../AGENTS.md)分别存入 `contributions/claude-gg-22/`，该例的来源 ID 为 `src-claude-gg-22`。目录检查只核对格式与归属。

本地预览可在项目根目录运行 `python -m http.server 8000 --bind 127.0.0.1`，打开 [中文页面](http://127.0.0.1:8000/zh/conjectures.html) 或 [English page](http://127.0.0.1:8000/conjectures.html?lang=en)。需要通过 HTTP 读取 JSON。只在可信的本机环境预览。

## 扩展到其他模型和学科

The catalog uses a collection namespace, a publisher and model, a discipline, and reusable bilingual topics. Add a collection to `collections`, including its publication date and snapshot date. Add labels for new fields and topics to the two dictionaries. Keep existing IDs stable. No change to the DOI atlas generator or its pinned snapshot is needed.

1. 在 [conjectures.json](../conjectures.json) 的 `fields`、`topics` 下登记学科和主题。若增加新的主张类型或来源状态，在 `kinds` 或 `statuses` 中定义。每个标签都有 `en` 和 `zh`。网页从这些词表生成筛选项。
2. 在 `collections` 下为每个批次分配稳定的 `id`，保留出版者、模型或算法、名称、学科、主张类型、网址和日期。不同主学科或类型分批收录。双语 `method` 说明人和系统的分工。`published` 为所引版本的日期，只有月份时用 YYYY-MM。`accessed` 为采集日，采用 YYYY-MM-DD。来源应能公开引用，核对复用条件后再收录。
3. 每条提供稳定的 `key`、与来源同一主机的 HTTPS `url`、`topic` 及自主概括的 `en`、`zh`。一篇文献可有多条，使用唯一的 `(url, locator)` 组合。定位符写原始编号、章节、表格和行号。任务 ID 为 `<collection>-<key>`，来源 ID 再加 `src-` 前缀，总长不超过 80 个字符。不要用网页排序位置替代原编号。
4. 条目 `model` 可标明具体生成模型。`variantOf` 使用同批次、同主题下主记录的完整任务 ID，如 `cosmogen-8`，禁止自引用和链式引用。只在核对原始主张和适用范围后手工归并，并写明依据。条目 `status` 优先于批次默认状态。首批目录保留旧字段 `sourceReport`，与条目 `status` 互斥。`guide` 含 `locator`、`en`、`zh`。每条 `evidence` 链接含 HTTPS `url` 和双语说明，按批次采集日期解读。新增交互练习另需补充页面逻辑和测试。
5. 完成独立复核后才能在单条记录添加 `review` 对象，包含 `date`、HTTPS 证据 `url`、双语说明 `en`、`zh` 和 `status`。允许的结论为 `supported`、`refuted`、`inconclusive`。项目复核词表为 `reviews`。来源变动时记录快照日期，保留旧 ID 和既有贡献。
6. 运行下面的离线检查并核对原始出处和覆盖率。新学科可直接使用学科、主题、类型和状态词表，保持 DOI Atlas 和默认运行范围不变。

以下为虚构的天文学测试目录片段。加入前还需定义 `astronomy` 和 `orbits` 两个双语名称。

```json
{
  "id": "example-stars",
  "publisher": "Example",
  "model": "Model B",
  "name": "Example sky survey",
  "field": "astronomy",
  "kind": "hypothesis",
  "url": "https://example.org/stars",
  "published": "2026-01-01",
  "accessed": "2026-01-02",
  "entries": [
    {"key":"22","topic":"orbits","en":"Orbit example","zh":"轨道示例","url":"https://example.org/22"}
  ]
}
```

## 快照复查

[核对工具](../tools/check_genome_gazing.py)将完整 URL 去重、按字典序排列，每行以 LF 结束，对 UTF-8 字节计算 SHA-256。首批集合摘要为 `93c02bb6bc768253522453015d2878faed2aa2a6cdf11f97ba832938f012be52`，仅覆盖链接集合。若有本地另存的公开目录 HTML，可运行 `python tools/check_genome_gazing.py path/to/genome-gazing.html` 比较增减的链接。只有脚本外壳、没有条目链接的页面会报错。工具不执行页面脚本，也不会覆盖目录。

```sh
python tools/localize_site.py --check
python -m unittest discover -s tests
node --test tests/conjectures.test.js
```
