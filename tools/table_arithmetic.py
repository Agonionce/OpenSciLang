"""Exact rounding-interval checks for published numeric tables (stdlib only).

Each decimal string retains its printed precision and represents the closed
interval [center - half_ulp, center + half_ulp], endpoints included. These
display-precision checks test arithmetic compatibility only; they do not model
statistical confidence intervals or establish why a printed table disagrees.
"""
import argparse
from dataclasses import dataclass
from fractions import Fraction
import json
import re
import sys

try:
    if __package__:
        from .factorial_contrast import printed_estimate as _printed_estimate
    else:
        from factorial_contrast import printed_estimate as _printed_estimate
except ImportError:
    _printed_estimate = None

_DECIMAL = re.compile(r"[+-]?[0-9]+(?:\.[0-9]+)?")
_FRACTION_TEXT = re.compile(r"[+]?[0-9]+(?:/[0-9]+)?")


def _validate_label(label, seen):
    if not isinstance(label, str) or not label.isprintable() or not label.strip() or label in seen:
        raise ValueError("labels must be printable, nonblank and unique")
    seen.add(label)


def _interval(text):
    if _printed_estimate is not None:
        return _printed_estimate(text).display_bounds
    if not isinstance(text, str) or not _DECIMAL.fullmatch(text):
        raise ValueError("use finite decimal text, retaining printed digits")
    center = Fraction(text)
    radius = Fraction(1, 2 * 10 ** len(text.partition(".")[2]))
    return center - radius, center + radius


@dataclass(frozen=True)
class SummaryResult:
    mode: str
    count: int
    reported_lower: Fraction
    reported_upper: Fraction
    reachable_lower: Fraction
    reachable_upper: Fraction
    overlap_lower: Fraction
    overlap_upper: Fraction
    gap: Fraction
    witness: tuple[Fraction, ...] | None

    @property
    def compatible(self):
        return self.overlap_lower <= self.overlap_upper


def check_summary(values, reported, *, mode="mean", weights=None):
    """Test whether printed entries can round to a printed sum or (weighted) mean.

    `values` is a nonempty iterable of fixed decimal strings. `mode` is one of
    "sum", "mean", or "weighted_mean". For "weighted_mean", `weights` must be a
    matching iterable of positive int or Fraction values.
    """
    if mode not in ("sum", "mean", "weighted_mean"):
        raise ValueError("mode must be 'sum', 'mean', or 'weighted_mean'")
    if values is None or isinstance(values, str):
        raise ValueError("values must be a nonempty iterable of decimal texts")
    try:
        items = list(values)
    except TypeError as exc:
        raise ValueError("values must be a nonempty iterable of decimal texts") from exc
    if not items:
        raise ValueError("at least one entry is required")

    bounds = [_interval(v) for v in items]
    rep_lo, rep_hi = _interval(reported)

    if mode == "weighted_mean":
        if weights is None or isinstance(weights, str):
            raise ValueError("weighted_mean requires an iterable of positive weights")
        try:
            w_list = list(weights)
        except TypeError as exc:
            raise ValueError("weighted_mean requires an iterable of positive weights") from exc
        if len(w_list) != len(bounds):
            raise ValueError("weights length must match values length")
        for w in w_list:
            if type(w) not in (int, Fraction) or w <= 0:
                raise ValueError("weights must be positive int or Fraction values")
        w_sum = sum(w_list, Fraction())
        coeffs = [Fraction(w, w_sum) for w in w_list]
    else:
        if weights is not None:
            raise ValueError("weights are only allowed when mode='weighted_mean'")
        denom = len(bounds) if mode == "mean" else 1
        coeffs = [Fraction(1, denom)] * len(bounds)

    reach_lo = sum(c * lo for c, (lo, _) in zip(coeffs, bounds, strict=True))
    reach_hi = sum(c * hi for c, (_, hi) in zip(coeffs, bounds, strict=True))
    ov_lo = max(reach_lo, rep_lo)
    ov_hi = min(reach_hi, rep_hi)

    if ov_lo <= ov_hi:
        gap = Fraction(0)
        target = (ov_lo + ov_hi) / 2
        if reach_hi == reach_lo:
            lam = Fraction(0)
        else:
            lam = (target - reach_lo) / (reach_hi - reach_lo)
        witness = tuple(lo + lam * (hi - lo) for lo, hi in bounds)
    else:
        gap = ov_lo - ov_hi
        witness = None

    return SummaryResult(
        mode=mode,
        count=len(bounds),
        reported_lower=rep_lo,
        reported_upper=rep_hi,
        reachable_lower=reach_lo,
        reachable_upper=reach_hi,
        overlap_lower=ov_lo,
        overlap_upper=ov_hi,
        gap=gap,
        witness=witness,
    )


