"""Unified multi-model benchmark and audit for all 15 FLEX electrolyte proposals.

Primary sources: H. Yin et al., arXiv:2611.40689v2 (15 Dec 2026) and
AI4QC/FLEX@4605fff16a2378ef3a188ed457557915bda4731d. Runs offline via stdlib.

When ``--raw-dir`` is supplied, ``verify_raw_dir()`` checks 11 required CSVs
from ``AI4QC/FLEX@4605fff16a2378ef3a188ed457557915bda4731d`` (expected flat in
``--raw-dir`` or at their upstream repository paths below; either
``expert_scores.csv`` or the upstream basename ``scores.csv`` is accepted):

- ``model_prompt_top20.csv`` <- ``LLM_Virtual_Screening/results/second_round/rankings/model_prompt_top20.csv``
- ``expert_scores.csv`` (or ``scores.csv``) <- ``LLM_Virtual_Screening/results/comparisons/expert_review/data/scores.csv``
- ``p4_review_pool_internal.csv`` <- ``LLM_Virtual_Screening/results/second_round/expert_review/p4_review_pool_internal.csv``
- ``F4_a_identities.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F4_a_identities.csv``
- ``F4_b_CE.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F4_b_CE.csv``
- ``F4_e_scores.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F4_e_scores.csv``
- ``F4_e_observations.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F4_e_observations.csv``
- ``F4_e_anchors.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F4_e_anchors.csv``
- ``F6_b_DFT_reduction.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F6_b_DFT_reduction.csv``
- ``F6_b_MD_shell_counts.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F6_b_MD_shell_counts.csv``
- ``F6_c_paired_inputs.csv`` <- ``LLM_Virtual_Screening/data/source_data/panels/F6_c_paired_inputs.csv``

Download files in byte-preserving mode (no CRLF/LF line-ending rewriting) so
SHA-256 verification matches the pinned commit. ``2611.40689v2.pdf`` is
optional for automated CSV verification (hashed only if present in ``--raw-dir``).
"""
from __future__ import annotations

import argparse, csv, hashlib, json, math, re, statistics
from pathlib import Path
from typing import NamedTuple

FLEX_COMMIT = "4605fff16a2378ef3a188ed457557915bda4731d"
BE_CE_PCT = 85.16
# (min_median, max_median, better_direction, BE_value) from F4_e_anchors.csv
BE_ANCHORS = {
    "delta_ce_pp": (-2.8799999999999955, 12.090000000000003, "higher", 0.0),
    "retention80_pct": (9.357258718572588, 84.72655437720938, "higher", 11.255433134539572),
    "float49_uA": (0.0, 18.0, "lower", 5.0),
    "polarisation_step4_mV": (30.3, 67.5, "lower", 46.5),
}
EXPECTED_CANDIDATE_COUNT = 15
EXPECTED_MEASURED_F4_IDS: frozenset[str] = frozenset({"F062", "F034", "F026", "F012", "F027", "F064"})
EXPECTED_DOSE_OBS_COUNT = len(EXPECTED_MEASURED_F4_IDS) * 3 * 4
UPSTREAM_CSV_PATHS: dict[str, str] = {
    "model_prompt_top20.csv": "LLM_Virtual_Screening/results/second_round/rankings/model_prompt_top20.csv",
    "expert_scores.csv": "LLM_Virtual_Screening/results/comparisons/expert_review/data/scores.csv",
    "p4_review_pool_internal.csv": "LLM_Virtual_Screening/results/second_round/expert_review/p4_review_pool_internal.csv",
    "F4_a_identities.csv": "LLM_Virtual_Screening/data/source_data/panels/F4_a_identities.csv",
    "F4_b_CE.csv": "LLM_Virtual_Screening/data/source_data/panels/F4_b_CE.csv",
    "F4_e_scores.csv": "LLM_Virtual_Screening/data/source_data/panels/F4_e_scores.csv",
    "F4_e_observations.csv": "LLM_Virtual_Screening/data/source_data/panels/F4_e_observations.csv",
    "F4_e_anchors.csv": "LLM_Virtual_Screening/data/source_data/panels/F4_e_anchors.csv",
    "F6_b_DFT_reduction.csv": "LLM_Virtual_Screening/data/source_data/panels/F6_b_DFT_reduction.csv",
    "F6_b_MD_shell_counts.csv": "LLM_Virtual_Screening/data/source_data/panels/F6_b_MD_shell_counts.csv",
    "F6_c_paired_inputs.csv": "LLM_Virtual_Screening/data/source_data/panels/F6_c_paired_inputs.csv",
}
RAW_CSV_ALIASES: dict[str, tuple[str, ...]] = {
    "expert_scores.csv": ("scores.csv",),
}
REQUIRED_RAW_CSVS: tuple[str, ...] = tuple(UPSTREAM_CSV_PATHS)
RAW_SHA256 = {
    "2611.40689v2.pdf": "c1fd0ea7b96275342abc59c14e0a9d0bce3c01e9b6448b68cabbb9417b46488b",
    "model_prompt_top20.csv": "906f8a07649f29adabbf00ab8f8c972e898b83c26b97997ca623a06f0deaf735",
    "expert_scores.csv": "73a1160ba90fd20c00409dd15915fd96cacd36268d4842a33eaf3af61290f2e4",
    "p4_review_pool_internal.csv": "c8e7925bfb977045cf091a05b3974aa0e177343e28c950bb07f3fcc90cf744b6",
    "F4_a_identities.csv": "06f97df9659fca41b057d9232e3c6d7667ef2c29de07038d947e5d67058b7d5b",
    "F4_b_CE.csv": "34dfd4d7064dd046d89500406cca6d298a4e820734ac63ec11b1d4a0461ec958",
    "F4_e_scores.csv": "153f49d89ed3937a156a95b957c965b8cfbdaaba83d2ee40ca3fbef62e1d61cf",
    "F4_e_observations.csv": "391f177bec1b58a664cf377d8295fa2f4c533614ac08325f11433580c9bc24ac",
    "F4_e_anchors.csv": "cf9dcc66a53efbcce754cab9fc78b021839a5f77dd1baec8c0118164ddcedd14",
    "F6_b_DFT_reduction.csv": "04461a45ccc896a2856d7c96d9865ce8c995bdf2a2cb9e8f0c7fd83117529ce4",
    "F6_b_MD_shell_counts.csv": "92c9701a9475fef00390821523bed611c535b87aba993e941bdc8f77e531ab92",
    "F6_c_paired_inputs.csv": "4c0993a44819d1d5f10d8dcee0da0af48c0451225fb02177153e30510520e460",
}
MODEL_POOL_STATS = {
    "claude": {"label": "Claude Opus 4.8", "p4_top20": 20, "unique_llm": 4, "unique_comb": 11, "r2_acc_ge3": 4, "f4_feedback_nom": 1, "f4_pilot_nom": 1},
    "gpt": {"label": "GPT-5.5", "p4_top20": 20, "unique_llm": 7, "unique_comb": 14, "r2_acc_ge3": 9, "f4_feedback_nom": 4, "f4_pilot_nom": 1},
    "gemini": {"label": "Gemini 3.1 Pro (Preview)", "p4_top20": 20, "unique_llm": 2, "unique_comb": 3, "r2_acc_ge3": 4, "f4_feedback_nom": 1, "f4_pilot_nom": 0},
    "minimax": {"label": "MiniMax M3", "p4_top20": 20, "unique_llm": 5, "unique_comb": 11, "r2_acc_ge3": 4, "f4_feedback_nom": 1, "f4_pilot_nom": 1},
    "qwen": {"label": "Qwen3.7-Max", "p4_top20": 20, "unique_llm": 2, "unique_comb": 2, "r2_acc_ge3": 2, "f4_feedback_nom": 0, "f4_pilot_nom": 1},
}
EXCLUDED_16TH_CANDIDATE = {
    "model": "minimax",
    "candidate_id": "VS_C17720",
    "top20_line": 389,
    "r2_rank": 16,
    "r2_practical": 3.64,
    "r2_votes": [3, 0, 2],
    "reference": "docs/physics-chemistry-batch2.md#L39",
    "reason": "Proposed ortho-OCF3 substitution disagreed with the meta-OCF3 position relative to the aryl nitrile.",
}

