"""Unit tests for the unified 22-rule RLMRF catalytic C-H activation benchmark."""
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import rlmrf_benchmark as mod  # noqa: E402
from tools.rlmrf_benchmark import (  # noqa: E402
    RULES,
    SAMPLES,
    _fmt_p,
    _format_table,
    bh_adjust,
    evaluate_benchmark,
    exact_mwu_two_sided,
    fisher_exact_2x2,
    holm_adjust,
    verify_primary_dir,
    welch_ttest,
)

# Independently pinned repository metadata and SHA-256 digests (never derived from module).
EXPECTED_REPO_COMMIT = "66cee5ac0d371d78e16ff625de4d83f211c11bd0"
EXPECTED_PRIMARY_SHA256 = {
    "agent/data/data.csv": "b1713f5a53c0f37cb8425a9d28ebaf836ca36272fce5cd4df77e8a5966965cbd",
    "results/rule_selection_o1/o1_rules_SHAP_value/mean_shap_values.csv":
        "5585254a202ee439201e2327f38b51cf090c6ac2427e065f78d1ef3c1abac752",
    "results/rule_selection_o1/o1_rules_SHAP_value/top_20_shap_features.txt":
        "982417aa3f4c8ba283432f46388974cf81fbbbe4cf9d0936cdead5c4b65be982",
}
# Independent SHA-256 over 36 canonical tab-separated rows: idx\tCAS\tSMILES\tyield\tFe_loading\tpKa.
EXPECTED_SAMPLES_SHA256 = "6f25b7bb6e15dba54c67481fe63dd1254ebb455e4f818eb84bafc82c02a2443f"

# Independently pinned SHAP & fold metadata for all 22 rules:
# (id, fold, rule_num, shap_rank, mean_shap_str, held_out_sample, held_out_enc)
EXPECTED_SHAP_METADATA = (
    ("rlmrf-1-15", 1, 15, 4, "0.01503105003274084", 1, 0),
    ("rlmrf-3-1", 3, 1, 13, "-0.013072323594147832", 3, 0),
    ("rlmrf-3-2", 3, 2, 15, "0.011941871332614021", 3, 0),
    ("rlmrf-7-2", 7, 2, 8, "-0.013864372891620612", 7, 0),
    ("rlmrf-8-5", 8, 5, 18, "0.011454288118022909", 8, 0),
    ("rlmrf-10-2", 10, 2, 16, "-0.011785803755495913", 10, 0),
    ("rlmrf-10-8", 10, 8, 12, "0.013100444116806064", 10, 0),
    ("rlmrf-11-3", 11, 3, 17, "0.011659856328064797", 11, 0),
    ("rlmrf-12-4", 12, 4, 20, "0.010191390429183234", 12, 0),
    ("rlmrf-12-6", 12, 6, 5, "0.014283694912782476", 12, 0),
    ("rlmrf-14-5", 14, 5, 6, "0.014091496270234675", 14, 0),
    ("rlmrf-14-9", 14, 9, 14, "0.012292847670539344", 14, 0),
    ("rlmrf-19-5", 19, 5, 9, "0.013734134041289266", 19, -1),
    ("rlmrf-23-6", 23, 6, 11, "0.013188887260058041", 23, 0),
    ("rlmrf-24-2", 24, 2, 3, "-0.018974911414393194", 24, 0),
    ("rlmrf-29-9", 29, 9, 2, "-0.02267309727253224", 29, 0),
    ("rlmrf-30-2", 30, 2, 1, "-0.026620093372910207", 30, 0),
    ("rlmrf-32-14", 32, 14, 19, "-0.011104175867678907", 32, -1),
    ("rlmrf-8-7", 8, 7, None, "0.007412132551309399", 8, 0),
    ("rlmrf-10-7", 10, 7, None, "0.005262636102517658", 10, 0),
    ("rlmrf-12-1", 12, 1, None, "-0.007956843074381317", 12, 0),
    ("rlmrf-19-4", 19, 4, None, "-0.00596425648386962", 19, 0),
)

# Immutable independent reference tuples for all 22 rules:
# (id, pos_ids, neg_ids, n_in, n_correct, in_selected_mtx, mean_a, mean_b, u_mwu,
#  p_fisher_exact, p_mwu_exact, welch_t, welch_df, p_welch, p_holm_mwu, q_bh_mwu,
#  p_holm_fisher, q_bh_fisher, p_holm_welch, q_bh_welch, fe_diff, defect_category, defect_tag)
EXPECTED_RULES = (
    ("rlmrf-1-15", (), (11,), 1, 1, False, 0.066165255000, 0.392179799286, 5.0, "1", "1/3", None, None, None, 1.0, 0.385964912281, 1.0, 1.0, 1.0, 1.0, 0.407142857, "none", "none"),
    ("rlmrf-3-1", (5, 22), (), 2, 2, True, 0.663151377500, 0.366651631618, 56.0, "17/35", "7/45", 6.20814130344, 24.1765849072, 1.98203699688e-06, 1.0, 0.279365079365, 1.0, 0.667857142857, 3.96407399376e-05, 1.09012034828e-05, 0.069705882, "in_dataset_code_defect", "smarts_unsatisfiable"),
    ("rlmrf-3-2", (), (11, 20, 24, 28), 4, 4, True, 0.147049409750, 0.412633143469, 28.0, "8/77", "1438/19635", -3.7689512467, 8.59942155703, 0.00480136721326, 1.0, 0.279365079365, 1.0, 0.667857142857, 0.0816232426254, 0.0176050131153, -0.001875000, "in_dataset_code_defect", "smarts_overmatch"),
    ("rlmrf-7-2", (5, 22), (), 2, 2, False, 0.663151377500, 0.366651631618, 56.0, "17/35", "7/45", 6.20814130344, 24.1765849072, 1.98203699688e-06, 1.0, 0.279365079365, 1.0, 0.667857142857, 3.96407399376e-05, 1.09012034828e-05, 0.069705882, "in_dataset_code_defect", "smarts_overmatch"),
    ("rlmrf-8-5", (), (20, 21), 2, 2, True, 0.101714825000, 0.399677311176, 11.0, "17/35", "2/15", -2.68720442938, 1.41071654556, 0.164277540706, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.22588161847, -0.062647059, "none", "none"),
    ("rlmrf-10-2", (5,), (), 1, 1, False, 0.680836113000, 0.374617774771, 31.0, "1", "5/18", None, None, None, 1.0, 0.359477124183, 1.0, 1.0, 1.0, 1.0, -0.261428571, "example_defect", "absent_example"),
    ("rlmrf-10-8", (), (20, 21), 2, 2, True, 0.101714825000, 0.399677311176, 11.0, "17/35", "2/15", -2.68720442938, 1.41071654556, 0.164277540706, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.22588161847, -0.062647059, "scope_limitation", "scope_mismatch"),
    ("rlmrf-11-3", (), (20, 21), 2, 2, True, 0.101714825000, 0.399677311176, 11.0, "17/35", "2/15", -2.68720442938, 1.41071654556, 0.164277540706, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.22588161847, -0.062647059, "none", "none"),
    ("rlmrf-12-4", (), (20, 21), 2, 2, True, 0.101714825000, 0.399677311176, 11.0, "17/35", "2/15", -2.68720442938, 1.41071654556, 0.164277540706, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.22588161847, -0.062647059, "none", "none"),
    ("rlmrf-12-6", (), (31, 33, 36), 3, 3, True, 0.182311016000, 0.401379550970, 28.0, "8/35", "173/714", -2.57345814468, 3.91681105488, 0.0630402613934, 1.0, 0.333158263305, 1.0, 0.667857142857, 0.9456039209, 0.172463990291, -0.244545455, "scope_limitation", "six_ch2_chain_narrowing"),
    ("rlmrf-14-5", (), (25, 28, 30, 35), 4, 4, True, 0.200763736000, 0.405918852687, 35.0, "8/77", "9238/58905", -2.18482218302, 5.21379752226, 0.0783927228596, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.172463990291, -0.266250000, "none", "none"),
    ("rlmrf-14-9", (), (20, 21), 2, 2, True, 0.101714825000, 0.399677311176, 11.0, "17/35", "2/15", -2.68720442938, 1.41071654556, 0.164277540706, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.22588161847, -0.062647059, "scope_limitation", "unattached_ring_aldehyde"),
    ("rlmrf-19-5", (), (11, 19, 25), 3, 2, False, 0.383619497333, 0.383078779939, 52.0, "1", "32/35", 0.00291562294162, 2.26314345256, 0.997910667511, 1.0, 0.914285714286, 1.0, 1.0, 1.0, 1.0, 0.195454545, "none", "none"),
    ("rlmrf-23-6", (), (11,), 1, 1, False, 0.066165255000, 0.392179799286, 5.0, "1", "1/3", None, None, None, 1.0, 0.385964912281, 1.0, 1.0, 1.0, 1.0, 0.407142857, "in_dataset_code_defect", "invalid_smarts"),
    ("rlmrf-24-2", (2, 5, 22), (), 3, 3, True, 0.674364195667, 0.356647443727, 88.0, "8/35", "83/3570", 6.75091379549, 32.7998606435, 1.11091283242e-07, 0.511484593838, 0.279365079365, 1.0, 0.667857142857, 2.44400823132e-06, 1.31040595786e-06, -0.015454545, "chem_classification_scope", "chem_misclass_no_para"),
    ("rlmrf-29-9", (), (2, 5, 9, 11, 13, 17, 18, 20, 21, 22, 23, 24), 12, 5, False, 0.433978689417, 0.357696414875, 165.0, "16287/22475", "155502209/312919425", 0.804183134701, 20.7169405421, 0.430423191979, 1.0, 0.520603909761, 1.0, 0.937810639272, 1.0, 0.557018248443, 0.181250000, "in_dataset_code_defect", "smarts_tautology"),
    ("rlmrf-30-2", (2, 5), (11, 13, 18, 21, 22, 24), 8, 6, True, 0.688812972500, 0.289982914000, 12.0, "3/7", "1/14", 3.42643348183, 5.04673592277, 0.0184341196599, 1.0, 0.279365079365, 1.0, 0.667857142857, 0.294945914558, 0.0579358046453, -0.346666667, "in_dataset_code_defect", "smarts_nitro_inversion"),
    ("rlmrf-32-14", (), (2, 5, 8, 11, 13, 14, 16, 18, 20, 21, 22, 24, 27, 28, 32), 15, 8, True, 0.344988493400, 0.410363372810, 132.0, "1", "27035767/63271620", -0.73132436829, 29.3782829847, 0.470374471243, 1.0, 0.47002658854, 1.0, 1.0, 1.0, 0.574902131519, -0.052857143, "in_dataset_code_defect", "smarts_tautology"),
    ("rlmrf-8-7", (), (15, 30), 2, 2, True, 0.095211695500, 0.400059848206, 14.0, "17/35", "64/315", -6.69925772127, 33.3295244018, 1.19127814351e-07, 1.0, 0.297989417989, 1.0, 0.667857142857, 2.50168410136e-06, 1.31040595786e-06, -0.210882353, "none", "none"),
    ("rlmrf-10-7", (), (12, 34), 2, 2, False, 0.118651419500, 0.398681040912, 13.0, "17/35", "8/45", -2.82343550773, 1.56089001969, 0.138844296965, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.22588161847, -0.173823529, "none", "none"),
    ("rlmrf-12-1", (1, 3), (), 2, 2, False, 0.685907128000, 0.365313058059, 63.0, "17/35", "4/105", 6.30558643838, 12.6799498806, 3.04793843794e-05, 0.8, 0.279365079365, 1.0, 0.667857142857, 0.000548628918829, 0.000134109291269, 0.154411765, "none", "none"),
    ("rlmrf-19-4", (9, 13, 16, 17, 23, 26), (), 6, 5, True, 0.550252403500, 0.349698126967, 123.0, "11/62", "167633/973896", 2.04836352413, 8.39177803489, 0.0730589318592, 1.0, 0.279365079365, 1.0, 0.667857142857, 1.0, 0.172463990291, 0.227000000, "scope_limitation", "aromatic_n_scope"),
)

