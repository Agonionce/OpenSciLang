"""Unified quantitative benchmark and coding audit for all 22 RLMRF C-H activation rules.

Covers all 22 ``rlmrf-*`` entries in ``conjectures.json`` (Lin et al., ACS Central
Science 2025, 11(7), 1135-1146, PMC12291106; pinned commit 66cee5ac of
Wang-Group/Reasoning-Language-Model-as-Rule-Finder). Pure Python stdlib; runs
offline and optionally checks a local raw repository via ``--data`` (which reads
73 files: 3 SHA-256-pinned root files + 70 semantically checked LOO fold CSVs).
``best_rules.txt`` and ``best_rule_code.txt`` were manually inspected during
preparation and remain outside ``--data`` runtime verification.
"""
import argparse
from collections import defaultdict
import csv
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import statistics
from typing import NamedTuple

REPO_COMMIT = "66cee5ac0d371d78e16ff625de4d83f211c11bd0"
PRIMARY_SHA256 = {
    "agent/data/data.csv": "b1713f5a53c0f37cb8425a9d28ebaf836ca36272fce5cd4df77e8a5966965cbd",
    "results/rule_selection_o1/o1_rules_SHAP_value/mean_shap_values.csv":
        "5585254a202ee439201e2327f38b51cf090c6ac2427e065f78d1ef3c1abac752",
    "results/rule_selection_o1/o1_rules_SHAP_value/top_20_shap_features.txt":
        "982417aa3f4c8ba283432f46388974cf81fbbbe4cf9d0936cdead5c4b65be982",
}
TERNARY_MAP = {"-1": -1, "0": 0, "1": 1}
HIGH_LOW_MAP = {"True": True, "False": False}

# Exact 36-modifier dataset (agent/data/data.csv): (1-based idx, CAS, SMILES, yield, Fe_loading, pKa).
SAMPLES = (
    (1, "56-86-0", "C(CC(=O)O)[C@@H](C(=O)O)N", "0.711252035", "0.83", "2.2"),
    (2, "6232-88-8", "C1=CC(=CC=C1CBr)C(=O)O", "0.696789832", "0.3", "4.0"),
    (3, "56-84-8", "C([C@@H](C(=O)O)N)C(=O)O", "0.660562221", "0.41", "2.2"),
    (4, "660-88-8", "C(CCN)CC(=O)O", "0.507142857", "0.3", "4.7"),
    (5, "150-13-0", "C1=CC(=CC=C1C(=O)O)N", "0.680836113", "0.22", "4.9"),
    (6, "124-07-2", "CCCCCCCC(=O)O", "0.687228122", "0.69", "4.8"),
    (7, "5704-04-1", "C(C(=O)O)NC(CO)(CO)CO", "0.456500877", "0.66", "2.3"),
    (8, "4654-08-4", "C1=CC(=CC=C1CCCCC(=O)O)O", "0.519607483", "0.54", "4.7"),
    (9, "22282-72-0", "C1=CNC(=O)C=C1C(=O)O", "0.659786184", "0.65", "2.5"),
    (10, "526-95-4", "C([C@H]([C@H]([C@@H]([C@H](C(=O)O)O)O)O)O)O", "0.656840941", "0.88", "3.3"),
    (11, "1074-36-8", "C1=CC(=CC=C1C(=O)O)S", "0.066165255", "0.87", "3.8"),
    (12, "16024-58-1", "COCCOCCOCC(=O)O", "0.029961003", "0.36", "3.3"),
    (13, "4385-76-6", "C1=CC(=CC=C1C2=CC=NC=C2)C(=O)O", "0.126814958", "0.43", "3.9"),
    (14, "63-91-2", "C1=CC=C(C=C1)C[C@@H](C(=O)O)N", "0.091231602", "0.42", "2.3"),
    (15, "2706-90-3", "C(=O)(C(C(C(C(F)(F)F)(F)F)(F)F)(F)F)O", "0.105724727", "0.37", "0.1"),
    (16, "153-94-6", "C1=CC=C2C(=C1)C(=CN2)C[C@H](C(=O)O)N", "0.614409241", "0.36", "2.3"),
    (17, "37718-11-9", "C1=C(C=NN1)C(=O)O", "0.641912417", "1.35", "3.6"),
    (18, "552-30-7", "C1=CC2=C(C=C1C(=O)O)C(=O)OC2=O", "0.631961207", "0.59", "3.3"),
    (19, "107-96-0", "C(CS)C(=O)O", "0.688639831", "0.8", "4.1"),
    (20, "616-76-2", "C1=CC(=C(C=C1C=O)C(=O)O)O", "0.20342965", "0.38", "2.6"),
    (21, "619-66-9", "C1=CC(=CC=C1C=O)C(=O)O", "0.0", "0.45", "3.6"),
    (22, "62-23-7", "C1=CC(=CC=C1C(=O)O)[N+](=O)[O-]", "0.645466642", "0.86", "3.4"),
    (23, "59-67-6", "C1=CC(=CN=C1)C(=O)O", "0.585092593", "0.6", "2.8"),
    (24, "99-94-5", "CC1=CC=C(C=C1)C(=O)O", "0.269489422", "0.44", "4.4"),
    (25, "14486-03-4", "CSCC[C@@H](C(=O)NCC(=O)O)N", "0.396053406", "0.29", "3.0"),
    (26, "102878-73-9", "C1=CN=CC=C1CCCC(=O)O", "0.673499028", "0.59", "4.6"),
    (27, "5333-34-6", "COC1=C(C=C(C=C1)C(=O)CCC(=O)O)OC", "0.487430174", "0.44", "4.2"),
    (28, "2482-25-9", "C1=CC(=CC=C1C(=O)NCC(=O)O)O", "0.049113312", "0.2", "3.6"),
    (29, "502-50-1", "C(CC(=O)O)C(=O)CCC(=O)O", "0.045271477", "0.17", "4.3"),
    (30, "50632-83-2", "C(CC(=O)O)CNC(=O)C(F)(F)F", "0.084698664", "0.18", "4.4"),
    (31, "3710-42-7", "C(CCCO)CCC(=O)O", "0.049189139", "0.26", "4.8"),
    (32, "501-97-3", "C1=CC(=CC=C1CCC(=O)O)O", "0.09208251", "0.15", "4.6"),
    (33, "929-17-9", "C(CCCN)CCC(=O)O", "0.295387675", "0.29", "4.8"),
    (34, "791028-27-8", "C(COCCOCCN)C(=O)O", "0.207341836", "0.26", "4.2"),
    (35, "692-04-6", "CC(=O)NCCCC[C@@H](C(=O)O)N", "0.273189562", "0.28", "2.6"),
    (36, "1002-57-9", "C(CCCC(=O)O)CCCN", "0.202356234", "0.2", "4.8"),
)


