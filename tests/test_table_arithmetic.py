"""Tests for exact rounding-interval table arithmetic checks (tools/table_arithmetic.py)."""

import ast
from fractions import Fraction as F
import json
from pathlib import Path
import subprocess
import sys
import unittest

from tools.table_arithmetic import (
    check_constant_offset,
    check_summary,
    compare_baseline_rows,
    largest_constant_offsets,
)


ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "table_arithmetic.py"


class SummaryCheckTests(unittest.TestCase):
    def test_exact_mean_compatible_and_witness_verifies(self):
        # Printed 1-decimal entries averaging to 10.033... round to 10.0.
        res = check_summary(["10.0", "10.0", "10.1"], "10.0", mode="mean")
        self.assertTrue(res.compatible)
        self.assertEqual(res.gap, F(0))
        self.assertIsNotNone(res.witness)
        self.assertEqual(len(res.witness), 3)
        # Witness must lie inside each cell's half-ULP interval and average inside reported bounds.
        for val, text in zip(res.witness, ["10.0", "10.0", "10.1"], strict=True):
            c = F(text)
            self.assertGreaterEqual(val, c - F("0.05"))
            self.assertLessEqual(val, c + F("0.05"))
        w_mean = sum(res.witness) / 3
        self.assertGreaterEqual(w_mean, res.reported_lower)
        self.assertLessEqual(w_mean, res.reported_upper)

    def test_incompatible_sum_and_mean_gaps(self):
        # 1.2 + 2.3 = 3.5; max reachable sum is 1.25 + 2.35 = 3.60, reported 3.8 allows >= 3.75.
        res = check_summary(["1.2", "2.3"], "3.8", mode="sum")
        self.assertFalse(res.compatible)
        self.assertEqual((res.reachable_lower, res.reachable_upper), (F("3.4"), F("3.6")))
        self.assertEqual((res.reported_lower, res.reported_upper), (F("3.75"), F("3.85")))
        self.assertEqual(res.gap, F("0.15"))
        self.assertIsNone(res.witness)

    def test_weighted_mean_glacier_table4_example(self):
        # Robson et al. (2022) The Cryosphere 16, Table 4 (p. 655):
        # Five consecutive sub-period durations (1956-1978, 1978-2000, 2000-2012, 2012-2015, 2015-2020).
        weights = [22, 22, 12, 3, 5]
        dh = check_summary(["-0.05", "-0.05", "-0.21", "-0.64", "-0.38"], "-0.08", mode="weighted_mean", weights=weights)
        self.assertFalse(dh.compatible)
        self.assertEqual(dh.reachable_upper, F(-822, 6400))  # -0.1284375
        self.assertEqual(dh.reported_lower, F(-85, 1000))    # -0.085
        self.assertGreater(dh.gap, F("0.043"))

        mb = check_summary(["-0.04", "-0.03", "-0.17", "-0.54", "-0.32"], "-0.11", mode="weighted_mean", weights=weights)
        self.assertTrue(mb.compatible)
        self.assertIsNotNone(mb.witness)
        w_mb = sum(w * x for w, x in zip(weights, mb.witness, strict=True)) / sum(weights)
        self.assertGreaterEqual(w_mb, mb.reported_lower)
        self.assertLessEqual(w_mb, mb.reported_upper)

    def test_closed_contact_boundary(self):
        # [0.95, 1.05] + [0.95, 1.05] = [1.90, 2.10]; reported 2.15 has [2.145, 2.155] (incompatible),
        # while reported 2.1 with [2.05, 2.15] touches at 2.10 (compatible).
        touch = check_summary(["1.0", "1.0"], "2.1", mode="sum")
        self.assertTrue(touch.compatible)
        self.assertEqual((touch.overlap_lower, touch.overlap_upper), (F("2.05"), F("2.10")))
        just_out = check_summary(["1.0", "1.0"], "2.15", mode="sum")
        self.assertFalse(just_out.compatible)
        self.assertEqual(just_out.gap, F("0.045"))

    def test_invalid_summary_inputs(self):
        for kwargs in (
            dict(values=[], reported="1.0"),
            dict(values="1.0", reported="1.0"),
            dict(values=["1.0"], reported="1.0", mode="median"),
            dict(values=["1.0"], reported="1.0", mode="mean", weights=[1]),
            dict(values=["1.0"], reported="1.0", mode="weighted_mean", weights=None),
            dict(values=["1.0", "2.0"], reported="1.5", mode="weighted_mean", weights=[1]),
            dict(values=["1.0"], reported="1.0", mode="weighted_mean", weights=[0]),
            dict(values=["1.0"], reported="1.0", mode="weighted_mean", weights=[1.5]),
            dict(values=["1e2"], reported="100"),
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                check_summary(**kwargs)


class ConstantOffsetTests(unittest.TestCase):
    def test_constant_shift_detected_under_rounding(self):
        rows = [
            ("bench1", "80.0", "81.2"),
            ("bench2", "75.4", "76.6"),
            ("bench3", "91.25", "92.44"),
            ("bench4", "63.8", "65.0"),
        ]
        res = check_constant_offset(rows)
        self.assertTrue(res.compatible)
        self.assertLessEqual(res.lower, F("1.2"))
        self.assertGreaterEqual(res.upper, F("1.2"))
        groups = largest_constant_offsets(rows)
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0].members, ("bench1", "bench2", "bench3", "bench4"))

    def test_incompatible_and_largest_groups(self):
        rows = [
            ("a", "10.0", "11.0"),  # [0.9, 1.1]
            ("b", "20.0", "21.0"),  # [0.9, 1.1]
            ("c", "30.0", "32.0"),  # [1.9, 2.1]
            ("d", "40.0", "42.0"),  # [1.9, 2.1]
        ]
        res = check_constant_offset(rows)
        self.assertFalse(res.compatible)
        self.assertEqual((res.lower, res.upper), (F("1.9"), F("1.1")))
        groups = largest_constant_offsets(rows)
        self.assertEqual(
            [(g.members, g.lower, g.upper) for g in groups],
            [
                (("a", "b"), F("0.9"), F("1.1")),
                (("c", "d"), F("1.9"), F("2.1")),
            ],
        )

    def test_invalid_labels_rejected(self):
        for bad in ("\n", "\r", "\x1b", "\u202e", "   "):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_constant_offset([(bad, "1.0", "2.0")])
        with self.assertRaises(ValueError):
            check_constant_offset([("dup", "1.0", "2.0"), ("dup", "1.0", "2.0")])


