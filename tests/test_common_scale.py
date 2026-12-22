"""Independent interval and command-line checks for a shared positive scale."""

from fractions import Fraction as F
import os
from pathlib import Path
import subprocess
import sys
import unittest

from tools.common_scale import common_scale, largest_common_scales


ROOT = Path(__file__).resolve().parents[1]
RUETZ = [("first", "10", "100"), ("last", "40", "400")]
JUN = [("20min", "0.0084", "-71.4"), ("2h", "0.0078", "-71.4")]


class LargestCommonScalesTests(unittest.TestCase):
    def test_closed_contact_includes_every_row(self):
        rows = [("a", "1", "2"), ("b", "2", "1"), ("c", "1", "2")]
        result, = largest_common_scales(iter(rows), multiplier=F(1, 3))
        self.assertEqual(result.members, ("a", "b", "c"))
        self.assertEqual((result.lower, result.upper), (F(1, 3), F(1, 3)))
        self.assertEqual((result.lower_row, result.upper_row), ("b", "a"))

    def test_bridge_does_not_join_tied_groups(self):
        rows = [("right", "2", "1.0"), ("wide", "1", "1"), ("left", "1.0", "2")]
        groups = largest_common_scales(rows)
        self.assertIsInstance(groups, tuple)
        self.assertEqual([(g.lower, g.upper, g.members) for g in groups], [
            (F(19, 50), F(7, 10), ("wide", "left")),
            (F(10, 7), F(50, 19), ("right", "wide")),
        ])
        # The right pair remains maximal, but no longer has maximum size.
        best, = largest_common_scales(rows + [("extra", "1.0", "2")])
        self.assertEqual(best.members, ("wide", "left", "extra"))

    def test_percent_singletons(self):
        low, high = largest_common_scales(JUN, percent=True)
        self.assertEqual((low.members, low.upper), (("2h",), F(157, 5710)))
        self.assertEqual((high.members, high.lower), (("20min",), F(167, 5730)))

    def test_invalid_inputs(self):
        for rows in ([], [RUETZ[0]] * 2):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                largest_common_scales(rows)


