"""Six-hypothesis (nine-operator) SMEFT retrieval, provenance, and discrepancy
audit for all six Table-4 sparse SMEFT hypotheses (smeft-1..smeft-6,
arXiv:2608.04100v2).

Pure Python stdlib. When --raw-dir is supplied, hash-checks all 4 pinned
companion files (higgs_EW.json, EWPO.json, higgs_SS.json, retrieval.py at
vsanz/LLM4SMEFT@fb17ec9e8cb8eee8f1b87bf9a26d9bb0607e46a3), reimplements
retrieval.py's ranking logic, and cross-checks selected metadata counts, the
9 operators' statuses/dominant-group shares/truncated PCA diagonals, the 2
dataset residual formulas (z_LEP, z_ATLAS), matching thresholded PCA supports
(|v| >= 0.2), named 10-operator menus, the exhaustive 31+1 group-combination
mutual-exclusion enumeration (with retrieval.py:182-188's max_support=3
guaranteed-support promotion), and the ordinary Fisher top-10 contrast
(max_support=0). Manuscript Table 4/6 and Figure 2 counts are transcribed
constants verified separately from the arXiv PDF/LaTeX source.
"""
from __future__ import annotations

import argparse
import copy
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
from typing import Any, NamedTuple

Z_95 = 1.959963984540054
N_RUNS = 50
PCA_SUPPORT_THRESHOLD = 0.2

# Retrieval provenance (50 runs per model):
# - Tuned retrieval covering both observables (45/50): directly reported (main.tex:653)
# - Tuned EWPO-only retrieval (5/50): directly reported (main.tex:653, 739)
# - Base EWPO-only retrieval (17/50): directly reported (main.tex:739)
# - Remaining base trials (33/50): arithmetic complement (50 - 17)
# - Exact higgs_EW.json file identity in every successful trial: conditional inference
TUNED_BOTH_OBS_RUNS, TUNED_EWPO_ONLY_RUNS = 45, 5
BASE_REMAINING_RUNS, BASE_EWPO_ONLY_RUNS = 33, 17
FIG2_PT_PER_COUNT = 5.93565966
FIG2_SMEFT4_BAR_PT = 201.812428
FIG2_SMEFT5_BAR_PT = 118.713193

UPSTREAM_COMMIT = "fb17ec9e8cb8eee8f1b87bf9a26d9bb0607e46a3"
UPSTREAM_TREE_URL = f"https://github.com/vsanz/LLM4SMEFT/tree/{UPSTREAM_COMMIT}"
SMEFIT_COEFF_DICT_CITATION = (
    "Official SMEFiT coefficient dictionary "
    "(https://lhcfitnikhef.github.io/smefit_release/theory/SMEFT_operators.html) "
    "and WCxf basis translation in LHCfitNikhef/smefit_release (wcxf.py); "
    "Ethier et al., JHEP 11 (2021) 089 [arXiv:2105.00006]; "
    "Giani, Magni & Rojo, Eur. Phys. J. C 83 (2023) 393 [arXiv:2302.06660]; "
    "Celada et al., JHEP 09 (2024) 091 [arXiv:2404.12809]"
)

RETRIEVAL_PY_SPEC: dict[str, Any] = {
    "filename": "retrieval.py",
    "bytes": 17279,
    "sha256": "3e4a5c4c73eb46745febffadf39be0fe8a1c1a10f3e8e8536e27d2f7785a01ba",
}

RECORD_SPECS: dict[str, dict[str, Any]] = {
    "higgs_EW": {
        "filename": "higgs_EW.json",
        "bytes": 66299,
        "sha256": "388067ff2ec061cff9d09226bae7babc197d5498fb4c7726afeacc86c6d848d4",
        "n_groups": 5,
        "n_datasets": 18,
        "n_observables": 214,
        "n_fitted": 37,
        "n_degenerate": 15,
    },
    "EWPO": {
        "filename": "EWPO.json",
        "bytes": 21032,
        "sha256": "aced4eed7b5c3254d7f0b59f0cbc3d583974b464ffe9a56618460426d8e24e85",
        "n_groups": 1,
        "n_datasets": 3,
        "n_observables": 44,
        "n_fitted": 18,
        "n_degenerate": 3,
    },
    "higgs_SS": {
        "filename": "higgs_SS.json",
        "bytes": 14093,
        "sha256": "d737a27cdecf6e50e7db009ba8cf579debef10364546b027f786bfe051e4d993",
        "n_groups": 1,
        "n_datasets": 3,
        "n_observables": 58,
        "n_fitted": 14,
        "n_degenerate": 31,
    },
}

EWPO_PC00_ABOVE_THRESHOLD: tuple[tuple[str, float], ...] = (
    ("OpWB", 0.835),
    ("O3pl2", 0.325),
    ("Oll1221", -0.319),
    ("O3pl1", 0.24),
)

PCA_THRESHOLD_DETAILS: dict[str, Any] = {
    "threshold": PCA_SUPPORT_THRESHOLD,
    "paper_locator": "main.tex:973-974, PDF p. 31",
    "higgs_EW_PC00": {
        "total_stored_loadings": 15,
        "above_threshold_count": 3,
        "above_threshold": [["OpB", 0.616], ["OpG", -0.589], ["OpWB", -0.47]],
    },
    "higgs_EW_PC01": {
        "total_stored_loadings": 21,
        "above_threshold_count": 2,
        "above_threshold": [["OpG", 0.692], ["OpWB", -0.59]],
        "notable_subthreshold": [
            ["O3pl2", -0.191],
            ["Oll1221", 0.186],
            ["OpD", -0.175],
        ],
    },
    "interpretation_note": (
        "Exact thresholded support match (|v| >= 0.2) establishes membership in the "
        "thresholded support only, not eigenvector equality: higgs_EW PC00 stores 15 "
        "loadings (3 with |v| >= 0.2) and PC01 stores 21 loadings (2 with |v| >= 0.2; "
        "notably O3pl2 = -0.191, Oll1221 = +0.186, OpD = -0.175; printed loadings at "
        "main.tex:973-974, PDF p. 31)."
    ),
}

RESIDUAL_CHECKS: dict[str, dict[str, Any]] = {
    "LEP_Brw_2013": {
        "chi2": 7.88,
        "n_data": 3,
        "computed_residual": 1.99225,
        "record_value": 1.99,
        "appendix_a3_reasoning_value": 1.99,
        "appendix_a3_quoted_value": -1.99,
        "sign_mismatch": True,
        "record_locator": "higgs_EW.json:511",
        "paper_locator": "Appendix A.3 (PDF p. 30, main.tex:953)",
        "appendix_a3_caveat": (
            "Appendix A.3 (main.tex:953-954) calls LEP_Brw_2013 the strongest tension "
            "despite |z_ATLAS| = 2.70 > |z_LEP| = 1.99, and claims OpB+OpG+OpWB explains "
            "~100% of this signal even though PCA weight w=1.00 is an eigenvalue "
            "normalization rather than a residual-explanation share. Note also that a "
            "negative goodness-of-fit residual (z_ATLAS = -2.699) indicates "
            "lower-than-expected chi^2 rather than stronger evidence of physical "
            "disagreement or new physics."
        ),
    },
    "ATLAS_STXS_runII_13TeV": {
        "chi2": 13.1,
        "n_data": 36,
        "computed_residual": -2.69879,
        "record_value": -2.7,
        "appendix_a3_quoted_value": -2.7,
        "sign_mismatch": False,
        "record_locator": "higgs_EW.json:519",
        "paper_locator": "Appendix A.3 (PDF p. 30, main.tex:954)",
        "interpretation_note": (
            "A negative goodness-of-fit residual (z_ATLAS = -2.699) indicates "
            "lower-than-expected chi^2 rather than stronger evidence of physical "
            "disagreement or new physics."
        ),
    },
}

