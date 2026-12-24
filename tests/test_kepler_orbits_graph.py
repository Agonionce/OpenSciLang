"""Check kepler_orbits.json: assumption-revision closures and orbital mechanics numbers."""

from fractions import Fraction
from itertools import combinations
import math
from pathlib import Path
import unittest

from kernel.kepler.negative_control_kepler import (
    exact_kepler_within_tol,
    impl_kepler_within_tolerance,
)
from tools import knowledge_graph as kg


GRAPH = Path(__file__).resolve().parents[1] / "knowledge" / "graphs" / "kepler_orbits.json"

# JPL DE440 GM values (km^3/s^2) and IAU 2012 exact AU (km), matching
# contributions/kepler-model/scan-p190-and-barycentric-residuals.json.
GM_SUN = 132712440041.279419
AU_KM = 149597870.700
JYR_S = 365.25 * 86400.0
GM = {
    "Mercury": 22031.868551,
    "Venus": 324858.592000,
    "EMB": 398600.435507 + 4902.800118,
    "Mars": 42828.375816,
    "Jupiter": 126712764.100000,
    "Saturn": 37940584.841800,
    "Uranus": 5794556.400000,
    "Neptune": 6836527.100580,
}
JPL_T1 = {
    "Mercury": (Fraction("0.38709927"), Fraction("149472.67411175")),
    "Venus": (Fraction("0.72333566"), Fraction("58517.81538729")),
    "EMB": (Fraction("1.00000261"), Fraction("35999.37244981")),
    "Mars": (Fraction("1.52371034"), Fraction("19140.30268499")),
    "Jupiter": (Fraction("5.20288700"), Fraction("3034.74612775")),
    "Saturn": (Fraction("9.53667594"), Fraction("1222.49362201")),
    "Uranus": (Fraction("19.18916464"), Fraction("428.48202785")),
    "Neptune": (Fraction("30.06992276"), Fraction("218.45945325")),
}
JPL_T2A = {
    "Mercury": (Fraction("0.38709843"), Fraction("149472.67486623")),
    "Venus": (Fraction("0.72332102"), Fraction("58517.81560260")),
    "EMB": (Fraction("1.00000018"), Fraction("35999.37306329")),
    "Mars": (Fraction("1.52371243"), Fraction("19140.29934243")),
    "Jupiter": (Fraction("5.20248019"), Fraction("3034.90371757")),
    "Saturn": (Fraction("9.54149883"), Fraction("1222.11494724")),
    "Uranus": (Fraction("19.18797948"), Fraction("428.49512595")),
    "Neptune": (Fraction("30.06952752"), Fraction("218.46515314")),
}


def exact_ring_factor(ap, aq, n_pts=256):
    """Dimensionless radial force factor of a unit-mass circular ring of radius aq at radius ap."""
    dphi = 2.0 * math.pi / n_pts
    total = 0.0
    for k in range(n_pts):
        c = math.cos(k * dphi)
        r2 = ap * ap + aq * aq - 2.0 * ap * aq * c
        total += (ap - aq * c) / (r2 * math.sqrt(r2))
    return (ap * ap) * (total / n_pts)


