# Does an exact traveling wave guarantee a perfect match?

# 内部行波解能保证零反射吗？

**For this bar, no.** Among all the allowed profiles, there is exactly one pair that supports the proposed field in the interior. It reflects some power at every finite positive frequency. At $\omega=200\pi$ the reflected fraction is about $6.75491\times10^{-7}$, or 0.675491 parts per million.

**在本题的杆模型中，答案是否定的。** 恰有一组材料分布能让指定的行波在内部精确成立。无论取哪个有限正频率，它都会反射一部分功率。$\omega=200\pi$ 时反射占比约为百万分之 0.675491。

This is our mathematical audit of a [hypothetical design note](open.txt). The finite device, its boundary conditions and the comparison model below are additions to the paper. We make no assertion about author intent or experimental performance.

本推导审查[虚构的设计笔记](open.zh.txt)。有限长度设备、边界条件和对照模型由我们另加。结论不涉及原作者意图或实际器件的性能。

## 1. Read the signs · 逐式核对

Bschorr and Raida, [Acoustics 2 (2020), 164–170](https://doi.org/10.3390/acoustics2010012), [§4, printed pp. 166–168](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4). Fix a straight coordinate increasing to the right and the positive speed $c=\sqrt{E/\rho}$ of (13). Keep the tangent constant. This uses the straight-path specialization of (20), without assuming a Frenet normal for a straight line. Put $g=E'/E$, $\tau(x)=\int_0^x 1/c(y)\,dy$, $s=U(x)e^{i\omega t}$ and $p=U'/U$ where $U\ne0$.

[原文第 4 节](https://www.mdpi.com/2624-599X/2/1/12)采用随行坐标系。这里固定直杆的切向量，坐标向右，取式 (13) 的正波速。从式 (20) 做直线特化，不需要为直线指定 Frenet 法向量。撇号为轴向导数，$p$ 在本文表中表示复振幅的对数导数。

| Literal line / 按印刷式 | Required $p$ / 要求 | $U/U(0)$ |
| --- | --- | --- |
| (20) on a straight path, (29) | $-g+i\omega/c$ | $E(0)e^{i\omega\tau}/E$ |
| (30) | $g-i\omega/c$ | $E e^{-i\omega\tau}/E(0)$ |
| (31) | $-g-i\omega/c$ | $E(0)e^{-i\omega\tau}/E$ |

The paper connects (31) to (19) in [Table 2 and §7](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6). Equation (20) projects (19) along the propagation direction. Projection alone need not preserve every component. In (24) the inner dot $s\mathbf t\cdot\nabla\ln E$ gives a scalar if read literally, while the other terms inside the parentheses are tensors. We therefore take the product derivative directly from (20) with (21)–(23). Both derivatives of the fixed tangent vanish, so the first equation in (26) reduces to $0=0$ without using a curvature normal. The finite matching claim is absent from this derivation.

[表 2 和第 7 节](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6)把式 (31) 与式 (19) 联系起来。式 (20) 是沿传播方向的投影，可能丢掉其他分量。按点乘理解式 (24) 的内点号，所得标量和括号内其余张量阶数不同。这里根据式 (20)–(23) 直接对乘积求导。切向量固定，式 (26) 的第一种写法两项都为零，无须引入曲率法向量。原文这段推导没有主张有限层能消除反射。

Expanding the derivative of $Es$ in (20) gives $s_t-c(gs+s_x)=0$, as in (29). The tangent component printed in (25) after (24) has $-cg$ without $s$ and a plus before $cs_x$. In dimensional units $cg$ is a rate, while $s_t$ is a velocity. Equations (27)–(28) fix the spatial derivative. Dividing (29) by $cs$ gives $i\omega/c-g-p=0$. The printed (30) has $+p$. Substituting (31) leaves $2i\omega/c$ in the former expression and $-2g$ in the latter. Reversing just the phase convention cannot fix the amplitude discrepancy with (30). The field (31) does satisfy the alternative $s_t+c(gs+s_x)=0$. We do not infer which edit was intended.

按式 (20) 的乘积求导可得式 (29)。从式 (24) 到式 (25)，印刷的切向分量中 $-cg$ 少了位移因子，$cs_x$ 前的符号也不同。有量纲时 $cg$ 是频率量纲，无法和速度直接相加。式 (27)–(28) 固定空间导数。将式 (29) 除以 $cs$ 得到的 $p$ 前是负号，式 (30) 印的是正号。代入式 (31)，两者的残差分别是 $2i\omega/c$ 和 $-2g$。只改相位约定无法消除后一处振幅差异。式 (31) 满足另一方程 $s_t+c(gs+s_x)=0$。这里不猜测作者本意。

## 2. Find all interior profiles · 求全部内部解

Use linear, local, small-strain elasticity, unit constant section, no damping and no body force. A slice has axial stress $Eu_x$. Force balance gives $\rho u_{tt}=(E u_x)_x$. Use a real displacement $\operatorname{Re}(Ue^{i\omega t})$ and put $U=Ae^{-i\omega\tau}$, $A=1/E$ after normalizing the nonzero constant, $Z=E/c=\sqrt{E\rho}$. The comparison uses $EU'$ for traction, distinct from $(EU)'$ in the source's construction.

采用局部线性小应变弹性模型，截面积恒为 1，无阻尼和体力。由微元两端轴力差等于质量乘加速度，得到上述运动方程。位移取复数表示的实部，对非零波幅做归一化。对照模型的轴力是 $EU'$，须区分原文构造中的 $(EU)'$。

$$
e^{i\omega\tau}\left[(EU')'+\omega^2\rho U\right]
=(EA')'-i\omega\left(2ZA'+Z'A\right).
$$

The terms of order $\omega^2$ cancel because $E(\tau')^2=\rho$. For even one real $\omega>0$, both remaining real coefficients must vanish. Since $EA'=-g$ and $A(2ZA'+Z'A)=(ZA^2)'$, this is equivalent to $g'=0$ and $(Z/E^2)'=0$. These conditions are sufficient by the same identity. The endpoint data fix everything.

二阶频率项相消。只需一个正实频率，实部和虚部就必须同时为零。两项分别要求 $g$ 和 $Z/E^2$ 为常数，反向代入也成立。用端点数据即得唯一分布。

$$
a=\ln 2,\quad E=e^{ax},\quad \rho=e^{3ax},\quad c=e^{-ax},\quad Z=e^{2ax},\quad
\tau=(e^{ax}-1)/a.
$$

**A weaker check can miss the problem.** For $E=1+x,\ \rho=E^3$, the mean flux of the trial field is constant because $ZA^2=1$. Yet $(EA')'=1/(1+x)^2$ never vanishes. A flux check alone cannot certify local balance.

**只检查通量可能漏判。** 取 $E=1+x,\ \rho=E^3$，候选场的平均功率恒定，但上述实部处处非零，局部力平衡仍然失败。

## 3. Match both joins · 同时匹配两个接头

Choose incident displacement one at $x=0$. The left lead has $U=e^{-i\omega x}+R e^{i\omega x}$ and the right lead has $U=T e^{-2i\omega(x-1)}$. At each perfect bond, continuity of $U$ expresses compatibility, and continuity of $\sigma=EU'$ follows by integrating force balance across a massless join. Neither condition demands a continuous material derivative.

入射位移振幅在左端归一化，右端透射振幅以右接头为相位参考。完全粘合保证位移连续，对无集中质量和集中力的接头积分得到轴力连续。材料参数的导数可以跳变。

Write $Y=EU$ and $D=dY/d\tau$ inside. The two conjugate traveling solutions span the local solution space for $\omega>0$. Thus $d^2Y/d\tau^2+\omega^2Y=0$, while $\sigma=ED-aY$. Put $b=a/2,\ \theta=\omega/a,\ C=\cos\theta,\ S=\sin\theta$.

层内两个共轭的行波解线性无关。变换后可用正余弦传播。关键是从 $Y$ 换回轴力时保留 $-aY$。

$$
\begin{aligned}
Y_0&=1+R,& D_0&=(a-i\omega)+(a+i\omega)R,\\
Y_1&=2T,& D_1&=(b-i\omega)Y_1,\\
Y_1&=C Y_0+(S/\omega)D_0,& D_1&=-\omega S Y_0+C D_0.
\end{aligned}
$$

Eliminating the right boundary variables gives $F+GR=0$ with

$$
\begin{aligned}
P&=(a-b)C-abS/\omega,\\
F&=P+i(a+b)S,\\
G&=P-2\omega S+i[2\omega C+(a-b)S].
\end{aligned}
$$

If $R=0$, then $F=0$. Its imaginary part requires $S=0$, hence $C=\pm1$ and $P=\pm(a-b)\ne0$. This rules out **every** finite positive frequency, including exact half-wave phases. Expansion gives $|G|^2=4\omega^2+|F|^2>0$. Consequently

若零反射，则 $F=0$。虚部迫使 $S=0$，此时实部却是非零的 $\pm(a-b)$。这排除了**所有**有限正频率，包括层内相位恰为半波整数倍的情形。分母模平方恒正，故解唯一。

$$
R=-F/G,\quad T=i\omega/G,\quad
\mathcal R=|R|^2,\quad\mathcal T=4|T|^2,\quad\mathcal R+\mathcal T=1.
$$

The factor four comes from the lead impedance ratio. The time-averaged rightward energy current is $-\operatorname{Re}(\sigma\overline{i\omega U})/2$. A right-going wave carries $Z\omega^2|U|^2/2$. In a uniform bar $E=\rho=1$ we instead get $R=0$ and $T=e^{-i\omega}$.

功率系数中的 4 来自两侧波阻抗之比。平均向右能流等于轴力与质点速度乘积的负时间平均值。均匀杆对照放宽了 $E(1)=2$，得到零反射与单位透射功率。

## 4. Test it · 数值复核

Run `python audits/layer/bar.py` with Python 3.11+. The second method integrates $U'=-i\omega H/E,\ H'=-i\omega\rho U$ backward with $H=\sigma/(-i\omega)$. Start at the right with $(U,H)=(1,4)$, then divide the returning amplitude $(U-H)/2$ at the left by the incoming amplitude $(U+H)/2$. It uses no transformed propagation matrix.

使用 Python 3.11 以上版本运行上述脚本。第二种方法直接积分位移和归一化轴力，从右端纯出射条件反向推进，在左端分解出入射和反射振幅。它没有使用解析传播矩阵。

| $\omega=200\pi$ | Result / 结果 |
| --- | --- |
| $R$ | $0.00006639559726+0.00081919612346i$ |
| $\mathcal R$ | $6.75490664035\times10^{-7}$ |
| $\mathcal T$ | $0.999999324509336$ |
| Absolute discrepancy in $\mathcal R$ at 32,768 RK4 steps / 反射率绝对差 | $8.88\times10^{-13}$ |
| 65,536 steps | $5.55\times10^{-14}$ |
| 131,072 steps | $3.47\times10^{-15}$ |

Use an absolute replication tolerance of $10^{-12}$ on $\mathcal R$ at 65,536 steps. Halving the mesh spacing reduces the discrepancy by roughly sixteen here, consistent with fourth-order integration. This is an observed numerical check, without a certified bound on roundoff. The nonzero result follows from the analytic argument.

65,536 步时对反射率采用 $10^{-12}$ 的绝对复算容差。网格减半，差值约缩小十六倍，符合四阶行为。这里没有给出严格的浮点误差界，反射非零由解析论证保证。

**Control with the same modulus.** Keep $E=2^x$ but choose $\rho=1/E$. Then $Z=1$. With travel time extended continuously into both leads, $U=e^{-i\omega\tau}$ gives $\sigma=-i\omega U$ throughout and zero reflection. It lacks the $1/E$ factor in (31). Changes in modulus alone do not imply a mismatch.

**保持弹性模量的对照。** 保留 $E=2^x$，改用 $\rho=1/E$，则波阻抗恒为 1。用连续延拓的走时构造单位振幅行波，位移和轴力同时匹配，反射为零。该波不含式 (31) 的 $1/E$ 振幅因子。仅凭模量改变无法断定存在反射。

**Limits.** With $\lambda=2\pi c/\omega$, the maximum interior relative changes per wavelength in (14) are $a/100\approx0.00693$ and $3a/100\approx0.02079$ at this frequency, using one-sided values at the ends. The gradients change abruptly across the joins. The no-zero statement holds mathematically for the specified piecewise bar, even where the slow-variation premise may fail. As $\omega$ grows, $\mathcal R=O(\omega^{-2})$. These results do not test curved rays, losses, dimensions beyond one or a real device.

**范围。** 取内侧单边导数，式 (14) 中每波长的相对变化最大约为 0.00693 和 0.02079。接头处材料梯度突变。全频结论是指定分段杆模型的数学性质，不意味着低频时仍满足缓变假设。高频下反射率为 $O(\omega^{-2})$。未检验弯曲射线、耗散、多维情形或实际器件。
