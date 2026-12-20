"""Recover attainable binary accuracies from printed positive-class scores."""
from array import array
from dataclasses import dataclass, field
import re
from typing import NamedTuple
# package-only: browser
from urllib.parse import quote
# end package-only


class BinaryCounts(NamedTuple):
    """Counts named by outcome, with the positive class first."""
    tp: int
    fp: int
    fn: int
    tn: int


def _pr_integer(value, low, high, key):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{key} must be an integer in {low}..{high}")
    return value


def _pr_score(text, mode, key):
    if not isinstance(text, str) or len(text) > 32 or not re.fullmatch(
            r"(?:[0-9]+(?:\.[0-9]{1,6})?|\.[0-9]{1,6})%?", text.strip()):
        raise ValueError(f"{key} needs a decimal or percentage string with at most six decimal places")
    text = text.strip()
    whole, _, frac = text.removesuffix("%").partition(".")
    scale = (100 if text.endswith("%") else 1) * 10**len(frac)
    m = int(whole + frac)
    if m > scale:
        raise ValueError(f"{key} must be between 0 and 1 or 0% and 100%")
    tie = 0 if mode == "exact" else 1
    lo, hi, den = max(0, 2*m-tie), min(2*scale, 2*m+tie), 2*scale
    if mode == "python":
        # Non-midpoints differ by at least 1/(den * 10**6). Only the
        # endpoints can change under binary64 conversion and formatting.
        spec = f".{len(frac)}" + ("%" if text.endswith("%") else "f")
        def excluded(endpoint):
            shown = format(endpoint/den, spec)
            return int(shown.removesuffix("%").replace(".", "")) != m
        # Open an excluded edge by less than the smallest nonzero gap.
        factor = 1_000_001
        return lo*factor + excluded(lo), hi*factor - excluded(hi), den*factor
    return lo, hi, den


def _pr_interval(t, band, cap):
    """Integer x with lo/d <= t/(t+x) <= hi/d, defining 0/0 to be zero."""
    lo, hi, d = band
    if not t:
        return (1, 0) if lo else (0, cap)
    if not hi:
        return 1, 0
    return (t*(d-hi)+hi-1)//hi, min(cap, t*(d-lo)//lo) if lo else cap


