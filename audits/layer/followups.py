"""Spot checks of two exploratory responses. Standard library, no answer execution."""
from math import cos, exp, hypot, log, pi, sqrt


def straight():
    """North. Independently integrate travel time along the smooth transition."""
    length, c0, amplitude, impedance, frequency = 200., 2000., 1e-9, 4e6, 20000.
    n = 4096
    times = [length/(n*c0*(1.5-0.5*cos(pi*(i+0.5)/n))) for i in range(n)]
    travel = sum(times)
    expected = length/(c0*sqrt(2))
    if abs(travel-expected) > 1e-12:
        raise ArithmeticError("Check the transit time")
    # At both ends h' vanishes. Compare right-going endpoint fluxes only.
    local = impedance*(2*pi*frequency*amplitude)**2/2
    product = local/4
    return travel, local, product


def curved(step, oblique=True):
    """South. Take one-sided spatial differences inside the specified layer.

    For the repaired phase law the longitudinal term cancels identically.
    T is static and independent of x. Its transverse transport term is
    |s| c T_y dT/dy. Compare a second-order stencil to the proposed residual.
    """
    length, c0, amplitude = 1e4, 1e3, 1e-6
    if not 0 < step <= length/2:
        raise ValueError("Stencil must remain inside the layer")
    beta, q = log(2)/length, 1/(4*c0) if oblique else 0

    def tangent(y):
        horizontal = q*c0*exp(beta*y)
        return horizontal, sqrt(1-horizontal**2)

    end, near, far = (tangent(length-j*step) for j in range(3))
    dx, dy = ((3*x-4*y+z)/(2*step) for x, y, z in zip(end, near, far))
    numeric = (amplitude/2)*(2*c0)*end[1]*hypot(dx, dy)
    expected = amplitude*c0*beta*end[0]
    return numeric, expected


if __name__ == "__main__":
    travel, local, product = straight()
    print(f"North. Time {travel:.12f} s. Exit fluxes {local:.9f}, {product:.9f} W/m^2")
    for h in (100, 10, 1):
        approx, exact = curved(h)
        print(f"South. Step {h} m. Residual {approx:.10e} m/s. Absolute error {abs(approx-exact):.3e}")
    print("Normal incidence (m/s)", curved(1, oblique=False))
