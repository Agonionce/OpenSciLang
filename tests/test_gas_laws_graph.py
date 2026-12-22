"""Check gas_laws.json: what survives a dropped premise, and where PV = const fails by 1%."""

from pathlib import Path
import unittest

from tools import knowledge_graph as kg


GRAPH = Path(__file__).resolve().parents[1] / "knowledge" / "graphs" / "gas_laws.json"
RT_ATM = 0.08206 * 273.15  # L atm/mol at 0 C, OpenStax Chemistry 2e Sec. 9.2
N2, CO2_ATM = (1.39, 0.0391), (3.59, 0.0427)  # (a, b), OpenStax Table 9.3
AIR, CO2_1873, H2 = (0.0037, 0.0026), (0.0115, 0.003), (0.0, 0.00069)  # van der Waals 1873, pp. 67-69
BOYLE_RANGE_INCHES = (29 + 1 / 8, 117 + 9 / 16)  # Boyle 1662 p. 60, first and last D


def compressibility(p, a, b, rt):
    """pv/rt on the gas root of (p + a/v^2)(v - b) = rt, for p > 0 below any vapour pressure."""
    pressure = lambda v: rt / (v - b) - a / (v * v)
    lo = hi = 2 * rt / p
    while pressure(lo) < p:
        hi, lo = lo, b + 0.9 * (lo - b)
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if pressure(mid) > p else (lo, mid)
    return p * lo / rt


def z_1873(p, a, b):
    """Van der Waals's units: p in m Hg, v = 1 at 0 C under 1 m Hg, so RT = (1 + a)(1 - b)."""
    return compressibility(p, a, b, (1 + a) * (1 - b))


class GasLawsGraphTests(unittest.TestCase):
    def lost(self, name):
        result = kg.revise_graph(kg.load_json_strict(GRAPH), [name])
        return set(result["invalidated"]) - {name}

    def test_dropped_premises(self):
        self.assertEqual(self.lost("gas.assumption.dilute"), {"gas.law.ideal_gas", "gas.law.boyle"})
        for premise in ("gas.assumption.constant_temperature", "gas.assumption.fixed_amount"):
            self.assertEqual(self.lost(premise), {"gas.law.boyle", "gas.discrepancy.boyle_range"})
        self.assertEqual(self.lost("gas.adapter.absolute_pressure"), {
            "gas.check.boyle_table_1662", "gas.discrepancy.boyle_range",
        })
        self.assertEqual(self.lost("gas.assumption.constant_a_b"), {
            "gas.law.van_der_waals", "gas.approx.second_virial",
            "gas.example.one_percent_pressure", "gas.discrepancy.boyle_range",
        })

    def test_one_percent_pressure(self):
        for z, expected in (
            (compressibility(9.99, *N2, RT_ATM), 0.99),
            (compressibility(1.89, *CO2_ATM, RT_ATM), 0.99),
            (z_1873(9.64, *AIR), 0.99),
            (z_1873(1.19, *CO2_1873), 0.99),
            (z_1873(14.48, *H2), 1.01),
        ):
            self.assertAlmostEqual(z, expected, delta=2e-5)
        self.assertAlmostEqual(9.64 / 0.76, 12.7, delta=0.05)

    def test_boyle_range(self):
        p1, p2 = (x * 0.0254 for x in BOYLE_RANGE_INCHES)  # m Hg
        for z, change in (
            (lambda p: z_1873(p, *AIR), -0.0024),
            (lambda p: compressibility(p / 0.76, *N2, RT_ATM), -0.0030),
            (lambda p: z_1873(p, *CO2_1873), -0.0194),
            (lambda p: compressibility(p / 0.76, *CO2_ATM, RT_ATM), -0.0159),
        ):
            self.assertAlmostEqual(z(p2) / z(p1) - 1, change, delta=5e-5)


if __name__ == "__main__":
    unittest.main()