# Independently pinned group medians (id, median_a, median_b) for all 22 rules.
EXPECTED_GROUP_MEDIANS = (
    ("rlmrf-1-15", 0.066165255000, 0.456500877000),
    ("rlmrf-3-1", 0.663151377500, 0.345720540500),
    ("rlmrf-3-2", 0.134797452500, 0.497286515500),
    ("rlmrf-7-2", 0.663151377500, 0.345720540500),
    ("rlmrf-8-5", 0.101714825000, 0.471965525500),
    ("rlmrf-10-2", 0.680836113000, 0.396053406000),
    ("rlmrf-10-8", 0.101714825000, 0.471965525500),
    ("rlmrf-11-3", 0.101714825000, 0.471965525500),
    ("rlmrf-12-4", 0.101714825000, 0.471965525500),
    ("rlmrf-12-6", 0.202356234000, 0.487430174000),
    ("rlmrf-14-5", 0.178944113000, 0.497286515500),
    ("rlmrf-14-9", 0.101714825000, 0.471965525500),
    ("rlmrf-19-5", 0.396053406000, 0.456500877000),
    ("rlmrf-23-6", 0.066165255000, 0.456500877000),
    ("rlmrf-24-2", 0.680836113000, 0.295387675000),
    ("rlmrf-29-9", 0.608526900000, 0.345720540500),
    ("rlmrf-30-2", 0.688812972500, 0.198152190000),
    ("rlmrf-32-14", 0.269489422000, 0.456500877000),
    ("rlmrf-8-7", 0.095211695500, 0.471965525500),
    ("rlmrf-10-7", 0.118651419500, 0.471965525500),
    ("rlmrf-12-1", 0.685907128000, 0.345720540500),
    ("rlmrf-19-4", 0.628160829000, 0.284288618500),
)

