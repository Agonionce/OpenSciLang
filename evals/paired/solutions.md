# Three ways to test uniqueness · 三种唯一性检验

[Review masked replies before reading](https://ephemeral6.github.io/OpenSciLang/replay.html?lang=en#pair) · [先做匿名评审](https://ephemeral6.github.io/OpenSciLang/zh/replay.html#pair) · [Exact witness checks](reproduce.py)

## 1. An extra phase · 追加一次测量

Write S = a + c and D = a − c. After removing the common phase exp(iθ), the complex amplitude is S cos θ + b − i D sin θ. Equating coefficients gives

- a² + b² + c² = 62,
- bS = 35,
- ac = 6.

At θ = 0 positivity fixes b + S = √144 = 12. Hence b and S are the two roots of x² − 12x + 35 = 0. For either choice of S, a and c are the two roots of x² − Sx + 6 = 0. Both orders remain possible. These exhaust the positive real solutions without assuming integer pressures. Substitution verifies both the constant and the harmonic coefficients.

| Triple (mPa) | Middle share | D (mPa) | New reading at θ = φ = π/2 (mPa²) |
| --- | --- | --- | --- |
| (3, 7, 2) | 49/62 | 1 | 36 |
| (2, 7, 3) | 49/62 | −1 | 64 |
| (6, 5, 1) | 25/62 | 5 | 0 |
| (1, 5, 6) | 25/62 | −5 | 100 |

The scan permits both verdicts. At the new setting the common-phase-removed amplitude is S cos θ + b cos φ + i(b sin φ − D sin θ). Its squared magnitude equals

Q(θ) + 70(cos φ − 1) cos θ − 2bD sin θ sin φ.

The first two terms are shared by all states. Put u = sin θ sin φ. Relative to the shared value, the two possible readings are ±14u if the claim is true and ±50u if false. The smallest distance between states of opposite verdicts is exactly 36|u| mPa². Any two allowed closed error intervals for opposite verdicts must be disjoint, requiring 2ε < 36|u| ≤ 36. At equality the common midpoint defeats every rule, including at ε = 18 with the best setting.

Choose θ = φ = π/2. The common value is 50. Report true precisely when the reading y satisfies |y − 50| < 32, equivalently 18 < y < 82. This handles both outer-speaker orders for every 0 ≤ ε < 18. At ε = 18 the reading 18 can represent 0 + 18 or 36 − 18.

**Phase-flip control**

With φ = π the new reading is Q(θ + π) for every triple. Even a new full scan cannot settle the claim. A zero-error example is θ = π/2, when all four states read 50 mPa².

**中文。** 设 S = a + c，D = a − c。比较谐波系数得 bS = 35、ac = 6。零相位时 b + S = 12，故 b 和 S 分别是 5 与 7 或 7 与 5。再由 a、c 的和与积得到表中全部四个有序解。中间扬声器既可能占多数，也可能占少数。

额外测量时，四个解相对于公共项的偏差为 ±14u 和 ±50u，其中 u = sin θ sin φ。两类结果的最近距离是 36|u|，误差闭区间不能相交，必须有 2ε < 36|u|。两角都选 90° 就能达到最大间距 36。此时报告值严格位于 18 和 82 之间就判多数。若 ε = 18，报告值 18 无法区分真实值 0 和 36。若只允许反相，u = 0，再精确的仪器也无从判别。

## 2. Two switches · 两次切换

The [30 October 1996 preprint](https://arxiv.org/abs/cond-mat/9610209v1) by C. Jarzynski is *A nonequilibrium equality for free energy differences*. Use its [p. 2, Eq. (2a) and preceding conditions](https://arxiv.org/pdf/cond-mat/9610209v1#page=2), [p. 3, partition function and initial preparation](https://arxiv.org/pdf/cond-mat/9610209v1#page=3) and [p. 4, sudden switching and Eq. (5)](https://arxiv.org/pdf/cond-mat/9610209v1#page=4). The base-two units, finite state space, device, histograms, inference and control are our additions. For this discrete model the sudden-switch formula follows directly by cancellation in the partition sum. This is a self-contained test of applying evidence supplied from a paper. It does not measure literature retrieval or establish a flaw in the source.

**Derivation**

Let the first and second works at a label be $u,v$. With $H_A=0$, choose $H_B=u$ and $H_C=u+v$. The original ensemble stays uniform over labels. Each work has exponential mean $2/3+1/3=1$ in this ensemble. Thus $Z_B=Z_A=9m$. But the second switch starts with the uniform A distribution, while the B equilibrium probabilities per label are $2/(9m)$ or $1/(18m)$. Its measured marginal cannot in general be used as a canonical B average. Equivalently the mean of the product need not equal the product of the means.

Let $k$ count the labels with both works negative. Both negative sets have size $3m$, so the complete table is

| $u$ | $v$ | Count | $2^{-(u+v)}$ |
| --- | --- | --- | --- |
| $-1$ | $-1$ | $k$ | $4$ |
| $-1$ | $+1$ | $3m-k$ | $1$ |
| $+1$ | $-1$ | $3m-k$ | $1$ |
| $+1$ | $+1$ | $3m+k$ | $1/4$ |

Every integer $0\le k\le3m$ works. Assign consecutive blocks of labels in that order using the energies above. Conversely both marginal counts force this table, so no other values occur. The complete drive has

$$
\frac{Z_C}{Z_A}=\frac{4k+2(3m-k)+(3m+k)/4}{9m}=\frac{3m+k}{4m},
\qquad F_C-F_A=-\log_2\!\frac{3m+k}{4m}.
$$

The difference is positive at $k=0$, zero only at $k=m$, and negative at $k=3m$. At $k=m$ the two works are independent even though the actual intermediate ensemble is out of equilibrium.

The reset samples B's canonical weights. Its second negative probability is

$$
P_B(v=-1)=\frac{2k+(3m-k)/2}{9m}=\frac{m+k}{6m}.
$$

Thus the new report is feasible precisely at $k=2m$, giving counts $(2m,m,m,5m)$ and $F_C-F_A=-\log_2(5/4)$. Independently the canonical second average is $2/2+(1/2)/2=5/4$ and $F_B=F_A$. These endpoints apply to both protocols. Thermalization exchanges heat at fixed B and adds no switching work. The first archive alone did not identify this value. The new measurement determines counts, not the particular labels in each block.

**中文。** 采用 $k_B T\ln 2$ 为能量单位。标签初态等概率。记两次功分别为 $u,v$，则三种能量可取 $0,u,u+v$。设两次功都为负的标签有 $k$ 个，两个边缘分布迫使四种配对的标签数依次为 $k,3m-k,3m-k,3m+k$。每个整数 $0\le k\le3m$ 都能用这种分组实现。把每组的权重相加，得到 $Z_C/Z_A=(3m+k)/(4m)$。故自由能差是该比值以 2 为底的对数的相反数，正、零、负都有可能。

连续切换时，第二次切换前的标签仍等概率，通常不符合 B 的平衡权重。原记录没有给出两次功之间的相关性。重新平衡后负功的概率为 $(m+k)/(6m)$，由其等于 ½ 得 $k=2m$，两条路径的端点自由能差都为 $-\log_2(5/4)$。题中的装置和错误推断由我们构造，结论不否定[论文的等式](https://arxiv.org/pdf/cond-mat/9610209v1#page=2)。

## 3. Afterglow · 余辉

Write $M_n=\int q^n\,d\mu(q)$ for a finite nonnegative measure on $(0,1]$. Substituting the five readings into a nonnegative polynomial gives

$$
\int (8q^2-6q+1)^2\,d\mu = 64 M_4 -96 M_3 +52 M_2 -12 M_1 + M_0 = 0.
$$

The integrand must vanish almost everywhere with respect to the brightness measure. Its zeros are $1/4$ and $1/2$. This rules out a continuous component and a constant background. The first two readings fix the weights at 256 each. Thus all future integer readings equal $256(4^{-n}+2^{-n})$, including $M_5=33/4$. Under the stipulated exponential law the same expression also applies at real times in seconds.

The last measurement is essential. A second admissible sample places weights 64, 384 and 64 at $1/8,3/8,5/8$. Its nth reading is $(64+384\cdot 3^n+64\cdot 5^n)/8^n$.

| Sample | 0 | 1 | 2 | 3 | 4 | 5 |
| --- | --- | --- | --- | --- | --- | --- |
| Two rates | 512 | 192 | 80 | 36 | 17 | 33/4 |
| Three rates | 512 | 192 | 80 | 36 | 139/8 | 573/64 |

With noise, the integral need not equal zero. Signed contributions could also cancel. The uniqueness result relies on exact data and a fixed nonnegative exponential mixture.

**中文。** 把亮度看作留存因子上的有限非负测度，五个读数是它的零到四阶矩。上式将一个完全平方的积分算成零，所以亮度只能集中在多项式的两个零点 ¼ 和 ½，排除了连续谱和恒定背景。由前两次观测得到权重各 256。第 5 秒的读数是 33/4。若缺少第 4 秒的观测，上表两种样本都能解释前四个读数，但未来不同。这里用到了观测精确、分量非负和指数模型固定的假设。
