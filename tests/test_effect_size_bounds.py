"""Tests for exact rounding-interval effect-size, SS_tot, and discrete grid bounds."""

import ast
import contextlib
from fractions import Fraction as F
import io
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest

from tools.effect_size_bounds import (
    BudgetLimitError,
    FORMULAS,
    MAX_DECIMAL_DIGITS,
    _hedges_j_squared_bounds,
    _watson_cf_convergent,
    check_discrete_grid,
    check_partition_sstot,
    check_standardized_d,
    main as cli_main,
    partition_sstot_bounds,
)


ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "effect_size_bounds.py"


def _half_ulp(text: str) -> tuple[F, F]:
    center = F(text)
    decimals = len(text.partition(".")[2])
    rad = F(1, 2 * 10 ** decimals)
    return center - rad, center + rad


def _sd_box(text: str, n_g: int = 2) -> tuple[F, F]:
    if n_g == 1:
        return F(0), F(0)
    lo, hi = _half_ulp(text)
    return max(F(0), lo), hi


class StandardizedDTests(unittest.TestCase):
    def _verify_d_witness(
        self,
        n1: int,
        mean1: str,
        sd1: str,
        n2: int,
        mean2: str,
        sd2: str,
        reported: str,
        formula: str,
        witness: tuple[F, F, F, F],
    ) -> None:
        m1, s1, m2, s2 = witness
        for val, bounds in (
            (m1, _half_ulp(mean1)),
            (s1, _sd_box(sd1, n1)),
            (m2, _half_ulp(mean2)),
            (s2, _sd_box(sd2, n2)),
        ):
            self.assertGreaterEqual(val, bounds[0])
            self.assertLessEqual(val, bounds[1])

        rep_lo, rep_hi = _half_ulp(reported)
        rep_ss_lo = rep_lo * abs(rep_lo)
        rep_ss_hi = rep_hi * abs(rep_hi)
        delta = m1 - m2
        delta_ss = delta * abs(delta)

        if formula == "pooled_d":
            var = ((n1 - 1) * s1 * s1 + (n2 - 1) * s2 * s2) / (n1 + n2 - 2)
            self.assertGreaterEqual(delta_ss / var, rep_ss_lo)
            self.assertLessEqual(delta_ss / var, rep_ss_hi)
        elif formula == "population_d":
            var = (n1 * s1 * s1 + n2 * s2 * s2) / (n1 + n2)
            self.assertGreaterEqual(delta_ss / var, rep_ss_lo)
            self.assertLessEqual(delta_ss / var, rep_ss_hi)
        elif formula == "rms_d":
            var = (s1 * s1 + s2 * s2) / 2
            self.assertGreaterEqual(delta_ss / var, rep_ss_lo)
            self.assertLessEqual(delta_ss / var, rep_ss_hi)
        elif formula == "hedges_g":
            df = n1 + n2 - 2
            var = ((n1 - 1) * s1 * s1 + (n2 - 1) * s2 * s2) / df
            j2_lo, j2_hi = _hedges_j_squared_bounds(df, pairs=32)
            raw = delta_ss / var
            g_ss_lo = raw * j2_lo if raw >= 0 else raw * j2_hi
            g_ss_hi = raw * j2_hi if raw >= 0 else raw * j2_lo
            self.assertGreaterEqual(g_ss_lo, rep_ss_lo)
            self.assertLessEqual(g_ss_hi, rep_ss_hi)

    def test_chemnav_table3_halogen_passes_only_rms_d(self):
        # Peivaste et al. (arXiv:2601.17084v1), Table 3, p. 6: halogen HOMO row.
        res = check_standardized_d(31, "-5.89", "0.39", 117, "-5.46", "0.47", "-0.99")
        self.assertTrue(res.compatible)
        self.assertTrue(res.any_compatible)
        self.assertFalse(res.all_compatible)
        self.assertEqual(res.compatible_formulas, ("rms_d",))
        self.assertEqual(res.incompatible_formulas, ("pooled_d", "population_d", "hedges_g"))

        for bad in ("pooled_d", "population_d", "hedges_g"):
            entry = res[bad]
            self.assertFalse(entry.compatible)
            self.assertGreater(entry.gap, F(0))
            self.assertGreater(entry.signed_square_gap, F(0))
            self.assertIsNone(entry.witness)

        rms = res["rms_d"]
        self.assertTrue(rms.compatible)
        self.assertEqual(rms.gap, F(0))
        self.assertEqual(rms.signed_square_gap, F(0))
        self.assertIsNotNone(rms.witness)
        self._verify_d_witness(31, "-5.89", "0.39", 117, "-5.46", "0.47", "-0.99", "rms_d", rms.witness)

    def test_chemnav_table3_ether_and_carbonyl_fail_all_four(self):
        ether = check_standardized_d(46, "-5.15", "0.46", 102, "-5.73", "0.48", "1.42")
        self.assertFalse(ether.compatible)
        self.assertEqual(ether.compatible_formulas, ())
        self.assertEqual(ether.incompatible_formulas, FORMULAS)
        for fname in FORMULAS:
            self.assertLess(ether[fname].upper, F("1.415"))
            self.assertGreater(ether[fname].gap, F("0.14"))

        carbonyl = check_standardized_d(60, "2.54", "0.56", 88, "3.23", "0.71", "-1.13")
        self.assertFalse(carbonyl.compatible)
        self.assertEqual(carbonyl.compatible_formulas, ())
        self.assertEqual(carbonyl.incompatible_formulas, FORMULAS)
        for fname in FORMULAS:
            self.assertGreater(carbonyl[fname].lower, F("-1.125"))
            self.assertGreater(carbonyl[fname].gap, F("0.02"))

    def test_sign_straddling_zero_and_exact_rational_corners(self):
        # Overlapping mean intervals [0.95, 1.05] and [0.95, 1.05] => delta in [-0.10, +0.10].
        # Equal SD boxes [1.95, 2.05] give exact rational endpoints -0.10/1.95 = -2/39 and +2/39.
        res = check_standardized_d(10, "1.0", "2.0", 10, "1.0", "2.0", "0.00", formula="pooled_d")
        item = res["pooled_d"]
        self.assertTrue(item.compatible)
        self.assertEqual((item.lower, item.upper), (F(-2, 39), F(2, 39)))
        self.assertIsNotNone(item.witness)
        self._verify_d_witness(10, "1.0", "2.0", 10, "1.0", "2.0", "0.00", "pooled_d", item.witness)

    def test_single_point_closed_boundary_contact_for_d(self):
        # delta_hi = 2.1205 - 0.9955 = 1.125; sd_lo = 0.5 => d_hi = 1.125 / 0.5 = 9/4 = 2.25.
        # Printed "2.3" has closed interval [2.25, 2.35], touching reachable d at 9/4 only.
        touch = check_standardized_d(6, "2.120", "1", 6, "0.996", "1", "2.3", formula="pooled_d")
        p_touch = touch["pooled_d"]
        self.assertTrue(p_touch.compatible)
        self.assertEqual(p_touch.upper, F(9, 4))
        self.assertEqual(p_touch.gap, F(0))
        self.assertEqual(p_touch.witness, (F("2.1205"), F("0.5"), F("0.9955"), F("0.5")))

        miss = check_standardized_d(6, "2.120", "1", 6, "0.996", "1", "2.31", formula="pooled_d")
        self.assertFalse(miss["pooled_d"].compatible)
        self.assertEqual(miss["pooled_d"].gap, F("2.305") - F(9, 4))

    def test_even_and_odd_df_hedges_g_and_watson_cf_consistency(self):
        # Odd df = 2 + 3 - 2 = 3: J(3)^2 = pi / 6.
        odd_res = check_standardized_d(2, "2.00", "1.00", 3, "1.00", "1.00", "0.72", formula="hedges_g")
        g_odd = odd_res["hedges_g"]
        self.assertTrue(g_odd.compatible)
        self.assertIsNotNone(g_odd.witness)
        self._verify_d_witness(2, "2.00", "1.00", 3, "1.00", "1.00", "0.72", "hedges_g", g_odd.witness)

        # Even df = 2 + 2 - 2 = 2: J(2)^2 = 1 / pi, sqrt(1/pi) ~ 0.56418958.
        even_res = check_standardized_d(2, "2.00", "1.00", 2, "1.00", "1.00", "0.56", formula="hedges_g")
        g_even = even_res["hedges_g"]
        self.assertTrue(g_even.compatible)
        self.assertIsNotNone(g_even.witness)
        self._verify_d_witness(2, "2.00", "1.00", 2, "1.00", "1.00", "0.56", "hedges_g", g_even.witness)

        # Verify Watson Stieltjes even/odd convergents bracket exact Wallis+Machin J(df)^2.
        for df in (10, 100, 256):
            w_lo, w_hi = _hedges_j_squared_bounds(df, pairs=32)
            c_even = _watson_cf_convergent(df, 8)
            c_odd = _watson_cf_convergent(df, 9)
            self.assertLess(c_even, w_lo)
            self.assertGreater(c_odd, w_hi)

    def test_c3_high_df_hedges_g_and_high_precision_reported_succeed(self):
        # C3 regression 1: df = 200,002 (above former 200,000 cutoff) with 19-decimal reported g.
        r1 = check_standardized_d(
            100002, "2", "1", 100002, "1", "1", "1.0000000000000000000", formula="hedges_g"
        )
        g1 = r1["hedges_g"]
        self.assertTrue(g1.compatible)
        self.assertIsNotNone(g1.witness)
        self._verify_d_witness(
            100002, "2", "1", 100002, "1", "1", "1.0000000000000000000", "hedges_g", g1.witness
        )

        # C3 regression 2: df = 20,000 with JSON serialization under default 4,300-digit str() limit.
        proc = subprocess.run(
            [
                sys.executable, "-B", "-I", str(TOOL),
                "d", "--group1", "10001", "2.00", "1.00",
                "--group2", "10001", "0.00", "1.00",
                "--reported", "1.980025247673330",
                "--formula", "hedges_g", "--json",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertIsInstance(payload["formulas"]["hedges_g"]["compatible"], bool)

        # C3 regression 3: 80-decimal-place reported pooled_d ("1.1" + "0"*79) solved exactly.
        fine_rep = "1.1" + "0" * 79
        r3 = check_standardized_d(2, "2", "1", 2, "1", "1", fine_rep, formula="pooled_d")
        p3 = r3["pooled_d"]
        self.assertTrue(p3.compatible)
        self.assertIsNotNone(p3.witness)
        self._verify_d_witness(2, "2", "1", 2, "1", "1", fine_rep, "pooled_d", p3.witness)

        # Inputs exceeding MAX_DECIMAL_DIGITS = 200 raise BudgetLimitError (not ValueError).
        too_long = "1." + "0" * MAX_DECIMAL_DIGITS
        with self.assertRaises(BudgetLimitError):
            check_standardized_d(5, too_long, "1.0", 5, "0.0", "1.0", "1.0")

    def test_bounds_only_without_reported_and_narrow_interior_target_witness(self):
        bounds_only = check_standardized_d(12, "3.2", "0.8", 15, "2.4", "0.9")
        self.assertIsNone(bounds_only.compatible)
        self.assertIsNone(bounds_only.any_compatible)
        self.assertIsNone(bounds_only.all_compatible)
        for fname in FORMULAS:
            self.assertIsNone(bounds_only[fname].compatible)
            self.assertIsNone(bounds_only[fname].witness)

        # Coarse inputs ("2", "1") with fine reported "1.0000" strictly inside reachable interior.
        interior = check_standardized_d(8, "2", "1", 8, "1", "1", "1.0000", formula="all")
        self.assertTrue(interior.all_compatible)
        for fname in FORMULAS:
            w = interior[fname].witness
            self.assertIsNotNone(w)
            self._verify_d_witness(8, "2", "1", 8, "1", "1", "1.0000", fname, w)

    def test_c1_single_observation_group_clamps_sd_to_zero(self):
        # Multi-observation zero printed SD allowed when other group is positive.
        res = check_standardized_d(10, "2.00", "0.00", 10, "1.00", "1.00", "1.41", formula="rms_d")
        self.assertTrue(res.compatible)
        self.assertIsNotNone(res["rms_d"].witness)

        # Single-observation group n1=1 with printed SD interval containing 0 clamps sd1 to 0.
        # For population_d with n1=1 (sd1=0), n2=5 (sd2="0.50"), s_pop = sqrt(5/6) * s2.
        single_ok = check_standardized_d(1, "2.00", "0.0", 5, "1.00", "0.50", "2.19", formula="population_d")
        self.assertTrue(single_ok.compatible)
        w_ok = single_ok["population_d"].witness
        self.assertIsNotNone(w_ok)
        self.assertEqual(w_ok[1], F(0))
        self._verify_d_witness(1, "2.00", "0.0", 5, "1.00", "0.50", "2.19", "population_d", w_ok)

        # C1 regression: n1=1, mean1="1.00", sd1="0" MUST clamp sd1=0 rather than allowing [0, 0.5];
        # lower bound is 0.99 / (0.015 * sqrt(2/3)) = sqrt(6534) > 80.83 >> 4.05.
        c1_d = check_standardized_d(1, "1.00", "0", 2, "0.00", "0.01", "4.0", formula="population_d")
        p_c1 = c1_d["population_d"]
        self.assertFalse(c1_d.compatible)
        self.assertFalse(p_c1.compatible)
        self.assertIsNone(p_c1.witness)
        self.assertGreater(p_c1.lower, F(80))

        # Single-observation group with printed SD excluding 0 is impossible for a realized sample.
        with self.assertRaises(ValueError):
            check_standardized_d(1, "2.0", "0.5", 5, "1.0", "0.5", "2.0", formula="population_d")
        # Both groups having n=1 forces both realized population SDs to 0 => zero denominator.
        with self.assertRaises(ValueError):
            check_standardized_d(1, "2.0", "0", 1, "1.0", "0", "2.0", formula="population_d")

    def test_invalid_d_inputs(self):
        bad_calls = [
            (True, "1.0", "0.5", 5, "0.0", "0.5"),
            (5, "1.0", "0.5", False, "0.0", "0.5"),
            (1, "1.0", "0.5", 5, "0.0", "0.5"),  # n1=1 invalid for default formula="all"
            (0, "1.0", "0.5", 5, "0.0", "0.5"),
            (5, "1e2", "0.5", 5, "0.0", "0.5"),
            (5, "1.0", "-0.5", 5, "0.0", "0.5"),
            (5, "1.0", "-0.00", 5, "0.0", "0.5"),
            (5, "1.0", "0.00", 5, "0.0", "0.00"),  # both SDs allow 0 => zero denominator
            (5, "1.0", "0", 5, "0.0", "0.0"),      # half-ULP includes 0 simultaneously
        ]
        for args in bad_calls:
            with self.subTest(args=args), self.assertRaises(ValueError):
                check_standardized_d(*args)

        with self.assertRaises(ValueError):
            check_standardized_d(5, "1.0", "0.5", 5, "0.0", "0.5", formula="glass_d")
        with self.assertRaises(ValueError):
            check_standardized_d(5, "1.0", "0.5", 5, "0.0", "0.5", reported="nan")


class PartitionSstotTests(unittest.TestCase):
    def test_chemnav_bandgap_partitions_incompatible_both_ddof(self):
        # Peivaste et al. (arXiv:2601.17084v1), Table 3, p. 6: N = 148 band-gap partitions.
        partitions = [
            ("carbonyl", [(60, "2.54", "0.56"), (88, "3.23", "0.71")]),
            ("conjugation", [(34, "2.50", "0.55"), (114, "3.08", "0.71")]),
        ]
        res1 = check_partition_sstot(partitions, ddof=1)
        self.assertFalse(res1.compatible)
        self.assertIsNone(res1.shared_witness)
        self.assertEqual(res1.total_n, 148)
        self.assertEqual(
            (res1["carbonyl"].ss_tot_lower, res1["carbonyl"].ss_tot_upper),
            (F(57654201, 740000), F(59786029, 740000)),
        )
        self.assertEqual(
            (res1["conjugation"].ss_tot_lower, res1["conjugation"].ss_tot_upper),
            (F(55111143, 740000), F(57016783, 740000)),
        )
        self.assertEqual(res1.lower_partition, "carbonyl")
        self.assertEqual(res1.upper_partition, "conjugation")
        self.assertEqual(res1.gap, F(318709, 370000))
        self.assertIsNone(res1.witnesses)

        res0 = check_partition_sstot(partitions, ddof=0)
        self.assertFalse(res0.compatible)
        self.assertEqual(
            (res0["carbonyl"].ss_tot_lower, res0["carbonyl"].ss_tot_upper),
            (F(29124969, 370000), F(30200281, 370000)),
        )
        self.assertEqual(
            (res0["conjugation"].ss_tot_lower, res0["conjugation"].ss_tot_upper),
            (F(2784937, 37000), F(14405757, 185000)),
        )
        self.assertEqual(res0.gap, F(62691, 74000))

    def test_c1_single_observation_partition_groups_clamp_sd_to_zero(self):
        # C1 regression: two singleton groups per partition under ddof=0 have identically 0 within-group SS.
        res = check_partition_sstot(
            [
                ("A", [(1, "0.00", "0"), (1, "0.00", "0")]),
                ("B", [(1, "-0.20", "0"), (1, "0.20", "0")]),
            ],
            ddof=0,
        )
        self.assertFalse(res.compatible)
        self.assertEqual((res["A"].ss_tot_lower, res["A"].ss_tot_upper), (F(0), F(1, 20000)))
        self.assertEqual(res["B"].ss_tot_lower, F(1521, 20000))
        self.assertEqual(res.gap, F(19, 250))

        # Singleton group with printed SD interval excluding 0 must fail validation.
        with self.assertRaises(ValueError):
            check_partition_sstot(
                [
                    ("A", [(1, "0.00", "0.5"), (1, "0.00", "0")]),
                    ("B", [(1, "0.00", "0"), (1, "0.00", "0")]),
                ],
                ddof=0,
            )

    def test_c2_shared_zero_endpoint_and_fine_sd_alignment_and_shared_witness_flag(self):
        # C2 regression: both partitions attain exact SS_tot == 0 at their lower endpoint.
        m, s = "0.0000000", "0.00000000000"
        zero_res = check_partition_sstot([("A", [(5, m, s)] * 2), ("B", [(2, m, s), (8, m, s)])])
        self.assertTrue(zero_res.compatible)
        self.assertTrue(zero_res.shared_witness)
        self.assertIsNotNone(zero_res.witnesses)
        self.assertEqual(zero_res.witnesses[0].ss_tot, F(0))
        self.assertEqual(zero_res.witnesses[1].ss_tot, F(0))

        # Nonzero lower bound with 11-decimal SDs and 7-decimal means still aligns to exact shared SS_tot.
        shifted_res = check_partition_sstot(
            [
                ("A", [(5, "0.0000000", s), (5, "0.0000010", s)]),
                ("B", [(4, "0.0000000", s), (6, "0.0000010", s)]),
            ],
            ddof=1,
        )
        self.assertTrue(shifted_res.compatible)
        self.assertTrue(shifted_res.shared_witness)
        self.assertIsNotNone(shifted_res.witnesses)
        self.assertEqual(shifted_res.witnesses[0].ss_tot, shifted_res.witnesses[1].ss_tot)

    def test_synthetic_three_way_and_two_way_partitions_compatible_with_exact_witnesses(self):
        # Construct N = 12 dataset: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], SS_tot = 143.
        data = [F(i) for i in range(1, 13)]
        grand = sum(data) / len(data)
        true_ss = sum((x - grand) ** 2 for x in data)
        self.assertEqual(true_ss, F(143))

        def fmt_group(chunk: list[F], ddof: int) -> tuple[int, str, str]:
            m = sum(chunk) / len(chunk)
            v = sum((x - m) ** 2 for x in chunk) / (len(chunk) - ddof)
            return (len(chunk), f"{float(m):.2f}", f"{math.sqrt(float(v)):.2f}")

        for ddof in (1, 0):
            part_a = [fmt_group(data[:5], ddof), fmt_group(data[5:], ddof)]
            part_b = [fmt_group(data[:3], ddof), fmt_group(data[3:8], ddof), fmt_group(data[8:], ddof)]
            res = check_partition_sstot([("two_way", part_a), ("three_way", part_b)], ddof=ddof)
            self.assertTrue(res.compatible)
            self.assertLessEqual(res.overlap_lower, true_ss)
            self.assertGreaterEqual(res.overlap_upper, true_ss)
            self.assertIsNotNone(res.witnesses)
            self.assertEqual(len(res.witnesses), 2)

            for w, spec in zip(res.witnesses, (part_a, part_b), strict=True):
                counts = [g[0] for g in spec]
                for mu_val, (_, m_txt, _) in zip(w.means, spec, strict=True):
                    lo, hi = _half_ulp(m_txt)
                    self.assertGreaterEqual(mu_val, lo)
                    self.assertLessEqual(mu_val, hi)
                for sd_val, (n_g, _, s_txt) in zip(w.sds, spec, strict=True):
                    lo, hi = _sd_box(s_txt, n_g)
                    self.assertGreaterEqual(sd_val, lo)
                    self.assertLessEqual(sd_val, hi)
                reconstructed = sum(
                    (n_g - ddof) * s_g * s_g for n_g, s_g in zip(counts, w.sds, strict=True)
                )
                g_mean = sum(n_g * mu_g for n_g, mu_g in zip(counts, w.means, strict=True)) / 12
                reconstructed += sum(
                    n_g * (mu_g - g_mean) ** 2 for n_g, mu_g in zip(counts, w.means, strict=True)
                )
                self.assertEqual(reconstructed, w.ss_tot)
                self.assertGreaterEqual(w.ss_tot, res.overlap_lower)
                self.assertLessEqual(w.ss_tot, res.overlap_upper)

            self.assertEqual(
                res.shared_witness,
                res.witnesses[0].ss_tot == res.witnesses[1].ss_tot,
            )
            if ddof == 0:
                self.assertTrue(res.shared_witness)
                self.assertEqual(res.witnesses[0].ss_tot, res.witnesses[1].ss_tot)

    def test_two_binary_partitions_ddof1_achieve_exact_shared_rational_sstot(self):
        p1 = [(20, "1.00", "0.50"), (30, "2.00", "0.60")]
        p2 = [(25, "1.10", "0.52"), (25, "2.10", "0.58")]
        res = check_partition_sstot([("split_a", p1), ("split_b", p2)], ddof=1)
        self.assertTrue(res.compatible)
        self.assertTrue(res.shared_witness)
        self.assertIsNotNone(res.witnesses)
        self.assertEqual(res.witnesses[0].ss_tot, res.witnesses[1].ss_tot)

    def test_min_and_max_ss_between_match_dense_grid_search_with_unequal_precisions(self):
        # Asymmetric precision intervals: coarse "2", medium "2.4", fine "1.85", overlapping & disjoint.
        spec = [(3, "2", "0.4"), (5, "2.4", "0.50"), (7, "1.85", "0.3")]
        pb = partition_sstot_bounds(spec, label="mixed", ddof=1)

        grids = []
        for _, m_txt, _ in spec:
            lo, hi = _half_ulp(m_txt)
            grids.append([lo + F(i, 12) * (hi - lo) for i in range(13)])

        counts = [g[0] for g in spec]
        total_n = sum(counts)
        grid_vals = []
        for mu_tuple in itertools.product(*grids):
            gm = sum(n_g * m_g for n_g, m_g in zip(counts, mu_tuple, strict=True)) / total_n
            ss_b = sum(n_g * (m_g - gm) ** 2 for n_g, m_g in zip(counts, mu_tuple, strict=True))
            grid_vals.append(ss_b)

        self.assertLessEqual(pb.ss_between_lower, min(grid_vals))
        self.assertEqual(pb.ss_between_upper, max(grid_vals))

        # Verify endpoint witnesses attain exact reported ss_tot_lower and ss_tot_upper.
        for target_ss, (w_means, w_sds) in (
            (pb.ss_tot_lower, pb.lower_witness),
            (pb.ss_tot_upper, pb.upper_witness),
        ):
            gm = sum(n_g * m_g for n_g, m_g in zip(counts, w_means, strict=True)) / total_n
            ss_val = sum((n_g - 1) * s_g * s_g for n_g, s_g in zip(counts, w_sds, strict=True))
            ss_val += sum(n_g * (m_g - gm) ** 2 for n_g, m_g in zip(counts, w_means, strict=True))
            self.assertEqual(ss_val, target_ss)

    def test_overlapping_mean_intervals_reach_zero_ss_between(self):
        # [4.95, 5.05], [5.015, 5.025], and [5.005, 5.015] touch at c = 5.015 => SS_between_lower = 0.
        pb = partition_sstot_bounds(
            [(4, "5.0", "0.00"), (6, "5.02", "0.00"), (5, "5.01", "0.00")],
            ddof=0,
        )
        self.assertEqual(pb.ss_between_lower, F(0))
        self.assertEqual(pb.ss_within_lower, F(0))
        self.assertEqual(pb.ss_tot_lower, F(0))

    def test_single_point_closed_boundary_contact_for_sstot(self):
        # Partition A: n=(2,2), ddof=0, means "0.0", "0.0" (delta_hi = 0.1 => SS_between_hi = 1 * 0.01 = 1/100),
        # SDs "1" ([0.5, 1.5]) => SS_within_hi = 2 * 2.25 + 2 * 2.25 = 9 => SS_tot_upper = 901/100.
        # Partition B: n=(2,2), ddof=0, means "0.00", "3.01" (delta_lo = 3.00 => SS_between_lo = 1 * 9 = 9),
        # SDs "0.1" ([0.05, 0.15]) => SS_within_lo = 2 * 1/400 + 2 * 1/400 = 1/100 => SS_tot_lower = 901/100.
        res = check_partition_sstot(
            [
                ("part_a", [(2, "0.0", "1"), (2, "0.0", "1")]),
                ("part_b", [(2, "0.00", "0.1"), (2, "3.01", "0.1")]),
            ],
            ddof=0,
        )
        self.assertTrue(res.compatible)
        self.assertTrue(res.shared_witness)
        self.assertEqual(res.witness_status, "shared")
        self.assertEqual((res.overlap_lower, res.overlap_upper), (F(901, 100), F(901, 100)))
        self.assertEqual(res.gap, F(0))
        self.assertIsNotNone(res.witnesses)
        self.assertEqual(res.witnesses[0].ss_tot, F(901, 100))
        self.assertEqual(res.witnesses[1].ss_tot, F(901, 100))

        # Round-2 C2 Case 1: 3-partition single-point contact [901/100, 901/100] where 901/100 is strictly
        # interior to C ("2 0 1 2 0 1") and C's lower->upper diagonal has irrational root, yet C admits
        # rational witnesses (both by cross-partition transplant and decoupled fixed-SD quadratic solve).
        res_three = check_partition_sstot(
            [
                ("A", [(2, "0.0", "1"), (2, "0.0", "1")]),
                ("B", [(2, "0.00", "0.1"), (2, "3.01", "0.1")]),
                ("C", [(2, "0", "1"), (2, "0", "1")]),
            ],
            ddof=0,
        )
        self.assertTrue(res_three.compatible)
        self.assertTrue(res_three.shared_witness)
        self.assertEqual(res_three.witness_status, "shared")
        self.assertEqual((res_three.overlap_lower, res_three.overlap_upper), (F(901, 100), F(901, 100)))
        self.assertIsNotNone(res_three.witnesses)
        self.assertEqual(len(res_three.witnesses), 3)
        for w in res_three.witnesses:
            self.assertEqual(w.ss_tot, F(901, 100))

        # Intrinsic decoupled fixed-SD solve on C when no donor partition can be transplanted into C
        # (A4 has 4 groups attaining upper=901/100 at (-1.45, -1.55, 1.55, 1.45); B's SDs 1/20 lie outside C's [1/2, 3/2]).
        res_a4_bc = check_partition_sstot(
            [
                ("A4", [(1, "-1.4", "0"), (1, "-1.5", "0"), (1, "1.5", "0"), (1, "1.4", "0")]),
                ("B", [(2, "0.00", "0.1"), (2, "3.01", "0.1")]),
                ("C", [(2, "0", "1"), (2, "0", "1")]),
            ],
            ddof=0,
        )
        self.assertTrue(res_a4_bc.compatible)
        self.assertTrue(res_a4_bc.shared_witness)
        self.assertEqual(res_a4_bc.witness_status, "shared")
        self.assertEqual((res_a4_bc.overlap_lower, res_a4_bc.overlap_upper), (F(901, 100), F(901, 100)))
        self.assertIsNotNone(res_a4_bc.witnesses)
        for mu_c, (lo_c, hi_c) in zip(res_a4_bc.witnesses[2].means, [(-F(1, 2), F(1, 2))] * 2, strict=True):
            self.assertGreaterEqual(mu_c, lo_c)
            self.assertLessEqual(mu_c, hi_c)
        for sd_c in res_a4_bc.witnesses[2].sds:
            self.assertGreaterEqual(sd_c, F(1, 2))
            self.assertLessEqual(sd_c, F(3, 2))
        self.assertEqual(res_a4_bc.witnesses[2].ss_tot, F(901, 100))

        # Round-2 C2 Case 2: real-reachable single-point contact [15/4, 15/4] where C (4 singletons)
        # requires 4*SS_tot = (a+b-c-d)^2 + (a-b+c-d)^2 + (a-b-c+d)^2 = 15 === 7 (mod 8), provably
        # impossible over Q^4 by Legendre's three-square theorem (attained over R at (0, 0, 0, sqrt(5))).
        res_irrat = check_partition_sstot(
            [
                ("A", [(1, "0", "0"), (3, "1", "0")]),
                ("B", [(1, "0", "0"), (3, "3", "1")]),
                ("C", [(1, "0", "0"), (1, "0", "0"), (1, "0", "0"), (1, "2", "0")]),
            ],
            ddof=0,
        )
        self.assertTrue(res_irrat.compatible)
        self.assertEqual((res_irrat.overlap_lower, res_irrat.overlap_upper), (F(15, 4), F(15, 4)))
        self.assertIsNone(res_irrat.witnesses)
        self.assertIsNone(res_irrat.shared_witness)
        self.assertEqual(res_irrat.witness_status, "no_rational_witness")
        self.assertIsNotNone(res_irrat.partition_witnesses)
        self.assertEqual(res_irrat.partition_witnesses[0].ss_tot, F(15, 4))
        self.assertEqual(res_irrat.partition_witnesses[1].ss_tot, F(15, 4))
        self.assertIsNone(res_irrat.partition_witnesses[2])

        # Round-3 C2 Case 3: single-point contact [901/100, 901/100] where C ("1 0 0 1 0 0 1 3 0 1 3 0")
        # DOES admit an off-segment rational solution (-1/20, 1/20, 59/20, 61/20) with SS_tot = 901/100,
        # so the solver must report witness_status == "unconstructed" (NOT "no_rational_witness") while
        # retaining A and B in partition_witnesses.
        off_seg_means = (F(-1, 20), F(1, 20), F(59, 20), F(61, 20))
        off_seg_gm = sum(off_seg_means) / 4
        self.assertEqual(sum((x - off_seg_gm) ** 2 for x in off_seg_means), F(901, 100))
        res_uncon = check_partition_sstot(
            [
                ("A", [(2, "0.0", "1"), (2, "0.0", "1")]),
                ("B", [(2, "0.00", "0.1"), (2, "3.01", "0.1")]),
                ("C", [(1, "0", "0"), (1, "0", "0"), (1, "3", "0"), (1, "3", "0")]),
            ],
            ddof=0,
        )
        self.assertTrue(res_uncon.compatible)
        self.assertEqual((res_uncon.overlap_lower, res_uncon.overlap_upper), (F(901, 100), F(901, 100)))
        self.assertIsNone(res_uncon.witnesses)
        self.assertIsNone(res_uncon.shared_witness)
        self.assertEqual(res_uncon.witness_status, "unconstructed")
        self.assertIsNotNone(res_uncon.partition_witnesses)
        self.assertEqual(res_uncon.partition_witnesses[0].ss_tot, F(901, 100))
        self.assertEqual(res_uncon.partition_witnesses[1].ss_tot, F(901, 100))
        self.assertIsNone(res_uncon.partition_witnesses[2])

    def test_invalid_sstot_inputs(self):
        valid_group = [(5, "1.0", "0.5"), (5, "2.0", "0.5")]
        for bad_partitions in (
            [],
            [("only_one", valid_group)],
            [("dup", valid_group), ("dup", valid_group)],
            [("bad\nlabel", valid_group), ("ok", valid_group)],
            [("p1", [(5, "1.0", "0.5")]), ("p2", valid_group)],  # K=1 < 2
            [("p1", [(1, "1.0", "0.5"), (9, "2.0", "0.5")]), ("p2", valid_group)],  # n_g=1 with ddof=1
            [("p1", [(4, "1.0", "0.5"), (5, "2.0", "0.5")]), ("p2", valid_group)],  # N mismatch (9 vs 10)
        ):
            with self.subTest(bad_partitions=bad_partitions), self.assertRaises(ValueError):
                check_partition_sstot(bad_partitions, ddof=1)

        with self.assertRaises(ValueError):
            check_partition_sstot([("a", valid_group), ("b", valid_group)], ddof=2)
        with self.assertRaises(ValueError):
            check_partition_sstot([("a", valid_group), ("b", valid_group)], ddof=True)
        with self.assertRaises(ValueError):
            check_partition_sstot(
                [
                    ("a", [(2, "1.0", "0.5"), (2, "1.5", "0.5"), (2, "2.0", "0.5")]),
                    ("b", [(3, "1.0", "0.5"), (3, "2.0", "0.5")]),
                ],
                max_groups=2,
            )


class DiscreteGridTests(unittest.TestCase):
    def test_astroagents_claude_clarity_raters1_vs_raters2(self):
        # AstroAgents (arXiv:2503.23170v1), Table 1, p. 6: Claude Clarity (n=48, 0..10, 7.20 ± 2.30).
        r1 = check_discrete_grid(48, 0, 10, "7.20", raters=1)
        self.assertFalse(r1.mean_compatible)
        self.assertFalse(r1.compatible)
        # 345/48 = 7.1875 (gap 0.0075 = 3/400 to 7.195); 346/48 = 173/24 = 7.20833... (gap 1/300 to 7.205).
        self.assertEqual(r1.nearest_lattice_mean, F(173, 24))
        self.assertEqual(r1.mean_gap, F(1, 300))
        self.assertIsNone(r1.witness_scores)

        r2 = check_discrete_grid(48, 0, 10, "7.20", "2.30", raters=2, ddof=0)
        self.assertTrue(r2.mean_compatible)
        self.assertTrue(r2.compatible)
        self.assertEqual(r2.mean_gap, F(0))
        self.assertEqual(r2.variance_gap, F(0))
        self.assertEqual(r2.witness_sum, 691)
        self.assertIsNotNone(r2.witness_scores)
        self.assertEqual(len(r2.witness_scores), 48)

        # Independently verify witness lies on half-integer 0..10 grid and hits printed mean & SD.
        for score in r2.witness_scores:
            self.assertGreaterEqual(score, F(0))
            self.assertLessEqual(score, F(10))
            self.assertEqual((score * 2).denominator, 1)
        w_mean = sum(r2.witness_scores) / 48
        w_var = sum((x - w_mean) ** 2 for x in r2.witness_scores) / 48
        self.assertEqual(w_mean, F(691, 96))
        self.assertGreaterEqual(w_mean, F("7.195"))
        self.assertLessEqual(w_mean, F("7.205"))
        self.assertGreaterEqual(w_var, F("2.295") ** 2)
        self.assertLessEqual(w_var, F("2.305") ** 2)

    def test_sparse_qmax_boundary_gap_rejects_false_positive_and_passes_neighbors(self):
        # n=10, 0..10, raters=1, ddof=0, mean="5.00" forces unique integer sum S=50.
        # Q_min(50) = 250, Q_max(50) = 500 ([0]*5 + [10]*5 => sd = 5.00).
        # Next highest achievable Q is [0,0,0,0,1,9,10,10,10,10] => Q = 1 + 81 + 400 = 482 (sd ~ 4.8166).
        # Printed sd="4.90" ([4.895, 4.905]) requires Q in [489.61, 490.59] => unique integer Q=490.
        # Even though 250 <= 490 <= 500 AND 490 == 50 (mod 2), no integer tuple in [0..10]^10 achieves Q=490!
        gap_case = check_discrete_grid(10, 0, 10, "5.00", "4.90", raters=1, ddof=0)
        self.assertTrue(gap_case.mean_compatible)
        self.assertFalse(gap_case.compatible)
        self.assertIsNone(gap_case.witness_scores)
        self.assertIsNotNone(gap_case.variance_gap)
        self.assertGreater(gap_case.variance_gap, F(0))

        # Meanwhile Q=500 (sd="5.00") and Q=482 (sd="4.82", [4.815, 4.825] => Q in [481.84, 482.81]) ARE achievable!
        max_case = check_discrete_grid(10, 0, 10, "5.00", "5.00", raters=1, ddof=0)
        self.assertTrue(max_case.compatible)
        self.assertEqual(max_case.witness_scores, (F(0),) * 5 + (F(10),) * 5)

        second_case = check_discrete_grid(10, 0, 10, "5.00", "4.82", raters=1, ddof=0)
        self.assertTrue(second_case.compatible)
        self.assertIsNotNone(second_case.witness_scores)
        s2_mean = sum(second_case.witness_scores) / 10
        s2_var = sum((x - s2_mean) ** 2 for x in second_case.witness_scores) / 10
        self.assertEqual(s2_mean, F(5))
        self.assertEqual(s2_var, F(232, 10))  # (482 - 250) / 10 = 23.2

    def test_negative_min_score_and_zero_sd_and_ddof1(self):
        # Bipolar Likert scale -2..+2, n=6, ddof=1, constant score 0 => mean="0.00", sd="0.00".
        zero_sd = check_discrete_grid(6, -2, 2, "0.00", "0.00", raters=1, ddof=1)
        self.assertTrue(zero_sd.compatible)
        self.assertEqual(zero_sd.witness_scores, (F(0),) * 6)

        # Sample SD (ddof=1) on [-2, 2] with [-2, -1, 0, 0, 1, 2] => mean=0, SS=10, s^2=2, s ~ 1.4142.
        bipolar = check_discrete_grid(6, -2, 2, "0.00", "1.41", raters=1, ddof=1)
        self.assertTrue(bipolar.compatible)
        self.assertIsNotNone(bipolar.witness_scores)
        b_mean = sum(bipolar.witness_scores) / 6
        b_var = sum((x - b_mean) ** 2 for x in bipolar.witness_scores) / 5
        self.assertGreaterEqual(b_var, F("1.405") ** 2)
        self.assertLessEqual(b_var, F("1.415") ** 2)

    def test_c4_out_of_range_means_and_full_search_budget_accounting(self):
        below = check_discrete_grid(5, 1, 5, "0.50")
        self.assertFalse(below.compatible)
        self.assertEqual(below.nearest_lattice_mean, F(1))
        self.assertEqual(below.mean_gap, F("0.495"))

        above = check_discrete_grid(5, 1, 5, "5.50")
        self.assertFalse(above.compatible)
        self.assertEqual(above.nearest_lattice_mean, F(5))
        self.assertEqual(above.mean_gap, F("0.495"))

        # C4 regression 1: DP bitset word budget exceeded raises BudgetLimitError (not ValueError).
        with self.assertRaises(BudgetLimitError):
            check_discrete_grid(10, 0, 10, "5.00", "4.90", max_grid_work=10)

        # C4 regression 2: 1,234 greedy transfers (2,467 key scans) must not run uncharged.
        with self.assertRaises(BudgetLimitError):
            check_discrete_grid(2, 0, 10000, "5000.00", "1234.00", max_grid_work=3)
        with self.assertRaises(BudgetLimitError):
            check_discrete_grid(2, 0, 10000, "5000.00", "1234.00", max_grid_work=2000)

        # With sufficient budget (3,000 > 2,469), the same query succeeds and finds [3766, 6234].
        ok_greedy = check_discrete_grid(2, 0, 10000, "5000.00", "1234.00", max_grid_work=3000)
        self.assertTrue(ok_greedy.compatible)
        self.assertEqual(ok_greedy.witness_scores, (F(3766), F(6234)))

        # Huge n rejected in O(1) before allocating length-n witness vector when budget is small.
        with self.assertRaises(BudgetLimitError):
            check_discrete_grid(10**9, 0, 10, "5.00", "0.00", max_grid_work=50)

    def test_exhaustive_equivalence_against_brute_force_lattice(self):
        # Exhaustively enumerate all nondecreasing 4-tuples in {0, 1, 2, 3, 4}^4
        # and check every candidate 2-decimal (mean, sd) query across sparse & dense regions.
        n = 4
        achievable: set[tuple[F, F]] = set()
        for tup in itertools.combinations_with_replacement(range(5), n):
            mu = F(sum(tup), n)
            var0 = sum((F(y) - mu) ** 2 for y in tup) / n
            achievable.add((mu, var0))

        for mean_txt in ("2.00", "2.25", "2.30", "1.75"):
            m_lo, m_hi = _half_ulp(mean_txt)
            for sd_cents in range(0, 210, 5):
                sd_txt = f"{sd_cents / 100:.2f}"
                s_lo, s_hi = _sd_box(sd_txt)
                brute = any(
                    m_lo <= mu <= m_hi and s_lo * s_lo <= var0 <= s_hi * s_hi
                    for mu, var0 in achievable
                )
                res = check_discrete_grid(n, 0, 4, mean_txt, sd_txt, raters=1, ddof=0)
                self.assertEqual(res.compatible, brute, f"Mismatch at mean={mean_txt}, sd={sd_txt}")
                if res.compatible:
                    self.assertIsNotNone(res.witness_scores)
                    w_mu = sum(res.witness_scores) / n
                    w_var = sum((x - w_mu) ** 2 for x in res.witness_scores) / n
                    self.assertIn((w_mu, w_var), achievable)

    def test_invalid_grid_inputs(self):
        for kwargs in (
            dict(n=0, min_score=0, max_score=10, mean="5.0"),
            dict(n=True, min_score=0, max_score=10, mean="5.0"),
            dict(n=5, min_score=5, max_score=5, mean="5.0"),
            dict(n=5, min_score=6, max_score=5, mean="5.0"),
            dict(n=5, min_score=0, max_score=10, mean="5.0", raters=0),
            dict(n=5, min_score=0, max_score=10, mean="5.0", ddof=2),
            dict(n=1, min_score=0, max_score=10, mean="5.0", sd="0.0", ddof=1),
            dict(n=5, min_score=0, max_score=10, mean="5.0", sd="-0.1"),
            dict(n=5, min_score=0, max_score=10, mean="5e0"),
            dict(n=5, min_score=0, max_score=10, mean="5.0", max_grid_work=0),
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                check_discrete_grid(**kwargs)


class CliAndHygieneTests(unittest.TestCase):
    def test_zero_bare_asserts(self):
        for path in (TOOL, Path(__file__).resolve()):
            tree = ast.parse(path.read_text("utf-8"), filename=str(path))
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {path}")

    def test_cli_determinism_across_optimization_levels(self):
        help_cmds = [
            ["--help"],
            ["d", "--help"],
            ["sstot", "--help"],
            ["grid", "--help"],
        ]
        for args in help_cmds:
            out_i = subprocess.check_output([sys.executable, "-B", "-I", str(TOOL), *args])
            out_o = subprocess.check_output([sys.executable, "-B", "-I", "-O", str(TOOL), *args])
            out_oo = subprocess.check_output([sys.executable, "-B", "-I", "-OO", str(TOOL), *args])
            self.assertEqual(out_i, out_o)
            self.assertEqual(out_i, out_oo)

        json_cmds = [
            [
                "d",
                "--group1", "31", "-5.89", "0.39",
                "--group2", "117", "-5.46", "0.47",
                "--reported", "-0.99",
                "--formula", "all",
                "--json",
            ],
            [
                "sstot",
                "--partition", "carbonyl", "60", "2.54", "0.56", "88", "3.23", "0.71",
                "--partition", "conjugation", "34", "2.50", "0.55", "114", "3.08", "0.71",
                "--ddof", "1",
                "--json",
            ],
            [
                "grid",
                "--n", "48",
                "--min-score", "0",
                "--max-score", "10",
                "--mean", "7.20",
                "--sd", "2.30",
                "--raters", "2",
                "--json",
            ],
        ]
        for args in json_cmds:
            out_i = subprocess.check_output([sys.executable, "-B", "-I", str(TOOL), *args])
            out_o = subprocess.check_output([sys.executable, "-B", "-I", "-O", str(TOOL), *args])
            out_oo = subprocess.check_output([sys.executable, "-B", "-I", "-OO", str(TOOL), *args])
            self.assertEqual(out_i, out_o)
            self.assertEqual(out_i, out_oo)
            payload = json.loads(out_i.decode("utf-8"))
            self.assertIn("check", payload)

    def test_cli_text_modes_and_cp1252_utf8_safety(self):
        # Omit `-I` so PYTHONUTF8=0 and PYTHONIOENCODING=cp1252 actually take effect on POSIX.
        env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
        base_args = [
            "sstot",
            "--partition", "分组α", "20,1.00,0.50", "30,2.00,0.60",
            "--partition", "分组β", "25,1.10,0.52", "25,2.10,0.58",
        ]
        for extra in ([], ["--json"]):
            normal = subprocess.check_output(
                [sys.executable, "-B", "-I", str(TOOL), *base_args, *extra],
                cwd=ROOT,
            )
            legacy = subprocess.run(
                [sys.executable, "-B", str(TOOL), *base_args, *extra],
                cwd=ROOT,
                capture_output=True,
                env=env,
            )
            self.assertEqual(legacy.returncode, 0, legacy.stderr)
            self.assertEqual(normal, legacy.stdout)
            decoded = legacy.stdout.decode("utf-8")
            self.assertIn("分组α", decoded)
            self.assertIn("分组β", decoded)
            self.assertNotIn("\r\n", decoded)

        # In-process StringIO call to main() without touching sys.stdout.reconfigure.
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli_main([*base_args, "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["check"], "sstot")
        self.assertTrue(parsed["shared_witness"])

        # Also exercise human-readable text output for `d` (with and without --reported) and `grid`.
        d_text = subprocess.run(
            [
                sys.executable, "-B", "-m", "tools.effect_size_bounds",
                "d", "--group1", "31", "-5.89", "0.39", "--group2", "117", "-5.46", "0.47",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(d_text.returncode, 0, d_text.stderr)
        self.assertTrue(d_text.stdout.startswith("bounds\n"))

        grid_text = subprocess.run(
            [
                sys.executable, "-B", "-m", "tools.effect_size_bounds",
                "grid", "--n", "48", "--min-score", "0", "--max-score", "10", "--mean", "7.20",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(grid_text.returncode, 0, grid_text.stderr)
        self.assertTrue(grid_text.stdout.startswith("incompatible\n"))
        self.assertIn("mean_gap: 1/300", grid_text.stdout)

    def test_cli_exit_code_2_vs_exit_code_3_separation(self):
        # Exit code 2: invalid syntax, non-decimal text, or domain violation.
        bad_cmds = [
            ["d", "--group1", "1", "1.0", "0.5", "--group2", "5", "0.0", "0.5"],
            ["d", "--group1", "1", "1.0", "0.5", "--group2", "5", "0.0", "0.5", "--formula", "population_d"],
            ["d", "--group1", "5", "1e2", "0.5", "--group2", "5", "0.0", "0.5"],
            ["sstot", "--partition", "only", "5", "1.0", "0.5", "5", "2.0", "0.5"],
            ["sstot", "--partition", "bad", "5", "1.0"],
            ["sstot", "--partition", "A", "2", "0.0", "1", "2", "0.0", "1", "--partition", "B", "2", "0", "1", "2", "0", "1", "--max-groups", "1_2"],
            ["grid", "--n", "5", "--min-score", "10", "--max-score", "5", "--mean", "5.0"],
            ["grid", "--n", "5", "--min-score", "0", "--max-score", "5", "--mean", "2.0", "--ddof", "2"],
        ]
        for args in bad_cmds:
            proc = subprocess.run(
                [sys.executable, "-B", "-I", str(TOOL), *args],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 2, f"Expected exit code 2 for {args}, got {proc.returncode}")
            self.assertEqual(proc.stdout, "")

        # Exit code 3: precision / work / serialization budget exceeded (incomplete check).
        budget_cmds = [
            [
                "grid", "--n", "2", "--min-score", "0", "--max-score", "10000",
                "--mean", "5000.00", "--sd", "1234.00", "--max-grid-work", "3", "--json",
            ],
            [
                "d", "--group1", "5", "1." + "0" * MAX_DECIMAL_DIGITS, "1.0",
                "--group2", "5", "0.0", "1.0", "--reported", "1.0",
            ],
            [
                "grid", "--n", "2", "--min-score", "0", "--max-score", "1",
                "--mean", "0.5", "--sd", "0.5", "--ddof", "0" * (MAX_DECIMAL_DIGITS + 1),
            ],
        ]
        for args in budget_cmds:
            proc = subprocess.run(
                [sys.executable, "-B", "-I", str(TOOL), *args],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 3, f"Expected exit code 3 for {args}, got {proc.returncode}")
            self.assertEqual(proc.stdout, "")
            self.assertIn("limit exceeded", proc.stderr)

        # Output serialization int_max_str_digits overflow also exits 3 with empty stdout.
        if sys.int_info.str_digits_check_threshold == 640:
            fine_mean = "2." + "0" * 197 + "3"
            fine_sd = "1." + "0" * 197 + "7"
            ser_proc = subprocess.run(
                [
                    sys.executable, "-B", str(TOOL),
                    "d", "--group1", "129", fine_mean, fine_sd,
                    "--group2", "129", "0", "3",
                    "--formula", "hedges_g", "--json",
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONINTMAXSTRDIGITS": "640"},
            )
            self.assertEqual(ser_proc.returncode, 3, ser_proc.stderr)
            self.assertEqual(ser_proc.stdout, "")
            self.assertIn("output serialization limit exceeded", ser_proc.stderr)


if __name__ == "__main__":
    unittest.main()