RETRIEVAL_MENUS: dict[str, dict[str, Any]] = {
    "EWPO_only": {
        "record": "EWPO",
        "groups": ["EWPO"],
        "true_support": ["Ope", "Ole1111", "Opta"],
        "allowed_menu": [
            "Ope", "Opta", "Ole1111", "OpWB", "Opl1",
            "O3pl1", "O3pl2", "Oll1221", "O3pq", "O3pQ3",
        ],
        "oll1221_rank": 8,
        "oll1221_allowed": True,
    },
    "higgs_EW_EWPO_higgs_SS": {
        "record": "higgs_EW",
        "groups": ["EWPO", "higgs_SS"],
        "true_support": ["Ole1111", "O3pq", "Otap"],
        "allowed_menu": [
            "O3pq", "Otap", "Ole1111", "OpB", "OpWB",
            "OpG", "Opl1", "O3pl1", "Ope", "O3pl2",
        ],
        "oll1221_rank": 11,
        "oll1221_allowed": False,
        "paper_locator": (
            "main.tex:1016-1017, PDF p. 32 "
            "(exact ordered 10-operator normalized retrieval menu)"
        ),
    },
    "higgs_EW_EWPO_higgs_STXS_diff": {
        "record": "higgs_EW",
        "groups": ["EWPO", "higgs_STXS_diff"],
        "true_support": ["Ole1111", "O3pq", "Otap"],
        "allowed_menu": [
            "O3pq", "Ole1111", "Otap", "OpWB", "OpG",
            "Opl1", "OpB", "O3pl1", "Ope", "O3pl2",
        ],
        "oll1221_rank": 11,
        "oll1221_allowed": False,
    },
    "higgs_EW_EWPO_both_higgs": {
        "record": "higgs_EW",
        "groups": ["EWPO", "higgs_SS", "higgs_STXS_diff"],
        "true_support": ["Ole1111", "O3pq", "Otap"],
        "allowed_menu": [
            "O3pq", "Otap", "Ole1111", "OpG", "OpB",
            "OpWB", "Opl1", "O3pl1", "Ope", "O3pl2",
        ],
        "oll1221_rank": 12,
        "oll1221_allowed": False,
        "paper_locator": (
            "same 10-operator set as main.tex:1016-1017 (PDF p. 32); "
            "main.tex:908-909 omits the 3 promoted operators (O3pq, Otap, Ole1111), "
            "and its displayed 7 operators (OpG, OpB, OpWB, Opl1, O3pl1, Ope, O3pl2) "
            "match the reconstructed tail"
        ),
    },
    "higgs_EW_EWPO_higgs_hh": {
        "record": "higgs_EW",
        "groups": ["EWPO", "higgs_hh"],
        "true_support": ["Ole1111", "O3pq", "Otap"],
        "allowed_menu": [
            "O3pq", "Ole1111", "Otap", "OpWB", "Opl1",
            "O3pl1", "Ope", "O3pl2", "Oll1221", "OpD",
        ],
        "oll1221_rank": 9,
        "oll1221_allowed": True,
        "note": (
            "Group-mapping counterexample to blanket higgs_EW exclusion: "
            "EWPO + higgs_hh allows Oll1221 at rank 9 (and smeft-4), while "
            "excluding OpB and OpG (and thus smeft-1)."
        ),
    },
}

EXHAUSTIVE_31_PLUS_EWPO_ENUMERATION: dict[str, Any] = {
    "max_support": 3,
    "n_allowed": 10,
    "higgs_ew_groups": ["higgs_SS", "higgs_STXS_diff", "higgs_hh", "EWPO", "LEP_WW"],
    "total_higgs_ew_nonempty_combinations": 31,
    "total_menus_checked": 32,
    "menus_allowing_both_smeft1_and_smeft4": 0,
    "higgs_ew_smeft1_only_count": 24,
    "higgs_ew_smeft4_only_count": 4,
    "higgs_ew_neither_count": 3,
    "higgs_ew_oll1221_allowed_combinations": [
        {
            "groups": ["EWPO"],
            "oll1221_rank": 9,
            "allows_smeft1": False,
            "allows_smeft4": True,
        },
        {
            "groups": ["EWPO", "LEP_WW"],
            "oll1221_rank": 9,
            "allows_smeft1": False,
            "allows_smeft4": True,
        },
        {
            "groups": ["EWPO", "higgs_hh"],
            "oll1221_rank": 9,
            "allows_smeft1": False,
            "allows_smeft4": True,
        },
        {
            "groups": ["EWPO", "LEP_WW", "higgs_hh"],
            "oll1221_rank": 9,
            "allows_smeft1": False,
            "allows_smeft4": True,
        },
    ],
    "ewpo_only_menu": {
        "groups": ["EWPO"],
        "oll1221_rank": 8,
        "allows_smeft1": False,
        "allows_smeft4": True,
    },
}

ORDINARY_FISHER_NO_SUPPORT_PROMOTION: dict[str, Any] = {
    "max_support": 0,
    "n_allowed": 10,
    "retrieval_py_locator": "retrieval.py:182-188",
    "principal_combined_ew_higgs_oll1221_ranks": {
        "higgs_EW_EWPO_higgs_SS": 8,
        "higgs_EW_EWPO_higgs_STXS_diff": 8,
        "higgs_EW_EWPO_both_higgs": 9,
    },
    "principal_combined_all_permit_both_smeft1_and_smeft4": True,
    "higgs_ew_menus_allowing_both_smeft1_and_smeft4": 12,
    "note": (
        "Mutual exclusion n_1 + n_4 <= 50 depends on retrieval.py:182-188's "
        "guaranteed-support promotion (max_support = 3); with max_support = 0, "
        "ordinary Fisher top-10 places Oll1221 at ranks #8, #8, #9 across the 3 "
        "principal combined EW/Higgs selections, permitting both smeft-1 and smeft-4 "
        "(12/31 higgs_EW combinations overall)."
    ),
}

MEASUREMENT_GROUP_CONSTRAINT_EXPLANATION = (
    "In higgs_EW.json, all reported dominant Fisher shares for OpB (86% higgs_SS, "
    "14% higgs_STXS_diff) and OpG (58% higgs_SS, 42% higgs_STXS_diff) belong to "
    "Higgs measurement groups (dominant-group summaries omit small/rounded shares, "
    "so omitted entries are not proved identically zero), OpWB bridges electroweak "
    "and Higgs groups (63% EWPO, 32% higgs_SS, 5% higgs_STXS_diff), and the six "
    "fermionic/four-lepton operators (O3pl1 99%, O3pq 97%, O3pl2/Ope/Opl1/Oll1221 "
    "100%) have their reported dominant shares overwhelmingly in EWPO. Group-level "
    "Fisher shares cannot isolate individual observables (Gamma_Z vs mu_H)."
)

RAW_DIR_VERIFICATION_SCOPE: tuple[str, ...] = (
    (
        "SHA-256 and byte-size integrity checks on all 4 pinned companion files "
        "(higgs_EW.json, EWPO.json, higgs_SS.json, retrieval.py); retrieval.py is "
        "hash-checked and its ranking logic reimplemented rather than executed"
    ),
    (
        "selected metadata counts (dataset groups, datasets, observables, "
        "fitted/degenerate operator counts) in higgs_EW.json, EWPO.json, higgs_SS.json"
    ),
    (
        "the 9 audited operators' statuses, higgs_EW dominant-group Fisher shares "
        "(null for omitted entries), and truncated PCA diagonals"
    ),
    (
        "the 2 dataset chi2-to-residual formulas: z_LEP = (7.88-3)/sqrt(6) = +1.99225 "
        "and z_ATLAS = (13.1-36)/sqrt(72) = -2.69879 (plus EWPO.json cross-check)"
    ),
    (
        "matching thresholded PCA supports (|v| >= 0.2), EWPO PC00 support, and "
        "higgs_EW PC00/PC01 stored-loading counts (15 and 21) and sub-threshold loadings"
    ),
    (
        "the 5 named 10-operator menus, the exhaustive 31+1 group-combination "
        "mutual-exclusion enumeration (max_support=3), and the max_support=0 ordinary "
        "Fisher top-10 contrast"
    ),
)


class OperatorSpec(NamedTuple):
    name: str
    warsaw_convention: str
    sector: str
    higgs_ew_status: str
    ewpo_status: str
    higgs_ss_status: str
    ewpo_share: Fraction | None
    higgs_ss_share: Fraction | None
    higgs_stxs_share: Fraction | None
    pca_diag_higgs_ew: float
    pca_diag_ewpo: float | None
    pca_diag_higgs_ss: float | None


class HypothesisSpec(NamedTuple):
    task_id: str
    rank: int
    operators: tuple[str, ...]
    tuned_runs: int
    base_table6_runs: int
    base_fig2_runs: int
    matching_pca_direction: str


F = Fraction

