import unittest

from audits.hd80606 import replay


class OrbitTest(unittest.TestCase):
    def test_upper_and_lower_bounds_agree(self):
        for n, expected in enumerate((0.571743159, 33.363388732, 192.587724492, 200.751723731), 4):
            _, radius, _ = replay.certificate(n)
            self.assertAlmostEqual(radius, expected, places=7)
        self.assertEqual(replay.certificate(7)[0], (1, 4, 5, 7))
        self.assertEqual(replay.period_check(), ([-40.04, 679.69, -177.88], 12.256))

    def test_solve_and_certificate_validation(self):
        sol = replay.solve(zip([2.0, 1.0], [1.0, 3.0]), (5.0, 10.0))
        self.assertAlmostEqual(sol[0], 1.0, places=12)
        self.assertAlmostEqual(sol[1], 3.0, places=12)
        for matrix, rhs in (([[float("nan")]], [1.0]), ([[float("inf")]], [1.0]),
                            ([[1.0]], [float("-inf")]), ([[True]], [1.0]), ([[1 + 2j]], [1.0]),
                            ([], []), ([[1.0, 0.0], [0.0, 1.0]], [5.0]),
                            ([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], [7.0, 8.0])):
            with self.assertRaises(ValueError):
                replay.solve(matrix, rhs)
        for matrix, rhs in (([[1.0, 2.0], [2.0, 4.0]], [3.0, 6.0]),
                            ([[1e-11, 0.0], [0.0, 1.0]], [1e305, 1.0])):
            with self.assertRaises(ArithmeticError):
                replay.solve(matrix, rhs)
        for bad_n in (3, 8, True, False, 4.0):
            with self.assertRaises(ValueError):
                replay.certificate(bad_n)
