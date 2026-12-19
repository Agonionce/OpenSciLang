# Three predictions for one missing measurement

[中文](#中文) · [Try the grid](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#sensor) · [Blind paper handoff](../../prompts/discovery/08-en.txt) · [Separate design problem](../../prompts/sensor-en.txt)

**Reviewer notes with solutions.** Keep this file away from both solvers until their answers are saved.

[Zhang et al., *Sensors* 20 (2020) 1490, §3, Tables 1 and 2](https://www.mdpi.com/1424-8220/20/5/1490) give one column A and one row B of a 5 × 4 grid. The shared setting reads 439. The missing corner has A = 333 and B = 360. We use the published positive magnitudes in nm·mm/rad. The exercise treats these numbers as exact and adds strict decrease in both directions and positivity. The paper does not need to assume that either effect transfers.

| Hypothesis | Cell prediction | Missing corner |
| --- | --- | ---: |
| Additive | A + B − 439 | 254 |
| [Community interaction model](https://github.com/Ephemeral6/OpenSciLang/pull/410) | A + B − 439 + (439 − A)(439 − B)/158 | 307 |
| Multiplicative, proposed in the design trial | AB/439 | 119880/439 ≈ 273.075 |

All three recover the cross. Setting either input to 439 returns the other input. All three increase strictly with A and B on this grid. For the interaction model the coefficients are at least 1 − 79/158 and 1 − 106/158. The minimum lies at the missing corner and is positive in each case. **A different numerical prediction can be a correct answer.**

## A second proof of attainability

The interactive grid varies an interaction term. The design trial produced a different construction. Fix any real x with 0 &lt; x &lt; 333. Keep the first row C = (446, 439, 399, 360). Set the last row to D = (340, 333, (333 + x)/2, x). For every published column entry A, use the row

```text
w = (A − 333)/106
row = w C + (1 − w) D
```

The second entry is 333 + 106w = A. Both rows are positive and strictly decreasing, so their convex combinations are too. Every C entry exceeds its D counterpart. As w strictly decreases from 1 to 0, each column therefore decreases. This constructs the entire grid for every x in the interval. Positivity and the known 333 in the last row exclude the endpoints and all values beyond them.

## What the next measurement tests

Against additivity the absolute gap is |439 − A| × |439 − B| divided by 158 or 439. Both factors reach their unique maxima at the missing corner. The preferred measurement for these two comparisons is therefore the same, but the required precision changes.

| Alternative to additivity | Maximum gap d | Four readings, e &lt; d/8 | One reading against exact targets, e &lt; d/2 |
| --- | ---: | ---: | ---: |
| Community interaction | 53 | 6.625 | 26.5 |
| Multiplicative | 8374/439 | 8374/3512 ≈ 2.38440 | 8374/878 ≈ 9.53759 |

The four-corner contrast uses the new target, two reference readings and a fresh intersection reading. Each error is bounded in magnitude by e. Adverse signs can shift the contrast by 4e in either direction. Two such intervals first touch at 8e = d. With one reading they touch at 2e = d. Use exact fractions at the boundary. For example, e = 3 suffices for the first four-reading comparison and fails to guarantee separation in the second.

[Replay the arithmetic](../../tests/research-field.test.js) with `node --test tests/research-field.test.js`. Tests sample the constructions. The argument above covers every real x. The observed responses may fit neither model. Selecting one point cannot identify the other eleven missing entries.

## What the blind reader chose

A separate agent given only the [open audit prompt](../../prompts/discovery/08-zh.txt) chose the calibration of the reported maximum, 446. This question is independent of the missing corner. Section 3 gives a 90 mm clamp spacing, angular increment π/6 and maximum absolute angle 4π/3. From zero to the maximum that gives eight increments of π/540 rad/mm. The captions of Figures 8 and 11 give six increments of 0.0095 rad/mm up to 0.057. Changing the clamp spacing alone cannot change the ratio.

The reader estimated a wavelength span of about 41.5 nm from Figure 12. Using the text's schedule, the corresponding secant magnitude is 41.5/(16π/540) ≈ 445.8 nm·mm/rad. Allowing ±0.5 nm per endpoint for reading the plot alone gives ±10.7 in that slope. This is an illustrative reading, with no refit or statistical error estimate. The caption may refer to a separate choice of spectra. Raw angles, spectra and dip identities would settle which observations entered the fit.

**Trial limits.** Two fresh Codex contexts received the Chinese open prompt or the Chinese design task separately, without the project conversation or the other response. Each was asked to use the paper and its own calculations. These notes summarize the first answers and check their arithmetic. The open task supplied no target claim. The design task supplied the cross and the monotonicity assumption. The two trials do not measure performance on unseen papers.

## 中文

[实验表](https://ephemeral6.github.io/OpenSciLang/zh/research.html#sensor) · [独立审读题](../../prompts/discovery/08-zh.txt) · [实验设计加试](../../prompts/sensor-zh.txt)

**以下含解答。** [原文表 1、表 2](https://www.mdpi.com/1424-8220/20/5/1490)只给出一列 A 和一行 B，交点为 439。题目把表列正灵敏度视为精确约束，另加全网格为正、沿两个方向严格递减的要求。单位为 nm·mm/rad。

右下角对应 A = 333、B = 360。假设两种影响相加，得到 254。[社区投稿 #410](https://github.com/Ephemeral6/OpenSciLang/pull/410) 加入交互项 (439 − A)(439 − B)/158，得到 307。加试中的 Agent 改用乘性模型 AB/439，得到 119880/439，约为 273.075。三种模型在两条扫描线上都精确回到原表。复核时要检查全表约束和区分实验，只认一个数值会误判。

### 第二种完整范围证明

任选实数 0 &lt; x &lt; 333。首行 C = (446, 439, 399, 360)，末行构造为 D = (340, 333, (333 + x)/2, x)。对表 1 的每个 A，令 w = (A − 333)/106，对应行取 w C + (1 − w) D。

第二列刚好等于 A。首末两行均为正且严格递减，所以它们的凸组合也一样。C 的每项都大于 D 的对应项，权重 w 从 1 严格降至 0，各列也严格递减。正值条件和末行已有的 333 分别排除两个端点及区间外的值。这个构造覆盖整个开区间，和网页滑块使用的构造不同。

### 为什么选点相同，误差要求却不同

与加性模型相比，另外两种模型的预测差绝对值都是 |439 − A| × |439 − B| 除以一个常数。两个因子都在右下角达到唯一最大值，分母分别为 158 和 439，最大差 d 分别为 53 和 8374/439。

复测四角时，每个读数的绝对误差不超过 e。四项符号可以使总误差达到 4e，两预测区间分离需要 8e &lt; d。若只测一个点与两个精确预测比较，则需要 2e &lt; d。等号处区间相接。取 e = 3，四角对比可以保证区分加性与社区交互模型，却无法保证区分加性与乘性模型。即便区分了两个模型，也不能确定其余 11 个空格。

### 盲审者选了另一个问题

只看独立题面的 Agent 选择检查最高灵敏度 446 的标定。原文第 3 节给出夹距 90 mm、转角步长 π/6 和最大绝对转角 4π/3。从零到端点共 8 步，每步 π/540 rad/mm。图 8、图 11 图注给出的 0.057 除以 0.0095 等于 6。单独改变夹距无法改变步数之比。

该读者从图 12 估读波长跨度约 41.5 nm。按正文间距，割线斜率幅值约 41.5/(16π/540) ≈ 445.8 nm·mm/rad。若读图时每端容许 ±0.5 nm，斜率可浮动约 ±10.7。这个条件估算无法代替原始数据拟合。图注也可能对应另一组光谱。要确认实际取点，需要逐谱转角、原始光谱和跟踪的谱谷信息。

**试跑范围。** 两个独立的 Codex 会话分别收到中文盲审题和中文加试题，均未继承项目对话或对方的作答。盲审者自行选取主张，加试者已得到两组表值和单调假设。这里整理了两份首答并复核算术。单次试跑不能衡量模型在未见文献上的表现。

Data adapted from [F. Zhang et al. (2020)](https://doi.org/10.3390/s20051490), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Rows reordered by increasing initial twist. All unreported entries above are mathematical constructions.
