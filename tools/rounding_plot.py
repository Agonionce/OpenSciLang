"""Small, bilingual chart payload built from the published synthetic tables."""
from collections import defaultdict
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "rounding"


def plot():
    def rows(name):
        return map(json.loads, (DATA / (name + ".jsonl")).read_text(encoding="utf-8").splitlines())

    tables = [t for t in rows("tables") if len(t["matrix"]) == 3]
    reports = {r["id"]: r["report"] for r in rows("reports")}
    buckets = [[] for _ in range(13)]
    for table in tables:
        matrix = table["matrix"]
        errors = 12 - sum(matrix[i][i] for i in range(3))
        buckets[errors].append(table)

    panels = {}
    for digits in ("exact", "4", "2", "1", "0"):
        def key(t):
            return t["unrounded"] if digits == "exact" else t["reports"][digits]

        groups = defaultdict(list)
        for t in tables:
            groups[key(t)].append(t)
        bars = []
        for error_count, bucket in enumerate(buckets):
            # A match can have a different error count at coarse precision.
            shared = [t for t in bucket if len(groups[key(t)]) > 1]
            example = shared[0] if shared else bucket[0]
            if error_count == 3:  # Keep the three-error cycle fixed when changing precision.
                example = next(t for t in bucket if t["matrix"][0] == [3, 0, 1]
                               and t["matrix"][1] == [1, 3, 0] and t["matrix"][2] == [0, 1, 3])
            group = groups[key(example)]
            others = [t for t in group if t is not example]
            # Prefer an alternative with the same exact scores when available.
            other = next((t for t in others if t["unrounded"] == example["unrounded"]),
                         others[0] if others else None)
            report = example["reports"]["4" if digits == "exact" else digits]
            bars.append({"total": len(bucket), "shared": len(shared), "count": len(group),
                         "first": example["matrix"], "second": other and other["matrix"],
                         "report": report})
        panels[digits] = bars
    used = sorted({bar["report"] for bars in panels.values() for bar in bars})
    return {"panels": panels, "reports": {k: reports[k] for k in used}}