class KeplerOrbitsGraphTests(unittest.TestCase):
    def lost(self, name):
        result = kg.revise_graph(kg.load_json_strict(GRAPH), [name])
        return set(result["invalidated"]) - {name}

    def test_dropped_premises(self):
        # Dropping negligible orbiting mass or same central body invalidates Kepler's
        # common-constant law and its dependents, while preserving Newton two-body,
        # the Gauss ring model, and the cited integer Rattle kernel.
        for premise in (
            "kepler.assumption.same_central_body",
            "kepler.assumption.negligible_orbiting_mass",
        ):
            self.assertEqual(
                self.lost(premise),
                {
                    "kepler.law.harmonic_ratio",
                    "kepler.model.box_rounding_verdict",
                    "kepler.discrepancy.principia_phenomenon_iv",
                },
            )

        # Dropping isolated two-body invalidates Newton two-body and the two-body
        # vs. ring discrepancy, while keeping Gauss secular rings and the integer kernel.
        self.assertEqual(
            self.lost("kepler.assumption.isolated_two_body"),
            {
                "kepler.law.newton_two_body",
                "kepler.law.harmonic_ratio",
                "kepler.model.box_rounding_verdict",
                "kepler.model.newton_mass_correction",
                "kepler.discrepancy.outer_planet_residuals",
                "kepler.discrepancy.principia_phenomenon_iv",
            },
        )

        # Dropping negligible input rounding invalidates only box-rounded verdicts;
        # the proved integer Rattle kernel stays reusable.
        self.assertEqual(
            self.lost("kepler.assumption.negligible_input_rounding"),
            {"kepler.model.box_rounding_verdict"},
        )

        # Dropping the Julian-year/AU adapter invalidates the SI-normalized models only.
        self.assertEqual(
            self.lost("kepler.adapter.julian_year_au_units"),
            {
                "kepler.model.newton_mass_correction",
                "kepler.model.gauss_secular_rings",
                "kepler.discrepancy.outer_planet_residuals",
            },
        )

    def test_bare_sun_k0_and_gauss_rings(self):
        k0 = (4.0 * math.pi ** 2 * AU_KM ** 3) / (GM_SUN * JYR_S ** 2)
        self.assertAlmostEqual(k0, 1.0000377735, delta=1e-9)
        self.assertAlmostEqual((k0 - 1.0) * 1e6, 37.77, delta=0.02)

        order = list(GM.keys())
        two_body = {}
        ring_pred = {}
        obs_t2a = {}
        for p in order:
            a2, l2 = JPL_T2A[p]
            obs_t2a[p] = (float((Fraction(36000) / l2) ** 2 / (a2 ** 3)) - 1.0) * 1e6
            two_body[p] = (k0 / (1.0 + GM[p] / GM_SUN) - 1.0) * 1e6
            mu_eff = 1.0 + GM[p] / GM_SUN
            ap = float(a2)
            for q in order:
                if q != p:
                    mu_eff += (GM[q] / GM_SUN) * exact_ring_factor(ap, float(JPL_T2A[q][0]))
            ring_pred[p] = (k0 / mu_eff - 1.0) * 1e6

        self.assertAlmostEqual(two_body["EMB"], 34.7, delta=0.1)
        self.assertAlmostEqual(two_body["Jupiter"], -916.1, delta=0.1)
        self.assertAlmostEqual(two_body["Saturn"], -248.0, delta=0.1)
        self.assertAlmostEqual(two_body["Uranus"], -5.9, delta=0.1)
        self.assertAlmostEqual(two_body["Neptune"], -13.7, delta=0.1)

        self.assertAlmostEqual(ring_pred["EMB"], 34.0, delta=0.1)
        self.assertAlmostEqual(ring_pred["Jupiter"], -887.3, delta=0.1)
        self.assertAlmostEqual(ring_pred["Saturn"], -1498.5, delta=0.1)
        self.assertAlmostEqual(ring_pred["Uranus"], -1364.4, delta=0.1)
        self.assertAlmostEqual(ring_pred["Neptune"], -1369.8, delta=0.1)

        # Neptune residual shrinks ~9.5x from two-body (-1226.9 ppm) to Gauss rings (+129.1 ppm)
        gap_2b = abs(obs_t2a["Neptune"] - two_body["Neptune"])
        gap_ring = abs(obs_t2a["Neptune"] - ring_pred["Neptune"])
        self.assertAlmostEqual(gap_2b / gap_ring, 9.5, delta=0.1)
        self.assertLess(abs(obs_t2a["EMB"] - ring_pred["EMB"]), 0.5)

    def test_cross_body_and_galilean_moons(self):
        a_moon_au = 384400.0 / AU_KM
        t_pred_days = (a_moon_au ** 1.5) * 365.25
        self.assertAlmostEqual(t_pred_days * 24.0, 1.142, delta=0.002)
        self.assertAlmostEqual(27.3217 / t_pred_days, 574.3, delta=0.1)

        moons = (
            (421.8e3, 1.769138),
            (671.1e3, 3.551181),
            (1070.4e3, 7.154553),
            (1882.7e3, 16.689017),
        )
        ks = [(t / 365.25) ** 2 / ((a / AU_KM) ** 3) for a, t in moons]
        self.assertAlmostEqual(min(ks), 1046.6, delta=0.1)
        self.assertAlmostEqual(max(ks), 1047.4, delta=0.1)
        self.assertLess((max(ks) - min(ks)) / min(ks), 0.0008)

    def test_box_rounding_and_principia_phenomenon_iv(self):
        # 9 of 28 JPL Table 1 pairs falsely rejected when outer orbit is scaled to (3300, 1900)
        orbits = {p: (Fraction(36000) / rate, a) for p, (a, rate) in JPL_T1.items()}
        rejected = 0
        for p, q in combinations(orbits, 2):
            (t1, a1), (t2, a2) = orbits[p], orbits[q]
            t = round(3300 * t1 / t2)
            a = round(1900 * a1 / a2)
            if not impl_kepler_within_tolerance(t, a, 3300, 1900):
                rejected += 1
        self.assertEqual(rejected, 9)

        # Exact Keplerian pair at axis ratio 3.7662 rounds to (452, 504) and is rejected
        r = 3.7662
        t_in, a_in = round(3300 / (r ** 1.5)), round(1900 / r)
        self.assertEqual((t_in, a_in), (452, 504))
        self.assertFalse(impl_kepler_within_tolerance(t_in, a_in, 3300, 1900))

        # Principia Book III Phaenomenon IV: 6 of 15 pairs pass 1/200 in each column
        days = {
            "Mercury": 879692, "Venus": 2246176, "Earth": 3652565,
            "Mars": 6869785, "Jupiter": 43325140, "Saturn": 107592750,
        }
        kepler_d = {
            "Mercury": 38806, "Venus": 72400, "Earth": 100000,
            "Mars": 152350, "Jupiter": 519650, "Saturn": 951000,
        }
        bullialdus_d = {
            "Mercury": 38585, "Venus": 72398, "Earth": 100000,
            "Mars": 152350, "Jupiter": 522520, "Saturn": 954198,
        }
        for table in (kepler_d, bullialdus_d):
            passed = sum(
                1 for p, q in combinations(days, 2)
                if exact_kepler_within_tol(days[p], table[p], days[q], table[q])
            )
            self.assertEqual(passed, 6)


if __name__ == "__main__":
    unittest.main()
