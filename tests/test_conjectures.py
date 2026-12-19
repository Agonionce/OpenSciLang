import contextlib
from collections import Counter
from copy import deepcopy
import csv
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

    def test_source_counts_and_catalog_labels(self):
        collections = self.data["collections"]
        self.assertEqual({c["id"]: len(c["entries"]) for c in collections},
                         {"claude-gg": 270, "pysr": 4, "cothinker": 1, "cosmogen": 20,
                          "bns-disk": 6, "smeft": 6, "chemnav": 6, "astroagents": 8,
                          "flex": 15, "rlmrf": 22, "hsc-halo": 17, "sparc-rar": 10, "esr-expansion": 5})
        self.assertEqual(set(self.data["fields"]), {c["field"] for c in collections})
        self.assertEqual(set(self.data["kinds"]), {c["kind"] for c in collections})
        self.assertEqual(set(self.data["topics"]), {e["topic"] for c in collections for e in c["entries"]})
        self.assertEqual(Counter(s["field_id"] for s in self.sources.values() if "collection" in s),
                         {"biology": 270, "physics": 68, "chemistry": 52})

    def test_batch_two_matches_manifest_and_keeps_source_evidence_separate(self):
        with (swarm.ROOT / "docs/physics-chemistry-batch2.csv").open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        ids = {r["候选编号"] for r in rows}
        self.assertEqual(len(rows), 50)
        self.assertEqual(len(ids), 50)
        self.assertEqual(len({r["展示组"] for r in rows}), 48)
        self.assertEqual(Counter(r["学科"] for r in rows), {"物理": 32, "化学": 18})
        self.assertEqual({r["候选编号"]: r["展示组"] for r in rows if r["候选编号"] != r["展示组"]},
                         {"hsc-halo-rank-10": "hsc-halo-rank-7", "hsc-halo-rank-53": "hsc-halo-rank-50"})
        statuses = Counter()
        for row in rows:
            key = row["候选编号"]
            with self.subTest(key=key):
                ref = swarm.brief(self.tasks[key], self.sources, {})["source"]
                self.assertEqual(ref["claim_id"], row["展示组"])
                self.assertEqual(ref["collection"], row["来源"])
                self.assertEqual(ref["field_id"], {"物理": "physics", "化学": "chemistry"}[row["学科"]])
                self.assertEqual(ref["collection_url"], row["论文"])
                self.assertIn(row["原始定位"], ref["locator"])
                self.assertEqual(ref["review"], "unreviewed")
                self.assertIsNone(ref["review_record"])
                urls = {ref["url"], *(v["url"] for v in ref["evidence"])}
                for name in ("原始记录", "证据定位", "补充核对", "留出矩阵", "样本顺序核对", "选列矩阵"):
                    if row[name]:
                        self.assertIn(row[name], urls)
                        if row["仓库版本"]:
                            self.assertIn(row["仓库版本"], row[name])
                if row["来源"] == "rlmrf":
                    self.assertEqual(ref["status"], "encoded" if row["选列矩阵同名列"] == "有" else "shap")
                    self.assertEqual(len(row["36例编码"]), 36)
                statuses[ref["status"]] += 1
        self.assertEqual(statuses, {"mdl": 32, "molecule": 9, "input": 5, "encoded": 2, "shap": 2})

    def test_pilot_matches_screening_list_and_keeps_all_locators(self):
        with (swarm.ROOT / "docs/physics-chemistry-pilot.csv").open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 65)
        expected = {r["候选编号"] for r in rows}
        with (swarm.ROOT / "docs/physics-chemistry-batch2.csv").open(encoding="utf-8-sig", newline="") as handle:
            batch_two = {r["候选编号"] for r in csv.DictReader(handle)}
        self.assertTrue(expected.isdisjoint(batch_two))
        new = {k for k, t in self.tasks.items() if t.get("collection") and
               t["collection"] not in {"claude-gg", "pysr", "cothinker"}} - batch_two
        self.assertEqual(len(new), 65)
        self.assertEqual(new, expected)
        self.assertEqual(len({self.sources["src-" + key]["claim_id"] for key in new}), 59)
        refs = [self.sources["src-" + key] for key in new]
        self.assertEqual(Counter(r["field_id"] for r in refs), {"physics": 32, "chemistry": 33})
        self.assertEqual(Counter(r["status"] for r in refs),
                         {"ranked": 19, "compared": 1, "simulated": 6, "frequency": 6,
                          "computed": 5, "preliminary": 1, "measured": 6, "rated": 3, "feature": 18})
        for row in rows:
            key = row["候选编号"]
            ref = swarm.brief(self.tasks[key], self.sources, {})["source"]
            self.assertEqual(row["论文"], ref["collection_url"])
            self.assertEqual(ref["review"], "unreviewed")
            self.assertIsNone(ref["review_record"])
            self.assertTrue(ref["source_report"])
            if row["数据定位"]:
                self.assertIn(row["数据定位"].split("#")[0],
                              [link["url"].split("#")[0] for link in ref["evidence"]])
        flex = self.sources["src-flex-gpt-vs-c04130"]
        self.assertEqual((flex["model"], flex["status"]), ("GPT-5.5", "measured"))
        self.assertIn("F027", flex["locator"])
        self.assertEqual(self.sources["src-chemnav-amine"]["status"], "preliminary")

    def test_grouping_is_local_and_review_is_per_record(self):
        data = deepcopy(self.data)
        group = next(c for c in data["collections"] if c["id"] == "cosmogen")
        data["collections"] = [group]
        first, second = (next(e for e in group["entries"] if e["key"] == k) for k in ("2", "20"))
        first["review"] = dict(status="inconclusive", date="2026-12-19",
                               url="https://example.org/check", en="Example", zh="示例")
        group["entries"].reverse()
        _, refs = self.load(data)
        self.assertEqual(refs["src-cosmogen-20"]["review"], "unreviewed")
        self.assertEqual(refs["src-cosmogen-2"]["related_ids"], ["cosmogen-20"])
        for invalid in ("cosmogen-20", "cosmogen-16", "smeft-1", "missing"):
            second["variantOf"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.load(data)
        second.update(variantOf="cosmogen-2", topic="halos")
        with self.assertRaises(ValueError):
            self.load(data)

    def test_conjecture_filters_and_evidence(self):
        def search(*args):
            stream = io.StringIO()
            with contextlib.redirect_stdout(stream):
                swarm.main(["list", "--json", *args])
            return json.loads(stream.getvalue())

        results = search("--field", "physics", "--kind", "model", "--status", "excluded",
                         "--review", "unreviewed")
        self.assertEqual(results["total"], 2)
        self.assertEqual({t["id"] for t in results["tasks"]}, {"pysr-power", "pysr-fitted"})
        self.assertEqual(search("--track", "cosmogen")["total"], 20)
        self.assertEqual(search("--track", "cosmogen", "--unique")["total"], 16)
        self.assertEqual(search("--track", "rlmrf", "--unique")["total"], 20)
        self.assertEqual(search("--field", "physics", "--unique")["total"], 62)
        self.assertEqual(search("--field", "chemistry", "--unique")["total"], 50)
        self.assertEqual(search("--track", "hsc-halo", "--unique")["total"], 15)
        self.assertEqual(search("--track", "flex", "--status", "measured")["total"], 6)
        self.assertEqual(search("--track", "astroagents", "--status", "rated")["total"], 3)
        self.assertEqual(search("--unique", "-q", "cosmogen-20")["tasks"][0]["id"], "cosmogen-20")
        self.assertEqual(search("--field", "chemistry", "-q", "对照反应网络")["tasks"][0]["id"],
                         "cothinker-ketene")
        ref = swarm.brief(self.tasks["cothinker-ketene"], self.sources, {})["source"]
        self.assertEqual((ref["field_id"], ref["status"], ref["review"]),
                         ("chemistry", "indirect", "unreviewed"))
        self.assertEqual(len(ref["evidence"]), 1)
        self.assertIn("Fig. 2", ref["locator"])

    def test_independent_review_needs_a_per_entry_record(self):
        data = deepcopy(self.data)
        collection = next(c for c in data["collections"] if c["id"] == "pysr")
        data["collections"] = [collection]
        entry = collection["entries"][0]
        record = dict(status="inconclusive", url="https://example.org/review",
                      date="2026-12-19", en="Check the sample", zh="核对样本")
        entry["review"] = record
        _, sources = self.load(data)
        source = sources["src-pysr-power"]
        self.assertEqual(source["review_record"], record)
        self.assertEqual((source["status"], source["review"]), ("excluded", "inconclusive"))
        for change in (dict(review={**record, "date": "2026-02-30"}), dict(review={"status": "supported"}),
                       dict(review={**record, "url": "http://example.org/review"}),
                       dict(status="verified"), dict(sourceReport="support"),
                       dict(evidence=[{**record, "url": "javascript:alert(1)"}]),
                       dict(locator=collection["entries"][1]["locator"])):
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                invalid = deepcopy(data)
                invalid["collections"][0]["entries"][0].update(change)
                self.load(invalid)
        collection["review"] = record
        with self.assertRaises(ValueError):
            self.load(data)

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
