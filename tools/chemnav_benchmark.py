"""Offline audit of all six ChemNavigator rules, Peivaste et al., arXiv:2601.17084v1.

Tables 1–7 and Eqs. (1)–(4) are transcribed below. No molecule-level orbital
data are imputed. Use --raw-dir with a byte-preserving ChemNavigator checkout
at CHEMNAV_COMMIT or the five files in RAW_PATHS laid out flat. Both PDF names
are optional. Upstream Python is inspected statically, never imported.
"""
from __future__ import annotations

import argparse
import ast
import csv
from fractions import Fraction as F
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from typing import Callable, NamedTuple

CHEMNAV_COMMIT = "8db0e393b94424904f676e36acc1eb15cd44b0ba"
REGISTRY = Path(__file__).resolve().parents[1] / "conjectures.json"
HALF_UNIT = F(1, 200)
SEEDS = 50
STANDARDIZATIONS = ("pooled_d", "population_d", "hedges_g", "rms_d")


class Contrast(NamedTuple):
    n_with: int
    n_without: int
    mean_with: F
    sd_with: F
    mean_without: F
    sd_without: F
    printed_d: F
    printed_p: str

    @property
    def delta(self) -> F:
        return self.mean_with - self.mean_without

    @property
    def df(self) -> int:
        return self.n_with + self.n_without - 2


# Table 3, p. 6. Preserve inequalities and the original order.
TABLE3 = {
    "ether": Contrast(46, 102, F("-5.15"), F("0.46"), F("-5.73"), F("0.48"), F("1.42"), "<0.0001"),
    "carbonyl": Contrast(60, 88, F("2.54"), F("0.56"), F("3.23"), F("0.71"), F("-1.13"), "<0.0001"),
    "halogen": Contrast(31, 117, F("-5.89"), F("0.39"), F("-5.46"), F("0.47"), F("-0.99"), "<0.0001"),
    "amine": Contrast(5, 143, F("-5.12"), F("0.45"), F("-5.57"), F("0.48"), F("0.97"), "0.042"),
    "conjugation": Contrast(34, 114, F("2.50"), F("0.55"), F("3.08"), F("0.71"), F("-0.92"), "<0.0001"),
    "cyano": Contrast(15, 133, F("-3.00"), F("0.55"), F("-2.56"), F("0.77"), F("-0.65"), "0.035"),
}


class Summary(NamedTuple):
    target: str
    delta_ev: F
    printed_d: F
    gbsa_d: str
    b3lyp: str


# Table 4, p. 8, in registry order. A check alone has no numerical estimate.
TABLE4 = {
    "ether": Summary("HOMO", F("0.58"), F("1.42"), "+1.94", "+1.41"),
    "carbonyl": Summary("gap", F("-0.69"), F("-1.13"), "-1.04", "-0.16"),
    "halogen": Summary("HOMO", F("-0.43"), F("-0.99"), "-1.03", "-0.58"),
    "conjugation": Summary("gap", F("-0.58"), F("-0.92"), "---", "✓"),
    "cyano": Summary("LUMO", F("-0.44"), F("-0.65"), "---", "✓"),
    "amine": Summary("HOMO", F("0.45"), F("0.97"), "---", "---"),
}

# Table 1 and Table 2, p. 5. Shifts/errors are per molecule, in eV.
GBSA = {
    "HOMO": {"r": 0.9757, "shift_ev": -0.016, "sd_ev": 0.141},
    "LUMO": {"r": 0.9890, "shift_ev": 0.013, "sd_ev": 0.125},
    "gap": {"r": 0.9907, "shift_ev": 0.029, "sd_ev": 0.118},
}
B3LYP = {
    "HOMO": {"r": 0.9410, "mae_ev": 0.73, "rmse_ev": 0.80},
    "LUMO": {"r": 0.9934, "mae_ev": 0.71, "rmse_ev": 0.72},
    "gap": {"r": 0.9274, "mae_ev": 1.44, "rmse_ev": 1.47},
}

BINARY_FEATURES = [
    "has_thiophene", "has_pyridine", "has_amine", "has_carbonyl",
    "has_cyano", "has_nitro", "has_hydroxyl", "has_ether",
]
NUMERICAL_FEATURES = [
    "molecular_weight", "num_atoms", "num_heavy_atoms", "num_rings", "num_aromatic_rings",
    "num_rotatable_bonds", "num_sulfur", "num_nitrogen", "num_oxygen", "num_halogens",
    "num_h_donors", "num_h_acceptors", "num_conjugated_double_bonds", "longest_conjugation_length",
]
ORBITALS = ["band_gap", "homo", "lumo"]


def check_registry(path: Path) -> None:
    """Compare the live registry's ordered claims, status inheritance and locators."""
    collections = json.loads(path.read_text(encoding="utf-8"))["collections"]
    matches = [c for c in collections if c["id"] == "chemnav"]
    if len(matches) != 1:
        raise ValueError("expected one chemnav registry collection")
    collection, = matches
    entries = collection["entries"]
    if (collection["status"] != "computed" or collection["published"] != "2026-01-23"
            or [e["key"] for e in entries] != list(TABLE4)):
        raise ValueError("chemnav registry edition, status or ordered keys disagree with Table 4")
    for i, entry in enumerate(entries, 1):
        key = entry["key"]
        c = TABLE3[key]
        locator = f"2601.17084v1 · p. 8 · Table 4 · row {i} / p. 6 · Table 3"
        shift = f"{float(c.delta):+.2f}".replace("-", "−")
        target = "HOMO–LUMO gap" if TABLE4[key].target == "gap" else TABLE4[key].target
        direction = "higher" if c.delta > 0 else "lower"
        status = entry["status"] if "status" in entry else collection["status"]
        if (entry["url"] != "https://arxiv.org/pdf/2601.17084v1#page=8"
                or not entry["en"].endswith(f"a {direction} {target}")
                or entry["locator"] != locator or entry["guide"]["locator"] != locator
                or f"({c.n_with} vs {c.n_without} molecules) was {shift} eV" not in entry["guide"]["en"]
                or status != ("preliminary" if key == "amine" else "computed")):
            raise ValueError(f"chemnav-{key} registry claim mismatch")


