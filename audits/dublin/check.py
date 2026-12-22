"""Dublin 432, 1976–1979. Exact, offline checks of the two-year step and OLS slope.

See README.md for source attribution, units and the synthetic shift experiment.
"""
import argparse
import csv
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import re


YEARS = (1976, 1977, 1978, 1979)
RLR = (6901, 6952, 6913, 6923)  # PSMSL annual MTL, mm, N and 010
OFFSETS = (4815, 4815, 4577, 4577)  # PSMSL station 432 datum diagram, mm

# PSMSL Dublin 432, database extract 17 Dec 2026, Holgate et al. (2013).
# https://psmsl.org/data/obtaining/stations/432.php
# Shoari Nejad et al. (2021), https://doi.org/10.5281/zenodo.6338475
# Four annual rows excerpted, units converted for comparison.
# Archive licence https://creativecommons.org/licenses/by/4.0/
# Columns are MTL, MHW, MLW in mm LAT, followed by reconstructed MSL in m ODM.
ARCHIVE = (
    ("2324.5", "3777", "872", "-0.222969952"),
    ("2375.5", "3838", "913", "-0.18056204"),
    ("2336.5", "3803", "870", "-0.223571939"),
    ("2345", "3812", "878", "-0.221295818"),
)
TIDES = "port_authority_annual_dublin_mtl_mhw_mlw_1938_to_2001.csv"
SEA = "a_newly_reconciled_Dublin_msl_1938_to_2016.csv"


def verify_sources(directory):
    """Check target years by label. PSMSL may add unrelated years."""
    for name, digest, expected in (
        ("432.rlrdata", None, [(str(h), "N", "010") for h in RLR]),
        (TIDES, "faac7b6429b53207b2c407e6efe3e28ef8e5402b565013c322b10198f9cbcc0f",
         [row[:3] for row in ARCHIVE]),
        (SEA, "3bd4a0bb2969cf5e215458a65ea443bcf03e570c5869e56692137283fc1caf88",
         [row[3:] for row in ARCHIVE]),
    ):
        raw = (directory / name).read_bytes()
        if digest and sha256(raw).hexdigest() != digest:
            raise ValueError(f"{name} differs from the archived bytes")
        rows = csv.reader(raw.decode("utf-8-sig").splitlines(), delimiter="," if digest else ";")
        if digest:
            next(rows)  # Both archived CSV headers are covered by their digests.
        found = {}
        for year, *fields in rows:
            y = int(year)
            if y in YEARS:
                if y in found:
                    raise ValueError(f"{name} repeats {y}")
                found[y] = tuple(v.strip() for v in fields)
        if found != dict(zip(YEARS, expected, strict=True)):
            raise ValueError(f"{name} has missing or changed values or flags in 1976–1979")


def stats(heights):
    """Equal-weight OLS with an intercept via all six pairwise differences."""
    pairs = combinations(zip(YEARS, heights, strict=True), 2)
    cross = spread = 0
    for (i, a), (j, b) in pairs:
        cross += (j - i) * (b - a)
        spread += (j - i) ** 2
    return heights[2] - heights[1], Fraction(cross, spread)


def corrected(mixed, shift):
    return tuple(h - shift if year >= 1978 else h for year, h in zip(YEARS, mixed, strict=True))


def audit(shift):
    mixed = tuple(h - c for h, c in zip(RLR, OFFSETS))
    twice = tuple(h + c for h, c in zip(RLR, OFFSETS))
    mtl = tuple(Fraction(int(high) + int(low), 2) for _, high, low, _ in ARCHIVE)
    odm = tuple(h - 2599 for h in mtl)
    msl = tuple(Fraction(row[3]) * 1000 for row in ARCHIVE)
    if mtl != tuple(Fraction(row[0]) for row in ARCHIVE):
        raise ValueError("Mean high and low water do not reproduce mean tide level")
    if tuple(h + 4815 for h in corrected(mixed, 238)) != RLR:
        raise ValueError("The two datum corrections disagree")

    results = {name: stats(values) for name, values in (
        ("mixed", mixed), ("rlr", RLR), ("twice", twice),
        ("mtl_lat", mtl), ("mtl_odm", odm), ("msl_odm", msl),
        ("shifted", corrected(mixed, shift)),
    )}
    for name, step, slope in (
        ("mixed", 199, "97.9"), ("rlr", -39, "2.7"), ("twice", -277, "-92.5"),
        ("mtl_lat", -39, "2.25"), ("mtl_odm", -39, "2.25"),
        ("msl_odm", "-43.009899", "-3.7987497"),
    ):
        if results[name] != (Fraction(step), Fraction(slope)):
            raise ValueError(f"Unexpected change or slope for {name}")

    # The post-1977 indicator has unit step and slope 2/5. Check both zero crossings.
    sensitivity = stats((0, 0, 1, 1))
    if sensitivity != (1, Fraction(2, 5)):
        raise ValueError("Unexpected sensitivity to the datum step")
    lower = results["mixed"][0]
    upper = results["mixed"][1] / sensitivity[1]
    for s in (lower, upper, 230, 236, 238, 476, shift):
        delta, trend = stats(corrected(mixed, s))
        if (delta, trend) != (199 - s, (979 - 4 * s) / Fraction(10)):
            raise ValueError("Shift response differs from the analytic formula")
        if (delta < 0 < trend) != (lower < s < upper):
            raise ValueError("Unexpected sign at a boundary or test point")
    return results


def millimetres(value):
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", value):
        raise argparse.ArgumentTypeError("Use millimetres in decimal notation")
    return Fraction(value)


def display(value):
    value = Fraction(value)
    decimal = Decimal(value.numerator) / value.denominator
    return format(decimal, "f") if Fraction(decimal) == value else str(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="verify the three original files in this folder")
    parser.add_argument("--shift", type=millimetres, default=Fraction(238),
                        help="synthetic millimetres to subtract from 1978 and 1979 (default 238)")
    args = parser.parse_args()
    try:
        if args.source:
            verify_sources(args.source)
        results = audit(args.shift)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    print("series\tstep_mm\tslope_mm_per_year")
    for name, (step, slope) in results.items():
        print(name, display(step), display(slope), sep="\t")
    step, slope = results["shifted"]
    verdict = "yes" if step < 0 < slope else "no"
    print(f"shift_mm={display(args.shift)}\tfall_and_rise={verdict}")


if __name__ == "__main__":
    main()
