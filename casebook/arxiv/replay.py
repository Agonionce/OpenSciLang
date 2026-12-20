"""Independent spot checks of three visible answers. Python 3.11+, no network."""
from math import hypot, isclose, pi, sin, sqrt


def check(label, value, expected, tol):
    if not isclose(value, expected, rel_tol=0, abs_tol=tol):
        raise ValueError(f"{label}: {value} differs from {expected} by more than {tol}")
    print(f"{label} = {value:.9g}")


def transit():
    # 02. Synthetic orbit from the reply. Recover both contacts by bracketing
    # projected separation, without using the reply's inverse contact formula.
    period, axis, radius, impact, fraction = 600., 40., .02, .979, .8
    k = pi**3 * axis**3 / (8 * period**2)  # day^-2

    def duration(distance):
        lo, hi = 0., pi / 2
        for _ in range(64):
            phase = (lo + hi) / 2
            separation = hypot(impact, sqrt(axis**2 - impact**2) * sin(phase))
            if separation < distance:
                lo = phase
            else:
                hi = phase
        return (lo + hi) * period / (2 * pi)

    total, flat = duration(1 + radius), duration(1 - radius)
    depth = fraction * radius**2
    printed = k * total**2 / depth**.75
    bound = total * printed
    check("02 total duration (days)", total, 1.367331, 1e-6)
    check("02 full overlap (days)", flat, .211392, 1e-6)
    check("02 printed RHS (dimensionless)", printed, 538.421, .001)
    check("02 cubic bound (days)", bound, 736.199, .001)
    # A time must transform with the time unit. The printed RHS stays fixed.
    hours = (k / 24**2) * (24 * total)**3 / depth**.75
    check("02 cubic bound (hours converted to days)", hours / 24, bound, 1e-10)
    if not printed < period <= bound or not bound / 2 < period:
        raise ValueError("Unexpected order for the chosen day convention or host control")


def timing():
    # 03. Conditional calculation, ignoring any differential systematic offset.
    long = 1043.4 + sum([-796.5, -7.2, 30, -580, 17.4, 350.7])
    short = 62.1
    delta, half = long - short, 1.96 * hypot(7.8, 3.7)
    check("03 long minus short (ns)", delta, -4.3, 1e-9)
    check("03 lower endpoint (ns)", delta - half, -21.22, .005)
    check("03 upper endpoint (ns)", delta + half, 12.62, .005)
    check("03 difference after a shared 60 ns shift", (long + 60) - (short + 60), delta, 1e-9)
    check("03 upper endpoint with up to 5 ns differential shift", delta + half + 5, 17.62, .005)


def pulsar():
    # 04. Table 2 and Eqs. (16), (17), (22). Work in seconds, with mass
    # expressed as G*m/c^3. No independently rounded component masses enter.
    u, e, x = 86400 * .322997448918 / (2 * pi), .6171340, 2.341776
    advance = 4.226585 * pi / (180 * 365.25 * 86400)
    total = u * (advance * u * (1 - e**2) / 3)**1.5
    axis = (total * u**2)**(1 / 3)

    def companion(delay):
        # m2^2 + total*m2 - delay*total^(4/3)/(e*u^(1/3)) = 0
        product = delay * total**(4 / 3) / (e * u**(1 / 3))
        return (sqrt(total**2 + 4 * product) - total) / 2

    literal = companion(.004307 / 1000)
    revised = companion(.004307)
    check("04 sin(i), ms label", x * total / (axis * literal), 491.53, .005)
    check("04 sin(i), s label", x * total / (axis * revised), .732645, 1e-6)
    f = (1 + 73 * e**2 / 24 + 37 * e**4 / 96) / (1 - e**2)**3.5
    rate = -192 * pi / 5 * f * revised * (total - revised) / (total**(1 / 3) * u**(5 / 3))
    check("04 decay in units of 1e-12 s/s", rate * 1e12, -2.40263, .000005)
    check("04 intrinsic / predicted", (-2.423 + .025) * 1e-12 / rate, .99807286, 1e-8)


if __name__ == "__main__":
    transit()
    timing()
    pulsar()
