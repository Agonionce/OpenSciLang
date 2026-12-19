import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.first_wave import plan
from workers.metadata import check, review


class MetadataTests(unittest.TestCase):
    def setUp(self):
        self.ref = dict(id="ref-test", url="https://doi.org/10.1234/test", title="A & B",
                        year=2019, locator="Journal · 2019", version="vor")
        self.row = {"DOI": "10.1234/Test", "title": ["A &amp; B"], "container-title": ["Journal"],
                    "issued": {"date-parts": [[2019]]},
                    "license": [{"URL": "https://creativecommons.org/licenses/by/4.0/",
                                 "delay-in-days": 0, "content-version": "vor",
                                 "start": {"date-time": "2019-04-15"}}]}
        self.req = dict(protocol="openscilang.draft.v1", source=self.ref,
                        task=dict(track="wave", source="ref-test"))

    def test_missing_duplicate_or_changed(self):
        for records in ([], [self.row]*2):
            self.assertEqual(check(self.ref, records)[1], ["DOI count"])
        bad = dict(self.ref, year=2020, version="am", title="Other")
        self.assertEqual(check(bad, [self.row])[1], ["title", "year", "version"])

    def test_snapshot_and_comparison(self):
        with TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache/"wave.json").write_text(json.dumps({"items": [self.row]}), encoding="utf-8")
            self.assertEqual(review(self.req, cache)["summary"], "Crossref snapshot matched")
            self.req["task"]["compare"] = "other"
            self.req["comparison_source"] = dict(self.ref, id="other", url="https://doi.org/10.1234/other")
            self.assertEqual(review(self.req, cache)["summary"], "Crossref snapshot needs review")
            self.req["task"]["track"] = "../other"
            with self.assertRaises(ValueError):
                review(self.req, cache)

    def test_published_selection(self):
        path = Path(__file__).resolve().parents[1] / "docs/first-wave.json"
        report = json.loads(path.read_text("utf-8"))
        selected = plan()
        self.assertEqual(report["atlas_sha256"], selected["atlas_sha256"])
        self.assertEqual(report["tasks"], [dict(t, result="matched") for t in selected["tasks"]])
        self.assertEqual(set(report["snapshots_sha256"]), {t["track"] for t in selected["tasks"]})
        for digest in report["snapshots_sha256"].values():
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
