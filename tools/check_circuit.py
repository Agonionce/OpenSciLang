"""Finite arithmetic checks for a Python reference model, independent of Rattle.

Run from the repository root with python tools/check_circuit.py [--exhaustive].
These checks do not execute the kernel or establish a physical law.
"""
import argparse
import json
from itertools import product
from time import perf_counter


def unsigned(x, bits):
    if type(x) is not int or not 0 <= x < (1 << bits):
        raise ValueError(f"{x!r} is outside u{bits}")
    return x


def series(r1, r2):
    return unsigned(r1, 8) + unsigned(r2, 8)


def voltage(i, r):
    return unsigned(i, 8) * unsigned(r, 16)


def circuit(i, r1, r2):
    return voltage(i, series(r1, r2))


def first_bad_sum():
    """Find the lexicographically first voltage error if the sum wraps to u8."""
    for i, r1, r2 in product(range(256), repeat=3):
        expected = i * r1 + i * r2
        wrong = i * ((r1 + r2) % 256)
        if expected != wrong:
            return {"inputs": [i, r1, r2], "expected_V": expected, "mutant_V": wrong}
    raise AssertionError("Failed to detect premature narrowing")


def check(exhaustive=False):
    # The independent voltage primitive permits a wider input than series returns.
    if voltage(255, 65535) != 16711425 or voltage(0, 65535) != 0 or voltage(255, 0) != 0:
        raise AssertionError("voltage boundary mismatch")
    domain = range(256) if exhaustive else (0, 1, 2, 3, 4, 127, 128, 254, 255)
    count = 0
    maximum = 0
    for i, r1, r2 in product(domain, repeat=3):
        actual = circuit(i, r1, r2)
        split = i * r1 + i * r2
        if actual != split or not 0 <= actual <= 130050:
            raise AssertionError((i, r1, r2, actual, split))
        count += 1
        if actual > maximum:
            maximum = actual
    if maximum != 130050 or count != len(domain) ** 3:
        raise AssertionError("Incomplete circuit coverage")
    return {
        "scope": "Python arithmetic only. No Rattle or AnTT execution.",
        "mode": "exhaustive" if exhaustive else "sample",
        "circuit_triples": count,
        "max_voltage_V": maximum,
        "u8_sum_mutant": first_bad_sum(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exhaustive", action="store_true", help="Check all 256^3 circuit inputs")
    args = parser.parse_args()
    start = perf_counter()
    result = check(args.exhaustive)
    result["elapsed_seconds"] = round(perf_counter() - start, 3)
    print(json.dumps(result, indent=2))
