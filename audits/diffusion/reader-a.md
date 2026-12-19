# Does the alternative diffusion scheme retain second-order accuracy in time?

**Verdict.** Equation (27) has a first-order time residual on a smooth, positive solution for which the spatial differences are exact. This refutes its unrestricted $O(\Delta t^2+\Delta r)$ remainder. The two printed schemes can still have the *same* time order on this example. Both lose second order.

**Claim and test.** Zárraga-Rodríguez, Fuentes and Insausti, [*Mathematics* 14(2), 285, published 13 January 2026](https://www.mdpi.com/2227-7390/14/2/285), §3.2, Eqs. (26)–(28) and the paragraph following (28), give the alternative scheme's accuracy and compare it to §3.1, Eq. (24). I test the interior formula (27) as printed, with its **time difference divided by the time step**. Write $k=\Delta t$, $h=\Delta r$. For independent refinement, the absolute residual divided by $k^2+h$ must remain bounded. This is an asymptotic test, with no fitted tolerance.

## One interior point is enough

Use dimensionless variables, $0\le r\le2$, $0\le t\le1$, $s=1+t$, and

$$
\lambda(u)=u,\qquad u(t,r)=a+br^2,\qquad a=s^{-1/2},\quad b=-1/(8s).
$$

This choice meets the smoothness assumptions of §2.1 and has strictly positive diffusivity. In the radial equation (23), the right side is $4ab+8b^2r^2=u_t$, since $a'=4ab$ and $b'=8b^2$. No forcing is needed. The solution has zero slope at the axis. I use its own initial and boundary traces to test §3, independently of the specific cooling problem in Eq. (29).

At $r=1$, let $y(t)=u(t,1)$ and $d(t)=-1/(4s)$. For any admissible spacing, the centered first and second differences both equal $d(t)$ here because the profile is quadratic. Put $\bar d=(d(0)+d(k))/2$. The old-time gradient in (26) misses the midpoint gradient by $d(k/2)-d(0)=k/(8+4k)$. To check whether other terms cancel this error, insert the exact solution into **all** of (27). The residual, left side minus right side, is

$$
\begin{aligned}
\tau &=
\frac{y(k)-y(0)}{k}
-\left[y(0)d(0)+d(0)^2+y(0)\bar d\right]\\
&=\left[\frac{(1+k)^{-1/2}-1}{k}+\frac{1}{8(1+k)}\right]
-\left[-\frac{7}{32}+\frac1{16}-\frac7{64}\left(1+\frac1{1+k}\right)\right]\\
&=\left(-\frac38+\frac{k}{4}\right)-\left(-\frac38+\frac{7k}{64}\right)+O(k^2)
=\frac9{64}k+O(k^2).
\end{aligned}
$$

Take $k=1/m,\ h=1/m^2,\ N=2m^2,\ j=m^2$ for integers $m\ge2$. The node stays at $r=1$, and $\tau/(k^2+h)\sim9m/128$ diverges. This substitution requires no time integration or stability assumption.

## Checks against the conclusion

**Change the timing.** Replacing $d(0)$ in the first two terms by $\bar d$ gives the printed standard formula (24). Its coefficient still uses $y(0)$, so the residual is $3k/32+O(k^2)$. As a control, also use $y(k/2)$ for the coefficient in both places. This gives $k^2/32+O(k^3)$. The control uses the known exact midpoint to isolate the timing error. The unmodified scheme also gives zero residual on $u\equiv1$.

I recomputed the two spatial differences directly from $u(t,1-h),u(t,1),u(t,1+h)$ at both endpoint times using 70-digit decimal arithmetic. The displayed residuals are rounded.

| $m$ | Alternative (27) | Standard (24) | Midpoint control |
|---:|---:|---:|---:|
| 16 | 0.00849324 | 0.00568182 | 0.000110549 |
| 32 | 0.00431942 | 0.00288462 | 0.0000290244 |
| 64 | 0.00217834 | 0.00145349 | 0.00000743927 |
| 128 | 0.00109388 | 0.000729572 | 0.00000188336 |
| 256 | 0.000548127 | 0.000365497 | 0.000000473825 |

**Check accumulation at fixed spacing.** As a separate diagnostic, take $h=1$, prescribe both endpoint values exactly, and evolve only $r=1$ by (28). With $S(t)=[u(t,0)+u(t,2)]/2,\ Y_0=7/8,\ t_n=nk,\ d_n=d(t_n),\ S_n=S(t_n)$, the reproducible scalar update is

$$
Y_{n+1}=\frac{Y_n+k[Y_nd_n+d_n^2+Y_n(S_n+S_{n+1}-Y_n)]}{1+kY_n}.
$$

For $m=16,32,64,128,256,512,1024$ steps to time 1, the absolute errors against $1/\sqrt2-1/16$ were $1.64358,0.813798,0.404968,0.202010,0.100887,0.0504144,0.0251999$, all multiplied by $10^{-3}$. Halving the step roughly halves the error. The residual in (27) acquires another factor $k$ when written as (28), so a quadratic single-step defect is compatible with this first-order accumulated error.

**Limits.** Section 3 advises a suitable time step without specifying a mesh relation there. A restriction such as $k=O(h)$ could absorb a linear time term into $O(h)$, obscuring the order in time. The counterexample concerns the general interior estimate. The scalar test supplies endpoint values and bypasses the boundary updates. Neither test establishes full-grid stability, global order for Eq. (29), or the error in §5's antimony simulation.