class RuleSpec(NamedTuple):
    rule_id: str; fold: int; rule_num: int; locator: str; shap_rank: int | None
    mean_shap: str; in_selected: bool; held_out: int
    pos_ids: tuple[int, ...]; neg_ids: tuple[int, ...]
    defect_category: str; defect_tag: str; defect_note: str


RULES = (
    RuleSpec(
        "rlmrf-1-15", 1, 15, "LOO_1_Rule 15 · best_rules.txt · L197",
        4, "0.01503105003274084", False, 1, (), (11,), "none", "none",
        "Singleton (#11; contrasts high-yield aliphatic thiol #19, enc=0); duplicate of 23-6; "
        "held-out #1 enc=0; not in best_selected_train_mtx.csv; benzene-only SMARTS '[SX2H]-c1ccccc1'.",
    ),
    RuleSpec(
        "rlmrf-3-1", 3, 1, "LOO_3_Rule 1 · best_rules.txt · L5",
        13, "-0.013072323594147832", True, 3, (5, 22), (),
        "in_dataset_code_defect", "smarts_unsatisfiable",
        "'[c][CH2Br]' parses as unsatisfiable c[C&H2&Br], missing #2; labels -NH2 as EWG.",
    ),
    RuleSpec(
        "rlmrf-3-2", 3, 2, "LOO_3_Rule 2 · best_rules.txt · L18",
        15, "0.011941871332614021", True, 3, (), (11, 20, 24, 28),
        "in_dataset_code_defect", "smarts_overmatch",
        "3/best_rule_code.txt L82 (operational acid SMARTS; L4 is an unreferenced duplicate) "
        "'[c][C](=O)[O,H]' (H=H1) misfires on benzamide #28; L12-14 omit para check (catches ortho-OH #20).",
    ),
    RuleSpec(
        "rlmrf-7-2", 7, 2, "LOO_7_Rule 2 · best_rules.txt · L17",
        8, "-0.013864372891620612", False, 7, (5, 22), (),
        "in_dataset_code_defect", "smarts_overmatch",
        "'c1ccc(N)cc1' matches a six-membered aromatic carbon ring with an attached non-aromatic "
        "nitrogen, falsely flagging 4-nitrobenzoic acid #22.",
    ),
    RuleSpec(
        "rlmrf-8-5", 8, 5, "LOO_8_Rule 5 · best_rules.txt · L37",
        18, "0.011454288118022909", True, 8, (), (20, 21), "none", "none",
        "Exact 2-sample aldehyde vector shared with 10-8, 11-3, 12-4, 14-9.",
    ),
    RuleSpec(
        "rlmrf-10-2", 10, 2, "LOO_10_Rule 2 · best_rules.txt · L7",
        16, "-0.011785803755495913", False, 10, (5,), (),
        "example_defect", "absent_example",
        "Cites 4-hydroxybenzoic acid (absent from all 36 samples); singleton #5.",
    ),
    RuleSpec(
        "rlmrf-10-8", 10, 8, "LOO_10_Rule 8 · best_rules.txt · L35",
        12, "0.013100444116806064", True, 10, (), (20, 21),
        "scope_limitation", "scope_mismatch",
        "Claims ring EWGs broadly, but code checks only formyl '[c][CX3H](=O)'; "
        "nitro exclusion redundant within these 36 modifiers.",
    ),
    RuleSpec(
        "rlmrf-11-3", 11, 3, "LOO_11_Rule 3 · best_rules.txt · L22",
        17, "0.011659856328064797", True, 11, (), (20, 21), "none", "none",
        "Exact 2-sample aldehyde vector shared with 8-5, 10-8, 12-4, 14-9.",
    ),
    RuleSpec(
        "rlmrf-12-4", 12, 4, "LOO_12_Rule 4 · best_rules.txt · L15",
        20, "0.010191390429183234", True, 12, (), (20, 21), "none", "none",
        "Exact 2-sample aldehyde vector shared with 8-5, 10-8, 11-3, 14-9.",
    ),
    RuleSpec(
        "rlmrf-12-6", 12, 6, "LOO_12_Rule 6 · best_rules.txt · L23",
        5, "0.014283694912782476", True, 12, (), (31, 33, 36),
        "scope_limitation", "six_ch2_chain_narrowing",
        "Sparse (n=3); associated with low Fe_loading (mean Fe=0.250); best_rule_code.txt "
        "L31-37 & L119-122 require six consecutive '[CH2]' atoms (narrower than best_rules.txt "
        "L23's 6+ carbon aliphatic chain under IUPAC P-65.1.2.1 parent-acid counting), omitting "
        "#10 (Pentahydroxyhexanoic acid, y=0.656841 High, enc=0) and #35 (6-Acetamido-2-aminohexanoic "
        "acid, y=0.273190 Low, enc=0). Hydroxyl/amino 6+-carbon parent-chain expansion "
        "(+#10, #35 -> 5 mols): acc 4/5, mean 0.182311 -> 0.295393, Fisher 26/77, "
        "MWU 100525/188496; broader polar-group sensitivity (+#29 4-oxoheptanedioic acid, "
        "7-carbon parent chain with polar ketone -> 6 mols): acc 5/6, mean 0.253706, "
        "Fisher 11/62, MWU 26366/121737.",
    ),
    RuleSpec(
        "rlmrf-14-5", 14, 5, "LOO_14_Rule 5 · best_rules.txt · L39",
        6, "0.014091496270234675", True, 14, (), (25, 28, 30, 35), "none", "none",
        "All 4 matched amides have low Fe_loading in [0.18, 0.29].",
    ),
    RuleSpec(
        "rlmrf-14-9", 14, 9, "LOO_14_Rule 9 · best_rules.txt · L67",
        14, "0.012292847670539344", True, 14, (), (20, 21),
        "scope_limitation", "unattached_ring_aldehyde",
        "best_rule_code.txt L89 checks aromatic_ring and aldehyde_group separately without ring attachment.",
    ),
    RuleSpec(
        "rlmrf-19-5", 19, 5, "LOO_19_Rule 5 · best_rules.txt · L11",
        9, "0.013734134041289266", False, 19, (), (11, 19, 25), "none", "none",
        "Fails on held-out sample #19 (3-sulfanylpropanoic acid, y=0.689).",
    ),
    RuleSpec(
        "rlmrf-23-6", 23, 6, "LOO_23_Rule 6 · best_rules.txt · L18",
        11, "0.013188887260058041", False, 23, (), (11,),
        "in_dataset_code_defect", "invalid_smarts",
        "'[SX2H][C;!R][C;!R]?[C;!R]?' uses optional '?' syntax invalid in SMARTS context -> None, "
        "caught silently; erases +1 (#19).",
    ),
    RuleSpec(
        "rlmrf-24-2", 24, 2, "LOO_24_Rule 2 · best_rules.txt · L20",
        3, "-0.018974911414393194", True, 24, (2, 5, 22), (),
        "chem_classification_scope", "chem_misclass_no_para",
        "Text+code classify neutral aromatic -NH2 ('[c][NX3H2]') as EWG (chemically misleading "
        "for neutral aromatic amines, though Lin et al. explicitly discuss amine protonation / "
        "Fe3+ coordination potentially altering amino-group electronics); text specifies para "
        "position (L20, L22), whereas code only (L12-19, L246-252) omits the para-position "
        "constraint (archived vector still matches para-substituted #2, #5, #22).",
    ),
    RuleSpec(
        "rlmrf-29-9", 29, 9, "LOO_29_Rule 9 · best_rules.txt · L54",
        2, "-0.02267309727253224", False, 29, (),
        (2, 5, 9, 11, 13, 17, 18, 20, 21, 22, 23, 24),
        "in_dataset_code_defect", "smarts_tautology",
        "Requires '[OX2H]' (present in every -COOH), flagging all 12 aromatic acids (acc=5/12); "
        "omits explicitly cited #32 (enc=0; note #32 has a propionic-acid side chain, not a "
        "strict benzoic acid, independent of the '[OX2H]' defect).",
    ),
    RuleSpec(
        "rlmrf-30-2", 30, 2, "LOO_30_Rule 2 · best_rules.txt · L18",
        1, "-0.026620093372910207", True, 30, (2, 5), (11, 13, 18, 21, 22, 24),
        "in_dataset_code_defect", "smarts_nitro_inversion",
        "Two distinct failure mechanisms in yield_o1/30/best_rule_code.txt: (1) #22: neutral "
        "nitro SMARTS '[NX3](=O)=O' (L9) fails to match charge-separated nitro '[N+](=O)[O-]', "
        "causing erroneous -1 encoding; (2) #18: benzoic-acid core check (L135) and "
        "para-substitution check (L139-140) admit fused anhydride #18, which falls through to the "
        "negative default (L145-146). Archived encoding: 6/8 (75.0%); retrospective nitro-only "
        "repair changes #22 to +1 while leaving #18 as -1 -> 7/8 (87.5%); retrospective nitro + "
        "exclude fused anhydride #18 -> 7/7 (100%).",
    ),
    RuleSpec(
        "rlmrf-32-14", 32, 14, "LOO_32_Rule 14 · best_rules.txt · L151",
        19, "-0.011104175867678907", True, 32, (),
        (2, 5, 8, 11, 13, 14, 16, 18, 20, 21, 22, 24, 27, 28, 32),
        "in_dataset_code_defect", "smarts_tautology",
        "'edg' includes '[OX2H]' (satisfied by -COOH), making the rule globally overinclusive "
        "across all 15 benzene-containing carboxylic acids (acc=8/15); held-out #32 "
        "(3-(4-hydroxyphenyl)propanoic acid, C1=CC(=CC=C1CCC(=O)O)O) independently possesses a "
        "genuine phenolic -OH and would still satisfy '[OX2H]' even after fixing the -COOH overmatch.",
    ),
    RuleSpec(
        "rlmrf-8-7", 8, 7, "LOO_8_Rule 7 · best_rules.txt L52",
        None, "0.007412132551309399", True, 8, (), (15, 30), "none", "none",
        "Sparse (n=2); associated with low Fe_loading (mean Fe=0.275); SMARTS checks -CF3 only.",
    ),
    RuleSpec(
        "rlmrf-10-7", 10, 7, "LOO_10_Rule 7 · best_rules.txt L31",
        None, "0.005262636102517658", False, 10, (), (12, 34), "none", "none",
        "Sparse (n=2); retained by Cell 1 RFECV but absent from fold-10 selected matrix.",
    ),
    RuleSpec(
        "rlmrf-12-1", 12, 1, "LOO_12_Rule 1 · best_rules.txt L3",
        None, "-0.007956843074381317", False, 12, (1, 3), (), "none", "none",
        "Sparse (n=2); retained by Cell 1 RFECV but absent from fold-12 selected matrix.",
    ),
    RuleSpec(
        "rlmrf-19-4", 19, 4, "LOO_19_Rule 4 · best_rules.txt L9",
        None, "-0.00596425648386962", True, 19, (9, 13, 16, 17, 23, 26), (),
        "scope_limitation", "aromatic_n_scope",
        "Uses aromatic '[n]' rather than broader heterocyclic-N wording; counterexample #13; "
        "associated with high Fe_loading (mean Fe=0.663).",
    ),
)

