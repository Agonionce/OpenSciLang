"""Directed relative tolerances in three offline Python kernel mirrors."""
import unittest

from kernel.boyle import negative_control_boyle as boyle
from kernel.coulomb import negative_control_coulomb as coulomb
from kernel.kepler import negative_control_kepler as kepler


class DirectedToleranceTests(unittest.TestCase):
    def check_band(self, d, inputs, exact, integer):
        # Second quantity / reference = num / den. Swapping the observations
        # inverts this ratio: the lower endpoint becomes 1 + 1/(d-1), outside.
        for num, den, forward, reverse in [
            (d, d, True, True),
            (d - 1, d, True, False),
            (d + 1, d, True, True),
            (d - 2, d - 1, False, False),
            (d, d - 1, False, True),
        ]:
            first, second = inputs(num, den)
            for check in (exact, integer):
                with self.subTest(check=check.__name__, first=first, second=second):
                    self.assertIs(check(*first, *second), forward)
                    self.assertIs(check(*second, *first), reverse)

    def test_boyle(self):
        # Halving volume doubles the predicted absolute pressure.
        self.check_band(80, lambda n, m: ((m, 2), (2 * n, 1)),
                        boyle.exact_boyle_within_tol, boyle.impl_boyle_within_tolerance)

    def test_boyle_just_outside_the_lower_limit(self):
        # The relative deficit is 2/159, just over 1/80. Truncating to
        # whole basis points gives 125, which would admit the wrong pair.
        self.assertEqual(10_000 * 2 // 159, 125)
        for check in (boyle.exact_boyle_within_tol, boyle.impl_boyle_within_tolerance):
            self.assertFalse(check(159, 2, 314, 1))

    def test_kepler(self):
        # T²/a³ is 1/n and 1/m. Scaling (T, a) by (8, 4) keeps the orbits distinct.
        self.check_band(200, lambda n, m: ((n, n), (8 * m, 4 * m)),
                        kepler.exact_kepler_within_tol, kepler.impl_kepler_within_tolerance)

    def test_coulomb(self):
        # Halving separation quadruples the predicted total torsion.
        self.check_band(20, lambda n, m: ((m, 2), (4 * n, 1)),
                        coulomb.exact_coulomb_within_tol, coulomb.impl_coulomb_within_tolerance)
