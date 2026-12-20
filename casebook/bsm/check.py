"""Recount real coefficients before field redefinitions. Python 3.11+, offline.

Costa, Evans & Tan, arXiv:2612.27739v1, Tables 1–2 and §§3.1, 3.5.
Martin, arXiv:hep-ph/9709356v7, Tables 1.1–1.2 and Eq. (6.2.5).
Only three generations match the source inventories. Other choices are synthetic.
"""
import argparse
from collections import Counter
from itertools import permutations
from math import comb

# Characters map (x,y,u,q,p) to multiplicity. Color uses diag(X,Y,1/(XY)),
# weak isospin uses diag(U,1/U), q = 6 times hypercharge and p is parity mod 2.
COLORS = {1: [(0, 0)], 3: [(1, 0), (0, 1), (-1, -1)]}
COLORS[-3] = [(-x, -y) for x, y in COLORS[3]]
COLORS[8] = [(0, 0)] * 2 + [(x-i, y-j) for (x, y), (i, j) in permutations(COLORS[3], 2)]


def field(color, weak, q, parity=0):
    return Counter((x, y, u, q, parity) for x, y in COLORS[color] for u in range(1-weak, weak, 2))


def matter(generations, parity):
    # Q, u^c, d^c, L, e^c in left-handed notation.
    reps = [(3, 2, 1), (-3, 1, -4), (-3, 1, 2), (1, 2, -3), (1, 1, 6)]
    return sum((field(*rep, parity) for rep in reps * generations), Counter())


def multiply(a, b, k=1):
    """Character product a(g) b(g^k), including the parity factor."""
    result = Counter()
    for (x, y, u, q, p), m in a.items():
        for (i, j, v, r, h), n in b.items():
            result[x+k*i, y+k*j, u+k*v, q+k*r, (p+k*h) % 2] += m*n
    return result


def symmetric(rep, degree):
    # Newton recurrence from the logarithmic derivative of 1/det(1-t*g).
    # n * Sym^n(g) = sum_{k=1}^n Sym^(n-k)(g) * trace(g^k) on characters.
    powers = [Counter({(0, 0, 0, 0, 0): 1})]
    for n in range(1, degree+1):
        numerator = Counter()
        for k in range(1, n+1):
            numerator.update(multiply(powers[n-k], rep, k))
        if any(m % n for m in numerator.values()):
            raise ArithmeticError(f"Nonintegral multiplicity at degree {n}")
        powers.append(Counter({w: m//n for w, m in numerator.items()}))
        if powers[-1].total() != comb(rep.total()+n-1, n):
            raise ArithmeticError(f"Wrong symmetric power dimension at degree {n}")
    return powers[1:]


def singlets(character, even=False):
    # The Weyl alternating sum selects the trivial representation. For color
    # use rho - w(rho), rho = (1,0,-1). For SU(2) subtract weight 2 from 0.
    # Keep exactly q = 0. With the additional symmetry, also require p = 0.
    result = 0
    for a, b, c in permutations((1, 0, -1)):
        sign = (a-b)*(a-c)*(b-c)//2
        x, y, z = 1-a, -b, -1-c
        for p in ((0,) if even else (0, 1)):
            result += sign * (character[x-z, y-z, 0, 0, p] - character[x-z, y-z, 2, 0, p])
    return result


def count(kind, generations):
    """Return [V1,V2,V3,V4,M,Y,gauge] for all couplings and the even subset."""
    if kind not in ("sm", "doublet", "mssm") or type(generations) is not int or not 1 <= generations <= 4:
        raise ValueError("Choose sm, doublet or mssm and an integer generation count from 1 to 4")
    fermions = matter(generations, 0)
    scalars = field(1, 2, 3)
    if kind == "doublet":
        scalars += field(1, 2, 3, 1)  # Only H2 is odd.
    elif kind == "mssm":
        # R parity alone. No supersymmetric coupling relations.
        scalars += field(1, 2, -3) + matter(generations, 1)
        fermions += field(1, 2, 3, 1) + field(1, 2, -3, 1)
        fermions += field(8, 1, 0, 1) + field(1, 3, 0, 1) + field(1, 1, 0, 1)
    # Complexify the real scalar space. The Weyl pair is symmetric because
    # exchanging spinor indices and exchanging fermions each gives a minus.
    scalars += Counter({(-x, -y, -u, -q, p): m for (x, y, u, q, p), m in scalars.items()})
    mass = symmetric(fermions, 2)[1]
    terms = symmetric(scalars, 4) + [mass, multiply(mass, scalars)]
    # Three kinetic coefficients and the two non-Abelian theta terms.
    return {part: [singlets(term, even) for term in terms] + [5]
            for part, even in (("all", False), ("even", True))}


def total(row):
    return sum(row[:4]) + 2 * (row[4] + row[5]) + row[6]  # M and Y are complex.


# Frozen three-generation first answers, including each agent's extra symmetry.
EXPECTED = {
    "sm": ((0, 1, 0, 1, 0, 27, 5, 61),) * 2,
    "doublet": ((0, 4, 0, 10, 0, 54, 5, 127), (0, 2, 0, 6, 0, 27, 5, 67)),
    "mssm": ((0, 61, 348, 3885, 7, 461, 5, 5235), (0, 49, 108, 2689, 4, 206, 5, 3271)),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generations", type=int, choices=range(1, 5), default=3)
    n = parser.parse_args().generations
    print(f"Generations: {n}", "(source inventory)" if n == 3 else "(synthetic variation)")
    print("Inventory  Part V1 V2 V3 V4 M Y Gauge => Real total")
    for kind, expected in EXPECTED.items():
        rows = count(kind, n)
        for part, reference in zip(("all", "even"), expected, strict=True):
            row = rows[part]
            result = total(row)
            if n == 3 and (*row, result) != reference:
                raise ValueError(f"{kind} {part} disagrees with the first answer: {row} => {result}")
            print(f"{kind:10} {part:4}", *row, "=>", result)
    print("Even: SM unchanged, only H2 odd for doublet, R parity only for MSSM fields.")


if __name__ == "__main__":
    main()
