# Level 4 proofs · 四级题解

[English](#english) · [中文](#中文)

## English

These are two constructed, dimensionless models. The certificates below contain the solutions. [The local checker](../web/research/research-l4.js) uses integer arithmetic on the uploaded numbers. It verifies identities and inequalities that imply the stated results by the arguments below. A reviewer still needs to check the submitted reasoning, its assumptions and any interpretation of the physics.

### 1. A spring that changes every step

The update is $v'=\frac35v-\kappa x$, $x'=x+v'$. Any real stiffness in $[41/30,11/6]$ is legal at any step. The best uniform factor for a **single quadratic energy** is $\rho=81/100$.

```json
{"rate":[81,100],"metric":[8,-3,3],"word":[41,55],"state":[9,19]}
```

**Finding a candidate.** Let $y=x-v$. After the update $y'=x$, so

$$
x'=(8/5-\kappa)x-(3/5)y,\qquad |8/5-\kappa|\le 7/30.
$$

The magnitudes are bounded componentwise by the matrix with rows $(7/30,3/5)$ and $(1,0)$. Its positive eigenvalue solves $r^2=(7/30)r+3/5$, giving $r=9/10$. Scaling $y$ by $\sqrt{3/5}$ makes the two off-diagonal magnitudes equal. This suggests the energy $5x^2+3y^2$ and the factor $r^2$. We still have to show that real switching can attain this rate.

**Uniform bound.** Put $z=(x,v)^T$, $k=30\kappa$ and

$$
P=\begin{pmatrix}8&-3\\-3&3\end{pmatrix},
\qquad
B_k=\begin{pmatrix}30-k&18\\-k&18\end{pmatrix},
\qquad z'=B_k z/30.
$$

Then $V=z^TPz=5x^2+3(x-v)^2$ is positive definite, with $\det P=15$. At the two endpoints the exact loss matrices factor as

$$
729P-B_{41}^TPB_{41}=7\binom{19}{-9}(19,-9),\qquad
729P-B_{55}^TPB_{55}=7\binom{1}{9}(1,9).
$$

Both are positive semidefinite. Divide by $900$ to get $V(z')\le (81/100)V(z)$ at the endpoints. For $k=41+14s$, $0\le s\le1$, the updated state is $(1-s)u+sw$, where $u,w$ are the two endpoint updates of **the same** $z$. The identity

$$
V((1-s)u+sw)=(1-s)V(u)+sV(w)-s(1-s)V(u-w)
$$

extends the inequality to every stiffness in the stated interval. Applying it one step at a time gives $V(z_j)\le\rho^j V(z_0)$ for every finite prefix of any sequence, including state-dependent choices. The amplitude satisfies $\sqrt{V(z_j)}\le(9/10)^j\sqrt{V(z_0)}$. In Euclidean norm a uniform upper bound includes the constant $\sqrt{\lambda_{\max}(P)/\lambda_{\min}(P)}$.

**Optimality.** The certified two steps give

$$
(9,19)\longmapsto(81/10,-9/10)\longmapsto-(81/100)(9,19).
$$

For every positive definite quadratic form the final energy is $(81/100)^2$ times its initial value. Any proposed one-step factor $q>0$ must therefore satisfy $q^2\ge(81/100)^2$. The trajectory can repeat by linearity. More generally, the checker requires a nonzero state, a return to its line and exact energy gain $\rho^m$ over the submitted word of length $m$. Collinearity makes that gain independent of the choice of metric. A single tight step without a return would not establish this.

For fixed stiffness the update has determinant $3/5$ and trace of magnitude at most $7/30$. Both eigenvalues have modulus $\sqrt{3/5}$. The switching orbit decays more slowly, showing why the individual spectra do not give the sharp switching rate. This result concerns the specified discrete update. It does not establish a continuous spring's dissipation law.

### 2. Design a flux for every periodic mesh

For $u_t+(u^3)_x=0$, use the continuous-time update
$h_i\dot u_i=F(u_{i-1},u_i)-F(u_i,u_{i+1})$ on any periodic mesh of $N\ge3$ cells of fixed widths $h_i>0$. The **unique optimal flux** is $F(a,b)=a^3-a^2b+ab^2$, and the **largest uniform rate** is $\lambda=1/4$.

```json
{"rate":[1,4],"flux":[1,-1,1,0,1],"potential":[1,4],"gram":[1,0,0,2],"face":[0,1]}
```

**Conservation and reduction to faces.** Every flux enters and leaves once, so $\sum_i h_i u_i$ is constant. Differentiate $E=\sum_i h_i u_i^2/2$ and shift cyclic indices to get

$$
\dot E=\sum_i (u_{i+1}-u_i)F(u_i,u_{i+1}).
$$

The cell widths cancel. Take $\Psi(a)=\int_0^a t^3\,dt=a^4/4$. A sufficient local condition on ordered pairs is

$$
(b-a)F(a,b)+\lambda(b-a)^4\le \Psi(b)-\Psi(a). \tag{1}
$$

The right side telescopes on a periodic mesh. In any certificate with the given polynomial identity, differentiating it in $b$ at $b=a$ forces $\Psi'(a)=F(a,a)=a^3$, fixing the quartic potential.

**Why the local condition is necessary.** Fix any $a\ne b$. Take one jump from $a$ to $b$, then return to $a$ in $M$ equal increments $\delta=(a-b)/M$ around a periodic ring. This requires $M+1$ cells and we can take $M\ge2$. On the return path let $s_j=b+j\delta$. Its contribution to $\dot E$ satisfies

$$
\sum_{j=0}^{M-1}\delta F(s_j,s_{j+1})\ \longrightarrow\
\int_b^a t^3\,dt=\Psi(a)-\Psi(b).
$$

Indeed, on this compact interval the polynomial's derivative in its second argument is bounded. Replacing $F(s_j,s_{j+1})$ by $F(s_j,s_j)=s_j^3$ changes the sum by at most a constant times $M\delta^2$, which tends to zero. The return path's fourth powers sum to $(a-b)^4/M^3$. Apply the global inequality to each finite ring and take the limit to obtain (1). When $a=b$ both sides vanish.

**Optimization and uniqueness.** The three calibration identities leave exactly the family $F(a,b)=a^3+c\,ab(a-b)$, $c\in\mathbb R$. In (1), $a=0,b=1$ forces $\lambda\le1/4$ for every member. With the rate fixed at that upper bound, the slack is

$$
\Psi(b)-\Psi(a)-(b-a)F(a,b)-\tfrac14(b-a)^4
=(b-a)^2\left(\tfrac12 a^2+(1+c)ab\right).
$$

If $1+c\ne0$, set $a=1$ and choose $b$ large enough with the opposite sign to $1+c$. The slack is negative. Hence $c=-1$ is necessary. It suffices because the remaining quadratic is $a^2/2$. The certificate's matrix is $\operatorname{diag}(1/2,0)$. At $(0,1)$ all calibrated fluxes agree and the slack vanishes. The return-path limit proves sharpness even though a nonconstant finite ring cannot have zero slack at every face.

The checker multiplies out the identity and compares **all five** degree-four coefficients after clearing positive denominators. It checks the two diagonal entries and determinant of the quadratic remainder. It also requires a nonzero jump with $ab(a-b)=0$ and zero remainder. This last condition supplies a common upper bound against every competitor. A face where only one flux is tight does not suffice.

**Time stepping.** Continuous-time entropy dissipation gives no universal forward Euler time step for unbounded states. With three unit cells and states $(s,0,0)$, the derivative is $(-s^3,s^3,0)$. A step of length $\tau>0$ changes the energy by $-\tau s^4+\tau^2s^6$, which is positive for $\tau s^2>1$. No convergence, shock selection or measurement claim follows from the certificate alone.

## 中文

这两道题使用自行设计的无量纲模型。下文包含完整答案。[本地核验器](../web/research/research-l4.js) 用整数算术验证证书中的恒等式和不等式。它们为何足以覆盖无限输入域，由下文证明。提交者的文字推导、建模假设与物理解释仍需人工评阅。

### 1. 每一步都能改变刚度的弹簧

逐步更新 $v'=\frac35v-\kappa x$、$x'=x+v'$，每一步的刚度均可取实区间 $[41/30,11/6]$ 中任意值。使用一个固定正定二次能量时，**最优收缩因子为 $\rho=81/100$**。

```json
{"rate":[81,100],"metric":[8,-3,3],"word":[41,55],"state":[9,19]}
```

**构造候选量。** 令 $y=x-v$，则 $y'=x$ 且
$x'=(8/5-\kappa)x-(3/5)y$，其中 $|8/5-\kappa|\le7/30$。对两分量分别取绝对值，得到两行为 $(7/30,3/5)$ 和 $(1,0)$ 的上界矩阵。其正特征值满足 $r^2=(7/30)r+3/5$，即 $r=9/10$。把第二坐标缩放为 $\sqrt{3/5}\,y$ 后，两个非对角项的绝对值相等，由此考虑能量 $5x^2+3y^2$ 及因子 $r^2$。

**覆盖整个实区间。** 记 $z=(x,v)^T$、$k=30\kappa$，于是

$$
P=\begin{pmatrix}8&-3\\-3&3\end{pmatrix},
\quad B_k=\begin{pmatrix}30-k&18\\-k&18\end{pmatrix},
\quad z'=B_k z/30.
$$

能量 $V=z^TPz=5x^2+3(x-v)^2$ 正定，$\det P=15$。直接展开得

$$
729P-B_{41}^TPB_{41}=7\binom{19}{-9}(19,-9),\quad
729P-B_{55}^TPB_{55}=7\binom{1}{9}(1,9).
$$

两式右侧均半正定。除以 $900$ 即得两个端点上的 $V(z')\le(81/100)V(z)$。若 $k=41+14s$、$0\le s\le1$，同一个起始状态在两端的更新结果分别为 $u,w$，则内部更新为 $(1-s)u+sw$。由

$$
V((1-s)u+sw)=(1-s)V(u)+sV(w)-s(1-s)V(u-w)
$$

可知区间内每点都满足相同上界。逐步迭代即得 $V(z_j)\le\rho^j V(z_0)$，即使每步依赖当前状态选择刚度也成立。振幅范数 $\sqrt V$ 的逐步上界因子为 $9/10$。若改用欧氏范数，整体估计还要乘以 $\sqrt{\lambda_{\max}(P)/\lambda_{\min}(P)}$。

**最优性。** 证书中的序列给出
$(9,19)\mapsto(81/10,-9/10)\mapsto-(81/100)(9,19)$。
对任何正定二次型，两步后的能量都等于初始能量的 $(81/100)^2$ 倍。故任何统一的正因子 $q$ 都须满足 $q^2\ge(81/100)^2$。线性更新允许无限重复这段序列。核验器一般性地要求非零初态、末态与初态共线、经过 $m$ 步后能量恰为初值的 $\rho^m$ 倍。共线性使该比值与二次型选择无关。单步达到等号而不能沿同一直线重复，并不足以证明最优性。

刚度固定时更新矩阵的行列式为 $3/5$，迹的绝对值不超过 $7/30$，两个特征值的模均为 $\sqrt{3/5}$。切换轨道的衰减更慢，说明固定刚度的谱不能决定最优切换界。此处只对题设离散模型得出结论，未推导真实连续弹簧的能量耗散定律。

### 2. 为任意周期网格设计通量

对于 $u_t+(u^3)_x=0$，在任意 $N\ge3$ 个单元组成的周期网格上，取固定宽度 $h_i>0$，按连续时间模型
$h_i\dot u_i=F(u_{i-1},u_i)-F(u_i,u_{i+1})$ 更新。**唯一最优通量为 $F(a,b)=a^3-a^2b+ab^2$，最大统一耗散率为 $\lambda=1/4$。**

```json
{"rate":[1,4],"flux":[1,-1,1,0,1],"potential":[1,4],"gram":[1,0,0,2],"face":[0,1]}
```

**守恒与局部条件。** 每个通量在相邻两个单元中各出现一次，符号相反，所以 $\sum_i h_i u_i$ 守恒。令 $E=\sum_i h_i u_i^2/2$，求导并循环移动下标，得到
$\dot E=\sum_i(u_{i+1}-u_i)F(u_i,u_{i+1})$，网格宽度已经消去。取 $\Psi(a)=\int_0^a t^3\,dt=a^4/4$。若对所有有序实数对均有

$$
(b-a)F(a,b)+\lambda(b-a)^4\le\Psi(b)-\Psi(a), \tag{1}
$$

沿周期求和，右边抵消，即得要求的耗散界。对证书恒等式两边关于 $b$ 求导再取 $b=a$，也可由 $\Psi'(a)=F(a,a)=a^3$ 唯一确定四次势函数的系数。

**为何局部不等式也是必要条件。** 固定任意 $a\ne b$，先从 $a$ 跳到 $b$，再沿 $M$ 个等步长 $\delta=(a-b)/M$ 返回 $a$，构成 $M+1$ 个单元的周期网格，取 $M\ge2$。令 $s_j=b+j\delta$，回程对 $\dot E$ 的贡献满足

$$
\sum_{j=0}^{M-1}\delta F(s_j,s_{j+1})\longrightarrow
\int_b^a t^3\,dt=\Psi(a)-\Psi(b).
$$

因为多项式对第二个变量的导数在这段紧区间上有界，将通量替换为 $F(s_j,s_j)=s_j^3$ 所致的总误差不超过某个常数乘以 $M\delta^2$，趋于零。回程的跳跃四次方之和为 $(a-b)^4/M^3$，也趋于零。对每个有限网格应用全局不等式再取极限，就得到式 (1)。当 $a=b$ 时两边均为零。

**优化与唯一性。** 三个标定条件把所有候选限制为 $F(a,b)=a^3+c\,ab(a-b)$，$c\in\mathbb R$。在式 (1) 中令 $a=0,b=1$，所有候选均须满足 $\lambda\le1/4$。在这个上界处，右侧减左侧为

$$
\Psi(b)-\Psi(a)-(b-a)F(a,b)-\tfrac14(b-a)^4
=(b-a)^2\left(\tfrac12a^2+(1+c)ab\right).
$$

若 $1+c\ne0$，令 $a=1$，取与 $1+c$ 异号且绝对值足够大的 $b$ 就可使差值为负。因此必须有 $c=-1$。此时二次余项为 $a^2/2$，恒非负，对应矩阵 $\operatorname{diag}(1/2,0)$。所有候选通量在 $(0,1)$ 都取相同值，最优通量在此使不等式取等。虽然非常值的有限周期环不能在每个界面都取等，回程极限仍能证明全局最优性。

核验器消去正分母后逐一比较全部五个四次项系数，检查余项矩阵的两个对角元及行列式。它还要求某个非零跳跃满足 $ab(a-b)=0$ 且余项为零，确保该界面对全部竞争者都能给出上界。只对某个特定通量取等的界面不够。

**时间离散的限制。** 在状态无界时，连续时间耗散界无法保证显式欧拉法存在统一的正时间步长。取三个单位宽度单元，状态为 $(s,0,0)$，导数为 $(-s^3,s^3,0)$。一步 $\tau>0$ 后能量变化为 $-\tau s^4+\tau^2s^6$，当 $\tau s^2>1$ 时为正。证书本身没有证明收敛性、激波选择或实验有效性。