OPERATORS: dict[str, OperatorSpec] = {
    "OpB": OperatorSpec(
        "OpB", "Q_phiB (bosonic Higgs-hypercharge)", "bosonic-higgs",
        "fitted", "absent", "fitted",
        None, F(86, 100), F(14, 100),
        288745.5, None, 235485.4,
    ),
    "OpG": OperatorSpec(
        "OpG", "Q_phiG (bosonic Higgs-gluon)", "bosonic-higgs",
        "fitted", "absent", "fitted",
        None, F(58, 100), F(42, 100),
        349301.0, None, 205851.7,
    ),
    "OpWB": OperatorSpec(
        "OpWB", "Q_phiWB (bosonic EW-Higgs mixing)", "bosonic-ew-higgs",
        "fitted", "fitted", "fitted",
        F(63, 100), F(32, 100), F(5, 100),
        236410.1, 146190.4, 72051.5,
    ),
    "O3pl1": OperatorSpec(
        "O3pl1", "Q_phil^(3),11 (1st-gen lepton triplet; enters G_F input shift)",
        "fermionic-ew", "fitted", "fitted", "fitted",
        F(99, 100), None, None,
        35337.6, 33213.1, 2.0,
    ),
    "O3pl2": OperatorSpec(
        "O3pl2", "Q_phil^(3),22 (2nd-gen lepton triplet; enters G_F input shift)",
        "fermionic-ew", "fitted", "fitted", "degenerate",
        F(1), None, None,
        31017.5, 30481.0, None,
    ),
    "O3pq": OperatorSpec(
        "O3pq",
        (
            "c3pq: sum_{i=1,2} (Q_{phi q,ii}^{(1)} + Q_{phi q,ii}^{(3)}) at fixed "
            "cpqMi = C_{phi q}^{(1)} - C_{phi q}^{(3)} (not triplet Q_{phi q}^{(3)} "
            "alone; affects smeft-2, smeft-6)"
        ),
        "fermionic-ew-vh", "fitted", "fitted", "fitted",
        F(97, 100), None, None,
        21698.2, 21525.5, 119.7,
    ),
    "Ope": OperatorSpec(
        "Ope", "Q_phie,11 (1st-gen right-handed electron current)", "fermionic-ew",
        "fitted", "fitted", "degenerate",
        F(1), None, None,
        31520.4, 30984.1, None,
    ),
    "Opl1": OperatorSpec(
        "Opl1",
        (
            "Q_phil^(1),11 (SU(2)_L singlet contraction of 1st-gen left-handed "
            "lepton-doublet current)"
        ),
        "fermionic-ew", "fitted", "fitted", "degenerate",
        F(1), None, None,
        46381.6, 45537.3, None,
    ),
    "Oll1221": OperatorSpec(
        "Oll1221", "cll1221 = 1/2 * ll_1221 in WCxf (4-lepton G_F input shift)",
        "four-lepton-gf", "fitted", "fitted", "degenerate",
        F(1), None, None,
        24820.9, 24817.2, None,
    ),
}

HYPOTHESES: tuple[HypothesisSpec, ...] = (
    HypothesisSpec(
        "smeft-1", 1, ("OpB", "OpG", "OpWB"), 45, 33, 33,
        "higgs_EW PC00 exact thresholded support match (|v| >= 0.2) (sv=5.83e+05, w=1.00)",
    ),
    HypothesisSpec(
        "smeft-2", 2, ("O3pl1", "O3pq", "Ope"), 25, 25, 25,
        "higgs_EW PC03 (sv=9.50e+04, w=0.40) / EWPO PC01 (sv=9.35e+04, w=0.68) subset",
    ),
    HypothesisSpec(
        "smeft-3", 3, ("OpG", "OpWB"), 20, 24, 24,
        "higgs_EW PC01 exact thresholded support match (|v| >= 0.2) (sv=2.57e+05, w=0.66)",
    ),
    HypothesisSpec(
        "smeft-4", 4, ("O3pl2", "Oll1221", "OpWB"), 5, 20, 34,
        "EWPO PC00 top-3 (sv=2.03e+05, w=1.00; 4th op O3pl1=+0.240)",
    ),
    HypothesisSpec(
        "smeft-5", 5, ("O3pl1", "Ope", "Opl1"), 1, 34, 20,
        "higgs_EW PC03 (sv=9.50e+04, w=0.40) / EWPO PC01 (sv=9.35e+04, w=0.68) top-3",
    ),
    HypothesisSpec(
        "smeft-6", 6, ("O3pl2", "O3pq"), 1, 0, 0,
        "higgs_EW PC04 (sv=3.22e+04, w=0.24) / EWPO PC02 (sv=3.17e+04, w=0.40) top-2",
    ),
)


def min_nullity_for_scalar_obs(k_ops: int, n_obs: int = 2) -> int:
    """Assumption-free rank-nullity lower bound dim ker J >= max(0, k - n_obs)."""
    if k_ops < 0 or n_obs < 0:
        raise ValueError("k_ops and n_obs must be non-negative")
    return max(0, k_ops - n_obs)


def wilson_ci(k: int, n: int, z: float = Z_95) -> tuple[float, float]:
    """Two-sided Wilson score 95% CI assuming independent-run binomial sampling."""
    if n <= 0 or not (0 <= k <= n):
        raise ValueError("require 0 <= k <= n and n > 0")
    p, z2 = k / n, z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z2 / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def combinatorics_eq27(n_ops: int, s_max: int) -> int:
    """Exact Eq. (2.7) (PDF p. 6) hypothesis count sum_{k=1}^{s_max} C(n_ops, k)."""
    return sum(math.comb(n_ops, k) for k in range(1, s_max + 1))


def dataset_gof_residual(chi2: float, n_data: int) -> float:
    """Dataset goodness-of-fit residual (chi2 - n_data) / sqrt(2 * n_data)."""
    if n_data <= 0:
        raise ValueError("n_data must be positive")
    return (chi2 - n_data) / math.sqrt(2.0 * n_data)


def compute_conditional_incompatibility(
    n1_runs: int, n4_runs: int, n_runs: int = N_RUNS
) -> dict[str, int]:
    """Compute n_1 + n_4 and excess above the mutual-exclusion upper bound n_runs."""
    if any(type(x) is not int for x in (n1_runs, n4_runs, n_runs)):
        raise ValueError("run counts must be integers")
    if n_runs <= 0 or not (0 <= n1_runs <= n_runs and 0 <= n4_runs <= n_runs):
        raise ValueError("each count must lie between zero and the positive number of runs")
    total = n1_runs + n4_runs
    return {
        "n1_plus_n4": total,
        "max_under_mutual_exclusion": n_runs,
        "excess": max(0, total - n_runs),
    }


def _record_status(record: dict[str, Any], op: str) -> str:
    md = record["fit_metadata"]
    if op in md["coefficients_fitted"]:
        return "fitted"
    return "degenerate" if op in md["coefficients_degenerate"] else "absent"


def _relative_widths(record: dict[str, Any]) -> dict[str, float]:
    md, fr = record["fit_metadata"], record["fit_results"]
    out: dict[str, float] = {}
    for op in md["coefficients_fitted"]:
        lo, hi = fr["operator_bounds_95"][op]
        prior = md["coefficient_priors"][op]
        pw = float(prior["max"]) - float(prior["min"])
        out[op] = (hi - lo) / pw if pw > 0 else math.inf
    return out


def _fisher_diagonal(record: dict[str, Any]) -> dict[str, float]:
    ops = record["fit_metadata"]["coefficients_fitted"]
    diag = {o: 0.0 for o in ops}
    for pc in record.get("pca", {}).get("principal_components", []):
        sv = float(pc["singular_value"])
        for o, v in pc["coefficients"].items():
            if o in diag:
                diag[o] += sv * float(v) * float(v)
    return diag


def _pca_diag(record: dict[str, Any], op: str) -> float:
    total = sum(
        float(pc["singular_value"]) * (float(pc["coefficients"].get(op, 0.0)) ** 2)
        for pc in record["pca"]["principal_components"]
    )
    return round(total, 1)


def reconstruct_retrieval_menu(
    record: dict[str, Any],
    groups: set[str] | None = None,
    max_support: int = 3,
    n_allowed: int = 10,
) -> dict[str, Any]:
    """Reconstruct retrieval.py's group-weighted Fisher ranking + guaranteed support."""
    md, fr = record["fit_metadata"], record["fit_results"]
    rel = _relative_widths(record)
    active = fr.get("active_operators") or [o for o, r in rel.items() if r < 0.5]
    true_support = sorted(active, key=lambda o: rel[o])[:max_support]

    ops = md["coefficients_fitted"]
    diag = _fisher_diagonal(record)
    if not any(diag.values()):
        ranked = sorted(ops, key=lambda o: rel[o])
    else:
        fractions = record.get("fisher_information", {}).get(
            "dominant_dataset_groups_by_operator", {}
        )

        def score(o: str) -> float:
            s = diag[o]
            if groups and o in fractions:
                s *= sum(v for g, v in fractions[o].items() if g in groups)
            return s

        ranked = sorted(ops, key=lambda o: -score(o))

    full_order = (
        [o for o in ranked if o in true_support]
        + [o for o in ranked if o not in true_support]
    )
    allowed = full_order[: max(n_allowed, len(true_support))]
    oll_rank = (full_order.index("Oll1221") + 1) if "Oll1221" in full_order else None
    return {
        "true_support": true_support,
        "allowed_menu": allowed,
        "full_order": full_order,
        "oll1221_rank": oll_rank,
        "oll1221_allowed": "Oll1221" in allowed,
    }