TEXT_CONTRADICTIONS = (
    (
        "para-OH direction", ("rlmrf-3-2",), ("rlmrf-10-2",),
        "3-2 predicts para-OH low (-1) as EDG; 10-2 predicts para-OH high (+1) as coordinating "
        "EDG (excluding -CH3, citing absent 4-hydroxybenzoic acid).",
    ),
    (
        "para-NH2 electronic class",
        ("rlmrf-3-1", "rlmrf-24-2", "rlmrf-30-2"),
        ("rlmrf-3-2", "rlmrf-10-2", "rlmrf-29-9"),
        "3-1/24-2/30-2 explicitly place -NH2 among EWGs (30-2 adds coordination clause); by "
        "contrast, 10-2 explicitly describes its listed coordinating substituents (including "
        "para-amino/hydroxyl) as electron-donating, 3-2 lists methyl/hydroxyl/thiol as EDGs and "
        "cites aminobenzoic acid separately as a coordination counterexample, and 29-9 explicitly "
        "excludes amino groups from its EDG rule.",
    ),
    (
        "short-chain aliphatic thiol", ("rlmrf-19-5",), ("rlmrf-23-6",),
        "19-5 predicts sulfur-containing modifiers generally low (-1, fails held-out #19); 23-6 "
        "distinguishes <=3C aliphatic thiols as high (+1, broken SMARTS) vs aromatic thiols low (-1).",
    ),
    (
        "ring-bound EWG direction",
        ("rlmrf-3-1", "rlmrf-24-2", "rlmrf-30-2"),
        ("rlmrf-10-8",),
        "Conflicting generalizations with explicit aldehyde/nitro qualifications (not universal "
        "direct disagreement on every compound): 3-1 (yield_o1/3/best_rules.txt L5-14, listing "
        "4-formylbenzoic acid #21 as a counterexample), 24-2 (yield_o1/24/best_rules.txt L20-22, "
        "explicitly excluding aldehydes), and 30-2 (coordinating EWGs) predict para ring EWGs "
        "high (+1), whereas 10-8 claims ring EWGs low (-1) with an explicit 4-nitrobenzoic acid "
        "exception and formyl-only code.",
    ),
)


