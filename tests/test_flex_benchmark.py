"""Unit tests for the unified 15-additive FLEX electrolyte benchmark."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import flex_benchmark as fb


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def _write_synthetic_raw_dir(tmp: Path) -> None:
    """Build a minimal offline CSV bundle consistent with tools/flex_benchmark.py."""
    _write_csv(
        tmp / "F4_e_anchors.csv",
        ["endpoint", "minimum_concentration_median", "maximum_concentration_median", "better_direction", "BE_value"],
        [
            {"endpoint": ep, "minimum_concentration_median": lo, "maximum_concentration_median": hi, "better_direction": d, "BE_value": be}
            for ep, (lo, hi, d, be) in fb.BE_ANCHORS.items()
        ],
    )

    cand_by_line = {c.top20_line: c for c in fb.CANDIDATES}
    model_ranges = {"claude": (302, 321), "gpt": (322, 341), "gemini": (342, 361), "qwen": (362, 381), "minimax": (382, 401)}
    top20_fields = [
        "prompt", "model", "model_rank", "candidate_id", "combined_score_0to100",
        "llm_score_0to100", "confidence", "smiles_canonical", "formula", "roles", "electrolyte_family",
    ]
    top20_rows: list[dict] = [
        {"prompt": "P0", "model": "dummy", "model_rank": 1, "candidate_id": f"D{i}", "combined_score_0to100": 0, "llm_score_0to100": 0, "confidence": 0, "smiles_canonical": "C", "formula": "CH4", "roles": "other", "electrolyte_family": "other"}
        for i in range(300)
    ]
    extra_exp: dict[str, dict] = {}
    extra_f4i: dict[str, dict] = {}
    cand_ids = {c.candidate_id for c in fb.CANDIDATES}
    for model, (lo_ln, hi_ln) in model_ranges.items():
        stats = fb.MODEL_POOL_STATS[model]
        cands_m = [c for c in fb.CANDIDATES if c.model == model]
        used_llm = {c.llm_score for c in cands_m}
        used_comb = {c.combined_score for c in cands_m}
        need_acc3 = stats["r2_acc_ge3"] - len(cands_m)
        need_fb = stats["f4_feedback_nom"] - sum(1 for c in cands_m if c.obs is not None)
        need_pi = stats["f4_pilot_nom"]
        base_llm = next(iter(used_llm), 50.0)
        base_comb = next(iter(used_comb), 50.0)
        next_llm, next_comb = 50.0, 50.0
        for ln in range(lo_ln, hi_ln + 1):
            if ln in cand_by_line:
                c = cand_by_line[ln]
                top20_rows.append({
                    "prompt": "P4", "model": c.model, "model_rank": c.p4_rank, "candidate_id": c.candidate_id,
                    "combined_score_0to100": c.combined_score, "llm_score_0to100": c.llm_score, "confidence": c.confidence,
                    "smiles_canonical": c.smiles, "formula": c.formula, "roles": c.dataset_role, "electrolyte_family": c.dataset_family,
                })
                continue
            cid = f"SYN_{model}_{ln}"
            if len(used_llm) < stats["unique_llm"]:
                while next_llm in used_llm:
                    next_llm += 1.0
                llm_v = next_llm
                used_llm.add(llm_v)
            else:
                llm_v = base_llm
            if len(used_comb) < stats["unique_comb"]:
                while next_comb in used_comb:
                    next_comb += 1.0
                comb_v = next_comb
                used_comb.add(comb_v)
            else:
                comb_v = base_comb
            if need_fb > 0:
                cid = "VS_C02589" if model == "gemini" else f"SYN_FB_{model}_{ln}"
                if cid not in cand_ids:
                    extra_f4i[cid] = {"candidate_id": cid, "additive_id": f"FX{ln}", "group": "Feedback"}
                need_fb -= 1
                if cid == "VS_C02589":
                    need_acc3 -= 1
            elif need_pi > 0:
                cid = f"SYN_PI_{model}_{ln}"
                extra_f4i[cid] = {"candidate_id": cid, "additive_id": f"P{ln}", "group": "Pilot"}
                need_pi -= 1
                if need_acc3 > 0:
                    extra_exp[cid] = {"round": "Round 2", "rank": 99, "candidate_id": cid, "mean_overall_priority": 3.5, "practical_score": 3.5, "accept_count": 3, "uncertain_count": 1, "reject_count": 1}
                    need_acc3 -= 1
            elif need_acc3 > 0:
                extra_exp[cid] = {"round": "Round 2", "rank": 99, "candidate_id": cid, "mean_overall_priority": 3.5, "practical_score": 3.5, "accept_count": 3, "uncertain_count": 1, "reject_count": 1}
                need_acc3 -= 1
            top20_rows.append({
                "prompt": "P4", "model": model, "model_rank": ln - lo_ln + 1, "candidate_id": cid,
                "combined_score_0to100": comb_v, "llm_score_0to100": llm_v, "confidence": 0.5,
                "smiles_canonical": "C", "formula": "CH4", "roles": "other", "electrolyte_family": "other",
            })
    _write_csv(tmp / "model_prompt_top20.csv", top20_fields, top20_rows)

    unique_cands: dict[str, fb.Candidate] = {}
    for c in fb.CANDIDATES:
        unique_cands.setdefault(c.candidate_id, c)
    pool_rows = [{"candidate_id": cid, "model_support": c.model_support} for cid, c in unique_cands.items()]
    pool_rows.extend({"candidate_id": f"POOL_PAD_{i}", "model_support": 1} for i in range(74 - len(pool_rows)))
    _write_csv(tmp / "p4_review_pool_internal.csv", ["candidate_id", "model_support"], pool_rows)

    exp_rows = [
        {
            "round": "Round 2", "rank": c.r2_rank, "candidate_id": c.candidate_id,
            "mean_overall_priority": c.r2_priority, "practical_score": c.r2_practical,
            "accept_count": c.r2_votes[0], "uncertain_count": c.r2_votes[1], "reject_count": c.r2_votes[2],
        }
        for c in unique_cands.values()
    ] + list(extra_exp.values())
    _write_csv(
        tmp / "expert_scores.csv",
        ["round", "rank", "candidate_id", "mean_overall_priority", "practical_score", "accept_count", "uncertain_count", "reject_count"],
        exp_rows,
    )

    measured = [c for c in fb.CANDIDATES if c.obs is not None]
    _write_csv(
        tmp / "F4_a_identities.csv",
        ["candidate_id", "additive_id", "group"],
        [{"candidate_id": c.candidate_id, "additive_id": c.obs.f4_id, "group": "Feedback"} for c in measured] + list(extra_f4i.values()),
    )
    f4b_ce_rows = [
        {"additive_id": "BE", "concentration_wt_pct": 0, "ce_pct": fb.BE_CE_PCT, "delta_ce_pp": 0.0, "is_BE_reference": "True"}
    ]
    for c in measured:
        for idx, wt in enumerate((1, 3, 5)):
            dce = c.obs.delta_ce_135[idx]
            f4b_ce_rows.append({
                "additive_id": c.obs.f4_id, "concentration_wt_pct": wt,
                "ce_pct": round(fb.BE_CE_PCT + dce, 12), "delta_ce_pp": dce, "is_BE_reference": "False",
            })
    _write_csv(
        tmp / "F4_b_CE.csv",
        ["additive_id", "concentration_wt_pct", "ce_pct", "delta_ce_pp", "is_BE_reference"],
        f4b_ce_rows,
    )
    _write_csv(
        tmp / "F4_e_scores.csv",
        ["additive_id", "equal_weight_score"],
        [{"additive_id": c.obs.f4_id, "equal_weight_score": fb.equal_weight_score(c.obs)} for c in measured],
    )
    obs_rows = []
    for c in measured:
        for idx, wt in enumerate((1, 3, 5)):
            for ep, vals in (
                ("delta_ce_pp", c.obs.delta_ce_135),
                ("retention80_pct", c.obs.r80_135),
                ("float49_uA", c.obs.float49_135),
                ("polarisation_step4_mV", c.obs.pol4_135),
            ):
                obs_rows.append({"additive_id": c.obs.f4_id, "endpoint": ep, "concentration_wt_pct": wt, "endpoint_value": vals[idx]})
    _write_csv(tmp / "F4_e_observations.csv", ["additive_id", "endpoint", "concentration_wt_pct", "endpoint_value"], obs_rows)
    _write_csv(
        tmp / "F6_b_MD_shell_counts.csv",
        ["molecule", "additive_molecules_per_100_Li_shells"],
        [{"molecule": c.obs.f4_id, "additive_molecules_per_100_Li_shells": c.obs.md_per_100_li} for c in measured],
    )
    _write_csv(
        tmp / "F6_c_paired_inputs.csv",
        ["molecule", "mean_delta_ce_pp", "oriented_MD_enrichment"],
        [{"molecule": c.obs.f4_id, "mean_delta_ce_pp": statistics.mean(c.obs.delta_ce_135), "oriented_MD_enrichment": c.obs.md_enrichment} for c in measured],
    )
    _write_csv(
        tmp / "F6_b_DFT_reduction.csv",
        ["molecule", "first_electron_cleavage"],
        [{"molecule": c.obs.f4_id, "first_electron_cleavage": c.obs.dft_cleavage} for c in measured],
    )


class FlexBenchmarkTests(unittest.TestCase):
    def test_all_15_ids_models_f4_lines_and_exact_scores_match(self) -> None:
        data = json.loads((ROOT / "conjectures.json").read_text(encoding="utf-8"))
        flex = next(c for c in data["collections"] if c["id"] == "flex")
        entries = flex["entries"]
        self.assertEqual(len(entries), 15)
        self.assertEqual([c.task_id for c in fb.CANDIDATES], [f"flex-{e['key']}" for e in entries])

        expected_meta = {
            "flex-claude-vs-c02589": ("C4H5FO3", 84.0, 84.50, 0.62, 13, 3.69, (4, 0, 1)),
            "flex-gpt-vs-c03559": ("C8H3F4N", 90.0, 89.72, 0.78, 6, 4.04, (4, 0, 1)),
            "flex-gpt-vs-c01352": ("C9H6F4O2", 89.0, 89.00, 0.77, 1, 4.37, (5, 0, 0)),
            "flex-gpt-vs-c01019": ("C5H6F2O4", 88.0, 88.10, 0.74, 3, 4.15, (3, 1, 1)),
            "flex-gpt-vs-c04130": ("C4F4O3", 86.0, 87.20, 0.78, 5, 4.07, (4, 1, 0)),
            "flex-minimax-vs-c07659": ("C9H6FNO2", 86.0, 86.48, 0.70, 9, 3.85, (4, 0, 1)),
            "flex-claude-vs-c01838": ("C3F4O3", 85.0, 85.13, 0.62, 29, 3.28, (3, 0, 2)),
            "flex-claude-vs-c02881": ("C8F4N2", 84.0, 84.77, 0.65, 15, 3.66, (3, 1, 1)),
            "flex-gpt-vs-c01306": ("C9H6F3NO", 88.0, 87.74, 0.70, 7, 4.02, (3, 1, 1)),
            "flex-gpt-vs-c07258": ("C5H3F5O2", 86.0, 86.30, 0.68, 10, 3.84, (3, 2, 0)),
            "flex-gpt-vs-c01838": ("C3F4O3", 84.0, 86.30, 0.82, 29, 3.28, (3, 0, 2)),
            "flex-gemini-vs-c14142": ("C5H3F5O2", 88.0, 89.09, 0.85, 23, 3.40, (3, 0, 2)),
            "flex-gemini-vs-c09311": ("C7H6F6O2", 88.0, 89.09, 0.85, 14, 3.69, (3, 0, 2)),
            "flex-gemini-vs-c08370": ("C4F8O2S", 88.0, 89.09, 0.85, 20, 3.43, (3, 1, 1)),
            "flex-minimax-vs-c03424": ("C9H5F4NO", 86.0, 85.76, 0.62, 11, 3.82, (3, 1, 1)),
        }
        for cand, entry in zip(fb.CANDIDATES, entries):
            model, rest = entry["key"].split("-", 1)
            self.assertEqual(cand.model, model)
            self.assertEqual(cand.candidate_id, rest.upper().replace("-", "_"))
            top20_url = entry["evidence"][0]["url"]
            line_match = re.search(r"#L(\d+)$", top20_url)
            self.assertIsNotNone(line_match)
            self.assertEqual(cand.top20_line, int(line_match.group(1)))
            f4_match = re.search(r"Fig\. 4 · (F\d{3})$", entry["locator"])
            self.assertEqual(cand.obs.f4_id if cand.obs else None, f4_match.group(1) if f4_match else None)
            self.assertEqual(
                (cand.formula, cand.llm_score, cand.combined_score, cand.confidence, cand.r2_rank, cand.r2_practical, cand.r2_votes),
                expected_meta[cand.task_id],
            )

    def test_equal_weight_scores_f062_doses_md_dft_and_baseline_beats(self) -> None:
        report = fb.evaluate()
        expected_eq = {
            "F027": 0.7877874198087047, "F012": 0.6973835602080397, "F026": 0.609770314423397,
            "F062": 0.5886574962697351, "F064": 0.4203165440010963, "F034": 0.27422721787661347,
        }
        measured = {c.obs.f4_id: c for c in fb.CANDIDATES if c.obs is not None}
        self.assertEqual(set(measured), set(expected_eq))
        for aid, want in expected_eq.items():
            self.assertAlmostEqual(fb.equal_weight_score(measured[aid].obs), want, places=12)

        # Independently pinned complete 1/3/5 wt% dose vectors for all 6 measured additives
        expected_doses = {
            "F062": {
                "dCE": (-0.28, -1.73, -3.53),
                "R80": (2.0614901484070303, 82.15337734890807, 80.47424035593305),
                "float": (6.0, 7.0, 7.0),
                "pol4": (32.5, 45.5, 40.6),
            },
            "F034": {
                "dCE": (-7.35, -1.55, 1.32),
                "R80": (67.38655419482699, 9.357258718572588, 5.59193696920086),
                "float": (8.0, 9.0, 9.0),
                "pol4": (81.8, 48.6, 38.7),
            },
            "F026": {
                "dCE": (2.04, 3.51, 3.00),
                "R80": (77.14474486684286, 62.14723615544409, 25.375959079283888),
                "float": (10.0, 8.0, 8.0),
                "pol4": (38.1, 38.7, 35.0),
            },
            "F012": {
                "dCE": (3.52, 7.93, 11.24),
                "R80": (68.53461344113188, 76.29506210239322, 67.99616297268642),
                "float": (10.0, 0.0, 9.0),
                "pol4": (38.4, 40.9, 36.2),
            },
            "F027": {
                "dCE": (3.32, 5.55, 4.44),
                "R80": (80.30705935477397, 78.85880757446381, 80.20059057122494),
                "float": (5.0, 6.0, 5.0),
                "pol4": (40.6, 30.3, 28.8),
            },
            "F064": {
                "dCE": (-0.39, -2.88, -8.72),
                "R80": (76.45085882711658, 60.1770359129995, 49.48951084471987),
                "float": (17.0, 12.6, 12.0),
                "pol4": (44.3, 41.2, 37.2),
            },
        }
        self.assertEqual(set(expected_doses), set(measured))
        for aid, want_d in expected_doses.items():
            obs = measured[aid].obs
            self.assertEqual(obs.delta_ce_135, want_d["dCE"], msg=f"dCE mismatch for {aid}")
            self.assertEqual(obs.float49_135, want_d["float"], msg=f"float mismatch for {aid}")
            self.assertEqual(obs.pol4_135, want_d["pol4"], msg=f"pol4 mismatch for {aid}")
            for i in range(3):
                self.assertAlmostEqual(obs.r80_135[i], want_d["R80"][i], places=9, msg=f"R80[{i}] mismatch for {aid}")

        self.assertEqual(measured["F062"].r2_priority, 4.0)
        self.assertEqual(measured["F026"].smiles, "COC(=O)c1ccc(F)c(C(F)(F)F)c1")
        self.assertAlmostEqual(round(measured["F034"].obs.r80_135[2], 4), 5.5919, places=4)
        self.assertAlmostEqual(round(measured["F026"].obs.r80_135[2], 2), 25.38, places=2)

        # Independently pinned MD shell counts & enrichments + DFT cleavage for all 6 measured additives
        expected_md = {
            "F062": (7.600499375780275, 0.6643874107779951),
            "F034": (0.3383270911360799, 0.04565736081451352),
            "F026": (2.5805243445692887, 0.40804494603177205),
            "F012": (1.794007490636704, 0.2199942265057042),
            "F027": (0.23845193508114856, 0.02922559512354069),
            "F064": (4.5642946317103625, 0.5878030304158016),
        }
        self.assertEqual(set(expected_md), set(measured))
        for aid, (want_shells, want_enrich) in expected_md.items():
            obs = measured[aid].obs
            self.assertAlmostEqual(obs.md_per_100_li, want_shells, places=9, msg=f"MD shells mismatch for {aid}")
            self.assertAlmostEqual(obs.md_enrichment, want_enrich, places=9, msg=f"MD enrichment mismatch for {aid}")
        self.assertAlmostEqual(round(measured["F064"].obs.md_per_100_li, 4), 4.5643, places=4)
        expected_dft = {"F062": "none", "F034": "none", "F026": "none", "F012": "C-F", "F027": "none", "F064": "none"}
        self.assertEqual({aid: c.obs.dft_cleavage for aid, c in measured.items()}, expected_dft)

        b = report["baseline"]
        self.assertEqual(b["be_ce_pct"], 85.16)
        self.assertAlmostEqual(b["be_equal_weight_score"], 0.376077, places=6)
        self.assertFalse(b["fec_control_measured"])
        self.assertEqual(b["beat_counts_of_6"], {
            "composite": 5, "delta_ce_gt_0_5pp": 3, "r80": 5,
            "float49_strictly_lower": 0, "pol4_lower": 5,
        })

    def test_rank_correlations_mean_vs_median_dce_and_leave_f034_out(self) -> None:
        self.assertAlmostEqual(fb.spearman([1, 2, 2, 4], [1, 2, 2, 4]), 1.0, places=12)
        self.assertAlmostEqual(fb.kendall_tau_b([1, 2, 2, 4], [4, 2, 2, 1]), -1.0, places=12)

        # Constant vectors produce None (JSON null), not 0.0
        for xs, ys in (
            ([88.0, 88.0, 88.0], [3.40, 3.69, 3.43]),
            ([1.0, 2.0, 3.0], [5.0, 5.0, 5.0]),
            ([2.0, 2.0, 2.0], [7.0, 7.0, 7.0]),
        ):
            self.assertIsNone(fb.spearman(xs, ys))
            self.assertIsNone(fb.kendall_tau_b(xs, ys))
            pair = fb._corr(xs, ys)
            self.assertEqual(pair, {"spearman": None, "kendall_tau_b": None})
            self.assertEqual(json.dumps(pair), '{"spearman": null, "kendall_tau_b": null}')

        # Unequal lengths and fewer than 2 observations raise ValueError
        for xs, ys in (
            ([1.0, 2.0], [1.0, 2.0, 3.0]),
            ([1.0, 2.0, 3.0], [1.0]),
            ([], []),
            ([1.0], [2.0]),
        ):
            with self.assertRaises(ValueError):
                fb.spearman(xs, ys)
            with self.assertRaises(ValueError):
                fb.kendall_tau_b(xs, ys)

        report = fb.evaluate()
        c6 = report["correlations"]["measured_n6"]
        self.assertAlmostEqual(c6["llm_score"]["equal_weight_score"]["spearman"], -0.260897, places=6)
        self.assertAlmostEqual(c6["llm_score"]["equal_weight_score"]["kendall_tau_b"], -0.276026, places=6)
        self.assertAlmostEqual(c6["llm_score"]["median_r80_pct"]["spearman"], -0.753702, places=6)
        self.assertAlmostEqual(c6["p4_rank"]["median_r80_pct"]["spearman"], 0.898645, places=6)
        self.assertAlmostEqual(c6["r2_practical"]["equal_weight_score"]["spearman"], 0.542857, places=6)
        # Concentration-median vs Methods 4.10 concentration-mean dCE
        self.assertAlmostEqual(c6["llm_score"]["median_delta_ce_pp"]["spearman"], 0.318874, places=6)
        self.assertAlmostEqual(c6["llm_score"]["mean_delta_ce_pp"]["spearman"], 0.028989, places=6)
        self.assertAlmostEqual(c6["r2_practical"]["median_delta_ce_pp"]["spearman"], 0.771429, places=6)
        self.assertAlmostEqual(c6["r2_practical"]["mean_delta_ce_pp"]["spearman"], 0.657143, places=6)

        # Leave-F034-out sensitivity (n=5)
        c5 = report["correlations"]["leave_f034_out_n5"]
        self.assertAlmostEqual(c5["llm_score"]["equal_weight_score"]["spearman"], 0.307794, places=6)
        self.assertAlmostEqual(c5["combined_score"]["equal_weight_score"]["spearman"], 0.5, places=6)
        self.assertAlmostEqual(c5["llm_score"]["median_r80_pct"]["spearman"], -0.564288, places=6)
        self.assertAlmostEqual(c5["r2_practical"]["equal_weight_score"]["spearman"], 0.5, places=6)

        c15 = report["correlations"]["all_n15"]
        self.assertAlmostEqual(c15["llm_score"]["r2_practical"]["spearman"], 0.537134, places=6)
        self.assertAlmostEqual(c15["llm_score"]["r2_practical"]["kendall_tau_b"], 0.425003, places=6)
        self.assertAlmostEqual(c15["p4_rank"]["r2_practical"]["spearman"], -0.621864, places=6)
        self.assertAlmostEqual(c15["confidence"]["r2_practical"]["spearman"], -0.036102, places=6)

    def test_five_model_aggregates_exact_unique_counts(self) -> None:
        models = fb.evaluate()["models"]
        self.assertEqual(set(models), {"claude", "gpt", "gemini", "minimax", "qwen"})
        self.assertEqual(sum(m["conjectures_entries"] for m in models.values()), 15)
        expected_pool = {
            "claude": (20, 4, 11, 4, 1, 1, 3, 1, 1),
            "gpt": (20, 7, 14, 9, 4, 1, 7, 4, 3),
            "gemini": (20, 2, 3, 4, 1, 0, 3, 0, 0),
            "minimax": (20, 5, 11, 4, 1, 1, 2, 1, 1),
            "qwen": (20, 2, 2, 2, 0, 1, 0, 0, 0),
        }
        for key, want in expected_pool.items():
            m = models[key]
            actual = (
                m["p4_top20"], m["unique_llm"], m["unique_comb"], m["r2_acc_ge3"],
                m["f4_feedback_nom"], m["f4_pilot_nom"], m["conjectures_entries"],
                m["measured_entries"], m["beats_be_composite_count"],
            )
            self.assertEqual(actual, want, msg=f"mismatch for model {key}")
        self.assertAlmostEqual(models["gpt"]["mean_f4_equal_weight"], 0.5923, places=4)
        self.assertAlmostEqual(models["claude"]["mean_f4_equal_weight"], 0.5887, places=4)
        self.assertAlmostEqual(models["minimax"]["mean_f4_equal_weight"], 0.4203, places=4)
        self.assertIsNone(models["gemini"]["mean_f4_equal_weight"])
        self.assertIsNone(models["qwen"]["mean_f4_equal_weight"])

    def test_structural_mechanism_taxonomy_and_hashes_match_json(self) -> None:
        report = fb.evaluate()
        sa = report["structural_audit"]
        self.assertEqual(sa["model_fg_misclassification"], ["flex-gpt-vs-c04130"])
        self.assertEqual(sa["model_ambiguous_ring_rationale"], ["flex-minimax-vs-c07659"])
        self.assertEqual(sa["metadata_impossible_atom_roles"], ["flex-gpt-vs-c03559", "flex-minimax-vs-c03424"])
        self.assertEqual(sa["metadata_other_mismatches"], ["flex-gpt-vs-c04130", "flex-gemini-vs-c14142"])
        self.assertEqual(
            sa["metadata_debatable_carbonate_as_ester_roles"],
            ["flex-claude-vs-c02589", "flex-claude-vs-c01838", "flex-gpt-vs-c01838"],
        )
        self.assertEqual(sa["duplicate_molecule_tasks"], ["flex-claude-vs-c01838", "flex-gpt-vs-c01838"])
        self.assertEqual(report["meta"]["excluded_16th_candidate"]["candidate_id"], "VS_C17720")

        by_id = {r["task_id"]: r for r in report["candidates"]}
        self.assertEqual(by_id["flex-gpt-vs-c04130"]["smiles_class"], "cyclic_anhydride")
        self.assertIn("model_fg_mislabel:cyclic_anhydride_as_cyclic_ester", by_id["flex-gpt-vs-c04130"]["flags"])
        self.assertEqual(by_id["flex-claude-vs-c02589"]["smiles_class"], "cyclic_carbonate")
        self.assertEqual(by_id["flex-gemini-vs-c08370"]["smiles_class"], "cyclic_sulfone")

        ma = report["mechanism_audit"]
        self.assertEqual(ma["sei_spectroscopy_verified_count"], 1)
        self.assertEqual(ma["sei_spectroscopy_recipients"], ["F027"])
        self.assertEqual([r["f4_id"] for r in report["candidates"] if r["sei_spectroscopy"]], ["F027"])
        self.assertEqual(ma["measured_without_sei_spectroscopy_count"], 5)
        self.assertNotIn("cycling_only_measured_count", ma)
        self.assertEqual(ma["unmeasured_count"], 9)
        self.assertIn("key_findings_and_gaps", ma)
        self.assertNotIn("contradictions", ma)
        self.assertEqual(
            set(ma["key_findings_and_gaps"]),
            {"F034_dipole_enrichment", "F062_low_dose_claim", "F026_intermediate_optimum", "F027_cyclic_ester_mislabel"},
        )

        # Verify all SHA-256 digests are full 64-hex and match the JSON contribution evidence
        contrib = json.loads((ROOT / "contributions" / "flex-claude-vs-c02589" / "flex-15-additives-unified-benchmark.json").read_text(encoding="utf-8"))
        evidence_blob = " ".join(contrib["draft"]["evidence"])
        for fname, digest in fb.RAW_SHA256.items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$", msg=f"truncated hash for {fname}")
            self.assertIn(digest, evidence_blob, msg=f"missing hash for {fname} in contribution JSON")

    def test_published_json_numerical_tables_agree_with_evaluate(self) -> None:
        report = fb.evaluate()
        by_id = {r["task_id"]: r for r in report["candidates"]}
        cand_by_id = {c.task_id: c for c in fb.CANDIDATES}
        contrib = json.loads((ROOT / "contributions" / "flex-claude-vs-c02589" / "flex-15-additives-unified-benchmark.json").read_text(encoding="utf-8"))
        self.assertEqual(contrib["kind"], "replication")
        summary = contrib["draft"]["summary"]
        artifact = contrib["draft"]["artifact"]

        for banned in (
            "outperforming FEC",
            "sole Fig. 5 XPS/SEM/pouch lead",
            "outperforms",
            "invert",
            "SEI former (`1 wt%`)",
            "unmeasured in registered set",
            "F062 unmeasured",
            "`O=C1OC(=O)C(F)(F)C1(F)F` (cyclic ester)",
        ):
            self.assertNotIn(banned, summary)
            self.assertNotIn(banned, artifact)

        meta, b, bc = report["meta"], report["baseline"], report["baseline"]["beat_counts_of_6"]
        c6 = report["correlations"]["measured_n6"]
        c5 = report["correlations"]["leave_f034_out_n5"]
        c15 = report["correlations"]["all_n15"]
        ms, sa, ma = report["models"], report["structural_audit"], report["mechanism_audit"]
        f062_d = by_id["flex-claude-vs-c02589"]["measured"]["dose_135"]
        f034, f026_d = by_id["flex-gpt-vs-c03559"], by_id["flex-gpt-vs-c01352"]["measured"]["dose_135"]
        f034_m, f012 = f034["measured"], by_id["flex-gpt-vs-c01019"]
        f027, c03424 = by_id["flex-gpt-vs-c04130"], by_id["flex-minimax-vs-c03424"]
        ex16 = meta["excluded_16th_candidate"]
        total, n_meas, n_unmeas = meta["total_proposals"], meta["measured_f4_proposals"], meta["unmeasured_proposals"]
        total_p4_rows = sum(m["p4_top20"] for m in ms.values())

        self.assertEqual(f027["smiles_class"], "cyclic_anhydride")
        self.assertEqual(f034["formula"], "C8H3F4N")
        self.assertEqual(fb.parse_formula(f034["formula"]).get("O", 0), 0)
        self.assertEqual(c03424["formula"], "C9H5F4NO")
        self.assertEqual(fb.parse_formula(c03424["formula"]).get("S", 0), 0)

        sections = {
            "summary": summary,
            "artifact": artifact,
            "evidence": " ".join(contrib["draft"]["evidence"]),
            "limitations": " ".join(contrib["draft"]["limitations"]),
        }
        expected_fragments: dict[str, list[str]] = {
            "summary": [
                f"all {total} registered FLEX P4 proposals ({meta['models_in_conjectures']} contributing LLMs out of {meta['screening_models']} screened; Qwen={ms['qwen']['conjectures_entries']}; {meta['paper']})",
                f"R80 is {f062_d['r80_pct'][0]:.2f}% vs {f062_d['r80_pct'][1]:.2f}% at 3 wt% (despite lowest pol4 {f062_d['pol4_mV'][0]:.1f} mV and dCE {f062_d['delta_ce_pp'][0]:+.2f} pp)",
                f"Across n={n_meas} measured Feedback hits, LLM scores show negative observed rank association with composite/R80 (rho={c6['llm_score']['equal_weight_score']['spearman']:+.4f}/{c6['llm_score']['median_r80_pct']['spearman']:+.4f}; {c5['llm_score']['equal_weight_score']['spearman']:+.4f} leave-F034-out)",
                f"{bc['float49_strictly_lower']}/{n_meas} beat BE float",
                f"{len(sa['model_fg_misclassification'])}/{total} has a definite FG error (F027)",
                f"{ma['sei_spectroscopy_verified_count']}/{total} registered proposals (F027) receives Fig. 5 spectroscopy",
            ],
            "artifact": [
                # Anchor F062 1/3/5 wt% dose table
                f"`dCE = {' / '.join(f'{v:+.2f}' for v in f062_d['delta_ce_pp'])} pp`",
                f"`R80 = {' / '.join(f'{v:.2f}%' for v in f062_d['r80_pct'])}`",
                f"`float = {' / '.join(f'{v:.1f}' for v in f062_d['float49_uA'])} uA`",
                f"`pol4 = {' / '.join(f'{v:.1f}' for v in f062_d['pol4_mV'])} mV`",
                f"lowest polarization (`{f062_d['pol4_mV'][0]:.1f} mV`) and least negative `dCE` (`{f062_d['delta_ce_pp'][0]:+.2f} pp`",
                f"**`{f062_d['r80_pct'][0]:.2f}%`** (`< BE {b['be_r80_pct']:.2f}%`, vs `{f062_d['r80_pct'][1]:.2f}%` at `3 wt%`)",
                # Screening & registration counts (100 / 79 / 74 / 16 / 15 / 14 / 6 / 9)
                f"**{total} registered `flex-*` proposals** in `conjectures.json` ({meta['unique_molecules']} unique molecules across **{meta['models_in_conjectures']} contributing models** out of **{meta['screening_models']} screened**, with `qwen = {ms['qwen']['conjectures_entries']}`",
                f"`{total_p4_rows}` rows in `model_prompt_top20.csv`, **`79` nonempty `innovation_statement` rows**, `74` unique Round-2 molecules",
                f"**{n_meas} measurement-linked Feedback proposals (Fig. 4 measured)**",
                f"**{n_unmeas} subsequently selected unmeasured proposals (8 unique molecules)**",
                f"**{ex16['r2_rank']}th candidate (`MiniMax {ex16['candidate_id']}`**, L{ex16['top20_line']}, R2 #{ex16['r2_rank']}, `practical = {ex16['r2_practical']:.2f}`, `{'-'.join(map(str, ex16['r2_votes']))}`)",
                # All reported Spearman rho & Kendall tau_b pairs (measured n=6, leave-F034-out n=5, all n=15)
                f"`llm_score` vs `equal_weight_score`: **`rho = {c6['llm_score']['equal_weight_score']['spearman']:+.4f}`, `tau_b = {c6['llm_score']['equal_weight_score']['kendall_tau_b']:+.4f}`** (`combined_score`: `{c6['combined_score']['equal_weight_score']['spearman']:+.4f}`)",
                f"vs `median_r80_pct`: **`rho = {c6['llm_score']['median_r80_pct']['spearman']:+.4f}`, `tau_b = {c6['llm_score']['median_r80_pct']['kendall_tau_b']:+.4f}`** (`p4_rank` vs `R80`: `{c6['p4_rank']['median_r80_pct']['spearman']:+.4f}`)",
                f"vs concentration-**median** `dCE`: `{c6['llm_score']['median_delta_ce_pp']['spearman']:+.4f}` (`tau_b = {c6['llm_score']['median_delta_ce_pp']['kendall_tau_b']:+.4f}`)",
                f"vs Methods 4.10 concentration-**mean** `dCE`: **`{c6['llm_score']['mean_delta_ce_pp']['spearman']:+.4f}`** (`tau_b = {c6['llm_score']['mean_delta_ce_pp']['kendall_tau_b']:.4f}`)",
                f"`F034` (`{f034_m['equal_weight_score']:.6f}`)",
                f"Dropping `F034` flips `llm_score` vs composite from **`{c6['llm_score']['equal_weight_score']['spearman']:+.4f}` to `{c5['llm_score']['equal_weight_score']['spearman']:+.4f}`** (`tau_b = {c5['llm_score']['equal_weight_score']['kendall_tau_b']:+.4f}`; `combined_score`: `{c5['combined_score']['equal_weight_score']['spearman']:+.4f}`), while `R80` stays negative (`{c5['llm_score']['median_r80_pct']['spearman']:+.4f}`)",
                f"with composite (`rho = {c6['r2_practical']['equal_weight_score']['spearman']:+.4f}`, `tau_b = {c6['r2_practical']['equal_weight_score']['kendall_tau_b']:+.4f}`; leave-`F034`-out `{c5['r2_practical']['equal_weight_score']['spearman']:+.4f}`)",
                f"median `dCE` (**`{c6['r2_practical']['median_delta_ce_pp']['spearman']:+.4f}`**, `tau_b = {c6['r2_practical']['median_delta_ce_pp']['kendall_tau_b']:+.4f}`)",
                f"mean `dCE` (**`{c6['r2_practical']['mean_delta_ce_pp']['spearman']:+.4f}`**, `tau_b = {c6['r2_practical']['mean_delta_ce_pp']['kendall_tau_b']:+.4f}`)",
                f"association with `R80` (`{c6['r2_practical']['median_r80_pct']['spearman']:+.4f}`)",
                f"`llm_score` vs `r2_practical` is `{c15['llm_score']['r2_practical']['spearman']:+.4f}` (`tau_b = {c15['llm_score']['r2_practical']['kendall_tau_b']:+.4f}`; `p4_rank`: `{c15['p4_rank']['r2_practical']['spearman']:+.4f}`)",
                f"`confidence` vs `r2_practical` is `{c15['confidence']['r2_practical']['spearman']:+.4f}` (`tau_b = {c15['confidence']['r2_practical']['kendall_tau_b']:+.4f}`)",
                # All 5 model registration & screening-pool counts
                f"`gpt` (`{ms['gpt']['conjectures_entries']}/{total}` registered, `{ms['gpt']['measured_entries']}/{n_meas}` Fig. 4 hits, `{ms['gpt']['beats_be_composite_count']}/{ms['gpt']['measured_entries']}` beat BE, mean `eq = {ms['gpt']['mean_f4_equal_weight']:.4f}`, `{ms['gpt']['unique_llm']}` uniq `llm` / `{ms['gpt']['unique_comb']}` uniq `comb`)",
                f"`claude` (`{ms['claude']['conjectures_entries']}/{total}`, `{ms['claude']['measured_entries']}/{n_meas}` `F062`, `{ms['claude']['unique_llm']}/{ms['claude']['unique_comb']}` uniq)",
                f"`minimax` (`{ms['minimax']['conjectures_entries']}/{total}`, `{ms['minimax']['measured_entries']}/{n_meas}` `F064`, `{ms['minimax']['unique_llm']}/{ms['minimax']['unique_comb']}` uniq)",
                f"`gemini` (`{ms['gemini']['conjectures_entries']}/{total}`, `{ms['gemini']['f4_feedback_nom']}` screening-pool Feedback nomination [`F062`, co-nominated by Gemini but registered under Claude only -> `registered_measured = {ms['gemini']['measured_entries']}`, `mean_eq = n/a`], score collapse: `{ms['gemini']['unique_llm']}/{ms['gemini']['unique_comb']}` uniq",
                f"`qwen` (`{ms['qwen']['conjectures_entries']}/{total}`, `{ms['qwen']['measured_entries']}/{n_meas}`, `{ms['qwen']['unique_llm']}/{ms['qwen']['unique_comb']}` uniq)",
                # BE baseline metrics & all 5 endpoint improvement counts
                f"`CE = {b['be_ce_pct']:.2f}%` (`F4_b_CE.csv`), `R80 = {b['be_r80_pct']:.4f}%`, `float = {b['be_float49_uA']:.1f} uA`, `pol4 = {b['be_pol4_mV']:.1f} mV`, **`BE equal_weight_score = {b['be_equal_weight_score']:.6f}`**",
                f"Beats BE (`n = {n_meas}`): **{bc['composite']}/{n_meas}** composite (`F034` fails), **{bc['delta_ce_gt_0_5pp']}/{n_meas}** `dCE > +0.5 pp` (`F012`, `F027`, `F026`), **{bc['r80']}/{n_meas}** `R80`, **{bc['float49_strictly_lower']}/{n_meas}** strictly lower `float < {b['be_float49_uA']:.1f} uA` (`F027` ties at `{b['be_float49_uA']:.1f} uA`), **{bc['pol4_lower']}/{n_meas}** `pol4`.",
                # Other dose trade-offs (F026, F034, F012)
                f"`F026` peaks in `dCE` at `3 wt%` (`{' / '.join(f'{v:+.2f}' for v in f026_d['delta_ce_pp'])} pp`) while `R80` falls monotonically (`{' -> '.join(f'{v:.2f}%' for v in f026_d['r80_pct'])}`)",
                f"`F034` improves `dCE` (`{' -> '.join(f'{v:+.2f}' for v in f034_m['dose_135']['delta_ce_pp'])} pp`) and `pol4` (`{' -> '.join(f'{v:.1f}' for v in f034_m['dose_135']['pol4_mV'])} mV`) as `R80` collapses (`{' -> '.join(f'{v:.2f}%' for v in f034_m['dose_135']['r80_pct'])}`)",
                f"`F012` has a `3 wt%` float dip (`{' / '.join(f'{v:.1f}' for v in f012['measured']['dose_135']['float49_uA'])} uA`) masked by its `{f012['measured']['median_float49_uA']:.1f} uA` median",
                # Structural & mechanism audit
                f"`{f027['smiles']}` (**cyclic anhydride**)",
                f'Definite FG error (`{len(sa["model_fg_misclassification"])}/{total}`) — `F027` (`{f027["task_id"]}`)**: tetrafluorosuccinic anhydride mislabeled as `"cyclic ester"`',
                f"Ambiguous rationale (`{len(sa['model_ambiguous_ring_rationale'])}/{total}`) — `F064` (`flex-minimax-vs-c07659`)",
                f"**{len(sa['metadata_impossible_atom_roles'])} atom-impossible roles** (`F034` `{f034['formula']}` as `ether`, 0 O; `VS_C03424` `{c03424['formula']}` as `sulfone`, 0 S)",
                f"**{len(sa['metadata_other_mismatches'])} other mismatches**",
                f"**{len(sa['metadata_debatable_carbonate_as_ester_roles'])} debatable tags**",
                f"Mechanism gap (`{ma['sei_spectroscopy_verified_count']}/{total}` registered spectroscopy",
                f"**`F027` (`{ma['sei_spectroscopy_verified_count']}/{total}`)** is the sole registry member receiving Figure 5",
                f"**{ma['measured_without_sei_spectroscopy_count']}/{total}** are measured without SEI spectroscopy",
                f"**{ma['unmeasured_count']}/{total}** are unmeasured",
                f"at nominal 3 wt% (`{f034_m['md_per_100_li']:.6f} / 100 Li+ shells`, enrichment `{f034_m['md_enrichment']:.6f}`)",
                f"BE `CE = {b['be_ce_pct']:.2f}%`",
            ],
            "evidence": [
                f"79/{total_p4_rows} nonempty innovation_statement",
                f"BE CE {b['be_ce_pct']:.2f}% / composite {b['be_equal_weight_score']:.6f}",
            ],
            "limitations": [
                f"leave-F034-out shifts LLM vs composite rho to {c5['llm_score']['equal_weight_score']['spearman']:+.4f}",
                f"{n_unmeas}/{total} registered proposals unmeasured",
                "79 nonempty P4 statements",
            ],
        }
        for section_name, fragments in expected_fragments.items():
            blob = sections[section_name]
            for frag in fragments:
                self.assertIn(frag, blob, msg=f"missing/mismatched {section_name} fragment: {frag}")

        measured_seen: set[str] = set()
        unmeasured_seen: set[str] = set()
        for line in artifact.splitlines():
            if not line.startswith("| `flex-"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            task_id = cells[0].strip("`")
            self.assertIn(task_id, by_id)
            rec = by_id[task_id]
            cand = cand_by_id[task_id]

            m_match = re.fullmatch(r"([a-z]+) \(#(\d+)\)", cells[1])
            self.assertIsNotNone(m_match, msg=f"bad model cell: {cells[1]}")
            self.assertEqual(m_match.group(1), rec["model"])
            self.assertEqual(int(m_match.group(2)), rec["p4_rank"])

            self.assertEqual(cells[3], f"L{cand.top20_line}")
            smiles_match = re.match(r"`([^`]+)`", cells[4])
            self.assertIsNotNone(smiles_match, msg=f"bad SMILES cell: {cells[4]}")
            self.assertEqual(smiles_match.group(1), rec["smiles"])

            llm_s, comb_s, conf_s = (float(x.strip()) for x in cells[5].split("/"))
            self.assertAlmostEqual(llm_s, rec["llm_score"], places=2)
            self.assertAlmostEqual(comb_s, rec["combined_score"], places=2)
            self.assertAlmostEqual(conf_s, rec["confidence"], places=2)

            r2_match = re.fullmatch(r"#(\d+) / ([0-9.]+) / (\d+)-(\d+)-(\d+)", cells[6])
            self.assertIsNotNone(r2_match, msg=f"bad R2 cell: {cells[6]}")
            self.assertEqual(int(r2_match.group(1)), rec["r2_rank"])
            self.assertAlmostEqual(float(r2_match.group(2)), rec["r2_practical"], places=2)
            self.assertEqual(tuple(int(r2_match.group(i)) for i in (3, 4, 5)), cand.r2_votes)

            if len(cells) == 13:
                measured_seen.add(task_id)
                cand_part, f4_part = (x.strip().strip("`") for x in cells[2].split("/"))
                self.assertEqual(cand_part, rec["candidate_id"])
                self.assertEqual(f4_part, rec["f4_id"])
                m = rec["measured"]
                self.assertAlmostEqual(float(cells[7]), round(m["median_delta_ce_pp"], 2), places=2)
                self.assertAlmostEqual(float(cells[8]), round(m["median_r80_pct"], 2), places=2)
                self.assertAlmostEqual(float(cells[9]), round(m["median_float49_uA"], 1), places=1)
                self.assertAlmostEqual(float(cells[10]), round(m["median_pol4_mV"], 1), places=1)
                self.assertAlmostEqual(float(cells[11]), round(m["equal_weight_score"], 4), places=4)
                self.assertEqual(cells[12].startswith("**Yes") or cells[12].startswith("Yes"), rec["sei_spectroscopy"])
            else:
                self.assertEqual(len(cells), 8)
                unmeasured_seen.add(task_id)
                self.assertEqual(cells[2].strip("`"), rec["candidate_id"])
                self.assertIsNone(rec["f4_id"])

        self.assertEqual(len(measured_seen), 6)
        self.assertEqual(len(unmeasured_seen), 9)
        self.assertEqual(measured_seen | unmeasured_seen, set(by_id))

    def test_raw_dir_verification_positive_and_negative_cases(self) -> None:
        script = str(ROOT / "tools" / "flex_benchmark.py")
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            # 1. Nonexistent directory must fail loudly (direct + CLI)
            missing_dir = tmp / "nonexistent"
            with self.assertRaises(FileNotFoundError):
                fb.verify_raw_dir(missing_dir)
            p_missing_dir = subprocess.run([sys.executable, "-I", "-O", script, "--raw-dir", str(missing_dir)], capture_output=True, text=True)
            self.assertNotEqual(p_missing_dir.returncode, 0)

            # 2. Empty / missing CSV directory must fail loudly (direct + CLI)
            empty_dir = tmp / "empty"
            empty_dir.mkdir()
            with self.assertRaises(FileNotFoundError):
                fb.verify_raw_dir(empty_dir)
            p_empty = subprocess.run([sys.executable, "-I", "-O", script, "--raw-dir", str(empty_dir)], capture_output=True, text=True)
            self.assertNotEqual(p_empty.returncode, 0)

            # 3. Synthetic bundle passes row cross-checks when hash check disabled, fails bad SHA-256 when enabled
            syn = tmp / "syn"
            syn.mkdir()
            _write_synthetic_raw_dir(syn)
            res = fb.verify_raw_dir(syn, check_hashes=False)
            self.assertTrue(res["be_ce_reference_cross_check"])
            self.assertNotIn("spectroscopy_recipient_cross_check_1", res)
            self.assertEqual(res["manuscript_annotated_spectroscopy_recipients"], ["F027"])
            self.assertIn("PDF", str(res["manuscript_annotated_spectroscopy_source"]))
            self.assertTrue(res["row_cross_check_15"])
            self.assertTrue(res["models_pool_cross_check_5"])
            self.assertTrue(res["f4_dose_observations_cross_check_72"])
            self.assertTrue(res["f6_md_dft_cross_check_6"])

            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                fb.verify_raw_dir(syn, check_hashes=True)
            p_bad_sha = subprocess.run([sys.executable, "-I", "-O", script, "--raw-dir", str(syn)], capture_output=True, text=True)
            self.assertNotEqual(p_bad_sha.returncode, 0)
            self.assertIn("SHA-256 mismatch", p_bad_sha.stderr)

            # 3b. Alias fallback: scores.csv accepted when expert_scores.csv is absent (and PDF optional)
            syn_scores_alias = tmp / "syn_scores_alias"
            syn_scores_alias.mkdir()
            _write_synthetic_raw_dir(syn_scores_alias)
            (syn_scores_alias / "expert_scores.csv").rename(syn_scores_alias / "scores.csv")
            self.assertFalse((syn_scores_alias / "expert_scores.csv").exists())
            self.assertFalse((syn_scores_alias / "2611.40689v2.pdf").exists())
            res_alias = fb.verify_raw_dir(syn_scores_alias, check_hashes=False)
            self.assertTrue(res_alias["expert_scores.csv"])
            self.assertTrue(res_alias["row_cross_check_15"])
            self.assertNotIn("2611.40689v2.pdf", res_alias)

            # 3c. Upstream AI4QC/FLEX relative layout also supported directly
            syn_upstream = tmp / "syn_upstream"
            syn_upstream.mkdir()
            _write_synthetic_raw_dir(syn_upstream)
            for name, rel in fb.UPSTREAM_CSV_PATHS.items():
                dest = syn_upstream / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                (syn_upstream / name).rename(dest)
            res_upstream = fb.verify_raw_dir(syn_upstream, check_hashes=False)
            self.assertTrue(res_upstream["expert_scores.csv"])
            self.assertTrue(res_upstream["row_cross_check_15"])
            self.assertEqual(set(fb.UPSTREAM_CSV_PATHS), set(fb.REQUIRED_RAW_CSVS))

            # 4. Missing single required CSV fails even with check_hashes=False
            (syn / "F6_b_DFT_reduction.csv").unlink()
            with self.assertRaisesRegex(FileNotFoundError, "F6_b_DFT_reduction.csv"):
                fb.verify_raw_dir(syn, check_hashes=False)

            # 5. Corrupted & NaN row values are caught across CSVs (top20, BE CE, composite, dose R80, MD, DFT, anchors)
            for idx, (csv_name, old, new, err_pat) in enumerate((
                ("model_prompt_top20.csv", ",84.0,0.62,", ",84.0,0.99,", "top20 mismatch"),
                ("F4_b_CE.csv", "BE,0,85.16,0.0,True", "BE,0,86.00,0.0,True", "BE CE reference mismatch"),
                ("F4_e_scores.csv", "F026,0.609770314423397", "F026,0.123456", "F4_e_scores mismatch for F026"),
                ("F4_e_observations.csv", "2.0614901484070303", "9.999", "F4_e_observations mismatch"),
                ("F6_b_MD_shell_counts.csv", "0.3383270911360799", "0.999", "F6_b_MD_shell_counts mismatch"),
                ("F6_b_MD_shell_counts.csv", "0.23845193508114856", "nan", "F6_b_MD_shell_counts mismatch"),
                ("F4_e_scores.csv", "F027,0.7877874198087048", "F027,nan", "F4_e_scores mismatch"),
                ("F4_e_anchors.csv", "11.255433134539572", "nan", "F4_e_anchors mismatch"),
                ("F6_c_paired_inputs.csv", "0.04565736081451352", "0.999", "MD enrichment mismatch"),
                ("F6_b_DFT_reduction.csv", "F012,C-F", "F012,none", "DFT_reduction cleavage mismatch"),
            )):
                mut = tmp / f"mut_{idx}_{csv_name.replace('.', '_')}"
                mut.mkdir()
                _write_synthetic_raw_dir(mut)
                target = mut / csv_name
                text = target.read_text(encoding="utf-8")
                self.assertIn(old, text)
                target.write_text(text.replace(old, new, 1), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, err_pat):
                    fb.verify_raw_dir(mut, check_hashes=False)

            # 6. Registry membership & missing-observation guards fail loudly with ValueError
            syn_guard = tmp / "syn_guard"
            syn_guard.mkdir()
            _write_synthetic_raw_dir(syn_guard)

            # Authentic-hash negative controls: even when all 11 CSVs pass SHA-256 verification,
            # in-memory CANDIDATES mapping/uniqueness mutations are rejected loudly.
            syn_hashes = {
                name: hashlib.sha256((syn_guard / name).read_bytes()).hexdigest()
                for name in fb.REQUIRED_RAW_CSVS
            }
            with mock.patch.dict(fb.RAW_SHA256, syn_hashes, clear=True):
                res_hashed = fb.verify_raw_dir(syn_guard, check_hashes=True)
                self.assertTrue(res_hashed["conjectures_cross_check_15"])

                # Swapping F062 and F034 records while keeping their original task_ids fails task_id mapping guard
                f062_c = next(c for c in fb.CANDIDATES if c.obs and c.obs.f4_id == "F062")
                f034_c = next(c for c in fb.CANDIDATES if c.obs and c.obs.f4_id == "F034")
                swapped_f062_f034 = tuple(
                    f034_c._replace(task_id=f062_c.task_id) if c.task_id == f062_c.task_id
                    else (f062_c._replace(task_id=f034_c.task_id) if c.task_id == f034_c.task_id else c)
                    for c in fb.CANDIDATES
                )
                with mock.patch.object(fb, "CANDIDATES", swapped_f062_f034):
                    with self.assertRaisesRegex(ValueError, "task_id mismatch"):
                        fb.verify_raw_dir(syn_guard, check_hashes=True)

                # Replacing Claude VS_C01838 with duplicate Claude VS_C02881 keeping original task_id fails uniqueness guard
                c02881_c = next(c for c in fb.CANDIDATES if c.task_id == "flex-claude-vs-c02881")
                dup_claude_c02881 = tuple(
                    c02881_c._replace(task_id="flex-claude-vs-c01838") if c.task_id == "flex-claude-vs-c01838" else c
                    for c in fb.CANDIDATES
                )
                with mock.patch.object(fb, "CANDIDATES", dup_claude_c02881):
                    with self.assertRaisesRegex(ValueError, r"Duplicate \(model, candidate_id\)"):
                        fb.verify_raw_dir(syn_guard, check_hashes=True)

            # Removing VS_C03424 from CANDIDATES fails exact 15-candidate count guard
            without_c03424 = tuple(c for c in fb.CANDIDATES if c.candidate_id != "VS_C03424")
            with mock.patch.object(fb, "CANDIDATES", without_c03424):
                with self.assertRaisesRegex(ValueError, "Expected 15 registered candidates"):
                    fb.verify_raw_dir(syn_guard, check_hashes=False)

            # Replacing VS_C03424 with a duplicate task_id fails uniqueness guard
            dup_cands = tuple(
                fb.CANDIDATES[0] if c.candidate_id == "VS_C03424" else c
                for c in fb.CANDIDATES
            )
            with mock.patch.object(fb, "CANDIDATES", dup_cands):
                with self.assertRaisesRegex(ValueError, "Duplicate task_id"):
                    fb.verify_raw_dir(syn_guard, check_hashes=False)

            # Removing F062 observations from CANDIDATES fails measured Feedback ID / obs count guard
            f062_unmeasured = tuple(
                c._replace(obs=None) if c.obs and c.obs.f4_id == "F062" else c
                for c in fb.CANDIDATES
            )
            with mock.patch.object(fb, "CANDIDATES", f062_unmeasured):
                with self.assertRaisesRegex(ValueError, "Measured Feedback IDs mismatch"):
                    fb.verify_raw_dir(syn_guard, check_hashes=False)

            # Removing F062 rows from F4_e_observations.csv fails with ValueError (not KeyError)
            syn_no_f062_obs = tmp / "syn_no_f062_obs"
            syn_no_f062_obs.mkdir()
            _write_synthetic_raw_dir(syn_no_f062_obs)
            obs_path = syn_no_f062_obs / "F4_e_observations.csv"
            kept_lines = [ln for ln in obs_path.read_text(encoding="utf-8").splitlines() if not ln.startswith("F062,")]
            obs_path.write_text("\n".join(kept_lines) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "F4_e_observations mismatch for F062"):
                fb.verify_raw_dir(syn_no_f062_obs, check_hashes=False)

    def test_cli_json_and_text_parity_under_isolated_optimized_python(self) -> None:
        script = str(ROOT / "tools" / "flex_benchmark.py")
        p_json = subprocess.run([sys.executable, "-I", "-O", script, "--json"], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(p_json.stdout), fb.evaluate())

        p_text = subprocess.run([sys.executable, "-I", "-O", script], capture_output=True, text=True, check=True)
        self.assertIn("FLEX 15-Additive Unified Benchmark", p_text.stdout)
        self.assertIn("5 screening models, 4 contributing to registry [qwen=0]", p_text.stdout)
        self.assertIn("leave-F034-out n=5: +0.3078", p_text.stdout)
        self.assertIn("model FG error=1 (flex-gpt-vs-c04130)", p_text.stdout)
        self.assertIn("SEI spectroscopy=1/15 (F027 only among 15 registered", p_text.stdout)
        self.assertIn("measured-no-SEI-spec=5/15", p_text.stdout)
        self.assertNotIn("cycling-only", p_text.stdout)
        self.assertIn("pool_F4_fb=1 | registered_measured=0", p_text.stdout)
        self.assertIn("mean_eq=n/a (F062 co-nominated by Gemini but registered under Claude only)", p_text.stdout)
        self.assertNotIn("F062 unmeasured", p_text.stdout)
        self.assertIn("qwen", p_text.stdout)


if __name__ == "__main__":
    unittest.main()
