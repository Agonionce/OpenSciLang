"""Exact bracket for Peng et al. Processes 13(11), 3527, §2.1 Eqs. (6)–(8).

Horizontal constant full gap; open 2-D slit, quasi-steady fully developed
viscous flow, fixed wetting angle, no inertia. No real-world error bound.
"""
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, kw_only=True)
class _Assumptions:
    horizontal_constant_gap: bool
    steady_viscous: bool
    fixed_contact_angle: bool


@dataclass(frozen=True)
class SlitState(_Assumptions):
    H_m: int | Fraction
    L_m: int | Fraction
    sigma_N_per_m: int | Fraction
    cos_theta: int | Fraction
    mu_w_Pa_s: int | Fraction
    mu_n_Pa_s: int | Fraction
    t_s: int | Fraction

    def __post_init__(self):
        if not all(x is True for x in (self.horizontal_constant_gap,
                                       self.steady_viscous, self.fixed_contact_angle)):
            raise ValueError("all model assumptions must be explicitly attested")
        fields = ("H_m", "L_m", "sigma_N_per_m", "cos_theta",
                  "mu_w_Pa_s", "mu_n_Pa_s", "t_s")
        for name in fields:
            value = getattr(self, name)
            if type(value) not in (int, Fraction):
                raise ValueError(f"{name} must be an exact int or Fraction")
            object.__setattr__(self, name, Fraction(value))
        if min(self.H_m, self.L_m, self.sigma_N_per_m,
               self.mu_w_Pa_s, self.mu_n_Pa_s) <= 0:
            raise ValueError("positive gap, length, tension and viscosities required")
        if not 0 < self.cos_theta <= 1 or self.t_s < 0:
            raise ValueError("require 0 < cos(theta) <= 1 and a nonnegative time")


@dataclass(frozen=True)
class Bracket:
    x_lo: Fraction
    x_hi: Fraction
    length_lo_m: Fraction
    length_hi_m: Fraction
    tau: Fraction
    lambda_: Fraction
    tau_fill: Fraction


def front_bracket(state: SlitState, *, bits: int = 32) -> Bracket:
    """Bound x=l/L using exact rational arithmetic, with width <= 2**-bits."""
    if type(state) is not SlitState or type(bits) is not int or not 1 <= bits <= 256:
        raise ValueError("expected a validated SlitState and 1 <= bits <= 256")
    lam = state.mu_w_Pa_s / state.mu_n_Pa_s
    tau = (state.sigma_N_per_m * state.H_m * state.cos_theta * state.t_s
           / (6 * state.mu_n_Pa_s * state.L_m**2))
    fill = (1 + lam) / 2
    if tau > fill:
        raise ValueError("time beyond fill; straight-slit model stops at x=1")
    lo, hi = Fraction(0), Fraction(1)
    if tau == 0:
        hi = lo
    elif tau == fill:
        lo = hi
    elif lam == 1:
        lo = hi = tau
    else:
        for _ in range(bits):
            mid = (lo + hi) / 2
            mapped = mid * (1 - mid/2) + lam * mid**2/2
            if mapped == tau:
                lo = hi = mid
                break
            if mapped < tau:
                lo = mid
            else:
                hi = mid
    return Bracket(lo, hi, lo * state.L_m, hi * state.L_m, tau, lam, fill)


if __name__ == "__main__":
    state = SlitState(Fraction(1,1000), Fraction(1,10), Fraction(3,50), Fraction(1,2),
                      Fraction(3,1000), Fraction(1,1000), Fraction(1,2),
                      horizontal_constant_gap=True, steady_viscous=True, fixed_contact_angle=True)
    print(front_bracket(state, bits=8))
