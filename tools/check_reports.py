"""Generate binary classification reports and check them by exact enumeration."""

from collections import Counter
from fractions import Fraction as F
from functools import cache
from itertools import product
import json
from pathlib import Path
from random import Random
import re
import subprocess
import sys

_END = object()


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def metrics(tn, fp, fn, tp):
    a, b = tn + fp, fn + tp
    n = a + b
    left = (F(tn, tn + fn) if tn + fn else F(0),
            F(tn, a), F(2 * tn, 2 * tn + fp + fn))
    right = (F(tp, tp + fp) if tp + fp else F(0),
             F(tp, b), F(2 * tp, 2 * tp + fp + fn))
    macro = tuple((l + r) / 2 for l, r in zip(left, right))
    weighted = tuple((a * l + b * r) / n for l, r in zip(left, right))
    return (*left, *right, F(tn + tp, n), *macro, *weighted)


@cache
def matrices(a, b):
    return [(fp, fn, metrics(a - fp, fp, fn, b - fn))
            for fp, fn in product(range(a + 1), range(b + 1))]


def interval(token):
    half_unit = F(1, 2 * 10 ** len(token.partition(".")[2]))
    return F(token) - half_unit, F(token) + half_unit


def solve(text, source=None):
    # Read numbers from the right so spaces in a label do not matter.
    rows = [line.split() for line in text.splitlines() if line.strip()][1:]
    _require(len(rows) == 5, f"expected 5 binary report rows, got {len(rows)}")
    # sklearn 1.10 prints integral supports as 1.0 etc. when no prediction is correct.
    supports = [F(row[-1]) for row in rows]
    _require(all(s.denominator == 1 for s in supports), "expected integral support counts")
    a, b, *totals = map(int, supports)
    _require(1 <= a <= 20 and 1 <= b <= 20 and totals == [a + b] * 3, "inconsistent supports")
    bounds = [interval(token) for row, size in zip(rows, (3, 3, 1, 3, 3))
              for token in row[-size - 1:-1]]
    _require(len(bounds) == 13, f"expected 13 score entries, got {len(bounds)}")
    valid = [(fp, fn) for fp, fn, scores in matrices(a, b)
             if all(lo <= v <= hi for (lo, hi), v in zip(bounds, scores))]
    if source is not None:
        _require(isinstance(source, tuple) and len(source) == 2 and all(type(v) is int for v in source)
                 and source in valid, f"invalid or inconsistent source {source!r}")
    errors = [fp + fn for fp, fn in valid]
    return dict(text=text, count=len(valid), min=min(errors, default=None),
                max=max(errors, default=None))


def reports(matrix, names):
    from sklearn.metrics import classification_report

    tn, fp, fn, tp = matrix
    y_true = [0] * (tn + fp) + [1] * (fn + tp)
    y_pred = [0] * tn + [1] * fp + [0] * fn + [1] * tp
    return [classification_report(y_true, y_pred, labels=[0, 1],
                                  target_names=names, digits=d, zero_division=0)
            for d in range(5)]


def score_slots(text):
    for line in text.splitlines(keepends=True):
        for m in list(re.finditer(r"\S+", line))[:-1]:
            if re.fullmatch(r"[01](?:\.\d+)?", m.group()):
                yield m.group()


def replace_scores(text, scores):
    # Use sklearn's original fixed-width columns, with no change to supports.
    scores = iter(scores)
    result = []
    for line in text.splitlines(keepends=True):
        for m in list(re.finditer(r"\S+", line))[:-1]:
            if re.fullmatch(r"[01](?:\.\d+)?", m.group()):
                value = next(scores, _END)
                _require(value is not _END, "too few replacement scores")
                _require(isinstance(value, str) and value and not any(c.isspace() for c in value), "invalid score")
                start = m.end() - max(len(value), len(m.group()))
                _require(start >= 0 and line[start:m.start()].strip() == ""
                         and (start == 0 or line[start - 1].isspace()), "replacement score overflows column")
                line = line[:start] + value.rjust(m.end() - start) + line[m.end():]
        result.append(line)
    _require(next(scores, _END) is _END, "unused replacement scores")
    return "".join(result)


