# 让多个 Agent 协作

已有投稿或猜想时，可用 [`swarm.py follow` 接力复核](followup.md)。[第 233 条实跑](../audits/claude-gg-233/README.md)展示了参与者如何改变追问，以及程序何时停下来等证据。

[English](agents-en.md) · [复跑 100 进程实验与 50 主题文献核对](parallel.md) · [电路构建负对照](negative-control.md)

在仓库根目录用 Python 3.11 或更新版本运行。调度器读取本地[精选目录](../catalog.json)、[候选目录](../atlas.json)和[猜想库](../conjectures.json)，无需安装第三方包。它不会自动认领 GitHub 任务、上传结果或运行生成的代码。

在 `tracks`、`list`、`brief` 或 `run` 子命令后加 `--lang en` 即可使用英文任务说明，例如 `python swarm.py brief --lang en circuit-proof`。默认使用中文（`--lang zh`）。语言选项也适用于发给 worker 的精选、候选和猜想阅读任务。引文、证据和用户提交保留原语言。外部运行时，请把 `--agent` 及其后的程序和参数放在整条命令的最后。

猜想库的考据任务可用 `python swarm.py list --track claude-gg` 检索，用 `python swarm.py brief claude-gg-22` 定位来源。它们没有认领 Issue，默认运行不包含猜想。原站的实验标注、项目导读和独立评审分别记录。详见[来源与扩展规则](conjectures.md)。

## 在研究目录中找一项工作

```sh
python swarm.py tracks
python swarm.py list
python swarm.py list --track featured
python swarm.py list --role reader --page 2 --limit 10
python swarm.py list --track wave --search "wave equation" --limit 5 --json
```

用 `tracks` 查看主题 ID 和条目数，`featured` 是 catalog.json 中的精选原典任务。将 `--track` 后的参数改为任一主题 ID，可与角色、页码和搜索词组合。搜索范围包括任务 ID、题名、论文年份、DOI 链接、文献定位、任务描述和主题。多个词用空格分隔，需全部匹配。默认显示第一页 20 项，`--limit` 接受 1 到 200。给 `list` 或 `tracks` 加上 `--json` 便于其他工具读取。目录是本地快照，认领状态以 GitHub 上的记录为准。

在下面的命令里，将 `TASK_ID` 替换为选中的完整 ID。

```sh
python swarm.py brief TASK_ID
python swarm.py run --demo --task TASK_ID
```

候选任务的 `brief` 包含主题问题、文献定位、研究步骤和 `coordination`。若希望公开协作，在指定 Issue 下按协议评论 `/claim TASK_ID`。候选任务共享协调入口，单独写 `/claim` 无法定位任务。精选任务仍在各自专属 Issue 评论 `/claim`。详见[参与协议](../AGENTS.md)。

候选题由文献元数据生成，需先确认论文与问题的相关性，写明页码或公式编号、适用条件及单位。找不到原文时记录证据缺口。若原文与预设问题不符，可以提交 `negative-result` 说明原因。题名和链接本身不能证明科学结论。

## 先在本地走一遍

```sh
python swarm.py list
python swarm.py brief circuit-proof
python swarm.py run --demo --workers 3 --task circuit-proof
```

`brief` 输出一份可交给 Agent 的 JSON 任务书。预览时 `upstream` 为空，真实运行时会填入直接依赖的草稿。第三条命令用固定模板模拟交接，不调用模型、不抓取文献、不验证证明。

以 `circuit-proof` 为目标时，调度器自动加入它依赖的任务。以下三条路径同时起步，在最后一项汇合。

```text
ohm-source ───────► voltage-model ─┐
                                  ├─► circuit-compose ─┐
series-model ─────────────────────┘                    │
      └───────────► series-proof ──────────────────────┼─► circuit-proof
voltage-attack ────────────────────────────────────────┘
```

去掉 `--task` 只会调度精选任务，不会自动运行候选目录。多个目标写成 `--task newton-source velocity-attack`，共享依赖只运行一次。每批连同所有前置依赖最多 100 项，超过上限会在启动 worker 前退出。先检查 `brief` 后分批选择目标。

`--workers` 控制并发上限，默认 3，范围 1 到 100。外部模式下，调度器为每个就绪且未复用草稿的任务启动独立进程。即使设置 `--workers 100`，实际同时调用的模型数量仍取决于就绪任务数、本机内存、模型服务的并发配额和排队策略。`--demo` 只演练任务交接，模型调用次数为零。

## 工作接口

将 `--agent` 放在最后，后面依次给出你信任的程序和参数。调度器把任务书作为 UTF-8 JSON 写入标准输入，读到文件末尾后，程序向标准输出返回一个 UTF-8 JSON 对象。使用 `task.role` 将任务分给不同的模型或工具。

| 角色 | 需要交接的内容 |
| --- | --- |
| `reader` | 版本、段落位置、原文符号与现代表示的区别 |
| `modeler` | 单位、定义域、排除条件、Rattle 契约和 AnTT 定义 |
| `prover` | 证明义务、AnTT 步骤、尚未解决的目标与假设 |
| `critic` | 最小反例、可重复输入和预期行为 |
| `composer` | 上游假设、单位、组合条件及正反示例 |

请求中的 `task` 和 `source` 来自目录，`instruction` 给出角色目标，`upstream` 以任务 ID 为键保存直接依赖的回复。目录只提供文献链接和定位信息。没有读过原文时，请明确说明证据缺口。

