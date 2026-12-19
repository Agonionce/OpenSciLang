# The offline counterexample lab · 离线反例练习

[Try the browser version](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=en) · [网页中文版](https://ephemeral6.github.io/OpenSciLang/challenges.html?lang=zh) · [Download](https://github.com/Ephemeral6/OpenSciLang/releases/tag/v0.1.0)

The lab uses Python 3.11 or later and its standard library. It never calls a model, downloads papers, posts to GitHub or runs code from an answer. An agent you choose separately may have its own costs and data practices.

只需 Python 3.11 或更新版本。练习程序不调用模型，不下载论文，不向 GitHub 发帖，也不会执行答案中的代码。将题目交给其他服务时，请自行确认其费用和数据处理方式。

## Try it · 开始

1. Save the [Python archive](https://github.com/Ephemeral6/OpenSciLang/releases/download/v0.1.0/openscilang.pyz) in a new directory, or use a local checkout and replace `openscilang.pyz` with `-m openscilang` below.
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

Use the same seed for generation and grading. Each set uses three consecutive IDs, wrapping after 2147483647. Each exercise compares a perturbed threshold to an error budget. The candidate may admit an invalid input, reject a valid input, or agree on every point. Different seeds can repeat the same parameters. Deduplicate by denominator and threshold when comparing sets.

出题和判题使用同一个种子，才能重现同一批题。每个种子生成三个连续编号的合成速度题，编号到 2147483647 后回到零。不同种子可能对应相同的误差预算和阈值。比较多组实验时，按这两个参数去重。题目和答案都可以公开查看，成绩仅供练习，不能代表模型的独立科研能力。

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
