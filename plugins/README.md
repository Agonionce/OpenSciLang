# OpenSciLang plugin

[中文](#中文) · [Plugin files](openscilang/) · [Server source](../mcp/) · [Open a paper in the browser](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#draw)

**Ask your agent to find a counterexample, then inspect its proof.** The project hosts a plugin for [Codex CLI](https://developers.openai.com/plugins/build/plugins) and [Claude Code](https://code.claude.com/docs/en/plugins/install). Two skills guide independent paper reviews and structured challenges. Six read-only MCP tools run locally with Node.js 20+. The plugin includes the server and public prompts, with no hooks, package install scripts, API keys or extra startup download.

## Install once

Use a client with plugin support. Choose the [versioned ZIP](#install-from-a-zip) or the Git commands below. Review the source before trusting it. Both routes add a user-level marketplace named `ephemeral6`. If you already configured OpenSciLang MCP manually, keep only one connection.

**Claude Code** · [Try a connection test](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=claude-plugin&example=probe#mcp)

```sh
claude plugin install openscilang --marketplace Ephemeral6/OpenSciLang
```

If this client lacks the single-command shortcut, run `claude plugin marketplace add Ephemeral6/OpenSciLang` and then `claude plugin install openscilang@ephemeral6`.

**Codex CLI** · [Try the mesh proof](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex-plugin&example=proof#mcp)

```sh
codex plugin marketplace add Ephemeral6/OpenSciLang
codex plugin add openscilang@ephemeral6
```

For a local checkout, replace `Ephemeral6/OpenSciLang` with the path to the **repository root**. Reopen your client after installation. Check with `codex plugin list --marketplace ephemeral6` or `claude plugin details openscilang@ephemeral6` and `claude mcp list`.

### Install from a ZIP

[Plugin 0.3.0 ZIP](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.3.0/openscilang-plugin-0.3.0.zip) · [SHA-256](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.3.0/openscilang-plugin-0.3.0.zip.sha256) · [Release notes](https://github.com/Ephemeral6/OpenSciLang/releases/tag/plugin-0.3.0)

Check the ZIP against the published SHA-256, then extract it. Keep the directory containing `.agents` and `.claude-plugin` in place. Open a terminal in its parent directory. Choose one client and reopen it after installation.

**[Claude Code](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=claude-plugin&source=zip&example=probe#mcp)**

```sh
claude plugin install openscilang --marketplace ./openscilang-plugin-0.3.0
```

**[Codex CLI](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=codex-plugin&source=zip&example=probe#mcp)**

```sh
codex plugin marketplace add ./openscilang-plugin-0.3.0
codex plugin add openscilang@ephemeral6
```

## Gemini CLI

Start with a paper or a challenge. The [Gemini extension](../gemini-extension.json) bundles the [openscilang skill](../skills/openscilang/) and six local read-only MCP tools. Choose this extension or the [project skill](../docs/lab.md#install) in Gemini CLI. Remove duplicate OpenSciLang connections first.

Review the [manifest](../gemini-extension.json) and [server](openscilang/server/) before installing for your user account. Use a current Gemini CLI with Node.js 20+ and Python 3.11+ for the skill's arithmetic. The MCP server runs locally. Chat content can reach your model provider.

```sh
gemini extensions install https://github.com/Ephemeral6/OpenSciLang --ref=agent-kit-1.0.1
gemini extensions list
gemini mcp list
gemini skills list
```

If GitHub limits anonymous downloads, the CLI may offer to clone the whole repository. For a small download, get a `.openscilang.tar.gz` file and `SHA256SUMS.txt` from [Agent Kit 1.0.1](https://github.com/Ephemeral6/OpenSciLang/releases/tag/agent-kit-1.0.1). All three archives have identical contents. Verify the checksum, extract into a new directory and run `gemini extensions install ./directory` with its path.

Look for a connected server and an enabled skill, both named `openscilang`. In a fresh chat, try “Use list_challenges with level 3 and lang en. Return the IDs without solving.” Check for `mixed-samples` and `tank-order`. Then [open the challenge desk](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en) to test an answer. For removal run `gemini extensions uninstall openscilang`.

## Bring your own DOI

> Use paper-referee to call audit_reference with {"reference":"10.3847/1538-3881/ac8dee","lang":"en"}. Give me only the returned input.

Substitute any supported public DOI or versioned arXiv ID. This works offline even for unlisted citations. Read the paper separately before making claims. Use [Copy MCP request](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en) to send only the selected identifier and language from a bibliography.

## Run an L5 paper audit

Choose one of [nine papers](https://ephemeral6.github.io/OpenSciLang/paper-audits.html?lang=en#choose-03). The numbers match the [QR handout](../lesson/nine-en.pdf). Try this request in a fresh chat with plugin 0.3.0.

> Use paper-referee to give me only the English prompt for paper 03 in the nine-paper set. Do not open the paper or solve it.

Expect the [original prompt](openscilang/skills/paper-referee/references/03-en.txt) for arXiv 1109.4897v2. To run the investigation, ask a fresh agent to audit paper 03 using the same edition. Save its first response before opening the review.

The [18 plain text files](openscilang/skills/paper-referee/references/) contain the exact handout prompts in both languages. A DOI or arXiv request generates the general browser prompt. A numbered paper audit has no automatic score.

## Test the connection

> Call OpenSciLang's list_challenges with level 3 and lang en. Return only the task IDs from the tool. If the tool is missing, report the connection error.

Verify the tool call in your client. Expect `mixed-samples` and `tank-order`. If the server fails, confirm that the client can find `node` version 20+ and that its policy permits project plugins and local MCP servers.

| Skill | Try in a fresh chat |
| --- | --- |
| [paper-referee](openscilang/skills/paper-referee/SKILL.md) | Draw a citation with audit_source. Give me only the paper task. |
| [science-challenge](openscilang/skills/science-challenge/SKILL.md) | Get entropy-flux, solve it independently, keep your initial proof, then check the certificate. Which steps still need review? |

The plugin draws from [79 source prompts](../casebook/METHOD.md). The [browser draw](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en#draw) uses a separate collection with optional comparisons. Neither grants full-text access. The server makes no model calls. Your client can send text to its provider, and reading a paper can require external access. L2–L4 check certificates, L5 checks report structure, and open reviews have no automatic score. For the Python report reconstructor use the [standalone skill](../skills/openscilang/).

## Remove

In the client you used, remove the plugin. Only remove the marketplace if you added it for this plugin alone.

Reopen the client and check the installed list. Claude Code can retain cached files after uninstalling. The commands below remove registrations.

| Client | Plugin | Optional marketplace cleanup |
| --- | --- | --- |
| Claude Code | `claude plugin uninstall openscilang@ephemeral6` | `claude plugin marketplace remove ephemeral6` |
| Codex CLI | `codex plugin remove openscilang@ephemeral6` | `codex plugin marketplace remove ephemeral6` |

## Verify the bundle

The [portable manifest](openscilang/plugin.json) uses [Agent Plugins 1.0](https://agent-plugins.org/specification). The [Claude manifest](openscilang/.claude-plugin/plugin.json) names the same local entry point. Inspect the [Codex](../.agents/plugins/marketplace.json) and [Claude Code](../.claude-plugin/marketplace.json) catalogs. Neither catalog configures a project to run the plugin automatically.

Download the [MCP 0.2.0 bundle](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-0.2.0.mcpb). From this repository, run the following with Python 3.11+. The verifier first checks the archive SHA-256, then compares each server, input and license file byte for byte.

```sh
python tools/sync_plugin.py openscilang-0.2.0.mcpb --check
python tools/localize_site.py --check
node --test tests/plugin.test.js
```

Maintainers can rerun the command without `--check` to restore these files from the pinned bundle. See [build and verification steps](../mcp/#verify-a-build). The Node SDK integration test is `node mcp/verify.cjs plugins/openscilang/server/index.cjs` after installing the locked MCP development dependencies. The two plugin-specific skills use the `internal` metadata flag so the standalone Skills CLI does not offer them without their MCP server.

To build the plugin ZIP and checksum from the checked-out commit, run `python tools/package_plugin.py dist` with a fresh destination. The site generator copies the bilingual prompts from [prompts/discovery](../prompts/discovery/) into the skill. Run it without `--check` after editing a prompt.

## 中文

### Gemini CLI 扩展

扩展在用户目录中安装 [openscilang 技能](../skills/openscilang/)和六个本地只读 MCP 工具。请先检查[清单](../gemini-extension.json)和[服务端](openscilang/server/)。与[项目技能](../docs/lab.md#install)任选其一，避免重复添加同名 MCP 服务。使用新版 Gemini CLI 和 Node.js 20+，技能中的算术复算需要 Python 3.11+。MCP 在本地运行，对话可能发给模型服务商。

```sh
gemini extensions install https://github.com/Ephemeral6/OpenSciLang --ref=agent-kit-1.0.1
gemini extensions list
gemini mcp list
gemini skills list
```

如果 GitHub 限制匿名下载，CLI 可能提示克隆整个仓库。也可从 [Agent Kit 1.0.1](https://github.com/Ephemeral6/OpenSciLang/releases/tag/agent-kit-1.0.1) 下载任一 `.openscilang.tar.gz` 和 `SHA256SUMS.txt`。三份压缩包内容相同。核对校验值后解压到新目录，运行 `gemini extensions install ./directory`，将路径替换为实际目录。

检查 `openscilang` 服务已连接、技能已启用。新开对话，输入「请调用 list_challenges，设置 level 为 3，lang 为 zh。只返回题目编号，不求解。」应该看到 `mixed-samples` 和 `tank-order`。到[挑战区](https://ephemeral6.github.io/OpenSciLang/zh/research.html)检验答案。卸载命令为 `gemini extensions uninstall openscilang`。

### Codex CLI 与 Claude Code

**指定论文**　让 paper-referee 调用 `audit_reference`，传入 `{"reference":"10.3847/1538-3881/ac8dee","lang":"zh"}`，只返回 input 字段。也可从[自己的文献库](https://ephemeral6.github.io/OpenSciLang/zh/paper.html)选择论文，复制 MCP 审读指令。支持库外 DOI 和指定版本的 arXiv 编号。

**按题号独立审读**　[九篇论文](https://ephemeral6.github.io/OpenSciLang/zh/paper-audits.html#choose-03)与[扫码题单](../lesson/nine-zh.pdf)的编号相同。在装有 0.3.0 插件的新对话里试一下。

> 请用 paper-referee 只给我九篇题单中第 03 篇的中文题面。不要打开论文或解题。

核对[第 03 篇题面](openscilang/skills/paper-referee/references/03-zh.txt)，原文版本应为 1109.4897v2。另开对话要求 Agent 按题面独立审读，先保留首答再对照评审页。插件内置 18 份双语题面，读取题面无需联网，阅读论文需要另行访问原文。按 DOI 或 arXiv 编号生成的是普通审读题面，按题号才能取得原题。

需要 Node.js 20+ 和支持插件的客户端。选择固定版本 ZIP 或下方 Git 命令安装，二者都会添加用户级插件源 `ephemeral6`。请先核对来源。已有手动配置的 OpenSciLang MCP 时只保留一种接入方式。插件内含两个技能与六个只读工具，启动时无需另行下载服务包。

**固定版本**　[下载 0.3.0 插件 ZIP](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.3.0/openscilang-plugin-0.3.0.zip)，核对 [SHA-256](https://github.com/Ephemeral6/OpenSciLang/releases/download/plugin-0.3.0/openscilang-plugin-0.3.0.zip.sha256) 后完整解压。保留含有 `.agents` 和 `.claude-plugin` 的目录，在其上一级目录打开终端，按 [Claude Code](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=claude-plugin&source=zip&example=probe#mcp) 或 [Codex CLI](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=codex-plugin&source=zip&example=probe#mcp) 的本地命令安装。

**从 GitHub 安装**　准备 Git，选择下面一组命令。

**Claude Code** · [检查连接](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=claude-plugin&example=probe#mcp)

```sh
claude plugin install openscilang --marketplace Ephemeral6/OpenSciLang
```

旧版客户端如不支持单条命令，可先运行 `claude plugin marketplace add Ephemeral6/OpenSciLang`，再运行 `claude plugin install openscilang@ephemeral6`。

**Codex CLI** · [试做网格证明](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=codex-plugin&example=proof#mcp)

```sh
codex plugin marketplace add Ephemeral6/OpenSciLang
codex plugin add openscilang@ephemeral6
```

安装后重新打开客户端。先请 Agent 调用 `list_challenges`，设 level 为 3、lang 为 zh。核对真实调用记录，应出现 `mixed-samples` 和 `tank-order`。连接不上时检查客户端能否找到 Node.js、是否允许项目插件与本机 MCP。

- **独立审读**　用 paper-referee 调用 audit_source，从 79 份来源中抽一份，只给我原文与题面。需要首答后对读时，可另用[网页盲抽](https://ephemeral6.github.io/OpenSciLang/zh/paper.html#draw)，两者题库不同。
- **证明与核验**　用 science-challenge 获取 entropy-flux，独立证明，保留首答后再检查证书。哪些推理步骤仍需人工复核？

服务器在本机运行。客户端可能把内容发给模型提供方，查阅论文需要另行取得原文。L2–L4 仅核验证书，L5 仅检查报告结构，开放审读不自动评分。卸载请按[对应客户端的命令](#remove)移除插件，重启后核对已安装列表。Claude Code 卸载后可能保留缓存。若其他插件也使用该源，请保留插件源。上方[校验命令](#verify-the-bundle)可核对发布包摘要、程序、文献题面和许可证。
