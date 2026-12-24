"""Offline tests for the CoThinker audit and its constructive counterexamples."""
from dataclasses import replace
import errno
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import cothinker_benchmark as cb

CLI = [sys.executable, "-I", "-O", str(ROOT / "tools/cothinker_benchmark.py")]
MODELS = (cb.M1, cb.M2, cb.M3, cb.M4)
ACETATE, ETHANOL = "CH3COO-", "C2H5OH"
NOTE = ROOT / "contributions/cothinker-ketene/cothinker-ketene-pathway-benchmark.json"
_POSIX_SYMLINK_SKIP_ERRNOS = frozenset({errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EPERM})
_WINDOWS_SYMLINK_SKIP_WINERRORS = frozenset({1, 1314})


def _is_symlink_capability_error(exc: OSError) -> bool:
    if os.name == "nt" and exc.winerror in _WINDOWS_SYMLINK_SKIP_WINERRORS:
        return True
    return exc.errno in _POSIX_SYMLINK_SKIP_ERRNOS


class ManuscriptTests(unittest.TestCase):
    def test_live_registry_and_contribution(self):
        fields = cb.audit_registry()
        self.assertEqual(fields["status"], "indirect")
        self.assertEqual(fields["locator"], "Fig. 2 · Table 1 · CO* + CH₂*")
        self.assertEqual(fields["task"], "cothinker-ketene")
        self.assertEqual(fields["source"], "src-cothinker-ketene")
        self.assertLessEqual(NOTE.stat().st_size, 128 * 1024)
        record = json.loads(NOTE.read_text(encoding="utf-8"))
        self.assertEqual(set(record), {"task", "source", "kind", "draft"})
        self.assertEqual(record["kind"], "counterexample")
        for key in ("task", "source"):
            self.assertEqual(record[key], fields[key])
        self.assertEqual(set(record["draft"]), {"summary", "artifact", "evidence", "limitations"})
        self.assertTrue(all(record["draft"].values()))
        self.assertIn("ghost-co-ch2-route-untested-design-and-fig5-audit.json", record["draft"]["artifact"])
        for digest in (cb.PDF_SHA256, cb.FIG5_SHA256):
            self.assertIn(digest, " ".join(record["draft"]["evidence"]))

    def test_registry_drift_fails(self):
        data = json.loads((ROOT / "conjectures.json").read_text(encoding="utf-8"))
        col = next(c for c in data["collections"] if c["id"] == "cothinker")
        entry = next(e for e in col["entries"] if e["key"] == "ketene")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "conjectures.json"
            for key in ("status", "locator"):
                with (self.subTest(key=key), patch.dict(entry, {key: "changed"}),
                      patch.object(cb, "REGISTRY", path)):
                    path.write_text(json.dumps(data), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, key):
                        cb.evaluate()

    def test_two_entries_and_ethylene_only_ch2_fragment(self):
        graph = cb.graph_audit(cb.FIG2)
        self.assertEqual(graph["reported_fig2_and_p13"], dict(nodes=32, edges=41, paths=9, products=4))
        self.assertEqual(graph["couplings_to_ketene"], ["CHO* + CO* -> COCHO*", "CO* + CO* -> OCCO*"])
        self.assertEqual(len(graph["ketene_paths"]), 2)
        self.assertEqual({tuple(p[-4:]) for p in graph["ketene_paths"]}, {
            ("OCCO*", "OCCOH*", "HCCO*", "H2CCO*"), ("CHO*", "COCHO*", "HCCO*", "H2CCO*"),
        })
        self.assertFalse(graph["ch2_star_node"])
        self.assertFalse(graph["co_ch2_to_ketene"])
        self.assertEqual(graph["ch2_labels"], ["CH2CH*"])
        self.assertEqual(graph["ch2_terminal_products"], ["C2H4"])
        for path in cb.paths_to(cb.FIG2, "CH2CH*"):
            self.assertEqual([e.product for e in path[-3:]], ["HCCOH*", "CCH*", "CH2CH*"])
        for path in cb.paths_to(cb.FIG2, ACETATE):
            self.assertEqual([e.product for e in path[-3:]], ["H2CCO*", "H2CCO(aq)", ACETATE])
        for path in cb.paths_to(cb.FIG2, "C2H5OH"):
            self.assertEqual([e.product for e in path[-3:]], ["H2CCO*", "CH3CHO", "C2H5OH"])

    def test_inserting_claimed_edge_changes_reachability(self):
        modified = cb.FIG2 + (cb.Step(("CO*",), "CH2*", "hypothetical"),)
        self.assertTrue(cb.graph_audit(modified)["ch2_star_node"])
        self.assertFalse(cb.graph_audit(modified)["co_ch2_to_ketene"])
        added = cb.Step(("CH2*", "CO*"), "H2CCO*", "hypothetical coupling")
        graph = cb.graph_audit((*modified, added))
        self.assertTrue(graph["co_ch2_to_ketene"])
        self.assertEqual(len(graph["ketene_paths"]), 3)

    def test_product_accounting(self):
        graph = cb.graph_audit(cb.FIG2)
        box = {ACETATE, "CO", "CH4", "C2H4"}
        self.assertEqual(set(graph["fig2b_box"]), box)
        self.assertEqual(set(graph["fig2a_outlets"]), box | {"C2H5OH"})
        self.assertEqual(set(graph["combined"]), box | {"C2H5OH", "HCOO-"})
        self.assertEqual(graph["outside_combined"], ["CH3OH"])
        self.assertEqual(set(graph["unplotted_including_her"]), {"C2H4", "H2", "CO", "CH4", "C2H5OH"})

    def test_native_coordinates_and_cross_panel_controls(self):
        audit = cb.figure5_audit()
        self.assertEqual(audit["highest"], {"7.5": "1:1", "delta_pp": "3:1", "fold": "3:1"})
        for ratio, low, high in [("4:1", 604, 1609), ("3:1", 1000, 3008),
                                 ("2:1", 1501, 2806), ("1:1", 3002, 3206)]:
            a = audit["fig5a"][ratio]
            self.assertEqual((a["6.8"], a["7.5"]), (F(low, 100), F(high, 100)))
            self.assertEqual(a["delta_pp"], F(high - low, 100))
            self.assertEqual(a["fold"], F(high, low))
        self.assertEqual(audit["fig5c_at_6.8"], {
            "4:1": {"HCO3-": F("6.02"), "PO4^3-": F("5.03"), "Cl-": F("9.02")},
            "1:1": {"HCO3-": F("32.03"), "PO4^3-": F("20.04"), "Cl-": F("12.02")},
        })
        self.assertEqual(audit["bicarbonate_c_minus_a_pp"], {"4:1": F("-0.02"), "1:1": F("2.01")})
        # The earlier ±1 pp intervals miss each other by 0.01 pp.
        self.assertEqual(audit["min_common_halfwidth_1to1_pp"], F("1.005"))
        self.assertEqual(audit["max_raw_ab_acetate_gap_pp"], F(4309083, 16998700))
        self.assertEqual(audit["max_raw_5b_integer_distance_pp"], F(27792, 169987))

    def test_5b_cumulative_rounding_matches_sibling(self):
        stacks = cb.figure5_audit()["fig5b"]
        self.assertEqual((cb.Y0_5B, cb.S_5B), (F("473.870"), F("3.39974")))
        # Independent transcription in tenths of a percentage point.
        for ratio, ph, f, m, a, total in [
            ("4:1", "6.8", 780, 30, 61, 871), ("4:1", "7.5", 101, 71, 158, 330),
            ("3:1", "6.8", 601, 39, 99, 739), ("3:1", "7.5", 0, 51, 299, 350),
            ("2:1", "6.8", 201, 100, 149, 450), ("2:1", "7.5", 0, 101, 279, 380),
            ("1:1", "6.8", 180, 80, 300, 560), ("1:1", "7.5", 0, 60, 320, 380),
        ]:
            bar = stacks[ratio][ph]
            self.assertEqual([10 * bar[k] for k in ("formate", "methanol", "acetate", "total", "unplotted")],
                             [f, m, a, total, 1000 - total])
            raw = bar["before_rounding"]
            self.assertEqual(sum(raw.values()), (cb.Y0_5B - cb.FIG5B_BOUNDS[ratio, ph][2]) / cb.S_5B)
            for v in (*raw.values(), sum(raw.values())):
                self.assertLessEqual(abs(v - round(v)), F("0.17"))
        # Independent rounding of the three segments would give 6.0 instead of 6.1.
        self.assertEqual(round(stacks["4:1"]["6.8"]["before_rounding"]["acetate"], 1), 6)
        self.assertEqual(16 - stacks["4:1"]["7.5"]["acetate"], F("0.2"))


