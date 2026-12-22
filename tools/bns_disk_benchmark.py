"""Unified BNS 6-equation post-merger disk-mass benchmark (arXiv:2511.08784v1).

Evaluates all six printed symbolic-regression formulas (Eqs. 3, 11-15) plus
three literature baselines (Lund25, Kruger20, Radice18) on the 119 non-NaN
simulations from Nedora et al. (2021) summary_table.csv (Zenodo
https://doi.org/10.5281/zenodo.4283517, SHA-256 0c623e19...ff1e).
The embedded excerpt retains CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
It selects columns and rows, orders the stars by mass and adds proxy group codes.
Pure stdlib, zero bare asserts (-I -O safe).
"""
import argparse, csv, hashlib, io, json, math, sys
from pathlib import Path
from typing import Callable, NamedTuple

NEDORA_CSV_SHA256 = "0c623e197803c2f894d4ad5c1759b3aef95860dce2565a45107a3eab3321ff1e"
PROXY_SPLIT_NOTE = "56/63 split (Radice18+Kiuchi19 vs remaining) and 48/71 sensitivity (excl. 8 Radice M0 per KF20 p.2 fn.1) are descriptive source-group proxies (C1 0.13477-0.205 vs 0.11984-0.177), not author-confirmed training IDs."
BUCHDAHL_C, SCHWARZSCHILD_C = 4.0 / 9.0, 0.5
EQ11_MIXED_WITNESS = (0.112585, 0.602565, 0.017719873)
EQ12_WITNESS, EQ13_WITNESS = (0.1750239304, 0.0013635, 0.230849), (0.176262577, 0.00621525, 0.19202)

