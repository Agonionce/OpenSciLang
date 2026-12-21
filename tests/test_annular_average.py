"""Exact area averages for piecewise-linear radial velocity profiles."""

import unittest
from fractions import Fraction

from tools.annular_average import annulus_numerator, bulk_velocity


def integral(left, right, start, end):
    """Integrate r * (slope * r + intercept) directly."""
    slope = Fraction(end - start, right - left)
    intercept = start - slope * left
    return (slope * (right**3 - left**3) / 3
            + intercept * (right**2 - left**2) / 2)


def mean(radii, speeds):
    return bulk_velocity(radii, speeds, wall_radius=radii[-1], phase_ids=[7] * len(radii))


class AnnularAverageTests(unittest.TestCase):
    def test_segment_and_profile_integrals(self):
        for radii, speeds in [
            ([0, 1, 4], [5, -3, 0]),
            ([0, 17, 18, 101, 503], [-17, 11, -31, 7, 0]),
            ([0, 1000000], [0, 0]),
        ]:
            total = Fraction()
            for segment in zip(radii, radii[1:], speeds, speeds[1:]):
                area = integral(*segment)
                self.assertEqual(annulus_numerator(*segment), 6 * area)
                total += area
            result = mean(radii, speeds)
            self.assertIsInstance(result, Fraction)
            self.assertEqual(result, 2 * total / radii[-1]**2)
        self.assertEqual(mean([0, 1, 4], [5, -3, 0]), Fraction(-55, 48))

    def test_local_motion_can_cancel(self):
        for s in (-23, 23):
            self.assertEqual(mean([0, 1000, 2000], [6*s, s, 0]), s)
            self.assertEqual(mean([0, 1000, 2000], [6*s, -s, 0]), 0)

    def test_insertion_preserves_mean_only_on_line(self):
        original = mean([0, 2, 11], [-3, 18, 0])
        for r in (3, 6, 10):
            for offset in (-1, 0, 1):
                speed = 2 * (11 - r) + offset
                updated = mean([0, 2, r, 11], [-3, 18, speed, 0])
                self.assertEqual(updated == original, offset == 0)
                self.assertEqual(updated > original, offset > 0)

    def test_tick_limits_and_absolute_sum(self):
        a = 10**6
        for u in (-a, a):
            inner = annulus_numerator(0, a - 1, u, u)
            outer = annulus_numerator(a - 1, a, u, 0)
            self.assertLessEqual(abs(inner) + abs(outer), 3 * 10**18)
            expected = integral(0, a - 1, u, u) + integral(a - 1, a, u, 0)
            self.assertEqual(mean([0, a - 1, a], [u, u, 0]), 2 * expected / a**2)

    def test_invalid_segments(self):
        for args in [
            (-1, 1, 0, 0), (1, 1, 0, 0), (2, 1, 0, 0),
            (0, 1000001, 0, 0), (0, 1, -1000001, 0), (0, 1, 0, 1000001),
            (False, 1, 0, 0), (0, 1.0, 0, 0), (0, 1, True, 0), (0, 1, 0, 0.0),
        ]:
            with self.subTest(args=args), self.assertRaises((ValueError, TypeError)):
                annulus_numerator(*args)

    def test_invalid_profiles(self):
        for r, u, phases in [
            ([], [], []), ([0], [0], [1]),
            ([1, 2], [1, 0], [1, 1]), ([0, 0], [1, 0], [1, 1]),
            ([0, 2, 1], [1, 1, 0], [1]*3), ([0, 1000001], [1, 0], [1, 1]),
            ([0, 1], [1], [1, 1]), ([0, 1], [1, 0], [1]),
            ([0, 1], [1, 1], [1, 1]), ([0, 1], [1000001, 0], [1, 1]),
            ([0, 1], [1, 0], [1, 2]), ([0, 1], [1, 0], [1, True]),
            ([0, 1, 4], [5, -3, 0], [7, 8, 7]),
            ([0, 1], [1, 0], [1.0, 1.0]), ([0, True], [1, 0], [1, 1]),
            ([0, 1], [1.0, 0], [1, 1]),
        ]:
            with self.subTest(r=r, u=u, phases=phases), self.assertRaises((TypeError, ValueError)):
                bulk_velocity(r, u, wall_radius=r[-1] if r else 1, phase_ids=phases)

    def test_interior_zero_is_not_the_wall(self):
        with self.assertRaises(ValueError):
            bulk_velocity([0, 1, 4], [5, -3, 0], wall_radius=3, phase_ids=[7, 7, 7])
        for radius in (4, 1.0, True):
            with self.subTest(radius=radius), self.assertRaises((TypeError, ValueError)):
                bulk_velocity([0, 1], [5, 0], wall_radius=radius, phase_ids=[2, 2])

    def test_signed_refinement_identity(self):
        # Each side is linear in speeds and has degree <= 2 in each radius.
        # A basis for speeds and a 3 × 3 × 3 grid determine both polynomials.
        for x in range(3):
            for y in range(3, 6):
                for z in range(6, 9):
                    for u, v, w in [(1, 0, 0), (0, 1, 0), (0, 0, 1)]:
                        delta = (annulus_numerator(x, y, u, v)
                                 + annulus_numerator(y, z, v, w)
                                 - annulus_numerator(x, z, u, w))
                        gap = (z - x) * v - (z - y) * u - (y - x) * w
                        self.assertEqual(delta, (x + y + z) * gap)
