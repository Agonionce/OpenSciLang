# The offline counterexample lab · 离线反例练习

[Check an AI reply in the browser](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en) · [在浏览器里检查 AI 回复](https://ephemeral6.github.io/OpenSciLang/zh/agent.html) · [Download](https://github.com/Ephemeral6/OpenSciLang/releases/latest)

For L2–L5, open the [research challenges](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#transit) and the [review protocol](research.md). Only L1 has automatic exercise grades in Python. Seed changes reuse the velocity formula.

如要练习 L2–L5，请进入[研究挑战区](https://ephemeral6.github.io/OpenSciLang/zh/research.html#transit)，参阅[评审协议](research.md)。Python 版只为 L1 练习自动评分，种子只改变速度题参数。

The browser and Python lab use the same starter problems. Share a link with a seed from 0 to 999 for a repeatable set, such as [seed 42](https://ephemeral6.github.io/OpenSciLang/agent.html?lang=en&seed=42). Copying a score includes the set link and the total correct. The page does not upload replies or contact a model.

浏览器和 Python 版共用入门题。可以分享 [种子 42 的题目链接](https://ephemeral6.github.io/OpenSciLang/zh/agent.html?seed=42)，让其他人试同一组题。网页只支持种子 0 到 999。复制成绩只会带上答对题数和题目链接，不含回答。

The offline lab uses Python 3.11 or later and its standard library. It never calls a model, downloads papers, posts to GitHub or runs code from an answer. An agent you choose separately may have its own costs and data practices.

离线版只需 Python 3.11 或更新版本。练习程序不调用模型，不下载论文，不向 GitHub 发帖，也不会执行答案中的代码。将题目交给其他服务时，请自行确认其费用和数据处理方式。

## Reconstruct a classification report · 反推混淆矩阵

Use the printed text from a binary or three-class test. Preserve displayed precision. The [Python guide](python.md) includes the wheel, notebook, exit codes and assumptions. Including the printed averages can rule out additional matrices.

输入二分类或三分类报告的文本，保留小数位。工具会核验所有提供的分数，包括汇总行。参见 [Python 版说明](python.md#中文)及[推导](classification-report.md#中文)。

```sh
python openscilang.pyz reconstruct --demo
python openscilang.pyz reconstruct --classes 3 --demo --cell 0 1
python openscilang.pyz reconstruct report.txt --lang zh
python openscilang.pyz reconstruct report.txt --check --json
```

<a id="paper"></a>
## Review a paper · 论文复核

**Installed with pip?** Save the example below as `counts.json`, substitute your own values and run `python -m openscilang audit counts.json`. You can also [adjust Figure 9](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#test) and choose **Run this table in Python** to get a command with the current counts and rounding rule.

**如果已用 pip 安装**，将下方示例保存为 `counts.json`，换成自己的数值，运行 `python -m openscilang audit counts.json --lang zh`。也可[调整图 9](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#test)，展开「用 Python 复算当前表格」，复制带有当前计数和舍入规则的命令。

[Download the Python archive](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz) or replace `openscilang.pyz` with `-m openscilang` in a checkout. The first command draws one of 79 [source prompts](../casebook/METHOD.md). Add `--json` to keep the ID for replay. Give a new agent just the plain prompt. Have it inspect the primary source independently. The example below the draw reveals a worked result.

[下载离线工具](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz)，已有源码也可以将 `openscilang.pyz` 换为 `-m openscilang`。第一条命令从 79 份来源中抽题，第二条按编号复现。加 `--json` 可记录编号。独立作答时只把纯文本题目交给新的对话，并要求查验原文。第三条命令会显示示例计算结果。

```sh
python openscilang.pyz source
python openscilang.pyz source ref-c4f1b6670ac4 --lang zh
python openscilang.pyz audit --demo
python openscilang.pyz audit --demo --round truncate --lang zh
```

Use your own UTF-8 `counts.json` with `python openscilang.pyz audit counts.json --json`. The following table is synthetic. Keep the decimal places exactly as printed.

自带论文时，将下方合成示例的四个计数和两项报告值换成自己的数据，保存为 UTF-8 的 `counts.json`，运行 `python openscilang.pyz audit counts.json --lang zh`。小数用字符串，保留原文末尾的零。

```json
{"tn":8,"fp":2,"fn":1,"tp":9,"accuracy_pct":"85.0","tss":"0.70"}
```

Each `matches` checks the given table. A non-null `compatible_matrix` gives one possible allocation at fixed actual class sizes. The default accepts either tie independently. Use `--round half-even`, `half-up` or `truncate` for a specific rule. Exit 0 means calculation completed, 2 means invalid input. This checks arithmetic for one unweighted binary table. Open reviews require human judgment.

`matches` 分别检查原始计数。若 `compatible_matrix` 非空，就给出一张保持两类真实样本数的假设矩阵。默认允许分别选择两个舍入中点。已知规则可用 `--round half-even`（中点取偶）、`half-up`（中点远离零）或 `truncate`（向零截断）。退出码 0 表示完成计算，2 表示输入无效。工具只检验同一无权重二分类矩阵上的数值一致性。开放论文审查仍须人工评议。

[Example and proof](../audits/transit-metrics/) · [复算与证明](../audits/transit-metrics/zh.md) · [Input details](../skills/openscilang/references/audit.md)

<a id="install"></a>

## Install the agent skill · 安装 Agent Skill

**Try a real test.** [Ask about 899 handwritten digits](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=digits#skill). Give the skill just the two printed scores and sample size. Check its answer against [the executed notebook](../notebooks/digits.ipynb). No model API key or external package is needed to run the skill's arithmetic checks.

**试用真实数据。** [把 899 个手写数字的问题交给 Agent](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=digits#skill)，保留首答后对照[已执行的笔记本](../notebooks/digits.ipynb)。技能中的算术检查只需 Python 3.11 或更高版本。

[Choose a task](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#skill) · [选择首个任务](https://ephemeral6.github.io/OpenSciLang/zh/research.html#skill) · [Skill source](../skills/openscilang) · [Index and checksum](https://ephemeral6.github.io/OpenSciLang/.well-known/agent-skills/index.json)

With Node.js, run one [Skills CLI](https://github.com/vercel-labs/skills) command in your project. The website serves just the skill. Its offline checks use the Python 3.11+ standard library. Models and paper retrieval may need separate access. [Read about CLI telemetry](https://www.skills.sh/docs/faq).

在项目目录用 Node.js 运行下方对应客户端的命令。官网只提供技能包，离线复算只用 Python 3.11 及以上版本的标准库。模型和论文原文可能需要另外联网。[了解 CLI 的遥测选项](https://www.skills.sh/docs/faq)

**Codex**

```sh
npx skills add https://ephemeral6.github.io/OpenSciLang --skill openscilang --agent codex
```

**Claude Code**

```sh
npx skills add https://ephemeral6.github.io/OpenSciLang --skill openscilang --agent claude-code
```

**More clients** · [GitHub Copilot](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=github-copilot#skill) · [Cursor](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=cursor#skill) · [Gemini CLI](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=gemini-cli#skill) · [OpenCode](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=figure9&agent=opencode#skill)

**更多客户端**　[GitHub Copilot](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=github-copilot#skill) · [Cursor](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=cursor#skill) · [Gemini CLI](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=gemini-cli#skill) · [OpenCode](https://ephemeral6.github.io/OpenSciLang/zh/research.html?task=figure9&agent=opencode#skill)

For a project install, use the same directory and run `python -I .agents/skills/openscilang/scripts/lab.py reconstruct --demo --json`. For Claude Code use `.claude` in place of `.agents`. The synthetic example should return 2,500 matrices and 0 to 98 mistakes. This checks the files and Python without calling a model.

在安装技能的项目目录中，运行 `python -I .agents/skills/openscilang/scripts/lab.py reconstruct --demo --json`。Claude Code 用户把 `.agents` 换成 `.claude`。合成示例应得到 2,500 种矩阵，错误数从 0 到 98。此步骤只检查文件和 Python，无需调用模型。

<details>
<summary>Install via GitHub with Git · 用 Git 从 GitHub 安装</summary>

The CLI clones the public repository to locate the skill. Choose one client.

这种方式会克隆公开仓库来查找技能。任选一条命令即可。

**Codex**

```sh
npx skills add Ephemeral6/OpenSciLang --skill openscilang --agent codex
```

**Claude Code**

```sh
npx skills add Ephemeral6/OpenSciLang --skill openscilang --agent claude-code
```

</details>

For manual setup, use the [current skill ZIP](https://ephemeral6.github.io/OpenSciLang/.well-known/agent-skills/openscilang.zip) and [SHA-256 index](https://ephemeral6.github.io/OpenSciLang/.well-known/agent-skills/index.json). Inspect the [five files](../skills/openscilang) and extract them into a new `.agents/skills/openscilang` folder for Codex or `.claude/skills/openscilang` for Claude Code. The ZIP starts at `SKILL.md`. Keep a copy of any local edits before replacing an older installation. To remove a manual installation, delete just that folder. For CLI installs use `npx skills remove openscilang` in the same project and check the selected agents before confirming.

手动安装时，下载[当前技能 ZIP](https://ephemeral6.github.io/OpenSciLang/.well-known/agent-skills/openscilang.zip)，核对 [SHA-256](https://ephemeral6.github.io/OpenSciLang/.well-known/agent-skills/index.json)，查看[五个文件](../skills/openscilang)。压缩包根目录直接包含 `SKILL.md`。为 Codex 新建 `.agents/skills/openscilang`，为 Claude Code 新建 `.claude/skills/openscilang`，解压到对应目录。更新前备份本地改动。手动安装的版本只需删除该目录。用 CLI 安装的版本，在同一项目中运行 `npx skills remove openscilang`，核对所选客户端后再确认。

Try the bundled example from the project root. The expected range is 0 through 98 errors across 2,500 compatible matrices. For Claude Code substitute `.claude` for `.agents`.

在项目根目录用合成示例验证安装。预期结果为 2,500 张相容矩阵，错误数从 0 到 98。Claude Code 用户把 `.agents` 换成 `.claude`。

```sh
python -I .agents/skills/openscilang/scripts/lab.py reconstruct --demo --json
```

### Local reports

Run these commands in your terminal to check a private binary report without sending it to a model. Use a local file you selected. The script reads up to 16 KiB and prints the result, which can still reveal counts. Keep the output private. For Claude Code use `.claude` in place of `.agents`.

在本机终端运行下方命令即可复算敏感二分类报告，无需把内容交给模型。自己选择本地文件，脚本最多读取 16 KiB。输出仍可能包含样本数和误判数，请妥善保管。Claude Code 用户将 `.agents` 替换为 `.claude`。

```sh
python -I .agents/skills/openscilang/scripts/lab.py --help
python -I .agents/skills/openscilang/scripts/lab.py reconstruct report.txt --json
```

**Check the installed copy.** If help lists `--link`, you have a link-capable build, such as the skill ZIP from v0.5.0. Update with one of the methods above. The current standalone skill omits URL generation for user metrics. The separate [Python CLI](python.md) still supports explicit replay links for public data. Anyone with a replay link can read its numeric inputs. Creating a link locally makes no network request.

**确认安装版本。** 如果帮助中列出了 `--link`，说明安装的脚本仍可生成分享链接，例如 v0.5.0 附带的技能包。可按上方方式更新。当前独立技能已移除将用户指标写入网址的功能。单独安装的 [Python 命令行](python.md) 仍支持显式生成公开数据的回放链接。生成过程在本机完成，持有链接的人可以读到其中的数值。

### Paper checks

**Try a published paper.** Give a fresh agent [this prompt](../audits/diffusion/open.txt). Save its answer before you [compare two independent readings and rerun the calculation](../audits/diffusion/).

**实测一篇论文。** 把[这份题面](../audits/diffusion/open.zh.txt)交给新会话。保存回答后，再[对照两份独立首答和精确复算](../audits/diffusion/zh.md)。

For three classes, run `python -I .agents/skills/openscilang/scripts/lab.py reconstruct --classes 3 --demo --cell 0 1`. All 11 tables have 30 errors. The first class can send 0 to 10 mistakes to the second. [Reproduce with scikit-learn](three-classes.md).

三分类时加 `--classes 3 --cell 0 1`。示例中 11 张矩阵都错了 30 次，但第一类被误判成第二类的次数从 0 到 10 都有可能。[查看推导](three-classes.md#中文)。

> Use $openscilang to audit one claim in the attached paper. Locate the evidence, build the smallest model that can test it, and try to overturn your result. Report a control and any missing evidence.

> 用 $openscilang 复核附件中的论文。自行选择一个可检验的主张，定位原文，建立最小模型，尝试推翻自己的判断。给出对照和仍然缺失的证据。

Try asking the agent to test a shortcut in your own model.

> Use $openscilang to check whether rounding a temperature to the nearest degree before testing T ≥ 50 °C changes the decision. Round ties up. Test 0 to 100 °C in steps of 0.1 °C. Give one witness and count all disagreements.

> 用 $openscilang 检查先四舍五入到整数摄氏度再判断 T ≥ 50 °C 会不会改变结果。测试 0 至 100 °C，步长 0.1 °C。给出一个反例，并统计所有不一致的输入。

For an independent attempt at the built-in exercises, give a fresh agent only the output of `prompt`. The grader, source code and replay reveal answers. The [bundled script](../skills/openscilang/scripts/lab.py) includes these exercises.

独立作答时只把 `prompt` 输出交给新对话。判题报告、源码和回放都会透露答案。独立技能脚本也提供这些练习。

## Run the offline lab · 运行离线工具

1. Save the [Python archive](https://github.com/Ephemeral6/OpenSciLang/releases/latest/download/openscilang.pyz) in a new directory, or use a local checkout and replace `openscilang.pyz` with `-m openscilang` below.
2. Run `python openscilang.pyz prompt`. Send the plain text to a participant or an agent. Save the reply as UTF-8 JSON in `answers.json`.
3. Run `python openscilang.pyz grade answers.json`. The check covers every input in each specified finite grid.

下载文件后，在文件所在的目录依次运行以下命令。先把第一条命令的输出交给参与者或 Agent，将回复保存为 UTF-8 编码的 `answers.json`，再运行第二条。已有仓库源码时，可将 `openscilang.pyz` 换成 `-m openscilang`。

```sh
python openscilang.pyz prompt --lang zh
python openscilang.pyz grade answers.json --lang zh
```

**Answer format · 答案格式**

Return one object with the exact question IDs. Supply a single integer coordinate `[k]` for a split or an ordered pair `[p, q]` for a velocity question. Use `null` only if no allowed input exposes a difference. An input that fails to expose a bug is different from a claim that no such input exists.

每题用原始 ID 作键。分配题写 `[k]`，速度题写 `[p, q]`。只有判断整个输入域都没有反例时，才用 `null`。文件最多 16 KiB，不包含 Markdown 代码围栏、额外的键或解释。

<details>
<summary>See one passing file · 展开查看一组正确答案</summary>

```json
{"x024":[64],"velocity":[6,11],"threshold":null}
```

</details>

## Repeat a run · 复现同一组题

```sh
python openscilang.pyz prompt --seed 42
python openscilang.pyz grade answers.json --seed 42 --json
python openscilang.pyz replay --seed 42
```

Use the same seed for generation and grading. Each set uses three consecutive IDs, wrapping after 2147483647. Each exercise compares a perturbed threshold to an error budget. The candidate may admit an invalid input, reject a valid input, or agree on every point. Adjacent seeds share two problems. Space seeds at least three apart without wrapping. Different seeds can still repeat the same parameters. Deduplicate by denominator and threshold when comparing sets.

出题和判题使用同一个种子，才能重现同一批题。每个种子生成三个连续编号的合成速度题，编号到 2147483647 后回到零。相邻种子有两题重合。间隔至少为 3 且不跨越上限，也仍可能出现相同的误差预算和阈值。比较多组实验时，按这两个参数去重。题目和答案都可以公开查看，成绩仅供练习，不能代表模型的独立科研能力。

| Verdict | What it means | 含义 |
| --- | --- | --- |
| `correct` | A valid witness or a correct claim of equivalence | 找到有效反例，或正确判定等价 |
| `miss` | Claimed equivalence despite a mismatch | 存在差异却判断为等价 |
| `false_alarm` | Proposed a counterexample to an equivalent rule | 两条规则等价却报告了反例 |
| `not_a_witness` | The rules differ elsewhere but agree at the submitted point | 确实存在反例，但提交的坐标无法区分 |

Use `grade -` to read from standard input. Exit codes are 0 for success, 1 for valid answers with at least one wrong response and 2 for invalid input. `replay --json` lists the sources, scope, domain sizes, mismatch counts and first witnesses. It reveals the answers.

用 `grade -` 从标准输入读取。退出码 0 表示成功，1 表示格式正确但至少有一道题答错，2 表示输入不合法。`replay --json` 会给出来源、适用范围、输入总数、差异数和首个反例，建议作答后再看。

## Check the distribution · 从源码复核

From a checkout of the release tag, run the following commands with an unused output filename. [The builder](../tools/build_app.py) packages only four source modules, a launcher and the license with fixed metadata. Inspect the source or open the archive as a ZIP.

在对应发布标签的仓库中运行以下命令。构建脚本会拒绝覆盖已有文件，生成的文件可用 ZIP 阅读器打开并检查源码。

```sh
python tools/build_app.py local.pyz
python -I local.pyz replay
python -m unittest discover -s tests -p "test_cli.py"
```

The [X024 experiment](x024.md) replays one published mapping correction at a fixed total in the browser and offline exercises. The [standalone research script](../tools/x024.py) also varies the total. [Velocity cases](parallel.md) use project-defined integer grids. Replaying either exercise establishes no physical measurement or Rattle proof.

练习中的 X024 只复现论文更正的一个局部步骤，固定总量不变。仓库另有改变总量的 289 组对照。速度练习采用项目自定的整数网格。以上结果均不能作为实测或 Rattle 证明。