# (C1_lighter, M1_lighter, M2_heavier, Lambda_tilde, Mdisk_NR, grp); grp: 2=Radice(LK)/Kiuchi (48), 1=Radice(M0) (8), 0=other (63)
NEDORA_119 = (
    (0.162009902718476,1.364,1.364,541.701860792951,0.166486817944122,0),(0.16212867830698,1.365,1.365,541.701860792951,0.209004517295398,0),(0.148887613324882,1.259,1.482,539.451897554643,0.183504317093778,0),(0.139665511348034,1.184,1.581,539.150372118267,0.19211098845199,0),(0.135060591716582,1.146,1.635,540.176880439507,0.265352063844384,0),(0.129957317612353,1.104,1.699,543.969760952235,0.307516857429787,0),
    (0.125249681140683,1.065,1.772,538.414873718055,0.288530117010803,0),(0.119837852304679,1.02,1.856,532.954895637367,0.097585980780423,0),(0.119837852304679,1.02,1.856,532.954895637367,0.170260149445822,0),(0.152494871185453,1.364,1.364,853.830187855059,0.153505985154693,0),(0.152494871185453,1.364,1.364,853.830187855059,0.111221484737975,0),(0.13974729004164,1.246,1.497,847.176049212022,0.261330405801655,0),
    (0.138569618653502,1.235,1.509,846.955753642944,0.209102625103831,0),(0.128955061289992,1.146,1.635,820.144589858081,0.303654981801864,0),(0.158360903159239,1.364,1.364,715.420099128656,0.072664626370197,0),(0.158360903159239,1.364,1.364,715.420099128656,0.072006555584974,0),(0.154137988012499,1.33,1.4,715.204228371003,0.072717887349427,0),(0.150308741312372,1.298,1.435,717.637109012536,0.094729167642072,0),
    (0.146714477966245,1.268,1.469,714.644445434978,0.127629934344441,0),(0.132179255690912,1.146,1.635,710.811546257118,0.177803266909905,0),(0.122819686851119,1.065,1.772,707.228444527819,0.068401402801278,0),(0.169125486358989,1.364,1.364,413.665534795926,3.00952566368862e-05,0),(0.169125486358989,1.364,1.364,413.665534795926,0.018550733311039,0),(0.158725425634319,1.283,1.452,412.537890614385,0.04587369962309,0),
    (0.141302789693965,1.146,1.635,414.517875212227,0.236334092449397,0),(0.141302789693965,1.146,1.635,414.517875212227,0.13372722061144,0),(0.131150586548713,1.065,1.772,408.740229598111,0.177288172773724,0),(0.171086248008979,1.364,1.364,402.267882343068,0.071042259248417,0),(0.160381317345681,1.283,1.452,402.49910301015,0.163858141545697,0),(0.142661420718318,1.146,1.635,399.889197578552,0.188731688540429,0),
    (0.132282875797484,1.065,1.772,397.790629823297,0.137975506135664,0),(0.161,1.44,1.44,591.940633707865,0.1,0),(0.134,1.2,1.32,1301.81751099046,0.12,0),(0.134,1.2,1.44,1003.26666598297,0.17,0),(0.134,1.2,1.56,813.450212029459,0.221,0),(0.175,1.44,1.44,340.802464896074,0.043,0),
    (0.146,1.2,1.32,787.279222514915,0.121,0),(0.146,1.2,1.44,616.635954410428,0.164,0),(0.146,1.2,1.56,480.494077743003,0.193,0),(0.148,1.2,1.32,662.491433851814,0.121,0),(0.148,1.2,1.44,505.235106662032,0.164,0),(0.148,1.2,1.56,395.188468596727,0.179,0),
    (0.15103,1.35,1.35,848.044957999892,0.1275,1),(0.13477,1.2,1.4,1057.59523096822,0.2256,1),(0.15103,1.35,1.35,848.044957999892,0.1616,1),(0.13477,1.2,1.4,1057.59523096822,0.1948,1),(0.15686,1.35,1.35,683.764650054587,0.0906,1),(0.13872,1.2,1.4,893.436162642197,0.2338,1),
    (0.1675,1.35,1.35,416.185826350486,0.0123,1),(0.14824,1.2,1.4,538.206929183586,0.1565,1),(0.15103,1.35,1.35,848.044957999892,0.1445,2),(0.13477,1.2,1.4,1057.59523096822,0.2074,2),(0.15646,1.4,1.4,690.630096309075,0.0705,2),(0.15538,1.39,1.44,650.209372648612,0.0828,2),
    (0.16739,1.5,1.5,462.552233111546,0.0193,2),(0.17841,1.6,1.6,313.053198761784,0.0009,2),(0.15103,1.35,1.35,848.044957999892,0.1569,2),(0.13477,1.2,1.4,1057.59523096822,0.1926,2),(0.15646,1.4,1.4,690.630096309075,0.1236,2),(0.15538,1.39,1.44,650.209372648612,0.144,2),
    (0.16739,1.5,1.5,462.552233111546,0.167,2),(0.17841,1.6,1.6,313.053198761784,0.0196,2),(0.13872,1.2,1.2,1439.01909740288,0.1743,2),(0.15686,1.35,1.35,683.764650054587,0.0725,2),(0.13872,1.2,1.4,893.436162642197,0.2282,2),(0.16308,1.4,1.4,536.067089144578,0.0458,2),
    (0.16182,1.39,1.44,499.261044023471,0.0391,2),(0.1694,1.45,1.45,420.747694430098,0.0205,2),(0.17586,1.5,1.5,330.155394892613,0.0016,2),(0.18926,1.6,1.6,202.340141807509,0.0007,2),(0.205,1.71,1.71,116.005875248749,0.0006,2),(0.1675,1.35,1.35,416.185826350486,0.0623,2),
    (0.14824,1.2,1.4,538.206929183586,0.1173,2),(0.17405,1.4,1.4,328.900717069208,0.0001,2),(0.17271,1.39,1.44,307.020572385404,0.0009,2),(0.18202,1.46,1.46,248.481777233841,0.0002,2),(0.195,1.375,1.375,208.0,0.001,2),(0.172,1.2,1.55,218.0,0.023,2),
    (0.194,1.375,1.375,221.0,0.001,2),(0.171,1.2,1.55,230.0,0.029,2),(0.193,1.375,1.375,232.0,0.0027,2),(0.191,1.375,1.375,232.0,0.001,2),(0.168,1.2,1.55,245.0,0.036,2),(0.19,1.375,1.375,247.0,0.001,2),
    (0.167,1.2,1.55,259.0,0.038,2),(0.189,1.375,1.375,260.0,0.0078,2),(0.185,1.375,1.375,272.0,0.001,2),(0.184,1.375,1.375,288.0,0.0019,2),(0.161,1.2,1.55,290.0,0.063,2),(0.183,1.375,1.375,303.0,0.031,2),
    (0.161,1.2,1.55,305.0,0.12,2),(0.176,1.375,1.375,345.0,0.018,2),(0.176,1.375,1.375,362.0,0.016,2),(0.153,1.2,1.55,373.0,0.087,2),(0.153,1.2,1.55,387.0,0.12,2),(0.163,1.375,1.375,508.0,0.053,2),
    (0.164,1.375,1.375,516.0,0.12,2),(0.14,1.2,1.55,558.0,0.16,2),(0.164,1.375,1.375,659.430878098405,0.2,0),(0.15,1.375,1.375,992.71744110475,0.23,0),(0.177,1.375,1.375,366.204284720571,0.23,0),(0.147,1.222,1.527,671.778950521599,0.23,0),
    (0.157,1.222,1.527,385.496639846453,0.2,0),(0.134,1.1,1.65,698.931755694347,0.2,0),(0.121,1.1,1.65,1099.36516243231,0.26,0),(0.142,1.098,1.65,429.846041268757,0.14,0),(0.141,1.167,1.75,1726.2753113169,0.2,0),(0.128,1.167,1.75,769.460636617073,0.26,0),
    (0.15,1.167,1.75,294.472973944534,0.14,0),(0.123,1.0,1.75,731.946718443106,0.26,0),(0.129,1.0,1.75,480.556405929933,0.18,0),(0.147,1.35,1.35,1107.0,0.085,0),(0.161,1.35,1.35,728.0,0.211,0),(0.174,1.35,1.35,420.0,0.096,0),
    (0.161,1.25,1.45,424.0,0.111,0),(0.167350683274021,1.35,1.35,422.557415572954,0.05,0),(0.16477906049026,1.33,1.37,422.898820573013,0.06,0),(0.160888375767012,1.3,1.4,424.377260799728,0.09,0),(0.154500505904397,1.25,1.45,430.924445873685,0.12,0),
)


