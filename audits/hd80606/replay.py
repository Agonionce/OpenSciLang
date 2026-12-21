"""Independent checks for the HD 80606 b experiment. Python standard library."""
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
from math import cos, isfinite, sin, tau
import operator
from pathlib import Path
import argparse

# Pearson et al. 2022, AJ 164, 178, Table 6. See README.md for credit.
DATA = [
    (2455311757, -276.40, 1.08), (2455312840, -295.37, 1.00),
    (2455313755, -308.83, 1.07), (2455314795, -316.44, 1.14),
    (2455317945, 363.25, 1.40), (2455320863, 185.37, 1.12),
    (2455321824, 156.70, 1.03),
]
DIGEST = "d0f52338a76dbaa7f1371fd04bf6cd682187320f9b5c183eeade9394b54a6fea"
PERIOD = 111.436


def check_table(path):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Expected the original Table 6 file, including line endings")
    rows = raw.decode("ascii").splitlines()[22:]
    if len(rows) != 264:
        raise ValueError("Unexpected record count")
    for (stamp, v, err), row in zip(DATA, rows[227:234]):
        inst, t, rv, sigma = row.split()
        if inst != "HIRES_j" or Decimal(t) * 1000 != stamp or (float(rv), float(sigma)) != (v, err):
            raise ValueError("Different instrument, time or measurement")


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value)


def solve(matrix, rhs):
    """Small square systems with partial pivoting."""
    rows, rhs = [list(row) for row in matrix], list(rhs)
    if not rows or len(rhs) != len(rows) or any(len(row) != len(rows) for row in rows):
        raise ValueError("Expected a nonempty square system matching rhs")
    if not all(_finite(v) for row in rows for v in row) or not all(_finite(v) for v in rhs):
        raise ValueError("System entries must be finite real numbers")
    m = [row + [v] for row, v in zip(rows, rhs)]
    for j in range(len(m)):
        pivot = max(range(j, len(m)), key=lambda i: abs(m[i][j]))
        m[j], m[pivot] = m[pivot], m[j]
        if not isfinite(m[j][j]) or abs(m[j][j]) < 1e-12:
            raise ArithmeticError("Singular system")
        m[j] = [v / m[j][j] for v in m[j]]
        for i, row in enumerate(m):
            if i != j:
                m[i] = [a - row[j] * b for a, b in zip(row, m[j])]
    sol = [row[-1] for row in m]
    if not all(isfinite(v) for v in sol):
        raise ArithmeticError("Non-finite solution")
    return sol


def dot(x, y):
    return sum(a * b for a, b in zip(x, y))


def certificate(n):
    """Search for alternating residuals, then verify both sides of the bound."""
    try:
        n = None if isinstance(n, bool) else operator.index(n)
    except TypeError:
        n = None
    if n not in range(4, 8):
        raise ValueError("Expected 4 to 7 measurements")
    phases = [tau * (stamp - DATA[0][0]) / 1000 / PERIOD for stamp, _, _ in DATA[:n]]
    model = [[1, cos(x), sin(x)] for x in phases]
    rv = [v for _, v, _ in DATA[:n]]
    for ids in combinations(range(n), 4):
        system = [model[i] + [(-1)**j] for j, i in enumerate(ids)]
        y = [rv[i] for i in ids]
        solution = solve(system, y)
        error = max(abs(dot(row, solution[:3]) - v) for row, v in zip(model, rv))
        if abs(error - abs(solution[3])) > 1e-7:
            continue
        weights = solve(zip(*system), [0, 0, 0, 1])
        if (abs(sum(map(abs, weights)) - 1) < 1e-10
                and all(abs(dot(weights, column)) < 1e-10 for column in list(zip(*system))[:3])
                and abs(abs(dot(weights, y)) - error) < 1e-7):
            return tuple(i+1 for i in ids), error, solution[:3]
    raise ArithmeticError("No matching bounds")


def period_check():
    """Three differences force two stationary points at most 6.128 days apart."""
    pairs = [(0, 3), (3, 4), (4, 5)]
    # Twice each midpoint in millidays, without subtracting large floats.
    mid = [DATA[a][0] + DATA[b][0] for a, b in pairs]
    limit = mid[-1] - mid[0]
    changes = [round(DATA[b][1] - DATA[a][1], 2) for a, b in pairs]
    if not (mid[0] < mid[1] < mid[2] and changes[0] < -40 and changes[1] > 40
            and changes[2] < -40 and all(0 < DATA[b][0] - DATA[a][0] < limit for a, b in pairs)):
        raise ArithmeticError("Inconclusive at ±20 m/s")
    return changes, limit / 1000


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path, nargs="?", help="Original ajac8deet6_mrt.txt")
    table = parser.parse_args().table
    if table:
        check_table(table)
        print("Table 6 matches, including all seven readings and errors")
    for n in range(4, 8):
        ids, error, coeff = certificate(n)
        print(f"{n} readings, support {ids}, {error:.9f} m/s, offset/cos/sin {coeff}")
    changes, limit = period_check()
    print(f"Changes {changes} m/s exclude P >= {limit:.3f} d at +/-20 m/s")
