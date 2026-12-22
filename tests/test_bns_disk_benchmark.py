import json, math, re, subprocess, sys, unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools import bns_disk_benchmark as bm


class BnsSixEquationsBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = bm.benchmark()
        cls.by_id = {m["eq_id"]: m for m in cls.report["models"]}

    def test_dataset_dimensions_and_table1_anchors(self):
        self.assertEqual((self.report["n_total"], self.report["n_q_eq_1"], self.report["n_q_lt_1"], self.report["n_in56_proxy"], self.report["n_out63_proxy"], self.report["n_in48_proxy"], self.report["n_out71_proxy"]), (119, 53, 66, 56, 63, 48, 71))
        self.assertNotIn("k_param", self.by_id["eq-11"])
        self.assertNotIn("bic_param", self.by_id["eq-11"]["modes"]["raw"])
        fmt = lambda d, keys=("mse", "mae", "r2"): tuple(f"{d[k]:.6f}" for k in keys)
        # Literature baselines match Table 1 (Lund25 all 4; Kruger20 & Radice18 MSE/MAE/R2).
        self.assertEqual(fmt(self.by_id["lund25"]["modes"]["raw"], ("mse", "mae", "r2", "bic_tree")), ("0.002910", "0.036369", "0.581383", "-637.580875"))
        k20 = self.by_id["kruger20"]
        self.assertEqual(fmt(k20["modes"]["raw"]), ("0.003665", "0.039238", "0.472704"))
        k20_bic_r2 = 119 * math.log(self.report["var_y"] * (1.0 - k20["table1"][2])) + 15 * math.log(119)
        self.assertAlmostEqual(k20["table1"][3] - k20["modes"]["raw"]["bic_tree"], 0.00054, places=5)
        self.assertAlmostEqual(k20["table1"][3] - k20_bic_r2, 0.00044, places=5)
        self.assertEqual(fmt(self.by_id["radice18"]["modes"]["raw"]), ("0.006179", "0.057595", "0.111014"))
        # All six SR equations evaluated; eq-3 abs matches Table 1, eq-15 printed sign gives ~222 MSE vs eq-15+ match.
        self.assertEqual(fmt(self.by_id["eq-3"]["modes"]["abs"], ("mse", "mae", "r2", "bic_tree")), ("0.002697", "0.035435", "0.611964", "-660.945373"))
        for eq_id, exp_mse in (("eq-11", "0.003340"), ("eq-12", "0.002752"), ("eq-13", "0.003028"), ("eq-14", "0.002791")):
            self.assertEqual(f"{self.by_id[eq_id]['modes']['raw']['mse']:.6f}", exp_mse, eq_id)
        self.assertGreater(self.by_id["eq-15"]["modes"]["raw"]["mse"], 220.0)
        self.assertEqual(fmt(self.by_id["eq-15+"]["modes"]["raw"]), ("0.003156", "0.037854", "0.545986"))
        self.assertEqual(f"{self.by_id['eq-15+']['modes']['abs']['bic_tree']:.6f}", "-589.732988")

    def test_eq11_eq14_interval_contradictions_and_witnesses(self):
        aud11, aud14 = self.by_id["eq-11"]["table1_audit"], self.by_id["eq-14"]["table1_audit"]
        self.assertFalse(aud11["overlap_mse_r2"] or aud11["overlap_mse_bic"])
        self.assertTrue(aud11["overlap_r2_bic"])
        self.assertGreater(aud11["gap_mse_r2"], 9.084e-6)
        self.assertEqual(tuple(f"{x:.9f}" for x in aud11["mse_iv"]) + tuple(f"{x:.9f}" for x in aud11["r2_mse_iv"]),
                         ("0.003339500", "0.003340500", "0.003330409", "0.003330416"))
        self.assertEqual(tuple(f"{x:.12f}" for x in aud11["bic_mse_iv"]), ("0.003330413046", "0.003330413074"))
        self.assertFalse(aud14["overlap_mse_r2"] or aud14["overlap_mse_bic"])
        self.assertTrue(aud14["overlap_r2_bic"])
        self.assertGreater(aud14["gap_mse_r2"], 1.0268e-6)
        self.assertLess(aud14["gap_mse_r2"], 1.027e-6)
        # Verify JSON evidence gap lower bounds do not overstate computed gaps.
        contrib = json.loads((ROOT / "contributions" / "bns-disk-eq-11" / "bns-six-equation-benchmark.json").read_text(encoding="utf-8"))
        ev_text = "\n".join(contrib["draft"]["evidence"])
        for label, actual in (("Eq. (11)", aud11["gap_mse_r2"]), ("Eq. (14)", aud14["gap_mse_r2"])):
            m = re.search(rf"{re.escape(label)} gap (>=|>)([0-9.]+e-[0-9]+)", ev_text)
            self.assertIsNotNone(m, label)
            op, bound = m.group(1), float(m.group(2))
            self.assertTrue(actual >= bound if op == ">=" else actual > bound, f"{label}: {actual} not {op} {bound}")
        self.assertEqual(tuple(f"{x:.9f}" for x in aud14["mse_iv"]) + tuple(f"{x:.9f}" for x in aud14["r2_mse_iv"]),
                         ("0.002788500", "0.002789500", "0.002790527", "0.002790534"))
        self.assertEqual(tuple(f"{x:.12f}" for x in aud14["bic_mse_iv"]), ("0.002790528659", "0.002790528682"))
        self.assertFalse(self.by_id["eq-15"]["table1_audit"]["overlap_mse_bic"])
        for ok_id in ("eq-3", "eq-12", "eq-13", "lund25"):
            aud = self.by_id[ok_id]["table1_audit"]
            self.assertTrue(aud["overlap_mse_r2"] and aud["overlap_mse_bic"] and aud["overlap_r2_bic"], ok_id)
        # 6-decimal mixed-postprocessing witness inside Eq. 11's 4-decimal rounding box.
        w = self.report["eq11_mixed_witness"]
        self.assertEqual((w["params"], w["rounded_4dp"]), ((0.112585, 0.602565, 0.017719873), (0.1126, 0.6026, 0.0177)))
        self.assertEqual((f"{w['raw']['mse']:.6f}", f"{w['raw']['mae']:.6f}"), ("0.003340", "0.038944"))
        self.assertEqual((f"{w['abs']['r2']:.6f}", f"{w['abs']['bic_tree']:.6f}"), ("0.520834", "-640.621426"))
        # Executable rounding-box witnesses for Eq. 12 and Eq. 13 (4/5/4 dp -> half-widths 5e-5, 5e-6, 5e-5).
        for eq_id, printed, expected in (
            ("eq-12", (0.1750, 0.00136, 0.2308), ("0.002751", "0.035714", "0.604268", "-658.608259")),
            ("eq-13", (0.1763, 0.00622, 0.1920), ("0.003029", "0.036696", "0.564164", "-651.900268")),
        ):
            wk = self.report["eq12_eq13_witnesses"][eq_id]
            self.assertEqual(wk["printed"], printed, eq_id)
            self.assertLess(abs(wk["params"][1] - printed[1]), 5e-6, eq_id)
            mk = wk["metrics"]
            self.assertEqual((f"{mk['mse']:.6f}", f"{mk['mae']:.6f}", f"{mk['r2']:.6f}", f"{mk['bic_tree']:.6f}"), expected, eq_id)

    def test_negative_mass_roots_counts_and_physical_boundaries(self):
        fn11 = next(s.fn for s in bm.MODELS if s.eq_id == "eq-11")
        r_lo, r_hi = 1126.0 / 6203.0, 1126.0 / 5849.0
        for c_val, exp in ((r_lo, 0.0), (r_hi, 0.0), (1126.0 / 6026.0, -0.0177)):
            self.assertAlmostEqual(fn11(c_val, 1.4, 1.4, 0.0), exp, places=15)
        self.assertTrue(fn11(r_lo - 1e-6, 1.4, 1.4, 0.0) > 0 > fn11(r_lo + 1e-6, 1.4, 1.4, 0.0))
        self.assertTrue(fn11(r_hi - 1e-6, 1.4, 1.4, 0.0) < 0 < fn11(r_hi + 1e-6, 1.4, 1.4, 0.0))
        expected_neg = {
            "eq-3": (7, 7, 0), "eq-11": (8, 8, 0), "eq-12": (0, 0, 0), "eq-13": (0, 0, 0), "eq-14": (6, 6, 0),
            "eq-15": (119, 53, 66), "eq-15+": (7, 7, 0), "lund25": (0, 0, 0), "kruger20": (0, 0, 0), "radice18": (0, 0, 0),
        }
        for eq_id, (tot, q1, qlt) in expected_neg.items():
            raw = self.by_id[eq_id]["modes"]["raw"]
            self.assertEqual((raw["neg_count"], raw["neg_q_eq_1"], raw["neg_q_lt_1"]), (tot, q1, qlt), eq_id)
        for mode in ("abs", "clamp0"):
            self.assertEqual(self.by_id["eq-15"]["modes"][mode]["neg_count"], 0, mode)
            self.assertGreaterEqual(self.by_id["eq-15"]["modes"][mode]["min_pred"], 0.0, mode)
        b11, b15, b15p = self.by_id["eq-11"]["boundaries"], self.by_id["eq-15"]["boundaries"], self.by_id["eq-15+"]["boundaries"]
        for key, exp in (("low_c_0p05", 1.6317), ("low_c_0p01", 10.6397), ("buchdahl_4_9", 0.33155), ("schwarzschild_1_2", 0.3597)):
            self.assertAlmostEqual(b11[key], exp, places=12, msg=key)
        self.assertLess(self.by_id["eq-14"]["boundaries"]["schwarzschild_1_2"], -0.05)
        self.assertTrue(b15["buchdahl_4_9"] > 49.0 and b15["schwarzschild_1_2"] > 130.0)
        self.assertEqual((f"{b15p['buchdahl_4_9']:.4f}", f"{b15p['schwarzschild_1_2']:.4f}"), ("64.5764", "148.1085"))
        for key in ("low_c_0p05", "low_c_0p01", "buchdahl_4_9", "schwarzschild_1_2"):
            self.assertAlmostEqual(b15p[key] - b15[key], 14.8982240144, places=10, msg=key)
        for eq_id in ("eq-12", "eq-13"):
            b = self.by_id[eq_id]["boundaries"]
            self.assertAlmostEqual(b["buchdahl_4_9"], b["schwarzschild_1_2"], places=12)
            self.assertGreater(b["schwarzschild_1_2"], 0.0)

    def test_exact_56_63_and_48_71_proxy_splits(self):
        for m in self.report["models"]:
            for key, n_in, n_out, k_in, k_out in (("proxy_split", 56, 63, "in56", "out63"), ("proxy_split_48_71", 48, 71, "in48", "out71")):
                sp = m[key]
                weighted = (n_in / 119.0) * sp[k_in]["mse"] + (n_out / 119.0) * sp[k_out]["mse"]
                self.assertTrue(math.isclose(m["modes"]["raw"]["mse"], weighted, rel_tol=1e-14, abs_tol=1e-15), f"{m['eq_id']}:{key}")
            if m["eq_id"] != "eq-15":
                self.assertGreater(m["proxy_split"]["degradation_ratio"], 5.0, m["eq_id"])
            if m["group"] in ("sr", "diagnostic") and m["eq_id"] != "eq-15":
                self.assertGreater(m["proxy_split_48_71"]["degradation_ratio"], 5.0, m["eq_id"])
        # On 56/63, eq-11 and eq-15+ have negative remaining-set R2; excluding 8 Radice M0 rows (48/71) flips both positive.
        self.assertEqual(
            (f"{self.by_id['eq-11']['proxy_split']['out63']['r2']:+.4f}", f"{self.by_id['eq-11']['proxy_split_48_71']['out71']['r2']:+.4f}",
             f"{self.by_id['eq-15+']['proxy_split']['out63']['r2']:+.4f}", f"{self.by_id['eq-15+']['proxy_split_48_71']['out71']['r2']:+.4f}"),
            ("-0.0819", "+0.0162", "-0.0224", "+0.0708"),
        )
        # Predictor-tuple overlap: 56/63 has 0/0, while 48/71 has 6 distinct tuples covering all 8 reassigned Radice:2018pdn(M0) rows.
        self.assertEqual(self.report["proxy_split_overlap"], {
            "56_63": {"shared_predictor_tuples": 0, "complementary_rows_matching_retained_inputs": 0},
            "48_71": {"shared_predictor_tuples": 6, "complementary_rows_matching_retained_inputs": 8},
        })
        eq11 = self.by_id["eq-11"]
        self.assertEqual((eq11["proxy_split"]["shared_predictor_tuples"], eq11["proxy_split"]["complementary_rows_matching_retained_inputs"]), (0, 0))
        self.assertEqual((eq11["proxy_split_48_71"]["shared_predictor_tuples"], eq11["proxy_split_48_71"]["complementary_rows_matching_retained_inputs"]), (6, 8))
        m0_rows = tuple(r for r in bm.NEDORA_119 if r[5] == 1)
        fn11 = next(s.fn for s in bm.MODELS if s.eq_id == "eq-11")
        self.assertEqual((len(m0_rows), f"{bm.evaluate_subset(m0_rows, fn11)['mse']:.6f}", f"{eq11['proxy_split']['out63']['mse']:.6f}"), (8, "0.000695", "0.005621"))

    def test_csv_loader_and_cli_under_isolated_optimized_python(self):
        script = ROOT / "tools" / "bns_disk_benchmark.py"
        with TemporaryDirectory() as tmp:
            csv_path, nan_csv = Path(tmp) / "mini.csv", Path(tmp) / "nan.csv"
            csv_path.write_text(
                "model,bibkey,M1,M2,C1,C2,Lambda,Mdisk\n"
                "r1,Radice:2018pdn(LK),1.5,1.2,0.18,0.14,500,0.12\n"
                "r2,Vsevolod:2020pak,1.3,1.4,0.15,0.16,600,0.15\n"
                "r3,Vsevolod:2020pak,1.3,1.4,0.15,0.16,600,\n", encoding="utf-8",
            )
            nan_csv.write_text("model,bibkey,M1,M2,C1,C2,Lambda,Mdisk\nr1,Radice:2018pdn(LK),1.5,1.2,0.18,0.14,500,nan\n", encoding="utf-8")
            loaded = bm.load_nedora_csv(csv_path)
            self.assertEqual(loaded, ((0.14, 1.2, 1.5, 500.0, 0.12, 2), (0.15, 1.3, 1.4, 600.0, 0.15, 0)))
            with self.assertRaises(ValueError):
                bm.load_nedora_csv(csv_path, verify_sha256=True)
            with self.assertRaises(ValueError):
                bm.load_nedora_csv(nan_csv)
            bad_cli = subprocess.run([sys.executable, "-I", "-O", str(script), "--csv", str(csv_path)], capture_output=True, text=True)
            self.assertTrue(bad_cli.returncode != 0 and "SHA-256 mismatch" in bad_cli.stderr)
        const_rows = ((0.15, 1.3, 1.4, 500.0, 0.1, 0), (0.16, 1.3, 1.4, 500.0, 0.1, 0))
        const3_rows = tuple((0.15 + 0.005 * i, 1.3, 1.4, 500.0, 0.1, 0) for i in range(3))
        const6_rows = tuple((0.15 + 0.005 * i, 1.3, 1.4, 500.0, 0.1, 0) for i in range(6))
        nan_rows = ((0.15, 1.3, 1.4, 500.0, float("nan"), 0), (0.16, 1.3, 1.4, 500.0, 0.2, 0))
        for bad_const in (const_rows, const3_rows, const6_rows):
            with self.assertRaisesRegex(ValueError, "constant target"):
                bm.evaluate_subset(bad_const, lambda *_: 0.1, mode="raw")
        for bad_rows, bad_fn, mode in (
            ([], lambda *_: 0.0, "raw"), (bm.NEDORA_119[:1], lambda *_: 0.0, "raw"),
            (bm.NEDORA_119[:2], lambda *_: float("nan"), "raw"),
            (nan_rows, lambda *_: 0.1, "raw"), (bm.NEDORA_119, lambda *_: 0.0, "invalid"),
        ):
            with self.assertRaises(ValueError):
                bm.evaluate_subset(bad_rows, bad_fn, mode=mode)
        bad_groups_119 = tuple((*r[:5], 0) for r in bm.NEDORA_119)
        for bad_catalog in ([], bm.NEDORA_119[:4], bad_groups_119):
            with self.assertRaises(ValueError):
                bm.benchmark(bad_catalog)
        text_run = subprocess.run([sys.executable, "-I", "-O", str(script)], capture_output=True, text=True, check=True)
        for marker in ("T1_ok=YES iff", "Predictor-tuple overlap", "Eq-11 mixed witness", "Eq-12 witness", "Eq-13 witness"):
            self.assertIn(marker, text_run.stdout)
        json_run = subprocess.run([sys.executable, "-I", "-O", str(script), "--json"], capture_output=True, text=True, check=True)
        payload = json.loads(json_run.stdout)
        self.assertEqual((payload["n_total"], len(payload["models"])), (119, len(bm.MODELS)))


if __name__ == "__main__":
    unittest.main()