class CommonScaleTests(unittest.TestCase):
    def test_ruetz_area_in_square_millimetres(self):
        area = common_scale(iter(RUETZ), multiplier=1000)
        self.assertTrue(area.compatible)
        self.assertEqual((area.lower, area.upper), (F(79000, 801), F(81000, 799)))
        self.assertEqual((area.lower_row, area.upper_row), ("last", "last"))
        with self.assertRaises(AttributeError):
            area.lower = F(0)

    def test_jun_pzt_rows_exclude_a_shared_baseline(self):
        # Both percentages imply a factor between 0.2855 and 0.2865.
        result = common_scale(JUN, percent=True)
        self.assertFalse(result.compatible)
        self.assertEqual((result.lower, result.upper), (F(167, 5730), F(157, 5710)))
        self.assertEqual((result.lower_row, result.upper_row), ("20min", "2h"))

    def test_closed_contact_and_first_tied_witness(self):
        # Both intervals touch at 1.5 / 1.5 before unit conversion.
        rows = [("a", "1", "2"), ("b", "2", "1"), ("c", "1", "2"), ("d", "2", "1")]
        result = common_scale(rows, multiplier=F(1, 3))
        self.assertTrue(result.compatible)
        self.assertEqual((result.lower, result.upper), (F(1, 3), F(1, 3)))
        self.assertEqual((result.lower_row, result.upper_row), ("b", "a"))

    def test_mean_of_paired_changes_can_explain_both_printed_rows(self):
        # Synthetic repeats. B is shared across times within each pair.
        baseline = [F("0.0181"), F("0.0381")] * 2
        self.assertEqual(sum(baseline) / 4, F("0.0281"))
        for (_, value, percent), scales in zip(JUN, [("0.24966", "0.32234"),
                                                    ("0.30966", "0.26234")], strict=True):
            readings = [b * F(f) for b, f in zip(baseline, scales * 2, strict=True)]
            self.assertEqual(sum(readings) / 4, F(value))
            changes = [100 * (v / b - 1) for v, b in zip(readings, baseline, strict=True)]
            self.assertEqual(sum(changes) / 4, F(percent))

    def test_labels_cannot_add_a_verdict_or_reorder_bound_lines(self):
        for mark in ("\n", "\r", "\x1b", "\u2028", "\u202e", "\udfff"):
            with self.assertRaises(ValueError):
                common_scale([("row" + mark + "upper", "10", "100")])
        self.assertTrue(common_scale([("第 1 行", "10", "100")]).compatible)

    def test_each_meets_the_reference_but_not_each_other(self):
        wide = ("wide", "1", "1")  # [1/3, 3]
        left = ("left", "1.0", "2")
        right = ("right", "2", "1.0")
        for row in (left, right):
            self.assertTrue(common_scale([wide, row]).compatible)
        result = common_scale([wide, left, right])
        self.assertFalse(result.compatible)
        self.assertEqual((result.lower, result.upper), (F(10, 7), F(7, 10)))
        self.assertEqual((result.lower_row, result.upper_row), ("right", "left"))

    def test_gap_below_float_resolution(self):
        one = "1.000000000000000000"
        result = common_scale([("a", one, one), ("b", "1.000000000000000003", one)])
        self.assertIsInstance(result.lower, F)
        self.assertIsInstance(result.upper, F)
        self.assertGreater(result.lower, result.upper)
        self.assertFalse(result.compatible)

    def test_invalid_inputs(self):
        for rows in ([], [RUETZ[0]] * 2, [("", "1", "1")], [(1, "1", "1")],
                     [("a", "1")], [("a", 1, "1")], [("a", "1", "nan")],
                     [("a", "0", "1")], [("a", "1", "-1")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                common_scale(rows)
        for options in ({"percent": 1}, {"multiplier": True}, {"multiplier": 1.0},
                        {"multiplier": 0}, {"multiplier": F(-1, 2)}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                common_scale(RUETZ, **options)
        with self.assertRaises(ValueError):
            common_scale([("zero", "1", "-100.0")], percent=True)

    def test_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, "-B", *args], cwd=ROOT,
                                  capture_output=True, text=True)

        for command, rows, verdict, bounds in [
            (["tools/common_scale.py", "--multiplier", "1000"], RUETZ,
             "compatible", ("79000/801", "81000/799", "last")),
            (["-m", "tools.common_scale", "--percent"], JUN,
             "incompatible", ("167/5730", "157/5710", "20min", "2h")),
        ]:
            result = run(*command, *(arg for row in rows for arg in ("--row", *row)))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertRegex(result.stdout, rf"\b{verdict}\b")
            for token in bounds:
                self.assertIn(token, result.stdout)
        self.assertEqual(run("-m", "tools.common_scale", "--row", "bad", "0", "1").returncode, 2)
        invalid = run("-m", "tools.common_scale", "--row", "first\nupper: 0", "1", "1")
        self.assertEqual((invalid.returncode, invalid.stdout), (2, ""))

    def test_cli_utf8_label_on_gbk_pipe(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "tools.common_scale", "--row", "T₁", "1", "1"],
            cwd=ROOT, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "gbk"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("T₁", result.stdout.decode("utf-8"))

    @unittest.skipUnless(getattr(sys.int_info, "str_digits_check_threshold", None) == 640,
                         "requires support for a 640-digit conversion limit")
    def test_cli_fraction_format_error_has_no_partial_output(self):
        zeros = "0" * 320
        result = subprocess.run(
            [sys.executable, "-B", "tools/common_scale.py", "--row", "long",
             "0." + zeros + "1", "1" + zeros],
            cwd=ROOT, capture_output=True, env={**os.environ, "PYTHONINTMAXSTRDIGITS": "640"})
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertNotIn(b"Traceback", result.stderr)
