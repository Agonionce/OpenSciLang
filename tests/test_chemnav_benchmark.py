"""Offline checks for the six ChemNavigator contrasts and their source audit."""
from __future__ import annotations

from fractions import Fraction as F
import errno
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import chemnav_benchmark as cb

SCRIPT = ROOT / "tools/chemnav_benchmark.py"
NOTE = ROOT / "contributions/chemnav-carbonyl/chemnav-6-rules-unified-benchmark.json"
KEYS = ["ether", "carbonyl", "halogen", "conjugation", "cyano", "amine"]
_POSIX_SYMLINK_SKIP_ERRNOS = frozenset({errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EPERM})
_WINDOWS_SYMLINK_SKIP_WINERRORS = frozenset({1, 1314})


def _is_symlink_capability_error(exc: OSError) -> bool:
    if os.name == "nt" and exc.winerror in _WINDOWS_SYMLINK_SKIP_WINERRORS:
        return True
    return exc.errno in _POSIX_SYMLINK_SKIP_ERRNOS


class ChemNavBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = cb.evaluate()
        cls.rows = cls.report["records"]

    def test_registry_order_status_counts_and_campaign(self):
        self.assertTrue(self.report["meta"]["registry_checked"])
        self.assertEqual([r["task_id"] for r in self.rows], ["chemnav-" + key for key in KEYS])
        self.assertEqual([r["status"] for r in self.rows], ["computed"] * 5 + ["preliminary"])
        self.assertEqual([r["table3_row"] for r in self.rows], [1, 2, 3, 5, 6, 4])
        self.assertEqual([r["table4_row"] for r in self.rows], list(range(1, 7)))
        self.assertEqual([(r["n_with"], r["n_without"]) for r in self.rows],
                         [(46, 102), (60, 88), (31, 117), (34, 114), (15, 133), (5, 143)])
        self.assertEqual([r["delta_exact"] for r in self.rows],
                         ["29/50", "-69/100", "-43/100", "-29/50", "-11/25", "9/20"])
        self.assertEqual({r["n"] for r in self.rows}, {148})
        a = self.report["campaign"]
        self.assertEqual((a["seeds"], a["additional_if_seeds_included"]), (50, 150))
        self.assertEqual((a["runs"], a["cycles_per_run"], a["cycles"], a["per_cycle"]), (4, 5, 20, 10))
        self.assertEqual((a["total"], a["successful"], a["success_pct"], a["unexplained_gap"]), (200, 200, 100, 52))
        self.assertEqual(a["hypothetical_only"], {"successful": 199, "success_pct": 99.5, "gap": 51})
        self.assertEqual((a["gbsa_n"], a["b3lyp_n"], a["champions_in_both"]), (50, 25, 5))

    def test_standalone_and_live_registry_drift(self):
        source = json.loads(cb.REGISTRY.read_text(encoding="utf-8"))
        collection = next(c for c in source["collections"] if c["id"] == "chemnav")
        with tempfile.TemporaryDirectory() as td, mock.patch.object(cb, "REGISTRY", Path(td) / "conjectures.json"):
            self.assertFalse(cb.evaluate()["meta"]["registry_checked"])
            entries = collection["entries"]
            for obj, key, bad in (
                (collection, "status", "preliminary"), (collection, "entries", entries[::-1]),
                (entries[-1], "status", "computed"), (entries[2], "locator", "Table 3"),
                (entries[0], "en", "Ether linkages and a higher LUMO"),
                (entries[0]["guide"], "en", "(46 vs 102 molecules) was +0.59 eV"),
            ):
                with self.subTest(key=key), mock.patch.dict(obj, {key: bad}):
                    cb.REGISTRY.write_text(json.dumps({"collections": [collection]}), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "registry"):
                        cb.evaluate()

    def test_exact_rounding_boxes_all_six(self):
        # Independently enumerate all 16 corners, varying both SDs separately.
        eps = F("0.005")
        for key, r in zip(KEYS, self.rows, strict=True):
            c = cb.TABLE3[key]
            boxes = cb.effect_boxes(c)
            self.assertEqual(c.df, 146)
            points = {name: [] for name in ("pooled_d", "population_d", "rms_d", "glass_with", "glass_without")}
            for a, b, u, v in itertools.product((-eps, eps), repeat=4):
                delta = (c.mean_with + a) - (c.mean_without + b)
                x, y = (c.sd_with + u)**2, (c.sd_without + v)**2
                numerator = abs(delta) * delta
                points["pooled_d"].append(146*numerator / ((c.n_with-1)*x + (c.n_without-1)*y))
                points["population_d"].append(148*numerator / (c.n_with*x + c.n_without*y))
                points["rms_d"].append(2*numerator / (x + y))
                points["glass_with"].append(numerator / x)
                points["glass_without"].append(numerator / y)
            for name, corners in points.items():
                box = boxes[name]
                self.assertEqual((box.low, box.high), (min(corners), max(corners)), (key, name))
                self.assertLess(box.low, box.nominal)
                self.assertLess(box.nominal, box.high)
                self.assertEqual(list(map(F, r["effects"][name]["signed_squares"])), list(box))
            # df=146. Compare the exact half-integer expression against Gamma directly.
            correction = math.gamma(73) / (math.sqrt(73) * math.gamma(72.5))
            for g, d in zip(boxes["hedges_g"], boxes["pooled_d"], strict=True):
                self.assertAlmostEqual(float(g) / math.pi, float(d) * correction**2, places=13)
            self.assertAlmostEqual(r["effects"]["glass_with"]["value"], float(c.delta / c.sd_with))
            self.assertAlmostEqual(r["effects"]["glass_without"]["value"], float(c.delta / c.sd_without))
        self.assertEqual(cb.effect_boxes(cb.TABLE3["ether"])["pooled_d"],
                         (F(948708, 669757), F(122786, 81981), F(1016452, 642085)))
        self.assertEqual(self.rows[0]["delta_interval_ev"], ["57/100", "59/100"])

    def test_printed_d_even_with_rounding(self):
        pair = ["chemnav-ether", "chemnav-carbonyl"]
        for name in ("pooled_d", "population_d", "hedges_g"):
            self.assertEqual(self.report[name + "_exclusions"], ["chemnav-" + key for key in KEYS[:-1]])
        self.assertEqual(self.report["rms_d_exclusions"], pair)
        self.assertEqual(self.report["all_four_exclusions"], pair)
        for key, row in zip(KEYS, self.rows, strict=True):
            lo, hi = map(F, row["printed_d_interval"])
            boxes = cb.effect_boxes(cb.TABLE3[key])
            for name in cb.STANDARDIZATIONS:
                box = boxes[name]
                # Confirm even the narrow amine overlap for both bounds on pi.
                for p in ((F(333, 106), F(355, 113)) if name == "hedges_g" else (F(1),)):
                    self.assertEqual(row[name + "_excluded"],
                                     hi*abs(hi)*p < box.low or lo*abs(lo)*p > box.high)
            if key in ("halogen", "conjugation", "cyano", "amine"):
                self.assertLessEqual(boxes["rms_d"].low, lo * abs(lo))
                self.assertGreaterEqual(boxes["rms_d"].high, hi * abs(hi))
        self.assertAlmostEqual(self.rows[-1]["effects"]["hedges_g"]["interval"][1], 0.96505483674)
        self.assertAlmostEqual(self.rows[0]["effects"]["pooled_d"]["interval"][1], 1.2581927409052953)
        self.assertAlmostEqual(self.rows[-1]["effects"]["pooled_d"]["interval"][1], 0.97004793642524)
        wrong = cb.TABLE4["amine"]._replace(printed_d=F("0.98"))
        with mock.patch.dict(cb.TABLE4, amine=wrong), self.assertRaisesRegex(ValueError, "Tables 3 and 4"):
            cb.evaluate()

    def test_partition_bounds_by_independent_second_moments(self):
        audit = self.report["variance_partition"]
        eps = F("0.005")
        for key, c in cb.TABLE3.items():
            row = audit["rows"][key]
            n, m = c.n_with, c.n_without
            self.assertEqual(F(row["weighted_mean_ev"]), (n*c.mean_with + m*c.mean_without)/148)
            for ddof in (0, 1):
                means, sums = [], []
                for a, b, u, v in itertools.product((-eps, eps), repeat=4):
                    x, y = c.mean_with + a, c.mean_without + b
                    mean = (n*x + m*y)/148
                    raw = n*x*x + m*y*y + (n-ddof)*(c.sd_with+u)**2 + (m-ddof)*(c.sd_without+v)**2
                    means.append(mean)
                    sums.append(raw - 148*mean**2)
                self.assertEqual(list(map(F, row["mean_bounds_ev"])), [min(means), max(means)])
                self.assertEqual(list(map(F, row["ss_tot_ev2"][f"ddof={ddof}"])), [min(sums), max(sums)])
        ss = {k: v["ss_tot_ev2"] for k, v in audit["rows"].items()}
        for d in ("ddof=1", "ddof=0"):
            self.assertGreater(F(ss["carbonyl"][d][0]), F(ss["conjugation"][d][1]))
            self.assertTrue(audit["carbonyl_above_conjugation"][d])
        for key in ("halogen", "amine"):
            self.assertGreater(F(ss["ether"]["ddof=1"][0]), F(ss[key]["ddof=0"][1]))
            self.assertTrue(audit["ether_ddof1_above_ddof0"][key])
        self.assertEqual(F(ss["carbonyl"]["ddof=1"][0]) - F(ss["conjugation"]["ddof=0"][1]),
                         F(31173, 740000))

    def test_linearity_contradiction_and_passing_controls(self):
        audit = self.report["variance_partition"]
        checks = audit["orbital_linearity"]
        self.assertEqual(F(checks["overview_residual_ev"]), F(1, 25))
        self.assertEqual(F(checks["rounding_limit_ev"]), F(3, 200))
        self.assertGreater(F(checks["overview_residual_ev"]), F(checks["rounding_limit_ev"]))
        self.assertFalse(checks["overview_consistent"])
        witness = {"HOMO": F("-5.55"), "LUMO": F("-2.60"), "gap": F("2.95")}
        self.assertEqual(witness["LUMO"] - witness["HOMO"], witness["gap"])
        for row in audit["rows"].values():
            lo, hi = map(F, row["mean_bounds_ev"])
            self.assertLessEqual(lo, witness[row["target"]])
            self.assertLessEqual(witness[row["target"]], hi)
        self.assertEqual(list(map(F, checks["table3_common_gap_ev"])), [F(4359, 1480), F(21843, 7400)])
        for name in ("table3_means_consistent", "table1_shift_identity", "table2_mae_l1_bound",
                     "table2_mae_upper_equality"):
            self.assertTrue(checks[name], name)
        with mock.patch.dict(cb.GBSA["gap"], shift_ev=0.03), mock.patch.dict(cb.B3LYP["gap"], mae_ev=1.45):
            changed = cb.variance_partition_audit()["orbital_linearity"]
            self.assertFalse(changed["table1_shift_identity"])
            self.assertFalse(changed["table2_mae_l1_bound"])
            self.assertFalse(changed["table2_mae_upper_equality"])

    def test_partition_invariance_on_exact_vector(self):
        self.assertEqual(F(self.report["variance_partition"]["synthetic_148_ss_ev2"]), F(10031859, 370000))
        values = [F(i*i - 17*i, 137) for i in range(148)]
        expected = sum(x*x for x in values) - sum(values)**2/148
        for c in cb.TABLE3.values():
            a, b = values[:c.n_with], values[c.n_with:]
            ma, mb = sum(a)/len(a), sum(b)/len(b)
            for d in (0, 1):
                va = sum((x-ma)**2 for x in a)/(len(a)-d)
                vb = sum((x-mb)**2 for x in b)/(len(b)-d)
                self.assertEqual(cb.total_ss(len(a), len(b), ma-mb, va, vb, d), expected)

    def test_two_sided_t_accuracy(self):
        for t in (0, 1e-9, 0.25, 1, 2.5, 10, 100):
            self.assertAlmostEqual(cb.t_two_sided(-t, 1), 1-2*math.atan(t)/math.pi, delta=1e-12)
            self.assertAlmostEqual(cb.t_two_sided(t, 2), 1-t/math.sqrt(2+t*t), delta=1e-12)
        # Reference values from independent high-precision beta integrals, in registry order.
        student = [1.543182355616762e-10, 3.210728478031264e-9, 6.450441226946695e-6,
                   2.221578189480677e-5, 0.03327818420327792, 0.04078543900658134]
        welch = [4.305413723236881e-10, 7.786685122289567e-10, 2.804742593763350e-6,
                 3.786154090750754e-6, 0.01070841300412584, 0.08829370803832788]
        dfs = [90.3396527609201, 142.839794629094, 55.4087593856308,
               68.9783304695040, 20.7659523296539, 4.32439730029098]
        for r, ps, pw, nu in zip(self.rows, student, welch, dfs, strict=True):
            self.assertEqual(r["student"]["df"], 146)
            self.assertAlmostEqual(r["welch"]["df"], nu, delta=1e-11)
            for method, p in (("student", ps), ("welch", pw)):
                self.assertAlmostEqual(r[method]["p"], p, delta=1e-10 * p)
                self.assertEqual(r[method]["t"] > 0, r["delta_ev"] > 0)
                low, high = r[method]["p_rounding_bounds"]
                self.assertLess(low, p)
                self.assertLess(p, high)

    def test_amine_and_cyano_p_sensitivity(self):
        cyano, amine = self.rows[-2:]
        self.assertAlmostEqual(amine["student"]["t"], 2.06402547400647)
        self.assertAlmostEqual(amine["welch"]["t"], 2.19287442672453)
        self.assertGreater(amine["welch"]["p_rounding_bounds"][0], 0.0808)
        self.assertLess(cyano["welch"]["p_rounding_bounds"][1], 0.014)
        for r in (cyano, amine):
            lo, hi = r["student"]["p_rounding_bounds"]
            self.assertLess(lo, float(r["printed_p"]))
            self.assertLess(float(r["printed_p"]), hi)

    def test_holm_bounds_allow_unknown_ranks(self):
        self.assertEqual(cb.holm_adjust([F(".042"), F(".035"), F(".00001")]),
                         [F(".070"), F(".070"), F(".00003")])
        holm = self.report["holm"]
        self.assertEqual(holm["adjusted_p_bounds"], {
            "6": {"cyano": [0.07, 0.07], "amine": [0.07, 0.07]},
            "24": {"cyano": [0.07, 0.7], "amine": [0.07, 0.798]},
            "390": {"cyano": [0.07, 1.0], "amine": [0.07, 1.0]},
        })
        self.assertEqual(holm["lower_allowing_print_rounding"], 0.069)
        self.assertIn("raw", holm["assumption"])

    def test_confounding_direction_and_limits(self):
        scale = F(69, 100)
        for key, thresholds in self.report["confounding"]["min_abs_delta_p"].items():
            delta = cb.TABLE3[key].delta
            for label, share in (("half", F(1, 2)), ("full", F(1))):
                dp = F(thresholds[label])
                self.assertEqual(scale * dp, share * abs(delta))
                self.assertEqual(cb.required_imbalance(-delta, scale, share), dp)
        self.assertGreater(cb.required_imbalance(F(".58"), F(".2"), F(1)), 1)
        audit = self.report["confounding"]
        self.assertEqual(audit["min_abs_delta_p"]["ether"], {"half": "29/69", "full": "58/69"})
        scenario = audit["if_13_both_in_same_148"]
        self.assertEqual(scenario["counts"], [55, 33, 47, 13])
        self.assertEqual(audit["figure_1b"], {"counts": [88, 32, 60, 13], "total": 193})
        self.assertEqual(F(scenario["delta_p"]), F(13, 46) - F(47, 102))
        self.assertEqual(F(scenario["max_abs_bias_ev"]), F(209, 1700))
        carbonyl = scenario["carbonyl_gap"]
        self.assertEqual(F(carbonyl["ether_delta_p"]), F(13, 60) - F(33, 88))
        self.assertEqual(F(carbonyl["max_abs_bias_ev"]), F(437, 4000))
        means = list(map(F, carbonyl["figure_1b_means_ev"]))
        self.assertEqual(means, [F("2.5425"), F("2.9825")])
        self.assertLess(abs(means[0] - F("2.54")), 2*cb.HALF_UNIT)
        self.assertGreater(abs(means[1] - F("3.23")), 2*cb.HALF_UNIT)
        self.assertTrue(carbonyl["without_carbonyl_disjoint"])
        amine = audit["if_5_amines_in_same_148"]
        possible = [F(k, 60) - F(5-k, 88) for k in range(6)]
        self.assertEqual(list(map(F, amine["amine_delta_p_bounds"])), [min(possible), max(possible)])
        self.assertEqual(F(amine["min_abs_gap_beta_ev"]["half"]), F("4.14"))
        self.assertEqual(F(amine["min_abs_gap_beta_ev"]["full"]), F("8.28"))
        p1, p0 = F(13, 46), F(47, 102)
        tau, beta, gamma = F("0.37"), F("-0.69"), F("0.25")
        with_x = (1-p1) * tau + p1 * (tau + beta + gamma)
        without_x = p0 * beta
        self.assertEqual(cb.marginal_contrast(tau, beta, gamma, p1, p0), with_x - without_x)
        self.assertEqual(audit["gap_interaction_ev"]["from_prose"], 0.73)
        self.assertEqual(audit["gap_interaction_ev"]["from_caption"], 0.69)

    def test_transfer_and_visible_cooccurrence(self):
        ether, carbonyl, halogen, conjugation, cyano, amine = [r["transfer"] for r in self.rows]
        self.assertEqual([r["transfer"]["solvated_d"] for r in self.rows],
                         ["+1.94", "-1.04", "-1.03", "---", "---", "---"])
        self.assertAlmostEqual(ether["b3lyp_over_dftb"], 141/58)
        self.assertEqual(carbonyl["dftb_over_b3lyp"], 4.3125)
        self.assertEqual(carbonyl["gap_rmse_over_b3lyp_shift"], 9.1875)
        self.assertNotIn("gap_rmse_over_b3lyp_shift", conjugation)
        self.assertGreater(carbonyl["b3lyp_magnitude_over_gbsa_sd"], 1)
        self.assertEqual(halogen["b3lyp_ev"], -0.58)
        self.assertLess(carbonyl["gap_mae_over_shift"], 2.1)
        for r in (carbonyl, conjugation):
            self.assertGreater(r["gap_rmse_over_shift"], 2.1)
        for r in (conjugation, cyano):
            self.assertEqual(r["b3lyp_column"], "✓")
            self.assertNotIn("b3lyp_ev", r)
        self.assertEqual(amine, {"solvated_d": "---", "b3lyp_column": "---"})
        champions = self.report["champions"]
        self.assertEqual([r["abbreviated"] for r in champions], [False, True, False, False, False])
        motifs = [r["visible_motifs"] for r in champions]
        self.assertEqual([m["ether"] for m in motifs], [2, 0, 0, 4, 4])
        self.assertEqual([m["thiophene"] for m in motifs], [1, 0, 0, 0, 2])
        self.assertEqual([m["carbonyl"] for m in motifs], [0, 2, 1, 0, 0])
        self.assertEqual((motifs[2]["cyano"], motifs[4]["bromine"]), (2, 2))
        for key in ("tertiary_amine", "phenothiazine", "benzothiadiazole"):
            self.assertEqual(motifs[0][key], 1)
        self.assertEqual(cb.visible_motifs("CCO")["ether"], 0)
        self.assertEqual(motifs[1]["secondary_amine"], 1)
        seed = cb.visible_motifs(cb.SEED_EXAMPLES[562])
        self.assertEqual((seed["secondary_amine"], seed["carbonyl"]), (2, 2))
        self.assertEqual(cb.visible_motifs(cb.SEED_EXAMPLES[533])["ether"], 2)

    def test_cli_json_and_text_in_isolated_optimized_python(self):
        command = [sys.executable, "-I", "-O", str(SCRIPT)]
        output = subprocess.check_output([*command, "--json"], encoding="utf-8")
        self.assertEqual(json.loads(output), self.report)
        self.assertEqual(subprocess.check_output(command, encoding="utf-8"), cb.format_text(self.report) + "\n")
        with tempfile.TemporaryDirectory() as td:
            p = subprocess.run([*command, "--raw-dir", td], capture_output=True, encoding="utf-8")
            self.assertNotEqual(p.returncode, 0)
            self.assertIn("seed_molecules.csv", p.stderr)

    def test_cli_cp1252_legacy_stdout_encoding(self):
        env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
        for flags in ([], ["--json"]):
            normal = subprocess.check_output([sys.executable, "-I", str(SCRIPT), *flags])
            legacy = subprocess.check_output([sys.executable, str(SCRIPT), *flags], env=env)
            self.assertEqual(legacy, normal)
            self.assertTrue(legacy.decode("utf-8"))

    def test_contribution_schema_sources_and_results(self):
        self.assertLessEqual(NOTE.stat().st_size, 128 * 1024)
        note = json.loads(NOTE.read_text(encoding="utf-8"))
        self.assertEqual(set(note), {"task", "source", "kind", "draft"})
        self.assertEqual([note[k] for k in ("task", "source", "kind")],
                         ["chemnav-carbonyl", "src-chemnav-carbonyl", "replication"])
        draft = note["draft"]
        self.assertEqual(set(draft), {"summary", "artifact", "evidence", "limitations"})
        self.assertIn("AI assistance", " ".join(draft["limitations"]))
        self.assertTrue(draft["summary"].startswith("chemnav-carbonyl"))
        self.assertIn("contributions/chemnav-ether/table3-variance-and-interaction-audit.json", draft["artifact"])
        self.assertIn(cb.CHAMPIONS["carbonyl"][2], draft["artifact"])
        evidence = " ".join(draft["evidence"])
        for reference in [cb.CHEMNAV_COMMIT, *cb.RAW_SHA256.values()]:
            self.assertIn(reference, evidence)
        for r in self.rows:
            d = r["effects"]["pooled_d"]
            lo, hi = d["interval"]
            rlo, rhi = r["effects"]["rms_d"]["interval"]
            self.assertIn(f"| {r['task_id']} | {r['table3_row']}/{r['table4_row']} | "
                          f"{r['n_with']}/{r['n_without']} | {r['delta_ev']:+.2f} | {r['printed_d']:+.2f} | "
                          f"{d['value']:+.4f} | [{lo:+.4f}, {hi:+.4f}] | [{rlo:+.4f}, {rhi:+.4f}] |",
                          draft["artifact"])
            row = self.report["variance_partition"]["rows"][r["task_id"].removeprefix("chemnav-")]
            bounds = [f"[{float(F(a)):.4f}, {float(F(b)):.4f}]" for a, b in row["ss_tot_ev2"].values()]
            self.assertIn(f"| {r['task_id']} | {row['target']} | {float(F(row['weighted_mean_ev'])):+.4f} | "
                          f"{bounds[0]} | {bounds[1]} |", draft["artifact"])
            for test in ("student", "welch"):
                self.assertIn(f"{r[test]['p']:.7g}", draft["artifact"])


