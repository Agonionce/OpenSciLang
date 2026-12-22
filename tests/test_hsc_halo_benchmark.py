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
                for s, c in ((0.5, 1.0), (1 / 0.7, 1.0), (1.0, 0.5), (1.0, 2.0)):
                    gap = mod.unit_gap(row, s, c)
                    self.assertTrue(gap < 1e-9 or gap > 1e-2, (row.rank, s, c, gap))

    def test_large_density_conversions_do_not_change_the_answer(self):
        for c in (1e-12, 1e12):
            for row in mod.ROWS:
                if row.linear:
                    density = mod.unit_freedom(row)[1]
                    self.assertEqual(mod.unit_gap(row, 1.0, c) < 1e-9, density, (row.rank, c))
            self.assertGreater(mod.unit_gap(mod.BY_RANK[22], 1 / 0.7, c), 1e-2)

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

    def test_target_on_the_excluded_value_is_outside_the_family(self):
        for rank, scale in ((21, lambda d: 1 / (mod.R_MIN * d)), (38, lambda d: 1 / d)):
            row = mod.BY_RANK[rank]
            # Rescaled so that the target equals 1/r (rank 21) or 1 (rank 38) at R_MIN.
            c = scale(row.rho(mod.R_MIN, *row.sample))
            self.assertGreater(mod.unit_gap(row, 1.0, c), 1e-2, rank)
        with self.assertRaises(ValueError):  # density would underflow, not a real gap
            mod.unit_gap(mod.BY_RANK[38], 10.0, 1.0)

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

    def test_densities_are_finite_in_the_stated_domain(self):
        for row in mod.ROWS:
            for r in (mod.R_MIN, .7, 1.9, mod.R_MAX):
                for p in (1 / 3, 1.0, 3.0):
                    for q in (1 / 3, 1.0, 3.0):
                        self.assertTrue(math.isfinite(row.rho(r, p, q)), (row.rank, r, p, q))

    def test_exact_poles_raise(self):
        for rank, r, q in ((2, 1.0, 1.0), (22, 0.5, 0.25)):
            with self.assertRaises(ZeroDivisionError):
                rho(rank, r, 1.0, q)

    def test_pole_parameters(self):
        for r in (mod.R_MIN, .7, 1.2, 1.9, mod.R_MAX):
            for rank, theta1 in ((2, mod.rank2_pole_q(r)), (22, mod.rank22_pole_theta1(r))):
                # 1/rho passes through zero at r.
                below, above = (1 / rho(rank, r * k, 1, theta1) for k in (1 - 1e-6, 1 + 1e-6))
                self.assertLess(below * above, 0, (rank, r))
                self.assertLess(max(abs(below), abs(above)), 1e-3, (rank, r))

    def test_pole_ranges(self):
        self.assertAlmostEqual(mod.rank2_pole_q(mod.R_MIN), (3 / 7) ** ((7 / 3) ** (3 / 7)), places=14)
        self.assertAlmostEqual(mod.rank22_pole_theta1(mod.R_MAX), -690 / 49, places=12)
        log = math.log(mod.R_TANGENT)
        self.assertAlmostEqual(log * (log + 1), 1 / mod.R_TANGENT, places=14)
        radii = [mod.R_MIN + k * (mod.R_MAX - mod.R_MIN) / 1000 for k in range(1001)]
        q = [mod.rank2_pole_q(r) for r in radii]
        self.assertEqual(min(q), q[0])
        self.assertLessEqual(max(q), mod.rank2_pole_q(mod.R_TANGENT))
        theta1 = [mod.rank22_pole_theta1(r) for r in radii]
        self.assertEqual(min(theta1), theta1[-1])
        self.assertLessEqual(max(theta1), .25)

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