def fisher_exact_2x2(a: int, b: int, c: int, d: int) -> Fraction:
    r1, c1, c2 = a + b, a + c, b + d
    pmf = lambda x: Fraction(math.comb(c1, x) * math.comb(c2, r1 - x), math.comb(c1 + c2, r1))
    p_obs = pmf(a)
    return sum((p for x in range(max(0, r1 - c2), min(r1, c1) + 1) if (p := pmf(x)) <= p_obs), Fraction(0))


def exact_mwu_two_sided(xs: list[Fraction], ys: list[Fraction]) -> tuple[Fraction, Fraction]:
    vals = [(v, 0) for v in xs] + [(v, 1) for v in ys]
    n1, n_tot = len(xs), len(xs) + len(ys)
    order = sorted(range(n_tot), key=lambda i: vals[i][0])
    ranks2, i = [0] * n_tot, 0
    while i < n_tot:
        j = i
        while j + 1 < n_tot and vals[order[j + 1]][0] == vals[order[i]][0]:
            j += 1
        for k in range(i, j + 1):
            ranks2[order[k]] = i + j + 2
        i = j + 1
    obs_r2, mean_r2 = sum(ranks2[:n1]), n1 * (n_tot + 1)
    dp: list[dict[int, int]] = [{} for _ in range(n1 + 1)]
    dp[0][0] = 1
    for r2 in ranks2:
        for k in range(n1, 0, -1):
            for s, cnt in dp[k - 1].items():
                dp[k][s + r2] = dp[k].get(s + r2, 0) + cnt
    extreme = sum(cnt for s, cnt in dp[n1].items() if abs(s - mean_r2) >= abs(obs_r2 - mean_r2))
    return Fraction(obs_r2 - n1 * (n1 + 1), 2), Fraction(extreme, math.comb(n_tot, n1))


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0 or x >= 1.0:
        return 0.0 if x <= 0.0 else 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x))
    front = x < (a + 1.0) / (a + b + 2.0)
    p, q, z = (a, b, x) if front else (b, a, 1.0 - x)
    qab, qap, qam = p + q, p + 1.0, p - 1.0
    c, d = 1.0, 1.0 / (1.0 - qab * z / qap or 1e-300)
    h = d
    for m in range(1, 201):
        m2 = 2 * m
        for aa in (m * (q - m) * z / ((qam + m2) * (p + m2)), -(p + m) * (qab + m) * z / ((p + m2) * (qap + m2))):
            d, c = 1.0 / ((1.0 + aa * d) or 1e-300), (1.0 + aa / c) or 1e-300
            h *= d * c
        if abs(d * c - 1.0) < 3e-14:
            break
    return bt * h / p if front else 1.0 - bt * h / p


def welch_ttest(xs: list[float], ys: list[float]) -> tuple[float | None, float | None, float | None]:
    """Two-sided Welch t-test with Welch-Satterthwaite degrees of freedom.

    Returns ``(None, None, None)`` if either group has fewer than 2 observations.
    Raises ``ValueError`` when both groups are constant or have zero combined
    variance (``se2 <= 0``), including identical constant groups where both
    ``t`` and ``df`` are ``0/0`` undefined.
    """
    n1, n2 = len(xs), len(ys)
    if n1 < 2 or n2 < 2:
        return None, None, None
    const_a = all(x == xs[0] for x in xs)
    const_b = all(y == ys[0] for y in ys)
    if const_a and const_b:
        raise ValueError("Welch t-test undefined: zero variance in both groups")
    m1, m2 = sum(xs) / n1, sum(ys) / n2
    v1 = 0.0 if const_a else statistics.variance(xs)
    v2 = 0.0 if const_b else statistics.variance(ys)
    se2 = v1 / n1 + v2 / n2
    if se2 <= 0.0:
        raise ValueError("Welch t-test undefined: zero variance in both groups")
    t = (m1 - m2) / math.sqrt(se2)
    df = (se2 ** 2) / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
    return t, df, _betainc(df / 2.0, 0.5, df / (df + t * t))


def holm_adjust(pvals: list[float]) -> list[float]:
    m, adj, prev = len(pvals), [0.0] * len(pvals), 0.0
    for rank, idx in enumerate(sorted(range(m), key=lambda i: pvals[i])):
        prev = min(1.0, max(prev, pvals[idx] * (m - rank)))
        adj[idx] = prev
    return adj


def bh_adjust(pvals: list[float]) -> list[float]:
    m, adj, prev = len(pvals), [0.0] * len(pvals), 1.0
    for rev, idx in enumerate(sorted(range(m), key=lambda i: pvals[i], reverse=True)):
        prev = min(1.0, min(prev, pvals[idx] * m / (m - rev)))
        adj[idx] = prev
    return adj


