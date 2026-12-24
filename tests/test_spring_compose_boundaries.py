"""Unit tests for tools/spring_compose_boundaries.py (Issue #19)."""

from __future__ import annotations

import ast
from fractions import Fraction as Q
from itertools import product
import json
from math import floor
import os
from pathlib import Path
import subprocess
import sys
import unittest

import contribute
import swarm
from tools import spring_compose_boundaries as model

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "spring_compose_boundaries.py"
TEST_FILE = ROOT / "tests" / "test_spring_compose_boundaries.py"
CONTRIBUTION = (
    ROOT
    / "contributions"
    / "spring-compose"
    / "self-weight-preload-and-quantization.json"
)


class SpringComposeBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = model.build_report()

    def test_first_check_benchmark_and_parallel_comparison(self) -> None:
        bench = self.report["benchmark"]
        ser = bench["series"]
        wrong = bench["wrong_stiffness_sum"]
        par = bench["parallel_equal_extension"]

        self.assertEqual(ser["c1_m_per_n"], "1/120")
        self.assertEqual(ser["c2_m_per_n"], "1/360")
        self.assertEqual(ser["c1_mm_per_n"], "25/3")
        self.assertEqual(ser["c2_mm_per_n"], "25/9")
        self.assertEqual(ser["c_s_m_per_n"], "1/90")
        self.assertEqual(ser["c_s_mm_per_n"], "100/9")
        self.assertEqual(ser["k_s_n_per_m"], "90")
        self.assertEqual(ser["x1_m"], "3/40")
        self.assertEqual(ser["x2_m"], "1/40")
        self.assertEqual(ser["x_s_m"], "1/10")
        self.assertEqual(ser["e1_j"], "27/80")
        self.assertEqual(ser["e2_j"], "9/80")
        self.assertEqual(ser["e_total_j"], "9/20")

        self.assertEqual(wrong["k_add_n_per_m"], "480")
        self.assertEqual(wrong["x_add_m"], "3/160")
        self.assertEqual(wrong["ratio_x_s_over_x_add"], "16/3")

        self.assertEqual(par["f1_n"], "9/4")
        self.assertEqual(par["f2_n"], "27/4")
        self.assertEqual(par["x_p_m"], "3/160")
        self.assertEqual(par["e_total_j"], "27/320")

    def test_heavy_spring_riemann_convergence_and_order_break(self) -> None:
        k1, k2, w1, w2, force = Q(120), Q(360), Q(6), Q(6), Q(9)
        closed_1 = model.single_heavy_stretch(k1, w1, force + w2)
        closed_2 = model.single_heavy_stretch(k2, w2, force)
        self.assertEqual(closed_1, Q(3, 20))
        self.assertEqual(closed_2, Q(1, 30))

        for n in range(1, 17):
            left = model.riemann_heavy_stretch(k1, w1, force + w2, n, "left")
            mid = model.riemann_heavy_stretch(k1, w1, force + w2, n, "midpoint")
            right = model.riemann_heavy_stretch(k1, w1, force + w2, n, "right")
            self.assertEqual(mid, closed_1)
            self.assertLess(left, mid)
            self.assertLess(mid, right)
            width = right - left
            self.assertEqual(width, Q(w1, k1 * n))
            self.assertEqual(model.riemann_heavy_stretch(k2, w2, force, n, "midpoint"), closed_2)

        dl_12 = model.heavy_series_stretch(k1, w1, k2, w2, force)
        dl_21 = model.heavy_series_stretch(k2, w2, k1, w1, force)
        self.assertEqual(dl_12, Q(11, 60))
        self.assertEqual(dl_21, Q(3, 20))
        self.assertEqual(dl_12 - dl_21, Q(1, 30))
        self.assertEqual(force / dl_12, Q(540, 11))
        self.assertEqual(force / dl_21, Q(60))

        # Order difference is load-independent and tangent compliance stays 1/90 m/N.
        for f_val in (Q(0), Q(1, 2), Q(5), Q(20)):
            a = model.heavy_series_stretch(k1, w1, k2, w2, f_val)
            b = model.heavy_series_stretch(k2, w2, k1, w1, f_val)
            self.assertEqual(a - b, Q(1, 30))
            step = Q(3, 5)
            self.assertEqual(
                (model.heavy_series_stretch(k1, w1, k2, w2, f_val + step) - a) / step,
                Q(1, 90),
            )
            self.assertEqual(
                (model.heavy_series_stretch(k2, w2, k1, w1, f_val + step) - b) / step,
                Q(1, 90),
            )
            if f_val > 0:
                self.assertLess(f_val / a, 90)
                self.assertLess(f_val / b, 90)

        # Commutativity-restored control: k1*W1 == k2*W2 == 1080.
        c12 = model.heavy_series_stretch(k1, Q(9), k2, Q(3), force)
        c21 = model.heavy_series_stretch(k2, Q(3), k1, Q(9), force)
        c12_0 = model.heavy_series_stretch(k1, Q(9), k2, Q(3), Q(0))
        self.assertEqual(c12, Q(1, 6))
        self.assertEqual(c21, Q(1, 6))
        self.assertEqual(c12 - c21, 0)
        self.assertEqual(force / (c12 - c12_0), Q(90))

        ew = self.report["self_weight"]["equal_weight_counterexample"]
        cc = self.report["self_weight"]["commutativity_restored_control"]
        self.assertEqual(ew["order_1_over_2_load_over_total_extension_n_per_m"]["exact"], "540/11")
        self.assertEqual(ew["order_2_over_1_load_over_total_extension_n_per_m"]["exact"], "60")
        self.assertEqual(ew["equilibrium_secant_0_to_9n_n_per_m"], "90")
        self.assertEqual(cc["load_over_total_extension_at_9n_n_per_m"], "54")
        self.assertEqual(cc["equilibrium_secant_0_to_9n_n_per_m"], "90")

    def test_distributed_energies_from_tension_and_vertical_drop(self) -> None:
        # Independent integration over u, measured up from the bottom.
        # Simpson's rule integrates both quadratic densities exactly.
        for kt, wt, kb, wb in ((120, 6, 360, 6), (360, 6, 120, 6), (120, 9, 360, 3), (360, 3, 120, 9)):
            for force in (0, 9, Q(25, 2)):
                with self.subTest(top=kt, weight=wt, force=force):
                    elastic = gravity = drop = Q(0)
                    for k, w, tension in ((kt, wt, force + wb), (kb, wb, force)):
                        top_force = tension + w
                        for u, coefficient in ((Q(0), 1), (Q(1, 2), 4), (Q(1), 1)):
                            local_force = tension + w * u
                            # Integrate the linear tension from this slice to the top.
                            y = drop + (1 - u) * (top_force + local_force) / (2 * k)
                            elastic += Q(coefficient, 6) * local_force**2 / (2 * k)
                            gravity -= Q(coefficient, 6) * w * y
                        drop += (tension + Q(w, 2)) / k
                    state = model.check_heavy_equilibrium(Q(kt), Q(wt), Q(kb), Q(wb), Q(force))
                    self.assertEqual(state, (elastic, gravity, -force * drop))
                    self.assertEqual(state.total, -elastic)

    def test_stationary_potential_and_work_from_hanging_zero(self) -> None:
        h = Q(1, 700)
        for kt, kb, xt, xb, strain, gravity, load, tare, gain, fall in (
            (120, 360, Q(3, 20), Q(1, 30), Q(47, 30), -Q(89, 60), -Q(33, 20), Q(11, 30), Q(6, 5), Q(3, 4)),
            (360, 120, Q(1, 20), Q(1, 10), Q(16, 15), -Q(47, 60), -Q(27, 20), Q(1, 6), Q(9, 10), Q(9, 20)),
        ):
            with self.subTest(top=kt):
                springs = (Q(kt), Q(6), Q(kb), Q(6))
                p = model.heavy_series_potential(*springs, Q(9), xt, xb)
                self.assertEqual(p, (strain, gravity, load))
                for dx, dy in ((h, 0), (-h, 0), (0, h), (0, -h), (h, -h)):
                    shifted = model.heavy_series_potential(*springs, Q(9), xt + dx, xb + dy)
                    self.assertEqual(shifted.total - p.total, (kt * dx**2 + kb * dy**2) / 2)
                unloaded = model.check_heavy_equilibrium(*springs, Q(0))
                self.assertEqual(unloaded.elastic, tare)
                self.assertEqual(p.elastic - tare, gain)
                self.assertEqual(unloaded.spring_gravity - p.spring_gravity, fall)
                self.assertEqual(gain - fall, Q(9, 20))

    def test_heavy_parallel_unloaded_internal_mismatch(self) -> None:
        k1, k2, w1, w2 = Q(120), Q(360), Q(6), Q(6)
        unloaded = model.heavy_parallel_state(k1, w1, k2, w2, Q(0))
        self.assertEqual(unloaded["x_m"], Q(1, 80))
        self.assertEqual(unloaded["t1_n"], Q(-3, 2))
        self.assertEqual(unloaded["t2_n"], Q(3, 2))

        taut = model.heavy_parallel_state(k1, w1, k2, w2, Q(6))
        self.assertEqual(taut["x_m"], Q(1, 40))
        self.assertEqual(taut["t1_n"], 0)
        self.assertEqual(taut["t2_n"], 6)

        loaded = model.heavy_parallel_state(k1, w1, k2, w2, Q(9))
        swapped = model.heavy_parallel_state(k2, w2, k1, w1, Q(9))
        self.assertEqual(loaded["x_m"], swapped["x_m"])
        self.assertEqual(loaded["x_m"], Q(1, 32))
        self.assertEqual(loaded["t1_n"], Q(3, 4))
        self.assertEqual(loaded["t2_n"], Q(33, 4))

    def test_preload_bottoming_and_unequal_free_lengths(self) -> None:
        k1, k2 = Q(120), Q(360)

        # Opening forces and the two component energies.
        f0_1, f0_2 = Q(3), Q(6)
        self.assertEqual(model.preload_series_stretch(k1, f0_1, k2, f0_2, Q(0))[2], 0)
        self.assertEqual(model.preload_series_stretch(k1, f0_1, k2, f0_2, Q(3))[2], 0)
        self.assertEqual(model.preload_series_stretch(k1, f0_1, k2, f0_2, Q(5))[2], Q(1, 60))
        self.assertEqual(model.preload_series_stretch(k1, f0_1, k2, f0_2, Q(9))[2], Q(7, 120))
        self.assertEqual(model.preload_series_stretch(k2, f0_2, k1, f0_1, Q(9))[2], Q(7, 120))
        self.assertNotEqual(model.preload_series_stretch(k1, f0_1, k2, f0_2, Q(5))[2], Q(5, 90))
        self.assertNotEqual(model.preload_series_stretch(k1, f0_1, k2, f0_2, Q(9))[2], Q(1, 10))
        e1, e2, e_tot = model.preload_series_energy(k1, f0_1, k2, f0_2, Q(9))
        self.assertEqual((e1, e2, e_tot), (Q(3, 10), Q(1, 16), Q(29, 80)))
        self.assertNotEqual(e_tot, Q(9, 20))

        # Series compression bottoming: spring 2 carries full F = 9 N -> x = 1/20 m.
        x_max1, x_max2 = Q(1, 40), Q(1, 20)
        self.assertEqual(model.bottoming_series_compression(k1, x_max1, k2, x_max2, Q(3))[2], Q(1, 30))
        b9 = model.bottoming_series_compression(k1, x_max1, k2, x_max2, Q(9))
        self.assertEqual(b9, (Q(1, 40), Q(1, 40), Q(1, 20)))
        self.assertNotEqual(b9[2], Q(1, 24))
        self.assertNotEqual(b9[2], Q(1, 10))

        # Parallel unequal free lengths with gap delta = 1/100 m.
        gap = Q(1, 100)
        self.assertEqual(model.unequal_gap_parallel_force(k1, k2, gap, gap)[2], Q(6, 5))
        x_gap_9 = model.unequal_gap_parallel_disp(k1, k2, gap, Q(9))
        self.assertEqual(x_gap_9, Q(21, 800))
        self.assertEqual(x_gap_9 / Q(3, 160), Q(7, 5))
        self.assertNotEqual(x_gap_9, Q(3, 160))
        self.assertEqual(
            model.unequal_gap_parallel_force(k1, k2, gap, x_gap_9),
            (Q(63, 20), Q(117, 20), Q(9)),
        )

    def test_legendre_identity_across_preload_thresholds(self) -> None:
        def travel(f: Q) -> Q:
            return model.preload_series_stretch(Q(120), Q(3), Q(360), Q(6), f)[2]

        # Integrate the inverse force law in displacement coordinates.
        for f in map(Q, (0, 2, 3, 5, 6, 9)):
            x = travel(f)
            if x <= Q(1, 40):
                stored = 3 * x + 60 * x**2
            else:
                stored = Q(15, 4) * x + 45 * x**2 - Q(3, 320)
            star = max(Q(0), f - 3)**2 * Q(1, 240) + max(Q(0), f - 6)**2 * Q(1, 720)
            knots = [Q(t) for t in (0, 3, 6) if t < f] + [f]
            self.assertEqual(model.check_piecewise_energy(knots, travel, stored), (stored, star))
            self.assertEqual(star, f * x - stored)
        with self.assertRaisesRegex(ValueError, "Legendre"):
            model.check_piecewise_energy([Q(0), Q(9)], travel, Q(29, 80))

    def test_legendre_identity_at_and_beyond_both_stops(self) -> None:
        def travel(f: Q) -> Q:
            return model.bottoming_series_compression(Q(120), Q(1, 40), Q(360), Q(1, 20), f)[2]

        for f, stored, star in (
            (Q(0), Q(0), Q(0)),
            (Q(2), Q(1, 45), Q(1, 45)),
            (Q(3), Q(1, 20), Q(1, 20)),
            (Q(9), Q(3, 20), Q(3, 10)),
            (Q(18), Q(39, 80), Q(69, 80)),
            (Q(21), Q(39, 80), Q(87, 80)),
        ):
            x = travel(f)
            knots = [Q(t) for t in (0, 3, 18) if t < f] + [f]
            self.assertEqual(model.check_piecewise_energy(knots, travel, stored), (stored, star))
            self.assertEqual(star, f * x - stored)
        self.assertEqual(travel(Q(18)), Q(3, 40))
        self.assertEqual(travel(Q(21)), Q(3, 40))

    def test_legendre_identity_at_parallel_engagement(self) -> None:
        gap = Q(1, 100)
        threshold = Q(6, 5)

        def travel(f: Q) -> Q:
            return model.unequal_gap_parallel_disp(Q(120), Q(360), gap, f)

        for f in (Q(0), Q(1), threshold, Q(7, 5), Q(9)):
            x = travel(f)
            self.assertEqual(model.unequal_gap_parallel_force(Q(120), Q(360), gap, x)[2], f)
            stored = 60 * x**2 + 180 * max(Q(0), x - gap)**2
            star = f**2 / 240 - Q(1, 320) * max(Q(0), f - threshold)**2
            knots = [t for t in (Q(0), threshold) if t < f] + [f]
            self.assertEqual(model.check_piecewise_energy(knots, travel, stored), (stored, star))
            self.assertEqual(star, f * x - stored)

    def test_zero_intermediate_theorem_and_undefined_pair(self) -> None:
        fl = model.floor_series
        values = (1, 2, 3, 7, 30, 10**40 + 1)
        for a, b in product(values, repeat=2):
            self.assertEqual(fl(a, b) == 0, min(a, b) == 1)
            for x, y, z in ((1, a, b), (a, 1, b), (a, b, 1)):
                self.assertEqual((fl(fl(x, y), z), fl(x, fl(y, z))), (0, 0))
        self.assertEqual(fl(1, 0), 0)
        with self.assertRaises(ValueError):
            fl(0, 0)

    def test_reciprocal_oracle_for_ordered_triples(self) -> None:
        # Construct the table from summed reciprocals, independently of integer division.
        values = range(1, 31)
        table = {(a, b): floor(1 / (Q(1, a) + Q(1, b))) for a, b in product(values, repeat=2)}
        for a in values:
            table[0, a] = table[a, 0] = 0
        for pair, expected in table.items():
            self.assertEqual(model.floor_series(*pair), expected)

        failures = positive = zero_pairs = 0
        for a, b, c in product(values, repeat=3):
            ab, bc = table[a, b], table[b, c]
            left, right = table[ab, c], table[a, bc]
            rounded = floor(1 / (Q(1, a) + Q(1, b) + Q(1, c)))
            self.assertIn(left, (rounded - 1, rounded))
            self.assertIn(right, (rounded - 1, rounded))
            if min(ab, bc) == 0:
                zero_pairs += 1
                self.assertEqual((left, right), (0, 0))
            if left != right:
                failures += 1
                positive += min(left, right) > 0
                self.assertEqual(abs(left - right), 1)
        self.assertEqual((failures, positive, zero_pairs), (6890, 5074, 2611))

    def test_quantization_and_floor_non_associativity(self) -> None:
        qz = self.report["quantization"]
        fc = qz["issue_19_floor_compliance"]
        self.assertEqual(fc["c1_floor_mm_per_n"], 8)
        self.assertEqual(fc["c2_floor_mm_per_n"], 2)
        self.assertEqual(fc["predicted_x_at_9n_mm"], 90)
        self.assertEqual(fc["floor_sum_once_x_at_9n_mm"], 99)
        self.assertEqual(fc["exact_x_at_9n_mm"], 100)
        self.assertEqual(fc["relative_error"], "-1/10")

        swp = qz["floor_series_associativity_sweep"]
        self.assertEqual(swp["total_triples"], 27000)
        self.assertEqual(swp["non_associative_triples"], 6890)
        self.assertEqual(swp["zero_intermediate_triples"], 2611)
        self.assertEqual(swp["positive_outputs_non_associative_triples"], 5074)
        self.assertEqual(swp["zero_intermediate_non_associative_triples"], 0)
        self.assertEqual(swp["first_lex_witness"]["triple"], [2, 3, 6])
        self.assertEqual(swp["first_lex_witness"]["fl_ab"], 1)
        self.assertEqual(swp["first_lex_witness"]["fl_bc"], 2)
        self.assertEqual(swp["first_lex_witness"]["lhs_fl_ab_c"], 0)
        self.assertEqual(swp["first_lex_witness"]["rhs_fl_a_bc"], 1)
        self.assertEqual(swp["first_lex_witness"]["exact_series_n_per_m"], "1")
        self.assertEqual(swp["first_positive_outputs_witness"]["triple"], [3, 8, 24])
        self.assertEqual(swp["first_positive_outputs_witness"]["fl_ab"], 2)
        self.assertEqual(swp["first_positive_outputs_witness"]["fl_bc"], 6)
        self.assertEqual(swp["first_positive_outputs_witness"]["lhs_fl_ab_c"], 1)
        self.assertEqual(swp["first_positive_outputs_witness"]["rhs_fl_a_bc"], 2)
        self.assertEqual(swp["first_positive_outputs_witness"]["exact_series_n_per_m"], "2")

        ctrl = qz["exact_integer_control"]
        self.assertEqual(ctrl["triple"], [100, 150, 300])
        self.assertEqual(ctrl["lhs_fl_ab_c"], 50)
        self.assertEqual(ctrl["rhs_fl_a_bc"], 50)
        self.assertEqual(ctrl["exact_series_n_per_m"], "50")

    def test_domain_guards_reject_invalid_inputs(self) -> None:
        with self.assertRaises(ValueError):
            model.single_heavy_stretch(Q(0), Q(1), Q(1))
        with self.assertRaises(ValueError):
            model.single_heavy_stretch(Q(120), Q(-1), Q(1))
        with self.assertRaises(ValueError):
            model.riemann_heavy_stretch(Q(120), Q(6), Q(9), 0, "midpoint")
        with self.assertRaises(ValueError):
            model.riemann_heavy_stretch(Q(120), Q(6), Q(9), 4, "trapezoid")
        with self.assertRaises(ValueError):
            model.preload_series_stretch(Q(120), Q(3), Q(360), Q(6), Q(-1))
        with self.assertRaises(ValueError):
            model.floor_series(-1, 10)
        self.assertEqual(model.floor_series(0, 10), 0)

    def test_require_helper_and_no_bare_asserts_or_repo_imports(self) -> None:
        with self.assertRaises(ValueError):
            model.require(False, "boom")
        source = SCRIPT.read_text(encoding="utf-8")
        tree = ast.parse(source)
        self.assertEqual([n for n in ast.walk(tree) if isinstance(n, ast.Assert)], [])
        allowed_imports = {
            "__future__",
            "argparse",
            "collections.abc",
            "fractions",
            "itertools",
            "json",
            "sys",
            "typing",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name, allowed_imports)
            elif isinstance(node, ast.ImportFrom):
                self.assertEqual(node.level, 0)
                self.assertIn(node.module, allowed_imports)
        for path in (SCRIPT, TEST_FILE, CONTRIBUTION):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("/Users" + "/", text)
            self.assertNotIn("C:\\" + "Users\\", text)

    def test_plain_text_formatter_and_legacy_stdout_encoding(self) -> None:
        text = model.format_text(self.report)
        self.assertIn("rattle_build_executed: false", text)
        self.assertIn("equilibrium secant 0->9 N=90 N/m", text)
        self.assertIn("work from 0 to 9 N=9/20 J either way", text)
        self.assertIn("x(9)=1/20 m", text)
        self.assertIn("locked at 18 N: x=3/40 m", text)
        self.assertIn("6890 / 27000 non-associative", text)

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        env["PYTHONUTF8"] = "0"
        normal_text = subprocess.run(
            [sys.executable, "-I", str(SCRIPT)],
            check=True,
            capture_output=True,
        )
        legacy_text = subprocess.run(
            [sys.executable, str(SCRIPT)],
            check=True,
            capture_output=True,
            env=env,
        )
        self.assertEqual(legacy_text.stdout, normal_text.stdout)
        legacy = subprocess.run(
            [sys.executable, str(SCRIPT), "--json"],
            check=True,
            capture_output=True,
            env=env,
        )
        self.assertEqual(json.loads(legacy.stdout.decode("utf-8")), self.report)

    def test_double_optimize_flag_help_and_json_byte_identical(self) -> None:
        normal_help = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--help"],
            check=True,
            capture_output=True,
            encoding="utf-8",
        )
        oo_help = subprocess.run(
            [sys.executable, "-I", "-OO", str(SCRIPT), "--help"],
            check=True,
            capture_output=True,
            encoding="utf-8",
        )
        self.assertIn("Exact checks for Featured Issue #19 (spring-compose).", oo_help.stdout)
        self.assertEqual(oo_help.stdout, normal_help.stdout)

        normal_json = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--json"],
            check=True,
            capture_output=True,
        )
        oo_json = subprocess.run(
            [sys.executable, "-I", "-OO", str(SCRIPT), "--json"],
            check=True,
            capture_output=True,
        )
        self.assertEqual(oo_json.stdout, normal_json.stdout)

    def test_isolated_cli_byte_identical_with_optimize_flag(self) -> None:
        normal = subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--json"],
            check=True,
            capture_output=True,
        )
        optimized = subprocess.run(
            [sys.executable, "-I", "-O", str(SCRIPT), "--json"],
            check=True,
            capture_output=True,
        )
        self.assertEqual(normal.stdout, optimized.stdout)
        data = json.loads(normal.stdout.decode("utf-8"))
        self.assertIs(data["rattle_build_executed"], False)
        sw = data["self_weight"]["equal_weight_counterexample"]
        self.assertEqual(sw["elastic_diff_12_minus_21_j"], "1/2")
        self.assertEqual(sw["elastic_energy_omitted_by_lumping_j"], "1/60")
        self.assertEqual(sw["order_1_over_2_energy"]["total_gravity_j"], "-47/15")
        self.assertEqual(sw["order_2_over_1_energy"]["total_gravity_j"], "-32/15")
        self.assertEqual(sw["order_1_over_2_energy"]["total_potential_j"], "-47/30")
        self.assertEqual(sw["order_2_over_1_energy"]["total_potential_j"], "-16/15")
        pw = data["piecewise_nonlinearity"]
        for state, expected in (
            (pw["series_preload"]["regimes"]["above_6_n"], "13/80"),
            (pw["series_bottoming"], "3/10"),
            (pw["parallel_unequal_free_lengths"], "1179/8000"),
        ):
            self.assertEqual(state["complementary_energy_at_9n_j"], expected)

    def test_contribution_record_schema_and_limits(self) -> None:
        raw = CONTRIBUTION.read_bytes()
        self.assertLessEqual(len(raw), 131072)
        record = contribute.read(CONTRIBUTION)
        tasks, _ = swarm.load_catalog(ROOT / "catalog.json")
        contribute.check(record, "spring-compose", tasks)
        self.assertEqual(record["task"], "spring-compose")
        self.assertEqual(record["source"], "hooke")
        self.assertEqual(record["kind"], "counterexample")
        draft = record["draft"]
        self.assertIn("90 N/m", draft["artifact"])
        self.assertIn("6,890", draft["artifact"])
        self.assertIn("https://github.com/Ephemeral6/OpenSciLang/issues/19", "\n".join(draft["evidence"]))


if __name__ == "__main__":
    unittest.main()
