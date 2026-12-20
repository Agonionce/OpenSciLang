"""Check the six Fe discrepancies and paired yield calls from the published tables.

Run with Python 3.10+ and no dependencies for the table checks. Optional --refit
uses scikit-learn 1.6.1. Reads only CSVs beside this file, no downloaded code.
"""
import argparse
import csv
from decimal import Decimal as D, ROUND_HALF_UP
import math
from pathlib import Path
import random
from statistics import median

ROOT = Path(__file__).resolve().parent
CASES = ("O", "only6", "only29", "both", "other9", "other9_6", "other9_29", "S")
SEEDS = random.Random(42).sample(range(10001), 50)
FE = {2, 6, 10, 21, 29, 36}
RATIO = {12, 16, 19, 20, 23}


def table(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def check(test, message):
    if not test:
        raise ValueError(message)


def check_amounts(data):
    check([int(r["sample"]) for r in data] == list(range(1, 37)), "sample order")
    check(len({r["CAS"] for r in data}) == 36, "molecular identity")
    check({int(r["sample"]) for r in data if D(r["raw_Fe"]) != D(r["S8_Fe_umol"])} == FE, "Fe edits")
    check({int(r["sample"]) for r in data if D(r["raw_ratio"]) != D(r["S8_ratio_used"])} == RATIO, "ratio edits")
    cutoff = median(D(r["raw_yield"]) for r in data)
    check(cutoff == D("0.4262771415"), "yield cutoff")
    old = [float(r["raw_ratio"]) for r in data]
    new = [float(r["S8_ratio_used"]) for r in data]
    swapped = {i + 1 for i in range(36) if (old[i] > median(old)) != (new[i] > median(new))}
    check(swapped == {19, 28}, "auxiliary labels")
    controls = []
    for i, r in enumerate(data, 1):
        check((D(r["raw_yield"]) > cutoff) == int(r["high"]), f"label {i}")
        fraction = D(r["historical_fraction"])
        f = D(r["raw_Fe"])
        check(abs(400 * fraction - f) < D("2e-16"), f"historical scale {i}")
        if i not in FE:
            controls.append(((f - D(".005")) / fraction, (f + D(".005")) / fraction))
    lo, hi = max(r[0] for r in controls), min(r[1] for r in controls)
    check(len(controls) == 30 and lo < 400 < hi, "scale controls")
    six = table("six.csv")
    check(len(six) == 6 and {int(r["sample"]) for r in six} == FE, "six rows")
    for z in six:
        i = int(z["sample"])
        r = data[i - 1]
        y, t, f, v, load = map(D, (r["raw_yield"], r["figure_TON"], r["raw_Fe"],
                                   r["S8_Fe_umol"], r["figure_load_per_10000"]))
        check((f, v, t) == tuple(D(z[k]) for k in ("raw_Fe", "S8_Fe_umol", "printed_TON")), f"cells {i}")
        check((25 * f).quantize(load, rounding=ROUND_HALF_UP) == load, f"loading {i}")
        half = D(".5") * D(10) ** load.as_tuple().exponent
        pre, post = lo * (load - half) / 10000, hi * (load + half) / 10000
        check(pre <= f <= post and (v + D(".005") < pre or v - D(".005") > post), f"load bounds {i}")
        if i == 21:
            check(y == t == 0 and z["implied_Fe_at_400"] == "NA", "zero TON")
            continue
        check(abs(400 * y / f - t) < D(".5") < abs(400 * y / v - t), f"TON {i}")
        check(abs(400 * y / t - D(z["implied_Fe_at_400"])) < D("1e-9"), f"inversion {i}")
        pct = D(r["figure_yield_pct"])
        half = D(".5") * D(10) ** pct.as_tuple().exponent
        p = lo * (pct - half) / 100 / (t + D(".5"))
        q = hi * (pct + half) / 100 / (t - D(".5"))
        overlap = max(D(0), min(v + D(".005"), q) - max(v - D(".005"), p))
        check((overlap > 0) == (i == 29), f"rounding {i}")
        check(abs(overlap - D(z["overlap_S8_umol"])) < D("1e-9"), f"overlap width {i}")
    print(f"36 rows. Common scale {lo:.3f} to {hi:.3f}. Five nonzero TON checks. Sample 21 has no inverse.")


TOTALS = {"one": (1486, 1384, 83), "exp": (1283, 1251, 88), "four": (1457, 1400, 81)}
FIELDS = {"one": ("rule30_2",), "exp": ("Fe_over_Hf",),
          "four": ("rule30_2", "rule29_9", "rule24_2", "rule1_15")}


def check_pairs(data, model):
    rows = table("probabilities.csv" if model == "one" else f"fe-close/probabilities-{model}.csv")
    obs = {(int(r["seed"]), int(r["sample"])): r for r in rows}
    check(len(obs) == len(rows) == 1800, "paired key count")
    hits = dict.fromkeys(CASES, 0)
    moved = []
    for seed in SEEDS:
        for j, r in enumerate(data, 1):
            row = obs[seed, j]
            y = int(r["high"])
            check(y == int(row["observed"]), "observed label")
            for c in CASES:
                p = float(row[c])
                check(0 <= p <= 1 and p != 0.5, "high probability")
                hits[c] += (p > 0.5) == y
                ref = "O" if c in CASES[:4] else "S"
                check((p > 0.5) == (float(row[ref]) > 0.5), f"class flip {c}, {seed}, {j}")
            if row["O"] != row["only6"]:
                moved.append(j)
            for a, b in [("O", "only29"), ("only6", "both"), ("other9", "other9_29"), ("other9_6", "S")]:
                check(row[a] == row[b], f"sample 29 effect {seed}, {j}")
    old, new, changes = TOTALS[model]
    check(set(moved) == {6, 8} and len(moved) == changes, "sample 6 probability effects")
    check([hits[c] for c in CASES] == [old] * 4 + [new] * 4, "hit totals")
    print(f"{model} paired calls checked. O and both {old}/1800. Other nine edits and S {new}/1800.")
    return obs


def check_grid(obs):
    rows = table("sample-21/factorial.csv")
    grid = {(int(r["sample"]), int(r["seed"]), int(r["mask"])): float(r["p_high"]) for r in rows}
    check(len(rows) == len(grid) == 19200, "factorial keys")
    for j in (22, 24, 25):
        for seed in SEEDS:
            for mask in range(128):
                p = grid[j, seed, mask]
                check(0 <= p <= 1, "factorial probability")
                for toggle in (2, 16):
                    if not mask & toggle:
                        check(abs(p - grid[j, seed, mask | toggle]) < 1e-14, "grid difference")
            for mask, case in zip((0, 2, 16, 18, 109, 111, 125, 127), CASES):
                check(abs(grid[j, seed, mask] - float(obs[seed, j][case])) < 1e-10, "grid endpoint")
    print("Samples 22, 24 and 25 matched across 64 paired backgrounds per edit.")


def check_ranks():
    rows = table("fe-close/selection.csv")
    leaders = {r["run"]: r["leaders"].split() for r in rows}
    check(len(rows) == len(leaders) == 16, "selection keys")
    for r in rows:
        current = leaders[r["run"]]
        ref = leaders[r["run"].split("-")[0] + "-" + r["reference"]]
        check(r["different_folds"] == "-" and len(set(current)) == 20, "fold supports and list size")
        check(set(current) == set(ref) and current[0] == "30-2", "top 20")
    for a, b, c, d, i in (("O", "6", "29", "both", 11), ("rest", "rest6", "rest29", "S", 6)):
        old = leaders["rfe-" + a]
        expected = old.copy()
        expected[i], expected[i+1] = expected[i+1], expected[i]
        check(old == leaders["rfe-" + c], "rank order after 29")
        check(expected == leaders["rfe-" + b] == leaders["rfe-" + d], "rank swap after 6")
    rules = table("fe-close/rule-ranks.csv")
    check(len({r["id"] for r in rules}) == len(rules) == 22, "rule IDs")
    for r in rules:
        check(r["flag6"] == r["flag29"] == "0" and r["review"] == "unreviewed", r["id"])
    print("Checked selection summaries, paired ranks and 22 rule flags.")


def refit(data, obs, number, ids, cases, variant):
    from sklearn.ensemble import RandomForestClassifier
    import numpy as np
    y = np.array([int(r["high"]) for r in data])
    fits = 0
    for c in cases:
        background = c in CASES[4:]
        switches = {6: c in ("only6", "both", "other9_6", "S"),
                    29: c in ("only29", "both", "other9_29", "S")}
        X = np.array([[float(r["S8_Fe_umol" if switches.get(j, background) else "raw_Fe"]),
                       float(r["S8_ratio_used" if background else "raw_ratio"]), *(float(r[f]) for f in FIELDS[variant])]
                      for j, r in enumerate(data, 1)])
        for seed in SEEDS[:number]:
            for j in ids:
                keep = np.arange(1, 37) != j
                model = RandomForestClassifier(n_estimators=500, max_depth=4 if variant == 'four' else 3,
                                               max_features=None,
                                               random_state=seed, n_jobs=1)
                model.fit(X[keep], y[keep])
                p = model.predict_proba(X[j - 1:j])[0, 1]
                check(math.isclose(p, float(obs[seed, j][c]), rel_tol=0, abs_tol=1e-10),
                      f"refit mismatch {c}, {seed}, {j}")
                fits += 1
    print(f"Public scikit-learn API matched {fits} {variant} held-out probabilities.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refit", type=int, choices=range(1, 51), metavar="N",
                        help="also fit the first N of 50 seeds")
    parser.add_argument("--samples", nargs="+", type=int, choices=range(1, 37),
                        default=list(range(1, 37)), metavar="ID")
    parser.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    parser.add_argument("--models", nargs="+", choices=list(TOTALS), default=["one"],
                        help="select optional refits, default one. All tables are always checked.")
    args = parser.parse_args()
    records = table("measurements.csv")
    check_amounts(records)
    check_ranks()
    for name in TOTALS:
        predictions = check_pairs(records, name)
        if name == "one":
            check_grid(predictions)
        if args.refit and name in args.models:
            refit(records, predictions, args.refit, args.samples, args.cases, name)
