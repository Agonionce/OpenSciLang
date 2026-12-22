# OpenSciLang 维护手册

我们的核心指标是能被独立复现、还能拦住已知错误的科学模型数量。分别记录工具链构建、库证明检查、独立复现、错误对照、可执行文件与实验数据。某一栏通过不能代替其余各栏。

## Python 离线工具发布

从经过审查的干净提交构建。用 Python 3.11+ 和自带兼容构建后端的 uv（本次验证使用 0.13.12），目标目录需为新目录。构建脚本只生成文件，不上传，也不会修改现有安装。

```sh
python tools/sync_skill.py --check
python tools/build_python_release.py dist
python dist/openscilang.pyz reconstruct --demo --json
```

构建结果包含 wheel、源码分发包、Python 单文件、独立 Skill、两份图表数据和 SHA-256 清单。在全新虚拟环境中用 `python -m pip install --no-index --no-deps` 安装具体的 wheel 路径，离开仓库再运行 `openscilang reconstruct --demo --json`，避免当前目录的源码遮蔽安装结果。核对应有 2,500 张相容矩阵，错误数范围为 0 到 98。在装有 scikit-learn 的开发环境另跑 `python tools/check_reports.py` 比对 Python、网页和独立穷举结果。发布后从公开地址下载，逐项核对摘要，并复测安装命令。

维护[官网 Python 索引](../simple/openscilang/)时，下载对应标签发布的 wheel，用 GitHub 资产摘要和同版本的 `SHA256SUMS.txt` 交叉核对后再原样放入该目录。保留旧文件，在 `index.html` 中添加包含文件名、SHA-256 和 Python 版本要求的链接。照 0.5.0 的格式添加版本号命名的依赖文件，更新双语 README、`docs/python.md` 和 `classification-report.html` 的示例。部署后在空环境复跑 pip、依赖文件和 uvx 三种安装方式。历史版本从标签重构时，0.3.0 的 Python 源文件和说明使用 LF，0.4.0 与 0.5.0 使用 CRLF，许可证均使用 LF。

