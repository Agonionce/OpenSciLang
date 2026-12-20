# One paper, two tests · 一篇论文，两条复核路径

[Blind task](https://ephemeral6.github.io/OpenSciLang/research.html?lang=en#discovery-7) · [Experiment](https://ephemeral6.github.io/OpenSciLang/tides.html?lang=en) · [中文实验与证明](https://ephemeral6.github.io/OpenSciLang/zh/tides.html) · [Source code](../../web/experiments/tides-model.js)

[Susanto, Pan & Devlin, *Remote Sensing* 11, 5](https://doi.org/10.3390/rs11010005) went online on 20 December 2018 in the 2019 volume. We checked the [publisher’s HTML](https://www.mdpi.com/2072-4292/11/1/5). The review covers the scope of two inferences. We did not reprocess the satellite or mooring data.

| Reading | What it varies | What it holds fixed |
| --- | --- | --- |
| [@UknownPerson, #353](https://github.com/Ephemeral6/OpenSciLang/pull/353), [reviewed submission](https://github.com/Ephemeral6/OpenSciLang/blob/50df880ac9b119d44f845656f96233d533ffe782/contributions/ocean-fffa0725e8b6/tidal-alias.json) | Sampling times and observation operator | Two specified synthetic temperature signals |
| [Separate AI first answer](first-answer.md) | Direction of the O₁ velocity | Four constituent amplitudes and an assumed thermal response |
| OpenSciLang extension below | When an observer must select the extra readings | Two frequencies, exact measurements, unknown phase |

The original contribution is a proposal. Its embedded Rattle and AnTT sketches were neither compiled nor formally verified here. The lab uses an independent implementation and the proof below.

## Why the signals coincide

Section 2.1, Eqs. (1)–(2), squares a superposition of K₁ and O₁ currents and then gives the analogous argument for M₂ and S₂. The product identity for two cosines yields a difference term with velocity-squared units. A linear beat envelope alone does not create that spectral line. A temperature response requires additional physics.

In cycles per day, using the **printed** periods as exact inputs to a synthetic example,

$$
f=1/0.5175=400/207,\qquad g=1/0.5000-f=14/207.
$$

Thus $1/g=207/14$ days, about 14.7857 days. The paper reports 14.77 days. For example, the M₂ period derived from a beat period of 14.77 days rounds to 0.5175 days. The discrepancy alone establishes no error.

Let $t$ be days, $A>0$ kelvin and the two means be 25 °C in the display. Put

$$
X(t)=25+A\cos(2\pi ft+\phi),\qquad Y(t)=25+A\cos(2\pi gt-\phi).
$$

The sum of the angles is $4\pi t$, so the cosines coincide at every half-integer day. At $t=69/4$ and $\phi=\pi/3$ the two angles, in turns modulo one, are $1/2$ and $0$. With $A=0.1$ K this gives 24.9 °C and 25.1 °C. This witness lies on a two-hour grid. It does not assert that the paper recorded temperature at those times.

An independent numerical control integrates the two waves over one centered day. The gains are $\sin(\pi\nu)/(\pi\nu)$, with signed ratio $-14/400$. This breaks the equality for the specified equal amplitudes and phases. Free amplitudes and phases could compensate for nonzero gains. A daily mean alone does not generally identify a frequency.

## Minimum extra observations

[Give an agent just the extension](../../prompts/tides-en.txt) · [中文加试题面](../../prompts/tides-zh.txt)

We add an experimental design question. Each model starts with an unknown constant offset, a positive amplitude and a free phase. The observer knows the frequencies. Three consecutive, equally timed midnight readings are available. The extra readings are noiseless and instantaneous.

At integer $n$, $fn=2n-gn$. The three columns $1,\cos(2\pi gn),\sin(2\pi gn)$ for $n=0,1,2$ are independent because a line meets the unit circle at most twice and the three points are distinct. Thus equal daily readings force the same offset and amplitude, and opposite phases modulo a full turn. There is no ambiguity about those model parameters once the daily values are observed. The frequency itself remains ambiguous.

The difference is

$$
X(t)-Y(t)=-2A\sin(2\pi t)\sin(\pi(f-g)t+\phi).
$$

**Times fixed before the readings.** One preselected time always admits a phase that cancels the second sine. Two times $u,v$ suffice exactly when neither is a half-integer and $(f-g)(v-u)$ is nonintegral. Under these conditions their phase zeros are distinct modulo $\pi$. If either condition fails, at least one common zero remains. This argument covers arbitrary real times.

**Worst-case separation.** Let $a=|\sin(2\pi u)|$, $b=|\sin(2\pi v)|$ and let $\delta$ be the distance between the phase zeros on the circle of circumference $\pi$, so $0\leq\delta\leq\pi/2$. The distances from any candidate phase to the two zeros sum to at least $\delta$. A point on a shortest connecting arc can therefore have both distances no larger. Since sine increases over $[0,\pi/2]$, a minimizer of the larger absolute gap lies on that arc. For positive weights and distinct zeros it equalizes $a\sin x=b\sin(\delta-x)$, giving

$$
\min_\phi \max_{t\in\{u,v\}} |X(t)-Y(t)|
= \frac{2Aab\sin\delta}{\sqrt{a^2+b^2+2ab\cos\delta}}.
$$

For a zero weight, coincident zeros or a single reading the answer is zero. The implementation checks degeneracy with integers for the selectable whole hours. For 03:00 and 09:00, $\delta=193\pi/414$ and the margin is $\sqrt2 A\sin(193\pi/828)\approx0.94549579A$. These times minimize the **number** of extra readings. Other pairs can give more separation.

**Times chosen after the readings.** The daily values fix the phase. Compare the predicted gaps at 03:00 and 09:00 of a future day and select the larger. The same bound holds because translating both times by an integer day changes neither weight nor separation. One adaptive measurement suffices, and zero cannot distinguish the two models.

**Error budget.** If the daily inputs and the frequencies are exact and each extra reading has absolute error at most $\varepsilon$, a guaranteed gap strictly greater than $2\varepsilon$ makes the two candidate intervals disjoint at some scheduled reading. The 03:00 and 09:00 pair at $A=0.1$ K works for $\varepsilon<0.0472747$ K. This is a sufficient condition. Uncertain initial fits, timing errors and an arbitrarily small amplitude require further analysis.

## Direction control and limits

[The first answer](first-answer.md) checks the explanation near Figure 5 in §3. Independently expanding the squared norm of the sum of four rectilinear currents gives a difference term $A_i A_j\,\mathbf e_i\cdot\mathbf e_j$ for each pair. The response law is an extra assumption. The reported periods separate the two target frequencies. For the synthetic amplitudes, $0.30\times0.20\cos(60^\circ)=0.030$ K is below $0.35\times0.15=0.0525$ K with the stated coefficient. The aligned control gives 0.060 K. The reversal limits an amplitude-only argument.

Sections 2.2 and 3 distinguish daily multi-sensor MUR-SST from the two-hour ADCP measurements of current and pressure. The 80 milli-Celsius value at the two stations refers to Mf. Section 4 discusses attenuation by averaging and the value of in situ validation. Neither synthetic experiment identifies the actual cause of the observed peaks or demonstrates an error in the paper.

## Reproduce

From a checkout run `node --test tests/tides.test.js`. The tests include a separate inverse-matrix computation over the corners of a square, numerical integration of the daily average, degenerate schedules and the direction change. The enumeration checks the implementation on its input grid. The proof covers all phases.

中文读者可在[交互页](https://ephemeral6.github.io/OpenSciLang/zh/tides.html#proof)复算。两个模型均为合成对照。提前排期与看过数据后择时是两种信息条件，结论只适用于指定频率与观测模型。气象、分层、流向和融合权重都可能影响真实观测。
