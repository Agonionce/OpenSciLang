"""Unit tests for Issue #20 (parallel-model) busbar and quantization boundaries."""

import ast
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import contribute
import swarm
from tools import parallel_model_boundaries as pmb


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "tools" / "parallel_model_boundaries.py"
TEST_PATH = ROOT / "tests" / "test_parallel_model_boundaries.py"
CONTRIB_PATH = ROOT / "contributions" / "parallel-model" / "busbar-feed-and-quantization.json"


class ParallelModelBoundariesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = pmb.build_report()

    def test_require_raises_value_error(self):
        with self.assertRaisesRegex(ValueError, "boom"):
            pmb.require(False, "boom")
        pmb.require(True, "unused")

    def test_benchmark_issue20(self):
        b = self.report["benchmark"]
        self.assertEqual(b["inputs"], {"R1_ohm": 3, "R2_ohm": 5, "V_V": 15})
        self.assertEqual((b["I1_A"], b["I2_A"], b["I_total_A"]), ("5", "3", "8"))
        self.assertEqual(b["R_p_ohm"]["exact"], "15/8")
        self.assertTrue(b["R_p_lt_min_branch"])
        self.assertEqual(b["R_s_ohm"]["exact"], "8")
        self.assertEqual(b["series_same_V_current_A"]["exact"], "15/8")
        self.assertEqual(b["series_same_I_voltage_V"]["exact"], "64")
        self.assertEqual(b["R_s_over_R_p"]["exact"], "64/15")

    def test_busbar_nodal_and_closed_forms(self):
        bb = self.report["busbar_two_rail"]
        self.assertEqual(bb["closed_form_grid_checked"], 576)
        self.assertEqual(bb["nodal_solver_grid_checked"], 576)
        self.assertEqual(bb["nodal_solves_in_grid"], 2304)
        self.assertEqual(bb["reciprocity_pairs_in_grid"], 1152)

        i20 = bb["issue20_r1_3_5_1"]
        lad = i20["ladder_feed_A1_B1"]
        self.assertEqual(lad["R_lad_ohm"]["exact"], "21/10")
        self.assertEqual(lad["R_lad_rel_error_pct"], 12.0)
        self.assertEqual(lad["R_trans_A2B2_ohm"]["exact"], "3/2")
        self.assertEqual(lad["R_trans_rel_error_pct"], -20.0)
        self.assertEqual(lad["R_lad_swapped_ohm"]["exact"], "5/2")
        self.assertEqual(lad["R_lad_commutativity_diff_ohm"]["exact"], "-2/5")
        self.assertEqual((lad["I1_A"]["exact"], lad["I2_A"]["exact"], lad["I_src_A"]["exact"]), ("5", "15/7", "50/7"))
        self.assertEqual((lad["V_R1_V"]["exact"], lad["V_R2_V"]["exact"]), ("15", "75/7"))
        self.assertEqual(lad["I1_over_I2"]["exact"], "7/3")
        self.assertEqual(lad["power_W"]["exact"], "750/7")
        self.assertTrue(lad["strict_bracket_holds"])
        self.assertEqual((lad["kcl_residual_A"], lad["power_residual_W"]), ("0", "0"))

        diag = i20["diagonal_feed_A1_B2"]
        self.assertEqual(diag["R_diag_ohm"]["exact"], "12/5")
        self.assertEqual(diag["R_diag_rel_error_pct"], 28)
        self.assertEqual(diag["R_sense_A2B1_ohm"]["exact"], "7/5")
        self.assertEqual(diag["V_A2_minus_V_B1_V"]["exact"], "35/4")
        self.assertEqual((diag["V_R1_V"]["exact"], diag["V_R2_V"]["exact"]), ("45/4", "25/2"))
        self.assertEqual(diag["power_W"]["exact"], "375/4")
        self.assertEqual((diag["I1_A"]["exact"], diag["I2_A"]["exact"], diag["I_src_A"]["exact"]), ("15/4", "5/2", "25/4"))
        self.assertEqual(diag["I1_over_I2"]["exact"], "3/2")
        self.assertEqual(diag["R_diag_minus_mean_ladder_ohm"]["exact"], "1/10")
        self.assertTrue(diag["commutative"])
        self.assertEqual((diag["kcl_residual_A"], diag["power_residual_W"]), ("0", "0"))

        matched = bb["matched_control_4_4_1_12V"]
        self.assertEqual(matched["ideal_parallel_ohm"]["exact"], "2")
        self.assertEqual(matched["ladder_feed_A1_B1"]["R_lad_ohm"]["exact"], "12/5")
        self.assertEqual((matched["ladder_feed_A1_B1"]["I1_A"]["exact"], matched["ladder_feed_A1_B1"]["I2_A"]["exact"]), ("3", "2"))
        self.assertEqual(matched["ladder_feed_A1_B1"]["I1_over_I2"]["exact"], "3/2")
        self.assertEqual(matched["diagonal_feed_A1_B2"]["I1_over_I2"]["exact"], "1")

        self.assertEqual(bb["sense_zero_1_1_1_4V"]["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["exact"], "0")
        self.assertEqual(bb["sense_negative_1_1_2_6V"]["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["exact"], "-1/2")

        l0 = bb["limit_control_r0_3_5_0_15V"]
        self.assertEqual(l0["ladder_feed_A1_B1"]["R_lad_ohm"]["exact"], "15/8")
        self.assertEqual(l0["ladder_feed_A1_B1"]["R_trans_A2B2_ohm"]["exact"], "15/8")
        self.assertEqual(l0["diagonal_feed_A1_B2"]["R_diag_ohm"]["exact"], "15/8")
        self.assertEqual(l0["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["exact"], "15/8")
        self.assertEqual(l0["ladder_feed_A1_B1"]["V_R1_V"]["exact"], "15")
        self.assertEqual(l0["ladder_feed_A1_B1"]["V_R2_V"]["exact"], "15")

    def test_reciprocal_ports_hold_current_and_load_fixed(self):
        case = self.report["busbar_two_rail"]["issue20_r1_3_5_1"]
        for feed, drive, sense, voltage, measured, transfer, resistance, power in (
            ("ladder_feed_A1_B1", ["A2", "B2"], ["A1", "B1"], "125/7", "75/7", "3/2", "5/2", "6250/49"),
            ("diagonal_feed_A1_B2", ["A2", "B1"], ["A1", "B2"], "15", "35/4", "7/5", "12/5", "375/4"),
        ):
            with self.subTest(feed=feed):
                forward = case[feed]
                back = forward["reciprocal"]
                self.assertEqual((back["drive"], back["sense"]), (drive, sense))
                self.assertEqual(back["I_src_A"], forward["I_src_A"])
                self.assertEqual(back["V_src_V"]["exact"], voltage)
                self.assertEqual(back["V_sense_V"]["exact"], measured)
                self.assertEqual(back["loaded_transresistance_ohm"]["exact"], transfer)
                self.assertEqual(back["driving_point_ohm"]["exact"], resistance)
                self.assertEqual(back["power_W"]["exact"], power)
                self.assertEqual((back["kcl_residual_A"], back["power_residual_W"]), ("0", "0"))

    def test_removing_R2_changes_the_measurement(self):
        nodes = ("A1", "A2", "B1", "B2")
        edges = pmb.busbar_edges(Fraction(3), Fraction(5), Fraction(1))
        unloaded = [edge for edge in edges if edge[0] != "R2"]
        loaded = pmb.solve_nodal_kcl(nodes, edges, "A1", "B1", Fraction(1))
        open_port = pmb.solve_nodal_kcl(nodes, unloaded, "A1", "B1", Fraction(1))
        self.assertEqual(loaded.edge_currents["R2"], Fraction(3, 10))
        self.assertEqual(loaded.transfer("A2", "B2"), Fraction(3, 2))
        self.assertEqual(open_port.transfer("A2", "B2"), 3)
        self.assertEqual(open_port.edge_currents["top_rail"], 0)

    def test_signed_transfer_and_position_dependence(self):
        swapped = pmb.analyze_busbar_case(5, 3, 1, 15)
        self.assertEqual(swapped["ladder_feed_A1_B1"]["R_lad_ohm"]["exact"], "5/2")
        self.assertEqual(swapped["ladder_feed_A1_B1"]["R_trans_A2B2_ohm"]["exact"], "3/2")
        self.assertEqual(swapped["diagonal_feed_A1_B2"]["R_diag_ohm"]["exact"], "12/5")
        nodes = ("A1", "A2", "B1", "B2")
        for r, expected in ((Fraction(1, 2), Fraction(1, 4)), (1, 0), (2, Fraction(-1, 2))):
            edges = pmb.busbar_edges(Fraction(1), Fraction(1), Fraction(r))
            for drive, sense in ((("A1", "B2"), ("A2", "B1")), (("A2", "B1"), ("A1", "B2"))):
                solved = pmb.solve_nodal_kcl(nodes, edges, *drive, Fraction(4))
                self.assertEqual(solved.transfer(*sense), expected)
                self.assertEqual(solved.transfer(*reversed(sense)), -expected)
                self.assertEqual(solved.driving_point - expected, r)
                self.assertEqual(solved.power_in, 8 * (1 + r))

    def test_nodal_solver_rejects_out_of_contract_inputs(self):
        with self.assertRaises(ValueError):
            pmb.solve_nodal_kcl(("A", "B"), [("short", "A", "B", Fraction(0))], "A", "B", Fraction(5))
        with self.assertRaises(ValueError):
            pmb.solve_nodal_kcl(("A", "B"), [("neg", "A", "B", Fraction(-1))], "A", "B", Fraction(5))
        with self.assertRaises(ValueError):
            pmb.solve_linear_fraction([[Fraction(1), Fraction(1)], [Fraction(2), Fraction(2)]], [Fraction(1), Fraction(2)])

    def test_u16_wraparound(self):
        uw = self.report["u16_product_wraparound"]
        self.assertEqual((uw["min_equal_max_sum_witness"]["R1_ohm"], uw["min_equal_max_sum_witness"]["R2_ohm"]), (256, 256))
        self.assertEqual(uw["min_equal_max_sum_witness"]["wrapped_R_floor_ohm"], 0)
        self.assertEqual((uw["min_r1_witness"]["R1_ohm"], uw["min_r1_witness"]["R2_ohm"]), (2, 32768))
        self.assertEqual(uw["min_r1_witness"]["wrapped_R_floor_ohm"], 0)
        self.assertEqual((uw["min_r1_3_witness"]["R1_ohm"], uw["min_r1_3_witness"]["R2_ohm"]), (3, 21846))
        self.assertEqual(uw["min_r1_3_witness"]["wrapped_product_mod_65536"], 2)

        w300 = uw["nonzero_insidious_witness"]
        self.assertEqual((w300["R1_ohm"], w300["R2_ohm"]), (300, 300))
        self.assertEqual(w300["true_product"], 90000)
        self.assertEqual(w300["wrapped_product_mod_65536"], 24464)
        self.assertEqual(w300["wrapped_R_exact_ohm"]["exact"], "3058/75")
        self.assertEqual(w300["wrapped_R_floor_ohm"], 40)
        self.assertEqual(w300["lower_bound_min_half_ohm"]["exact"], "150")
        self.assertTrue(w300["violates_lower_bound"])
        self.assertTrue(w300["exact_wrapped_violates_lower_bound"])

        gs = uw["grid_stats"]
        self.assertEqual(gs["ordered_pairs_total"], 262144)
        self.assertEqual(gs["unordered_pairs_total"], 131328)
        self.assertEqual(gs["wrapping_ordered_pairs"], 106125)
        self.assertEqual(gs["wrapping_unordered_pairs"], 53191)
        self.assertEqual(gs["zero_wrapped_exact_ordered"], 8)
        self.assertEqual(gs["zero_wrapped_floor_ordered"], 1541)
        self.assertEqual(gs["nonzero_wrapped_floor_ordered"], 104584)
        self.assertEqual(gs["violates_min_half_floor_ordered"], 106125)
        self.assertEqual(gs["violates_min_half_exact_ordered"], 106125)
        self.assertEqual(uw["denominator_wrap_note"]["wrapped_sum_mod_65536"], 0)

    def test_pure_u16_and_widened_sum_same_product(self):
        uw = self.report["u16_product_wraparound"]
        pure = uw["pure_u16"]
        for case, numerator in ((uw["denominator_wrap_note"], 65535), (pure["zero_over_zero"], 0)):
            self.assertTrue(case["pure_u16_division_by_zero"])
            self.assertEqual(case["wrapped_product_mod_65536"], numerator)
            self.assertNotIn("pure_u16_exact_ohm", case)
            self.assertNotIn("pure_u16_floor_ohm", case)
        for key, wide, narrow, floor in (
            ("above_min_below_max", "65534/65537", "65534", 65534),
            ("above_both", "65202/65537", "65202", 65202),
            ("below_both", "1/131070", "1/65534", 0),
        ):
            case = pure[key]
            self.assertEqual(case["wrapped_R_exact_ohm"]["exact"], wide)
            self.assertEqual(case["pure_u16_exact_ohm"]["exact"], narrow)
            self.assertEqual(case["pure_u16_floor_ohm"], floor)
            a, b = case["R1_ohm"], case["R2_ohm"]
            self.assertLess(Fraction(wide), Fraction(a * b, 2 * (a + b)))
            self.assertEqual(Fraction(narrow), Fraction((a * b) & 65535, (a + b) & 65535))
        self.assertLess(pure["above_min_below_max"]["pure_u16_floor_ohm"], 65535)
        self.assertGreater(pure["above_both"]["pure_u16_floor_ohm"], 65174)

    def test_full_wrapped_sum_partition(self):
        counts = self.report["u16_product_wraparound"]["pure_u16"]["partition"]
        self.assertEqual(counts["zero_denominator_distinct_unordered"], 32767)
        self.assertEqual(counts["zero_denominator_equal_unordered"], 1)
        self.assertEqual(counts["zero_over_zero_unordered"], 128)
        self.assertEqual(counts["nonzero_over_zero_unordered"], 32640)
        self.assertEqual(counts["positive_denominator_unordered"], 1073709056)
        self.assertEqual(counts["pairs_checked_individually"], 335584)
        self.assertEqual(counts["pairs_below_min_by_bound"], 1073373472)
        self.assertEqual(counts["exact_above_min_unordered"], 172638)
        self.assertEqual(counts["floor_above_min_unordered"], 172438)
        # Only d=1 can exceed b. Put x=a-1. A multiple of M must
        # lie strictly between x² and x(x+1). The upper endpoint
        # cannot be a multiple of M since its only even factor is < M.
        m = 65536
        above = [x + 1 for x in range(1, m // 2) if x * x // m < x * (x + 1) // m]
        self.assertEqual(above[0], 363)
        self.assertEqual(len(above), 8001)
        self.assertEqual(counts["above_max_unordered"], len(above))

    def test_conductance_quantization(self):
        cq = self.report["conductance_quantization"]
        stats = cq["verification_stats"]["S_1000_exhaustive_R1_1_200_R2_R1_1050"]
        self.assertEqual(stats["pairs_checked"], 190100)
        self.assertEqual(stats["g2_zero_pairs"], 10000)
        self.assertEqual(stats["exact_ge_R1_pairs"], 10000)
        self.assertEqual(stats["floor_ge_R1_pairs"], 10000)
        self.assertEqual(stats["exact_gt_R1_pairs"], 9350)
        self.assertEqual(stats["floor_gt_R1_pairs"], 7100)
        self.assertEqual((stats["strict_exact_rows"], stats["strict_floor_rows"]), (187, 142))
        self.assertEqual(stats["theorem_exceptions"], 0)

        band = cq["verification_stats"]["S_1000_full_R1_1_1000_boundary_band"]
        self.assertEqual(band["pairs_checked"], 5994)
        self.assertEqual(band["theorem_exceptions"], 0)
        self.assertEqual(band["divisors_of_1000_count"], 16)
        self.assertEqual((band["g2_zero_pairs"], band["exact_gt_R1_pairs"], band["floor_gt_R1_pairs"]),
                         (2000, 1968, 1876))
        spot = cq["verification_stats"]["S_65536_boundary"]
        self.assertEqual((spot["pairs_checked"], spot["theorem_exceptions"]), (14, 0))
        self.assertEqual((spot["g2_zero_pairs"], spot["exact_gt_R1_pairs"], spot["floor_gt_R1_pairs"]),
                         (5, 3, 1))

        fm1 = cq["failure_mode_1_ghost_open"]
        self.assertEqual(fm1["S1000_valid_300_1000"]["R_q_exact_ohm"]["exact"], "250")
        self.assertEqual(fm1["S1000_ghost_300_1001"]["R_q_exact_ohm"]["exact"], "1000/3")
        self.assertEqual(fm1["S1000_ghost_300_1001"]["R_q_floor_ohm"], 333)
        self.assertEqual(fm1["S1000_silent_vanish_250_1001"]["R_q_exact_ohm"]["exact"], "250")
        self.assertEqual(fm1["Q16_valid_1000_65536"]["R_q_exact_ohm"]["exact"], "32768/33")
        self.assertEqual(fm1["Q16_ghost_1000_65537"]["R_q_exact_ohm"]["exact"], "65536/65")
        self.assertEqual(fm1["Q16_ghost_1000_65537"]["R_q_floor_ohm"], 1008)
        self.assertEqual(fm1["Q16_exact_gt_floor_eq_10_65537"]["R_q_exact_ohm"]["exact"], "65536/6553")
        self.assertEqual(fm1["Q16_exact_gt_floor_eq_10_65537"]["R_q_floor_ohm"], 10)

        fs = cq["failure_mode_2_fake_short"]
        self.assertEqual((fs["g1"], fs["g2"]), (1000, 1))
        self.assertEqual(fs["R_q_exact_ohm"]["exact"], "1000/1001")
        self.assertEqual(fs["true_R_p_ohm"]["exact"], "1000/1001")
        self.assertEqual(fs["R_q_floor_ohm"], 0)
        self.assertEqual((1 * 1000) // (1 + 1000), 0)

        dual = cq["harmonic_inversion_dual_120_360"]
        self.assertEqual((dual["g1"], dual["g2"], dual["g_total"]), (8, 2, 10))
        self.assertEqual((dual["R_q_floor_ohm"], dual["true_R_p_ohm"]["exact"]), (100, "90"))

        self.assertTrue(cq["failure_mode_3_total_conductance_zero"]["division_by_zero"])
        self.assertEqual(cq["failure_mode_3_total_conductance_zero"]["g_total"], 0)
        self.assertNotIn("R_q_exact_ohm", cq["failure_mode_3_total_conductance_zero"])

    def test_s65536_boundary_input_and_product_bitwidths(self):
        u16_max = (1 << 16) - 1
        u32_max = (1 << 32) - 1
        boundary_pairs = [
            (a, b)
            for a in (1, 10, 100, 1000, 65536)
            for b in (65535, 65536, 65537)
            if b >= a
        ]
        self.assertEqual(len(boundary_pairs), 14)
        self.assertEqual(sum(b > u16_max for _, b in boundary_pairs), 10)

        named_examples = [
            ((1000, 65536), 65_536_000),
            ((1000, 65537), 65_537_000),
            ((10, 65537), 655_370),
        ]
        for (r1, r2), expected_product in named_examples:
            self.assertIn((r1, r2), boundary_pairs)
            self.assertGreater(r2, u16_max)
            self.assertEqual(r1 * r2, expected_product)
            self.assertLessEqual(r1 * r2, u32_max)

        above_u32 = [(r1, r2, r1 * r2) for r1, r2 in boundary_pairs if r1 * r2 > u32_max]
        self.assertEqual(
            above_u32,
            [
                (65536, 65536, 4_294_967_296),
                (65536, 65537, 4_295_032_832),
            ],
        )

        limitation = contribute.read(CONTRIB_PATH)["draft"]["limitations"][1]
        self.assertIn("10 of the 14 boundary pairs have R2 outside the u16 input range.", limitation)
        self.assertIn("The products of all three named examples fit in u32.", limitation)
        self.assertIn("Only (65536, 65536) and (65536, 65537) have R1 × R2 above the u32 maximum.", limitation)

    def test_strict_floor_equality_and_neighboring_remainders(self):
        ghost = self.report["conductance_quantization"]["failure_mode_1_ghost_open"]
        for row, g1, rem, exact, floor in (
            (ghost["S1000_rem_lt_g1_38_1001"], 26, 12, "500/13", 38),
            (ghost["S1000_rem_eq_g1_39_1001"], 25, 25, "40", 40),
            (ghost["S1000_ghost_300_1001"], 3, 100, "1000/3", 333),
        ):
            self.assertEqual((row["g1"], row["rem"]), (g1, rem))
            self.assertEqual((row["R_q_exact_ohm"]["exact"], row["R_q_floor_ohm"]), (exact, floor))
            self.assertEqual(row["floor_gt_R1"], rem >= g1)

    def test_criteria_also_hold_for_unsorted_pairs_and_small_scales(self):
        for scale in range(1, 31):
            pairs = [(a, b) for a in range(1, scale + 1) for b in range(1, scale + 3)]
            stats = pmb._check_conductance(scale, pairs)
            exact = [Fraction(scale, scale // a + scale // b) - a for a, b in pairs]
            self.assertEqual(stats["exact_gt_R1_pairs"], sum(x > 0 for x in exact))
            self.assertEqual(stats["floor_gt_R1_pairs"], sum(x >= 1 for x in exact))
            self.assertEqual(stats["g2_zero_pairs"], 2 * scale)

    def test_isolated_cli_and_optimize_flag_byte_identical(self):
        proc_norm = subprocess.run(
            [sys.executable, "-I", str(SCRIPT_PATH), "--json"],
            capture_output=True,
            check=True,
        )
        proc_opt = subprocess.run(
            [sys.executable, "-I", "-O", str(SCRIPT_PATH), "--json"],
            capture_output=True,
            check=True,
        )
        self.assertEqual(proc_norm.stdout, proc_opt.stdout)
        parsed = json.loads(proc_norm.stdout.decode("utf-8"))
        self.assertFalse(parsed["rattle_build_executed"])
        self.assertEqual(parsed, self.report)

        text_out = pmb.format_text_report(self.report)
        self.assertIn("rattle_build_executed: false", text_out)
        self.assertIn("(A1,B1) <-> (A2,B2)    3/2 = 3/2", text_out)
        self.assertIn("(363,65174) gives 65202 Ohm > 65174 Ohm.", text_out)

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        env["PYTHONUTF8"] = "0"
        proc_norm_txt = subprocess.run(
            [sys.executable, "-I", str(SCRIPT_PATH)],
            capture_output=True,
            check=True,
        )
        proc_legacy_txt = subprocess.run(
            [sys.executable, str(SCRIPT_PATH)],
            capture_output=True,
            check=True,
            env=env,
        )
        self.assertEqual(proc_legacy_txt.stdout, proc_norm_txt.stdout)
        proc_legacy = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--json"],
            capture_output=True,
            check=True,
            env=env,
        )
        self.assertIn("§10.2".encode("utf-8"), proc_legacy.stdout)
        self.assertEqual(json.loads(proc_legacy.stdout.decode("utf-8")), self.report)

    def test_no_bare_asserts_stdlib_only_and_no_local_paths(self):
        script_src = SCRIPT_PATH.read_text(encoding="utf-8")
        tree = ast.parse(script_src)
        assert_nodes = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
        self.assertEqual(assert_nodes, [], "tools/parallel_model_boundaries.py must not contain assert statements")
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], sys.stdlib_module_names)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                self.assertIn(node.module.split(".")[0], sys.stdlib_module_names)

        for path in (SCRIPT_PATH, TEST_PATH, CONTRIB_PATH):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("/Users" + "/", text, f"local filesystem path leaked in {path.name}")
            self.assertNotIn("C:\\" + "Users\\", text, f"local filesystem path leaked in {path.name}")

    def test_contribution_record_schema_and_scope(self):
        raw = CONTRIB_PATH.read_bytes()
        self.assertLessEqual(len(raw), 131072)
        record = contribute.read(CONTRIB_PATH)
        tasks, _ = swarm.load_catalog(ROOT / "catalog.json")
        contribute.check(record, "parallel-model", tasks)
        self.assertEqual(record["task"], "parallel-model")
        self.assertEqual(record["source"], "resistors")
        self.assertEqual(record["kind"], "counterexample")

        draft = record["draft"]
        artifact = draft["artifact"]
        self.assertIn("rational-closure.json", artifact)
        self.assertIn("kernel/parallel_io", artifact)
        self.assertIn("loaded four-terminal transresistances", artifact)
        self.assertIn("https://github.com/Ephemeral6/OpenSciLang/issues/20", "\n".join(draft["evidence"]))

    def test_record_tables_recompute_exactly(self):
        artifact = contribute.read(CONTRIB_PATH)["draft"]["artifact"]
        nodes = ("A1", "A2", "B1", "B2")
        edges = pmb.busbar_edges(Fraction(3), Fraction(5), Fraction(1))
        drives = set()
        wraps = ticks = 0
        for line in artifact.splitlines():
            if not line.startswith("| "):
                continue
            first, *cells = [cell.strip() for cell in line.split("|")[1:-1]]
            if first.startswith("A"):
                current, resistance, sense, reading, transfer = cells
                drives.add(first)
                solved = pmb.solve_nodal_kcl(nodes, edges, *first.split(","), Fraction(current))
                self.assertEqual(solved.driving_point, Fraction(resistance))
                self.assertEqual(solved.voltage(*sense.split(",")), Fraction(reading))
                self.assertEqual(solved.transfer(*sense.split(",")), Fraction(transfer))
            elif first.startswith("(") and first[1].isdigit():
                a, b = map(int, first[1:-1].split(","))
                n, d = (a * b) & 65535, (a + b) & 65535
                narrow = str(Fraction(n, d)) if d else f"{n}/0"
                self.assertEqual(cells, [str(Fraction(a * b, a + b)), str(Fraction(n, a + b)), narrow])
                wraps += 1
            elif first.isdigit():
                g1, rem = divmod(1000, int(first))
                self.assertEqual(cells, [str(g1), str(rem), str(Fraction(1000, g1)), str(1000 // g1)])
                ticks += 1
        self.assertEqual(drives, {"A1,B1", "A2,B2", "A1,B2", "A2,B1"})
        self.assertEqual((wraps, ticks), (7, 3))


if __name__ == "__main__":
    unittest.main()