class ModelSpec(NamedTuple):
    eq_id: str
    name: str
    group: str
    k_tree: int
    table1: tuple[float, float, float, float]  # (MSE, MAE, R2, BIC)
    fn: Callable[[float, float, float, float], float]
    boundary_note: str


def _eq15(sign: float) -> Callable[[float, float, float, float], float]:
    return lambda c1, m1, m2, lam: 18170.047 * (c1 ** 6.911347) - 6.031138 * math.exp(c1) - 0.02342195 * m2 + sign * 0.017214041 * 432.73465 - 0.3142357


MODELS = (
    ModelSpec("eq-3", "PyOperon", "sr", 9, (0.002697, 0.035435, 0.611964, -660.945373),
              lambda c1, m1, m2, lam: 0.118824 - 0.142985 * math.sin(math.sin(40.896317 * c1)),
              "Periodic T=0.1536; neg (0.1873,0.1968); rebounds to +0.2391 at C1=0.2689"),
    ModelSpec("eq-11", "PySR_Free_Core", "sr", 8, (0.003340, 0.038944, 0.520834, -640.621426),
              lambda c1, m1, m2, lam: abs(0.1126 / c1 - 0.6026) - 0.0177,
              "Neg (0.1815,0.1925) min -0.0177; 1/C1->+inf as C1->0+; rebounds ->0.5849"),
    ModelSpec("eq-12", "PySR_Free_Ext", "sr", 9, (0.002751, 0.035714, 0.604268, -658.608259),
              lambda c1, m1, m2, lam: max(m1 * (0.1750 - c1), 0.00136) / 0.2308,
              "Strictly >0 (floor 0.00589); flat at high C1; linear 0.7582*M1 as C1->0+"),
    ModelSpec("eq-13", "PySR_Free_All", "sr", 8, (0.003029, 0.036696, 0.564164, -651.900268),
              lambda c1, m1, m2, lam: math.tanh(max(0.00622, (0.1763 - c1) / 0.1920)),
              "Strictly >0 monotone in [tanh(0.00622)~=0.00621992, 0.7251) for C1>0"),
    ModelSpec("eq-14", "PySR_Free_M12", "sr", 13, (0.002789, 0.037436, 0.598510, -637.772776),
              lambda c1, m1, m2, lam: min(0.2676, 0.0006162 * lam / (m1 ** 3)) - 0.1508 / (m2 ** 3),
              "Neg if Lam<~244.73*q^3 (244.725738...) or M2<~0.826; -0.1508/M2^3 as Lam->0; -inf as M2->0+"),
    ModelSpec("eq-15", "PySR_Template_LLM", "sr", 20, (0.003156, 0.037854, 0.545986, -589.732988),
              _eq15(-1.0),
              "Printed sign -> 119/119 neg (~-14.8); C1^6.91 blows up (>49 Msun at C1=4/9)"),
    ModelSpec("eq-15+", "PySR_LLM(+const)", "diagnostic", 20, (0.003156, 0.037854, 0.545986, -589.732988),
              _eq15(+1.0),
              "Sign-flip diagnostic: still 7 neg rows & >64 Msun at Buchdahl C1=4/9"),
    ModelSpec("lund25", "Lund25", "baseline", 12, (0.002910, 0.036369, 0.581383, -637.580875),
              lambda c1, m1, m2, lam: 10.0 ** (-1.27 * math.tanh(68.01 * c1 - 11.72) - 1.98),
              "Strictly >0 monotone in (0.000562, 0.1950)"),
    # Neither Kruger & Foucart (2020) p. 3 nor Darc et al. Eq. (6) (p. 7) prints an explicit inner max(0, ...);
    # KF20 p. 3 prose motivates the high-compactness floor, and the inner clamp is a real-valued reconstruction (11 rows, C1 > 0.182234).
    ModelSpec("kruger20", "Kruger20", "baseline", 15, (0.003665, 0.039238, 0.472704, -595.777066),
              lambda c1, m1, m2, lam: m1 * max(5e-4, max(0.0, -8.1324 * c1 + 1.4820) ** 1.7784),
              "Strictly >0 via reconstructed inner max(0,...) clamp (11 rows; KF20 p.3 prose floor); 5e-4*M1 for C1>=0.1822"),
    ModelSpec("radice18", "Radice18", "baseline", 12, (0.006179, 0.057595, 0.111014, -524.063305),
              lambda c1, m1, m2, lam: max(1e-3, 0.084 + 0.127 * math.tanh((lam - 567.1) / 405.14)),
              "Strictly >0 monotone in Lam in [0.001, 0.211]"),
)


