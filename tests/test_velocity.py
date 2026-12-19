import unittest
from fractions import Fraction

from tools.velocity import check, example, reference


class VelocityReferenceTests(unittest.TestCase):
    def test_stationary_cases(self):
        origin = example(0, 0)
        self.assertTrue(origin["within_tolerance"])
        self.assertIsNone(origin["relative_error"])
        self.assertEqual(reference(0, 255), (Fraction(255, 256), Fraction(255, 256), True))
        self.assertEqual(example(255, 0)["relative_error"], "0")

    def test_half_c_twice(self):
        self.assertEqual(reference(128, 128), (1, Fraction(4, 5), False))
        self.assertEqual(example(128, 128)["relative_error"], "1/4")

    def test_boundary_and_symmetry(self):
        for p, q, passes in [(1, 65, True), (5, 13, True), (6, 11, False), (1, 66, False)]:
            self.assertEqual(reference(p, q), reference(q, p))
            self.assertIs(reference(p, q)[2], passes)

    def test_invalid_inputs(self):
        for invalid in (-1, 256, True, 1.0, "2"):
            for pair in ((0, invalid), (invalid, 0)):
                with self.subTest(pair=pair), self.assertRaises(ValueError):
                    reference(*pair)

    def test_exhaustive(self):
        result = check()
        self.assertEqual(result["ordered_pairs"], 65536)
        # 511 ordered pairs on the axes, then q <= floor(65/p) for p > 0.
        expected = 511 + sum(65 // p for p in range(1, 256))
        self.assertEqual(result["hits_including_origin"], expected)
        self.assertEqual(result["outside_tolerance"], 65536 - expected)
        self.assertEqual(result["false_positives"], 8)
        self.assertEqual(result["first_lexicographic_counterexample"], example(1, 66))


if __name__ == "__main__":
    unittest.main()