# Independently pinned mode, signed counts, and Fe_loading group means for all 22 rules:
# (id, mode, n_pos, n_neg, mean_fe_a, mean_fe_b)
EXPECTED_GROUP_STRUCTURE = (
    ("rlmrf-1-15", "neg_only", 0, 1, 0.870000000, 0.462857143),
    ("rlmrf-3-1", "pos_only", 2, 0, 0.540000000, 0.470294118),
    ("rlmrf-3-2", "neg_only", 0, 4, 0.472500000, 0.474375000),
    ("rlmrf-7-2", "pos_only", 2, 0, 0.540000000, 0.470294118),
    ("rlmrf-8-5", "neg_only", 0, 2, 0.415000000, 0.477647059),
    ("rlmrf-10-2", "pos_only", 1, 0, 0.220000000, 0.481428571),
    ("rlmrf-10-8", "neg_only", 0, 2, 0.415000000, 0.477647059),
    ("rlmrf-11-3", "neg_only", 0, 2, 0.415000000, 0.477647059),
    ("rlmrf-12-4", "neg_only", 0, 2, 0.415000000, 0.477647059),
    ("rlmrf-12-6", "neg_only", 0, 3, 0.250000000, 0.494545455),
    ("rlmrf-14-5", "neg_only", 0, 4, 0.237500000, 0.503750000),
    ("rlmrf-14-9", "neg_only", 0, 2, 0.415000000, 0.477647059),
    ("rlmrf-19-5", "neg_only", 0, 3, 0.653333333, 0.457878788),
    ("rlmrf-23-6", "neg_only", 0, 1, 0.870000000, 0.462857143),
    ("rlmrf-24-2", "pos_only", 3, 0, 0.460000000, 0.475454545),
    ("rlmrf-29-9", "neg_only", 0, 12, 0.595000000, 0.413750000),
    ("rlmrf-30-2", "bipolar", 2, 6, 0.260000000, 0.606666667),
    ("rlmrf-32-14", "neg_only", 0, 15, 0.443333333, 0.496190476),
    ("rlmrf-8-7", "neg_only", 0, 2, 0.275000000, 0.485882353),
    ("rlmrf-10-7", "neg_only", 0, 2, 0.310000000, 0.483823529),
    ("rlmrf-12-1", "pos_only", 2, 0, 0.620000000, 0.465588235),
    ("rlmrf-19-4", "pos_only", 6, 0, 0.663333333, 0.436333333),
)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _build_valid_primary_fixture(root: Path) -> dict[str, str]:
    """Build a schema-exact offline synthetic primary directory and return its root SHA-256 map."""
    y_sorted = sorted(Fraction(s[3]) for s in SAMPLES)
    med = (y_sorted[17] + y_sorted[18]) / 2

    data_rows = [
        {"CAS": cas, "SMILES": smi, "yield": y_s, "Fe_loading": fe_s, "pKa": pka_s}
        for _, cas, smi, y_s, fe_s, pka_s in SAMPLES
    ]
    data_rel = "agent/data/data.csv"
    _write_csv(root / data_rel, ["CAS", "SMILES", "yield", "Fe_loading", "pKa"], data_rows)

    shap_rel = "results/rule_selection_o1/o1_rules_SHAP_value/mean_shap_values.csv"
    _write_csv(
        root / shap_rel,
        ["Rule", "Mean_SHAP_Value"],
        [{"Rule": f"LOO_{r.fold}_Rule {r.rule_num}", "Mean_SHAP_Value": r.mean_shap} for r in RULES],
    )

    top20_rel = "results/rule_selection_o1/o1_rules_SHAP_value/top_20_shap_features.txt"
    top_map = {r.shap_rank: f"LOO_{r.fold}_Rule {r.rule_num}" for r in RULES if r.shap_rank is not None}
    top_lines = [top_map.get(rank, f"PLACEHOLDER_RANK_{rank}") for rank in range(1, 21)]
    (root / top20_rel).parent.mkdir(parents=True, exist_ok=True)
    (root / top20_rel).write_text("\n".join(top_lines) + "\n", encoding="utf-8")

    rules_by_fold: dict[int, list] = {}
    for r in RULES:
        rules_by_fold.setdefault(r.fold, []).append(r)

    for fold, fold_rules in rules_by_fold.items():
        fdir = root / f"results/LLM_pipeline_outputs/yield_o1/{fold}"
        tr_samples = [s for s in SAMPLES if s[0] != fold]
        te_samples = [s for s in SAMPLES if s[0] == fold]
        _write_csv(
            fdir / "train_set.csv",
            ["yield", "name", "SMILES", "yield_high_or_low_value"],
            [
                {"yield": y_s, "name": f"mod_{idx}", "SMILES": smi, "yield_high_or_low_value": str(Fraction(y_s) > med)}
                for idx, _, smi, y_s, _, _ in tr_samples
            ],
        )
        _write_csv(
            fdir / "test_set.csv",
            ["yield", "name", "SMILES", "yield_high_or_low_value"],
            [
                {"yield": y_s, "name": f"mod_{idx}", "SMILES": smi, "yield_high_or_low_value": str(Fraction(y_s) > med)}
                for idx, _, smi, y_s, _, _ in te_samples
            ],
        )
        cols = [f"Rule {r.rule_num}" for r in fold_rules] + ["Rule 99"]
        vecs = {
            f"Rule {r.rule_num}": {i: ("1" if i in r.pos_ids else ("-1" if i in r.neg_ids else "0")) for i in range(1, 37)}
            for r in fold_rules
        }
        vecs["Rule 99"] = {i: "0" for i in range(1, 37)}
        tr_mat = [{c: vecs[c][s[0]] for c in cols} for s in tr_samples]
        te_mat = [{c: vecs[c][s[0]] for c in cols} for s in te_samples]
        _write_csv(fdir / "best_train_matrix.csv", cols, tr_mat)
        _write_csv(fdir / "best_test_matrix.csv", cols, te_mat)
        sel_cols = [f"Rule {r.rule_num}" for r in fold_rules if r.in_selected] or ["Rule 99"]
        sel_mat = [{c: row[c] for c in sel_cols} for row in tr_mat]
        _write_csv(fdir / "best_selected_train_mtx.csv", sel_cols, sel_mat)

    return {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in (data_rel, shap_rel, top20_rel)}


