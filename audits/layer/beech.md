# Can the matching layer eliminate reflection?

[Bschorr and Raida, *Acoustics* 2 (2020), 164–170](https://www.mdpi.com/2624-599X/2/1/12) describe their one-way derivation as exact (§2, p. 165). They present (31) as a solution of (19) in [Table 2, p. 169 and §7, p. 170](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6). The two-lead matching claim belongs to the hypothetical designer. **Only one admissible profile makes (31) exact inside the bar, and it reflects at every finite positive frequency.**

## Reading the printed equations

Take $x=\xi$ increasing rightward, physical displacement $\Re s$ with $s=Ue^{i\omega t}$, velocity $v=\dot s$ in complex notation, and primes in $x$. Define

$$
 c=\sqrt{E/\rho}>0,\quad h=1/c,\quad Z=Eh,\quad
 \tau(x)=\int_0^x h(y)\,dy,\qquad g=E'/E.
$$

On [pp. 165–166](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=2), (6)–(8) give $p=Es'=-Zv$ for the positive-speed wave, whereas (4)–(5) take $p=Zv$. With the same signed $c$ throughout (9)–(10), (6) satisfies $\dot s+cs'=0$ and (10) has a minus sign.

On [p. 167](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4), (19) introduces a product gradient. Contracting to (20) gives a necessary projection. In one dimension the product rule in (20)–(24) unambiguously gives

$$
 \dot s-c(gs+s')=0.
$$

In three dimensions the inner $s\mathbf t\cdot\nabla\ln E$ in (24) literally yields a scalar where the sum requires a tensor. Keeping the product gradient from (20) resolves the intended tangential term. For the straight bar the tangent is constant, so both terms on the left of (26) vanish without needing a normal. Using (27)–(28), the printed tangential (25) reads

$$
 \dot s-cg+cs'=0.
$$

It loses the factor $s$ and reverses the derivative sign. Before nondimensionalization $cg$ has units $\mathrm{s}^{-1}$, while both other terms are velocities. Equation (29) recovers the product rule directly. Comparing the harmonic logarithmic derivatives (all inverse lengths) separates the phase and amplitude discrepancies.

$$
\begin{array}{c|c|c}
 & U'/U & U/U(0)\\ \hline
(29)&-g+i\omega h & (E(0)/E)e^{+i\omega\tau}\\
(30)&+g-i\omega h & (E/E(0))e^{-i\omega\tau}\\
(31)&-g-i\omega h & (E(0)/E)e^{-i\omega\tau}
\end{array}
$$

Division of the harmonic (29) by $cs$ gives a minus before $s'/s$, where (30) prints plus. Equation (31) instead solves $\dot s+c(gs+s')=0$. The amplitude ratios are dimensionless and $\tau$ has units of time. A direction convention can exchange phase branches but cannot reconcile the opposite amplitude ratios. The test below takes (31) as printed.

## Independent bar model

I add small-strain uniaxial Hooke elasticity with time-independent coefficients, neglecting lateral inertia and higher modes. Tensile stress is $Es'$, so compressive pressure is $-Es'$. A product derivative $(Es)'$ would stress even a rigid translation where $E'\ne0$. Newton's law on a slice, dividing by constant area and taking zero body force, gives

$$
 \rho\ddot s=(Es')',\qquad F=EU',\qquad F'+\omega^2\rho U=0 .
$$

Bonding and force balance without concentrated loads or inertia require continuous $U,F$. Stress work gives mean rightward power per area $J$. For $U=CE^{-1}e^{-i\omega\tau}$ from (31), $C\ne0$,

$$
 F=-Ce^{-i\omega\tau}(g+i\omega h),\qquad
 J=-\tfrac12\Re[F(i\omega U)^*]
 =\tfrac12\omega^2|C|^2h/E .
$$

Real coefficients make $J'=0$ for solutions by the bar equation. Thus constant power requires precisely $h=E$, or $\rho=E^3$, using $E(0)=\rho(0)=1$. Independently, local force balance tests

$$
 \frac{F'+\omega^2\rho U}{Ce^{-i\omega\tau}}
 =-g'+i\omega(gh-h').
$$

Since $\omega>0$ and the profiles are real, the imaginary part enforces the power condition. The real part also requires $g'=0$. These conditions suffice, and integrating with $E(1)=2$ uniquely fixes

$$
 a=\ln 2,\qquad E=e^{ax},\quad \rho=e^{3ax},\quad
 \tau=(E-1)/a,\quad L=\tau(1)=1/a.
$$

## Scattering at the joins

The complex conjugate of the spatial field supplies an independent second solution since $\omega h>0$. With transmission referenced to $x=1$,

$$
 U=\begin{cases}
 e^{-i\omega x}+r e^{i\omega x}, & x<0,\\
 Y(\tau)/E,\quad Y=Ae^{-i\omega\tau}+Be^{i\omega\tau},&0\le x\le1,\\
 T e^{-2i\omega(x-1)},&x>1.
 \end{cases}
$$

Inside, $F=E Y_\tau-aY$. In each uniform lead the outgoing or incoming rightward wave has $F=-i\omega ZU$, with $Z_L=1$ and $Z_R=4$. Matching both variables gives

$$
\begin{aligned}
 Y(0)&=1+r,& Y_\tau(0)-aY(0)&=-i\omega(1-r),\\
 Y(L)&=2T,&2Y_\tau(L)-aY(L)&=-4i\omega T,\\
 b&=\frac{a e^{-2i\omega L}}{4i\omega-a},&
 A&=\frac{2i\omega}{2i\omega+a(1+b)},\\
 B&=bA,& r&=A(1+b)-1,\qquad T=Y(L)/2.
\end{aligned}
$$

Since $|b|<1$, the denominator of $A$ has positive real part. Zero reflection would require $b=a/(2i\omega-a)$, impossible because

$$
 |b|=\frac{a}{\sqrt{a^2+16\omega^2}}
 <\frac{a}{\sqrt{a^2+4\omega^2}} .
$$

For zero reflection the two joins would require different magnitudes of $B/A$. Varying the propagation phase cannot bridge this gap. Dropping both $-aY$ terms falsely predicts zero reflection while still conserving mean power.

## Numerical checks and scope

Dividing wave powers by incident power gives the fractions $\mathcal R,\mathcal T$. At $\omega=200\pi$, direct substitution gives

$$
\begin{aligned}
 r&=0.000066395597259+0.000819196123465i,\\
 T&=-0.0609837450284-0.496266877768i,\\
 \mathcal R&=|r|^2=6.75490664035\times10^{-7},\\
 \mathcal T&=4|T|^2=0.999999324509336 .
\end{aligned}
$$

I independently integrated backward with SciPy `solve_ivp` (DOP853, complex initial data, relative tolerance $10^{-13}$, absolute $10^{-15}$) using

$$
 D=F/(-i\omega),\quad (U,D)'=-i\omega(D/E,\rho U),\quad
 (U,D)(1)=(1,Z(1)),\quad
 r=\frac{U(0)-D(0)}{U(0)+D(0)},\quad T=\frac{2}{U(0)+D(0)} .
$$

Both amplitudes agree within $10^{-10}$ absolute and the power sum differs from unity by less than $10^{-12}$. As a control retaining the original pair of leads, take $E=2^{3x^2-2x^3},\ \rho=E^3$. Both endpoint slopes vanish and the trial flux remains constant. Yet $g'$ is nonzero in general and integration gives $\mathcal R\approx9.32\times10^{-12}$. I also checked for spurious reflection with $E=2^x$ and $\rho=1/E$. Here $Z=1$ everywhere, so $U=e^{-i\omega\tau}$ has $F=-i\omega U$ and solves the bar equation through both joins. Numerical $|r|$ was below $10^{-13}$.

For the unique profile, the slow-variation test in [p. 166, (13)–(14)](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=3) uses the local wavelength $\lambda=2\pi c/\omega$. At the test frequency, $\lambda |E'|/E$ and $\lambda |\rho'|/\rho$ have one-sided maxima $0.00693$ and $0.0208$, respectively. Slow grading can yield small reflection, here $r=O(\omega^{-1})$, despite derivative jumps. For smooth fixed profiles, substituting $U=H e^{-i\omega\tau}$ leaves

$$
 e^{i\omega\tau}(F'+\omega^2\rho U)=(EH')'-i\omega(2ZH'+Z'H).
$$

Canceling the order-$\omega$ term gives the leading high-frequency amplitude $H\propto Z^{-1/2}$. This agrees with (31) only when $\rho=E^3$ under the normalization. Slow variation alone guarantees neither exact transport nor exact matching. The impossibility proof covers only bars where (31) solves the interior equation exactly. It does not exclude other matching designs or settle general three-dimensional propagation.
