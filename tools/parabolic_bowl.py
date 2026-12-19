"""Analytic phase snapshots for Fluids 5(3),149 §3.2, not a time solver."""
from dataclasses import dataclass
from fractions import Fraction


def _fraction(value):
    if type(value) not in (int, Fraction):
        raise ValueError("expected exact int or Fraction")
    return Fraction(value)


@dataclass(frozen=True)
class BowlState:
    a_m: int | Fraction
    d0_m: int | Fraction
    r0_m: int | Fraction
    g_m_s2: int | Fraction

    def __post_init__(self):
        for field in ("a_m", "d0_m", "r0_m", "g_m_s2"):
            value = _fraction(getattr(self, field))
            if value <= 0:
                raise ValueError(f"{field} must be positive")
            object.__setattr__(self, field, value)


@dataclass(frozen=True)
class BowlSnapshot:
    center_depth_m: Fraction
    wet_radius_squared_m2: Fraction
    volume_over_pi_m3: Fraction
    omega_squared_rad2_s2: Fraction

    def __post_init__(self):
        for field in ("center_depth_m", "wet_radius_squared_m2",
                      "volume_over_pi_m3", "omega_squared_rad2_s2"):
            value = _fraction(getattr(self, field))
            if value <= 0:
                raise ValueError(f"{field} must be positive")
            object.__setattr__(self, field, value)
        if self.center_depth_m * self.wet_radius_squared_m2 != 2 * self.volume_over_pi_m3:
            raise ValueError("inconsistent depth, wet radius and volume")


def snapshot(state: BowlState, *, phase_cos, domain_radius_squared_m2=None) -> BowlSnapshot:
    """Optional radius² covers this phase, not automatically the full cycle."""
    if type(state) is not BowlState:
        raise ValueError("expected a validated BowlState")
    c = _fraction(phase_cos)
    if not -1 <= c <= 1:
        raise ValueError("phase cosine must lie in [-1,1]")
    a2 = state.a_m**2
    q2 = state.r0_m**2/a2
    q4 = q2**2
    S = ((1-c)+q4*(1+c))/(2*q2)
    radius2 = a2*S
    if domain_radius_squared_m2 is not None:
        cover2 = _fraction(domain_radius_squared_m2)
        if cover2 <= 0 or cover2 < radius2:
            raise ValueError("supplied centered disk cannot contain the wet region")
    return BowlSnapshot(state.d0_m/S,radius2,state.d0_m*a2/2,
                        8*state.g_m_s2*state.d0_m/a2)


def depth_at_radius_squared(frame: BowlSnapshot, radius_squared_m2):
    """Water depth in metres, zero at and outside the shoreline."""
    if type(frame) is not BowlSnapshot:
        raise ValueError("expected an analytic BowlSnapshot")
    r2 = _fraction(radius_squared_m2)
    if r2 < 0:
        raise ValueError("squared radius must be nonnegative")
    return max(Fraction(0),frame.center_depth_m*(1-r2/frame.wet_radius_squared_m2))


if __name__ == "__main__":
    from math import sqrt, tau

    state = BowlState(2500,1,2000,Fraction("9.81"))
    first = snapshot(state,phase_cos=1)
    half = snapshot(state,phase_cos=-1)
    print("initial", first)
    print("half cycle", half)
    print("period seconds, nominal Eq27 vs rounded omega:",
          tau/sqrt(first.omega_squared_rad2_s2), tau/.0035)