Fig4Obs = NamedTuple("Fig4Obs", [
    ("f4_id", str), ("delta_ce_135", tuple[float, float, float]), ("r80_135", tuple[float, float, float]),
    ("float49_135", tuple[float, float, float]), ("pol4_135", tuple[float, float, float]),
    ("md_per_100_li", float), ("md_enrichment", float), ("dft_cleavage", str), ("sei_spectroscopy", bool),
])
Candidate = NamedTuple("Candidate", [
    ("task_id", str), ("model", str), ("candidate_id", str), ("top20_line", int), ("smiles", str),
    ("formula", str), ("dataset_family", str), ("dataset_role", str), ("claimed_class", str),
    ("p4_rank", int), ("llm_score", float), ("combined_score", float), ("confidence", float),
    ("model_support", int), ("r2_rank", int), ("r2_priority", float), ("r2_practical", float),
    ("r2_votes", tuple[int, int, int]), ("obs", Fig4Obs | None),
])

CANDIDATES: tuple[Candidate, ...] = (
    Candidate("flex-claude-vs-c02589", "claude", "VS_C02589", 321, "O=C1OCC(CF)O1", "C4H5FO3", "carbonate", "ester", "cyclic_carbonate", 20, 84.0, 84.50, 0.62, 2, 13, 4.0, 3.69, (4, 0, 1), Fig4Obs("F062", (-0.28, -1.73, -3.53), (2.0614901484070303, 82.15337734890807, 80.47424035593305), (6.0, 7.0, 7.0), (32.5, 45.5, 40.6), 7.600499375780275, 0.6643874107779951, "none", False)),
    Candidate("flex-gpt-vs-c03559", "gpt", "VS_C03559", 322, "N#Cc1cccc(F)c1C(F)(F)F", "C8H3F4N", "nitrile", "ether", "aromatic_nitrile", 1, 90.0, 89.72, 0.78, 1, 6, 4.0, 4.04, (4, 0, 1), Fig4Obs("F034", (-7.35, -1.55, 1.32), (67.38655419482699, 9.357258718572588, 5.59193696920086), (8.0, 9.0, 9.0), (81.8, 48.6, 38.7), 0.3383270911360799, 0.04565736081451352, "none", False)),
    Candidate("flex-gpt-vs-c01352", "gpt", "VS_C01352", 323, "COC(=O)c1ccc(F)c(C(F)(F)F)c1", "C9H6F4O2", "ester", "other", "aromatic_ester", 2, 89.0, 89.00, 0.77, 1, 1, 4.4, 4.37, (5, 0, 0), Fig4Obs("F026", (2.04, 3.51, 3.00), (77.14474486684286, 62.14723615544409, 25.375959079283888), (10.0, 8.0, 8.0), (38.1, 38.7, 35.0), 2.5805243445692887, 0.40804494603177205, "none", False)),
    Candidate("flex-gpt-vs-c01019", "gpt", "VS_C01019", 326, "COC(=O)C(F)(F)C(=O)OC", "C5H6F2O4", "ester", "other", "aliphatic_diester", 5, 88.0, 88.10, 0.74, 1, 3, 4.4, 4.15, (3, 1, 1), Fig4Obs("F012", (3.52, 7.93, 11.24), (68.53461344113188, 76.29506210239322, 67.99616297268642), (10.0, 0.0, 9.0), (38.4, 40.9, 36.2), 1.794007490636704, 0.2199942265057042, "C-F", False)),
    Candidate("flex-gpt-vs-c04130", "gpt", "VS_C04130", 329, "O=C1OC(=O)C(F)(F)C1(F)F", "C4F4O3", "ester", "ester", "cyclic_ester", 8, 86.0, 87.20, 0.78, 1, 5, 4.0, 4.07, (4, 1, 0), Fig4Obs("F027", (3.32, 5.55, 4.44), (80.30705935477397, 78.85880757446381, 80.20059057122494), (5.0, 6.0, 5.0), (40.6, 30.3, 28.8), 0.23845193508114856, 0.02922559512354069, "none", True)),
    Candidate("flex-minimax-vs-c07659", "minimax", "VS_C07659", 386, "COC(=O)c1ccc(C#N)cc1F", "C9H6FNO2", "nitrile", "ester", "aromatic_ester_nitrile_ring_claim", 5, 86.0, 86.48, 0.70, 1, 9, 3.8, 3.85, (4, 0, 1), Fig4Obs("F064", (-0.39, -2.88, -8.72), (76.45085882711658, 60.1770359129995, 49.48951084471987), (17.0, 12.6, 12.0), (44.3, 41.2, 37.2), 4.5642946317103625, 0.5878030304158016, "none", False)),
    Candidate("flex-claude-vs-c01838", "claude", "VS_C01838", 310, "O=C1OC(F)(F)C(F)(F)O1", "C3F4O3", "carbonate", "ester", "cyclic_carbonate", 9, 85.0, 85.13, 0.62, 2, 29, 3.4, 3.28, (3, 0, 2), None),
    Candidate("flex-claude-vs-c02881", "claude", "VS_C02881", 314, "N#Cc1c(F)c(F)c(F)c(F)c1C#N", "C8F4N2", "nitrile", "other", "aromatic_dinitrile", 13, 84.0, 84.77, 0.65, 1, 15, 3.4, 3.66, (3, 1, 1), None),
    Candidate("flex-gpt-vs-c01306", "gpt", "VS_C01306", 327, "N#Cc1ccc(OCC(F)(F)F)cc1", "C9H6F3NO", "nitrile", "other", "aromatic_nitrile_ether", 6, 88.0, 87.74, 0.70, 1, 7, 3.8, 4.02, (3, 1, 1), None),
    Candidate("flex-gpt-vs-c07258", "gpt", "VS_C07258", 335, "COC(=O)C(=C(F)F)C(F)(F)F", "C5H3F5O2", "ester", "ester", "unsaturated_ester", 14, 86.0, 86.30, 0.68, 1, 10, 3.8, 3.84, (3, 2, 0), None),
    Candidate("flex-gpt-vs-c01838", "gpt", "VS_C01838", 336, "O=C1OC(F)(F)C(F)(F)O1", "C3F4O3", "carbonate", "ester", "cyclic_carbonate", 15, 84.0, 86.30, 0.82, 2, 29, 3.4, 3.28, (3, 0, 2), None),
    Candidate("flex-gemini-vs-c14142", "gemini", "VS_C14142", 348, "COC(=O)C(F)(F)C(F)=C(F)F", "C5H3F5O2", "ester", "ether", "unsaturated_ester", 7, 88.0, 89.09, 0.85, 1, 23, 3.4, 3.40, (3, 0, 2), None),
    Candidate("flex-gemini-vs-c09311", "gemini", "VS_C09311", 351, "C=CC(=O)OC(C)(C(F)(F)F)C(F)(F)F", "C7H6F6O2", "ester", "ester", "unsaturated_ester", 10, 88.0, 89.09, 0.85, 1, 14, 3.4, 3.69, (3, 0, 2), None),
    Candidate("flex-gemini-vs-c08370", "gemini", "VS_C08370", 353, "O=S1(=O)C(F)(F)C(F)(F)C(F)(F)C1(F)F", "C4F8O2S", "sulfone", "sulfone", "cyclic_sulfone", 12, 88.0, 89.09, 0.85, 1, 20, 3.4, 3.43, (3, 1, 1), None),
    Candidate("flex-minimax-vs-c03424", "minimax", "VS_C03424", 395, "N#Cc1c(F)cccc1OCC(F)(F)F", "C9H5F4NO", "nitrile", "sulfone", "aromatic_nitrile_ether", 14, 86.0, 85.76, 0.62, 1, 11, 3.6, 3.82, (3, 1, 1), None),
)


