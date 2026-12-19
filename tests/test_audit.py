"""Use small exhaustive oracles independent of the large-table search."""
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP
from fractions import Fraction
import json
from pathlib import Path
import unittest

from openscilang.audit import DEMO, allocation, audit, display_range
from openscilang.cli import source_prompt
from openscilang.sources import CITATIONS


class AuditTests(unittest.TestCase):
    def test_prompts(self):
        for lang in ("en", "zh"):
            path = Path(__file__).resolve().parents[1] / f"casebook/sources-{lang}.jsonl"
            entries = [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([source_prompt(key, lang) for key in CITATIONS], entries)
            self.assertIn(source_prompt(None, lang), entries)

    def test_source_and_control(self):
        evidence = Path(__file__).resolve().parents[1] / "audits/transit-metrics"
        self.assertEqual(json.loads((evidence / "figure9.json").read_text(encoding="utf-8")), DEMO)
        check = audit(DEMO)
        self.assertEqual(check["error_range"], [2925, 2955])
        self.assertEqual(check["tss"]["exact"], "2005427745/2045449861")
        self.assertEqual(Fraction(check["tss_bounds"][0]["exact"]), 1 - Fraction(2955, 149773))
        self.assertTrue(check["accuracy_pct"]["matches"])
        self.assertFalse(check["tss"]["matches"])
        self.assertIsNone(check["compatible_matrix"])
        self.assertIsNone(audit(DEMO, "truncate")["compatible_matrix"])
        self.assertEqual(audit(DEMO, "truncate")["error_range"], [2911, 2940])
        control = audit(json.loads((evidence / "control.json").read_text(encoding="utf-8")))
        self.assertTrue(control["accuracy_pct"]["matches"] and control["tss"]["matches"])
        self.assertIsNotNone(control["compatible_matrix"])

    def test_holes_swaps_and_ties(self):
        row = dict(tn=50, fp=1, fn=0, tp=49, accuracy_pct="99.00", tss="0.9800")
        self.assertIsNone(audit(row)["compatible_matrix"])
        for target in ("0.9796", "0.9804"):
            for p, q in ((49, 51), (51, 49)):
                trial = dict(row, tp=p, tn=q-1, tss=target)
                table = audit(trial)["compatible_matrix"]
                self.assertEqual(table["tp"] + table["fn"], p)
                self.assertEqual(table["tn"] + table["fp"], q)
                replay = audit({**trial, **table})
                self.assertTrue(replay["accuracy_pct"]["matches"] and replay["tss"]["matches"])
        split = dict(tn=4, fp=4, fn=3, tp=5, accuracy_pct="56.2", tss="0.13")
        self.assertIsNotNone(audit(split)["compatible_matrix"])
        for rule in ("half-even", "half-up"):
            self.assertIsNone(audit(split, rule)["compatible_matrix"])
        self.assertIsNone(audit(dict(split, accuracy_pct="56.23"))["error_range"])
        self.assertIsNone(audit(dict(split, tss="0.1234"))["compatible_matrix"])

    def test_rounding_against_decimal(self):
        for rule, mode in (("half-up", ROUND_HALF_UP), ("half-even", ROUND_HALF_EVEN),
                           ("truncate", ROUND_DOWN)):
            for pct in (False, True):
                for i in (list(range(11)) + [990, 999, 1000] if pct else range(-10, 11)):
                    text = str(Decimal(i).scaleb(-1))
                    scale = 4000 if pct else 40
                    a, b = display_range(text, pct, scale, rule)
                    expected = [k for k in range(0 if pct else -40, scale + 1)
                                if (Decimal(k)/40).quantize(Decimal("0.1"), rounding=mode) == Decimal(text)]
                    self.assertEqual(expected, list(range(a, b + 1)))

    def test_all_small_matrices_and_nearby_bands(self):
        for m in range(1, 13):
            for big in range(m, 13):
                n = m + big
                values = [(x + y, big*x + m*y) for x in range(m+1) for y in range(big+1)]
                for k in range(n+1):
                    for a, b in ((k, k), (max(0, k-2), min(n, k+2))):
                        attainable = {r for e, r in values if a <= e <= b}
                        for low in range(0, 2*m*big+1):
                            for width in (0, 1, big):
                                high = low + width
                                answer = allocation(m, big, a, b, low, high)
                                if answer is None:
                                    self.assertFalse(any(low <= r <= high for r in attainable))
                                else:
                                    e, x = answer
                                    self.assertTrue(a <= e <= b and 0 <= x <= m and 0 <= e-x <= big)
                                    self.assertTrue(low <= big*x + m*(e-x) <= high)

    def test_large_counts(self):
        m, big = 10**28 + 13, 10**29 + 321
        e, x = m - 1, m // 2
        r = big*x + m*(e-x)
        self.assertEqual(allocation(m, big, 0, m, r, r), (e, x))
        self.assertIsNotNone(audit(dict(DEMO, tn=big, fp=0, fn=0, tp=m,
                                        accuracy_pct="100", tss="1"))["compatible_matrix"])

    def test_invalid(self):
        for row in [[], {}, dict(DEMO, extra=2), dict(DEMO, tn=-1), dict(DEMO, tp=False),
                    dict(DEMO, fp=1.0), dict(DEMO, tp=10**30), dict(DEMO, tn=0, fp=0),
                    dict(DEMO, tp=0, fn=0), dict(DEMO, accuracy_pct="100.01"),
                    *(dict(DEMO, tss=t) for t in (1, True, "1e-4", "NaN", "-1.01", "0."+"0"*19))]:
            with self.assertRaises(ValueError):
                audit(row)
