"""Slopes and physical limits of the ten best SPARC radial-acceleration fits.

Source: Desmond, Bartlett & Ferreira, arXiv:2301.04368v2. Functions and printed
parameters are from Table 1 (p. 8), limiting slopes from Table B1 (p. 15), and
the data range from p. 7. Here x = g_bar and y = g_obs, both in 1e-10 m/s^2,
and the slope is d ln y / d ln x.

Only the printed parameters are supported, for x inside the data range and at
least 1e-9 from a cusp. The limits x -> 0 and x -> infinity use closed forms. Table 1 rounds its
parameters, so `corner_range` repeats a quantity with every parameter moved to
either end of its rounding interval. That is a sensitivity check, not a bound.
"""
import argparse
from itertools import product
from math import exp, inf, log, sqrt
from typing import Callable, NamedTuple

X_MIN, X_MAX = 0.00832, 65.4
CUSP_GAP = 1e-9  # closer than this, rounding spoils the rank 2 slope
BAND_MIN = 0.05  # above every cusp near x = 0.02, also at the rounding corners


def _plus(term, slope, line):
    """Value and slope of term + line, where line is proportional to x."""
    return term + line, (term * slope + line) / (term + line)


def _rank1(x, a, b, c):
    y, s = _plus(abs(b + x) ** c, c * x / (b + x), x)
    return a * y, s


def _rank2(x, a, b, c):
    power = abs(b) ** x
    inner = power + a  # changes sign at the cusp, and the slope with it
    return _plus(abs(inner) ** c, c * x * log(abs(b)) * power / inner, x)


def _rank3(x, a, b, c, d):
    shifted = abs(b - x) ** c
    return abs(a) ** (shifted - d), log(abs(a)) * c * shifted * x / (x - b)


def _rank4(x, a, b, c):
    return _plus(abs(a * (b + x)) ** c, c * x / (b + x), x)


def _rank5(x, a, b, c, d):
    shifted = abs(b - x) ** c
    return abs(a - shifted) ** d, d * c * shifted * x / ((x - b) * (shifted - a))


def _rank6(x, a, b):
    shifted = abs(a + x) ** b
    return sqrt(x) * exp(shifted / 2), 0.5 + 0.5 * b * shifted * x / (a + x)


def _rank7(x, a, b):
    return _plus(exp(b * (x * log(abs(a)) - log(x))), b * (x * log(abs(a)) - 1), x)


def _rank8(x, a, b):
    return _plus(sqrt(abs(a + x)), 0.5 * x / (a + x), b * x)


def _rank9(x, a, b):
    root = x ** -0.25
    return abs(a + root) ** b, -0.25 * b * root / (a + root)


def _rank10(x, a):
    base = sqrt(x) + 1 / x
    return _plus(base ** a, a * (0.5 * sqrt(x) - 1 / x) / base, x)


class Model(NamedTuple):
    formula: str
    theta: tuple        # Table 1, as printed
    half: tuple         # half of the last printed place
    curve: Callable     # (x, *theta) -> (y, slope)
    limits: Callable    # theta -> (s-, s+, y at 0+, y/x at infinity)
    singular: Callable  # theta -> x of the cusp or pole, or None


# The limits hold for the signs of the printed parameters, not for every theta.
MODELS = {
    1: Model("t0(|t1+x|^t2 + x)", (0.84, -0.02, 0.38), (0.005,) * 3, _rank1,
             lambda a, b, c: (0, 1, a * abs(b) ** c, a), lambda a, b, c: -b),
    2: Model("||t1|^x + t0|^t2 + x", (-0.99, 0.64, 0.36), (0.005,) * 3, _rank2,
             lambda a, b, c: (0, 1, abs(1 + a) ** c, 1), lambda a, b, c: log(-a) / log(b)),
    3: Model("|t0|^(|t1-x|^t2 - t3)", (-140, 0.02, 0.14, 0.89), (5, 0.005, 0.005, 0.005), _rank3,
             lambda a, b, c, d: (0, inf, abs(a) ** (abs(b) ** c - d), inf), lambda a, b, c, d: b),
    4: Model("|t0(t1+x)|^t2 + x", (0.35, -0.02, 0.34), (0.005,) * 3, _rank4,
             lambda a, b, c: (0, 1, abs(a * b) ** c, 1), lambda a, b, c: -b),
    5: Model("|t0 - |t1-x|^t2|^t3", (-0.30, 0.02, 0.42, 2.14), (0.005,) * 4, _rank5,
             lambda a, b, c, d: (0, c * d, abs(a - abs(b) ** c) ** d, 0), lambda a, b, c, d: b),
    6: Model("sqrt(x) exp(|t0+x|^t1 / 2)", (-0.02, 0.36), (0.005,) * 2, _rank6,
             lambda a, b: (0.5, inf, 0, inf), lambda a, b: -a),
    7: Model("(|t0|^x / x)^t1 + x", (1.87, -0.52), (0.005,) * 2, _rank7,
             lambda a, b: (-b, 1, 0, 1), lambda a, b: None),
    8: Model("sqrt|t0+x| + t1 x", (-0.0018, 0.72), (0.00005, 0.005), _rank8,
             lambda a, b: (0, 1, sqrt(abs(a)), b), lambda a, b: -a),
    9: Model("|t0 + x^(-1/4)|^t1", (-0.22, -2.14), (0.005,) * 2, _rank9,
             lambda a, b: (-b / 4, 0, 0, 0), lambda a, b: a ** -4),
    10: Model("(sqrt(x) + 1/x)^t0 + x", (-0.53,), (0.005,), _rank10,
              lambda a: (-a, 1, 0, 1), lambda a: None),
}


