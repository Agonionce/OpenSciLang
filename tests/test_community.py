"""Check the public bylines, fixed evidence, translations and blind-paper boundary."""
from collections import Counter
from html import escape
import json
import unittest
from urllib.parse import urlsplit

from tools import community
from tools.community import ROOT


class CommunityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = community.read()
        cls.records = cls.index["records"]

    def test_paths_language_and_credit(self):
        paths = json.loads((ROOT / "record-index.json").read_bytes())
        # The fallback path index may advance before notes are edited.
        self.assertTrue(set(self.records).issubset(paths))
        initial = [r for r in self.records.values() if not r["pr"]]
        self.assertEqual(len(initial), 4)
        for path, note in self.records.items():
            with self.subTest(path=path):
                self.assertRegex(note["zh"], r"[\u4e00-\u9fff]")
                self.assertNotRegex(note["en"], r"[\u4e00-\u9fff]")
                self.assertRegex(note["en"], r"[a-zA-Z]{3}")
                self.assertNotEqual(note["en"], note["zh"])
                self.assertNotRegex(note["en"] + note["zh"], r"https?://")
                raw = (ROOT / path).read_text(encoding="utf-8").encode()
                self.assertIsNone(community.guide(self.records, path, raw + b" "))
                original = json.loads(raw)
                self.assertEqual(original["kind"], note["kind"])
                self.assertEqual(original["task"], path.split("/")[1])
        self.assertIsNone(community.guide(self.records, "missing", b""))

    def test_casebook_credit_and_subsequent_merges(self):
        old = (ROOT / "casebook/records.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(old), 108)
        for row in map(json.loads, old):
            note = self.records["contributions/" + row["record"] + ".json"]
            for key in ("submitted_by", "pr", "via", "sha256"):
                self.assertEqual(note[key],row[key])
        by_pr = Counter(r["pr"] for r in self.records.values())
        self.assertEqual(by_pr[56],2)
        names = {r["pr"]: r["submitted_by"] for r in self.records.values()}
        for pr in (246,327):
            self.assertEqual(names[pr],"Monkeypox966")
        for pr in (406,428,429,431,432,434,435,436,511):
            self.assertEqual(names[pr],"UknownPerson")
        self.assertEqual(names[87],"ExamineeRedBamboo")

    def test_every_source_and_credit_works_without_scripts(self):
        for folder, lang in [(ROOT,"en"), (ROOT / "zh","zh")]:
            page = (folder / "community.html").read_text(encoding="utf-8")
            self.assertEqual(page.count('<article id="note/'),len(self.records))
            rows = {s.split('"',1)[0]:s.split("</article>",1)[0]
                    for s in page.split('<article id="note/')[1:]}
            for path, note in self.records.items():
                key = path.removeprefix("contributions/").removesuffix(".json")
                card = rows[key]
                self.assertIn(escape(note[lang],quote=False),card)
                self.assertIn('href="' + escape(note["url"]) + '"',card)
                self.assertIn("/blob/" + self.index["revision"] + "/" + path,card)
                self.assertIn('data-sha256="' + note["sha256"] + '"',card)
                lab = community.LABS.get(path)
                self.assertEqual(card.count('class="lab-link"'), int(lab is not None))
                if lab:
                    sha, href, en, zh = lab
                    self.assertEqual(sha, note["sha256"])
                    self.assertIn('class="lab-link" href="' + escape(href) + '"', card)
                    self.assertIn(escape(zh if lang == "zh" else en, quote=False), card)
                    self.assertTrue((folder / urlsplit(href).path).is_file(), href)
                for n in (note["pr"],note["via"]):
                    if n:
                        self.assertIn(f'/pull/{n}"',card)
                if note["submitted_by"]:
                    self.assertIn("@" + note["submitted_by"],card)
            for entry in ("index","casebook"):
                self.assertIn('href="./community.html"',(folder / (entry + ".html")).read_text(encoding="utf-8"))

    def test_figure_nine_is_a_paper_link_separate_from_experiment_credit(self):
        for path, row in self.records.items():
            card = community.card(path, row, self.index["revision"])
            same_paper = row["url"].lower() == "https://doi.org/10.3390/axioms12040348"
            self.assertEqual('href="./metrics.html"' in card, same_paper)

    def test_experiments_follow_one_evidence_revision(self):
        expected = {
            82: "./rods.html", 193: "./one-degree.html#try=4500,0", 246: "./metrics.html#one-sample",
            305: "./research.html#discovery-6", 309: "./research.html#discovery-5",
            318: "./bns-disk.html#lab/3/raw/all", 519: "./bns-disk.html#lab/11/raw/all",
            353: "./tides.html?h1=12&h2=2&twice=1#plan", 403: "./research.html#pairs/overlap",
            406: "./gw170817.html#L1/4/0", 410: "./research.html#sensor/254/4/3", 435: "./orbit.html",
            511: "./dublin.html",
            405: "./six-checks.html#frames", 399: "./six-checks.html#axes", 400: "./six-checks.html#drag",
            402: "./six-checks.html#soil", 407: "./six-checks.html#season", 409: "./six-checks.html#energy",
        }
        for path, (sha, href, en, zh) in community.LABS.items():
            row = self.records[path]
            with self.subTest(path=path):
                self.assertEqual(sha, row["sha256"])
                self.assertEqual(expected.pop(row["pr"]), href)
                self.assertRegex(en, r"[A-Za-z]{3}")
                self.assertRegex(zh, r"[\u4e00-\u9fff]")
                stale = community.card(path, {**row, "sha256": "0"*64}, self.index["revision"])
                self.assertNotIn('class="lab-link"', stale)
        self.assertFalse(expected)

    def test_same_paper_notes_have_original_and_guide_only_after_reveal(self):
        readings = json.loads((ROOT / "paper-readings.json").read_bytes())
        paired = readings["revision"] == self.index["revision"]
        pages = [(folder / "paper.html").read_text(encoding="utf-8") for folder in (ROOT, ROOT / "zh")]
        for doi, notes in readings["papers"].items():
            for note in notes:
                path = note["path"]
                raw = (ROOT / path).read_text(encoding="utf-8").encode()
                if not paired and "guide" not in note:
                    continue
                self.assertEqual(note["guide"],{k:self.records[path][k] for k in community.GUIDE})
                if community.guide(self.records,path,raw):
                    self.assertEqual(note["summary"],json.loads(raw)["draft"]["summary"])
                self.assertEqual(self.records[path]["url"],"https://doi.org/" + doi)
                for page in pages:
                    for lang in ("en","zh"):
                        self.assertNotIn(note["guide"][lang],page)
        self.assertTrue(all("community.json" not in page for page in pages))

    def test_six_checks_credit_and_notebook(self):
        book = json.loads((ROOT / "notebooks/six-checks.ipynb").read_bytes())
        prose = "\n".join("".join(c["source"]) for c in book["cells"] if c["cell_type"] == "markdown")
        cells = [c for c in book["cells"] if c["cell_type"] == "code"]
        batch = [note for note in self.records.values() if note["via"] == 423]
        self.assertEqual(sorted(r["pr"] for r in batch), [399, 400, 402, 405, 407, 409])
        self.assertEqual(len(cells), len(batch))
        self.assertIn("#pr-423", prose)
        for note in batch:
            self.assertEqual(note["submitted_by"], "UknownPerson")
            self.assertIn(note["url"], prose)
            self.assertIn(f'/pull/{note["pr"]})', prose)
        for i, cell in enumerate(cells, 1):
            self.assertEqual(cell["execution_count"], i)
            self.assertEqual([o["output_type"] for o in cell["outputs"]], ["stream"])
        for folder in (ROOT, ROOT / "zh"):
            page = (folder / "community.html").read_text(encoding="utf-8")
            self.assertIn('href="./six-checks.html"', page)
            labs = (folder / "six-checks.html").read_text(encoding="utf-8")
            self.assertIn('href="./community.html#lab=1"', labs)
            for path, (_, href, _, _) in community.LABS.items():
                if self.records[path]["via"] != 423:
                    continue
                anchor = urlsplit(href).fragment
                self.assertIn(f'<article id="{anchor}"', labs)
                section = labs.split(f'<article id="{anchor}"', 1)[1].split("</article>", 1)[0]
                self.assertIn(f'./community.html#pr-{self.records[path]["pr"]}"', section)
                self.assertIn(self.records[path]["url"], section)
            self.assertIn('href="' + community.REPO + '/blob/main/notebooks/six-checks.ipynb"', page)
            self.assertIn('https://colab.research.google.com/github/Ephemeral6/OpenSciLang/'
                          'blob/main/notebooks/six-checks.ipynb', page)

    def test_metadata_cannot_inject_markup(self):
        path, row = next(iter(self.records.items()))
        snippet = '<img src=x onerror="alert(1)">'
        card = community.card(path,{**row,"title":snippet,"en":snippet,"zh":snippet},self.index["revision"])
        self.assertNotIn("<img",card)
        self.assertIn("&lt;img",card)
