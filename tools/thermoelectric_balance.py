"""Exact ideal-contact thermoelectric generator (Entropy 24, 1812, §3).

Representation: integral kelvin, mV/K, mΩ, mW/K. Inputs describe the
effective module and its actual face temperatures, not external thermal
resistances or unconverted material coefficients. Tags are attestations.
"""
from dataclasses import KW_ONLY, dataclass
from fractions import Fraction


@dataclass(frozen=True)
class IdealContactState:
    Th_K: int
    Tc_K: int
    alpha_mV_per_K: int
    R_mOhm: int
    RL_mOhm: int
    K_mW_per_K: int
    _: KW_ONLY
    temperature_tag: str
    scale_tag: str
    ideal_contact: bool


@dataclass(frozen=True)
class IdealContactBalance:
    I_num: int
    I_den: int
    Qh_num: int
    Qc_num: int
    P_num: int
    W_den: int

    @property
    def current_A(self) -> Fraction:
        return Fraction(self.I_num, self.I_den)

    @property
    def hot_mW(self) -> Fraction:
        return Fraction(self.Qh_num, self.W_den)

    @property
    def cold_mW(self) -> Fraction:
        return Fraction(self.Qc_num, self.W_den)

    @property
    def power_mW(self) -> Fraction:
        return Fraction(self.P_num, self.W_den)

    @property
    def efficiency(self) -> Fraction:
        return Fraction(self.P_num, self.Qh_num)


def _checked(state: IdealContactState) -> tuple[int, int, int, int, int, int]:
    if not isinstance(state, IdealContactState):
        raise TypeError("expected IdealContactState")
    if (state.temperature_tag != "K" or state.scale_tag != "milli-SI"
            or state.ideal_contact is not True):
        raise ValueError("requires absolute kelvin, milli-SI and ideal contact")
    values = (state.Th_K, state.Tc_K, state.alpha_mV_per_K, state.R_mOhm,
              state.RL_mOhm, state.K_mW_per_K)
    if any(type(v) is not int or not 0 <= v <= 1000 for v in values):
        raise ValueError("input outside the exact integer representation")
    th, tc, alpha, r, load, _ = values
    if not 0 < tc < th or min(alpha, r, load) < 1:
        raise ValueError("requires positive forward generating branch")
    return values


def exact_balance(state: IdealContactState) -> IdealContactBalance:
    """Solve the positive steady generator branch exactly (no finite contacts)."""
    th, tc, alpha, r, load, k = _checked(state)
    delta = th - tc
    d = r + load
    a = alpha * delta
    s = 2 * d * d
    # Eq. (6), after eliminating its unsigned subtraction with a=alpha*delta.
    qh = alpha * a * ((th + tc) * r + 2 * th * load) + s * k * delta
    qc = 2 * alpha * a * tc * d + s * k * delta + r * a * a
    p = 2 * a * a * load
    return IdealContactBalance(a, d, qh, qc, p, s)


def maximum_power_gap_mW(state: IdealContactState) -> Fraction:
    """Return matched-load P minus current P, with the same fixed faces.

    This follows algebraically from Eq. (8); no efficiency optimization and
    no claim for finite-contact systems whose face temperatures depend on load.
    """
    th, tc, alpha, r, load, _ = _checked(state)
    a = alpha * (th - tc)
    d = r + load
    return Fraction(a * a * (r - load)**2, 4 * r * d * d)
