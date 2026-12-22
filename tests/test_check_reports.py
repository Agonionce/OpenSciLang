"""Regression tests for tools/check_reports.py, including -O mode."""
from pathlib import Path
import subprocess
import sys
import unittest

from tools import check_reports

ROOT = Path(__file__).resolve().parents[1]
VALID = (
    "              precision    recall  f1-score   support\n\n"
    "     class A     1.0000    1.0000    1.0000         2\n"
    "     class B     1.0000    1.0000    1.0000         2\n\n"
    "    accuracy                         1.0000         4\n"
    "   macro avg     1.0000    1.0000    1.0000         4\n"
    "weighted avg     1.0000    1.0000    1.0000         4\n"
)


class CheckReportsTests(unittest.TestCase):
    def test_solve_and_replace_scores(self):
        self.assertEqual(check_reports.solve(VALID, source=(0, 0))["count"], 1)
        dec = VALID.replace("         2", "       2.0").replace("         4", "       4.0")
        self.assertEqual(check_reports.solve(dec, source=(0, 0))["count"], 1)
        for text, src in ((VALID.replace("         2\n", "       1.5\n", 1), None),
                          (VALID.replace("         4\n", "        99\n", 1), None),
                          ("\n".join(VALID.splitlines()[:4]), None),
                          (VALID, (1, 0)), (VALID, (False, False)), (VALID, (0.0, 0.0))):
            with self.assertRaises(ValueError):
                check_reports.solve(text, source=src)
        self.assertEqual(check_reports.replace_scores("A  0.50 1", ["0.123"]), "A 0.123 1")
        for text, scores in (("A 0.50 1\n", ["12345678.90"]), ("A 0.50 1", ["0.123"]),
                             ("label 0.50 1\n", ["0.12345"]), ("   0.50 1\n", ["0.50", None]),
                             ("   0.50   0.50 1\n", ["0.25"]), ("   0.50 1\n", [""])):
            with self.assertRaises(ValueError):
                check_reports.replace_scores(text, scores)

    def test_checks_hold_under_python_O(self):
        cmd = [sys.executable, "-B", "-O", "-m", "unittest",
               "discover", "-s", "tests", "-p", "test_check_reports.py", "-k", "test_solve_and_replace_scores"]
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('Ran 1 test', proc.stderr)
