"""Local residuals of equations 24 and 27, DOI 10.3390/math14020285.

Evaluate the stencils on an exact solution, using rational arithmetic throughout.
No boundary solve, model call, external data or third-party package is needed.
"""
from fractions import Fraction as F

POINTS = ((F(1), F(1)), (F(1), F(2)), (F(7, 16), F(1, 2)), (F(7, 16), F(1)))


def field(a, x, r):
    """x = 1/sqrt(1+t), with time and radius in dimensionless units."""
    return a * x - (r * x) ** 2 / 8


def sample(a, x, r, h):
    lower, center, upper = (field(a, x, r + shift) for shift in (-h, 0, h))
    gradient = (upper - lower) / (2 * h)
    curvature = (upper - 2 * center + lower) / h**2
    return center, gradient, curvature


def probe(n, a, r):
    """Return k, E24, E27 and a midpoint control at the same point and steps."""
    if not isinstance(n, int) or n < 2 or n % 2 or (a, r) not in POINTS:
        raise ValueError("Use an even n >= 2 and an (amplitude, radius) pair from POINTS")
    a, r = F(a), F(r)
    h = F(1, n * n)
    x = F(n, n + 1)
    k = 1 / x**2 - 1
    old, d0, b0 = sample(a, F(1), r, h)
    new, d1, b1 = sample(a, x, r, h)
    dt = (new - old) / k
    d, b = (d0 + d1) / 2, (b0 + b1) / 2

    def residual(coefficient, gradient):
        # lambda(u) = u, so lambda'(u) = 1.
        return dt - coefficient * (gradient / r + b) - gradient**2

    return k, residual(old, d), residual(old, d0), residual((old + new) / 2, d)


def main():
    for a, r in POINTS:
        print(f"\na = {a}, r = {r}")
        print("       n       E24/k       E27/k     E24/k^3     E27/k^2   control/k^2")
        for n in (8, 32, 128, 512, 2048, 8192, 32768):
            k, e24, e27, control = probe(n, a, r)
            # Only the display uses floating point.
            ratios = (e24/k, e27/k, e24/k**3, e27/k**2, control/k**2)
            print(f"{n:8}" + "".join(f"{float(value):12.6g}" for value in ratios))


if __name__ == "__main__":
    main()
