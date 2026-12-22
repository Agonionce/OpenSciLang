"""Compare labelled measurements, optionally testing a deliberate error.

Python 3.11+, standard library only. Each CSV has one or more label columns
and one final numeric column. Use the quantity and unit as its heading.
"""
import argparse
import csv
from decimal import Context
from fractions import Fraction
from pathlib import Path
import re
import sys


class Mismatch(Exception):
    """Comparable data failed the numerical check or its negative control."""


def _number(value):
    try:
        if type(value) in (int, float, Fraction):
            return Fraction(value)  # Preserve the exact binary value of a float.
        # Bound the exponent before Fraction expands a short string like 1e999999999.
        if isinstance(value, str) and len(value) <= 4096:
            token = value.strip()
            if re.fullmatch(r"[+-]?(?:\d+/\d+|(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,4})?)",
                            token, re.ASCII):
                return Fraction(token)
    except (ZeroDivisionError, OverflowError, ValueError):
        pass
    raise ValueError("expected a finite decimal or fraction with nonzero denominator")


def _display(x):
    # Keep diagnostics readable at strain-power scales and below float range.
    if max(x.numerator.bit_length(), x.denominator.bit_length()) <= 96:
        return str(x)
    # A caller's decimal traps must not mask a failed comparison.
    approx = Context(prec=17, traps=[]).divide(x.numerator, x.denominator)
    return f"~{approx:g}"


def _key(key):
    if not isinstance(key, tuple) or not key or not all(isinstance(s, str) and s.strip() for s in key):
        raise ValueError("a key must be a nonempty tuple of nonblank labels")
    return key


def _index(rows, name, expected=None):
    result = {}
    width = None
    try:
        iterator = iter(rows)
    except TypeError as exc:
        raise ValueError(f"{name}: expected labelled observations") from exc
    for row in iterator:
        try:
            key, value = row
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name}: expected a key and a value") from exc
        _key(key)
        if key in result:
            raise ValueError(f"{name}: duplicate key {key!r}")
        if expected is not None and key not in expected:
            raise ValueError(f"{name}: unexpected key {key!r}")
        if width is not None and len(key) != width:
            raise ValueError(f"{name}: inconsistent key length at {key!r}")
        width = len(key)
        try:
            result[key] = _number(value)
        except ValueError as exc:
            raise ValueError(f"{name} {key!r}: {exc}") from exc
    if not result:
        raise ValueError(f"{name}: no observations")
    if expected is not None and len(result) != len(expected):
        missing = next(key for key in expected if key not in result)
        raise ValueError(f"{name}: missing key {missing!r}")
    return result


def check(reference, actual, *, control=None, changed=(), swap=None, atol=0, rtol=0):
    """Return the number of labelled observations that passed.

    Each input yields (key, value) pairs. Keys are tuples of text labels.
    Compare exact rationals, using max(atol, rtol * abs(reference)) inclusively.
    A control must disagree at exactly the nonempty set of keys in changed.
    Alternatively, pass two keys in swap to exchange their actual values in
    memory. Both must then fall outside the same reference-based tolerances.
    Invalid inputs raise ValueError. Failed comparisons raise Mismatch.
    """
    absolute, relative = _number(atol), _number(rtol)
    if min(absolute, relative) < 0:
        raise ValueError("tolerances must be nonnegative")
    expected = _index(reference, "reference")
    observed = _index(actual, "actual", expected)
    try:
        changed = list(changed)
        if swap is not None:
            if control is not None or changed:
                raise ValueError("swap cannot be combined with a supplied control")
            changed = list(swap)
            if len(changed) != 2:
                raise ValueError("swap needs two keys")
    except TypeError as exc:
        raise ValueError("expected a sequence of control keys") from exc
    targets = set()
    for key in changed:
        if _key(key) not in expected or key in targets:
            raise ValueError(f"unknown or repeated control key {key!r}")
        targets.add(key)
    if swap is not None:
        a, b = changed
        negative = observed.copy()
        negative[a], negative[b] = observed[b], observed[a]
    elif (control is not None) != bool(targets):
        raise ValueError("supply a control and its changed keys together")
    else:
        negative = _index(control, "control", expected) if control is not None else None

    def compare(series, name, differences):
        for key, ref in expected.items():
            limit = max(absolute, relative * abs(ref))
            delta = abs(series[key] - ref)
            if (delta > limit) != (key in differences):
                reason = "unexpected difference" if delta > limit else "expected difference not detected"
                raise Mismatch(f"{name} {key!r}: {reason}, reference={_display(ref)}, "
                               f"observed={_display(series[key])}, error={_display(delta)}, "
                               f"tolerance={_display(limit)}")

    compare(observed, "actual", set())
    if negative is not None:
        compare(negative, "control", targets)
    return len(expected)


def _csv(path, header=None):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        columns = next(reader, [])
        if len(columns) < 2 or len(set(columns)) != len(columns) or not all(s.strip() for s in columns):
            raise ValueError(f"{path}: need distinct label and value headings")
        if header is not None and columns != header:
            raise ValueError(f"{path}: headings differ from reference")
        rows = []
        for row in reader:
            if len(row) != len(columns):
                raise ValueError(f"{path}, line {reader.line_num}: wrong number of fields")
            rows.append((tuple(row[:-1]), row[-1]))
    return columns, rows


class _Once(argparse.Action):
    """Don't silently replace a file or tolerance specified earlier."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"{option_string} may only be given once")
        setattr(namespace, self.dest, values)


def main():
    # Never let an option-like label (including clustered -hh) skip a comparison.
    help_only = sys.argv[1:] in (["-h"], ["--help"])
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False, add_help=help_only)
    parser.add_argument("reference", type=Path)
    parser.add_argument("actual", type=Path)
    parser.add_argument("--control", type=Path, action=_Once, help="deliberately incorrect result CSV")
    parser.add_argument("--changed", nargs="+", action="append", default=[], metavar="LABEL",
                        help="one complete key expected to fail in the control (repeat for each)")
    parser.add_argument("--swap", nargs="+", action="append", metavar="LABEL",
                        help="repeat twice to exchange two actual values instead of supplying a control")
    parser.add_argument("--atol", action=_Once, help="absolute tolerance in the value column's unit")
    parser.add_argument("--rtol", action=_Once, help="relative tolerance against the reference")
    args = parser.parse_args()
    try:
        header, reference = _csv(args.reference)
        _, actual = _csv(args.actual, header)
        control = _csv(args.control, header)[1] if args.control else None
        count = check(reference, actual, control=control, changed=map(tuple, args.changed),
                      swap=map(tuple, args.swap) if args.swap else None,
                      atol=0 if args.atol is None else args.atol,
                      rtol=0 if args.rtol is None else args.rtol)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    except Mismatch as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"Matched {count} observations for {header[-1]}.")
    if control is not None or args.swap:
        print(f"Control differences at exactly {len(args.swap or args.changed)} specified key(s).")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
