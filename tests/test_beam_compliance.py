"""Independent unit-load checks for simply supported beam compliances."""
from fractions import Fraction as F
import unittest

from tools.beam_compliance import coefficients


FIELDS = ("three", "four", "distributed", "edge")


def integrate(span, width, field):
    """Integrate bending moment times virtual moment for unit total force."""
    half = span / 2
    a = (span - width) / 2
    probe = a if field == "edge" else half

    def product(x):
        moment = x / 2  # left support reaction
        if x > a:
            if field in ("four", "edge"):
                moment -= (x - a) / 2
            elif field == "distributed":
                moment -= (x - a) ** 2 / (2 * width)
        # Symmetry folds the unit probe's left and right moments together.
        return moment * min(x, probe)

    # Each piece is at most cubic. Skip the collapsed contact at width zero.
    return sum(
        (hi - lo) * (product(lo) + 4 * product((lo + hi) / 2) + product(hi)) / 6
        for lo, hi in ((F(0), a), (a, half)) if lo < hi
    )


class BeamComplianceTests(unittest.TestCase):
    def test_piecewise_unit_load(self):
        for span in (F(1), F(44, 5), F(13, 7)):
            for ratio in (F(0), F(1, 1000), F(17, 44), F(1, 2), F(999, 1000)):
                width = span * ratio
                result = coefficients(span, width)
                for field in FIELDS:
                    with self.subTest(span=span, width=width, field=field):
                        actual = getattr(result, field)
                        self.assertIsInstance(actual, F)
                        self.assertEqual(actual, integrate(span, width, field))

    def test_published_geometry(self):
        c = coefficients("8.8", "3.4")
        self.assertEqual(c.three / c.four, F(170368, 137133))
        self.assertEqual(c.distributed / c.four, F(635521, 548532))
        self.assertEqual(c.edge / c.four, F(1404, 1693))

    def test_common_displacement_error_survives_ratio_checks(self):
        c = coefficients(4, 2)
        # Synthetic four-point measurement with F/(EI) = 1.
        center, edge = F(352, 384), F(256, 384)
        self.assertEqual((c.four, c.edge), (center, edge))
        models = (c.three, c.four, c.distributed)
        correct = [k / center for k in models]
        mistaken = [k / edge for k in models]
        for good, bad in zip(correct, mistaken):
            self.assertEqual(bad / good, F(11, 8))
            self.assertEqual(bad / mistaken[1], good / correct[1])

    def test_cubic_scaling(self):
        scale = F(7, 13)
        base = coefficients(9, 4)
        scaled = coefficients(9 * scale, 4 * scale)
        for field in FIELDS:
            self.assertEqual(getattr(scaled, field), scale ** 3 * getattr(base, field))

    def test_point_load_limit(self):
        result = coefficients(3, 0)
        for field in FIELDS:
            self.assertEqual(getattr(result, field), F(27, 48))

    def test_invalid_geometry(self):
        for span, width in ((0, 0), (-1, 0), (4, -1), (4, 4), (4, 5)):
            with self.subTest(span=span, width=width), self.assertRaises(ValueError):
                coefficients(span, width)

    def test_rational_text_width(self):
        self.assertEqual(coefficients("6", "1/2"), coefficients(6, F(1, 2)))

    def test_reject_inexact_or_malformed_inputs(self):
        for args in ((True, 0), (4, False), (4.0, 1), (4, 1.0)):
            with self.subTest(args=args), self.assertRaises(TypeError):
                coefficients(*args)
        for args in (("", 0), (4, "NaN"), (4, "1e0"), ("1_0", 1), (4, "1/0"), (4, "1/2/3")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                coefficients(*args)
