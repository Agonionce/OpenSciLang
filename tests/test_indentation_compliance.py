from fractions import Fraction as F
import unittest

from tools import indentation_compliance as model


class ComplianceTests(unittest.TestCase):
    def test_table_anchored_round_trip_and_alternative(self):
        # Table 1 and section 3, not readings from Figures 10/11.
        al, cu, pi, tip = F(91, 7040), F(7, 1000), F(91, 361), F(3317, 3800000)
        er = F(6353600000, 467541649)
        m = model.material_compliance_per_gpa(er, tip)
        self.assertEqual(m, F(3, 4) * al + F(1, 4) * pi)
        self.assertEqual(model.film_compliance_per_gpa(m, pi, F(1, 4)), al)
        second_x = F(795277, 2965952)
        self.assertEqual(model.substrate_weight(m, cu, pi), second_x)
        self.assertEqual(model.mixed_compliance_per_gpa(cu, pi, second_x), m)

    def test_exact_continuum_with_independent_expected_values(self):
        for weight, film in [(F(0), F(1, 20)), (F(1, 6), F(1, 100)), (F(9, 49), F(1, 200))]:
            self.assertEqual(model.mixed_compliance_per_gpa(film, F(1, 4), weight), F(1, 20))
            self.assertEqual(model.film_compliance_per_gpa(F(1, 20), F(1, 4), weight), film)

    def test_consistent_ambiguity_vs_no_solution(self):
        self.assertIsNone(model.film_compliance_per_gpa(2, 2, 1))
        self.assertIsNone(model.substrate_weight(2, 2, 2))
        with self.assertRaises(ValueError):
            model.film_compliance_per_gpa(1, 2, 1)
        with self.assertRaises(ValueError):
            model.substrate_weight(1, 2, 2)
        self.assertEqual(model.substrate_weight(2, 3, 2), 1)
        self.assertEqual(model.substrate_weight(3, 3, 2), 0)
        self.assertEqual(model.substrate_weight(3, 2, 3), 1)

    def test_complete_feasible_intervals_and_exact_boundary(self):
        interval = model.feasible_substrate_weight_interval
        self.assertEqual(interval(1, 4), (F(0), F(1, 4), False))
        self.assertEqual(interval(4, 1), (F(0), F(1), False))
        self.assertEqual(interval(4, 4), (F(0), F(1), True))
        self.assertGreater(model.film_compliance_per_gpa(1, 4, F(249, 1000)), 0)
        for m, s, x in [(1, 4, F(1, 4)), (1, 4, F(251, 1000)), (4, 1, 1)]:
            with self.subTest(m=m, s=s, x=x), self.assertRaises(ValueError):
                model.film_compliance_per_gpa(m, s, x)
        self.assertGreater(model.film_compliance_per_gpa(4, 1, ".999"), 0)
        self.assertEqual(model.film_compliance_per_gpa(4, 4, ".999"), 4)
        self.assertIsNone(model.film_compliance_per_gpa(4, 4, 1))
        with self.assertRaises(ValueError):
            interval(0, 4)

    def test_interval_amplification_and_no_clipping(self):
        lo, hi = F(1999, 1000), F(2001, 1000)
        self.assertEqual(model.film_compliance_bounds_per_gpa(lo, hi, 2, 0), (lo, hi))
        self.assertEqual(model.film_compliance_bounds_per_gpa(lo, hi, 2, ".99"), (F("1.9"), F("2.1")))
        self.assertIsNone(model.film_compliance_bounds_per_gpa(lo, hi, 2, 1))
        for bad in [(hi, lo, 2, 0), (1, hi, 2, ".5"), (1, "1.5", 2, 1)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                model.film_compliance_bounds_per_gpa(*bad)

    def test_reject_outside_mixture_and_bad_units_or_precision(self):
        for fn, args in [
            (model.substrate_weight, (4, 2, 3)),
            (model.film_compliance_per_gpa, (1, 4, ".5")),
            (model.mixed_compliance_per_gpa, (2, 3, 25)),
            (model.material_compliance_per_gpa, (1140, ".009")),
            (model.compliance_per_gpa, (1, ".5")),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                fn(*args)
        with self.assertRaises(TypeError):
            model.compliance_per_gpa(70.4, ".3")

    def test_fixed_unit_certificate_cross_check(self):
        # Exercise the arithmetic obligation independently of the (unbuilt) Rattle.
        scale = 10 ** 6
        for cf, cs, k, expected in [
            (10000, 100000, 250000, 32500000000),
            (1, scale, 0, scale), (1, scale, scale, scale ** 2),
            (scale, scale, 1, scale ** 2),
        ]:
            n = (scale - k) * cf + k * cs
            self.assertEqual(n, expected)
            self.assertTrue(scale * min(cf, cs) <= n <= scale * max(cf, cs))
            self.assertEqual(model.mixed_compliance_per_gpa(F(cf, scale), F(cs, scale), F(k, scale)),
                             F(n, scale ** 2))

    def test_compliance_unit_scale_and_exact_tip_term(self):
        self.assertEqual(model.compliance_per_gpa(1140, ".07"), F(3317, 3800000))
        self.assertEqual(model.compliance_per_gpa("70.4", ".3"), F(91, 7040))
        self.assertEqual(model.compliance_per_gpa(70400, ".3"), F(91, 7040000))


if __name__ == "__main__":
    unittest.main()
