"""Recompute publication fields from the same CSVs that the site downloads."""
from fractions import Fraction as F
from pathlib import Path
import subprocess
import unittest

from audits.pairs.check import TABLE, read_rows, verify, verify_row


ROOT = Path(__file__).resolve().parents[1]


class PairAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {}
        for mode in ("overlap", "filter", "shift"):
            lines = subprocess.check_output(
                ["node", "web/research/research-pairs.js", mode], cwd=ROOT, encoding="ascii"
            ).splitlines()
            cls.rows[mode] = read_rows(lines, mode)

    def test_equal_summaries_and_impossible_overlap(self):
        a, b, c = (verify(rows, mode) for mode, rows in self.rows.items())
        self.assertEqual(a, b)
        self.assertEqual(a[0][:2], c[0][:2])
        self.assertEqual([i for i, (x,y) in enumerate(zip(a[0][2], c[0][2])) if x != y], [5,6])
        # Include the perturbation of the two x coordinates at the same centre.
        self.assertEqual(a[1], F("0.0376445180268") + 2*F("1e-10")**2)
        self.assertEqual(c[1], F("-0.0895192724532") + 2*F("1e-10")**2)
        for rows in self.rows.values():
            for name, pairs in rows.items():
                n, fields = TABLE[name]
                values = verify_row(pairs, name)
                for df in (0, 1, 2):
                    residual = F(fields.split()[-1])
                    self.assertLess((residual-F("0.00005"))**2, values[-1]*n/(n-df))
                    self.assertLess(values[-1]*n/(n-df), (residual+F("0.00005"))**2)

    def test_control_detects_corrupt_data(self):
        sun = self.rows["overlap"]["Sun"].copy()
        sun.remove(min(sun))
        sun.add((F("0.999"),F("0.001")))
        with self.assertRaisesRegex(ValueError, "rounding interval"):
            verify_row(sun, "Sun")

    def test_bound_and_blind_handoff(self):
        half = F(1,20000)
        rms = [F(fields.split()[1]) for n, fields in TABLE.values()]
        lower = 1192*(rms[0]-half)**2 + 702*(rms[1]-half)**2 - 1889*(rms[2]+half)**2
        self.assertEqual(lower, F("0.5401065325"))
        self.assertGreater(lower, 5*F("0.3286659")**2)
        for lang in ("en", "zh"):
            blind = (ROOT / f"prompts/discovery/09-{lang}.txt").read_text(encoding="utf8")
            brief = (ROOT / f"prompts/pairs-{lang}.txt").read_text(encoding="utf8")
            self.assertNotRegex(blind, r"1192|1889|Table 4|表 4|合并|重合|duplicate|#403")
            self.assertNotRegex(brief, r"0\.328|0\.0003|reflect|中心对称|#403")
            for n, fields in TABLE.values():
                self.assertIn(f"{n} {fields}", " ".join(brief.split()))
