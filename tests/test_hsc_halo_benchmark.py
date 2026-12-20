"""Unit tests for the Unified HSC Halo 17-Model Benchmark (arXiv:2601.05203v1)."""
from __future__ import annotations

import contextlib
from dataclasses import replace
from decimal import Decimal, localcontext
from fractions import Fraction
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import hsc_halo_benchmark as hb  # noqa: E402

# Independent numerical reference tables below were generated independently of
# tools/hsc_halo_benchmark.py by evaluating the literal printed Tables 1-3 formulas
# in 60-to-80-digit Python Decimal and integrating 4*pi*r^2*rho(r) with composite
# Gauss-Legendre / Simpson quadrature across fine subintervals (matching to < 1e-10).

# key -> (rho(0.5), rho(1.7), M(3), M(30), M(30)/M(3), rmse_ln, unrefit_mpc, unrefit_kpc)
INDEPENDENT_REF: dict[str, tuple[float, float, float, float, float, float, float, float]] = {
    "rank-1": (1.3465882858e+01, 1.0846505787e+01, 522.501674442, 523.972382200, 1.002814743, 1.345322, 0.869110, 0.0),
    "rank-2": (1.2298043022e+01, 3.8848358966e+01, 1348.719991729, 1348.766078599, 1.000034171, 2.204232, 2.394263, 0.0),
    "rank-3": (3.6158136518e+00, 1.1681659632e+01, 495.455569521, 496.895252495, 1.002905776, 1.975523, 1.364245, 0.0),
    "rank-4": (1.4837572585e+01, 1.4900589481e+01, 672.941003076, 673.252568267, 1.000462990, 1.682669, 0.889743, 0.0),
    "rank-5": (2.2682680029e+01, 4.5927891032e+00, 318.377618520, 322.168388832, 1.011906523, 0.913411, 0.497787, 0.0),
    "rank-6": (2.4952742510e+01, 3.9591748146e+00, 302.710211238, 308.325060786, 1.018548596, 0.880434, 0.441200, 0.0),
    "rank-7": (2.6025233974e+01, 3.2369566995e+00, 260.129844648, 269.637042928, 1.036547895, 0.655778, 0.438310, 0.0),
    "rank-8": (2.8220297661e+00, 1.3578407618e+01, 557.698855105, 559.136448746, 1.002577724, 2.283872, 1.347056, 0.0),
    "rank-9": (3.8593744197e+00, 1.0679115221e+01, 461.825010996, 463.612752878, 1.003871037, 1.926667, 1.246600, 0.0),
    "rank-10": (2.6025233974e+01, 3.2369566995e+00, 260.129844648, 269.637042928, 1.036547895, 0.655778, 0.438310, 0.0),
    "rank-38": (2.9818040343e+01, 1.8467388036e+00, 241.376847419, 113237.870627027, 469.133107992, 0.400140, 0.467207, 1.893234e-01),
    "rank-49": (2.8400389536e+01, 1.8838994650e+00, 254.904217479, 113257.075103767, 444.312284135, 0.421771, 0.487366, 1.964454e-01),
    "rank-50": (3.1374534751e+01, 1.7964776029e+00, 234.063588078, 113226.919650462, 483.744270437, 0.385494, 0.448614, 1.848268e-01),
    "rank-53": (3.1375113178e+01, 1.7964967467e+00, 234.066109044, 113226.922534106, 483.739072678, 0.385494, 0.448612, 1.848235e-01),
    "rank-21": (3.4434357998e+01, 1.2378754433e+00, 180.358424632, 5778.824677947, 32.040780406, 0.307902, 0.282927, 8.104263e-05),
    "rank-22": (6.0400698232e+01, 2.0472701429e+00, 244.629140605, 10685.837168965, 43.681783546, 0.844913, 0.430977, 1.852797e-04),
    "rank-32": (2.6744755920e+01, 2.0985291177e+00, 219.647197988, -327751.393447592, -1492.171976016, 0.123439, 0.471466, -2.821034e+01),
    "nfw-1": (3.0290858726e+01, 1.7394139917e+00, 200.505997088, 554.698181273, 2.766491723, 0.000000, 0.417041, 7.207034e-10),
    "einasto": (2.9932179935e+01, 1.7635364791e+00, 202.932806733, 426.414943664, 2.101261745, 0.010653, 0.421824, 5.634894e-16),
}

# key -> (M(0.01), grid_peak_r, rho(10.0), rho(0.01), rho(3.0), inner_class)
INDEPENDENT_EXTRAS: dict[str, tuple[float, float, float, float, float, str]] = {
    "rank-1": (4.120098351e-05, 1.079567115, 3.250824406e-75, 9.8379263371e+00, 8.0412961412e-02, "core"),
    "rank-2": (2.833922567e-05, 1.470832726, 0.0, 6.7954634991e+00, 6.7210393898e-03, "core"),
    "rank-3": (4.258892131e-06, 1.433410169, 8.297056866e-87, 1.0224433319e+00, 8.7078723285e-02, "unit_core"),
    "rank-4": (2.590253123e-05, 1.136672238, 9.526744874e-94, 6.2068993828e+00, 2.2393895028e-02, "core"),
    "rank-5": (3.531812248e-05, 0.538324273, 1.411217287e-16, 8.6105553772e+00, 1.0148269188e-01, "core"),
    "rank-6": (1.453849955e-07, 0.566799644, 1.797267420e-11, 5.7502595532e-02, 1.1837825952e-01, "hole"),
    "rank-7": (6.348058985e-06, 0.365722699, 2.199172702e-09, 2.0095189768e+00, 1.5861508844e-01, "hole"),
    "rank-8": (3.253670238e-08, 1.361397269, 1.130723244e-61, 1.0447257531e-02, 8.1175077620e-02, "hole"),
    "rank-9": (4.175522841e-06, 1.361397269, 4.983355180e-63, 9.9822911023e-01, 9.5880492571e-02, "unit_core"),
    "rank-10": (6.348058985e-06, 0.365722699, 2.199172702e-09, 2.0095189768e+00, 1.5861508844e-01, "hole"),
    "rank-38": (3.963435843e-03, 0.001000000, 1.000004446e+00, 9.2321815612e+02, 1.1008728843e+00, "core"),
    "rank-49": (1.289410394e-01, 0.001000000, 1.000018961e+00, 1.9768040766e+04, 1.1246785411e+00, "cusp_1_r"),
    "rank-50": (1.286025308e-04, 0.103443823, 1.000001200e+00, 4.0347214780e+01, 1.0809742075e+00, "hole"),
    "rank-53": (1.286025694e-04, 0.103443823, 1.000001200e+00, 4.0347230742e+01, 1.0809769093e+00, "hole"),
    "rank-21": (6.450455463e-04, 0.001000000, 1.000000000e-01, 1.0527887781e+02, 3.3773600411e-01, "cusp_1_r"),
    "rank-22": (2.144897688e-07, 0.511279472, 1.940541684e-01, 6.8798910005e-02, 8.3883163001e-01, "hole"),
    "rank-32": (8.422500287e-01, 0.001000000, -1.230886961e+00, 6.7024127388e+04, 3.5533921397e-01, "cusp_1_r2"),
    "nfw-1": (4.118555187e-02, 0.001000000, 1.251688377e-02, 6.4597117202e+03, 3.8279773157e-01, "cusp_1_r"),
    "einasto": (6.089930741e-02, 0.001000000, 8.120290778e-03, 9.9692915187e+03, 3.7740868172e-01, "core"),
}