def load_nedora_csv(path: str | Path, *, verify_sha256: bool = False) -> tuple[tuple[float, float, float, float, float, int], ...]:
    """Load Nedora21 summary_table.csv with star 1 = lighter star (M1 <= M2)."""
    csv_bytes = Path(path).read_bytes()
    if verify_sha256 and hashlib.sha256(csv_bytes).hexdigest() != NEDORA_CSV_SHA256:
        raise ValueError(f"SHA-256 mismatch for {path}: got {hashlib.sha256(csv_bytes).hexdigest()}, expected {NEDORA_CSV_SHA256}")
    rows = []
    for rec in csv.DictReader(io.StringIO(csv_bytes.decode("utf-8"), newline="")):
        md_s = rec["Mdisk"].strip()
        if not md_s:
            continue
        m1, m2, c1, c2, lam, md = float(rec["M1"]), float(rec["M2"]), float(rec["C1"]), float(rec["C2"]), float(rec["Lambda"]), float(md_s)
        if not all(math.isfinite(x) for x in (c1, m1, m2, c2, lam, md)):
            raise ValueError(f"non-finite numeric value in {path}")
        if m1 > m2:
            m1, m2, c1, c2 = m2, m1, c2, c1
        bib = rec["bibkey"].strip()
        grp = 2 if bib in ("Radice:2018pdn(LK)", "Kiuchi:2019lls") else (1 if bib == "Radice:2018pdn(M0)" else 0)
        rows.append((c1, m1, m2, lam, md, grp))
    if not rows:
        raise ValueError(f"no non-empty Mdisk rows found in {path}")
    if verify_sha256 and (len(rows), sum(r[5] == 2 for r in rows), sum(r[5] >= 1 for r in rows), sum(r[5] == 0 for r in rows)) != (119, 48, 56, 63):
        raise ValueError(f"unexpected Nedora21 counts in {path}: total={len(rows)}")
    return tuple(rows)


