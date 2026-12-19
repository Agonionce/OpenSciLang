# Masked review · West

I checked [Bschorr and Raida, *Acoustics* 2, 164–170 (2020)](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf), especially p. 167 and Table 2 on p. 169. Section 7 calls (31) a solution of (19). The claim about matching two leads belongs to the designer.

For an independent reference at $\omega=200\pi$, I set $a=\ln 2$, $Y=EU$ and $\tau=(E-1)/a$. Unit outgoing displacement gives $(Y,Y_\tau)=(2,a-2i\omega)$ on the layer side of the right join. I propagated $Y_{\tau\tau}+\omega^2Y=0$ backward through $1/a$ using sine and cosine at 60-digit precision and normalized by the incident wave. The reflected power fraction was $6.7549066403502053\times10^{-7}$. All four answers round correctly. The checks below use unrounded amplitudes and fresh implementations of the stated methods.

## Lime

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **Partial.** The residuals in (29) and (30) and the two faults in (25) check out. Jumping from (20) to (29) leaves the inner dot in (24) and the normal component (26) unexamined. |
| 2. Physical comparison | **Supported.** Slice balance with local Hooke stress gives the axial equation and continuity of displacement and stress. The rigid translation test distinguishes the product gradient. |
| 3. Interior result | **Supported.** The two residual conditions uniquely give $E=2^x$ and $\rho=E^3$ and suffice. The omitted transport term $(ED')'$ equals $-(\ln E)''$ for $D=1/E$, identifying what the leading approximation can miss. |
| 4. Finite layer | **Supported.** Both waves enter the derivative jumps. The strict magnitude inequality for jump strengths $a$ and $a/2$ excludes every positive-frequency cancellation. |
| 5. Replication and limits | **Supported.** DOP853 gave a complex reflection error of $1.25\times10^{-14}$ and flux defect of $6.68\times10^{-12}$, both within the claims. The constant-impedance control isolates the slope argument. The high-frequency estimate allows residual reflection. |

## Beech

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **Supported.** Checks the tensor ranks in (24), dimensions and signs in (25), and the fixed tangent in (26). The three harmonic derivatives distinguish direction from the inverted amplitude in (30). |
| 2. Physical comparison | **Supported.** The stated uniaxial assumptions and slice balance yield $(EU')'=-\omega^2\rho U$. Both $U$ and $EU'$ match across the bonds. |
| 3. Interior result | **Supported.** Constant flux imposes $h=E$ but misses $g'=0$. Both together suffice, and the cubic exponent control preserves flux while violating the latter condition. |
| 4. Finite layer | **Supported.** The two-wave solution has a nonzero denominator. The required magnitude of $B/A$ at the left exceeds the value forced by the right for every $\omega>0$. |
| 5. Replication and limits | **Supported.** DOP853 gave a maximum amplitude error of $2.9\times10^{-12}$ and flux defect below $6\times10^{-13}$. The smooth endpoint control gave $9.3191\times10^{-12}$ reflected power. The transport calculation explains why slow grading can still reflect. |

## Oak

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **Supported.** Traces (24)–(28) through the fixed-tangent reduction. The table correctly separates the reversed phase of (29) from the amplitude error in (30). |
| 2. Physical comparison | **Supported.** Plane sections and local linear stress lead to the axial balance. Bonding and the absence of concentrated loads or inertia give both continuity conditions. |
| 3. Interior result | **Supported.** The full residual fixes both profiles and vanishes on substitution. The example $E=1+x$, $\rho=E^3$ conserves trial power yet leaves $1/(1+x)^2$. |
| 4. Finite layer | **Supported.** Retaining the amplitude derivative in stress gives two incompatible magnitudes with denominators $\lvert1-d\rvert$ and $\lvert2-d\rvert$. Purely imaginary nonzero $d$ makes the gap strict. |
| 5. Replication and limits | **Supported.** Recalculation satisfies the $10^{-11}$ join and power tolerances. These bound residuals only. The constant-impedance control rules out a modulus slope jump as a sufficient cause of reflection. The short-wave estimate allows nonzero reflection. |

## Elm

| Criterion | Finding |
|---|---|
| 1. Attribution and derivation | **Partial.** Correctly identifies the defects in (25) and compares (29)–(31) with a fixed sign convention. It bypasses the tensor expression (24) and the straight-bar limit of (26). |
| 2. Physical comparison | **Supported.** Interval momentum balance, local Hooke stress and perfect bonds give the correct field equation and both join conditions. The real derivative of $S\bar U$ verifies flux conservation. |
| 3. Interior result | **Supported.** The residual proves necessity and sufficiency. The distinction is implicit in the two tests given. Matching the leading amplitude imposes $\rho=E^3$, while exact balance also requires $q'=0$. |
| 4. Finite layer | **Supported.** The right join rules out $A=0$ under unit incidence. The incompatible moduli of $B/A$ then exclude isolated resonances as well as broadband cancellation. |
| 5. Replication and limits | **Supported.** At $2^{19}$ and $2^{20}$ RK4 steps the largest amplitude errors were $4.83\times10^{-11}$ and $3.03\times10^{-12}$. Both flux defects were below $4\times10^{-13}$ and both control reflection amplitudes below $7\times10^{-15}$. The text separates the single-frequency test from the high-frequency limit. |