@dataclass(frozen=True)
class OffsetResult:
    lower: Fraction
    upper: Fraction
    lower_row: str
    upper_row: str

    @property
    def compatible(self):
        return self.lower <= self.upper


@dataclass(frozen=True)
class OffsetGroup(OffsetResult):
    members: tuple[str, ...]


def _offset_bands(rows):
    try:
        iterator = iter(rows)
    except TypeError as exc:
        raise ValueError("expected an iterable of (label, reference, candidate) rows") from exc
    seen = set()
    for row in iterator:
        if not isinstance(row, (tuple, list)) or len(row) != 3:
            raise ValueError("expected (label, reference, candidate) rows")
        label, ref_text, cand_text = row
        _validate_label(label, seen)
        r_lo, r_hi = _interval(ref_text)
        c_lo, c_hi = _interval(cand_text)
        yield label, c_lo - r_hi, c_hi - r_lo
    if not seen:
        raise ValueError("at least one row is required")


def _intersect_bands(bands):
    lower = upper = None
    lower_row = upper_row = ""
    for label, lo, hi in bands:
        if lower is None or lo > lower:
            lower, lower_row = lo, label
        if upper is None or hi < upper:
            upper, upper_row = hi, label
    return OffsetResult(lower, upper, lower_row, upper_row)


def check_constant_offset(rows):
    """Test whether every (label, reference, candidate) row admits one additive shift."""
    return _intersect_bands(_offset_bands(rows))


def largest_constant_offsets(rows):
    """Return all largest subsets admitting a shared constant additive shift."""
    bands = list(_offset_bands(rows))
    events = []
    for i, (_, lo, hi) in enumerate(bands):
        events.extend(((lo, 0, i), (hi, 1, i)))
    events.sort()
    depth = peak = 0
    for _, end, _ in events:
        depth += -1 if end else 1
        if depth > peak:
            peak = depth

    active = set()
    groups = []
    for _, end, i in events:
        if end:
            active.remove(i)
            continue
        active.add(i)
        if len(active) == peak:
            subset = [bands[j] for j in sorted(active)]
            inter = _intersect_bands(subset)
            groups.append(
                OffsetGroup(
                    inter.lower,
                    inter.upper,
                    inter.lower_row,
                    inter.upper_row,
                    tuple(item[0] for item in subset),
                )
            )
    return tuple(groups)


@dataclass(frozen=True)
class BaselineCellCheck:
    label: str
    compatible: bool
    direction: str
    gap: Fraction
    rank_flip: bool | None


@dataclass(frozen=True)
class BaselineComparison:
    higher_is_better: bool
    cells: tuple[BaselineCellCheck, ...]
    discrepant_labels: tuple[str, ...]
    rank_flip_labels: tuple[str, ...]

    @property
    def all_compatible(self):
        return not self.discrepant_labels


