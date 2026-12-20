import unittest

from audits.hd80606 import replay


class OrbitTest(unittest.TestCase):
    def test_upper_and_lower_bounds_agree(self):
        for n, expected in enumerate((0.571743159, 33.363388732, 192.587724492, 200.751723731), 4):
            _, radius, _ = replay.certificate(n)
            self.assertAlmostEqual(radius, expected, places=7)
        self.assertEqual(replay.certificate(7)[0], (1, 4, 5, 7))
        self.assertEqual(replay.period_check(), ([-40.04, 679.69, -177.88], 12.256))
