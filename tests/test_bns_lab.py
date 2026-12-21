import json
import runpy
import shutil
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools import bns_disk_benchmark as benchmark
from tools import bns_lab
from tools.common_scale import common_scale, largest_common_scales


class BNSLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = bns_lab.payload()
        cls.rows = json.loads(cls.payload.split(">", 1)[1].split("<", 1)[0])

    def test_decimal_strings_and_source_order(self):
        self.assertTrue(self.payload.startswith('<script id="bns-rows" type="application/json">'))
        self.assertTrue(self.payload.endswith("</script>"))
        self.assertIn('"0.0000300952566368862"', self.payload)
        self.assertEqual(len(self.rows), 119)
        for row, (c, m1, m2, _, y, _) in zip(self.rows, benchmark.NEDORA_119, strict=True):
            self.assertEqual(list(map(float, row)), [c, m1, m2, y])
            for value in row:
                self.assertRegex(value, r"^\d+(?:\.\d{1,20})?$")
        # These decimals would collapse into one float if parsed as numbers first.
        values = ["0.91454158466244113578", "0.91454158466244113579"]
        for value in values:
            row = f"(0.18, 1, 1, 0, {value}, 0),"
            self.assertEqual(bns_lab._rows("NEDORA_119 = (" + row * 119 + ")")[0][3], value)

    def test_both_pages_embed_the_current_excerpt_once(self):
        for path in ("bns-disk.html", "zh/bns-disk.html"):
            page = (ROOT / path).read_text(encoding="utf-8")
            self.assertEqual(page.count('id="bns-rows"'), 1)
            self.assertIn(self.payload, page)

    def test_table_only_check_separates_the_two_models_without_a_csv(self):
        check = ROOT / "audits/bns-disk/check.py"
        implied = runpy.run_path(str(check))["implied_variance"]
        core = implied("0.003340", "0.520834")
        operon = implied("0.002697", "0.611964")
        self.assertGreater(core[0], operon[1])
        self.assertEqual(core[0], Fraction(6679, 958333))
        self.assertEqual(operon[1], Fraction(5395, 776071))
        ys = [Fraction(r[3]) for r in self.rows]
        mean = sum(ys) / len(ys)
        variance = sum((y - mean)**2 for y in ys) / len(ys)
        self.assertLess(operon[0], variance)
        self.assertLess(variance, operon[1])
        for path in ("bns-disk.html", "zh/bns-disk.html"):
            text = (ROOT / path).read_text(encoding="utf-8")
            for lo, hi in (core, operon):
                self.assertIn(f"{float(lo):.9f} – {float(hi):.9f}", text)
        result = subprocess.check_output([sys.executable, "-I", "-O", str(check)], text=True)
        self.assertIn(f"Disjoint by {core[0] - operon[1]}", result)

    def test_table_only_largest_group(self):
        audit = ROOT / "audits/bns-disk"
        table = runpy.run_path(str(audit / "table.py"))
        implied = runpy.run_path(str(audit / "check.py"))["implied_variance"]
        rows = table["scale_rows"]()
        self.assertEqual(len(rows), 12)
        self.assertFalse(common_scale(rows).compatible)
        for (name, mse, r2), row in zip(table["TABLE"], rows, strict=True):
            band = common_scale([row])
            self.assertEqual((band.lower, band.upper), implied(mse, r2), name)

        best, = largest_common_scales(rows)
        self.assertEqual(best.members, tuple(row[0] for i, row in enumerate(rows, 1)
                                            if i not in (3, 9)))
        self.assertEqual((best.lower, best.upper),
                         (Fraction(5501, 791465), Fraction(6059, 871671)))
        self.assertEqual((best.lower_row, best.upper_row), ("PySR_Free_Ext", "PySR_Free_All"))
        # Neither isolated row even intersects a single other row.
        for i in (2, 8):
            for j in range(len(rows)):
                if i != j:
                    self.assertFalse(common_scale([rows[i], rows[j]]).compatible)

    def test_variance_positive_control_and_singular_domains(self):
        implied = runpy.run_path(str(ROOT / "audits/bns-disk/check.py"))["implied_variance"]
        # Distinct predictions against the same unit-variance targets.
        for mse, r2 in [("0.125000", "0.875000"), ("2.000000", "-1.000000")]:
            lo, hi = implied(mse, r2)
            self.assertLess(lo, 1)
            self.assertGreater(hi, 1)
        for mse, r2 in [("0.000000", "0.125000"), ("0.125000", "1.000000")]:
            with self.assertRaises(ValueError):
                implied(mse, r2)

    def test_incomplete_tables_or_computed_fields_are_rejected(self):
        with self.assertRaises(ValueError):
            bns_lab._rows("NEDORA_119 = ()")
        for row in ("(0.2, 1, 1),", "(0.2, 2, 1, 0, 0, 0),", "(0.2, 1, 1, 0, 1/3, 0),"):
            with self.assertRaises(ValueError):
                bns_lab._rows("NEDORA_119 = (" + row * 119 + ")")

    @unittest.skipUnless(shutil.which("node"), "Node is required for the web comparison")
    def test_web_scores_match_benchmark_and_exact_rounding_intervals(self):
        script = """
const bns = require("./web/experiments/bns-model.js");
const rows = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const out = {};
for (const eq of [3,11]) {
  out[eq] = bns.intervals(rows,eq);
  for (const mode of ["raw","abs","clamp0"]) {
    for (const group of ["all","equal","unequal"]) {
      const {points,...scores} = bns.evaluate(rows,eq,mode,group);
      out[[eq,mode,group]] = scores;
    }
  }
}
console.log(JSON.stringify(out));
"""
        web = json.loads(subprocess.check_output(
            ["node", "-e", script], input=json.dumps(self.rows).encode(), cwd=ROOT))
        groups = {
            "all": benchmark.NEDORA_119,
            "equal": [r for r in benchmark.NEDORA_119 if r[1] == r[2]],
            "unequal": [r for r in benchmark.NEDORA_119 if r[1] < r[2]],
        }
        targets = [Fraction(row[3]) for row in self.rows]
        mean = sum(targets) / len(targets)
        var = sum((y - mean) ** 2 for y in targets) / len(targets)
        half = Fraction(1, 2_000_000)
        for eq in (3, 11):
            spec = next(s for s in benchmark.MODELS if s.eq_id == f"eq-{eq}")
            mse, _, r2, _ = map(lambda x: Fraction(str(x)), spec.table1)
            a = (mse - half, mse + half)
            b = (var * (1 - r2 - half), var * (1 - r2 + half))
            gap = max(0, a[0] - b[1], b[0] - a[1])
            bounds = web[str(eq)]
            self.assertEqual(bounds["overlap"], gap == 0)
            self.assertAlmostEqual(bounds["gap"], float(gap), delta=1e-19)
            for got, want in zip(bounds["mse"] + bounds["fromR2"], a + b, strict=True):
                self.assertAlmostEqual(got, float(want), delta=1e-18)
            for group, rows in groups.items():
                raw = benchmark.evaluate_subset(rows, spec.fn)
                for mode in ("raw", "abs", "clamp0"):
                    with self.subTest(eq=eq, group=group, mode=mode):
                        got = web[f"{eq},{mode},{group}"]
                        want = benchmark.evaluate_subset(rows, spec.fn, mode=mode)
                        self.assertEqual(got["n"], len(rows))
                        self.assertEqual(got["negative"], raw["neg_count"])
                        self.assertEqual(got["equalNegative"], raw["neg_q_eq_1"])
                        self.assertAlmostEqual(got["mse"], want["mse"], delta=1e-16)
                        self.assertAlmostEqual(got["r2"], want["r2"], delta=2e-15)
                        self.assertAlmostEqual(got["variance"], want["mse"] / (1 - want["r2"]), delta=1e-16)
