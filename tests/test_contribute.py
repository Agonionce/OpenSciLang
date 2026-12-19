from copy import deepcopy
import json
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import contribute as c


class ContributionTests(unittest.TestCase):
    def setUp(self):
        self.tasks, _ = c.swarm.load_catalog(c.ROOT / "catalog.json")
        self.row = c.read(c.ROOT / "contributions/voltage-attack/narrow-sum.json")

    def test_no_unsupported_claims(self):
        for key, value in [("kind", "verified"), ("status", "proved"), ("source", "unknown")]:
            with self.assertRaises(ValueError):
                c.check({**self.row, key:value}, self.row["task"], self.tasks)
        for key, value in [("summary", "[DEMO]"), ("evidence", []), ("limitations", [])]:
            r = deepcopy(self.row)
            r["draft"][key] = value
            with self.assertRaises(ValueError):
                c.check(r, r["task"], self.tasks)

    def test_pack_once(self):
        with TemporaryDirectory(dir=c.ROOT) as directory, patch.object(c, "ROOT", Path(directory)):
            p = c.ROOT / "draft.json"
            for mode in ("demo", "external"):
                p.write_text(json.dumps(dict(self.row, mode=mode, status="draft")), encoding="utf-8")
                if mode == "demo":
                    with self.assertRaises(ValueError):
                        c.export(p, "test", "proposal", self.tasks)
                else:
                    c.export(p, "test", "proposal", self.tasks)
                    with self.assertRaises(FileExistsError):
                        c.export(p, "test", "proposal", self.tasks)
                    with self.assertRaises(ValueError):
                        c.export(p, "../test", "proposal", self.tasks)