# Exact printed Tables 1-3 metadata & flags from arXiv:2601.05203v1 (pp. 10-11)
EXPECTED_PRINTED_METADATA: dict[str, tuple[str, str, int, str, int, tuple[float, ...], str, tuple[bool, bool, bool, bool, str]]] = {
    "rank-1": ("hsc-halo-rank-1", "Table 1", 1, "1/(t0*(r*|t1|)^(r^2))", 10, (601.4, 223.5, 16.1, 16.8, 841.0, 841.6), "none", (False, True, True, True, "finite")),
    "rank-2": ("hsc-halo-rank-2", "Table 1", 2, "1/(t0*(-r+|t1|^(r^r)))", 10, (620.0, 204.8, 17.9, 25.1, 842.6, 849.8), "conditional_1_or_2_poles", (False, True, True, True, "finite")),
    "rank-3": ("hsc-halo-rank-3", "Table 1", 3, "(|t0*r|^r*|t1|)^(-r)", 10, (601.3, 229.1, 16.1, 17.3, 846.5, 847.7), "none", (False, False, True, True, "finite")),
    "rank-4": ("hsc-halo-rank-4", "Table 1", 4, "1/(t0*(r^r*|t1|)^r)", 10, (622.3, 212.3, 16.1, 25.7, 850.7, 860.4), "none", (False, True, True, True, "finite")),
    "rank-5": ("hsc-halo-rank-5", "Table 1", 5, "(1/(r^2*|t0|))^r/t1", 10, (615.7, 219.1, 16.1, 11.0, 850.8, 845.7), "none", (False, True, True, True, "finite")),
    "rank-6": ("hsc-halo-rank-6", "Table 1/3", 6, "r^2/(t0*|t1|^r)", 9, (616.47, 222.08, 12.48, 15.47, 851.03, 854.02), "none", (True, True, True, True, "finite")),
    "rank-7": ("hsc-halo-rank-7", "Table 1", 7, "(r^(1/r)*|1/t0|)^r/t1", 10, (623.3, 212.7, 16.1, 16.9, 851.6, 852.4), "none", (True, True, True, True, "finite")),
    "rank-8": ("hsc-halo-rank-8", "Table 1", 8, "r/(|t0|^r*|t1|)^r", 9, (622.2, 216.3, 14.5, 17.4, 853.0, 855.9), "none", (False, False, True, True, "finite")),
    "rank-9": ("hsc-halo-rank-9", "Table 1", 9, "(|t0|^r*|t1|/r)^(-r)", 10, (605.2, 231.9, 16.1, 12.2, 853.2, 849.2), "none", (False, False, True, True, "finite")),
    "rank-10": ("hsc-halo-rank-10", "Table 1/3", 10, "r/(t0*|t1|^r)", 7, (623.76, 219.76, 9.70, 14.14, 853.22, 857.66), "none", (True, True, True, True, "finite")),
    "rank-38": ("hsc-halo-rank-38", "Table 2", 38, "|t0|^(-|t1|^r)", 6, (753.98, 105.06, 14.48, 5.68, 873.53, 879.21), "none", (True, False, False, False, "div_r3")),
    "rank-49": ("hsc-halo-rank-49", "Table 2", 49, "(r*|t0|)^(-1/|t1|^r)", 9, (753.32, 106.05, 20.92, 19.02, 880.30, 899.32), "none", (True, False, False, False, "div_r3")),
    "rank-50": ("hsc-halo-rank-50", "Table 2", 50, "(r*|1/t0|)^(|t1|^(-r))", 8, (756.02, 104.80, 19.71, 19.67, 880.53, 900.20), "none", (True, False, False, True, "div_r3")),
    "rank-53": ("hsc-halo-rank-53", "Table 2", 53, "(r*|1/t0|)^(|t1|^r)", 7, (759.10, 109.16, 14.48, 11.67, 882.75, 894.42), "none", (True, False, False, True, "div_r3")),
    "rank-21": ("hsc-halo-rank-21", "Table 3", 21, "1/r+r/(t0*|t1|^r)", 10, (623.64, 217.88, 17.92, 19.60, 859.44, 861.12), "conditional_sign_flip", (False, False, False, True, "div_r2")),
    "rank-22": ("hsc-halo-rank-22", "Table 3", 22, "1/(t0*(r+(t1-r)/r))", 10, (399.38, 442.62, 17.92, 15.54, 859.92, 857.54), "conditional_1_or_2_poles", (False, True, True, True, "div_r2")),
    "rank-32": ("hsc-halo-rank-32", "Table 3", 32, "(r^(-2)+r/t0)/t1", 10, (641.83, 214.02, 16.09, 10.33, 871.94, 866.18), "outer_sign_flip", (True, True, False, False, "div_r4_or_neg")),
    "nfw-1": ("baseline-nfw-1", "Tbl 1 ref", 221, "t0/(r*(|t1|+r)^2)", 9, (685.3, 206.8, 24.0, 12.6, 904.7, 916.2), "none", (True, True, False, False, "div_log")),
    "einasto": ("baseline-einasto", "Tbl 1 ref", 3251, "t0*exp(t1*r^t2)", 8, (953.2, 355.1, 12.9, 11.6, 1321.2, 1319.9), "none", (True, True, False, False, "finite")),
}


def _literal_oracle(key: str, r: float, p: tuple[float, ...]) -> float:
    """Direct literal translation of Tables 1-3 formulas (independent of log-space eval_density)."""
    if key == "einasto":
        return p[0] * math.exp(p[1] * (r ** p[2]))
    t0, t1 = p
    return {
        "rank-1": lambda: 1.0 / (t0 * ((r * abs(t1)) ** (r ** 2))),
        "rank-2": lambda: 1.0 / (t0 * (-r + (abs(t1) ** (r ** r)))),
        "rank-3": lambda: ((abs(t0 * r) ** r) * abs(t1)) ** (-r),
        "rank-4": lambda: 1.0 / (t0 * (((r ** r) * abs(t1)) ** r)),
        "rank-5": lambda: ((1.0 / ((r ** 2) * abs(t0))) ** r) / t1,
        "rank-6": lambda: (r ** 2) / (t0 * (abs(t1) ** r)),
        "rank-7": lambda: (((r ** (1.0 / r)) * abs(1.0 / t0)) ** r) / t1,
        "rank-8": lambda: r / (((abs(t0) ** r) * abs(t1)) ** r),
        "rank-9": lambda: (((abs(t0) ** r) * abs(t1)) / r) ** (-r),
        "rank-10": lambda: r / (t0 * (abs(t1) ** r)),
        "rank-38": lambda: abs(t0) ** (-(abs(t1) ** r)),
        "rank-49": lambda: (r * abs(t0)) ** (-1.0 / (abs(t1) ** r)),
        "rank-50": lambda: (r * abs(1.0 / t0)) ** (abs(t1) ** (-r)),
        "rank-53": lambda: (r * abs(1.0 / t0)) ** (abs(t1) ** r),
        "rank-21": lambda: (1.0 / r) + r / (t0 * (abs(t1) ** r)),
        "rank-22": lambda: 1.0 / (t0 * (r + (t1 - r) / r)),
        "rank-32": lambda: ((r ** (-2)) + r / t0) / t1,
        "nfw-1": lambda: t0 / (r * ((abs(t1) + r) ** 2)),
    }[key]()


class HscHaloBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = hb.build_benchmark()
        cls.by_key = {m["key"]: m for m in cls.report["models"]}

    def test_collection_coverage_and_printed_metadata(self) -> None:
        data = json.loads((ROOT / "conjectures.json").read_text(encoding="utf-8"))
        hsc = next(c for c in data["collections"] if c["id"] == "hsc-halo")
        expected_keys = [e["key"] for e in hsc["entries"]]
        self.assertEqual(len(expected_keys), 17)
        self.assertEqual([m.key for m in hb.MODELS if m.key.startswith("rank-")], expected_keys)
        self.assertEqual(len(hb.MODELS), 19)
        self.assertEqual(set(INDEPENDENT_REF), {m.key for m in hb.MODELS})
        self.assertEqual(set(INDEPENDENT_EXTRAS), {m.key for m in hb.MODELS})
        for spec in hb.MODELS:
            task_id, table, rank, formula, complexity, dl_parts, pole_risk, _ = EXPECTED_PRINTED_METADATA[spec.key]
            self.assertEqual((spec.task_id, spec.table, spec.rank, spec.formula, spec.complexity, spec.dl_parts, spec.pole_risk), (task_id, table, rank, formula, complexity, dl_parts, pole_risk))
            self.assertEqual(spec.inner_class, INDEPENDENT_EXTRAS[spec.key][5])
            self.assertEqual(self.by_key[spec.key]["ref_params"], list(spec.ref_params))

    def test_literal_oracles_frozen_masses_and_unit_substitutions(self) -> None:
        for spec in hb.MODELS:
            ref_05, ref_17, ref_m3, ref_m30, ref_mr, ref_rmse, ref_mpc, ref_kpc = INDEPENDENT_REF[spec.key]
            ref_m001, ref_peak, ref_r10, ref_001, ref_30, ref_inner = INDEPENDENT_EXTRAS[spec.key]
            row = self.by_key[spec.key]
            for r_val, ref_val in ((0.5, ref_05), (1.7, ref_17)):
                got, lit = hb.eval_density(spec.key, r_val), _literal_oracle(spec.key, r_val, spec.ref_params)
                self.assertAlmostEqual(got, lit, delta=abs(lit) * 1e-12)
                self.assertAlmostEqual(got, ref_val, delta=abs(ref_val) * 1e-6)
            self.assertAlmostEqual(row["rho_0p3"], _literal_oracle(spec.key, 0.3, spec.ref_params), delta=abs(row["rho_0p3"]) * 1e-12)
            self.assertAlmostEqual(row["rho_0p01"], ref_001, delta=abs(ref_001) * 1e-6)
            self.assertAlmostEqual(row["rho_3p0"], ref_30, delta=abs(ref_30) * 1e-6)
            self.assertEqual(row["inner_class"], ref_inner)
            self.assertAlmostEqual(row["grid_peak_r"], ref_peak, delta=abs(ref_peak) * 1e-6)
            self.assertAlmostEqual(row["mass_0p01"], ref_m001, delta=abs(ref_m001) * 1e-7)
            self.assertAlmostEqual(row["mass_3p0"], ref_m3, delta=abs(ref_m3) * 1e-7)
            self.assertAlmostEqual(row["mass_30p0"], ref_m30, delta=abs(ref_m30) * 1e-7)
            self.assertAlmostEqual(row["mass_ratio_30_to_3"], ref_mr, delta=abs(ref_mr) * 1e-7)
            self.assertAlmostEqual(row["rmse_ln_vs_nfw"], ref_rmse, delta=2e-6)
            self.assertAlmostEqual(row["unrefitted_h_to_mpc_ratio"], ref_mpc, delta=max(1e-5, abs(ref_mpc) * 1e-5))
            if ref_r10 == 0.0:
                self.assertEqual(row["rho_10p0"], 0.0)
            else:
                self.assertAlmostEqual(row["rho_10p0"], ref_r10, delta=abs(ref_r10) * 1e-6)
            if ref_kpc == 0.0:
                self.assertEqual(row["unrefitted_kpc_ratio"], 0.0)
            else:
                self.assertAlmostEqual(row["unrefitted_kpc_ratio"], ref_kpc, delta=abs(ref_kpc) * 1e-5)

    def test_sign_invariance_and_algebraic_duplicates(self) -> None:
        # Sign invariance for every parameter inside |...| across all ESR + NFW models
        abs_param_indices = {
            "rank-1": (1,), "rank-2": (1,), "rank-3": (0, 1), "rank-4": (1,), "rank-5": (0,),
            "rank-6": (1,), "rank-7": (0,), "rank-8": (0, 1), "rank-9": (0, 1), "rank-10": (1,),
            "rank-38": (0, 1), "rank-49": (0, 1), "rank-50": (0, 1), "rank-53": (0, 1), "rank-21": (1,), "nfw-1": (1,),
        }
        self.assertAlmostEqual(hb.eval_density("rank-38", 1.0, (-2.0, 3.0)), 1.0 / 8.0, places=15)
        for key, indices in abs_param_indices.items():
            base_p = tuple(abs(v) for v in hb.MODEL_BY_KEY[key].ref_params)
            base_val = hb.eval_density(key, 0.85, base_p)
            for idx in indices:
                flipped = list(base_p)
                flipped[idx] = -flipped[idx]
                self.assertEqual(hb.eval_density(key, 0.85, tuple(flipped)), base_val)
            if len(indices) == 2:
                self.assertEqual(hb.eval_density(key, 0.85, tuple(-v for v in base_p)), base_val)

        # Signed amplitude negation checks
        for key, neg_p in (
            ("rank-1", (-0.1017, 0.5686)), ("rank-5", (0.4723, -0.1283)),
            ("rank-7", (15.75, -0.004841)), ("rank-10", (-0.004841, 15.75)),
        ):
            self.assertAlmostEqual(hb.eval_density(key, 0.85, neg_p), -hb.eval_density(key, 0.85), places=12)

        # Exact algebraic duplicates: rank-7 == rank-10 and rank-50 == rank-53 (reciprocal witness)
        w = self.report["witnesses"]
        self.assertEqual(w["duplicate_rank7_rank10_max_diff"], 0.0)
        self.assertEqual(w["duplicate_rank50_rank53_max_diff"], 0.0)
        self.assertLessEqual(abs(w["duplicate_rank50_rank53_witness_t1"] - (1.0 / 4.953)), 1e-14)
        for r in hb.SYNTHETIC_3D_RADII:
            self.assertAlmostEqual(hb.eval_density("rank-7", r, (15.75, 0.004841)), hb.eval_density("rank-10", r, (0.004841, 15.75)), places=10)
            self.assertAlmostEqual(hb.eval_density("rank-50", r, (0.0002335, 4.953)), hb.eval_density("rank-53", r, (0.0002335, 1.0 / 4.953)), places=10)
            self.assertAlmostEqual(hb.eval_density("rank-22", r), r / (0.5709 * (r * r - r + 0.2645)), places=11)
        rounded_diff = max(abs(hb.eval_density("rank-50", r) - hb.eval_density("rank-53", r)) for r in hb.SYNTHETIC_3D_RADII)
        self.assertAlmostEqual(rounded_diff, 0.0011927739, delta=1e-6)

    def test_dimensional_covariance_and_coupled_rescaling(self) -> None:
        s = self.report["summary"]
        self.assertEqual(
            (s["transcendental_r_exp_count"], s["radial_non_covariant_count"], s["density_non_covariant_count"],
             s["both_covariant_count"], s["monomial_covariant_count"], s["physically_viable_count"],
             s["monomial_covariant_and_physically_viable_count"], s["baselines_monomial_covariant_and_physically_viable_count"]),
            (15, 9, 8, 4, 1, 0, 0, 2),
        )
        for spec in hb.MODELS:
            row = self.by_key[spec.key]
            actual = (row["radial_covariant"], row["density_covariant"], row["upward_in_hsc_window"], row["upward_anywhere_0p001_30"], row["outer_mass_class"])
            self.assertEqual(actual, EXPECTED_PRINTED_METADATA[spec.key][7], msg=spec.key)
            self.assertEqual(hb.rescale_params(spec.key, spec.ref_params, 1.0, 1.0), tuple(float(v) for v in spec.ref_params))

        for key in ("nfw-1", "einasto", "rank-32", "rank-6", "rank-7", "rank-10"):
            self.assertLess(self.by_key[key]["full_cov_rel_err"], 1e-11)
        for key in ("rank-1", "rank-2", "rank-4", "rank-5", "rank-22"):
            p_den = hb.rescale_params(key, hb.MODEL_BY_KEY[key].ref_params, 1.0, 7.5)
            self.assertAlmostEqual(7.5 * hb.eval_density(key, 0.85), hb.eval_density(key, 0.85, p_den), delta=abs(7.5 * hb.eval_density(key, 0.85)) * 1e-11)
            self.assertIsNone(hb.rescale_params(key, hb.MODEL_BY_KEY[key].ref_params, 1.0 / hb.H_COSMO, 1.0))
        for key in ("rank-38", "rank-49", "rank-50", "rank-53"):
            p_rad = hb.rescale_params(key, hb.MODEL_BY_KEY[key].ref_params, hb.KPC_PER_HMPC, 1.0)
            self.assertAlmostEqual(hb.eval_density(key, 0.85), hb.eval_density(key, 0.85 * hb.KPC_PER_HMPC, p_rad), places=9)
            self.assertIsNone(hb.rescale_params(key, hb.MODEL_BY_KEY[key].ref_params, 1.0, 10.0))

        # Non-default Einasto shapes in covariance rescaling
        for alpha in (0.25, 0.5, 1.0, 2.0, -0.5):
            p_ein = (10.0, -1.5, alpha)
            rp_ein = hb.rescale_params("einasto", p_ein, 2.5, 0.4)
            for r_pt in (0.3, 1.2, 4.5):
                lhs = 0.4 * hb.eval_density("einasto", r_pt, p_ein)
                self.assertAlmostEqual(lhs, hb.eval_density("einasto", 2.5 * r_pt, rp_ein), delta=abs(lhs) * 1e-12)

        # Coupled 1D rescaling for rank-8 (c_rho == s_r) and rank-21 (c_rho == 1/s_r)
        p8, p21 = hb.MODEL_BY_KEY["rank-8"].ref_params, hb.MODEL_BY_KEY["rank-21"].ref_params
        p8_kpc = hb.rescale_params("rank-8", p8, hb.KPC_PER_HMPC, hb.KPC_PER_HMPC)
        for r_pt in hb.SYNTHETIC_3D_RADII:
            lhs = hb.KPC_PER_HMPC * hb.eval_density("rank-8", r_pt, p8)
            self.assertLess(abs(lhs - hb.eval_density("rank-8", r_pt * hb.KPC_PER_HMPC, p8_kpc)) / abs(lhs), 1e-9)
        lhs20 = hb.KPC_PER_HMPC * hb.eval_density("rank-8", 20.0, p8)
        self.assertLess(abs(lhs20 - hb.eval_density("rank-8", 20.0 * hb.KPC_PER_HMPC, p8_kpc)) / abs(lhs20), 1e-7)
        p21_c = hb.rescale_params("rank-21", p21, 2.0, 0.5)
        lhs21 = 0.5 * hb.eval_density("rank-21", 0.85, p21)
        self.assertAlmostEqual(lhs21, hb.eval_density("rank-21", 1.7, p21_c), delta=abs(lhs21) * 1e-12)

    def test_coupled_rescaling_near_miss_rejection(self) -> None:
        # Coupled 1D covariance must reject any non-exact ratio perturbation (e.g. 1e-4 or 1e-10)
        p8 = hb.MODEL_BY_KEY["rank-8"].ref_params
        p21 = hb.MODEL_BY_KEY["rank-21"].ref_params
        for eps in (1e-4, -1e-4, 1e-10, -1e-10):
            self.assertIsNone(hb.rescale_params("rank-8", p8, 2.0, 2.0 * (1.0 + eps)))
            self.assertIsNone(hb.rescale_params("rank-21", p21, 2.0, 0.5 * (1.0 + eps)))
        self.assertIsNone(hb.rescale_params("rank-8", p8, 2.0, 1.0))
        self.assertIsNone(hb.rescale_params("rank-21", p21, 2.0, 1.0))

    def test_rescale_representability_and_precision_guards(self) -> None:
        for key in ("rank-6", "rank-7", "rank-10", "rank-38", "rank-49", "rank-50", "rank-53"):
            with self.assertRaisesRegex(ValueError, "rescaled exponential base is not representable"):
                hb.rescale_params(key, hb.MODEL_BY_KEY[key].ref_params, 0.001)
        with self.assertRaisesRegex(ValueError, "rescaled exponential base is not representable"):
            hb.rescale_params("rank-6", (1.0, math.nextafter(1.0, math.inf)), 1000.0)
        with self.assertRaisesRegex(ValueError, "loses >1e-6 relative precision"):
            hb.rescale_params("nfw-1", (1e-323, 1.0), 1.0, 0.7)
        with self.assertRaisesRegex(ValueError, "rescaled parameter is not representable"):
            hb.rescale_params("einasto", (1.0, -1e-300, 108.0), hb.KPC_PER_HMPC)
        self.assertEqual(hb.rescale_params("rank-6", (1.0, 1.0), 1000.0), (1e6, 1.0))
        self.assertEqual(hb.rescale_params("einasto", (1.0, 0.0, 108.0), hb.KPC_PER_HMPC), (1.0, 0.0, 108.0))
        # Log-space product scaling avoids premature intermediate overflow/underflow
        rp_ein = hb.rescale_params("einasto", (1.0, -1e108, 108.0), hb.KPC_PER_HMPC)
        self.assertAlmostEqual(hb.eval_density("einasto", 0.1 * hb.KPC_PER_HMPC, rp_ein), math.exp(-1.0), delta=1e-12)
        rp_r6 = hb.rescale_params("rank-6", (1e200, 1.0), 1e150, 1e300)
        self.assertAlmostEqual(rp_r6[0], 1e200, delta=1e188)

    def test_poles_near_tangency_and_invalid_parameter_rejection(self) -> None:
        # Invalid zero parameters must raise ValueError across all entrypoints (never fabricate poles at radius)
        invalid_cases = (
            ("rank-38", 1.0, (2.0, 0.0)), ("rank-38", 3.0, (2.0, 0.0)),
            ("rank-53", 1.0, (2.0, 0.0)), ("rank-2", 1.0, (-1.0, 0.0)),
            ("rank-22", 1.0, (0.0, 1.0)), ("rank-32", 1.0, (0.0, 1.0)), ("rank-32", 1.0, (1.0, 0.0)),
        )
        for key, r_lim, bad_p in invalid_cases:
            with self.subTest(invalid_zero=(key, r_lim, bad_p)):
                with self.assertRaises(ValueError):
                    hb.eval_density(key, r_lim, bad_p)
                with self.assertRaises(ValueError):
                    hb.find_poles_in_interval(key, r_lim, bad_p)
                with self.assertRaises(ValueError):
                    hb.enclosed_mass(key, r_lim, bad_p)

        # Rank-2 exact tangency threshold and near-tangency poles
        r_crit, a_crit = hb.rank2_tangency_threshold()
        self.assertAlmostEqual(r_crit * math.log(r_crit) * (math.log(r_crit) + 1.0), 1.0, places=12)
        self.assertAlmostEqual(r_crit, 1.5591335165, places=8)
        self.assertAlmostEqual(a_crit, 1.2488437682, places=8)
        p_crit = hb.find_poles_in_interval("rank-2", 10.0, (0.1, a_crit))
        self.assertEqual(len(p_crit), 2)
        self.assertAlmostEqual(p_crit[0], 1.559133504248687, places=12)
        self.assertAlmostEqual(p_crit[1], 1.5591335288026222, places=12)
        self.assertEqual(hb.find_poles_in_interval("rank-2", 10.0, (0.1, math.nextafter(a_crit, math.inf))), [])
        for r_p in hb.find_poles_in_interval("rank-2", 10.0, (0.1, 1.2)):
            self.assertAlmostEqual((1.2 ** (r_p ** r_p)) - r_p, 0.0, places=12)
        b_edge = 0.3752142272464818
        self.assertEqual(hb.find_poles_in_interval("rank-2", 0.5, (1.0, b_edge)), [])
        self.assertEqual(len(hb.find_poles_in_interval("rank-2", math.nextafter(0.5, 1.0), (1.0, b_edge))), 1)

        # Rank-22 complete 5-regime classification
        self.assertEqual(hb.find_poles_in_interval("rank-22", 10.0, (1.0, 0.2500000000000001)), [])
        self.assertEqual(hb.find_poles_in_interval("rank-22", 10.0, (1.0, 0.25)), [0.5])
        self.assertEqual(hb.find_poles_in_interval("rank-22", 10.0, (1.0, 0.0)), [1.0])
        p_02 = hb.find_poles_in_interval("rank-22", 10.0, (1.0, 0.2))
        self.assertAlmostEqual(p_02[0], 0.27639320225002106, places=14)
        self.assertAlmostEqual(p_02[1], 0.7236067977499789, places=14)
        self.assertAlmostEqual(hb.find_poles_in_interval("rank-22", 10.0, (1.0, -1.0))[0], (1.0 + math.sqrt(5.0)) / 2.0, places=14)
        self.assertEqual(hb.find_poles_in_interval("rank-22", 0.3999999999999999, (1.0, 0.24)), [])
        self.assertEqual(len(hb.find_poles_in_interval("rank-22", 0.4, (1.0, 0.24))), 1)

    def test_sign_flips_positivity_and_rank21_exact_cancellation(self) -> None:
        # Exact rational-power cancellation in rank-21 returns exact 0.0 (no negative residual)
        self.assertEqual(hb.eval_density("rank-21", 3.0, (-1.125, 2.0)), 0.0)
        self.assertEqual(hb.eval_density("rank-21", 3.0, (-1.125, -2.0)), 0.0)
        self.assertEqual(hb.eval_density("rank-21", 0.5, (-0.125, 4.0)), 0.0)
        self.assertEqual(hb.eval_density("rank-21", 1.5, (-2.25, 1.0)), 0.0)
        self.assertFalse(hb._has_negative_density("rank-21", 3.0, 30.0, (-1.125, 2.0)))
        self.assertFalse(hb._has_negative_density("rank-21", 0.1, 0.5, (-0.125, 4.0)))
        self.assertTrue(hb._has_negative_density("rank-21", 0.1, math.nextafter(0.5, 1.0), (-0.125, 4.0)))
        self.assertFalse(hb._has_negative_density("rank-21", 0.3, 1.5, (-2.25, 1.0)))
        self.assertTrue(hb._has_negative_density("rank-21", 0.3, math.nextafter(1.5, 2.0), (-2.25, 1.0)))

        # Rank-21 global positivity threshold |t0| > 4/(e^2*(ln|t1|)^2) & narrow analytical negativity
        p21_neg = (-1.1267306422571755, 2.0)
        rank21_crit = 2.0 / math.log(2.0)
        self.assertLess(hb.eval_density("rank-21", rank21_crit, p21_neg), 0.0)
        self.assertFalse(hb._is_strictly_positive_form("rank-21", p21_neg))
        self.assertTrue(hb._has_negative_density("rank-21", 0.001, 30.0, p21_neg))
        p21_pos = (math.nextafter(-1.1267306422571755, -math.inf), 2.0)
        self.assertGreater(hb.eval_density("rank-21", rank21_crit, p21_pos), 0.0)
        self.assertTrue(hb._is_strictly_positive_form("rank-21", p21_pos))
        self.assertFalse(hb._has_negative_density("rank-21", 0.001, 30.0, p21_pos))
        self.assertAlmostEqual(hb.eval_density("rank-21", 10.0, (-10.0, 1.2)), -0.0615055829, places=8)

        # Narrow negative windows caught analytically even when missed by the 401-pt grid
        for key, params in (("rank-2", (1.0, 1.24884)), ("rank-22", (1.0, 0.249999)), ("rank-21", (-1.12673, 2.0))):
            aud = hb.audit_model(replace(hb.MODEL_BY_KEY[key], ref_params=params))
            self.assertTrue(aud["negative_on_0p001_30"])
            self.assertFalse(aud["grid_negative_on_0p001_30"])
            self.assertFalse(aud["physically_viable"])

        # Rank-32 exact zero crossing and exact rational negativity boundary
        r32_zero = self.report["witnesses"]["rank32_ref_zero_crossing_r"]
        self.assertAlmostEqual(r32_zero, 3.723878, places=6)
        self.assertAlmostEqual(hb.eval_density("rank-32", r32_zero), 0.0, places=12)
        self.assertTrue(hb._has_negative_density("rank-32", 0.001, 30.0, (-1000.0, 1.0)))
        self.assertFalse(hb._has_negative_density("rank-32", 0.001, 9.0, (-1000.0, 1.0)))
        self.assertLess(hb.eval_density("rank-32", 0.56, (-0.17561600000000005, 1.0)), 0.0)
        self.assertTrue(hb._has_negative_density("rank-32", 0.001, 0.56, (-0.17561600000000005, 1.0)))
        self.assertTrue(hb._is_strictly_positive_form("rank-22", (1.0, 0.255)))
        self.assertFalse(hb._is_strictly_positive_form("rank-22", (1.0, 0.25)))

    def test_monotonicity_and_analytical_derivative_signs(self) -> None:
        self.assertEqual(self.report["summary"]["upward_turn_anywhere_count"], 14)
        self.assertEqual(self.report["summary"]["upward_turn_in_hsc_window_count"], 11)
        self.assertAlmostEqual(self.report["witnesses"]["rank4_monotonicity_threshold_abs_t1"], 1.562458, places=6)
        self.assertAlmostEqual(self.report["witnesses"]["rank21_upward_bump_threshold_t0_lam2"], 0.07912234, places=7)

        # Analytical derivative signs vs central finite differences across all 19 model families
        cases = [
            ("rank-1", (1.0, 1.0), [(0.58, 1), (0.63, -1)]), ("rank-1", (-1.0, 1.0), [(0.58, -1), (0.63, 1)]),
            ("rank-2", (0.1151, 1.304), [(1.40, 1), (1.50, -1)]), ("rank-2", (1.0, 0.5), [(0.20, 1), (1.50, 1)]),
            ("rank-3", (math.e, 0.1), [(0.85, 1), (0.90, -1)]), ("rank-4", (1.0, 1.4), [(0.05, -1), (0.22, 1), (0.50, -1)]),
            ("rank-5", (math.e, 1.0), [(0.20, 1), (0.25, -1)]), ("rank-6", (1.0, math.e), [(1.90, 1), (2.10, -1)]),
            ("rank-7", (math.e, 1.0), [(0.90, 1), (1.10, -1)]), ("rank-8", (math.e, math.e), [(0.45, 1), (0.55, -1)]),
            ("rank-9", (1.0, 2.0), [(0.70, -1), (0.78, 1)]), ("rank-10", (1.0, math.e), [(0.90, 1), (1.10, -1)]),
            ("rank-38", (2.0, 2.0), [(1.00, -1)]), ("rank-38", (2.0, 0.5), [(1.00, 1)]),
            ("rank-49", (1.0, 3.322), [(1.60, -1), (1.70, 1)]), ("rank-50", (math.exp(-1.0), math.e), [(0.95, 1), (1.05, -1)]),
            ("rank-53", (math.e ** 2, math.e), [(0.30, 1), (1.00, -1), (7.00, 1)]),
            ("rank-21", (0.05, math.e), [(0.25, -1), (0.58, 1), (1.10, -1)]),
            ("rank-22", (1.0, 0.36), [(0.55, 1), (0.65, -1)]), ("rank-22", (1.0, -0.5), [(0.50, -1), (2.00, -1)]),
            ("rank-32", (4.0, 1.0), [(1.90, -1), (2.10, 1)]), ("rank-32", (4.0, -1.0), [(1.90, 1), (2.10, -1)]),
            ("nfw-1", (1.0, 0.5), [(0.50, -1), (2.00, -1)]), ("einasto", (1.0, -2.0, 0.5), [(1.00, -1)]),
            ("einasto", (1.0, -2.0, -0.5), [(1.00, 1)]),
        ]
        self.assertEqual({k for k, _, _ in cases}, set(hb.MODEL_BY_KEY))
        for key, params, probes in cases:
            for r_pt, expected in probes:
                self.assertEqual(hb._analytical_derivative_sign(key, r_pt, params), expected)
                h = 1e-6 * r_pt
                vp, vm = hb.eval_density(key, r_pt + h, params), hb.eval_density(key, r_pt - h, params)
                self.assertEqual(1 if vp > vm else (-1 if vp < vm else 0), expected)

        # Threshold monotonicity checks & shallow grid-rise detection
        r4_edge = hb.audit_model(replace(hb.MODEL_BY_KEY["rank-4"], ref_params=(1.0, 1.56245)))
        self.assertTrue(r4_edge["upward_anywhere_0p001_30"])
        self.assertFalse(r4_edge["grid_upward_anywhere_0p001_30"])
        r4_viable = hb.audit_model(replace(hb.MODEL_BY_KEY["rank-4"], ref_params=(1.0, 1.6)))
        self.assertTrue(r4_viable["physically_viable"] and r4_viable["underflowed_on_grid"])
        self.assertTrue(hb._has_upward_slope("rank-21", 0.3, 3.0, (0.07912233989324959, math.e))[0])
        self.assertFalse(hb._has_upward_slope("rank-21", 0.3, 3.0, (math.nextafter(0.07912233989324959, math.inf), math.e))[0])
        self.assertTrue(hb._has_upward_slope("rank-9", 0.3, 3.0, (2.0, 0.7213475204444817))[0])
        self.assertFalse(hb._has_upward_slope("rank-9", 0.3, 3.0, (2.0, math.nextafter(0.7213475204444817, math.inf)))[0])
        self.assertTrue(hb._has_upward_slope("rank-49", 0.3, 3.0, (0.2549945974339535, 0.5))[0])
        self.assertFalse(hb._has_upward_slope("rank-49", 0.3, 3.0, (math.nextafter(0.2549945974339535, math.inf), 0.5))[0])
        shallow_ein = hb.audit_model(replace(hb.MODEL_BY_KEY["einasto"], ref_params=(1.0, 1e-4, 1.0)))
        self.assertTrue(shallow_ein["grid_upward_anywhere_0p001_30"] and shallow_ein["grid_upward_in_hsc_window"])
        self.assertEqual(hb._analytical_derivative_sign("einasto", 1.0, (1e-200, 1e-150, 102.0)), 1)
        self.assertEqual(hb._analytical_derivative_sign("nfw-1", 1.0, (1.0, 0.0)), -1)
        self.assertEqual(hb._analytical_derivative_sign("rank-32", 1e-120, (1.0, 1.0)), -1)

    def test_enclosed_mass_closed_forms_and_asymptotic_tail(self) -> None:
        # Exact closed forms: NFW 1, rank-6 (Eq. 25), rank-21 (Eq. 28), rank-32, rank-22
        t0, t1 = hb.NFW_REF_PARAMS
        for R in (0.3, 3.0, 30.0):
            x = R / t1
            exact = 4.0 * math.pi * t0 * (math.log(1.0 + x) - x / (1.0 + x))
            self.assertAlmostEqual(hb.enclosed_mass("nfw-1", R, n=2), exact, delta=exact * 1e-10)

        r32_t0, r32_t1 = hb.MODEL_BY_KEY["rank-32"].ref_params
        for R in (0.01, 3.0, 30.0):
            exact_r32 = (4.0 * math.pi / r32_t1) * (R + (R ** 4) / (4.0 * r32_t0))
            self.assertAlmostEqual(hb.enclosed_mass("rank-32", R), exact_r32, delta=abs(exact_r32) * 1e-10)
        self.assertAlmostEqual(hb.enclosed_mass("rank-32", 5.91128740288), 5.9196710527e-9, delta=1e-13)

        # Zero-decay polynomial limits (|b| == 1) and exact Fraction unit-base zero for rank-21
        self.assertAlmostEqual(hb.enclosed_mass("rank-6", 2.0, (1.0, 1.0)), 128.0 * math.pi / 5.0, delta=1e-12)
        self.assertAlmostEqual(hb.enclosed_mass("rank-7", 2.0, (1.0, 1.0)), 16.0 * math.pi, delta=1e-12)
        self.assertAlmostEqual(hb.enclosed_mass("rank-10", 2.0, (1.0, -1.0)), 16.0 * math.pi, delta=1e-12)
        self.assertAlmostEqual(hb.enclosed_mass("rank-21", 2.0, (1.0, 1.0)), 24.0 * math.pi, delta=1e-12)
        for r_val in (0.5, 2.0, 100.0):
            self.assertEqual(hb.enclosed_mass("rank-21", r_val, (-0.5 * r_val * r_val, 1.0)), 0.0)
            self.assertEqual(hb.enclosed_mass("rank-21", r_val, (-0.5 * r_val * r_val, -1.0)), 0.0)

        # Growing-exponential (0 < |b| < 1) exact closed-form integration for ranks 6, 7, 10, 21
        for key, params, exact_grow in (
            ("rank-6", (1.0, 0.25), 22430.0430188717391354),
            ("rank-7", (0.25, 1.0), 8512.35577702487307725),
            ("rank-10", (1.0, 0.25), 8512.35577702487307725),
            ("rank-21", (1.0, 0.25), 8568.90444478948935555),
        ):
            got_grow = hb.enclosed_mass(key, 3.0, params)
            self.assertIsNotNone(got_grow, msg=key)
            self.assertLess(abs(got_grow - exact_grow) / exact_grow, 1e-10, msg=key)

        # Large-argument asymptotic tails (R * ln|b| > 1000) vs exact gamma asymptote 4*pi*k! / (norm * (ln b)^(k+1))
        r6_p = hb.MODEL_BY_KEY["rank-6"].ref_params
        exp_r6_inf = 4.0 * math.pi * math.factorial(4) / (r6_p[0] * (math.log(r6_p[1]) ** 5))
        got_r6_1000 = hb.enclosed_mass("rank-6", 1000.0)
        self.assertLess(abs(got_r6_1000 - exp_r6_inf) / exp_r6_inf, 1e-10)
        self.assertAlmostEqual(got_r6_1000, 308.325060786, delta=1e-6)

        r7_p = hb.MODEL_BY_KEY["rank-7"].ref_params
        exp_r7_inf = 4.0 * math.pi * math.factorial(3) / (r7_p[1] * (math.log(r7_p[0]) ** 4))
        self.assertLess(abs(hb.enclosed_mass("rank-7", 1000.0) - exp_r7_inf) / exp_r7_inf, 1e-10)

        r10_p = hb.MODEL_BY_KEY["rank-10"].ref_params
        exp_r10_inf = 4.0 * math.pi * math.factorial(3) / (r10_p[0] * (math.log(r10_p[1]) ** 4))
        self.assertLess(abs(hb.enclosed_mass("rank-10", 1000.0) - exp_r10_inf) / exp_r10_inf, 1e-10)

        rank21_p = hb.MODEL_BY_KEY["rank-21"].ref_params
        exp_rank21_tail = 4.0 * math.pi * math.factorial(3) / (rank21_p[0] * (math.log(rank21_p[1]) ** 4))
        got_rank21_1000 = hb.enclosed_mass("rank-21", 1000.0)
        self.assertLess(abs((got_rank21_1000 - 2.0 * math.pi * 1e6) - exp_rank21_tail) / exp_rank21_tail, 1e-9)
        # Also verify rank-21 tail directly when exponential term dominates 2*pi*R^2
        rank21_dom_tail = 4.0 * math.pi * math.factorial(3) / (1e-6 * (2.0 ** 4))
        got_rank21_dom = hb.enclosed_mass("rank-21", 600.0, (1e-6, math.exp(2.0)))
        self.assertLess(abs(got_rank21_dom - (2.0 * math.pi * 600.0 ** 2 + rank21_dom_tail)) / rank21_dom_tail, 1e-10)

        # Rank-22 near-critical, double-pole subinterval, negative-root, and zero-b masses + pole rejection
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 1.0, (1.0, 0.25000001)), 49360.5824681, delta=49360.5824681 * 1e-8)
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 1.0, (1.0, 0.2500000000000001)), 468343661.0144044, delta=468343661.0144044 * 1e-8)
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 0.4, (1.0, 0.25)), 3.429633542916, delta=1e-10)
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 0.5, (1.0, 0.0)), -0.856362727240, delta=1e-10)
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 0.5, (1.0, -2.0)), -0.08792887022873326, delta=1e-10)
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 0.3999999999999999, (1.0, 0.24)), 138.84928354572443, delta=1e-9)
        self.assertAlmostEqual(hb.enclosed_mass("rank-22", 1e-4, (1.0, 1.0)), math.pi * 1e-16 * (1.0 + 0.8e-4), delta=1e-24)

        _, a_crit = hb.rank2_tangency_threshold()
        for key, r_bad, bad_p in (
            ("rank-22", 1.0, (1.0, 0.2)), ("rank-22", 0.5, (1.0, 0.25)), ("rank-22", 1.5, (1.0, 0.0)),
            ("rank-22", 2.0, (1.0, -1.0)), ("rank-2", 2.0, (0.1, a_crit)), ("rank-2", 1.0, (0.1, 0.5)),
            ("nfw-1", 1.0, (10.0, 0.0)), ("einasto", 1.0, (1.0, 1.0, -1.0)),
        ):
            with self.assertRaisesRegex(ValueError, "divergent enclosed mass: pole in"):
                hb.enclosed_mass(key, r_bad, bad_p)

    def test_enclosed_mass_boundary_layers_and_supported_domain(self) -> None:
        # Supported numerical domain contract: R in [1e-4, 1e3], nonzero |theta_i| in [1e-6, 1e7]
        self.assertEqual((hb.SUPPORTED_MASS_R_MIN, hb.SUPPORTED_MASS_R_MAX), (1e-4, 1e3))
        self.assertEqual((hb.SUPPORTED_PARAM_MIN, hb.SUPPORTED_PARAM_MAX), (1e-6, 1e7))
        for key, bad_r, bad_p in (
            ("rank-1", 1e-5, (1.0, 1.0)), ("rank-1", 2e3, (1.0, 1.0)),
            ("rank-1", 1.0, (1e-7, 1.0)), ("rank-1", 1.0, (2e7, 1.0)),
            ("einasto", 1e6, (1.0, -1.0, 1.0)), ("rank-38", 1.0, (1e-20, 1.0)),
        ):
            with self.assertRaisesRegex(ValueError, "outside supported benchmark numerical domain"):
                hb.enclosed_mass(key, bad_r, bad_p)

        # Log-space boundary-layer scaling recovers representable large-exponent masses (no premature None)
        exact_ein_708 = 5.351098864760479e+305
        got_ein_708 = hb.enclosed_mass("einasto", 1.0, (1.0, 708.0, 1.0))
        self.assertIsNotNone(got_ein_708)
        self.assertLess(abs(got_ein_708 - exact_ein_708) / exact_ein_708, 1e-10)

        exact_r38_708 = 1.1661963232020172e+305
        got_r38_708 = hb.enclosed_mass("rank-38", 1.0, (math.exp(-7.08), 100.0))
        self.assertIsNotNone(got_r38_708)
        self.assertLess(abs(got_r38_708 - exact_r38_708) / exact_r38_708, 1e-10)

        # Genuine final-mass binary64 overflow returns None
        self.assertIsNone(hb.enclosed_mass("einasto", 1.0, (1.0, 720.0, 1.0)))

        # Negative log-density overflow (-inf -> rho = 0) must NOT abort enclosed_mass with None,
        # while genuine positive density overflow (+inf) must still return None.
        neg_log_ovf_refs = (
            ("rank-38", (10.0, math.e), (708.0, 709.0, 710.0), 4.92844897696232019384e-2),
            ("rank-49", (1.0, 1.0 / math.e), (708.0, 709.0, 710.0), 1.39561242044362005476e+1),
            ("rank-50", (10000.0, 1.0 / math.e), (708.0, 709.0, 710.0), 3.10402188179000083895e-7),
            ("rank-53", (10000.0, math.e), (708.0, 709.0, 710.0), 3.10402188179000110115e-7),
            ("rank-38", (10.0, 100.0), (154.0, 155.0), 5.04630169808028137051e-4),
            ("rank-38", (10.0, 1000.0), (45.0, 110.0), 1.49520050313489818385e-4),
        )
        for key, params, radii, ref_m in neg_log_ovf_refs:
            for r_lim in radii:
                with self.subTest(neg_log_ovf=(key, r_lim, params)):
                    self.assertEqual(hb.eval_density(key, r_lim, params), 0.0)
                    got_m = hb.enclosed_mass(key, r_lim, params)
                    self.assertIsNotNone(got_m)
                    self.assertLess(abs(got_m - ref_m) / ref_m, 1e-9)
        for key, r_pos, params in (
            ("rank-38", 709.0, (0.1, math.e)), ("rank-49", 709.0, (1e-4, 1.0 / math.e)),
            ("rank-50", 709.0, (1.0, 1.0 / math.e)), ("rank-53", 709.0, (1.0, math.e)),
            ("einasto", 10.0, (1.0, 1e6, 100.0)),
        ):
            self.assertIsNone(hb.eval_density(key, r_pos, params))
            self.assertIsNone(hb.enclosed_mass(key, r_pos, params))
        self.assertEqual(hb.enclosed_mass("einasto", 1.0, (1.0, -1e4, 0.0)), 0.0)
        m_ein_steep = hb.enclosed_mass("einasto", 100.0, (1.0, -1e6, 1000.0))
        self.assertIsNotNone(m_ein_steep)
        self.assertGreater(m_ein_steep, 0.0)
        for key, r_big_neg, params in (
            ("einasto", 100.0, (1.0, -1e6, 1000.0)), ("rank-1", 1e160, (1.0, 10.0)),
            ("rank-3", 1e160, (10.0, 10.0)), ("rank-4", 1e160, (1.0, 10.0)),
            ("rank-5", 1e308, (10.0, 1.0)), ("rank-8", 1e160, (10.0, 10.0)), ("rank-9", 1e160, (10.0, 10.0)),
        ):
            self.assertEqual(hb.eval_density(key, r_big_neg, params), 0.0)

        # Sharp upper boundary layers in rank-53 / rank-50 & rank-2 near-pole integration
        self.assertLess(abs(hb.enclosed_mass("rank-53", 30.0, (30.0, 5.0)) - 0.00024073375054525) / 0.00024073375054525, 1e-7)
        self.assertLess(abs(hb.enclosed_mass("rank-50", 30.0, (30.0, 0.2)) - 0.00024073375054525) / 0.00024073375054525, 1e-7)
        self.assertLess(abs(hb.enclosed_mass("rank-53", 10.0, (10.0, 5.0)) - 0.0033667441208397493) / 0.0033667441208397493, 1e-7)
        exact_r2_unit = 4.0 * math.pi * (-math.log1p(-0.999) - 0.999 - 0.5 * (0.999 ** 2))
        self.assertAlmostEqual(hb.enclosed_mass("rank-2", 0.999, (1.0, 1.0)), exact_r2_unit, delta=1e-9)
        b_next = math.nextafter(1.0, math.inf)
        self.assertAlmostEqual(hb.enclosed_mass("rank-2", b_next, (1.0, b_next)), 887.0262576447598, delta=1e-4)

        # Narrow interior peak resolution inside [1e-4, 1e3] (rank-9 peak near r=100)
        p9_peak = (1.01, 100.0 / math.e)
        ref_peak = 5330496.817680005
        m9_80, m9_100, m9_300, m9_500 = (hb.enclosed_mass("rank-9", R, p9_peak) for R in (80.0, 100.0, 300.0, 500.0))
        self.assertLess(m9_80, m9_100)
        self.assertLess(m9_100, m9_300)
        self.assertLess(abs(m9_300 - ref_peak) / ref_peak, 1e-8)
        self.assertLess(abs(m9_500 - ref_peak) / ref_peak, 1e-8)

        # Positive-density enclosed-mass monotonicity across radii for all 18 positive frozen models
        for spec in hb.MODELS:
            if spec.key == "rank-32":
                continue
            masses = [hb.enclosed_mass(spec.key, R) for R in (0.01, 0.3, 1.0, 3.0, 10.0, 30.0)]
            for m_lo, m_hi in zip(masses[:-1], masses[1:]):
                self.assertGreater(m_lo, 0.0)
                self.assertGreaterEqual(m_hi, m_lo * (1.0 - 1e-12))

        # Near-tangency rank-2 (b = 1.2488437681830507): accept safe RuntimeError OR accurate finite value (< 1e-6)
        _, a_crit = hb.rank2_tangency_threshold()
        ref_r2_nt = 4.476253881538436e9
        try:
            got_r2_nt = hb.enclosed_mass("rank-2", 3.0, (1.0, math.nextafter(a_crit, math.inf)))
        except RuntimeError as exc:
            self.assertRegex(str(exc), "quadrature did not converge")
        else:
            self.assertIsNotNone(got_r2_nt)
            self.assertTrue(math.isfinite(got_r2_nt) and got_r2_nt > 0.0)
            self.assertLess(abs(got_r2_nt - ref_r2_nt) / ref_r2_nt, 1e-6)
        with self.assertRaisesRegex(ValueError, "inner-tail truncation"):
            hb.enclosed_mass("einasto", 3.0, (1.0, -5000.0, 0.01))

        # Adaptive Simpson panel scaling & error-bound accumulation checks
        self.assertAlmostEqual(hb._simpson_panel(0.01, 1.2e308, 1.2e308, 1.2e308), 0.06 * 1.2e308, delta=1e294)
        adapt_val, adapt_err = hb._adaptive_simpson_interval(lambda x: math.exp(-30.0 * x), 0.0, 1.0, 0.0, 1e-4)
        exact_exp = (1.0 - math.exp(-30.0)) / 30.0
        self.assertAlmostEqual(adapt_val, exact_exp, delta=exact_exp * 1e-5)
        self.assertGreater(adapt_err, 1e-10)

    def test_cancellation_safe_density_and_dynamic_classes(self) -> None:
        # Unit-product & combined-exponent cancellation in ranks 1, 3, 5, 8, 9, 22, 32, and Table 2
        b_near = math.nextafter(1e-9, math.inf)
        self.assertLess(abs(hb.eval_density("rank-1", 1e9, (1.0, b_near)) - 1.3850154353948272e-117) / 1.3850154353948272e-117, 1e-12)
        self.assertLess(abs(hb.eval_density("rank-3", 2.0 ** 52, (2.2204460492503136e-16, 0.36787944117144233)) - 1.4160149292111996) / 1.4160149292111996, 1e-12)
        r_pow = 2.0 ** 55
        self.assertLess(abs(hb.eval_density("rank-5", r_pow, (math.nextafter(2.0 ** -110, math.inf), 1.0)) - math.exp(-8.0)) / math.exp(-8.0), 1e-12)
        r_big = 3121657384082680.0
        self.assertAlmostEqual(hb.eval_density("rank-8", r_big, (1.0000000000000002, 0.5)) / 1e15, 3.0174427055187355, places=10)
        self.assertAlmostEqual(hb.eval_density("rank-9", r_big, (1.0000000000000002, r_big / 2.0)), 0.9666155936601708, places=11)
        self.assertAlmostEqual(hb.eval_density("rank-49", 10.0, (0.1, 0.025)), 0.5587368828940935, places=12)
        self.assertAlmostEqual(hb.eval_density("rank-50", 10.0, (10.000000000000002, 0.025)), 0.15526139715588275, places=12)
        self.assertAlmostEqual(hb.eval_density("rank-22", 0.500000001, (1.0, 0.25)), 5.0000002928e17, delta=1e11)
        self.assertAlmostEqual(hb.eval_density("rank-32", 3.0, (1e-308, 1e308)), 3.0, places=14)
        self.assertAlmostEqual(hb.eval_density("nfw-1", 1e105, (1e300, 1.0)), 1e-15, delta=1e-26)
        self.assertAlmostEqual(hb.eval_density("einasto", 1e155, (1.0, -1e-310, 2.0)), math.exp(-1.0), delta=1e-14)
        self.assertAlmostEqual(hb.eval_density("rank-2", 4.9402), 4.2970713842e-308, delta=1e-316)

        # Zero-amplitude consistency for Einasto and NFW 1
        for key, params in (("einasto", (0.0, 1.0, -1.0)), ("nfw-1", (0.0, 0.0))):
            self.assertEqual((hb.eval_density(key, 1.0, params), hb.inner_class(key, params), hb.outer_mass_class(key, params), hb.find_poles_in_interval(key, 3.0, params), hb.enclosed_mass(key, 3.0, params)), (0.0, "zero", "finite", [], 0.0))

        # Dynamic inner_class & outer_mass_class boundaries
        self.assertEqual(hb.inner_class("rank-22", (1.0, 0.0)), "negative_core")
        self.assertEqual(hb.inner_class("einasto", (1.0, 1.0, -1.0)), "divergent_exp")
        self.assertEqual(hb.outer_mass_class("einasto", (1.0, 1.0, -1.0)), "div_inner_singularity")
        self.assertEqual(hb.outer_mass_class("rank-8", (1.0, 1.0)), "div_r4")
        self.assertEqual(hb.outer_mass_class("rank-8", (1.0, 2.0)), "finite")
        self.assertEqual(hb.outer_mass_class("rank-9", (1.0, 2.0)), "divergent")
        self.assertEqual(hb.outer_mass_class("rank-22", (1.0, 0.25)), "nonintegrable_intervening_poles")
        self.assertEqual(hb.outer_mass_class("rank-32", (1e-200, 1e-200)), "div_r4")
        self.assertEqual(hb.outer_mass_class("rank-32", (1e-200, -1e-200)), "div_r4_or_neg")
        self.assertEqual(hb.outer_mass_class("rank-38", (2.0, 1.05)), "finite")
        self.assertEqual(hb.outer_mass_class("rank-49", (1.0, 1.0)), "div_r2")
        self.assertEqual(hb.outer_mass_class("rank-49", (1.0, 0.5)), "finite")

    def test_table_forensic_audits_and_contribution_parity(self) -> None:
        s = self.report["summary"]
        self.assertEqual(s["table1_total_katz_swapped_rows"], ["nfw-1", "burkert"])
        self.assertEqual(s["table2_katz_double_count_models"], ["rank-38", "rank-49", "rank-50", "rank-53"])
        self.assertEqual(s["table2_all_printed_katz_double_count_rows"], ["rank-38", "rank-49", "rank-50", "rank-53", "rank-54"])
        self.assertEqual(s["table2_katz_inflation_range_nats"], [9.70, 20.92])
        self.assertAlmostEqual(self.by_key["rank-7"]["dl_sum_diff"], -0.5, places=2)
        self.assertAlmostEqual(self.by_key["rank-7"]["dl_katz_sum_diff"], -0.5, places=2)

        # Symmetric exact-Decimal Katz double-count tolerance boundary (+-0.02 vs +-0.03)
        r38 = hb.MODEL_BY_KEY["rank-38"]
        res, par, fun, katz, tot, _ = r38.dl_parts
        for tk, expected in ((879.22, True), (879.18, True), (879.23, False), (879.17, False)):
            dl_mod = (res, par, fun, katz, tot, tk)
            self.assertEqual(hb.audit_model(replace(r38, dl_parts=dl_mod))["katz_double_counted"], expected)
            with patch.object(hb, "TABLE2_EXTRA_FORENSIC_ROWS", (("rank-38-probe", 38, r38.formula, r38.complexity, dl_mod),)):
                self.assertEqual({r["key"]: r for r in hb.audit_table2_katz()}["rank-38-probe"]["katz_double_counted"], expected)

        # Strict 14-column contribution JSON table parity, provenance, and limitation disclosures
        contrib_path = ROOT / "contributions" / "hsc-halo-rank-1" / "hsc-halo-seventeen-model-benchmark.json"
        contrib = json.loads(contrib_path.read_text(encoding="utf-8"))
        draft = contrib["draft"]
        artifact = draft["artifact"]
        evidence_text, limitations_text = " ".join(draft["evidence"]), " ".join(draft["limitations"])
        for token in ("https://doi.org/10.1093/mnras/stag1394", "MNRAS", "stag1394"):
            self.assertIn(token, draft["summary"])
            self.assertIn(token, evidence_text)
        for token in ("1e-4", "1e3", "1e-6", "1e7", "1.2488437681830507", "RuntimeError", "stress diagnostic", "monomial"):
            self.assertIn(token.lower(), (artifact + " " + limitations_text).lower())

        tbl_map = {"Table 1": "T1", "Table 1/3": "T1/3", "Table 2": "T2", "Table 3": "T3", "Tbl 1 ref": "Ref"}
        cov_map = {
            (False, True, False): "`(no, yes)`", (False, False, False): "`(no, no)`",
            (True, True, False): "`(non-mon,yes)`", (True, False, False): "`(non-mon,no)`",
            (True, True, True): "**`(mon, yes)`**",
        }
        pole_map = {"none": "none", "conditional_1_or_2_poles": "1,2,dbl pole", "conditional_sign_flip": "sign (`t0<0`)", "outer_sign_flip": "sign/`+inf`"}
        inner_cell_map = {
            "rank-1": "core `1/t0`", "rank-2": r"core `1/(t0\|t1\|)`", "rank-3": "core `=1`",
            "rank-4": "core `1/t0`", "rank-5": "core `1/t1`", "rank-6": "hole", "rank-7": "hole",
            "rank-8": "hole `~r`", "rank-9": "core `=1`", "rank-10": "hole",
            "rank-38": r"core `1/\|t0\|`", "rank-49": "cusp `1/r`", "rank-50": "hole", "rank-53": "hole",
            "rank-21": "cusp `1/r`", "rank-22": "hole", "rank-32": "cusp `1/r^2`",
            "nfw-1": "cusp `1/r`", "einasto": "core `t0`",
        }
        outer_cell_map = {
            "rank-1": "finite (`t0>0`)", "rank-2": r"finite (`\|t1\| > B_crit ≈ 1.248844`)",
            "rank-3": "finite", "rank-4": "finite (`t0>0`)", "rank-5": "finite (`t1>0`)",
            "rank-6": r"finite (`\|t1\|>1`, Eq.25)", "rank-7": r"finite (`\|t0\|>1`, =r10)",
            "rank-8": r"finite (`\|t0\|>1`*)", "rank-9": r"finite (strict `\|t0\|>1`)",
            "rank-10": r"finite (`\|t1\|>1`)", "rank-38": r"`4pi/3*R^3` (`\|t1\|<1`)*",
            "rank-49": r"`4pi/3*R^3` (`\|t1\|>1`)", "rank-50": r"`4pi/3*R^3` (`\|t1\|>1`)",
            "rank-53": r"`4pi/3*R^3` (`\|t1\|<1`)", "rank-21": r"`2pi*R^2` (`t0>0,\|t1\|>1`)",
            "rank-22": "`(2pi/t0)*R^2` (`t1>1/4`)*", "rank-32": "`R^4` (`t0>0`) / `<0` (`t0<0`)",
            "nfw-1": "`~ln R` (`t0>0,t1!=0`)", "einasto": "finite (`t0>0,t1<0,t2>0`)",
        }
        outer_prefix_by_class = {
            "finite": "finite", "div_r3": "`4pi/3*R^3`", "div_r2": ("`2pi*R^2`", "`(2pi/t0)*R^2`"),
            "div_r4_or_neg": "`R^4`", "div_log": "`~ln R`",
        }
        parsed_rows: dict[str, list[str]] = {}
        for line in artifact.splitlines():
            s_line = line.strip()
            if s_line.startswith("| `") and len(cells := [c.strip() for c in re.split(r"(?<!\\)\|", s_line[1:-1])]) == 14:
                parsed_rows[cells[0].strip("`")] = cells
        self.assertEqual(set(parsed_rows), set(self.by_key))
        self.assertEqual(set(inner_cell_map), set(self.by_key))
        self.assertEqual(set(outer_cell_map), set(self.by_key))
        for key, cells in parsed_rows.items():
            live = self.by_key[key]
            self.assertEqual(cells[1], tbl_map[live["table"]])
            self.assertEqual(cells[2].strip("`").replace(r"\|", "|"), live["formula"])
            self.assertEqual(cells[3], f"{live['total_dl']:.2f}")
            self.assertEqual(cells[4], f"{live['rmse_ln_vs_nfw']:.3f}")
            self.assertEqual(cells[5], "YES" if live["transcendental_r_exp"] else "no")
            self.assertEqual(cells[6], cov_map[(live["radial_covariant"], live["density_covariant"], live["monomial_covariant"])])
            self.assertEqual(cells[7], f"{live['unrefitted_h_to_mpc_ratio']:.3f}")
            val_kpc = live["unrefitted_kpc_ratio"]
            if val_kpc == 0.0:
                exp_kpc = "0"
            elif abs(val_kpc) < 1e-2:
                sci = re.sub(r"e([+-])0+(\d+)", r"e\1\2", f"{val_kpc:.2e}")
                exp_kpc = f"`{sci}`"
            elif abs(val_kpc) >= 1.0:
                exp_kpc = f"`{val_kpc:.2f}`"
            else:
                exp_kpc = f"{val_kpc:.3f}"
            self.assertEqual(cells[8], exp_kpc)
            self.assertEqual(cells[9], pole_map[live["pole_risk"]])
            exp_up = f"{'YES' if live['upward_in_hsc_window'] else 'no'}/{'YES' if live['upward_anywhere_0p001_30'] else 'no'}"
            self.assertEqual(cells[10], exp_up + ("*" if key == "rank-49" else ""))
            self.assertEqual(cells[11], inner_cell_map[key])
            inner_cls = live["inner_class"]
            if inner_cls == "core":
                self.assertTrue(cells[11].startswith("core ") and cells[11] != "core `=1`")
            elif inner_cls == "unit_core":
                self.assertEqual(cells[11], "core `=1`")
            elif inner_cls == "hole":
                self.assertTrue(cells[11].startswith("hole"))
            elif inner_cls == "cusp_1_r":
                self.assertEqual(cells[11], "cusp `1/r`")
            elif inner_cls == "cusp_1_r2":
                self.assertEqual(cells[11], "cusp `1/r^2`")
            self.assertEqual(cells[12], outer_cell_map[key])
            self.assertTrue(cells[12].startswith(outer_prefix_by_class[live["outer_mass_class"]]), msg=key)
            self.assertEqual(cells[13], f"{live['mass_ratio_30_to_3']:.2f}")

    def test_cli_output_labels_and_isolated_byte_identity(self) -> None:
        script_path = str(ROOT / "tools" / "hsc_halo_benchmark.py")
        for args in ([], ["--json"]):
            raw_norm = subprocess.run([sys.executable, script_path, *args], capture_output=True, check=True).stdout
            raw_iso = subprocess.run([sys.executable, "-I", "-O", script_path, *args], capture_output=True, check=True).stdout
            self.assertEqual(raw_norm, raw_iso)
            if args == ["--json"]:
                self.assertEqual(json.loads(raw_norm.decode("utf-8")), self.report)
            else:
                txt = raw_norm.decode("utf-8")
                self.assertIn("Synthetic 3D Benchmark", txt)
                self.assertIn("PubDL", txt)
                self.assertIn("3DRMSE", txt)
                self.assertIn("FailDen=8/17", txt)
                self.assertIn("BothCov=4/17", txt)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(hb.main(["--json"]), 0)
        self.assertEqual(json.loads(buf.getvalue()), self.report)

    def test_input_validation_guards(self) -> None:
        with self.assertRaises(ValueError):
            hb.eval_density("rank-999", 1.0)
        for bad_r in (0.0, -1.0, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                hb.eval_density("rank-1", bad_r)
        with self.assertRaises(ValueError):
            hb.enclosed_mass("nfw-1", 1.0, n=5)
        with self.assertRaises(ValueError):
            hb.rescale_params("nfw-1", hb.NFW_REF_PARAMS, 0.0, 1.0)
        with self.assertRaises(ValueError):
            hb.rescale_params("nfw-1", hb.NFW_REF_PARAMS, 1.0, -2.0)


if __name__ == "__main__":
    unittest.main()