def signed_square(x: F) -> F:
    """Strictly increasing even across zero. Compare radicals without floating point."""
    return x * abs(x)


def pooled_variance(c: Contrast, offset: F, ddof: int) -> F:
    a, b = c.n_with - ddof, c.n_without - ddof
    return (a * (c.sd_with + offset)**2 + b * (c.sd_without + offset)**2) / (a + b)


class EffectBox(NamedTuple):
    """Exact x|x| at the low, nominal and high points, multiplied by pi for g."""
    low: F
    nominal: F
    high: F

    def report(self, divisor: float) -> dict:
        lo, mid, hi = (math.copysign(math.sqrt(abs(x) / divisor), x) for x in self)
        return {"value": mid, "interval": [lo, hi], "signed_squares": [str(x) for x in self]}


def effect_boxes(c: Contrast) -> dict[str, EffectBox]:
    """Tight closed rounding envelopes for the six Table 3 rows (df = 146).

    SDs are positive throughout. Each variance increases in each SD. The two
    means can move oppositely by half a unit each, independently of both SDs.
    Thus the four combinations below include both extrema, even for negative d.
    """
    def box(variance: Callable[[F], F]) -> EffectBox:
        corners = [signed_square(c.delta + 2 * dm) / variance(ds)
                   for dm in (-HALF_UNIT, HALF_UNIT) for ds in (-HALF_UNIT, HALF_UNIT)]
        return EffectBox(min(corners), signed_square(c.delta) / variance(F(0)), max(corners))

    pooled = box(lambda offset: pooled_variance(c, offset, 1))
    # For df = 2k, J = Gamma(k)/(sqrt(k) Gamma(k-1/2)).
    # Store pi * J^2 exactly using the half-integer gamma identity.
    k = c.df // 2
    pi_j_squared = F(4**(k - 1), math.comb(2*k - 2, k - 1))**2 / k
    return {
        "pooled_d": pooled,
        "population_d": box(lambda offset: pooled_variance(c, offset, 0)),
        "rms_d": box(lambda e: ((c.sd_with + e)**2 + (c.sd_without + e)**2) / 2),
        "hedges_g": EffectBox(*(x * pi_j_squared for x in pooled)),
        "glass_without": box(lambda offset: (c.sd_without + offset)**2),
        "glass_with": box(lambda offset: (c.sd_with + offset)**2),
    }


def excludes_printed_d(name: str, box: EffectBox, printed: F) -> bool:
    """Strict separation of closed intervals, before rounding for display."""
    lo, hi = (signed_square(printed + e) for e in (-HALF_UNIT, HALF_UNIT))
    if name == "hedges_g":
        # The stored g box is scaled by pi. Enclose the printed box on that
        # scale, using 333/106 < pi < 355/113 for either sign of d.
        endpoints = [x * p for x in (lo, hi) for p in (F(333, 106), F(355, 113))]
        lo, hi = min(endpoints), max(endpoints)
    return box.high < lo or box.low > hi


def total_ss(n1: int, n0: int, delta: F, var1: F, var0: F, ddof: int) -> F:
    """Within-group plus between-group sum of squares, in eV²."""
    return ((n1 - ddof) * var1 + (n0 - ddof) * var0
            + F(n1 * n0, n1 + n0) * delta**2)


def _synthetic_control() -> F:
    """Reconstruct one known SS from two partitions, with both SD conventions."""
    values = [F((i % 25) * 6 - 600, 100) for i in range(148)]
    mean = sum(values) / len(values)
    direct = sum((x - mean)**2 for x in values)
    for cut in (60, 34):
        a, b = values[:cut], values[cut:]
        ma, mb = sum(a) / len(a), sum(b) / len(b)
        for ddof in (1, 0):
            va = sum((x - ma)**2 for x in a) / (len(a) - ddof)
            vb = sum((x - mb)**2 for x in b) / (len(b) - ddof)
            if total_ss(len(a), len(b), ma - mb, va, vb, ddof) != direct:
                raise ArithmeticError(f"SS reconstruction failed for cut={cut}, ddof={ddof}")
    return direct


def variance_partition_audit() -> dict:
    """Exact bounds for the six Table 3 partitions, serialized as fractions.

    Each SD and |delta| stays positive over its rounding interval. Moving
    both SDs by e and |delta| by 2e attains the SS extrema simultaneously.
    The two means move together instead for the weighted mean extrema.
    """
    means, ss = {}, {}
    for key, c in TABLE3.items():
        n1, n0 = c.n_with, c.n_without
        means[key] = (n1 * c.mean_with + n0 * c.mean_without) / (n1 + n0)
        ss[key] = {
            ddof: [total_ss(n1, n0, abs(c.delta) + 2*e, (c.sd_with + e)**2,
                            (c.sd_without + e)**2, ddof) for e in (-HALF_UNIT, HALF_UNIT)]
            for ddof in (1, 0)
        }

    # Intersect *all* partitions for each property, then impose gap = L - H.
    def common(target: str) -> tuple[F, F]:
        points = [m for k, m in means.items() if TABLE4[k].target == target]
        return max(points) - HALF_UNIT, min(points) + HALF_UNIT

    homo, lumo, gap = common("HOMO"), common("LUMO"), common("gap")
    gap_lo = max(gap[0], lumo[0] - homo[1])
    gap_hi = min(gap[1], lumo[1] - homo[0])
    overview_error = F("2.95") - (F("-2.64") - F("-5.55"))
    # Recover the printed decimals from Tables 1 and 2, without binary tails.
    shifts = {k: F(str(row["shift_ev"])) for k, row in GBSA.items()}
    mae = {k: F(str(row["mae_ev"])) for k, row in B3LYP.items()}
    return {
        "rows": {
            key: {
                "target": TABLE4[key].target, "weighted_mean_ev": str(m),
                "mean_bounds_ev": [str(m - HALF_UNIT), str(m + HALF_UNIT)],
                "ss_tot_ev2": {f"ddof={d}": list(map(str, bounds)) for d, bounds in ss[key].items()},
            } for key, m in means.items()
        },
        "carbonyl_above_conjugation": {
            f"ddof={d}": ss["carbonyl"][d][0] > ss["conjugation"][d][1] for d in (1, 0)
        },
        "ether_ddof1_above_ddof0": {
            key: ss["ether"][1][0] > ss[key][0][1] for key in ("halogen", "amine")
        },
        "orbital_linearity": {
            "overview_residual_ev": str(overview_error), "rounding_limit_ev": str(3 * HALF_UNIT),
            "overview_consistent": abs(overview_error) <= 3 * HALF_UNIT,
            "table3_common_gap_ev": [str(gap_lo), str(gap_hi)],
            "table3_means_consistent": homo[0] <= homo[1] and lumo[0] <= lumo[1] and gap_lo <= gap_hi,
            "table1_shift_identity": shifts["LUMO"] - shifts["HOMO"] == shifts["gap"],
            "table2_mae_l1_bound": abs(mae["LUMO"] - mae["HOMO"]) <= mae["gap"] <= mae["LUMO"] + mae["HOMO"],
            "table2_mae_upper_equality": mae["HOMO"] + mae["LUMO"] == mae["gap"],
        },
        "synthetic_148_ss_ev2": str(_synthetic_control()),
    }