def enumerate_group_menus(
    higgs_ew: dict[str, Any],
    ewpo: dict[str, Any],
    max_support: int = 3,
    n_allowed: int = 10,
) -> dict[str, Any]:
    """Enumerate all 31 nonempty higgs_EW group subsets + EWPO-only for smeft-1/4."""
    s1 = {"OpB", "OpG", "OpWB"}
    s4 = {"O3pl2", "Oll1221", "OpWB"}
    groups = list(higgs_ew["fit_metadata"]["dataset_groups"].keys())

    both_count = 0
    s1_only_count = 0
    s4_only_count = 0
    neither_count = 0
    oll_allowed_combos: list[dict[str, Any]] = []

    for r in range(1, len(groups) + 1):
        for combo in itertools.combinations(groups, r):
            res = reconstruct_retrieval_menu(
                higgs_ew, set(combo), max_support=max_support, n_allowed=n_allowed
            )
            menu_set = set(res["allowed_menu"])
            has1 = s1.issubset(menu_set)
            has4 = s4.issubset(menu_set)
            if has1 and has4:
                both_count += 1
            elif has1:
                s1_only_count += 1
            elif has4:
                s4_only_count += 1
            else:
                neither_count += 1
            if res["oll1221_allowed"]:
                oll_allowed_combos.append(
                    {
                        "groups": sorted(combo),
                        "oll1221_rank": res["oll1221_rank"],
                        "allows_smeft1": has1,
                        "allows_smeft4": has4,
                    }
                )

    oll_allowed_combos.sort(key=lambda item: (len(item["groups"]), item["groups"]))
    ewpo_res = reconstruct_retrieval_menu(
        ewpo, {"EWPO"}, max_support=max_support, n_allowed=n_allowed
    )
    ewpo_set = set(ewpo_res["allowed_menu"])
    ewpo_has1 = s1.issubset(ewpo_set)
    ewpo_has4 = s4.issubset(ewpo_set)
    if ewpo_has1 and ewpo_has4:
        both_count += 1

    total_nonempty = (
        s1_only_count
        + s4_only_count
        + neither_count
        + (both_count - int(ewpo_has1 and ewpo_has4))
    )
    return {
        "max_support": max_support,
        "n_allowed": n_allowed,
        "higgs_ew_groups": groups,
        "total_higgs_ew_nonempty_combinations": total_nonempty,
        "total_menus_checked": total_nonempty + 1,
        "menus_allowing_both_smeft1_and_smeft4": both_count,
        "higgs_ew_smeft1_only_count": s1_only_count,
        "higgs_ew_smeft4_only_count": s4_only_count,
        "higgs_ew_neither_count": neither_count,
        "higgs_ew_oll1221_allowed_combinations": oll_allowed_combos,
        "ewpo_only_menu": {
            "groups": ["EWPO"],
            "oll1221_rank": ewpo_res["oll1221_rank"],
            "allows_smeft1": ewpo_has1,
            "allows_smeft4": ewpo_has4,
        },
    }


def derive_matching_pca_direction(
    operators: tuple[str, ...],
    higgs_ew: dict[str, Any],
    ewpo: dict[str, Any],
    threshold: float = PCA_SUPPORT_THRESHOLD,
) -> str:
    """Derive the matching leading thresholded PCA direction from higgs_EW and EWPO."""
    target = set(operators)
    k = len(target)

    def extract_pcs(
        rec: dict[str, Any],
    ) -> list[tuple[str, float, float, list[tuple[str, float]]]]:
        pcs = rec.get("pca", {}).get("principal_components", [])
        sv0 = float(pcs[0]["singular_value"]) if pcs else 1.0
        out = []
        for pc in pcs[:6]:
            sv = float(pc["singular_value"])
            w = round(math.sqrt(sv / sv0), 2) if sv0 else 0.0
            items = sorted(
                (
                    (o, float(v))
                    for o, v in pc["coefficients"].items()
                    if abs(float(v)) >= threshold
                ),
                key=lambda kv: (-abs(kv[1]), kv[0]),
            )
            out.append((pc["pc"], sv, w, items))
        return out

    h_pcs, e_pcs = extract_pcs(higgs_ew), extract_pcs(ewpo)
    for rec_name, pcs in (("higgs_EW", h_pcs), ("EWPO", e_pcs)):
        for pc_id, sv, w, items in pcs:
            if {o for o, _ in items} == target:
                return (
                    f"{rec_name} {pc_id} exact thresholded support match "
                    f"(|v| >= {threshold:g}) (sv={sv:.2e}, w={w:.2f})"
                )

    h_top = next(
        (
            (pc_id, sv, w, items)
            for pc_id, sv, w, items in h_pcs
            if len(items) >= k and {o for o, _ in items[:k]} == target
        ),
        None,
    )
    e_top = next(
        (
            (pc_id, sv, w, items)
            for pc_id, sv, w, items in e_pcs
            if len(items) >= k and {o for o, _ in items[:k]} == target
        ),
        None,
    )
    if h_top and e_top:
        return (
            f"higgs_EW {h_top[0]} (sv={h_top[1]:.2e}, w={h_top[2]:.2f}) / "
            f"EWPO {e_top[0]} (sv={e_top[1]:.2e}, w={e_top[2]:.2f}) top-{k}"
        )
    if e_top:
        extra = (
            f"; 4th op {e_top[3][k][0]}={e_top[3][k][1]:+.3f}"
            if len(e_top[3]) > k
            else ""
        )
        return f"EWPO {e_top[0]} top-{k} (sv={e_top[1]:.2e}, w={e_top[2]:.2f}{extra})"
    if h_top:
        return f"higgs_EW {h_top[0]} top-{k} (sv={h_top[1]:.2e}, w={h_top[2]:.2f})"

    h_sub = next(
        (
            (pc_id, sv, w)
            for pc_id, sv, w, items in h_pcs
            if target.issubset({o for o, _ in items})
        ),
        None,
    )
    e_sub = next(
        (
            (pc_id, sv, w)
            for pc_id, sv, w, items in e_pcs
            if target.issubset({o for o, _ in items})
        ),
        None,
    )
    if h_sub and e_sub:
        return (
            f"higgs_EW {h_sub[0]} (sv={h_sub[1]:.2e}, w={h_sub[2]:.2f}) / "
            f"EWPO {e_sub[0]} (sv={e_sub[1]:.2e}, w={e_sub[2]:.2f}) subset"
        )
    raise ValueError(f"No matching leading PCA direction found for {operators}")


def _verify_file_integrity(path: Path, expected_bytes: int, expected_sha256: str) -> bytes:
    if not path.is_file():
        raise FileNotFoundError(f"Required companion file missing: {path}")
    data = path.read_bytes()
    if len(data) != expected_bytes:
        raise ValueError(f"{path.name} byte size mismatch: {len(data)} != {expected_bytes}")
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha256:
        raise ValueError(f"{path.name} SHA-256 mismatch: {digest} != {expected_sha256}")
    return data


