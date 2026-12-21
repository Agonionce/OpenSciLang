"""Unit tests for the unified CosmoGen 20-model Table 2 benchmark."""
from __future__ import annotations

import cmath
from contextlib import redirect_stdout
import copy
from decimal import Decimal, localcontext
import io
import json
import math
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import cosmogen_benchmark as cb

# Independent transcription of all 20 rows from arXiv:2509.15453v2 Table 2 (p. 7):
# (rank, family, expr, score, chi2, C, log10_D, h, omega_m, s8, pole_regime, lcdm_regime, w_inf_regime)
_REF_META = (
    (1, "F01", "A / (D^3 a^3 - ln a)", "637.17", "627.17", 10, "-0.130", "0.754", "0.247", "0.767", "future_only_D_le_crit", "no_lcdm_limit", "non_accelerating_zero"),
    (2, "F02", "A / (D a^a - a)", "638.99", "629.99", 9, "0.088", "0.741", "0.256", "0.772", "past_and_future_D_lt_1_degen_D_eq_1", "no_lcdm_limit", "super_stiff_pos_inf"),
    (3, "F03", "A / (D a^(a^D) - a)", "640.87", "629.87", 11, "0.099", "0.744", "0.254", "0.771", "past_and_future_D_lt_1_degen_D_eq_1", "no_lcdm_limit", "super_stiff_pos_inf"),
    (4, "F04", "A / (D^2 a^2 - ln a)", "642.03", "632.03", 10, "-0.117", "0.730", "0.261", "0.770", "future_only_D_le_crit", "no_lcdm_limit", "curvature_boundary"),
    (5, "F05", "A / (D a - ln(D a))", "644.25", "634.25", 10, "-0.351", "0.737", "0.257", "0.769", "always_pole_free", "global_boundary_limit", "accelerating_finite"),
    (6, "F06", "A / (D a^D - ln a)", "645.09", "635.09", 10, "-0.184", "0.765", "0.240", "0.768", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (7, "F07", "A / (D^3 a^(a+2) - ln a)", "645.50", "633.50", 12, "-0.102", "0.734", "0.259", "0.769", "future_only_D_le_crit", "no_lcdm_limit", "super_stiff_pos_inf"),
    (8, "F08", "-A / (a - ln(a^D))", "645.65", "636.65", 9, "-0.875", "0.711", "0.274", "0.770", "future_only_D_ge_crit", "no_lcdm_limit", "accelerating_finite"),
    (9, "F09", "A / (D ln(D a) - a)", "646.91", "636.91", 10, "-0.330", "0.746", "0.251", "0.769", "future_then_past_D_ge_crit", "no_lcdm_limit", "accelerating_finite"),
    (10, "F08", "A / (D^3 a - ln a)", "647.15", "638.16", 9, "0.172", "0.730", "0.262", "0.774", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (11, "F11", "A / (a^D - ln(a^D))", "647.38", "637.38", 10, "-0.122", "0.696", "0.285", "0.775", "always_pole_free", "global_boundary_limit", "accelerating_finite"),
    (12, "F12", "A / (D^2)^a", "647.46", "641.46", 6, "-0.010", "0.720", "0.269", "0.775", "always_pole_free", "exact_interior", "big_rip_neg_inf"),
    (13, "F13", "A / (D^a ln(D a) - a)", "647.84", "635.84", 12, "-0.306", "0.763", "0.241", "0.768", "future_then_past_D_gt_1", "no_lcdm_limit", "accelerating_finite"),
    (14, "F14", "A / (D a^D - ln(D a))", "648.88", "636.88", 12, "0.259", "0.769", "0.238", "0.767", "two_sided_future_lo_past_hi", "past_only_boundary_limit", "accelerating_finite"),
    (15, "F15", "A / (D (a^D)^D - ln a)", "649.14", "637.14", 12, "-0.075", "0.736", "0.258", "0.772", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (16, "F08", "A / (D^2 a - ln a)", "649.77", "640.78", 9, "0.175", "0.692", "0.288", "0.773", "future_only_D_le_crit", "no_lcdm_limit", "accelerating_finite"),
    (17, "F12", "A / (D^3)^a", "649.97", "643.97", 6, "-0.006", "0.693", "0.289", "0.781", "always_pole_free", "exact_interior", "big_rip_neg_inf"),
    (18, "F18", "A / (D^2 a^a - ln a)", "650.19", "639.19", 11, "0.068", "0.683", "0.294", "0.774", "future_only_D_le_crit", "no_lcdm_limit", "super_stiff_pos_inf"),
    (19, "F19", "A / (D^3 a - ln(D a))", "650.75", "639.75", 11, "0.150", "0.696", "0.285", "0.772", "future_only_D_le_crit", "past_only_boundary_limit", "accelerating_finite"),
    (20, "F02", "-A / (D (D^2 a - a^a))", "657.09", "644.09", 13, "0.053", "0.690", "0.290", "0.776", "past_and_future_D_gt_1_degen_D_eq_1", "no_lcdm_limit", "super_stiff_pos_inf"),
)

# Independent numerical references per rank:
# rank -> (rho(0.5), w(0.5), rho(2), rho(10), w0, q0, w_inf, w_min_past, w_max_past, gap)
_REF_NUMS: dict[int, tuple[float, float, float, float, float, float, float | None, float | None, float | None, float]] = {
    1: (0.5475028340, -1.3795488417, 0.15876731945619585, 0.0010056843048492333, -0.8182363052, -0.4241979068, 0.0, -1.4107677901, -0.8182363052, 0.3603256589),
    2: (0.6138154481, -1.3344340517, 0.07749488608344272, 1.834176287911832e-11, -2.0 / 3.0, -0.2440000000, None, -1.3735563763, -2.0 / 3.0, 1.0 / 3.0),
    3: (0.5823659527, -1.3405052080, 0.05594856639030285, 1.896135502380532e-19, -2.0 / 3.0, -0.2460000000, None, -1.3958674760, -2.0 / 3.0, 1.0 / 3.0),
    4: (0.6953983594, -1.2813946400, 0.35562189725350357, 0.010410868306050411, -0.9046524358, -0.5028072251, -1.0 / 3.0, -1.2814196249, -0.9046524358, 0.2402171059),
    5: (0.7272220259, -1.1502493304, 1.2459237379230612, 0.4232901450150431, -1.1473694971, -0.7787433045, -2.0 / 3.0, -1.1553137531, -1.0227940101, 0.0),
    6: (0.5902965491, -1.2187477291, 1.9402752150470184, 1.0025818328217586, -1.2909766281, -0.9717133560, -1.0 + (10.0 ** -0.184) / 3.0, -1.2909766281, -1.0241261153, 0.1501503),
    7: (0.6333015000, -1.3466995497, 0.06850370795051543, 1.0000000000046581e-12, -0.6743397262, -0.2495286057, None, -1.3634954299, -0.6743397262, 0.3542102),
    8: (1.6879555500, -0.7937049051, 0.524227889693634, 0.10316781583126632, -0.7111173811, -0.2744068280, -2.0 / 3.0, -1.0699266649, -0.7111173811, 0.1201085530),
    9: (1.1490232554, -0.9908826915, 0.6672949612068062, 0.14608213955945004, -0.8691011420, -0.4764351330, -2.0 / 3.0, -1.0801127481, -0.8691011420, 0.0970227),
    10: (1.4059477571, -0.9085147446, 0.5590539855319859, 0.10754774085701924, -0.7682631663, -0.3504673251, -2.0 / 3.0, -1.0890006531, -0.7682631663, 0.1201085530),
    11: (0.8961388068, -1.0919120763, 0.8588487027931264, 0.2530957817272754, -1.0, -0.5725000000, -1.0 + (10.0 ** -0.122) / 3.0, -1.1172761990, -1.0, 0.0),
    12: (0.9772372210, -1.0076752836, 1.0471285480508996, 1.5135612484362082, -1.0153505673, -0.6133318970, None, -1.0153505673, -1.0000000154, 0.0),
    13: (0.9093389290, -1.1234848421, 0.673202226942163, 0.13484745602303452, -0.9356493285, -0.5652367605, -2.0 / 3.0, -1.1510546599, -0.9356493285, 0.1467057),
    14: (1.9902135611, -1.0345919256, 0.23900918966446252, 0.010526323497996315, -0.3722116714, 0.0745620595, -1.0 + (10.0 ** 0.259) / 3.0, -1.2624723864, -0.3722116714, 0.0),
    15: (0.6963797177, -1.1752797144, 1.2350716458554807, 0.4223356011974866, -1.1601854810, -0.7912864404, -1.0 + (10.0 ** -0.150) / 3.0, -1.1779491490, -1.0241265756, 0.1552793),
    16: (1.2351512090, -0.9780487248, 0.5915820731299424, 0.11146441591413712, -0.8155611974, -0.3710193588, -2.0 / 3.0, -1.1024477179, -0.8155611974, 0.1201085530),
    17: (0.9794899854, -1.0069077553, 1.0423174293933042, 1.4521116175877422, -1.0138155106, -0.5812342420, None, -1.0138155106, -1.0000000138, 0.0),
    18: (0.8237953107, -1.1709787796, 0.2862694025163052, 1.000000000168351e-10, -0.9103796945, -0.4640920965, None, -1.1738136382, -0.9103796945, 0.1483414),
    19: (1.4075494041, -0.9223671210, 0.5378144793955448, 0.09684402681403709, -0.7549014039, -0.3096317556, -2.0 / 3.0, -1.1074459657, -0.7549014039, 0.0),
    20: (-4.0129095014, -3.5632686008, -0.19102655876085203, -2.7643880916420106e-11, -2.0 / 3.0, -0.2100000000, None, None, None, 1.0 / 3.0),
}

_REF_THRESHOLDS: dict[str, float] = {
    "c_star": 1.5632954704291602, "delta_1": 0.12010855296483029,
    "rank1_d_crit": 0.49681506261157293, "rank1_minimax_gap": 0.36032565889449086,
    "rank4_d_crit": 0.4288819424803534, "rank4_minimax_gap": 0.24021710592966058,
    "rank8_d_crit": math.e, "rank10_d_crit": 0.7165313105737893,
    "rank16_d_crit": 0.6065306597126334, "rank8_10_16_minimax_gap": 0.12010855296483029,
    "rank6_d_crit": 0.6065306597126334, "rank15_d_crit": 0.7165313105737893,
    "rank19_d_crit": 0.6065306597126334, "rank7_d_crit": 0.47982916248426993,
    "rank18_d_crit": 0.4714001885846219, "rank9_d_fut_crit": 1.6487212707001282,
    "rank9_13_d_past_crit": 1.7632228343518968, "rank14_d_fut_crit": 0.5109144629637754,
    "rank14_d_past_crit": 2.93017792011624,
}


def _indep_f_complex(rank: int, z: complex, D: float) -> complex:
    """Independent literal complex denominator f(z; D) for all 20 Table 2 models."""
    lz, ld = cmath.log(z), math.log(D)
    dispatch = {
        1: lambda: (D ** 3) * (z ** 3) - lz,
        2: lambda: D * cmath.exp(z * lz) - z,
        3: lambda: D * cmath.exp(cmath.exp(D * lz) * lz) - z,
        4: lambda: (D ** 2) * (z ** 2) - lz,
        5: lambda: D * z - cmath.log(D * z),
        6: lambda: D * cmath.exp(D * lz) - lz,
        7: lambda: (D ** 3) * cmath.exp((z + 2.0) * lz) - lz,
        8: lambda: -(z - D * lz),
        9: lambda: D * cmath.log(D * z) - z,
        10: lambda: (D ** 3) * z - lz,
        11: lambda: cmath.exp(D * lz) - D * lz,
        12: lambda: cmath.exp(2.0 * ld * z),
        13: lambda: cmath.exp(ld * z) * cmath.log(D * z) - z,
        14: lambda: D * cmath.exp(D * lz) - cmath.log(D * z),
        15: lambda: D * cmath.exp((D * D) * lz) - lz,
        16: lambda: (D ** 2) * z - lz,
        17: lambda: cmath.exp(3.0 * ld * z),
        18: lambda: (D ** 2) * cmath.exp(z * lz) - lz,
        19: lambda: (D ** 3) * z - cmath.log(D * z),
        20: lambda: -D * ((D ** 2) * z - cmath.exp(z * lz)),
    }
    return dispatch[rank]()


def _indep_big_rip_gyr(rank: int, D: float, h: float, omega_m: float, n: int = 4000) -> float:
    """Independent flat-FLRW Big Rip quadrature in u = 1/a on (0, 1]."""
    beta, ode, du = (-2.0 if rank == 12 else -3.0) * math.log(D), 1.0 - omega_m, 1.0 / n
    acc = 0.0
    for i in range(n):
        u = (i + 0.5) * du
        expo = beta * (1.0 / u - 1.0)
        if expo <= 700.0:
            acc += 1.0 / (u * math.sqrt(omega_m * (u ** 3) + ode * math.exp(expo)))
    return (acc * du * (3.0856775814913673e22 / (1e5 * 365.25 * 86400.0 * 1e9))) / h


class CosmogenBenchmarkTests(unittest.TestCase):
    def _assert_pole_invariants(self, p: dict[str, object]) -> None:
        self.assertEqual(p["method"], "analytic")
        self.assertEqual(p["past_count"], len(p["past_log10"]))
        self.assertEqual(p["future_count"], len(p["future_log10"]))
        self.assertEqual(len(p["past"]) + p["past_rounded_to_boundary"], p["past_count"])
        self.assertEqual(
            len(p["future"]) + p["future_rounded_to_boundary"] + p["future_overflowed_float64"],
            p["future_count"],
        )
        self.assertTrue(all(0.0 < a < 1.0 for a in p["past"]))
        self.assertTrue(all(a == 1.0 for a in p["present"]))
        self.assertTrue(all(math.isfinite(a) and a > 1.0 for a in p["future"]))

    def test_table2_metadata_expressions_regimes_and_score_audit(self) -> None:
        self.assertEqual(len(cb.TABLE_2), 20)
        for m, ref in zip(cb.TABLE_2, _REF_META):
            actual = (
                m.rank, m.family_id, m.expression, m.score_text, m.chi2_text, m.complexity,
                m.log10_d_text, m.h_text, m.omega_m_text, m.s8_text,
                m.pole_regime, m.lcdm_regime, m.w_inf_regime,
            )
            self.assertEqual(actual, ref, f"Table 2 mismatch at rank {ref[0]}")
        self.assertEqual(
            cb.check_table2_scores(),
            [
                {"rank": 10, "score": "647.15", "chi2_min": "638.16", "complexity": 9, "delta": -0.01, "status": "unresolved_printed_inconsistency"},
                {"rank": 16, "score": "649.77", "chi2_min": "640.78", "complexity": 9, "delta": -0.01, "status": "unresolved_printed_inconsistency"},
            ],
        )

    def test_rho_norm_w_of_a_and_derivatives_all_20_models(self) -> None:
        for m in cb.TABLE_2:
            D = 10.0 ** float(m.log10_d_text)
            r_half, w_half, r2, r10 = _REF_NUMS[m.rank][:4]
            self.assertAlmostEqual(cb.rho_norm(m.rank, 0.5, D), r_half, places=8)
            self.assertAlmostEqual(cb.w_of_a(m.rank, 0.5, D), w_half, places=8)
            self.assertAlmostEqual(cb.rho_norm(m.rank, 1.0, D), 1.0, places=12)
            self.assertLess(abs(cb.rho_norm(m.rank, 2.0, D) - r2) / max(1e-30, abs(r2)), 1e-8)
            self.assertLess(abs(cb.rho_norm(m.rank, 10.0, D) - r10) / max(1e-30, abs(r10)), 1e-8)
            for a in (0.2, 0.7, 1.0, 2.0):
                eps = 1e-7 * a
                fd, ex = (m.f(a + eps, D) - m.f(a - eps, D)) / (2.0 * eps), m.df(a, D)
                self.assertLess(abs(fd - ex) / max(1.0, abs(ex)), 1e-6, f"rank {m.rank} a={a}")
            f1_ref = _indep_f_complex(m.rank, 1.0 + 0j, D).real
            for a_early in (0.01, 0.05):
                rho_ref = f1_ref / _indep_f_complex(m.rank, a_early + 0j, D).real
                self.assertLess(abs(cb.rho_norm(m.rank, a_early, D) - rho_ref) / max(1e-30, abs(rho_ref)), 1e-12)
            for a_fut in (2.0, 5.0):
                h_s = 1e-30 * a_fut
                fz = _indep_f_complex(m.rank, complex(a_fut, h_s), D)
                w_ref = a_fut * (fz.imag / h_s) / (3.0 * fz.real) - 1.0
                self.assertLess(abs(cb.w_of_a(m.rank, a_fut, D) - w_ref) / max(1.0, abs(w_ref)), 1e-12)
        for rank, exp_m in ((12, 2.0), (17, 3.0)):
            D_fit = 10.0 ** float(cb.BY_RANK[rank].log10_d_text)
            for D_val in (D_fit, 0.5, 0.9, 1.1):
                for a_far in (2.0, 20.0, 50.0):
                    r_ref = D_val ** (exp_m * (1.0 - a_far))
                    self.assertLess(abs(cb.rho_norm(rank, a_far, D_val) - r_ref) / abs(r_ref), 1e-12)
        D1_fit = 10.0 ** (-0.130)
        for a_far in (20.0, 50.0):
            r1_ref = (D1_fit ** 3) / ((D1_fit ** 3) * (a_far ** 3) - math.log(a_far))
            self.assertLess(abs(cb.rho_norm(1, a_far, D1_fit) - r1_ref) / abs(r1_ref), 1e-14)

    def test_cosmogen1_anchor_summary(self) -> None:
        c1, D1 = cb.cosmogen1_summary(), 10.0 ** (-0.130)
        a_star = (3.0 * D1 ** 3) ** (-1.0 / 3.0)
        self.assertEqual((c1["rank"], c1["expression"]), (1, "A / (D^3 a^3 - ln a)"))
        for key, exp, pl in (
            ("D", D1, 14), ("D_crit_future_poles", (3.0 * math.e) ** (-1.0 / 3.0), 14),
            ("f_global_min_a", a_star, 12), ("rho_norm_peak_a", a_star, 12),
            ("f_global_min_a", 0.93531862, 6), ("f_global_min_value", 0.40020137, 6),
            ("rho_norm_peak_value", 1.01793825, 6), ("w_min_past_a", 0.61992603, 6),
            ("w_min_past_num", -1.41076781, 6), ("w0", -0.818236, 5), ("q0", -0.424198, 5),
            ("lcdm_minimax_gap_exact", 0.3603256589, 8),
        ):
            self.assertAlmostEqual(c1[key], exp, places=pl, msg=key)
        self.assertAlmostEqual(cb.w_of_a(1, c1["w_min_past_a"], D1), c1["w_min_past_num"], places=12)
        self.assertLess(c1["w_min_past_num"], cb.w_of_a(1, c1["w_min_past_a"] - 1e-4, D1))
        self.assertLess(c1["w_min_past_num"], cb.w_of_a(1, c1["w_min_past_a"] + 1e-4, D1))

    def test_equivalence_classes_reparam_perturbation_and_d1_coincidence(self) -> None:
        eq = cb.verify_equivalence_classes()
        self.assertEqual((eq["total_models"], eq["distinct_families"], eq["duplicate_count"]), (20, 16, 4))
        self.assertEqual(eq["conjectures_json_variant_of"], {"10": "cosmogen-8", "16": "cosmogen-8", "17": "cosmogen-12", "20": "cosmogen-2"})
        self.assertEqual(eq["multi_row_classes"], {"F02": [2, 20], "F08": [8, 10, 16], "F12": [12, 17]})
        self.assertLess(eq["max_duplicate_rho_diff"], 1e-13)
        self.assertEqual(eq["canonical_pairs_checked"], 120)
        self.assertGreater(eq["min_fixed_param_w_separation"], 5e-3)
        probe_a = (0.15, 0.4, 0.7, 1.0, 1.8)
        dup_specs = (
            (8, 10, lambda d: d ** (-1.0 / 3.0)), (8, 16, lambda d: d ** (-0.5)),
            (2, 20, lambda d: d ** (-0.5)), (12, 17, lambda d: d ** (2.0 / 3.0)),
        )
        for (r1, r2, phi), chk in zip(dup_specs, eq["duplicate_checks"]):
            self.assertEqual((chk["rep"], chk["dup"]), (r1, r2))
            r_diff = max(abs(cb.rho_norm(r1, a, d) - cb.rho_norm(r2, a, phi(d))) for d in (0.45, 0.75, 1.35) for a in probe_a)
            w_diff = max(abs(cb.w_of_a(r1, a, d) - cb.w_of_a(r2, a, phi(d))) for d in (0.45, 0.75, 1.35) for a in probe_a)
            self.assertLess(r_diff, 1e-13)
            self.assertLess(w_diff, 1e-13)
            self.assertAlmostEqual(chk["max_rho_diff"], r_diff, places=15)
            self.assertGreater(max(abs(cb.rho_norm(r1, a, 0.75) - cb.rho_norm(r2, a, phi(0.75) * 1.15)) for a in probe_a), 1e-2)
            self.assertGreater(max(abs(cb.w_of_a(r1, a, 0.75) - cb.w_of_a(r2, a, phi(0.75) * 1.15)) for a in probe_a), 1e-2)
        orig_rho = cb.rho_norm
        for target_dup in (10, 16, 20, 17):
            with mock.patch.object(cb, "rho_norm", side_effect=lambda r, a, d, _t=target_dup: orig_rho(r, a, d) + (0.25 if r == _t else 0.0)):
                pert = cb.verify_equivalence_classes()
            by_dup = {c["dup"]: c["max_rho_diff"] for c in pert["duplicate_checks"]}
            self.assertGreater(by_dup[target_dup], 0.2)
            self.assertTrue(all(v < 1e-13 for k, v in by_dup.items() if k != target_dup))
        for a in (0.2, 0.5, 0.8, 1.5):
            r5 = cb.rho_norm(5, a, 1.0)
            self.assertAlmostEqual(r5, cb.rho_norm(14, a, 1.0), places=14)
            self.assertAlmostEqual(r5, cb.rho_norm(11, a, 1.0), places=14)

    def test_fitted_evaluation_rank20_rank14_big_rip_and_cli_parity(self) -> None:
        th = cb.exact_thresholds()
        self.assertEqual(set(th.keys()), set(_REF_THRESHOLDS.keys()))
        for k, v in _REF_THRESHOLDS.items():
            self.assertAlmostEqual(th[k], v, places=13, msg=k)

        # Rank 20 poles & §4.1.3 pre-test behavior
        r20 = cb.evaluate_model(20)
        self.assertLess(abs(r20["past_poles"][0] - 0.568211066652), 1e-9)
        self.assertLess(abs(r20["future_poles"][0] - 1.553815552638), 1e-9)
        self.assertEqual(cb.find_poles(20, 0.05)["past"], [])
        self.assertEqual(cb.find_poles(20, 0.95)["past"], [])
        p1000 = cb.find_poles(20, 1000.0)
        self.assertAlmostEqual(p1000["past"][0], 9.99986185e-7, places=12)
        self.assertLess(p1000["past"][0], 1e-5)

        # Big Rip quadrature (fitted, custom D/h/omega_m, extreme h=1e304, inverse-h scaling)
        rip12, rip17 = cb.big_rip_time_gyr(12), cb.big_rip_time_gyr(17)
        self.assertAlmostEqual(rip12, 51.452703, places=5)
        self.assertAlmostEqual(rip17, 55.754416, places=5)
        self.assertAlmostEqual(cb.big_rip_time_gyr(12, D=0.5), 11.565700, places=5)
        self.assertAlmostEqual(cb.big_rip_time_gyr(17, D=0.5), 9.276975, places=5)
        self.assertAlmostEqual(cb.big_rip_time_gyr(12, D=0.5, h=0.7, omega_m=0.3), 12.087567, places=5)
        for rk, rip_fit, h_fit in ((12, rip12, 0.720), (17, rip17, 0.693)):
            d_rk = 10.0 ** float(cb.BY_RANK[rk].log10_d_text)
            om_fit = float(cb.BY_RANK[rk].omega_m_text)
            for kwargs, d_u, h_u, om_u in (
                ({"omega_m": 0.25}, d_rk, h_fit, 0.25),
                ({"h": 1e304}, d_rk, 1e304, om_fit),
                ({"D": 0.5, "h": 0.7, "omega_m": 0.3}, 0.5, 0.7, 0.3),
            ):
                got, ref = cb.big_rip_time_gyr(rk, **kwargs), _indep_big_rip_gyr(rk, d_u, h_u, om_u)
                self.assertGreater(got, 0.0)
                self.assertLess(abs(got - ref) / ref, 1e-6)
            self.assertAlmostEqual(cb.big_rip_time_gyr(rk, h=0.8) / rip_fit, h_fit / 0.8, places=12)
        self.assertIsNone(cb.big_rip_time_gyr(12, D=1.0))
        self.assertIsNone(cb.big_rip_time_gyr(12, D=1.1))
        self.assertIsNone(cb.big_rip_time_gyr(1))

        # CLI --json parity & full 20-model report verification
        direct = cb.run_benchmark()
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cb.main(["--json"]), 0)
        cli_data = json.loads(buf.getvalue())
        self.assertEqual(cli_data, direct)
        self.assertTrue(json.dumps(cli_data, allow_nan=False))

        f1_s, f2_s = set(range(1, 20)), set(range(1, 21)) - {14}
        f3_s, f4_s, f5_s = {5, 6, 8, 9, 10, 11, 13, 14, 15, 16, 19}, {5, 11, 12, 14, 17, 19}, {5, 11, 12, 17}
        phantom_s = {1, 2, 3, 4, 7, 8, 9, 10, 13, 14, 16, 18, 19}
        for row, meta in zip(cli_data["models"], _REF_META):
            rk = meta[0]
            _, _, _, _, w0, q0, winf, wmin, wmax, gap = _REF_NUMS[rk]
            self.assertEqual((row["rank"], row["family_id"], row["expression"], row["complexity"]), (rk, meta[1], meta[2], meta[5]))
            self.assertEqual((row["pole_regime"], row["lcdm_regime"], row["w_inf_regime"]), (meta[10], meta[11], meta[12]))
            self.assertAlmostEqual(row["w0"], w0, places=8)
            self.assertAlmostEqual(row["q0"], q0, places=8)
            self.assertAlmostEqual(row["lcdm_minimax_gap"], gap, places=8 if rk in cb.EXACT_LCDM_GAP_RANKS else 7)
            if winf is None:
                self.assertIsNone(row["w_inf_value"])
            else:
                self.assertAlmostEqual(row["w_inf_value"], winf, places=10)
            if rk == 20:
                self.assertIsNone(row["w_min_sampled_past"])
                self.assertFalse(row["w_inf_continuous_from_today"])
            else:
                self.assertAlmostEqual(row["w_min_sampled_past"], wmin, places=6)
                self.assertAlmostEqual(row["w_max_sampled_past"], wmax, places=6)
                self.assertEqual((row["past_poles"], row["future_poles"]), ([], []))
            self.assertIs(row["pass_F1_past_regular_pos_rho"], rk in f1_s)
            self.assertIs(row["pass_F2_accel_today"], rk in f2_s)
            self.assertIs(row["pass_F3_selected_future_asymptote"], rk in f3_s)
            self.assertIs(row["pass_F4_lcdm_limit_past"], rk in f4_s)
            self.assertIs(row["pass_F5_globally_pole_free_all_D"], rk in f5_s)
            self.assertIs(row["smooth_phantom_crossing_past"], rk in phantom_s)
        rr = cli_data["background_selection_cascade"]
        self.assertEqual(rr["F1_past_regular_pos_rho"], list(range(1, 20)))
        self.assertEqual(rr["F2_plus_accel_today_q0_lt_0"], [r for r in range(1, 20) if r != 14])
        self.assertEqual(rr["F3_plus_selected_future_asymptote"], [5, 6, 8, 9, 10, 11, 13, 15, 16, 19])
        self.assertEqual(rr["F4_plus_lcdm_limit_past"], [5, 11, 19])
        self.assertEqual(rr["F5_plus_globally_pole_free_all_D"], [5, 11])

        # Default text CLI column parity
        tbuf = io.StringIO()
        with redirect_stdout(tbuf):
            self.assertEqual(cb.main([]), 0)
        out = tbuf.getvalue()
        self.assertIn("F1=19 -> F2=18 -> F3=10 -> F4=3 -> F5=2 [5, 11]", out)
        row_re = re.compile(
            r"^R(\d{2})\s+\[(F\d{2})\]\s+(.+?)\s+w0=([+-]\d+\.\d{4})\s+q0=([+-]\d+\.\d{4})\s+"
            r"gap=(\d+\.\d{6})\((exact|num)\s*\)\s+past_pole=(\S+)\s+(\S+)$"
        )
        parsed = {int(m.group(1)): m.groups()[1:] for ln in out.splitlines() if (m := row_re.match(ln.strip()))}
        self.assertEqual(set(parsed.keys()), set(range(1, 21)))
        for meta in _REF_META:
            rk = meta[0]
            _, _, _, _, w0, q0, _, _, _, gap = _REF_NUMS[rk]
            fam, expr, w0_s, q0_s, gap_s, tag_s, pole_s, winf_s = parsed[rk]
            self.assertEqual((fam, expr.strip(), w0_s, q0_s, gap_s, tag_s, pole_s, winf_s), (
                meta[1], meta[2], f"{w0:+.4f}", f"{q0:+.4f}", f"{gap:.6f}",
                "exact" if rk in cb.EXACT_LCDM_GAP_RANKS else "num",
                "0.5682" if rk == 20 else "-", meta[12],
            ))

    def test_synthetic_cascade_stage_dependencies(self) -> None:
        # Inject synthetic records isolating every sequential dependency F1 -> F2 -> F3 -> F4 -> F5.
        # Record 101 specifically passes F1, F2, F3, and F5 while FAILING F4, killing F5 dependency f4 -> f3.
        def _rec(rk: int, f1: bool, f2: bool, f3: bool, f4: bool, f5: bool) -> dict[str, object]:
            return {
                "rank": rk,
                "pass_F1_past_regular_pos_rho": f1,
                "pass_F2_accel_today": f2,
                "pass_F3_selected_future_asymptote": f3,
                "pass_F4_lcdm_limit_past": f4,
                "pass_F5_globally_pole_free_all_D": f5,
            }

        records = [
            _rec(101, True, True, True, False, True),   # fails F4 only -> MUST be excluded from F4 and F5
            _rec(102, True, True, False, True, True),   # fails F3 only -> excluded from F3..F5
            _rec(103, True, False, True, True, True),   # fails F2 only -> excluded from F2..F5
            _rec(104, False, True, True, True, True),   # fails F1 only -> excluded from all stages
            _rec(105, True, True, True, True, False),   # fails F5 only -> passes F1..F4, excluded from F5
            _rec(106, True, True, True, True, True),    # passes all stages
        ]
        res = cb.evaluate_cascade(records)
        self.assertEqual(res["F1_past_regular_pos_rho"], [101, 102, 103, 105, 106])
        self.assertEqual(res["F2_plus_accel_today_q0_lt_0"], [101, 102, 105, 106])
        self.assertEqual(res["F3_plus_selected_future_asymptote"], [101, 105, 106])
        self.assertEqual(res["F4_plus_lcdm_limit_past"], [105, 106])
        self.assertEqual(res["F5_plus_globally_pole_free_all_D"], [106])
        self.assertNotIn(101, res["F5_plus_globally_pole_free_all_D"])

    def test_find_poles_representable_extreme_and_rounded_boundary(self) -> None:
        # Independent 80-digit Decimal reference for Rank 1 at D = 1e-307 (a_+ in [8e307, 1.7e308])
        with localcontext() as ctx:
            ctx.prec = 80
            one, three, ln10 = Decimal(1), Decimal(3), Decimal(10).ln()
            r = -(one + three.ln() + three * Decimal.from_float(1e-307).ln())
            u = one + r + (one + r).ln()
            for _ in range(30):
                u -= (u - one - u.ln() - r) / (one - one / u)
            x_ref = u / three
            a_ref, l10_ref = float(x_ref.exp()), float(x_ref / ln10)

        # Reproducer 1: windowed query must return representable binary64 root beyond exp(709)
        p_win = cb.find_poles(1, 1e-307, a_lo=8e307, a_hi=1.7e308)
        self._assert_pole_invariants(p_win)
        self.assertEqual((p_win["past"], p_win["present"], p_win["future_count"]), ([], [], 1))
        self.assertEqual((p_win["future_rounded_to_boundary"], p_win["future_overflowed_float64"]), (0, 0))
        self.assertEqual(len(p_win["future"]), 1)
        self.assertLess(abs(p_win["future"][0] - a_ref) / a_ref, 1e-12)
        self.assertAlmostEqual(p_win["future_log10"][0], l10_ref, places=10)

        # Reproducer 2: unrestricted query must NOT emit 1.0 in future, must report a_+, and disclose both roots
        p_all = cb.find_poles(1, 1e-307)
        self._assert_pole_invariants(p_all)
        self.assertNotIn(1.0, p_all["future"])
        self.assertEqual(len(p_all["future"]), 1)
        self.assertLess(abs(p_all["future"][0] - a_ref) / a_ref, 1e-12)
        self.assertEqual(p_all["future_count"], 2)
        self.assertEqual(len(p_all["future_log10"]), 2)
        self.assertAlmostEqual(p_all["future_log10"][1], l10_ref, places=10)
        self.assertEqual((p_all["future_rounded_to_boundary"], p_all["future_overflowed_float64"]), (1, 0))

        # Window near 1.0 for (1, 1e-307): root at 1 + 1e-921 is inside [1.0, 2.0] but outside [nextafter(1,2), 2.0]
        p_near1 = cb.find_poles(1, 1e-307, a_lo=1.0, a_hi=2.0)
        self._assert_pole_invariants(p_near1)
        self.assertEqual((p_near1["future"], p_near1["future_count"], p_near1["future_rounded_to_boundary"]), ([], 1, 1))
        self.assertEqual(cb.find_poles(1, 1e-307, a_lo=math.nextafter(1.0, 2.0), a_hi=2.0)["future_count"], 0)

        # Additional boundary-rounding / subnormal / overflow representability regressions
        p1_110 = cb.find_poles(1, 1e-110)
        self._assert_pole_invariants(p1_110)
        self.assertEqual((len(p1_110["future"]), p1_110["future_count"], p1_110["future_rounded_to_boundary"]), (1, 2, 1))
        self.assertLess(abs(3.0 * math.log(1e-110) + 3.0 * (p1_110["future_log10"][1] * math.log(10.0)) - math.log(p1_110["future_log10"][1] * math.log(10.0))), 3e-13)

        p15_170 = cb.find_poles(15, 1e-170)
        self._assert_pole_invariants(p15_170)
        self.assertEqual((p15_170["future"], p15_170["future_count"], p15_170["future_rounded_to_boundary"], p15_170["future_overflowed_float64"]), ([], 2, 1, 1))
        self.assertLess(abs(p15_170["future_log10"][0] / (1e-170 / math.log(10.0)) - 1.0), 1e-12)
        self.assertTrue(math.isinf(p15_170["future_log10"][1]) and p15_170["future_log10"][1] > 0.0)

        p9_huge = cb.find_poles(9, 1e308)
        self._assert_pole_invariants(p9_huge)
        self.assertEqual((p9_huge["past"], p9_huge["past_count"], p9_huge["future"], p9_huge["future_overflowed_float64"]), ([1e-308], 1, [], 1))

        p20_huge = cb.find_poles(20, 1e200)
        self._assert_pole_invariants(p20_huge)
        self.assertEqual((p20_huge["past"], p20_huge["past_count"], p20_huge["past_rounded_to_boundary"], len(p20_huge["future"])), ([], 1, 1, 1))

    def test_lcdm_minimax_gaps_and_witnesses(self) -> None:
        th = cb.exact_thresholds()
        self.assertAlmostEqual(cb.compute_lcdm_minimax_gap(1), 0.3603256589, places=8)
        self.assertAlmostEqual(cb.compute_lcdm_minimax_gap(4), 2.0 * th["delta_1"], places=12)
        for rk in (8, 10, 16):
            self.assertAlmostEqual(cb.compute_lcdm_minimax_gap(rk), th["delta_1"], places=12)
        witness_grid = [10.0 ** (-8.0 + 8.0 * i / 800) for i in range(801)]
        for rk, d_wit in ((2, 4.0), (3, 4.0), (20, 0.5)):
            self.assertAlmostEqual(cb.compute_lcdm_minimax_gap(rk), 1.0 / 3.0, places=12)
            self.assertEqual(cb.lcdm_gap_method(rk), "analytic")
            self.assertEqual(cb.find_poles(rk, d_wit)["past"], [])
            self.assertAlmostEqual(max(abs(cb.w_of_a(rk, a, d_wit) + 1.0) for a in witness_grid), 1.0 / 3.0, places=12)
        self.assertEqual([m.rank for m in cb.TABLE_2 if cb.compute_lcdm_minimax_gap(m.rank) == 0.0], [5, 11, 12, 14, 17, 19])
        for rk in (6, 7, 9, 13, 15, 18):
            self.assertEqual(cb.lcdm_gap_method(rk), "numerical_estimate")
            self.assertAlmostEqual(cb.compute_lcdm_minimax_gap(rk), _REF_NUMS[rk][9], places=7)
        for rk, d_lim, ref_tag in ((6, 1.0, "-0.1397"), (9, 1.0, "-0.1397"), (13, 1.0, "-0.1397"), (15, 1.0, "-0.1397"), (18, 1.0, "-0.2122"), (7, 3.0 ** (-1.0 / 3.0), "-0.3870")):
            self.assertAlmostEqual(cb.w_of_a(rk, 1.0, d_lim) + 1.0, 0.0, places=12)
            self.assertEqual(f"{cb.w_of_a(rk, 0.5, d_lim) + 1.0:.4f}", ref_tag)
        D15 = 10.0 ** (-0.075)
        self.assertAlmostEqual(cb.w_of_a(15, 1e10, D15), (D15 * D15) / 3.0 - 1.0, places=5)

    def test_pole_taxonomy_thresholds_and_extreme_log10(self) -> None:
        ln10 = math.log(10.0)
        # D = 0.05 roots for R6, R14, R15 + p-family residuals < 1e-12
        for rk, e0, e1_div, scale in ((6, 1.051403009, 1.550520965, 1e70), (14, 21.199571938, 1.010381245, 1e70)):
            p = cb.find_poles(rk, 0.05)
            self._assert_pole_invariants(p)
            self.assertAlmostEqual(p["future"][0], e0, places=8)
            self.assertAlmostEqual(p["future"][1] / scale, e1_div, places=7)
        p15 = cb.find_poles(15, 0.05)
        self._assert_pole_invariants(p15)
        self.assertEqual((len(p15["future"]), len(p15["future_log10"]), p15["future_overflowed_float64"]), (1, 2, 1))
        self.assertAlmostEqual(p15["future"][0], 1.051277668, places=8)
        self.assertAlmostEqual(p15["future_log10"][1], 1984.345160, places=5)
        for rk, dv in ((1, 0.3), (4, 0.25), (6, 0.05), (8, 5.0), (10, 0.4), (15, 0.4), (16, 0.3)):
            p_res = cb.find_poles(rk, dv)
            p_exp, k_val = cb._p_family_params(rk, dv)  # type: ignore[misc]
            self.assertEqual(len(p_res["future"]), 2)
            for ar in p_res["future"]:
                xr = math.log(ar)
                self.assertLess(abs(math.log(k_val) + p_exp * xr - math.log(xr)), 1e-12)
                self.assertLess(abs(cb.BY_RANK[rk].f(ar, dv)) / max(1.0, abs(xr)), 1e-12)

        # Full 1-ULP exact-Decimal critical boundary sweep across ALL 13 transcendental thresholds
        crits = cb._exact_critical_decimals()
        crit_cases = (
            (1, "rank1_d_crit", True, "future", math.e ** (1.0 / 3.0)),
            (4, "rank4_d_crit", True, "future", math.e ** 0.5),
            (6, "rank6_d_crit", True, "future", math.e ** (1.0 / float(crits["rank6_d_crit"]))),
            (7, "rank7_d_crit", True, "future", float(crits["a7"])),
            (8, "rank8_d_crit", False, "future", math.e),
            (9, "rank9_d_fut_crit", False, "future", math.e ** 0.5),
            (10, "rank10_d_crit", True, "future", math.e),
            (14, "rank14_d_fut_crit", True, "future", math.exp(1.0 / float(crits["rank14_d_fut_crit"]) - math.log(float(crits["rank14_d_fut_crit"])))),
            (14, "rank14_d_past_crit", False, "past", math.exp(1.0 / float(crits["rank14_d_past_crit"]) - math.log(float(crits["rank14_d_past_crit"])))),
            (15, "rank15_d_crit", True, "future", math.exp(1.0 / (float(crits["rank15_d_crit"]) ** 2))),
            (16, "rank16_d_crit", True, "future", math.e),
            (18, "rank18_d_crit", True, "future", float(crits["a18"])),
            (19, "rank19_d_crit", True, "future", math.e ** 1.5),
        )
        for rk, key, poles_below, bucket, a_star in crit_cases:
            dc_dec = crits[key]
            dc_f = float(dc_dec)
            d_lo, d_hi = (dc_f, math.nextafter(dc_f, math.inf)) if Decimal.from_float(dc_f) < dc_dec else (math.nextafter(dc_f, -math.inf), dc_f)
            p_two = cb.find_poles(rk, d_lo if poles_below else d_hi)
            p_zero = cb.find_poles(rk, d_hi if poles_below else d_lo)
            self._assert_pole_invariants(p_two)
            self._assert_pole_invariants(p_zero)
            self.assertEqual((len(p_two[bucket]), p_two["double_poles"]), (2, []), f"R{rk} {key}")
            self.assertLess(p_two[bucket][0], a_star)
            self.assertGreater(p_two[bucket][1], a_star)
            self.assertEqual((p_zero[bucket], p_zero["double_poles"]), ([], []), f"R{rk} {key}")

        # Independent hardcoded Rank 6 threshold e^(-1/2) = 0.6065306597126334...
        self.assertEqual(len(cb.find_poles(6, 0.6065306597126333)["future"]), 2)
        self.assertEqual(cb.find_poles(6, 0.6065306597126334)["future"], [])

        # Rank 9 regimes, Rank 7/18 close simple roots, R3/R13 analytic checks, R12/R17/R13 pole-free
        self.assertEqual(len(cb.find_poles(9, 1.7)["future"]), 2)
        for D9, ep, ef in ((2.0, 0.714805912, 4.306584728), (2.5, 0.485792481, 7.239663726)):
            p9 = cb.find_poles(9, D9)
            self.assertAlmostEqual(p9["past"][0], ep, places=8)
            self.assertAlmostEqual(p9["future"][0], ef, places=8)
        for rk, dc_close, a1, a2 in ((7, 0.479829162436287, 1.3131256, 1.3131415), (18, 0.471400188537482, 1.5591231, 1.5591440)):
            pc = cb.find_poles(rk, dc_close)
            self.assertAlmostEqual(pc["future"][0], a1, places=6)
            self.assertAlmostEqual(pc["future"][1], a2, places=6)
        for rk, d_tiny in ((1, 9e-5), (7, 9e-5), (8, 1e12), (10, 9e-5), (16, 9e-7)):
            pt = cb.find_poles(rk, d_tiny)
            self.assertEqual((pt["past"], len(pt["future"])), ([], 2))
        for rk, dv in ((12, 1e-8), (17, 1e-8), (13, 1e-6), (13, 1.0), (3, 1.2)):
            p0 = cb.find_poles(rk, dv)
            self._assert_pole_invariants(p0)
            self.assertEqual((p0["past_count"], p0["present"], p0["future_count"]), (0, [], 0))
        p3_half = cb.find_poles(3, 0.5)
        self.assertAlmostEqual(p3_half["past"][0], 0.25, places=10)
        self.assertAlmostEqual(p3_half["future"][0], 2.799787967, places=8)
        p3_tiny = cb.find_poles(3, 1e-100)
        self._assert_pole_invariants(p3_tiny)
        self.assertTrue(p3_tiny["past_log10"][0] < -1e50 and p3_tiny["future_log10"][0] > 1e50)
        self.assertAlmostEqual(cb.find_poles(13, 1.5)["future"][0], 1.512299679, places=8)
        self.assertAlmostEqual(cb.find_poles(13, 2.5)["past"][0], 0.559168561, places=8)

        # Rank 14 large D = 1e15 & extreme log10(a) representability (R6, R14, R15, R7, R18)
        p14_big = cb.find_poles(14, 1e15)
        self.assertEqual((len(p14_big["past"]), p14_big["future"]), (2, []))
        self.assertAlmostEqual(p14_big["past"][0] * 1e15, 1.0, places=12)
        self.assertAlmostEqual(p14_big["past"][1], 0.9999999999999690, places=15)
        for rk, dv, exp_l10 in ((6, 5e-306, 1.2275045375811403e308), (14, 5e-306, 1.2275045375811403e308), (15, 2e-153, 1.1528073560802238e308)):
            p = cb.find_poles(rk, dv)
            self._assert_pole_invariants(p)
            self.assertLess(abs(p["future_log10"][1] - exp_l10) / exp_l10, 1e-14)
        for rk, dv in ((6, 3e-306), (14, 3e-306), (15, 1e-153)):
            self.assertTrue(math.isinf(cb.find_poles(rk, dv)["future_log10"][1]))
        for rk, dv, exp_x1 in ((7, 1e-18, 1e-54), (18, 1e-32, 1e-64)):
            px = cb.find_poles(rk, dv)
            self._assert_pole_invariants(px)
            self.assertLess(abs(px["future_log10"][0] / (exp_x1 / ln10) - 1.0), 5e-14)
            x2 = px["future_log10"][1] * ln10
            c_t = 2.0 if rk == 7 else 0.0
            res = (3.0 if rk == 7 else 2.0) * math.log(dv) + (math.exp(x2) + c_t) * x2 - math.log(x2)
            self.assertLess(abs(res) / (math.exp(x2) * x2), 1e-14)

        # Past-pole log10 & F02 future-root residual accuracy < 1e-12
        for rk, dv in ((20, 10.0 ** 0.053), (20, 1000.0), (2, 0.5), (3, 0.5), (9, 2.0), (13, 2.5), (14, 3.5)):
            pp = cb.find_poles(rk, dv)
            self.assertGreater(len(pp["past"]), 0)
            for ar, l10 in zip(pp["past"], pp["past_log10"]):
                self.assertLess(abs(10.0 ** l10 - ar), 1e-12)
                m = cb.BY_RANK[rk]
                self.assertLess(abs(m.f(ar, dv)) / max(1.0, abs(dv), abs(m.df(ar, dv) * ar)), 1e-12)

    def test_pole_window_boundaries_and_exact_endpoints(self) -> None:
        self.assertEqual(cb.find_poles(3, 0.5, a_lo=4, a_hi=6)["future"], [])
        self.assertEqual(cb.find_poles(3, 0.25, a_lo=math.nextafter(0.0625, 0.0), a_hi=1.0)["past"], [0.0625])
        self.assertEqual(cb.find_poles(3, 0.95, a_lo=0.7818691389580819, a_hi=0.781869138958082)["past"], [0.7818691389580819])
        p14_c = cb.find_poles(14, 1000.0, a_hi=0.001)
        self.assertEqual(p14_c["past"], [0.001])

        # Exact integer/rational endpoints & 1-ULP exclusion
        for rk, dv, a_ex in ((3, 0.5, 0.25), (20, 25.0, 5.0), (2, 0.5, 2.0), (20, 3.0, 3.0)):
            bkt = "past" if a_ex < 1.0 else "future"
            self.assertEqual(cb.find_poles(rk, dv, a_lo=a_ex, a_hi=a_ex + 1.0)[bkt], [a_ex])
            self.assertEqual(cb.find_poles(rk, dv, a_lo=a_ex * 0.5, a_hi=a_ex)[bkt], [a_ex])
            self.assertEqual(cb.find_poles(rk, dv, a_lo=a_ex * 0.5, a_hi=math.nextafter(a_ex, 0.0))[bkt], [])
            self.assertEqual(cb.find_poles(rk, dv, a_lo=math.nextafter(a_ex, math.inf), a_hi=a_ex + 1.0)[bkt], [])

        # Transcendental 1-ULP bracketing (R3, R13, R1)
        r3_f = cb.find_poles(3, 0.5)["future"][0]
        self.assertEqual(cb.find_poles(3, 0.5, a_hi=r3_f)["future"], [])
        self.assertEqual(len(cb.find_poles(3, 0.5, a_hi=math.nextafter(r3_f, math.inf))["future"]), 1)
        r13_p = cb.find_poles(13, 2.5)["past"][0]
        self.assertEqual(cb.find_poles(13, 2.5, a_hi=r13_p)["past"], [])
        self.assertEqual(len(cb.find_poles(13, 2.5, a_hi=math.nextafter(r13_p, math.inf))["past"]), 1)
        r1_f = cb.find_poles(1, 0.3)["future"][0]
        self.assertEqual(cb.find_poles(1, 0.3, a_hi=r1_f)["future"], [r1_f])
        self.assertEqual(cb.find_poles(1, 0.3, a_hi=math.nextafter(r1_f, -math.inf))["future"], [])
        for d_tiny in (1e-6, 1e-110):
            self.assertEqual(cb.find_poles(1, d_tiny, a_hi=1.0)["future_count"], 0)

        # Analytic D*a <= 1 boundary guards for R14, R9, and extreme R13 unique-root windows
        for d_p2 in (64.0, 256.0, 512.0):
            inv_d = 1.0 / d_p2
            self.assertEqual(cb.find_poles(14, d_p2, a_lo=0.001, a_hi=inv_d)["past"], [])
            self.assertEqual(len(cb.find_poles(14, d_p2, a_lo=inv_d, a_hi=0.5)["past"]), 1)
            self.assertEqual(cb.find_poles(14, d_p2, a_lo=math.nextafter(inv_d, 1.0), a_hi=0.5)["past"], [])
        self.assertEqual(cb.find_poles(9, 2.0 ** 128, a_hi=2.0 ** -128)["past"], [])
        self.assertEqual(len(cb.find_poles(9, 2.0 ** 128, a_lo=2.0 ** -128, a_hi=math.nextafter(2.0 ** -128, 1.0))["past"]), 1)
        for exp_p in (54, 240):
            d_b, inv_d, hi_d = 2.0 ** exp_p, 2.0 ** -exp_p, 2.0 ** -(exp_p - 1)
            self.assertEqual(cb.find_poles(13, d_b, a_lo=inv_d, a_hi=hi_d, steps=1)["past"], [inv_d])
            self.assertEqual(cb.find_poles(13, d_b)["past"], [inv_d])
            self.assertEqual(cb.find_poles(13, d_b, a_lo=math.nextafter(inv_d, 1.0), a_hi=hi_d)["past"], [])
            self.assertEqual(cb.find_poles(13, d_b, a_lo=0.5 * inv_d, a_hi=inv_d)["past"], [])
        self.assertEqual(cb.find_poles(13, 1e308)["past"], [1e-308])
        self.assertGreater(cb.find_poles(13, math.nextafter(1.0, 2.0))["future"][0], 1e17)
        self.assertAlmostEqual(cb.find_poles(13, 10.0, a_hi=0.10884046183343737)["past"][0], 0.10884046183343736, places=15)
        self.assertAlmostEqual(cb.find_poles(13, 1.01, a_hi=427.6468687794729)["future"][0], 427.64686877947287, places=12)

        for kwargs in (
            {"a_lo": 6.0, "a_hi": 4.0}, {"a_lo": 4.0, "a_hi": 4.0}, {"a_lo": 0.0, "a_hi": 2.0},
            {"a_lo": float("nan"), "a_hi": 2.0}, {"a_lo": 1.0, "a_hi": float("inf")}, {"steps": 0}, {"steps": True},
        ):
            with self.assertRaises(ValueError):
                cb.find_poles(3, 0.5, **kwargs)  # type: ignore[arg-type]

    def test_density_overflow_equality_and_neighbors(self) -> None:
        # D^(2(1-a)) at D=1/2 and a=513 is 2^1024, outside binary64.
        below = math.nextafter(513., 0.)
        self.assertEqual(cb.rho_norm(12, below, 0.5), math.exp2(2 * (below - 1)))
        for a in (513., math.nextafter(513., math.inf)):
            with self.assertRaises(OverflowError):
                cb.rho_norm(12, a, 0.5)

    def test_validation_degeneracy_decimal_and_asymptotic_guards(self) -> None:
        # Input validation
        for bad_rank in (0, 21, -1, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                cb.get_model(bad_rank)  # type: ignore[arg-type]
        for bad_v in (0.0, -1.0, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                cb.w_of_a(1, bad_v, 1.0)
            with self.assertRaises(ValueError):
                cb.rho_norm(1, 1.0, bad_v)
        for bad_om in (0.0, 1.0, -0.1, 1.2, float("nan"), True):
            with self.assertRaises(ValueError):
                cb.q0_flat_flrw(-1.0, bad_om)

        # Degeneracy at D == 1 (R2, R3, R20) vs regular neighbors; near-Omega (R9, R13)
        for rk in (2, 3, 20):
            with self.assertRaisesRegex(ValueError, "degenerate normalization"):
                cb.rho_norm(rk, 0.5, 1.0)
            with self.assertRaisesRegex(ValueError, "degenerate normalization"):
                cb.w_of_a(rk, 1.0, 1.0)
            p_deg = cb.find_poles(rk, 1.0)
            self.assertEqual((p_deg["past"], p_deg["present"], p_deg["future"], p_deg["double_poles"]), ([], [1.0], [], [1.0]))
        self.assertEqual(cb.find_poles(3, 1.0, a_lo=0.99999999, a_hi=1.00000001)["double_poles"], [1.0])
        for d_n1 in (1.0 + 1e-15, 1.0 - 1e-15):
            self.assertEqual(cb.find_poles(3, d_n1, a_lo=0.99999999, a_hi=1.00000001)["present"], [])
        self.assertEqual(len(cb.find_poles(2, 1.0 - 5e-13)["past"]), 1)
        self.assertEqual(cb.find_poles(2, 1.0 + 4e-14)["past"], [])

        dc_om = cb.exact_thresholds()["rank9_13_d_past_crit"]
        for rk in (9, 13):
            self.assertEqual(cb.rho_norm(rk, 1.0, 1.7632228343518963), 1.0)
            self.assertLess(cb.w_of_a(rk, 1.0, 1.7632228343518963), 0.0)
            self.assertGreater(cb.w_of_a(rk, 1.0, dc_om), 0.0)
            self.assertEqual(cb.find_poles(rk, 1.7632228343518963)["past"], [])
            self.assertEqual(cb.find_poles(rk, dc_om)["past_count"], 1)
        self.assertAlmostEqual(cb.rho_norm(9, 0.9999999999999994, 1.763222834351897), -33.116991469174195, places=10)
        self.assertAlmostEqual(cb.w_of_a(9, 0.9999999999999994, 1.763222834351897) / (-2.0486569342343376e16), 1.0, places=10)

        # Exact integer/dyadic poles & adjacent 1-ULP neighbors
        for rk, a_v, d_v in ((2, 2.0, 0.5), (20, 3.0, 3.0), (20, 4.0, 8.0), (2, 4.0, 1.0 / 64.0), (3, 0.25, 0.5), (3, 0.0625, 0.25)):
            with self.assertRaises(ZeroDivisionError):
                cb.rho_norm(rk, a_v, d_v)
            with self.assertRaises(ZeroDivisionError):
                cb.w_of_a(rk, a_v, d_v)
        self.assertAlmostEqual(cb.rho_norm(3, math.nextafter(0.0625, 0.0), 0.25) / cb.rho_norm(3, math.nextafter(0.0625, 1.0), 0.25), -2.0, places=10)
        self.assertLess(abs(cb.rho_norm(20, math.nextafter(3.0, 0.0), 3.0) / 3.779572191272271e14 - 1.0), 1e-6)
        self.assertLess(abs(cb.w_of_a(20, math.nextafter(3.0, 4.0), 3.0) / 2.251799813685248e15 - 1.0), 1e-6)

        # Zero fuzzy tolerance & all 6 Decimal overflow/underflow cases
        self.assertFalse(cb._is_exact_endpoint_zero(2, 1e-60, 1e-60))
        self.assertLess(abs(cb.rho_norm(2, 1e-60, 1e-60) / 7.238241365054198e117 - 1.0), 1e-10)
        self.assertLess(abs(cb.w_of_a(2, 1e-60, 1e-60) / 2.4127471216847324e57 - 1.0), 1e-10)
        self.assertEqual(cb.find_poles(2, 1e-60, a_lo=1e-60, a_hi=0.5)["past"], [])
        self.assertLess(abs(cb.rho_norm(6, 2.03, 1000.0) / 3.191259251117331e-308 - 1.0), 1e-9)
        self.assertLess(abs(cb.rho_norm(15, 1.000705, 1000.0) / 8.516617969216003e-307 - 1.0), 1e-9)
        self.assertAlmostEqual(cb.rho_norm(1, 0.5, 1e103), 8.0, places=12)
        self.assertAlmostEqual(cb.rho_norm(9, 0.5, 1e308), 1.000978326302684, places=10)
        self.assertAlmostEqual(cb.w_of_a(2, 1.0, 1e308), -2.0 / 3.0, places=12)
        self.assertAlmostEqual(cb.w_of_a(3, 1.0, 1e308), -2.0 / 3.0, places=12)
        self.assertEqual(cb.rho_norm(1, 1.0, 1e-110), 1.0)
        with self.assertRaises(OverflowError):
            cb.w_of_a(1, 1.0, 1e-110)

        # 70-digit Decimal _eval_f_df_dec parity across all 20 models
        with localcontext() as ctx:
            ctx.prec = 70
            h_d = Decimal("1e-25")
            for m in cb.TABLE_2:
                for a_s, d_s in (("0.65", "1.35"), ("2.3", "0.75")):
                    a_d, d_d = Decimal(a_s), Decimal(d_s)
                    fv, dfv = cb._eval_f_df_dec(m.rank, a_d, d_d)
                    fp, _ = cb._eval_f_df_dec(m.rank, a_d + h_d, d_d)
                    fm, _ = cb._eval_f_df_dec(m.rank, a_d - h_d, d_d)
                    self.assertLessEqual(abs(dfv - (fp - fm) / (Decimal(2) * h_d)), Decimal("1e-35") * max(Decimal(1), abs(dfv)))
                    self.assertLess(abs(float(fv) - m.f(float(a_d), float(d_d))) / max(1.0, abs(m.f(float(a_d), float(d_d)))), 1e-13)

        # Cancellation (R14, R20, R5/9/13/14/19 ln(Da) underflow, R13 near-unity) & tower underflow
        self.assertLess(abs(cb.rho_norm(14, 0.001, 1000.0) / (-4.770655854154779e19) - 1.0), 1e-12)
        self.assertLess(abs(cb.w_of_a(14, 0.001, 1000.0) / 1.6012798675095096e16 - 1.0), 1e-12)
        with self.assertRaises(OverflowError):
            cb.rho_norm(14, 2.0 ** -18, 2.0 ** 18)
        with self.assertRaises(OverflowError):
            cb.w_of_a(14, 2.0 ** -18, 2.0 ** 18)
        self.assertGreater(cb.w_of_a(20, 1e-12, 1e6), 0.0)
        for ep in (150, 250, 500):
            d20, hi = 2.0 ** ep, 2.0 ** (-2 * ep)
            lo = math.nextafter(hi, 0.0)
            self.assertLess(abs(cb.w_of_a(20, hi, d20) - cb.w_of_a(2, hi, hi)) / abs(cb.w_of_a(2, hi, hi)), 1e-13)
            self.assertEqual(cb.find_poles(20, d20, a_lo=lo, a_hi=hi), cb.find_poles(2, hi, a_lo=lo, a_hi=hi))
            self.assertEqual(cb.find_poles(20, d20, a_lo=hi, a_hi=math.nextafter(hi, 1.0))["past"], [])
        for rk in (5, 9, 13, 14, 19):
            self.assertAlmostEqual(cb.w_of_a(rk, 1e-200, 1e-124), -1.0 - 1.0 / (3.0 * 324.0 * math.log(10.0)), places=12)
        self.assertIsNone(cb._w_of_a_asymptotic(13, 5.562684646267816e-309, sys.float_info.max))
        self.assertAlmostEqual(cb.w_of_a(13, 5.562684646267816e-309, sys.float_info.max) / 1e12, -9.843933611740, places=9)

        # q0_flat_flrw overflow guard, R12/17 identity/overflow/underflow, signed-zero tower underflow
        w_ext = cb.w_of_a(1, 1.0, 1.5e-103)
        self.assertLess(abs(cb.q0_flat_flrw(w_ext, 0.247) + 1.1155555555555556e308) / 1.1155555555555556e308, 1e-14)
        with self.assertRaises(OverflowError):
            cb.q0_flat_flrw(1.5e308, 0.1)
        for rk, d_ov, d_un in ((12, 0.1, 10.0), (17, 0.5, 2.0)):
            with self.assertRaises(OverflowError):
                cb.rho_norm(rk, 1e308, d_ov)
            self.assertEqual((cb.rho_norm(rk, 1e308, d_un), cb.rho_norm(rk, 1e308, 1.0), cb.w_of_a(rk, 1e308, 1.0)), (0.0, 1.0, -1.0))
        for rk, av, dv, sgn in ((2, 1000.0, 2.0, 1.0), (2, 1000.0, 0.5, -1.0), (3, 2.0, 21.0, 1.0), (3, 1e308, 0.5, -1.0), (7, 1000.0, 2.0, 1.0), (15, 2.0, 1000.0, 1.0), (18, 1000.0, 2.0, 1.0), (20, 1000.0, 2.0, -1.0)):
            v = cb.rho_norm(rk, av, dv)
            self.assertEqual((v, math.copysign(1.0, v)), (0.0, sgn))

        # Every branch of _w_of_a_asymptotic()
        d3_f, d4_f = 10.0 ** 0.099, 10.0 ** (-0.117)
        self.assertEqual(cb.w_of_a(4, 1e160, d4_f), -1.0 / 3.0)
        for rk, av, dv, w_ref in (
            (1, 1e110, 1.0, 0.0), (2, 200.0, 1.2, (200.0 / 3.0) * (1.0 + math.log(200.0)) - 1.0),
            (2, 1e-10, 1e-100, -2.0 / 3.0), (3, 100.0, d3_f, (100.0 ** d3_f) * (1.0 + d3_f * math.log(100.0)) / 3.0 - 1.0),
            (3, 2.0, 1016.0, 1.6507821301090034e308), (3, 1e-310, 1e-100, -2.0 / 3.0),
            (4, 1e160, d4_f, -1.0 / 3.0), (5, 1e200, 1e200, -2.0 / 3.0), (6, 10.0, 1000.0, 1000.0 / 3.0 - 1.0),
            (7, 200.0, 1.0, (200.0 / 3.0) * (1.0 + math.log(200.0)) - 1.0 / 3.0),
            (10, 1.0, 1e110, -2.0 / 3.0), (11, 10.0, 1e308, 1e308 / 3.0 - 1.0), (11, 0.1, 1e308, 1.0 / (3.0 * math.log(0.1)) - 1.0),
            (13, 1000.0, 3.0, (1000.0 / 3.0) * math.log(3.0) + 1.0 / (3.0 * math.log(3000.0)) - 1.0),
            (14, 10.0, 1000.0, 1000.0 / 3.0 - 1.0), (15, 2.0, 1.5e154, 7.5e307),
            (16, 1.0, 1e160, -2.0 / 3.0), (18, 200.0, 1.0, (200.0 / 3.0) * (1.0 + math.log(200.0)) - 1.0),
            (19, 1.0, 1e110, -2.0 / 3.0), (20, 200.0, 1.2, (200.0 / 3.0) * (1.0 + math.log(200.0)) - 1.0),
            (20, 1e-200, 1e160, -2.0 / 3.0),
        ):
            self.assertLess(abs(cb.w_of_a(rk, av, dv) - w_ref) / max(1.0, abs(w_ref)), 1e-13, f"w_of_a({rk}, {av}, {dv})")
            wd = cb._w_of_a_asymptotic(rk, av, dv)
            self.assertIsNotNone(wd)
            self.assertLess(abs(wd - w_ref) / max(1.0, abs(w_ref)), 1e-13)
        with self.assertRaises(OverflowError):
            cb.w_of_a(3, 2.0, 1017.0)

    def test_contribution_json_structural_and_numeric_parity(self) -> None:
        contrib_path = ROOT / "contributions" / "cosmogen-1" / "cosmogen-twenty-model-benchmark.json"
        raw = contrib_path.read_bytes()
        self.assertFalse(raw.startswith(b"\xef\xbb\xbf"), "JSON must not have UTF-8 BOM")
        self.assertLess(len(raw), 128 * 1024, "JSON must be < 128 KiB")
        text = raw.decode("utf-8")
        self.assertNotRegex(text, r"[A-Za-z]:\\|/Users/|/home/")
        data = json.loads(text)
        self.assertEqual((data["task"], data["source"], data["kind"]), ("cosmogen-1", "src-cosmogen-1", "counterexample"))

        report = cb.run_benchmark()
        artifact, summary, evidence = data["draft"]["artifact"], data["draft"]["summary"], "\n".join(data["draft"]["evidence"])

        # Data-driven parity check of all 20 Markdown table rows against live benchmark report
        table_re = re.compile(
            r"^\|\s*(\d+)\s*\|\s*(F\d{2})\s*\|\s*[^|]+?\s*\|\s*(\d+\.\d{2})\s*\|\s*(\d+\.\d{2})\s*\|\s*(\d+)\s*\|"
            r"\s*([+-]?\d+\.\d{3})\s*\|\s*(\d+\.\d{3})\s*\|\s*([+-]\d+\.\d{4})\s*\|"
            r"\s*(?:\*\*)?([+-]\d+\.\d{4})(?:\*\*)?\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|"
            r"\s*(\d+\.\d{6})(\s*\(est\))?\s*\|\s*([^|]+?)\s*\|$"
        )
        parsed = {int(m.group(1)): m.groups()[1:] for ln in artifact.splitlines() if (m := table_re.match(ln.strip()))}
        self.assertEqual(set(parsed.keys()), set(range(1, 21)))
        for row in report["models"]:
            rk = row["rank"]
            fam, sc, chi2, comp, ld, om, w0, q0, sw, winf, gap, est, pr = parsed[rk]
            self.assertEqual((fam, sc, chi2, int(comp)), (row["family_id"], f"{row['score']:.2f}", f"{row['chi2_min']:.2f}", row["complexity"]))
            self.assertAlmostEqual(float(ld), row["log10_D"], places=3)
            self.assertAlmostEqual(float(om), row["omega_m"], places=3)
            self.assertEqual(w0, f"{row['w0']:.4f}")
            self.assertEqual(q0, f"{row['q0']:+.4f}" if rk == 14 else f"{row['q0']:.4f}")
            self.assertEqual(sw, "**unbounded**" if rk == 20 else f"[{row['w_min_sampled_past']:.4f},{row['w_max_sampled_past']:.4f}]")
            self.assertEqual((gap, bool(est)), (f"{row['lcdm_minimax_gap']:.6f}", row["lcdm_gap_method"] == "numerical_estimate"))
            if rk in (12, 17):
                self.assertEqual(pr, f"Rip {row['big_rip_time_gyr']:.2f} Gyr")
            elif rk == 20:
                self.assertEqual(pr, f"**a={row['past_poles'][0]:.4f},{row['future_poles'][0]:.4f}**")
            else:
                self.assertEqual(pr, "none")
            if rk in (6, 11, 14, 15):
                self.assertEqual(winf, f"{row['w_inf_value']:.4f}")

        # Headline numerical consistency across summary, artifact, and evidence
        c1, th = report["cosmogen1_summary"], report["exact_thresholds"]
        by_rk = {r["rank"]: r for r in report["models"]}
        for needle in (
            f"{c1['f_global_min_value']:.6f}", f"{c1['f_global_min_a']:.6f}", f"{c1['lcdm_minimax_gap_exact']:.6f}",
            f"{by_rk[20]['past_poles'][0]:.6f}", f"{by_rk[14]['q0']:+.6f}",
        ):
            self.assertIn(needle, summary)
            self.assertIn(needle, artifact)
            self.assertIn(needle, evidence)
        for key in ("rank1_d_crit", "rank4_d_crit", "rank10_d_crit", "rank6_d_crit", "rank7_d_crit", "rank18_d_crit", "rank14_d_fut_crit", "rank14_d_past_crit", "rank9_13_d_past_crit"):
            self.assertIn(f"{th[key]:.6f}", artifact)
        for rk in (12, 17):
            self.assertIn(f"{by_rk[rk]['big_rip_time_gyr']:.2f}", artifact)

    def test_mutable_cache_isolation(self) -> None:
        first = cb.run_benchmark()
        snap = copy.deepcopy(first)
        first["exact_thresholds"]["rank1_minimax_gap"] = 0
        del first["exact_thresholds"]["rank1_d_crit"]
        th1 = cb.exact_thresholds()
        th1["rank1_minimax_gap"] = -999.0
        del th1["rank1_d_crit"]
        second, th2 = cb.run_benchmark(), cb.exact_thresholds()
        self.assertEqual(second, snap)
        self.assertEqual(th2, snap["exact_thresholds"])
        self.assertIsNot(th2, th1)
        with self.assertRaises(TypeError):
            cb._exact_critical_decimals()["rank1_d_crit"] = Decimal(0)  # type: ignore[index]


if __name__ == "__main__":
    unittest.main()
