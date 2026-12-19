# OpenSciLang MCP · Local editor kit

[中文](#中文) · [Source and client guide](https://github.com/Ephemeral6/OpenSciLang/tree/main/mcp) · [Original release](https://github.com/Ephemeral6/OpenSciLang/releases/tag/mcp-0.1.0)

Extract the whole ZIP to a permanent folder. With Node.js 20 or later, open a terminal in that folder and run **one** command. It only prints JSON. The server uses the bundled code and data. No npm install, network request or API key is needed for these tools. Your editor, model or access to papers may need a connection.

| Local setup | Command | Project file |
| --- | --- | --- |
| VS Code · Copilot | `node setup.cjs copilot` | `.mcp.json` |
| VS Code · Editor-managed | `node setup.cjs vscode` | `.vscode/mcp.json` |
| Cursor / Grok Build | `node setup.cjs cursor` | `.cursor/mcp.json` |

Review both absolute paths. Create the indicated file at your project root, or merge just the `openscilang` entry into its existing section. Keep machine-specific paths private. If you move the folder or Node.js installation, run the command again. Remove just that entry to disconnect.

In a fresh chat ask your agent to call `list_challenges` with `{"level":3,"lang":"en"}`. Check its tool history for `mixed-samples` and `tank-order`. Next, ask it to get `entropy-flux`, prove the bound for all meshes and preserve its first answer before checking the certificate. The proof still needs independent review.

## 中文

解压整个 ZIP 至固定目录。在该目录下打开终端，使用 Node.js 20 或更高版本，按上表选一条命令。VS Code 的 Copilot 原生配置用第一行，编辑器管理的配置用第二行，Cursor 或 Grok Build 用第三行。命令只打印 JSON。工具使用包内代码和数据，启动无需 npm、网络或 API 密钥。编辑器、模型和查阅原文可能需要联网。

核对输出中的两个绝对路径。请在项目根目录按表中新建对应文件，已有配置时只合并对应分组下的 `openscilang` 项。路径可能包含本机用户名，请勿公开。安装目录或 Node.js 路径改变后需重新运行。断开连接时只需移除该项。

新开会话，让 Agent 调用 `list_challenges`，参数为 `{"level":3,"lang":"zh"}`。核对工具记录中是否有 `mixed-samples` 和 `tank-order`。再请它获取 `entropy-flux`，证明适用于任意网格的最优界，保留首答后再核验证书。推导仍需独立评审。