def evaluate_subset(rows, fn, *, mode="raw", k_tree=0) -> dict:
    """Evaluate predictions on rows under raw, abs, or clamp0 post-processing."""
    if len(rows) < 2 or mode not in ("raw", "abs", "clamp0") or not all(math.isfinite(v) for r in rows for v in r[:5]):
        raise ValueError("require >=2 finite rows and mode in ('raw', 'abs', 'clamp0')")
    n, ys = len(rows), [r[4] for r in rows]
    if all(y == ys[0] for y in ys):
        raise ValueError("constant target")
    mean_y = sum(ys) / n
    var_y = sum((y - mean_y) ** 2 for y in ys) / n
    if not (math.isfinite(var_y) and var_y > 0.0):
        raise ValueError("target variance must be finite and positive")
    raw_ps = [fn(r[0], r[1], r[2], r[3]) for r in rows]
    if not all(math.isfinite(p) for p in raw_ps):
        raise ValueError("model produced non-finite prediction")
    ps = raw_ps if mode == "raw" else ([abs(p) for p in raw_ps] if mode == "abs" else [max(0.0, p) for p in raw_ps])
    mse = sum((p - y) ** 2 for p, y in zip(ps, ys)) / n
    mae = sum(abs(p - y) for p, y in zip(ps, ys)) / n
    ll = n * math.log(mse) if mse > 0.0 else float("-inf")
    return {"n": n, "mse": mse, "mae": mae, "r2": 1.0 - mse / var_y, "bic_tree": ll + k_tree * math.log(n),
            "neg_count": sum(1 for p in ps if p < 0.0),
            "neg_q_eq_1": sum(1 for p, r in zip(ps, rows) if p < 0.0 and r[1] == r[2]),
            "neg_q_lt_1": sum(1 for p, r in zip(ps, rows) if p < 0.0 and r[1] < r[2]),
            "min_pred": min(ps), "max_pred": max(ps)}


def table1_interval_audit(spec: ModelSpec, var_y: float, n: int = 119) -> dict:
    """Check whether Table 1 printed MSE, R2, and BIC have overlapping rounding intervals."""
    mse_t, _, r2_t, bic_t = spec.table1
    h = 5e-7
    iv_mse = (mse_t - h, mse_t + h)
    iv_r2 = (var_y * (1.0 - (r2_t + h)), var_y * (1.0 - (r2_t - h)))
    iv_bic = (math.exp(((bic_t - h) - spec.k_tree * math.log(n)) / n), math.exp(((bic_t + h) - spec.k_tree * math.log(n)) / n))
    gap = lambda a, b: max(0.0, a[0] - b[1], b[0] - a[1])
    g_mr, g_mb, g_rb = gap(iv_mse, iv_r2), gap(iv_mse, iv_bic), gap(iv_r2, iv_bic)
    return {"mse_iv": iv_mse, "r2_mse_iv": iv_r2, "bic_mse_iv": iv_bic,
            "overlap_mse_r2": g_mr == 0.0, "overlap_mse_bic": g_mb == 0.0, "overlap_r2_bic": g_rb == 0.0,
            "gap_mse_r2": g_mr, "max_disjoint_gap": max(g_mr, g_mb, g_rb)}


