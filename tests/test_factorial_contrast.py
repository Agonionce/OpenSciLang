from fractions import Fraction as F
import unittest

from tools.factorial_contrast import SOIL_DRAG_N, contrast_2x2


class FactorialContrastTests(unittest.TestCase):
    def test_published_rows_and_nonuniform_rounding_places(self):
        self.assertEqual(SOIL_DRAG_N[1][-1], "8")
        r = contrast_2x2(*SOIL_DRAG_N)
        self.assertEqual(
            (r.low.center, r.high.center, r.interaction.center, r.equal_stratum_pool.center),
            (F(2, 5), -F(7, 6), -F(47, 30), -F(23, 60)),
        )
        self.assertEqual(r.low.display_bounds, (F(3, 20), F(13, 20)))
        self.assertEqual(r.high.display_bounds, (-F(19, 15), -F(16, 15)))
        self.assertEqual(r.interaction.display_bounds, (-F(23, 12), -F(73, 60)))
        self.assertEqual(r.equal_stratum_pool.display_bounds, (-F(67, 120), -F(5, 24)))

    def test_opposite_signed_changes_cancel_centers_but_not_uncertainty(self):
        r = contrast_2x2(["-1.25"], ["+0.25"], ["+0.25"], ["-1.25"])
        self.assertEqual((r.low.center, r.high.center), (F(3, 2), -F(3, 2)))
        self.assertEqual(r.interaction.center, -3)
        self.assertEqual(r.equal_stratum_pool.display_bounds, (-F(1, 100), F(1, 100)))

    def test_same_value_different_display_precision(self):
        arrays = (*SOIL_DRAG_N[:1], ("7.4", "7.8", "8.0"), *SOIL_DRAG_N[2:])
        literal, padded = contrast_2x2(*SOIL_DRAG_N), contrast_2x2(*arrays)
        self.assertEqual(literal.interaction.center, padded.interaction.center)
        self.assertEqual(padded.interaction.display_radius, F(1, 5))
        self.assertEqual(literal.interaction.display_radius, F(7, 20))

    def test_swap_levels_reverses_only_centers(self):
        ll, lh, hl, hh = SOIL_DRAG_N
        a, b = contrast_2x2(ll, lh, hl, hh), contrast_2x2(lh, ll, hh, hl)
        for field in ("low", "high", "interaction", "equal_stratum_pool"):
            x, y = getattr(a, field), getattr(b, field)
            self.assertEqual(x.center, -y.center)
            self.assertEqual(x.display_radius, y.display_radius)

    def test_unbalanced_counts_are_not_pooled_over_individuals(self):
        r = contrast_2x2(["0"], ["2", "2", "2"], ["4", "4", "4"], ["3"])
        self.assertEqual((r.low.center, r.high.center), (2, -1))
        self.assertEqual(r.equal_stratum_pool.center, F(1, 2))

    def test_invalid_or_missing_data_are_not_zero_filled(self):
        for invalid in (None, [], ["1", ""], ["NaN"], [8.0], ["1/2"], ["1e2"], "8"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                contrast_2x2(invalid, *SOIL_DRAG_N[1:])


if __name__ == "__main__":
    unittest.main()
