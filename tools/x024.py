"""Exact local replay of the X024 mapping in Phys. Rev. D 97, 036001, §V.

This exercises the split of z78 only. No QED integral or Rattle proof runs.
"""
import json
from fractions import Fraction
from itertools import product


SOURCE = "https://doi.org/10.1103/PhysRevD.97.036001"


def unit(value):
    if type(value) not in (int, Fraction) or not 0 <= value <= 1:
        raise ValueError("Use an integer or Fraction in [0, 1]")
    return Fraction(value)


def corrected(z78, q11):
    total, q = unit(z78), unit(q11)
    z7 = total * q
    return z7, total - z7


def halved(z78, q11):
    """Recreate the reported omission of q(11) at the same interface."""
    total = unit(z78)
    unit(q11)
    return total / 2, total / 2


def evaluate(z78, q11, pair):
    """Check the output without calling either implementation or dividing."""
    total, q = unit(z78), unit(q11)
    z7, z8 = pair
    if any(type(v) not in (int, Fraction) for v in (z7, z8)):
        raise ValueError("Outputs must be exact rationals")
    conserved = z7 >= 0 and z8 >= 0 and z7 + z8 == total
    return {
        "z7": str(z7),
        "z8": str(z8),
        "conserved": conserved,
        "contract": conserved and (1 - q) * z7 == q * z8,
    }


def example(z78, q11):
    return {
        "z78": str(z78),
        "q11": str(q11),
        "corrected": evaluate(z78, q11, corrected(z78, q11)),
        "halved": evaluate(z78, q11, halved(z78, q11)),
    }


def check():
    grid = [Fraction(i, 16) for i in range(17)]
    rejected = weak_rejected = 0
    for total, q in product(grid, repeat=2):
        case = example(total, q)
        if not case["corrected"]["contract"]:
            raise AssertionError(case)
        if case["halved"]["contract"] != (total == 0 or q == Fraction(1, 2)):
            raise AssertionError(case)
        weak_rejected += int(not case["halved"]["conserved"])
        rejected += int(not case["halved"]["contract"])
    return {
        "source": SOURCE,
        "locator": "Section V, pp. 036001-13 to 036001-14",
        "scope": "Local rational split only. No g-2 calculation or Rattle proof.",
        "grid": "z78=i/16, q11=j/16 for i,j in 0..16",
        "ordered_pairs": len(grid) ** 2,
        "halved_rejected_by_conservation": weak_rejected,
        "halved_rejected_by_contract": rejected,
        "coincidences": len(grid) ** 2 - rejected,
        "counterexample": example(Fraction(1, 2), Fraction(1, 4)),
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
