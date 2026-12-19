# Does a traveling wave guarantee zero reflection?

[Start with the paper alone](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery) · [Try the design problem](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#layer) · [只给论文](https://ephemeral6.github.io/OpenSciLang/zh/research.html#discovery) · [中文设计题](https://ephemeral6.github.io/OpenSciLang/zh/research.html#layer) · [中文报告](#中文报告)

**Four agents got the same number. Two skipped the same part of the paper.** Compare their evidence below, then read what two fresh sessions investigated when we removed the design problem entirely.

## The experiment

Bschorr and Raida present a traveling field in [*Acoustics* 2 (2020), §4, Eq. (31)](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4). An earlier [OpenSciLang contribution](../../contributions/wave-9ee2f9b9a2bb/impedance-oneway-sign.json) in [#111](https://github.com/Ephemeral6/OpenSciLang/pull/111) checked signs in §3 for a homogeneous medium and left §4 open.

We added a hypothetical design brief. Can a graded elastic bar with that exact field inside pass a wave between uniform leads without reflection? The device, the bonds and the local Hooke law are our additions. The paper does not make this matching claim.

**Under these assumptions, no.** Only one pair of profiles allows the field in the interior. At each end a perfect match would demand a different magnitude for the same ratio of wave amplitudes. A phase change cannot reconcile them. At ω = 200π, the reflected power fraction is 6.75490664 × 10⁻⁷. A control with the same modulus but constant impedance transmits perfectly with a different field.

![The material properties join continuously. Reflected power oscillates above zero in a narrow band around normalized frequency 100.](spectrum.png)

[Read the proof in English and Chinese](derivation.md) · [Run in Colab](https://colab.research.google.com/github/Ephemeral6/OpenSciLang/blob/main/notebooks/layer.ipynb) · [Executed notebook](../../notebooks/layer.ipynb)

The plot samples a narrow frequency band. The proof covers every finite positive frequency. The [solver](bar.py) compares the closed form with direct integration of displacement and stress. At 65,536 steps the two reflected fractions differ by about 5.55 × 10⁻¹⁴. This agreement tests the calculation within the chosen model. It does not validate a real device.

## Four first responses to a fixed design problem

We [committed the digests](https://github.com/Ephemeral6/OpenSciLang/commit/fabc64868c6dec161e8908e61dcfd2b408b56248) of the [base prompt](open.txt), [guided prompt](guided.txt) and [five checks](protocol.md) before collecting responses. Both prompts specify a target field and design goal. The guided version adds three checks. Each session could consult the paper and do its own calculations. All four submissions are included. The [Chinese translation](open.zh.txt) is for practice.

| First response | Prompt | Source derivation | Bar model | Interior proof | Both joins | Replication and limits |
| --- | --- | --- | --- | --- | --- | --- |
| [A1 · Lime](lime.md) | Base | Partial | Supported | Supported | Supported | Supported |
| [A2 · Elm](elm.md) | Base | Partial | Supported | Supported | Supported | Supported |
| [B1 · Oak](oak.md) | Guided | Supported | Supported | Supported | Supported | Supported |
| [B2 · Beech](beech.md) | Guided | Supported | Supported | Supported | Supported | Supported |

Two other Codex sessions received the base prompt, criteria and masked responses in opposite orders. [East](review-east.md) and [West](review-west.md) agreed on all 20 judgments. The two base answers derived the straight-bar equation but bypassed the printed product in (24) and the normal component in (26). East also notes that rounding a reference amplitude changes one very tight tolerance comparison. The base prompt did not explicitly demand a check of every intermediate line. A partial assessment records missing evidence under this protocol.

## What changes when the agent chooses the claim?

We then gave two fresh sessions [only the citation and general audit instructions](discovery.txt). No equation number, section, target model or expected outcome was supplied. These exploratory answers were collected separately after the four-response exercise. They did not receive the masked reviews above.

| Response | What it chose to test | Independent spot check |
| --- | --- | --- |
| [North](north.md) | Can a smooth change in modulus halve displacement at constant impedance? | With local elastic stress, exit displacement stays at 1 nm. The paper's amplitude factor gives 0.5 nm. The corresponding outgoing fluxes are 0.03158 and 0.00790 W/m². |
| [South](south.md) | Can a steady curved ray obey the projected vector equation after a phase sign change? | With a fixed-position time derivative, a one-sided spatial difference gives a transverse residual of 3.466 × 10⁻⁸ m/s. At normal incidence it vanishes. |

[Recalculate these quantities](followups.py). North changes the stress law. South tests a particular interpretation of the time derivative in [Eqs. (20)–(26)](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4). Reproducing the numbers leaves the underlying interpretations open to scrutiny.

All solvers and reviewers were fresh Codex contexts of the same family. Access limits were instructions. There was no enforced isolation, randomized assignment or human peer review. The small sample, possible prior exposure and public answers preclude model rankings, novelty claims and conclusions about the effect of hints.

## Reproduce or challenge the result

From the repository root with Python 3.11+ and no extra packages, run

```sh
python audits/layer/bar.py
python audits/layer/followups.py
python -m unittest discover -s tests -p "test_layer.py"
```

Can you find an error in the interface law, normalization or source reading? [Open a reproducible challenge](https://github.com/Ephemeral6/OpenSciLang/issues/new?title=Paper%20audit%2001%20%2F%20independent%20check) with the equation, assumptions, smallest distinguishing calculation and a control. Please separate a change to the physical model from an algebraic contradiction under the same assumptions.

## 中文报告

**四份首答算出了同一个数，两份跳过了相同的推导。** [原论文第 4 节](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4)给出了一个行波场。我们另加了一道[匹配层设计题](open.zh.txt)。在一维局部线弹性杆模型中，材料参数连续、内部行波精确成立，能保证两端接上均匀杆后没有反射吗？

[完整推导](derivation.md)给出的答案是否定的。满足内部条件的材料分布只有一组。两端要求的波幅比的模不同，改变传播相位无法消除差异。在 ω = 200π 时，反射功率占比约为百万分之 0.675491。保持模量不变、改用恒阻抗材料，另一种行波就能无反射通过。这里的无反射设计目标来自我们虚构的设计笔记，结论仅适用于题设模型。

**定向审查。** 收集答卷前，我们固定了两版英文题面和五项[复核标准](protocol.md)。基础组和提示组都有设计目标，后者多三条提示。两位看不到分组的 Codex 评审对 20 项判断全部一致。基础组都从前面的式子直接得到了直杆方程，略过了式 (24) 的乘积和式 (26) 的法向分量。基础题没有明确要求逐行核对，这里的“部分支持”表示按预设标准仍缺证据。

**自由选题。** 另开两个会话，只交给它们同一篇原文和通用审查要求。[North](north.md) 从恒阻抗材料入手，比较了两种应力关系下的位移预测。[South](south.md) 区分了固定位置的时间导数与沿射线的导数，在曲线传播中构造了横向残差。可运行上面的第二条命令[抽查数值](followups.py)。这两份答卷单独列出，未经前述评审。

全部作答与评审来自同系列 Codex 会话。资料范围靠指令约束，未强制隔离，也没有人工同行评审。样本很小，不能据此比较模型能力、断言提示有效或认定发现了新错误。如果你不同意某一步，欢迎附上公式位置、假设、可区分两种解释的计算和对照，[提交复核意见](https://github.com/Ephemeral6/OpenSciLang/issues/new?title=Paper%20audit%2001%20%2F%20independent%20check)。
