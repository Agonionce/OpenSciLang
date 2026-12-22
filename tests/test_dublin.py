"""Independent exact calculations for the Dublin exercise."""
from fractions import Fraction
from unittest import TestCase

from audits.dublin import check


class DublinTests(TestCase):
    def test_real_thresholds_and_short_window_controls(self):
        for s in map(Fraction, ["0", "199", "199.001", "238", "244.749", "244.75", "476"]):
            series = check.audit(s)
            delta, slope = series["shifted"]
            self.assertEqual(delta, 199 - s)
            self.assertEqual(slope, (979 - 4*s)/10)
            self.assertEqual(delta < 0 < slope, 199 < s < Fraction(979, 4))
            self.assertEqual(series["mtl_lat"], series["mtl_odm"])
            self.assertEqual(series["mtl_lat"][0], series["rlr"][0])
            self.assertNotEqual(series["mtl_lat"][1], series["rlr"][1])
            self.assertEqual(series["msl_odm"][0], Fraction("-43.009899"))
            self.assertEqual(series["msl_odm"][1], Fraction("-3.7987497"))
