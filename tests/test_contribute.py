from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import stat
from types import SimpleNamespace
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

    def write_note(self, artifact):
        draft = dict(summary="Example summary", evidence=["First note", "Second note"],
                     limitations=["Example limit"], artifact=artifact)
        row = dict(task="voltage-attack", source="ohmic", kind="proposal", draft=draft)
        raw = (json.dumps(row, ensure_ascii=False, indent=2).replace("\n", "\r\n") + "\r\n").encode()
        self.target.write_bytes(raw)
        return raw

    def render(self, path, *, blocks=False):
        with patch.object(c.swarm, "ROOT", c.ROOT), redirect_stdout(StringIO()) as out:
            c.view(path, self.tasks, self.refs, blocks=blocks)
        return out.getvalue()

    def test_view_local_bytes_and_decoded_lines(self):
        self.tasks["voltage-attack"]["compare"] = "other"
        self.refs["other"] = dict(url="https://example.org/other")
        raw = self.write_note("first\r\n\r    3 Ω\n\tend\x1b[0m\n    ```ignored")
        text = self.render(self.target)
        for item in ("voltage-attack", "proposal", "ohmic", self.refs["other"]["url"],
                     sha256(raw).hexdigest(), "Summary", "Example summary", "Evidence",
                     "Limitations", "Example limit", "Artifact"):
            self.assertIn(item, text)
        self.assertLess(text.index("First note"), text.index("Second note"))
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\r", text)
        self.assertRegex(text, r"(?m)^ *1 \| first\n *2 \| *\n *3 \|     3 Ω\n *4 \| \tend")
        self.assertIn("No fenced blocks", self.render(self.target, blocks=True))
        self.assertEqual(self.target.read_bytes(), raw)

    def test_view_block_index_includes_fences_and_keeps_duplicate_labels(self):
        raw = self.write_note("inline ```py\r\n   ````python\nbody only\n```\n~~~~\n```` text\n`````\n"
                              "~~~python\n~~~\n```\n```\n~~~py\nunfinished")
        index = self.render(self.target, blocks=True)
        self.assertIn(sha256(raw).hexdigest(), index)
        self.assertIn("1  2-7  python\n2  8-9  python\n"
                      "3  10-11  (unlabelled)\n4  12-?  py (unclosed)", index)
        for body in ("Example summary", "First note", "Example limit", "body only", "unfinished"):
            self.assertNotIn(body, index)
        self.assertIn("13 | unfinished", self.render(self.target))

    def test_view_only_closes_on_spaces_and_tabs(self):
        self.write_note("~~~text\none\n~~~\u2028\ntwo\n~~~ \t")
        self.assertIn("1  1-5  text", self.render(self.target, blocks=True))
        self.assertIn("3 | ~~~\\u2028", self.render(self.target))

    def test_view_validates_before_display(self):
        raw = self.write_note("plain text")
        self.refs["other"] = dict(url="https://example.org/other")
        for bad in (raw.replace(b'"ohmic"', b'"other"'),
                    raw.replace(b'"artifact":', b'"artifact":"discarded","artifact":')):
            self.target.write_bytes(bad)
            for blocks in (False, True):
                with self.subTest(blocks=blocks, bad=bad), self.assertRaises(ValueError):
                    self.render(self.target, blocks=blocks)

    def test_view_rejects_same_name_outside_checkout_before_reading(self):
        raw = self.write_note("plain text")
        checkout = self.root / "checkout"
        local = checkout / self.target.relative_to(self.root)
        local.parent.mkdir(parents=True)
        local.write_bytes(raw)
        with patch.object(c, "ROOT", checkout):
            self.assertIn("plain text", self.render(local))
            with patch.object(Path, "open", side_effect=AssertionError("opened external file")):
                with self.assertRaises(ValueError):
                    self.render(self.target)

    def test_view_rejects_link_to_valid_record(self):
        self.write_note("plain text")
        link = self.base / "alias.json"
        try:
            link.symlink_to(self.target)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Cannot create symlinks: {exc}")
        with self.assertRaises(ValueError):
            self.render(link, blocks=True)

    def test_pack_and_check_reject_malformed_drafts(self):
        for payload in ("[]", '{"mode":"external","status":"draft"}',
                        '{"mode":"external","status":"draft","task":["voltage-attack"],"source":"ohmic","draft":{}}'):
            path = self.root / "bad-draft.json"
            path.write_text(payload, encoding="utf-8")
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                c.export(path, "bad", "proposal", self.tasks)
        with self.assertRaises(ValueError):
            c.check(dict(task=["voltage-attack"], source="ohmic", kind="proposal", draft={}), ["voltage-attack"], self.tasks)

    def test_reparse_point_handling_in_audit_export_and_read(self):
        self.write_note("plain text")
        orig, reparse = Path.lstat, getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        rp = lambda mode, tag: SimpleNamespace(st_mode=mode, st_file_attributes=reparse, st_reparse_tag=tag)
        draft = self.root / "draft.json"
        draft.write_text(json.dumps(dict(json.loads(self.text), mode="external", status="draft")), encoding="utf-8")
        with patch.object(c.swarm.stat, "FILE_ATTRIBUTE_REPARSE_POINT", reparse, create=True):
            with patch.object(Path, "lstat", lambda p: rp(stat.S_IFDIR if p == self.base else stat.S_IFREG, 0x9000001A) if p in (self.base, self.target) else orig(p)):
                c.audit(self.tasks, self.refs)
                self.assertEqual(c.read(self.target)["task"], "voltage-attack")
            with patch.object(Path, "lstat", lambda p: rp(stat.S_IFDIR, 0xA0000003) if p == self.base else orig(p)):
                with self.assertRaisesRegex(ValueError, "unexpected symlink"):
                    c.audit(self.tasks, self.refs)
                with self.assertRaisesRegex(ValueError, "unexpected symlink"):
                    c.export(draft, "escaped", "proposal", self.tasks)
            with patch.object(Path, "lstat", lambda p: rp(stat.S_IFREG, 0xA000000C) if p == self.target else orig(p)):
                with self.assertRaisesRegex(ValueError, "regular file"):
                    c.read(self.target)
