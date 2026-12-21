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

### Four synthetic repeats · 四次合成重复

Try averaging in the order described in §4. Use the same baseline for both times within each repeat. Multiply it by the factor in each column to get the corresponding reading.

按 §4 的顺序先配对再平均。每次重复中，两个时刻分别用当次基准乘以表中因子，得到各自读数。

| Repeats · 重复 | Baseline · 基准 | Factor at 20 min · 因子 | Factor at 2 h · 因子 |
| --- | ---: | ---: | ---: |
| 1, 3 | 0.0181 | 0.24966 | 0.30966 |
| 2, 4 | 0.0381 | 0.32234 | 0.26234 |

Both columns average to a factor of 0.286, a change of −71.4%. The mean readings are 0.0084 and 0.0078. The baseline mean is 0.0281. These constructed pairs reproduce the printed means exactly. The actual repeat values remain unknown. [Check both averaging orders with exact fractions](../tests/test_common_scale.py).

两列因子的均值都是 0.286，故两列的平均相对变化都是 −71.4%。基准均值为 0.0281，两列读数均值分别为 0.0084 和 0.0078。这组构造能精确复现表中的均值，实际各次读数仍未知。

## How many rows can agree? · 最多有多少行相容？

When the intersection is empty, call `largest_common_scales` with the same arguments. Each result includes the exact bounds, the two labels that set them, and `members` in input order. Results are sorted by lower bound. A broad interval can belong to two tied groups even when their narrow intervals are disjoint.

若所有行没有共同解，可用相同参数调用 `largest_common_scales`。它返回所有行数最多的相容组，按下界递增排列。每组保留精确上下界、决定两端的行和按输入顺序排列的成员。宽区间可以同时属于两个并列组。

```python
from tools.common_scale import largest_common_scales

rows = [("left", "1.0", "2"), ("wide", "1", "1"), ("right", "2", "1.0")]
print([g.members for g in largest_common_scales(rows)])
# [('left', 'wide'), ('wide', 'right')]
```

The sweep counts arrivals before departures at a shared endpoint. It reports every largest group, so a table with many ties can produce a large output. [Try 12 pairs of scores from a paper](../audits/bns-disk/README.md#table-1).

同一点先计入开始的区间，再移除结束的区间，故恰好相触也算相容。并列组很多时，列出全体成员可能产生大量输出。[用论文中的 12 组评分复算](../audits/bns-disk/README.md#table-1)。

## Exact check · 精确判据

`tools.common_scale.common_scale(rows, *, percent=False, multiplier=1)`

For each `(label, value, factor)`, let v be the value and f the factor (or `1 + P/100` in percent mode). With unit multiplier m, `m × v = B × f`. Each positive interval pair admits every ratio between the two extremes. Independent choices make a common intersection necessary and sufficient.

每行取值 v 与实际因子 f 的区间都须严格为正。换算系数 m 乘在 v 上。每行可取遍两极值间的比值，故在独立取值假设下，下界不大于上界当且仅当存在共同解。

```text
lower = max_i (m × v_min[i] / f_max[i])
upper = min_i (m × v_max[i] / f_min[i])
compatible = lower <= upper
```

Use a nonempty iterable of triples, unique nonblank printable string labels, fixed decimal strings such as `10` or `-71.4` (no exponent or units), a Boolean `percent` and a positive `int` or `Fraction` multiplier. The frozen result has exact `Fraction` bounds and `lower_row`, `upper_row` (first label on ties). Invalid input raises `ValueError`. The CLI prints UTF-8. Either verdict exits with 0. Invalid input or a fraction too long for Python to print exits with 2 before any verdict.

行集非空，标签须唯一、非空白且仅含可打印字符，两列用不带单位、指数的定点十进制字符串。`percent` 取布尔值，m 为正整数或正 `Fraction`。结果只读，精确分数界并列时保留首行标签。非法输入引发 `ValueError`。命令行用 UTF-8 输出，两种判定均退出 0。输入不合法或精确分数超过 Python 的数字输出限制时不输出判定，退出 2。
