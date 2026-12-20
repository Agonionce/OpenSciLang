"""Invert a rounded three-class classification report with exact integer bounds."""
from dataclasses import dataclass, field
from typing import Literal

from .reconstruction import _Band, _parse_report

THREE_DEMO = """              precision  recall  f1-score  support
           A    0.9000  0.9000    0.9000      100
           B    0.9000  0.9000    0.9000      100
           C    0.9000  0.9000    0.9000      100
    accuracy                      0.9000      300
   macro avg    0.9000  0.9000    0.9000      300
weighted avg    0.9000  0.9000    0.9000      300"""

_Triple = tuple[int, int, int]
ThreeMatrix = tuple[_Triple, _Triple, _Triple]


@dataclass(frozen=True, slots=True)
class ThreeReconstruction:
    """Possible tables with actual rows and predicted columns in input order.

    The entries of min and max can come from different tables. Use witness
    for a feasible table at one cell's endpoint. Best and worst instead
    attain the smallest and largest total error counts.
    """

    status: Literal["compatible", "incompatible", "unresolved"]
    count: int | None
    supports: _Triple
    min: ThreeMatrix | None
    max: ThreeMatrix | None
    min_errors: int | None
    max_errors: int | None
    best: ThreeMatrix | None
    worst: ThreeMatrix | None
    reason: Literal["joint", "budget"] | None
    _numbers: tuple[str, ...] = field(repr=False)
    _min_tables: tuple[ThreeMatrix, ...] = field(repr=False, default=())
    _max_tables: tuple[ThreeMatrix, ...] = field(repr=False, default=())

    def witness(self, i: int, j: int, side: str) -> ThreeMatrix:
        """Return a table attaining the requested cell's min or max (zero-based)."""
        if not all(type(k) is int and 0 <= k < 3 for k in (i, j)) or side not in ("min", "max"):
            raise ValueError("Choose indices 0–2 and min or max / 请选择 0 至 2 的下标和 min 或 max")
        if self.status != "compatible":
            raise ValueError("No witness available / 没有可用的示例矩阵")
        tables = self._min_tables if side == "min" else self._max_tables
        return tables[3*i + j]

    # package-only: browser
    def replay_url(self, lang: str = "en") -> str:
        """Build a local link containing scores and supports without class names."""
        if lang not in ("en", "zh"):
            raise ValueError("Choose en or zh")
        page = "zh/three-classes.html" if lang == "zh" else "three-classes.html?lang=en"
        return "https://ephemeral6.github.io/OpenSciLang/" + page + "#t1/" + "/".join(self._numbers)
    # end package-only

    def as_dict(self) -> dict:
        """Return JSON-compatible fields without labels or a sharing URL."""
        return {
            "schema": "openscilang.three.v1", "status": self.status,
            "count": self.count, "supports": self.supports,
            "min": self.min, "max": self.max,
            "min_errors": self.min_errors, "max_errors": self.max_errors,
            "best": self.best, "worst": self.worst, "reason": self.reason,
            "assumptions": {
                "table": "one_unweighted_three_class_test", "rows": "actual",
                "columns": "predicted", "order": "input_order",
                "undefined_precision": 0, "rounding": "nearest_independent_ties",
                "matrices": "feasible_examples", "bounds": "per_cell",
            },
        }


