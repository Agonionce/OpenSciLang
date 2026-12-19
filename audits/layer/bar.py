"""One lossless graded bar. Dimensionless length, left E and left density are one.
Time dependence exp(+i omega t). Transmission is measured at the right join.
"""
from math import cos, exp, expm1, isfinite, log, pi, sin


def parameters(omega, ratio):
    """Bounds for this numerical demo only, independent of the analytic result."""
    if not (1e-6 <= omega <= 10000 and 0.25 <= ratio <= 4 and isfinite(omega)):
        raise ValueError("Require 1e-6 <= omega <= 10000 and 0.25 <= ratio <= 4")
    return log(ratio)


def closed_form(omega, ratio=2.0):
    """Return complex displacement amplitudes R and T for E=ratio**x, rho=E**3."""
    a = parameters(omega, ratio)
    if a == 0:
        return 0j, complex(cos(omega), -sin(omega))
    b = a / ratio
    theta = omega * (expm1(a) / a)
    c, s = cos(theta), sin(theta)
    # cos(theta) - sinc(theta) suffers cancellation near zero.
    delta = c - s / theta if abs(theta) > 1e-3 else theta**2 * (-1/3 + theta**2 / 30)
    f = complex((a-b)*delta, (a+b)*s)
    d = complex(f.real - 2*omega*s, 2*omega*c + (a-b)*s)
    return -f/d, (2j*omega/d)/ratio


def integrate(omega, ratio=2.0, steps=65536, *, constant_impedance=False):
    """Independent classical RK4 on displacement u and h = stress / (-i omega).

    Initialize the outgoing wave on the right, march left through the original
    variable-coefficient bar, then normalize by the incident amplitude.
    """
    a = parameters(omega, ratio)
    if type(steps) is not int or not (1 <= steps <= 2**22):
        raise ValueError("Use a positive integer step count up to 2**22")
    if omega * max(1, ratio if not constant_impedance else 1/ratio) / steps > 0.25:
        raise ValueError("Refine the integration grid for this frequency")

    # Control: rho=1/E preserves E and its kinks but sets impedance to one.
    exponent = -1 if constant_impedance else 3
    u, h = 1+0j, complex(1 if constant_impedance else ratio**2)
    scale = 1j * omega / steps  # negative dx
    for i in range(steps, 0, -1):
        left = exp(a*(i-1)/steps)
        mid = exp(a*(i-0.5)/steps)
        right = exp(a*i/steps)
        k1, l1 = scale*h/right, scale*right**exponent*u
        k2, l2 = scale*(h+l1/2)/mid, scale*mid**exponent*(u+k1/2)
        k3, l3 = scale*(h+l2/2)/mid, scale*mid**exponent*(u+k2/2)
        k4, l4 = scale*(h+l3)/left, scale*left**exponent*(u+k3)
        u += (k1 + 2*k2 + 2*k3 + k4)/6
        h += (l1 + 2*l2 + 2*l3 + l4)/6
    incident, returning = (u+h)/2, (u-h)/2
    return returning/incident, 1/incident


def power(amplitudes, ratio=2.0):
    """Reflected and transmitted fractions of incident mean power."""
    r, t = amplitudes
    return abs(r)**2, ratio**2*abs(t)**2


if __name__ == "__main__":
    frequency = 200*pi
    exact = closed_form(frequency)
    print("R, T", exact)
    print("power fractions", power(exact))
    print("steps        abs(err R)     abs(err T)    abs(err power)")
    for n in (16384, 32768, 65536, 131072):
        approx = integrate(frequency, steps=n)
        errors = [abs(x-y) for x, y in zip(exact, approx)]
        print(f"{n:6d}    {errors[0]:.6e}   {errors[1]:.6e}   "
              f"{abs(power(approx)[0] - power(exact)[0]):.6e}")