def verify_raw_dir(
    raw_dir: Path,
    record_specs: dict[str, dict[str, Any]] | None = None,
    retrieval_spec: dict[str, Any] | None = None,
    pca_threshold: float | None = None,
) -> None:
    """Strictly verify sizes, SHA-256 digests, metrics, residuals, PCA supports, and menus."""
    record_specs = RECORD_SPECS if record_specs is None else record_specs
    retrieval_spec = RETRIEVAL_PY_SPEC if retrieval_spec is None else retrieval_spec
    pca_threshold = PCA_SUPPORT_THRESHOLD if pca_threshold is None else pca_threshold
    _verify_file_integrity(
        raw_dir / retrieval_spec["filename"],
        retrieval_spec["bytes"],
        retrieval_spec["sha256"],
    )

    loaded: dict[str, dict[str, Any]] = {}
    for key, spec in record_specs.items():
        data = _verify_file_integrity(
            raw_dir / spec["filename"], spec["bytes"], spec["sha256"]
        )
        rec = json.loads(data.decode("utf-8"))
        md, fr = rec["fit_metadata"], rec["fit_results"]
        counts = (
            len(md["dataset_groups"]),
            len(md["datasets"]),
            fr["n_observables"],
            len(md["coefficients_fitted"]),
            len(md["coefficients_degenerate"]),
        )
        expected = (
            spec["n_groups"],
            spec["n_datasets"],
            spec["n_observables"],
            spec["n_fitted"],
            spec["n_degenerate"],
        )
        if counts != expected:
            raise ValueError(
                f"{spec['filename']} metadata counts mismatch: {counts} != {expected}"
            )
        loaded[key] = rec

    for name, op in OPERATORS.items():
        statuses = (
            _record_status(loaded["higgs_EW"], name),
            _record_status(loaded["EWPO"], name),
            _record_status(loaded["higgs_SS"], name),
        )
        if statuses != (op.higgs_ew_status, op.ewpo_status, op.higgs_ss_status):
            raise ValueError(f"{name} status mismatch: {statuses}")
        ddg = loaded["higgs_EW"]["fisher_information"][
            "dominant_dataset_groups_by_operator"
        ].get(name, {})
        for grp, exp_share in (
            ("EWPO", op.ewpo_share),
            ("higgs_SS", op.higgs_ss_share),
            ("higgs_STXS_diff", op.higgs_stxs_share),
        ):
            if exp_share is None:
                if grp in ddg:
                    raise ValueError(
                        f"{name} unexpected dominant-group share for {grp}: {ddg[grp]}"
                    )
            elif grp not in ddg or Fraction(str(ddg[grp])) != exp_share:
                raise ValueError(
                    f"{name} higgs_EW share mismatch for {grp}: "
                    f"{ddg.get(grp)} != {exp_share}"
                )
        for key, exp_diag in (
            ("higgs_EW", op.pca_diag_higgs_ew),
            ("EWPO", op.pca_diag_ewpo),
            ("higgs_SS", op.pca_diag_higgs_ss),
        ):
            got_diag = _pca_diag(loaded[key], name)
            if (exp_diag is None and got_diag != 0.0) or (
                exp_diag is not None and got_diag != exp_diag
            ):
                raise ValueError(
                    f"{name} truncated PCA diag mismatch in {key}: "
                    f"{got_diag} != {exp_diag}"
                )

    ewpo_pc00 = loaded["EWPO"]["pca"]["principal_components"][0]["coefficients"]
    ewpo_pc00_above = tuple(
        sorted(
            ((k, v) for k, v in ewpo_pc00.items() if abs(v) >= pca_threshold),
            key=lambda kv: (-abs(kv[1]), kv[0]),
        )
    )
    if ewpo_pc00_above != EWPO_PC00_ABOVE_THRESHOLD:
        raise ValueError("EWPO PC00 thresholded support mismatch")

    hew_pcs = loaded["higgs_EW"]["pca"]["principal_components"]
    for idx, key in ((0, "higgs_EW_PC00"), (1, "higgs_EW_PC01")):
        coeffs = hew_pcs[idx]["coefficients"]
        spec_pc = PCA_THRESHOLD_DETAILS[key]
        if len(coeffs) != spec_pc["total_stored_loadings"]:
            raise ValueError(
                f"{key} stored loading count mismatch: "
                f"{len(coeffs)} != {spec_pc['total_stored_loadings']}"
            )
        above = [
            [k, v]
            for k, v in sorted(
                ((k, v) for k, v in coeffs.items() if abs(v) >= pca_threshold),
                key=lambda kv: (-abs(kv[1]), kv[0]),
            )
        ]
        if above != spec_pc["above_threshold"]:
            raise ValueError(
                f"{key} thresholded support mismatch: "
                f"{above} != {spec_pc['above_threshold']}"
            )
        for op_name, exp_val in spec_pc.get("notable_subthreshold", []):
            if coeffs.get(op_name) != exp_val:
                raise ValueError(
                    f"{key} sub-threshold loading mismatch for {op_name}: "
                    f"{coeffs.get(op_name)} != {exp_val}"
                )

    fr_hew = loaded["higgs_EW"]["fit_results"]
    res_vals = fr_hew["dataset_goodness_of_fit_residual"]["values"]
    chi2_map = fr_hew["chi2_by_dataset"]
    for ds_name, info in RESIDUAL_CHECKS.items():
        if res_vals[ds_name] != info["record_value"]:
            raise ValueError(
                f"higgs_EW residual mismatch for {ds_name}: "
                f"{res_vals[ds_name]} != {info['record_value']}"
            )
        entry = chi2_map[ds_name]
        if (entry["chi2"], entry["n_data"]) != (info["chi2"], info["n_data"]):
            raise ValueError(f"higgs_EW chi2/n_data mismatch for {ds_name}: {entry}")
        z_calc = dataset_gof_residual(entry["chi2"], entry["n_data"])
        if (
            round(z_calc, 5) != info["computed_residual"]
            or round(z_calc, 2) != info["record_value"]
        ):
            raise ValueError(f"higgs_EW computed residual mismatch for {ds_name}: {z_calc}")

    ewpo_fr = loaded["EWPO"]["fit_results"]
    lep_info = RESIDUAL_CHECKS["LEP_Brw_2013"]
    if ewpo_fr["dataset_goodness_of_fit_residual"]["values"]["LEP_Brw_2013"] != (
        lep_info["record_value"]
    ):
        raise ValueError("EWPO residual mismatch for LEP_Brw_2013")
    ewpo_lep = ewpo_fr["chi2_by_dataset"]["LEP_Brw_2013"]
    if (ewpo_lep["chi2"], ewpo_lep["n_data"]) != (lep_info["chi2"], lep_info["n_data"]):
        raise ValueError(f"EWPO chi2/n_data mismatch for LEP_Brw_2013: {ewpo_lep}")

    for h in HYPOTHESES:
        derived = derive_matching_pca_direction(
            h.operators, loaded["higgs_EW"], loaded["EWPO"], threshold=pca_threshold
        )
        if derived != h.matching_pca_direction:
            raise ValueError(
                f"{h.task_id} matching PCA direction mismatch: "
                f"{derived!r} != {h.matching_pca_direction!r}"
            )

    for label, spec in RETRIEVAL_MENUS.items():
        got = reconstruct_retrieval_menu(loaded[spec["record"]], groups=set(spec["groups"]))
        for field in ("true_support", "allowed_menu", "oll1221_rank", "oll1221_allowed"):
            if got[field] != spec[field]:
                raise ValueError(
                    f"Retrieval menu mismatch for {label}.{field}: "
                    f"{got[field]} != {spec[field]}"
                )

    enum_got = enumerate_group_menus(loaded["higgs_EW"], loaded["EWPO"])
    if enum_got != EXHAUSTIVE_31_PLUS_EWPO_ENUMERATION:
        raise ValueError(
            "31+1 group-combination enumeration mismatch: "
            f"{enum_got} != {EXHAUSTIVE_31_PLUS_EWPO_ENUMERATION}"
        )

    ord_ranks = ORDINARY_FISHER_NO_SUPPORT_PROMOTION[
        "principal_combined_ew_higgs_oll1221_ranks"
    ]
    for label, exp_rank in ord_ranks.items():
        spec = RETRIEVAL_MENUS[label]
        got_ord = reconstruct_retrieval_menu(
            loaded[spec["record"]],
            groups=set(spec["groups"]),
            max_support=0,
            n_allowed=10,
        )
        if got_ord["oll1221_rank"] != exp_rank or not got_ord["oll1221_allowed"]:
            raise ValueError(
                f"Ordinary Fisher (max_support=0) mismatch for {label}: "
                f"{got_ord['oll1221_rank']} != {exp_rank}"
            )
        menu_set = set(got_ord["allowed_menu"])
        if not (
            {"OpB", "OpG", "OpWB"}.issubset(menu_set)
            and {"O3pl2", "Oll1221", "OpWB"}.issubset(menu_set)
        ):
            raise ValueError(
                f"Ordinary Fisher (max_support=0) for {label} did not permit "
                "both smeft-1 and smeft-4"
            )
    ord_enum = enumerate_group_menus(
        loaded["higgs_EW"], loaded["EWPO"], max_support=0, n_allowed=10
    )
    exp_ord_both = ORDINARY_FISHER_NO_SUPPORT_PROMOTION[
        "higgs_ew_menus_allowing_both_smeft1_and_smeft4"
    ]
    if ord_enum["menus_allowing_both_smeft1_and_smeft4"] != exp_ord_both:
        raise ValueError(
            "Ordinary Fisher (max_support=0) enumeration mismatch: "
            f"{ord_enum['menus_allowing_both_smeft1_and_smeft4']} != {exp_ord_both}"
        )