def eq11_mixed_witness(rows=NEDORA_119) -> dict:
    """Verify 4-dp rounding-box witness matching Table 1 MSE/MAE (raw) and R2/BIC (abs)."""
    a, b, c = EQ11_MIXED_WITNESS
    fn = lambda c1, m1, m2, lam: abs(a / c1 - b) - c
    return {"params": EQ11_MIXED_WITNESS, "rounded_4dp": (round(a, 4), round(b, 4), round(c, 4)),
            "raw": evaluate_subset(rows, fn, mode="raw", k_tree=8), "abs": evaluate_subset(rows, fn, mode="abs", k_tree=8)}


def eq12_eq13_witnesses(rows=NEDORA_119) -> dict:
    """Verify printed rounding-box witnesses (4/5/4 dp) matching all 4 Table 1 metrics."""
    (a12, b12, c12), (a13, b13, c13) = EQ12_WITNESS, EQ13_WITNESS
    return {
        "eq-12": {"params": EQ12_WITNESS, "printed": (round(a12, 4), round(b12, 5), round(c12, 4)), "decimals": (4, 5, 4),
                  "metrics": evaluate_subset(rows, lambda c1, m1, m2, lam: max(m1 * (a12 - c1), b12) / c12, k_tree=9)},
        "eq-13": {"params": EQ13_WITNESS, "printed": (round(a13, 4), round(b13, 5), round(c13, 4)), "decimals": (4, 5, 4),
                  "metrics": evaluate_subset(rows, lambda c1, m1, m2, lam: math.tanh(max(b13, (a13 - c1) / c13)), k_tree=8)},
    }


def _split_input_overlap(sub_in, sub_out) -> dict:
    in_inputs = {r[:4] for r in sub_in}
    shared = in_inputs & {r[:4] for r in sub_out}
    return {
        "shared_predictor_tuples": len(shared),
        "complementary_rows_matching_retained_inputs": sum(1 for r in sub_out if r[:4] in in_inputs),
    }


def _eval_split(sub_in, sub_out, in_key: str, out_key: str, spec: ModelSpec, overlap: dict) -> dict | None:
    if len(sub_in) < 2 or len(sub_out) < 2:
        return None
    s_in, s_out = evaluate_subset(sub_in, spec.fn, k_tree=spec.k_tree), evaluate_subset(sub_out, spec.fn, k_tree=spec.k_tree)
    return {in_key: s_in, out_key: s_out, "degradation_ratio": s_out["mse"] / s_in["mse"] if s_in["mse"] > 0.0 else float("inf"), **overlap}