def main():
    import sklearn

    rng = Random(8523)
    cases = [(1, 0, 0, 1), (0, 1, 1, 0), (0, 1, 0, 1), (1, 0, 1, 0),
             (20, 0, 1, 0), (0, 1, 0, 20), (1, 7, 5, 3), (8, 8, 8, 8),
             (19, 1, 1, 19), (0, 20, 20, 0), (4, 12, 1, 15), (3, 5, 7, 1)]
    for a in range(1, 21):
        for b in (21 - a, (a * 7) % 20 + 1):
            fp, fn = rng.randrange(a + 1), rng.randrange(b + 1)
            cases.append((a - fp, fp, fn, b - fn))

    known = {}
    kinds = Counter()
    for i, matrix in enumerate(cases):
        names = {2: ["class A", "class B"], 5: ["阴性", "阳性"],
                 7: ["无 异常", "有 异常"]}.get(i % 10, ["A", "B"])
        _, fp, fn, _ = matrix
        table = [matrix[:2], matrix[2:]]
        samples = reports(matrix, names)
        for text in samples:
            if text not in known:
                known[text] = dict(solve(text, (fp, fn)), table=table)
                kinds["sklearn"] += 1
        if i % 4 == 0:
            # Reuse real sklearn values at differing precisions in the same row.
            slots = [list(score_slots(text)) for text in samples]
            mixed = replace_scores(samples[4], [slots[(i + k) % 5][k] for k in range(13)])
            known[mixed] = dict(solve(mixed, (fp, fn)), table=table)
            kinds["mixed"] += 1
        if i < 13:
            # Corrupt each of the thirteen score positions once by a single unit.
            slots = list(score_slots(samples[4]))
            units = int(F(slots[i]) * 10000)
            units += 1 if units < 10000 else -1
            slots[i] = f"{units // 10000}.{units % 10000:04d}"
            changed = replace_scores(samples[4], slots)
            a_tok, b_tok = changed.split(), samples[4].split()
            _require(len(a_tok) == len(b_tok) and sum(x != y for x, y in zip(a_tok, b_tok)) == 1,
                     "expected single-token corruption")
            known[changed] = dict(solve(changed), table=table)
            _require(known[changed]["count"] == 0, "corrupted report remained consistent")
            kinds["inconsistent"] += 1

    data = list(known.values())
    _require(len(data) == sum(kinds.values()) >= 100, "unexpected generated report count")
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from openscilang import reconstruct
    for row in data:
        result = reconstruct(row["text"])
        _require((result.count, result.min_errors, result.max_errors) == (row["count"], row["min"], row["max"]),
                 "reconstruction mismatch")
        row["link"] = result.replay_url().split("#", 1)[1]
    # Feed synthetic reports directly to the same module loaded by the browser.
    check = """
    const audit = require('./web/reports/report-core.js');
    const data = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
    const errors = m => m && m[0][1] + m[1][0];
    for (const row of data) {
        const report = audit.parse(row.text);
        const link = "#" + row.link;
        if (audit.encode(report) !== link || audit.decode(link) !== audit.normalized(report)) {
            throw new Error("Replay link differs from the source report");
        }
        const z = audit.solve(report);
        const conflicts = audit.compareMatrix(report, JSON.stringify(row.table));
        if (conflicts.length !== (row.count === 0 ? 1 : 0)) {
            throw new Error("Matrix comparison disagrees with the generated scores");
        }
        if (z.count !== BigInt(row.count) || errors(z.best) !== row.min || errors(z.worst) !== row.max) {
            console.error(row, z);
            process.exit(1);
        }
    }
    """
    subprocess.run(["node", "-e", check], input=json.dumps(data), encoding="utf-8",
                   cwd=Path(__file__).resolve().parents[1], check=True, timeout=60)
    print(f"sklearn {sklearn.__version__}, verified {len(data)} reports, {dict(kinds)}")


if __name__ == "__main__":
    main()
