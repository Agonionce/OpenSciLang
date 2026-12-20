# OpenSciLang Research Atlas · 2026-12-19

[Download CSV · 16.3 MB](https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/openscilang-atlas-2026-12-19.csv) · [Preview results](../notebooks/atlas.ipynb) · [Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/atlas.ipynb) · [Release files](https://github.com/Ephemeral6/OpenSciLang/releases/tag/atlas-2026-12-19) · [中文方法说明](atlas.md)

## Compare independent readings · 对照独立审读

[Draw one paper](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#draw) · [Draw a group with submissions](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en&notes=1#club) · [盲抽一篇](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#draw) · [抽一组有投稿的论文](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html?notes=1#club)

The [snapshot](../paper-readings.json) pairs 243 public submissions at [88708bc](https://github.com/Ephemeral6/OpenSciLang/tree/88708bcf9e026b111594ae4b0fac4db0cc9bb15e/contributions) with 238 primary DOIs. Excluding five flagged editorials leaves 233 papers with 238 submissions. Each eligible DOI gets one chance per draw. A new draw skips the current paper. Sharing the resulting link preserves the DOI. Save the first response before opening the submissions. The page then requests the whole snapshot without sending the selected DOI or your response. The full evidence links open individual GitHub files.

Compare the edition, claim, assumptions, control and limitations. A submission can refer to a preprint or test an extension. A negative result can be valuable. Public, contributor-selected papers cannot establish a model's success rate on unseen work.

这份[快照](../paper-readings.json)按主 DOI 对齐 238 篇论文的 243 份投稿。排除其中 5 篇已标注的社论后，可抽 233 篇，对应 238 份投稿。每篇等概率，再抽时跳过当前篇目。分享抽题后的链接即可固定同一篇。保存首答后再展开投稿，此时浏览器请求完整摘要集，不附上所选 DOI 或作答。点击证据链接会访问 GitHub 上的具体文件。

### Find a paper in your library · 用自己的文献组题

[Paste Zotero Quick Copy](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#zotero) · [从 Zotero 快速复制](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#zotero) · [Locate menu setup · 添加定位菜单](../zotero/)

[Select items in Zotero and export them](https://www.zotero.org/support/kb/exporting) as UTF-8 RIS. [Open the local matcher](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) and choose the file (up to 2 MiB). Try the [three-paper sample](../lesson/club.ris). Select one paper for an independent review or 2–20 to share a journal club list.

The browser reads explicit `DO` fields between `TY` and `ER`. It skips incomplete, missing, conflicting or unsupported identifiers and keeps the first occurrence of each DOI, ignoring case. A match means the snapshot has a submission for that DOI. A paper without a match can still be assigned. Titles come from the atlas. No paper, author name, local path, note or response is uploaded during matching. Only selected DOIs enter the address and browser history when you create a task or list. Check those identifiers before sharing. Opening a DOI or an evidence link takes you to an external site.

在 Zotero 中选中文献，右键导出为 UTF-8 编码的 RIS 文件。在[本地匹配页](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris)选择文件，最大 2 MiB。可以先试[三篇论文的示例文件](../lesson/club.ris)。选一篇生成独立题面，选 2 到 20 篇创建读书会清单。

浏览器只取 `TY` 到 `ER` 之间的 `DO` 字段。记录不完整、缺少 DOI、编号冲突或格式不支持时跳过。按出现顺序去重，忽略大小写。匹配表示该 DOI 在快照中有投稿，未匹配的论文也可以组题。标题来自任务库。匹配过程不上传文件、作者、路径、笔记或回答。生成题面或清单后，所选 DOI 会进入地址栏和浏览器历史记录，分享前请核对。点击 DOI 或证据链接会访问外部网站。

先核对版本和命题，再比较假设、对照与局限。投稿可能依据预印本或检验外推条件，负结果也有价值。这批公开论文由贡献者自选，无法用来估计模型对未见论文的成功率。

## Share a reading list · 给读书会选题

[Draw from your search](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#club) · [按筛选条件抽取](https://ephemeral6.github.io/OpenSciLang/zh/explorer.html#club) · [Bring your own DOIs or arXiv IDs](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#organize) · [自选文献](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#organize)

The browser draws 2–20 distinct primary papers without replacement from the entire filtered result, skipping primary sources in the [flag list](../atlas-flags.json). Companion links are unused. A draw does not check full-text access or scientific relevance. Check the papers before assigning them. Save the generated link to preserve the order. The link contains public identifiers and a starting number. It does not include search terms, prompts, responses or a roster. The Markdown handout contains separate links for each paper.

浏览器从全部筛选结果中不放回抽取 2 到 20 篇主文献，跳过[标记清单](../atlas-flags.json)中的主文献，不使用对读线索。发给小组前，请核对主题和全文可访问性。保存整组链接即可保留顺序。链接只带公开文献编号和起始序号，不带搜索词、题面、作答或人员名单。下载的 Markdown 分发单提供逐篇链接。

This is an assignment tool. Drawing again can produce a different set. The split and overlap analysis below use the fixed release separately.

## What is in a row?

Each row links one candidate task to a paper by DOI. Use the table to find a paper, plan a reading exercise or test a retrieval workflow. Check the full text before drawing a scientific conclusion. There are no verified solutions, model scores, abstracts or paper texts in this export.

每行是一条候选任务和一篇主论文的 DOI。适合选题、安排阅读和测试检索流程。提问能否成立要回到论文核实。导出文件不含标准答案、模型分数、摘要或论文全文。

| Columns | Meaning · 含义 |
| --- | --- |
| `task_id`, `task_url` | Stable task key and link to the English explorer. 任务编号与检索页链接。 |
| `field_en`, `field_zh`, `topic_id`, `topic_en`, `topic_zh` | Project categories in eight fields and 50 topics. 项目分类，8 个学科、50 个主题。 |
| `role` | Suggested review role from title cues. 由题名线索建议的任务角色。 |
| `year`, `doi`, `paper_title` | Publication year in the snapshot, lowercase DOI and paper title. 快照中的年份、转为小写的 DOI 和论文题名。 |
| `version` | Crossref license metadata tag, `vor` for version of record or `am` for accepted manuscript. 许可记录所指的出版版或接受稿。 |
| `question_origin`, `question_en`, `question_zh` | Three task-specific questions (`task`) and 9,997 rows reusing 50 topic questions (`topic`). 3 道专门编写的问题，其余条目共用主题提问。 |
| `brief_en`, `brief_zh` | Task instructions including proposed checks. 英文和中文任务说明，含建议的检验方法。 |
| `comparison_doi` | Optional title-based match to another row's primary paper. 以题名匹配的对读线索，不能据此认定论文之间存在引用。 |
| `source_flag`, `comparison_flag` | Review notes on the primary or comparison paper, respectively. 主论文和对读论文各自的复核标记。 |

UTF-8 CSV, one physical line per record, CRLF line endings and no byte order mark. Use a CSV reader to preserve commas and quotes. Embedded line breaks in English briefs become spaces. The original Chinese snapshot remains unchanged.

## How the candidates were selected

The [50 Crossref title queries](../atlas.provenance.json) returned 41,414 records including duplicates. The [builder](../tools/build_atlas.py) filters the metadata, samples topics in turns and removes repeated DOIs and normalized titles. The snapshot covers 2004–2026. Of 10,000 papers, 5,584 have DOI prefix `10.3390` and 8,542 are dated 2020 or later. Language, date, license metadata and provider coverage affect selection.

The [CSV release checks](../tools/atlas-2026-12-19-flags.json) found seven solar and wind energy papers in the astrophysical solar wind topic (`topic_mismatch`) and three items labeled `editorial` by their publishers. For example, compare [a charging station review](https://www.mdpi.com/2032-6653/15/5/215) with [its proposed topic](https://ephemeral6.github.io/OpenSciLang/explorer.html?lang=en#task-solar-25a39156629b). Three other tasks point to [one of the editorials](https://www.mdpi.com/2075-1680/12/8/769) as a comparison. The checks are partial. A blank flag only means no issue has been recorded. Retain the original task IDs when reporting corrections.

The [live atlas](../atlas-flags.json) also excludes three editorials confirmed after the CSV release in [Fluids](https://www.mdpi.com/2311-5521/9/9/207), [Crystals](https://www.mdpi.com/2073-4352/11/10/1171) and [Water](https://www.mdpi.com/2073-4441/13/24/3598). The original CSV is unchanged.

网站在初版 CSV 发布后又核对了上面 3 篇编者按，现共标记 6 篇。初版抽查发现 7 篇风光发电论文被归到天体物理的太阳风主题，另有 3 篇编者按。还有 3 项任务把其中一篇编者按列为对读来源。空白只表示尚无已知备注。纠错时请保留任务编号。[逐条依据](../atlas-flags.json)中 `publisher` 表示核对过出版方页面，`title` 表示依据题名判断。

## Which papers cross the split?

A task can mention a second paper. Splitting on the task ID alone can therefore put one paper on both sides. The [notebook](../notebooks/atlas.ipynb) treats each comparison as a link, follows links in either direction and finds 4,738 connected components. It keeps every row, including those flagged above.

| For 8,000 working rows and 2,000 held-out rows | Split by task | Split by connected component |
| --- | ---: | ---: |
| Held-out primary DOIs also seen in the working set | 637 | 0 |
| Distinct DOIs on both sides, counting primary and comparison DOIs | 1,518 | 0 |
| Comparison links crossing the split | 1,871 | 0 |

The [split table](https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/atlas-splits-2026-12-19.csv) joins on `task_id`. The smallest ID in each component is its `group_id`. Both `row_split` and `group_split` use `work` or `held`. Recompute the table by setting `save = True` in the final code cell in a fresh directory.

This is a reproducible example of DOI overlap. Keeping components together changes field proportions. It cannot separate shared question templates, alternate identifiers, unrecorded references or earlier model training.

按固定规则留出 2,000 条后，其中 637 篇主论文仍被工作集列为对读来源。把直接或间接关联的任务放在同一侧后，这项重叠为零。该方法会改变学科比例，不能排除共享模板、同文多 DOI、未登记引用或预训练中的重叠。

## Rebuild and cite

From the `atlas-2026-12-19` tag, run Node.js 20+ with an unused output path. Generation is offline. The exporter checks the original snapshot against its provenance file and uses the same translations as the website.

```sh
node tools/export_atlas.cjs openscilang-atlas-2026-12-19.csv
node --test tests/export-atlas.test.js
```

The CSV SHA-256 is `a4ca88ca4c0c9031b499230df2608f381bbd9dc1cbdb62c9d6a943d6e6280514`. In Jupyter, place this file in the working directory for offline use. Otherwise the notebook retrieves the pinned file and verifies its digest before reading it.

Suggested citation — OpenSciLang contributors (2026). *OpenSciLang Research Atlas*, snapshot 2026-12-19. [Versioned dataset](https://github.com/Ephemeral6/OpenSciLang/releases/tag/atlas-2026-12-19).

Cite the original papers you use by DOI. The [project license](../LICENSE) covers original project code. Consult [Crossref's metadata guidance](https://www.crossref.org/documentation/retrieve-metadata/) and the relevant publisher for reuse terms. The CC BY 4.0 filter reflects [version-specific license metadata](https://www.crossref.org/documentation/schema-library/markup-guide-metadata-segments/license-information/) for 9,972 versions of record and 28 accepted manuscripts. Check the applicable version before reuse.

引用时注明项目、快照日期和实际使用的论文 DOI。许可元数据标记涉及 9,972 个出版版和 28 个接受稿，复用前需逐条核对版本及适用条件。
