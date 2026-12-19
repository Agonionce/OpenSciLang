"""Check dataset identity, discoverability and separation of solver/reviewer files."""
import hashlib
import json
import re
import unittest

from tools import casebook as cb, casebook_metadata as meta


def schema(page):
    (document,) = re.findall(r'<script type="application/ld\+json">(.*?)</script>', page)
    return json.loads(document)


class DatasetDiscovery(unittest.TestCase):
    def test_bilingual_dataset_metadata(self):
        for name in ("casebook", "explorer", "rounding"):
            ids = set()
            for prefix in ("", "zh/"):
                with self.subTest(name=name, prefix=prefix):
                    page = (cb.ROOT / prefix / (name + ".html")).read_text(encoding="utf-8")
                    data = schema(page)
                    self.assertEqual(data["@type"].removeprefix("sc:"), "Dataset")
                    self.assertTrue(data["name"].strip())
                    self.assertTrue(50 <= len(data["description"].strip()) <= 5000)
                    self.assertTrue(data["@id"].startswith("https://"))
                    ids.add(data["@id"])
                    self.assertTrue(data["distribution"])
                    for item in data["distribution"]:
                        self.assertTrue(item["contentUrl"].startswith("https://"))
                        self.assertTrue(item["encodingFormat"])
            self.assertEqual(len(ids), 1)

    def test_croissant_prompts_are_paired_and_exclude_the_review_index(self):
        manifest = json.loads((cb.BOOK / "croissant.json").read_bytes())
        self.assertEqual(manifest, meta.inputs())
        self.assertEqual(manifest["conformsTo"], "http://mlcommons.org/croissant/1.0")
        self.assertNotIn("records.jsonl", json.dumps(manifest))
        self.assertNotIn("contributions/", json.dumps(manifest))
        self.assertIn(meta.RELEASE, manifest["citeAs"])
        self.assertNotEqual(meta.EDITION, cb.REV)
        bib = (cb.BOOK / "casebook-01.bib").read_text(encoding="utf-8")
        guide = (cb.BOOK / "DATA.md").read_text(encoding="utf-8")
        for token in (meta.EDITION, meta.RELEASE, meta.TITLE, meta.AUTHOR):
            self.assertIn(token, bib)
            self.assertIn(token, guide)
        groups = ["sources-en", "sources-zh"]
        self.assertEqual([x["@id"] for x in manifest["recordSet"]], groups)
        self.assertEqual([x["@id"] for x in manifest["distribution"]], [g+".jsonl" for g in groups])
        order = []
        for data, fields in zip(manifest["distribution"], manifest["recordSet"], strict=True):
            file = data["@id"]
            raw = (cb.BOOK / file).read_bytes()
            self.assertEqual(data["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertIn(data["sha256"], guide)
            self.assertEqual(data["contentSize"], f"{len(raw)} B")
            self.assertEqual(data["contentUrl"], meta.FILES+file)
            self.assertIn("/"+meta.EDITION+"/casebook/", data["contentUrl"])
            self.assertEqual([f["name"] for f in fields["field"]], ["id", "input"])
            for field in fields["field"]:
                self.assertEqual(field["source"]["fileObject"]["@id"], file)
                self.assertEqual(field["source"]["extract"]["column"], field["name"])
            order.append([json.loads(line)["id"] for line in raw.splitlines()])
        self.assertEqual(*order)
        self.assertCountEqual(order[0], cb.read()[1])

    def test_search_data_describes_the_full_edition(self):
        for lang, prefix in (("en",""), ("zh","zh/")):
            text = (cb.ROOT / prefix / "casebook.html").read_text(encoding="utf-8")
            data = schema(text)
            self.assertEqual(data["identifier"], meta.RELEASE)
            self.assertEqual(data["datePublished"], meta.PUBLISHED)
            self.assertIn(cb.REV, data["isBasedOn"])
            self.assertEqual(data["url"], cb.SITE + prefix + "casebook.html")
            self.assertCountEqual([x["contentUrl"] for x in data["distribution"]],
                                  [meta.FILES+f+".jsonl" for f in ("sources-en","sources-zh","records")])
            self.assertIn(f'group = "sources-{lang}"</span>', text)
            self.assertIn("casebook/croissant.json", text)
            self.assertIn("casebook/casebook-01.bib", text)
            self.assertIn("example=paper#mcp", text)
            self.assertIn("example=paper#mcp", (cb.ROOT / prefix / "index.html").read_text(encoding="utf-8"))
