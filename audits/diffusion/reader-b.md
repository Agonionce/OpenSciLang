# Does the cheaper diffusion step retain second-order accuracy in time?

**Verdict.** The alternative scheme has a first-order time term on a smooth, positive solution, even with exact spatial differences. This contradicts the published interior truncation bound under independent refinement of time and space.

**Passage and test.** In the [publisher's HTML edition, 13 January 2026](https://www.mdpi.com/2227-7390/14/2/285), Zárraga-Rodríguez, Fuentes and Insausti give an $O(\Delta t^2+\Delta r)$ remainder in §3.2, Eq. (27). The paragraph after Eq. (28) and §6 say that temporal accuracy is preserved. I test the displayed rate equation by inserting an exact solution of §3, Eq. (23). With $k=\Delta t$ and $h=\Delta r$, the absolute left-minus-right residual divided by $k^2+h$ must stay bounded as both tend to zero. This is the residual **before** multiplying by $k$ in Eq. (28).

## One interior stencil

Use dimensionless variables, $0\le r\le 5/2$, $t\ge0$, and set

$$
\lambda(u)=u,\qquad u(t,r)=(1+t)^{-1/2}-\frac{r^2}{8(1+t)}.
$$

The solution is smooth and positive throughout this domain. Writing $u=a+br^2$, Eq. (23) reduces to $a'=4ab$ and $b'=8b^2$, both satisfied exactly. The profile is regular at the axis. Use its own initial and boundary traces for this general consistency test. The particular data of Eq. (29) are outside the test.

At $t=0,r=2$ the old coefficient is $1/2$ and $\lambda'=1$. The centered first and second differences are exact for this quadratic, giving $g(t)=-1/[2(1+t)]$ and $w(t)=-1/[4(1+t)]$ for every admissible $h$. Equation (26) uses $g(0)$ for the midpoint gradient, missing $g(k/2)-g(0)=k/[4(1+k/2)]$.

Set $\delta=k/(1+k)$. Substitution into the **whole** Eq. (27) checks whether other terms cancel that error.

$$
\begin{aligned}
L&=\frac{u(k,2)-u(0,2)}{k}
=-\frac{\delta}{2(1+\sqrt{1+k})^2},\\
A&=\frac{g(0)}4+g(0)^2+\frac{w(0)+w(k)}4
=\frac{\delta}{16},\\
L-A&=-\frac{3}{16}k+O(k^2).
\end{aligned}
$$

Choose $k=2^{-m}$ and $h=k^2$ for integer $m\ge1$. Both the node and outer radius lie on every grid. Then $|L-A|/(k^2+h)\sim3/(32k)$ diverges. This proves the failure without any numerical tolerance.

## Controls and attempts to overturn the result

**Change only the gradient.** With $\bar g=(g(0)+g(k))/2$, the paper's standard Eq. (24) gives $S=\bar g/4+\bar g^2+[w(0)+w(k)]/4=-\delta/8+\delta^2/16$. Here $L-S=3k^3/128+O(k^4)$. Since $u_t(0,2)=0$, freezing the coefficient causes no first-order term here. The gradient change alone accounts for the difference.

Direct substitution of the three nodal values at each time, using 60-digit decimal arithmetic, gave these rounded checks.

| $k$ | $L$ | $A$ | $(L-A)/k$ | $\lvert L-A\rvert/(k^2+h)$ | $L-S$ |
|---|---:|---:|---:|---:|---:|
| $1/16$ | −0.007131762 | 0.003676471 | −0.172932 | 1.38345 | $4.916\times10^{-6}$ |
| $1/32$ | −0.003729824 | 0.001893939 | −0.179960 | 2.87937 | $6.622\times10^{-7}$ |
| $1/64$ | −0.001908198 | 0.000961538 | −0.183663 | 5.87722 | $8.601\times10^{-8}$ |

**Check a second point.** At $r=1$, $u_t(0,1)=-3/8$. The same substitution gives $L=-3/8+k/4+O(k^2)$, $A=-3/8+7\delta/64$ and $S=-3/8+5\delta/32+\delta^2/64$. Both residuals now have first-order terms, respectively $9k/64$ and $3k/32$. Thus the standard method's cancellation at $r=2$ is special. Both formulas freeze $\lambda$ at the old time. I checked both radii at $m=4,\ldots,10$.

**Could the stated bound still fit some refinements?** Yes. If $k=O(h)$, the $O(h)$ term can absorb an $O(k)$ error. Section 3 advises a suitable step but states no such coupling for Eq. (27). Agreement on that restricted path would leave independent second-order time accuracy unproved.

**Limits.** This calculation tests interior consistency. It leaves global convergence, stability, the implemented boundary equations, runtime savings and the magnitude of errors in the §5 antimony simulation unresolved.
