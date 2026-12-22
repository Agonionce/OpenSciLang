"""Exact 2×2 contrasts for published decimal replicates (standard library only).

Each input string is one published observation, in a common unit. Half of
its last printed place gives a conditional rounding bound, not a CI.
Within cells, runs are equally weighted; pooling weights both strata equally.
For signed lists on the command line, put -- before the four cells.
"""
import argparse
from dataclasses import dataclass
from fractions import Fraction
import re


_DECIMAL = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")


@dataclass(frozen=True)
class Estimate:
    center: Fraction
    display_radius: Fraction

    @property
    def display_bounds(self):
        return self.center - self.display_radius, self.center + self.display_radius


@dataclass(frozen=True)
class Contrasts:
    low: Estimate
    high: Estimate
    interaction: Estimate
    equal_stratum_pool: Estimate


def _cell(values):
    if values is None or isinstance(values, str):
        raise ValueError("a cell must be a nonempty iterable of decimal texts")
    total = radius = Fraction()
    n = 0
    for value in values:
        if not isinstance(value, str) or not _DECIMAL.fullmatch(value):
            raise ValueError("use finite decimal text, retaining printed digits")
        total += Fraction(value)
        radius += Fraction(1, 2 * 10 ** len(value.partition(".")[2]))
        n += 1
    if not n:
        raise ValueError("empty cell")
    return Estimate(total / n, radius / n)


def printed_estimate(text):
    """Return the exact center and half a unit in the last printed place."""
    return _cell((text,))


def _difference(after, before):
    return Estimate(after.center - before.center, after.display_radius + before.display_radius)


def contrast_2x2(low_before, low_after, high_before, high_after):
    """Return after−before by stratum, high−low, and (high+low)/2."""
    low = _difference(_cell(low_after), _cell(low_before))
    high = _difference(_cell(high_after), _cell(high_before))
    pool = Estimate((high.center + low.center) / 2, (high.display_radius + low.display_radius) / 2)
    return Contrasts(low, high, _difference(high, low), pool)


# MDPI Applied Sciences 11(19), 8927, Table 3, discs 10/11/16/17, in N.
SOIL_DRAG_N = (
    ("7.5", "7.3", "7.2"), ("7.4", "7.8", "8"),
    ("9.5", "9.3", "9.2"), ("7.9", "8.1", "8.5"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cells", nargs="*", help="four comma-separated cells; default: soil-drag example in N")
    args = parser.parse_args()
    if args.cells and len(args.cells) != 4:
        parser.error("supply low-before, low-after, high-before, high-after")
    try:
        report = contrast_2x2(*(tuple(cell.split(",")) for cell in args.cells)) if args.cells else contrast_2x2(*SOIL_DRAG_N)
    except ValueError as error:
        parser.error(str(error))
    for label in ("low", "high", "interaction", "equal_stratum_pool"):
        estimate = getattr(report, label)
        lower, upper = estimate.display_bounds
        print(f"{label}: {estimate.center}; display-only [{lower}, {upper}]")


if __name__ == "__main__":
    main()
