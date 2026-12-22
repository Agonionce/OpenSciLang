"""Recalculate witnesses and controls using exact arithmetic. No LLM required."""
from fractions import Fraction as F
from itertools import combinations
from math import comb


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def scan(states=((3, 7, 2), (2, 7, 3), (6, 5, 1), (1, 5, 6))):
    # Factorization in solutions.md gives both possible outer sums.
    readings = {True: [], False: []}
    for a, b, c in states:
        # Reversing every sign preserves the scan but violates the RMS domain.
        _check(a > 0 and b > 0 and c > 0, "RMS pressures must be positive")
        _check((a*a + b*b + c*c, 2*b*(a+c), 2*a*c) == (62, 70, 12), f"Bad harmonics: {(a, b, c)}")
        # theta = phi = pi/2, hence phases (0, pi, pi)
        readings[2*b*b > 62].append((a-b-c)**2)
        # theta = pi/2, phi = pi
        _check((a-c)**2 + b*b == 50, f"Phase-flip control failed: {(a, b, c)}")
    _check(readings[True] and readings[False], "Scan needs witnesses for both verdicts")
    gap = min(abs(x-y) for x in readings[True] for y in readings[False])
    _check(gap == 36 and 0 + F(gap, 2) == 36 - F(gap, 2), f"Unexpected verdict gap: {gap}")
    return readings


def switches():
    # Every ordered pair of three-element negative sets at m=1.
    sets = [set(s) for s in combinations(range(9), 3)]
    counts = [0]*4
    for first in sets:
        for second in sets:
            k = len(first & second)
            counts[k] += 1
            # Twice the Boltzmann weight at B, four times the weight at C.
            wb = [4 if i in first else 1 for i in range(9)]
            wc = [w*(4 if i in second else 1) for i, w in enumerate(wb)]
            _check(sum(wb) == 18, "Unexpected B partition weight sum")
            _check(F(sum(wc), 36) == F(3+k, 4), "Unexpected C/A partition ratio")
            _check(F(sum(wb[i] for i in second), sum(wb)) == F(1+k, 6), "Unexpected reset negative-work probability")
    _check(counts == [comb(9, 3)*comb(3, k)*comb(6, 3-k) for k in range(4)], "Unexpected overlap counts")
    return counts


def decay():
    def moments(sample):
        return [sum(w*q**n for w, q in sample) for n in range(6)]

    one = moments([(256, F(1, 2)), (256, F(1, 4))])
    two = moments([(64, F(1, 8)), (384, F(3, 8)), (64, F(5, 8))])
    _check(one[:5] == [512, 192, 80, 36, 17], "Two-rate moments do not match observed readings")
    # Coefficients of (8 q^2 - 6 q + 1)^2 in ascending order.
    _check(sum(x*y for x, y in zip(one, [1, -12, 52, -96, 64])) == 0, "Polynomial witness integral is nonzero")
    _check(one[:4] == two[:4] and one[5] != two[5], "Four-reading controls failed to match and diverge")
    return [str(x) for x in one], [str(x) for x in two]


if __name__ == "__main__":
    print("Quadrature readings by verdict", scan())
    print("m=1 assignment counts for overlap 0, 1, 2, 3", switches())
    print("Two brightness sequences", decay())
