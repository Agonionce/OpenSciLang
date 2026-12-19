# One paper, three checks

[中文](#中文) · [Try the two reconstructions](https://ephemeral6.github.io/OpenSciLang/metrics.html?lang=en#independent) · [Figure 9 audit](../)

The guided exercise asks whether two scores agree. We wondered what an agent would check if it saw only the citation and a request to test any consequential claim in [Iglesias Álvarez et al., Axioms 12 (2023), 348](https://doi.org/10.3390/axioms12040348). Neither session chose the score comparison.

| Input | First answer | What to challenge |
| --- | --- | --- |
| [English](../../../prompts/paper-en.txt) | [Loss, Eq. (11)](en.md) | Can changing one sign recover the reported 0.03? |
| [Chinese](../../../prompts/paper-zh.txt) | [Orbital scale, Eq. (8)](zh.md) | Does proportionality specify a numerical coefficient? |

## Run conditions

On 19 December 2026 we started two fresh Codex agent sessions with the same model, one per language. Each got the corresponding casebook task and instructions to work independently, inspect only original sources on the web, use JavaScript arithmetic if needed and give a concise first answer. The requested lengths were about 350–550 English words and 600–950 Chinese characters. Neither received the parent conversation, worked example, other answer or feedback. The instructions excluded repository and file access. This was an instruction boundary, with no guarantee against training data exposure. We kept both first replies and changed math delimiters for display. The source is public. These are illustrative runs with different language and length instructions. They cannot estimate success rates or language effects.

## Independent replay

The sliders use synthetic inputs. Compare against the [publisher’s HTML](https://www.mdpi.com/2075-1680/12/4/348), the [version history](https://www.mdpi.com/2075-1680/12/4/348/notes) and [IAU 2015 Resolution B3](https://arxiv.org/pdf/1510.07674#page=3). Each reply describes its own PDF access. Run `node --test tests/paper-checks.test.js` in a checkout to check the calculations.

**Loss.** Assume an unweighted per-example average over both printed terms, natural logs and probabilities strictly inside (0, 1). After negating the expression, every positive still costs at least ln(27/4), since p(1 − p)² is at most 4/27. The English answer uses exact balance. Substituting the actual 150,227 positives in Figure 9 raises the bound from 0.95477 to 0.956216. The conventional cross-entropy control with 2,940 errors gives 0.0299953. Its accuracy matches the *display*, while Figure 9 has 2,938 errors. Even using the exact Figure 9 error count with the same synthetic probabilities gives a loss rounding to 0.03. Per-example scores and the actual training configuration remain unavailable in this exercise.

**Orbit.** Use P in seconds, GM★ = 1.3271244 × 10²⁰ times the stellar mass in solar units (m³/s²), and R★ = 6.957 × 10⁸ m. Hold the tabulated radius fixed for the slider. Interpreting 4π as a literal coefficient gives a/R★ ≈ 39.6874. Even allowing half a displayed unit in the last place for all three inputs gives approximately 39.4550 to 39.9221. Circular motion gives 4π². Mass 3.207 gives a/R★ ≈ 27.08948, compatible with both tabulated values after rounding. A proportionality by itself does not set the coefficient. The calculation cannot reveal what the simulation code used.

The calculations and editorial review were AI-assisted. Independent human review remains open.

## 中文

[动手复算](https://ephemeral6.github.io/OpenSciLang/zh/metrics.html#independent) · [图 9 的分类指标](../zh.md)

2026 年 12 月 19 日，两次同模型的 Codex 新会话分别拿到中英文纯题面。要求仅查一手文献，可用 JavaScript 计算，不访问仓库、本地文件或过往答卷。英文建议 350 至 550 词，中文建议 600 至 950 字。两次都没有继承主对话，也没有收到示例、对方的答案或修改意见。保留两份首答，调整了数学公式的显示标记。隔离依赖任务指令，公开文献可能出现在训练数据中。两个例子只能展示选题差异，无法估计正确率或语言效应。

- [英文首答](en.md)按自然对数、样本等权、两项一起求均值来解读式（11）。若只补负号，每个正例的损失至少是 ln(27/4)。按图 9 的实际正例数，平均损失下界为 0.956216。首答的标准交叉熵对照有 2,940 个错误，比图 9 多两个，准确率显示相同。换成图中 2,938 个错误，同一组合成概率仍可让损失显示为 0.03。实际逐条概率和训练配置仍需查证。
- [中文首答](zh.md)独立检查式（8）与表 1。采用 [IAU 标称常数](https://arxiv.org/pdf/1510.07674#page=3)，周期换成秒。把 4π 当精确系数，三个输入都允许末位半单位舍入时，轨道尺度约为 39.4550 至 39.9221。用圆轨道的 4π²，合成质量 3.207 可同时解释 3.21 和 27.09。式中的比例符号本身未指定归一化系数，模拟器实现仍未知。

对照[出版网页](https://www.mdpi.com/2075-1680/12/4/348)和[版本记录](https://www.mdpi.com/2075-1680/12/4/348/notes)后，可在仓库根目录运行 `node --test tests/paper-checks.test.js`。复算及编辑有 AI 辅助，仍待人工独立审读。
