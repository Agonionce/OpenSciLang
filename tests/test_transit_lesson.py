"""Keep both handouts usable independently of the worked audit."""
from base64 import b64decode
from fractions import Fraction
import json
import re
import unittest

from tools.transit_lesson import DOI, LESSON, ROOT, SITE, SOURCE, outputs


def scores(name):
    row = json.loads((SOURCE / name).read_text(encoding="utf-8"))
    tn, fp, fn, tp = (row[k] for k in ("tn", "fp", "fn", "tp"))
    n = tn + fp + fn + tp
    accuracy = Fraction(100 * (tn + tp), n)
    tss = Fraction(tp, tp + fn) - Fraction(fp, tn + fp)
    return n, min(tp + fn, tn + fp), accuracy, tss


class LessonTests(unittest.TestCase):
    def test_pages_and_print_copies(self):
        self.assertEqual(len(list(outputs())), 4)
        for path, expected in outputs():
            self.assertTrue(expected == path.read_text(encoding="utf-8"), path.name)
            self.assertIn(DOI, expected)
            self.assertNotRegex(expected, r"<script\s+src|<form|fetch\(|localStorage|sessionStorage")
            for suffix in (".pdf", "-letter.pdf"):
                pdf = (LESSON / (path.stem + suffix)).read_bytes()
                self.assertTrue(pdf.startswith(b"%PDF-"))
                self.assertNotIn(b"file://", pdf)
                self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 1)
                self.assertIn(DOI.encode(), pdf)

    def test_student_files_do_not_include_a_key(self):
        for lang in ("zh", "en"):
            student = LESSON / f"transit-{lang}.html"
            html = student.read_text(encoding="utf-8")
            self.assertEqual(html.count("<textarea "), 4)
            self.assertEqual(html.count("<label for="), 4)
            for count in ("149,310", "463", "2,475", "147,752", "99.02%", "0.97"):
                self.assertIn(count, html)
            for answer in ("0.98", "2,955", "0.975", "98,000", "118,200", "0.965", "2,940",
                           "guide-", "metrics.html", "github.com/", "data:image", "0.980433587"):
                self.assertNotIn(answer, html)
            guide = (LESSON / f"guide-{lang}.html").read_text(encoding="utf-8")
            self.assertIn(f'href="{SITE}lesson/{student.name}"', guide)
            qr = re.search(r'src="data:image/png;base64,([^"]+)"', guide)
            self.assertEqual(b64decode(qr[1]), (LESSON / f"join-{lang}.png").read_bytes())
            for page in ("index", "metrics"):
                folder = ROOT / "zh" if lang == "zh" else ROOT
                main = (folder / (page + ".html")).read_text(encoding="utf-8")
                for item in ("transit", "guide"):
                    self.assertIn(f'href="{SITE}lesson/{item}-{lang}.html"', main)

    def test_rubric_against_exact_counts(self):
        n, small, acc, tss = scores("figure9.json")
        self.assertEqual((n, small), (300000, 149773))
        self.assertEqual(scores("control.json"), (n, 98000, Fraction("99.02"), Fraction("0.97")))
        errors = [n * (1 - Fraction(a) / 100) for a in ("99.025", "99.015")]
        self.assertEqual(errors, [2925, 2955])
        lower = 1 - errors[1] / small
        self.assertGreater(lower, Fraction("0.975"))
        self.assertEqual(1 - errors[1] / 118200, Fraction("0.975"))
        self.assertTrue(Fraction("0.965") < 1 - errors[1] / 118199 < Fraction("0.975"))
        for lang in ("en", "zh"):
            text = (LESSON / f"guide-{lang}.html").read_text(encoding="utf-8")
            for output in (f"{float(acc):.6f}%", f"{float(tss):.9f}", f"{float(lower):.6f}",
                           "2,925", "2,955", "118,199", "118,200", "202,000", "95,060"):
                self.assertIn(output, text)
