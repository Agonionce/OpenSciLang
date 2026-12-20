# Website source · 网站源码

[Repository map · 仓库目录](../docs/README.md#repository-map) · [Translation and generation · 翻译与生成](../CONTRIBUTING.md#website-translations--官网翻译)

| Folder · 目录 | Responsibility · 用途 | Example · 示例 |
| --- | --- | --- |
| [shared/](shared/) | Common styling and language selection · 通用样式与语言切换 | [lang.js](shared/lang.js) |
| [desk/](desk/) | Homepage, task explorer, claims and submissions · 首页、任务、认领与投稿 | [explorer.js](desk/explorer.js) |
| [papers/](papers/) | Bibliographies, paper selection and casebook · 书目、选文与案例库 | [paper-source.js](papers/paper-source.js) |
| [reports/](reports/) | Figure 9 and classification reports · 图 9 与分类报告 | [report-core.js](reports/report-core.js) |
| [experiments/](experiments/) | Physics models and interactive experiments · 物理模型与交互实验 | [orbit-model.js](experiments/orbit-model.js) |
| [research/](research/) | Agent challenges, certificates and replays · Agent 挑战、证书与回放 | [research-core.js](research/research-core.js) |

## Edit a page · 修改页面

1. Edit the root HTML, including its Chinese attributes. Keep the published URL stable. For example, [orbit.html](../orbit.html) loads its model, controls and stylesheet from [experiments/](experiments/).
2. Run the commands below at the repository root. The generator writes the Chinese pages in [zh/](../zh/) and updates discovery files.
3. Open both languages. Some models also run in Node, the MCP server or the offline kits. Check their imports when moving files.

1. 在根目录 HTML 内修改英文和中文属性，保留已有页面网址。例如 [orbit.html](../orbit.html) 的模型、交互脚本和样式都在 [experiments/](experiments/)。
2. 在仓库根目录运行下列命令，生成 [zh/](../zh/) 下的中文页面并更新站点索引。
3. 复查两种语言。部分模型也供 Node、MCP 服务和离线工具包使用，移动时请同步检查引用。

```sh
python tools/localize_site.py
python tools/localize_site.py --check
python -m unittest discover -s tests
node --test
```

For a local preview, run `python -m http.server 8000 --bind 127.0.0.1` from the repository root. Open [English](http://127.0.0.1:8000/?lang=en) or [中文](http://127.0.0.1:8000/zh/). No frontend build step is required.

本地预览时在仓库根目录启动上述 HTTP 服务即可，无需额外编译前端。
