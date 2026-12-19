"""Independent checks for the finite velocity search and its published results."""
import json
from pathlib import Path
import unittest

from tools.velocity import reference
from tools.velocity_arena import census, run


REPORT = Path(__file__).resolve().parents[1] / "docs" / "velocity-run.json"


class VelocityArenaTests(unittest.TestCase):
    def test_unreachable_product_hides_relaxed_threshold(self):
        hits, misses = census(256)
        self.assertIn((16, 16), hits[256])
        # 257 is prime and neither input can exceed 255.
        self.assertNotIn(257, hits.keys() | misses.keys())
        self.assertIn((2, 129), misses[258])
        self.assertEqual((max(hits), min(misses)), (256, 258))

    def test_one_part_per_thousand(self):
        hits, misses = census(1000)
        self.assertEqual(sum(map(len, hits.values())), 795)
        self.assertEqual((max(hits), min(misses)), (65, 66))
        self.assertEqual(len(misses[66]), 8)
        for product, expected, pairs in [(65, True, hits[65]), (66, False, misses[66])]:
            for p, q in pairs:
                self.assertEqual(p*q, product)
                self.assertIs(reference(p, q)[2], expected)

    def check_trace(self, row):
        self.assertTrue(row["trace"])
        for threshold, p, q, expected in row["trace"]:
            classical, einstein, _ = reference(p, q)
            self.assertIs(expected, abs(classical - einstein)*row["denominator"] <= einstein)
            self.assertIsNot(expected, p*q <= threshold)
            self.assertIs(expected, p*q <= row["learned"])

    def test_two_pairs_exchange_counterexamples(self):
        result = run(2)
        self.assertEqual(result["concurrent_processes"], 4)
        self.assertEqual([r["denominator"] for r in result["budgets"]], [100, 200])
        for row in result["budgets"]:
            self.check_trace(row)
            self.assertEqual(row["learned"], row["canonical"])

    def test_published_grid_against_rational_velocities(self):
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        rows = report["budgets"]
        self.assertCountEqual([r["denominator"] for r in rows], [256, *range(100, 5000, 100)])
        grid = []
        for p in range(256):
            for q in range(256):
                g, e, _ = reference(p, q)
                error = abs(g-e)
                # Exact |G-E|*d <= E, including (0,0), with fractions computed once.
                grid.append((p, q, error.numerator*e.denominator, e.numerator*error.denominator))
        self.assertEqual(report["total_comparisons"], len(rows)*len(grid))
        self.assertEqual(report["detected_plus_one"], 49)
        for row in rows:
            d = row["denominator"]
            with self.subTest(denominator=d):
                self.check_trace(row)
                hits = [p*q for p, q, a, b in grid if a*d <= b]
                misses = [(p, q) for p, q, a, b in grid if a*d > b]
                lo, hi = max(hits), min(p*q for p, q in misses)-1
                self.assertEqual(row["accepted"], len(hits))
                self.assertEqual(row["equivalent_thresholds"], [lo, hi])
                self.assertLessEqual(lo, row["learned"])
                self.assertLessEqual(row["learned"], hi)
                self.assertEqual(row["canonical"], 65536 // d)
                relaxed = [[p, q] for p, q in misses if p*q <= row["canonical"]+1]
                self.assertEqual(sorted(row["plus_one_false_accepts"]), relaxed)
                self.assertEqual(bool(relaxed), d != 256)


if __name__ == "__main__":
    unittest.main()
