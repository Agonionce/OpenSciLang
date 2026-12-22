"""Exhaustive balanced-table study. Rebuild using only Python's standard library.

Every table has weight one. Each produces one report at each precision by
rounding exact rational scores to nearest, ties to even. For each observed
report also count tables consistent with either endpoint at every midpoint.
This second check can overlap across reports and does not generate new rows.
"""
import argparse
from collections import defaultdict
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from typing import NamedTuple

DEST = Path(__file__).resolve().parents[1] / "rounding"
DESIGNS = ((2, 8), (3, 4))  # (class count, true support per class)
PLACES = (0, 1, 2, 4)


def compositions(total, parts):
    """Each allowed row of a confusion matrix, including empty cells."""
    if parts == 1:
        yield (total,)
        return
    for first in range(total + 1):
        for rest in compositions(total - first, parts - 1):
            yield (first,) + rest


class Table(NamedTuple):
    errors: int
    scores: tuple
    matrix: tuple


def measurements(matrix):
    """True labels down rows. All averages use the unrounded scores."""
    n = len(matrix)
    supports = list(map(sum, matrix))
    total = sum(supports)
    correct = sum(matrix[i][i] for i in range(n))
    scores = []
    for i, row in enumerate(matrix):
        hit = row[i]
        predicted = sum(r[i] for r in matrix)
        scores.append((Fraction(hit, predicted or 1), Fraction(hit, supports[i]),
                       Fraction(2 * hit, supports[i] + predicted)))
    macro = tuple(sum(values) / n for values in zip(*scores))
    weighted = tuple(sum(v * w for v, w in zip(values, supports)) / total
                     for values in zip(*scores))
    fields = tuple(x for row in scores for x in row)
    return Table(total - correct, fields + (Fraction(correct, total),) + macro + weighted, matrix)


def round_score(score, scale):
    """Return the half-even integer and, only at a midpoint, its neighbor."""
    lower, rem = divmod(score.numerator * scale, score.denominator)
    if 2 * rem == score.denominator:
        even = lower + lower % 2
        return even, 2 * lower + 1 - even
    return lower + int(2 * rem > score.denominator), None


def groups(tables, digits):
    """Bit i identifies one table. Intersect per-score masks for closed ties."""
    exact = defaultdict(int)
    admitted = defaultdict(int)
    for i, table in enumerate(tables):
        bit = 1 << i
        values = []
        for j, score in enumerate(table.scores):
            if digits is None:
                value, alternate = score, None  # unrounded baseline
            else:
                value, alternate = round_score(score, 10 ** digits)
                admitted[j, value] |= bit
                if alternate is not None:
                    admitted[j, alternate] |= bit
            values.append(value)
        exact[tuple(values)] |= bit
    for values, produced in sorted(exact.items()):
        allowed = produced
        if digits is not None:
            allowed = (1 << len(tables)) - 1
            for j, value in enumerate(values):
                allowed &= admitted[j, value]
            if produced & ~allowed:
                raise ValueError("A generator was excluded by the closed intervals")
        yield values, produced, allowed


def report_text(values, classes, support, digits):
    def decimal(number):
        if not digits:
            return str(number)
        whole, frac = divmod(number, 10 ** digits)
        return f"{whole}.{frac:0{digits}d}"

    scores = iter(map(decimal, values))
    lines = ["precision recall f1-score support"]
    for name in "ABC"[:classes]:
        lines.append(f"{name} {next(scores)} {next(scores)} {next(scores)} {support}")
    total = classes * support
    lines.append(f"accuracy {next(scores)} {total}")
    for name in ("macro avg", "weighted avg"):
        lines.append(f"{name} {next(scores)} {next(scores)} {next(scores)} {total}")
    return "\n".join(lines)


def envelope(tables, mask):
    # Tables are ordered by error count. Extreme set bits give the endpoints.
    first = (mask & -mask).bit_length() - 1
    last = mask.bit_length() - 1
    return {"count": mask.bit_count(), "min_errors": tables[first].errors,
            "max_errors": tables[last].errors}


def tally():
    return {"unique_reports": 0, "ambiguous_reports": 0, "ambiguous_tables": 0,
            "fixed_error_ambiguous_reports": 0, "fixed_error_ambiguous_tables": 0}


def accumulate(stats, result, generators):
    if result["count"] == 1:
        stats["unique_reports"] += 1
        return
    stats["ambiguous_reports"] += 1
    stats["ambiguous_tables"] += generators
    if result["min_errors"] == result["max_errors"]:
        stats["fixed_error_ambiguous_reports"] += 1
        stats["fixed_error_ambiguous_tables"] += generators


def build():
    summary = {
        "description": "Exhaustive synthetic confusion matrices, actual rows, predicted columns. "
                       "Each ordered matrix has weight one. Precision is zero for an empty column. "
                       "Averages use exact scores.",
        "half_even": "Round each score to nearest, resolving exact midpoints to even.",
        "both_ties": "For each observed half-even report accept either midpoint independently. "
                     "The candidate sets may overlap.",
        "ambiguous_tables": "Tables whose own half-even report admits multiple matrices under "
                            "the stated rule. The unrounded baseline compares exact ratios.",
        "fixed_error_ambiguous": "Among ambiguous cases, those with just one total error count.",
        "rows": [],
        "unrounded": [],
    }
    reports, answers, lookup = [], [], []
    for classes, support in DESIGNS:
        matrices = product(compositions(support, classes), repeat=classes)
        tables = sorted(measurements(matrix) for matrix in matrices)
        data = [{"matrix": table.matrix, "reports": {}} for table in tables]
        for digits in (*PLACES, None):
            half_even, both_ties = tally(), tally()
            count = 0
            for count, (values, produced, allowed) in enumerate(groups(tables, digits), 1):
                a = envelope(tables, produced)
                accumulate(half_even, a, produced.bit_count())
                label = "exact" if digits is None else str(digits)
                key = f"{classes}-{label}-{count:04d}"
                # A matrix has one half-even report per display precision.
                while produced:
                    bit = produced & -produced
                    record = data[bit.bit_length() - 1]
                    if digits is None:
                        record["unrounded"] = key
                    else:
                        record["reports"][label] = key
                    produced ^= bit
                if digits is None:
                    continue
                b = envelope(tables, allowed)
                accumulate(both_ties, b, a["count"])
                reports.append({"id": key, "classes": classes, "digits": digits,
                                "report": report_text(values, classes, support, digits)})
                answers.append({"id": key, "half_even": a, "both_ties": b})
            row = {"classes": classes, "support": support,
                   "tables": len(tables), "reports": count}
            if digits is None:
                summary["unrounded"].append({**row, **half_even})
            else:
                summary["rows"].append({**row, "digits": digits,
                                        "half_even": half_even, "both_ties": both_ties})
        lookup.extend(data)
    return summary, reports, answers, lookup


def files():
    summary, reports, answers, tables = build()
    yield "summary.json", json.dumps(summary, indent=2) + "\n"
    for name, data in (("reports", reports), ("answers", answers), ("tables", tables)):
        yield name + ".jsonl", "".join(json.dumps(row, separators=(",", ":")) + "\n"
                                       for row in data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="detect stale outputs without writing")
    args = parser.parse_args()
    stale = []
    for name, content in files():
        path = DEST / name
        if args.check:
            if not path.is_file() or path.read_bytes() != content.encode("utf-8"):
                stale.append(name)
        else:
            DEST.mkdir(exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
    if stale:
        raise SystemExit("Missing or stale files in rounding/: " + ", ".join(stale))


if __name__ == "__main__":
    main()
