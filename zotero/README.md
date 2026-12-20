# OpenSciLang for Zotero

[Paste from Zotero](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#zotero) · [Set up the Locate menu](https://ephemeral6.github.io/OpenSciLang/zotero/locate.html?lang=en) · [中文](#中文)

Use one library item to start an independent audit. Select several to create a reading list or download one agent prompt per line. No Zotero plugin, account key or library database is needed.

## For a reading group

1. In [Zotero Settings → Export](https://www.zotero.org/support/preferences/export#quick_copy), choose **RIS** or **BibTeX** for Quick Copy. Remember the old setting if you want to switch back.
2. Select the items in the middle pane. Press **Ctrl + Shift + C** or **⌘ + Shift + C** on Mac. [Paste the entries here](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#zotero) and select **Read identifiers**. A formatted citation will not work.
3. Check the identifiers and editions. Pick one paper for an audit or 2–20 for a group. Each JSONL entry contains a prompt and a source link. RIS requires an explicit `DO`. BibTeX prefers a DOI over an arXiv eprint.

Zotero can move preprint details to a note. When the DOI, eprint and archive type fields are absent, the importer accepts a single literal `url` such as `https://arxiv.org/abs/1109.4897v2`. It ignores notes. Try the [nine-paper bibliography](../lesson/nine.bib) and check for three versioned preprints alongside six DOIs. If a version is missing, enter the versioned arXiv ID directly.

Prefer your usual copy settings? [Import an exported file](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#ris) or try [three example papers](../lesson/club.ris). The page processes up to 2 MiB locally. List links contain the selected identifiers. Share only public material.

## For a single DOI

[Preview an audit](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#p/10.3390%2Fs20051490) before changing anything. The [Locate helper](https://ephemeral6.github.io/OpenSciLang/zotero/locate.html?lang=en) also works [as a standalone HTML file](locate.html). It prepares a copy, with no installation or upload.

1. In Zotero, open Settings → Advanced → [Show Data Directory](https://www.zotero.org/support/zotero_data). Quit Zotero. Keep a separate backup of `locate/engines.json`. If the file is missing, use Quick Copy.
2. Choose that settings file in the helper. Compare the downloaded copy with the original. Only the [OpenSciLang entry](engine.json) should be appended. Alternatively append this object inside the existing array by hand. Never replace an array with the single object.
3. With Zotero closed, put the checked copy in the same folder as `engines.json`, replacing that file while retaining the backup elsewhere. Restart Zotero. Select one parent item with a DOI and choose **OpenSciLang** from the [Locate menu](https://www.zotero.org/support/locate) at the top of the right pane. Remove the entry with **Manage Lookup Engines**.

The template expands only the DOI field. Items without a DOI do not get a fallback title search. A nonempty invalid DOI may open a page with an error. Check the displayed identifier before opening the publication. The address carries the DOI in a URL fragment that the browser processes locally. Browser history and client logs may retain it. Opening the publication follows an external link.

[Default configuration](https://github.com/zotero/zotero/blob/bdd3b1df5941ae4626614c626d0f5280205a7e69/resource/schema/engines.json) · [Template handling in Zotero](https://github.com/zotero/zotero/blob/bdd3b1df5941ae4626614c626d0f5280205a7e69/chrome/content/zotero/xpcom/locateManager.js#L403-L465) · [Local checks](../tests/zotero.test.js)

## 中文

**一次选多篇。** 在 Zotero 的「设置 → 导出」中把快速复制格式设为 RIS 或 BibTeX。选中文献，按 **Ctrl + Shift + C**（Mac 用 **⌘ + Shift + C**），[粘贴并读取编号](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#zotero)。普通格式化引文无法解析。想保持原有快捷键设置，可以[直接导入文件](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#ris)。文件或粘贴文本最大 2 MiB。

检查文献编号和版本后再选题。选一篇生成复核任务，选 2 到 20 篇可分享清单或下载 JSONL。RIS 只读 DO 字段。BibTeX 优先使用 DOI，其次是标明 arXiv 的 eprint。分享链接里包含所选编号。

Zotero 可能将预印本信息移入笔记。若 DOI、eprint 和存档类型字段都缺失，工具会读取唯一的带版本号的摘要页网址，如 `url = {https://arxiv.org/abs/1109.4897v2}`。工具不从笔记中提取编号。可用[九篇书目](../lesson/nine.bib)测试，核对三篇预印本的版本号和六个 DOI。若缺少版本号，请直接输入带版本号的 arXiv 编号。

**常读单篇。** 先[预览传感器论文](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#p/10.3390%2Fs20051490)。要把入口加到 Zotero 桌面版，打开「设置 → 高级 → 显示数据目录」，完全退出 Zotero，将 `locate/engines.json` 另存一份备份。找不到此文件时可用快速复制。

用[本地工具](https://ephemeral6.github.io/OpenSciLang/zotero/locate.html?lang=zh)选择配置文件。核对新副本只在数组末尾增加了[这一个对象](engine.json)，再将副本放回原目录，文件名为 `engines.json`。也可手工把该对象追加到原数组，保留其余条目。请勿用单个对象覆盖整个数组。

重启 Zotero，选中有 DOI 的文献主条目，在右侧栏顶部的定位菜单中选择 OpenSciLang。可在「管理查找引擎」里移除。只有 DOI 字段用于生成链接。缺少 DOI 不会改用标题搜索。页面只检查编号格式。浏览器历史和客户端日志可能保留编号，打开原文时会访问外部网站。
