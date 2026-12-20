# Can a table identify five duplicates?

[中文](#中文) · [Try the three cases](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#pairs/overlap) · [Blind reading](../../prompts/discovery/09-en.txt) · [Separate reconstruction challenge](../../prompts/pairs-en.txt)

**Reviewer notes with solutions.** Save the first response before showing this page. A and B give exactly the same 24 statistics, even before rounding. Their input groups share five pairs in A and none in B. C matches the printed values too, yet its exact moments rule out deduplication alone.

[Uchiyama et al. (2019), §6.1 and Table 4, pp. 6474–6475](https://amt.copernicus.org/articles/12/6465/2019/amt-12-6465-2019.pdf#page=11) compare aerosol optical depth at 532 nm. The groups contain 1,192 daytime pairs, 702 nighttime pairs and 1,889 combined pairs. The authors do not claim to have removed five duplicates. **The merge rule is a hypothesis we test.** The numerical pairs here are synthetic. They do not reproduce the plotted observations or identify a calibration error.

## Replay from a checkout

Run from the repository root with Node.js 20+. Alternatively, download each synthetic CSV from the page in order A, B, C. The independent checker uses only the Python 3.11+ standard library. Keep all ten decimal places, including the two almost coincident points.

```sh
node web/research/research-pairs.js overlap > overlap.csv
node web/research/research-pairs.js filter > filter.csv
node web/research/research-pairs.js shift > shift.csv
python audits/pairs/check.py overlap.csv filter.csv shift.csv
```

The checker accepts the downloaded filenames too. Supply all three paths in order. It checks the input ranges, distinctness, set operations, counts, all rounding intervals and the unrounded equalities. In the CSV, the **Combined** group is the output of each hypothetical procedure. Never append it to the inputs as more observations.

## What the original comparison says

The paper describes averaging over 15 minutes. A shared time bin alone does not imply an identical pair. Following the equation in the table note, take x = POM-02, y = NIES/HSRL. [Figure 7](https://amt.copernicus.org/articles/12/6465/2019/amt-12-6465-2019.pdf#page=15) plots the instruments on the opposite axes. Swapping predictors changes a fitted regression. Reversing the difference sign does preserve the squared-error bound below.

For each row we assume the same equally weighted pairs in every field, bias = mean(y − x), RMS difference with denominator n, Pearson correlation and ordinary least squares with an intercept. We calculate regression RMS with denominator n. Approximate 95% half-widths use 1.96 standard errors with residual variance RSS/(n−2). These choices define our reconstruction. They do not determine the authors' software or resolve the axis discrepancy.

### A necessary bound from three columns

[Community submission #403 by @UknownPerson](https://github.com/Ephemeral6/OpenSciLang/pull/403) checks the counts, bias and RMS differences. If the combined row is exactly the union, write I for the five shared pairs and Q for the sum of squared differences. Then Q(I) = Q(day) + Q(night) − Q(combined). Allowing half a unit in the last printed place gives

```text
Q(I) ≥ 1192 × 0.08655² + 702 × 0.08375² − 1889 × 0.08395²
     = 0.5401065325.
```

At least one shared pair must have |y − x| ≥ √(0.5401065325/5) > 0.3286659. A matching archive with no such pair would falsify this merge rule under the assumptions above. A large difference alone cannot establish duplication.

### From a regression to pairs

Our extension uses every column. Write d for mean(y − x), R for its RMS, a and b for the regression slope and intercept, and r for correlation. With nonzero r and a ≠ 1, the line goes through the means. The residual is orthogonal to x, so

```text
mean(x) = (d − b)/(a − 1)
var(x)  = (R² − d²)/((a − 1)² + a²(1/r² − 1))
cov(x,y) = a var(x)            var(y) = a² var(x)/r²
```

Variances here use n. This recovers the six totals n, Σx, Σy, Σx², Σxy, Σy². Try candidate values within the rounding intervals and subtract the combined totals from the two input totals. Each resulting block needs a positive semidefinite centred matrix. This is a search aid. The proof of existence is the explicit [generator](../../web/research/research-pairs.js) and the independent [rational check](check.py).

| Case | What changes | Shared input pairs | Implied centred sum for five x values |
| --- | --- | ---: | ---: |
| A | Take the union | 5 | +0.03764452 |
| B | Replace five daytime pairs, then exclude their replacements | 0 | +0.03764452 |
| C | Translate the combined row only | 5 | −0.08951927 |

**A.** Take 1,187 day-only pairs, 697 night-only pairs and five shared pairs. The generator expands eleven small groups. A centre with multiplicity k gets offsets (2i − k + 1) × 10⁻¹⁰ in x for i = 0,…,k−1. It constructs the shared group once. Every pair is distinct within its group and both coordinates lie strictly between 0 and 1.

**B.** Reflect only the five daytime copies about their joint mean m, replacing p by 2m − p. Each centred vector changes sign. Its outer product stays the same, preserving all six totals and thus every regression and error statistic. The reflected pairs occur in neither original group. Drop those five replacements from the disjoint inputs. The combined pairs are exactly A's union. **No extra decimal places on those summaries can separate A and B.**

**C.** Keep both inputs from A. Subtract 0.0003 from both coordinates of every combined pair. If deduplication alone explained the three rows, the implied five x values would have sum s and sum of squares q given by inclusion–exclusion. Their centred sum q − s²/5 would have to be nonnegative. It is negative here. C differs from A before rounding but the combined intercept and its half-width still fit the same printed cells. A positive centred sum by itself would not prove the rule.

We compare rational values or squared positive endpoints with strict inequalities, so neither numerical tolerances nor midpoint choices decide a match. All three cases also fit the printed regression RMS when dividing RSS by n−1 or n−2. Resolving what actually happened would require the labelled observations, time bins, weights, matching and filtering logs. The paper's data availability statement directs readers to the corresponding author.

## A blind reader checked another claim

A separate Codex session received only the Chinese blind prompt and the paper. It chose [§6.3 and Table 9 at 380 nm](https://amt.copernicus.org/articles/12/6465/2019/amt-12-6465-2019.pdf#page=13). The two marginal intervals include slope 1 and intercept 0. That alone does not test their joint restriction. This is a sensitivity calculation using the two RMS columns, not a reanalysis of the raw pairs.

Assume 20 fixed predictors, independent Gaussian errors with equal variance, and the same divisor n for both RMS values. With R = 0.0425 about the identity line and u = 0.0296 about the fitted line, the two-restriction statistic is F = 9(R²/u² − 1) ≈ 9.554. The F(2,18) upper tail is (u/R)¹⁸ ≈ 0.00149. Allowing half a last place on both RMS values gives approximately 0.00141–0.00157.

Change only the error model to known common pairwise correlation 0.2. The variance in the mean direction is now six times the variance in the other directions. The fitted residual has zero mean, so it keeps its relative weight. For the identity line replace R² by R² − (5/6)(−0.0289)². The tail probability rises to about 0.119. The assumed correlation is hypothetical. Neither calculation establishes physical equivalence or an instrument defect. This was one unscored trial.

## 中文

[切换三组数据](https://ephemeral6.github.io/OpenSciLang/zh/research.html#pairs/overlap) · [独立盲审](../../prompts/discovery/09-zh.txt) · [全表重建进阶题](../../prompts/pairs-zh.txt)

**以下含解答。** [Uchiyama 等（2019）第 6.1 节、表 4](https://amt.copernicus.org/articles/12/6465/2019/amt-12-6465-2019.pdf#page=11)比较 532 nm 气溶胶光学厚度。日测 1,192 对，夜测 702 对，合并后 1,889 对。“去重五条”是我们检验的假说。作者没有在这里声称自己做过去重。

按表注取 x 为 POM-02、y 为 NIES/HSRL，图 7 的坐标顺序相反。假设每行各列共用同一组等权配对，偏差取 y−x 的均值，相关用 Pearson，回归用带截距最小二乘，两列均方根的分母均取 n。区间半宽取 1.96 倍标准误，残差方差按 RSS/(n−2) 计算。这些是复算约定。对调回归方向会改变拟合，差值整体反号则不改变平方和。

[社区投稿 #403](https://github.com/Ephemeral6/OpenSciLang/pull/403)先复算了样本数、偏差和均方根。若五条配对确实完全重复，日、夜两组的差值平方和相加再减合并组，就得到五条的平方和。按显示末位向最不利方向各放宽半格，下界为 0.5401065325，至少一条绝对差超过 0.3286659。若原始配对中没有这么大的差，就能否定该假说。共用一个时间箱不能证明数值对相同。

这里把检验扩展到全部 24 项。用上面的回归恒等式，将每组统计量还原为样本数、两列之和、两列平方和与交叉乘积和。对候选未舍入值做容斥，再检查各块离均差矩阵能否半正定。最终存在性由具体配对给出。

- **A 去重。** 日测独有 1,187 对，夜测独有 697 对，另有五对相同读数。组内各对互异，两列都在 0 和 1 之间。合并时每对只计一次。
- **B 筛选。** 只把日测中那五对读数绕自身的均值点作中心对称。每个离均差向量反号，外积不变，均值不变。两组现在没有重合，合并时剔除五个新点，得到与 A 完全一样的合并组。**即便公开这 24 项统计量的全部小数，也无法区分 A、B。**
- **C 平移。** 保留 A 的两组输入，合并后才把两个读数各减 0.0003。若仅靠去重，反推出五个 x 的总和 s 和平方和 q 应满足 q − s²/5 ≥ 0。这里却约为 −0.08951927。四位小数显示仍逐项相符，未舍入数据已排除单纯去重。

用页面下载三份合成 CSV，按 A、B、C 的顺序把文件名传给上方 Python 命令。校验器用有理数比较开区间，正平方根用端点平方检验。将回归残差分母换成 n−1 或 n−2，三个案例的显示值仍相符。合成读数没有重建图 7 的原始散点。要确认真实处理流程，还需要配对编号、时间箱、权重和筛选日志。

**另一次独立初读。** 只收到中文盲审任务和论文的 Codex 会话选择了表 9 的 380 nm 通道。斜率与截距的两个区间分别覆盖 1 和 0，不能代替联合检验。假定固定自变量、独立同方差正态误差、两列均方根均以 20 为分母，按上方公式复算，联合检验的 p 值约 0.00149。只将误差改成两两相关系数均为 0.2，均值方向的相对方差增至六倍，p 值变成约 0.119。这个相关系数是假设，无法从表 9 认定。一次试答不能衡量模型能力，也无法据此断定仪器存在偏差。

Table data adapted from [A. Uchiyama et al., Atmospheric Measurement Techniques 12 (2019), 6465–6488](https://doi.org/10.5194/amt-12-6465-2019), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We reordered the groups, transposed the display, recorded interval half-widths and generated synthetic controls.
