# Does an exact interior wave make a matching layer?

**No.** Exactly one admissible grading makes Eq. (31) an exact interior wave of the elastic bar. Its two joins require incompatible wave amplitudes for zero reflection at every finite positive frequency. Other gradings can be reflectionless.

## Reading the paper

Bschorr and Raida's [published article](https://www.mdpi.com/2624-599X/2/1/12) limits the factorization (1) to straight homogeneous propagation (p. 164). Section 2 claims an exact one-way derivation. Table 2 and §7 present (31) as a solution of (19) (pp. 169–170). The finite matching layer is the designer's inference. The paper supplies no scattering calculation for its joins.

Take $\xi=x$ increasing rightward, displacement $u=\Re(Ue^{i\omega t})$, $v=u_t$, tensile stress $\sigma=Eu_x$, compressive pressure $-\sigma$, and

$$
c=\sqrt{E/\rho}>0,\quad Z=\rho c,\quad b=1/c,\quad
\tau(x)=\int_0^x b(y)\,dy,\quad q=E'/E.
$$

In the [PDF, pp. 165–166](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=2), (6)–(8) give the paper's $p=Es_x=-Zv$ for the rightward wave, whereas (4)–(5) require $p=Zv$. Equation (10) follows algebraically from (5) and the definition of $p$, but (6) satisfies $s_t+cs_x=0$. Using the same signed $c$ in both formulas, even with (9), leaves this discrepancy. Both directions satisfy (11). A single traveling-wave impedance relation selects a branch and generally fails for a superposition.

On [p. 167](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4), (19)–(20) use a product gradient. In one dimension $(Es)'=Es'+E's$ even gives a contribution from rigid translation. For fixed tangent, (20) directly yields (29), $s_t-c(qs+s_x)=0$. The printed tangential equation (25) drops the factor $s$ multiplying $q$ and reverses the derivative sign relative to (29). Applying (27)–(28) cannot repair this. With $s=Ue^{i\omega t}$, compare

$$
\begin{aligned}
(29)&:\quad U'/U=-q+i\omega b,\\
(30)&:\quad U'/U=+q-i\omega b,\\
(31)&:\quad U=C E^{-1}e^{-i\omega\tau},\quad U'/U=-q-i\omega b .
\end{aligned}
$$

Thus (31) solves $s_t+c(qs+s_x)=0$. Reversing the propagation sign in (29) recovers it. That repair alone gives no force balance.

## Independent bar model

I assume small axial strain, local Hookean elasticity, plane sections with uniform axial motion, and negligible transverse inertia and dispersion. With constant area divided out, net axial force on any interval equals its rate of momentum change,

$$
[Eu_x]_a^d=\int_a^d\rho u_{tt}\,dx,\qquad
(EU')'+\omega^2\rho U=0.
$$

Perfect bonding and vanishing concentrated loads and inertia require continuous $U$ and $S=EU'$ across both joins. Coefficient derivatives may jump. The mean rightward power per area is

$$
J=-\tfrac12\Re[S\overline{i\omega U}]
=-\tfrac{\omega}{2}\Im(S\bar U).
$$

It is constant since $(S\bar U)'=-\omega^2\rho |U|^2+E|U'|^2$ is real. A unit rightward lead wave carries $\omega^2 Z/2$.

For nonzero (31), direct substitution gives

$$
\frac{(EU')'+\omega^2\rho U}{EU}
=-q'+i\omega(bq-b').
$$

Reality and $\omega>0$ force $q'=0$ and $(b/E)'=0$ separately. Conversely these suffice at every frequency. The endpoint data therefore fix

$$
k=\ln 2,\qquad E=e^{kx},\quad b=E,\quad \rho=E^3,\quad
Z=E^2,\quad \tau=(E-1)/k .
$$

## Both joins

Allow the full interior solution. The conjugate wave is independent because $\omega b>0$. Write

$$
\begin{aligned}
U_L&=e^{-i\omega x}+r e^{i\omega x},&
U_R&=t e^{-2i\omega(x-1)},\\
F=EU&=A e^{-i\omega\tau}+B e^{i\omega\tau},&
S&=-kF+E F_\tau .
\end{aligned}
$$

If $r=0$, both endpoints see purely outgoing-to-the-right stress $S=-i\omega ZU$. Hence $F_\tau=(k/E-i\omega)F$ there. With $D=2i\omega$ and $\delta=\omega/k$, this demands

$$
\frac BA=\frac{k}{D-k}
=e^{-2i\delta}\frac{k}{2D-k}.
$$

The right condition forces $B=0$ if $A=0$, incompatible with unit incidence. The two required magnitudes are $k/\sqrt{k^2+4\omega^2}$ and $k/\sqrt{k^2+16\omega^2}$. No propagation phase can reconcile them. This rules out cancellation even allowing internal reflection.

## Numerical check and scope

For general $r$, the right condition still fixes $\alpha=B/A$. At the left, $A+B=1+r$ and $D(B-r)=k(1+r)$. Thus at $\omega=200\pi$,

$$
\begin{aligned}
\alpha&=\frac{k e^{-2i\delta}}{2D-k},&
r&=\frac{(D-k)\alpha-k}{D+k+k\alpha},&
t&=\frac{(1+r)(e^{-i\delta}+\alpha e^{i\delta})}{2(1+\alpha)},\\
r&\simeq 0.00006639559726+0.00081919612346i,\\
\mathcal R&=|r|^2\simeq 6.75490664035\times10^{-7},&
\mathcal T&=4|t|^2\simeq0.999999324509336 .
\end{aligned}
$$

Independently, integrate backward from $x=1$ with $H=S/(-i\omega)$ and $(U,H)=(1,Z(1))$ using classical fourth-order Runge–Kutta, double precision and $2^{19}$ then $2^{20}$ equal steps,

$$
(U,H)'=-i\omega(H/E,\rho U),\qquad
r=\left.\frac{U-H}{U+H}\right|_0,\quad t=\left.\frac{2}{U+H}\right|_0 .
$$

Both runs agreed within $10^{-10}$ absolute in complex amplitudes and $10^{-12}$ in reflected fraction and flux balance.

As a control keep $E$ and choose $\rho=1/E$. Speed varies and slopes still jump, yet $Z=1$ gives $U=e^{-i\omega\tau}$ and $S=-i\omega U$ throughout, extending $\tau$ into the leads. Both runs gave $|r|<10^{-12}$. This matched field lacks (31)'s amplitude factor.

For the exact interior profile, (14) on p. 166 gives one-sided maxima of $\lambda|(\ln E)'|$ and $\lambda|(\ln\rho)'|$ of $0.00693$ and $0.02079$ approximately, with $\lambda=2\pi c/\omega$. At high frequency the formula gives $r=O(\omega^{-1})$. Generally the order-$\omega$ transport equation for a smooth forward approximation $a e^{-i\omega\tau}$ is $2Za'+Z'a=0$, giving $a\propto Z^{-1/2}$. Agreement with $1/E$ requires $\rho=E^3$ here. Slow variation alone guarantees neither this amplitude nor exact matching. The numerical test checks one frequency. The proof concerns the ideal axial model and leaves three-dimensional propagation and real-bar performance open.
