# Does doubling the elastic modulus halve the displacement?

Equation (31) predicts exactly that for a longitudinal wave along a ray. In a smooth layer with constant acoustic impedance, I find **unchanged displacement amplitude**. The two predictions give the same travel time after a direction correction, yet differ by a factor of four in transmitted power per unit area.

## What the paper establishes

The authors claim exactness in [Section 2, p. 165](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=2). Both [Table 2, p. 169](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=6) and the [conclusion, p. 170](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=7) pair the three-dimensional Eq. (19) with solution (31). I test their amplitude prediction for plane propagation normal to layers. This is a straight ray because the speed gradient has no transverse component, consistent with the zero-curvature limit of Eq. (40). No choice of normal vector is needed in Eq. (19).

**Explicit premises.** The paper assumes lossless linear propagation, $c^2=E/\rho$, and weak fractional variation over a wavelength [Eqs. (13)–(14), p. 166](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=3). It takes the spatial derivative of the product $Es$ in [Eqs. (19)–(29), p. 167](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=4). **Interpretation.** I take $s$ to be measurable displacement, as in Eqs. (21)–(22), and compare amplitudes at equal cross sections.

With $x=\xi$, $q=Es$, and $\tau(x)=\int_0^x dX/c(X)$, Eq. (29) gives

$$
s_t-c\left(s_x+\frac{E_x}{E}s\right)=0
\quad\Longrightarrow\quad q_t-q_\tau=0.
$$

Thus $q=F(t+\tau)$. Equation (31) uses $t-\tau$ instead. For the same positive $c$, substitution gives residual $2i\omega s$ in Eq. (29). The strongest favorable reading is to reverse the transport sign for rightward travel. This makes Eq. (31) exact for the proposed product law. Either direction gives the same amplitude ratio $E(0)/E(x)$.

## An exact test without reflection

**Added physical model.** I apply the homogeneous relation in [Table 1, p. 165](https://mdpi-res.com/d_attachment/acoustics/acoustics-02-00012/article_deploy/acoustics-02-00012.pdf#page=2) locally, taking $\sigma=E s_x$ as tensile stress. A slice of unit area has mass per area $\rho\,dx$ and net force per area $\sigma_x\,dx$. With no body force,

$$
\rho s_{tt}=(E s_x)_x.
$$

This recovers Eq. (11) for constant coefficients. The distinction is physical. A uniform displacement causes zero strain, whereas $(Es)_x$ contains an extra $E_xs$ even then.

Choose $0\le x\le L$, $L=200\ \mathrm m$, with

$$
h=1+\tfrac12[1-\cos(\pi x/L)],\qquad
E=(8\times10^9\ \mathrm{Pa})h,\qquad
\rho=(2000\ \mathrm{kg\,m^{-3}})/h.
$$

Continue the endpoint values outside the layer. Both first derivatives vanish at the joins. Then $c=c_0h$, $c_0=2000\ \mathrm{m/s}$, and $Z=\rho c=4\times10^6\ \mathrm{Pa\,s/m}$ everywhere. At $f=20\,000\ \mathrm{Hz}$, $\lambda=c/f$ gives

$$
\lambda |E_x/E|=\lambda|\rho_x/\rho|
=\frac{c_0}{f}|h_x|\le\frac{\pi c_0}{2fL}<0.000786.
$$

Since $E s_x=Zs_\tau$, force balance becomes $s_{tt}=s_{\tau\tau}$ exactly. Impose $s(0,t)=a\cos(\omega t)$, $a=1\ \mathrm{nm}$, $\omega=2\pi f$, with no wave incident from the right. The solution $a\cos[\omega(t-\tau)]$ has peak strain below $6.29\times10^{-8}$. Its exit amplitude is **1 nm**, against **0.5 nm** from Eq. (31).

Multiplying force balance by $s_t$ gives an independent check on power transmission.

$$
\partial_t[(\rho s_t^2+E s_x^2)/2]+\partial_x(-\sigma s_t)=0.
$$

Mean flux must be constant. At either endpoint a rightward sinusoid of peak amplitude $A$ carries $Z\omega^2 A^2/2$. Equation (31) would reduce this from $0.03158$ to $0.00790\ \mathrm{W/m^2}$ with no sink.

**Control.** Keep the layer, data and corrected direction fixed. Change only the stress term from $(Es)_x$ to $E s_x$. The rightward impedance relation becomes $Zs_t+E s_x=0$, recovering the exact constant amplitude.

## Scope of the verdict

The travel time and the corrected product-law solution survive. The universal physical amplitude claim fails under local elastic force balance. Making $L$ arbitrarily large drives the smallness parameter to zero while preserving the 50% exit error. A local phase approximation could still be useful. Its performance in seismic calculations remains untested here.

The ratios are exact for prescribed inputs, with zero analytical tolerance and no measurement uncertainty. Fluxes are rounded within $0.000005\ \mathrm{W/m^2}$. A reproducible halving in a matched, lossless layer with verified constant flux would force reconsideration of the assumed stress or displacement interpretation. Establishing a different constitutive law would require a corresponding energy balance.
