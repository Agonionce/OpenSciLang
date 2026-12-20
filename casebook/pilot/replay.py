"""Recompute selected claims in three public first answers. Python 3.11+, no network."""
from fractions import Fraction
from math import atan, exp, log, sin, sqrt


def wave():
    # At (r,0,0) the x component is x*s(r)/r. Each transverse second
    # derivative adds s'/r - s/r² to the axial derivative s''.
    radius, speed, amplitude, k = 1.0, 340.0, 1e-6, 1.0
    ds = (-1j * k - 1 / radius) * amplitude
    d2s = (-k**2 + 2j * k / radius + 2 / radius**2) * amplitude
    scalar = d2s + 2 * ds / radius
    vector = d2s + 2 * (ds / radius - amplitude / radius**2)
    residual = lambda lap: abs(-((speed * k)**2) * amplitude - speed**2 * lap)
    if not residual(scalar) < 1e-15:
        raise ValueError("Wave scalar residual outside tolerance")
    if not abs(residual(vector) - 0.2312) < 1e-14:
        raise ValueError("Wave radial vector residual outside tolerance")
    print(f"Wave, r = 1 m. Scalar residual {residual(scalar):.3g}, radial vector {residual(vector):.6f} m/s^2")


def pendulum(launch, step):
    # Salas et al., §2.2. Integrate Eq. (21) and the phase of (27) together.
    damping, omega2, gravity = 0.025, 0.5, 9.81 / 10
    q2 = gravity - omega2
    freq = sqrt(q2 - damping**2)

    def rate(t, c):
        z = c**2 * exp(-2 * damping * t)
        a = gravity + omega2 - 3 * damping**2
        return sqrt((8 * q2 + 6 * a * z - 5 * damping**2 * z**2) / (8 + 10 * z))

    # Choose the branch near zero. Solve 2 c w'(0) = launch by bisection.
    lo, hi = 0.0, 0.25
    if not 0 <= launch <= 2 * hi * rate(0, hi):
        raise ValueError("Pendulum launch outside the bisection bracket")
    for _ in range(64):
        mid = (lo + hi) / 2
        if 2 * mid * rate(0, mid) < launch:
            lo = mid
        else:
            hi = mid
    c = 0.0 if launch == 0 else (lo + hi) / 2
    if not abs(2 * c * rate(0, c) - launch) < 1e-15:
        raise ValueError("Pendulum initial speed mismatch after bisection")

    def rhs(time, state):
        x, v, _ = state
        return v, -2 * damping * v - gravity * sin(x) + omega2 * sin(2 * x) / 2, rate(time, c)

    def advance(y, delta, scale):
        return tuple(a + scale * b for a, b in zip(y, delta))

    errors = [0.0, 0.0]
    state = 0.0, launch, 0.0
    for n in range(1, round(170 / step)):  # Strict interior of (0, 170).
        t = (n - 1) * step
        a = rhs(t, state)
        b = rhs(t + step / 2, advance(state, a, step / 2))
        d = rhs(t + step / 2, advance(state, b, step / 2))
        e = rhs(t + step, advance(state, d, step))
        slopes = [(i + 2 * j + 2 * k + l) / 6 for i, j, k, l in zip(a, b, d, e)]
        state = advance(state, slopes, step)
        t = n * step
        angle, _, phase = state
        trig = 2 * atan(c * exp(-damping * t) * sin(phase))
        linear = exp(-damping * t) * launch * sin(freq * t) / freq
        errors[0] = max(errors[0], abs(angle - trig))
        errors[1] = max(errors[1], abs(angle - linear))
    return tuple(errors)


def heat():
    # S1, insulated two-cell control. h = log(16), so exp(-h/2) = 1/4.
    def cycle(first):
        a, b = 1, 0
        for i, w in enumerate((first, Fraction(1, 16), Fraction(1, 16), Fraction(1, 16), Fraction(1, 4))):
            if i % 2:
                b = w * b + (1 - w) * a
            else:
                a = w * a + (1 - w) * b
            yield a, b

    steps = list(cycle(Fraction(1, 4)))
    if not all(0 <= u <= 1 for pair in steps for u in pair):
        raise ValueError("Heat S1 temperature outside [0, 1] K")
    a, b = steps[-1]
    if a + b != Fraction(30841, 65536) or a - b != Fraction(1, 65536):
        raise ValueError("Heat S1 final sum or difference mismatch")
    x, y = list(cycle(1 - log(4)))[-1]
    if not max(x, y) < 0:
        raise ValueError("Heat changed first stage must leave both cells below zero")
    print(f"Heat, S1 sum {a+b} K, difference {a-b} K. Changed first stage {x:.6f}, {y:.6f} K")


def main():
    wave()
    print("Pendulum, maximum absolute errors on sampled times only")
    print("speed (rad/s)   step (s)   Eq. 22 (rad)   Eq. 29 (rad)")
    for speed in (0.0, 0.10, 0.01):
        for step in (0.010, 0.005):
            trig, linear = pendulum(speed, step)
            if speed == 0:
                if not trig == linear == 0:
                    raise ValueError("Pendulum at rest must have zero errors")
            elif speed == 0.10:
                if not abs(trig - 0.00095286) < 6e-8:
                    raise ValueError(f"Pendulum Eq. 22 error outside tolerance at step {step} s")
                if not abs(linear - 0.00210528) < 6e-8:
                    raise ValueError(f"Pendulum Eq. 29 error outside tolerance at step {step} s")
            else:
                if not trig > linear:
                    raise ValueError("Pendulum expected smaller linear error at 0.01 rad/s")
            print(f"{speed:13.2f}   {step:8.3f}   {trig:12.9f}   {linear:12.9f}")
    heat()


if __name__ == "__main__":
    main()