def evaluate(rank, x):
    """Return (y, slope) at the printed parameters, for x in the data range.

    There is no slope at a cusp, so x within CUSP_GAP of one is rejected.
    Outside that gap the relative error stays below about 1e-7.
    """
    model = MODELS[rank]
    if not X_MIN <= x <= X_MAX:
        raise ValueError(f"x must lie in the data range [{X_MIN}, {X_MAX}]")
    cusp = model.singular(*model.theta)
    if cusp is not None and abs(x - cusp) < CUSP_GAP:
        raise ValueError(f"x is within {CUSP_GAP:g} of the rank {rank} cusp at {cusp:.12g}")
    return model.curve(x, *model.theta)


def limits(rank):
    """Return (s-, s+, y at x -> 0, y/x at x -> infinity)."""
    return MODELS[rank].limits(*MODELS[rank].theta)


def below_baryons(rank, theta=None):
    """Return the interval of [BAND_MIN, X_MAX] where y < x, or None.

    There is at most one at the printed parameters and at the rounding corners.
    Below BAND_MIN, ranks 1 and 3 also dip under y = x where |x - 0.02| is
    under about 5e-7.
    """
    model, steps = MODELS[rank], 400
    theta = theta or model.theta

    def excess(x):
        return model.curve(x, *theta)[0] - x

    def crossing(left, right):
        for _ in range(60):
            middle = sqrt(left * right)
            if (excess(middle) < 0) == (excess(left) < 0):
                left = middle
            else:
                right = middle
        return left

    grid = [BAND_MIN * (X_MAX / BAND_MIN) ** (i / steps) for i in range(steps)] + [X_MAX]
    inside = [i for i, x in enumerate(grid) if excess(x) < 0]
    if not inside:
        return None
    first, last = inside[0], inside[-1]
    start = crossing(grid[first - 1], grid[first]) if first else BAND_MIN
    end = crossing(grid[last], grid[last + 1]) if last < steps else X_MAX
    return start, end


def corners(rank):
    """All parameter sets with each value at an end of its rounding interval."""
    model = MODELS[rank]
    return list(product(*((t - h, t + h) for t, h in zip(model.theta, model.half))))


def corner_range(rank, quantity):
    """Smallest and largest quantity(*theta) over the rounding corners."""
    values = [quantity(*theta) for theta in corners(rank)]
    return min(values), max(values)


def report():
    lines = [
        "Ten best SPARC RAR functions at the printed Table 1 parameters (arXiv:2301.04368v2)",
        "Slopes d ln y/d ln x; brackets give the range over the rounding corners",
        "rank   s-     s(x_min)                 s(x_max)                s+    y(0+)   y/x(inf)  y/x(x_max)  singular y<x in [0.05, 65.4]",
    ]
    for rank, model in MODELS.items():
        s_low, s_high, floor, ratio = limits(rank)
        cells = []
        for x in (X_MIN, X_MAX):
            low, high = corner_range(rank, lambda *t: model.curve(x, *t)[1])
            cells.append(f"{evaluate(rank, x)[1]:6.3f} [{low:6.3f},{high:6.3f}]")
        singular, band = model.singular(*model.theta), below_baryons(rank)
        hits = sum(below_baryons(rank, theta) is not None for theta in corners(rank))
        lines.append(
            f"{rank:>4} {s_low:6.3f}  {cells[0]}  {cells[1]}  {s_high:6.3f}  {floor:6.4f}  {ratio:7.3f}  "
            f"{evaluate(rank, X_MAX)[0] / X_MAX:9.4f}  {'none' if singular is None else format(singular, '.4g'):>7}  "
            + (f"{band[0]:.3f} to {band[1]:.3f}" if band else "never")
            + f" ({hits}/{len(corners(rank))} corners)"
        )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--at", type=float, metavar="X", help="print y, y/x and slope at one g_bar in 1e-10 m/s^2")
    args = parser.parse_args(argv)
    if args.at is None:
        print(report())
        return
    for rank in MODELS:
        try:
            y, slope = evaluate(rank, args.at)
        except ValueError as error:
            if not X_MIN <= args.at <= X_MAX:
                parser.error(str(error))
            print(f"rank {rank:>2}  {error}")
        else:
            print(f"rank {rank:>2}  y = {y:.6g}  y/x = {y / args.at:.6g}  slope = {slope:.6g}")


if __name__ == "__main__":
    main()
