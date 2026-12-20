"""Check both counting methods without executing agent submissions."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from casebook.bsm import check

ROOT = Path(__file__).resolve().parents[1]
CASES = [(kind, n) for kind in ("sm", "doublet", "mssm") for n in range(1, 5)]


class BSMTests(unittest.TestCase):
    def test_projection_controls(self):
        # The octet contains two zero weights but no singlet.
        octet = check.field(8, 1, 0)
        self.assertEqual(octet[0, 0, 0, 0, 0], 2)
        self.assertEqual(check.singlets(octet), 0)
        pair = check.multiply(check.field(3, 1, 0), check.field(-3, 1, 0))
        self.assertEqual(check.singlets(pair), 1)
        self.assertEqual(check.singlets(check.field(1, 1, 6)), 0)
        # Each L_i pairs with the odd up-type higgsino to give one odd mass.
        for n in range(1, 5):
            mixed = check.multiply(check.matter(n, 0), check.field(1, 2, 3, 1))
            self.assertEqual(check.singlets(mixed), n)
            self.assertEqual(check.singlets(mixed, even=True), 0)

    def test_independent_formulas(self):
        for n in range(1, 5):
            y = 3*n*n  # Three general complex matrices per allowed doublet.
            sm = [0, 1, 0, 1, 0, y, 5]
            self.assertEqual(check.count("sm", n), {"all": sm, "even": sm})
            self.assertEqual(check.count("doublet", n), {
                "all": [0, 4, 0, 10, 0, 2*y, 5], "even": [0, 2, 0, 6, 0, y, 5]})
            rows = check.count("mssm", n)
            self.assertEqual((rows["all"][4], rows["even"][4]), (4+n, 4))
            self.assertTrue(all(0 <= b <= a for a, b in zip(rows["all"], rows["even"], strict=True)))

    def test_cli_and_bounds(self):
        command = [sys.executable, "-IB", "-O", str(ROOT / "casebook/bsm/check.py")]
        output = subprocess.check_output(command, text=True)
        self.assertEqual([int(line.split("=>")[1]) for line in output.splitlines()[2:8]],
                         [61, 61, 127, 67, 5235, 3271])
        self.assertIn("synthetic variation",
                      subprocess.check_output([*command, "--generations", "4"], text=True))
        for kind, n in [("unknown", 3), ("sm", True), ("sm", 1.5), ("sm", 0), ("mssm", 5)]:
            with self.assertRaises(ValueError):
                check.count(kind, n)

    @unittest.skipUnless(shutil.which("node"), "Node is required for the web comparison")
    def test_web_occupation_counts_match_newton_recurrence(self):
        script = """
const {count} = require("./web/experiments/bsm-model.js");
console.log(JSON.stringify(JSON.parse(process.argv[1]).map(([kind, n]) => count(kind, n))));
"""
        output = subprocess.check_output(["node", "-e", script, json.dumps(CASES)], cwd=ROOT)
        for args, result in zip(CASES, json.loads(output), strict=True):
            with self.subTest(args=args):
                self.assertEqual(check.count(*args), result)