def benchmark(rows=NEDORA_119) -> dict:
    """Run full 6-equation + baseline benchmark across raw/post-processed/split/boundary views."""
    if not rows or len(rows) != 119:
        raise ValueError(f"benchmark requires the 119-row Nedora21 catalog, got {len(rows)} rows")
    in56, out63 = tuple(r for r in rows if r[5] >= 1), tuple(r for r in rows if r[5] == 0)
    in48, out71 = tuple(r for r in rows if r[5] == 2), tuple(r for r in rows if r[5] < 2)
    if (len(in56), len(out63), len(in48), len(out71)) != (56, 63, 48, 71):
        raise ValueError(f"benchmark requires Nedora21 56/63 and 48/71 source-group counts, got {len(in56)}/{len(out63)} and {len(in48)}/{len(out71)}")
    ov56, ov48 = _split_input_overlap(in56, out63), _split_input_overlap(in48, out71)
    ys = [r[4] for r in rows]
    mean_y = sum(ys) / len(ys)
    var_y = sum((y - mean_y) ** 2 for y in ys) / len(ys)
    models_out = [{
        "eq_id": s.eq_id, "name": s.name, "group": s.group, "k_tree": s.k_tree, "table1": s.table1,
        "modes": {m: evaluate_subset(rows, s.fn, mode=m, k_tree=s.k_tree) for m in ("raw", "abs", "clamp0")},
        "table1_audit": table1_interval_audit(s, var_y, len(rows)),
        "proxy_split": _eval_split(in56, out63, "in56", "out63", s, ov56),
        "proxy_split_48_71": _eval_split(in48, out71, "in48", "out71", s, ov48),
        "boundaries": {
            "low_c_0p05": s.fn(0.05, 1.4, 1.4, 5000.0), "low_c_0p01": s.fn(0.01, 1.4, 1.4, 50000.0),
            "buchdahl_4_9": s.fn(BUCHDAHL_C, 1.4, 1.4, 0.0), "schwarzschild_1_2": s.fn(SCHWARZSCHILD_C, 1.4, 1.4, 0.0),
            "note": s.boundary_note,
        },
    } for s in MODELS]
    return {
        "n_total": len(rows), "n_q_eq_1": sum(1 for r in rows if r[1] == r[2]), "n_q_lt_1": sum(1 for r in rows if r[1] < r[2]),
        "n_in56_proxy": len(in56), "n_out63_proxy": len(out63),
        "n_in48_proxy": len(in48), "n_out71_proxy": len(out71),
        "proxy_split_overlap": {"56_63": ov56, "48_71": ov48},
        "var_y": var_y, "proxy_split_note": PROXY_SPLIT_NOTE,
        "eq11_mixed_witness": eq11_mixed_witness(rows), "eq12_eq13_witnesses": eq12_eq13_witnesses(rows),
        "models": models_out,
    }


def _fmt_r2(val: float) -> str:
    return f"{val:+9.4f}" if abs(val) < 100.0 else f"{val:+9.2e}"


