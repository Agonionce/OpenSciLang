"""Check the published edition without requiring git history or network access."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools import casebook as cb


class CasebookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.sources = cb.read()

    def test_metadata_coverage_and_attribution(self):
        self.assertEqual(len(self.rows), 108)
        self.assertEqual(len({r["record"].split("/")[0] for r in self.rows}), 85)
        self.assertEqual(len(self.sources), 79)
        self.assertEqual(sum(s["url"].startswith("https://doi.org/") for s in self.sources.values()), 65)
        self.assertEqual(Counter(r["kind"] for r in self.rows),
                         {"counterexample":30, "negative-result":6, "proposal":65, "replication":7})
        self.assertEqual({(r["pr"],r["via"],r["submitted_by"]) for r in self.rows if r["via"]},
                         {(87,89,"ExamineeRedBamboo"),(93,98,"UknownPerson")})
        self.assertEqual(sum(r["pr"] is None for r in self.rows), 4)
        self.assertIn(cb.REV, (cb.ROOT / "web/papers/casebook.js").read_text(encoding="utf-8"))
        for r in self.rows:
            with self.subTest(record=r["record"]):
                self.assertRegex(r["record"], r"^[a-z0-9_-]+/[a-z0-9-]+$")
                self.assertRegex(r["sha256"], r"^[a-f0-9]{64}$")
                self.assertRegex(r["en"], r"^[^<>]+\?$")
                self.assertRegex(r["zh"], r"[一-龥].+？$")
                if r["pr"]:
                    self.assertRegex(r["submitted_by"], r"^[a-zA-Z0-9-]+$")
                else:
                    self.assertIsNone(r["submitted_by"])
                # A later replacement may be different. Only a matching blob may
                # be displayed inline. A new PR need not edit this snapshot.
                path = cb.ROOT / "contributions" / (r["record"]+".json")
                if path.is_file() and not path.is_symlink():
                    raw = path.read_text(encoding="utf-8")
                    if hashlib.sha256(raw.encode()).hexdigest() == r["sha256"]:
                        doc = json.loads(raw)
                        self.assertEqual(doc["task"], r["record"].split("/")[0])
                        self.assertEqual(doc["kind"], r["kind"])
                        self.assertEqual(doc["source"], r["source"])

    def test_only_citations_and_common_instructions_reach_a_solver(self):
        instructions = json.loads((cb.BOOK / "instructions.json").read_text(encoding="utf-8"))
        for lang in ("en","zh"):
            packets = list(cb.prompts(self.sources,lang))
            self.assertEqual(len(packets),len(self.sources))
            self.assertCountEqual([item["id"] for item in packets],self.sources.keys())
            for packet in packets:
                self.assertEqual(set(packet),{"id","input"})
                s = self.sources[packet["id"]]
                self.assertEqual(packet["input"],f'{s["title"]} ({s["year"]})\n{s["url"]}\n\n{instructions[lang]}')

    def test_both_site_indexes_include_every_question_without_javascript(self):
        for lang in ("en","zh"):
            page = (cb.ROOT / ("zh" if lang == "zh" else "") / "casebook.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("<li>"),len(self.sources))
            self.assertEqual(page.count("data-record="),len(self.rows))
            for row in self.rows:
                self.assertIn(f'data-record="{row["record"]}"',page)
                self.assertIn(row[lang],page)

    def test_static_catalog_and_portable_edition(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "book.zip"
            cb.build(path)
            with ZipFile(path) as archive:
                self.assertEqual(set(archive.namelist()),{"LICENSE","README.md","METHOD.md","instructions.json",
                                                        "records.jsonl","sources-zh.jsonl","sources-en.jsonl"})
                for name, data in cb.generated():
                    self.assertTrue((cb.BOOK/name).read_text(encoding="utf-8") == data, name)
                    self.assertTrue(archive.read(name).decode("utf-8") == data, name)
                index = archive.read("README.md").decode("utf-8")
                for r in self.rows:
                    self.assertIn("#record="+r["record"]+")",index)
                    self.assertIn("/"+cb.REV+"/contributions/"+r["record"]+".json",index)
