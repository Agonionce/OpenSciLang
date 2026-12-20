# Does the MSSM field inventory allow 5,235 coefficients?

**Verdict.** Yes, under the paper’s conventions. I obtain 5,235 independent real coefficients. Imposing R-parity alone on exactly the same fields leaves 3,271. This distinction matters because the atlas groups models by field content, so its count cannot be read as the number of free physical parameters of the conventional MSSM.

## Source and claim

I inspected Costa, Evans and Tan, *BSM Atlas: Forces and Matter Beyond the Standard Model*, [arXiv:2612.27739v1, submitted 17 December 2026](https://arxiv.org/abs/2612.27739v1). The [versioned PDF, p. 3, §3.1, paragraph below Table 1](https://arxiv.org/pdf/2612.27739v1#page=3) and [v1 HTML](https://arxiv.org/html/2612.27739v1) agree on 5,235 for the component fields with Lorentz and gauge symmetry alone. The authors explicitly distinguish the conventional MSSM. Their counting rules are on [p. 5, §3.5, Eqs. (6)–(7) and Table 2](https://arxiv.org/pdf/2612.27739v1#page=5). The arXiv comments say eight pages. The delivered PDF has eleven pages including end matter, a December 18 preprint date and a December 17 v1 stamp. I found no edition conflict in the tested claim.

## Reconstruction and scope

I count local operators through mass dimension four in four spacetime dimensions, with canonical matter kinetic terms and before any changes of field basis. Gravity, the constant potential and Abelian theta terms are excluded. The output is a dimensionless count. In natural units a scalar has dimension 1 and a Weyl field 3/2, so a dimension-D operator has coefficient of mass dimension 4−D. There is no initial state, vacuum choice or spacetime boundary problem. The algebraic boundary conditions are a single empty monomial at degree zero, no negative degrees, and projection onto gauge singlets of exactly zero hypercharge. No supersymmetric coupling relations or extra discrete symmetry are assumed in the baseline.

I reconstructed the field list from Table 1 and the standard inventory in the paper’s cited [Martin, *A Supersymmetry Primer*, v7, Tables 1.1–1.2](https://arxiv.org/pdf/hep-ph/9709356v7#page=9). In (color, weak, q = 6Y) notation, set

    f = 3 × [(3,2,1) + (3̄,1,−4) + (3̄,1,2) + (1,2,−3) + (1,1,6)]
    h = (1,2,3) + (1,2,−3)
    g = (8,1,0) + (1,3,0) + (1,1,0).

The left-handed Weyl representation is F = f + h + g. The complexified real scalar representation is S = (f + h) + conjugate(f + h), where the f scalars are squarks and sleptons. Thus dim F = 61 and dim S = 98. The SM control uses F = f and one Higgs doublet plus its conjugate for S.

Let ν count gauge singlets and write Vⱼ = ν(Symʲ S), M = ν(Sym² F), Yₙ = ν(S ⊗ Sym² F). The spinor contraction and Grassmann exchange signs cancel, so the Weyl pair uses the symmetric square. Complexifying the real scalar polynomials preserves their invariant-space dimension, measured over the respective fields. Each mass or Yukawa singlet instead has a complex coefficient. The two simple gauge factors contribute two kinetic and two theta coefficients, and hypercharge adds one kinetic coefficient. Hence

    N = V₁ + V₂ + V₃ + V₄ + 2M + 2Yₙ + 5.

## Exact calculation and checks

| Inventory or sector | V₁ | V₂ | V₃ | V₄ | M | Yₙ | Gauge | Real total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SM control | 0 | 1 | 0 | 1 | 0 | 27 | 5 | 61 |
| MSSM fields, unrestricted | 0 | 61 | 348 | 3,885 | 7 | 461 | 5 | 5,235 |
| R-even part | 0 | 49 | 108 | 2,689 | 4 | 206 | 5 | 3,271 |
| R-odd part | 0 | 12 | 240 | 1,196 | 3 | 255 | 0 | 1,964 |

The unrestricted sum is 4,294 + 14 + 922 + 5 = 5,235. The SM independently has two Higgs potential coefficients, three complex 3 × 3 Yukawa matrices and five gauge coefficients, giving 2 + 54 + 5 = 61 as in Table 2.

**Why the enumeration is exhaustive.** Each basis weight w of a representation contributes the factor (1 − t eʷ)⁻¹ to its symmetric-power character. Updating degrees in ascending order multiplies by this geometric series, counting every bosonic occupation vector once, including distinct copies of identical weights. No higher power can affect a retained coefficient. For color use fundamental weights (1,0), (0,1), (−1,−1) in torus exponent coordinates, and for weak doublets use ±1. For any character χ, its singlet multiplicity equals the constant term of χ times the product of (1 − e⁻ʳ) over positive roots r, including a separate zero-charge projection. Indeed the Weyl character formula for highest weight λ reduces this product to a signed sum of exponents w(λ+ρ)−ρ, where ρ is half the sum of positive roots and w runs over the Weyl group. Both λ+ρ and ρ are strictly dominant, so a zero exponent requires λ = 0 and w the identity. Linearity proves the projector for every representation used here. This avoids confusing zero-weight states with singlets.

**One change and a counterexample.** Require exact [R-parity, Martin §6.2, Eq. (6.2.5)](https://arxiv.org/pdf/hep-ph/9709356v7#page=59), leaving all couplings otherwise independent. Squarks, sleptons, gauginos and higgsinos are odd. The remaining fields are even. Already the bilinear εₐᵦ Lᵢᵃ H̃ᵤᵇ with spinor indices contracted is a gauge singlet of charge −3 + 3 = 0, but odd. These three complex masses disappear. The three gaugino masses and the two-higgsino pairing survive, independently checking M = 7 → 4. The full projection removes 1,964 real coefficients. This refutes extending 5,235 to the parity-conserving theory. The authors already limit the count accordingly.

**Numerical artifact.** As a deliberate diagnostic, replacing continuous hypercharge projection by six equally spaced phases admits q divisible by six. This gives six spurious linear scalar terms from the three charged singlet sleptons and their conjugates. I checked that 25 phases give zero linear terms. Since |q| ≤ 24 at degree ≤ 4, 25 phases also suffice for exact charge selection throughout this calculation. The main calculation uses exact integer charges. This artifact belongs to the diagnostic, with no evidence of it in the source.

## Reproduction

I ran the following Python 3 code using only the standard library. Each weight ends with the R-parity bit. The two printed sector counts add to the unrestricted result. The diagnostic prints the number of linear terms for 6 and 25 phases.

```python
from collections import Counter

z = (0,0,0,0,0)
def add(u,v):
    a,b,c,d,p = u
    x,y,w,q,r = v
    return a+x,b+y,c+w,d+q,p^r

def powers(V,n):
    D = [Counter({z:1})] + [Counter() for _ in range(n)]
    for v in V:
        for j in range(1,n+1):
            for w,m in D[j-1].items():
                D[j][add(w,v)] += m
    return D

roots = [(1,-1,0,0,0),(2,1,0,0,0),(1,2,0,0,0),(0,0,2,0,0)]
W = Counter({z:1})
for r in roots:
    for w,m in list(W.items()):
        W[add(w,r)] -= m

def sing(C,p):
    return sum(m*C[a,b,c,q,p] for (a,b,c,q,_),m in W.items())

one = [(0,0)]
tri = [(1,0),(0,1),(-1,-1)]
bar = [(-a,-b) for a,b in tri]
octet = [(a-x,b-y) for a,b in tri for x,y in tri]
octet.remove((0,0))
def rep(C,d,q,p):
    return [(a,b,c,q,p) for a,b in C for c in range(1-d,d,2)]

f = 3*(rep(tri,2,1,0)+rep(bar,1,-4,0)+rep(bar,1,2,0)
       +rep(one,2,-3,0)+rep(one,1,6,0))
h = rep(one,2,3,0)
def count(mssm):
    F,S = f[:],h[:]
    if mssm:
        S += rep(one,2,-3,0)
        F += [add(w,(0,0,0,0,1)) for w in S]
        S += [add(w,(0,0,0,0,1)) for w in f]
        F += rep(octet,1,0,1)+rep(one,3,0,1)+rep(one,1,0,1)
    S += [(-a,-b,-c,-q,p) for a,b,c,q,p in S]
    V = powers(S,4)
    M = powers(F,2)[2]
    Y = Counter()
    for w,m in M.items():
        for v in S:
            Y[add(w,v)] += m
    from math import comb
    assert [sum(U.values()) for U in V] == [comb(len(S)+j-1,j) for j in range(5)]
    assert sum(M.values()) == comb(len(F)+1,2)
    assert sum(Y.values()) == len(S)*comb(len(F)+1,2)
    print(len(F),len(S))
    for n in (6,25):
        alias = Counter()
        for a,b,c,q,p in S:
            alias[a,b,c,q%n,p] += 1
        print(n, sum(sing(alias,p) for p in (0,1)))
    for p in (0,1):
        A = [sing(C,p) for C in V[1:]]
        B,D = sing(M,p),sing(Y,p)
        print(mssm,p,A,B,D,sum(A)+2*(B+D)+5*(1-p))
count(False)
count(True)
```

**Limits.** No synthetic measurements were used. The extra symmetry and coarse phase grid are my tests. I did not independently inspect the atlas database record or its software, count physical parameters after field redefinitions, or test other entries. This checks the published number for the stated component inventory. I find no source discrepancy in that number.
