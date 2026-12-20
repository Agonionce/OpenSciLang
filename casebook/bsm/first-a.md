# Does a second Higgs doublet more than double the coefficient count?

**Verdict.** Yes for the general Lagrangian in the paper. I obtain 127 independent real coefficients versus 61 in the Standard Model (SM). The margin is five above twice the SM count. With one extra symmetry and the same fields, the count falls to 67. The reversal limits what one can infer from the field inventory alone.

**Source and access.** I inspected Costa, Evans and Tan, [BSM Atlas: Forces and Matter Beyond the Standard Model, arXiv:2612.27739v1](https://arxiv.org/abs/2612.27739v1), submitted 17 December 2026. The [versioned PDF](https://arxiv.org/pdf/2612.27739v1) carries the same v1 stamp. Its preprint footer says 18 December. The abstract page says eight pages, and the PDF has eleven, with the main text ending on page 8 and Appendix A on page 11. I found no edition mismatch affecting the calculation.

**Authors’ claim.** [Page 5, §3.5, Eqs. (6)–(7) and Table 2, first and last rows](https://arxiv.org/pdf/2612.27739v1#page=5) give 61 and 127 before field redefinitions. The doubling test is my comparison. It asks how much freedom the extra doublet introduces before any symmetry restrictions beyond Lorentz and gauge invariance.

## Reconstruction

Use the three generations of left-handed Weyl fields in [Table 1, p. 3](https://arxiv.org/pdf/2612.27739v1#page=3). In color, weak and q = 6Y notation, the input per generation is Q = (3,2,+1), uᶜ = (3̄,1,−4), dᶜ = (3̄,1,+2), L = (1,2,−3), eᶜ = (1,1,+6). Take n = 2 complex Higgs doublets Hᵢ = (1,2,+3), with n = 1 as a control.

Count all local renormalizable terms in four dimensions with canonical matter kinetic terms, excluding vacuum energy, gravity and Abelian theta terms. Each complex coupling counts twice. The count is dimensionless. With ℏ = c = 1 the Higgs has mass dimension one, quadratic scalar coefficients have dimension two, and the quartic, Yukawa and gauge coefficients are dimensionless. This is an algebraic count over all field values with no time evolution, boundary data or vacuum choice. In particular, the doublets need not be aligned.

**Gauge and fermion terms.** Two simple factors each give a kinetic and theta coefficient. One Abelian factor gives a kinetic coefficient, totaling 2×2 + 1 = 5. No pair of the listed fermion charges sums to zero, so N_M = 0. To couple to a Higgs, a fermion pair must contain one weak doublet and one weak singlet, since three doublets have no singlet. Color then leaves Q uᶜ, Q dᶜ and L eᶜ. Their charges are −3, +3 and +3 respectively, allowing Hᵢ, Hᵢ† and Hᵢ† with one singlet contraction each. Distinct fermion species allow arbitrary complex 3×3 matrices. Thus N_Y = 3×9×n complex entries.

**Scalar terms and completeness.** Set a = H₁†H₁, b = H₂†H₂ and c + i d = H₁†H₂. Equal numbers of H and H† are required by hypercharge. At degree two there are four real invariants a, b, c, d. At degree four the two weak doublets decompose as 2⊗2 = 1⊕3. Pairing them with the two conjugates yields two singlet contractions, spanned by the two ways to pair H with H†. An antisymmetric contraction adds nothing since

    |H₁ᵀ iσ₂ H₂|² = ab − c² − d².

Thus all quartics are products of the four real variables. There are no polynomial relations among them. For every a > 0 and ab > c² + d² take

    H₁ = (√a, 0)ᵀ
    H₂ = ((c + i d)/√a, √(b − (c² + d²)/a))ᵀ.

This realizes an open set in four real dimensions, on which a polynomial can vanish identically only if all its coefficients vanish. The ten unordered quadratic products of a, b, c, d are therefore independent, including when the full field domain contains aligned configurations. Hence N_V = 4 + 10 = 14. For one doublet only a and a² remain.

**Reproduction and control.** Substituting in Eq. (7) gives

    SM control       2 + 2×0 + 2×27 + 5 =  61
    Two doublets    14 + 2×0 + 2×54 + 5 = 127
    Difference from twice the control     127 − 2×61 = +5.

## One changed assumption

Impose an exact Z₂ under which only H₂ changes sign in this fixed basis. All other inputs and counting rules stay fixed. The one-doublet control is unaffected. Now c and d are odd. The allowed scalar terms are a, b, a², ab, b², c², cd, d². The H₂ Yukawa matrices are forbidden, while all H₁ matrices survive. This gives

    Z₂ restricted    8 + 2×0 + 2×27 + 5 = 67
    Difference from twice the control      67 − 2×61 = −55.

The 60 lost real coefficients comprise six scalar terms and 54 Yukawa entries counted over the reals. This is a counterexample to extending the doubling conclusion to every model with that inventory. The paper itself anticipates classification by additional symmetries in [§3.6](https://arxiv.org/html/2612.27739v1#S3.SS6).

**Numerical check.** For synthetic field values H₁ = (1,0)ᵀ GeV and H₂ = (1,10⁻⁹)ᵀ GeV, the squared antisymmetric contraction is exactly 10⁻¹⁸ GeV⁴. In binary64 I obtained 0 from (1 + (10⁻⁹)²) − 1 and 10⁻¹⁸ to displayed precision from (10⁻⁹)². The small term disappears in the addition. That apparent zero is a rounding artifact. The coefficient proof uses exact arithmetic and does not depend on numerical rank tests.

**Scope.** Both source rows agree with the derivation. The symmetry restriction changes the class of allowed interactions. I found no discrepancy in the tested claim. I did not verify the atlas implementation, other entries, or the number of physically observable parameters after field redefinitions.