正式版发布后，对照 GitHub Release 的标签、UTC 发布日期和标签对应的完整提交号，更新 [tools/software_citation.py](../tools/software_citation.py) 中的 `VERSION`、`PUBLISHED` 与 `COMMIT`。运行 `python tools/localize_site.py` 同步 CFF、CodeMeta、BibTeX、RIS 与两个首页，再用 `--check` 核对。检查仓库的「Cite this repository」和[中文引用下载](https://ephemeral6.github.io/OpenSciLang/zh/#cite)。MCP、插件、数据快照与后续网页实验各自记录实际使用的版本或提交。

## Agent Skill 发布

独立技能只输出本地结果。Python 包中用于生成回放网址的代码以 `# package-only: browser` 和 `# end package-only` 标注，构建技能时排除。用 `python -m unittest discover -s tests -p test_skill.py` 检查发现包、手动包和命令行差异。维护历史发布时不要覆盖旧 ZIP。

`python tools/sync_skill.py` 同步题库、Python 脚本、许可证和官网的技能分发文件。`python tools/sync_skill.py --check` 只检查差异。官网按 [Agent Skills Discovery RFC 0.2](https://github.com/cloudflare/agent-skills-discovery-rfc) 在项目路径的 `.well-known/agent-skills/` 下提供索引与归档，Skills CLI 支持从带子路径的网址发现技能。索引使用相对地址和归档的 SHA-256。归档根目录直接包含 `SKILL.md`，手动下载的发布版则带 `openscilang/` 外层目录。两者使用相同的五个文件，不要手工改 ZIP。

发布后在临时项目分别验证 [两条安装命令](lab.md#install)。自动测试请设置 `DISABLE_TELEMETRY=1` 和 `DO_NOT_TRACK=1`。检查五个文件与源码一致，再运行分类报告示例和中文题面抽取。安装不需要联网模型。

## Gemini CLI 扩展

从审查过的提交执行 `python tools/package_gemini.py dist-gemini`。脚本从 HEAD 提取清单、技能、本地服务、数据和许可证，生成 3 个内容相同的 `tar.gz`，并输出各自的 SHA-256。多附件版本需要 `darwin.`、`linux.`、`win32.` 前缀供 [Gemini CLI 选择](https://geminicli.com/docs/extensions/releasing/)。解压后运行 `gemini extensions validate 路径`。在隔离的用户目录测试安装、`gemini mcp list`、`gemini skills list` 和卸载。

默认安装会读取 GitHub 最新正式版本。变更 Latest 前，用 `--ref` 指向待发布的标签实测，核对三个附件和原有 `openscilang.pyz` 下载。变更后再次用无参数版本选择的命令实测。保留旧标签以便复现。

## 每次变更

[项目检查](../.github/workflows/checks.yml)在主分支推送、拉取请求和人工触发时运行。使用独立的 GitHub 托管 Linux 和 Windows 环境，仓库权限限制为只读。测试不需要私人模型、写入令牌或本地构建缓存。不要将社区提交送到存有私人凭据的机器执行。

在可信本地副本的根目录运行以下检查。最后一条枚举 16,777,216 组电路输入。Python 3.11+ 和 Node.js 20+ 即可复跑。

```sh
python contribute.py check
python kernel/audit.py --inputs-only
python -m unittest discover -s tests
node --test tests/claims.test.js
python tools/check_circuit.py --exhaustive
```

- 检查失败时，记录提交、复现命令、第一条错误和最小输入。在修改之前先让回归测试复现问题。
- 新增独立工具时，保证根目录的测试发现机制覆盖它，或在工作流里显式加一项。核对 GitHub 实际运行了新测试。
- 变更 Rattle 输入或验证器时，人工复查差异、输入范围与契约，另存原始基线。明确提交新摘要的理由，重做正例与负例。不要为让测试变绿而自动更新摘要。

## 每日维护

1. 核实主分支提交、检查结果和 Pages 发布的提交一致。抽查[首页](https://ephemeral6.github.io/OpenSciLang/)、[研究任务](https://ephemeral6.github.io/OpenSciLang/explorer.html)、[速度合成](https://ephemeral6.github.io/OpenSciLang/domains.html)与 [X024](https://ephemeral6.github.io/OpenSciLang/x024.html)。部署尚在进行时保留待确认状态。
2. 检查构建进程、最新阶段、磁盘与日志。遇到长时间静默先查进程和阶段产物，避免二次启动覆盖运行中的自举。失败时留存日志，记录退出状态和固定版本。
3. 对照 [Issues](https://github.com/Ephemeral6/OpenSciLang/issues) 与 [PR](https://github.com/Ephemeral6/OpenSciLang/pulls)。检查目标分支、对应任务、改动路径、依赖与复现步骤。依赖尚未合入时，先审来源和命题，等待目录对齐后复验。认领数据缺页或计数不符时标为未同步。
4. 每周统计新增的独立复现、得到解释的反例、受阻的评审和未验证的模型。给出下一个最小实验以及失败时如何判定。重复引用同一反例只计一次。

## 审稿顺序

| 变更 | 首先核对 | 需要保留的证据 |
| --- | --- | --- |
| 文献与任务目录 | 版本、页码、原文与现代假设、唯一 ID | 可追溯出处与不确定性 |
| 组合模型 | 上游输出与下游输入的单位、域和参考系 | 一组正例与一组条件失效的输入 |
| 证明与反例 | 规格独立、前提可满足、反例可复算 | 固定提交的证明义务和失败日志 |
| 工具与工作流 | 隔离环境、依赖、超时、测试是否实际执行 | 复现命令和预期退出状态 |

同题投稿可并存。交叉引用使用固定版本，并回到原始材料逐条核实。相互引用的两篇草稿不算两次独立验证。声明实验通过前，分别检查来源、代码和形式规格。例子见 [X024](x024.md) 与[电路错误对照](negative-control.md)。

## Rattle 证据

仅在隔离的 Linux 环境里对审阅过的源码执行[固定版本构建](../kernel/README.md)。常规 CI 只核对输入和参考算法，没有运行完整自举或 Rattle 证明。收齐日志和回执后，先用可信版本的 `kernel/audit.py` 比对文件，再检查警告、公理和具体证明义务。原版成功、故意改错的版本因预期义务失败之后，仍要请另一位复核者独立重做。超时、网络中断和语法错误都不能作为检出证据。

对外分享前先检查日志中的本地信息。若需脱敏，分别记录原件与公开副本的摘要，明确哪些材料可以被外部复核。若已发布的结论被反例推翻，保留原记录、受影响版本和修正理由，暂停引用相关证明结论。
## 投稿索引

网页在访客展开首项任务时查询一次主分支的 GitHub 目录树。若匿名请求被限流，网页改用 `record-index.json` 中的路径，并保留 GitHub 目录入口。维护者可在合入投稿后从最新的主分支执行 `python tools/record_index.py`，随网站更新一并提交索引。脚本只读取 HEAD 文件清单。投稿者无需改动索引。

论文盲抽使用独立快照。确认合入的投稿及公开摘要后，在干净的主分支执行 `python tools/paper_readings.py`，再执行 `python tools/localize_site.py` 并检查差异。前者从 HEAD 中的常规文件生成带版本号的投稿摘要，后者只把文献元数据写入题面。读者主动展开对照才会读取摘要。抽样按主 DOI 去重，保留负结果，对照版本和命题需由读者核对。更新网页的 `atlas-flags.json` 时保留已发布 CSV 的标记快照。

[社区投稿目录](../community.html)使用 [community.json](../community.json) 的固定快照。维护者从合并后的主分支更新 `revision`。以投稿文件路径为键，对照合并后的 Git 原始字节计算 SHA-256，保留原始 PR 号、GitHub 投稿账号、后续代合并 PR 号（如有）、类别和文献标题及链接。第一次收录时的 PR 作者可能与合并者不同。中英文各写一段简述，另一位读者核对适用范围、数字、符号及单位，保留未决之处。不要改动第一辑数据或作者原摘要。运行 `python tools/community.py --check` 核对快照的文件清单与摘要，再刷新论文盲抽和双语页面。

路径索引和论文快照可先于编辑简述更新。`paper_readings.py` 仅在路径与内容哈希均对应时附加简述，否则保留原投稿。要重建某次快照，可指定 `--revision` 和该版本的完整提交号。
