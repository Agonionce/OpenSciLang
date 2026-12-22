"""A matching total, an unreadable control and a wrong value are different outcomes."""
from decimal import Inexact, localcontext
from fractions import Fraction as F
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest

from tools.check_observations import Mismatch, check


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "check_observations.py"


class ObservationTests(unittest.TestCase):
    def test_identity_even_when_totals_match(self):
        a, b = ("MP", "23330"), ("IP", "23330")
        reference = [(a, "2122.93"), (b, "2187.45")]
        swapped = [(a, "2187.45"), (b, "2122.93")]
        self.assertEqual(check(reference, reversed(reference), control=swapped, changed=[b, a]), 2)
        with self.assertRaisesRegex(Mismatch, "23330"):
            check(reference, swapped, control=swapped, changed=[a, b])
        with self.assertRaises(Mismatch):
            check(reference, reference, control=reference, changed=[a])
        with self.assertRaises(Mismatch):
            check(reference, reference, control=swapped, changed=[a])
        with self.assertRaises(Mismatch):
            check(reference, reference, control=[(a, 0), reference[1]], changed=[b])

    def test_inclusive_reference_scale_and_zero(self):
        key = ("T",)

        def compare(ref, got, **bounds):
            return check([(key, ref)], [(key, got)], **bounds)

        self.assertEqual(compare("1/3", F(1, 3)), 1)
        self.assertEqual(compare(0.1, F.from_float(0.1)), 1)
        self.assertEqual(compare("1e-400", 0, atol="1e-400"), 1)
        self.assertEqual(compare("-1e-40", "-1.1e-40", rtol="0.1"), 1)
        self.assertEqual(compare(0, "1e-40", atol="1e-40"), 1)
        self.assertEqual(compare(1, 1.0), 1)
        for a, b, limits in [(2**60, 2**60 + 1, {}), (0, "1e-40", {"rtol": 1}),
                             (10**23, float(10**23), {}), ("1e-4301", 0, {}),
                             (F(1, 3), "0.3333333333333333", {}),
                             (10, "11.1", {"rtol": "0.1", "atol": 1})]:
            with self.subTest(a=a), self.assertRaises(Mismatch):
                compare(a, b, **limits)

    def test_control_uses_the_same_reference_tolerance(self):
        a, b = ("A",), ("B",)
        ref = [(a, -100), (b, -111)]
        swapped = [(a, -111), (b, -100)]
        # The errors are both 11, while the limits are 10 and 11.1.
        self.assertEqual(check(ref, ref, control=swapped, changed=[a], rtol="0.1"), 2)
        with self.assertRaisesRegex(Mismatch, "B"):
            check(ref, ref, control=swapped, changed=[a, b], rtol="0.1")
        with self.assertRaises(Mismatch):
            check(ref, ref, swap=[a, b], rtol="0.1")
        self.assertEqual(check(ref, ref, swap=[a, b]), 2)
        # Swap the observed values, even when both differ from the references.
        ref = [(a, 0), (b, 1)]
        self.assertEqual(check(ref, [(a, -1), (b, 2)], swap=[a, b], atol=1), 2)
        with self.assertRaises(Mismatch):
            check(ref, [(a, 1), (b, 0)], swap=[a, b], atol=1)

    def test_diagnostics_do_not_inherit_decimal_traps(self):
        a, b = ("A", "-h"), ("B", "-h")
        ref = [(a, "1.00000000000000001e-400"), (b, "1.00000000000000001e-400")]
        with localcontext() as ctx:
            ctx.traps[Inexact] = True
            with self.assertRaisesRegex(Mismatch, "expected difference not detected"):
                check(ref, ref, swap=[a, b])
            self.assertTrue(ctx.traps[Inexact])

    def test_no_vacuous_comparison_or_control(self):
        good = [(("A",), 1)]
        for bad in [[], good * 2, [(("B",), 1)], [(("",), 1)], [("A", 1)]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check(good, good, control=bad, changed=[("A",)])
        for invalid in [True, "NaN", float("inf"), "", "1/0", "1e9999999999"]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                check(good, [(("A",), invalid)])
        for options in [{"rtol": -1}, {"atol": "NaN"}, {"changed": [("A",)]},
                        {"swap": [("A",)]}, {"swap": [("A",)] * 2},
                        {"swap": [("A",), ("B",)]}, {"changed": None},
                        {"control": good}, {"control": good, "changed": [("B",)]},
                        {"control": good, "changed": [("A",)] * 2}]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                check(good, good, **options)
        with self.assertRaises(ValueError):
            check([], [])
        for bad in [None, [None], [0], [("A",)], [(("A",), 1, 2)]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check(good, bad)
        with self.assertRaises(ValueError):
            check(good, [(("A",), 2)], control=[(("A",), "NA")], changed=[("A",)])

    def test_unicode_column_in_redirected_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "observations.csv"
            path.write_text("node,T₁_K\nleft,310\n", encoding="utf-8")
            for enc in ("cp1252", "gbk"):
                env = dict(os.environ, PYTHONIOENCODING=enc)
                result = subprocess.run([sys.executable, "-B", str(SCRIPT), str(path), str(path)],
                                        cwd=tmp, env=env, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("T₁_K", result.stdout.decode("utf-8"))

    def test_csv_cli_from_outside_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            header = "site,offset_s,power\n"
            rows = '"A,1",4,1e-40\n"A,1",8,2e-40\n'
            (root / "ref.csv").write_text(header + rows, encoding="utf-8-sig")
            (root / "ok.csv").write_text(header + rows, encoding="utf-8")
            bad = root / "wrong.csv"
            command = [sys.executable, "-IBO", str(SCRIPT), "ref.csv", "ok.csv",
                       "--control", "wrong.csv", "--changed", "A,1", "4"]
            changed = rows.replace("1e-40", "2e-40")
            for raw, code in [(header + changed, 0),
                              (header + rows, 1), (header.replace("power", "amplitude") + changed, 2),
                              (header + rows + rows, 2), (header + rows.splitlines()[0], 2),
                              (header + changed.replace(",4,", ",04,"), 2),
                              (header.replace("site", "offset_s") + rows, 2)]:
                bad.write_text(raw, encoding="utf-8")
                result = subprocess.run(command, cwd=root, text=True, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
            swap = command[:5] + ["--swap", "A,1", "4", "--swap", "A,1", "8"]
            for options, code in [([], 0), (["--atol", "1e-40"], 1), (["--control", "ref.csv"], 2),
                                  (["--atol", "NaN", "--atol", "0"], 2),
                                  (["-h"], 2), (["-hh"], 2), (["--help"], 2)]:
                result = subprocess.run(swap + options, cwd=root, text=True, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
            help_result = subprocess.run(command[:3] + ["--help"], cwd=root, text=True, capture_output=True)
            self.assertEqual(help_result.returncode, 0)
            self.assertIn("--changed", help_result.stdout)
            (root / "ok.csv").write_text(header + rows.replace("1e-40", "1e-4301"), encoding="utf-8")
            result = subprocess.run(command[:5], cwd=root, text=True, capture_output=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("unexpected difference", result.stderr)
