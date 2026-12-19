import unittest
from fractions import Fraction

from tools.x024 import check, corrected, evaluate, example, halved


class MappingTests(unittest.TestCase):
    def test_interior_counterexample(self):
        s, q = Fraction(1, 2), Fraction(1, 4)
        self.assertEqual(corrected(s, q), (Fraction(1, 8), Fraction(3, 8)))
        self.assertEqual(halved(s, q), (q, q))
        case = example(s, q)
        self.assertTrue(case["corrected"]["contract"])
        self.assertTrue(case["halved"]["conserved"])
        self.assertFalse(case["halved"]["contract"])

    def test_endpoints_and_coincidences(self):
        self.assertEqual(corrected(1, 0), (0, 1))
        self.assertEqual(corrected(1, 1), (1, 0))
        for q in (0, 1):
            self.assertFalse(example(1, q)["halved"]["contract"])
        for s, q in ((0, 0), (0, 1), (0, Fraction(2, 3)), (1, Fraction(1, 2))):
            self.assertEqual(corrected(s, q), halved(s, q))
            self.assertTrue(example(s, q)["halved"]["contract"])

    def test_ratio_alone_cannot_replace_conservation(self):
        result = evaluate(1, Fraction(1, 2), (0, 0))
        self.assertFalse(result["contract"])
        self.assertFalse(evaluate(1, 0, (-1, 2))["conserved"])

    def test_invalid_inputs(self):
        for invalid in (False, 0.5, "1", Fraction(-1, 4), Fraction(5, 4)):
            for function in (corrected, halved):
                for args in ((invalid, 0), (1, invalid)):
                    with self.subTest(args=args, fn=function), self.assertRaises(ValueError):
                        function(*args)
        with self.assertRaises(ValueError):
            evaluate(1, Fraction(1, 2), (0.5, 0.5))

    def test_finite_grid(self):
        result = check()
        self.assertEqual(result["ordered_pairs"], 289)
        self.assertEqual(result["halved_rejected_by_conservation"], 0)
        self.assertEqual(result["halved_rejected_by_contract"], 256)
        self.assertEqual(result["coincidences"], 17 + 16)


if __name__ == "__main__":
    unittest.main()
