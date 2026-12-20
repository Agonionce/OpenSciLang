"""Independently check three synthetic CSVs against Uchiyama et al. (2019), Table 4.

Run python check.py overlap.csv filter.csv shift.csv. Standard library only.
Table reordered, intervals expressed as half-widths, CC BY 4.0.
https://doi.org/10.5194/amt-12-6465-2019
"""
import csv
from fractions import Fraction as F
from pathlib import Path
import sys

# n, mean(y-x), RMS(y-x), Pearson r, slope, half-width, intercept, half-width, residual RMS
TABLE = {
    "Sun": (1192, "0.0432 0.0866 0.7650 0.8877 0.0425 0.0573 0.0068 0.0743"),
    "Moon": (702, "0.0466 0.0838 0.8825 1.0477 0.0414 0.0405 0.0074 0.0694"),
    "Combined": (1889, "0.0437 0.0839 0.8266 0.9611 0.0295 0.0486 0.0049 0.0715"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_rows(lines, mode):
    groups = {key: set() for key in TABLE}
    rows = csv.reader(lines)
    require(next(rows) == ["scenario", "group", "x_POM02", "y_HSRL"], "wrong columns")
    for scenario, group, x, y in rows:
        require(scenario == mode and group in groups, "wrong scenario or group")
        pair = F(x), F(y)
        require(all(0 < v < 1 for v in pair), "expected synthetic values in (0,1)")
        require(pair not in groups[group], "duplicate within a group")
        groups[group].add(pair)
    return groups


def verify_row(pairs, group):
    n, expected = TABLE[group]
    require(len(pairs) == n, f"{group} count")
    xbar, ybar = (sum(column)/n for column in zip(*pairs))
    xx = sum((x-xbar)**2 for x, y in pairs)
    yy = sum((y-ybar)**2 for x, y in pairs)
    xy = sum((x-xbar)*(y-ybar) for x, y in pairs)
    require(min(xx, yy, xy) > 0, "expected positive covariance and both variances")
    slope = xy/xx
    intercept = ybar - slope*xbar
    rss = sum((y-slope*x-intercept)**2 for x, y in pairs)
    mse = sum((y-x)**2 for x, y in pairs)/n
    half2 = F("1.96")**2 * rss / ((n-2)*xx)
    # The five strictly positive roots can be checked by squaring both endpoints.
    values = (ybar-xbar, mse, xy**2/(xx*yy), slope, half2, intercept,
              half2 * sum(x*x for x, _ in pairs)/n, rss/n)
    for j, (v, ref) in enumerate(zip(values, expected.split(), strict=True)):
        power = 1 if j in (0, 3, 5) else 2
        low, high = F(ref)-F(1, 20000), F(ref)+F(1, 20000)
        require(low**power < v < high**power, f"{group} column {j+1} leaves rounding interval")
    return values


def verify(groups, mode):
    values = [verify_row(groups[name], name) for name in TABLE]
    day, night, combined = (groups[k] for k in TABLE)
    shared, union = day & night, day | night
    if mode == "filter":
        require(not shared and combined < union and night <= combined, "expected daytime exclusions")
    elif mode == "overlap":
        require(len(shared) == 5 and combined == union, "expected a five-pair intersection")
    elif mode == "shift":
        shift = F("0.0003")
        require(len(shared) == 5 and {(x-shift,y-shift) for x,y in union} == combined,
                "expected a shifted union")
    else:
        raise ValueError(mode)
    # Directly recover the implied overlap sum and square sum from the three groups.
    sx, qx = (sum(x**p for x, _ in day) + sum(x**p for x, _ in night)
              - sum(x**p for x, _ in combined) for p in (1, 2))
    centered = qx - sx*sx/5
    require(centered < 0 if mode == "shift" else centered > 0, "wrong sign of centred sum")
    return values, centered


def check_all(inputs):
    results = {}
    for mode, stream in zip(("overlap", "filter", "shift"), inputs, strict=True):
        groups = read_rows(stream, mode)
        values, centered = verify(groups, mode)
        results[mode] = values
        print(f"{mode}  24/24  implied centred sum {float(centered):.13f}")
    require(results["overlap"] == results["filter"], "exact summaries disagree")
    require(results["overlap"] != results["shift"], "control should differ before rounding")
    print("A and B agree before rounding. C excludes deduplication alone.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: python check.py overlap.csv filter.csv shift.csv")
    check_all(Path(name).read_text(encoding="utf-8-sig").splitlines() for name in sys.argv[1:])