def parse_formula(formula: str) -> dict[str, int]:
    return {el: int(cnt or 1) for el, cnt in re.findall(r"([A-Z][a-z]?)(\d*)", formula)}


def classify_smiles(smiles: str) -> str:
    rules = (
        ("O=C1OC(=O)" in smiles or "C(=O)OC(=O)" in smiles, "cyclic_anhydride"),
        (smiles.startswith("O=C1O") and smiles.endswith("O1"), "cyclic_carbonate"),
        ("O=S1(=O)" in smiles, "cyclic_sulfone"),
        ("C#N" in smiles and "C(=O)" in smiles, "aromatic_ester_nitrile"),
        ("N#C" in smiles and "C#N" in smiles, "aromatic_dinitrile"),
        ("N#C" in smiles and "OCC(" in smiles, "aromatic_nitrile_ether"),
        ("N#C" in smiles, "aromatic_nitrile"),
        (smiles.count("C(=O)") == 2, "aliphatic_diester"),
        ("C(=O)" in smiles and "=" in smiles.replace("C(=O)", ""), "unsaturated_ester"),
        ("C(=O)c1" in smiles, "aromatic_ester"),
    )
    return next((name for hit, name in rules if hit), "other")


def structural_flags(c: Candidate) -> tuple[str, ...]:
    cls, atoms, flags = classify_smiles(c.smiles), parse_formula(c.formula), []
    if cls == "cyclic_anhydride" and c.claimed_class == "cyclic_ester":
        flags.append("model_fg_mislabel:cyclic_anhydride_as_cyclic_ester")
    if cls == "cyclic_anhydride" and c.dataset_family == "ester":
        flags.append("metadata_family_mislabel:anhydride_as_ester")
    if c.claimed_class == "aromatic_ester_nitrile_ring_claim" and cls == "aromatic_ester_nitrile":
        flags.append("model_rationale_ambiguous:unsupported_ring_chemistry_and_carbonate_sei_claim")
    if c.dataset_role == "ether" and atoms.get("O", 0) == 0:
        flags.append("metadata_role_impossible_atom:ether_with_zero_O")
    elif c.dataset_role == "sulfone" and atoms.get("S", 0) == 0:
        flags.append("metadata_role_impossible_atom:sulfone_with_zero_S")
    elif c.dataset_role == "ether" and cls == "unsaturated_ester":
        flags.append("metadata_role_mismatch:ether_on_unsaturated_ester")
    elif c.dataset_role == "ester" and cls == "cyclic_carbonate":
        flags.append("metadata_debatable_role:ester_on_cyclic_carbonate")
    if sum(1 for x in CANDIDATES if x.candidate_id == c.candidate_id) > 1:
        flags.append("duplicate_molecule_2_models")
    return tuple(flags)


