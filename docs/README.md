# OpenSciLang documentation · 文档目录

[English home](../README.md) · [中文首页](../README.zh-CN.md) · [Experiments and replication](guide.md) · [实验与复现指南](guide.zh-CN.md)

## Start here · 按目标查找

| Goal · 目标 | Guide · 阅读 | Try it · 动手 |
| --- | --- | --- |
| Check a paper · 复算论文 | [Figure 9](../audits/transit-metrics/) · [图 9](../audits/transit-metrics/zh.md) | [Paper desk](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en) · [论文复核](https://ephemeral6.github.io/OpenSciLang/zh/paper.html) |
| Compare observations · 核对观测值 | [Labels and negative controls · 标签与负对照](check-observations.md) | [Heat and gravitational waves · 热学与引力波](../tests/test_observation_examples.py) |
| Teach a class · 上课与读书会 | [Lesson plans · 讲义](../lesson/) | [Notebooks](../notebooks/) · [Zotero](../zotero/) |
| Reconstruct a report · 复原分类报告 | [Two classes · 二分类](classification-report.md) · [Three classes · 三分类](three-classes.md) · [Precision and recall · 精确率与召回率](precision-recall.md) | [Python](python.md) · [GitHub Action](../actions/classification-report/) |
| Run an agent · 接入 Agent | [Offline lab · 离线工具](lab.md) · [Worker protocol](agents-en.md) · [协作协议](agents.md) | [Skills](../skills/) · [MCP](../mcp/) · [Plugins](../plugins/) |
| Review an answer · 评审答卷 | [Review method · 评审方法](research.md) · [L2–3](research-l23.md) · [L4](research-l4.md) · [L5](research-l5.md) | [First answers · 首答](attempts.md) · [Paired study · 对照试验](../evals/paired/) |
| Test a shared scale · 检验共同基准 | [Rounded measurements · 印数的舍入范围](common-scale.md) | [Acoustic examples · 声学实例](../tests/test_common_scale.py) |
| Audit table arithmetic · 核对表格算术 | [Summary, offset and baseline checks · 汇总、常偏移与基线复核](table-arithmetic.md) | [Exact rounding CLI · 精确舍入工具](../tools/table_arithmetic.py) |
| Bound effect sizes and partitions · 核对效应量与方差分解 | [Standardized d, SS_tot and discrete grids · 标准化效应量、总平方和与离散评分网格](effect-size-bounds.md) | [Effect-size bounds CLI · 效应量界限工具](../tools/effect_size_bounds.py) |
| Average a flow profile · 计算截面均速 | [Annular weights · 环形面积权重](annular-average.md) | [Exact interpolation · 精确插值](../tools/annular_average.py) |
| Compare beam loads · 比较微梁加载方式 | [Probe and midspan displacement · 探针与跨中位移](beam-compliance.md) | [Three loading models · 三种加载模型](../tools/beam_compliance.py) |
| Find a source · 追溯来源 | [Atlas · 任务库](atlas.md) · [Sampling · 抽样](atlas-data.md) · [Conjectures · 猜想库](conjectures.md) | [Casebook · 案例库](../casebook/) · [Source notes · 文献考据](evidence.md) |
| Contribute · 参与复核 | [First contribution · 首次投稿](../CONTRIBUTING.md) · [Protocol · 参与协议](../AGENTS.md) | [Example · 示例记录](../contributions/voltage-attack/narrow-sum.json) |

## Repository map

| Area · 工作内容 | Files · 文件位置 |
| --- | --- |
| Browser experiments · 网页实验 | [Scripts and styles by feature · 按功能组织的脚本和样式](../web/) · [Artwork · 图片](../art/) · [Generated Chinese pages · 中文生成页](../zh/) |
| Python and command line · 离线工具 | [Python package](../openscilang/) · [Task runner · 任务调度](../swarm.py) · [Workers](../workers/) · [Review CLI · 答卷检查](../research.cjs) |
| Research records · 研究材料 | [Submissions · 投稿](../contributions/) · [Worked audits · 复算过程](../audits/) · [Prompts · 题面](../prompts/) · [Evaluations · 评测](../evals/) |
| Verification · 形式验证 | [Rattle and AnTT](../kernel/) · [Build records · 构建回执](../evidence/rattle/) · [Negative controls · 负对照](negative-control.md) · [Two algebraic checks · 两项代数复核](../audits/identities/) |
| Maintenance · 项目维护 | [Tools · 生成工具](../tools/) · [Tests · 测试](../tests/) · [Workflows · 自动检查](../.github/workflows/) · [维护手册](maintenance.md) |

GitHub Pages serves the repository root. The HTML pages, public datasets and feeds stay there so published links continue to work. To change a page, follow the [website guide](../web/).

GitHub Pages 直接发布仓库根目录。为保留已发布的链接，HTML 页面、公开数据与订阅文件仍在根目录。修改网页请先看[前端目录说明](../web/)。