class EquivalenceTests(unittest.TestCase):
    def test_forward_model_with_equal_moles_and_unequal_currents(self):
        # Of 12 CO2, 2 go to formate, 2 to methanol, 6 to three HCCO*, 2 to CO/CH4.
        p = cb.Branches(F(12), F(1), F(1, 6), F(1, 5), F(3, 4), F(2, 3), F(0), F(0), F(1))
        flow = cb.flux(p)
        self.assertEqual((flow.co, flow.hcco, flow.bound), (10, 3, 2))
        self.assertEqual(flow.r, {"H2": 1, "HCOO-": 2, "CH3OH": 2, "CO": 1, "CH4": 1,
                                  "C2H4": 1, ETHANOL: 1, ACETATE: 1})
        self.assertEqual(flow.j_total, 60)
        self.assertEqual((flow.fe[ACETATE], flow.fe[ETHANOL]), (F(2, 15), F(1, 5)))
        reduced = cb.flux(replace(p, k_surface=F(0)))
        self.assertEqual((reduced.r[ACETATE], reduced.r[ETHANOL], reduced.j_total), (0, 2, 64))
        diverted = cb.flux(replace(p, bound_given_hcco=F(0)))
        self.assertEqual((diverted.r[ACETATE], diverted.r[ETHANOL], diverted.r["C2H4"]), (0, 0, 3))
        # Equal molar flows mask this error in the total electron inventory alone.
        with (patch.dict(cb.ELECTRONS, {ACETATE: 9, ETHANOL: 11}),
              self.assertRaisesRegex(ArithmeticError, "weighting")):
            cb.flux(p)

    def test_worked_example_in_contribution(self):
        _, bar = cb.FIG5B["3:1", "7.5"]
        params = cb.parameterizations(bar)
        m1, m2, m3, m4 = (cb.flux(params[k]) for k in MODELS)
        self.assertEqual(m1.bound, F(319, 8000))
        self.assertEqual(m1.aqueous, F(309, 8000))
        self.assertEqual(m1.captured, F(299, 8000))
        self.assertEqual(m1.readsorbed, F(1, 800))
        self.assertEqual(m2.surface, m1.captured)
        self.assertEqual(m2.r[ETHANOL], F(1, 400))
        self.assertEqual(m2.fe[ACETATE] / m2.fe[ETHANOL], F(299, 30))
        self.assertEqual(m3.fe[ACETATE] / m3.fe[ETHANOL], F(8, 3))
        self.assertEqual(m4.j_total, F(1000, 299))
        artifact = json.loads(NOTE.read_text(encoding="utf-8"))["draft"]["artifact"]
        for value in (m1.bound, m1.aqueous, m1.captured, m2.r[ETHANOL],
                      m2.r[ACETATE] / m2.r[ETHANOL], m2.fe[ACETATE] / m2.fe[ETHANOL]):
            self.assertIn(f"`{value}`", artifact)
        self.assertIn(f"`J = {m4.j_total}`", artifact)

    def test_panel_targets_are_separate(self):
        cases = cb.sweep()
        self.assertEqual([sum(c.panel == panel for c in cases) for panel in ("5a", "5b", "5c")], [8, 8, 6])
        self.assertEqual(len({(c.cu_fe, c.ph, c.buffer) for c in cases}), 12)
        audit = cb.figure5_audit()
        for c in cases:
            if c.panel == "5a":
                self.assertEqual(c.bar.acetate, audit["fig5a"][c.cu_fe][c.ph])
            elif c.panel == "5b":
                b = audit["fig5b"][c.cu_fe][c.ph]
                self.assertEqual(c.bar, (b["acetate"], b["formate"], b["methanol"]))
            else:
                self.assertEqual(c.bar.acetate, audit["fig5c_at_6.8"][c.cu_fe][c.buffer])

    def test_exact_molar_fluxes_and_charge_at_every_node(self):
        electrons = {"H2": 2, "CO": 2, "HCOO-": 2, "CH3OH": 6, "CH4": 8, ACETATE: 8,
                     "C2H4": 12, ETHANOL: 12}
        carbons = {"H2": 0, "CO": 1, "HCOO-": 1, "CH3OH": 1, "CH4": 1, ACETATE: 2,
                   "C2H4": 2, ETHANOL: 2}
        self.assertEqual(cb.ELECTRONS, electrons)
        self.assertEqual(cb.CARBONS, carbons)
        for case in cb.sweep():
            params = cb.parameterizations(case.bar)
            self.assertEqual(set(params), set(MODELS))
            flows = {k: cb.flux(p) for k, p in params.items()}
            for model, p in params.items():
                with self.subTest(case=case, model=model):
                    flow = flows[model]
                    r, j, fe = flow.r, flow.j, flow.fe
                    for prob in (p.formate_given_co2, p.methanol_given_co, p.coupled_given_remaining_co,
                                 p.bound_given_hcco):
                        self.assertTrue(0 <= prob <= 1)
                    for v in (*vars(p).values(), *r.values(), *j.values(), flow.j_total, *fe.values()):
                        self.assertIsInstance(v, F)
                        self.assertGreaterEqual(v, 0)
                    self.assertEqual(set(r), set(electrons))
                    self.assertEqual(j, {k: electrons[k] * r[k] for k in r})
                    self.assertEqual(flow.j_total, sum(j.values()))
                    self.assertEqual(fe, {k: j[k] / flow.j_total for k in r})
                    self.assertEqual(sum(fe.values()), 1)
                    self.assertEqual(tuple(100 * fe[k] for k in (ACETATE, "HCOO-", "CH3OH")), case.bar)
                    self.assertEqual(flow.r_co2_consumed, sum(carbons[k] * r[k] for k in r))
                    self.assertEqual(p.r_co2_consumed, r["HCOO-"] + flow.co)
                    self.assertEqual(flow.co, r["CH3OH"] + r["CO"] + r["CH4"] + 2 * flow.hcco)
                    self.assertEqual(flow.hcco, flow.bound + r["C2H4"])
                    self.assertEqual(flow.bound, flow.surface + flow.reduced + flow.aqueous)
                    self.assertEqual(flow.aqueous, flow.captured + flow.readsorbed)
                    self.assertEqual(flow.bound, r[ACETATE] + r[ETHANOL])
                    self.assertEqual(fe[ACETATE] / fe[ETHANOL], F(2, 3) * r[ACETATE] / r[ETHANOL])
            m1, m2, m3, m4 = (flows[k] for k in MODELS)
            self.assertEqual((m1.r, m1.j, m1.fe), (m2.r, m2.j, m2.fe))
            self.assertEqual(m1.captured, m1.r[ACETATE])
            self.assertGreater(m1.aqueous, m1.captured)
            self.assertEqual(m1.surface, 0)
            for model in (cb.M2, cb.M3, cb.M4):
                self.assertEqual((params[model].k_desorp, flows[model].aqueous), (0, 0))
            self.assertEqual(m3.r[ACETATE] / m3.r[ETHANOL], 4)
            self.assertEqual(m3.fe[ACETATE] / m3.fe[ETHANOL], F(8, 3))
            self.assertEqual((m4.r[ACETATE], m4.j[ACETATE]), (F(1, 8), 1))

    def test_gating_and_rate_perturbations(self):
        cases = {(c.panel, c.cu_fe, c.ph): c for c in cb.sweep() if c.panel in ("5a", "5b")}
        for panel in ("5a", "5b"):
            for ratio in cb.FIG5A:
                low, high = (cb.parameterizations(cases[panel, ratio, ph].bar) for ph in cb.PH)
                self.assertGreater(low[cb.M3].r_her, high[cb.M3].r_her)
                self.assertGreater(low[cb.M3].formate_given_co2, high[cb.M3].formate_given_co2)
                self.assertLess(low[cb.M3].bound_given_hcco, high[cb.M3].bound_given_hcco)
                self.assertLess(low[cb.M1].k_capture, high[cb.M1].k_capture)
                self.assertLess(low[cb.M2].k_surface, high[cb.M2].k_surface)
                for rate in ("k_capture", "k_desorp"):
                    disabled = replace(high[cb.M1], **{rate: F(0)})
                    self.assertEqual(cb.flux(disabled).fe[ACETATE], 0)
                self.assertEqual(cb.flux(replace(high[cb.M2], k_surface=F(0))).fe[ACETATE], 0)

    def test_constant_and_falling_acetate_rates_in_all_eight_pairs(self):
        rows = [cb.witness(c) for c in cb.sweep()]
        shifts = cb.denominator_shifts(rows)
        self.assertEqual([s["j_total_ratio"] for s in shifts], [
            F(604, 1609), F(125, 376), F(1501, 2806), F(1501, 1603),
            F(61, 158), F(99, 299), F(149, 279), F(15, 16),
        ])
        artifact = json.loads(NOTE.read_text(encoding="utf-8"))["draft"]["artifact"]
        for a, b in zip(shifts[:4], shifts[4:], strict=True):
            self.assertIn(f"| {a['cu_fe']} | {a['j_total_ratio']} | {b['j_total_ratio']} |", artifact)
        for s in shifts:
            low, high = [row["models"][cb.M4] for row in rows
                         if row["panel"] == s["panel"] and row["cu_fe"] == s["cu_fe"]]
            self.assertLess(low["fe"][ACETATE], high["fe"][ACETATE])
            self.assertEqual(high["j_total"] / low["j_total"], s["j_total_ratio"])
            for k in (ACETATE, ETHANOL, "C2H4"):
                self.assertEqual(high["r"][k], low["r"][k])
                self.assertEqual(high["j"][k], low["j"][k])
            for k in ("H2", "HCOO-"):
                self.assertLess(high["j"][k], low["j"][k])
            self.assertEqual(s["falling_j_total_ratio"], F(9, 10) * s["j_total_ratio"])
            self.assertEqual((s["falling_r_acetate"], s["falling_j_acetate"]), (F(9, 80), F(9, 10)))

    def test_replicate_pairing_counterexample(self):
        demo = cb.replicate_pairing_demo()
        self.assertTrue(demo["synthetic_demo"])
        self.assertIn("not from Choudhury et al.", demo["scope"])
        self.assertEqual(demo["threshold_mean_x_ratio"], F(1501, 1603))
        self.assertEqual(demo["mean_j_ratio"], F(1))
        self.assertGreater(demo["mean_j_ratio"], demo["threshold_mean_x_ratio"])

        low = demo["ph_6.8"]
        fall = demo["ph_7.5_falling_pairing"]
        rise = demo["ph_7.5_rising_pairing"]
        self.assertEqual(low["mean_j"], F(1))
        self.assertEqual(low["mean_x"], F(1501, 5000))
        self.assertEqual(low["mean_j_acetate"], F(4503, 15000))
        self.assertEqual(low["mean_j_acetate_over_15000"], "4503/15000")

        self.assertEqual((fall["mean_j"], fall["mean_x"]), (F(1), F(1603, 5000)))
        self.assertEqual((rise["mean_j"], rise["mean_x"]), (F(1), F(1603, 5000)))
        self.assertEqual(fall["mean_j_acetate"], F(4309, 15000))
        self.assertEqual(fall["mean_j_acetate_over_15000"], "4309/15000")
        self.assertEqual(rise["mean_j_acetate"], F(5309, 15000))
        self.assertEqual(rise["mean_j_acetate_over_15000"], "5309/15000")
        self.assertLess(fall["mean_j_acetate"], low["mean_j_acetate"])
        self.assertGreater(rise["mean_j_acetate"], low["mean_j_acetate"])

        record = json.loads(NOTE.read_text(encoding="utf-8"))
        artifact = record["draft"]["artifact"]
        for expected in ("4503/15000", "4309/15000", "5309/15000", "1501/1603", "not paper data"):
            self.assertIn(expected, artifact)
        protocol = cb.evaluate()["experiments"]["mechanism"]["total_current_ratio"]["protocol"]
        self.assertIn("pair J and x per run", protocol)

    def test_balance_checks_reject_wrong_stoichiometry(self):
        _, bar = cb.FIG5B["4:1", "6.8"]
        p = cb.parameterizations(bar)[cb.M1]
        with patch.dict(cb.CARBONS, {ETHANOL: 1}), self.assertRaisesRegex(ArithmeticError, "carbon"):
            cb.flux(p)
        with patch.dict(cb.ELECTRONS, {ETHANOL: 8}), self.assertRaisesRegex(ArithmeticError, "charge"):
            cb.flux(p)

    def test_separability_depends_on_signatures(self):
        rows = [cb.witness(case) for case in cb.sweep()]
        probes = cb.experiment_matrix(rows)
        matrix = probes["mechanism"]
        for name in ("acetate_fe", "fig5b_products"):
            self.assertEqual(matrix[name]["separates"], [])
        for name in ("rrde", "amine_trap", "ketene_ir"):
            self.assertEqual(matrix[name]["separates"], ["M1/M2", "M1/M3", "M1/M4"])
        self.assertEqual(matrix["resolved_currents"]["separates"],
                         ["M1/M3", "M1/M4", "M2/M3", "M2/M4", "M3/M4"])
        self.assertEqual(matrix["total_current_ratio"]["separates"], ["M1/M4", "M2/M4", "M3/M4"])
        self.assertFalse(probes["coupling"]["ketene_or_bulk_13C_alone"]["separates"])
        self.assertTrue(probes["coupling"]["time_resolved_precursors"]["separates"])
        for row in rows:
            row["models"][cb.M1] = row["models"][cb.M2]
            row["models"][cb.M4]["j_total"] = F(10)
        changed = cb.experiment_matrix(rows)["mechanism"]
        self.assertEqual(changed["rrde"]["separates"], [])
        self.assertEqual(changed["total_current_ratio"]["separates"], [])


