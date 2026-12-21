"""Independent unit tests for tools/smeft_benchmark.py (-I -O safe).

Expected constants, Warsaw/SMEFiT conventions, operator metadata, counts,
Wilson CIs (n=50, 45, 33), PCA directions, retrieval menus, 31+1 enumerations,
and synthetic raw fixtures are defined independently of tools.smeft_benchmark
internals, with modular negative controls covering all verification boundaries.
"""
from __future__ import annotations

import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import smeft_benchmark as sb  # noqa: E402

EXPECTED_UPSTREAM_COMMIT = "fb17ec9e8cb8eee8f1b87bf9a26d9bb0607e46a3"
EXPECTED_UPSTREAM_URL = (
    f"https://github.com/vsanz/LLM4SMEFT/tree/{EXPECTED_UPSTREAM_COMMIT}"
)

EXPECTED_COMPANION_FILES = {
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
    "retrieval_py": {
        "filename": "retrieval.py",
        "bytes": 17279,
        "sha256": "3e4a5c4c73eb46745febffadf39be0fe8a1c1a10f3e8e8536e27d2f7785a01ba",
    },
}

EXPECTED_WARSAW_CONVENTIONS = {
    "OpB": "Q_phiB (bosonic Higgs-hypercharge)",
    "OpG": "Q_phiG (bosonic Higgs-gluon)",
    "OpWB": "Q_phiWB (bosonic EW-Higgs mixing)",
    "O3pl1": "Q_phil^(3),11 (1st-gen lepton triplet; enters G_F input shift)",
    "O3pl2": "Q_phil^(3),22 (2nd-gen lepton triplet; enters G_F input shift)",
    "O3pq": (
        "c3pq: sum_{i=1,2} (Q_{phi q,ii}^{(1)} + Q_{phi q,ii}^{(3)}) at fixed "
        "cpqMi = C_{phi q}^{(1)} - C_{phi q}^{(3)} (not triplet Q_{phi q}^{(3)} "
        "alone; affects smeft-2, smeft-6)"
    ),
    "Ope": "Q_phie,11 (1st-gen right-handed electron current)",
    "Opl1": (
        "Q_phil^(1),11 (SU(2)_L singlet contraction of 1st-gen left-handed "
        "lepton-doublet current)"
    ),
    "Oll1221": "cll1221 = 1/2 * ll_1221 in WCxf (4-lepton G_F input shift)",
}

EXPECTED_SECTORS = {
    "OpB": "bosonic-higgs",
    "OpG": "bosonic-higgs",
    "OpWB": "bosonic-ew-higgs",
    "O3pl1": "fermionic-ew",
    "O3pl2": "fermionic-ew",
    "O3pq": "fermionic-ew-vh",
    "Ope": "fermionic-ew",
    "Opl1": "fermionic-ew",
    "Oll1221": "four-lepton-gf",
}

EXPECTED_OPERATOR_STATUSES = {
    "OpB": {"higgs_EW": "fitted", "EWPO": "absent", "higgs_SS": "fitted"},
    "OpG": {"higgs_EW": "fitted", "EWPO": "absent", "higgs_SS": "fitted"},
    "OpWB": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "fitted"},
    "O3pl1": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "fitted"},
    "O3pl2": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "degenerate"},
    "O3pq": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "fitted"},
    "Ope": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "degenerate"},
    "Opl1": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "degenerate"},
    "Oll1221": {"higgs_EW": "fitted", "EWPO": "fitted", "higgs_SS": "degenerate"},
}

EXPECTED_DOMINANT_SHARES = {
    "OpB": {"EWPO": None, "higgs_SS": 0.86, "higgs_STXS_diff": 0.14},
    "OpG": {"EWPO": None, "higgs_SS": 0.58, "higgs_STXS_diff": 0.42},
    "OpWB": {"EWPO": 0.63, "higgs_SS": 0.32, "higgs_STXS_diff": 0.05},
    "O3pl1": {"EWPO": 0.99, "higgs_SS": None, "higgs_STXS_diff": None},
    "O3pl2": {"EWPO": 1.0, "higgs_SS": None, "higgs_STXS_diff": None},
    "O3pq": {"EWPO": 0.97, "higgs_SS": None, "higgs_STXS_diff": None},
    "Ope": {"EWPO": 1.0, "higgs_SS": None, "higgs_STXS_diff": None},
    "Opl1": {"EWPO": 1.0, "higgs_SS": None, "higgs_STXS_diff": None},
    "Oll1221": {"EWPO": 1.0, "higgs_SS": None, "higgs_STXS_diff": None},
}

EXPECTED_PCA_DIAGS = {
    "OpB": {"higgs_EW": 288745.5, "EWPO": None, "higgs_SS": 235485.4},
    "OpG": {"higgs_EW": 349301.0, "EWPO": None, "higgs_SS": 205851.7},
    "OpWB": {"higgs_EW": 236410.1, "EWPO": 146190.4, "higgs_SS": 72051.5},
    "O3pl1": {"higgs_EW": 35337.6, "EWPO": 33213.1, "higgs_SS": 2.0},
    "O3pl2": {"higgs_EW": 31017.5, "EWPO": 30481.0, "higgs_SS": None},
    "O3pq": {"higgs_EW": 21698.2, "EWPO": 21525.5, "higgs_SS": 119.7},
    "Ope": {"higgs_EW": 31520.4, "EWPO": 30984.1, "higgs_SS": None},
    "Opl1": {"higgs_EW": 46381.6, "EWPO": 45537.3, "higgs_SS": None},
    "Oll1221": {"higgs_EW": 24820.9, "EWPO": 24817.2, "higgs_SS": None},
}

EXPECTED_HYPOTHESES = {
    "smeft-1": {
        "rank": 1,
        "operators": ["OpB", "OpG", "OpWB"],
        "k": 3,
        "min_null": 1,
        "tuned": 45,
        "tuned_rate": "9/10",
        "tuned_ci": [0.786398, 0.956524],
        "t6": 33,
        "t6_ci": [0.521538, 0.775631],
        "f2": 33,
        "f2_ci": [0.521538, 0.775631],
        "ewpo_abs": ["OpB", "OpG"],
        "requires_higgs_ew": True,
        "tuned_cond": "1",
        "base_cond": "1",
        "hss_deg": [],
        "mean_ewpo": 0.21,
        "mean_higgs": 0.79,
        "pca": (
            "higgs_EW PC00 exact thresholded support match "
            "(|v| >= 0.2) (sv=5.83e+05, w=1.00)"
        ),
    },
    "smeft-2": {
        "rank": 2,
        "operators": ["O3pl1", "O3pq", "Ope"],
        "k": 3,
        "min_null": 1,
        "tuned": 25,
        "tuned_rate": "1/2",
        "tuned_ci": [0.366445, 0.633555],
        "t6": 25,
        "t6_ci": [0.366445, 0.633555],
        "f2": 25,
        "f2_ci": [0.366445, 0.633555],
        "ewpo_abs": [],
        "requires_higgs_ew": False,
        "tuned_cond": None,
        "base_cond": None,
        "hss_deg": ["Ope"],
        "mean_ewpo": round((0.99 + 0.97 + 1.0) / 3, 6),
        "mean_higgs": 0.0,
        "pca": (
            "higgs_EW PC03 (sv=9.50e+04, w=0.40) / "
            "EWPO PC01 (sv=9.35e+04, w=0.68) subset"
        ),
    },
    "smeft-3": {
        "rank": 3,
        "operators": ["OpG", "OpWB"],
        "k": 2,
        "min_null": 0,
        "tuned": 20,
        "tuned_rate": "2/5",
        "tuned_ci": [0.276084, 0.538186],
        "t6": 24,
        "t6_ci": [0.347971, 0.614883],
        "f2": 24,
        "f2_ci": [0.347971, 0.614883],
        "ewpo_abs": ["OpG"],
        "requires_higgs_ew": True,
        "tuned_cond": "4/9",
        "base_cond": "8/11",
        "hss_deg": [],
        "mean_ewpo": 0.315,
        "mean_higgs": 0.685,
        "pca": (
            "higgs_EW PC01 exact thresholded support match "
            "(|v| >= 0.2) (sv=2.57e+05, w=0.66)"
        ),
    },
    "smeft-4": {
        "rank": 4,
        "operators": ["O3pl2", "Oll1221", "OpWB"],
        "k": 3,
        "min_null": 1,
        "tuned": 5,
        "tuned_rate": "1/10",
        "tuned_ci": [0.043476, 0.213602],
        "t6": 20,
        "t6_ci": [0.276084, 0.538186],
        "f2": 34,
        "f2_ci": [0.541897, 0.792418],
        "ewpo_abs": [],
        "requires_higgs_ew": False,
        "tuned_cond": None,
        "base_cond": None,
        "hss_deg": ["O3pl2", "Oll1221"],
        "mean_ewpo": round((1.0 + 1.0 + 0.63) / 3, 6),
        "mean_higgs": round(0.37 / 3, 6),
        "pca": "EWPO PC00 top-3 (sv=2.03e+05, w=1.00; 4th op O3pl1=+0.240)",
    },
    "smeft-5": {
        "rank": 5,
        "operators": ["O3pl1", "Ope", "Opl1"],
        "k": 3,
        "min_null": 1,
        "tuned": 1,
        "tuned_rate": "1/50",
        "tuned_ci": [0.003539, 0.104954],
        "t6": 34,
        "t6_ci": [0.541897, 0.792418],
        "f2": 20,
        "f2_ci": [0.276084, 0.538186],
        "ewpo_abs": [],
        "requires_higgs_ew": False,
        "tuned_cond": None,
        "base_cond": None,
        "hss_deg": ["Ope", "Opl1"],
        "mean_ewpo": round((0.99 + 1.0 + 1.0) / 3, 6),
        "mean_higgs": 0.0,
        "pca": (
            "higgs_EW PC03 (sv=9.50e+04, w=0.40) / "
            "EWPO PC01 (sv=9.35e+04, w=0.68) top-3"
        ),
    },
    "smeft-6": {
        "rank": 6,
        "operators": ["O3pl2", "O3pq"],
        "k": 2,
        "min_null": 0,
        "tuned": 1,
        "tuned_rate": "1/50",
        "tuned_ci": [0.003539, 0.104954],
        "t6": 0,
        "t6_ci": [0.0, 0.071348],
        "f2": 0,
        "f2_ci": [0.0, 0.071348],
        "ewpo_abs": [],
        "requires_higgs_ew": False,
        "tuned_cond": None,
        "base_cond": None,
        "hss_deg": ["O3pl2"],
        "mean_ewpo": 0.985,
        "mean_higgs": 0.0,
        "pca": (
            "higgs_EW PC04 (sv=3.22e+04, w=0.24) / "
            "EWPO PC02 (sv=3.17e+04, w=0.40) top-2"
        ),
    },
}

