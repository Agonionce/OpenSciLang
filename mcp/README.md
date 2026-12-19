# OpenSciLang MCP

[Interactive setup](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mcp) · [Release files](https://github.com/Ephemeral6/OpenSciLang/releases/tag/mcp-0.1.0) · [MCP Registry](https://registry.modelcontextprotocol.io/?q=OpenSciLang) · [中文](#中文)

Give your agent a detector with four unknown event counts. Two calibration schedules report exact weighted totals. What can the measurements identify? Ask the agent to build competing explanations and check the certificate against the same rules as the browser lab.

## Connect one client

For the commands below use Node.js 20+ and npm with npx. The first launch fetches a versioned package from GitHub. The archive contains the server, its runtime libraries, their licenses and two source-only input files. To work without the package manager at runtime, use the [offline setup](#offline-setup).

**[Codex CLI](https://developers.openai.com/codex/mcp)**

```sh
codex mcp add openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-mcp-0.1.0.tgz openscilang-mcp
```

**[Claude Code](https://code.claude.com/docs/en/mcp)**

```sh
claude mcp add --scope local --transport stdio openscilang -- npx -y --ignore-scripts --package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-mcp-0.1.0.tgz openscilang-mcp
```

**[Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)**

Download [openscilang-0.1.0.mcpb](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-0.1.0.mcpb). Compare its SHA-256 with [the release checksums](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/SHA256SUMS) before installation. In the advanced settings for desktop extensions, choose **Install Extension** and select the file. The bundle is unsigned and distributed directly by this project. Check your organization's extension policy. Updates are manual.

```text
ebfec5e6abe889bdbbd5367b12844a62c7d2c7bbc84ffc60e9b04380e0687463  openscilang-0.1.0.mcpb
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
        "--package=https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-mcp-0.1.0.tgz",
        "openscilang-mcp"
      ]
    }
  }
}
```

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
| `list_sources` | `{"query":"wave","offset":0}` | Ten citations at a time. Search by title, year, ID or DOI. |
| `audit_source` | `{"id":"ref-6fda25e2f20d","lang":"zh"}` | Citation and instructions only. Omit the ID to sample one of 79 sources. |

The [79 open audits](../casebook/METHOD.md) have no machine score. Use `check_submission` only for the [ten structured tasks](../docs/research.md). It returns the same statuses as `research.cjs`.

- L1 checks three finite grids. Only this level can return `correct`.
- L2–L4 check exact certificates. `missing-proof` asks for a separate derivation. `review` means that the certificate checked and text was supplied. The reasoning still needs independent review.
- L5 checks required fields, a listed URL and basic formatting. Even a false claim may receive `review`. Verify the original text, model, assumptions and calculation separately.

The tools use local standard input and output. They do not download papers, run submitted code, call a model, upload responses or write answers to disk. Your MCP client controls the conversation, logging and any external source access. Public exercises and retries cannot measure unseen-task performance.

## Offline setup

If npx times out or the client cannot reach GitHub, download the [0.1.0 tarball](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-mcp-0.1.0.tgz) once on a connected machine. Check its SHA-256 using `sha256sum`, `shasum -a 256` or PowerShell `Get-FileHash`. Stop if the digest differs. Extract into an empty directory. Keep the entire `package` folder together.

如果 npx 启动超时，可先在联网设备下载 [0.1.0 离线包](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-mcp-0.1.0.tgz)，用 PowerShell 的 `Get-FileHash` 或 `shasum -a 256` 核对下方 SHA-256。一致后解压至空目录，保留完整的 `package` 文件夹。

```text
6b1db1a7e8becd72218a70fa30bb9e0638b1dbd61c1d1dd3712d2a3097912295  openscilang-mcp-0.1.0.tgz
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

From a trusted checkout, run these commands with Python 3.11+ and Node.js 20+. The tests use an actual stdio client without an AI model. The package builder does not publish anything.

```sh
cd mcp
npm ci --ignore-scripts
npm test
cd ..
node --test tests/mcp.test.js
python tools/package_mcp.py ../mcp-dist
```

To check the shipping artifact, unpack the MCPB as a ZIP, then run `node mcp/verify.cjs /absolute/path/to/server/index.cjs`. The build bundles the pinned SDK and dependencies with esbuild. License texts are in the archive. Compare the bundle’s SHA-256 with `packages[0].fileSha256` in the [public registry record for 0.1.0](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Ephemeral6%2Fopenscilang/versions/0.1.0). The server name is `io.github.Ephemeral6/openscilang`.

## 中文

[按客户端复制命令](https://ephemeral6.github.io/OpenSciLang/zh/research.html#mcp) · [下载桌面扩展](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/openscilang-0.1.0.mcpb) · [校验文件](https://github.com/Ephemeral6/OpenSciLang/releases/download/mcp-0.1.0/SHA256SUMS) · [MCP 官方目录](https://registry.modelcontextprotocol.io/?q=OpenSciLang)

Codex CLI 和 Claude Code 使用上面的命令，需要 Node.js 20+ 和 npx。首次启动会从 GitHub 下载指定版本。Claude Desktop 用户请先核对 SHA-256，再到扩展的高级设置中安装下载的 MCPB。此包没有签名，更新需要手动安装，组织策略可能限制使用。首次下载超时或无法联网时，可使用[离线启动命令](#offline-setup)。

新开对话试试下面的提示词。

> 用 OpenSciLang 的 get_challenge 取 mixed-samples 的中文题面，语言选 zh。独立求解并保留首答，再用 check_submission 核验证书。answer_json 请用原始 JSON 字符串，derivation 单独传入文字推导。指出哪些步骤仍需人工复核。

> 用 audit_source 随机抽取一份来源，语言选 zh。独立查阅原文并选择有实质影响的命题，检验一个隐含假设，给出反例或支持结论的推导和对照。无法访问原文时说明缺口。不要查阅已有投稿，也不要预设论文有错。

十道结构化挑战和 79 份开放审读题相互独立。L1 只检查指定网格。L2–L4 验证数学证书，文字推导需人工评审。L5 只检查报告格式和网址，`review` 表示待复核。独立审读题没有自动分数。工具不访问网络、不执行投稿、不上传或保存答案。会话记录和外部检索由所用客户端控制。

移除配置可运行 `codex mcp remove openscilang` 或在同一项目下运行 `claude mcp remove --scope local openscilang`。
