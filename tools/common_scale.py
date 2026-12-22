"""Check whether all printed rows admit one positive scale B.

Each value and factor can vary independently within half its last printed
place, including both endpoints. Only B is shared. This display check does
not model paired observations or shared measurement errors.
"""
import argparse
from dataclasses import dataclass
from fractions import Fraction
import re
import sys

if __package__:
    from .factorial_contrast import printed_estimate
else:
    from factorial_contrast import printed_estimate


@dataclass(frozen=True)
class ScaleResult:
    lower: Fraction
    upper: Fraction
    lower_row: str
    upper_row: str

    @property
    def compatible(self):
        return self.lower <= self.upper


def _bands(rows, percent, multiplier):
    if type(percent) is not bool:
        raise ValueError("percent must be a boolean")
    if type(multiplier) not in (int, Fraction) or multiplier <= 0:
        raise ValueError("multiplier must be a positive int or Fraction")
    try:
        iterator = iter(rows)
    except TypeError as exc:
        raise ValueError("expected an iterable of rows") from exc

    seen = set()
    for row in iterator:
        if not isinstance(row, (tuple, list)) or len(row) != 3:
            raise ValueError("expected (label, value, factor) rows")
        label, value, factor = row
        if not isinstance(label, str) or not label.isprintable() or not label.strip() or label in seen:
            raise ValueError("row labels must be printable, nonblank and unique")
        seen.add(label)

        v_lo, v_hi = printed_estimate(value).display_bounds
        f_lo, f_hi = printed_estimate(factor).display_bounds
        if percent:
            f_lo, f_hi = 1 + f_lo / 100, 1 + f_hi / 100
        if v_lo <= 0 or f_lo <= 0:
            raise ValueError(f"{label}: value and effective factor must stay positive")

        yield label, multiplier * v_lo / f_hi, multiplier * v_hi / f_lo
    if not seen:
        raise ValueError("at least one row is required")


def _intersection(bands):
    lower = upper = None
    for label, lo, hi in bands:
        if lower is None or lo > lower:
            lower, lower_row = lo, label
        if upper is None or hi < upper:
            upper, upper_row = hi, label

    return ScaleResult(lower, upper, lower_row, upper_row)


def common_scale(rows, *, percent=False, multiplier=1):
    """Intersect B = multiplier * value / factor for (label, value, factor) rows.

    Retain decimal text, including trailing zeros. With percent=True the
    effective factor is 1 + factor/100. Tied bounds keep the first label.
    """
    return _intersection(_bands(rows, percent, multiplier))


@dataclass(frozen=True)
class ScaleGroup(ScaleResult):
    members: tuple[str, ...]


def largest_common_scales(rows, *, percent=False, multiplier=1):
    """Return all largest subsets admitting a common scale, in scale order.

    Bounds are closed. Groups may overlap. Neither inclusion nor exclusion
    identifies which measurements are correct.
    """
    bands = list(_bands(rows, percent, multiplier))
    events = []
    for i, (_, lo, hi) in enumerate(bands):
        events.extend(((lo, 0, i), (hi, 1, i)))
    # A maximum overlap starts at a lower bound. Count arrivals before
    # departures at the same value so that a single shared point counts.
    events.sort()
    depth = peak = 0
    for _, end, _ in events:
        depth += -1 if end else 1
        peak = max(peak, depth)

    active = set()
    groups = []
    for _, end, i in events:
        if end:
            active.remove(i)
            continue
        active.add(i)
        if len(active) == peak:
            subset = [bands[j] for j in sorted(active)]
            s = _intersection(subset)
            groups.append(ScaleGroup(s.lower, s.upper, s.lower_row, s.upper_row,
                                     tuple(row[0] for row in subset)))
    return tuple(groups)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--percent", action="store_true", help="use 1 + FACTOR/100")
    parser.add_argument("--multiplier", default="1", help="scale VALUE by a positive integer or fraction")
    parser.add_argument("--row", nargs=3, action="append", required=True,
                        metavar=("LABEL", "VALUE", "FACTOR"))
    args = parser.parse_args()
    if not re.fullmatch(r"[+]?[0-9]+(?:/[0-9]+)?", args.multiplier):
        parser.error("expected an integer or fraction for --multiplier")
    try:
        result = common_scale(args.row, percent=args.percent, multiplier=Fraction(args.multiplier))
        status = "compatible" if result.compatible else "incompatible"
        output = (f"{status}\n"
                  f"lower: {result.lower} ({result.lower_row})\n"
                  f"upper: {result.upper} ({result.upper_row})")
    except (ValueError, ZeroDivisionError) as exc:
        parser.error(str(exc))
    print(output)


if __name__ == "__main__":
    main()
