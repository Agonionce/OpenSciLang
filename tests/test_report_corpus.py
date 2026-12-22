"""Check both study denominators and every released solver answer offline."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openscilang import reconstruct, reconstruct_three
from tools import report_corpus, rounding_plot, rounding_metadata

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "rounding"


def rows(name):
    for line in (DATA / (name + ".jsonl")).read_text(encoding="utf-8").splitlines():
        yield json.loads(line)


class RoundingStudy(unittest.TestCase):
    def test_reproducible_files(self):
        for name, content in report_corpus.files():
            self.assertEqual(sha256(content.encode()).digest(), sha256((DATA / name).read_bytes()).digest())
        meta = json.loads((DATA / "croissant.json").read_bytes())
        self.assertEqual(meta, rounding_metadata.metadata())
        for page in ("rounding.html", "zh/rounding.html"):
            html = (ROOT / page).read_text(encoding="utf-8")
            embedded = re.search(r'<script type="application/ld\+json">(.+?)</script>', html)
            self.assertEqual(json.loads(embedded[1]), meta)
            self.assertEqual(json.loads(re.search(r'<script id="plot-data"[^>]*>(.+?)</script>', html)[1]),
                             rounding_plot.plot())
            link = "../" if page.startswith("zh/") else "./"
            for name in ("summary.json", "reports.jsonl", "answers.jsonl", "tables.jsonl", "croissant.json"):
                self.assertIn(f'href="{link}rounding/{name}" download', html)

    def test_check_rejects_changed_line_endings(self):
        with TemporaryDirectory() as folder, patch.object(report_corpus, "DEST", Path(folder)), \
                patch.object(report_corpus, "files", return_value=[("reports.jsonl", "{}\n")]), \
                patch("sys.argv", ["report_corpus.py", "--check"]):
            path = Path(folder) / "reports.jsonl"
            path.write_bytes(b"{}\n")
            report_corpus.main()
            path.write_bytes(b"{}\r\n")
            with self.assertRaisesRegex(SystemExit, "reports.jsonl"):
                report_corpus.main()

    def test_all_report_keys(self):
        generated = Counter(key for row in rows("tables") for key in row["reports"].values())
        self.assertEqual(len(generated), 5978)
        self.assertEqual(sum(generated.values()), (81 + 3375) * 4)
        for question, answer in zip(rows("reports"), rows("answers"), strict=True):
            key = question["id"]
            self.assertEqual(answer["id"], key)
            self.assertEqual(answer["half_even"]["count"], generated.pop(key))
            solver = reconstruct if question["classes"] == 2 else reconstruct_three
            r = solver(question["report"])
            self.assertEqual(answer["both_ties"], {"count": r.count, "min_errors": r.min_errors,
                                                   "max_errors": r.max_errors}, key)
        self.assertFalse(generated)

    def test_exact_ambiguity_by_error_count(self):
        tables = [row for row in rows("tables") if len(row["matrix"]) == 3]
        self.assertEqual(len({tuple(map(tuple, t["matrix"])) for t in tables}), 3375)
        groups = Counter(row["unrounded"] for row in tables)
        self.assertEqual((len(groups), sum(n > 1 for n in groups.values())), (1961, 643))
        panels = rounding_plot.plot()["panels"]
        self.assertEqual([sum(b["shared"] for b in panels[k]) for k in ("0", "1", "2", "4", "exact")],
                         [3333, 2369, 2057, 2057, 2057])
        self.assertEqual([b["shared"] for b in panels["exact"][:4]], [0, 0, 0, 2])
        self.assertEqual(panels["exact"][3]["total"], 56)
        for digits, bars in panels.items():
            reports = {tuple(map(tuple, t["matrix"])): (t["unrounded"] if digits == "exact"
                       else t["reports"][digits]) for t in tables}
            counts = Counter(reports.values())
            for i, b in enumerate(bars):
                first = tuple(map(tuple, b["first"]))
                self.assertEqual(12 - sum(first[j][j] for j in range(3)), i)
                self.assertEqual(counts[reports[first]], b["count"])
                if b["shared"]:
                    second = tuple(map(tuple, b["second"]))
                    self.assertNotEqual(first, second)
                    self.assertEqual(reports[first], reports[second])
