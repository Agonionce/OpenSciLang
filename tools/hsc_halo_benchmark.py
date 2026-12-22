"""Units, extrapolation and duplicates in the 17 ESR halo profiles of arXiv:2601.05203v1.

The 17 rows are this repository's hsc-halo collection: Table 1 ranks 1-10, Table 2
ranks 38, 49, 50, 53 (theta1 global) and Table 3 ranks 21, 22, 32. Table 3 also
repeats ranks 6 and 10. The paper prints no fitted theta0, theta1 for any of them, so nothing here
is a fit: each statement holds for all nonzero parameters or states its condition.

Radii are in Mpc and densities in 10^12 Msun Mpc^-3, as in the table headers.
p = |theta0| and q = |theta1|. An overall prefactor is taken positive. The sign of
theta0 in rank 32 and of theta1 in rank 22 changes the shape and is treated below.

Run: python tools/hsc_halo_benchmark.py
"""
from collections import namedtuple
import math

# p. 3: nine logarithmic bins, comoving R = 0.3 to 3 h^-1 Mpc, h = 0.7.
R_MIN, R_MAX = 0.3 / 0.7, 3.0 / 0.7

ln, exp = math.log, math.exp

# linear = (T(r, rho), fixed(r), basis1(r), basis2(r)): T = fixed + x*basis1 + y*basis2,
# with (x, y) in one-to-one correspondence with the two parameters.
# sample = parameters used to test unit changes. They are test inputs, not fits.
Row = namedtuple("Row", "rank where formula residual rho sample linear outer")


def _log(r, rho):
    return ln(rho)


def _one(r):
    return 1.0


def _r(r):
    return r


def _r2(r):
    return r * r


