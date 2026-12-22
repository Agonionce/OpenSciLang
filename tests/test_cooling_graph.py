"""Check cooling_laws.json: which inference survives a dropped premise, and by how much the others fail."""

import math
from pathlib import Path
import unittest

from tools import knowledge_graph as kg


GRAPH = Path(__file__).resolve().parents[1] / "knowledge" / "graphs" / "cooling_laws.json"
AMBIENT = "cooling.inference.ambient_three_readings"
COEFFICIENT = "cooling.inference.coefficient_from_rate"

# Dulong & Petit (1817) p. 253, enclosure at 0 C: excess, observed and calculated speed (degrees per minute).
DULONG_PETIT = [
    (240, 10.69, 10.68), (220, 8.81, 8.89), (200, 7.40, 7.34), (180, 6.10, 6.03), (160, 4.89, 4.87),
    (140, 3.88, 3.89), (120, 3.02, 3.05), (100, 2.30, 2.33), (80, 1.74, 1.72),
]
# Stefan (1879) p. 392, fourth-power values for the same nine rows.
STEFAN = [10.62, 8.92, 7.42, 6.09, 4.93, 3.92, 3.05, 2.30, 1.66]
M, LOG_A = 2.037, math.log(1.165) / 20


def infer(t0, t1, t2, step):
    """Ambient temperature and decay rate of the exponential through three equally spaced readings."""
    return (t0 * t2 - t1 * t1) / (t0 + t2 - 2 * t1), math.log((t0 - t1) / (t1 - t2)) / step


def vacuum_excess(start, minutes):
    """Exact solution of dt/dx = -M (a^t - 1), Dulong & Petit's vacuum law at 0 C."""
    return -math.log(1 - (1 - math.exp(-LOG_A * start)) * math.exp(-M * LOG_A * minutes)) / LOG_A


def slab_modes(biot, count=40):
    """Roots of x tan(x) = Bi, one in each interval (n pi, n pi + pi/2)."""
    roots = []
    for n in range(count):
        low, high = n * math.pi, (n + 0.5) * math.pi
        for _ in range(60):
            mid = (low + high) / 2
            low, high = (mid, high) if mid * math.tan(mid) < biot else (low, mid)
        roots.append(low)
    return roots


def slab_centre(biot, fourier, terms=40):
    """Mid-plane temperature of a slab cooled from 100 C in a 20 C fluid."""
    return 20 + 80 * sum(2 * math.sin(x) / (x + math.sin(x) * math.cos(x)) * math.exp(-x * x * fourier)
                         for x in slab_modes(biot, terms))


class CoolingGraphTests(unittest.TestCase):
    def lost(self, name):
        dropped = f"cooling.assumption.{name}"
        result = kg.revise_graph(kg.load_json_strict(GRAPH), [dropped])
        return set(result["invalidated"]) - {dropped}

    def test_dropped_premises_separate_the_two_inferences(self):
        lumped, exponential = "cooling.model.lumped_newton", "cooling.model.exponential_approach"
        slab, linear = "cooling.example.slab_biot_two", "cooling.approx.linear_radiation"
        self.assertEqual(self.lost("uniform_interior"), {lumped, COEFFICIENT})
        self.assertEqual(self.lost("single_mode"), {exponential, AMBIENT, COEFFICIENT, slab})
        self.assertEqual(self.lost("fixed_ambient"), {exponential, AMBIENT, COEFFICIENT, slab, linear})
        for name in ("constant_coefficient", "constant_properties"):
            self.assertEqual(self.lost(name), {lumped, exponential, AMBIENT, COEFFICIENT, slab})
        self.assertEqual(self.lost("small_excess"), {linear})

    def test_both_printed_radiation_columns(self):
        for (t, observed, printed), fourth in zip(DULONG_PETIT, STEFAN):
            self.assertLess(abs(observed - printed), 0.0801)
            self.assertLess(abs(observed - fourth), 0.1101)
            self.assertAlmostEqual(M * math.expm1(LOG_A * t), printed, delta=0.016)
            self.assertAlmostEqual(((273 + t) ** 4 - 273 ** 4) / 6e9, fourth, delta=0.0051)

    def test_varying_coefficient_breaks_both_inferences(self):
        # Three readings ten minutes apart. The enclosure is at 0 C.
        for start, ambient, rate_ratio in ((240, 73.5, 3.76), (20, 1.05, 1.14)):
            found, rate = infer(*(vacuum_excess(start, x) for x in (0, 10, 20)), 10)
            self.assertAlmostEqual(found, ambient, delta=0.05)
            self.assertAlmostEqual(rate / (M * LOG_A), rate_ratio, delta=0.005)
        for excess, ratio in ((20, 1.115), (240, 3.261)):
            exact = (273 + excess) ** 4 - 273 ** 4
            self.assertAlmostEqual(exact / (4 * 273 ** 3 * excess), ratio, delta=0.0005)

    def test_nonuniform_interior_breaks_only_the_coefficient(self):
        # The rate is in units of alpha/L^2, so the lumped reading of it is Bi itself.
        for biot, expected, ratio in ((2.0, 20.00, 0.580), (0.1, 19.97, 0.967)):
            ambient, rate = infer(*(slab_centre(biot, f) for f in (1, 1.5, 2)), 0.5)
            self.assertAlmostEqual(ambient, expected, delta=0.005)
            self.assertAlmostEqual(rate / biot, ratio, delta=0.001)
        early, _ = infer(*(slab_centre(2.0, f) for f in (0.1, 0.35, 0.6)), 0.25)
        self.assertAlmostEqual(early, -262.1, delta=0.1)
        # Each reading here is within 0.02% of the one-term solution, yet the inferred ambient is useless.
        for f in (0.5, 0.55, 0.6):
            self.assertAlmostEqual(slab_centre(0.1, f, 1) / slab_centre(0.1, f), 1, delta=0.0002)
        close, _ = infer(*(slab_centre(0.1, f) for f in (0.5, 0.55, 0.6)), 0.05)
        self.assertAlmostEqual(close, -580.1, delta=0.1)


if __name__ == "__main__":
    unittest.main()