def _pr_slices(n, precision, recall, actual, accuracy, mode):
    p = _pr_score(precision, mode, "precision")
    r = _pr_score(recall, mode, "recall")
    emin, emax = 0, n
    if accuracy is not None:
        lo, hi, den = _pr_score(accuracy, mode, "accuracy")
        emin, emax = n - n*hi//den, n - (n*lo+den-1)//den
    # The true support bounds also limit TP. Both actual classes must occur.
    least, most = (actual, actual) if actual is not None else (1, n-1)
    for t in range((r[0]*least+r[2]-1)//r[2], r[1]*most//r[2]+1):
        a, b = _pr_interval(t, p, n-t)
        if a > b:
            continue
        c, d = _pr_interval(t, r, most-t)
        c = max(c, least-t)
        if c > d:
            continue
        low, high = max(a+c, emin), min(b+d, emax, n-t)
        if low <= high:
            yield t, a, b, c, d, low, high


def _pr_triangle(k):
    return (k+1)*(k+2)//2 if k >= 0 else 0


def _pr_area(k, w, h):
    return (_pr_triangle(k) - _pr_triangle(k-w)
            - _pr_triangle(k-h) + _pr_triangle(k-w-h))


@dataclass(frozen=True)
class PrecisionRecall:
    """Exact table count and attainable correct counts under the stated assumptions."""
    n: int
    precision: str
    recall: str
    actual: int | None
    accuracy: str | None
    mode: str
    count: int
    distinct: int
    best: BinaryCounts | None
    worst: BinaryCounts | None
    _possible: bytes = field(repr=False, compare=False)

    @property
    def status(self):
        return "compatible" if self.count else "incompatible"

    @property
    def min_correct(self):
        return None if self.worst is None else self.worst.tp + self.worst.tn

    @property
    def max_correct(self):
        return None if self.best is None else self.best.tp + self.best.tn

    def is_possible(self, k):
        """Does some matching table have exactly k correct predictions?"""
        return bool(self._possible[_pr_integer(k, 0, self.n, "correct")])

    def witness(self, k):
        """Return one table with exactly k correct predictions, or raise ValueError."""
        if not self.is_possible(k):
            raise ValueError("No matching table at that correct count")
        e = self.n-k
        for t, a, _, _, d, low, high in _pr_slices(
                self.n, self.precision, self.recall, self.actual, self.accuracy, self.mode):
            if low <= e <= high:
                x = max(a, e-d)
                return BinaryCounts(t, x, e-x, k-t)
        raise AssertionError("Missing witness for reachable count")

    # package-only: browser
    def replay_url(self, lang="en"):
        """Build locally. Anyone with the link can read all numerical inputs."""
        if lang not in ("en", "zh"):
            raise ValueError("Expected en or zh")
        page = "zh/precision-recall.html" if lang == "zh" else "precision-recall.html?lang=en"
        fields = (self.mode, self.n, self.precision, self.recall, self.actual, self.accuracy)
        return ("https://ephemeral6.github.io/OpenSciLang/" + page + "#pr1/" +
                "/".join("-" if v is None else quote(str(v), safe="") for v in fields))
    # end package-only

    def as_dict(self):
        return {
            "schema": "openscilang.precision-recall.v1", "status": self.status,
            "n": self.n, "precision": self.precision, "recall": self.recall,
            "actual": self.actual, "accuracy": self.accuracy, "mode": self.mode,
            "count": self.count, "distinct": self.distinct,
            "min_correct": self.min_correct, "max_correct": self.max_correct,
            "best": self.best._asdict() if self.best else None,
            "worst": self.worst._asdict() if self.worst else None,
        }


def from_precision_recall(n: int, precision: str, recall: str, *, actual: int | None = None,
                          accuracy: str | None = None, mode: str = "rounded") -> PrecisionRecall:
    """Invert one unweighted binary test, with both true classes present.

    Supply printed scores as strings. Rounded mode admits either nearest tie at
    each displayed precision. Python mode uses float formatting at the printed
    decimal places (f or %). Exact mode treats the values as ratios. Undefined
    positive-class precision is zero. Optional actual counts true positives
    plus false negatives. O(n) time and space, no enumeration of tables.
    """
    _pr_integer(n, 2, 1_000_000, "n")
    if actual is not None:
        _pr_integer(actual, 1, n-1, "actual")
    if mode not in ("rounded", "exact", "python"):
        raise ValueError("mode must be rounded, python or exact")
    diff = array("i", [0]) * (n+2)
    total = 0
    best = worst = None
    fewest, most = n+1, -1
    for t, a, b, c, d, low, high in _pr_slices(n, precision, recall, actual, accuracy, mode):
        # Count an integer rectangle clipped to two error diagonals.
        w, h = b-a+1, d-c+1
        total += _pr_area(high-a-c, w, h) - _pr_area(low-a-c-1, w, h)
        diff[n-high] += 1
        diff[n-low+1] -= 1
        if low <= fewest:
            fewest = low
            x = min(b, low-c)
            best = BinaryCounts(t, x, low-x, n-t-low)
        if high > most:
            most = high
            x = max(a, high-d)
            worst = BinaryCounts(t, x, high-x, n-t-high)
    active = 0
    possible = bytearray(n+1)
    for k in range(n+1):
        active += diff[k]
        possible[k] = active > 0
    return PrecisionRecall(n, precision.strip(), recall.strip(), actual,
                           accuracy.strip() if accuracy is not None else None, mode,
                           total, possible.count(1), best, worst, bytes(possible))