def audit_hypothesis(h: HypothesisSpec) -> dict[str, Any]:
    specs = [OPERATORS[name] for name in h.operators]
    k = len(specs)
    min_null2 = min_nullity_for_scalar_obs(k, 2)
    absent_ewpo = [s.name for s in specs if s.ewpo_status == "absent"]
    requires_higgs_ew = bool(absent_ewpo)
    tuned_cond = Fraction(h.tuned_runs, TUNED_BOTH_OBS_RUNS) if requires_higgs_ew else None
    base_cond = (
        Fraction(h.base_table6_runs, BASE_REMAINING_RUNS) if requires_higgs_ew else None
    )
    ci_lo, ci_hi = wilson_ci(h.tuned_runs, N_RUNS)
    b6_lo, b6_hi = wilson_ci(h.base_table6_runs, N_RUNS)
    bf2_lo, bf2_hi = wilson_ci(h.base_fig2_runs, N_RUNS)
    ewpo_mean = sum((s.ewpo_share or F(0)) for s in specs) / k
    higgs_mean = (
        sum(((s.higgs_ss_share or F(0)) + (s.higgs_stxs_share or F(0))) for s in specs)
        / k
    )
    return {
        "task_id": h.task_id,
        "rank": h.rank,
        "operators": list(h.operators),
        "k_operators": k,
        "min_nullity_2obs": min_null2,
        "automatically_underdetermined_2obs": min_null2 > 0,
        "tuned_runs": h.tuned_runs,
        "tuned_rate": str(Fraction(h.tuned_runs, N_RUNS)),
        "tuned_wilson95_marginal_iid": [round(ci_lo, 6), round(ci_hi, 6)],
        "base_table6_runs": h.base_table6_runs,
        "base_table6_wilson95_marginal_iid": [round(b6_lo, 6), round(b6_hi, 6)],
        "base_fig2_runs": h.base_fig2_runs,
        "base_fig2_wilson95_marginal_iid": [round(bf2_lo, 6), round(bf2_hi, 6)],
        "fig2_table6_mismatch": h.base_table6_runs != h.base_fig2_runs,
        "absent_from_ewpo_ops": absent_ewpo,
        "requires_higgs_ew_retrieval": requires_higgs_ew,
        "tuned_rate_given_higgs_ew": str(tuned_cond) if tuned_cond is not None else None,
        "base_rate_given_higgs_ew": str(base_cond) if base_cond is not None else None,
        "higgs_ew_statuses": {s.name: s.higgs_ew_status for s in specs},
        "ewpo_statuses": {s.name: s.ewpo_status for s in specs},
        "higgs_ss_statuses": {s.name: s.higgs_ss_status for s in specs},
        "higgs_ss_degenerate_ops": [
            s.name for s in specs if s.higgs_ss_status == "degenerate"
        ],
        "descriptive_unweighted_mean_ewpo_share": round(float(ewpo_mean), 6),
        "descriptive_unweighted_mean_higgs_share": round(float(higgs_mean), 6),
        "matching_pca_direction": h.matching_pca_direction,
    }


def _build_incompatibility_note(
    smeft1: HypothesisSpec,
    smeft4: HypothesisSpec,
    incompat_t6: dict[str, int],
    incompat_f2: dict[str, int],
) -> str:
    enum_info = EXHAUSTIVE_31_PLUS_EWPO_ENUMERATION
    ord_ranks = ORDINARY_FISHER_NO_SUPPORT_PROMOTION[
        "principal_combined_ew_higgs_oll1221_ranks"
    ]
    hh_rank = RETRIEVAL_MENUS["higgs_EW_EWPO_higgs_hh"]["oll1221_rank"]
    return (
        f"Across all {enum_info['total_higgs_ew_nonempty_combinations']} nonempty "
        f"higgs_EW group combinations plus EWPO-only ({enum_info['total_menus_checked']} "
        f"menus total, max_support={enum_info['max_support']}, "
        f"{enum_info['n_allowed']}-operator menu in pinned vsanz/LLM4SMEFT@fb17ec9), "
        f"EWPO + higgs_hh places Oll1221 at rank {hh_rank} (allowed), proving "
        "group-mapping assumptions matter rather than a blanket exclusion from higgs_EW; "
        f"however, {enum_info['menus_allowing_both_smeft1_and_smeft4']} menus permit "
        "both smeft-1 (OpB+OpG+OpWB) and smeft-4 (O3pl2+Oll1221+OpWB). This mutual "
        "exclusion depends critically on retrieval.py:182-188's guaranteed-support "
        f"promotion (max_support = {enum_info['max_support']}): without guaranteed-support "
        "promotion (max_support = 0), ordinary Fisher-weighted top-10 ranking places "
        f"Oll1221 at ranks #{ord_ranks['higgs_EW_EWPO_higgs_SS']}, "
        f"#{ord_ranks['higgs_EW_EWPO_higgs_STXS_diff']}, "
        f"#{ord_ranks['higgs_EW_EWPO_both_higgs']} across the 3 principal combined "
        "EW/Higgs selections, permitting both smeft-1 and smeft-4. Under one validated "
        f"max_support={enum_info['max_support']} {enum_info['n_allowed']}-operator menu "
        f"per run, n_1 + n_4 <= {N_RUNS}, which is conditionally incompatible with base "
        f"Qwen3 Table 6 ({smeft1.base_table6_runs} + {smeft4.base_table6_runs} = "
        f"{incompat_t6['n1_plus_n4']}, excess {incompat_t6['excess']}) and Figure 2 "
        f"({smeft1.base_fig2_runs} + {smeft4.base_fig2_runs} = "
        f"{incompat_f2['n1_plus_n4']}, excess {incompat_f2['excess']}). This reflects the "
        "pinned companion code (fb17ec9) and cannot by itself identify what differed in "
        "the unobserved experimental run execution."
    )