def _beta_series(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta via the positive hypergeometric series.

    I_x = x^a (1-x)^b / (a B(a,b)) times 2F1(a+b, 1, a+1, x).
    Use the smaller-x branch relative to (a+1)/(a+b+2) for the df here.
    """
    front = math.exp(math.lgamma(a+b) - math.lgamma(a+1) - math.lgamma(b)
                     + a * math.log(x) + b * math.log1p(-x))
    term = total = 1.0
    for i in range(1, 10001):
        term *= x * (a + b + i - 1) / (a + i)
        total += term
        if term <= 1e-16 * total:
            return front * total
    raise ArithmeticError("incomplete beta series did not converge")


def t_two_sided(t: float, df: float) -> float:
    """P(|T_df| >= |t|) = I_{df/(df+t²)}(df/2, 1/2)."""
    if not (math.isfinite(t) and math.isfinite(df) and df > 0):
        raise ValueError("expected finite t and positive df")
    t2 = t * t
    if t2 == 0.0:
        return 1.0
    if math.isinf(t2):
        return 0.0
    a, b = df / 2, 0.5
    x = df / (df + t2)
    if x <= 0.0:
        return 0.0
    if x < (a + 1) / (a + b + 2):
        return _beta_series(a, b, x)
    comp = t2 / (df + t2)
    if comp <= 0.0:
        return 1.0
    if comp >= 1.0:
        return 0.0
    return 1 - _beta_series(b, a, comp)


def t_tests(c: Contrast) -> dict:
    n1, n0 = c.n_with, c.n_without
    v1, v0 = c.sd_with**2 / n1, c.sd_without**2 / n0
    scale = F(1, n1) + F(1, n0)
    se2 = pooled_variance(c, F(0), 1) * scale
    student = float(c.delta) / math.sqrt(se2)
    welch = float(c.delta) / math.sqrt(v1 + v0)
    df = float((v1 + v0)**2 / (v1**2 / (n1 - 1) + v0**2 / (n0 - 1)))

    # Welch df is unimodal in r = v0/v1 with maximum at (n0-1)/(n1-1).
    # Separating the t and df extrema gives an outer envelope for p.
    a, b = c.sd_with, c.sd_without
    ratios = [((b + e) / (a - e))**2 * n1 / n0 for e in (-HALF_UNIT, HALF_UNIT)]
    peak = F(n0 - 1, n1 - 1)
    if ratios[0] <= peak <= ratios[1]:
        ratios.append(peak)
    dfs = [(1 + r)**2 / (F(1, n1 - 1) + r*r / (n0 - 1)) for r in ratios]
    student_bounds, welch_bounds = [], []
    for e, nu in ((-HALF_UNIT, max(dfs)), (HALF_UNIT, min(dfs))):
        diff = float(abs(c.delta) - 2*e)
        student_bounds.append(t_two_sided(diff / math.sqrt(pooled_variance(c, e, 1) * scale), c.df))
        welch_bounds.append(t_two_sided(diff / math.sqrt((a+e)**2/n1 + (b+e)**2/n0), float(nu)))
    return {
        "student": {"t": student, "df": c.df, "p": t_two_sided(student, c.df),
                    "p_rounding_bounds": student_bounds},
        "welch": {"t": welch, "df": df, "p": t_two_sided(welch, df),
                  "p_rounding_bounds": welch_bounds},
    }


def holm_adjust(p_values: list[F]) -> list[F]:
    adjusted = [F(0)] * len(p_values)
    largest = F(0)
    for rank, idx in enumerate(sorted(range(len(p_values)), key=p_values.__getitem__)):
        largest = max(largest, (len(p_values) - rank) * p_values[idx])
        adjusted[idx] = min(F(1), largest)
    return adjusted


def holm_audit() -> dict:
    """Conditional on a common family and raw printed p's. Missing ranks are unknown."""
    # Monotonicity in every p gives sharp limits by putting missing p's at 0 or 1.
    # All four censored p's contribute <390*0.0001, below the pair's 0.070 floor.
    pair = ["cyano", "amine"]
    raw = [F(TABLE3[k].printed_p) for k in pair]
    sizes = (len(TABLE3), len(BINARY_FEATURES) * len(ORBITALS), 130 * len(ORBITALS))
    bounds = {}
    for size in sizes:
        lower = holm_adjust(raw + [F(0)] * (size - 2))
        upper = holm_adjust(raw + [F("0.0001")] * 4 + [F(1)] * (size - 6))
        bounds[str(size)] = {key: [float(lower[i]), float(upper[i])] for i, key in enumerate(pair)}
    return {
        "assumption": "Printed p treated as raw in one family. Do not re-adjust corrected p.",
        "families": "Hypothetical families of 6 shown, 8 binary flags × 3 or 130 descriptors × 3. Ranks unknown.",
        "adjusted_p_bounds": bounds,
        "lower_allowing_print_rounding": float(2 * (raw[0] - F(1, 2000))),
        "alpha": 0.05,
    }


def marginal_contrast(tau: F, beta: F, gamma: F, p1: F, p0: F) -> F:
    """With-minus-without contrast for E[Y | X,Z] = a + tau X + beta Z + gamma XZ."""
    return tau + beta * (p1 - p0) + gamma * p1


def required_imbalance(delta: F, beta_limit: F, share: F) -> F:
    """Minimum |p1-p0| for an additive binary confounder of bounded magnitude.

    A value above one means the specified share cannot be explained this way.
    """
    return abs(delta) * share / beta_limit


def confounding_audit() -> dict:
    # Results p. 7 and Fig. 1 caption p. 8 disagree on the additive baseline.
    observed, prose, caption = F("2.66"), F("1.93"), F("1.97")
    scale = observed - caption
    ether, carbonyl = TABLE3["ether"], TABLE3["carbonyl"]
    both = 13
    p1 = F(both, ether.n_with)
    p0 = F(carbonyl.n_with - both, ether.n_without)
    bias = marginal_contrast(F(0), -scale, F(0), p1, p0)
    # Reverse the conditioning for the carbonyl gap question.
    ether_only, carbonyl_only = ether.n_with - both, carbonyl.n_with - both
    neither = carbonyl.n_without - ether_only
    ether_dp = F(both, carbonyl.n_with) - F(ether_only, carbonyl.n_without)
    n_amine = TABLE3["amine"].n_with
    amine_dp = [-F(n_amine, carbonyl.n_without), F(n_amine, carbonyl.n_with)]
    required_beta = abs(carbonyl.delta) / max(map(abs, amine_dp))
    baseline, e_gap, c_gap = F("3.20"), F("2.62"), F("2.51")
    with_c = (carbonyl_only * c_gap + both * observed) / carbonyl.n_with
    without_c = (neither * baseline + ether_only * e_gap) / carbonyl.n_without
    figure_counts = [88, 32, 60, both]  # Fig. 1B, neither / ether only / carbonyl only / both
    return {
        "identity": "E[Y|X,Z]=a+tau X+beta Z+gamma XZ, p_x=P(Z=1|X=x). "
                    "Delta=tau+beta*(p1-p0)+gamma*p1.",
        "gap_interaction_ev": {"observed": float(observed), "prose_expected": float(prose),
                               "caption_expected": float(caption), "from_prose": float(observed-prose),
                               "from_caption": float(scale)},
        "assumption": "Additive sensitivity checks set gamma=0. Bias bounds and minimum imbalances use "
                      "a hypothetical |beta| <= 0.69 eV. The five-amine calculation solves for |beta| instead.",
        "min_abs_delta_p": {
            key: {"half": str(required_imbalance(rule.delta_ev, scale, F(1, 2))),
                  "full": str(required_imbalance(rule.delta_ev, scale, F(1)))}
            for key, rule in TABLE4.items()
        },
        "figure_1b": {"counts": figure_counts, "total": sum(figure_counts)},
        "if_13_both_in_same_148": {
            "counts": [neither, ether_only, carbonyl_only, both],
            "p_carbonyl_with_ether": str(p1), "p_carbonyl_without_ether": str(p0),
            "delta_p": str(p1-p0), "max_abs_bias_ev": str(abs(bias)),
            "max_fraction_of_ether_delta": str(abs(bias) / ether.delta),
            "carbonyl_gap": {
                "ether_delta_p": str(ether_dp), "max_abs_bias_ev": str(scale * abs(ether_dp)),
                "figure_1b_means_ev": [str(with_c), str(without_c)],
                "without_carbonyl_disjoint": abs(without_c - carbonyl.mean_without) > 2 * HALF_UNIT,
            },
        },
        "if_5_amines_in_same_148": {
            "amine_delta_p_bounds": list(map(str, amine_dp)),
            "min_abs_gap_beta_ev": {"half": str(required_beta / 2), "full": str(required_beta)},
        },
    }


# Table 6, p. 10. Preserve the printed ellipsis, even though it is not valid SMILES.
CHAMPIONS = {
    "conjugation": (1.28, 2.22, "COCCOCCN1c2ccccc2Sc2ccc(-c3ccc4nsnc4c3-c3cccs3)cc21"),
    "carbonyl": (1.49, 2.53, "CCc1cc(C)cc(CC)c1Nc1ccc(...)c2c1C(=O)c1ccccc1C2=O"),
    "cyano": (-4.01, -3.55, "N#Cc1ccc2c(c1)C(=O)c1ccc(C#N)cc1-2"),
    "ether": (-4.15, -4.62, "COCCOc1ccc2c(c1)Sc1cc(OCCOC)ccc1N2C"),
    "halogen": (-4.96, -5.67, "COCCOc1cc(Br)sc1-c1sc(Br)cc1OCCOC"),
}
SEED_EXAMPLES = {
    533: "COc1ccc(OC)c(C=O)c1",
    456: "COc1cc(C=O)cc(OC)c1",
    221: "N#Cc1cccc(N)c1",
    562: "CCc1cc(C)cc(CC)c1Nc1ccc(Nc2c(CC)cc(C)cc2CC)c2c1C(=O)c1ccccc1C2=O",
}


def visible_motifs(smiles: str) -> dict[str, int]:
    """Literal witnesses for Table 6 and the pinned seeds.

    Counts in the abbreviated row are lower bounds. The named ring patterns
    are specific to the champions. No general SMILES parser or RDKit assignment.
    """
    phenothiazines = int("N1c2ccccc2Sc2ccc(" in smiles and smiles.endswith("cc21"))
    phenothiazines += int("c1ccc2c(c1)Sc1cc(OCCOC)ccc1N2C" in smiles)
    return {
        # Skip the ester oxygen of O=C1OC2 in lactones with a separate aryl ether.
        "ether": len(re.findall(r"(?<!O=)[Cc](?:\d|\()?O(?=[Cc])", smiles)),
        "carbonyl": len(re.findall(r"[Cc]\d?\(?=O|O=[Cc]", smiles)),
        "cyano": smiles.count("N#C") + smiles.count("C#N"),
        "bromine": smiles.count("Br"),
        "primary_amine": smiles.count("(N)"),
        "secondary_amine": len(re.findall(r"c(?:1|\()Nc", smiles)),
        "tertiary_amine": int("CCN1c" in smiles and smiles.endswith("cc21")) + smiles.count("ccc1N2C"),
        "phenothiazine": phenothiazines,
        "benzothiadiazole": smiles.count("c3ccc4nsnc4c3"),
        "thiophene": sum(smiles.count(s) for s in ("c3cccs3", "c1cc(Br)sc1", "c1sc(Br)cc1")),
    }


RAW_PATHS = {
    "seed_molecules.csv": "data/seed_molecules.csv",
    "statistical_analyzer.py": "chemnav/tools/statistical_analyzer.py",
    "feature_extractor.py": "chemnav/tools/feature_extractor.py",
    "feature_extractor_v2.py": "chemnav/tools/feature_extractor_v2.py",
    "champion_analysis.py": "chemnav/scripts/champion_analysis.py",
}
PDF_SHA256 = "bef11e5cd24a24e60815bdcf2476a808fa0e743103e599567b499d3a39c3804c"
RAW_SHA256 = {
    "seed_molecules.csv": "7109d51d068dbd556cd4748017aaf81841e35369d2f3eab1e9d009049b8c3d3a",
    "statistical_analyzer.py": "1eed3405f9472b3c44ecd00224cc59f913d5cf34bc31462fc051f4e5f716d653",
    "feature_extractor.py": "b95cd4d7c15ec3c27e7faca0295abc0913472f77dfda87db916f8d02e2d48855",
    "feature_extractor_v2.py": "79cb19cbffd7cc06c9e6e13ea4c6631b8587f913b5e8524a6171cac49d20bbde",
    "champion_analysis.py": "604a7ff6d302776a8ebb93c8925339c8579cc2bde1e19723c41e5f33fa8df3c9",
    "2601.17084v1.pdf": PDF_SHA256,
    "paper.pdf": PDF_SHA256,
}
SEED_HEADER = "ID,SMILES,HER,mol_weight,num_aromatic_rings,has_sulfur,has_nitrogen,has_halogen".split(",")


def _verify_seeds(text: str) -> dict:
    rows = csv.reader(io.StringIO(text, newline=""), strict=True)
    if next(rows, None) != SEED_HEADER:
        raise ValueError("seed_molecules.csv header mismatch")
    seeds = {}
    atom_fields = ("sulfur", "nitrogen", "halogen")
    features = {key: set() for key in (*atom_fields, "over_three_aromatic_rings", "ether",
                                       "primary_or_secondary_arylamine", "cyano")}
    screens = {key: set() for key in ("literal_forward", "uppercase_either_direction", "inclusive")}
    for line, row in enumerate(rows, 2):
        if len(row) != len(SEED_HEADER) or not row[1].strip():
            raise ValueError(f"malformed seed row {line}")
        ident, smiles, her, weight, rings, *flags = row
        if not ident.isdecimal() or int(ident) in seeds or not rings.isdecimal():
            raise ValueError(f"invalid seed ID or aromatic ring count at row {line}")
        if not all(math.isfinite(float(v)) for v in (her, weight)):
            raise ValueError(f"non-finite seed value at row {line}")
        atoms = [bool(re.search(pattern, smiles)) for pattern in ("[Ss]", "[Nn]", "F|Cl|Br|I")]
        if flags != list(map(str, atoms)):
            raise ValueError(f"seed atom flags mismatch at row {line}")
        seed_id = int(ident)
        seeds[seed_id] = smiles
        motifs = visible_motifs(smiles)
        for field, present in zip(atom_fields, atoms, strict=True):
            if present:
                features[field].add(seed_id)
        if int(rings) > 3:
            features["over_three_aromatic_rings"].add(seed_id)
        if motifs["ether"]:
            features["ether"].add(seed_id)
        if motifs["primary_amine"] or motifs["secondary_amine"]:
            features["primary_or_secondary_arylamine"].add(seed_id)
        if motifs["cyano"]:
            features["cyano"].add(seed_id)
        if "C=O" in smiles or "C(=O)" in smiles:
            screens["literal_forward"].add(seed_id)
        if re.search(r"C\d?\(?=O|O=C", smiles):
            screens["uppercase_either_direction"].add(seed_id)
        if motifs["carbonyl"]:
            screens["inclusive"].add(seed_id)

    counts = {k: len(ids) for k, ids in features.items()}
    if (len(seeds) != SEEDS or len(set(seeds.values())) != SEEDS
            or [counts[k] for k in atom_fields] != [11, 25, 16] or counts["over_three_aromatic_rings"] != 10
            or not SEED_EXAMPLES.items() <= seeds.items()):
        raise ValueError("expected 50 unique seeds with pinned feature counts and example SMILES")
    prefix, suffix = CHAMPIONS["carbonyl"][2].split("...")
    return {
        "rows": len(seeds), "counts": counts,
        "carbonyl_screens": {
            name: {"count": len(ids), "seed_ids": sorted(ids),
                   "cooccurrence": {k: len(ids & others) for k, others in features.items()}}
            for name, ids in screens.items()
        },
        "literal_champion_matches": [k for k, (_, _, s) in CHAMPIONS.items() if s in seeds.values()],
        "carbonyl_prefix_suffix_only": [i for i, s in seeds.items() if s.startswith(prefix) and s.endswith(suffix)],
    }


def _verify_source(name: str, text: str) -> None:
    """Check declarations and executable expressions on the pinned AST without running it."""
    tree = ast.parse(text, filename=name)
    blocks = {node.name: ast.unparse(node) for node in ast.walk(tree)
              if isinstance(node, (ast.ClassDef, ast.FunctionDef))}
    checks = {
        "statistical_analyzer.py": {
            "StatisticalAnalyzer": [f"BINARY_FEATURES = {BINARY_FEATURES!r}",
                                    f"NUMERICAL_FEATURES = {NUMERICAL_FEATURES!r}",
                                    f"TARGET_PROPERTIES = {['her_experimental', *ORBITALS]!r}"],
            "_find_group_differences": ["for feature in self.BINARY_FEATURES", "self._compare_groups("],
            "_compare_groups": ["statistic, p = mannwhitneyu(group1, group0, alternative='two-sided')",
                                "effect = 1 - 2 * statistic / (n1 * n0)", "coefficient=float(effect)"],
        },
        "feature_extractor.py": {
            "FeatureExtractor": ["'carbonyl': '[CX3]=[OX1]'", "'ether': '[OD2]([#6])[#6]'",
                                 "'amine_tertiary': '[NX3]([#6])([#6])[#6]'"],
            "extract_features_from_memory": ["extract_features_from_memory_v2(memory)", "'fr_NH2'", "'fr_NH1'",
                                             "'fr_C_O'", "'fr_C_O_noCOO'",
                                             "'fr_ether'", "'custom_oxadiazole'", "num_conjugated_double_bonds=0",
                                             "longest_conjugation_length=0"],
        },
        "feature_extractor_v2.py": {
            "ExpandedFeatureExtractor": ["'oxadiazole': 'c1nnoc1'", "'benzothiadiazole': 'c1ccc2nsnc2c1'",
                                         "dir(Fragments)", "features['num_aromatic_rings']", "features['num_halogens']"],
        },
        "champion_analysis.py": {
            "main": ["memory.get_successful_calculations()", "molecules_data[:args.top_n]",
                     "molecules_data[args.top_n:]", "analyze_champion_molecules(champions, baseline)"],
        },
    }
    for block, fragments in checks[name].items():
        if block not in blocks or any(fragment not in blocks[block] for fragment in fragments):
            raise ValueError(f"{name} structure mismatch in {block}")
    if name == "statistical_analyzer.py" and "ttest_ind(" in blocks["_compare_groups"]:
        raise ValueError("unexpected t-test in _compare_groups")


def _is_link(path: Path) -> bool:
    # Windows junctions are mount-point reparse records, distinct from symlinks.
    return path.is_symlink() or (os.name == "nt" and os.path.lexists(path)
                                 and path.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT)


def _reject_links_within(root: Path, candidate: Path) -> None:
    rel_parts = candidate.relative_to(root).parts
    cur = root
    for part in rel_parts:
        cur = cur / part
        if _is_link(cur):
            raise ValueError(f"Symlink rejected in raw directory: {cur}")


def verify_raw_dir(raw_dir: Path) -> dict:
    """Hash every supplied copy, including duplicate layouts and optional PDFs."""
    if _is_link(raw_dir):
        raise ValueError(f"Symlinked raw directory rejected: {raw_dir}")
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw directory does not exist: {raw_dir}")
    verified, sources = {}, set()
    for name, expected in RAW_SHA256.items():
        paths = [raw_dir / name]
        if name in RAW_PATHS:
            paths.append(raw_dir / RAW_PATHS[name])
        supplied = []
        for path in paths:
            _reject_links_within(raw_dir, path)
            if path.exists():
                if not path.is_file():
                    raise ValueError(f"Expected regular file in raw directory: {path}")
                supplied.append(path)
        if name in RAW_PATHS and not supplied:
            raise FileNotFoundError(f"Missing {name} or {RAW_PATHS[name]} in {raw_dir}")
        for path in supplied:
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            if digest != expected:
                raise ValueError(f"SHA-256 mismatch for {path}: {digest} != {expected}")
            verified[path.relative_to(raw_dir).as_posix()] = digest
            if name == "seed_molecules.csv":
                seeds = _verify_seeds(data.decode("utf-8"))
            elif name.endswith(".py"):
                _verify_source(name, data.decode("utf-8"))
                sources.add(name)
    return {"sha256": verified, "seeds": seeds, "static_source_checks": len(sources)}


def _rule_record(key: str, position: int) -> dict:
    c, summary = TABLE3[key], TABLE4[key]
    if (c.delta, c.printed_d) != (summary.delta_ev, summary.printed_d):
        raise ValueError(f"Tables 3 and 4 disagree for {key}")
    boxes = effect_boxes(c)
    lo, hi = c.printed_d - HALF_UNIT, c.printed_d + HALF_UNIT
    transfer = {"solvated_d": summary.gbsa_d, "b3lyp_column": summary.b3lyp}
    if summary.b3lyp not in ("✓", "---"):
        b3 = F(summary.b3lyp)
        transfer.update(b3lyp_ev=float(b3), b3lyp_over_dftb=float(b3/c.delta),
                        dftb_over_b3lyp=float(c.delta/b3),
                        b3lyp_magnitude_over_gbsa_sd=abs(float(b3)) / GBSA[summary.target]["sd_ev"])
        if summary.target == "gap":
            transfer["gap_rmse_over_b3lyp_shift"] = float(F(str(B3LYP["gap"]["rmse_ev"])) / abs(b3))
    if summary.target == "gap":
        transfer.update(gap_rmse_over_shift=B3LYP["gap"]["rmse_ev"] / abs(float(c.delta)),
                        gap_mae_over_shift=B3LYP["gap"]["mae_ev"] / abs(float(c.delta)))
    return {
        "task_id": "chemnav-" + key, "status": "preliminary" if key == "amine" else "computed",
        "table3_row": list(TABLE3).index(key) + 1, "table4_row": position, "target": summary.target,
        "n_with": c.n_with, "n_without": c.n_without, "n": c.n_with + c.n_without,
        "mean_with_ev": float(c.mean_with), "sd_with_ev": float(c.sd_with),
        "mean_without_ev": float(c.mean_without), "sd_without_ev": float(c.sd_without),
        "delta_ev": float(c.delta), "delta_exact": str(c.delta),
        "delta_interval_ev": [str(c.delta - 2*HALF_UNIT), str(c.delta + 2*HALF_UNIT)],
        "printed_p": c.printed_p, "printed_d": float(c.printed_d),
        "printed_d_interval": [str(lo), str(hi)],
        **{f"{name}_excluded": excludes_printed_d(name, boxes[name], c.printed_d)
           for name in STANDARDIZATIONS},
        "effects": {name: box.report(math.pi if name == "hedges_g" else 1)
                    for name, box in boxes.items()},
        **t_tests(c), "transfer": transfer,
    }


def evaluate() -> dict:
    if _is_link(REGISTRY):
        raise ValueError(f"Symlinked registry rejected: {REGISTRY}")
    registry_present = REGISTRY.is_file()
    if registry_present:
        check_registry(REGISTRY)
    records = [_rule_record(key, i) for i, key in enumerate(TABLE4, 1)]
    totals = {r["n"] for r in records}
    if totals != {148}:
        raise ValueError(f"Table 3 sample totals differ from 148: {totals}")
    n, = totals
    runs, cycles_per_run, per_cycle = 4, 5, 10
    total, completed = 200, 200  # Table 7, p. 11
    if runs * cycles_per_run * per_cycle != total:
        raise ValueError("Methods cycle counts disagree with Table 7")
    return {
        "meta": {
            "paper": "arXiv:2601.17084v1", "repo_commit": CHEMNAV_COMMIT,
            "registry_checked": registry_present, "total_rules": len(records),
            "rounding": "Closed ±0.005 eV per mean and SD, ±0.005 on printed d. "
                        "signed_squares gives x*abs(x) at low, nominal, high. Divide by pi for Hedges g.",
            "probabilities": "Incomplete-beta p-value bounds use ordinary float64 without outward-directed rounding.",
        },
        "campaign": {
            "seeds": SEEDS, "runs": runs, "cycles_per_run": cycles_per_run,
            "cycles": runs * cycles_per_run, "per_cycle": per_cycle, "total": total,
            "successful": completed, "success_pct": 100 * completed / total,
            "table3_n_per_row": n, "unexplained_gap": completed - n,
            "additional_if_seeds_included": total - SEEDS,
            "hypothetical_only": {"successful": 199, "success_pct": 100 * 199 / total, "gap": 199 - n},
            "gbsa_n": 50, "b3lyp_n": 25, "champions_in_both": len(CHAMPIONS),
        },
        "records": records,
        **{f"{name}_exclusions": [r["task_id"] for r in records if r[f"{name}_excluded"]]
           for name in STANDARDIZATIONS},
        "all_four_exclusions": [r["task_id"] for r in records
                                if all(r[f"{name}_excluded"] for name in STANDARDIZATIONS)],
        "variance_partition": variance_partition_audit(),
        "holm": holm_audit(), "confounding": confounding_audit(),
        "validation": {"gbsa": GBSA, "b3lyp_def2_svp": B3LYP,
                       "scope": "Shared offsets cancel in contrasts. Per-molecule RMSE gives no standard "
                                "error for this group difference."},
        "pipeline": {
            "binary_features": BINARY_FEATURES, "numerical_features": NUMERICAL_FEATURES,
            "targets": ["her_experimental", *ORBITALS],
            "no_binary_flag": ["halogen", "conjugation"],
            "comparison": "Two-sided Mann–Whitney U, rank-biserial 1 - 2U/(n1*n0). No t-test or Cohen's d.",
            "scope": "Static checks of the pinned repository cannot establish the historical execution path.",
            "definitions": "v1 carbonyl [CX3]=[OX1], ether [OD2]([#6])[#6] and amines including tertiary. "
                           "Default v2 adapter uses fr_C_O OR fr_C_O_noCOO, fr_ether OR custom_oxadiazole, "
                           "fr_NH2 OR fr_NH1, and zeros both "
                           "conjugation fields. The manuscript uses >3 aromatic rings for conjugation.",
            "champion_script": "Ranks successful database calculations by property, compares top N to the rest.",
        },
        "champions": [
            {"key": key, "target": TABLE4[key].target, "dftb_ev": dftb, "b3lyp_ev": b3,
             "smiles": smiles, "abbreviated": "..." in smiles, "visible_motifs": visible_motifs(smiles)}
            for key, (dftb, b3, smiles) in CHAMPIONS.items()
        ],
        "seed_examples": {str(i): {"smiles": s, "visible_motifs": visible_motifs(s)}
                          for i, s in SEED_EXAMPLES.items()},
    }


def format_text(report: dict) -> str:
    meta, campaign = report["meta"], report["campaign"]
    audit = report["variance_partition"]
    linear = audit["orbital_linearity"]
    rows = report["records"]
    by_id = {r["task_id"]: r["transfer"] for r in rows}
    carbonyl = by_id["chemnav-carbonyl"]
    gap = report["validation"]["b3lyp_def2_svp"]["gap"]
    registry = "checked" if meta["registry_checked"] else "absent"
    lines = [
        f"ChemNavigator 6-Rule Unified Benchmark | {meta['paper']} | registry {registry}",
        f"chemnav-carbonyl  DFTB+ {float(TABLE3['carbonyl'].delta):+.2f} → B3LYP {carbonyl['b3lyp_ev']:+.2f} eV"
        f" ({carbonyl['dftb_over_b3lyp']:.2f}× smaller). Gap RMSE {gap['rmse_ev']} eV"
        f" is {carbonyl['gap_rmse_over_b3lyp_shift']:.2f}× the B3LYP shift magnitude.",
        report["validation"]["scope"],
        f"Table 7: {campaign['runs']} runs × {campaign['cycles_per_run']} cycles × {campaign['per_cycle']} "
        f"= {campaign['total']} molecules, {campaign['successful']} successful ({campaign['success_pct']:g}%).",
        f"Table 3: {campaign['table3_n_per_row']} per row, unexplained gap {campaign['unexplained_gap']}. "
        f"GBSA n={campaign['gbsa_n']}, B3LYP/def2-SVP n={campaign['b3lyp_n']}, both include five champions.",
        f"{campaign['seeds']} seeds. Membership of the analysis samples is unknown.",
        "Rule                    T3/T4  with/out  target    Δ eV  printed d   pooled d [closed box]       RMS d [closed box]",
    ]
    for r in rows:
        effect = r["effects"]["pooled_d"]
        low, high = effect["interval"]
        rms_lo, rms_hi = r["effects"]["rms_d"]["interval"]
        lines.append(f"{r['task_id']:23} {r['table3_row']}/{r['table4_row']}    "
                     f"{r['n_with']:3}/{r['n_without']:<3}   {r['target']:5}   {r['delta_ev']:+.2f}    "
                     f"{r['printed_d']:+.2f}     "
                     f"{effect['value']:+.4f} [{low:+.4f}, {high:+.4f}]   [{rms_lo:+.4f}, {rms_hi:+.4f}]")
    lines.append(f"Printed d ±0.005 excluded by pooled d in {len(report['pooled_d_exclusions'])}/6 rows,"
                 f" by RMS d in {len(report['rms_d_exclusions'])}/6. Pooled, population, Hedges and RMS all exclude "
                 + ", ".join(report["all_four_exclusions"]) + ". Amine is preliminary.")
    lines.append("Table 3 partition       mean (eV)       SS_tot (eV²) ddof=1       SS_tot (eV²) ddof=0")
    for key, row in audit["rows"].items():
        bounds = [f"[{float(F(lo)):.4f}, {float(F(hi)):.4f}]" for lo, hi in row["ss_tot_ev2"].values()]
        lines.append(f"{key:22} {float(F(row['weighted_mean_ev'])):+9.4f}       " + "        ".join(bounds))
    lines.extend([
        f"Carbonyl SS above conjugation for both conventions: {all(audit['carbonyl_above_conjugation'].values())}."
        f" Ether (ddof=1) above halogen and amine (ddof=0): {all(audit['ether_ddof1_above_ddof0'].values())}.",
        f"Gap − (LUMO − HOMO) on p. 4 is {linear['overview_residual_ev']} eV"
        f" against a {linear['rounding_limit_ev']} eV rounding limit. Table 3 means compatible:"
        f" {linear['table3_means_consistent']}. Table 1 shifts: {linear['table1_shift_identity']}."
        f" Table 2 MAE upper equality: {linear['table2_mae_upper_equality']}.",
        meta["probabilities"],
    ])
    lines.append("Two-sided tests          printed p    Student t (df=146)   p        Welch t        df             p")
    for r in rows:
        s, w = r["student"], r["welch"]
        lines.append(f"{r['task_id']:23} {r['printed_p']:>9}    {s['t']:+9.4f}   {s['p']:13.6g}"
                     f"    {w['t']:+9.4f} {w['df']:9.4f} {w['p']:13.6g}")
    ether = by_id["chemnav-ether"]
    conjugation = by_id["chemnav-conjugation"]
    confounding = report["confounding"]
    interaction = confounding["gap_interaction_ev"]
    control = confounding["if_13_both_in_same_148"]["carbonyl_gap"]
    amine = confounding["if_5_amines_in_same_148"]["min_abs_gap_beta_ev"]
    lines.extend([
        f"Holm if printed p is raw: cyano and amine both ≥{report['holm']['lower_allowing_print_rounding']:.3f} "
        "including rounding (hypothetical families of 6, 24 or 390 tests). Full ranks unknown.",
        "StatisticalAnalyzer: " + report["pipeline"]["comparison"],
        report["pipeline"]["scope"],
        "No binary halogen or extended conjugation contrast in this path.",
        f"Gap RMSE {gap['rmse_ev']} eV / |shift| (carbonyl, conjugation): {carbonyl['gap_rmse_over_shift']:.3f}×, "
        f"{conjugation['gap_rmse_over_shift']:.3f}×. MAE {gap['mae_ev']} eV: {carbonyl['gap_mae_over_shift']:.3f}×, "
        f"{conjugation['gap_mae_over_shift']:.3f}×.",
        f"B3LYP ether {ether['b3lyp_ev']:+.2f} eV ({ether['b3lyp_over_dftb']:.2f}× DFTB+), "
        f"halogen {by_id['chemnav-halogen']['b3lyp_ev']:+.2f} eV.",
        "Table 4: conjugation and cyano have checkmarks without numerical B3LYP effects. "
        "Amine has neither GBSA nor B3LYP validation.",
        "Table 6 carbonyl SMILES abbreviated. Seed 562 has two diarylamines and two carbonyls.",
        f"If the same 148 include five amines, an additive amine term alone needs |β| ≥"
        f" {float(F(amine['full'])):.2f} eV to explain the full gap shift.",
        f"If the same 148 include 13 joint cases, Fig. 1B control bars imply "
        f"{float(F(control['figure_1b_means_ev'][1])):.4f} vs Table 3 "
        f"{float(TABLE3['carbonyl'].mean_without):.2f} eV without carbonyl.",
        f"Gap interaction from observed minus expected is {interaction['from_prose']:+.2f} eV from prose "
        f"vs {interaction['from_caption']:+.2f} from caption.",
    ])
    if "raw_verification" in report:
        raw = report["raw_verification"]
        lines.append(f"Raw verification PASS: {len(raw['sha256'])} SHA-256 checks, "
                     f"{raw['seeds']['rows']} seeds, {raw['static_source_checks']} static source checks. "
                     f"Carbonyl prefix/suffix only: {raw['seeds']['carbonyl_prefix_suffix_only']}.")
        for name, screen in raw["seeds"]["carbonyl_screens"].items():
            pairs = ", ".join(f"{k} {v}" for k, v in screen["cooccurrence"].items())
            lines.append(f"Seed carbonyl screen {name}: {screen['count']}/{raw['seeds']['rows']} ({pairs}).")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description="Unified benchmark and audit of six ChemNavigator design rules.")
    cli.add_argument("--json", action="store_true", help="emit structured JSON report")
    cli.add_argument("--raw-dir", type=Path, help="verify five pinned files (flat or repository layout, PDF optional)")
    args = cli.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = evaluate()
    if args.raw_dir is not None:
        report["raw_verification"] = verify_raw_dir(args.raw_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) if args.json else format_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