ROWS = (
    Row(1, "Table 1", "1/(t0 (r|t1|)^(r^2))", "601.4",
        lambda r, p, q: (r * q) ** (-r * r) / p, (2.0, 1.5),
        (_log, lambda r: -r * r * ln(r), _one, _r2),
        "-> 0 always"),
    Row(2, "Table 1", "1/(t0 (-r + |t1|^(r^r)))", "620.0",
        lambda r, p, q: 1 / (p * (q ** (r ** r) - r)), (2.0, 1.5), None,
        "-> 0, but from below as about -1/(t0 r) if q <= 1; poles, see below"),
    Row(3, "Table 1", "(|t0 r|^r |t1|)^(-r)", "601.3",
        lambda r, p, q: ((p * r) ** r * q) ** -r, (2.0, 1.5),
        (_log, lambda r: -r * r * ln(r), _r2, _r),
        "-> 0 always; rho(0) = 1 for every theta"),
    Row(4, "Table 1", "1/(t0 (r^r |t1|)^r)", "622.3",
        lambda r, p, q: (r ** r * q) ** -r / p, (2.0, 1.5),
        (_log, lambda r: -r * r * ln(r), _one, _r),
        "-> 0 always"),
    Row(5, "Table 1", "(1/(r^2 |t0|))^r / t1", "615.7",
        lambda r, p, q: (r * r * p) ** -r / q, (2.0, 1.5),
        (_log, lambda r: -2 * r * ln(r), _one, _r),
        "-> 0 always"),
    Row(6, "Table 1; Table 3 no. 1", "r^2/(t0 |t1|^r)", "616.47",
        lambda r, p, q: r * r / (p * q ** r), (2.0, 1.5),
        (_log, lambda r: 2 * ln(r), _one, _r),
        "-> 0 only if q > 1"),
    Row(7, "Table 1", "(r^(1/r) |1/t0|)^r / t1", "623.3",
        lambda r, p, q: r * p ** -r / q, (2.0, 1.5),
        (_log, ln, _one, _r),
        "-> 0 only if p > 1"),
    Row(8, "Table 1", "r/(|t0|^r |t1|)^r", "622.2",
        lambda r, p, q: r / (p ** r * q) ** r, (2.0, 1.5),
        (_log, ln, _r2, _r),
        "-> 0 only if p > 1, or p = 1 and q > 1; rho/r -> 1 at r = 0"),
    Row(9, "Table 1", "(|t0|^r |t1|/r)^(-r)", "605.2",
        lambda r, p, q: (p ** r * q / r) ** -r, (2.0, 1.5),
        (_log, lambda r: r * ln(r), _r2, _r),
        "-> 0 only if p > 1; rho(0) = 1 for every theta"),
    Row(10, "Table 1; Table 3 no. 2, printed as rank 9", "r/(t0 |t1|^r)", "623.76",
        lambda r, p, q: r / (p * q ** r), (2.0, 1.5),
        (_log, ln, _one, _r),
        "-> 0 only if q > 1"),
    Row(21, "Table 3 no. 3; Eq. 26", "1/r + r/(t0 |t1|^r)", "623.64",
        lambda r, p, q: 1 / r + r / (p * q ** r), (2.0, 1.5),
        (lambda r, rho: ln((rho - 1 / r) / r), lambda r: 0.0, _one, _r),
        "-> 0 as 1/r, only if q > 1; r rho -> 1 at r = 0"),
    Row(22, "Table 3 no. 4", "1/(t0 (r + (t1 - r)/r))", "399.38",
        lambda r, p, q: 1 / (p * (r + (q - r) / r)), (2.0, 1.5),
        (lambda r, rho: 1 / rho, lambda r: 0.0, lambda r: r - 1, lambda r: 1 / r),
        "-> 0 as 1/(t0 r); poles, see below"),
    Row(32, "Table 3 no. 5", "(r^-2 + r/t0)/t1", "641.83",
        lambda r, p, q: (r ** -2 + r / p) / q, (2.0, 1.5),
        (lambda r, rho: rho, lambda r: 0.0, lambda r: r ** -2, _r),
        "never -> 0: rises beyond (2 t0)^(1/3) if t0 > 0, "
        "changes sign at |t0|^(1/3) if t0 < 0"),
    Row(38, "Table 2", "|t0|^(-|t1|^r)", "753.98",
        lambda r, p, q: p ** -(q ** r), (20.0, 1.2),
        (lambda r, rho: ln(-ln(rho)), lambda r: 0.0, _one, _r),
        "-> 1 if q < 1; -> 0 only if q > 1 and p > 1"),
    Row(49, "Table 2", "|r t0|^(-1/|t1|^r)", "753.32",
        lambda r, p, q: (r * p) ** -(q ** -r), (2.0, 1.5), None,
        "-> 1 if q > 1; -> 0 if q <= 1"),
    Row(50, "Table 2", "|r/t0|^(|t1|^(-r))", "756.02",
        lambda r, p, q: (r / p) ** (q ** -r), (2.0, 1.5), None,
        "never -> 0: -> 1 if q > 1, grows if q <= 1"),
    Row(53, "Table 2", "|r/t0|^(|t1|^r)", "759.10",
        lambda r, p, q: (r / p) ** (q ** r), (2.0, 0.6), None,
        "never -> 0: -> 1 if q < 1, grows if q >= 1"),
)
BY_RANK = {row.rank: row for row in ROWS}

# (length free, density free) for the rows without a linear form.
# Rank 2: 1/rho is linear in r only at q = 1, where the pole sits at r = 1, so a
#   length rescaling of that member leaves the family. Density goes into theta0.
# Ranks 49, 50, 53: r -> s r is absorbed by theta0 and q -> q^s. A member that tends
#   to 1 outward cannot be multiplied by c != 1, since no member tends to c.
ARGUED = {2: (False, True), 49: (True, False), 50: (True, False), 53: (True, False)}

# (rank, rank, how the second row's (p, q) follow from the first row's)
DUPLICATES = (
    (7, 10, "swap theta0 and theta1", lambda p, q: (q, p)),
    (50, 53, "theta1 -> 1/theta1", lambda p, q: (p, 1 / q)),
)


