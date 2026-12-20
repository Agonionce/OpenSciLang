"""Check the direct six-sample calculation against reduced identities."""
from fractions import Fraction as F
from pathlib import Path
import unittest

from audits.diffusion.probe import POINTS, probe


class DiffusionProbeTests(unittest.TestCase):
    def test_three_stencils_against_exact_solution(self):
        for n in (2, 6, 8, 1024, 10**6):
            x = F(n, n + 1)
            m = (1 + x**2) / 2
            for a, r in POINTS:
                k, e24, e27, control = probe(n, a, r)
                b = r**2 / 8
                u, v = a - b, a*x - b*x**2
                rate = -a*x**2/(1+x) + b*x**2
                self.assertEqual(k, F(2*n+1, n**2))
                self.assertEqual(e24, rate + u*m/2 - b*m**2/2)
                self.assertEqual(e27, rate + u*(1+m)/4 - b/2)
                self.assertEqual(control, rate + (u+v)*m/4 - b*m**2/2)

    def test_isolated_cancellations(self):
        for n in (4, 10, 32, 1024):
            z = F(n, n + 1)
            k, e24, _, _ = probe(n, 1, 2)
            self.assertEqual(e24, (1-z)**3 * (z**2 + 4*z + 1) / (16*(1+z)))
            _, _, e27, _ = probe(n, F(7, 16), 1)
            self.assertEqual(e27, 7*(1-z)**2 * (3*z+1) / (128*(1+z)))
            # At the second radius the joint remainder ratios grow without
            # the isolated cancellation. The general proof is in the audit.
            h = F(1, n**2)
            _, s, t, control = probe(n, F(7, 16), F(1, 2))
            self.assertGreater(s/(k*k+h*h), F(n, 100))
            self.assertGreater(t/(k*k+h), F(n, 100))
            self.assertLess(abs(control), k*k)

    def test_public_prompt_contains_source_only(self):
        root = Path(__file__).resolve().parents[1]
        folder = root / "audits/diffusion"
        article = "https://www.mdpi.com/2227-7390/14/2/285"
        js = (root / "web/research/research.js").read_text(encoding="utf-8")
        for filename, guide in (("open.txt", "README.md"), ("open.zh.txt", "zh.md")):
            prompt = (folder / filename).read_text(encoding="utf-8").strip()
            instruction, url, limits = prompt.split("\n\n")
            self.assertEqual(url, article)
            for part in (instruction, url, limits):
                self.assertIn(part, js)
            self.assertFalse(any(hint in prompt for hint in ("(27)", "（27）", "7/16", "github.com")))
            review = (folder / guide).read_text(encoding="utf-8")
            for item in (filename, "reader-a.md", "reader-b.md", "probe.py"):
                self.assertIn(f"]({item})", review)
                self.assertTrue((folder / item).is_file())

    def test_require_interior_grid_points(self):
        for args in [(1, 1, 1), (3, 1, 1), (2, 1, 0), (2, 1, 3)]:
            with self.assertRaises(ValueError):
                probe(*args)