def format_report(report: dict) -> str:
    """Render concise human-readable comparative tables."""
    out = [
        f"BNS 6-Equation Disk-Mass Benchmark (Nedora21 n={report['n_total']}, Var(y)={report['var_y']:.9f})",
        f"Proxy split caveat: {report['proxy_split_note']}", "",
        "1) Full-dataset raw evaluation vs Table 1:",
        "Legend: BIC_k=reconstructed n*ln(MSE)+k*ln(n) using Table 1 k; T1_ok=YES iff Table 1 printed MSE, R^2, and BIC_k 6-dp (+/-5e-7) intervals mutually overlap.",
        f"{'ID':8s} {'Model':17s} {'MSE_raw':>10s} {'MAE_raw':>9s} {'R2_raw':>9s} {'BIC_k':>9s} {'Neg':>4s} {'T1_ok':>5s}",
    ]
    for m in report["models"]:
        raw, aud = m["modes"]["raw"], m["table1_audit"]
        ok = "YES" if (aud["overlap_mse_r2"] and aud["overlap_mse_bic"] and aud["overlap_r2_bic"]) else "NO"
        out.append(f"{m['eq_id']:8s} {m['name']:17s} {raw['mse']:10.6f} {raw['mae']:9.6f} {_fmt_r2(raw['r2'])} {raw['bic_tree']:9.3f} {raw['neg_count']:4d} {ok:>5s}")
    ov56, ov48 = report["proxy_split_overlap"]["56_63"], report["proxy_split_overlap"]["48_71"]
    out += [
        "", "2) Post-processing (abs/clamp0) & descriptive 56/63 vs 48/71 source-group sensitivity (excl. 8 Radice M0):",
        f"Predictor-tuple overlap (C1,M1,M2,Lam): 56/63 shared={ov56['shared_predictor_tuples']} ({ov56['complementary_rows_matching_retained_inputs']} complementary rows); 48/71 shared={ov48['shared_predictor_tuples']} ({ov48['complementary_rows_matching_retained_inputs']} complementary rows match retained inputs)",
        f"{'ID':8s} {'MSE_abs':>10s} {'MSE_cl0':>10s} {'MSE_56':>10s} {'R2_56':>9s} {'MSE_63':>10s} {'R2_63':>9s} {'63/56':>7s} {'MSE_71':>10s} {'R2_71':>9s} {'71/48':>7s}",
    ]
    for m in report["models"]:
        ma, mc, sp, sp48 = m["modes"]["abs"], m["modes"]["clamp0"], m["proxy_split"], m["proxy_split_48_71"]
        s56 = f"{sp['in56']['mse']:10.6f} {_fmt_r2(sp['in56']['r2'])} {sp['out63']['mse']:10.6f} {_fmt_r2(sp['out63']['r2'])} {sp['degradation_ratio']:6.2f}x" if sp else f"{'n/a':>10s} {'n/a':>9s} {'n/a':>10s} {'n/a':>9s} {'n/a':>7s}"
        s48 = f"{sp48['out71']['mse']:10.6f} {_fmt_r2(sp48['out71']['r2'])} {sp48['degradation_ratio']:6.2f}x" if sp48 else f"{'n/a':>10s} {'n/a':>9s} {'n/a':>7s}"
        out.append(f"{m['eq_id']:8s} {ma['mse']:10.6f} {mc['mse']:10.6f} {s56} {s48}")
    out += [
        "", "3) Formal boundary extrapolation probes (M1=M2=1.4 Msun; Lam=5e3/5e4 at low C1, Lam=0 at C=4/9,1/2):",
        f"{'ID':8s} {'C=0.05':>9s} {'C=0.01':>9s} {'C=4/9':>9s} {'C=1/2':>9s}  Behavior",
    ]
    for m in report["models"]:
        b = m["boundaries"]
        out.append(f"{m['eq_id']:8s} {b['low_c_0p05']:+9.4f} {b['low_c_0p01']:+9.4f} {b['buchdahl_4_9']:+9.4f} {b['schwarzschild_1_2']:+9.4f}  {b['note']}")
    w = report["eq11_mixed_witness"]
    w12, w13 = report["eq12_eq13_witnesses"]["eq-12"], report["eq12_eq13_witnesses"]["eq-13"]
    out.append(f"\nEq-11 mixed witness {w['params']} -> raw MSE={w['raw']['mse']:.6f} MAE={w['raw']['mae']:.6f}; abs R2={w['abs']['r2']:.6f} BIC={w['abs']['bic_tree']:.6f}")
    out.append(f"Eq-12 witness {w12['params']} (4/5/4dp) -> MSE={w12['metrics']['mse']:.6f} MAE={w12['metrics']['mae']:.6f} R2={w12['metrics']['r2']:.6f} BIC={w12['metrics']['bic_tree']:.6f}")
    out.append(f"Eq-13 witness {w13['params']} (4/5/4dp) -> MSE={w13['metrics']['mse']:.6f} MAE={w13['metrics']['mae']:.6f} R2={w13['metrics']['r2']:.6f} BIC={w13['metrics']['bic_tree']:.6f}")
    return "\n".join(out)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Unified BNS 6-equation disk-mass benchmark (arXiv:2511.08784v1).")
    parser.add_argument("--csv", type=Path, help="Optional path to downloaded Nedora21 summary_table.csv (SHA-256 verified)")
    parser.add_argument("--json", action="store_true", help="Emit strict JSON output instead of formatted tables")
    args = parser.parse_args(argv)
    rows = load_nedora_csv(args.csv, verify_sha256=True) if args.csv else NEDORA_119
    report = benchmark(rows)
    print(json.dumps(report, indent=2, allow_nan=False) if args.json else format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
