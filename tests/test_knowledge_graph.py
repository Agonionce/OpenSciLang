"""Tests for OpenSciLang's Executable Multi-Paper Scientific Knowledge Graph Engine
(`knowledge/schema.json`, `knowledge/graphs/*.json`, `tools/knowledge_graph.py`).

Checks schema integrity, DAG acyclicity, strict `cites` vs `depends_on` separation,
live on-disk verification of `rattle_link` and `repo_links`, minimal assumption-revision
closures on all 3 graphs, exact AGM vs Legendre series pendulum bounds and all 5
`query-pendulum` regimes, all 5 `discriminate` optimal-experiment invariants, zero bare
`assert` statements, `-B -I == -B -I -O` determinism, and CLI exit code 64.
"""

import ast
import copy
import io
import json
import math
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from kernel import audit as circuit_audit
from tools import knowledge_graph as kg


TOP = Path(__file__).resolve().parents[1]
TOOL = TOP / "tools" / "knowledge_graph.py"
SCHEMA = TOP / "knowledge" / "schema.json"
GRAPHS = TOP / "knowledge" / "graphs"


class KnowledgeGraphTests(unittest.TestCase):
    def test_zero_bare_asserts_and_dc_circuit_untouched(self):
        for path in (TOOL, Path(__file__).resolve()):
            src = path.read_text("utf-8")
            tree = ast.parse(src, filename=str(path))
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {path}")
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_schema_and_all_graphs_validate_live(self):
        schema_doc = kg.load_json_strict(SCHEMA)
        self.assertEqual(schema_doc["properties"]["schema_version"]["const"], "1.0.0")
        expected = {
            "pendulum": {"nodes": 14, "rattle": 0, "repo": 0, "cites_node": 2},
            "oscillator_rlc_transfer": {"nodes": 18, "rattle": 4, "repo": 8, "cites_node": 4},
            "cross_kernel_composition": {"nodes": 14, "rattle": 8, "repo": 14, "cites_node": 5},
            "gas_laws": {"nodes": 12, "rattle": 1, "repo": 6, "cites_node": 2},
            "cooling_laws": {"nodes": 16, "rattle": 0, "repo": 15, "cites_node": 8},
            "kepler_orbits": {"nodes": 14, "rattle": 1, "repo": 20, "cites_node": 5},
            "dc_network_laws": {"nodes": 18, "rattle": 3, "repo": 43, "cites_node": 11},
        }
        found = sorted(p.stem for p in GRAPHS.glob("*.json"))
        self.assertEqual(found, sorted(expected.keys()))
        for name, exp in expected.items():
            g = kg.load_json_strict(GRAPHS / f"{name}.json")
            res = kg.validate_graph_data(g, repo_root=TOP)
            self.assertTrue(res["valid"])
            self.assertEqual(res["graph_id"], name)
            self.assertEqual(res["node_count"], exp["nodes"])
            self.assertEqual(res["rattle_links_verified"], exp["rattle"])
            self.assertEqual(res["repo_links_verified"], exp["repo"])
            self.assertEqual(res["cites_node_edges"], exp["cites_node"])

    def test_negative_schema_cycle_separation_and_repo_link_rejections(self):
        # 1. Duplicate JSON keys rejected
        with self.assertRaises(kg.GraphValidationError):
            json.loads('{"a": 1, "a": 2}', object_pairs_hook=kg.unique_pairs)

        base = kg.load_json_strict(GRAPHS / "pendulum.json")

        # 2. Invalid assumption provenance rejected
        bad_prov = copy.deepcopy(base)
        bad_prov["nodes"][0]["assumptions"][0]["provenance"] = "guessed"
        with self.assertRaises(kg.GraphValidationError):
            kg.validate_graph_data(bad_prov, repo_root=TOP)

        # 3. Invalid node status rejected
        bad_status = copy.deepcopy(base)
        bad_status["nodes"][0]["status"] = "stated_in_source"
        with self.assertRaises(kg.GraphValidationError):
            kg.validate_graph_data(bad_status, repo_root=TOP)

        # 4. Self-loop in depends_on rejected
        self_loop = copy.deepcopy(base)
        self_loop["nodes"][0]["depends_on"].append({
            "target": self_loop["nodes"][0]["id"],
            "relation": "derives_from",
            "note": "illegal self loop",
        })
        with self.assertRaises(kg.GraphValidationError):
            kg.validate_graph_data(self_loop, repo_root=TOP)

        # 5. Multi-node cycle in depends_on rejected with cycle trace
        cycled = copy.deepcopy(base)
        # pendulum.eom depends on pendulum.assumption.uniform_gravity; add reverse edge
        for node in cycled["nodes"]:
            if node["id"] == "pendulum.assumption.uniform_gravity":
                node["depends_on"].append({
                    "target": "pendulum.formula.small_period",
                    "relation": "derives_from",
                    "note": "synthetic 4-node cycle",
                })
        with self.assertRaises(kg.GraphValidationError) as ctx:
            kg.validate_graph_data(cycled, repo_root=TOP)
        self.assertIn("Cycle detected", str(ctx.exception))

        # 6. Strict cites vs depends_on overlap rejected
        overlap = copy.deepcopy(base)
        for node in overlap["nodes"]:
            if node["id"] == "pendulum.formula.small_period":
                node["cites"].append({
                    "target": "pendulum.approx.small_angle",
                    "target_kind": "node",
                    "locator": "overlap",
                    "note": "illegal overlap with depends_on",
                })
        with self.assertRaises(kg.GraphValidationError) as ctx:
            kg.validate_graph_data(overlap, repo_root=TOP)
        self.assertIn("separation violated", str(ctx.exception))

        # 7. verified_in_rattle without rattle_link rejected
        no_rlink = copy.deepcopy(base)
        no_rlink["nodes"][0]["status"] = "verified_in_rattle"
        with self.assertRaises(kg.GraphValidationError):
            kg.validate_graph_data(no_rlink, repo_root=TOP)

        # 8. Bad rattle_link symbol, nonexistent file, and path traversal rejected
        osc = kg.load_json_strict(GRAPHS / "oscillator_rlc_transfer.json")
        bad_sym = copy.deepcopy(osc)
        for node in bad_sym["nodes"]:
            if "rattle_link" in node:
                node["rattle_link"]["symbols"] = ["NonexistentTheoremSymbolXYZ"]
                break
        with self.assertRaises(kg.GraphValidationError):
            kg.validate_graph_data(bad_sym, repo_root=TOP)

        bad_trav = copy.deepcopy(osc)
        bad_trav["nodes"][1]["repo_links"] = ["../outside.txt"]
        with self.assertRaises(kg.GraphValidationError):
            kg.validate_graph_data(bad_trav, repo_root=TOP)

    def test_revision_closures_and_cites_isolation_across_all_three_graphs(self):
        # 1. Pendulum: dropping small_angle preserves eom, exact_agm, finite_sphere, AND cites-only note
        pend = kg.load_json_strict(GRAPHS / "pendulum.json")
        rev_sa = kg.revise_graph(pend, ["pendulum.assumption.small_angle"], repo_root=TOP)
        self.assertEqual(
            rev_sa["invalidated"],
            [
                "pendulum.approx.small_angle",
                "pendulum.assumption.small_angle",
                "pendulum.discrepancy.large_angle",
                "pendulum.formula.small_period",
            ],
        )
        self.assertIn("pendulum.eom", rev_sa["unaffected_reusable"])
        self.assertIn("pendulum.formula.exact_agm", rev_sa["unaffected_reusable"])
        self.assertIn("pendulum.adapter.bob_top_length", rev_sa["unaffected_reusable"])
        self.assertIn("pendulum.correction.finite_sphere", rev_sa["unaffected_reusable"])
        self.assertEqual(
            rev_sa["cited_only_preserved"],
            [{
                "node": "pendulum.bib.huygens_cycloid_note",
                "cites_invalidated": [
                    "pendulum.assumption.small_angle",
                    "pendulum.formula.small_period",
                ],
            }],
        )

        # Dropping point_mass_bob preserves adapter + finite_sphere correction
        rev_pm = kg.revise_graph(pend, ["pendulum.assumption.point_mass_bob"], repo_root=TOP)
        self.assertIn("pendulum.eom", rev_pm["invalidated"])
        self.assertIn("pendulum.formula.exact_agm", rev_pm["invalidated"])
        self.assertIn("pendulum.adapter.bob_top_length", rev_pm["unaffected_reusable"])
        self.assertIn("pendulum.correction.finite_sphere", rev_pm["unaffected_reusable"])

        # 2. Oscillator <-> RLC transfer: dry-friction breakdown drops viscous damping
        osc = kg.load_json_strict(GRAPHS / "oscillator_rlc_transfer.json")
        rev_visc = kg.revise_graph(osc, ["osc.assumption.linear_viscous_damping"], repo_root=TOP)
        self.assertEqual(
            rev_visc["invalidated"],
            [
                "osc.assumption.linear_viscous_damping",
                "osc.derived.constant_q_exponential_decay",
                "osc.derived.linear_superposition",
                "osc.mech.linear_ode",
                "osc.transfer.force_voltage_isomorphism",
            ],
        )
        for keep in (
            "osc.mech.newton_energy_balance",
            "osc.mech.hooke_spring",
            "osc.mech.series_compliance",
            "osc.elec.kvl_loop",
            "osc.elec.series_dc_resistance",
            "osc.elec.rlc_linear_ode",
            "osc.counterexample.coulomb_dry_friction",
        ):
            self.assertIn(keep, rev_visc["unaffected_reusable"])
        self.assertEqual(
            [c["node"] for c in rev_visc["cited_only_preserved"]],
            ["osc.counterexample.coulomb_dry_friction"],
        )

        # Dropping Hooke linear elasticity preserves Newton-II, all electrical RLC, and yield counterexample
        rev_hooke = kg.revise_graph(osc, ["osc.assumption.hooke_linear_elastic"], repo_root=TOP)
        self.assertIn("osc.mech.hooke_spring", rev_hooke["invalidated"])
        self.assertIn("osc.mech.series_compliance", rev_hooke["invalidated"])
        self.assertIn("osc.transfer.force_voltage_isomorphism", rev_hooke["invalidated"])
        self.assertIn("osc.mech.newton_energy_balance", rev_hooke["unaffected_reusable"])
        self.assertIn("osc.elec.rlc_linear_ode", rev_hooke["unaffected_reusable"])
        self.assertEqual(
            [c["node"] for c in rev_hooke["cited_only_preserved"]],
            ["osc.counterexample.hooke_yield_plasticity"],
        )

        # 3. Cross-kernel composition: cites-only isolation across thermal, Coulomb, and cosmology
        ck = kg.load_json_strict(GRAPHS / "cross_kernel_composition.json")
        rev_th = kg.revise_graph(ck, ["ck.thermal.assumption.small_excess_const_h"], repo_root=TOP)
        self.assertEqual(
            rev_th["invalidated"],
            ["ck.thermal.assumption.small_excess_const_h", "ck.thermal.kernel.newton_cooling"],
        )
        self.assertEqual(
            [c["node"] for c in rev_th["cited_only_preserved"]],
            ["ck.thermal.kernel.heat_pde_ftcs", "ck.thermal.kernel.stefan_boltzmann_departure"],
        )

        rev_coul = kg.revise_graph(ck, ["ck.coulomb.assumption.total_torsion"], repo_root=TOP)
        self.assertEqual(
            rev_coul["invalidated"],
            ["ck.coulomb.assumption.total_torsion", "ck.coulomb.kernel.inv_sq"],
        )
        self.assertEqual(
            [c["node"] for c in rev_coul["cited_only_preserved"]],
            ["ck.coulomb.trap.micrometer_only"],
        )

        rev_esr = kg.revise_graph(ck, ["ck.empirical.assumption.low_z_training_window"], repo_root=TOP)
        self.assertEqual(
            [c["node"] for c in rev_esr["cited_only_preserved"]],
            ["ck.empirical.audit.pysr_halo_ratio"],
        )

    def test_pendulum_agm_series_bounds_and_five_query_regimes(self):
        # Exact AGM monotonicity and strict lower bound 1 + theta^2 / 16 < T_AGM / T0
        prev = 1.0
        for deg in (5, 15, 30, 45, 60, 90, 120, 150):
            rad = math.radians(deg)
            agm_r = kg.pendulum_agm_ratio(rad)
            ser_r = kg.pendulum_series_ratio(rad, terms=50)
            self.assertGreater(agm_r, prev)
            self.assertGreater(agm_r, 1.0 + (rad * rad) / 16.0)
            if deg <= 90:
                self.assertAlmostEqual(agm_r, ser_r, places=12)
            prev = agm_r
        # Classic 60 deg check: T_AGM / T0 = 1.0731820071493645
        self.assertAlmostEqual(kg.pendulum_agm_ratio(math.pi / 3.0), 1.0731820071493645, places=12)

        # Regime A: small angle + tiny bob -> small_period OK, adapter not mandatory for 1%
        q_a = kg.query_pendulum(l_top=1.0, bob_radius=0.005, theta0_deg=5.0, g=9.80665, tol=0.01)
        self.assertFalse(q_a["decisions"]["adapter_mandatory_for_tol"])
        self.assertTrue(q_a["decisions"]["small_angle_within_tol"])
        self.assertTrue(q_a["decisions"]["point_mass_within_tol"])
        self.assertEqual(q_a["invalidated_for_tol"], [])

        # Regime B: small angle + moderate bob -> adapter mandatory (2.41% > 1%), small_period OK after adapter
        q_b = kg.query_pendulum(l_top=0.50, bob_radius=0.025, theta0_deg=5.0, g=9.80665, tol=0.01)
        self.assertTrue(q_b["decisions"]["adapter_mandatory_for_tol"])
        self.assertEqual(q_b["mandatory_adapters"], ["pendulum.adapter.bob_top_length"])
        self.assertTrue(q_b["decisions"]["combined_small_point_within_tol"])
        self.assertGreater(q_b["relative_errors"]["raw_l_top_omission_vs_t0"], 0.02)

        # Regime C: large angle + tiny bob -> small_angle violated, point_mass OK
        q_c = kg.query_pendulum(l_top=1.0, bob_radius=0.005, theta0_deg=45.0, g=9.80665, tol=0.01)
        self.assertFalse(q_c["decisions"]["small_angle_within_tol"])
        self.assertTrue(q_c["decisions"]["point_mass_within_tol"])
        self.assertIn("pendulum.formula.exact_agm", q_c["decisions"]["recommended_model"])
        self.assertIn("pendulum.formula.small_period", q_c["invalidated_for_tol"])

        # Regime D: small angle + large bob -> finite_sphere violated even at 5 deg,
        # while pendulum.assumption.small_angle remains individually valid!
        q_d = kg.query_pendulum(l_top=0.15, bob_radius=0.05, theta0_deg=5.0, g=9.80665, tol=0.01)
        self.assertTrue(q_d["decisions"]["small_angle_within_tol"])
        self.assertFalse(q_d["decisions"]["point_mass_within_tol"])
        self.assertAlmostEqual(q_d["lengths_m"]["l_eff_over_l_center"], 1.025, places=12)
        self.assertIn("pendulum.correction.finite_sphere", q_d["decisions"]["recommended_model"])
        self.assertIn("pendulum.assumption.small_angle", q_d["valid_nodes"])
        self.assertNotIn("pendulum.assumption.small_angle", q_d["invalidated_for_tol"])
        self.assertIn("pendulum.assumption.point_mass_bob", q_d["invalidated_for_tol"])
        self.assertIn("pendulum.formula.small_period", q_d["invalidated_for_tol"])

        # Regime E: both violated (45 deg + R/L=0.25) AND symmetric compounding checks
        q_e = kg.query_pendulum(l_top=0.15, bob_radius=0.05, theta0_deg=45.0, g=9.80665, tol=0.01)
        self.assertFalse(q_e["decisions"]["small_angle_within_tol"])
        self.assertFalse(q_e["decisions"]["point_mass_within_tol"])
        self.assertIn("combined L_eff & AGM", q_e["decisions"]["recommended_model"])

        # Compounding boundary 1 (small_angle_err > finite_sphere_err):
        # each individual error ~0.6% <= 1%, combined ~1.2% > 1% -> drop joint formula and its dependent discrepancy
        q_comp = kg.query_pendulum(l_top=0.165, bob_radius=0.035, theta0_deg=18.0, g=9.80665, tol=0.01)
        self.assertTrue(q_comp["decisions"]["small_angle_within_tol"])
        self.assertTrue(q_comp["decisions"]["point_mass_within_tol"])
        self.assertFalse(q_comp["decisions"]["combined_small_point_within_tol"])
        self.assertEqual(q_comp["invalidated_for_tol"],
                         ["pendulum.discrepancy.large_angle", "pendulum.formula.small_period"])
        self.assertIn("pendulum.assumption.small_angle", q_comp["valid_nodes"])
        self.assertIn("pendulum.assumption.point_mass_bob", q_comp["valid_nodes"])

        # Compounding boundary 2 (symmetric: small_angle_err = 0.43% < finite_sphere_err = 0.79%):
        # both individually valid assumptions remain in valid_nodes; drop small_period and its dependent discrepancy
        q_comp_sym = kg.query_pendulum(l_top=0.160, bob_radius=0.040, theta0_deg=15.0, g=9.80665, tol=0.01)
        self.assertTrue(q_comp_sym["decisions"]["small_angle_within_tol"])
        self.assertTrue(q_comp_sym["decisions"]["point_mass_within_tol"])
        self.assertFalse(q_comp_sym["decisions"]["combined_small_point_within_tol"])
        self.assertLess(
            q_comp_sym["relative_errors"]["small_angle_vs_agm"],
            q_comp_sym["relative_errors"]["finite_sphere_vs_point"],
        )
        self.assertEqual(q_comp_sym["invalidated_for_tol"],
                         ["pendulum.discrepancy.large_angle", "pendulum.formula.small_period"])
        self.assertIn("pendulum.assumption.small_angle", q_comp_sym["valid_nodes"])
        self.assertIn("pendulum.assumption.point_mass_bob", q_comp_sym["valid_nodes"])
        self.assertIn("either AGM alone", q_comp_sym["decisions"]["recommended_model"])

    def test_query_tracks_graph_dependencies(self):
        graph = kg.load_json_strict(GRAPHS / "pendulum.json")
        for length, radius, angle in ((0.15, 0.05, 45), (0.15, 0.05, 5),
                                      (1.0, 0.005, 45), (0.165, 0.035, 18)):
            with self.subTest(length=length, radius=radius, angle=angle):
                result = kg.query_pendulum(length, radius, angle)
                invalid = result["invalidated_for_tol"]
                self.assertEqual(invalid, kg.revise_graph(graph, invalid)["invalidated"])
                self.assertTrue(set(invalid).isdisjoint(result["valid_nodes"]))
                for node in invalid:
                    self.assertNotIn(node, result["decisions"]["recommended_model"])
        point = kg.query_pendulum(1.0, 0.0, 5)
        self.assertNotIn("pendulum.discrepancy.large_angle", point["valid_nodes"])

    def test_dynamic_rlc_is_derived(self):
        graph = kg.load_json_strict(GRAPHS / "oscillator_rlc_transfer.json")
        loop = next(n for n in graph["nodes"] if n["id"] == "osc.elec.kvl_loop")
        self.assertEqual(loop["status"], "recomputed_exact")

    def test_pendulum_scale_and_range(self):
        reference = kg.query_pendulum(0.15, 0.05, 45)
        for scale in (1e200, 1e-200):
            result = kg.query_pendulum(0.15*scale, 0.05*scale, 45)
            self.assertAlmostEqual(result["ratios"]["finite_sphere_period_ratio"],
                                   reference["ratios"]["finite_sphere_period_ratio"])
        with self.assertRaises(kg.GraphValidationError):
            kg.query_pendulum(1e308, 1e308, 5)
        with self.assertRaises(kg.GraphValidationError):
            kg.query_pendulum(1e-300, 0, 5, g=1e300)
        for length, radius, gravity in ((1e-300, 1e-300, 2e23), (1.5e-16, 5e-17, 4e307)):
            with self.subTest(length=length), self.assertRaises(kg.GraphValidationError):
                kg.query_pendulum(length, radius, 5, g=gravity)

    def test_all_five_discriminate_optimal_experiment_invariants(self):
        # 1. pendulum_small_vs_exact
        d1 = kg.discriminate_models("pendulum_small_vs_exact")
        self.assertEqual(d1["optimal_setting"]["theta0_deg"], 60.0)
        self.assertGreater(d1["max_abs_separation"], 0.14)
        self.assertAlmostEqual(
            d1["min_precision_for_falsification"]["sigma_3_max_abs_uncertainty"],
            d1["max_abs_separation"] / 3.0,
            places=12,
        )

        # 2. pendulum_point_vs_sphere
        d2 = kg.discriminate_models("pendulum_point_vs_sphere")
        self.assertEqual(d2["optimal_setting"]["r_over_l_center"], 0.25)
        self.assertAlmostEqual(d2["optimal_setting"]["l_top_m"], 0.15, places=12)
        self.assertAlmostEqual(d2["predictions"]["model_b"] / d2["predictions"]["model_a"], math.sqrt(1.025), places=12)

        # 3. cooling_newton_vs_stefan_boltzmann
        d3 = kg.discriminate_models("cooling_newton_vs_stefan_boltzmann")
        self.assertEqual(d3["optimal_setting"]["t0_c"], 1000.0)
        self.assertGreater(d3["predictions"]["rad_enhancement_ratio"], 29.0)
        self.assertGreater(d3["max_abs_separation"], 250.0)

        # 4. coulomb_r2_vs_r1_vs_r3
        d4 = kg.discriminate_models("coulomb_r2_vs_r1_vs_r3")
        self.assertLessEqual(d4["optimal_setting"]["image_residual_fraction"], 0.01)
        self.assertEqual(d4["optimal_setting"]["d2_deg"], 9.0)
        self.assertEqual(d4["search_bounds"]["step_deg"], 0.25)
        self.assertIn("contrast", d4["min_precision_for_falsification"]["scope"])
        self.assertEqual(d4["optimal_setting"]["ratio_d1_d2"], 4.0)
        self.assertAlmostEqual(d4["rel_separation"], 0.75, places=12)

        # 5. oscillator_viscous_vs_dry_friction
        d5 = kg.discriminate_models("oscillator_viscous_vs_dry_friction")
        self.assertEqual(d5["optimal_setting"]["cycle_n"], 10)
        self.assertEqual(d5["predictions"]["model_b_dry_friction_m"], 0.0)
        self.assertAlmostEqual(d5["predictions"]["model_a_viscous_m"], 0.9 ** 10, places=12)
        self.assertAlmostEqual(d5["max_abs_separation"], 0.9 ** 10, places=12)

    def test_cli_optimized_mode_byte_identical_and_exit_64(self):
        cli_cases = [
            ["validate", "--all"],
            ["revise", "--graph", "pendulum", "--drop", "pendulum.assumption.small_angle"],
            ["query-pendulum", "--l-top", "0.15", "--bob-radius", "0.05", "--theta0-deg", "45", "--tol", "0.01"],
            ["discriminate", "--pair", "oscillator_viscous_vs_dry_friction"],
        ]
        for argv in cli_cases:
            res_plain = subprocess.run(
                [sys.executable, "-B", "-I", str(TOOL), *argv],
                capture_output=True, text=True, check=True,
            )
            res_opt = subprocess.run(
                [sys.executable, "-B", "-O", "-I", str(TOOL), *argv],
                capture_output=True, text=True, check=True,
            )
            self.assertEqual(res_plain.stdout, res_opt.stdout)
            self.assertEqual(res_plain.stderr, "")
            self.assertEqual(res_opt.stderr, "")
            json.loads(res_opt.stdout)

        for bad_argv in (
            [],
            ["validate", "--all", "--graph", "pendulum"],
            ["discriminate"],
            ["discriminate", "--list-pairs", "--pair", "pendulum_small_vs_exact"],
        ):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    kg.main(bad_argv)
            self.assertEqual(ctx.exception.code, kg.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)


if __name__ == "__main__":
    unittest.main()