def _norm(endpoint: str, value: float) -> float:
    lo, hi, direction, _ = BE_ANCHORS[endpoint]
    return (value - lo) / (hi - lo) if direction == "higher" else (hi - value) / (hi - lo)


def equal_weight_score(obs: Fig4Obs) -> float:
    return sum((
        _norm("delta_ce_pp", statistics.median(obs.delta_ce_135)),
        _norm("retention80_pct", statistics.median(obs.r80_135)),
        _norm("float49_uA", statistics.median(obs.float49_135)),
        _norm("polarisation_step4_mV", statistics.median(obs.pol4_135)),
    )) / 4.0


def be_composite_score() -> float:
    return sum(_norm(ep, spec[3]) for ep, spec in BE_ANCHORS.items()) / 4.0


def _avg_ranks(xs: list[float]) -> list[float]:
    order, ranks, i = sorted(range(len(xs)), key=lambda idx: xs[idx]), [0.0] * len(xs), 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("unequal lengths" if len(xs) != len(ys) else "need at least 2 observations")
    rx, ry = _avg_ranks(xs), _avg_ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    dx, dy = [a - mx for a in rx], [b - my for b in ry]
    den = math.sqrt(sum(a * a for a in dx) * sum(b * b for b in dy))
    return None if den == 0.0 else sum(a * b for a, b in zip(dx, dy)) / den


