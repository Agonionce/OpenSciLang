"""Recompute the release counts from the original JSON without running notebook code."""
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
import re
import unittest

from tools.localize_site import ROOT, address


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


class DatasetTests(unittest.TestCase):
    def test_localized_landing_pages(self):
        for zh in (False, True):
            page = ROOT / ("zh" if zh else "") / "explorer.html"
            html = page.read_text("utf-8")
            schema = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html)[1])
            self.assertEqual(schema["@type"], "Dataset")
            self.assertEqual(schema["url"], address("explorer", zh))
            self.assertIn(schema["description"], html)
            self.assertEqual(schema["version"], "2026-12-19")
            self.assertEqual({entry["encodingFormat"] for entry in schema["distribution"]},
                             {"text/csv", "application/json"})
            for entry in schema["distribution"]:
                self.assertTrue(entry["contentUrl"].startswith(
                    "https://github.com/Ephemeral6/OpenSciLang/releases/download/atlas-2026-12-19/"))
                if entry["encodingFormat"] == "text/csv":
                    self.assertIn('href="' + entry["contentUrl"] + '"', html)
            flags = json.loads(re.search(r'<script id="atlas-review"[^>]*>(.*?)</script>', html)[1])
            self.assertEqual(flags, json.loads((ROOT / "atlas-flags.json").read_bytes()))
            for note in flags.values():
                self.assertIn(note["basis"], {"title", "publisher"})
                self.assertRegex(note["url"], r"^https://(www\.mdpi\.com|doi\.org)/")

    def test_published_split(self):
        data = json.loads((ROOT / "atlas.json").read_bytes())
        owner = {t["source"]: t["id"] for t in data["tasks"]}
        pairs = [(t["id"], owner[t["compare"]]) for t in data["tasks"] if "compare" in t]
        ids = set(owner.values())
        topics = {t["id"]: t["question"] for t in data["tracks"]}
        self.assertEqual(len({t.get("question") or topics[t["track"]] for t in data["tasks"]}), 53)
        self.assertEqual(Counter(s["version"] for s in data["sources"]), {"vor":9972, "am":28})
        self.assertEqual(sum(s["year"] >= 2020 for s in data["sources"]), 8542)
        self.assertEqual(sum(s["url"].startswith("https://doi.org/10.3390/") for s in data["sources"]), 5584)

        parent = {k:k for k in ids}

        def find(k):
            while parent[k] != k:
                parent[k] = parent[parent[k]]
                k = parent[k]
            return k

        for a, b in pairs:
            left, right = sorted((find(a), find(b)))
            parent[right] = left
        groups = defaultdict(set)
        for k in ids:
            groups[find(k)].add(k)
        self.assertEqual((len(groups), max(map(len, groups.values()))), (4738, 94))

        def rank(k):
            return digest("atlas-v1/" + k)

        held = set(sorted(ids, key=rank)[:2000])
        by_group = set()
        for k in sorted(groups, key=rank):
            if len(by_group) + len(groups[k]) <= 2000:
                by_group.update(groups[k])

        def counts(test):
            into = {b for a, b in pairs if a not in test and b in test}
            out = {b for a, b in pairs if a in test and b not in test}
            return len(test), len(into), len(into | out), sum((a in test) != (b in test) for a, b in pairs)

        self.assertEqual(counts(held), (2000, 637, 1518, 1871))
        self.assertEqual(counts(by_group), (2000, 0, 0, 0))
        buf = io.StringIO(newline="")
        writer = csv.writer(buf)
        writer.writerow(["task_id", "group_id", "row_split", "group_split"])
        for i in sorted(ids):
            writer.writerow([i, find(i), "held" if i in held else "work",
                             "held" if i in by_group else "work"])
        self.assertEqual(digest(buf.getvalue()),
                         "e6d1b5aea6ce25e37c084b8426a08313c512848e01fe384d47de3aa4068dc9dc")
        cells = json.loads((ROOT / "notebooks/atlas.ipynb").read_bytes())["cells"]
        report = next(c for c in cells if c["id"] == "components")
        output = "".join("".join(o["text"]) for o in report["outputs"])
        self.assertRegex(output, r"Held-out primary DOIs in work\s+637\s+0")
        self.assertRegex(output, r"All shared DOIs\s+1,518\s+0")
        self.assertRegex(output, r"Comparison links across sets\s+1,871\s+0")