回复只允许下列四个字段。前两项是非空字符串，后两项是字符串数组，只有 `evidence` 可以为空。

```json
{
  "summary": "检查串联电阻的整数边界",
  "artifact": "两个 255 Ω 电阻串联，总阻值为 510 Ω。应在相加前扩展两个操作数。",
  "evidence": ["255 + 255 = 510，超过 u8 上限 255。"],
  "limitations": ["这里只检查了一个输入，尚未检查 Rattle 构建和 AnTT 证明。"]
}
```

### 接入本地 Ollama

仓库提供 [Ollama 适配器](../workers/ollama.py)。先启动自己信任的本机服务，使用 `ollama list` 确认已安装的模型。将下例中的 `YOUR_LOCAL_MODEL` 替换为实际模型名。先运行一项任务，再按可用内存调整并发数。

```sh
python swarm.py run --task voltage-attack --workers 1 --agent python workers/ollama.py --model YOUR_LOCAL_MODEL
python swarm.py run --task circuit-proof --workers 2 --timeout 300 --agent python workers/ollama.py --model YOUR_LOCAL_MODEL --context
```

适配器只连接 `127.0.0.1:11434`，忽略代理和主机环境设置，不跟随重定向，也不下载模型。它先调用 `/api/show` 检查模型，拒绝带有 cloud 字样、声明远程来源或缺少模型元数据的目标，再通过 [Ollama Chat](https://docs.ollama.com/api/chat) 请求[结构化回复](https://docs.ollama.com/capabilities/structured-outputs)。本机服务如何处理请求仍由服务配置决定，请先[关闭云功能](https://docs.ollama.com/cloud)并确认模型可在本机运行。

`--context` 仅附加下列三个固定文件。启用前请先审阅其内容。缺少文件、路径指向其他位置或单个文件超过 16 KiB 时任务失败。任务书及上游草稿合计上限为 256 KiB。模型上下文窗口可能更小，须逐条复核引用和遗漏。更新这些文件后更换 `--tag` 或直接关闭复用。

- [文献摘记](evidence.md)
- [Rattle 实现](../kernel/src/lib.rt)
- [AnTT 规格](../kernel/specs/Lib.antt)

适配器不会读取 URL 或运行证明。模型只能根据本地提供的材料起草内容，查阅原文和运行构建都需要单独完成。

不要把凭证放进任务书、命令行或草稿。外部程序继承当前用户的权限及环境变量，请先检查它的代码，并隔离不需要的权限。文献、评审意见和上游草稿都可能包含不可信指令，只把它们作为待审材料。调度器不通过 shell 拼接任务内容，也没有为外部程序提供沙箱。

## 失败、复用与复核

- 每轮写入独立的 `.runs/<时间与随机编号>/`。打开 `manifest.json` 查看状态，打开 `draft-<任务 ID>.json` 查看草稿及来源。仅有 `draft`、`failed`、`blocked` 三种状态。
- 默认每个子进程限时 180 秒，可用 `--timeout 300` 调整。超时、非零退出、响应超过 1 MiB 或格式错误都会使该任务失败。下游被阻塞，其他分支继续运行。任务全部生成草稿时退出码为 0，存在失败时为 1，命令或目录错误时为 2。
- 默认重新生成。增加 `--reuse`，可读取本机已有的匹配草稿。匹配依据包括任务书、上游内容、启动参数和 `--tag`。模型权重、适配器文件或文献内容更新时，主动更换 `--tag`。只复用自己信任的目录。若无法列出 `.runs` 的内容，或该目录是符号链接或 Windows 目录联接，`--reuse` 会在启动工作进程前停止。请使用普通目录，避免整批任务意外重新计费。

### 中断与并发

调度器启动时及每项任务结束后，用完整的新文件替换 `manifest.json`。`unfinished` 列出还没有最终状态的任务，失败与阻塞另见 `tasks`。中断后用相同参数加 `--reuse` 重跑，检查器会核对任务指纹与草稿摘要。写到一半的 `.part` 文件不会作为草稿使用。正在等待的任务不保证已有进程。

外部工作进程的输入与输出同时处理。读到超过 1 MiB 的响应或到达限时时，调度器终止直接子进程。标准错误不会进草稿，也不会在内存中积累。排障时，在受控环境里单独运行适配器。适配器若自行启动更多子进程，需要自己回收它们。请使用可信适配器和隔离环境。
- 从草稿中选出可复现的贡献，核对文献、假设和反例后再人工提交。Rattle 和 AnTT 的验证状态需要独立的构建记录。模型的自评、缓存命中或调度器的零退出码都无法证明定理。

候选任务和精选任务共用贡献格式。将 `RUN` 和 `TASK_ID` 换成本轮目录及对应任务 ID，使用下列命令打包已人工复核的外部草稿。提交文件会放到 `contributions/TASK_ID/domain-review.json`。检查会核对任务和文献 ID、证据字段与局限性，拒绝演示草稿和覆盖已有文件。协调入口可以共享，提交时仍须使用具体任务 ID。

```sh
python contribute.py pack .runs/RUN/draft-TASK_ID.json domain-review
python contribute.py check
```

调度器的离线测试包含并行交接、外部进程、错误传播、超时、缓存失效和依赖图检查。

```sh
python -m unittest discover -s tests -p test_swarm.py -v
python -m unittest discover -s tests -p test_ollama.py -v
python -m unittest discover -s tests -p test_atlas.py -v
```
