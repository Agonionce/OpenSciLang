# Can a pendulum at rest produce a numerical error?

[Review the first answers](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=en#ref-bcfed489d60c) · [Run another batch](../RUN.md) · [中文](#中文)

We gave three fresh agent sessions one paper each. Each had to choose its own claim and try to overturn its conclusion. In the pendulum paper the agent chose the initial conditions in Figure 3. The earlier [community submission](https://github.com/Ephemeral6/OpenSciLang/pull/99) had asked a different question about exact solutions.

Read the [original English replies](first-answers.jsonl) before the checks below if you want to assess them independently. The three replies are awaiting review. The [summary](summary.json) records coverage only.

## Reproduce the checks

From a checkout, run `python casebook/pilot/replay.py` with Python 3.11 or later. The [script](replay.py) uses the standard library and no network. It recomputes selected quantities from the replies. It cannot verify the historical implementation or the interpretation of a paper.

### The stated initial conditions

Salas et al. give zero initial angle and angular velocity in the paragraph after Eq. (29) and in Figure 3 of [Mathematics 10, 4000, §2.2](https://www.mdpi.com/2227-7390/10/21/4000). They give maximum absolute differences from fourth-order Runge–Kutta of 0.00095286 and 0.00210528 rad.

At the specified origin, the unforced right-hand side of Eq. (21) vanishes. Every RK4 stage is zero, so the next step is also exactly zero. This is true at every step. Eq. (29) vanishes identically for the same initial conditions. Thus the reported nonzero error of the linear solution alone conflicts with these inputs. On the branch continuous from rest the trigonometric solution also vanishes.

We kept the other parameters fixed and changed the initial angular velocity. The script uses bisection for the initial coefficient in Eq. (27) and integrates the phase alongside Eq. (21). The first answer instead used fixed-point iteration for the coefficient. The maxima below use interior grid points on 0 < t < 170 s.

| Initial speed (rad/s) | Step (s) | Eq. (22) error (rad) | Eq. (29) error (rad) |
| ---: | ---: | ---: | ---: |
| 0, printed | 0.005 | 0 | 0 |
| 0.10, synthetic | 0.010 | 0.000952804 | 0.002105320 |
| 0.10, synthetic | 0.005 | 0.000952804 | 0.002105322 |
| 0.01, synthetic | 0.010 | 0.000095704 | 0.000002123 |
| 0.01, synthetic | 0.005 | 0.000095704 | 0.000002123 |

The 0.10 rad/s trial comes within 6 × 10⁻⁸ rad of each reported error. At 0.01 rad/s the comparison reverses. These synthetic trials cannot identify the authors’ launch speed, grid, or code. The sampled maxima do not prove the continuous-time maxima.

### What changed in the other two papers?

- **Spherical waves.** In [Bschorr and Raida, §3, Eqs. (21)–(23)](https://www.mdpi.com/2624-599X/3/2/21), the interpretation of the Laplacian matters. For a radial vector in Euclidean three-space its radial component includes an extra −2s/r² compared with the scalar expression. The script checks the residual at r = 1 m by resolving Cartesian components. The scalar control gives zero and the vector reading gives 0.2312 m/s². This conditional finding does not settle empirical impedance. [Earlier question about the phase sign](https://github.com/Ephemeral6/OpenSciLang/pull/110)
- **Heat flow.** [Nagy et al., §3.7, Corollary 1](https://www.mdpi.com/2297-8747/26/3/61) concerns the range of the temperatures. Under the stated positive-capacity, source-free network assumptions, the S1 updates preserve the range by convexity. In the synthetic insulated example the two temperatures still sum to only 30841/65536 K after the five stages, starting from 1 K in total. With both heat capacities equal to 1 J/K this also demonstrates energy drift. A change to the first stage can break positivity outside the corollary. [Earlier conservation check for a different scheme](https://github.com/Ephemeral6/OpenSciLang/pull/102)

## Conditions and limits

On 19 December 2026 we selected these three English sources from [Casebook 01](../METHOD.md) for variety in wave mechanics, nonlinear dynamics and numerical heat flow. Three fresh Codex sessions each received the corresponding `input` as a separate text file with a trailing newline. We asked for one response targeting 550 words, primary text access via web and optional standard-library Python arithmetic. We withheld other submissions, solutions and feedback by instruction in a shared environment. There was no file isolation. No answer was replaced. The batch manifest was reconstructed after collection and the inputs were checked against the casebook. This was an exploratory convenience sample without preregistration.

The wave and heat sessions used the publisher’s HTML and reported that they could not compare the original PDFs. The pendulum session reported access to both formats. Publication versions, sources and retrieval limitations appear in the replies. The exact model build, sampling settings, costs and prior exposure are unknown. The follow-up calculations used AI assistance. They do not constitute expert peer review or establish a rate of paper errors.

## 中文

[先独立评审三份首答](https://ephemeral6.github.io/OpenSciLang/casebook/pilot/review.html?lang=zh#ref-bcfed489d60c) · [测试自己的 Agent](../RUN.md#中文)

三次独立会话各读一篇论文，自行选取主张并尝试推翻结论。摆的论文在式（29）下方和图 3 中都把初始角度与角速度写为零。按式（21），系统此时位于平衡点，经典 RK4 的每一级都为零。式（29）也恒为零，与报告的非零误差不相容。

从仓库根目录运行 `python casebook/pilot/replay.py` 即可重算上表。仅把初角速度改为合成值 0.10 rad/s，两项误差与论文给出的数字都相差不到 6 × 10⁻⁸ rad。改为 0.01 rad/s，两种近似的优劣顺序就反了。仅凭接近的结果无法推断作者实际采用的初值，离散采样也无法证明连续时间的最大值。

球面波首答区分了标量与径向向量的拉普拉斯算子。热传导首答支持原文给出的保界结论，同时构造了保界与能量守恒不等价的例子。两次会话都查到了出版商 HTML，未能比对原版 PDF。摆的会话报告查阅了两种版本。

这三篇英文论文按主题选取，每篇限一次首答，目标 550 词。会话共用工作区，依靠指令隔离。收集后才生成批次清单并逐题核对输入。评审界面可切换中英文，首答原文保持不变。复算有 AI 辅助，尚待独立专家审核。不能据此给模型排名或估计论文错误率。
