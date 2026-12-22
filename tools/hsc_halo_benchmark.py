"""Units, extrapolation and duplicates in the 17 ESR halo profiles of arXiv:2601.05203v1.

The 17 rows are this repository's hsc-halo collection: Table 1 ranks 1-10, Table 2
ranks 38, 49, 50, 53 (theta1 global) and Table 3 ranks 21, 22, 32. Table 3 also
repeats ranks 6 and 10. The paper prints no fitted theta0, theta1 for any of them, so nothing here
is a fit: each statement holds for all nonzero parameters or states its condition.

Radii are in Mpc and densities in 10^12 Msun Mpc^-3, as in the table headers.
p = |theta0| and q = |theta1|. An overall prefactor is taken positive. The sign of
theta0 in rank 32 and of theta1 in rank 22 changes the shape and is treated below.

The rho functions are plain floating point, tested finite for R_MIN <= r <= R_MAX and
p, q in 1/3, 1, 3, away from the poles of ranks 2 and 22. At a pole they may raise
ZeroDivisionError. Rank 2 overflows for q above about 4.

Run: python tools/hsc_halo_benchmark.py
"""
from collections import namedtuple
import math

# p. 3: nine logarithmic bins, comoving R = 0.3 to 3 h^-1 Mpc, h = 0.7.
R_MIN, R_MAX = 0.3 / 0.7, 3.0 / 0.7

ln = math.log

# linear = (T(r, rho), fixed(r), basis1(r), basis2(r)): T = fixed + x*basis1 + y*basis2,
# with (x, y) in one-to-one correspondence with the two parameters. The abs() in ranks 21
# and 38 drops a sign, so a mismatch there excludes both signs of theta0 or ln p.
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
        (lambda r, rho: ln(abs(rho - 1 / r) / r), lambda r: 0.0, _one, _r),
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
        lambda r, p, q: p ** -(q ** r), (3.0, 1.2),
        (lambda r, rho: ln(abs(ln(rho))), lambda r: 0.0, _one, _r),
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
    """Relative misfit after asking the family to reproduce c*rho(s*r).

    The two parameters are solved exactly at R_MIN and R_MAX, and the largest
    mismatch at three radii between them is returned, divided by the largest target
    value so that a large c cannot turn rounding into a gap. The solution is unique, so a
    nonzero gap proves the rescaled profile is outside the family.

    Domain 0.5 <= s <= 2 and 1e-12 <= c <= 1e12, where every sampled density is a normal
    float. There the log in rank 21 (38) fails only where the target equals 1/r (1). No
    rank-21 member reaches 1/r, and a rank-38 member that reaches 1 is constant, so the gap
    is infinite.
    """
    if not (0.5 <= s <= 2 and 1e-12 <= c <= 1e12):
        raise ValueError("unit_gap needs 0.5 <= s <= 2 and 1e-12 <= c <= 1e12")
    transform, fixed, f, g = row.linear

    def target(r):
        return transform(r, c * row.rho(s * r, *row.sample)) - fixed(r)

    try:
        return _gap(target, f, g)
    except ValueError:
        return math.inf


def _gap(target, f, g):
    a, b = R_MIN, R_MAX
    det = f(a) * g(b) - f(b) * g(a)
    x = (target(a) * g(b) - target(b) * g(a)) / det
    y = (f(a) * target(b) - f(b) * target(a)) / det
    inner = (0.7, 1.4, 2.8)
    misfit = max(abs(target(r) - x * f(r) - y * g(r)) for r in inner)
    return misfit / max(abs(target(r)) for r in (a, b) + inner)


def unit_freedom(row):
    """(length free, density free): can new units be absorbed by new parameters?

    The length change is Mpc to h^-1 Mpc, the density change a factor of 2.
    """
    if row.linear is None:
        return ARGUED[row.rank]
    return unit_gap(row, 1 / 0.7, 1.0) < 1e-9, unit_gap(row, 1.0, 2.0) < 1e-9


# A pole at radius r fixes the shape parameter, so the parameters that put a pole in the
# data window are the image of [R_MIN, R_MAX] under these two functions.
def rank2_pole_q(r):
    """q for which q^(r^r) = r. Rises up to R_TANGENT, then falls towards 1."""
    return r ** (r ** -r)


def rank22_pole_theta1(r):
    """theta1 for which r + (theta1 - r)/r = 0. Largest, 1/4, at r = 1/2."""
    return r - r * r


R_TANGENT = 1.5591335165256545  # root of ln(r) (ln(r) + 1) = 1/r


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
              f"  rank 2:  q from (3/7)^((7/3)^(3/7)), about {rank2_pole_q(R_MIN):.5f}, "
              f"to about {rank2_pole_q(R_TANGENT):.5f}",
              f"           (no pole at any radius above that; tangency near r = {R_TANGENT:.5f})",
              f"  rank 22: theta1 from -690/49, about {rank22_pole_theta1(R_MAX):.4f}, "
              "to exactly 1/4 (no pole at any radius above that)",
              "", "Same function printed twice"]
    for first, second, how, _ in DUPLICATES:
        a, b = BY_RANK[first].residual, BY_RANK[second].residual
        lines.append(f"  ranks {first} and {second}: {how}. Printed residuals {a} and {b}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