class RlmrfBenchmarkTests(unittest.TestCase):
    def _assert_matches_reference(self, report: dict) -> None:
        ds = report["dataset"]
        self.assertEqual((ds["n_samples"], ds["n_high"], ds["n_low"]), (36, 18, 18))
        self.assertAlmostEqual(ds["median_yield"], 0.4262771415, places=10)
        self.assertAlmostEqual(ds["mean_yield"], 0.383123839722, places=9)
        self.assertAlmostEqual(ds["mean_fe_loading"], 0.474166666667, places=9)
        self.assertAlmostEqual(ds["fe_yield_pearson_r"], 0.519519128, places=6)

        rows = report["rules"]
        self.assertEqual(len(rows), len(EXPECTED_RULES))
        for row, exp, exp_meta, exp_med, exp_grp in zip(
            rows, EXPECTED_RULES, EXPECTED_SHAP_METADATA, EXPECTED_GROUP_MEDIANS, EXPECTED_GROUP_STRUCTURE
        ):
            (
                rid, pos_ids, neg_ids, n_in, n_corr, in_sel, mean_a, mean_b, u_mwu,
                p_fish, p_mwu, welch_t, welch_df, p_welch, hm, bm, hf, bf, hw, bw, fe_diff, dcat, dtag,
            ) = exp
            m_id, m_fold, m_rnum, m_rank, m_shap_s, m_held, m_held_enc = exp_meta
            med_id, med_a, med_b = exp_med
            g_id, g_mode, g_n_pos, g_n_neg, g_mean_fe_a, g_mean_fe_b = exp_grp
            self.assertEqual(row["id"], rid)
            self.assertEqual(row["id"], m_id)
            self.assertEqual(row["id"], med_id)
            self.assertEqual(row["id"], g_id)
            self.assertEqual(row["mode"], g_mode)
            self.assertEqual(row["fold"], m_fold)
            self.assertEqual(row["rule_num"], m_rnum)
            self.assertEqual(row["shap_rank"], m_rank)
            self.assertAlmostEqual(row["mean_shap"], float(m_shap_s), places=15)
            self.assertEqual(row["held_out_sample"], m_held)
            self.assertEqual(row["held_out_enc"], m_held_enc)
            self.assertEqual(tuple(row["pos_ids"]), pos_ids)
            self.assertEqual(tuple(row["neg_ids"]), neg_ids)
            self.assertEqual(row["n_pos"], g_n_pos)
            self.assertEqual(row["n_neg"], g_n_neg)
            self.assertEqual(row["n_in"], n_in)
            self.assertEqual(row["n_out"], 36 - n_in)
            self.assertEqual(row["n_correct"], n_corr)
            self.assertAlmostEqual(row["accuracy"], n_corr / n_in, places=12)
            self.assertEqual(row["in_selected_mtx"], in_sel)
            self.assertAlmostEqual(row["mean_a"], mean_a, places=9)
            self.assertAlmostEqual(row["median_a"], med_a, places=9)
            self.assertAlmostEqual(row["mean_b"], mean_b, places=9)
            self.assertAlmostEqual(row["median_b"], med_b, places=9)
            self.assertAlmostEqual(row["delta_mean"], mean_a - mean_b, places=9)
            self.assertAlmostEqual(row["mean_fe_a"], g_mean_fe_a, places=9)
            self.assertAlmostEqual(row["mean_fe_b"], g_mean_fe_b, places=9)
            self.assertEqual(row["u_mwu"], u_mwu)
            self.assertEqual(row["p_fisher_exact"], p_fish)
            self.assertEqual(row["p_mwu_exact"], p_mwu)
            self.assertLessEqual(abs(row["p_fisher"] - float(Fraction(row["p_fisher_exact"]))), 1e-15)
            self.assertLessEqual(abs(row["p_mwu"] - float(Fraction(row["p_mwu_exact"]))), 1e-15)
            self.assertEqual(row["sparse_le3"], row["n_in"] <= 3)
            if p_welch is None:
                self.assertIsNone(row["welch_t"])
                self.assertIsNone(row["welch_df"])
                self.assertIsNone(row["p_welch"])
            else:
                self.assertAlmostEqual(row["welch_t"], welch_t, delta=max(1e-10, abs(welch_t) * 1e-9))
                self.assertAlmostEqual(row["welch_df"], welch_df, delta=max(1e-10, abs(welch_df) * 1e-9))
                self.assertAlmostEqual(row["p_welch"], p_welch, delta=max(1e-10, abs(p_welch) * 1e-8))
            self.assertAlmostEqual(row["p_holm_mwu"], hm, places=9)
            self.assertAlmostEqual(row["q_bh_mwu"], bm, places=9)
            self.assertAlmostEqual(row["p_holm_fisher"], hf, places=9)
            self.assertAlmostEqual(row["q_bh_fisher"], bf, places=9)
            self.assertAlmostEqual(row["p_holm_welch"], hw, delta=max(1e-10, abs(hw) * 1e-8))
            self.assertAlmostEqual(row["q_bh_welch"], bw, delta=max(1e-10, abs(bw) * 1e-8))
            self.assertAlmostEqual(row["fe_diff"], fe_diff, places=6)
            self.assertEqual(row["defect_category"], dcat)
            self.assertEqual(row["defect_tag"], dtag)

    def test_independent_pinned_digests_samples_and_shap_metadata(self):
        self.assertEqual(mod.REPO_COMMIT, EXPECTED_REPO_COMMIT)
        self.assertEqual(mod.PRIMARY_SHA256, EXPECTED_PRIMARY_SHA256)
        self.assertEqual(len(SAMPLES), 36)
        canon = "\n".join(f"{idx}\t{cas}\t{smi}\t{y_s}\t{fe_s}\t{pka_s}" for idx, cas, smi, y_s, fe_s, pka_s in SAMPLES)
        self.assertEqual(hashlib.sha256(canon.encode("utf-8")).hexdigest(), EXPECTED_SAMPLES_SHA256)

        self.assertEqual(len(RULES), len(EXPECTED_SHAP_METADATA))
        for spec, (rid, fold, rnum, rank, shap_s, held, _) in zip(RULES, EXPECTED_SHAP_METADATA):
            self.assertEqual(
                (spec.rule_id, spec.fold, spec.rule_num, spec.shap_rank, spec.mean_shap, spec.held_out),
                (rid, fold, rnum, rank, shap_s, held),
            )

    def test_conjectures_alignment_all_22_rules(self):
        data = json.loads((ROOT / "conjectures.json").read_text(encoding="utf-8"))
        rlmrf = [c for c in data["collections"] if c["id"] == "rlmrf"]
        self.assertEqual(len(rlmrf), 1)
        entries = rlmrf[0]["entries"]
        self.assertEqual(len(entries), 22)
        self.assertEqual([r.rule_id for r in RULES], [f"rlmrf-{e['key']}" for e in entries])
        self.assertEqual([r.locator for r in RULES], [e["locator"] for e in entries])
        self.assertEqual(len(SAMPLES), 36)

    def test_exact_statistical_primitives_welch_and_formatting(self):
        self.assertEqual(fisher_exact_2x2(2, 0, 2, 4), Fraction(3, 7))
        self.assertEqual(fisher_exact_2x2(2, 0, 16, 18), Fraction(17, 35))
        u, p = exact_mwu_two_sided([Fraction(1), Fraction(2)], [Fraction(3), Fraction(4), Fraction(5)])
        self.assertEqual((u, p), (Fraction(0), Fraction(1, 5)))
        u_tie, p_tie = exact_mwu_two_sided([Fraction(1), Fraction(2)], [Fraction(2), Fraction(3)])
        self.assertEqual((u_tie, p_tie), (Fraction(1, 2), Fraction(2, 3)))
        self.assertEqual(welch_ttest([0.1], [0.2, 0.3]), (None, None, None))
        with self.assertRaises(ValueError):
            welch_ttest([0.5, 0.5], [0.5, 0.5])
        with self.assertRaises(ValueError):
            welch_ttest([0.0, 0.0], [1.0, 1.0])
        with self.assertRaisesRegex(ValueError, "zero variance in both groups"):
            welch_ttest([0.1] * 3, [0.2] * 3)
        with self.assertRaisesRegex(ValueError, "zero variance in both groups"):
            welch_ttest([0.1] * 3, [0.1] * 3)

        self.assertEqual(_fmt_p(None), "N/A")
        self.assertEqual(_fmt_p(1.98203699688e-06), "1.98e-6")
        self.assertEqual(_fmt_p(1.11091283242e-07), "1.11e-7")
        self.assertEqual(_fmt_p(3.04793843794e-05), "3.05e-5")
        self.assertEqual(_fmt_p(0.00480136721326), "0.0048")

        raw = [0.01, 0.04, 0.03, 0.20]
        h, b = holm_adjust(raw), bh_adjust(raw)
        self.assertAlmostEqual(h[0], 0.04)
        self.assertAlmostEqual(h[2], 0.09)
        self.assertAlmostEqual(h[1], 0.09)
        self.assertAlmostEqual(b[0], 0.04)
        self.assertAlmostEqual(b[2], 0.05333333333333334)
        self.assertAlmostEqual(b[1], 0.05333333333333334)
        for p0, qb, ph in zip(raw, b, h):
            self.assertLessEqual(p0, qb + 1e-15)
            self.assertLessEqual(qb, ph + 1e-15)
            self.assertLessEqual(ph, 1.0)

    def test_all_22_rules_and_summary_match_reference(self):
        rep = evaluate_benchmark()
        self._assert_matches_reference(rep)
        s = rep["summary"]
        self.assertEqual(s["n_rules"], 22)
        self.assertEqual((s["raw_fisher_lt_005"], s["holm_fisher_lt_005"], s["bh_fisher_lt_005"]), (0, 0, 0))
        self.assertEqual((s["raw_mwu_lt_005"], s["holm_mwu_lt_005"], s["bh_mwu_lt_005"]), (2, 0, 0))
        self.assertEqual((s["raw_welch_lt_005"], s["holm_welch_lt_005"], s["bh_welch_lt_005"]), (7, 5, 6))
        self.assertEqual(s["sparse_le3_count"], 16)
        self.assertEqual(s["sparse_le4_count"], 18)
        self.assertEqual(s["singleton_count"], 3)
        self.assertEqual(s["distinct_vectors"], 16)
        self.assertEqual(
            s["duplicate_groups"],
            [
                ["rlmrf-1-15", "rlmrf-23-6"],
                ["rlmrf-3-1", "rlmrf-7-2"],
                ["rlmrf-8-5", "rlmrf-10-8", "rlmrf-11-3", "rlmrf-12-4", "rlmrf-14-9"],
            ],
        )
        self.assertEqual(s["in_dataset_code_defect_count"], 7)
        self.assertEqual(s["chem_classification_scope_count"], 1)
        self.assertEqual(s["example_defect_count"], 1)
        self.assertEqual(s["documented_scope_limitation_count"], 4)
        self.assertEqual(
            s["defect_categories"]["in_dataset_code_defect"],
            ["rlmrf-3-1", "rlmrf-3-2", "rlmrf-7-2", "rlmrf-23-6", "rlmrf-29-9", "rlmrf-30-2", "rlmrf-32-14"],
        )
        self.assertEqual(s["defect_categories"]["chem_classification_scope"], ["rlmrf-24-2"])
        self.assertEqual(s["defect_categories"]["example_defect"], ["rlmrf-10-2"])
        self.assertEqual(
            s["defect_categories"]["scope_limitation"],
            ["rlmrf-10-8", "rlmrf-12-6", "rlmrf-14-9", "rlmrf-19-4"],
        )
        self.assertEqual(s["held_out_zero_count"], 20)
        self.assertEqual(s["held_out_wrong_count"], 1)
        self.assertEqual(s["missing_from_selected_count"], 8)
        self.assertEqual(s["conflicted_molecules"], [2, 5, 9, 13, 16, 17, 22, 23])
        self.assertEqual(s["opposite_sign_pairs_all"], 16)
        self.assertEqual(s["opposite_sign_pairs_non_tautology"], 4)
        self.assertEqual(len(s["text_contradictions"]), 4)
        self.assertEqual(
            [(c["topic"], c["group_a"], c["group_b"]) for c in s["text_contradictions"]],
            [
                ("para-OH direction", ["rlmrf-3-2"], ["rlmrf-10-2"]),
                ("para-NH2 electronic class", ["rlmrf-3-1", "rlmrf-24-2", "rlmrf-30-2"], ["rlmrf-3-2", "rlmrf-10-2", "rlmrf-29-9"]),
                ("short-chain aliphatic thiol", ["rlmrf-19-5"], ["rlmrf-23-6"]),
                ("ring-bound EWG direction", ["rlmrf-3-1", "rlmrf-24-2", "rlmrf-30-2"], ["rlmrf-10-8"]),
            ],
        )
        ewg_note = s["text_contradictions"][3]["note"]
        self.assertIn("yield_o1/3/best_rules.txt L5-14", ewg_note)
        self.assertIn("4-formylbenzoic acid #21 as a counterexample", ewg_note)
        self.assertIn("yield_o1/24/best_rules.txt L20-22, explicitly excluding aldehydes", ewg_note)
        self.assertNotIn("3-1/24-2 (explicitly excluding aldehydes)", ewg_note)

        # Verify rlmrf-23-6 defect note cites modifier #19 (and not #18) and rlmrf-3-2 cites L82.
        by_id = {r["id"]: r for r in rep["rules"]}
        r23_6 = by_id["rlmrf-23-6"]
        self.assertIn("#19", r23_6["defect_note"])
        self.assertNotIn("#18", r23_6["defect_note"])
        r3_2 = by_id["rlmrf-3-2"]
        self.assertIn("L82", r3_2["defect_note"])

        # Verify rlmrf-12-6 scope finding, hydroxyl/amino 5-molecule expansion (#10, #31, #33, #35, #36),
        # and broader polar-group 6-molecule sensitivity (+#29 4-oxoheptanedioic acid).
        r12_6 = by_id["rlmrf-12-6"]
        self.assertEqual(r12_6["defect_category"], "scope_limitation")
        self.assertEqual(r12_6["defect_tag"], "six_ch2_chain_narrowing")
        self.assertNotIn(10, r12_6["neg_ids"])
        self.assertNotIn(29, r12_6["neg_ids"])
        self.assertNotIn(35, r12_6["neg_ids"])
        for token in (
            "#10", "#35", "4/5", "0.295393", "26/77", "100525/188496",
            "#29", "4-oxoheptanedioic acid", "5/6", "0.253706", "11/62", "26366/121737",
        ):
            self.assertIn(token, r12_6["defect_note"])
        y_frac = [Fraction(row[3]) for row in SAMPLES]
        s_y = sorted(y_frac)
        med = (s_y[17] + s_y[18]) / 2
        is_high = [y > med for y in y_frac]

        # Verify R9 chemistry/code-mechanism clarifications in defect notes.
        r24_2 = by_id["rlmrf-24-2"]
        self.assertIn("protonation", r24_2["defect_note"])
        self.assertIn("Fe3+ coordination", r24_2["defect_note"])
        r29_9 = by_id["rlmrf-29-9"]
        self.assertIn("propionic-acid side chain", r29_9["defect_note"])
        r30_2 = by_id["rlmrf-30-2"]
        self.assertIn("Two distinct failure mechanisms", r30_2["defect_note"])
        self.assertIn("yield_o1/30/best_rule_code.txt", r30_2["defect_note"])
        self.assertIn("benzoic-acid core check (L135)", r30_2["defect_note"])
        self.assertIn("para-substitution check (L139-140)", r30_2["defect_note"])
        self.assertIn("negative default (L145-146)", r30_2["defect_note"])
        self.assertIn("Archived encoding: 6/8 (75.0%)", r30_2["defect_note"])
        self.assertIn("retrospective nitro-only repair changes #22 to +1 while leaving #18 as -1 -> 7/8 (87.5%)", r30_2["defect_note"])
        self.assertIn("retrospective nitro + exclude fused anhydride #18 -> 7/7 (100%)", r30_2["defect_note"])
        r32_14 = by_id["rlmrf-32-14"]
        self.assertIn("globally overinclusive", r32_14["defect_note"])
        self.assertIn("3-(4-hydroxyphenyl)propanoic acid", r32_14["defect_note"])
        self.assertIn("genuine phenolic -OH", r32_14["defect_note"])

        sens = s["rlmrf_12_6_sensitivity"]
        for key, sample_ids, exp_acc, exp_mean_a, exp_mean_b, exp_fish, exp_u, exp_mwu in (
            ("archived_six_ch2", (31, 33, 36), (3, 3), 0.182311016, 0.401379550970, Fraction(8, 35), Fraction(28), Fraction(173, 714)),
            ("hydroxyl_amino_6plus_chain", (10, 31, 33, 35, 36), (4, 5), 0.2953927102, 0.397274021903, Fraction(26, 77), Fraction(63), Fraction(100525, 188496)),
            ("broader_polar_6plus_chain", (10, 29, 31, 33, 35, 36), (5, 6), 0.253705838, 0.409007440067, Fraction(11, 62), Fraction(60), Fraction(26366, 121737)),
        ):
            rec = sens[key]
            exp_idx = tuple(i - 1 for i in sample_ids)
            rem_idx = tuple(i for i in range(36) if i not in exp_idx)
            a_hi = sum(is_high[i] for i in exp_idx)
            b_hi = sum(is_high[i] for i in rem_idx)
            self.assertEqual((len(exp_idx) - a_hi, len(exp_idx)), exp_acc)
            self.assertAlmostEqual(sum(float(y_frac[i]) for i in exp_idx) / len(exp_idx), exp_mean_a, places=9)
            self.assertAlmostEqual(sum(float(y_frac[i]) for i in rem_idx) / len(rem_idx), exp_mean_b, places=9)
            self.assertEqual(fisher_exact_2x2(a_hi, len(exp_idx) - a_hi, b_hi, len(rem_idx) - b_hi), exp_fish)
            u_calc, p_calc = exact_mwu_two_sided([y_frac[i] for i in exp_idx], [y_frac[i] for i in rem_idx])
            self.assertEqual((u_calc, p_calc), (exp_u, exp_mwu))

            self.assertEqual(tuple(rec["sample_ids"]), sample_ids)
            self.assertEqual((rec["n_correct"], rec["n_in"]), exp_acc)
            self.assertEqual(rec["accuracy"], exp_acc[0] / exp_acc[1])
            self.assertAlmostEqual(rec["mean_a"], exp_mean_a, places=9)
            self.assertAlmostEqual(rec["mean_b"], exp_mean_b, places=9)
            self.assertEqual(rec["p_fisher_exact"], str(exp_fish))
            self.assertEqual(rec["p_mwu_exact"], str(exp_mwu))
            self.assertEqual(rec["u_mwu"], float(exp_u))
            self.assertLessEqual(abs(rec["p_fisher"] - float(exp_fish)), 1e-15)
            self.assertLessEqual(abs(rec["p_mwu"] - float(exp_mwu)), 1e-15)

    def test_published_json_markdown_table_matches_evaluate_benchmark(self):
        contrib_path = ROOT / "contributions" / "rlmrf-1-15" / "rlmrf-22-rules-unified-benchmark.json"
        payload = json.loads(contrib_path.read_text(encoding="utf-8"))
        artifact = payload["draft"]["artifact"]
        table_lines = [ln for ln in artifact.splitlines() if ln.startswith("| `rlmrf-")]
        rep = evaluate_benchmark()
        self.assertEqual(len(table_lines), len(rep["rules"]))

        cat_prefix = {
            "in_dataset_code_defect": "code",
            "chem_classification_scope": "chem_scope",
            "example_defect": "example",
            "scope_limitation": "scope",
        }
        for line, r in zip(table_lines, rep["rules"]):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            self.assertEqual(len(cells), 13)
            m_line = re.search(r"L\d+$", r["locator"])
            self.assertIsNotNone(m_line)
            exp_line = m_line.group(0)
            exp_shap = "—" if r["shap_rank"] is None else str(r["shap_rank"])
            exp_cat = "`none`" if r["defect_category"] == "none" else f"`{cat_prefix[r['defect_category']]}:{r['defect_tag']}`"

            self.assertEqual(cells[0], f"`{r['id']}`")
            self.assertEqual(cells[1], exp_line)
            self.assertEqual(cells[2], exp_shap)
            self.assertEqual(cells[3], str(r["n_in"]))
            self.assertEqual(cells[4], f"{r['n_correct']}/{r['n_in']}")
            self.assertEqual(cells[5], f"{r['mean_a']:.3f}/{r['mean_b']:.3f}")
            self.assertEqual(cells[6], f"{r['fe_diff']:+.3f}")
            self.assertIn(
                cells[7],
                (f"{r['p_fisher']:.4f}", f"{r['p_fisher']:.4f} (`{r['p_fisher_exact']}`)"),
                f"{r['id']} Fisher cell {cells[7]!r}",
            )
            self.assertIn(
                cells[8],
                (f"{r['p_mwu']:.4f}", f"{r['p_mwu']:.4f} (`{r['p_mwu_exact']}`)"),
                f"{r['id']} MWU cell {cells[8]!r}",
            )
            self.assertEqual(cells[9], _fmt_p(r["p_welch"]))
            self.assertEqual(cells[10], f"{r['p_holm_mwu']:.4f}")
            self.assertEqual(cells[11], f"{r['q_bh_mwu']:.4f}")
            self.assertEqual(cells[12], exp_cat)

        # Verify contribution JSON narrative counts, R1 runtime scope clarity, R2 3-1 vs 24-2
        # aldehyde distinction, 3-2 L82 citation, 23-6 #19, and 12-6 exact/sensitivity numbers.
        summary_text = payload["draft"]["summary"]
        evidence_text = "\n".join(payload["draft"]["evidence"])
        full_text = summary_text + "\n" + artifact + "\n" + evidence_text
        self.assertNotIn("authenticates", full_text.lower())
        self.assertNotIn("inspected statically", full_text.lower())
        self.assertIn("unaudited rule columns", artifact)
        self.assertIn(
            "`best_rules.txt` and `best_rule_code.txt` were manually inspected during "
            "preparation and remain outside `--data` runtime verification "
            "(which reads 73 files: 3 SHA-256-pinned root files + 70 fold CSVs).",
            artifact,
        )
        self.assertIn(
            "best_rules.txt and best_rule_code.txt were manually inspected during "
            "preparation and remain outside --data runtime verification, "
            "which reads 73 files: 3 SHA-256-pinned root files + 70 fold CSVs",
            evidence_text,
        )
        self.assertIn("16 distinct vectors", summary_text)
        self.assertIn("16 distinct vectors", artifact)
        self.assertIn("16 distinct vectors", evidence_text)
        # Explicit structured narrative count checks (catches 20/22 and 0/22 mutations).
        self.assertIn(
            "0/22 survive exploratory Holm/BH<0.05 on both exact tests "
            "(Fisher: 0/22 raw/Holm/BH; MWU: 2/22 raw, 0/22 Holm/BH; Welch [singleton p=1]: 7/22 raw, 5/22 Holm, 6/22 BH)",
            summary_text,
        )
        self.assertIn(
            "On the **two exact tests**, **`0/22` survive Holm or BH `< 0.05`**: "
            "Exact Fisher gives `0/22` raw (`min = 8/77 = 0.1039`), `0/22` Holm, `0/22` BH (`min q = 0.6679`); "
            "Exact MWU gives `2/22` raw (`24-2`: `83/3570 = 0.0232`; `12-1`: `4/105 = 0.0381`), "
            "`0/22` Holm (`min = 0.5115`), `0/22` BH (`min q = 0.2794`).",
            artifact,
        )
        self.assertIn("In `20/22` rules, the held-out modifier encodes to `0`", artifact)
        self.assertIn("20/22 held-out enc=0", evidence_text)
        # Live correspondence between evaluate_benchmark() and contribution JSON for
        # selection absence count (8/22), dataset median yield (0.4262771415), and
        # dataset-level Fe-yield Pearson r (0.519519).
        ds = rep["dataset"]
        s = rep["summary"]
        self.assertIn(
            f"Separately, `{s['missing_from_selected_count']}/{s['n_rules']}` rules",
            artifact,
        )
        self.assertIn(
            f"Exact {ds['n_samples']}-modifier median yield is `{ds['median_yield']:.10f}` "
            f"(`{ds['n_high']} High / {ds['n_low']} Low`)",
            artifact,
        )
        fe_r_str = f"{ds['fe_yield_pearson_r']:.6f}"
        self.assertIn(
            f"Continuous `Fe_loading` correlates with yield at Pearson `r = {fe_r_str}` "
            f"(`mean Fe = {ds['mean_fe_loading']:.3f}`).",
            artifact,
        )
        self.assertIn(
            f"Across all {ds['n_samples']} modifiers, the dataset-level Pearson correlation between "
            f"`Fe_loading` and observed `yield` is `r = {fe_r_str}` "
            "(a dataset-level covariate–yield correlation, not a rule–Fe correlation).",
            artifact,
        )
        self.assertIn(
            "rule-level group-mean `Fe_diff` (`mean Fe_loading` of matched vs unmatched modifiers)",
            artifact,
        )
        self.assertIn(
            "higher group-mean `Fe_loading` than unmatched modifiers "
            "(a group-mean comparison rather than every matched modifier being individually high-Fe)",
            artifact,
        )
        self.assertIn(f"r(Fe,yield)={fe_r_str}.", evidence_text)
        # Explicit prior-work credits (contributions/rlmrf-30-2/ AND audits/rlmrf-iron/) and R9/R10 chemistry fixes.
        for token in (
            "contributions/rlmrf-30-2/smarts-miscoding-shap-and-leakage-audit.json",
            "audits/rlmrf-iron/refit/catalog-22.csv",
            "audits/rlmrf-iron/refit-section.md",
            "L104–126",
            "audits/rlmrf-iron/s8-review.md",
            "L86–91",
            "**independently reproduces**",
            "this contribution **adds**",
            "3-(4-hydroxyphenyl)propanoic acid",
            "C1=CC(=CC=C1CCC(=O)O)O",
            "genuine phenolic `-OH`",
            "propionic-acid side chain",
            "amine protonation / Fe³⁺ coordination",
            "two distinct failure mechanisms",
            "`yield_o1/30/best_rule_code.txt` L9, L135, L139–140, L145–146",
            "benzoic-acid core check (`30/best_rule_code.txt` L135) and para-substitution check (`L139–140`)",
            "negative default (`L145–146`)",
            "**archived encoding** gives `6/8` (`75.0%`)",
            "**retrospective nitro-only repair** changes `#22` to `+1` while leaving `#18` as `-1`, giving `7/8` (`87.5%`)",
            "**retrospective nitro + exclude fused anhydride `#18`** gives `7/7` (`100%`)",
        ):
            self.assertIn(token, artifact)
        self.assertNotIn("`32-14` hits `#32` via a `-COOH` tautology", artifact)
        self.assertIn("`173/714`", artifact)
        self.assertIn(
            "`3-1` (`yield_o1/3/best_rules.txt` L5–14, listing 4-formylbenzoic acid `#21` as a counterexample)",
            artifact,
        )
        self.assertIn(
            "`24-2` (`yield_o1/24/best_rules.txt` L20–22, explicitly excluding aldehydes)",
            artifact,
        )
        self.assertIn("`yield_o1/3/best_rule_code.txt` L82", artifact)
        self.assertIn("erasing `+1` (`#19`)", artifact)
        for token in (
            "hydroxyl/amino", "4/5", "0.295393", "26/77", "100525/188496",
            "broader polar-group", "#29", "4-oxoheptanedioic acid", "5/6", "0.253706", "11/62", "26366/121737",
            "Fold 29 Rule 15", "L87–90",
        ):
            self.assertIn(token, artifact)

    def test_cli_json_matches_reference_and_table_is_dynamic(self):
        script = str(ROOT / "tools" / "rlmrf_benchmark.py")
        p_json = subprocess.run(
            [sys.executable, "-I", "-O", script, "--json"],
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        parsed = json.loads(p_json.stdout)
        self._assert_matches_reference(parsed)

        p_txt = subprocess.run(
            [sys.executable, "-I", "-O", script],
            capture_output=True, text=True, encoding="utf-8", check=True,
        )
        self.assertIn("RLMRF 22-Rule Unified Benchmark", p_txt.stdout)
        self.assertIn("1.98e-6", p_txt.stdout)
        self.assertIn("1.11e-7", p_txt.stdout)
        self.assertIn("1.19e-7", p_txt.stdout)
        self.assertIn("3.05e-5", p_txt.stdout)
        self.assertNotIn(" 0.0000 ", p_txt.stdout)
        self.assertIn("code_defects=7/22 (+chem_scope=1, +example=1, +doc_scope=4)", p_txt.stdout)
        self.assertIn("Fisher(raw/Holm/BH<0.05)=0/0/0", p_txt.stdout)
        self.assertIn("MWU(raw/Holm/BH<0.05)=2/0/0", p_txt.stdout)
        self.assertIn("Welch[singleton p=1](raw/Holm/BH<0.05)=7/5/6", p_txt.stdout)

        # Prove CLI summary line is computed dynamically rather than hardcoded.
        mutated = evaluate_benchmark()
        mutated["summary"]["holm_mwu_lt_005"] = 3
        mutated["summary"]["bh_mwu_lt_005"] = 4
        self.assertIn("MWU(raw/Holm/BH<0.05)=2/3/4", _format_table(mutated))

    def test_verify_primary_dir_isolated_root_and_primary_corruptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "valid"
            hashes = _build_valid_primary_fixture(base)

            def copy_fixture(name: str) -> Path:
                dst = Path(tmp) / name
                shutil.copytree(base, dst)
                return dst

            # 1. Missing root file from an otherwise complete valid 73-file fixture
            d_miss = copy_fixture("r0_missing_root")
            (d_miss / "agent/data/data.csv").unlink()
            with patch.dict(mod.PRIMARY_SHA256, hashes, clear=True):
                with self.assertRaisesRegex(ValueError, r"Primary file missing or SHA-256 mismatch: agent/data/data\.csv"):
                    verify_primary_dir(d_miss)

            # 2. Root SHA-256 tamper (1-byte tamper in data.csv WITHOUT updating expected hash)
            d_sha = copy_fixture("r1_sha_tamper")
            data_path = d_sha / "agent/data/data.csv"
            raw_bytes = data_path.read_bytes()
            tampered_byte = b"3" if raw_bytes[-2:-1] == b"2" else b"2"
            data_path.write_bytes(raw_bytes[:-2] + tampered_byte + raw_bytes[-1:])
            with patch.dict(mod.PRIMARY_SHA256, hashes, clear=True):
                with self.assertRaisesRegex(ValueError, r"SHA-256 mismatch: agent/data/data\.csv"):
                    verify_primary_dir(d_sha)

            # 3. Primary SHAP metadata mismatch (mutate 1 SHAP value AND update fixture digest)
            d_shap = copy_fixture("r2_shap_mismatch")
            shap_rel = "results/rule_selection_o1/o1_rules_SHAP_value/mean_shap_values.csv"
            shap_path = d_shap / shap_rel
            shap_lines = shap_path.read_text(encoding="utf-8").splitlines()
            shap_lines[1] = "LOO_1_Rule 15,0.099999"
            shap_path.write_text("\n".join(shap_lines) + "\n", encoding="utf-8")
            shap_hashes = dict(hashes)
            shap_hashes[shap_rel] = hashlib.sha256(shap_path.read_bytes()).hexdigest()
            with patch.dict(mod.PRIMARY_SHA256, shap_hashes, clear=True):
                with self.assertRaisesRegex(ValueError, r"SHAP metadata mismatch for rlmrf-1-15"):
                    verify_primary_dir(d_shap)

            # 4. Primary sample-field mismatch (mutate 1 pKa and 1 Fe_loading in data.csv AND update fixture digest)
            for cname, row_idx, field_name, bad_val in (
                ("r3_pka_mismatch", 1, "pKa", "9.9"),
                ("r3_fe_mismatch", 2, "Fe_loading", "0.99"),
            ):
                d_field = copy_fixture(cname)
                data_rel = "agent/data/data.csv"
                dp = d_field / data_rel
                with dp.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    fieldnames = list(reader.fieldnames or [])
                    drows = list(reader)
                drows[row_idx - 1][field_name] = bad_val
                _write_csv(dp, fieldnames, drows)
                field_hashes = dict(hashes)
                field_hashes[data_rel] = hashlib.sha256(dp.read_bytes()).hexdigest()
                with patch.dict(mod.PRIMARY_SHA256, field_hashes, clear=True):
                    with self.assertRaisesRegex(ValueError, rf"Sample #{row_idx} mismatch in data\.csv"):
                        verify_primary_dir(d_field)

    def test_verify_primary_dir_valid_fixture_and_all_corruption_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "valid"
            hashes = _build_valid_primary_fixture(base)

            def copy_fixture(name: str) -> Path:
                dst = Path(tmp) / name
                shutil.copytree(base, dst)
                return dst

            with patch.dict(mod.PRIMARY_SHA256, hashes, clear=True):
                res = verify_primary_dir(base)
                self.assertEqual(res["status"], "ok")
                self.assertEqual(res["sha256_verified_root_files"], 3)
                self.assertEqual(res["semantic_verified_fold_files"], 70)
                self.assertEqual(res["verified_files"], 73)
                self.assertEqual(res["verified_rules"], 22)
                self.assertIn("unaudited rule columns are not hash-pinned", res["verification_scope"])
                self.assertIn(
                    "best_rules.txt and best_rule_code.txt were manually inspected during preparation "
                    "and remain outside --data runtime verification (which reads 73 files: "
                    "3 SHA-256-pinned root files + 70 fold CSVs).",
                    res["verification_scope"],
                )
                self.assertNotIn("inspected statically", res["verification_scope"].lower())
                self.assertNotIn("authenticates", res["verification_scope"].lower())

                # 1. Truncated 10-row train CSVs
                d1 = copy_fixture("c1_trunc_train")
                f1 = d1 / "results/LLM_pipeline_outputs/yield_o1/1"
                for fname in ("train_set.csv", "best_train_matrix.csv", "best_selected_train_mtx.csv"):
                    lines = (f1 / fname).read_text(encoding="utf-8").splitlines()
                    (f1 / fname).write_text("\n".join(lines[:11]) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Fold 1 expected 35 train / 1 test rows, got 10/1"):
                    verify_primary_dir(d1)

                # 2. Duplicated molecule in train_set.csv (still 35 rows)
                d2 = copy_fixture("c2_dup_mol")
                f2 = d2 / "results/LLM_pipeline_outputs/yield_o1/1/train_set.csv"
                lines = f2.read_text(encoding="utf-8").splitlines()
                lines[2] = lines[1]
                f2.write_text("\n".join(lines) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Fold 1 SMILES membership invalid"):
                    verify_primary_dir(d2)

                # 3. 2-row test CSVs
                d3 = copy_fixture("c3_two_row_test")
                f3 = d3 / "results/LLM_pipeline_outputs/yield_o1/1"
                for fname in ("test_set.csv", "best_test_matrix.csv"):
                    lines = (f3 / fname).read_text(encoding="utf-8").splitlines()
                    (f3 / fname).write_text("\n".join(lines + [lines[1]]) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Fold 1 expected 35 train / 1 test rows, got 35/2"):
                    verify_primary_dir(d3)

                # 4. Fractional positive encoding '0.9' in audited column
                d4 = copy_fixture("c4_frac_pos")
                f4 = d4 / "results/LLM_pipeline_outputs/yield_o1/1/best_train_matrix.csv"
                lines = f4.read_text(encoding="utf-8").splitlines()
                lines[1] = lines[1].replace("0", "0.9", 1)
                f4.write_text("\n".join(lines) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Non-ternary encoding '0\.9' at fold 1 best_train_matrix\.csv row 1 Rule 15"):
                    verify_primary_dir(d4)

                # 5. Fractional negative encoding '-1.8' in audited column
                d5 = copy_fixture("c5_frac_neg")
                f5 = d5 / "results/LLM_pipeline_outputs/yield_o1/1/best_train_matrix.csv"
                txt = f5.read_text(encoding="utf-8")
                f5.write_text(txt.replace("-1", "-1.8", 1), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Non-ternary encoding '-1\.8' at fold 1 best_train_matrix\.csv row 10 Rule 15"):
                    verify_primary_dir(d5)

                # 6. Unrelated-column non-ternary encoding (inject '0.9' into non-audited 'Rule 99')
                d_unrel = copy_fixture("c6_unrelated_non_ternary")
                f_unrel = d_unrel / "results/LLM_pipeline_outputs/yield_o1/3/best_train_matrix.csv"
                with f_unrel.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    cols = list(reader.fieldnames or [])
                    mrows = list(reader)
                mrows[0]["Rule 99"] = "0.9"
                _write_csv(f_unrel, cols, mrows)
                with self.assertRaisesRegex(ValueError, r"Non-ternary encoding '0\.9' at fold 3 best_train_matrix\.csv row 1 Rule 99"):
                    verify_primary_dir(d_unrel)

                # 7. Selected-matrix membership mismatch (remove an in-selected column; add an out-of-selected column)
                d_sel_rm = copy_fixture("c7_sel_remove_col")
                f_sel_rm = d_sel_rm / "results/LLM_pipeline_outputs/yield_o1/3/best_selected_train_mtx.csv"
                with f_sel_rm.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    srows = [{"Rule 1": row["Rule 1"]} for row in reader]
                _write_csv(f_sel_rm, ["Rule 1"], srows)
                with self.assertRaisesRegex(ValueError, r"Selected-matrix membership mismatch for rlmrf-3-2"):
                    verify_primary_dir(d_sel_rm)

                d_sel_add = copy_fixture("c7_sel_add_col")
                f_tr1 = d_sel_add / "results/LLM_pipeline_outputs/yield_o1/1/best_train_matrix.csv"
                f_sel1 = d_sel_add / "results/LLM_pipeline_outputs/yield_o1/1/best_selected_train_mtx.csv"
                with f_tr1.open(encoding="utf-8", newline="") as f:
                    reader = csv.DictReader(f)
                    tr1_cols = list(reader.fieldnames or [])
                    tr1_rows = list(reader)
                _write_csv(f_sel1, tr1_cols, tr1_rows)
                with self.assertRaisesRegex(ValueError, r"Selected-matrix membership mismatch for rlmrf-1-15"):
                    verify_primary_dir(d_sel_add)

                # 8. Flipped High/Low label on train_set.csv and test_set.csv
                for cname, fname in (("c8_flip_train", "train_set.csv"), ("c8_flip_test", "test_set.csv")):
                    d6 = copy_fixture(cname)
                    f6 = d6 / f"results/LLM_pipeline_outputs/yield_o1/1/{fname}"
                    lines = f6.read_text(encoding="utf-8").splitlines()
                    lines[1] = lines[1].replace(",True", ",False") if ",True" in lines[1] else lines[1].replace(",False", ",True")
                    f6.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, rf"Fold 1 {re.escape(fname)} row 1 High/Low label mismatch"):
                        verify_primary_dir(d6)

                # 9. Empty data rows (header-only) in best_selected_train_mtx.csv
                d7 = copy_fixture("c9_empty_selected")
                f7 = d7 / "results/LLM_pipeline_outputs/yield_o1/3/best_selected_train_mtx.csv"
                header = f7.read_text(encoding="utf-8").splitlines()[0]
                f7.write_text(header + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Fold 3 best_selected_train_mtx\.csv expected 35 rows, got 0"):
                    verify_primary_dir(d7)

                # 10. Overlapping train/test SMILES
                d8 = copy_fixture("c10_overlap_smiles")
                f8_tr = d8 / "results/LLM_pipeline_outputs/yield_o1/1/train_set.csv"
                f8_te = d8 / "results/LLM_pipeline_outputs/yield_o1/1/test_set.csv"
                tr_lines = f8_tr.read_text(encoding="utf-8").splitlines()
                te_row = f8_te.read_text(encoding="utf-8").splitlines()[1]
                tr_lines[1] = te_row
                f8_tr.write_text("\n".join(tr_lines) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Fold 1 SMILES membership invalid"):
                    verify_primary_dir(d8)

                # 11. Valid-ternary but wrong encoding value (flip 0 -> 1 in train and test matrices)
                for cname, fname in (
                    ("c11_wrong_val_train", "best_train_matrix.csv"),
                    ("c11_wrong_val_test", "best_test_matrix.csv"),
                ):
                    d9 = copy_fixture(cname)
                    f9 = d9 / f"results/LLM_pipeline_outputs/yield_o1/1/{fname}"
                    lines = f9.read_text(encoding="utf-8").splitlines()
                    lines[1] = lines[1].replace("0", "1", 1)
                    f9.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, r"Encoding vector mismatch for rlmrf-1-15"):
                        verify_primary_dir(d9)

                # 12. Selected-matrix value disagreement vs train matrix
                d10 = copy_fixture("c12_sel_disagree")
                f10 = d10 / "results/LLM_pipeline_outputs/yield_o1/3/best_selected_train_mtx.csv"
                lines = f10.read_text(encoding="utf-8").splitlines()
                lines[1] = lines[1].replace("0", "1", 1)
                f10.write_text("\n".join(lines) + "\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"Fold 3 selected matrix mismatch at row 1 Rule 1"):
                    verify_primary_dir(d10)

                # 13. Changed fold yield (keeping High/Low class unchanged) in train and test sets
                for cname, fname in (
                    ("c13_yield_train", "train_set.csv"),
                    ("c13_yield_test", "test_set.csv"),
                ):
                    d11 = copy_fixture(cname)
                    f11 = d11 / f"results/LLM_pipeline_outputs/yield_o1/1/{fname}"
                    lines = f11.read_text(encoding="utf-8").splitlines()
                    parts = lines[1].split(",", 1)
                    parts[0] = "0.75"
                    lines[1] = ",".join(parts)
                    f11.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, rf"Fold 1 {re.escape(fname)} row 1 yield mismatch"):
                        verify_primary_dir(d11)
                    parts[0] = "1/0"
                    lines[1] = ",".join(parts)
                    f11.write_text("\n".join(lines) + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, rf"Fold 1 {re.escape(fname)} row 1 invalid yield"):
                        verify_primary_dir(d11)

                # 14. Duplicate CSV header columns (prepended duplicate populated with 0.9)
                for cname, rel, dup_col in (
                    ("c14_dup_hdr_train", "results/LLM_pipeline_outputs/yield_o1/1/best_train_matrix.csv", "Rule 15"),
                    ("c14_dup_hdr_test", "results/LLM_pipeline_outputs/yield_o1/1/best_test_matrix.csv", "Rule 15"),
                    ("c14_dup_hdr_sel", "results/LLM_pipeline_outputs/yield_o1/3/best_selected_train_mtx.csv", "Rule 1"),
                ):
                    d12 = copy_fixture(cname)
                    f12 = d12 / rel
                    lines = f12.read_text(encoding="utf-8").splitlines()
                    corrupted = [f"{dup_col},{lines[0]}"] + [f"0.9,{ln}" for ln in lines[1:]]
                    f12.write_text("\n".join(corrupted) + "\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, r"duplicate CSV header column"):
                        verify_primary_dir(d12)

                # 15. Membership-preserving held-out swap (swap fold 1 held-out #1 in test_set/best_test_matrix
                # with training #2 in train_set/best_train_matrix/best_selected_train_mtx; all 36 SMILES,
                # yields, High/Low labels, encodings, and selected-matrix values remain internally consistent).
                d15 = copy_fixture("c15_held_out_swap")
                f15 = d15 / "results/LLM_pipeline_outputs/yield_o1/1"
                for tr_name, te_name in (
                    ("train_set.csv", "test_set.csv"),
                    ("best_train_matrix.csv", "best_test_matrix.csv"),
                ):
                    tr_lines = (f15 / tr_name).read_text(encoding="utf-8").splitlines()
                    te_lines = (f15 / te_name).read_text(encoding="utf-8").splitlines()
                    tr_lines[1], te_lines[1] = te_lines[1], tr_lines[1]
                    (f15 / tr_name).write_text("\n".join(tr_lines) + "\n", encoding="utf-8")
                    (f15 / te_name).write_text("\n".join(te_lines) + "\n", encoding="utf-8")
                # Rebuild best_selected_train_mtx.csv from the swapped best_train_matrix.csv so selected-matrix
                # consistency passes and ONLY the held-out identity check triggers.
                with (f15 / "best_train_matrix.csv").open(encoding="utf-8", newline="") as f:
                    swapped_tr_mat = list(csv.DictReader(f))
                with (f15 / "best_selected_train_mtx.csv").open(encoding="utf-8", newline="") as f:
                    sel_cols_15 = list(csv.DictReader(f).fieldnames or [])
                _write_csv(
                    f15 / "best_selected_train_mtx.csv",
                    sel_cols_15,
                    [{c: row[c] for c in sel_cols_15} for row in swapped_tr_mat],
                )
                with self.assertRaisesRegex(ValueError, r"Held-out modifier mismatch for rlmrf-1-15"):
                    verify_primary_dir(d15)


if __name__ == "__main__":
    unittest.main()
