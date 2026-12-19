import contextlib
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import contribute
import swarm
from tools.check_genome_gazing import CATALOG, Links, snapshot


class Conjectures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((swarm.ROOT / "conjectures.json").read_text(encoding="utf-8"))
        cls.tasks, cls.sources = swarm.load_catalog(swarm.ROOT / "catalog.json")

    def test_snapshot_and_source_identity(self):
        self.assertEqual(len(snapshot(self.data)), 270)
        keys = [k for k, v in self.tasks.items() if v.get("collection") == "claude-gg"]
        self.assertEqual(len(keys), 270)
        self.assertNotIn("claude-gg-3", keys)
        self.assertIn("claude-gg-324", keys)
        self.assertFalse(set(keys) & swarm.select(self.tasks, None).keys())
        self.assertEqual(swarm.tracks_for(self.tasks)["claude-gg"]["count"], 270)
        for key in keys:
            req = swarm.brief(self.tasks[key], self.sources, {})
            self.assertEqual(req["source"]["url"], CATALOG + "/" + key.split("-")[-1])
            self.assertNotIn("coordination", req)
            self.assertNotIn("issue", req["task"])
            self.assertEqual(req["task"]["role"], "reader")
            self.assertEqual(req["source"]["review"], "unreviewed")
        reports = {s["external_id"] for s in self.sources.values()
                   if s.get("collection") == "claude-gg" and s.get("source_report") == "support"}
        self.assertEqual(reports, {"31", "32", "33", "34"})

    def test_catalog_links_do_not_depend_on_order_or_contiguous_numbers(self):
        page = Links()
        page.feed('<a href="/genome-gazing/324/?v=1"></a><a href="/genome-gazing/22#x"></a>'
                  '<a href="https://other.example/genome-gazing/3"></a>'
                  '<a href="/genome-gazing/22"></a><a href="/genome-gazing/0"></a>')
        self.assertEqual(page.urls, {CATALOG + "/324", CATALOG + "/22"})

    def test_search_brief_and_contribution(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            swarm.main(["list", "--track", "claude-gg", "-q", "shark 鲨鱼 GPR139", "--json"])
        result = json.loads(out.getvalue())
        self.assertEqual(result["total"], 1)
        task = result["tasks"][0]
        self.assertEqual(task["id"], "claude-gg-22")
        self.assertIn("Fig. 3a", task["source"]["locator"])
        row = dict(task=task["id"], source=task["source"]["id"], kind="proposal",
                   draft=dict(summary="Example", artifact="Compare denominators",
                              evidence=["Fig. 3a"], limitations=["Transcripts only"]))
        contribute.check(row, task["id"], self.tasks)
        with self.assertRaises(ValueError):
            contribute.check({**row, "source": "src-claude-gg-23"}, task["id"], self.tasks)

    def load(self, data):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            tasks, sources = {}, {}
            swarm.merge_conjectures(path, tasks, sources)
            return tasks, sources

    def test_second_model_discipline_and_repeated_external_number(self):
        data = deepcopy(self.data)
        data["fields"]["astronomy"] = dict(en="Astronomy", zh="天文学")
        data["topics"]["orbits"] = dict(en="Orbits", zh="轨道")
        data["collections"].append(dict(
            id="example-stars", publisher="Example", model="Model B", field="astronomy",
            name="Test collection", published="2026-01-01", accessed="2026-01-02",
            url="https://example.org/stars", entries=[dict(
                key="22", topic="orbits", en="Orbit example", zh="轨道示例", url="https://example.org/22")]))
        tasks, sources = self.load(data)
        self.assertIn("claude-gg-22", tasks)
        req = swarm.brief(tasks["example-stars-22"], sources, {})
        self.assertEqual(req["source"]["model"], "Model B")
        self.assertEqual(req["source"]["field"]["zh"], "天文学")

    def test_invalid_records_fail_closed(self):
        for change in [dict(key="../22"), dict(key="2"), dict(zh=""), dict(topic="missing"),
                       dict(url="https://unrelated.example/"), dict(url="javascript:alert(1)"),
                       dict(url=CATALOG + "/2"), dict(sourceReport="verified"), dict(review="proven")]:
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                data = deepcopy(self.data)
                data["collections"][0]["entries"][0].update(change)
                self.load(data)
        data = deepcopy(self.data)
        data["collections"][0]["entries"][0]["url"] = CATALOG + "/3"
        with self.assertRaises(ValueError):
            snapshot(data)