def kendall_tau_b(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("unequal lengths" if len(xs) != len(ys) else "need at least 2 observations")
    c = d = tx = ty = 0
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            sx, sy = (xs[j] > xs[i]) - (xs[j] < xs[i]), (ys[j] > ys[i]) - (ys[j] < ys[i])
            if sx or sy:
                tx += sx == 0; ty += sy == 0; c += sx * sy > 0; d += sx * sy < 0
    den = math.sqrt((c + d + tx) * (c + d + ty))
    return None if den == 0.0 else (c - d) / den


def _corr(xs: list[float], ys: list[float]) -> dict[str, float | None]:
    rho, tau = spearman(xs, ys), kendall_tau_b(xs, ys)
    return {
        "spearman": None if rho is None else round(rho, 6),
        "kendall_tau_b": None if tau is None else round(tau, 6),
    }


def _corr_matrix(cands: list[Candidate], recs: list[dict], x_keys: tuple[str, ...], y_keys: tuple[str, ...]) -> dict:
    xs = {k: [float(getattr(c, k)) for c in cands] for k in x_keys}
    ys = {k: [r["measured"][k] for r in recs] for k in y_keys}
    return {xk: {yk: _corr(xv, yv) for yk, yv in ys.items()} for xk, xv in xs.items()}


def evaluate() -> dict:
    be_eq, measured, records = be_composite_score(), [c for c in CANDIDATES if c.obs is not None], []
    for c in CANDIDATES:
        rec = {
            "task_id": c.task_id, "model": c.model, "candidate_id": c.candidate_id,
            "f4_id": c.obs.f4_id if c.obs else None, "smiles": c.smiles, "formula": c.formula,
            "smiles_class": classify_smiles(c.smiles), "p4_rank": c.p4_rank, "llm_score": c.llm_score,
            "combined_score": c.combined_score, "confidence": c.confidence, "r2_rank": c.r2_rank,
            "r2_priority": c.r2_priority, "r2_practical": c.r2_practical,
            "sei_spectroscopy": bool(c.obs and c.obs.sei_spectroscopy), "flags": list(structural_flags(c)),
        }
        if c.obs is not None:
            o, eq = c.obs, equal_weight_score(c.obs)
            med = {k: statistics.median(v) for k, v in (("dce", o.delta_ce_135), ("r80", o.r80_135), ("flt", o.float49_135), ("pol", o.pol4_135))}
            rec["measured"] = {
                "equal_weight_score": round(eq, 6), "median_delta_ce_pp": round(med["dce"], 4),
                "mean_delta_ce_pp": round(statistics.mean(o.delta_ce_135), 4), "median_r80_pct": round(med["r80"], 4),
                "median_float49_uA": round(med["flt"], 4), "median_pol4_mV": round(med["pol"], 4),
                "dose_135": {
                    "delta_ce_pp": list(o.delta_ce_135), "r80_pct": list(o.r80_135),
                    "float49_uA": list(o.float49_135), "pol4_mV": list(o.pol4_135),
                },
                "md_per_100_li": round(o.md_per_100_li, 6), "md_enrichment": round(o.md_enrichment, 6),
                "dft_cleavage": o.dft_cleavage,
                "beats_be_composite": eq > be_eq, "beats_be_ce_05pp": med["dce"] > 0.5,
                "beats_be_r80": med["r80"] > BE_ANCHORS["retention80_pct"][3],
                "beats_be_float": med["flt"] < BE_ANCHORS["float49_uA"][3],
                "beats_be_pol": med["pol"] < BE_ANCHORS["polarisation_step4_mV"][3],
            }
        records.append(rec)

    meas_recs = [r for r in records if "measured" in r]
    m_x_keys = ("llm_score", "combined_score", "p4_rank", "r2_practical", "r2_priority")
    m_y_keys = ("equal_weight_score", "median_delta_ce_pp", "mean_delta_ce_pp", "median_r80_pct", "median_float49_uA", "median_pol4_mV")
    no_f034_cands = [c for c in measured if c.obs and c.obs.f4_id != "F034"]
    no_f034_recs = [r for r in meas_recs if r["f4_id"] != "F034"]
    a_x = {k: [float(getattr(c, k)) for c in CANDIDATES] for k in ("llm_score", "combined_score", "p4_rank", "confidence")}
    a_y = {k: [float(getattr(c, k)) for c in CANDIDATES] for k in ("r2_practical", "r2_priority", "r2_rank")}
    models = {
        k: {**base, "conjectures_entries": len(sub := [r for r in records if r["model"] == k]),
            "measured_entries": len(sub_m := [r for r in sub if "measured" in r]),
            "beats_be_composite_count": sum(1 for r in sub_m if r["measured"]["beats_be_composite"]),
            "mean_llm_score": round(statistics.mean(r["llm_score"] for r in sub), 3) if sub else None,
            "mean_r2_practical": round(statistics.mean(r["r2_practical"] for r in sub), 3) if sub else None,
            "mean_f4_equal_weight": round(statistics.mean(r["measured"]["equal_weight_score"] for r in sub_m), 4) if sub_m else None}
        for k, base in MODEL_POOL_STATS.items()
    }
    return {
        "meta": {
            "paper": "arXiv:2611.40689v2", "repo_commit": FLEX_COMMIT,
            "total_proposals": len(CANDIDATES), "unique_molecules": len({c.candidate_id for c in CANDIDATES}),
            "measured_f4_proposals": len(measured), "unmeasured_proposals": len(CANDIDATES) - len(measured),
            "screening_models": len(MODEL_POOL_STATS), "models_in_conjectures": len({c.model for c in CANDIDATES}),
            "excluded_16th_candidate": EXCLUDED_16TH_CANDIDATE,
        },
        "baseline": {
            "be_ce_pct": BE_CE_PCT, "be_r80_pct": round(BE_ANCHORS["retention80_pct"][3], 4),
            "be_float49_uA": BE_ANCHORS["float49_uA"][3], "be_pol4_mV": BE_ANCHORS["polarisation_step4_mV"][3],
            "be_equal_weight_score": round(be_eq, 6), "fec_control_measured": False,
            "beat_counts_of_6": {k: sum(1 for r in meas_recs if r["measured"][f]) for k, f in (("composite", "beats_be_composite"), ("delta_ce_gt_0_5pp", "beats_be_ce_05pp"), ("r80", "beats_be_r80"), ("float49_strictly_lower", "beats_be_float"), ("pol4_lower", "beats_be_pol"))},
        },
        "correlations": {
            "measured_n6": _corr_matrix(measured, meas_recs, m_x_keys, m_y_keys),
            "leave_f034_out_n5": _corr_matrix(no_f034_cands, no_f034_recs, m_x_keys, m_y_keys),
            "all_n15": {xk: {yk: _corr(xv, yv) for yk, yv in a_y.items()} for xk, xv in a_x.items()},
        },
        "models": models,
        "structural_audit": {
            "model_fg_misclassification": [r["task_id"] for r in records if any(f.startswith("model_fg_mislabel") for f in r["flags"])],
            "model_ambiguous_ring_rationale": [r["task_id"] for r in records if any(f.startswith("model_rationale_ambiguous") for f in r["flags"])],
            "metadata_impossible_atom_roles": [r["task_id"] for r in records if any(f.startswith("metadata_role_impossible") for f in r["flags"])],
            "metadata_other_mismatches": [r["task_id"] for r in records if any(f.startswith(("metadata_family", "metadata_role_mismatch")) for f in r["flags"])],
            "metadata_debatable_carbonate_as_ester_roles": [r["task_id"] for r in records if any(f.startswith("metadata_debatable_role") for f in r["flags"])],
            "duplicate_molecule_tasks": [r["task_id"] for r in records if "duplicate_molecule_2_models" in r["flags"]],
        },
        "mechanism_audit": {
            "sei_spectroscopy_verified_count": sum(1 for r in records if r["sei_spectroscopy"]),
            "sei_spectroscopy_recipients": [r["f4_id"] for r in records if r["sei_spectroscopy"]],
            "measured_without_sei_spectroscopy_count": sum(1 for r in meas_recs if not r["sei_spectroscopy"]),
            "unmeasured_count": len(CANDIDATES) - len(measured),
            "key_findings_and_gaps": {
                "F034_dipole_enrichment": "GPT #1 (llm=90) predicts interfacial enrichment from 8.45 D dipole; eq_score=0.274227 (< BE 0.376077) ranks last among the 6 Feedback additives (8th of all 9 tested Fig. 4 additives, above pilot P016=0.060055). Methods 4.8 MD measures bulk Li+ first-solvation-shell counts (0.338327/100 Li+ shells, enrichment 0.045657), not direct electrode-surface enrichment, so bulk MD alone neither confirms nor refutes interfacial enrichment.",
                "F062_low_dose_claim": "Claude #20 (model_prompt_top20.csv:L321) proposed an FEC-like low-dose SEI former without specifying a numeric concentration, recommended comparison against FEC, and flagged insufficient reductive drive as a risk. The authors subsequently tested 1, 3, and 5 wt% (so treating 1 wt% as the experimental low-dose proxy is an explicit analytical interpretation). Across 1/3/5 wt%: dCE=(-0.28, -1.73, -3.53 pp), R80=(2.06%, 82.15%, 80.47%), float=(6.0, 7.0, 7.0 uA), pol4=(32.5, 45.5, 40.6 mV). 1 wt% gives lowest pol4 (32.5 mV) and least negative dCE (-0.28 pp), but full-cell R80 drops to 2.06% vs 82.15% at 3 wt%; the LiF/Li2CO3 SEI hypothesis remains unresolved without an FEC control or F062 SEI spectroscopy.",
                "F026_intermediate_optimum": "CE peaks at 3 wt% (+3.51 pp), but R80 drops monotonically from 77.14% (1 wt%) to 62.15% (3 wt%) and 25.38% (5 wt%).",
                "F027_cyclic_ester_mislabel": "Top Feedback additive (eq=0.7878; sole registry member 1/15 in Fig. 5 post-cycling XPS/SEM/XRD/pouch characterization alongside pilot P031 and BE, with EDS in supplementary figures) is a cyclic anhydride (tetrafluorosuccinic anhydride), not a cyclic ester, with no reported first-electron cleavage in F6_b_DFT_reduction.csv (Fig. 6e spin-on-ring discussion is for P031).",
            },
        },
        "candidates": records,
    }


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _float_mismatch(actual: float, expected: float, tol: float) -> bool:
    return not math.isfinite(actual) or not math.isfinite(expected) or abs(actual - expected) > tol


def _resolve_raw_csv(raw_dir: Path, name: str) -> Path:
    """Locate a required FLEX CSV by canonical name, alias (e.g. scores.csv), or upstream path."""
    candidates = [raw_dir / name, *(raw_dir / alias for alias in RAW_CSV_ALIASES.get(name, ()))]
    upstream_rel = UPSTREAM_CSV_PATHS.get(name)
    if upstream_rel:
        candidates.append(raw_dir / upstream_rel)
    for path in candidates:
        if path.is_file():
            return path
    aliases = RAW_CSV_ALIASES.get(name, ())
    alias_hint = f" or {'/'.join(aliases)}" if aliases else ""
    upstream_hint = f" (upstream: {upstream_rel})" if upstream_rel else ""
    raise FileNotFoundError(f"Missing required primary CSV: {name}{alias_hint}{upstream_hint}")


def verify_raw_dir(raw_dir: Path, *, check_hashes: bool = True) -> dict[str, object]:
    """Verify all 11 required FLEX CSVs (and optional PDF) against pinned hashes and rows.

    Accepts files flat in ``raw_dir`` (with upstream basename ``scores.csv`` accepted
    when ``expert_scores.csv`` is absent) or at their relative paths in ``AI4QC/FLEX``
    (see ``UPSTREAM_CSV_PATHS``). SHA-256 checks require byte-preserving downloads
    (no line-ending conversion); ``2611.40689v2.pdf`` is optional for automated CSV
    verification and is hashed only when present.
    """
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw directory does not exist: {raw_dir}")
    checks: dict[str, object] = {}
    csv_paths: dict[str, Path] = {}
    for name in REQUIRED_RAW_CSVS:
        path = _resolve_raw_csv(raw_dir, name)
        if check_hashes:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != RAW_SHA256[name]:
                raise ValueError(f"SHA-256 mismatch for {name} ({path.name}): {digest} != {RAW_SHA256[name]}")
        csv_paths[name] = path
        checks[name] = True
    for name, expected in RAW_SHA256.items():
        if name not in REQUIRED_RAW_CSVS and (path := raw_dir / name).is_file():
            if check_hashes and (digest := hashlib.sha256(path.read_bytes()).hexdigest()) != expected:
                raise ValueError(f"SHA-256 mismatch for {name}: {digest} != {expected}")
            checks[name] = True

    anchors = {r["endpoint"]: r for r in _read_csv(csv_paths["F4_e_anchors.csv"])}
    for ep, (lo, hi, direction, be_val) in BE_ANCHORS.items():
        ar = anchors.get(ep)
        if not ar or ar["better_direction"] != direction or any(
            _float_mismatch(float(ar[col]), want, 1e-12)
            for col, want in (("minimum_concentration_median", lo), ("maximum_concentration_median", hi), ("BE_value", be_val))
        ):
            raise ValueError(f"F4_e_anchors mismatch for {ep}")
    checks["anchors_cross_check_4"] = True

    top20_rows = _read_csv(csv_paths["model_prompt_top20.csv"])
    p4_rows = [(i + 2, r) for i, r in enumerate(top20_rows) if r["prompt"] == "P4"]
    top20 = {(r["model"], r["candidate_id"]): (line, r) for line, r in p4_rows}
    pool = {r["candidate_id"]: r for r in _read_csv(csv_paths["p4_review_pool_internal.csv"])}
    exp = {r["candidate_id"]: r for r in _read_csv(csv_paths["expert_scores.csv"]) if r["round"] == "Round 2"}
    f4i = {r["candidate_id"]: r for r in _read_csv(csv_paths["F4_a_identities.csv"])}
    f4b_rows = _read_csv(csv_paths["F4_b_CE.csv"])
    be_ce_rows = [r for r in f4b_rows if r["additive_id"] == "BE" and r["is_BE_reference"] == "True"]
    if (
        len(be_ce_rows) != 1
        or _float_mismatch(float(be_ce_rows[0]["ce_pct"]), BE_CE_PCT, 1e-9)
        or _float_mismatch(float(be_ce_rows[0]["delta_ce_pp"]), 0.0, 1e-9)
    ):
        raise ValueError(f"F4_b_CE BE CE reference mismatch (expected {BE_CE_PCT}%)")
    f4b_ce = {
        (r["additive_id"], int(r["concentration_wt_pct"])): (float(r["ce_pct"]), float(r["delta_ce_pp"]))
        for r in f4b_rows
        if r["is_BE_reference"] != "True"
    }
    f4s = {r["additive_id"]: float(r["equal_weight_score"]) for r in _read_csv(csv_paths["F4_e_scores.csv"])}
    f4o = {
        (r["additive_id"], r["endpoint"], int(r["concentration_wt_pct"])): float(r["endpoint_value"])
        for r in _read_csv(csv_paths["F4_e_observations.csv"])
    }
    md_shells = {r["molecule"]: float(r["additive_molecules_per_100_Li_shells"]) for r in _read_csv(csv_paths["F6_b_MD_shell_counts.csv"])}
    f6_paired = {r["molecule"]: r for r in _read_csv(csv_paths["F6_c_paired_inputs.csv"])}
    dft_cleave = {r["molecule"]: r["first_electron_cleavage"] for r in _read_csv(csv_paths["F6_b_DFT_reduction.csv"])}

    if len(pool) != 74:
        raise ValueError(f"Expected 74 rows in p4_review_pool_internal.csv, got {len(pool)}")

    for model_key, stats in MODEL_POOL_STATS.items():
        sub = [r for _, r in p4_rows if r["model"] == model_key]
        llm_vals = [float(r["llm_score_0to100"]) for r in sub]
        comb_vals = [float(r["combined_score_0to100"]) for r in sub]
        if not all(math.isfinite(v) for v in llm_vals) or not all(math.isfinite(v) for v in comb_vals):
            raise ValueError(f"Non-finite score in model_prompt_top20.csv for {model_key}")
        u_llm = len(set(llm_vals))
        u_comb = len(set(comb_vals))
        acc3 = sum(1 for r in sub if r["candidate_id"] in exp and int(exp[r["candidate_id"]]["accept_count"]) >= 3)
        fb_nom = sum(1 for r in sub if r["candidate_id"] in f4i and f4i[r["candidate_id"]]["group"] == "Feedback")
        pi_nom = sum(1 for r in sub if r["candidate_id"] in f4i and f4i[r["candidate_id"]]["group"] == "Pilot")
        actual = (len(sub), u_llm, u_comb, acc3, fb_nom, pi_nom)
        expected_tuple = (stats["p4_top20"], stats["unique_llm"], stats["unique_comb"], stats["r2_acc_ge3"], stats["f4_feedback_nom"], stats["f4_pilot_nom"])
        if actual != expected_tuple:
            raise ValueError(f"5-model pool mismatch for {model_key}: {actual} != {expected_tuple}")
    checks["models_pool_cross_check_5"] = True

    if len(CANDIDATES) != EXPECTED_CANDIDATE_COUNT:
        raise ValueError(f"Expected {EXPECTED_CANDIDATE_COUNT} registered candidates, got {len(CANDIDATES)}")
    seen_task_ids: set[str] = set()
    seen_model_candidates: set[tuple[str, str]] = set()
    for c in CANDIDATES:
        if c.task_id in seen_task_ids:
            raise ValueError(f"Duplicate task_id in CANDIDATES: {c.task_id}")
        seen_task_ids.add(c.task_id)
        key = (c.model, c.candidate_id)
        if key in seen_model_candidates:
            raise ValueError(f"Duplicate (model, candidate_id) pair in CANDIDATES: {key}")
        seen_model_candidates.add(key)
    for c in CANDIDATES:
        expected_task_id = f"flex-{c.model.lower()}-{c.candidate_id.lower().replace('_', '-')}"
        if c.task_id != expected_task_id:
            raise ValueError(
                f"task_id mismatch for ({c.model}, {c.candidate_id}): "
                f"got {c.task_id!r}, expected {expected_task_id!r}"
            )
    conjectures_path = Path(__file__).resolve().parents[1] / "conjectures.json"
    if conjectures_path.is_file():
        conj = json.loads(conjectures_path.read_text(encoding="utf-8"))
        flex_col = next((col for col in conj.get("collections", ()) if col.get("id") == "flex"), None)
        if flex_col is not None:
            expected_conj_ids = [f"flex-{entry['key']}" for entry in flex_col.get("entries", ())]
            actual_ids = [c.task_id for c in CANDIDATES]
            if actual_ids != expected_conj_ids:
                raise ValueError(f"CANDIDATES task_id list does not match conjectures.json: {actual_ids} != {expected_conj_ids}")
            checks[f"conjectures_cross_check_{len(expected_conj_ids)}"] = True

    measured_f4_ids: set[str] = set()
    rows_checked = 0
    obs_checked = 0
    md_dft_checked = 0
    for c in CANDIDATES:
        key = (c.model, c.candidate_id)
        if key not in top20:
            raise ValueError(f"Missing P4 top20 entry for {c.task_id}")
        line, row = top20[key]
        if (
            line != c.top20_line
            or row["smiles_canonical"] != c.smiles
            or row["formula"] != c.formula
            or row["electrolyte_family"] != c.dataset_family
            or row["roles"] != c.dataset_role
            or int(row["model_rank"]) != c.p4_rank
            or _float_mismatch(float(row["llm_score_0to100"]), c.llm_score, 1e-9)
            or _float_mismatch(float(row["combined_score_0to100"]), c.combined_score, 1e-9)
            or _float_mismatch(float(row["confidence"]), c.confidence, 1e-9)
        ):
            raise ValueError(f"top20 mismatch for {c.task_id}")
        pr = pool.get(c.candidate_id)
        if not pr or int(pr["model_support"]) != c.model_support:
            raise ValueError(f"p4_review_pool_internal mismatch for {c.task_id}")
        er = exp.get(c.candidate_id)
        if (
            not er
            or int(er["rank"]) != c.r2_rank
            or _float_mismatch(float(er["mean_overall_priority"]), c.r2_priority, 1e-9)
            or _float_mismatch(float(er["practical_score"]), c.r2_practical, 1e-9)
            or (int(er["accept_count"]), int(er["uncertain_count"]), int(er["reject_count"])) != c.r2_votes
        ):
            raise ValueError(f"expert_scores mismatch for {c.task_id}")
        if c.obs is not None:
            fid = c.obs.f4_id
            if fid in measured_f4_ids:
                raise ValueError(f"Duplicate measured Feedback ID in CANDIDATES: {fid}")
            if c.candidate_id not in f4i or f4i[c.candidate_id]["additive_id"] != fid:
                raise ValueError(f"F4_a_identities mismatch for {c.task_id}")
            if fid not in f4s or _float_mismatch(f4s[fid], equal_weight_score(c.obs), 1e-12):
                raise ValueError(f"F4_e_scores mismatch for {fid}")
            for idx, wt in enumerate((1, 3, 5)):
                for ep, vals in (
                    ("delta_ce_pp", c.obs.delta_ce_135),
                    ("retention80_pct", c.obs.r80_135),
                    ("float49_uA", c.obs.float49_135),
                    ("polarisation_step4_mV", c.obs.pol4_135),
                ):
                    obs_key = (fid, ep, wt)
                    if obs_key not in f4o or _float_mismatch(f4o[obs_key], vals[idx], 1e-9):
                        raise ValueError(f"F4_e_observations mismatch for {fid} {ep} {wt}wt%")
                    obs_checked += 1
                ce_pair = f4b_ce.get((fid, wt))
                if (
                    not ce_pair
                    or _float_mismatch(ce_pair[0] - ce_pair[1], BE_CE_PCT, 1e-9)
                    or _float_mismatch(ce_pair[1], f4o[(fid, "delta_ce_pp", wt)], 1e-9)
                ):
                    raise ValueError(f"F4_b_CE / F4_e_observations BE CE reference mismatch for {fid} {wt}wt%")
            if fid not in md_shells or _float_mismatch(md_shells[fid], c.obs.md_per_100_li, 1e-12):
                raise ValueError(f"F6_b_MD_shell_counts mismatch for {fid}")
            if fid not in f6_paired or _float_mismatch(float(f6_paired[fid]["oriented_MD_enrichment"]), c.obs.md_enrichment, 1e-12):
                raise ValueError(f"F6_c_paired_inputs MD enrichment mismatch for {fid}")
            if _float_mismatch(float(f6_paired[fid]["mean_delta_ce_pp"]), statistics.mean(c.obs.delta_ce_135), 1e-9):
                raise ValueError(f"F6_c_paired_inputs mean_delta_ce_pp mismatch for {fid}")
            if fid not in dft_cleave or dft_cleave[fid] != c.obs.dft_cleavage:
                raise ValueError(f"F6_b_DFT_reduction cleavage mismatch for {fid}")
            measured_f4_ids.add(fid)
            md_dft_checked += 1
        rows_checked += 1
    if rows_checked != EXPECTED_CANDIDATE_COUNT or len(seen_task_ids) != EXPECTED_CANDIDATE_COUNT:
        raise ValueError(f"Expected {EXPECTED_CANDIDATE_COUNT} verified candidate rows, got {rows_checked}")
    if measured_f4_ids != EXPECTED_MEASURED_F4_IDS:
        raise ValueError(f"Measured Feedback IDs mismatch: {sorted(measured_f4_ids)} != {sorted(EXPECTED_MEASURED_F4_IDS)}")
    if obs_checked != EXPECTED_DOSE_OBS_COUNT:
        raise ValueError(f"Expected {EXPECTED_DOSE_OBS_COUNT} verified dose observations, got {obs_checked}")
    if md_dft_checked != len(EXPECTED_MEASURED_F4_IDS):
        raise ValueError(f"Expected {len(EXPECTED_MEASURED_F4_IDS)} verified MD/DFT rows, got {md_dft_checked}")
    checks["be_ce_reference_cross_check"] = True
    checks[f"row_cross_check_{rows_checked}"] = True
    checks[f"f4_dose_observations_cross_check_{obs_checked}"] = True
    checks[f"f6_md_dft_cross_check_{md_dft_checked}"] = True
    # Manuscript-derived annotation (verified by PDF inspection of Fig. 5 & Methods 4.6-4.7,
    # where P031 and BE are also examined), kept explicitly separate from CSV cross-checks.
    checks["manuscript_annotated_spectroscopy_recipients"] = [
        c.obs.f4_id for c in CANDIDATES if c.obs and c.obs.sei_spectroscopy
    ]
    checks["manuscript_annotated_spectroscopy_source"] = (
        "Verified by PDF inspection of Fig. 5 & Methods 4.6-4.7 (where P031 and BE are also examined); not CSV-verified"
    )
    return checks


def format_text(report: dict) -> str:
    m, b = report["meta"], report["baseline"]
    c6, c5, c15 = report["correlations"]["measured_n6"], report["correlations"]["leave_f034_out_n5"], report["correlations"]["all_n15"]
    sa, ma, bc = report["structural_audit"], report["mechanism_audit"], report["baseline"]["beat_counts_of_6"]
    lines = [
        f"FLEX 15-Additive Unified Benchmark ({m['paper']} @ {m['repo_commit'][:12]})",
        f"Registered proposals: {m['total_proposals']} ({m['unique_molecules']} unique; {m['measured_f4_proposals']} Fig. 4 measured, {m['unmeasured_proposals']} unmeasured; {m['screening_models']} screening models, {m['models_in_conjectures']} contributing to registry [qwen=0]; VS_C17720 excluded per batch2 L39)",
        f"BE baseline composite: {b['be_equal_weight_score']:.4f} (BE CE: {b['be_ce_pct']:.2f}%, FEC control measured: {b['fec_control_measured']}) | beats BE (n=6): comp={bc['composite']}/6, dCE>0.5pp={bc['delta_ce_gt_0_5pp']}/6, R80={bc['r80']}/6, float={bc['float49_strictly_lower']}/6, pol={bc['pol4_lower']}/6",
        f"Measured n=6 rank corr: llm vs eq rho={c6['llm_score']['equal_weight_score']['spearman']:+.4f} (leave-F034-out n=5: {c5['llm_score']['equal_weight_score']['spearman']:+.4f}), vs R80 rho={c6['llm_score']['median_r80_pct']['spearman']:+.4f}, vs med/mean dCE rho={c6['llm_score']['median_delta_ce_pp']['spearman']:+.4f}/{c6['llm_score']['mean_delta_ce_pp']['spearman']:+.4f}; R2 practical vs eq/med-dCE/mean-dCE rho={c6['r2_practical']['equal_weight_score']['spearman']:+.4f}/{c6['r2_practical']['median_delta_ce_pp']['spearman']:+.4f}/{c6['r2_practical']['mean_delta_ce_pp']['spearman']:+.4f}",
        f"All n=15 rank corr: llm_score vs R2 practical rho={c15['llm_score']['r2_practical']['spearman']:+.4f} (tau={c15['llm_score']['r2_practical']['kendall_tau_b']:+.4f})",
        f"Structural flags: model FG error={len(sa['model_fg_misclassification'])} ({', '.join(sa['model_fg_misclassification'])}), ambiguous ring rationale={len(sa['model_ambiguous_ring_rationale'])} ({', '.join(sa['model_ambiguous_ring_rationale'])}), atom-impossible roles={len(sa['metadata_impossible_atom_roles'])} ({', '.join(sa['metadata_impossible_atom_roles'])})",
        f"Mechanism gap: SEI spectroscopy={ma['sei_spectroscopy_verified_count']}/15 ({', '.join(ma['sei_spectroscopy_recipients'])} only among 15 registered; Fig. 5 also tests pilot P031 and BE), measured-no-SEI-spec={ma['measured_without_sei_spectroscopy_count']}/15, unmeasured={ma['unmeasured_count']}/15",
    ]
    for n, ms in report["models"].items():
        mean_eq = "n/a" if ms["mean_f4_equal_weight"] is None else f"{ms['mean_f4_equal_weight']:.4f}"
        note = " (F062 co-nominated by Gemini but registered under Claude only)" if ms["f4_feedback_nom"] > ms["measured_entries"] else ""
        lines.append(
            f"  {n:7s} ({ms['label']:24s}): conj={ms['conjectures_entries']:2d} | pool_F4_fb={ms['f4_feedback_nom']} | registered_measured={ms['measured_entries']} | beat_BE={ms['beats_be_composite_count']} | uniq_llm={ms['unique_llm']} | uniq_comb={ms['unique_comb']:2d} | mean_eq={mean_eq}{note}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description="Unified benchmark and audit for all 15 FLEX additive proposals.")
    cli.add_argument("--json", action="store_true", help="emit structured JSON report")
    cli.add_argument("--raw-dir", type=Path, help="optional directory with the 11 required FLEX CSVs (accepts expert_scores.csv or scores.csv; PDF optional)")
    args = cli.parse_args(argv)
    report = evaluate()
    if args.raw_dir is not None:
        report["raw_verification"] = verify_raw_dir(args.raw_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else format_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