class KineticsTests(unittest.TestCase):
    def test_uniform_scaling_and_uma_boundary(self):
        kin = cb.kinetics()
        self.assertEqual(kin["temperature_K"], 298.15)
        self.assertAlmostEqual(kin["kBT_eV"], 0.0256925791211, places=12)
        first = kin["attempt1"]
        self.assertEqual(first["shift_eV"], -0.06)
        self.assertAlmostEqual(first["rate_factor"], 10.33260748)
        self.assertEqual(first["acetate_ethylene_before"], {"prefactor_ratio": "2/3", "barrier_gap_eV": "0"})
        self.assertEqual(first["acetate_ethylene_after"], first["acetate_ethylene_before"])
        self.assertTrue(first["invariant"])
        self.assertEqual(kin["uma"]["binding_eV"], [-0.61, -0.48])
        self.assertEqual(kin["uma"]["shift_eV"], 0.13)
        self.assertEqual([kin[f"attempt{i}"]["verification"] for i in (1, 2, 3)], ["FAIL", "FAIL", "PASS"])

    def test_cho_ceiling_and_log_sensitivity(self):
        second = cb.kinetics()["attempt2"]
        self.assertEqual(second["gap_eV"], 0.07)
        self.assertAlmostEqual(second["cho_over_desorption"], 0.065577534)
        ceiling = 1 / (1 + math.exp(0.07 / (8.617333262e-5 * 298.15)))
        self.assertAlmostEqual(second["cho_ceiling_per_feed"], ceiling)
        self.assertAlmostEqual(second["X_cho"], 1 - ceiling)
        self.assertAlmostEqual(second["X_desorption"], ceiling - 1)
        previous = 0
        for row in second["downstream_sweep"]:
            speed = row["downstream_over_loss"]
            current = row["acetate_per_feed"]
            self.assertTrue(previous < current < ceiling)
            self.assertAlmostEqual(current, ceiling * speed / (1 + speed))
            self.assertEqual(F(row["X_downstream"]), F(1, 1 + speed))
            previous = current