def compare_baseline_rows(rows, *, higher_is_better=True):
    """Compare published vs. reproduced baseline cells under exact display bounds.

    Each row is either (label, published, reproduced) or
    (label, published, reproduced, proposed). When `proposed` is supplied (not None),
    `rank_flip` is True iff the published baseline strictly beat `proposed` while
    the reproduced baseline strictly loses to `proposed` (under `higher_is_better`).
    """
    if type(higher_is_better) is not bool:
        raise ValueError("higher_is_better must be a boolean")
    try:
        iterator = iter(rows)
    except TypeError as exc:
        raise ValueError("expected an iterable of baseline rows") from exc

    seen = set()
    cells = []
    discrepant = []
    rank_flips = []
    for row in iterator:
        if not isinstance(row, (tuple, list)) or len(row) not in (3, 4):
            raise ValueError("expected (label, published, reproduced[, proposed]) rows")
        label = row[0]
        pub_text, rep_text = row[1], row[2]
        prop_text = row[3] if len(row) == 4 else None
        _validate_label(label, seen)
        p_lo, p_hi = _interval(pub_text)
        r_lo, r_hi = _interval(rep_text)
        if max(p_lo, r_lo) <= min(p_hi, r_hi):
            compat = True
            direction = "match"
            gap = Fraction(0)
        elif r_hi < p_lo:
            compat = False
            direction = "lowered"
            gap = p_lo - r_hi
        else:
            compat = False
            direction = "raised"
            gap = r_lo - p_hi

        if prop_text is None:
            flipped = None
        else:
            q_lo, q_hi = _interval(prop_text)
            if higher_is_better:
                pub_beats = p_lo > q_hi
                rep_loses = r_hi < q_lo
            else:
                pub_beats = p_hi < q_lo
                rep_loses = r_lo > q_hi
            flipped = (not compat) and pub_beats and rep_loses

        cells.append(BaselineCellCheck(label, compat, direction, gap, flipped))
        if not compat:
            discrepant.append(label)
        if flipped:
            rank_flips.append(label)

    if not seen:
        raise ValueError("at least one row is required")

    return BaselineComparison(
        higher_is_better=higher_is_better,
        cells=tuple(cells),
        discrepant_labels=tuple(discrepant),
        rank_flip_labels=tuple(rank_flips),
    )


def _parse_fraction(text, flag):
    if not _FRACTION_TEXT.fullmatch(text):
        raise ValueError(f"expected a positive integer or fraction for {flag}")
    val = Fraction(text)
    if val <= 0:
        raise ValueError(f"expected a positive integer or fraction for {flag}")
    return val


def _json_summary(res):
    return {
        "check": "summary",
        "compatible": res.compatible,
        "count": res.count,
        "gap": str(res.gap),
        "mode": res.mode,
        "overlap": [str(res.overlap_lower), str(res.overlap_upper)] if res.compatible else None,
        "reachable": [str(res.reachable_lower), str(res.reachable_upper)],
        "reported": [str(res.reported_lower), str(res.reported_upper)],
        "witness": [str(x) for x in res.witness] if res.witness is not None else None,
    }


def _json_offset(res, groups=None):
    out = {
        "check": "offset",
        "compatible": res.compatible,
        "lower": str(res.lower),
        "lower_row": res.lower_row,
        "upper": str(res.upper),
        "upper_row": res.upper_row,
    }
    if groups is not None:
        out["largest_groups"] = [
            {
                "lower": str(g.lower),
                "lower_row": g.lower_row,
                "members": list(g.members),
                "upper": str(g.upper),
                "upper_row": g.upper_row,
            }
            for g in groups
        ]
    return out


