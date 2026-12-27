"""Check dc_network_laws.json: assumption-revision closures and exact Fraction circuit checks."""

import ast
from fractions import Fraction
import itertools
from pathlib import Path
import re
import unittest

from kernel.kirchhoff.negative_control_kirchhoff import solve_kirchhoff_bridge
from kernel.parallel.negative_control_parallel import (
    exact_parallel_spec,
    impl_parallel_defined,
    impl_parallel_exact,
    impl_parallel_voltage_exact,
)
from tools import knowledge_graph as kg
from tools import parallel_model_boundaries as pmb


TOP = Path(__file__).resolve().parents[1]
GRAPH = TOP / "knowledge" / "graphs" / "dc_network_laws.json"
DOC = TOP / "docs" / "knowledge-graph.md"

ALL_KERNELS = (
    "dc.kernel.series_voltage_rattle",
    "dc.kernel.parallel_harmonic_rattle",
    "dc.kernel.kirchhoff_bridge_rattle",
)


def solve_bridge_with_loop_emf(
    w1: int,
    w2: int,
    w3: int,
    w4: int,
    w5: int,
    emf: Fraction = Fraction(2),
    rb: Fraction = Fraction(1),
    emf_loop1: Fraction = Fraction(0),
) -> tuple[Fraction, Fraction, Fraction, Fraction, Fraction, Fraction]:
    """Exact Q solver for Kirchhoff (1845, Taf. V Fig. 4) bridge with optional Loop-1 Faraday EMF."""
    r1, r2, r3, r4, r5 = map(Fraction, (w1, w2, w3, w4, w5))
    z = Fraction(0)
    one = Fraction(1)
    mat = [
        [one, one, z, z, -one, z],
        [z, z, one, one, one, z],
        [-one, z, -one, z, z, one],
        [r1, z, -r3, z, r5, z],
        [z, r2, z, -r4, r5, z],
        [r1, -r2, z, z, z, rb],
    ]
    rhs = [z, z, z, emf_loop1, z, emf]
    sol = pmb.solve_linear_fraction(mat, rhs)
    return (sol[0], sol[1], sol[2], sol[3], sol[4], sol[5])