class OfflineTests(unittest.TestCase):
    def test_optimized_json_from_outside_repo(self):
        with TemporaryDirectory() as tmp:
            run = subprocess.run([*CLI, "--json"], cwd=tmp, capture_output=True, encoding="utf-8", check=True)
        report = json.loads(run.stdout)
        self.assertNotIn("raw_verification", report)
        self.assertEqual(report["registry"]["status"], "indirect")
        rows = report["equivalence"]["rows"]
        self.assertEqual(len(rows), 22)
        for row in rows:
            measured = set(cb.PLOTTED) if row["panel"] == "5b" else {ACETATE}
            self.assertEqual(set(row["observed_pct"]), measured)
            self.assertEqual(set(row["models"]), set(MODELS))
            for m in row["models"].values():
                total = F(m["j_total"])
                for k in cb.ELECTRONS:
                    self.assertEqual(F(m["j"][k]), cb.ELECTRONS[k] * F(m["r"][k]))
                    self.assertEqual(F(m["fe"][k]), F(m["j"][k]) / total)
                for k in measured:
                    self.assertEqual(F(m["fe"][k]) * 100, F(row["observed_pct"][k]))

    def test_cli_deterministic_with_and_without_optimization(self):
        for flags in ([], ["--json"]):
            runs = [subprocess.check_output([sys.executable, "-I", *opts, CLI[-1], *flags])
                    for opts in ([], ["-O"])]
            self.assertEqual(*runs)
        text = subprocess.check_output(CLI, encoding="utf-8")
        for expected in ("+2.01 pp", "6.04 -> 16.09", "1501/1603", "15/16", "10% less acetate",
                         "4503/15000 -> 4309/15000"):
            self.assertIn(expected, text)

    def test_cp1252_legacy_stdout_encoding(self):
        script = CLI[-1]
        env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
        for flags in ([], ["--json"]):
            normal = subprocess.check_output([sys.executable, "-I", script, *flags])
            legacy = subprocess.check_output([sys.executable, script, *flags], env=env)
            self.assertEqual(legacy, normal)
            self.assertTrue(legacy.decode("utf-8"))

    RGB = b"\x00\xff\x80\x40\x20\x10"

    @staticmethod
    def image_pdf(stream):
        """Tiny two-pixel XObject with the pinned edition's dictionary layout."""
        return (
            b"%%PDF-1.7\n80 0 obj\n<< /Type /XObject /Subtype /Image /Width 2 /Height 1 "
            b"/Interpolate true\n/ColorSpace 5 0 R /Intent /Perceptual /SMask 81 0 R "
            b"/BitsPerComponent 8 /Length\n%d /Filter /FlateDecode >>\nstream\n" % len(stream)
            + stream + b"\nendstream\nendobj\n%%EOF\n"
        )

    def test_pdf_aliases_and_tampering(self):
        self.assertEqual(cb.PDF_BYTES, 5_328_882)
        self.assertEqual(cb.PDF_SHA256, "425706856c25d573f7323a88f8296045e21cb3dd617435d8a964ed2813e5cb3a")
        self.assertEqual((cb.FIG5_WIDTH, cb.FIG5_HEIGHT, cb.FIG5_LENGTH), (1377, 1095, 278_343))
        self.assertEqual(cb.FIG5_SHA256, "7308bd34c9a9e6d734d15dc80c504e900e1505628acc907f1d14d73251af50da")
        stream = zlib.compress(self.RGB)
        content = self.image_pdf(stream)
        digest = hashlib.sha256(content).hexdigest()
        rgb_digest = hashlib.sha256(self.RGB).hexdigest()
        figure = {"object": "80 0", "width": 2, "height": 1, "compressed_bytes": len(stream),
                  "rgb_bytes": 6, "sha256": rgb_digest}
        with TemporaryDirectory() as tmp, patch.multiple(
            cb, PDF_BYTES=len(content), PDF_SHA256=digest, FIG5_WIDTH=2, FIG5_HEIGHT=1,
            FIG5_LENGTH=len(stream), FIG5_SHA256=rgb_digest,
        ):
            for name in ("2607.08003.pdf", "paper.pdf", "2607.08003v1.pdf"):
                path = Path(tmp) / name
                path.write_bytes(content)
                self.assertEqual(cb.verify_raw_dir(Path(tmp)), {
                    "file": name, "bytes": len(content), "sha256": digest, "figure5": figure,
                })
                path.write_bytes(content.replace(b"80 0 obj", b"81 0 obj"))
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    cb.verify_raw_dir(Path(tmp))
                path.write_bytes(content[:-1])
                with self.assertRaisesRegex(ValueError, "size mismatch"):
                    cb.verify_raw_dir(Path(tmp))
                path.unlink()

    def test_image_object_and_stream_boundaries(self):
        stream = zlib.compress(self.RGB)
        pdf = self.image_pdf(stream)
        with patch.multiple(cb, FIG5_WIDTH=2, FIG5_HEIGHT=1, FIG5_LENGTH=len(stream)):
            for before, after in [(b"80 0 obj", b"180 0 obj"), (b"/Width 2", b"/Width 3"),
                                  (b"/FlateDecode", b"/DCTDecode")]:
                with self.subTest(field=before), self.assertRaisesRegex(ValueError, "object 80 0"):
                    cb.verify_figure5(pdf.replace(before, after))
            with self.assertRaisesRegex(ValueError, "stream length"):
                cb.verify_figure5(pdf.replace(stream, stream[:-1]))
            with self.assertRaises(zlib.error):
                cb.verify_figure5(self.image_pdf(bytes(len(stream))))

    def test_rgb_checks_after_authenticating_outer_pdf(self):
        for pixels, error in [(self.RGB[:-1], "RGB size"), (self.RGB[::-1], "RGB SHA-256")]:
            stream = zlib.compress(pixels)
            pdf = self.image_pdf(stream)
            with self.subTest(error=error), TemporaryDirectory() as tmp, patch.multiple(
                cb, PDF_BYTES=len(pdf), PDF_SHA256=hashlib.sha256(pdf).hexdigest(),
                FIG5_WIDTH=2, FIG5_HEIGHT=1, FIG5_LENGTH=len(stream),
                FIG5_SHA256=hashlib.sha256(self.RGB).hexdigest(),
            ):
                (Path(tmp) / "paper.pdf").write_bytes(pdf)
                with self.assertRaisesRegex(ValueError, error):
                    cb.verify_raw_dir(Path(tmp))

    def test_missing_inputs_and_cli_failure(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(FileNotFoundError, "directory"):
                cb.verify_raw_dir(root / "missing")
            with self.assertRaisesRegex(FileNotFoundError, "Missing PDF"):
                cb.verify_raw_dir(root)
            (root / "paper.pdf").write_bytes(b"%PDF-1.7\ntruncated")
            run = subprocess.run([*CLI, "--raw-dir", tmp, "--json"], capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("PDF size mismatch", run.stderr)
            self.assertEqual(run.stdout, "")

    def test_nonregular_pdf_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "paper.pdf").mkdir()
            with self.assertRaisesRegex(ValueError, "regular PDF"):
                cb.verify_raw_dir(root)
            (root / "paper.pdf").rmdir()

    def test_symlinks_rejected(self):
        with TemporaryDirectory() as tmp, TemporaryDirectory() as outside_tmp:
            root = Path(tmp)
            outside = Path(outside_tmp)
            target_pdf = outside / "real.pdf"
            target_pdf.write_bytes(b"%PDF-1.7\nfixture")
            try:
                dir_link = outside / "raw_link"
                dir_link.symlink_to(root, target_is_directory=True)
            # defensive-ok: skip only when OS privilege or filesystem capability forbids symlink creation
            except OSError as exc:
                if _is_symlink_capability_error(exc):
                    self.skipTest(f"symlinks unavailable: {exc}")
                raise
            with self.assertRaisesRegex(ValueError, "Symlinked raw directory"):
                cb.verify_raw_dir(dir_link)

            (root / "2607.08003.pdf").symlink_to(outside / "dangling.pdf")
            (root / "paper.pdf").write_bytes(b"%PDF-1.7\nfixture")
            with self.assertRaisesRegex(ValueError, "Symlinked PDF"):
                cb.verify_raw_dir(root)
            (root / "2607.08003.pdf").unlink()
            (root / "paper.pdf").unlink()
            (root / "paper.pdf").symlink_to(target_pdf)
            with self.assertRaisesRegex(ValueError, "Symlinked PDF"):
                cb.verify_raw_dir(root)

    def test_symlink_unexpected_oserrors_propagate(self):
        for code, message in ((errno.EIO, "I/O error"), (errno.ENOSPC, "No space left on device")):
            with self.subTest(errno=code), patch.object(
                Path, "symlink_to", side_effect=OSError(code, message)
            ):
                with self.assertRaises(OSError) as ctx:
                    self.test_symlinks_rejected()
                self.assertEqual(ctx.exception.errno, code)


if __name__ == "__main__":
    unittest.main()
