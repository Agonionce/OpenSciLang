# OpenSciLang MCP 0.2.0 · Local check

[中文](#中文) · [Server release](https://github.com/Ephemeral6/OpenSciLang/releases/tag/mcp-0.2.0) · [Review the check](https://github.com/Ephemeral6/OpenSciLang/blob/main/mcp/clients/check.cjs)

Extract the entire ZIP. In a terminal in this folder, use Node.js 20 or newer.

```sh
node check.cjs
```

The check starts the bundled server over standard input and output, then closes it. It needs no editor, npm install, model, credentials or internet connection. It makes no changes to your configuration.

- Expect six tools and two L3 challenge IDs, `mixed-samples` and `tank-order`.
- The reference check must preserve `1109.4897v2` in the URL. The server builds a prompt without downloading the paper.
- An exit code of zero confirms the local server responded. Your editor and agent need a separate connection test.

If the command fails, check `node --version` and compare the original ZIP with the [published SHA-256](https://ephemeral6.github.io/OpenSciLang/mcp/clients/openscilang-check-0.2.0.zip.sha256). Extract all files into a fresh folder, keeping the directory structure. The licenses are in `LICENSE` and `licenses/`.

## Connect your agent

Choose a client on the [setup page](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&example=probe#mcp). To use these same local files with an editor, keep this folder in a permanent location and choose one command below. Each prints JSON with local paths. Keep the output private. Merge only the OpenSciLang entry into your project file.

| Client | Command | Project file |
| --- | --- | --- |
| VS Code · Copilot | `node setup.cjs copilot` | `.mcp.json` |
| VS Code · Editor-managed | `node setup.cjs vscode` | `.vscode/mcp.json` |
| Cursor / Grok Build | `node setup.cjs cursor` | `.cursor/mcp.json` |

In a fresh chat, ask for `list_challenges` with `{"level":3,"lang":"en"}`. Inspect the actual tool call for both IDs. Then try [the mixed samples experiment](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#mixed-samples). Remove the entry to disconnect.

## 中文

完整解压 ZIP。在解压后的目录内打开终端，使用 Node.js 20 或更高版本运行以下命令。

```sh
node check.cjs zh
```

自检通过标准输入和输出与包内的 MCP 服务通信，完成后关闭服务。无需编辑器、npm 安装、模型、密钥或联网，也不会修改配置。

- 应看到 6 个工具和两个 L3 题号 `mixed-samples`、`tank-order`。
- 文献测试应保留链接中的 `1109.4897v2`。服务只生成审读题面，不下载论文。
- 退出码为零表示本地服务响应符合预期。编辑器和 Agent 还需单独测试连接。

如果失败，先运行 `node --version`，再对照[官网 SHA-256](https://ephemeral6.github.io/OpenSciLang/mcp/clients/openscilang-check-0.2.0.zip.sha256) 核对 ZIP。重新解压到空目录，保留文件结构。许可文件见 `LICENSE` 和 `licenses/`。

在[接入页](https://ephemeral6.github.io/OpenSciLang/zh/research.html?example=probe#mcp)选择客户端。若想让编辑器直接使用这套离线文件，请将解压目录放在固定位置，按上表选择一条命令。命令只打印含本机路径的 JSON，请勿公开。只将 OpenSciLang 对应条目合并到项目配置中，移除该条目即可断开。

新开会话，让 Agent 调用 `list_challenges`，传入 `{"level":3,"lang":"zh"}`。在实际工具记录中核对两个题号，再试试[混合样本实验](https://ephemeral6.github.io/OpenSciLang/zh/research.html#mixed-samples)。
