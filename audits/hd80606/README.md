# Could the orbit be circular?

[Experiment](https://ephemeral6.github.io/OpenSciLang/orbit.html?lang=en) · [中文实验](https://ephemeral6.github.io/OpenSciLang/zh/orbit.html) · [Blind task](../../prompts/orbit-en.txt) · [中文盲测题](../../prompts/orbit-zh.txt)

[@UknownPerson’s contribution #435](https://github.com/Ephemeral6/OpenSciLang/pull/435) asks how two orbits with the same velocity amplitude can differ in shape. [Ananyeva et al. (2023)](https://doi.org/10.3390/atmos14020353) explicitly use a circular approximation in equation (2). A catalogue mass can itself depend on a velocity fit. Back-substitution need not supply independent evidence for the shape. Here we test a stronger interpretation against individual measurements. The paper does not claim that HD 80606 b has a circular orbit.

## Reproduce the calculation

From the repository root, run `python audits/hd80606/replay.py` with standard Python 3. To check the transcription too, download [the publisher’s Table 6](https://content.cld.iop.org/journals/1538-3881/164/5/178/revision1/ajac8deet6_mrt.txt) and supply the original unmodified file.

```sh
python audits/hd80606/replay.py ajac8deet6_mrt.txt
node --test tests/orbit.test.js
```

File SHA-256 `d0f52338a76dbaa7f1371fd04bf6cd682187320f9b5c183eeade9394b54a6fea`. After the 22 header lines there are 264 data records. Count from one in file order before filtering. We selected rows 228–234 after looking at the velocities, all labelled HIRES_j. We subtract BJD 2455311.757 to obtain days, keep the printed timestamps fixed and use relative velocities in m/s. The reported errors do not set the tolerance. This is a deterministic sensitivity check.

| Rows | Active rows | Smallest maximum absolute residual (m/s) |
|---|---|---:|
| 228–231 | 228, 229, 230, 231 | 0.571743 |
| 228–232 | 228, 229, 231, 232 | 33.363389 |
| 228–233 | 228, 231, 232, 233 | 192.587724 |
| 228–234 | 228, 231, 232, 234 | 200.751724 |

## A lower bound and a curve attaining it

A circular orbit with a fixed period P gives a sinusoid for the stellar radial velocity. Use P = 111.436 days, the central value in [Moutou et al. (2009), Table 1](https://arxiv.org/pdf/0902.4457#page=3). Its amplitude, phase and constant offset are free. Write the prediction at time t as

```text
f(t) = γ + A cos(2πt/P) + B sin(2πt/P).
```

On four distinct phases let xᵢ = πtᵢ/P and take the matrix with rows (1, cos 2xᵢ, sin 2xᵢ). The determinant on three rows i < j < k is 4 sin(xⱼ−xᵢ) sin(xₖ−xᵢ) sin(xₖ−xⱼ), by subtracting the first row and applying the angle difference identities. Its alternating signed minors therefore give weights proportional to

```text
wᵢ ∝ 1 / ∏(j ≠ i) sin(xᵢ − xⱼ).
```

Normalize so that Σ|wᵢ| = 1 and use zero weights elsewhere. Expanding a determinant with a repeated column gives Σwᵢ f(tᵢ) = 0. Thus |D| = |Σwᵢ vᵢ| ≤ maxᵢ |vᵢ − f(tᵢ)| for every real γ, A and B.

[The browser](../../web/experiments/orbit-model.js) takes the strongest of these bounds. It interpolates three active values vᵢ − sign(wᵢ) D using products of two half-angle sines. By the product-to-sum identity the interpolant is a member of the same model. It checks every residual against the bound. The matching upper bound proves optimality without a grid or any assumption that the strongest quartet must always be sufficient.

[The Python replay](replay.py) instead solves four simultaneous equations with alternating residual signs, then solves the transposed system for the lower bound. Both implementations use binary floating point and require agreement of the bounds within 10⁻⁷ m/s. The printed numbers are numerical evaluations of the algebraic certificate.

## Vary the period continuously

Use local indices 1, 4, 5, 6. The differences 1→4, 4→5, 5→6 are −40.04, +679.69, −177.88 m/s. At most ±20 m/s per reading preserves all three signs. For a sinusoid,

```text
f(b) − f(a) = (P/π) sin(π(b−a)/P) f′((a+b)/2).
```

For P ≥ 12.256 days all three gaps are shorter than P. The derivatives at days 1.519, 4.613 and 7.647 must have signs −, +, −. Two distinct derivative zeros must lie strictly inside a span of 6.128 days. Consecutive zeros for any nonconstant sinusoid are P/2 apart, a contradiction. The constant case cannot give the observed signs. At ±20.03 m/s the first difference can flip sign, so that argument alone is inconclusive.

The test assumes one companion and one stable zero point, with no extra drift or stellar variability beyond the allowance. It does not estimate eccentricity, assign a significance, or challenge the published eccentric fit. The flexible amplitude can produce physically implausible curves even when the numerical fit succeeds.

## Credit

Seven observations from K. A. Pearson et al., [*Utilizing a Global Network of Telescopes to Update the Ephemeris for the Highly Eccentric Planet HD 80606 b and to Ensure the Efficient Scheduling of JWST*](https://doi.org/10.3847/1538-3881/ac8dee), The Astronomical Journal 164, 178 (2022), Table 6. See §2.4 for archival provenance, including Naef et al., Wittenmyer et al. and Rosenthal et al. [Original article content](https://discovery.ucl.ac.uk/id/eprint/10167610/) is available under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We selected the interval, shifted the time origin and calculated new curves, weights and residuals. The original observations retain their source terms.