def find_u16_double_wrap_exact_matches() -> list[tuple[int, int, int, int, int, int, int]]:
    """Return all 1 <= a <= b <= 65535 with a + b > 65536 where ((ab)%M)//((a+b)%M) == ab/(a+b) in Q.

    Note: Because ((ab)%M)//((a+b)%M) is an integer, matching the unfloored rational ab/(a+b)
    requires both ((ab)%M)/((a+b)%M) == ab/(a+b) and ab/(a+b) in Z. Let M = 65536 and
    d = a + b - M >= 1. If n/d = ab/(a+b) with n = (ab) % M < M, then a/2 <= ab/(a+b) = n/d < M/d,
    forcing a*d < 2*M and d <= a - 1 (since b <= M - 1).
    """
    m = pmb.U16_MOD
    matches: list[tuple[int, int, int, int, int, int, int]] = []
    for a in range(1, m):
        d_lo = max(1, 2 * a - m)
        d_hi = min(a - 1, (2 * m) // a)
        for d in range(d_lo, d_hi + 1):
            b = m + d - a
            if b < a or b >= m:
                continue
            prod = a * b
            tot = m + d
            n = prod % m
            if n * tot == prod * d:
                matches.append((a, b, prod, tot, n, d, prod // tot))
    return matches


def find_u16_double_wrap_floor_matches() -> list[tuple[int, int]]:
    """Return all 1 <= a <= b <= 65535 with ab >= M and a + b > M where ((ab)%M)//((a+b)%M) == (ab)//(a+b).

    Since floor(ab/(a+b)) >= a // 2 and ((ab)%M)//d <= (M - 1) // d for d = a + b - M >= 1,
    any floor match satisfies d * (a // 2) <= M - 1 (with a >= 2 because a = 1 => a + b <= 65536).
    """
    m = pmb.U16_MOD
    matches: list[tuple[int, int]] = []
    for a in range(2, m):
        d_lo = max(1, 2 * a - m)
        d_hi = min(a - 1, (m - 1) // (a // 2))
        for d in range(d_lo, d_hi + 1):
            b = m + d - a
            if b < a or b >= m:
                continue
            prod = a * b
            if prod < m:
                continue
            if (prod % m) // d == prod // (m + d):
                matches.append((a, b))
    return matches


class DcNetworkLawsGraphTests(unittest.TestCase):
    def test_zero_bare_asserts(self):
        src = Path(__file__).resolve().read_text("utf-8")
        tree = ast.parse(src, filename=__file__)
        asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
        self.assertEqual(asserts, [])

    def test_dropped_premises_and_adapter_closures(self):
        graph = kg.load_json_strict(GRAPH)
        all_ids = {node["id"] for node in graph["nodes"]}
        self.assertEqual(len(all_ids), 18)

        # 1. Steady charge conservation: invalidates KCL and KCL-based network laws,
        # while preserving electrostatic KVL, the Faraday counterexample, and all 3 Rattle kernels.
        rev_kcl = kg.revise_graph(graph, ["dc.assumption.steady_charge_conservation"])
        expected_kcl_inv = {
            "dc.assumption.steady_charge_conservation",
            "dc.law.kcl_node",
            "dc.law.series_sum",
            "dc.law.ideal_parallel_harmonic",
            "dc.law.wheatstone_bridge_balance",
            "dc.model.two_rail_busbar_network",
            "dc.law.rayleigh_carson_reciprocity",
            "dc.model.quantized_u16_parallel",
        }
        self.assertEqual(set(rev_kcl["invalidated"]), expected_kcl_inv)
        self.assertEqual(set(rev_kcl["unaffected_reusable"]), all_ids - expected_kcl_inv)
        self.assertIn("dc.law.kvl_loop", rev_kcl["unaffected_reusable"])
        for k_id in ALL_KERNELS:
            self.assertIn(k_id, rev_kcl["unaffected_reusable"])
        self.assertEqual(
            {entry["node"] for entry in rev_kcl["cited_only_preserved"]},
            set(ALL_KERNELS),
        )

        # 2. Electrostatic loop closure: invalidates KVL and potential-based laws,
        # while preserving topological KCL, cites-only inductive_faraday_loop, and all 3 Rattle kernels.
        rev_kvl = kg.revise_graph(graph, ["dc.assumption.electrostatic_loop_closure"])
        expected_kvl_inv = {
            "dc.assumption.electrostatic_loop_closure",
            "dc.law.kvl_loop",
            "dc.law.series_sum",
            "dc.law.ideal_parallel_harmonic",
            "dc.law.wheatstone_bridge_balance",
            "dc.model.two_rail_busbar_network",
            "dc.law.rayleigh_carson_reciprocity",
            "dc.model.quantized_u16_parallel",
        }
        self.assertEqual(set(rev_kvl["invalidated"]), expected_kvl_inv)
        self.assertEqual(set(rev_kvl["unaffected_reusable"]), all_ids - expected_kvl_inv)
        self.assertIn("dc.law.kcl_node", rev_kvl["unaffected_reusable"])
        self.assertIn("dc.counterexample.inductive_faraday_loop", rev_kvl["unaffected_reusable"])
        self.assertEqual(
            {entry["node"] for entry in rev_kvl["cited_only_preserved"]},
            {"dc.counterexample.inductive_faraday_loop", *ALL_KERNELS},
        )

        # 3. Linear Ohmic elements: invalidates Ohmic resistance laws while preserving
        # BOTH topological KCL and electrostatic KVL (plus all 3 Rattle kernels).
        rev_ohm = kg.revise_graph(graph, ["dc.assumption.linear_ohmic_elements"])
        expected_ohm_inv = {
            "dc.assumption.linear_ohmic_elements",
            "dc.law.series_sum",
            "dc.law.ideal_parallel_harmonic",
            "dc.law.wheatstone_bridge_balance",
            "dc.model.two_rail_busbar_network",
            "dc.law.rayleigh_carson_reciprocity",
            "dc.model.quantized_u16_parallel",
        }
        self.assertEqual(set(rev_ohm["invalidated"]), expected_ohm_inv)
        self.assertEqual(set(rev_ohm["unaffected_reusable"]), all_ids - expected_ohm_inv)
        self.assertIn("dc.law.kcl_node", rev_ohm["unaffected_reusable"])
        self.assertIn("dc.law.kvl_loop", rev_ohm["unaffected_reusable"])
        self.assertEqual(
            {entry["node"] for entry in rev_ohm["cited_only_preserved"]},
            set(ALL_KERNELS),
        )

        # 4. Whole-circuit-to-element SI adapter: invalidates direct V/I terminal resistance models
        # while preserving dimensionless null-balance wheatstone_bridge_balance, KCL, KVL, and kernels.
        rev_adp = kg.revise_graph(graph, ["dc.adapter.whole_circuit_to_element"])
        expected_adp_inv = {
            "dc.adapter.whole_circuit_to_element",
            "dc.law.series_sum",
            "dc.law.ideal_parallel_harmonic",
            "dc.model.two_rail_busbar_network",
            "dc.law.rayleigh_carson_reciprocity",
            "dc.model.quantized_u16_parallel",
        }
        self.assertEqual(set(rev_adp["invalidated"]), expected_adp_inv)
        self.assertEqual(set(rev_adp["unaffected_reusable"]), all_ids - expected_adp_inv)
        self.assertIn("dc.law.wheatstone_bridge_balance", rev_adp["unaffected_reusable"])
        self.assertEqual(
            {entry["node"] for entry in rev_adp["cited_only_preserved"]},
            {
                "dc.law.wheatstone_bridge_balance",
                "dc.kernel.series_voltage_rattle",
                "dc.kernel.parallel_harmonic_rattle",
            },
        )

        # 5. Equipotential busbars: invalidates only ideal 2-terminal parallel reduction and its u16
        # approximation, keeping KCL, KVL, series_sum, wheatstone_bridge_balance, two_rail_busbar_network,
        # rayleigh_carson_reciprocity, and all 3 Rattle kernels reusable.
        rev_bus = kg.revise_graph(graph, ["dc.assumption.equipotential_busbars"])
        expected_bus_inv = {
            "dc.assumption.equipotential_busbars",
            "dc.law.ideal_parallel_harmonic",
            "dc.model.quantized_u16_parallel",
        }
        self.assertEqual(set(rev_bus["invalidated"]), expected_bus_inv)
        self.assertEqual(set(rev_bus["unaffected_reusable"]), all_ids - expected_bus_inv)
        for survived in (
            "dc.law.kcl_node",
            "dc.law.kvl_loop",
            "dc.law.series_sum",
            "dc.law.wheatstone_bridge_balance",
            "dc.model.two_rail_busbar_network",
            "dc.law.rayleigh_carson_reciprocity",
            *ALL_KERNELS,
        ):
            self.assertIn(survived, rev_bus["unaffected_reusable"])
        self.assertEqual(
            {entry["node"] for entry in rev_bus["cited_only_preserved"]},
            {
                "dc.model.two_rail_busbar_network",
                "dc.law.rayleigh_carson_reciprocity",
                "dc.kernel.parallel_harmonic_rattle",
            },
        )

        # 6. Unbounded exact arithmetic: invalidates only quantized_u16_parallel without touching
        # any Q/N physical law or any of the 3 widened/rational Rattle contracts.
        rev_arith = kg.revise_graph(graph, ["dc.assumption.unbounded_exact_arithmetic"])
        expected_arith_inv = {
            "dc.assumption.unbounded_exact_arithmetic",
            "dc.model.quantized_u16_parallel",
        }
        self.assertEqual(set(rev_arith["invalidated"]), expected_arith_inv)
        self.assertEqual(set(rev_arith["unaffected_reusable"]), all_ids - expected_arith_inv)
        self.assertIn("dc.law.ideal_parallel_harmonic", rev_arith["unaffected_reusable"])
        for k_id in ALL_KERNELS:
            self.assertIn(k_id, rev_arith["unaffected_reusable"])
        self.assertEqual(
            {entry["node"] for entry in rev_arith["cited_only_preserved"]},
            {"dc.kernel.parallel_harmonic_rattle"},
        )

    def test_ohm_whole_circuit_vs_terminal_droop_and_shunt_leakage(self):
        # Ohm (1827/1841) whole-circuit S = A / (L_int + L_ext) vs external terminal drop
        a_emf = Fraction(3, 2)
        l_int = Fraction(1, 2)
        l_ext = Fraction(5, 2)
        s_cur = a_emf / (l_int + l_ext)
        v_int = s_cur * l_int
        v_term = s_cur * l_ext
        self.assertEqual(s_cur, Fraction(1, 2))
        self.assertEqual(v_int, Fraction(1, 4))
        self.assertEqual(v_term, Fraction(5, 4))
        self.assertEqual(v_term, a_emf - v_int)
        self.assertEqual((a_emf - v_term) / v_term, Fraction(1, 5))

        # 12 V battery with R_int = 1 Ohm driving 2 A into R_load = 5 Ohm
        emf_bat, r_int, r_load = Fraction(12), Fraction(1), Fraction(5)
        i_bat = emf_bat / (r_int + r_load)
        self.assertEqual(i_bat, Fraction(2))
        self.assertEqual(emf_bat - i_bat * r_int, Fraction(10))
        self.assertEqual(i_bat * r_int, Fraction(2))

        # Series intermediate shunt witness: I = 2 A, R1 = 12 Ohm, R2 = 18 Ohm shunted by 36 Ohm
        i_tot, r1, r2, r_shunt = Fraction(2), Fraction(12), Fraction(18), Fraction(36)
        self.assertEqual(r1 + r2, Fraction(30))
        self.assertEqual(i_tot * (r1 + r2), Fraction(60))
        r2_par = pmb.ideal_parallel(r2, r_shunt)
        self.assertEqual(r2_par, Fraction(12))
        self.assertEqual(r1 + r2_par, Fraction(24))
        self.assertEqual(i_tot * (r1 + r2_par), Fraction(48))
        self.assertEqual(i_tot * r_shunt / (r2 + r_shunt), Fraction(4, 3))

    def test_kirchhoff_wheatstone_bridge_and_faraday_induction_witnesses(self):
        # Balanced bridge w = (10, 20, 15, 30, 5) Ohm: w1 * w4 == w2 * w3 and I5 == 0 across rb
        self.assertEqual(10 * 30, 20 * 15)
        for rb in (Fraction(1), Fraction(7), Fraction(100)):
            v_bal, i_bal, ib_bal = solve_kirchhoff_bridge(10, 20, 15, 30, 5, emf=Fraction(2), rb=rb)
            self.assertEqual(i_bal[5], Fraction(0))
            self.assertEqual(v_bal["C"], v_bal["D"])
            if rb == Fraction(1):
                self.assertEqual(
                    (i_bal[1], i_bal[2], i_bal[3], i_bal[4], i_bal[5], ib_bal),
                    (
                        Fraction(6, 95),
                        Fraction(-6, 95),
                        Fraction(4, 95),
                        Fraction(-4, 95),
                        Fraction(0),
                        Fraction(2, 19),
                    ),
                )

        # Unbalanced bridge w = (10, 21, 15, 30, 5) Ohm, rb = 1, EMF = 2 V:
        # true Loop-2 residual is 0; flipped galvanometer sign (-I5*w5) gives -30/3203 V.
        _, i_unb, ib_unb = solve_kirchhoff_bridge(10, 21, 15, 30, 5, emf=Fraction(2), rb=Fraction(1))
        self.assertEqual(
            (i_unb[1], i_unb[2], i_unb[3], i_unb[4], i_unb[5], ib_unb),
            (
                Fraction(198, 3203),
                Fraction(-195, 3203),
                Fraction(133, 3203),
                Fraction(-136, 3203),
                Fraction(3, 3203),
                Fraction(331, 3203),
            ),
        )
        kvl_loop1 = i_unb[1] * 10 + i_unb[5] * 5 - i_unb[3] * 15
        kvl_loop2 = i_unb[2] * 21 + i_unb[5] * 5 - i_unb[4] * 30
        kvl_loop2_wrong = i_unb[2] * 21 - i_unb[5] * 5 - i_unb[4] * 30
        self.assertEqual(kvl_loop1, Fraction(0))
        self.assertEqual(kvl_loop2, Fraction(0))
        self.assertEqual(kvl_loop2_wrong, Fraction(-30, 3203))

        # B1: Faraday dual-voltmeter loop (R1 = 100, R2 = 900, dPhi/dt = 1 Wb/s):
        # distinct ideal open-circuit readings (+1/10 V, -9/10 V) vs 10 MOhm-loaded readings
        # (+100009/1000018 V, -900009/1000018 V), both with exact difference V1 - V2 = 1 V.
        r1_loop, r2_loop, dphi_dt = Fraction(100), Fraction(900), Fraction(1)
        i_ind = dphi_dt / (r1_loop + r2_loop)
        v1_ind, v2_ind = i_ind * r1_loop, -i_ind * r2_loop
        self.assertEqual((i_ind, v1_ind, v2_ind, v1_ind - v2_ind), (
            Fraction(1, 1000), Fraction(1, 10), Fraction(-9, 10), Fraction(1),
        ))
        rv_dmm = Fraction(10_000_000)
        r1_eff = pmb.ideal_parallel(r1_loop, rv_dmm)
        r2_eff = pmb.ideal_parallel(r2_loop, rv_dmm)
        self.assertEqual(r1_eff, Fraction(10_000_000, 100_001))
        self.assertEqual(r2_eff, Fraction(90_000_000, 100_009))
        i_dmm = dphi_dt / (r1_eff + r2_eff)
        v1_dmm = i_dmm * r1_eff
        v2_dmm = -i_dmm * r2_eff
        self.assertEqual(v1_dmm, Fraction(100_009, 1_000_018))
        self.assertEqual(v2_dmm, Fraction(-900_009, 1_000_018))
        self.assertNotEqual(v1_dmm, v1_ind)
        self.assertNotEqual(v2_dmm, v2_ind)
        self.assertEqual(v1_dmm - v2_dmm, Fraction(1))

        # Stray Loop-1 Faraday pickup E1 = -10/327 V spoofs exact I5 = 0 on unbalanced w2 = 21
        fn = solve_bridge_with_loop_emf(10, 21, 15, 30, 5, emf_loop1=Fraction(-10, 327))
        self.assertEqual(
            fn,
            (
                Fraction(20, 327),
                Fraction(-20, 327),
                Fraction(14, 327),
                Fraction(-14, 327),
                Fraction(0),
                Fraction(34, 327),
            ),
        )

    def test_parallel_kernel_three_domains_and_busbar_boundaries(self):
        # B2: All three domains of kernel/parallel ParallelRatPair:
        # (1) Double short (0, 0) excluded by ParallelDefined (0 < r1 + r2)
        self.assertFalse(impl_parallel_defined(0, 0))
        self.assertIsNone(impl_parallel_exact(0, 0))
        self.assertIsNone(impl_parallel_voltage_exact(5, 0, 0))
        self.assertIsNone(exact_parallel_spec(0, 0))

        # (2) Single short (0, 1) and (1, 0): returns 0 // 1 == 0 in Q;
        # ClearedParallelEq holds (0 * 1 == 1 * 0), while strict req < min(0, 1) is False (0 == 0).
        for r_a, r_b in ((0, 1), (1, 0), (0, 255)):
            self.assertTrue(impl_parallel_defined(r_a, r_b))
            pair = impl_parallel_exact(r_a, r_b)
            self.assertEqual(pair, (0, r_a + r_b))
            num, den = pair  # type: ignore[misc]
            self.assertGreater(den, 0)
            self.assertEqual(num * (r_a + r_b), den * (r_a * r_b))
            req = Fraction(num, den)
            self.assertEqual(req, Fraction(0))
            self.assertEqual(exact_parallel_spec(r_a, r_b), Fraction(0))
            self.assertFalse(req < min(r_a, r_b))
            self.assertEqual(impl_parallel_voltage_exact(5, r_a, r_b), (0, r_a + r_b))

        # (3) Strictly positive inputs (0 < r1, 0 < r2): ReciprocalLawRat, strict req < min(r1, r2),
        # AM-HM 4*req <= r1 + r2, and non-closure over N (1 || 1 = 1/2).
        for r_a, r_b, expected_q in ((3, 6, Fraction(2)), (1, 1, Fraction(1, 2)), (3, 5, Fraction(15, 8))):
            self.assertTrue(impl_parallel_defined(r_a, r_b))
            num, den = impl_parallel_exact(r_a, r_b)  # type: ignore[misc]
            req = Fraction(num, den)
            self.assertEqual(req, expected_q)
            self.assertEqual(Fraction(1, 1) / req, Fraction(1, r_a) + Fraction(1, r_b))
            self.assertLess(req, min(r_a, r_b))
            self.assertLessEqual(4 * req, r_a + r_b)

        # Positive two-rail busbar nodal KCL, reciprocity, and r -> 0 limit on (3, 6, 1/2)
        nodes = ("A1", "A2", "B1", "B2")
        r1, r2, r_rail = Fraction(3), Fraction(6), Fraction(1, 2)
        edges = pmb.busbar_edges(r1, r2, r_rail)
        i_test = Fraction(10)

        lad_near = pmb.solve_nodal_kcl(nodes, edges, "A1", "B1", i_test)
        lad_far = pmb.solve_nodal_kcl(nodes, edges, "A2", "B2", i_test)
        diag_fwd = pmb.solve_nodal_kcl(nodes, edges, "A1", "B2", i_test)
        diag_rev = pmb.solve_nodal_kcl(nodes, edges, "A2", "B1", i_test)

        rp = pmb.ideal_parallel(r1, r2)
        self.assertEqual(rp, Fraction(2))
        self.assertEqual(lad_near.driving_point, Fraction(21, 10))
        self.assertEqual(lad_far.driving_point, Fraction(12, 5))
        self.assertEqual(diag_fwd.driving_point, Fraction(91, 40))
        self.assertEqual(diag_rev.driving_point, Fraction(91, 40))
        self.assertEqual(lad_near.edge_currents["R1"] / lad_near.edge_currents["R2"], Fraction(7, 3))
        self.assertEqual(diag_fwd.edge_currents["R1"] / diag_fwd.edge_currents["R2"], Fraction(13, 7))

        self.assertEqual(lad_near.transfer("A2", "B2"), Fraction(9, 5))
        self.assertEqual(lad_far.transfer("A1", "B1"), Fraction(9, 5))
        self.assertEqual(diag_fwd.transfer("A2", "B1"), Fraction(71, 40))
        self.assertEqual(diag_rev.transfer("A1", "B2"), Fraction(71, 40))
        self.assertEqual(diag_fwd.driving_point - diag_fwd.transfer("A2", "B1"), r_rail)
        self.assertEqual(
            lad_near.transfer("A2", "B2") - diag_fwd.transfer("A2", "B1"),
            r_rail * r_rail / (r1 + r2 + 2 * r_rail),
        )
        self.assertLess(lad_near.transfer("A2", "B2"), rp)
        self.assertLess(rp, lad_near.driving_point)
        for sol in (lad_near, lad_far, diag_fwd, diag_rev):
            self.assertEqual(sol.max_kcl_residual, Fraction(0))
            self.assertEqual(sol.power_residual, Fraction(0))

        # Single-short busbar boundary (R1 = 0, R2 = 1, r = 1):
        # near-end drive shorts A1 to B1 (I2 = 0, Z_trans = R_p = R_in(A1,B1) = 0 Ohm),
        # while far-end and diagonal drives remain distinct-node and reciprocal.
        r1_s, r2_s, r_s = Fraction(0), Fraction(1), Fraction(1)
        d_s = r1_s + r2_s + 2 * r_s
        self.assertEqual(d_s, Fraction(3))
        self.assertEqual(r1_s * (r2_s + 2 * r_s) / d_s, Fraction(0))
        self.assertEqual(r1_s * r2_s / d_s, Fraction(0))
        self.assertEqual(exact_parallel_spec(0, 1), Fraction(0))
        short_edges = pmb.busbar_edges(r1_s, r2_s, r_s)
        with self.assertRaises(ValueError):
            pmb.solve_nodal_kcl(nodes, short_edges, "A1", "B1", Fraction(3))
        short_far = pmb.solve_nodal_kcl(nodes, short_edges, "A2", "B2", Fraction(3))
        short_diag_fwd = pmb.solve_nodal_kcl(nodes, short_edges, "A1", "B2", Fraction(3))
        short_diag_rev = pmb.solve_nodal_kcl(nodes, short_edges, "A2", "B1", Fraction(3))
        self.assertEqual(short_far.driving_point, Fraction(2, 3))
        self.assertEqual(short_far.transfer("A1", "B1"), Fraction(0))
        self.assertEqual(short_diag_fwd.driving_point, Fraction(2, 3))
        self.assertEqual(short_diag_rev.driving_point, Fraction(2, 3))
        self.assertEqual(short_diag_fwd.transfer("A2", "B1"), Fraction(-1, 3))
        self.assertEqual(short_diag_rev.transfer("A1", "B2"), Fraction(-1, 3))

        # Issue #20 benchmark R1 = 3, R2 = 5, r = 1 Ohm (R_p = 15/8 Ohm)
        i20 = pmb.analyze_busbar_case(3, 5, 1, 15)
        self.assertEqual(i20["ideal_parallel_ohm"]["exact"], "15/8")
        self.assertEqual(i20["ladder_feed_A1_B1"]["R_lad_ohm"]["exact"], "21/10")
        self.assertEqual(i20["ladder_feed_A1_B1"]["R_lad_swapped_ohm"]["exact"], "5/2")
        self.assertEqual(i20["diagonal_feed_A1_B2"]["R_diag_ohm"]["exact"], "12/5")
        self.assertEqual(i20["ladder_feed_A1_B1"]["R_trans_A2B2_ohm"]["exact"], "3/2")
        self.assertEqual(
            i20["ladder_feed_A1_B1"]["reciprocal"]["loaded_transresistance_ohm"]["exact"],
            "3/2",
        )
        self.assertEqual(i20["diagonal_feed_A1_B2"]["R_sense_A2B1_ohm"]["exact"], "7/5")
        self.assertEqual(
            i20["diagonal_feed_A1_B2"]["reciprocal"]["loaded_transresistance_ohm"]["exact"],
            "7/5",
        )

        # Zero-rail limit r = 0 collapses all driving-point and transfer resistances to R_p = 2 Ohm
        zero_edges = pmb.busbar_edges(r1, r2, Fraction(0))
        sol_r0_near = pmb.solve_nodal_kcl(nodes, zero_edges, "A1", "B1", i_test)
        sol_r0_diag = pmb.solve_nodal_kcl(nodes, zero_edges, "A1", "B2", i_test)
        self.assertEqual(sol_r0_near.driving_point, rp)
        self.assertEqual(sol_r0_near.transfer("A2", "B2"), rp)
        self.assertEqual(sol_r0_diag.driving_point, rp)
        self.assertEqual(sol_r0_diag.transfer("A2", "B1"), rp)
        self.assertEqual(
            sol_r0_near.edge_currents["R1"] / sol_r0_near.edge_currents["R2"],
            r2 / r1,
        )

    def test_widened_kernel_bounds_vs_u8_u16_wraparound_and_quantization(self):
        # Widened Stage 0 u8 -> u16 -> u32 bounds vs narrow u8 modular wraparound
        self.assertEqual(255 + 255, 510)
        self.assertEqual(255 * (255 + 255), 130_050)
        self.assertEqual(255 * 65_535, 16_711_425)
        self.assertLess(16_711_425, 1 << 32)
        self.assertEqual((200 + 100) % 256, 44)
        self.assertEqual((1 + 255) % 256, 0)

        # u16 parallel product/sum wraparound failure witnesses on [1, 65535]^2
        self.assertEqual((1000 * 8192) % pmb.U16_MOD, 0)
        w_8192 = pmb._u16_witness(1000, 8192)
        self.assertEqual(w_8192["wrapped_product_mod_65536"], 0)
        self.assertEqual(w_8192["pure_u16_floor_ohm"], 0)
        w_256 = pmb._u16_witness(256, 256)
        self.assertEqual(w_256["true_R_p_ohm"]["exact"], "128")
        self.assertEqual(w_256["wrapped_product_mod_65536"], 0)
        self.assertEqual(w_256["pure_u16_floor_ohm"], 0)

        w_mid = pmb._u16_witness(32768, 32769)
        self.assertEqual(w_mid["true_product"], 1_073_774_592)
        self.assertGreater(w_mid["true_product"], pmb.U16_MAX)
        self.assertEqual(w_mid["wrapped_product_mod_65536"], 32768)
        self.assertEqual(w_mid["wrapped_sum_mod_65536"], 1)
        self.assertEqual(w_mid["pure_u16_floor_ohm"], 32768)
        self.assertGreaterEqual(w_mid["pure_u16_floor_ohm"], min(32768, 32769))

        w_above_both = pmb._u16_witness(363, 65174)
        self.assertEqual(w_above_both["pure_u16_floor_ohm"], 65202)
        self.assertGreater(w_above_both["pure_u16_floor_ohm"], max(363, 65174))

        w_div0 = pmb._u16_witness(1, 65535)
        self.assertTrue(w_div0["pure_u16_division_by_zero"])

        # B3: Exhaustive proof of the 124 unordered positive u16 double-wraparound pairs
        # that agree after flooring both results: 3 also match the exact rational resistance
        # (a*b) / (a+b), while the other 121 agree only after flooring.
        matches = find_u16_double_wrap_exact_matches()
        self.assertEqual(
            matches,
            [
                (810, 64800, 52_488_000, 65_610, 59_200, 74, 800),
                (1599, 63960, 102_272_040, 65_559, 35_880, 23, 1560),
                (21846, 43692, 954_495_432, 65_538, 29_128, 2, 14564),
            ],
        )
        for a, b, prod, tot, n, d, exact_ohm in matches:
            self.assertGreaterEqual(prod, pmb.U16_MOD)
            self.assertGreater(tot, pmb.U16_MOD)
            self.assertEqual(Fraction(n, d), Fraction(prod, tot))
            self.assertEqual(Fraction(prod, tot), Fraction(exact_ohm))
            self.assertEqual(n // d, exact_ohm)
            self.assertEqual(prod // tot, exact_ohm)
            self.assertLess(exact_ohm, min(a, b))

        floor_matches = find_u16_double_wrap_floor_matches()
        floor_set = set(floor_matches)
        exact_pair_set = {(a, b) for a, b, *_ in matches}
        floor_only_set = floor_set - exact_pair_set
        self.assertEqual(len(floor_matches), 124)
        self.assertEqual(len(floor_set), 124)
        self.assertTrue(exact_pair_set.issubset(floor_set))
        self.assertEqual(len(floor_only_set), 121)
        self.assertIn((444, 65224), floor_only_set)
        self.assertNotEqual(
            Fraction((444 * 65224) % pmb.U16_MOD, (444 + 65224) % pmb.U16_MOD),
            Fraction(444 * 65224, 444 + 65224),
        )
        self.assertEqual(
            ((444 * 65224) % pmb.U16_MOD) // ((444 + 65224) % pmb.U16_MOD),
            (444 * 65224) // (444 + 65224),
        )

        # S = 65536 floored conductance quantization
        cq = pmb.conductance_quantization_section()
        q16 = cq["verification_stats"]["S_65536_boundary"]
        self.assertEqual(
            q16,
            {
                "pairs_checked": 14,
                "g2_zero_pairs": 5,
                "exact_ge_R1_pairs": 5,
                "exact_gt_R1_pairs": 3,
                "floor_ge_R1_pairs": 5,
                "floor_gt_R1_pairs": 1,
                "theorem_exceptions": 0,
            },
        )
        ghost_1000 = pmb._conductance_witness(1000, 65537, 65536)
        self.assertEqual(ghost_1000["g2"], 0)
        self.assertEqual(ghost_1000["R_q_floor_ohm"], 1008)
        self.assertGreater(ghost_1000["R_q_floor_ohm"], 1000)

        collapsed = {
            pmb._conductance_witness(65536, r2, 65536)["R_q_floor_ohm"]
            for r2 in range(65537, 65551)
        }
        self.assertEqual(collapsed, {65536})

    def test_prose_witness_strings_match_computed_values(self):
        graph = kg.load_json_strict(GRAPH)
        nodes = {n["id"]: n for n in graph["nodes"]}
        doc_text = DOC.read_text("utf-8")

        def node_corpus(node_id: str) -> str:
            node = nodes[node_id]
            parts = [node["statement"]]
            parts.extend(fr["quantitative_effect"] for fr in node["failure_records"])
            return " ".join(parts)

        # 0. Exhaustively verify all 2^6 - 1 = 63 non-empty assumption/adapter drop combinations
        single_closures = {
            pid: set(kg.revise_graph(graph, [pid])["invalidated"])
            for pid in (
                "dc.assumption.steady_charge_conservation",
                "dc.assumption.electrostatic_loop_closure",
                "dc.assumption.linear_ohmic_elements",
                "dc.adapter.whole_circuit_to_element",
                "dc.assumption.equipotential_busbars",
                "dc.assumption.unbounded_exact_arithmetic",
            )
        }
        premise_ids = tuple(single_closures.keys())
        checked_subsets = 0
        for r in range(1, len(premise_ids) + 1):
            for subset in itertools.combinations(premise_ids, r):
                rev = kg.revise_graph(graph, list(subset))
                expected_union = set().union(*(single_closures[p] for p in subset))
                self.assertEqual(set(rev["invalidated"]), expected_union)
                for k_id in ALL_KERNELS:
                    self.assertIn(k_id, rev["unaffected_reusable"])
                checked_subsets += 1
        self.assertEqual(checked_subsets, 63)

        # 1. Computed ideal & 10 MOhm Faraday dual-voltmeter readings bound by ordered meter clauses
        rv = Fraction(10_000_000)
        a_eff = pmb.ideal_parallel(Fraction(100), rv)
        b_eff = pmb.ideal_parallel(Fraction(900), rv)
        v1_10m = a_eff / (a_eff + b_eff)
        v2_10m = -b_eff / (a_eff + b_eff)
        faraday_text = node_corpus("dc.counterexample.inductive_faraday_loop")
        m_faraday = re.search(
            r"ideal open-circuit voltmeters.*?read V_1 = ([+-]?\d+/\d+) V and V_2 = ([+-]?\d+/\d+) V, "
            r"while two finite 10 MOhm voltmeters \(effective parallel arcs 100 \|\| 10\^7 = (\d+/\d+) Ohm "
            r"and 900 \|\| 10\^7 = (\d+/\d+) Ohm\) read V_1 = ([+-]?\d+/\d+) V and V_2 = ([+-]?\d+/\d+) V",
            faraday_text,
        )
        self.assertIsNotNone(m_faraday)
        self.assertEqual(
            tuple(Fraction(g) for g in m_faraday.groups()),
            (Fraction(1, 10), Fraction(-9, 10), a_eff, b_eff, v1_10m, v2_10m),
        )
        m_spoof = re.search(
            r"w = \(10, 21, 15, 30, 5\) Ohm \(E = 2 V, r_b = 1 Ohm\), "
            r"an induced Loop-1 EMF of ([+-]?\d+/\d+) V drives exact currents "
            r"\(([+-]?\d+(?:, [+-]?\d+){5})\)/(\d+) A with a false galvanometer null I_5 = ([+-]?\d+)",
            faraday_text,
        )
        self.assertIsNotNone(m_spoof)
        spoof_emf = Fraction(m_spoof.group(1))
        spoof_den = int(m_spoof.group(3))
        spoof_nums = tuple(Fraction(int(tok.strip()), spoof_den) for tok in m_spoof.group(2).split(","))
        spoof_sol = solve_bridge_with_loop_emf(
            10, 21, 15, 30, 5, emf=Fraction(2), rb=Fraction(1), emf_loop1=spoof_emf
        )
        self.assertEqual(spoof_emf, Fraction(-10, 327))
        self.assertEqual(spoof_nums, spoof_sol)
        self.assertEqual(spoof_sol[4], Fraction(int(m_spoof.group(4))))
        self.assertEqual(int(m_spoof.group(4)), 0)

        electro_text = node_corpus("dc.assumption.electrostatic_loop_closure")
        for token in (f"+{v1_10m}", f"{v2_10m}", "-10/327"):
            self.assertIn(token, faraday_text)
            self.assertIn(token, electro_text)
            self.assertIn(token, doc_text)

        # 2. Computed -30/3203 V Wheatstone Loop-2 flipped-sign residual
        _, i_unb, _ = solve_kirchhoff_bridge(10, 21, 15, 30, 5, emf=Fraction(2), rb=Fraction(1))
        wrong_loop2 = i_unb[2] * 21 - i_unb[5] * 5 - i_unb[4] * 30
        self.assertIn(f"{wrong_loop2}", node_corpus("dc.law.wheatstone_bridge_balance"))
        self.assertIn(f"{wrong_loop2}", node_corpus("dc.kernel.kirchhoff_bridge_rattle"))
        self.assertIn(f"{wrong_loop2}", doc_text)

        # 3. Port-ordered two-rail busbar driving-point, current-ratio, and reciprocity clauses
        b_nodes = ("A1", "A2", "B1", "B2")
        b_edges = pmb.busbar_edges(Fraction(3), Fraction(6), Fraction(1, 2))
        lad_near = pmb.solve_nodal_kcl(b_nodes, b_edges, "A1", "B1", Fraction(10))
        lad_far = pmb.solve_nodal_kcl(b_nodes, b_edges, "A2", "B2", Fraction(10))
        diag = pmb.solve_nodal_kcl(b_nodes, b_edges, "A1", "B2", Fraction(10))

        e20 = pmb.busbar_edges(Fraction(3), Fraction(5), Fraction(1))
        n20 = pmb.solve_nodal_kcl(b_nodes, e20, "A1", "B1", Fraction(10))
        f20 = pmb.solve_nodal_kcl(b_nodes, e20, "A2", "B2", Fraction(10))
        d20 = pmb.solve_nodal_kcl(b_nodes, e20, "A1", "B2", Fraction(10))

        busbar_text = node_corpus("dc.model.two_rail_busbar_network")
        # Enforce port order declared in prose: near-end R_in(A1,B1), far-end R_in(A2,B2), diagonal R_in(A1,B2)
        self.assertRegex(
            busbar_text,
            r"near-end R_in\(A1,B1\).*?far-end R_in\(A2,B2\).*?diagonal R_in\(A1,B2\)",
        )
        m_bus = re.search(
            r"At R_1 = 3, R_2 = 6, r = 1/2 Ohm \(ideal R_p = (\d+(?:/\d+)?) Ohm\), "
            r"inputs are (\d+/\d+), (\d+/\d+), and (\d+/\d+) Ohm "
            r"with current ratios (\d+/\d+) and (\d+/\d+) "
            r"\(and (\d+/\d+), (\d+/\d+), (\d+/\d+) Ohm on Issue #20 R_1 = 3, R_2 = 5, r = 1 Ohm "
            r"vs R_p = (\d+/\d+) Ohm\)",
            busbar_text,
        )
        self.assertIsNotNone(m_bus)
        self.assertEqual(
            tuple(Fraction(g) for g in m_bus.groups()),
            (
                pmb.ideal_parallel(Fraction(3), Fraction(6)),
                lad_near.driving_point,
                lad_far.driving_point,
                diag.driving_point,
                lad_near.edge_currents["R1"] / lad_near.edge_currents["R2"],
                diag.edge_currents["R1"] / diag.edge_currents["R2"],
                n20.driving_point,
                f20.driving_point,
                d20.driving_point,
                pmb.ideal_parallel(Fraction(3), Fraction(5)),
            ),
        )

        m_doc_bus = re.search(
            r"`(\d+/\d+) Ohm` \(near end `A1,B1`\), `(\d+/\d+) Ohm` \(far end `A2,B2`\), "
            r"and `(\d+/\d+) Ohm` \(diagonal `A1,B2`\)",
            doc_text,
        )
        self.assertIsNotNone(m_doc_bus)
        self.assertEqual(
            tuple(Fraction(g) for g in m_doc_bus.groups()),
            (lad_near.driving_point, lad_far.driving_point, diag.driving_point),
        )

        recip_text = node_corpus("dc.law.rayleigh_carson_reciprocity")
        m_recip = re.search(
            r"Z_trans\(A1B1 <-> A2B2\) = R_1 R_2 / D \((\d+/\d+) Ohm for 3, 6, 1/2; (\d+/\d+) Ohm for 3, 5, 1\) "
            r"and Z_sense\(A1B2 <-> A2B1\) = \(R_1 R_2 - r\^2\) / D "
            r"\((\d+/\d+) Ohm for 3, 6, 1/2; (\d+/\d+) Ohm for 3, 5, 1\)",
            recip_text,
        )
        self.assertIsNotNone(m_recip)
        self.assertEqual(
            tuple(Fraction(g) for g in m_recip.groups()),
            (
                lad_near.transfer("A2", "B2"),
                n20.transfer("A2", "B2"),
                diag.transfer("A2", "B1"),
                d20.transfer("A2", "B1"),
            ),
        )
        m_open_port = re.search(
            r"strict bracket Z_trans < R_p < R_in\(A1,B1\) under near-end drive at \(A1,B1\) "
            r"with open far port \(I_port2 = ([+-]?\d+) external port current at \(A2,B2\)\)",
            recip_text,
        )
        self.assertIsNotNone(m_open_port)
        self.assertEqual(int(m_open_port.group(1)), 0)
        # Verify internal branch R2 carries nonzero current (3 A under 10 A drive) while port 2 is open:
        self.assertEqual(lad_near.edge_currents["R2"], Fraction(3))
        m_short_r2 = re.search(
            r"single near-end short \(R_1 = 0, R_2 = 1, r = 1 Ohm\) collapses A1 to B1 with I_R2 = ([+-]?\d+)",
            busbar_text,
        )
        self.assertIsNotNone(m_short_r2)
        self.assertEqual(int(m_short_r2.group(1)), 0)

        # 4. Pair-bound verification of EVERY u16 failure witness and all 3 exact double-wraparound pairs
        arith_text = node_corpus("dc.assumption.unbounded_exact_arithmetic")
        quant_text = node_corpus("dc.model.quantized_u16_parallel")

        m_zero_wrap = re.search(
            r"\((\d+), (\d+)\) and \((\d+), (\d+)\) wrap to (\d+) Ohm "
            r"\(true (\d+(?:/\d+)?) and (\d+)/(\d+) = (\d+/\d+) Ohm\)",
            quant_text,
        )
        self.assertIsNotNone(m_zero_wrap)
        a1, b1, a2, b2, w_zero, t1_str, unred_num, unred_den, red_str = m_zero_wrap.groups()
        p1 = (int(a1), int(b1))
        p2 = (int(a2), int(b2))
        self.assertEqual((p1, p2), ((256, 256), (1000, 8192)))
        self.assertEqual(((p1[0] * p1[1]) % pmb.U16_MOD) // ((p1[0] + p1[1]) % pmb.U16_MOD), int(w_zero))
        self.assertEqual(((p2[0] * p2[1]) % pmb.U16_MOD) // ((p2[0] + p2[1]) % pmb.U16_MOD), int(w_zero))
        self.assertEqual(Fraction(t1_str), Fraction(p1[0] * p1[1], p1[0] + p1[1]))
        self.assertEqual((int(unred_num), int(unred_den)), (p2[0] * p2[1], p2[0] + p2[1]))
        self.assertEqual(Fraction(int(unred_num), int(unred_den)), Fraction(red_str))
        self.assertEqual(Fraction(red_str), Fraction(p2[0] * p2[1], p2[0] + p2[1]))

        m_mid_wrap = re.search(
            r"\((\d+), (\d+)\) wraps true product ([\d,]+) and sum (\d+) to (\d+) / (\d+) = (\d+) Ohm",
            quant_text,
        )
        self.assertIsNotNone(m_mid_wrap)
        ma, mb, m_prod, m_sum, m_wn, m_wd, m_wohm = m_mid_wrap.groups()
        ia, ib = int(ma), int(mb)
        self.assertEqual(ia * ib, int(m_prod.replace(",", "")))
        self.assertEqual(ia + ib, int(m_sum))
        self.assertEqual((ia * ib) % pmb.U16_MOD, int(m_wn))
        self.assertEqual((ia + ib) % pmb.U16_MOD, int(m_wd))
        self.assertEqual(int(m_wn) // int(m_wd), int(m_wohm))

        m_above = re.search(
            r"\((\d+), (\d+)\) wraps to (\d+) Ohm > max\(R1, R2\) "
            r"\(one of ([\d,]+) unordered pairs above both inputs\); "
            r"and ([\d,]+) unordered pairs hit division by zero\. "
            r"Of the (\d+) unordered double-wrap pairs that agree after flooring both results, "
            r"(\d+) also match the exact rational resistance \(the other (\d+) agree only after flooring\):",
            quant_text,
        )
        self.assertIsNotNone(m_above)
        aa, ab, a_ohm = int(m_above.group(1)), int(m_above.group(2)), int(m_above.group(3))
        cnt_above = int(m_above.group(4).replace(",", ""))
        cnt_div0 = int(m_above.group(5).replace(",", ""))
        cnt_floor_all = int(m_above.group(6))
        cnt_exact = int(m_above.group(7))
        cnt_floor_only = int(m_above.group(8))
        self.assertEqual(((aa * ab) % pmb.U16_MOD) // ((aa + ab) % pmb.U16_MOD), a_ohm)
        self.assertGreater(a_ohm, max(aa, ab))

        m = pmb.U16_MOD
        expected_div0 = sum(1 for a in range(1, m) if a <= m - a < m)
        expected_above = 0
        for a in range(1, m):
            for d in range(1, (m - 1) // (a + 1) + 1):
                b = m + d - a
                if a <= b < m and ((a * b) % m) // d > b:
                    expected_above += 1
        self.assertEqual(cnt_above, expected_above)
        self.assertEqual(cnt_div0, expected_div0)

        parsed_fixed = [
            tuple(int(x) for x in row)
            for row in re.findall(
                r"\((\d+), (\d+)\) -> (\d+)/(\d+) = (\d+)/(\d+) = (\d+) Ohm",
                quant_text,
            )
        ]
        expected_fixed = find_u16_double_wrap_exact_matches()
        expected_floor = set(find_u16_double_wrap_floor_matches())
        expected_exact_pairs = {(a, b) for a, b, *_ in expected_fixed}
        self.assertEqual(parsed_fixed, expected_fixed)
        self.assertEqual(cnt_floor_all, len(expected_floor))
        self.assertEqual(cnt_exact, len(expected_exact_pairs))
        self.assertEqual(cnt_floor_only, len(expected_floor - expected_exact_pairs))
        self.assertEqual((cnt_floor_all, cnt_exact, cnt_floor_only), (124, 3, 121))
        for a, b, *_ in expected_fixed:
            pair_str = f"({a}, {b})"
            self.assertIn(pair_str, arith_text)
            self.assertIn(pair_str, doc_text)


if __name__ == "__main__":
    unittest.main()