def _fmt_p(p: float | None) -> str:
    if p is None:
        return "N/A"
    if 0.0 < p < 1e-4:
        mant, exp = f"{p:.2e}".split("e")
        return f"{mant}e{int(exp)}"
    return f"{p:.4f}"


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    return s[len(s) // 2] if len(s) % 2 else (s[len(s) // 2 - 1] + s[len(s) // 2]) / 2.0


def _rule_vec(r: RuleSpec) -> tuple[int, ...]:
    pos, neg = set(r.pos_ids), set(r.neg_ids)
    return tuple(1 if i in pos else (-1 if i in neg else 0) for i in range(1, 37))


def _sensitivity_neg_only(sample_ids: tuple[int, ...], y_frac: list[Fraction], is_high: list[bool]) -> dict:
    grp_a = [i - 1 for i in sample_ids]
    grp_b = [i for i in range(len(y_frac)) if i not in grp_a]
    a_hi = sum(is_high[i] for i in grp_a)
    b_hi = sum(is_high[i] for i in grp_b)
    n_in = len(grp_a)
    n_corr = n_in - a_hi
    p_fish = fisher_exact_2x2(a_hi, n_in - a_hi, b_hi, len(grp_b) - b_hi)
    u_mwu, p_mwu = exact_mwu_two_sided([y_frac[i] for i in grp_a], [y_frac[i] for i in grp_b])
    return {
        "sample_ids": list(sample_ids),
        "n_in": n_in,
        "n_correct": n_corr,
        "accuracy": n_corr / n_in,
        "mean_a": sum(float(y_frac[i]) for i in grp_a) / n_in,
        "mean_b": sum(float(y_frac[i]) for i in grp_b) / len(grp_b),
        "p_fisher": float(p_fish),
        "p_fisher_exact": str(p_fish),
        "u_mwu": float(u_mwu),
        "p_mwu": float(p_mwu),
        "p_mwu_exact": str(p_mwu),
    }


def evaluate_benchmark() -> dict:
    y_frac = [Fraction(s[3]) for s in SAMPLES]
    y_flt, fe_flt = [float(y) for y in y_frac], [float(s[4]) for s in SAMPLES]
    s_y = sorted(y_frac)
    med_frac = (s_y[17] + s_y[18]) / 2
    is_high = [y > med_frac for y in y_frac]
    mean_y, mean_fe = sum(y_flt) / 36.0, sum(fe_flt) / 36.0
    fe_y_r = sum((a - mean_fe) * (b - mean_y) for a, b in zip(fe_flt, y_flt)) / math.sqrt(
        sum((a - mean_fe) ** 2 for a in fe_flt) * sum((b - mean_y) ** 2 for b in y_flt))
    vecs, rows = [_rule_vec(r) for r in RULES], []
    for r, vec in zip(RULES, vecs):
        pos_i = [i for i, v in enumerate(vec) if v == 1]
        neg_i = [i for i, v in enumerate(vec) if v == -1]
        zer_i = [i for i, v in enumerate(vec) if v == 0]
        if pos_i and neg_i:
            mode, grp_a, grp_b = "bipolar", pos_i, neg_i
        elif pos_i:
            mode, grp_a, grp_b = "pos_only", pos_i, zer_i
        else:
            mode, grp_a, grp_b = "neg_only", neg_i, zer_i
        ya, yb = [y_flt[i] for i in grp_a], [y_flt[i] for i in grp_b]
        fea, feb = [fe_flt[i] for i in grp_a], [fe_flt[i] for i in grp_b]
        a_hi, b_hi = sum(is_high[i] for i in grp_a), sum(is_high[i] for i in grp_b)
        p_fish = fisher_exact_2x2(a_hi, len(grp_a) - a_hi, b_hi, len(grp_b) - b_hi)
        u_mwu, p_mwu = exact_mwu_two_sided([y_frac[i] for i in grp_a], [y_frac[i] for i in grp_b])
        wt, wdf, pw = welch_ttest(ya, yb)
        n_in = len(pos_i) + len(neg_i)
        n_corr = sum(is_high[i] for i in pos_i) + sum(not is_high[i] for i in neg_i)
        rows.append({
            "id": r.rule_id, "fold": r.fold, "rule_num": r.rule_num, "locator": r.locator, "mode": mode,
            "shap_rank": r.shap_rank, "mean_shap": float(r.mean_shap), "in_selected_mtx": r.in_selected,
            "held_out_sample": r.held_out, "held_out_enc": vec[r.held_out - 1], "n_in": n_in, "n_out": len(zer_i),
            "n_pos": len(pos_i), "n_neg": len(neg_i), "pos_ids": list(r.pos_ids), "neg_ids": list(r.neg_ids),
            "n_correct": n_corr, "accuracy": n_corr / n_in,
            "mean_a": sum(ya) / len(ya), "median_a": _median(ya), "mean_b": sum(yb) / len(yb), "median_b": _median(yb),
            "delta_mean": sum(ya) / len(ya) - sum(yb) / len(yb), "mean_fe_a": sum(fea) / len(fea),
            "mean_fe_b": sum(feb) / len(feb), "fe_diff": sum(fea) / len(fea) - sum(feb) / len(feb),
            "p_fisher": float(p_fish), "p_fisher_exact": str(p_fish), "u_mwu": float(u_mwu),
            "p_mwu": float(p_mwu), "p_mwu_exact": str(p_mwu), "welch_t": wt, "welch_df": wdf, "p_welch": pw,
            "sparse_le3": n_in <= 3, "defect_category": r.defect_category,
            "defect_tag": r.defect_tag, "defect_note": r.defect_note,
        })
    p_welch_all = [x["p_welch"] if x["p_welch"] is not None else 1.0 for x in rows]
    for row, hm, bm, hf, bf, hw, bw in zip(
        rows,
        holm_adjust([x["p_mwu"] for x in rows]), bh_adjust([x["p_mwu"] for x in rows]),
        holm_adjust([x["p_fisher"] for x in rows]), bh_adjust([x["p_fisher"] for x in rows]),
        holm_adjust(p_welch_all), bh_adjust(p_welch_all),
    ):
        row.update(p_holm_mwu=hm, q_bh_mwu=bm, p_holm_fisher=hf, q_bh_fisher=bf, p_holm_welch=hw, q_bh_welch=bw)
    by_vec = defaultdict(list)
    for r, vec in zip(RULES, vecs):
        by_vec[vec].append(r.rule_id)
    by_cat = {
        cat: [x["id"] for x in rows if x["defect_category"] == cat]
        for cat in ("in_dataset_code_defect", "chem_classification_scope", "example_defect", "scope_limitation")
    }
    taut = {"rlmrf-29-9", "rlmrf-32-14"}
    opp = [
        (RULES[i].rule_id, RULES[j].rule_id)
        for i in range(len(RULES))
        for j in range(i + 1, len(RULES))
        if any(vecs[i][m] * vecs[j][m] == -1 for m in range(36))
    ]
    return {
        "repo_commit": REPO_COMMIT,
        "dataset": {
            "n_samples": 36, "n_high": sum(is_high), "n_low": 36 - sum(is_high),
            "median_yield": float(med_frac), "mean_yield": mean_y,
            "mean_fe_loading": mean_fe, "fe_yield_pearson_r": fe_y_r,
        },
        "rules": rows,
        "summary": {
            "n_rules": len(RULES), "distinct_vectors": len(by_vec),
            "duplicate_groups": [ids for ids in by_vec.values() if len(ids) > 1],
            "sparse_le3_count": sum(x["n_in"] <= 3 for x in rows),
            "sparse_le4_count": sum(x["n_in"] <= 4 for x in rows),
            "singleton_count": sum(x["n_in"] == 1 for x in rows),
            "raw_fisher_lt_005": sum(x["p_fisher"] < 0.05 for x in rows),
            "holm_fisher_lt_005": sum(x["p_holm_fisher"] < 0.05 for x in rows),
            "bh_fisher_lt_005": sum(x["q_bh_fisher"] < 0.05 for x in rows),
            "raw_mwu_lt_005": sum(x["p_mwu"] < 0.05 for x in rows),
            "holm_mwu_lt_005": sum(x["p_holm_mwu"] < 0.05 for x in rows),
            "bh_mwu_lt_005": sum(x["q_bh_mwu"] < 0.05 for x in rows),
            "raw_welch_lt_005": sum(x["p_welch"] is not None and x["p_welch"] < 0.05 for x in rows),
            "holm_welch_lt_005": sum(x["p_holm_welch"] < 0.05 for x in rows),
            "bh_welch_lt_005": sum(x["q_bh_welch"] < 0.05 for x in rows),
            "in_dataset_code_defect_count": len(by_cat["in_dataset_code_defect"]),
            "chem_classification_scope_count": len(by_cat["chem_classification_scope"]),
            "example_defect_count": len(by_cat["example_defect"]),
            "documented_scope_limitation_count": len(by_cat["scope_limitation"]),
            "defect_categories": by_cat,
            "held_out_zero_count": sum(x["held_out_enc"] == 0 for x in rows),
            "held_out_wrong_count": sum(
                (x["held_out_enc"] == 1 and not is_high[x["held_out_sample"] - 1])
                or (x["held_out_enc"] == -1 and is_high[x["held_out_sample"] - 1])
                for x in rows
            ),
            "missing_from_selected_count": sum(not x["in_selected_mtx"] for x in rows),
            "conflicted_molecules": [
                i + 1 for i in range(36)
                if any(v[i] == 1 for v in vecs) and any(v[i] == -1 for v in vecs)
            ],
            "opposite_sign_pairs_all": len(opp),
            "opposite_sign_pairs_non_tautology": sum(a not in taut and b not in taut for a, b in opp),
            "text_contradictions": [
                {"topic": t, "group_a": list(a), "group_b": list(b), "note": n}
                for t, a, b, n in TEXT_CONTRADICTIONS
            ],
            "rlmrf_12_6_sensitivity": {
                "archived_six_ch2": _sensitivity_neg_only((31, 33, 36), y_frac, is_high),
                "hydroxyl_amino_6plus_chain": {
                    "criterion": (
                        "Hydroxyl/amino polar groups on 6+ carbon aliphatic parent acid chains "
                        "(IUPAC P-65.1.2.1; adds #10 and #35 to archived #31, #33, #36)"
                    ),
                    **_sensitivity_neg_only((10, 31, 33, 35, 36), y_frac, is_high),
                },
                "broader_polar_6plus_chain": {
                    "criterion": (
                        "Broader polar-group sensitivity on 6+ carbon aliphatic parent acid "
                        "chains adding #29 (4-oxoheptanedioic acid, 7-carbon parent chain with "
                        "polar ketone)"
                    ),
                    **_sensitivity_neg_only((10, 29, 31, 33, 35, 36), y_frac, is_high),
                },
            },
        },
    }


def _read_csv_strict(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.is_file():
        raise ValueError(f"Required CSV file missing: {path}")
    try:
        with path.open(encoding="utf-8", newline="") as f:
            raw_reader = csv.reader(f, strict=True)
            try:
                header = next(raw_reader)
            except StopIteration as exc:
                raise ValueError(f"Invalid or empty CSV header: {path}") from exc
            if not header or any(not h for h in header):
                raise ValueError(f"Invalid or empty CSV header: {path}")
            if len(header) != len(set(header)):
                seen: set[str] = set()
                for col_name in header:
                    if col_name in seen:
                        raise ValueError(f"duplicate CSV header column {col_name!r} in {path}")
                    seen.add(col_name)
            n_cols = len(header)
            rows: list[dict[str, str]] = []
            for row_i, vals in enumerate(raw_reader, 1):
                if len(vals) != n_cols:
                    raise ValueError(f"Malformed CSV row {row_i} in {path}")
                rows.append(dict(zip(header, vals)))
    except csv.Error as exc:
        raise ValueError(f"Malformed CSV syntax in {path}: {exc}") from exc
    return header, rows


def _parse_ternary(raw: str, context: str) -> int:
    val = TERNARY_MAP.get(raw.strip())
    if val is None:
        raise ValueError(f"Non-ternary encoding {raw!r} at {context}; expected exact '-1', '0', or '1'")
    return val


def _parse_high_label(raw: str, context: str) -> bool:
    val = HIGH_LOW_MAP.get(raw.strip())
    if val is None:
        raise ValueError(f"Invalid High/Low label {raw!r} at {context}; expected exact 'True' or 'False'")
    return val


def verify_primary_dir(data_dir: Path) -> dict:
    """Verify 3 SHA-256 root files plus targeted semantic checks across 70 LOO fold CSVs.

    Scope: the 3 root primary files are SHA-256 hash-pinned; the 70 fold CSVs are
    semantically checked for the 22 audited rule encodings, held-out split identity,
    SHAP rankings, selected-matrix presence/consistency, and CSV/ternary syntax
    (unaudited rule columns of the 70 fold CSVs are not hash-pinned).
    ``best_rules.txt`` and ``best_rule_code.txt`` were manually inspected during
    preparation and remain outside ``--data`` runtime verification (which reads
    73 files: 3 SHA-256-pinned root files + 70 fold CSVs).
    """
    for rel, expected in PRIMARY_SHA256.items():
        p = data_dir / rel
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Primary file missing or SHA-256 mismatch: {rel}")
    _, data_rows = _read_csv_strict(data_dir / "agent/data/data.csv")
    if len(data_rows) != 36:
        raise ValueError(f"Expected 36 rows in data.csv, got {len(data_rows)}")
    y_sorted = sorted(Fraction(s[3]) for s in SAMPLES)
    med_frac = (y_sorted[17] + y_sorted[18]) / 2
    smiles_to_meta: dict[str, tuple[int, Fraction, bool]] = {}
    for (idx, cas, smi_exp, y_s, fe_s, pka_s), row in zip(SAMPLES, data_rows):
        smi = row["SMILES"].strip()
        if (row["CAS"], smi, row["yield"], row["Fe_loading"], row["pKa"]) != (cas, smi_exp, y_s, fe_s, pka_s):
            raise ValueError(f"Sample #{idx} mismatch in data.csv")
        if not smi or smi in smiles_to_meta:
            raise ValueError(f"Duplicate or empty SMILES in data.csv at sample #{idx}")
        y_val = Fraction(y_s)
        smiles_to_meta[smi] = (idx, y_val, y_val > med_frac)

    top20_path = data_dir / "results/rule_selection_o1/o1_rules_SHAP_value/top_20_shap_features.txt"
    top20 = [ln.strip() for ln in top20_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    _, shap_rows = _read_csv_strict(data_dir / "results/rule_selection_o1/o1_rules_SHAP_value/mean_shap_values.csv")
    shap_map = {r["Rule"]: r["Mean_SHAP_Value"] for r in shap_rows}

    fold_cache: dict[
        int,
        tuple[
            list[dict[str, str]],
            list[dict[str, str]],
            list[dict[str, str]],
            list[dict[str, str]],
            list[str],
        ],
    ] = {}
    all_smiles = set(smiles_to_meta)
    for r in RULES:
        loo = f"LOO_{r.fold}_Rule {r.rule_num}"
        if shap_map.get(loo) != r.mean_shap or ((top20.index(loo) + 1) if loo in top20 else None) != r.shap_rank:
            raise ValueError(f"SHAP metadata mismatch for {r.rule_id}")
        if r.fold not in fold_cache:
            fdir = data_dir / f"results/LLM_pipeline_outputs/yield_o1/{r.fold}"
            _, tr_s = _read_csv_strict(fdir / "train_set.csv")
            _, te_s = _read_csv_strict(fdir / "test_set.csv")
            tr_m_cols, tr_m = _read_csv_strict(fdir / "best_train_matrix.csv")
            te_m_cols, te_m = _read_csv_strict(fdir / "best_test_matrix.csv")
            sel_cols, sel_rows = _read_csv_strict(fdir / "best_selected_train_mtx.csv")
            if len(tr_s) != 35 or len(te_s) != 1:
                raise ValueError(f"Fold {r.fold} expected 35 train / 1 test rows, got {len(tr_s)}/{len(te_s)}")
            if len(tr_m) != 35 or len(te_m) != 1:
                raise ValueError(f"Fold {r.fold} matrix expected 35 train / 1 test rows, got {len(tr_m)}/{len(te_m)}")
            if len(sel_rows) != 35:
                raise ValueError(f"Fold {r.fold} best_selected_train_mtx.csv expected 35 rows, got {len(sel_rows)}")
            if tr_m_cols != te_m_cols:
                raise ValueError(f"Fold {r.fold} train/test matrix columns differ")
            tr_smiles = [row["SMILES"].strip() for row in tr_s]
            te_smiles = [row["SMILES"].strip() for row in te_s]
            tr_set, te_set = set(tr_smiles), set(te_smiles)
            if len(tr_set) != 35 or len(te_set) != 1 or (tr_set & te_set) or (tr_set | te_set) != all_smiles:
                raise ValueError(
                    f"Fold {r.fold} SMILES membership invalid (duplicate, overlapping, or missing modifiers)"
                )
            for split_name, rows_s in (("train_set.csv", tr_s), ("test_set.csv", te_s)):
                for row_i, row_s in enumerate(rows_s, 1):
                    smi = row_s["SMILES"].strip()
                    _, exp_y, exp_hi = smiles_to_meta[smi]
                    try:
                        obs_y = Fraction(row_s["yield"].strip())
                    except (KeyError, ValueError, ZeroDivisionError) as exc:
                        raise ValueError(f"Fold {r.fold} {split_name} row {row_i} invalid yield") from exc
                    if obs_y != exp_y:
                        raise ValueError(f"Fold {r.fold} {split_name} row {row_i} yield mismatch")
                    obs_hi = _parse_high_label(
                        row_s["yield_high_or_low_value"],
                        f"fold {r.fold} {split_name} row {row_i}",
                    )
                    if obs_hi != exp_hi:
                        raise ValueError(f"Fold {r.fold} {split_name} row {row_i} High/Low label mismatch")
            for mat_name, mat_rows in (("best_train_matrix.csv", tr_m), ("best_test_matrix.csv", te_m)):
                for row_i, rm in enumerate(mat_rows, 1):
                    for col_name in tr_m_cols:
                        _parse_ternary(rm[col_name], f"fold {r.fold} {mat_name} row {row_i} {col_name}")
            for col_name in sel_cols:
                if col_name not in tr_m_cols:
                    raise ValueError(
                        f"Fold {r.fold} selected matrix column {col_name!r} absent from best_train_matrix.csv"
                    )
            for row_i, (rm, rs) in enumerate(zip(tr_m, sel_rows), 1):
                for col_name in sel_cols:
                    v_sel = _parse_ternary(
                        rs[col_name],
                        f"fold {r.fold} best_selected_train_mtx.csv row {row_i} {col_name}",
                    )
                    v_tr = TERNARY_MAP[rm[col_name].strip()]
                    if v_sel != v_tr:
                        raise ValueError(f"Fold {r.fold} selected matrix mismatch at row {row_i} {col_name}")
            fold_cache[r.fold] = (tr_s, te_s, tr_m, te_m, sel_cols)

        tr_s, te_s, tr_m, te_m, sel_cols = fold_cache[r.fold]
        col = f"Rule {r.rule_num}"
        if col not in tr_m[0] or col not in te_m[0]:
            raise ValueError(f"Missing column {col!r} for {r.rule_id}")
        held = smiles_to_meta[te_s[0]["SMILES"].strip()][0]
        if (col in sel_cols) != r.in_selected:
            raise ValueError(f"Selected-matrix membership mismatch for {r.rule_id}")
        if held != r.held_out:
            raise ValueError(f"Held-out modifier mismatch for {r.rule_id}")
        vec = [0] * 36
        for row_i, (rs, rm) in enumerate(zip(tr_s, tr_m), 1):
            idx = smiles_to_meta[rs["SMILES"].strip()][0]
            vec[idx - 1] = _parse_ternary(rm[col], f"{r.rule_id} best_train_matrix.csv row {row_i}")
        vec[held - 1] = _parse_ternary(te_m[0][col], f"{r.rule_id} best_test_matrix.csv row 1")
        if tuple(vec) != _rule_vec(r):
            raise ValueError(f"Encoding vector mismatch for {r.rule_id}")

    n_root, n_fold = len(PRIMARY_SHA256), len(fold_cache) * 5
    return {
        "sha256_verified_root_files": n_root,
        "semantic_verified_fold_files": n_fold,
        "verified_files": n_root + n_fold,
        "verified_rules": len(RULES),
        "verification_scope": (
            "3 root primary files are SHA-256 hash-pinned; 70 fold CSVs are semantically "
            "checked for the 22 audited rule encodings, held-out split identity, SHAP rankings, "
            "and selected-matrix presence (unaudited rule columns are not hash-pinned); "
            "best_rules.txt and best_rule_code.txt were manually inspected during preparation "
            "and remain outside --data runtime verification (which reads 73 files: "
            "3 SHA-256-pinned root files + 70 fold CSVs)."
        ),
        "status": "ok",
    }


def _format_table(report: dict) -> str:
    s, d = report["summary"], report["dataset"]
    n_rules = s["n_rules"]
    lines = [
        f"RLMRF 22-Rule Unified Benchmark (Lin et al., PMC12291106, commit {REPO_COMMIT[:8]})",
        (
            f"Dataset: n={d['n_samples']} ({d['n_high']} High / {d['n_low']} Low, "
            f"median={d['median_yield']:.6f}, r(Fe,yield)={d['fe_yield_pearson_r']:.6f})"
        ),
        (
            f"{'ID':<11s} {'Mode':<8s} {'n_in':>4s} {'Acc':>6s} {'MeanA':>6s} {'MeanB':>6s} "
            f"{'p_Fish':>7s} {'p_MWU':>7s} {'p_Wlch':>8s} {'H_MWU':>6s} {'BH_MWU':>6s} Category/Tag"
        ),
    ]
    for r in report["rules"]:
        pw = _fmt_p(r["p_welch"])
        cat_tag = "none" if r["defect_category"] == "none" else f"{r['defect_category']}:{r['defect_tag']}"
        lines.append(
            f"{r['id']:<11s} {r['mode']:<8s} {r['n_in']:4d} {r['n_correct']:2d}/{r['n_in']:<2d} "
            f"{r['mean_a']:6.3f} {r['mean_b']:6.3f} {r['p_fisher']:7.4f} {r['p_mwu']:7.4f} "
            f"{pw:>8s} {r['p_holm_mwu']:6.3f} {r['q_bh_mwu']:6.3f} {cat_tag}"
        )
    lines.append(
        f"Totals: sparse(n_in<=3)={s['sparse_le3_count']}/{n_rules} (singletons={s['singleton_count']}), "
        f"distinct_vecs={s['distinct_vectors']}/{n_rules}, "
        f"code_defects={s['in_dataset_code_defect_count']}/{n_rules} "
        f"(+chem_scope={s['chem_classification_scope_count']}, "
        f"+example={s['example_defect_count']}, +doc_scope={s['documented_scope_limitation_count']}), "
        f"Fisher(raw/Holm/BH<0.05)={s['raw_fisher_lt_005']}/{s['holm_fisher_lt_005']}/{s['bh_fisher_lt_005']}, "
        f"MWU(raw/Holm/BH<0.05)={s['raw_mwu_lt_005']}/{s['holm_mwu_lt_005']}/{s['bh_mwu_lt_005']}, "
        f"Welch[singleton p=1](raw/Holm/BH<0.05)="
        f"{s['raw_welch_lt_005']}/{s['holm_welch_lt_005']}/{s['bh_welch_lt_005']}, "
        f"conflicts={len(s['conflicted_molecules'])} mols "
        f"({s['opposite_sign_pairs_all']} pairs; {s['opposite_sign_pairs_non_tautology']} non-tautology), "
        f"held_out_zero={s['held_out_zero_count']}/{n_rules}, "
        f"not_in_selected_mtx={s['missing_from_selected_count']}/{n_rules}."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--json", action="store_true", help="emit structured JSON report")
    cli.add_argument("--data", type=Path, help="verify embedded data against a local primary repository root")
    args = cli.parse_args(argv)
    report = evaluate_benchmark()
    if args.data is not None:
        report["primary_verification"] = verify_primary_dir(args.data)
    print(json.dumps(report, indent=2) if args.json else _format_table(report))
    if not args.json and "primary_verification" in report:
        pv = report["primary_verification"]
        print(
            f"Primary check PASS: {pv['verified_rules']} audited rules verified "
            f"({pv['verified_files']} files read: "
            f"{pv['sha256_verified_root_files']} SHA-256-pinned root files + "
            f"{pv['semantic_verified_fold_files']} fold CSVs semantically checked for "
            f"audited rule encodings, held-out split identity, SHAP rankings, and "
            f"selected-matrix presence; unaudited fold columns are not hash-pinned; "
            f"best_rules.txt and best_rule_code.txt were manually inspected during "
            f"preparation and remain outside --data runtime verification)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
