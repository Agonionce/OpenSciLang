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


class EvidenceIntegrityTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory(dir=c.ROOT)
        self.addCleanup(root.cleanup)
        note = c.ROOT / "contributions/voltage-attack/narrow-sum.json"
        self.text = note.read_text(encoding="utf-8")
        self.tasks = {"voltage-attack": dict(source="ohmic", issue=6, example="narrow-sum")}
        self.refs = {"ohmic": dict(title="Textbook", url="https://example.org", locator="§9.4")}
        self.root = Path(root.name)
        self.base = self.root / "contributions/voltage-attack"
        self.base.mkdir(parents=True)
        self.target = self.base / note.name
        self.patch_root = patch.object(c, "ROOT", self.root)
        self.patch_root.start()
        self.addCleanup(self.patch_root.stop)

    def test_catalog_requires_the_specific_note_even_when_another_exists(self):
        other = self.base / "another.json"
        other.write_text(self.text, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "voltage-attack/narrow-sum.json"):
            c.audit(self.tasks, self.refs)
        other.rename(self.target)
        c.audit(self.tasks, self.refs)

    def test_nested_evidence_cannot_be_overwritten_by_another_field(self):
        original = json.dumps(json.loads(self.text))
        for key in ("source", "evidence", "limitations"):
            with self.subTest(key=key):
                duplicate = original.replace(f'"{key}":', f'"{key}": "lost", "{key}":', 1)
                self.target.write_text(duplicate, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, f"duplicate JSON field '{key}'"):
                    c.audit(self.tasks, self.refs)

    def test_pack_rejects_conflicting_draft_before_writing(self):
        path = self.root / "draft.json"
        draft = dict(json.loads(self.text), mode="external", status="draft")
        path.write_text('{"mode": "demo", ' + json.dumps(draft)[1:], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate JSON field 'mode'"):
            c.export(path, "narrow-sum", "proposal", self.tasks)
        self.assertFalse(self.target.exists())
