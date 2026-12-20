"""Invert a rounded binary classification report using integer arithmetic."""
from dataclasses import dataclass, field
import re
from typing import Literal

REPORT_DEMO = """              precision  recall  f1-score  support
           A       1.00    1.00      1.00     9999
           B       1.00    1.00      1.00     9999
    accuracy                         1.00    19998
   macro avg       1.00    1.00      1.00    19998
weighted avg       1.00    1.00      1.00    19998"""

_SUMMARIES = ("accuracy", "macro avg", "weighted avg")
_METRICS = ("precision", "recall", "f1")
Matrix = tuple[tuple[int, int], tuple[int, int]]
_Interval = tuple[int, int]


@dataclass(frozen=True, slots=True)
class Reconstruction:
    """Feasible integer tables, conditional on one unweighted binary test.

    Rows are actual and columns predicted in input order. Extremes are
    possible allocations, not recovered observations. The count is None
    when the sweep exceeds the size limit, and zero only for a contradiction.
    """

    status: Literal["compatible", "incompatible", "unresolved"]
    count: int | None
    supports: tuple[int, int]
    best: Matrix | None
    worst: Matrix | None
    reason: str | None
    _numbers: tuple[str, ...] = field(repr=False)

    @property
    def min_errors(self) -> int | None:
        return None if self.best is None else self.best[0][1] + self.best[1][0]

    @property
    def max_errors(self) -> int | None:
        return None if self.worst is None else self.worst[0][1] + self.worst[1][0]

    # package-only: browser
    def replay_url(self, lang: str = "en") -> str:
        """Build a local string containing scores and supports. No request is made."""
        if lang not in ("en", "zh"):
            raise ValueError("Choose en or zh")
        page = "zh/classification-report.html" if lang == "zh" else "classification-report.html?lang=en"
        return "https://ephemeral6.github.io/OpenSciLang/" + page + "#r1/" + "/".join(self._numbers)
    # end package-only

    def as_dict(self) -> dict:
        """Return JSON-compatible fields without labels or a sharing URL."""
        return {
            "schema": "openscilang.reconstruction.v1", "status": self.status,
            "count": self.count, "supports": self.supports,
            "min_errors": self.min_errors, "max_errors": self.max_errors,
            "best": self.best, "worst": self.worst, "reason": self.reason,
            "assumptions": {
                "table": "one_unweighted_binary_test", "rows": "actual",
                "columns": "predicted", "order": "input_order",
                "undefined_precision": 0, "rounding": "nearest_independent_ties",
                "matrices": "feasible_examples",
            },
        }


