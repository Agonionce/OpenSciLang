# How long should you wait for a second transit?

[Review the original answers](https://ephemeral6.github.io/OpenSciLang/casebook/arxiv/review.html?lang=en) · [Run your own study](../RUN.md) · [中文](#中文)

An agent auditing a paper on exoplanets chose a practical question. Could an observer stop watching too early? Try reviewing the three [first answers](first-answers.jsonl) before reading our checks.

## Reproduce three checks

Run `python casebook/arxiv/replay.py` from a checkout with Python 3.11 or later. The [script](replay.py) uses the standard library offline. Its tolerances check printed precision and numerical reproduction. They do not represent observational confidence intervals.

### 02 · A duration squared or cubed?

In [Seager & Mallén-Ornelas v1, §6.5, p. 13](https://arxiv.org/pdf/astro-ph/0206228v1#page=13), let `T` be total duration, `H` the duration of full overlap, `D` the observed depth and `K = πGM/(32R³)`. The right side of Eq. (28), `K T² / D^(3/4)`, is dimensionless. Equation (27) suggests a missing power of time.

There is a further question. Does dropping the full-overlap time in an approximate formula really give an upper bound in the exact circular geometry? Write `x = πT/P`, `y = πH/P`, radius ratio `r`, scaled orbital radius `A` and impact parameter `b`. Since `z² − sin² z` increases for positive z, the two contact equations on the transit branch give

```text
x² − y² ≥ sin² x − sin² y = 4r/(A² − b²) ≥ 4r/A².
```

Combining this with Kepler's law, `A³ = 8KP²/π³`, and constant dilution, `D ≤ r²`, gives `P ≤ K T³ / D^(3/4)`. The argument assumes a dark companion of negligible mass, negligible limb darkening, full overlap and the correct host density.

We solved for the contact times by bisecting projected separation for the reply's **synthetic** 600-day orbit. With days as the numerical time unit the printed expression gives 538.421. Reading that number as days would stop the search early. The cubic bound gives 736.199 days, including when computed in hours and converted back. Using half the true host density cuts the bound in half and breaks the guarantee. The test cannot establish authorial intent or the identity of a real blended star.

### 03 · What cancels when two clocks agree?

[OPERA v2, pp. 24 and 27](https://arxiv.org/pdf/1109.4897v2#page=27) reports two estimates. Their difference is −4.3 ns. Treating their statistical errors as independent and Gaussian gives a nominal 95% interval of −21.22 to +12.62 ns for a bias confined to the long-pulse analysis, conditional on zero other differential shift. Adding the same 60 ns to both values leaves the difference unchanged. This checks what the comparison can isolate. It cannot determine a physical propagation speed.

### 04 · Can a sine exceed one?

Reading [Weisberg & Huang v1, Table 2](https://arxiv.org/pdf/1606.02744v1#page=4) literally gives a delay of 0.004307 ms. The timing and orbital equations then require `sin(i) ≈ 491.53`, which is impossible. Changing just the unit to seconds gives 0.732645 and a predicted period derivative of −2.40263 × 10⁻¹² s/s. With the displayed Galactic correction the intrinsic-to-predicted ratio is 0.998073. The [printed ratio](https://arxiv.org/pdf/1606.02744v1#page=8) is 0.9983. Unprinted digits can matter here. No timing data were refitted or covariance matrix recovered.

## How we selected the papers

Before seeing any answers we selected all three versioned arXiv links on the [nine-paper handout](../../prompts/discovery/). Three fresh Codex sessions each received one English task plus delivery instructions to save one plain-text answer and avoid other workspace files. They were asked to use only that edition and their own calculations. We supplied no target claims, feedback or second attempts. All three reported access. The runner packaged the saved answers afterwards. The [counts](summary.json) describe coverage only.

These public papers may be familiar to a model. Prior exposure, exact model build, tool use, sampling settings and costs were not independently measured. Access restrictions were instructions, not a sandbox. The follow-up calculations were AI-assisted and cover selected statements. No human ratings or claims about novelty, the final journal editions or model performance are implied.

## 中文

[独立评审三份英文首答](https://ephemeral6.github.io/OpenSciLang/casebook/arxiv/review.html?lang=zh) · [自己跑一批](../RUN.md#中文) · [复算脚本](replay.py)

事先选定九题中全部三篇带 arXiv 版本号的论文。三个独立 Codex 会话各收到一道英文原题及文件保存要求，只允许查阅指定版本、自行计算。未指定待查主张，未反馈或重试。三个会话均报告取得原文，随后用工具封装首答。公开论文可能已被模型见过，访问限制依靠指令，未独立计量模型版本、工具用量和成本。以下为 AI 辅助的局部复算，尚无人工评审或模型得分。

从仓库根目录运行 `python casebook/arxiv/replay.py`。使用 Python 3.11 或更高版本，无需联网。

- **02　什么时候能停止观测？** [凌星论文第 13 页](https://arxiv.org/pdf/astro-ph/0206228v1#page=13)式（28）的右侧没有时间量纲。上文用接触方程证明了三次方修正在给定条件下确实提供上界。对模拟的 600 天轨道，用二分法求接触时刻，原式数值为 538.421，修正后上界为 736.199 天。若认错宿主星，把密度减半，上界也减半，保证随之失效。
- **03　两次计时结果一致，能排除什么？** [OPERA 第 27 页](https://arxiv.org/pdf/1109.4897v2#page=27)两次估计相差 −4.3 纳秒。给两者同时加上 60 纳秒，差值不变。首答的区间还依赖统计误差独立、近似正态及其他差异偏移为零等假设。
- **04　倾角的正弦能超过 1 吗？** [脉冲星论文表 2](https://arxiv.org/pdf/1606.02744v1#page=4)延迟按所印毫秒读取，得到约 491.53。只把单位改为秒，得到 0.732645，轨道衰减预测值也与文中相符。用公开数字得到的比值约 0.998073，保留位数可能影响与文中 0.9983 的比较。没有重新拟合到达时刻。

这些结论仅涉及所列版本。脚本容差用于复算，不代表观测误差。