# Small static source fixtures. These are parsed as text, never imported.
def synthetic_files() -> dict[str, bytes]:
    csv_lines = [",".join(cb.SEED_HEADER)]
    # Reduced text witnesses per seed ID, preserving the literal screens and
    # element flags. The fragments are not intended as complete SMILES.
    fragments = {
        **cb.SEED_EXAMPLES,
        153: "O=C1OC2c1Oc1I", 464: "O=C1OC2c3Oc3Cl", 487: "O=C1NC(=O)c2", 146: "O=C1OC2c1Oc1Br",
        566: "N#Cc1c(-n2", 2: "O=C1OC2c3Oc3", 338: "O=c1c2sc2", 237: "O=C(c1)C(=O)c2",
        564: "n1c(=O)c2sc4c1=O", 486: "O=Cc1cc(C=O)c(O)c(C=O)", 176: "O=Cc1cc(Br)", 255: "O=Cc1ccc2",
        135: "CC(=O)c1ccc(C#N)", 48: "O=Cc1ccc(-n2", 90: "O=Cc1ccc(-c2cccnc2", 552: "O=Cc1ccc(-c2ccncc2",
        71: "O=Cc1cccc(-c2", 333: "O=C1c2", 505: "O=Cc1ccc2n2", 206: "Cn1c2cc(C=O)",
        406: "O=Cc1ccc(C(=O)O)", 482: "N#Cc1cc(O)cc(C#N)", 3: "COc1ccc2C(=O)N(C)C2=O",
        109: "Fc1cc(Br)c2nsnc2", 234: "O=Cc1sc(C=O)c(Br)", 476: "CC1(C)OB(c2ccc(-n3", 339: "c1ccc(-c2nc",
        84: "Oc1ccc(O)", 65: "N#Cc1ccc(F)", 45: "c1csc", 79: "c1ccc(Nc2", 1: "O=Cc1ccc(O)",
        161: "Brc1cc(Br)", 131: "c1csc(-c2ccc(N(c3", 118: "Brc1ccc2[nH]", 399: "Cc1ccc",
        220: "OB(O)c1ccc(Br)nc1", 180: "CCc1c(CBr)", 331: "O=C1c2C(=O)C1", 451: "O=Cc1ccc2nsnc2",
        494: "N#Cc1csc(Br)n1", 470: "Oc1c(F)", 465: "c3cc(Br)OS(=O)(=O)c3", 497: "Cc1[nH]c(C=O)cc1C#N",
        521: "Brc1cc2cc3sc", 546: "S=C=Nc1cc(Br)",
    }
    large = {566, 237, 564, 255, 48, 505, 476, 339, 131, 562}
    for i, s in fragments.items():
        halogen = any(x in s for x in ("F", "Cl", "Br", "I"))
        csv_lines.append(f"{i},{s},0,200,{4 if i in large else 1},{'S' in s.upper()},{'N' in s.upper()},{halogen}")
    return {
        "seed_molecules.csv": ("\n".join(csv_lines) + "\n").encode(),
        "statistical_analyzer.py": f"""
class StatisticalAnalyzer:
    BINARY_FEATURES = {cb.BINARY_FEATURES!r}
    NUMERICAL_FEATURES = {cb.NUMERICAL_FEATURES!r}
    TARGET_PROPERTIES = ['her_experimental', 'band_gap', 'homo', 'lumo']
    def _find_group_differences(self):
        for feature in self.BINARY_FEATURES:
            self._compare_groups()
    def _compare_groups(self):
        statistic, p = mannwhitneyu(group1, group0, alternative='two-sided')
        effect = 1 - (2 * statistic)/(n1 * n0)
        return Correlation(coefficient=float(effect))
""".encode(),
        "feature_extractor.py": b"""
class FeatureExtractor:
    FUNCTIONAL_GROUPS = {'carbonyl':'[CX3]=[OX1]', 'ether':'[OD2]([#6])[#6]', 'amine_tertiary':'[NX3]([#6])([#6])[#6]'}
def extract_features_from_memory(memory):
    data = extract_features_from_memory_v2(memory)
    return MolecularFeatures(has_amine=bool(data['fr_NH2'] or data['fr_NH1']),
        has_carbonyl=bool(data['fr_C_O'] or data['fr_C_O_noCOO']),
        has_ether=bool(data['fr_ether'] or data['custom_oxadiazole']),
        num_conjugated_double_bonds=0, longest_conjugation_length=0)
""",
        "feature_extractor_v2.py": b"""
class ExpandedFeatureExtractor:
    patterns = {'oxadiazole':'c1nnoc1', 'benzothiadiazole':'c1ccc2nsnc2c1'}
    def extract(self):
        return dir(Fragments), features['num_aromatic_rings'], features['num_halogens']
""",
        "champion_analysis.py": b"""
raise RuntimeError("upstream code must never run")
def main():
    molecules_data = memory.get_successful_calculations()
    champions = molecules_data[:args.top_n]
    baseline = molecules_data[args.top_n:]
    return analyze_champion_molecules(champions, baseline)
""",
    }


class RawDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.files = synthetic_files()
        for name, data in self.files.items():
            (self.directory / name).write_bytes(data)
        # Only synthetic digests are substituted. All verification paths still run.
        hashes = {name: hashlib.sha256(data).hexdigest() for name, data in self.files.items()}
        self.enterContext(mock.patch.dict(cb.RAW_SHA256, hashes))

    def test_seed_carbonyl_screens_and_cooccurrences(self):
        seeds = cb.verify_raw_dir(self.directory)["seeds"]
        screens = seeds["carbonyl_screens"]
        artifact = json.loads(NOTE.read_text(encoding="utf-8"))["draft"]["artifact"]
        forward = {3, 135, 206, 234, 237, 331, 406, 456, 486, 487, 497, 533, 562}
        uppercase = forward | {1, 2, 48, 71, 90, 146, 153, 176, 255, 333, 451, 464, 505, 552}
        fields = ["ether", "nitrogen", "primary_or_secondary_arylamine", "sulfur", "halogen",
                  "over_three_aromatic_rings", "cyano"]
        self.assertEqual(seeds["counts"], dict(zip(fields, [7, 25, 3, 11, 16, 10, 7], strict=True)))
        for label, ids, counts in (
            ("literal_forward", forward, [3, 6, 1, 1, 1, 2, 2]),
            ("uppercase_either_direction", uppercase, [7, 11, 1, 2, 5, 5, 2]),
            ("inclusive", uppercase | {338, 564}, [7, 12, 1, 4, 5, 6, 2]),
        ):
            self.assertEqual(screens[label]["seed_ids"], sorted(ids))
            self.assertEqual(screens[label]["count"], len(ids))
            self.assertEqual(screens[label]["cooccurrence"], dict(zip(fields, counts, strict=True)))
            self.assertIn(f"| {len(ids)} | " + " | ".join(map(str, counts)) + " |", artifact)
        self.assertIn("| All seeds | 50 | " + " | ".join(str(seeds["counts"][k]) for k in fields) + " |", artifact)
        self.assertEqual(cb.visible_motifs("O=C1OC2c3Oc3")["ether"], 1)
        self.assertEqual(cb.visible_motifs("OS(=O)(=O)c3")["carbonyl"], 0)
        self.assertEqual(cb.visible_motifs("O=C1NC(=O)c2")["secondary_amine"], 0)

    def test_flat_and_repository_layouts_and_both_pdf_names(self):
        report = cb.verify_raw_dir(self.directory)
        self.assertEqual(len(report["sha256"]), 5)
        self.assertEqual(report["static_source_checks"], 4)
        self.assertEqual(report["seeds"]["rows"], 50)
        self.assertEqual(report["seeds"]["literal_champion_matches"], [])
        self.assertEqual(report["seeds"]["carbonyl_prefix_suffix_only"], [562])
        for name, upstream in cb.RAW_PATHS.items():
            target = self.directory / upstream
            target.parent.mkdir(parents=True, exist_ok=True)
            (self.directory / name).rename(target)
        for name in ("paper.pdf", "2601.17084v1.pdf"):
            pdf = self.directory / name
            pdf.write_bytes(b"%PDF-test")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                cb.verify_raw_dir(self.directory)
            cb.RAW_SHA256[name] = hashlib.sha256(pdf.read_bytes()).hexdigest()
        result = cb.verify_raw_dir(self.directory)
        self.assertEqual(len(result["sha256"]), 7)
        self.assertEqual(result["seeds"], report["seeds"])
        # A valid nested copy cannot hide a corrupt duplicate.
        (self.directory / "champion_analysis.py").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            cb.verify_raw_dir(self.directory)

    def test_missing_files_and_crlf_rewrite(self):
        with self.assertRaises(FileNotFoundError):
            cb.verify_raw_dir(self.directory / "missing")
        for name, data in self.files.items():
            with self.subTest(name=name):
                path = self.directory / name
                path.unlink()
                with self.assertRaisesRegex(FileNotFoundError, name):
                    cb.verify_raw_dir(self.directory)
                path.write_bytes(data.replace(b"\n", b"\r\n"))
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    cb.verify_raw_dir(self.directory)
                path.write_bytes(data)

    def test_nonregular_files_and_extreme_t_bounds(self):
        self.assertEqual(cb.t_two_sided(1e-200, 146.0), 1.0)
        self.assertEqual(cb.t_two_sided(1e200, 146.0), 0.0)
        pdf_dir = self.directory / "paper.pdf"
        pdf_dir.mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            cb.verify_raw_dir(self.directory)
        pdf_dir.rmdir()

    def test_symlinks_rejected(self):
        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        outside_file = outside / "outside.csv"
        outside_file.write_bytes(self.files["seed_molecules.csv"])
        try:
            root_link = outside / "raw_link"
            root_link.symlink_to(self.directory, target_is_directory=True)
        # defensive-ok: skip only when OS privilege or filesystem capability forbids symlink creation
        except OSError as exc:
            if _is_symlink_capability_error(exc):
                self.skipTest(f"symlinks unavailable: {exc}")
            raise
        with self.assertRaisesRegex(ValueError, "Symlinked raw directory"):
            cb.verify_raw_dir(root_link)

        dangling_pdf = self.directory / "paper.pdf"
        dangling_pdf.symlink_to(outside / "nonexistent.pdf")
        with self.assertRaisesRegex(ValueError, "Symlink rejected"):
            cb.verify_raw_dir(self.directory)
        dangling_pdf.unlink()

        data_link = self.directory / "data"
        data_link.symlink_to(outside, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlink rejected"):
            cb.verify_raw_dir(self.directory)
        data_link.unlink()

        seed_path = self.directory / "seed_molecules.csv"
        seed_path.unlink()
        seed_path.symlink_to(outside_file)
        with self.assertRaisesRegex(ValueError, "Symlink rejected"):
            cb.verify_raw_dir(self.directory)
        seed_path.unlink()
        seed_path.write_bytes(self.files["seed_molecules.csv"])

    def test_symlink_unexpected_oserrors_propagate(self):
        for code, message in ((errno.EIO, "I/O error"), (errno.ENOSPC, "No space left on device")):
            with self.subTest(errno=code), mock.patch.object(
                Path, "symlink_to", side_effect=OSError(code, message)
            ):
                with self.assertRaises(OSError) as ctx:
                    self.test_symlinks_rejected()
                self.assertEqual(ctx.exception.errno, code)

    def test_malformed_and_nonfinite_seed_rows_even_with_matching_digest(self):
        name = "seed_molecules.csv"
        data = self.files[name]
        for corrupt, reason in (
            (data.replace(b"ID,", b"other,"), "header"),
            (data.replace(b",200,", b",", 1), "malformed"),
            (data.replace(b",200,", b",200,extra,", 1), "malformed"),
            (data.replace(b",200,", b",NaN,", 1), "non-finite"),
            (data.replace(b",0,200,", b",Inf,200,", 1), "non-finite"),
            (data.replace(b",200,", b",-1e999,", 1), "non-finite"),
            (data.replace(b"533,", b"456,"), "ID"),
            (data.replace(b"False", b"false", 1), "flags"),
            (data.replace(b"COc1", b"CCc1", 1), "example SMILES"),
            (data[:data.rindex(b"\n", 0, -1)], "50 unique"),
        ):
            with self.subTest(reason=reason):
                (self.directory / name).write_bytes(corrupt)
                cb.RAW_SHA256[name] = hashlib.sha256(corrupt).hexdigest()
                with self.assertRaisesRegex(ValueError, reason):
                    cb.verify_raw_dir(self.directory)

    def test_source_drift_even_with_matching_digest(self):
        for name, before, after in (
            ("statistical_analyzer.py", b"has_cyano", b"has_halogen"),
            ("statistical_analyzer.py", b"mannwhitneyu", b"ttest_ind"),
            ("statistical_analyzer.py", b"1 - (2", b"1 + (2"),
            ("feature_extractor.py", b"custom_oxadiazole", b"other"),
            ("feature_extractor.py", b"fr_C_O_noCOO", b"other"),
            ("feature_extractor.py", b"[CX3]=[OX1]", b"other"),
            ("feature_extractor_v2.py", b"num_halogens", b"has_halogen"),
            ("champion_analysis.py", b"args.top_n", b"5"),
        ):
            corrupt = self.files[name].replace(before, after)
            with self.subTest(before=before), tempfile.TemporaryDirectory() as td:
                for file, content in self.files.items():
                    (Path(td) / file).write_bytes(corrupt if name == file else content)
                with mock.patch.dict(cb.RAW_SHA256, {name: hashlib.sha256(corrupt).hexdigest()}):
                    with self.assertRaisesRegex(ValueError, "structure mismatch"):
                        cb.verify_raw_dir(Path(td))


if __name__ == "__main__":
    unittest.main()