@dataclass(frozen=True, slots=True)
class _Band:
    low: int
    high: int
    scale: int

    def accepts(self, num: int, den: int, upper: bool) -> bool:
        if upper:
            return num * self.scale <= self.high * den
        return num * self.scale >= self.low * den

    def errors(self, n: int) -> _Interval:
        # Recall = 1 - errors/n. Both rounding midpoints are included.
        return (max(0, n - self.high * n // self.scale),
                min(n, (self.scale - self.low) * n // self.scale))

    def hits(self, n: int) -> _Interval:
        low, high = self.errors(n)
        return n - high, n - low

    def contains(self, num: int, den: int) -> bool:
        return self.low * den <= num * self.scale <= self.high * den


def _band(value: str) -> _Band:
    if not re.fullmatch(r"(?:0(?:\.[0-9]{1,9})?|1(?:\.0{1,9})?|\.[0-9]{1,9})", value):
        raise ValueError("Expected decimal scores in [0,1] with up to 9 places / 分数格式有误")
    units = int(value.replace(".", ""))
    return _Band(2 * units - 1, 2 * units + 1, 2 * 10**len(value.partition(".")[2]))


def _parse_report(text: str, classes: int = 2):
    """Validate class rows and summaries, retaining only the numeric displays."""
    if classes not in (2, 3):
        raise ValueError("Expected two or three classes / 需要两类或三类")
    if not isinstance(text, str):
        raise TypeError("Pass the text report with its displayed precision / 请输入保留原小数位的文本报告")
    if len(text) > 16384:
        raise ValueError("Maximum 16384 characters / 报告过长")
    rows = [line.split() for line in text.removeprefix("\ufeff").split("\n") if line.strip()]
    if rows and " ".join(rows[0]).lower() == "precision recall f1-score support":
        rows.pop(0)
    if not classes <= len(rows) <= classes + len(_SUMMARIES):
        if classes == 3:
            raise ValueError("Expected three classes and optional summaries / 需要三行类别和可选汇总行")
        raise ValueError("Expected two classes and optional summaries / 需要两行类别和可选汇总行")
    scores, supports, replay = {}, [], {}
    labels = set()
    keys = ("A", "B", "C")[:classes]
    reserved = {*_SUMMARIES, "micro avg", "samples avg"}
    if classes == 3:
        reserved.add("avg / total")
    for i, row in enumerate(rows):
        size = row.pop()
        if not re.fullmatch(r"[1-9][0-9]{0,9}(?:\.0+)?", size):
            raise ValueError("Expected positive integer supports / 样本数须为正整数")
        n = int(size.partition(".")[0])
        width = 1 if i >= classes and len(row) == 2 else 3
        label = " ".join(row[:-width])
        if i < classes:
            if not label or label in labels or label.lower() in reserved:
                if classes == 3:
                    raise ValueError("Expected three distinct class rows / 需要三行不同的类别")
                raise ValueError("Expected two distinct class rows / 需要两行不同的类别")
            if n > 10**9:
                raise ValueError("At most one billion samples per class / 每类最多十亿个样本")
            supports.append(n)
            labels.add(label)
            key = keys[i]
        else:
            if label not in _SUMMARIES or label in scores or (label == "accuracy") != (width == 1):
                raise ValueError("Invalid summary or extra class / 汇总行有误或类别过多")
            if n != sum(supports):
                if classes == 3:
                    raise ValueError("Inconsistent summary support / 汇总样本数不等于三类之和")
                raise ValueError("Inconsistent summary support / 汇总样本数不等于两类之和")
            key = label
        tokens = row[-width:]
        scores[key] = tuple(_band(v) for v in tokens)
        replay[key] = ",".join([str(n)] + ["0"+v if v.startswith(".") else v for v in tokens])
    numeric = tuple(replay.get(k, "-") for k in (*keys, *_SUMMARIES))
    return scores, tuple(supports), numeric


def _ratios(total, misses, other):
    hit = total - misses
    predicted = hit + other
    return ((hit, predicted or 1), (hit, total), (2*hit, total + predicted))


def reconstruct(text: str) -> Reconstruction:
    """Count tables consistent with the printed binary classification report.

    Accept the text of sklearn.metrics.classification_report with one unweighted
    test and zero_division=0. Every supplied display admits either nearest tie
    independently. Exact rational means use the scores before rounding.
    """
    scores, supports, numbers = _parse_report(text)
    a, b = supports
    x0, x1 = scores["A"][1].errors(a)
    y0, y1 = scores["B"][1].errors(b)

    def impossible(reason):
        return Reconstruction("incompatible", 0, supports, None, None, reason, numbers)

    def matrix(x, y):
        return ((a-x, x), (y, b-y))

    def violation(x, y, upper):
        if "accuracy" in scores and not scores["accuracy"][0].accepts(a+b-x-y, a+b, upper):
            return "accuracy"
        left, right = _ratios(a, x, y), _ratios(b, y, x)
        for i, metric in enumerate(_METRICS):
            (u, v), (w, z) = left[i], right[i]
            if i != 1:  # recall enforced by the rectangle
                if not scores["A"][i].accepts(u, v, upper):
                    return "A." + metric
                if not scores["B"][i].accepts(w, z, upper):
                    return "B." + metric
            if "macro avg" in scores and not scores["macro avg"][i].accepts(
                    u*z + w*v, 2*v*z, upper):
                return "macro." + metric
            if "weighted avg" in scores and not scores["weighted avg"][i].accepts(
                    a*u*z + b*w*v, (a+b)*v*z, upper):
                return "weighted." + metric
        return None

    # Every score is nonincreasing in either error count. Check both corners
    # first, including boxes so large their solution count exceeds 2**53.
    if x0 > x1 or y0 > y1:
        return impossible("A.recall" if x0 > x1 else "B.recall")
    conflict = violation(x0, y0, False) or violation(x1, y1, True)
    if conflict:
        return impossible(conflict)
    if not violation(x0, y0, True) and not violation(x1, y1, False):
        count = (x1-x0+1) * (y1-y0+1)
        return Reconstruction("compatible", count, supports, matrix(x0,y0), matrix(x1,y1), None, numbers)
    if x1 - x0 + y1 - y0 > 100000:
        return Reconstruction("unresolved", None, supports, None, None, "budget", numbers)

    # For fixed x the feasible y values are consecutive. Both endpoints can
    # only decrease with x, so scan the sum of widths, never the product.
    first, last, count = y1 + 1, y1, 0
    low, high = a + b + 1, -1
    best = worst = None
    for x in range(x0, x1+1):
        while first > y0 and not violation(x, first-1, True):
            first -= 1
        while last >= y0 and violation(x, last, False):
            last -= 1
        if last < y0:
            break
        if first > last:
            continue
        count += last - first + 1
        if x + first < low:
            best, low = matrix(x, first), x + first
        if x + last >= high:
            worst, high = matrix(x, last), x + last
    if not count:
        return impossible("joint")
    return Reconstruction("compatible", count, supports, best, worst, None, numbers)
