"""Issue #9. When can classical velocity addition approximate Einstein's rule?

In units of c, a = p/256 is the velocity of frame k relative to K and
b = q/256 is an object's velocity in k along the same axis and direction.
Both lie in [0, 1), so 1 + ab is positive. The reference below evaluates
the collinear formula in Einstein, On the Electrodynamics of Moving Bodies,
1920 English edition, §5. The finite grid and tolerance are our choices.

For E > 0, G = E(1 + ab), hence |G-E| / E = ab. The tolerance 1/1000
then gives 1000*p*q <= 65536, or p*q <= 65 for integer p and q. At the
origin we use the same absolute inequality as everywhere else, without
dividing by zero. The independent Fraction check does not use this shortcut.
"""
import json
from fractions import Fraction
from itertools import product


SOURCE = "https://en.wikisource.org/wiki/On_the_Electrodynamics_of_Moving_Bodies"


def reference(p, q):
    """Return exact G, E and the absolute inequality result on the u8 grid."""
    for coordinate in (p, q):
        if type(coordinate) is not int or not 0 <= coordinate <= 255:
            raise ValueError("Each velocity numerator must be an integer in [0, 255]")
    a, b = Fraction(p, 256), Fraction(q, 256)
    classical = a + b
    einstein = (a + b) / (1 + a * b)
    return classical, einstein, abs(classical - einstein) <= einstein / 1000


def example(p, q):
    classical, einstein, passes = reference(p, q)
    return {
        "p": p, "q": q, "product": p * q,
        "G_over_c": str(classical),
        "E_over_c": str(einstein),
        "relative_error": str(abs(classical - einstein) / einstein) if einstein else None,
        "within_tolerance": passes,
    }


def check():
    total = hits = false_positives = 0
    first = None
    for p, q in product(range(256), repeat=2):
        _, einstein, passes = reference(p, q)
        if not 0 <= einstein < 1:
            raise AssertionError(f"Reference speed outside [0, c) for {(p, q)}")
        if passes != (p * q <= 65):
            raise AssertionError(f"Integer rule differs from reference for {(p, q)}")
        total += 1
        hits += int(passes)
        if p * q <= 66 and not passes:
            false_positives += 1
            if first is None:
                first = example(p, q)
    if first is None:
        raise AssertionError("Expected a counterexample to the relaxed threshold")
    return {
        "scope": "Python Fraction comparison on a finite grid. No Rattle or AnTT execution.",
        "source": SOURCE,
        "locator": "1920 English edition, section 5, collinear addition",
        "grid": "a=p/256, b=q/256 in units of c, p and q in 0..255",
        "criterion": "|G-E| <= E/1000",
        "integer_rule": "p*q <= 65",
        "ordered_pairs": total,
        "hits_including_origin": hits,
        "outside_tolerance": total - hits,
        "origin": example(0, 0),
        "origin_note": "Both predictions are zero. Relative error is undefined.",
        "boundary_pass": example(1, 65),
        "relaxed_rule": "p*q <= 66",
        "false_positives": false_positives,
        "first_lexicographic_counterexample": first,
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
