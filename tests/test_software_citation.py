"""Check how the same public release is identified by each citation format."""
import json
from pathlib import Path
import re
import unittest

from tools import software_citation as sw

ROOT = Path(__file__).resolve().parents[1]


class SoftwareCitationTest(unittest.TestCase):
    def test_release_record(self):
        record = json.loads((ROOT / "codemeta.json").read_bytes())
        self.assertEqual(record["@type"], "SoftwareSourceCode")
        self.assertEqual(record["author"][0]["name"], sw.AUTHOR)
        self.assertEqual(record["version"], sw.VERSION)
        self.assertRegex(sw.COMMIT, r"^[a-f0-9]{40}$")
        self.assertEqual(record["@id"], sw.REPO + "/releases/tag/v" + sw.VERSION)
        self.assertEqual(record["identifier"], sw.REPO + "/tree/" + sw.COMMIT)
        self.assertEqual(record["datePublished"], sw.PUBLISHED.isoformat())
        self.assertIn(sw.COMMIT, record["downloadUrl"])
        cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        for field, value in (("version", sw.VERSION), ("commit", sw.COMMIT),
                             ("date-released", sw.PUBLISHED), ("repository-artifact", sw.RELEASE)):
            self.assertIn(f'{field}: "{value}"', cff.splitlines())

    def test_downloaded_software_records(self):
        bib = (ROOT / "citation/openscilang.bib").read_text(encoding="utf-8")
        ris = (ROOT / "citation/openscilang.ris").read_text(encoding="utf-8")
        self.assertTrue(bib.startswith("@software{"))
        self.assertIn("author = {{" + sw.AUTHOR + "}}", bib)
        self.assertIn("version = {" + sw.VERSION + "}", bib)
        self.assertIn("url = {" + sw.RELEASE + "}", bib)
        fields = dict(re.findall(r"^([A-Z0-9]{2})  - (.+)$", ris, re.MULTILINE))
        self.assertEqual(fields["TY"], "COMP")
        self.assertEqual(fields["AU"], sw.AUTHOR)
        self.assertEqual(fields["ET"], sw.VERSION)
        self.assertEqual(fields["DA"], sw.PUBLISHED.strftime("%Y/%m/%d"))
        self.assertEqual(fields["UR"], sw.RELEASE)
        for text in (bib, ris):
            self.assertIn(sw.COMMIT, text)

    def test_citations_work_without_scripts_in_both_languages(self):
        for folder, prefix in (("", "./"), ("zh/", "../")):
            html = (ROOT / folder / "index.html").read_text(encoding="utf-8")
            section = html.split('<section id="cite"')[1].split("</section>")[0]
            self.assertIn(sw.citation_line(), section)
            for filename, _ in sw.outputs():
                self.assertIn(f'href="{prefix}{filename}" download', section)
            self.assertIn('href="./casebook.html#dataset"', section)
            self.assertIn(f'rel="describedby" href="{sw.SITE}codemeta.json"', html)