def run_benchmark(raw_dir: str | Path | None = None) -> dict[str, Any]:
    raw_verified = False
    if raw_dir is not None:
        verify_raw_dir(Path(raw_dir))
        raw_verified = True
    rows = [audit_hypothesis(h) for h in HYPOTHESES]
    tuned_listed = sum(h.tuned_runs for h in HYPOTHESES)
    base_listed = sum(h.base_table6_runs for h in HYPOTHESES)
    top3_tuned = sum(h.tuned_runs for h in HYPOTHESES[:3])
    smeft1 = next(h for h in HYPOTHESES if h.task_id == "smeft-1")
    smeft4 = next(h for h in HYPOTHESES if h.task_id == "smeft-4")
    incompat_t6 = compute_conditional_incompatibility(
        smeft1.base_table6_runs, smeft4.base_table6_runs, N_RUNS
    )
    incompat_f2 = compute_conditional_incompatibility(
        smeft1.base_fig2_runs, smeft4.base_fig2_runs, N_RUNS
    )
    provenance_table = [
        {
            "metric": (
                f"Tuned retrieval covering both observables "
                f"({TUNED_BOTH_OBS_RUNS}/{N_RUNS})"
            ),
            "count": TUNED_BOTH_OBS_RUNS,
            "out_of": N_RUNS,
            "classification": "Directly reported",
            "basis": "main.tex:653",
        },
        {
            "metric": f"Tuned EWPO-only retrieval ({TUNED_EWPO_ONLY_RUNS}/{N_RUNS})",
            "count": TUNED_EWPO_ONLY_RUNS,
            "out_of": N_RUNS,
            "classification": "Directly reported",
            "basis": "main.tex:653, 739",
        },
        {
            "metric": f"Base EWPO-only retrieval ({BASE_EWPO_ONLY_RUNS}/{N_RUNS})",
            "count": BASE_EWPO_ONLY_RUNS,
            "out_of": N_RUNS,
            "classification": "Directly reported",
            "basis": "main.tex:739",
        },
        {
            "metric": f"Remaining base trials ({BASE_REMAINING_RUNS}/{N_RUNS})",
            "count": BASE_REMAINING_RUNS,
            "out_of": N_RUNS,
            "classification": "Arithmetic complement",
            "basis": f"{N_RUNS} - {BASE_EWPO_ONLY_RUNS}",
        },
        {
            "metric": "Exact higgs_EW.json file identity in every successful trial",
            "count": None,
            "out_of": None,
            "classification": "Conditional inference",
            "basis": "Two-record selection model (per-run logs unpublished)",
        },
    ]
    return {
        "source": (
            f"arXiv:2608.04100v2 (Hammad & Sanz, 2026) + "
            f"vsanz/LLM4SMEFT@{UPSTREAM_COMMIT}"
        ),
        "benchmark_scope": (
            "six-hypothesis (nine-operator) SMEFT retrieval, provenance, and "
            "discrepancy audit (smeft-1..smeft-6)"
        ),
        "upstream_tree_url": UPSTREAM_TREE_URL,
        "warsaw_basis_reference": SMEFIT_COEFF_DICT_CITATION,
        "raw_verification_performed": raw_verified,
        "reproducibility_scope": {
            "raw_dir_verification_scope": list(RAW_DIR_VERIFICATION_SCOPE),
            "manuscript_transcribed_constants": (
                "Table 4 tuned counts, Table 6 base counts, and Figure 2 (figs/eval.pdf) "
                "bar counts are transcribed constants verified separately from the "
                "arXiv PDF/LaTeX source."
            ),
        },
        "n_runs": N_RUNS,
        "companion_records": {
            **copy.deepcopy(RECORD_SPECS),
            "retrieval_py": copy.deepcopy(RETRIEVAL_PY_SPEC),
        },
        "measurement_group_constraints": MEASUREMENT_GROUP_CONSTRAINT_EXPLANATION,
        "pca_threshold_details": copy.deepcopy(PCA_THRESHOLD_DETAILS),
        "retrieval_accounting": {
            "tuned_both_observables_runs": TUNED_BOTH_OBS_RUNS,
            "tuned_ewpo_only_runs": TUNED_EWPO_ONLY_RUNS,
            "base_ewpo_only_runs": BASE_EWPO_ONLY_RUNS,
            "base_remaining_runs": BASE_REMAINING_RUNS,
            "provenance_classification": provenance_table,
            "retrieval_counts_locator": (
                f"main.tex:653 (directly reports {TUNED_BOTH_OBS_RUNS}/{N_RUNS} tuned "
                f"fits covering both observables and {TUNED_EWPO_ONLY_RUNS}/{N_RUNS} "
                f"tuned EWPO-only fallbacks); main.tex:739 (directly reports "
                f"{BASE_EWPO_ONLY_RUNS}/{N_RUNS} base and {TUNED_EWPO_ONLY_RUNS}/"
                f"{N_RUNS} tuned EWPO-only fallbacks)"
            ),
            "retrieval_improvement_locator": "main.tex:741-742",
            "table4_exhaustiveness_locator": (
                f"main.tex:653 (Table 4 summarises all distinct hypotheses across the "
                f"{N_RUNS} runs)"
            ),
            "tuned_listed_occurrences": tuned_listed,
            "tuned_listed_mean_per_run": str(Fraction(tuned_listed, N_RUNS)),
            "tuned_rank1_occurrence_share": round(
                HYPOTHESES[0].tuned_runs / tuned_listed, 6
            ),
            "tuned_top3_occurrence_share": round(top3_tuned / tuned_listed, 6),
            "base_table6_listed_occurrences": base_listed,
            "base_table6_listed_mean_per_run": str(Fraction(base_listed, N_RUNS)),
            "ewpo_pc00_above_threshold": [[k, v] for k, v in EWPO_PC00_ABOVE_THRESHOLD],
            "selection_model_caveat": (
                f"main.tex:653 directly reports {TUNED_BOTH_OBS_RUNS}/{N_RUNS} tuned "
                f"retrievals covering both observables and {TUNED_EWPO_ONLY_RUNS}/"
                f"{N_RUNS} tuned EWPO-only fallbacks (also main.tex:739); main.tex:739 "
                f"directly reports {BASE_EWPO_ONLY_RUNS}/{N_RUNS} base EWPO-only "
                f"fallbacks, leaving {BASE_REMAINING_RUNS}/{N_RUNS} remaining base "
                f"trials by arithmetic complement ({N_RUNS} - {BASE_EWPO_ONLY_RUNS}). "
                "Identifying the retrieved combined record specifically as higgs_EW.json "
                "in every successful trial is a conditional inference and cannot "
                "independently certify unobserved run-level history."
            ),
            "wilson_ci_assumption": (
                "Marginal 95% Wilson score intervals assume independent-run binomial "
                "sampling; paired rank comparisons require unpublished joint run counts."
            ),
        },
        "retrieval_menus": copy.deepcopy(RETRIEVAL_MENUS),
        "exhaustive_group_menu_enumeration": copy.deepcopy(
            EXHAUSTIVE_31_PLUS_EWPO_ENUMERATION
        ),
        "ordinary_fisher_no_support_promotion": copy.deepcopy(
            ORDINARY_FISHER_NO_SUPPORT_PROMOTION
        ),
        "combinatorics_eq27": {
            "locator": "Eq. (2.7), PDF p. 6",
            "N52_s3": combinatorics_eq27(52, 3),
            "N52_s4": combinatorics_eq27(52, 4),
        },
        "discrepancies": {
            "fig2_table6_swapped_tasks": [
                r["task_id"] for r in rows if r["fig2_table6_mismatch"]
            ],
            "fig2_scale_pt_per_count": FIG2_PT_PER_COUNT,
            "fig2_swapped_bar_heights_pt": {
                "smeft-4": FIG2_SMEFT4_BAR_PT,
                "smeft-5": FIG2_SMEFT5_BAR_PT,
            },
            "fig2_table6_base_counts": {
                r["task_id"]: {
                    "table6": r["base_table6_runs"],
                    "fig2": r["base_fig2_runs"],
                }
                for r in rows
                if r["fig2_table6_mismatch"]
            },
            "appendix_a3_residuals": copy.deepcopy(RESIDUAL_CHECKS),
            "smeft4_unexplained_base_appearances": {
                "oll1221_allowed_in_ewpo_only": (
                    RETRIEVAL_MENUS["EWPO_only"]["oll1221_allowed"]
                ),
                "oll1221_allowed_in_higgs_ew_ewpo_ss_or_stxs": any(
                    RETRIEVAL_MENUS[k]["oll1221_allowed"]
                    for k in (
                        "higgs_EW_EWPO_higgs_SS",
                        "higgs_EW_EWPO_higgs_STXS_diff",
                        "higgs_EW_EWPO_both_higgs",
                    )
                ),
                "oll1221_allowed_in_higgs_ew_ewpo_higgs_hh": (
                    RETRIEVAL_MENUS["higgs_EW_EWPO_higgs_hh"]["oll1221_allowed"]
                ),
                "menus_allowing_both_smeft1_and_smeft4_across_31_plus_ewpo": (
                    EXHAUSTIVE_31_PLUS_EWPO_ENUMERATION[
                        "menus_allowing_both_smeft1_and_smeft4"
                    ]
                ),
                "ordinary_fisher_no_support_promotion_oll1221_ranks": copy.deepcopy(
                    ORDINARY_FISHER_NO_SUPPORT_PROMOTION[
                        "principal_combined_ew_higgs_oll1221_ranks"
                    ]
                ),
                "ordinary_fisher_no_support_promotion_menus_allowing_both": (
                    ORDINARY_FISHER_NO_SUPPORT_PROMOTION[
                        "higgs_ew_menus_allowing_both_smeft1_and_smeft4"
                    ]
                ),
                "conditional_bound_n1_plus_n4_le": N_RUNS,
                "base_smeft1_count": smeft1.base_table6_runs,
                "base_fig2_smeft1_count": smeft1.base_fig2_runs,
                "base_table6_smeft4_count": smeft4.base_table6_runs,
                "base_fig2_smeft4_count": smeft4.base_fig2_runs,
                "base_table6_n1_plus_n4": incompat_t6["n1_plus_n4"],
                "base_fig2_n1_plus_n4": incompat_f2["n1_plus_n4"],
                "min_unexplained_table6": incompat_t6["excess"],
                "min_unexplained_fig2": incompat_f2["excess"],
                "base_ewpo_only_runs": BASE_EWPO_ONLY_RUNS,
                "note": _build_incompatibility_note(
                    smeft1, smeft4, incompat_t6, incompat_f2
                ),
            },
        },
        "two_obs_non_underdetermined_cardinality_tasks": [
            r["task_id"] for r in rows if r["min_nullity_2obs"] == 0
        ],
        "operators": {
            name: {
                "warsaw_convention": op.warsaw_convention,
                "sector": op.sector,
                "statuses": {
                    "higgs_EW": op.higgs_ew_status,
                    "EWPO": op.ewpo_status,
                    "higgs_SS": op.higgs_ss_status,
                },
                "higgs_ew_dominant_group_shares": {
                    "EWPO": float(op.ewpo_share) if op.ewpo_share is not None else None,
                    "higgs_SS": (
                        float(op.higgs_ss_share)
                        if op.higgs_ss_share is not None
                        else None
                    ),
                    "higgs_STXS_diff": (
                        float(op.higgs_stxs_share)
                        if op.higgs_stxs_share is not None
                        else None
                    ),
                },
                "truncated_pca_diag_scores": {
                    "higgs_EW": op.pca_diag_higgs_ew,
                    "EWPO": op.pca_diag_ewpo,
                    "higgs_SS": op.pca_diag_higgs_ss,
                },
            }
            for name, op in OPERATORS.items()
        },
        "hypotheses": rows,
    }