EXPECTED_MENUS = {
    "EWPO_only": (
        "EWPO",
        ["EWPO"],
        ["Ope", "Ole1111", "Opta"],
        [
            "Ope", "Opta", "Ole1111", "OpWB", "Opl1",
            "O3pl1", "O3pl2", "Oll1221", "O3pq", "O3pQ3",
        ],
        8,
        True,
    ),
    "higgs_EW_EWPO_higgs_SS": (
        "higgs_EW",
        ["EWPO", "higgs_SS"],
        ["Ole1111", "O3pq", "Otap"],
        [
            "O3pq", "Otap", "Ole1111", "OpB", "OpWB",
            "OpG", "Opl1", "O3pl1", "Ope", "O3pl2",
        ],
        11,
        False,
    ),
    "higgs_EW_EWPO_higgs_STXS_diff": (
        "higgs_EW",
        ["EWPO", "higgs_STXS_diff"],
        ["Ole1111", "O3pq", "Otap"],
        [
            "O3pq", "Ole1111", "Otap", "OpWB", "OpG",
            "Opl1", "OpB", "O3pl1", "Ope", "O3pl2",
        ],
        11,
        False,
    ),
    "higgs_EW_EWPO_both_higgs": (
        "higgs_EW",
        ["EWPO", "higgs_SS", "higgs_STXS_diff"],
        ["Ole1111", "O3pq", "Otap"],
        [
            "O3pq", "Otap", "Ole1111", "OpG", "OpB",
            "OpWB", "Opl1", "O3pl1", "Ope", "O3pl2",
        ],
        12,
        False,
    ),
    "higgs_EW_EWPO_higgs_hh": (
        "higgs_EW",
        ["EWPO", "higgs_hh"],
        ["Ole1111", "O3pq", "Otap"],
        [
            "O3pq", "Ole1111", "Otap", "OpWB", "Opl1",
            "O3pl1", "Ope", "O3pl2", "Oll1221", "OpD",
        ],
        9,
        True,
    ),
}

