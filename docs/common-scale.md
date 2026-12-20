# Can the rows share one positive scale? · 各行能否共用一个正比例参数？

Run [common_scale.py](../tools/common_scale.py) from the repository root. Each printed number varies independently by half its last place, endpoints included. `10` allows [9.5, 10.5] while `10.0` allows [9.95, 10.05]. These bounds describe display precision, with no confidence level attached.

在仓库根目录运行，保留原表末尾的零。每个印数可在末位半格内独立取值，包含两端。只有 B 共享。这是显示精度假设，不能当作置信区间。

## Ruetz et al. · Load-bearing area / 承载截面

[Applied Sciences 15 (2025), 11132](https://www.mdpi.com/2076-3417/15/20/11132) · §2.1.2, Fig. 1, Eq. (5), §3.2, Fig. 12 · [Record / 记录](../contributions/acoustic-556d44424d9e/load-to-time.json)

Pair only the two range endpoints. Convert force from kN to N and divide by stress in MPa (N/mm²). Can one uniform area explain both?

只配对载荷与应力的两端，不假定中间两档。若应力均匀，能否用同一截面解释两端？

```sh
python tools/common_scale.py --multiplier 1000 --row first 10 100 --row last 40 400
```

**compatible** ∙ `79000/801 (last) ≤ B ≤ 81000/799 (last)` mm²

Both centers give 100 mm². The interval excludes the full rectangle 50 × 5 = 250 mm². The actual gauge area needs independent measurement.

两端中心值都给出 100 mm²。区间排除按印刷尺寸全宽承载的 250 mm²，实际标距截面仍需独立测量。

## Jun et al. · One baseline / 共同基准

[Metals 10 (2020), 38](https://doi.org/10.3390/met10010038) · §3.2, Eq. (3), §4, Table 2, PZT→PZT (ref. 33) · [Record / 记录](../contributions/acoustic-77113acaf8cd/aging-response.json)

Can the two printed mean slopes M (β′) and percentage changes P satisfy `M = B × (1 + P/100)`? B has the same units as M. Leave the zero-minute baseline free.

只用 20 min 和 2 h 的斜率均值及变化百分数，不固定 0 min 的印数。即使两个 −71.4% 各自允许有效因子落在 [0.2855, 0.2865]，能否找到同单位的共同基准 B？

```sh
python -m tools.common_scale --percent --row 20min 0.0084 -71.4 --row 2h 0.0078 -71.4
```

**incompatible** ∙ `lower = 167/5730 (20min) > upper = 157/5710 (2h)`

This rules out the shared baseline for the printed summaries only. Section 4 reports mean changes over four repeats. Averaging paired changes with varying baselines can give a different result.

这只排除汇总值直接共用分母的假设。§4 报告四次重复的相对变化均值。若逐次基准不同，先配对求变化再平均可以得到不同结果，不能据此断言原文算错。

## Exact check · 精确判据

`tools.common_scale.common_scale(rows, *, percent=False, multiplier=1)`

For each `(label, value, factor)`, let v be the value and f the factor (or `1 + P/100` in percent mode). With unit multiplier m, `m × v = B × f`. Each positive interval pair admits every ratio between the two extremes. Independent choices make a common intersection necessary and sufficient.

每行取值 v 与实际因子 f 的区间都须严格为正。换算系数 m 乘在 v 上。每行可取遍两极值间的比值，故在独立取值假设下，下界不大于上界当且仅当存在共同解。

```text
lower = max_i (m × v_min[i] / f_max[i])
upper = min_i (m × v_max[i] / f_min[i])
compatible = lower <= upper
```

Use a nonempty iterable of triples, unique nonblank string labels, fixed decimal strings such as `10` or `-71.4` (no exponent or units), a Boolean `percent` and a positive `int` or `Fraction` multiplier. The frozen result has exact `Fraction` bounds and `lower_row`, `upper_row` (first label on ties). Invalid input raises `ValueError`. The CLI prints UTF-8. Either verdict exits with 0. Invalid input or a fraction too long for Python to print exits with 2 before any verdict.

行集非空，标签为非空白且唯一的字符串，两列用不带单位、指数的定点十进制字符串。`percent` 取布尔值，m 为正整数或正 `Fraction`。结果只读，精确分数界并列时保留首行标签。非法输入引发 `ValueError`。命令行用 UTF-8 输出，两种判定均退出 0。输入不合法或精确分数超过 Python 的数字输出限制时不输出判定，退出 2。
