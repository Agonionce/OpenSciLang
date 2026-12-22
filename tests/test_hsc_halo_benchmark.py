"""Checks for tools/hsc_halo_benchmark.py. All parameters are test inputs, not fits."""
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import hsc_halo_benchmark as mod

RADII = (mod.R_MIN, 0.7, 1.0, 1.9, mod.R_MAX)


def rho(rank, r, p, q):
    return mod.BY_RANK[rank].rho(r, p, q)


class HscHaloBenchmarkTest(unittest.TestCase):
    def test_linear_forms_match_the_printed_formulas(self):
        for row in mod.ROWS:
            if row.linear:
                # s = c = 1 changes nothing, so the family must reproduce itself.
                self.assertLess(mod.unit_gap(row, 1.0, 1.0), 1e-9, row.rank)

    def test_unit_freedom(self):
        length = {row.rank for row in mod.ROWS if mod.unit_freedom(row)[0]}
        density = {row.rank for row in mod.ROWS if mod.unit_freedom(row)[1]}
        self.assertEqual(length, {6, 7, 10, 32, 38, 49, 50, 53})
        self.assertEqual(density, {1, 2, 4, 5, 6, 7, 10, 22, 32})

    def test_failed_unit_changes_are_not_rounding(self):
        for row in mod.ROWS:
            if row.linear:
                for s, c in ((0.5, 1.0), (1.0, 2.0)):
                    gap = mod.unit_gap(row, s, c)
                    self.assertTrue(gap < 1e-9 or gap > 1e-2, (row.rank, s, c, gap))

    def test_explicit_length_maps(self):
        s, p, q = 1.7, 2.0, 1.3
        maps = {6: (p / s ** 2, q ** s), 10: (p / s, q ** s), 32: (p / s ** 3, q * s ** 2),
                38: (p, q ** s), 49: (p * s, q ** s), 50: (p / s, q ** s), 53: (p / s, q ** s)}
        for rank, new in maps.items():
            for r in RADII:
                self.assertTrue(math.isclose(rho(rank, s * r, p, q), rho(rank, r, *new),
                                             rel_tol=1e-9), (rank, r))

    def test_ranks_8_and_21_allow_one_coupled_change(self):
        self.assertLess(mod.unit_gap(mod.BY_RANK[8], 0.5, 2.0), 1e-9)
        self.assertLess(mod.unit_gap(mod.BY_RANK[21], 0.5, 0.5), 1e-9)

    def test_centre_values_fixed_by_the_formula(self):
        for p, q in ((0.3, 5.0), (4.0, 0.2)):
            self.assertAlmostEqual(rho(3, 1e-7, p, q), 1, places=4)
            self.assertAlmostEqual(rho(9, 1e-7, p, q), 1, places=4)
            self.assertAlmostEqual(rho(8, 1e-7, p, q) / 1e-7, 1, places=4)
            self.assertAlmostEqual(rho(21, 1e-7, p, q) * 1e-7, 1, places=4)

    def test_outer_behaviour(self):
        cases = (  # rank, p, q, limit
            (1, 2, .5, 0), (3, .5, .5, 0), (4, 2, .5, 0), (5, .5, 2, 0),
            (6, 2, 1.5, 0), (6, 2, .5, math.inf), (7, 1.5, 2, 0), (7, .5, 2, math.inf),
            (8, 1.5, .5, 0), (8, 1, 1.5, 0), (8, .5, 2, math.inf),
            (9, 1.5, .5, 0), (9, 1, 2, math.inf), (10, 2, 1.5, 0), (10, 2, .5, math.inf),
            (32, 2, 2, math.inf), (38, .5, .5, 1), (38, 5, .5, 1), (38, 5, 1.5, 0),
            (38, .5, 1.5, math.inf), (49, 2, 1.5, 1), (49, 2, .8, 0),
            (50, 2, 1.5, 1), (50, 2, .8, math.inf), (53, 2, .6, 1), (53, 2, 1.2, math.inf))
        for rank, p, q, limit in cases:
            near, far = rho(rank, 12.0, p, q), rho(rank, 16.0, p, q)
            if limit == 1:
                self.assertTrue(abs(far - 1) < min(.02, abs(near - 1)), (rank, near, far))
            elif limit == 0:
                self.assertTrue(far < near < 1, (rank, near, far))
            else:
                self.assertTrue(far > near > 1, (rank, near, far))
        self.assertAlmostEqual(24000 * rho(21, 24000.0, 2, 1.01), 1, places=6)
        self.assertAlmostEqual(24000 * rho(22, 24000.0, 2, 1.5), .5, places=3)

    def test_rank_32_turns_up_or_changes_sign(self):
        turn = 4 ** (1 / 3)
        self.assertLess(rho(32, turn, 2, 1), min(rho(32, .9 * turn, 2, 1), rho(32, 1.1 * turn, 2, 1)))
        self.assertGreater(rho(32, 1.9, -8, 1), 0)
        self.assertLess(rho(32, 2.1, -8, 1), 0)

    def test_rank_2_poles(self):
        self.assertAlmostEqual(mod.R_TANGENT, 1.559134, places=6)
        self.assertAlmostEqual(mod.Q_POLE_FREE, 1.248844, places=6)
        self.assertEqual(mod.rank2_poles(1.25), [])
        self.assertAlmostEqual(mod.rank2_poles(1.0)[0], 1)
        for q, count in ((.1, 1), (.5, 1), (1.001, 2), (1.1, 2), (1.24, 2)):
            poles = mod.rank2_poles(q)
            self.assertEqual(len(poles), count)
            for r in poles:
                self.assertAlmostEqual(q ** (r ** r), r, places=9)
                self.assertLess(rho(2, r * (1 - 1e-6), 1, q) * rho(2, r * (1 + 1e-6), 1, q), 0)
        self.assertAlmostEqual(mod.rank2_poles(math.exp(mod._g(mod.R_MIN)))[0], mod.R_MIN)

    def test_rank_22_poles(self):
        self.assertEqual(mod.rank22_poles(.26), [])
        self.assertEqual(mod.rank22_poles(.25), [.5, .5])
        self.assertEqual(len(mod.rank22_poles(-3)), 1)
        self.assertAlmostEqual(mod.rank22_poles(mod.R_MAX - mod.R_MAX ** 2)[0], mod.R_MAX)

    def test_pole_inputs_outside_the_domain(self):
        for call in (lambda: mod.rank2_poles(0), lambda: mod.rank22_poles(0)):
            self.assertRaises(ValueError, call)

    def test_duplicates(self):
        for first, second, _, convert in mod.DUPLICATES:
            for p, q in ((2.0, 1.5), (.7, .8)):
                for r in RADII:
                    self.assertTrue(math.isclose(rho(first, r, p, q), rho(second, r, *convert(p, q)),
                                                 rel_tol=1e-12), (first, second, r))

    def test_report_totals(self):
        text = mod.report()
        self.assertIn("13 of 17 rows", text)
        self.assertEqual(text.count("residual "), 17)


if __name__ == "__main__":
    unittest.main()
