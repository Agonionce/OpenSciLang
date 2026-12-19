# Does the proposed displacement solve the curved-wave equation?

**Verdict.** A stationary beam can bend exactly as prescribed by the paper’s Snell law while violating its displacement equation. Reversing one sign repairs the phase transport but leaves a transverse residual. This matters for a solver that uses the proposed scalar solution to update vector displacement along a seismic ray.

Bschorr and Raida describe the construction as exact [on p. 165](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=2) and identify Eq. (31) as a solution of Eq. (19) in [Table 2, p. 169, and the conclusion, p. 170](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6). The decisive test uses only their equations.

## What must vanish

The paper starts with plane-wave impedance $p=\rho c v$ and extends it to a tensor equation with $\nabla(E\mathbf s)$. I grant that extension. Write $\mathbf T$ for the unit tangent, $D=\mathbf T\cdot\nabla$ and $\mathbf s=s\mathbf T$. The authors specify fixed-position time derivatives. With $E=\rho c^2$, their contraction (20) of (19), divided by $E$, requires the following residual to vanish [on p. 167, Eqs. (19)–(29)](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4).

$$
\begin{aligned}
\mathbf r_\eta
&=\partial_t(s\mathbf T)+\eta\,\frac cE D(Es\mathbf T)\\
&=\mathbf T\left[\partial_t s+\eta c(Ds+sD\ln E)\right]
+s\left[\partial_t\mathbf T+\eta cD\mathbf T\right].
\end{aligned}
$$

Here $\eta=-1$ is printed and $\eta=+1$ tests the opposite transport sign. The two terms are orthogonal because $\mathbf T$ has unit length. Passing this contraction is necessary for (19).

For the stationary medium and harmonic field of (31),

$$
s=a\frac{E_0}{E}e^{i\omega(t-\tau)},\qquad D\tau=1/c,
\qquad \frac{D(Es)}{Es}=-\frac{i\omega}{c}.
$$

Thus the tangential residual is $i\omega s(1-\eta)$. Equation (29) as printed gives $2i\omega s$. Changing the sign of $c$ in both formulas leaves that result unchanged. Grant the more favorable $\eta=+1$ throughout the remaining tests.

## A stationary refracted beam

I infer that a steady family of rays in a static medium is admissible because the text above (29) explicitly allows $\mathbf T=\mathbf T(\mathbf x)$. Choose a lossless isotropic medium invariant in $x,z$ with

$$
\begin{gathered}
0\le y\le L=10^4\,\mathrm m,\quad \beta=(\ln 2)/L,\\
E=(10^9\,\mathrm{Pa})e^{\beta y},\qquad
\rho=(10^3\,\mathrm{kg\,m^{-3}})e^{-\beta y},\\
c=c_0e^{\beta y},\quad c_0=10^3\,\mathrm{m/s},\quad
f=10^3\,\mathrm{Hz},\quad \omega=2\pi f,\quad a=1\,\mu\mathrm m.
\end{gathered}
$$

Both fractional changes in [Eq. (14), p. 166](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=3) equal $\beta c/f\le1.3863\times10^{-4}$. Choose the acute angle from the $+y$ normal by [Snell’s law (34), p. 168](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=5).

$$
q=\frac{1}{4c_0},\quad \sin\alpha=qc,\quad
\mathbf T=(\sin\alpha,\cos\alpha,0),\quad
\tau=qx+\int_0^y\frac{\cos\alpha(u)}{c(u)}\,du .
$$

This supplies the incident phase at $y=0$ and gives $\nabla\tau=\mathbf T/c$. There is no turning point. Differentiating yields $\partial_y\alpha=\beta\tan\alpha$, hence

$$
D\mathbf T=\beta\sin\alpha\,(\cos\alpha,-\sin\alpha,0).
$$

Its magnitude agrees exactly with $1/R$ in [Eq. (40), p. 169](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6). Yet $\partial_t\mathbf T=0$. At $y=L$, $\sin\alpha=1/2$ and the transverse residual amplitude is

$$
\|\mathbf r_+\|=|s|c\beta\sin\alpha
=\frac{ac_0\ln 2}{2L}
\approx3.466\times10^{-8}\,\mathrm{m/s}.
$$

The strongest competing reading takes the dot in (26) along the moving ray. Indeed $d\mathbf T/dt=cD\mathbf T$ there, explaining (32). At a fixed receiver the direction is constant. Substituting the moving derivative into (22) would also change the particle velocity since $(\partial_t+cD)(t-\tau)=0$.

## Control and physical interpretation

Change only incidence to $q=0$. Then $\mathbf T$ is constant and $Es$ varies spatially only along $y$. Even the full tensor equation with the repaired sign now holds.

Does that establish the predicted halving of displacement? As a separate physical comparison, I add a constant-area, source-free bar with tensile stress $E u_y$. Balancing the end forces on a slice gives

$$
\rho u_{tt}=(E u_y)_y
\quad\Longrightarrow\quad
Z u_{tt}=(Z u_\tau)_\tau,\qquad Z=E/c=\rho c.
$$

Here $Z$ is constant. With the same incident displacement and no incoming wave from the right, $u=a e^{i\omega(t-\tau)}$ solves this model exactly. It predicts $1\,\mu\mathrm m$ at $L$ against $0.5\,\mu\mathrm m$ from (31). This comparison depends on the added stress law.

All inputs are stipulated. The exact test has zero tolerance, with displayed decimals rounded within half a final digit. The transverse defect is only $1.103\times10^{-5}$ of $\omega|s|$ at $L$, so a high-frequency approximation remains plausible. No measurement uncertainty or practical accuracy bound follows. Overturning the internal verdict requires cancellation of the transverse term at fixed position for this same curved field. A formulation confined to scalar transport along rays would support a narrower claim.