def unit_gap(row, s, c):
    """Misfit after asking the family to reproduce c*rho(s*r).

    The two parameters are solved exactly at R_MIN and R_MAX, and the largest
    mismatch at three radii between them is returned. The solution is unique, so a
    nonzero gap proves the rescaled profile is outside the family.
    """
    transform, fixed, f, g = row.linear

    def target(r):
        return transform(r, c * row.rho(s * r, *row.sample)) - fixed(r)

    a, b = R_MIN, R_MAX
    det = f(a) * g(b) - f(b) * g(a)
    x = (target(a) * g(b) - target(b) * g(a)) / det
    y = (f(a) * target(b) - f(b) * target(a)) / det
    return max(abs(target(r) - x * f(r) - y * g(r)) for r in (0.7, 1.4, 2.8))


def unit_freedom(row):
    """(length free, density free): can new units be absorbed by new parameters?"""
    if row.linear is None:
        return ARGUED[row.rank]
    return unit_gap(row, 0.5, 1.0) < 1e-9, unit_gap(row, 1.0, 2.0) < 1e-9


def _g(r):
    return ln(r) * r ** -r


def _bisect(f, lo, hi):
    """Root of f, which is negative at lo and positive at hi."""
    for _ in range(100):
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


# Rank 2 has a pole where ln q = ln(r) r^-r. The right side rises from -infinity to
# its maximum at R_TANGENT and then falls towards 0.
R_TANGENT = _bisect(lambda r: ln(r) * (ln(r) + 1) - 1 / r, 1.0, 3.0)
Q_POLE_FREE = exp(_g(R_TANGENT))


def rank2_poles(q):
    """Radii where the rank 2 density is infinite, for q = |theta1| > 0."""
    if not (math.isfinite(q) and q > 0):
        raise ValueError("need finite |theta1| > 0")
    if q > Q_POLE_FREE:
        return []
    level, lo = ln(q), R_TANGENT
    while _g(lo) >= level:
        lo /= 2
    poles = [_bisect(lambda r: _g(r) - level, lo, R_TANGENT)]
    if q > 1:
        hi = R_TANGENT
        while _g(hi) >= level:
            hi *= 2
        poles.append(_bisect(lambda r: level - _g(r), R_TANGENT, hi))
    return poles


def rank22_poles(theta1):
    """Positive roots of r^2 - r + theta1, for nonzero theta1 of either sign."""
    if not math.isfinite(theta1) or theta1 == 0:
        raise ValueError("need finite nonzero theta1")
    if theta1 > 0.25:
        return []
    root = math.sqrt(1 - 4 * theta1)
    return [r for r in ((1 - root) / 2, (1 + root) / 2) if r > 0]


def report():
    lines = [f"Data window {R_MIN:.4f} to {R_MAX:.4f} Mpc. p = |theta0|, q = |theta1|.",
             "Can new parameters absorb a change of length or density unit? Then rho as r grows.",
             ""]
    tied = 0
    for row in ROWS:
        length, density = unit_freedom(row)
        tied += not (length and density)
        lines.append(f"rank {row.rank:<3} {row.formula:<26} residual {row.residual:<7} "
                     f"length {'yes' if length else 'NO':<4} density {'yes' if density else 'NO'}")
        lines.append(f"         {row.where}. {row.outer}")
    lines += ["", f"{tied} of {len(ROWS)} rows are tied to the units they were fitted in.",
              "", "Poles inside the data window",
              f"  rank 2:  {exp(_g(R_MIN)):.4f} <= q <= {Q_POLE_FREE:.6f} "
              f"(no pole at any radius above that; tangency at r = {R_TANGENT:.6f})",
              f"  rank 22: {R_MAX - R_MAX ** 2:.4f} <= theta1 <= 0.25 (no pole at any radius above that)",
              "", "Same function printed twice"]
    for first, second, how, _ in DUPLICATES:
        a, b = BY_RANK[first].residual, BY_RANK[second].residual
        lines.append(f"  ranks {first} and {second}: {how}. Printed residuals {a} and {b}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
