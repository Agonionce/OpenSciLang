# Independent review · East

I checked [Bschorr and Raida, pp. 165–167 and 169–170](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf), including the [printed equations in §4](https://www.mdpi.com/2624-599X/2/1/12#sec4-acoustics-02-00012). The authors associate (31) with (19). The designer adds the two-join claim.

All four power fractions agree with my calculation. With $k=\ln 2$, $Y=EU$ and unit outgoing displacement, I propagated $(Y,Y_\tau)=(2,k-2i\omega)$ backward through $Y_{\tau\tau}+\omega^2Y=0$ over travel time $1/k$. Normalizing by the incident wave at $\omega=200\pi$ gave

$$
r=0.0000663955972589086+0.0008191961234647374i,\qquad
\mathcal R=6.754906640350205\times10^{-7}.
$$

I used the unrounded solution for absolute errors. The numerical checks below use double precision and, for DOP853, SciPy 1.18.1.

## Elm

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **partial**. Correctly separates the phase reversal in (29) from the amplitude error in (30) and catches both defects in (25). Going directly from (20) to (29) skips the contraction in (24) and the normal equation (26). |
| 2. Physical comparison | **supported**. Separates the design inference from the paper. Integrated momentum balance for a Hookean bar gives the local equation and continuity of traction alongside bonded displacement. |
| 3. Interior result | **supported**. The two residual conditions are necessary and sufficient and fix $E=2^x,\ \rho=E^3$. The leading transport test fixes only the density relation, leaving $q'=0$ unchecked. This last distinction is implicit. |
| 4. Finite layer | **supported**. Retains both waves, excludes $A=0$ and obtains incompatible magnitudes of $B/A$ for every positive frequency. |
| 5. Replication and limits | **supported**. Both RK4 grids gave amplitude errors below $4.9\times10^{-11}$ and flux errors below $3.7\times10^{-13}$. The constant-impedance control reflected less than $1.4\times10^{-14}$ in amplitude. The high-frequency estimate allows residual reflection. |

## Oak

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **supported**. Checks the tensor mismatch in (24), the units and sign in (25), and the fixed tangent in (26). The three integrated amplitudes and phases show why a branch change cannot repair (30). |
| 2. Physical comparison | **supported**. Distinguishes the designer's claim and derives the bar equation from slice inertia and axial Hooke stress. Bonding and balance give continuity of $U$ and $EU'$. |
| 3. Interior result | **supported**. Proves both directions and exhibits $E=1+x,\ \rho=E^3$, which passes the power test but leaves a real residual $1/(1+x)^2$. |
| 4. Finite layer | **supported**. The two-wave denominator cannot vanish. Since $d$ is imaginary, the moduli of $2-d$ and $1-d$ differ at every frequency, ruling out isolated zeros. |
| 5. Replication and limits | **supported**. Recalculated join and flux residuals were below $10^{-11}$. This is a consistency tolerance. Omitting the amplitude derivative shows how power balance can pass falsely. The constant-impedance control and high-frequency limits are correct. |

## Beech

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **supported**. Identifies (20) as a projection, checks (24)–(28) term by term and distinguishes the sign of the phase from the reciprocal amplitudes implied by (30) and (31). |
| 2. Physical comparison | **supported**. Attributes matching to the designer. The axial strain law passes the rigid-translation test, and force balance and bonding supply the local equation and both join conditions. |
| 3. Interior result | **supported**. Power fixes $h=E$ while the real residual independently forces $g'=0$. Integration and substitution establish uniqueness and sufficiency. |
| 4. Finite layer | **supported**. Uses a complete conjugate pair and proves that the two required amplitude ratios differ in magnitude independently of phase. |
| 5. Replication and limits | **supported**. DOP853 gave amplitude errors below $3\times10^{-12}$ and flux error below $6\times10^{-13}$. The zero-slope control gave $\mathcal R=9.3191\times10^{-12}$ despite constant trial flux. The transport expansion explains the remaining error. |

## Lime

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **partial**. The residuals $2i\omega q$ and $-2a$ in (29) and (30) are correct. The fixed-tangent shortcut bypasses the printed product in (24) and the reduction of (26). |
| 2. Physical comparison | **supported**. Separates the design claim, derives the small-strain bar equation and imposes continuity of displacement and tensile stress. Continuity of $EU$ is equivalent here because $E$ is continuous and positive. |
| 3. Interior result | **supported**. The separated residual gives both necessary and sufficient conditions. The stated term omitted by leading transport, $(ED')'$, equals $-a'$ for $D=1/E$. |
| 4. Finite layer | **supported**. Derives the opposite derivative jumps with strengths $a$ and $a/2$. Strict monotonicity of the required ratio's magnitude precludes cancellation for any positive frequency. |
| 5. Replication and limits | **supported**. DOP853 gave reflection amplitude error $1.25\times10^{-14}$ and flux error $6.68\times10^{-12}$. The constant-impedance control gave amplitude below $6\times10^{-15}$. The submission separates leading transport from boundary matching. |

Lime's $4\times10^{-14}$ tolerance applies to complex reflection. In a second evaluation with $E=2^x$, multiplying by $i\omega$ before dividing by $E$ gave error $3.89\times10^{-14}$ against the unrounded solution and $4.19\times10^{-14}$ against the printed decimal. Rounding alone can change that comparison.
