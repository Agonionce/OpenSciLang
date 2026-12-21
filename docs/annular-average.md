# Can a moving fluid have zero bulk velocity? · 局部运动时截面均速能否为零？

[Shapiro, Grossman and Greenblatt, §2.2, Eqs. (16)–(18)](https://www.mdpi.com/1996-1073/14/5/1410) use the area mean of axial velocity. Figure 4 compares phase-averaged bulk velocities. The volume flow rate is this mean times the cross-sectional area. The [initial study](../contributions/turbulence-22e2e951a389/annular-average-reference.json) chose piecewise linear interpolation to turn finite samples into a profile.

取同一相位的轴对称轴向速度，以管轴为起点，以无滑移的管壁为终点。式 (16) 的截面均速乘以面积才是体积流量。图 4 比较相位平均后的截面均速。分段线性插值是这里选用的数值模型，首段不一定满足原文式 (9) 的轴心零导数条件。

## Replay · 复算

Run from the repository root. Use integer µm for radii and integer mm/s for signed velocities, each bounded in magnitude by 10⁶. Supply the wall radius separately so an interior zero cannot silently truncate the profile. Equal IDs must denote the same phase on a shared clock.

在仓库根目录运行。半径用整数微米，带符号速度用整数毫米每秒，绝对值均不超过 10⁶。管壁半径须独立给出，内部零速点不能充当管壁。调用者负责同步时钟和相位编号。

```python
from tools.annular_average import bulk_velocity

for middle in (1, -1):
    print(bulk_velocity([0, 1000, 2000], [6, middle, 0],
                        wall_radius=2000, phase_ids=[7, 7, 7]))
# 1
# 0
```

The weights here are (1, 6, 5)/12. Multiply the second profile by the same sinusoid at every radius. The mean then vanishes at **every** phase, so its fundamental cannot normalize the local response. A single zero crossing is insufficient.

此处的权重为 (1, 6, 5)/12。若第二条剖面在各半径上同乘一个正弦信号，每个相位的均速都为零。局部仍可振荡，但整体基频不能用作归一化分母或相位参考。单个相位的均速为零不足以推出这一结论。

## Exact refinement · 插点何时保持均速

On a linear segment from (x, u) to (z, w), integrate the two linear basis functions against radius. With pipe radius a and maximum absolute sampled speed M,

```text
N(x,z,u,w) = 6 ∫[x,z] r u(r) dr = (z−x)[(2x+z)u + (x+2z)w]
U = ΣN / (3a²)
|N| ≤ 3M(z²−x²)                  Σ|N| ≤ 3Ma² ≤ 3×10¹⁸
```

Both weights are nonnegative. Their sum gives the first bound and adjacent squared radii cancel in the second. Python uses integers and returns an exact fraction. A fixed-width port would also have to check every intermediate.

单段两权重非负，和为 3(z²−x²)。逐段相加时内点的平方项抵消，因此任意部分和的绝对值也在上界内。工具保留精确分数，移植到定宽整数时仍需逐项检查中间值。

For x < y < z insert (y, v). Expanding the two new segments gives

```text
N(x,y,u,v) + N(y,z,v,w) − N(x,z,u,w)
  = (x+y+z)[(z−x)v − (z−y)u − (y−x)w].
```

The first factor is positive. The second vanishes exactly when the inserted point lies on the original line. For radii (0, 1, 4) and speeds (5, −3, 0), the mean is −55/48 mm/s. Inserting (2, −2) preserves it. Inserting (2, −1) raises it to −17/24 mm/s.

第一因子为正，故单点插入保持均速当且仅当三点共线。对上述非均匀网格，若先对插入速度取整使其偏离原线，均速也会改变。

The [tests](../tests/test_annular_average.py) use a separate antiderivative and check the identity on three speed basis vectors and a 3 × 3 × 3 radius grid. Both formulas are linear in the speeds and at most quadratic in each radius, so univariate interpolation in each variable determines the polynomial. This argument concerns the displayed expressions. The tests run Python only.

测试用独立的原函数复算积分。对速度的三个基向量，分别取每个半径的三个不同值。两边对各半径至多二次，逐变量插值可确定整个多项式。这个推导只针对所列公式。测试未构建 Rattle 或 AnTT，也没有复现实验流场。

```sh
python -m doctest tools/annular_average.py
python -m unittest discover -s tests -p test_annular_average.py
```
