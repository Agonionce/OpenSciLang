from fractions import Fraction
import math
import unittest

from tools.fractional_wave import (
    U16_MAX,
    U64_MAX,
    caputo_weight,
    check,
    cubic_quadrature_gap,
    fixed_point_check_half,
    floor_scaled_weight_half,
    full_and_truncated,
    naive_floor_tail_sum_half,
    one_step_error_bound_u64,
    outward_tail_upper_half,
    prefactor,
    quadratic_exact_ratio_half,
)


class FractionalWaveTests(unittest.TestCase):
    def test_nonzero_tail_near_second_order(self):
        # At this order the two powers both round to 1 + 2**-52 in binary64.
        nu = math.nextafter(2.0, 1.0)
        result = full_and_truncated([2**52, 0, 0], nu, 1.0, window=2)
        for key in ("abs_error", "error_bound"):
            self.assertAlmostEqual(result[key], math.log(1.5), places=14)
        self.assertEqual(result["relative_error"], 1.0)
        self.assertEqual(caputo_weight(0, nu), 1.0)
        self.assertGreater(caputo_weight(2**53, 1.5), 0)

    def test_prefactor_straddles_integer_beyond_50_digits(self):
        # h=2**-332 makes the squared prefactor scale**2 / (2**330 * pi).
        # An independent decimal enclosure puts adjacent integer scales
        # on opposite sides of 1 even when the floating-point values coincide.
        above = 82894214566140024251904084027232219738384250349791
        pi_lo = Fraction("3.14159265358979323846264338327950288419716939937510582097494459")
        self.assertLess(Fraction((above-1)**2, 2**330), pi_lo)
        self.assertGreater(Fraction(above**2, 2**330), pi_lo + Fraction(1, 10**62))
        for scale, ceiling in [(above-1, 1), (above, 2)]:
            for rounding in ("ceil", "floor"):
                result = fixed_point_check_half([1, 1, 1, 0], 2.0**-332, 1, scale, 1,
                                                c_round=rounding)
                self.assertEqual(result["c_hi"], ceiling)
                self.assertEqual(result["c_hat"], ceiling - (rounding == "floor"))
                self.assertEqual(result["bound_scaled"], ceiling)

    def test_cubic_reference_rejects_underflow(self):
        with self.assertRaisesRegex(ArithmeticError, "underflow"):
            cubic_quadrature_gap(1, 1e-220)

    def test_telescoping_weights(self):
        for nu in (1.25, 1.5, 1.75):
            total = sum(caputo_weight(k, nu) for k in range(20))
            self.assertAlmostEqual(total, 20 ** (2.0 - nu), places=12)

    def test_quadratic_exact_and_c1(self):
        res = full_and_truncated([1.0] * 16, nu=1.5, h=1.0, window=4)
        self.assertAlmostEqual(res["full"], 8.0 / math.sqrt(math.pi), places=12)
        self.assertAlmostEqual(res["truncated"], 4.0 / math.sqrt(math.pi), places=12)
        self.assertAlmostEqual(res["abs_error"], res["error_bound"], places=12)
        self.assertEqual(quadratic_exact_ratio_half(16, 4), Fraction(1, 2))
        self.assertEqual(quadratic_exact_ratio_half(10000, 100), Fraction(9, 10))
        self.assertTrue(res["bound_holds"])

    def test_non_unit_step_scaling(self):
        # For g(t) = t^2 / 2, D^{3/2} g(t_n) = (2 / sqrt(pi)) * (n * h)^(1/2).
        for h in (0.25, 2.5):
            res = full_and_truncated([1.0] * 16, nu=1.5, h=h, window=4)
            self.assertAlmostEqual(res["full"], 2.0 * math.sqrt(16 * h) / math.sqrt(math.pi), places=12)
            self.assertAlmostEqual(res["truncated"], 2.0 * math.sqrt(4 * h) / math.sqrt(math.pi), places=12)
            self.assertTrue(res["bound_holds"])
        cubic = cubic_quadrature_gap(n=4, h=0.25)
        self.assertAlmostEqual(cubic["continuous_exact"], 4.0 / (3.0 * math.sqrt(math.pi)), places=12)

    def test_alternating_history_stays_bounded(self):
        leibniz_m100 = prefactor(1.5, 1.0) * caputo_weight(100, 1.5)
        for n in (200, 1000, 10000):
            res = full_and_truncated([(-1.0) ** j for j in range(1, n + 1)], nu=1.5, h=1.0, window=100)
            self.assertTrue(res["bound_holds"])
            self.assertLessEqual(res["abs_error"], leibniz_m100)
            self.assertLess(res["abs_error"], res["error_bound"])

    def test_catastrophic_cancellation_and_tiny_scale(self):
        # Large retained terms must not corrupt tail error via full - trunc cancellation.
        res1 = full_and_truncated([2.7, 1e16], nu=1.5, h=1.0, window=1)
        expected1 = prefactor(1.5, 1.0) * caputo_weight(1, 1.5) * 2.7
        self.assertAlmostEqual(res1["truncation_error"], expected1, places=12)
        self.assertTrue(res1["bound_holds"])

        res2 = full_and_truncated([1.0, 1e15, -1e15], nu=1.5, h=1.0, window=2)
        expected2 = prefactor(1.5, 1.0) * caputo_weight(2, 1.5)
        self.assertAlmostEqual(res2["truncation_error"], expected2, places=12)
        self.assertTrue(res2["bound_holds"])

        # Tiny scale and zero full_val checks.
        tiny = full_and_truncated([1e-20, 0.0], nu=1.5, h=1.0, window=1)
        self.assertTrue(tiny["bound_holds"])
        self.assertAlmostEqual(tiny["abs_error"], tiny["error_bound"], delta=1e-32)

        zero_all = full_and_truncated([0.0, 0.0], nu=1.5, h=1.0, window=1)
        self.assertIsNone(zero_all["relative_error"])
        self.assertEqual(zero_all["abs_error"], 0.0)
        self.assertTrue(zero_all["bound_holds"])

    def test_caputo_extreme_scale_recovers_underflowed_weight_product(self):
        tiny = math.ulp(0.0)
        h = 1e300
        # Half-order analytic identity: b_1 = 1/(sqrt(2)+1).
        expected = ((2 / math.sqrt(math.pi)) * math.sqrt(h) * tiny) / (math.sqrt(2)+1)
        result = full_and_truncated([tiny, 0.0], 1.5, h, 1)
        self.assertGreater(result["full"], 0.0)
        self.assertTrue(math.isclose(result["full"], expected, rel_tol=2e-15))
        self.assertEqual(result["full"], result["truncation_error"])
        self.assertEqual(result["truncated"], 0.0)
        self.assertEqual(result["relative_error"], 1.0)
        self.assertTrue(result["bound_holds"])

    def test_caputo_extreme_scale_recovers_large_sum_and_bound(self):
        # Four equal histories telescope to sqrt(4) in the half-order case.
        expected = (4 / math.sqrt(math.pi)) * (math.sqrt(1e-300) * 1e308)
        result = full_and_truncated([1e308] * 4, 1.5, 1e-300, 4)
        self.assertTrue(math.isclose(result["full"], expected, rel_tol=2e-15))
        self.assertEqual(result["full"], result["truncated"])
        self.assertEqual(result["error_bound"], 0.0)
        # This unit can also fail in the independent bound product if c*max
        # is evaluated before applying the small lag-weight sum.
        expected_bound = (2 / math.sqrt(math.pi)) * (2 / (math.sqrt(2)+1)) * 1e308
        result = full_and_truncated([2e158, 0.0], 1.5, 1e300, 1)
        self.assertTrue(math.isclose(result["error_bound"], expected_bound, rel_tol=2e-15))
        self.assertTrue(result["bound_holds"])

    def test_caputo_extreme_rescaling_and_unrepresentable_outputs(self):
        # Halving every input and quadrupling h preserves this half-order sum.
        original = full_and_truncated([1e308, -5e307, 1e307], 1.5, 1e-300, 2)
        scaled = full_and_truncated([1e308 / 2, -5e307 / 2, 1e307 / 2], 1.5, 4e-300, 2)
        for field in ("full", "truncated", "truncation_error", "error_bound", "relative_error"):
            self.assertTrue(math.isclose(original[field], scaled[field], rel_tol=2e-15), field)
        zero = full_and_truncated([0.0, 0.0], 1.5, 1e300, 1)
        self.assertEqual(zero["full"], 0.0)
        self.assertIsNone(zero["relative_error"])
        self.assertTrue(zero["bound_holds"])
        with self.assertRaisesRegex(ArithmeticError, "underflow to zero"):
            full_and_truncated([math.ulp(0.0), 0.0], 1.5, 1e-300, 1)
        with self.assertRaisesRegex(OverflowError, "overflow"):
            full_and_truncated([1e308], 1.5, 1e300, 1)

    def test_c2_dropped_impulse(self):
        res = full_and_truncated([1.0, 0.0, 0.0, 0.0, 0.0], nu=1.5, h=1.0, window=4)
        self.assertEqual(res["truncated"], 0.0)
        expected = (2.0 / math.sqrt(math.pi)) * (math.sqrt(5.0) - 2.0)
        self.assertAlmostEqual(res["full"], expected, places=12)
        self.assertAlmostEqual(res["relative_error"], 1.0, places=12)
        self.assertTrue(res["bound_holds"])

    def test_c3_rounding_collapse_and_exact_integer_outward_soundness(self):
        self.assertEqual(floor_scaled_weight_half(2499, 100), 1)
        self.assertEqual(floor_scaled_weight_half(2500, 100), 0)
        self.assertEqual(naive_floor_tail_sum_half(10000, 2500, 100), 0)
        self.assertEqual(outward_tail_upper_half(10000, 2500, 100), 5000)

        # Zero truncation must return exactly 0 even for non-square n.
        for n in (1, 2, 3, 5, 17):
            for scale in (1, 10, 100):
                self.assertEqual(outward_tail_upper_half(n, n, scale), 0)

        # Exact integer bracket check without floating-point slack when m < n.
        for scale in (1, 10, 100, 1024):
            s2 = scale * scale
            for n in (2, 3, 5, 17, 101):
                n_hi = math.isqrt(s2 * n - 1) + 1
                self.assertLess((n_hi - 1) ** 2, s2 * n)
                self.assertGreaterEqual(n_hi ** 2, s2 * n)
                for m in (1, n // 2, n - 1):
                    m_lo = math.isqrt(s2 * m)
                    self.assertLessEqual(m_lo ** 2, s2 * m)
                    self.assertGreater((m_lo + 1) ** 2, s2 * m)
                    bound = outward_tail_upper_half(n, m, scale)
                    self.assertEqual(bound, n_hi - m_lo)
                    exact = scale * (math.sqrt(n) - math.sqrt(m))
                    self.assertLess(bound - exact, 2.0)

    def test_fixed_point_bound_includes_prefactor_rounding(self):
        # Stress tests where prefactor rounding dominates weight rounding (n == M == 1).
        r1_ceil = fixed_point_check_half([10], h=1.0, window=1, scale_c=10, scale_w=1000, c_round="ceil")
        self.assertEqual((r1_ceil["c_hi"], r1_ceil["c_hat"], r1_ceil["tail_hi"], r1_ceil["window_weight_hi"]),
                         (12, 12, 0, 1000))
        self.assertEqual(r1_ceil["bound_scaled"], 10120)
        self.assertGreater(r1_ceil["actual_scaled_error"], 12 * (0 + 1 * 10))  # old bound 120 fails
        self.assertTrue(r1_ceil["sound"])

        r1_floor = fixed_point_check_half([10], h=1.0, window=1, scale_c=10, scale_w=1000, c_round="floor")
        self.assertEqual((r1_floor["c_hi"], r1_floor["c_hat"], r1_floor["bound_scaled"]), (12, 11, 10120))
        self.assertGreater(r1_floor["actual_scaled_error"], 120)
        self.assertTrue(r1_floor["sound"])

        for c_round in ("ceil", "floor"):
            r2 = fixed_point_check_half([1], h=0.01, window=1, scale_c=10, scale_w=100, c_round=c_round)
            self.assertEqual((r2["c_hi"], r2["window_weight_hi"], r2["bound_scaled"]), (2, 100, 102))
            self.assertGreater(r2["actual_scaled_error"], 2)
            self.assertTrue(r2["sound"])

        # Critical boundary where float64 prefactor(1.5, h) rounds down to 1.0 but true 2*sqrt(h/pi) > 1.
        h_crit = math.nextafter(math.pi / 4.0, math.inf)
        r_crit = fixed_point_check_half([1], h=h_crit, window=1, scale_c=1, scale_w=100, c_round="ceil")
        self.assertEqual(r_crit["c_hi"], 2)
        self.assertTrue(r_crit["sound"])

        # Huge scale_d cancels identically without OverflowError.
        r_big_sd = fixed_point_check_half([10], h=1.0, window=1, scale_c=10, scale_w=1000, scale_d=10 ** 305)
        self.assertEqual(r_big_sd["bound_scaled"], 10120)
        self.assertTrue(r_big_sd["sound"])

        # Multi-step truncated history with mixed signs and non-unit h.
        r3 = fixed_point_check_half([5, -3, 7, 2, -4, 6], h=0.5, window=3, scale_c=100, scale_w=100, scale_d=10)
        self.assertTrue(r3["sound"])

    def test_c4_cubic_quadrature_gap(self):
        res = cubic_quadrature_gap(n=4, h=1.0)
        expected_cont = 32.0 / (3.0 * math.sqrt(math.pi))
        expected_disc = 2.0 * (3.0 + math.sqrt(2.0) + math.sqrt(3.0)) / math.sqrt(math.pi)
        self.assertAlmostEqual(res["continuous_exact"], expected_cont, places=12)
        self.assertAlmostEqual(res["discrete_full_right_endpoint"], expected_disc, places=12)
        self.assertAlmostEqual(res["quadrature_gap"], expected_disc - expected_cont, places=12)

    def test_rattle_u64_bound_and_monotonicity(self):
        worst = one_step_error_bound_u64(U16_MAX, U16_MAX, U16_MAX, U16_MAX, U16_MAX, U16_MAX)
        self.assertEqual(worst, 2 * (U16_MAX ** 3) + U16_MAX ** 2)
        self.assertLess(worst, U64_MAX)
        self.assertLessEqual(
            outward_tail_upper_half(100, 30, 100),
            outward_tail_upper_half(100, 20, 100),
        )

    def test_invalid_inputs(self):
        for bad_nu in (1.0, 2.0, 0.5, 2.5, math.nan, math.inf, True):
            with self.assertRaises(ValueError):
                caputo_weight(0, bad_nu)
        for bad_h in (0.0, -1.0, math.inf, -math.inf, math.nan, True):
            with self.assertRaises(ValueError):
                prefactor(1.5, bad_h)
            with self.assertRaises(ValueError):
                cubic_quadrature_gap(4, bad_h)
        for bad_hist in ([], [math.inf, 0.0], [math.nan, 0.0], [True, False]):
            with self.assertRaises(ValueError):
                full_and_truncated(bad_hist, 1.5, 1.0, 1)
        with self.assertRaises(OverflowError):
            full_and_truncated([1e308, 1e308, 1e308], 1.5, 1.0, 1)
        with self.assertRaises(ValueError):
            full_and_truncated([1.0, 2.0], 1.5, 1.0, 3)
        with self.assertRaises(ValueError):
            full_and_truncated([1.0, 2.0], 1.5, 1.0, 0)
        with self.assertRaises(ValueError):
            floor_scaled_weight_half(-1, 10)
        with self.assertRaises(ValueError):
            floor_scaled_weight_half(0, 0)
        with self.assertRaises(ValueError):
            outward_tail_upper_half(5, 0, 10)
        with self.assertRaises(ValueError):
            outward_tail_upper_half(5, 6, 10)
        with self.assertRaises(ValueError):
            naive_floor_tail_sum_half(5, 0, 10)
        with self.assertRaises(ValueError):
            naive_floor_tail_sum_half(5, 6, 10)
        with self.assertRaises(ValueError):
            naive_floor_tail_sum_half(5, 2, 0)
        with self.assertRaises(ValueError):
            one_step_error_bound_u64(U16_MAX + 1, 0, 0, 1, 0, 0)
        with self.assertRaises(ValueError):
            one_step_error_bound_u64(1, 0, 0, 0, 0, 0)
        with self.assertRaises(ValueError):
            quadratic_exact_ratio_half(15, 4)
        for bad_fp in (
            ([], 1.0, 1, 10, 10, 1, "ceil"),
            ([1.5], 1.0, 1, 10, 10, 1, "ceil"),
            ([True], 1.0, 1, 10, 10, 1, "ceil"),
            ([1], 1.0, 1, 10, 10, 1, "nearest"),
            ([1], 1.0, 1, 10, 70000, 1, "ceil"),
            ([1], 1.0, 0, 10, 10, 1, "ceil"),
            ([1], 1.0, 2, 10, 10, 1, "ceil"),
        ):
            with self.assertRaises(ValueError):
                fixed_point_check_half(*bad_fp)

    def test_check_report(self):
        report = check()
        self.assertLess(report["rattle_u16_max_error_bound"], report["u64_max"])
        self.assertEqual(report["c3_rounding_tail_collapse"]["naive_floor_tail_sum"], 0)
        self.assertEqual(report["c3_rounding_tail_collapse"]["outward_telescoping_bound"], 5000)
        self.assertTrue(report["fixed_point_prefactor_rounding_check"]["sound"])


if __name__ == "__main__":
    unittest.main()