class BaselineComparisonTests(unittest.TestCase):
    def test_precision_difference_is_not_flagged(self):
        res = compare_baseline_rows([("task1", "84.2", "84.23", "85.0")])
        self.assertTrue(res.all_compatible)
        self.assertEqual(res.discrepant_labels, ())
        self.assertEqual(res.rank_flip_labels, ())
        self.assertEqual(res.cells[0].direction, "match")
        self.assertFalse(res.cells[0].rank_flip)

    def test_selectively_lowered_baseline_flips_rank_higher_is_better(self):
        rows = [
            ("task1", "84.2", "84.23", "85.0"),  # match
            ("task2", "88.4", "86.1", "87.2"),   # published 88.4 > 87.2, reproduced 86.1 < 87.2 -> flip!
            ("task3", "71.0", "70.2", "75.0"),   # lowered, but proposed beat both -> no flip
        ]
        res = compare_baseline_rows(rows, higher_is_better=True)
        self.assertFalse(res.all_compatible)
        self.assertEqual(res.discrepant_labels, ("task2", "task3"))
        self.assertEqual(res.rank_flip_labels, ("task2",))
        self.assertEqual(res.cells[1].direction, "lowered")
        self.assertEqual(res.cells[1].gap, F("2.2"))
        self.assertTrue(res.cells[1].rank_flip)
        self.assertFalse(res.cells[2].rank_flip)

    def test_lower_is_better_rank_flip(self):
        # Loss metric: published baseline 0.18 beat proposed 0.21, reproduced raised to 0.24 loses.
        res = compare_baseline_rows(
            [("err", "0.18", "0.24", "0.21")],
            higher_is_better=False,
        )
        self.assertEqual(res.discrepant_labels, ("err",))
        self.assertEqual(res.rank_flip_labels, ("err",))
        self.assertEqual(res.cells[0].direction, "raised")
        self.assertTrue(res.cells[0].rank_flip)

    def test_three_tuple_without_proposed(self):
        res = compare_baseline_rows([("m1", "1.00", "1.05")])
        self.assertEqual(res.discrepant_labels, ("m1",))
        self.assertEqual(res.rank_flip_labels, ())
        self.assertIsNone(res.cells[0].rank_flip)


class CliAndHygieneTests(unittest.TestCase):
    def test_zero_bare_asserts(self):
        for path in (TOOL, Path(__file__).resolve()):
            tree = ast.parse(path.read_text("utf-8"), filename=str(path))
            asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {path}")

    def test_cli_determinism_and_exit_codes(self):
        cmds = [
            ["summary", "--mode", "weighted_mean", "--reported", "-0.11",
             "--values", "-0.04", "-0.03", "-0.17", "-0.54", "-0.32",
             "--weights", "22", "22", "12", "3", "5", "--json"],
            ["offset", "--row", "a", "10.0", "11.0", "--row", "b", "20.0", "21.0", "--largest", "--json"],
            ["baseline", "--ranked-row", "t2", "88.4", "86.1", "87.2", "--json"],
        ]
        for args in cmds:
            out_a = subprocess.check_output([sys.executable, "-B", "-I", str(TOOL), *args])
            out_b = subprocess.check_output([sys.executable, "-B", "-I", "-O", str(TOOL), *args])
            self.assertEqual(out_a, out_b)
            payload = json.loads(out_a.decode("utf-8"))
            self.assertIn("check", payload)

        bad = subprocess.run(
            [sys.executable, "-B", "-I", str(TOOL), "summary", "--reported", "1e2", "--values", "100"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(bad.returncode, 2)


if __name__ == "__main__":
    unittest.main()
