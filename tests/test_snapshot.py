"""Acceptance checks over the actual published snapshot rather than a generated fixture."""
from collections import Counter
import hashlib
import json
import unittest

from tools.build_atlas import canonical
import swarm


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = swarm.ROOT / 'atlas.json'
        cls.meta = json.loads((swarm.ROOT/'atlas.provenance.json').read_bytes())
        cls.tasks, cls.refs = swarm.load_catalog(swarm.ROOT/'catalog.json')
        cls.candidates = [t for t in cls.tasks.values() if "track" in t]

    def test_snapshot(self):
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), self.meta["sha256"])
        self.assertEqual(len(self.candidates), self.meta["candidates"])
        self.assertGreaterEqual(len(self.tasks), 9000)
        counts = Counter(t["track"] for t in self.candidates)
        self.assertEqual(set(counts), set(self.meta["queries"]))
        self.assertEqual(len({t["brief"] for t in self.candidates}), len(self.candidates))
        self.assertEqual({t["issue"] for t in self.candidates}, {self.meta["issue"]})

    def test_reference_keys(self):
        names = set()
        for t in self.candidates:
            ref = self.refs[t["source"]]
            self.assertTrue(ref["url"].startswith("https://doi.org/10."))
            doi = ref["url"].removeprefix("https://doi.org/")
            self.assertEqual(t["id"], t["track"] + "-" + hashlib.sha256(doi.encode()).hexdigest()[:12])
            names.add(canonical(ref["title"]))
        self.assertEqual(len(names),len(self.candidates))

    def test_comparisons(self):
        sources = {t["source"]:t["track"] for t in self.candidates}
        pairs = set()
        for t in self.candidates:
            if "compare" in t:
                self.assertEqual(sources[t["compare"]],t["track"])
                key = frozenset((t["source"],t["compare"]))
                self.assertNotIn(key,pairs)
                pairs.add(key)
                self.assertEqual(swarm.brief(t,self.refs,{})["comparison_source"]["id"],t["compare"])
        self.assertGreater(len(pairs),0)
