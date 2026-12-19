from collections import Counter
import hashlib
import unittest

import swarm
from tools import first_wave


class FirstWaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks, cls.sources = swarm.load_catalog(swarm.ROOT / "catalog.json")
        cls.plan = first_wave.plan()

    def test_schedulable_and_balanced(self):
        ids = self.plan["task_ids"]
        self.assertEqual(ids, [row["id"] for row in self.plan["tasks"]])
        self.assertEqual(len(ids), 100)
        self.assertLessEqual(len(ids), swarm.MAX_BATCH)
        selected = swarm.select(self.tasks, ids)
        self.assertEqual(len(selected), 100)
        self.assertTrue(all(not task["depends"] for task in selected.values()))
        tracks = {t["track"] for t in self.tasks.values() if "track" in t}
        self.assertEqual(Counter(t["track"] for t in selected.values()), dict.fromkeys(tracks, 2))
        self.assertEqual(Counter(t["role"] for t in selected.values()), dict.fromkeys(swarm.ROLES, 20))

    def test_nonoverlapping_reading_lists(self):
        references = []
        rows = self.plan["tasks"]
        for paired, single in zip(rows[::2], rows[1::2]):
            self.assertEqual(paired["track"], single["track"])
            self.assertNotEqual(paired["role"], single["role"])
            self.assertIn(single["role"], {"reader", "critic", "modeler"})
            self.assertNotIn("comparison_url", single)
            for row in (paired, single):
                task = self.tasks[row["id"]]
                brief = swarm.brief(task, self.sources, {})
                self.assertEqual(row["source_url"], brief["source"]["url"])
                self.assertEqual(row.get("comparison_url"), brief.get("comparison_source", {}).get("url"))
                references.append(row["source_url"])
            references.append(paired["comparison_url"])
        self.assertEqual(len(set(references)), 150)
        self.assertTrue(all(url.startswith("https://doi.org/10.") for url in references))

    def test_deterministic_against_catalog_order(self):
        reversed_tasks = dict(reversed(list(self.tasks.items())))
        chosen = first_wave.choose(reversed_tasks, self.sources)
        self.assertEqual([task["id"] for task in chosen], self.plan["task_ids"])
        digest = hashlib.sha256((swarm.ROOT / "atlas.json").read_bytes()).hexdigest()
        self.assertEqual(self.plan["atlas_sha256"], digest)
