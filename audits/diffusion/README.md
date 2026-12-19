# Can one grid point make a method look more accurate?

[中文](zh.md) · [Try the paper first](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en&task=diffusion#skill) · [Prompt only](open.txt) · [Replay in Python](probe.py)

At one radius the error in a published diffusion formula shrinks about fourfold each time the time step halves. At another it shrinks only twofold. Both measurements are correct. Which claim can they test?

## Start with the paper

In [Zárraga-Rodríguez, Fuentes and Insausti, *Mathematics* 14, 285 (2026)](https://www.mdpi.com/2227-7390/14/2/285), §3 gives two time steps for radial diffusion. Equations (24) and (27) give respective interior remainder bounds $O(k^2+h^2)$ and $O(k^2+h)$ for time step $k$ and radial spacing $h$. Table 1 lists second-order temporal accuracy for both.

Two fresh Codex sessions read the original paper with the [OpenSciLang skill](../../skills/openscilang/). Each chose a claim without seeing the other response or any project solution. Both chose (27). [Reader A](reader-a.md) tested one radius and changed how the coefficient was sampled. [Reader B](reader-b.md) moved the probe and found that even the leading error in (24) can disappear. **Try this follow-up before reading further.** Can the leading error disappear in (27) while remaining in (24)?

<details>
<summary>Reveal the four tests and proof</summary>

### Four points, two cancellations

We evaluate the exact solution in each printed equation. $E$ denotes the left side minus the right side in derivative units, before multiplication by $k$. The entries below are the first nonzero terms as $k$ decreases to zero.

| $a$ | $r$ | $E_{24}$ | $E_{27}$ |
|---:|---:|---:|---:|
| $1$ | $1$ | $3k/32$ | $9k/64$ |
| $1$ | $2$ | **$3k^3/128$** | $-3k/16$ |
| $7/16$ | $1/2$ | $3k/64$ | $21k/256$ |
| $7/16$ | $1$ | $3k/128$ | **$7k^2/256$** |

The first pair replays the readers' examples. We picked the second amplitude to put the cancellation for (27) at $r=1$. Keep the amplitude fixed when comparing radii.

$$
\lambda(u)=u,\qquad u(t,r)=\frac{a}{\sqrt{1+t}}-\frac{r^2}{8(1+t)},\quad 0\le t\le 2.
$$

Use dimensionless variables and the solution's initial and outer boundary values. Take $0\le r\le5/2$ for $a=1$ and $0\le r\le3/2$ for $a=7/16$. Both profiles are positive, smooth and have zero slope at the axis. Substitution into (23) gives $u_t=u(u_{rr}+u_r/r)+u_r^2=-a/[2(1+t)^{3/2}]+r^2/[8(1+t)^2]$. Centered space differences are exact on these quadratics.

### Derive the residual without fitting a slope

Set $t=0$, $z=(1+k)^{-1/2}$, $b=r^2/8$, $U=a-b$ and $m=(1+z^2)/2$. The two values are $U$ and $az-bz^2$. The old gradient is $-r/4$, the mean gradient is $-rm/4$ and the mean curvature is $-m/4$. Both equations freeze the coefficient at $U$. Equation (24) uses the mean gradient, while (27) uses the old gradient. The time difference quotient $L$ and the two residuals reduce to

$$
L=-\frac{az^2}{1+z}+bz^2,\quad
E_{24}=L+\frac{Um}{2}-\frac{bm^2}{2},\quad
E_{27}=L+\frac{U(1+m)}4-\frac b2.
$$

Use $z=1-k/2+O(k^2)$ to get

$$
\lim_{k\to0}\frac{E_{24}}k=\frac{4a-r^2}{32},\qquad
\lim_{k\to0}\frac{E_{27}}k=\frac{16a-7r^2}{64}.
$$

At the two exceptional points, direct factorization gives

$$
E_{24}(1,2)=\frac{(1-z)^3(z^2+4z+1)}{16(1+z)},\qquad
E_{27}(7/16,1)=\frac{7(1-z)^2(3z+1)}{128(1+z)}.
$$

Since $(1-z)/k\to1/2$, the apparent third and second orders follow exactly. As a timing control, replace $U$ in (24) by the average of the endpoint coefficients. This adds $(az-bz^2-U)m/4$ to $E_{24}$ and cancels its linear term at every tested radius.

### What fails

For even $n\ge2$, choose $h=1/n^2$ and $k=(1+1/n)^2-1$. All probes are interior nodes. Both claimed bounds are $O(n^{-2})$ along this path. At $a=7/16,r=1/2$ both residuals instead have a nonzero $1/n$ term. **This refutes the two unrestricted local bounds as printed.** A restriction such as $k=O(h)$ could conceal the linear term in the $O(h)$ allowance for (27).

</details>

### Reproduce

Run from the repository root with Python 3.11+. The script samples three positions at each of two times using exact fractions. Only the final display rounds.

~~~sh
python -I audits/diffusion/probe.py
python -m unittest discover -s tests -p test_diffusion_probe.py
~~~

Watch E27/k at the last two radii. At $r=1/2$ it approaches $21/256$. At $r=1$ it vanishes and E27/k² approaches $7/256$. Compare with E24/k³ at the second point. The last column uses the average-coefficient control.

**Limits.** These are interior consistency checks. Stability, global convergence with the boundary updates, the implementation and the cooling experiment in §§4–5 remain open here. These quadratics cannot identify the spatial order. Observing $O(h^2)$ on one case would also be compatible with an $O(h)$ upper bound.

### Provenance

The editor selected this paper after seeing [@Monkeypox966's community submission](https://github.com/Ephemeral6/OpenSciLang/pull/291) ([revision](https://github.com/Ephemeral6/OpenSciLang/pull/291/commits/5a08c498c06cad6cb95c4bd13c2b5fcb468df57b)), which uses the same family with $a=2$. This replay covers a narrower question. It does not adjudicate the full submission.

The two English first answers came from separate contexts of the same model. Both used the same five skill files installed by Skills CLI 1.11.0 into empty projects, one in each supported project layout. The layout says nothing about the model. The task was to audit one claim in the numerical method, with access to the original paper and local calculations. The [replay prompt](open.txt) omits file logistics. Reader A's math delimiters were adapted for GitHub. An additional AI reviewer checked the $7/16$ case independently. No human review or model ranking is implied.