def _json_baseline(res):
    return {
        "all_compatible": res.all_compatible,
        "cells": [
            {
                "compatible": c.compatible,
                "direction": c.direction,
                "gap": str(c.gap),
                "label": c.label,
                "rank_flip": c.rank_flip,
            }
            for c in res.cells
        ],
        "check": "baseline",
        "discrepant_labels": list(res.discrepant_labels),
        "higher_is_better": res.higher_is_better,
        "rank_flip_labels": list(res.rank_flip_labels),
    }


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest="command", required=True)

    p_sum = sub.add_parser("summary", help="check a printed sum, mean, or weighted mean", allow_abbrev=False)
    p_sum.add_argument("--mode", choices=("sum", "mean", "weighted_mean"), default="mean")
    p_sum.add_argument("--reported", required=True, help="printed summary decimal")
    p_sum.add_argument("--values", nargs="+", required=True, help="printed entry decimals")
    p_sum.add_argument("--weights", nargs="+", help="positive int or fraction weights (for weighted_mean)")
    p_sum.add_argument("--json", action="store_true", help="emit deterministic JSON")

    p_off = sub.add_parser("offset", help="check whether rows share one constant additive offset", allow_abbrev=False)
    p_off.add_argument("--row", nargs=3, action="append", required=True, metavar=("LABEL", "REFERENCE", "CANDIDATE"))
    p_off.add_argument("--largest", action="store_true", help="also report largest compatible subsets")
    p_off.add_argument("--json", action="store_true", help="emit deterministic JSON")

    p_base = sub.add_parser("baseline", help="compare published vs. reproduced baseline cells", allow_abbrev=False)
    p_base.add_argument("--row", nargs=3, action="append", metavar=("LABEL", "PUBLISHED", "REPRODUCED"))
    p_base.add_argument("--ranked-row", nargs=4, action="append", metavar=("LABEL", "PUBLISHED", "REPRODUCED", "PROPOSED"))
    p_base.add_argument("--lower-is-better", action="store_true", help="invert rank comparison (e.g. error/loss)")
    p_base.add_argument("--json", action="store_true", help="emit deterministic JSON")

    args = parser.parse_args(argv)
    try:
        if args.command == "summary":
            weights = (
                [_parse_fraction(w, "--weights") for w in args.weights]
                if args.weights is not None
                else None
            )
            res = check_summary(args.values, args.reported, mode=args.mode, weights=weights)
            if args.json:
                output = json.dumps(_json_summary(res), sort_keys=True, indent=2)
            else:
                status = "compatible" if res.compatible else "incompatible"
                output = (
                    f"{status}\n"
                    f"reachable: [{res.reachable_lower}, {res.reachable_upper}]\n"
                    f"reported: [{res.reported_lower}, {res.reported_upper}]\n"
                    f"gap: {res.gap}"
                )
        elif args.command == "offset":
            res = check_constant_offset(args.row)
            groups = largest_constant_offsets(args.row) if args.largest else None
            if args.json:
                output = json.dumps(_json_offset(res, groups), sort_keys=True, indent=2)
            else:
                status = "compatible" if res.compatible else "incompatible"
                lines = [
                    status,
                    f"lower: {res.lower} ({res.lower_row})",
                    f"upper: {res.upper} ({res.upper_row})",
                ]
                if groups is not None:
                    for g in groups:
                        lines.append(f"group: {','.join(g.members)} [{g.lower}, {g.upper}]")
                output = "\n".join(lines)
        else:
            combined = []
            if args.row:
                combined.extend(args.row)
            if args.ranked_row:
                combined.extend(args.ranked_row)
            res = compare_baseline_rows(combined, higher_is_better=not args.lower_is_better)
            if args.json:
                output = json.dumps(_json_baseline(res), sort_keys=True, indent=2)
            else:
                status = "compatible" if res.all_compatible else "discrepant"
                lines = [status]
                for c in res.cells:
                    flip = "" if c.rank_flip is None else f" rank_flip={c.rank_flip}"
                    lines.append(f"{c.label}: {c.direction} gap={c.gap}{flip}")
                output = "\n".join(lines)
    except (ValueError, ZeroDivisionError) as exc:
        parser.error(str(exc))
    print(output)


if __name__ == "__main__":
    main()
