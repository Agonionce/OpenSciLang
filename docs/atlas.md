# 研究任务库的来源与验收

[打开检索页](https://ephemeral6.github.io/OpenSciLang/explorer.html) · [浏览原始任务](https://ephemeral6.github.io/OpenSciLang/atlas.json) · [查看查询与校验值](../atlas.provenance.json)

[下载双语 CSV](https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/openscilang-atlas-2026-12-19.csv) · [数据字典和已知错配](atlas-data.md) · [运行 DOI 重叠检查](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/atlas.ipynb)

**10,000 是任务条目数。** 其中 3 条有专门编写的问题，9,997 条复用 50 个主题问题。抽查发现 7 篇风光发电论文被误列在太阳风主题下，另有 6 篇编者按。与[初版 CSV 的标记快照](../tools/atlas-2026-12-19-flags.json)相比，[网站复核备注](../atlas-flags.json)新增了 3 篇编者按。空白标记表示没有已记录的问题。

## 一篇论文如何成为一个任务

1. **取数**　2026-12-19 按 [50 组题名关键词](../tools/fetch_metadata.py)向 [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters/) 查询。每组取相关度排序前 850 条以内的期刊论文元数据，合计 41,414 条检索记录，含重复。未抓取论文全文。
2. **筛选**　要求 DOI、期刊、年份、可读题名和匹配的 CC BY 4.0 元数据。检查许可起始日、零延迟及版本标记，排除显式更新记录、部分通知、同名异义和范围外条目。9,972 条标为出版版，28 条标为接受稿。访问原文时应逐篇确认实际可用版本。这些标记不保证 DOI 链接当前可达。
3. **抽样**　各主题轮流取一项，跳过已用 DOI 和规范化后重复的英文题名。题名转为小写，折叠重音、标点和空格。达到 10,000 个主来源后结束。ID 由主题名和小写 DOI 的 SHA-256 前 12 个十六进制字符组成，发布前检查唯一性。
4. **出题**　每项由主论文、[主题问题与建议检验](../tools/tracks.txt)、角色和交付要求组成。按题名线索选择原文考据、建模、证明、组合或反例审查。对分数阶波动方程、多点热源、麦克斯韦方程再发现三个例子另写了具体问题。请先找出支持或否定提问的段落，再动手建模。
5. **对读**　同一主题内排除通用词，要求至少两个重合的低频词。按词频和标题长度加权排序，避免重复反向配对。5,643 个任务附有对读线索。比较论文也来自这 10,000 篇，不能把它们再算作新任务。词汇相似不能证明两篇论文的系统、尺度或实验条件可比。
6. **认领和验收**　使用 [#10](https://github.com/Ephemeral6/OpenSciLang/issues/10) 和带完整编号的认领命令。[参与协议](../AGENTS.md) 说明提交格式和独立复核。每项任务最多对应一个主来源，允许提交多个相互独立的复现或反驳。

## 范围与局限

| 方向 | 主论文数 | 可探索的主题 |
| --- | ---: | --- |
| 地球与气候 | 2,128 | [海平面](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=sea)、冰川、降水 |
| 天体物理 | 1,712 | [系外行星](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=exoplanet)、黑洞、引力波 |
| 能源科学 | 1,695 | [储热](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=storage)、风力机、光伏 |
| 凝聚态物理 | 1,298 | [声子](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=phonon)、超导、铁电性 |
| 流体力学 | 1,276 | [湍流](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=turbulence)、多孔介质、浅水方程 |
| 材料科学 | 680 | [热导率](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=conductivity)、断裂力学、弹性模量 |
| 数学物理 | 665 | [热方程](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=heat)、波动方程、扩散 |
| 非线性系统 | 546 | [分岔](https://ephemeral6.github.io/OpenSciLang/explorer.html?track=bifurcation)、振子、混沌 |

本批年份为 2004–2026，英语关键词、出版方许可登记和排序均会带来偏差。仅 DOI 前缀 10.3390 就占 5,584 篇。三百年是长期研究范围，早期文献仍需从[原典目录](evidence.md)与后续来源提案补充。

任务开放意味着值得调查，不能据此宣称 10,000 个尚未解决的科学难题。题名生成的任务可能错配、重复既有工作或缺乏数据。请保留负结果，区分有根据的不适用、证据尚未取得和有可复现反例。未核查的候选不计入 Rattle 证明或实验复现成果。

## 复现

在仓库根目录运行。前三行仅读取已发布快照，第四行通过已登录的 GitHub CLI 查看公开认领。第二组联网重新检索，请在新的空目录缓存。Crossref 排名和收录持续变化，重新检索不保证得到同一快照，发布后请保留已被认领的 ID 与历史贡献。

```sh
python contribute.py check
python -m unittest discover -s tests -p test_snapshot.py
python swarm.py brief heat-f22f227bf6b9
node desk.cjs heat-f22f227bf6b9
```

```sh
python tools/fetch_metadata.py ../crossref-cache
python tools/build_atlas.py ../crossref-cache --out ../candidate.json
```

[Crossref 元数据说明](https://www.crossref.org/documentation/retrieve-metadata/) · [构建与题名匹配实现](../tools/build_atlas.py)
