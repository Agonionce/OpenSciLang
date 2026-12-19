# First replies with Inspect AI · 用 Inspect AI 采集首答

Collect one visible answer per [Research 1.0](../docs/research.md) L2–L4 problem. Use the local checker **after** collecting the six replies. Public solutions exist, so a run cannot establish that the model has never seen these problems.

为 [Research 1.0](../docs/research.md) 的六道 L2–L4 题各采集一次可见回答，全部结束后再离线核验。题解已经公开，实验无法证明模型从未见过这些题目。

## Try it locally · 本地试跑

Use the repository root and a fresh, activated Python environment. Tested on Windows with Python 3.12.10, Node 26.14.0 and [inspect-ai 0.3.298](https://pypi.org/project/inspect-ai/0.3.298/). The runner requires this exact Inspect version. The default `mockllm/model` runs in process with fixed text and zero mock token usage. It needs no key or model service.

在仓库根目录使用新建并已激活的 Python 虚拟环境。已在 Windows 上用 Python 3.12.10、Node 26.14.0 和指定版本的 Inspect 验证。运行器只接受该版本。默认的 `mockllm/model` 在本机进程内返回固定文字，模拟用量设为零，无需密钥或模型服务。

```sh
python -m pip install inspect-ai==0.3.298
python evals/inspect_task.py en .runs/inspect-en
python evals/export_inspect.py en .runs/inspect-en/receipts.jsonl .runs/inspect-en/replies.jsonl
node attempts.cjs check en .runs/inspect-en/replies.jsonl
```

Expect 6 replies, 6 `invalid`, 0 certificates and exit code **1**. The mock writes `Mock reply` without a certificate. Exit **2** flags a malformed run file. Exit **0** means all six answers can go to reviewers. The checker cannot establish the validity of the written proofs.

预期收到 6 条回答，全部为 `invalid`，证书通过数为 0，退出码为 **1**。模拟回答 `Mock reply` 没有附带证书。退出码 **2** 表示记录文件有误。退出码 **0** 表示六题均可送审。文字证明是否成立仍需人工判断。

```sh
python evals/inspect_task.py zh .runs/inspect-zh
python evals/export_inspect.py zh .runs/inspect-zh/receipts.jsonl .runs/inspect-zh/replies.jsonl
node attempts.cjs check zh .runs/inspect-zh/replies.jsonl
python evals/test_inspect.py -v
```

The tests use Inspect's mock provider in both languages. They verify six separate calls, preserve malformed certificate text, simulate a timeout and a provider failure, and replay a partial file with five missing answers.

测试使用 Inspect 自带的模拟模型，覆盖中英文、独立调用六次、保留错误证书原文、超时、模型服务错误和缺五题的部分记录。

## Study protocol · 实验约定

- **Before a run** choose one language, one exact model revision and a fresh directory. Record the project commit, model settings and costs separately. To use your own configured [Inspect provider](https://inspect.aisi.org.uk/providers.html), append `--model PROVIDER/MODEL` to the runner command. This may send prompts to that provider and incur charges. Keep keys out of commands and exports.
- **Collection** uses [Inspect's Python API](https://inspect.aisi.org.uk/reference/inspect_ai.html) and loads the six prompts from `node attempts.cjs tasks en` or `zh`. Each task has a fresh user message, epoch 1, one generation, one choice, no tools, cache, scoring or Inspect retries, and a 180-second generation timeout. The runner refuses an existing directory. Keep failed runs. A later attempt belongs in a separate study.
- **Export** only your own local `receipts.jsonl`. The exporter needs Python and Node only. It checks the exact prompt, language, version, level and epoch, rejects duplicate task IDs and never overwrites the output. Missing rows stay missing in the six-task denominator. Exported rows contain `id`, `lang`, `version` and either `reply` or `error` (`timeout` or `error`). The checker accepts up to 512 KiB per row and 3 MiB total.
- **Sharing** requires a privacy check. Detailed Inspect sample and realtime logs are disabled. Receipts keep only visible assistant text from the response, excluding structured reasoning. Only use models that separate private reasoning from visible text. Do not share the run directory or load another person's `.eval` file. The [Inspect scoring workflow](https://inspect.aisi.org.uk/scoring-workflow.html) can execute code named by a log. Share reviewed JSONL data or [anonymous review packets](../docs/research.md) separately. Plain files cannot authenticate who ran a model or how often.

- **运行前**选定语言、具体模型版本和新目录，另记仓库提交、模型配置和成本。使用自己已配置的 [Inspect 模型服务](https://inspect.aisi.org.uk/providers.html)时，可在运行器命令末尾追加 `--model PROVIDER/MODEL`。这可能向服务商发送题目并产生费用。不要在命令或导出文件中写密钥。
- **采集**由 Inspect 调用 `node attempts.cjs tasks en` 或 `zh` 获取题面。每题使用独立对话，只有一条用户消息，轮次为 1，只生成一份回答。禁用工具、缓存、判分和 Inspect 重试，单题生成时限 180 秒。已有目录会被拒绝。保留失败记录，后续尝试另行统计。
- **导出**只用本机生成的 `receipts.jsonl`。导出器仅依赖 Python 和 Node，逐一核对完整题面、语言、版本、级别和轮次，拒绝重复题号，禁止覆盖文件。缺答仍计入六题分母。每行只含 `id`、`lang`、`version`，以及 `reply` 或 `error`。错误值为 `timeout` 或 `error`。核验文件每行限 512 KiB，总计限 3 MiB。
- **分享前**检查隐私。运行器关闭逐题详细日志和实时日志，回执仅取回答中的可见文本，排除结构化推理内容。请只使用能分离私有推理与可见文本的模型。不要分享整个运行目录，切勿加载外来的 `.eval` 文件。[Inspect 重新判分](https://inspect.aisi.org.uk/scoring-workflow.html)可能执行日志指定的代码。对外只分享检查过的 JSONL 数据或[匿名评审包](../docs/research.md)。文件本身无法证明运行者身份或实际尝试次数。
