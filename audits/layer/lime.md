# Can the traveling field match both leads?

**No.** Exactly one grading makes Eq. (31) a solution inside the specified bar. At its two ends the conditions for cancellation require unequal magnitudes, whatever phase the layer supplies. This rules out the proposed use of that field. The matching claim belongs to the design note.

## Reading the paper

I use physical displacement \(s=\Re(Ue^{i\omega t})\), \(x=\xi\) increasing rightward, and positive speed \(c=\sqrt{E/\rho}\). Write \(q=1/c,\ Z=Eq=\sqrt{E\rho},\ a=(\ln E)',\ \tau(x)=\int_0^x q\,dx\). Primes denote spatial derivatives.

Bschorr and Raida, [*Acoustics* **2**, 164–170 (2020), pp. 165–166](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=2), present an exact one-way equation. For the same signed \(c\), Eqs. (6)–(9) give \(s_t=-cs_x\) and \(p=Es_x=-\rho c v\), whereas (4)–(5) and (10) require \(p=\rho c v,\ s_t=cs_x\). Both directions solve (11). Reversing the branch label in (10) recovers the wave in (6). Alternatively, compressive pressure is \(-Es_x\) and equals \(Zv\) for a homogeneous rightward wave. That impedance relation already selects a branch.

Section 4 assumes slow variation in (14). On [p. 167](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4), (19)–(20) introduce the gradient of a product. For fixed straight tangent, \((Es)'=Es'+E's\). Expanding (20) directly gives (29). In (25) as printed, the log-gradient term lacks \(s\) and the displacement derivative has the opposite sign. With \(g=U'/U\), (27)–(31) can be checked separately:

\[
\begin{array}{ll}
(29):\ s_t-c(as+s')=0 & i\omega q-a-g=0,\\
(30)\ \text{printed} & i\omega q-a+g=0,\\
(31):\ U=C E^{-1}e^{-i\omega\tau} & g=-a-i\omega q .
\end{array}
\]

Thus (31) leaves residuals \(2i\omega q\) and \(-2a\) in the first two normalized equations. It solves \(s_t+c(as+s')=0\). [Table 2 and §7, pp. 169–170](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6) associate (31) with (19) but give no bonded scattering solution. I test (31) as written.

## Independent bar model and exact interior

I assume small axial strain, uniform motion across each section, local Hooke elasticity and negligible lateral inertia or dispersion. Tensile stress \(T=EU'\) vanishes under rigid translation, unlike \((EU)'\) in a gradient. Balancing the difference of end forces against slice inertia and cancelling constant area gives

\[
\rho s_{tt}=(Es_x)_x,\qquad (EU')'+\omega^2\rho U=0.
\]

Bonding and force balance require continuous \(U,T\). For (31), \(C\ne0\),

\[
T=C(-a-i\omega q)e^{-i\omega\tau},\qquad
\frac{T'+\omega^2\rho U}{Ce^{-i\omega\tau}}
=-a'+i\omega(aq-q').
\]

Real coefficients and positive frequency force \(a'=0,\ q'/q=a\). Integrating with the endpoint data gives the necessary and sufficient profile

\[
a=\ln 2,\quad E=2^x,\quad q=E,\quad \rho=E^3,\quad
\tau=(E-1)/a,\quad L=\tau(1)=1/a .
\]

It works internally at every frequency.

## Both waves and both joins

Extend \(\tau\) continuously through the leads with slopes 1 and 2. Write \(F=EU\). Inside, \(T=E F_\tau-aF\), while in each lead \(T=E F_\tau\). The interior wave and its conjugate are independent (their phase derivatives differ everywhere), so the complete scattering ansatz is

\[
F=\begin{cases}
e^{-i\omega\tau}+r e^{i\omega\tau}, & x<0,\\
A e^{-i\omega\tau}+B e^{i\omega\tau}, & 0<x<1,\\
2t e^{-i\omega(\tau-L)}, & x>1 .
\end{cases}
\]

Continuity of \(F,T\) gives jumps (right minus left) in \(F_\tau\) of \(aF(0)\) and \(-bF(1)\), \(b=a/2\). With \(z=2i\omega\), this gives

\[
A+B=1+r,\quad z(B-r)=a(1+r),\quad
(z-b)B=b e^{-zL}A.
\]

If \(r=0\), the left demands \(B/A=a/(z-a)\), whereas the right demands \(h=b e^{-zL}/(z-b)\). Their magnitudes cannot agree because \(u/\sqrt{4\omega^2+u^2}\) increases strictly for \(u>0\) and \(a>b\). This includes all multiple reflections. Indeed,

\[
r=\frac{(z-a)h-a}{z+a+ah},\qquad |z+a|>a>|ah|.
\]

## Numerical check and limits

Mean rightward power per area is \(-\Re[T(i\omega U)^*]/2\), conserved by the bar equation. Thus reflected power fraction is \(|r|^2\), and transmission is \(4|t|^2\). At \(\omega=200\pi\) the formula gives

\[
r=0.00006639559726+0.00081919612346i,\qquad
|r|^2=6.75490664035\,10^{-7}.
\]

For an independent reproduction, integrate backward with SciPy `solve_ivp` using DOP853, relative tolerance \(10^{-12}\), absolute \(10^{-14}\). Set \(\rho=E^p,\ Z_R=2^{(1+p)/2}\). Start with unit outgoing displacement and renormalize by the incident amplitude:

\[
(U,V)(1)=(1,-Z_R),\quad V=T/(i\omega),\quad
(U',V')=i\omega(V/E,E^pU),\quad
r=\frac{U_0+V_0}{U_0-V_0},\quad t=\frac{2}{U_0-V_0}.
\]

For \(p=3\) the complex reflection agreed within \(4\times10^{-14}\), with power imbalance below \(10^{-11}\). For \(p=-1\) the same modulus gradient gave \(|r|<10^{-13}\). Here \(Z=1\) everywhere, so \(U=e^{-i\omega\tau}\) matches both joins exactly. A modulus slope change alone cannot explain reflection. This control lies outside the exact-(31) family.

For the tested exact profile, \(\lambda=2\pi c/\omega\) gives maximum one-sided relative changes per wavelength in (14) of 0.00693 and 0.02079 for modulus and density. Yet the derivative jumps remain. The formula gives \(r=O(\omega^{-1})\) at high frequency. Generally, inserting \(U=D e^{-i\omega\tau}\) and cancelling the order-\(\omega\) terms gives \(2ZD'+Z'D=0\), hence leading amplitude \(D\propto Z^{-1/2}\) for smooth, slowly varying fixed profiles. This neglects \((ED')'\) and requires separate boundary matching. Small local gradients alone guarantee neither the paper's amplitude nor exact transmission. The calculation tests a one-dimensional bar, without validating curved propagation or excluding other matching designs.
