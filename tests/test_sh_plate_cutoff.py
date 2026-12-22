from fractions import Fraction as F
import unittest

from tools.sh_plate_cutoff import (
    SHMode, classify_sh_mode, possible_sh_regimes, shear_speed_squared, torsional_speed_squared,
)


class SHCutoffTests(unittest.TestCase):
    def test_closed_speed_squared_interval(self):
        # SH2 cutoff speed = 2fd/n = 1500 m/s. Both offsets vanish in binary64.
        c2, step = 1500**2, F(1, 10**12)
        lo, hi = c2 - step, c2 + 3 * step
        for bounds, expected in [
            ((lo, lo), {"propagating"}),
            ((lo, c2), {"propagating", "cutoff"}),
            ([lo, hi], {"propagating", "cutoff", "evanescent"}),
            ((c2, c2), {"cutoff"}),
            ((c2, hi), {"cutoff", "evanescent"}),
            ((hi, hi), {"evanescent"}),
        ]:
            with self.subTest(bounds=bounds):
                actual = possible_sh_regimes(300_000, ".005", 2, bounds)
                self.assertIsInstance(actual, frozenset)
                self.assertEqual(actual, expected)

    def test_sh0_still_validates_speed_bounds(self):
        self.assertEqual(possible_sh_regimes(1, 1, 0, ("2", "10")), {"propagating"})
        for bounds in (None, "12", (1,), [1, 2, 3], (2, 1), (0, 1), (-1, 1),
                       (True, 2), (1, 2.0), (1, "NaN")):
            with self.subTest(bounds=bounds), self.assertRaises((TypeError, ValueError)):
                possible_sh_regimes(1, 1, 0, bounds)

    def test_same_torsional_frequency_does_not_require_a_unique_modulus(self):
        # The two rods in the density exercise have different E but the same G/rho.
        speed_sq = torsional_speed_squared(1, 1000)
        self.assertEqual(speed_sq, 4_000_000)
        for density, young in [(2700, 27_000_000_000), (7800, 78_000_000_000)]:
            self.assertEqual(shear_speed_squared(young, F(1, 4), density), speed_sq)
        self.assertEqual(classify_sh_mode(250_000, ".004", 1, speed_sq).regime, "cutoff")

    def test_from_rod_measurements_to_a_hypothetical_plate(self):
        # Leon & Chen, Tables 7-8 (doi:10.3390/vibration2010010). Only the
        # rod inputs are measured. Assume the same material in a free 4 mm plate.
        aluminium = torsional_speed_squared(".73660", "2083.02")
        steel = torsional_speed_squared(".2794", "5686.97")
        self.assertEqual(aluminium, F("3068.705064")**2)
        self.assertEqual(steel, F("3177.878836")**2)
        self.assertEqual(classify_sh_mode(390_000, ".004", 1, aluminium).regime, "propagating")
        self.assertEqual(classify_sh_mode(390_000, ".004", 1, steel).regime, "evanescent")

        # At the printed central values, the exact first cutoff is L*f_T/d.
        # Rounding the intermediate speed to whole m/s reverses a nearby decision.
        for hz, expected in [(383_588, "evanescent"), ("383588.133", "cutoff"), (383_589, "propagating")]:
            self.assertEqual(classify_sh_mode(hz, ".004", 1, aluminium).regime, expected)
        self.assertEqual(classify_sh_mode(383_594, ".004", 1, aluminium).regime, "propagating")
        self.assertEqual(classify_sh_mode(383_594, ".004", 1, 3069**2).regime, "evanescent")
        # Vary just the reported frequency by ±0.45 Hz. The sign is no longer fixed.
        for f, expected in [("2082.57", "propagating"), ("2083.47", "evanescent")]:
            c2 = torsional_speed_squared(".73660", f)
            self.assertEqual(classify_sh_mode(383_594, ".004", 1, c2).regime, expected)

    def test_second_sh_mode_from_rod_torsion(self):
        # c = 1800 m/s, so q = (150² - 200²) m⁻². Using n instead of n² gives +2500.
        c2 = torsional_speed_squared(".4", 2250)
        mode = classify_sh_mode(270_000, ".005", 2, c2)
        self.assertEqual(mode.k_over_2pi_squared_per_m2, -17_500)
        self.assertEqual(mode.regime, "evanescent")

    def test_torsional_inputs_use_the_same_positive_exact_domain(self):
        for bad in (True, 1.0, 0, -1, "-0.1", "NaN", "1/0"):
            for args in ((bad, 1), (1, bad)):
                with self.subTest(args=args), self.assertRaises((TypeError, ValueError)):
                    torsional_speed_squared(*args)

    def test_direct_construction_preserves_exact_sign(self):
        for value in (float("nan"), float("inf"), 0.0, True):
            with self.subTest(value=value), self.assertRaises(TypeError):
                SHMode(value)
        for value in ("NaN", "1/0", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                SHMode(value)
        self.assertEqual(SHMode("-1/7").regime, "evanescent")
        self.assertEqual(SHMode(0).regime, "cutoff")
        self.assertIsNone(SHMode("0").wavelength_squared_m2)
        self.assertIsInstance(SHMode(3).wavelength_squared_m2, F)
        self.assertEqual(SHMode(3).wavelength_squared_m2, F(1, 3))

    def test_source_parameter_control(self):
        c2 = shear_speed_squared(7_400_000_000, ".33", 1230)
        self.assertEqual(c2, F(370000000000, 163590))
        for f in (15_000, 30_000, 65_000, 100_000):
            self.assertEqual(classify_sh_mode(f, ".004", 0, c2).regime, "propagating")
            self.assertEqual(classify_sh_mode(f, ".004", 1, c2).regime, "evanescent")

    def test_one_hertz_boundary_and_signed_residual(self):
        for f, regime, expected in [
            (199_999, "evanescent", F(-399999, 2560000)),
            (200_000, "cutoff", F(0)),
            (200_001, "propagating", F(400001, 2560000)),
        ]:
            with self.subTest(f=f):
                answer = classify_sh_mode(f, ".004", 1, 1600**2)
                self.assertEqual(answer.regime, regime)
                self.assertEqual(answer.k_over_2pi_squared_per_m2, expected)
                self.assertEqual(answer.wavelength_squared_m2, 1 / expected if expected > 0 else None)

    def test_material_endpoint_sensitivity(self):
        # Treat the marginal ranges as a box, not a joint confidence region.
        lowest = shear_speed_squared(6_300_000_000, ".37", 1272)
        highest = shear_speed_squared(8_500_000_000, ".29", 1188)
        for c2, lower_hz in ((lowest, 168_058), (highest, 208_161)):
            self.assertLess((F(8, 1000) * lower_hz)**2, c2)
            self.assertGreater((F(8, 1000) * (lower_hz + 1))**2, c2)
            self.assertEqual(classify_sh_mode(100_000, ".004", 1, c2).regime, "evanescent")

    def test_half_thickness_or_kilohertz_are_not_substitutes(self):
        args = (250_000, ".004", 1, 1600**2)
        self.assertEqual(classify_sh_mode(*args).regime, "propagating")
        self.assertEqual(classify_sh_mode(args[0], ".002", *args[2:]).regime, "evanescent")
        self.assertEqual(classify_sh_mode(250, *args[1:]).regime, "evanescent")

    def test_uniform_sh0_wavelength_changes_as_inverse_frequency(self):
        a = classify_sh_mode(10_000, ".004", 0, 1600**2)
        b = classify_sh_mode(40_000, ".005", 0, 1600**2)
        self.assertEqual(a.wavelength_squared_m2, 16 * b.wavelength_squared_m2)
        self.assertEqual(a.wavelength_squared_m2, F(16, 100)**2)

    def test_fixed_unit_integer_comparison_matches_signed_rational(self):
        for d_mm, f, n, c in [(4, 199_999, 1, 1600), (4, 200_000, 1, 1600),
                               (4, 200_001, 1, 1600), (1000, 10**6, 100, 10_000)]:
            lhs, rhs = 4 * d_mm**2 * f**2, 10**6 * n**2 * c**2
            self.assertLess(max(lhs, rhs), 2**64)
            expected = "propagating" if lhs > rhs else "evanescent" if lhs < rhs else "cutoff"
            # Independent dimensional comparison before squaring either side.
            linear = 2 * F(d_mm, 1000) * f - n * c
            direct = "propagating" if linear > 0 else "evanescent" if linear < 0 else "cutoff"
            self.assertEqual(direct, expected)
            self.assertEqual(classify_sh_mode(f, F(d_mm, 1000), n, c**2).regime, direct)

    def test_reject_nonphysical_parameters(self):
        for args in [(0, 1, 0, 1), (1, 0, 0, 1), (1, 1, -1, 1), (1, 1, True, 1),
                     (1, 1, F(1, 2), 1), (1, 1, 0, 0)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                classify_sh_mode(*args)
        for args in [(0, 0, 1), (1, ".5", 1), (1, -1, 1), (1, 0, -1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                shear_speed_squared(*args)
        with self.assertRaises(TypeError):
            classify_sh_mode(1.0, 1, 0, 1)


if __name__ == "__main__":
    unittest.main()
