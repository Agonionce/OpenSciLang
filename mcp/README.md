# OpenSciLang MCP

[Interactive setup](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mcp) · [Release files](https://github.com/Ephemeral6/OpenSciLang/releases/tag/mcp-0.2.0) · [MCP Registry](https://registry.modelcontextprotocol.io/?q=OpenSciLang) · [中文](#中文)

Give your agent a detector with four unknown event counts. Two calibration schedules report exact weighted totals. What can the measurements identify? Ask the agent to build competing explanations and check the certificate against the same rules as the browser lab.

## Try the server first

[Download the local check](https://ephemeral6.github.io/OpenSciLang/mcp/clients/openscilang-check-0.2.0.zip) · [SHA-256](https://ephemeral6.github.io/OpenSciLang/mcp/clients/openscilang-check-0.2.0.zip.sha256) · [Check source](clients/check.cjs) · [Bilingual instructions](clients/CHECK.md)

Compare the ZIP checksum and extract the whole archive. Open a terminal in the extracted folder. With Node.js 20+ run the following command.

```sh
node check.cjs
```

The check starts the same local server as the 0.2.0 desktop release, lists six tools, requests the two L3 IDs and checks that `audit_reference` keeps the version in `1109.4897v2`. It closes the process after the test. It requires no npm install, model, internet access or settings changes. It does not test your editor.

To connect, [choose a client and run a second check](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&example=probe#mcp). The test ZIP also includes the editor helper described below. You can reuse that folder.

## Connect one client

**Codex CLI or Claude Code** · [Install the native plugin](../plugins/) to get six tools and two skills together. It starts with Node.js 20+ from the installed files, with no package download on first launch. If you already configured this server, keep just one connection.

Already have Docker? [Run the tools in a container](#docker) without installing Node.js on the host.

For npx setups use Node.js 20+ and npm with npx. The first launch fetches a versioned package from GitHub. The archive contains the server, its runtime libraries, their licenses and two source-only input files. To work without the package manager at runtime, use the [offline setup](#offline-setup).

### In your editor

Choose one setup. The links open the OpenSciLang setup panel with a connection test. Check the command and merge only the `openscilang` entry into an existing file. Downloaded JSON examples use neutral filenames. If you opt for manual setup, use the project paths below.

| Setup and connection test | Project file | Example JSON | Client reference |
| --- | --- | --- | --- |
| [VS Code · Copilot](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=copilot&example=probe#mcp) | `.mcp.json` | [mcpServers](clients/copilot.json) | [Native Copilot configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) |
| [VS Code · Editor-managed](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=vscode&example=probe#mcp) | `.vscode/mcp.json` | [servers](clients/vscode.json) | [VS Code installation links](https://code.visualstudio.com/api/extension-guides/ai/mcp) |
| [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=cursor&example=probe#mcp) | `.cursor/mcp.json` | [mcpServers](clients/cursor.json) | [Local install links](https://docs.grok.com/build/agents-window/mcp/install-links) |

For a new Copilot setup in VS Code use the first row. The last two rows also offer an **Open** button for desktop apps with the corresponding URL handler. If the browser cannot open your editor, copy the JSON. Each configuration runs the same versioned server with Node.js 20+ and npx.

In a new chat, ask the agent to call `list_challenges` with `level: 3` and `lang: "en"`. Inspect the tool call. It should return both `mixed-samples` and `tank-order`. For a harder task, [try the L4 periodic mesh proof](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=copilot&example=proof#mcp). Keep the agent's first answer for independent review. To remove the integration, remove the server in your editor or delete only its entry in the project file.

**Local editor ZIP** · [Download 0.2.0](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-editors-0.2.0.zip) · [SHA-256](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-editors-0.2.0.zip.sha256) · [Instructions](clients/OFFLINE.md)

Check the digest and extract the entire ZIP. Inside that folder, run `node setup.cjs copilot`, `node setup.cjs vscode` or `node setup.cjs cursor`. Use this output in place of the online example. It uses absolute paths to Node and the included server, so the tools can start without npx or internet access. The helper only prints JSON. The ZIP contains the original [MCPB](https://github.com/Ephemeral6/OpenSciLang/releases/tag/mcp-0.2.0) files plus the [helper](clients/setup.cjs) and bilingual instructions. To rebuild from that release in a fresh directory, run `python tools/package_editors.py openscilang-0.2.0.mcpb dist` from the repository root.

### Other clients

**[Codex CLI](https://developers.openai.com/codex/mcp)**

```sh
codex mcp add openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz openscilang-mcp
```

**[Claude Code](https://code.claude.com/docs/en/mcp)**

```sh
claude mcp add --scope local --transport stdio openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz openscilang-mcp
```

**[Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)**

Download [openscilang-0.2.0.mcpb](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-0.2.0.mcpb). Compare its SHA-256 with [the release checksums](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/SHA256SUMS) before installation. In the advanced settings for desktop extensions, choose **Install Extension** and select the file. The bundle is unsigned and distributed directly by this project. Check your organization's extension policy. Updates are manual.

```text
b0eb76b6e246dcaa3b7d2128ae308893558dc77af8f34e85ac0115fca5f5532d  openscilang-0.2.0.mcpb
```

**Other stdio clients** that use an `mcpServers` object can add this entry to their existing configuration.

```json
{
  "mcpServers": {
    "openscilang": {
      "command": "npx",
      "args": [
        "-y",
        "--ignore-scripts",
        "--package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz",
        "openscilang-mcp"
      ]
    }
  }
}
```

### Docker

[Copy the build command and client JSON](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&client=docker&example=probe#mcp) · [Dockerfile](https://github.com/Ephemeral6/OpenSciLang/blob/a6180d67e61d2a2a0526ba3ed90681bdb627842a/Dockerfile) · [Client file](clients/docker.json)

With Docker running Linux containers, build once on the machine that will run your MCP client. Docker fetches a pinned public Git revision and Node base image. The image includes the released server, both prompt files and licenses. It needs no package install.

```sh
docker build --network=none -t openscilang-mcp:0.2.0 https://github.com/Ephemeral6/OpenSciLang.git#a6180d67e61d2a2a0526ba3ed90681bdb627842a
```

Merge the `openscilang` entry in [docker.json](clients/docker.json) under `mcpServers`. Your client must be able to start Docker with access to that local image. Keep `-i` for stdio and leave the TTY off. The command disables image pulls, external networking and root filesystem writes. It passes no host files or API keys. The model client runs separately and may still send prompts to its provider.

Restart the client and ask for `list_challenges` at level 3. Expect `mixed-samples` and `tank-order`. To uninstall, remove that entry, exit the client and run `docker image rm openscilang-mcp:0.2.0` if no other clients use it.

To check a local change, build with `docker build --network=none -t openscilang-mcp:0.2.0 .` at the repository root. With the test dependencies installed via `npm ci --prefix mcp --ignore-scripts`, run `node mcp/verify.cjs --docker`. The [container test](../.github/workflows/mcp-container.yml) checks the checkout and the public build independently.

## Review your own paper

> Call OpenSciLang’s audit_reference with {"reference":"1109.4897v2","lang":"en"}. Return only the input field and keep the exact edition.

Replace the reference with a DOI or arXiv ID. You can also [import from Zotero or BibTeX](https://ephemeral6.github.io/OpenSciLang/paper.html?lang=en) and choose **Copy MCP request**. The tool uses the same general prompt as the browser, including for papers outside both collections. It accepts common DOI syntax and arXiv identifiers or their doi.org and arxiv.org URLs. It checks syntax locally. It cannot confirm that a paper exists, obtain its text or judge the result.

If `needsEdition` is true, identify the actual arXiv version before comparing answers. Preserve any supplied version. Use the [numbered handout prompts](../prompts/discovery/) for exact reproductions of tasks 01–09.

## Try two conversations

Start a new chat. Keep the solver away from reference answers and save its first attempt before any checker feedback.

> Use OpenSciLang’s get_challenge with id mixed-samples. Solve it independently and preserve the exact first answer. Pass the JSON certificate as a string and the proof separately to check_submission. Explain which steps still need review.

In a separate chat with source access, try this.

> Call audit_source without an id. Give me the citation. Read the original if accessible, choose a consequential claim, test a hidden assumption and give a control. Report missing evidence explicitly. Do not read OpenSciLang submissions or assume the paper contains an error.

| Tool | Example arguments | Scope |
| --- | --- | --- |
| `list_challenges` | `{"level":3}` | Ten structured challenges, optional level and language |
| `get_challenge` | `{"id":"mixed-samples","lang":"en"}` | Original prompt, including answer format |
| `check_submission` | `{"id":"mixed-samples","answer_json":"{}","derivation":"draft"}` | Example of an invalid certificate. Supply the original JSON **string** to preserve duplicate keys and number notation. |
| `list_sources` | `{"collection":"readings","query":"wave","offset":0}` | Ten citations per page. Use the returned `nextOffset`. |
| `audit_source` | `{"id":"ref-6fda25e2f20d","lang":"zh"}` | Citation and instructions only. Omit the ID to sample one of 79 sources. |
| `audit_reference` | `{"reference":"10.3847/1538-3881/ac8dee","lang":"en"}` | Public reference, canonical URL, edition flag and blind prompt. |

For title, year and ID searches, choose `readings` for this release’s 235 references or omit the collection to use the 79 original `casebook` sources. An exact DOI or arXiv query searches both by default. Use the returned source ID with `audit_source`. A miss does not imply that the identifier is invalid. Use `audit_reference` directly to review an unlisted paper.

The [79 open audits](../casebook/METHOD.md) have no machine score. Use `check_submission` only for the [ten structured tasks](../docs/research.md). It returns the same statuses as `research.cjs`.

- L1 checks three finite grids. Only this level can return `correct`.
- L2–L4 check exact certificates. `missing-proof` asks for a separate derivation. `review` means that the certificate checked and text was supplied. The reasoning still needs independent review.
- L5 checks required fields, a listed URL and basic formatting. Even a false claim may receive `review`. Verify the original text, model, assumptions and calculation separately.

The tools use local standard input and output. They do not download papers, run submitted code, call a model, upload responses or write answers to disk. Your MCP client controls the conversation, logging and any external source access. Public exercises and retries cannot measure unseen-task performance.

## Offline setup

If npx times out or the client cannot reach GitHub, download the [0.2.0 tarball](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz) once on a connected machine. Check its SHA-256 using `sha256sum`, `shasum -a 256` or PowerShell `Get-FileHash`. Stop if the digest differs. Extract into an empty directory. Keep the entire `package` folder together.

如果 npx 启动超时，可先在联网设备下载 [0.2.0 离线包](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-mcp-0.2.0.tgz)，用 PowerShell 的 `Get-FileHash` 或 `shasum -a 256` 核对下方 SHA-256。一致后解压至空目录，保留完整的 `package` 文件夹。

```text
820b807bfc284c9dda970f7ebeeaf873488231746e58b208db9ec7fbb81d78cb  openscilang-mcp-0.2.0.tgz
```

Use **one** command with the actual absolute path. Run Claude Code’s command in the project directory. If already configured, [remove the old entry](#removal) first. The server needs Node.js 20+ and starts without npm or network access. Your model and external papers may still require a connection.

选用一条命令，把引号内的内容换为解压后文件的绝对路径。Claude Code 命令请在项目目录运行。已配置过的用户请先[移除旧配置](#removal)。本地工具仅需 Node.js 20 或更高版本，模型和文献访问仍可能需要联网。

```sh
codex mcp add openscilang -- node "/absolute/path/to/package/server/index.cjs"
```

```sh
claude mcp add --scope local --transport stdio openscilang -- node "/absolute/path/to/package/server/index.cjs"
```

## Removal

Remove the server with `codex mcp remove openscilang` or `claude mcp remove --scope local openscilang` in the same project. For a desktop extension use the client’s extension manager.

## Verify a build

The website's local check ZIP uses the runtime and license files from the versioned plugin. Run `python tools/package_mcp_check.py` to rebuild the ZIP and its SHA-256 file. Use `python tools/package_mcp_check.py --check` to compare the archive with those files and the client scripts. Run `node --test tests/mcp-local-check.test.js` to try the bundled server over stdio with no editor configuration.

From a trusted checkout, run these commands with Python 3.11+ and Node.js 20+. The tests use an actual stdio client without an AI model. The package builder does not publish anything.

```sh
cd mcp
npm ci --ignore-scripts
npm test
cd ..
node --test tests/mcp.test.js
python tools/package_mcp.py ../mcp-dist
```

To check the shipping artifact, unpack the MCPB as a ZIP, then run `node mcp/verify.cjs /absolute/path/to/server/index.cjs`. The bundle includes the pinned SDK, dependency licenses and the release reading list. Compare its SHA-256 with `packages[0].fileSha256` in the [release descriptor](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/server.json). The server name is `io.github.Ephemeral6/openscilang`.

The [release snapshot](readings.json) contains only IDs, citations and links. Six of the nine handout references overlap the 232 eligible DOIs. The website can grow between releases. Compare the snapshot with the current site using `node mcp/build-readings.cjs --check`. Rebuild it without the flag when preparing a new release and review the metadata and counts before packaging.

## 中文

**先试运行服务器。** [下载自检包](https://ephemeral6.github.io/OpenSciLang/mcp/clients/openscilang-check-0.2.0.zip)，对照 [SHA-256](https://ephemeral6.github.io/OpenSciLang/mcp/clients/openscilang-check-0.2.0.zip.sha256) 核验后完整解压。在解压目录用 Node.js 20 及以上版本运行 `node check.cjs zh`。自检与 0.2.0 桌面版使用同一服务，核对 6 个工具、两个 L3 题号和 arXiv 版本号，随后关闭服务。无需联网、模型或 npm 安装，不改配置。

**再验证客户端。** [选择客户端，复制连接测试提示词](https://ephemeral6.github.io/OpenSciLang/zh/research.html?example=probe#mcp)。请核对实际的工具调用。自检包中已有编辑器配置助手，可直接使用同一解压目录。[自检说明](clients/CHECK.md#中文) · [核对脚本](clients/check.cjs)

[按客户端复制命令](https://ephemeral6.github.io/OpenSciLang/zh/research.html#mcp) · [下载桌面扩展](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-0.2.0.mcpb) · [校验文件](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/SHA256SUMS) · [MCP 官方目录](https://registry.modelcontextprotocol.io/?q=OpenSciLang)

**Codex CLI 或 Claude Code** 可以[安装插件](../plugins/#中文)，同时接入六个工具和两个技能。插件从本机文件启动，需要 Node.js 20+，首次运行无需下载服务包。已有服务时请选择一种接入方式。

### 指定一篇论文

> 调用 OpenSciLang 的 audit_reference，传入 {"reference":"1109.4897v2","lang":"zh"}。只返回 input 字段，保留原文版本。

可直接换成自己的 DOI 或 arXiv 编号，也可[从 Zotero 或 BibTeX 选择论文](https://ephemeral6.github.io/OpenSciLang/zh/paper.html)，再点“复制 MCP 审读指令”。工具在本地检查标识格式，使用与网页一致的通用题面。库外论文也能生成题面。工具不核实原文是否存在，不下载全文。`needsEdition` 为真时，应记录实际查阅的预印本版本。复现 01–09 号试题请用[对应的专用题面](../prompts/discovery/)。

用 `list_sources` 按标题、年份或编号搜索时，默认检索原来的 79 份来源。传入 `{"collection":"readings"}` 可浏览本版收录的 235 篇文献，每页 10 条。完整 DOI 或 arXiv 标识默认精确查询两份清单。将返回的编号交给 `audit_source` 可提取题面，省略编号时只从原来的 79 份来源中抽题。

### Docker 本地运行

[复制构建命令和客户端配置](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=docker&example=probe#mcp) · [查看 Dockerfile](https://github.com/Ephemeral6/OpenSciLang/blob/a6180d67e61d2a2a0526ba3ed90681bdb627842a/Dockerfile) · [配置文件](clients/docker.json)

在运行 MCP 客户端的电脑上启动 Docker，选择 Linux 容器。首次构建需要联网拉取固定版本的公开仓库和 Node 基础镜像。本机无需另装 Node.js。

```sh
docker build --network=none -t openscilang-mcp:0.2.0 https://github.com/Ephemeral6/OpenSciLang.git#a6180d67e61d2a2a0526ba3ed90681bdb627842a
```

构建成功后，将 [docker.json](clients/docker.json) 中的 `openscilang` 项合并到客户端的 `mcpServers` 中。客户端需要能启动 Docker 并找到这个本地镜像。保留 `-i`，不要加 `-t`。工具容器使用只读根文件系统，禁用外网和自动拉取镜像，未挂载本机目录或传入密钥。模型客户端仍可能将对话发给服务商。

重启客户端，请它调用 `list_challenges` 查询 L3，应返回 `mixed-samples` 和 `tank-order`。卸载时删除该配置项并退出客户端。确认其他客户端不再使用这个镜像后，可运行 `docker image rm openscilang-mcp:0.2.0`。

### 在编辑器里接入

三种方式选一种。打开链接可以预览命令、复制设置或下载 JSON。需要 Node.js 20+ 与 npx。如果项目已有配置文件，请只合并 `openscilang` 这一项。

| 设置与连接检查 | 项目根目录下的文件 | 配置示例 |
| --- | --- | --- |
| [VS Code · Copilot](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=copilot&example=probe#mcp) | `.mcp.json` | [mcpServers](clients/copilot.json) |
| [VS Code · 编辑器管理](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=vscode&example=probe#mcp) | `.vscode/mcp.json` | [servers](clients/vscode.json) |
| [Cursor / Grok Build](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=cursor&example=probe#mcp) | `.cursor/mcp.json` | [mcpServers](clients/cursor.json) |

在 VS Code 中新配置 Copilot 时使用第一行。后两种方式也可以点击按钮打开桌面编辑器。若浏览器没有对应的应用处理程序，请手动合并 JSON。新开对话，让 Agent 用 `level: 3`、`lang: "zh"` 调用 `list_challenges`，在工具记录里核对是否返回了 `mixed-samples` 和 `tank-order`。再试试 [L4 周期网格证明题](https://ephemeral6.github.io/OpenSciLang/zh/research.html?client=copilot&example=proof#mcp)。移除时在客户端删除该服务，或只删除相应配置项。

如果不想依赖 npx，下载[编辑器离线包](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-editors-0.2.0.zip)，核对 [SHA-256](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.2.0/openscilang-editors-0.2.0.zip.sha256) 后完整解压。进入解压目录，按上表顺序选用 `node setup.cjs copilot`、`node setup.cjs vscode` 或 `node setup.cjs cursor`。命令只打印 JSON，其中使用本机绝对路径，请勿公开。用输出的配置代替在线示例。[离线包说明](clients/OFFLINE.md#中文)

### 其他客户端

Codex CLI 和 Claude Code 使用上面的命令，需要 Node.js 20+ 和 npx。首次启动会从 GitHub 下载指定版本。Claude Desktop 用户请先核对 SHA-256，再到扩展的高级设置中安装下载的 MCPB。此包没有签名，更新需要手动安装，组织策略可能限制使用。首次下载超时或无法联网时，可使用[离线启动命令](#offline-setup)。

新开对话试试下面的提示词。

> 用 OpenSciLang 的 get_challenge 取 mixed-samples 的中文题面，语言选 zh。独立求解并保留首答，再用 check_submission 核验证书。answer_json 请用原始 JSON 字符串，derivation 单独传入文字推导。指出哪些步骤仍需人工复核。

> 用 audit_source 随机抽取一份来源，语言选 zh。独立查阅原文并选择有实质影响的命题，检验一个隐含假设，给出反例或支持结论的推导和对照。无法访问原文时说明缺口。不要查阅已有投稿，也不要预设论文有错。

十道结构化挑战和 79 份开放审读题相互独立。L1 只检查指定网格。L2–L4 验证数学证书，文字推导需人工评审。L5 只检查报告格式和网址，`review` 表示待复核。独立审读题没有自动分数。工具不访问网络、不执行投稿、不上传或保存答案。会话记录和外部检索由所用客户端控制。

移除配置可运行 `codex mcp remove openscilang` 或在同一项目下运行 `claude mcp remove --scope local openscilang`。