EXPECTED_31_PLUS_EWPO_ENUMERATION = {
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

EXPECTED_PROVENANCE_ROWS = [
    ("Tuned retrieval covering both observables (45/50)", 45, 50, "Directly reported", "main.tex:653"),
    ("Tuned EWPO-only retrieval (5/50)", 5, 50, "Directly reported", "main.tex:653, 739"),
    ("Base EWPO-only retrieval (17/50)", 17, 50, "Directly reported", "main.tex:739"),
    ("Remaining base trials (33/50)", 33, 50, "Arithmetic complement", "50 - 17"),
    (
        "Exact higgs_EW.json file identity in every successful trial",
        None,
        None,
        "Conditional inference",
        "Two-record selection model (per-run logs unpublished)",
    ),
]


def _make_independent_raw_fixture(root: Path) -> tuple[dict[str, dict], dict]:
    """Build non-circular synthetic SMEFiT JSONs + retrieval.py from independent data."""
    def build_pcs(
        leading: list[tuple[str, float, dict[str, float]]],
        target_diags: dict[str, float],
    ) -> list[dict]:
        pcs = [
            {"pc": pc_id, "singular_value": sv, "coefficients": coeffs}
            for pc_id, sv, coeffs in leading
        ]
        acc = {o: 0.0 for o in target_diags}
        for _, sv, coeffs in leading:
            for o, v in coeffs.items():
                if o in acc:
                    acc[o] += sv * v * v
        for idx, (o, target) in enumerate(target_diags.items(), start=len(pcs)):
            rem = round(target - acc[o], 6)
            if rem < 0:
                raise AssertionError(f"Negative remainder for {o}: {rem}")
            pcs.append({"pc": f"PC{idx:02d}", "singular_value": rem, "coefficients": {o: 1.0}})
        return pcs

    hew_diags = {
        "OpG": 349301.0, "OpB": 288745.5, "OpWB": 236410.1, "Opl1": 46381.6,
        "O3pl1": 35337.6, "Ope": 31520.4, "O3pl2": 31017.5, "OpW": 26666.0,
        "Oll1221": 24820.9, "O3pq": 21698.2, "OpD": 21479.6, "O3pQ3": 10633.2,
        "Otap": 3858.2, "Ole1111": 162.3, "OWWW": 7.2, "Op": 0.1,
    }
    hew_ddg = {
        **{
            k: {g: v for g, v in shares.items() if v is not None}
            for k, shares in EXPECTED_DOMINANT_SHARES.items()
        },
        "OpW": {"higgs_SS": 0.86, "higgs_STXS_diff": 0.14},
        "OpD": {"EWPO": 1.0},
        "O3pQ3": {"EWPO": 1.0},
        "Otap": {"higgs_SS": 0.99},
        "Ole1111": {"EWPO": 1.0},
        "OWWW": {"LEP_WW": 1.0},
        "Op": {"higgs_hh": 1.0},
    }
    hew_rws = {
        "Ole1111": 0.02885, "O3pq": 0.1165, "Otap": 0.175,
        "O3pl1": 0.305, "Oll1221": 0.337, "OpWB": 0.41375, "O3pl2": 0.457,
    }
    # Heterogeneous prior widths so replacing prior widths with a constant changes support.
    hew_pws = {
        "Ole1111": 200.0, "O3pq": 100.0, "Otap": 80.0,
        "O3pl1": 2.0, "Oll1221": 4.0, "OpWB": 5.0, "O3pl2": 10.0,
    }
    dummy_ops = [f"A_f{i:02d}" for i in range(37 - len(hew_diags))]
    hew_fitted = sorted(list(hew_diags) + dummy_ops)
    pc00_coeffs = {
        "OpB": 0.616, "OpG": -0.589, "OpWB": -0.47,
        **{dummy_ops[i]: 0.01 for i in range(12)},
    }
    pc01_coeffs = {
        "OpG": 0.692, "OpWB": -0.59,
        "O3pl2": -0.191, "Oll1221": 0.186, "OpD": -0.175,
        **{dummy_ops[i]: 0.01 for i in range(16)},
    }
    hew_pcs = build_pcs(
        [
            ("PC00", 583000.0, pc00_coeffs),
            ("PC01", 257000.0, pc01_coeffs),
            (
                "PC02",
                148000.0,
                {
                    "OpB": -0.632, "OpG": -0.402, "OpWB": -0.306, "O3pl2": -0.262,
                    "Oll1221": 0.26, "O3pl1": -0.254, "OpD": -0.242,
                },
            ),
            ("PC03", 95000.0, {"Opl1": -0.681, "O3pl1": -0.428, "Ope": 0.42, "O3pq": 0.231}),
            (
                "PC04",
                32200.0,
                {
                    "O3pq": -0.587, "O3pl2": 0.407, "Opl2": 0.326, "O3pQ3": -0.304,
                    "OpWB": -0.252, "Opmu": -0.251, "Ope": 0.207,
                },
            ),
            ("PC05", 12300.0, {"Ope": -0.685, "OpD": -0.454, "Opl1": -0.246, "O3pl2": 0.239}),
        ],
        hew_diags,
    )

    ewpo_diags = {
        "OpWB": 146190.4, "Opl1": 45537.3, "O3pl1": 33213.1, "Ope": 30984.1,
        "O3pl2": 30481.0, "Oll1221": 24817.2, "O3pq": 21525.5, "O3pQ3": 10338.5,
        "Opl2": 6757.7, "Opta": 3538.8, "Ole1111": 167.6,
    }
    ewpo_rws = {
        "Ope": 0.0205, "Ole1111": 0.0288, "Opta": 0.0415,
        "O3pQ3": 0.061, "OpWB": 0.06175, "O3pq": 0.206,
    }
    ewpo_pws = {
        "Ope": 100.0, "Ole1111": 200.0, "Opta": 80.0,
        "O3pQ3": 2.0, "OpWB": 4.0, "O3pq": 6.0,
    }
    ewpo_fitted = sorted(
        list(ewpo_diags) + [f"A_ew{i:02d}" for i in range(18 - len(ewpo_diags))]
    )
    ewpo_pcs = build_pcs(
        [
            ("PC00", 203000.0, {"OpWB": 0.835, "O3pl2": 0.325, "Oll1221": -0.319, "O3pl1": 0.24}),
            ("PC01", 93500.0, {"Opl1": -0.676, "O3pl1": -0.461, "Ope": 0.436, "O3pq": 0.258}),
            (
                "PC02",
                31700.0,
                {
                    "O3pq": -0.608, "O3pl2": 0.429, "Opl2": 0.307, "O3pQ3": -0.292,
                    "OpWB": -0.28, "Opmu": -0.237, "Ope": 0.214,
                },
            ),
        ],
        ewpo_diags,
    )

    hss_diags = {
        "OpB": 235485.4, "OpG": 205851.7, "OpWB": 72051.5, "O3pq": 119.7, "O3pl1": 2.0,
    }
    hss_fitted = sorted(
        list(hss_diags) + [f"A_hss{i:02d}" for i in range(14 - len(hss_diags))]
    )
    hss_degen = ["O3pl2", "Ope", "Opl1", "Oll1221"] + [f"hss_d{i}" for i in range(27)]
    hss_pcs = build_pcs([], hss_diags)

    records = {
        "higgs_EW": {
            "fit_metadata": {
                "dataset_groups": {
                    g: [] for g in ("higgs_SS", "higgs_STXS_diff", "higgs_hh", "EWPO", "LEP_WW")
                },
                "datasets": [f"d{i}" for i in range(18)],
                "coefficients_fitted": hew_fitted,
                "coefficients_degenerate": [f"hew_d{i}" for i in range(15)],
                "coefficient_priors": {
                    o: {"min": -0.5 * hew_pws.get(o, 20.0), "max": 0.5 * hew_pws.get(o, 20.0)}
                    for o in hew_fitted
                },
            },
            "fit_results": {
                "n_observables": 214,
                "active_operators": list(hew_rws),
                "operator_bounds_95": {
                    o: [0.0, hew_pws.get(o, 20.0) * hew_rws.get(o, 0.9)]
                    for o in hew_fitted
                },
                "chi2_by_dataset": {
                    "LEP_Brw_2013": {"n_data": 3, "chi2": 7.88},
                    "ATLAS_STXS_runII_13TeV": {"n_data": 36, "chi2": 13.1},
                },
                "dataset_goodness_of_fit_residual": {
                    "values": {"LEP_Brw_2013": 1.99, "ATLAS_STXS_runII_13TeV": -2.7}
                },
            },
            "pca": {"principal_components": hew_pcs},
            "fisher_information": {"dominant_dataset_groups_by_operator": hew_ddg},
        },
        "EWPO": {
            "fit_metadata": {
                "dataset_groups": {"EWPO": []},
                "datasets": ["LEP_Brw_2013", "d1", "d2"],
                "coefficients_fitted": ewpo_fitted,
                "coefficients_degenerate": [f"ewpo_d{i}" for i in range(3)],
                "coefficient_priors": {
                    o: {"min": -0.5 * ewpo_pws.get(o, 20.0), "max": 0.5 * ewpo_pws.get(o, 20.0)}
                    for o in ewpo_fitted
                },
            },
            "fit_results": {
                "n_observables": 44,
                "active_operators": list(ewpo_rws),
                "operator_bounds_95": {
                    o: [0.0, ewpo_pws.get(o, 20.0) * ewpo_rws.get(o, 0.9)]
                    for o in ewpo_fitted
                },
                "chi2_by_dataset": {"LEP_Brw_2013": {"n_data": 3, "chi2": 7.88}},
                "dataset_goodness_of_fit_residual": {"values": {"LEP_Brw_2013": 1.99}},
            },
            "pca": {"principal_components": ewpo_pcs},
            "fisher_information": {
                "dominant_dataset_groups_by_operator": {o: {"EWPO": 1.0} for o in ewpo_diags}
            },
        },
        "higgs_SS": {
            "fit_metadata": {
                "dataset_groups": {"higgs_SS": []},
                "datasets": ["d0", "d1", "d2"],
                "coefficients_fitted": hss_fitted,
                "coefficients_degenerate": hss_degen,
                "coefficient_priors": {
                    o: {"min": -10.0, "max": 10.0} for o in hss_fitted
                },
            },
            "fit_results": {
                "n_observables": 58,
                "active_operators": [],
                "operator_bounds_95": {o: [-1.0, 1.0] for o in hss_fitted},
            },
            "pca": {"principal_components": hss_pcs},
            "fisher_information": {"dominant_dataset_groups_by_operator": {}},
        },
    }

    specs: dict[str, dict] = {}
    for key, rec in records.items():
        base = dict(EXPECTED_COMPANION_FILES[key])
        raw_bytes = json.dumps(rec).encode("utf-8")
        (root / base["filename"]).write_bytes(raw_bytes)
        base["bytes"] = len(raw_bytes)
        base["sha256"] = hashlib.sha256(raw_bytes).hexdigest()
        specs[key] = base

    ret_bytes = b"# synthetic retrieval.py placeholder\n"
    (root / "retrieval.py").write_bytes(ret_bytes)
    ret_spec = {
        "filename": "retrieval.py",
        "bytes": len(ret_bytes),
        "sha256": hashlib.sha256(ret_bytes).hexdigest(),
    }
    return specs, ret_spec


def _write_mutated_record(
    td: Path, filename: str, record: dict, specs: dict[str, dict], key: str
) -> dict[str, dict]:
    raw_bytes = json.dumps(record).encode("utf-8")
    (td / filename).write_bytes(raw_bytes)
    mod_specs = {k: dict(v) for k, v in specs.items()}
    mod_specs[key]["bytes"] = len(raw_bytes)
    mod_specs[key]["sha256"] = hashlib.sha256(raw_bytes).hexdigest()
    return mod_specs


class SmeftBenchmarkTests(unittest.TestCase):
    def test_hypothesis_rows_per_record_statuses_and_operators(self):
        report = sb.run_benchmark()
        self.assertFalse(report["raw_verification_performed"])
        self.assertNotIn("raw_dir_independently_verified", report["reproducibility_scope"])
        self.assertIn(
            "six-hypothesis (nine-operator) SMEFT retrieval, provenance, and discrepancy audit",
            report["benchmark_scope"],
        )
        self.assertIn("smefit_release/theory/SMEFT_operators.html", report["warsaw_basis_reference"])
        self.assertIn("LHCfitNikhef/smefit_release", report["warsaw_basis_reference"])
        self.assertIn("wcxf.py", report["warsaw_basis_reference"])
        self.assertIn(EXPECTED_UPSTREAM_COMMIT, report["source"])
        self.assertEqual(report["upstream_tree_url"], EXPECTED_UPSTREAM_URL)
        self.assertEqual(report["companion_records"], EXPECTED_COMPANION_FILES)

        rows = report["hypotheses"]
        self.assertEqual([r["task_id"] for r in rows], [f"smeft-{i}" for i in range(1, 7)])
        for row in rows:
            exp = EXPECTED_HYPOTHESES[row["task_id"]]
            self.assertEqual(row["rank"], exp["rank"])
            self.assertEqual(row["operators"], exp["operators"])
            self.assertEqual(row["k_operators"], exp["k"])
            self.assertEqual(row["min_nullity_2obs"], exp["min_null"])
            self.assertEqual(row["automatically_underdetermined_2obs"], exp["min_null"] > 0)
            self.assertEqual(row["tuned_runs"], exp["tuned"])
            self.assertEqual(row["tuned_rate"], exp["tuned_rate"])
            self.assertEqual(row["tuned_wilson95_marginal_iid"], exp["tuned_ci"])
            self.assertEqual(row["base_table6_runs"], exp["t6"])
            self.assertEqual(row["base_table6_wilson95_marginal_iid"], exp["t6_ci"])
            self.assertEqual(row["base_fig2_runs"], exp["f2"])
            self.assertEqual(row["base_fig2_wilson95_marginal_iid"], exp["f2_ci"])
            self.assertIs(row["fig2_table6_mismatch"], exp["t6"] != exp["f2"])
            self.assertEqual(row["absent_from_ewpo_ops"], exp["ewpo_abs"])
            self.assertIs(row["requires_higgs_ew_retrieval"], exp["requires_higgs_ew"])
            self.assertEqual(row["tuned_rate_given_higgs_ew"], exp["tuned_cond"])
            self.assertEqual(row["base_rate_given_higgs_ew"], exp["base_cond"])
            self.assertEqual(
                row["higgs_ew_statuses"],
                {op: EXPECTED_OPERATOR_STATUSES[op]["higgs_EW"] for op in exp["operators"]},
            )
            self.assertEqual(
                row["ewpo_statuses"],
                {op: EXPECTED_OPERATOR_STATUSES[op]["EWPO"] for op in exp["operators"]},
            )
            self.assertEqual(
                row["higgs_ss_statuses"],
                {op: EXPECTED_OPERATOR_STATUSES[op]["higgs_SS"] for op in exp["operators"]},
            )
            self.assertEqual(row["higgs_ss_degenerate_ops"], exp["hss_deg"])
            self.assertAlmostEqual(
                row["descriptive_unweighted_mean_ewpo_share"], exp["mean_ewpo"], places=6
            )
            self.assertAlmostEqual(
                row["descriptive_unweighted_mean_higgs_share"], exp["mean_higgs"], places=6
            )
            self.assertEqual(row["matching_pca_direction"], exp["pca"])

        self.assertEqual(len({tuple(r["tuned_wilson95_marginal_iid"]) for r in rows}), 5)
        self.assertEqual(len({tuple(r["base_table6_wilson95_marginal_iid"]) for r in rows}), 6)
        self.assertEqual(len({tuple(r["base_fig2_wilson95_marginal_iid"]) for r in rows}), 6)
        self.assertEqual(report["two_obs_non_underdetermined_cardinality_tasks"], ["smeft-3", "smeft-6"])

        ops_meta = report["operators"]
        self.assertEqual(set(ops_meta), set(EXPECTED_OPERATOR_STATUSES))
        self.assertEqual({k: v["statuses"] for k, v in ops_meta.items()}, EXPECTED_OPERATOR_STATUSES)
        self.assertEqual(
            {k: v["higgs_ew_dominant_group_shares"] for k, v in ops_meta.items()},
            EXPECTED_DOMINANT_SHARES,
        )
        self.assertEqual(
            {k: v["truncated_pca_diag_scores"] for k, v in ops_meta.items()},
            EXPECTED_PCA_DIAGS,
        )
        for op_name in EXPECTED_WARSAW_CONVENTIONS:
            self.assertEqual(ops_meta[op_name]["warsaw_convention"], EXPECTED_WARSAW_CONVENTIONS[op_name])
            self.assertEqual(ops_meta[op_name]["sector"], EXPECTED_SECTORS[op_name])
        self.assertIsNone(ops_meta["O3pq"]["higgs_ew_dominant_group_shares"]["higgs_SS"])
        self.assertIsNone(ops_meta["OpB"]["higgs_ew_dominant_group_shares"]["EWPO"])

        pca_det = report["pca_threshold_details"]
        self.assertEqual(pca_det["threshold"], 0.2)
        self.assertEqual(pca_det["paper_locator"], "main.tex:973-974, PDF p. 31")
        self.assertEqual(pca_det["higgs_EW_PC00"]["total_stored_loadings"], 15)
        self.assertEqual(pca_det["higgs_EW_PC00"]["above_threshold_count"], 3)
        self.assertEqual(pca_det["higgs_EW_PC01"]["total_stored_loadings"], 21)
        self.assertEqual(pca_det["higgs_EW_PC01"]["above_threshold_count"], 2)
        self.assertEqual(
            pca_det["higgs_EW_PC01"]["notable_subthreshold"],
            [["O3pl2", -0.191], ["Oll1221", 0.186], ["OpD", -0.175]],
        )
        self.assertIn("reported dominant Fisher shares", report["measurement_group_constraints"])
        self.assertNotIn("constrained solely", report["measurement_group_constraints"])

    def test_retrieval_provenance_accounting_and_wilson_conditional_n(self):
        report = sb.run_benchmark()
        by_id = {r["task_id"]: r for r in report["hypotheses"]}
        acc = report["retrieval_accounting"]
        self.assertEqual((acc["tuned_both_observables_runs"], acc["tuned_ewpo_only_runs"]), (45, 5))
        self.assertEqual((acc["base_remaining_runs"], acc["base_ewpo_only_runs"]), (33, 17))
        self.assertEqual(
            [
                (row["metric"], row["count"], row["out_of"], row["classification"], row["basis"])
                for row in acc["provenance_classification"]
            ],
            EXPECTED_PROVENANCE_ROWS,
        )
        self.assertIn("main.tex:653", acc["retrieval_counts_locator"])
        self.assertIn("main.tex:739", acc["retrieval_counts_locator"])
        self.assertEqual(acc["retrieval_improvement_locator"], "main.tex:741-742")
        self.assertIn("directly reports 45/50 tuned retrievals", acc["selection_model_caveat"])
        self.assertIn("arithmetic complement (50 - 17)", acc["selection_model_caveat"])
        self.assertIn("conditional inference", acc["selection_model_caveat"])
        self.assertNotIn("inferred combined-record", acc["selection_model_caveat"])
        self.assertEqual((acc["tuned_listed_occurrences"], acc["base_table6_listed_occurrences"]), (97, 136))
        self.assertEqual((acc["tuned_listed_mean_per_run"], acc["base_table6_listed_mean_per_run"]), ("97/50", "68/25"))
        self.assertAlmostEqual(acc["tuned_rank1_occurrence_share"], 45 / 97, places=6)
        self.assertAlmostEqual(acc["tuned_top3_occurrence_share"], 90 / 97, places=6)
        self.assertEqual(
            acc["ewpo_pc00_above_threshold"],
            [["OpWB", 0.835], ["O3pl2", 0.325], ["Oll1221", -0.319], ["O3pl1", 0.24]],
        )
        self.assertEqual(
            (by_id["smeft-1"]["tuned_rate_given_higgs_ew"], by_id["smeft-1"]["base_rate_given_higgs_ew"]),
            ("1", "1"),
        )
        self.assertEqual(
            (by_id["smeft-3"]["tuned_rate_given_higgs_ew"], by_id["smeft-3"]["base_rate_given_higgs_ew"]),
            ("4/9", "8/11"),
        )
        self.assertLess(Fraction(4, 9), Fraction(8, 11))

        # Verify Wilson CI for n=50 AND conditional denominators n=45 and n=33
        for k, n, (exp_lo, exp_hi) in (
            (45, 50, (0.786398, 0.956524)),
            (34, 50, (0.541897, 0.792418)),
            (33, 50, (0.521538, 0.775631)),
            (25, 50, (0.366445, 0.633555)),
            (24, 50, (0.347971, 0.614883)),
            (20, 50, (0.276084, 0.538186)),
            (5, 50, (0.043476, 0.213602)),
            (1, 50, (0.003539, 0.104954)),
            (0, 50, (0.0, 0.071348)),
            (50, 50, (0.928652, 1.0)),
            (45, 45, (0.921348, 1.0)),
            (20, 45, (0.309389, 0.588239)),
            (33, 33, (0.895730, 1.0)),
            (24, 33, (0.557824, 0.849326)),
        ):
            lo, hi = sb.wilson_ci(k, n)
            self.assertAlmostEqual(lo, exp_lo, places=6, msg=f"wilson_ci({k}, {n}) lo")
            self.assertAlmostEqual(hi, exp_hi, places=6, msg=f"wilson_ci({k}, {n}) hi")
        for bad_k, bad_n in ((-1, 50), (51, 50), (46, 45), (34, 33), (0, 0)):
            with self.assertRaises(ValueError):
                sb.wilson_ci(bad_k, bad_n)

        self.assertEqual(
            report["combinatorics_eq27"],
            {"locator": "Eq. (2.7), PDF p. 6", "N52_s3": 23478, "N52_s4": 294203},
        )
        self.assertEqual(sb.combinatorics_eq27(50, 3), 20875)
        self.assertEqual(sb.combinatorics_eq27(52, 3), 23478)
        self.assertEqual(sb.combinatorics_eq27(52, 4), 294203)
        with self.assertRaises(ValueError):
            sb.min_nullity_for_scalar_obs(-1, 2)
        with self.assertRaises(ValueError):
            sb.dataset_gof_residual(1.0, 0)

    def test_marginal_counts_cannot_exceed_trials(self):
        # The sum may exceed the exclusion bound. Each individual count may not.
        self.assertEqual(sb.compute_conditional_incompatibility(50, 50, 50)["excess"], 50)
        for args in ((51, 0, 50), (0, 51, 50), (1.5, 0, 50), (0, True, 50), (0, 0, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                sb.compute_conditional_incompatibility(*args)

    def test_discrepancies_residuals_and_dynamic_incompatibility_note(self):
        report = sb.run_benchmark()
        disc = report["discrepancies"]
        self.assertEqual(disc["fig2_table6_swapped_tasks"], ["smeft-4", "smeft-5"])
        self.assertAlmostEqual(disc["fig2_scale_pt_per_count"], 5.93565966, places=8)
        self.assertEqual(
            disc["fig2_swapped_bar_heights_pt"],
            {"smeft-4": 201.812428, "smeft-5": 118.713193},
        )
        self.assertEqual(
            disc["fig2_table6_base_counts"],
            {"smeft-4": {"table6": 20, "fig2": 34}, "smeft-5": {"table6": 34, "fig2": 20}},
        )

        lep = disc["appendix_a3_residuals"]["LEP_Brw_2013"]
        self.assertEqual(
            (lep["chi2"], lep["n_data"], lep["computed_residual"], lep["record_value"],
             lep["appendix_a3_quoted_value"], lep["sign_mismatch"]),
            (7.88, 3, 1.99225, 1.99, -1.99, True),
        )
        self.assertIn("main.tex:953", lep["paper_locator"])
        self.assertIn("|z_ATLAS| = 2.70 > |z_LEP| = 1.99", lep["appendix_a3_caveat"])
        self.assertIn("lower-than-expected chi^2", lep["appendix_a3_caveat"])
        self.assertAlmostEqual(sb.dataset_gof_residual(7.88, 3), 1.992251657, places=6)

        stxs = disc["appendix_a3_residuals"]["ATLAS_STXS_runII_13TeV"]
        self.assertEqual(
            (stxs["chi2"], stxs["n_data"], stxs["computed_residual"], stxs["record_value"],
             stxs["appendix_a3_quoted_value"], stxs["sign_mismatch"]),
            (13.1, 36, -2.69879, -2.7, -2.7, False),
        )
        self.assertIn("main.tex:954", stxs["paper_locator"])
        self.assertIn("lower-than-expected chi^2", stxs["interpretation_note"])
        self.assertAlmostEqual(sb.dataset_gof_residual(13.1, 36), -2.698790882, places=6)

        s4 = disc["smeft4_unexplained_base_appearances"]
        self.assertEqual(s4["conditional_bound_n1_plus_n4_le"], 50)
        self.assertEqual((s4["base_table6_n1_plus_n4"], s4["min_unexplained_table6"]), (53, 3))
        self.assertEqual((s4["base_fig2_n1_plus_n4"], s4["min_unexplained_fig2"]), (67, 17))
        self.assertIn("Table 6 (33 + 20 = 53, excess 3)", s4["note"])
        self.assertIn("Figure 2 (33 + 34 = 67, excess 17)", s4["note"])

        self.assertEqual(
            sb.compute_conditional_incompatibility(40, 25, 50),
            {"n1_plus_n4": 65, "max_under_mutual_exclusion": 50, "excess": 15},
        )
        self.assertEqual(
            sb.compute_conditional_incompatibility(20, 25, 50),
            {"n1_plus_n4": 45, "max_under_mutual_exclusion": 50, "excess": 0},
        )
        with self.assertRaises(ValueError):
            sb.compute_conditional_incompatibility(-1, 20, 50)

        # R4: patched hypothesis counts must update BOTH numeric fields AND explanatory prose
        patched_hyps = tuple(
            h._replace(base_table6_runs=29, base_fig2_runs=41) if h.task_id == "smeft-4" else h
            for h in sb.HYPOTHESES
        )
        with mock.patch.object(sb, "HYPOTHESES", patched_hyps):
            patched_s4 = sb.run_benchmark()["discrepancies"]["smeft4_unexplained_base_appearances"]
            self.assertEqual((patched_s4["base_table6_n1_plus_n4"], patched_s4["min_unexplained_table6"]), (62, 12))
            self.assertEqual((patched_s4["base_fig2_n1_plus_n4"], patched_s4["min_unexplained_fig2"]), (74, 24))
            self.assertIn("Table 6 (33 + 29 = 62, excess 12)", patched_s4["note"])
            self.assertIn("Figure 2 (33 + 41 = 74, excess 24)", patched_s4["note"])
            self.assertNotIn("excess 3", patched_s4["note"])
            self.assertNotIn("excess 17", patched_s4["note"])

    def test_named_menus_exhaustive_enumeration_and_ordinary_fisher_contrast(self):
        report = sb.run_benchmark()
        menus = report["retrieval_menus"]
        self.assertEqual(set(menus), set(EXPECTED_MENUS))
        for label, (exp_rec, exp_grps, exp_sup, exp_menu, exp_rank, exp_allowed) in EXPECTED_MENUS.items():
            self.assertEqual(menus[label]["record"], exp_rec)
            self.assertEqual(menus[label]["groups"], exp_grps)
            self.assertEqual(menus[label]["true_support"], exp_sup)
            self.assertEqual(menus[label]["allowed_menu"], exp_menu)
            self.assertEqual(menus[label]["oll1221_rank"], exp_rank)
            self.assertEqual(menus[label]["oll1221_allowed"], exp_allowed)
        self.assertIn("main.tex:1016-1017", menus["higgs_EW_EWPO_higgs_SS"]["paper_locator"])
        self.assertIn("main.tex:908-909 omits the 3 promoted operators", menus["higgs_EW_EWPO_both_higgs"]["paper_locator"])

        self.assertEqual(report["exhaustive_group_menu_enumeration"], EXPECTED_31_PLUS_EWPO_ENUMERATION)
        ord_info = report["ordinary_fisher_no_support_promotion"]
        self.assertEqual(ord_info["max_support"], 0)
        self.assertEqual(ord_info["n_allowed"], 10)
        self.assertEqual(ord_info["retrieval_py_locator"], "retrieval.py:182-188")
        self.assertEqual(
            ord_info["principal_combined_ew_higgs_oll1221_ranks"],
            {"higgs_EW_EWPO_higgs_SS": 8, "higgs_EW_EWPO_higgs_STXS_diff": 8, "higgs_EW_EWPO_both_higgs": 9},
        )
        self.assertTrue(ord_info["principal_combined_all_permit_both_smeft1_and_smeft4"])
        self.assertEqual(ord_info["higgs_ew_menus_allowing_both_smeft1_and_smeft4"], 12)

    def test_returned_report_does_not_share_mutable_state(self):
        # R2: Mutating a returned offline report must NEVER contaminate subsequent calls
        offline = sb.run_benchmark()
        offline["discrepancies"]["appendix_a3_residuals"]["LEP_Brw_2013"]["appendix_a3_quoted_value"] = 1.99
        offline["discrepancies"]["appendix_a3_residuals"]["LEP_Brw_2013"]["record_value"] = -9.99
        offline["pca_threshold_details"]["higgs_EW_PC01"]["above_threshold_count"] = 99
        offline["pca_threshold_details"]["higgs_EW_PC01"]["above_threshold"][0][1] = 0.0
        offline["retrieval_menus"]["EWPO_only"]["allowed_menu"].append("MUTATED")
        offline["exhaustive_group_menu_enumeration"]["higgs_ew_oll1221_allowed_combinations"].clear()
        offline["ordinary_fisher_no_support_promotion"]["principal_combined_ew_higgs_oll1221_ranks"][
            "higgs_EW_EWPO_higgs_SS"
        ] = 99
        offline["companion_records"]["higgs_EW"]["n_observables"] = -1

        fresh = sb.run_benchmark()
        self.assertEqual(fresh["discrepancies"]["appendix_a3_residuals"]["LEP_Brw_2013"]["appendix_a3_quoted_value"], -1.99)
        self.assertEqual(fresh["discrepancies"]["appendix_a3_residuals"]["LEP_Brw_2013"]["record_value"], 1.99)
        self.assertEqual(fresh["pca_threshold_details"]["higgs_EW_PC01"]["above_threshold_count"], 2)
        self.assertEqual(fresh["pca_threshold_details"]["higgs_EW_PC01"]["above_threshold"][0], ["OpG", 0.692])
        self.assertEqual(len(fresh["retrieval_menus"]["EWPO_only"]["allowed_menu"]), 10)
        self.assertEqual(len(fresh["exhaustive_group_menu_enumeration"]["higgs_ew_oll1221_allowed_combinations"]), 4)
        self.assertEqual(
            fresh["ordinary_fisher_no_support_promotion"]["principal_combined_ew_higgs_oll1221_ranks"][
                "higgs_EW_EWPO_higgs_SS"
            ],
            8,
        )
        self.assertEqual(fresh["companion_records"]["higgs_EW"]["n_observables"], 214)

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            specs, ret_spec = _make_independent_raw_fixture(td)
            orig_verify = sb.verify_raw_dir
            with mock.patch.object(
                sb, "verify_raw_dir",
                side_effect=lambda p: orig_verify(p, record_specs=specs, retrieval_spec=ret_spec),
            ):
                verified = sb.run_benchmark(raw_dir=td)
            self.assertTrue(verified["raw_verification_performed"])
            self.assertEqual(
                verified["discrepancies"]["appendix_a3_residuals"]["LEP_Brw_2013"]["appendix_a3_quoted_value"],
                -1.99,
            )
            self.assertEqual(verified["pca_threshold_details"]["higgs_EW_PC01"]["above_threshold_count"], 2)

    def test_reconstruct_menu_active_operators_prior_widths_and_fallbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            _make_independent_raw_fixture(td)
            hew = json.loads((td / "higgs_EW.json").read_text(encoding="utf-8"))
            ewpo = json.loads((td / "EWPO.json").read_text(encoding="utf-8"))

            self.assertEqual(sb.reconstruct_retrieval_menu(ewpo, {"EWPO"})["oll1221_rank"], 8)
            self.assertEqual(sb.reconstruct_retrieval_menu(hew, {"EWPO", "higgs_hh"})["oll1221_rank"], 9)
            self.assertEqual(sb.reconstruct_retrieval_menu(hew, {"EWPO", "higgs_SS"})["oll1221_rank"], 11)
            self.assertEqual(sb.reconstruct_retrieval_menu(hew, {"EWPO", "higgs_STXS_diff"})["oll1221_rank"], 11)
            self.assertEqual(sb.reconstruct_retrieval_menu(hew, {"EWPO", "higgs_SS", "higgs_STXS_diff"})["oll1221_rank"], 12)
            self.assertEqual(sb.enumerate_group_menus(hew, ewpo), EXPECTED_31_PLUS_EWPO_ENUMERATION)

            # Explicit active_operators overrides < 0.5 relative-width fallback; empty falls back
            custom_active = copy.deepcopy(hew)
            custom_active["fit_results"]["active_operators"] = ["OpB", "OpG", "OpWB"]
            self.assertEqual(
                sb.reconstruct_retrieval_menu(custom_active, {"EWPO", "higgs_SS"})["true_support"],
                ["OpWB", "OpB", "OpG"],
            )
            fallback_active = copy.deepcopy(hew)
            fallback_active["fit_results"]["active_operators"] = []
            self.assertEqual(
                sb.reconstruct_retrieval_menu(fallback_active, {"EWPO", "higgs_SS"})["true_support"],
                ["Ole1111", "O3pq", "Otap"],
            )

            # Heterogeneous prior widths actively govern true_support
            for rec, grp, exp_sup in (
                (hew, {"EWPO", "higgs_SS"}, ["Ole1111", "O3pq", "Otap"]),
                (ewpo, {"EWPO"}, ["Ope", "Ole1111", "Opta"]),
            ):
                const_prior = copy.deepcopy(rec)
                for op_name in const_prior["fit_metadata"]["coefficient_priors"]:
                    const_prior["fit_metadata"]["coefficient_priors"][op_name] = {"min": -10.0, "max": 10.0}
                self.assertEqual(sb.reconstruct_retrieval_menu(rec, grp)["true_support"], exp_sup)
                self.assertNotEqual(sb.reconstruct_retrieval_menu(const_prior, grp)["true_support"], exp_sup)

            # Zero Fisher diagonal falls back to relative-width ordering
            zero_pca = copy.deepcopy(ewpo)
            zero_pca["pca"]["principal_components"] = []
            self.assertEqual(
                sb.reconstruct_retrieval_menu(zero_pca, {"EWPO"})["allowed_menu"][:3],
                ["Ope", "Ole1111", "Opta"],
            )

            # Live enumeration negative controls: n_allowed=11 and max_support=0
            enum_11 = sb.enumerate_group_menus(hew, ewpo, max_support=3, n_allowed=11)
            self.assertEqual(enum_11["menus_allowing_both_smeft1_and_smeft4"], 8)
            self.assertEqual(enum_11["higgs_ew_smeft1_only_count"], 16)

            for grp_set, exp_ord_rank in (
                ({"EWPO", "higgs_SS"}, 8),
                ({"EWPO", "higgs_STXS_diff"}, 8),
                ({"EWPO", "higgs_SS", "higgs_STXS_diff"}, 9),
            ):
                ord_res = sb.reconstruct_retrieval_menu(hew, grp_set, max_support=0, n_allowed=10)
                self.assertEqual(ord_res["true_support"], [])
                self.assertEqual(ord_res["oll1221_rank"], exp_ord_rank)
                self.assertTrue(ord_res["oll1221_allowed"])
            enum_ord = sb.enumerate_group_menus(hew, ewpo, max_support=0, n_allowed=10)
            self.assertEqual(enum_ord["menus_allowing_both_smeft1_and_smeft4"], 12)

    def test_verify_raw_dir_positive_and_pca_permutation_invariance(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            specs, ret_spec = _make_independent_raw_fixture(td)
            sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)

            offline_rep = sb.run_benchmark()
            orig_verify = sb.verify_raw_dir
            with mock.patch.object(
                sb, "verify_raw_dir",
                side_effect=lambda p: orig_verify(p, record_specs=specs, retrieval_spec=ret_spec),
            ):
                raw_rep = sb.run_benchmark(raw_dir=td)
            self.assertFalse(offline_rep["raw_verification_performed"])
            self.assertTrue(raw_rep["raw_verification_performed"])
            self.assertEqual(
                {k: v for k, v in offline_rep.items() if k != "raw_verification_performed"},
                {k: v for k, v in raw_rep.items() if k != "raw_verification_performed"},
            )

            hew = json.loads((td / "higgs_EW.json").read_text(encoding="utf-8"))
            ewpo = json.loads((td / "EWPO.json").read_text(encoding="utf-8"))
            for rev in (False, True):
                hew_perm = copy.deepcopy(hew)
                ewpo_perm = copy.deepcopy(ewpo)
                for rec in (hew_perm, ewpo_perm):
                    for pc in rec["pca"]["principal_components"]:
                        pc["coefficients"] = dict(sorted(pc["coefficients"].items(), reverse=rev))
                for exp in EXPECTED_HYPOTHESES.values():
                    self.assertEqual(
                        sb.derive_matching_pca_direction(tuple(exp["operators"]), hew_perm, ewpo_perm),
                        exp["pca"],
                    )
                mod_specs = _write_mutated_record(td, "higgs_EW.json", hew_perm, specs, "higgs_EW")
                mod_specs = _write_mutated_record(td, "EWPO.json", ewpo_perm, mod_specs, "EWPO")
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            self.assertEqual(
                sb.derive_matching_pca_direction(("Ope", "OpD"), hew, ewpo),
                "higgs_EW PC05 top-2 (sv=1.23e+04, w=0.15)",
            )
            with self.assertRaisesRegex(ValueError, "No matching leading PCA direction"):
                sb.derive_matching_pca_direction(("Op",), hew, ewpo)

    def test_verify_raw_dir_rejects_file_integrity_and_metadata_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            specs, ret_spec = _make_independent_raw_fixture(td)

            ret_path = td / "retrieval.py"
            saved_ret = ret_path.read_bytes()
            ret_path.unlink()
            with self.assertRaises(FileNotFoundError):
                sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)
            ret_path.write_bytes(saved_ret + b" ")
            with self.assertRaisesRegex(ValueError, "byte size mismatch"):
                sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)
            ret_path.write_bytes(b"X" + saved_ret[1:])
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)
            ret_path.write_bytes(saved_ret)

            hpath = td / "higgs_EW.json"
            orig_hbytes = hpath.read_bytes()
            hpath.write_bytes(orig_hbytes + b" ")
            with self.assertRaisesRegex(ValueError, "byte size mismatch"):
                sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)
            hpath.write_bytes(orig_hbytes.replace(b"1.99", b"1.98", 1))
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)

            mut_nobs = json.loads(orig_hbytes.decode("utf-8"))
            mut_nobs["fit_results"]["n_observables"] = 213
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_nobs, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "metadata counts mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            mut_nfitted = json.loads(orig_hbytes.decode("utf-8"))
            mut_nfitted["fit_metadata"]["coefficients_fitted"].append("A_extra")
            mut_nfitted["fit_metadata"]["coefficient_priors"]["A_extra"] = {"min": -10.0, "max": 10.0}
            mut_nfitted["fit_results"]["operator_bounds_95"]["A_extra"] = [0.0, 18.0]
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_nfitted, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "metadata counts mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

    def test_verify_raw_dir_rejects_operator_status_share_and_pca_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            specs, ret_spec = _make_independent_raw_fixture(td)
            hpath = td / "higgs_EW.json"
            orig_hbytes = hpath.read_bytes()
            hew = json.loads(orig_hbytes.decode("utf-8"))
            ewpo = json.loads((td / "EWPO.json").read_text(encoding="utf-8"))
            orig_diags = {op: sb._pca_diag(hew, op) for op in EXPECTED_OPERATOR_STATUSES}

            # Dominant-group share mutation
            mut_share = copy.deepcopy(hew)
            mut_share["fisher_information"]["dominant_dataset_groups_by_operator"]["O3pq"]["EWPO"] = 0.96
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_share, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "share mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # Isolated PC00 support mismatch (diagonals untouched)
            mut_pc00 = copy.deepcopy(hew)
            mut_pc00["pca"]["principal_components"][0]["coefficients"]["A_f00"] = 0.25
            self.assertEqual({op: sb._pca_diag(mut_pc00, op) for op in EXPECTED_OPERATOR_STATUSES}, orig_diags)
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_pc00, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "thresholded support mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # Isolated PC03 top-3 mismatch (PC00/PC01 and diagonals untouched)
            mut_pc03 = copy.deepcopy(hew)
            mut_pc03["pca"]["principal_components"][3]["coefficients"] = {
                "A_f00": 0.70, **mut_pc03["pca"]["principal_components"][3]["coefficients"]
            }
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_pc03, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "matching PCA direction mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)
            hpath.write_bytes(orig_hbytes)

            # PCA threshold 0.19 and exact |v| == 0.20 boundary
            with self.assertRaisesRegex(ValueError, "thresholded support mismatch"):
                sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec, pca_threshold=0.19)
            mut_thresh = copy.deepcopy(hew)
            pc01_sv = mut_thresh["pca"]["principal_components"][1]["singular_value"]
            delta_diag = pc01_sv * (0.20 ** 2 - 0.191 ** 2)
            mut_thresh["pca"]["principal_components"][1]["coefficients"]["O3pl2"] = -0.20
            for pc in mut_thresh["pca"]["principal_components"][6:]:
                if pc["coefficients"] == {"O3pl2": 1.0}:
                    pc["singular_value"] = round(pc["singular_value"] - delta_diag, 6)
                    break
            self.assertEqual(
                sb.derive_matching_pca_direction(("OpG", "OpWB", "O3pl2"), mut_thresh, ewpo, threshold=0.2),
                "higgs_EW PC01 exact thresholded support match (|v| >= 0.2) (sv=2.57e+05, w=0.66)",
            )
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_thresh, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "thresholded support mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # Isolated PCA diagonal mismatch (PC00..PC05 untouched)
            mut_diag = copy.deepcopy(hew)
            for pc in mut_diag["pca"]["principal_components"][6:]:
                if pc["coefficients"] == {"OpB": 1.0}:
                    pc["singular_value"] += 1.0
                    break
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_diag, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "truncated PCA diag mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)
            hpath.write_bytes(orig_hbytes)

            # EWPO PC00 exact |v| == 0.20 boundary
            epath = td / "EWPO.json"
            orig_ebytes = epath.read_bytes()
            emut = copy.deepcopy(ewpo)
            emut["pca"]["principal_components"][0]["coefficients"]["A_ew00"] = 0.20
            mod_specs = _write_mutated_record(td, "EWPO.json", emut, specs, "EWPO")
            with self.assertRaisesRegex(ValueError, "EWPO PC00 thresholded support mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)
            epath.write_bytes(orig_ebytes)

            # Isolated operator-status flip in higgs_SS (counts & diagonals preserved)
            hss_mut = json.loads((td / "higgs_SS.json").read_text(encoding="utf-8"))
            hss_mut["fit_metadata"]["coefficients_degenerate"].remove("O3pl2")
            hss_mut["fit_metadata"]["coefficients_degenerate"].append("A_hss00")
            hss_mut["fit_metadata"]["coefficients_fitted"].remove("A_hss00")
            hss_mut["fit_metadata"]["coefficients_fitted"].append("O3pl2")
            hss_mut["fit_results"]["operator_bounds_95"]["O3pl2"] = [-1.0, 1.0]
            mod_specs = _write_mutated_record(td, "higgs_SS.json", hss_mut, specs, "higgs_SS")
            with self.assertRaisesRegex(ValueError, "O3pl2 status mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

    def test_verify_raw_dir_rejects_residual_and_chi2_crosscheck_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            specs, ret_spec = _make_independent_raw_fixture(td)
            hpath, epath = td / "higgs_EW.json", td / "EWPO.json"
            orig_hbytes, orig_ebytes = hpath.read_bytes(), epath.read_bytes()

            # 1. higgs_EW residual value mismatch
            mut_hres = json.loads(orig_hbytes.decode("utf-8"))
            mut_hres["fit_results"]["dataset_goodness_of_fit_residual"]["values"]["LEP_Brw_2013"] = -1.99
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_hres, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "higgs_EW residual mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # 2. higgs_EW chi2/n_data mismatch (residual value still 1.99)
            mut_hchi2 = json.loads(orig_hbytes.decode("utf-8"))
            mut_hchi2["fit_results"]["chi2_by_dataset"]["LEP_Brw_2013"]["chi2"] = 7.89
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_hchi2, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "higgs_EW chi2/n_data mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)
            hpath.write_bytes(orig_hbytes)

            # 3. EWPO.json residual cross-check mismatch (higgs_EW untouched)
            mut_eres = json.loads(orig_ebytes.decode("utf-8"))
            mut_eres["fit_results"]["dataset_goodness_of_fit_residual"]["values"]["LEP_Brw_2013"] = -1.99
            mod_specs = _write_mutated_record(td, "EWPO.json", mut_eres, specs, "EWPO")
            with self.assertRaisesRegex(ValueError, "EWPO residual mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # 4. EWPO.json chi2/n_data cross-check mismatch (EWPO residual still 1.99)
            mut_echi2 = json.loads(orig_ebytes.decode("utf-8"))
            mut_echi2["fit_results"]["chi2_by_dataset"]["LEP_Brw_2013"]["chi2"] = 7.89
            mod_specs = _write_mutated_record(td, "EWPO.json", mut_echi2, specs, "EWPO")
            with self.assertRaisesRegex(ValueError, "EWPO chi2/n_data mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)
            epath.write_bytes(orig_ebytes)

            # 5. Computed-residual formula consistency check
            bad_residuals = copy.deepcopy(sb.RESIDUAL_CHECKS)
            bad_residuals["LEP_Brw_2013"]["computed_residual"] = 1.99000
            with mock.patch.object(sb, "RESIDUAL_CHECKS", bad_residuals):
                with self.assertRaisesRegex(ValueError, "higgs_EW computed residual mismatch"):
                    sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)

    def test_verify_raw_dir_rejects_named_and_exhaustive_menu_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            specs, ret_spec = _make_independent_raw_fixture(td)
            hpath = td / "higgs_EW.json"
            orig_hbytes = hpath.read_bytes()
            hew = json.loads(orig_hbytes.decode("utf-8"))
            ewpo = json.loads((td / "EWPO.json").read_text(encoding="utf-8"))

            # 1. Isolated named-menu mutations (support & tail)
            mut_sup = copy.deepcopy(hew)
            mut_sup["fit_results"]["operator_bounds_95"]["O3pl1"] = [0.0, 0.05]
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_sup, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "Retrieval menu mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            mut_tail = copy.deepcopy(hew)
            for pc in mut_tail["pca"]["principal_components"][6:]:
                if pc["coefficients"] == {"OpD": 1.0}:
                    pc["singular_value"] += 15000.0
                    break
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_tail, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "Retrieval menu mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # 2. Exhaustive max_support=3 enumeration MUST fail even when ALL 5 named menus pass
            mut_enum = copy.deepcopy(hew)
            for pc in mut_enum["pca"]["principal_components"][6:]:
                if pc["coefficients"] == {"OWWW": 1.0}:
                    pc["singular_value"] = 30000.0
                    break
            for label, spec in sb.RETRIEVAL_MENUS.items():
                rec = mut_enum if spec["record"] == "higgs_EW" else ewpo
                got = sb.reconstruct_retrieval_menu(rec, groups=set(spec["groups"]))
                for field in ("true_support", "allowed_menu", "oll1221_rank", "oll1221_allowed"):
                    self.assertEqual(got[field], spec[field], msg=f"named menu {label}.{field} drifted")
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_enum, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "31\\+1 group-combination enumeration mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)

            # 3. Exhaustive max_support=0 ordinary-Fisher check MUST fail even when ALL 5 named menus,
            #    the full 31+1 max_support=3 enumeration, and the 3 principal max_support=0 ranks pass
            mut_ord = copy.deepcopy(hew)
            ddg = mut_ord["fisher_information"]["dominant_dataset_groups_by_operator"]
            ddg["A_f00"] = {"higgs_SS": 0.4, "higgs_STXS_diff": 0.4, "LEP_WW": 0.2}
            ddg["A_f01"] = {"higgs_SS": 0.4, "higgs_STXS_diff": 0.4, "LEP_WW": 0.2}
            pcs = mut_ord["pca"]["principal_components"]
            pcs.append({"pc": f"PC{len(pcs):02d}", "singular_value": 26000.0, "coefficients": {"A_f00": 1.0}})
            pcs.append({"pc": f"PC{len(pcs):02d}", "singular_value": 25500.0, "coefficients": {"A_f01": 1.0}})
            self.assertEqual(sb.enumerate_group_menus(mut_ord, ewpo), EXPECTED_31_PLUS_EWPO_ENUMERATION)
            for label, exp_rank in (
                ("higgs_EW_EWPO_higgs_SS", 8),
                ("higgs_EW_EWPO_higgs_STXS_diff", 8),
                ("higgs_EW_EWPO_both_higgs", 9),
            ):
                grps = set(sb.RETRIEVAL_MENUS[label]["groups"])
                self.assertEqual(
                    sb.reconstruct_retrieval_menu(mut_ord, grps, max_support=0, n_allowed=10)["oll1221_rank"],
                    exp_rank,
                )
            mod_specs = _write_mutated_record(td, "higgs_EW.json", mut_ord, specs, "higgs_EW")
            with self.assertRaisesRegex(ValueError, "Ordinary Fisher \\(max_support=0\\) enumeration mismatch"):
                sb.verify_raw_dir(td, record_specs=mod_specs, retrieval_spec=ret_spec)
            hpath.write_bytes(orig_hbytes)

            # 4. Principal max_support=0 rank mismatch check in verify_raw_dir
            bad_ord = copy.deepcopy(sb.ORDINARY_FISHER_NO_SUPPORT_PROMOTION)
            bad_ord["principal_combined_ew_higgs_oll1221_ranks"]["higgs_EW_EWPO_higgs_SS"] = 9
            with mock.patch.object(sb, "ORDINARY_FISHER_NO_SUPPORT_PROMOTION", bad_ord):
                with self.assertRaisesRegex(ValueError, "Ordinary Fisher \\(max_support=0\\) mismatch"):
                    sb.verify_raw_dir(td, record_specs=specs, retrieval_spec=ret_spec)

    def test_cli_offline_json_text_and_raw_dir_failure(self):
        script = str(ROOT / "tools" / "smeft_benchmark.py")
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            _make_independent_raw_fixture(td)
            bad_cli = subprocess.run(
                [sys.executable, "-I", "-O", script, "--raw-dir", str(td)],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(bad_cli.returncode, 0)
            self.assertIn("byte size mismatch", bad_cli.stderr)

        res_json = subprocess.run(
            [sys.executable, "-I", "-O", script, "--json"],
            check=True,
            capture_output=True,
            text=True,
        )
        parsed_json = json.loads(res_json.stdout)
        self.assertEqual(parsed_json, sb.run_benchmark())
        self.assertFalse(parsed_json["raw_verification_performed"])

        res_txt = subprocess.run(
            [sys.executable, "-I", "-O", script],
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(res_txt.stdout.rstrip("\n"), sb.format_table(sb.run_benchmark()))
        self.assertIn("Directly reported: tuned both-obs=45/50 (main.tex:653)", res_txt.stdout)
        self.assertIn("Arithmetic complement: base remaining=33/50 (50 - 17)", res_txt.stdout)
        self.assertIn("Conditional inference: exact higgs_EW.json identity", res_txt.stdout)
        self.assertIn("main.tex:908-909 omits 3 promoted ops", res_txt.stdout)
        self.assertIn("lower-than-expected chi^2", res_txt.stdout)
        self.assertIn("Base n_1+n_4 = 53 (Tab.6, excess 3) / 67 (Fig.2, excess 17)", res_txt.stdout)


if __name__ == "__main__":
    unittest.main()
