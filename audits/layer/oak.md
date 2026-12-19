# Can the traveling field match two uniform leads?

**No layer that realizes Eq. (31) exactly in its interior meets the proposed zero-reflection condition.** Other continuous grades can be reflectionless. The distinction comes from the stress at the joins.

## Reading the published equations

[Bschorr and Raida, *Acoustics* 2 (2020), pp. 164–170](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf) present (31) as a solution of (19), including in Table 2 and §7 (pp. 169–170). They assume small relative changes per wavelength in (14), p. 166. They do not solve the designer’s two-join scattering problem.

Take the fixed tangent along increasing \(x=\xi\), write \(s=U(x)e^{i\omega t}\) with real part understood, and put

\[
c=\sqrt{E/\rho}>0,\quad Z=E/c,\quad \tau(x)=\int_0^x c^{-1}\,dx,\quad
g=E'/E,\quad h=U'/U .
\]

Primes denote spatial derivatives. On pp. 165–166, (6)–(8) give \(p=Es'=-Zv\) for positive \(c\), contradicting (4)–(5) for that same sign. Equation (10) selects the opposite direction to (6) for the same signed speed, even allowing (9).

On [p. 167, (19)–(31)](https://www.mdpi.com/2624-599X/2/1/12#sec4-acoustics-02-00012), (19)–(20) differentiate the product \(Es\). In (24) the printed inner dot in \(s\mathbf t\cdot\nabla\ln E\) produces a scalar among tensor terms. In one dimension the product rule in (20) unambiguously gives \(\dot s-c(gs+s')=0\). The normal equation (26) is vacuous for a constant tangent, using its derivative form before introducing a curvature normal. With (27)–(28), printed (25) instead reads

\[
\dot s-cg+cs'=0 .
\]

It loses \(s\) and reverses the derivative sign. In dimensional variables \(cg\) has units \(\mathrm{s}^{-1}\), while the other terms are velocities. Equation (29) recovers the product rule. Its harmonic reduction, printed (30), and printed (31) give three different results, respectively,

\[
\begin{array}{c|c|c}
 &h& U/U(0)\\ \hline
(29)&-g+i\omega/c &(E(0)/E)e^{+i\omega\tau}\\
(30)&+g-i\omega/c &(E/E(0))e^{-i\omega\tau}\\
(31)&-g-i\omega/c &(E(0)/E)e^{-i\omega\tau}.
\end{array}
\]

Each logarithmic derivative has inverse-length units. A sign change to \(\dot s+c(gs+s')=0\) would yield (31). Reversing propagation cannot fix the amplitude discrepancy in (30).

## Independent mechanical test

I add small-strain uniaxial Hooke elasticity with plane sections, negligible lateral inertia and no dispersion. Tensile stress is \(\sigma=E s'\), so rigid translation creates no strain. Compressive pressure would be \(-\sigma\). Newton’s law on a slice of constant area, cancelling area and taking the slice-length limit, gives

\[
\rho\ddot s=(E s')',\qquad L U=(EU')'+\omega^2\rho U=0 .
\]

Bonding and force balance without concentrated loads or masses require continuous \(U\) and \(S=EU'\). The mean power per area follows from stress work. For \(U=A e^{-i\omega\tau}\), \(A=1/E\) after normalizing (31), it is

\[
J=-\tfrac12\Re[S(i\omega U)^*]=\tfrac12\omega^2ZA^2 .
\]

Thus constant power requires \(Z=E^2\), using the left normalization. Independently, direct differentiation gives

\[
e^{i\omega\tau}LU=(EA')'-i\omega(2ZA'+Z'A)
=-g'-i\omega A(Z'-2gZ).
\]

For any positive frequency both real and imaginary parts must vanish. Power misses \(g'=0\). For example \(E=1+x,\ \rho=E^3\) preserves power but leaves real residual \(1/(1+x)^2\). Integrating and imposing both endpoints gives the unique profile

\[
a=\ln 2,\quad E=e^{ax},\quad \rho=e^{3ax},\quad c=e^{-ax},\quad
\tau=(E-1)/a .
\]

Substitution proves sufficiency at every frequency.

## Scattering including both joins

In the left lead take \(U=e^{-i\omega x}+r e^{i\omega x}\), and in the right \(U=T e^{-2i\omega(x-1)}\). In the layer the exact wave and its conjugate span the solution space since their phase derivatives are nonzero and opposite. Write

\[
F=EU=P+Q,\quad P=B e^{-i\omega\tau},\quad Q=D e^{i\omega\tau},
\qquad S=i\omega E(Q-P)-aF .
\]

The last term comes from differentiating the amplitude. It persists up to each endpoint on the layer side only. Matching gives

\[
\begin{aligned}
B+D&=1+r,&i\omega(D-B)-a(B+D)&=i\omega(r-1),\\
F(1)&=2T,&2i\omega(Q(1)-P(1))-aF(1)&=-4i\omega T .
\end{aligned}
\]

Define \(d=a/(2i\omega)\), \(\theta=\omega/a\). The left equations give \(B=1-d(1+r),\ D=r+d(1+r)\). The right equations then give

\[
D=bB,\quad b=\frac{d e^{-2i\theta}}{2-d},\qquad
r=\frac{b(1-d)-d}{1+d+bd},\quad
T=\tfrac12(Be^{-i\theta}+De^{i\theta}).
\]

Since \(d\) is nonzero and purely imaginary, \(|1+d|>|bd|\). Zero reflection would require \(|b|=|d|/|1-d|\), strictly greater than its actual value \(|d|/|2-d|\). No choice of phase can close that gap.

## Numerical check and scope

Evaluating the preceding formulas in double precision at \(\omega=200\pi\) gives

\[
\begin{aligned}
r&=0.000066395597259+0.000819196123465i,\\
T&=-0.060983745028425-0.496266877768043i,\\
\mathcal R=|r|^2&=6.75490664035\times10^{-7},\qquad
\mathcal T=4|T|^2=0.999999324509336 .
\end{aligned}
\]

The factor four is the lead impedance ratio. Using unrounded values, each join residual and \(|\mathcal R+\mathcal T-1|\) is below \(10^{-11}\) in absolute value. Omitting both \(-aF\) terms would falsely predict zero reflection while still conserving power.

As a control keep the same modulus and set \(\rho=1/E\). Now \(Z=1\) throughout. The unit wave \(e^{-i\omega\tau}\) satisfies \(S=-i\omega U\) everywhere and hence force balance and both joins, giving \(r=0,\ T=e^{-i\omega/(2a)}\). Modulus slope jumps alone cannot explain reflection.

For the unique profile, \(\lambda=2\pi c/\omega\) makes the maximum one-sided relative changes from (14) \(0.00693\) and \(0.02079\) at this frequency. The exact formula gives \(r=O(\omega^{-1})\). For general fixed smooth grades, cancelling the order-\(\omega\) term gives the leading short-wave amplitude \(A\propto Z^{-1/2}\). Small gradients per wavelength alone guarantee neither exact force balance nor exact boundary matching. This one-dimensional calculation does not test curved propagation or higher bar modes.