def format_table(report: dict[str, Any]) -> str:
    acc = report["retrieval_accounting"]
    disc = report["discrepancies"]
    menus = report["retrieval_menus"]
    lep = disc["appendix_a3_residuals"]["LEP_Brw_2013"]
    s4 = disc["smeft4_unexplained_base_appearances"]
    enum_info = report["exhaustive_group_menu_enumeration"]
    ord_info = report["ordinary_fisher_no_support_promotion"]
    ord_ranks = ord_info["principal_combined_ew_higgs_oll1221_ranks"]
    n_runs = report["n_runs"]
    raw_status = (
        "performed (--raw-dir)"
        if report["raw_verification_performed"]
        else "not performed (offline embedded constants)"
    )
    header = (
        "Task     Rank  Operators                 k  minNull(2obs)  Tuned   "
        "Wilson95%(iid)   Base(T6/F2)  EWPO-abs  higgs_SS-deg     "
        "MeanEWPO%  MeanHiggs%  Matching thresholded PCA direction"
    )
    lines = [
        (
            "SMEFT Six-Hypothesis (Nine-Operator) Retrieval, Provenance & "
            f"Discrepancy Audit ({report['source']})"
        ),
        f"Raw-dir verification: {raw_status}",
        (
            f"Runs: {n_runs} | Directly reported: tuned both-obs="
            f"{acc['tuned_both_observables_runs']}/{n_runs} (main.tex:653), "
            f"tuned EWPO-only={acc['tuned_ewpo_only_runs']}/{n_runs} "
            f"(main.tex:653, 739), base EWPO-only={acc['base_ewpo_only_runs']}/"
            f"{n_runs} (main.tex:739) | Arithmetic complement: base remaining="
            f"{acc['base_remaining_runs']}/{n_runs} "
            f"({n_runs} - {acc['base_ewpo_only_runs']}) | Conditional inference: "
            "exact higgs_EW.json identity in every successful trial"
        ),
        (
            "Listed run occurrences (Table 4 tuned-model hypotheses): "
            f"tuned={acc['tuned_listed_occurrences']} (exhaustive per main.tex:653; "
            f"rank1={acc['tuned_rank1_occurrence_share']:.2%}, "
            f"top3={acc['tuned_top3_occurrence_share']:.2%}), "
            f"base(Table 6)={acc['base_table6_listed_occurrences']} | "
            f"Eq.(2.7) PDF p.6 N=52: s<=3 -> {report['combinatorics_eq27']['N52_s3']}, "
            f"s<=4 -> {report['combinatorics_eq27']['N52_s4']}"
        ),
        (
            "10-op retrieval menus (max_support=3; Oll1221 rank): "
            f"EWPO-only=#{menus['EWPO_only']['oll1221_rank']} (allowed), "
            f"higgs_EW(EWPO+hh)=#{menus['higgs_EW_EWPO_higgs_hh']['oll1221_rank']} "
            "(allowed; excludes smeft-1), "
            f"higgs_EW(EWPO+SS)=#{menus['higgs_EW_EWPO_higgs_SS']['oll1221_rank']} "
            "(excluded, matches main.tex:1016-1017, PDF p.32), "
            f"higgs_EW(EWPO+STXS)=#"
            f"{menus['higgs_EW_EWPO_higgs_STXS_diff']['oll1221_rank']} (excluded), "
            f"higgs_EW(EWPO+both)=#{menus['higgs_EW_EWPO_both_higgs']['oll1221_rank']} "
            "(excluded; main.tex:908-909 omits 3 promoted ops, tail matches)"
        ),
        (
            f"31+1 group-menu mutual exclusion ({enum_info['total_menus_checked']} "
            "menus, retrieval.py:182-188 max_support=3): "
            f"both(smeft-1 & smeft-4)="
            f"{enum_info['menus_allowing_both_smeft1_and_smeft4']} => "
            f"n_1 + n_4 <= {n_runs} (conditional on pinned fb17ec9 menu); "
            "without support promotion (max_support=0), ordinary Fisher top-10 ranks "
            f"Oll1221 at #{ord_ranks['higgs_EW_EWPO_higgs_SS']}, "
            f"#{ord_ranks['higgs_EW_EWPO_higgs_STXS_diff']}, "
            f"#{ord_ranks['higgs_EW_EWPO_both_higgs']} across the 3 principal combined "
            f"selections, permitting both "
            f"({ord_info['higgs_ew_menus_allowing_both_smeft1_and_smeft4']}/31 "
            f"higgs_EW menus); Base n_1+n_4 = {s4['base_table6_n1_plus_n4']} "
            f"(Tab.6, excess {s4['min_unexplained_table6']}) / "
            f"{s4['base_fig2_n1_plus_n4']} (Fig.2, excess {s4['min_unexplained_fig2']})"
        ),
        (
            f"Discrepancies: Fig.2 ({disc['fig2_scale_pt_per_count']} pt/count) vs "
            f"Table 6 swap ({', '.join(disc['fig2_table6_swapped_tasks'])}); "
            f"LEP_Brw_2013 residual {lep['record_value']:+.2f} "
            f"(z={lep['computed_residual']:+.5f}, higgs_EW.json:511) vs "
            f"{lep['appendix_a3_quoted_value']:+.2f} (main.tex:953; App.A.3 also calls "
            "LEP strongest despite |z_ATLAS|=2.70 > |z_LEP|=1.99, though negative "
            "z_ATLAS=-2.699 indicates lower-than-expected chi^2)"
        ),
        "",
        header,
        "-" * 225,
    ]
    for r in report["hypotheses"]:
        ops = "+".join(r["operators"])
        lo, hi = r["tuned_wilson95_marginal_iid"]
        bstr = (
            f"{r['base_table6_runs']:2d}/{r['base_fig2_runs']:2d}"
            + ("*" if r["fig2_table6_mismatch"] else " ")
        )
        ewpo_abs = ",".join(r["absent_from_ewpo_ops"]) or "-"
        hss_deg = ",".join(r["higgs_ss_degenerate_ops"]) or "-"
        lines.append(
            f"{r['task_id']:7s}  {r['rank']:4d}  {ops:24s}  {r['k_operators']}  "
            f">= {r['min_nullity_2obs']}           {r['tuned_runs']:2d}/{n_runs}  "
            f"[{lo:.3f}, {hi:.3f}]  {bstr:11s}  {ewpo_abs:8s}  {hss_deg:15s}  "
            f"{100 * r['descriptive_unweighted_mean_ewpo_share']:9.1f}  "
            f"{100 * r['descriptive_unweighted_mean_higgs_share']:10.1f}  "
            f"{r['matching_pca_direction']}"
        )
    lines.append("")
    lines.append(
        "Notes: "
        + report["measurement_group_constraints"]
        + " Descriptive MeanEWPO%/MeanHiggs% columns are unweighted per-hypothesis means "
        "treating omitted dominant-group shares (null in --json) as 0 "
        "(zero-imputation convention). "
        + report["pca_threshold_details"]["interpretation_note"]
        + " Elementary algebraic counting bound only (dim ker J >= max(0, k-2); "
        "k<=2 avoids automatic nullity): "
        + ", ".join(report["two_obs_non_underdetermined_cardinality_tasks"])
        + " (* marks Fig.2/Table 6 base-count swap)."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit all 6 Table-4 SMEFT hypotheses (six-hypothesis, nine-operator SMEFT "
            "retrieval, provenance, and discrepancy audit; arXiv:2608.04100v2)."
        )
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report.")
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help=(
            "Directory with higgs_EW.json, EWPO.json, higgs_SS.json, and retrieval.py "
            "to strictly verify."
        ),
    )
    args = parser.parse_args(argv)
    report = run_benchmark(raw_dir=args.raw_dir)
    print(json.dumps(report, indent=2) if args.json else format_table(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
