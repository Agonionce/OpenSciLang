# Can modulus ratios verify the displacement? · 模量比能验证位移吗？

[Zhang et al., Materials 17 (2024), 4636](https://doi.org/10.3390/ma17184636) · §§2–4, Eqs. (3), (8)–(10), Figs. 2, 6, 10–12 · [#168 record / 记录](../contributions/elastic-c4abb76b6d5b/ceramic-modulus-measurement-chain.json) · [Python](../tools/beam_compliance.py)

For a simply supported Euler–Bernoulli beam with small deflections and constant flexural rigidity, the displacement magnitude is $w=FC/(EI)$. Use total transverse force $F$, bending modulus $E$ and second moment of area $I$ about the bending axis. With lengths in mm and force in N, $C$ is in mm³, $I$ in mm⁴ and $E$ in MPa.

简支 Euler–Bernoulli 梁在小挠度、抗弯刚度恒定时，挠度幅值为 $w=FC/(EI)$。$F$ 为横向总力，$E$ 为弯曲模量，$I$ 为绕弯曲轴的截面二次矩。长度用 mm、力用 N 时，$C$、$I$、$E$ 的单位依次为 mm³、mm⁴、MPa。

Let $L$ be the support span, $p$ the centered contact width and $a=(L-p)/2$ the distance from a support to the nearer contact edge. The tool accepts $0≤p<L$. At zero width all four coefficients reduce to $L^3/48$.

支承跨度为 $L$，居中接触区宽度为 $p$，支点到近侧接触边缘的距离为 $a=(L-p)/2$。工具限定 $0≤p<L$。宽度为零时四个系数均为 $L^3/48$。

| Field / 字段 | Load / 加载 | Readout / 观测位置 | $C$ |
|---|---|---|---|
| `.three` | Center point / 跨中集中力 $F$ | Midspan / 跨中 | $L^3/48$ |
| `.four` | Two edges / 两边缘各 $F/2$ | Midspan / 跨中 | $a(3L^2-4a^2)/48$ |
| `.distributed` | Uniform over central width / 中央区段均布 $F/p$ ($p>0$) | Midspan / 跨中 | $L^3/48-p^2(4L-p)/384$ |
| `.edge` | Same four-point load / 同一四点加载 | Either loading point / 任一加载点 | $a^2(3L-4a)/12$ |

## Ordering the coefficients · 几何系数的排序

Set $x=p/L$ and $K=384C/L^3$. Substituting $a=L(1-x)/2$ gives three successive differences.

令 $x=p/L$，$K=384C/L^3$。代入 $a=L(1-x)/2$，依次相减得

$$
\begin{aligned}
K_{\mathrm{three}}-K_{\mathrm{distributed}} &= x^2(4-x),\\
K_{\mathrm{distributed}}-K_{\mathrm{four}} &= x^2(8-3x),\\
K_{\mathrm{four}}-K_{\mathrm{edge}} &= 12x^2(1-x).
\end{aligned}
$$

For $0<x<1$ all three differences are positive. At $x=0$ all four $K$ equal 8. Only the first three coefficients compare loading models at midspan. For common $F$, $I$ and $w_0>0$, the factor $F/(I w_0)$ cancels in modulus ratios, hiding any shared displacement scale error. The last difference compares two readout positions under the same load.

在 $0<x<1$ 时，三个差值均为正。零宽极限 $x=0$ 时，四个 $K$ 均为 8。只有前三个系数用于比较不同加载模型的跨中挠度。固定相同的 $F$、$I$ 和 $w_0>0$ 时，公共因子 $F/(I w_0)$ 在模量比中消去，因此倍率无法揭示共同的位移尺度误差。最后一项差值比较同一加载下的两个观测位置。

## Probe edge to midspan · 从探针边缘到跨中

Under symmetric rim contact the TMA probe reads edge motion $w_l$. Check seating, especially on the first cycle. Correct instrument drift using the thick alumina plate baseline, assuming negligible plate deflection. Use the high-load proportional segment at the start of unloading. Baseline correction cannot remove specimen slip at low load. For this contact model Eq. (8) gives $w_0=w_l C_{four}/C_{edge}$.

对称边缘接触时，TMA 探针读取边缘位移 $w_l$。先检查试样是否就位，尤其是首循环。按厚氧化铝板挠度可忽略的假设，用该板基线校正仪器漂移。取初始卸载的高载比例段，基线校正无法消除低载滑移。在这一接触模型下，按式 (8) 换算跨中挠度 $w_0=w_l C_{four}/C_{edge}$。

Run in Python from the repository root. The 8.8 mm span and 3.4 mm probe diameter give $a=2.7$ mm. The displacement is synthetic. Use integers, fractions or exact strings, avoiding floats.

在仓库根目录用 Python 运行。跨度 8.8 mm、探针直径 3.4 mm 给出 $a=2.7$ mm。位移为合成值。长度传整数、分数或精确字符串，避免浮点数。

```python
from fractions import Fraction as Q
from tools.beam_compliance import coefficients

if not __debug__:
    raise SystemExit("Run this example without -O or -OO")

c = coefficients("8.8", "3.4")
wl = Q(1404, 10**6)
w0 = wl * c.four / c.edge
assert w0 == Q(1693, 10**6)
for k, ratio in [(c.three, Q(170368, 137133)), (c.distributed, Q(635521, 548532))]:
    assert (k / w0) / (c.four / w0) == (k / wl) / (c.four / wl) == ratio
    assert (k / wl) / (k / w0) == Q(1693, 1404)

# Separate geometry / 独立几何算例
d = coefficients(6, 2)
assert (d.three, d.four, d.distributed, d.edge) == (Q(9, 2), Q(23, 6), Q(205, 48), Q(10, 3))
```

Fig. 12 holds $F$, $I$ and the converted $w_0$ fixed. The common factor $F/(I w_0)$ cancels. Substituting $w_l$ inflates all three moduli by $1693/1404$ while preserving both ratios (about 1.24 and 1.16). These ratios compare load models. They cannot validate absolute moduli. Reinterpreting raw readings under another contact model requires its own displacement relation.

图 12 固定 $F$、$I$ 和换算后的 $w_0$，公共因子 $F/(I w_0)$ 在比值中消去。误用 $w_l$ 会使三个模量都放大到原来的 $1693/1404$ 倍，两个比值仍约为 1.24 和 1.16。这些比值比较加载模型，无法验证绝对模量。若改用其他接触模型从原始读数反演，须另给该模型的位移关系。

[Zhu et al., Coatings 11 (2021), 245](https://doi.org/10.3390/coatings11020245), §§4.2–4.3, Figs. 9–11, Eqs. (11)–(12), fit curvature from a 3D DIC displacement field and use a laminate model for coating modulus and residual stress. Curvature and layer properties cannot replace the probe displacement and single-section $I$ here.

对读 Zhu 等的四点弯曲试验，作者从 3D DIC 位移场拟合曲率，再用层合模型反演涂层模量与残余应力。曲率和分层参数不能直接代入此处的探针位移与单一截面 $I$。