def _three_columns(row: tuple[_Band, ...], n: int, hits: int, errors: int):
    """Bound predicted support using precision h/c and F1 2h/(n+c)."""
    # Only errors from other rows can enter this column.
    low, high = hits, hits + errors - (n - hits)
    for band, num, offset in ((row[0], hits, 0), (row[2], 2*hits, n)):
        if not num:  # Zero precision also covers an empty column.
            if band.low > 0:
                return 0, -1
            continue
        scaled = num * band.scale
        low = max(low, (scaled + band.high - 1) // band.high - offset)
        if band.low > 0:
            high = min(high, scaled // band.low - offset)
    return low, high


class _ThreeLimit(Exception):
    """The shared diagonal and column search ran out of coordinate choices."""


def _three_intervals(scores, n):
    """Yield the size and two endpoint tables of each feasible interval."""
    rows = [scores[key] for key in ("A", "B", "C")]
    total = sum(n)
    macro, weighted = scores.get("macro avg"), scores.get("weighted avg")
    diagonals = [row[1].hits(size) for row, size in zip(rows, n)]
    low, high = 0, total
    # Weighted recall equals accuracy. Both constrain the diagonal sum.
    for name, metric in (("accuracy", 0), ("weighted avg", 1)):
        if name in scores:
            lo, hi = scores[name][metric].hits(total)
            low, high = max(low, lo), min(high, hi)

    def averages(metric, numerators, denominators):
        if not macro and (metric == 1 or not weighted):
            return True
        a, b, c = (d or 1 for d in denominators)
        den = a*b*c
        x, y, z = numerators
        u, v, w = x*b*c, y*a*c, z*a*b
        if macro and not macro[metric].contains(u + v + w, 3*den):
            return False
        return metric == 1 or not weighted or weighted[metric].contains(
            n[0]*u + n[1]*v + n[2]*w, total*den)

    budget = 100_000

    def choices(lo, hi):
        nonlocal budget
        budget -= max(0, hi - lo + 1)
        if budget < 0:
            raise _ThreeLimit
        return range(lo, hi + 1)

    def triples(ranges, lo, hi):
        # Match the browser's stable narrowest-first order and budget.
        if lo > hi or any(l > h for l, h in ranges):
            return
        i, j, k = sorted(range(3), key=lambda p: ranges[p][1] - ranges[p][0])
        (a, b), (c, d), (e, f) = ranges[i], ranges[j], ranges[k]
        t = [0, 0, 0]
        for x in choices(max(a, lo-d-f), min(b, hi-c-e)):
            t[i] = x
            for y in choices(max(c, lo-x-f), min(d, hi-x-e)):
                t[j] = y
                for z in choices(max(e, lo-x-y), min(f, hi-x-y)):
                    t[k] = z
                    yield tuple(t)

    for h in triples(diagonals, low, high):
        if not averages(1, h, n):
            continue
        errors = total - sum(h)
        ranges = [_three_columns(rows[i], n[i], h[i], errors) for i in range(3)]
        u = [n[i] - h[i] for i in range(3)]
        twice = [2*x for x in h]
        for c in triples(ranges, total, total):
            if not averages(0, h, c) or not averages(2, twice, [n[i]+c[i] for i in range(3)]):
                continue

            # u and v are the remaining row and column sums. Choosing A → B
            # fixes all other cells. Nonnegativity gives one closed interval.
            v = [c[i] - h[i] for i in range(3)]
            first = max(0, v[1]-u[2], u[0]-v[2])
            last = min(u[0], v[1], u[0]+u[1]-v[2])
            if first > last:
                continue

            def matrix(x):
                return ((h[0], x, u[0]-x),
                        (u[0]+u[1]-v[2]-x, h[1], v[2]-u[0]+x),
                        (u[2]-v[1]+x, v[1]-x, h[2]))

            left = matrix(first)
            yield last-first+1, errors, left, matrix(last) if first < last else left


def reconstruct_three(text: str) -> ThreeReconstruction:
    """Count tables matching one unweighted, single-label three-class report.

    Pass printed scores with trailing zeros intact. Undefined precision is
    zero. Each score independently allows either nearest midpoint tie.
    Exceeding the search limit discards every partial count and bound.
    """
    scores, supports, numbers = _parse_report(text, classes=3)
    lower, upper = [sum(supports)+1] * 9, [-1] * 9
    min_tables, max_tables = [None] * 9, [None] * 9
    count = 0
    least, most = sum(supports)+1, -1
    best = worst = None
    try:
        for size, errors, left, right in _three_intervals(scores, supports):
            count += size
            if errors < least:
                least, best = errors, left
            if errors >= most:
                most, worst = errors, right
            # Every cell is affine in A → B, so only the endpoints matter.
            for table in (left, right) if size > 1 else (left,):
                for i, row in enumerate(table):
                    for j, value in enumerate(row):
                        k = 3*i + j
                        if value < lower[k]:
                            lower[k], min_tables[k] = value, table
                        if value > upper[k]:
                            upper[k], max_tables[k] = value, table
    except _ThreeLimit:
        return ThreeReconstruction("unresolved", None, supports, None, None, None, None,
                                   None, None, "budget", numbers)
    if not count:
        return ThreeReconstruction("incompatible", 0, supports, None, None, None, None,
                                   None, None, "joint", numbers)

    def grid(values):
        return tuple(tuple(values[i:i+3]) for i in (0, 3, 6))

    return ThreeReconstruction("compatible", count, supports, grid(lower), grid(upper),
                               least, most, best, worst, None, numbers,
                               tuple(min_tables), tuple(max_tables))
