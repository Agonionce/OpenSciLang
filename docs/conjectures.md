# 科学猜想库 · Scientific conjectures

[中文检索](https://ephemeral6.github.io/OpenSciLang/zh/conjectures.html) · [Browse in English](https://ephemeral6.github.io/OpenSciLang/conjectures.html?lang=en) · [JSON](../conjectures.json)

## 收录范围

2026-12-19 快照收录 Anthropic 于 2026-12-17 发布的 [Claude Conjectures 首批目录 Genome Gazing](https://conjectures.claude.com/genome-gazing)。Anthropic 的科学家与 Claude 智能体共同参与了筛选和整理。[技术报告图 1](https://assets.claude.com/2f8597c2309bb90e3d0ff585508583bc4a045f3b.pdf#page=3)记录了 270 条入选猜想。[公告](https://www.anthropic.com/conjectures)和[目录说明](https://conjectures.claude.com/about)介绍了筛选过程、实验进展和更新方式。

从目录的 270 个条目链接取得原始地址，逐一核对链接目标的标题与目录项，并从 URL 提取编号。编号从 1 到 324，中间有空缺。按编号排序后仍保留原 URL。保存的是链接、来源信息和 OpenSciLang 撰写的双语短标题，不包含原站全文、插图、序列或实验方案。短标题和七个主题由 AI 辅助整理，可能省略限定条件，引用时请查阅原文的准确范围和最新版本。

[31](https://conjectures.claude.com/genome-gazing/31)、[32](https://conjectures.claude.com/genome-gazing/32)、[33](https://conjectures.claude.com/genome-gazing/33)、[34](https://conjectures.claude.com/genome-gazing/34) 的页面在采集时明确标注实验支持。缺少此字段只表示本快照没有登记相应标注。原站可能修订条目，发布者的初步结果可能仅覆盖部分命题。项目尚未独立复核这些猜想。

The 2026-12-19 snapshot links to all 270 entries in Anthropic's first collection. The AI-assisted bilingual labels and topics are editorial aids. Cite the dated original for the precise claim. A publisher report records the source's assessment at capture time. An absent report leaves that assessment unknown. Independent review remains open for every entry.

## 从原图到练习

在浏览器中打开猜想库，可按原编号、项目 ID 或中英文关键词查找。勾选阅读范围可查看 10 条精选导读和 3 道练习。所有示例都基于公开图注或摘要中的汇总数字，仅检验推理的一步。

| 原始位置 | 页面检查 | 证据边界 |
| --- | --- | --- |
| [22 · 图 3a](https://conjectures.claude.com/genome-gazing/22) | 斑马鲨样本中两类转录本丰度为 4,080 与 141 TPM。计入假设增量 x 后，占比为 4080 / (4080 + 141 + x)。x 为 3,939 时恰好一半。 | TPM 表示每百万转录本数，增量是假设值。丰度无法确定嗅觉功能。 |
| [233 · 图 1b–c](https://conjectures.claude.com/genome-gazing/233) | 两次估计涉及 10 人与另外 5 人，来自同一数据集。 | 受试者没有重叠，外部数据复现仍待检验。 |
| [273 · 图 1b](https://conjectures.claude.com/genome-gazing/273) | 72 / 104 约为 69.2%。未匹配随机对照最高为 55%，按共同丢失筛选的对照最高为 92%。 | 分析纳入第六个关联较弱的基因。这里比较两个对照的最大值，无法据此确定共同丢失的成因。 |

## 本地使用

```sh
python swarm.py list --track claude-gg --search "shark GPR139" --json
python swarm.py brief claude-gg-22
python swarm.py run --demo --task claude-gg-22
python contribute.py check
python tools/check_genome_gazing.py
```

CLI 使用与网页相同的 JSON。每条生成一项 reader 考据任务，草稿要区分观察、推断、发布者报告和独立证据。网页和任务书不会自动下载原文。这组任务不使用 Atlas 的 #10 登记处，也不会加入默认批次。演示输出不能投稿。不同读者的复核、反例或负结果可依[投稿格式](../AGENTS.md)分别存入 `contributions/claude-gg-22/`，该例的来源 ID 为 `src-claude-gg-22`。目录检查只核对格式与归属。

本地预览可在项目根目录运行 `python -m http.server 8000 --bind 127.0.0.1`，打开 [中文页面](http://127.0.0.1:8000/zh/conjectures.html) 或 [English page](http://127.0.0.1:8000/conjectures.html?lang=en)。需要通过 HTTP 读取 JSON。只在可信的本机环境预览。

## 扩展到其他模型和学科

The catalog uses a collection namespace, a publisher and model, a discipline, and reusable bilingual topics. Add a collection to `collections`, including its publication date and snapshot date. Add labels for new fields and topics to the two dictionaries. Keep existing IDs stable. No change to the DOI atlas generator or its pinned snapshot is needed.

1. 在 [conjectures.json](../conjectures.json) 的 `fields`、`topics` 下登记学科和主题。每项用 `en`、`zh` 给出两种语言的名称。同一模型可以贡献多批目录。跨学科来源可以按主学科拆为多组，每条原始 URL 只收录一次。
2. 追加目录对象。为每一批选稳定的 `id`，保留 `publisher`、`model`、`name`、`field`、`url`、`published`、`accessed` 和 `entries`。`announcement` 可选。没有公布具体模型版本时只写公开的模型族。来源应能公开引用，核对复用条件后再收录。
3. 每条提供稳定的 `key`、同一来源主机的 HTTPS 原文 `url`、`topic` 及自主概括的 `en`、`zh`。非数字编号可用小写短名。任务 ID 由目录 ID、连字符和 key 拼成，来源 ID 再加 `src-` 前缀，总长不超过 80 个字符。禁止用展示顺序替代原编号。
4. 可选 `guide` 包含 `locator`、`en`、`zh`。练习绑定特定原图，新增时要核对数字并补充页面逻辑及测试。可选 `sourceReport` 仅允许 `support`、`against`、`inconclusive` 三种发布者标注。原文更新应记录修订和快照日期，保留旧 ID 及既有贡献。投稿或测试通过不会改写评审结论。
5. 用下面的离线检查核对 ID、URL、主题、双语页面和默认运行范围。网站会按数据生成来源与学科筛选项，只有一项时自动隐藏。新增来源需要独立核对出处和覆盖率。

以下为虚构的天文学测试目录片段。加入前还需定义 `astronomy` 和 `orbits` 两个双语名称。

```json
{
  "id": "example-stars",
  "publisher": "Example",
  "model": "Model B",
  "name": "Example sky survey",
  "field": "astronomy",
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
