"""Ideal shear-horizontal mode cutoff in a uniform, traction-free elastic plate.

All input values are exact numbers (int, Fraction, or decimal/rational text).
Use total thickness (m), hertz, and squared shear speed (m²/s²).
This does not predict source coupling, attenuation, or power.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from math import sqrt


def _exact(value):
    if type(value) not in (int, str, F):
        raise TypeError("expected int, Fraction, or exact numeric text")
    try:
        return F(value)
    except ZeroDivisionError as exc:
        raise ValueError("numeric text must have a nonzero denominator") from exc


def _positive(value):
    value = _exact(value)
    if value <= 0:
        raise ValueError("expected a strictly positive physical input")
    return value


def shear_speed_squared(young_pa, poisson, density_kg_m3):
    """Return G/rho in m²/s² for isotropic linear elastic parameters."""
    young, density, nu = _positive(young_pa), _positive(density_kg_m3), _exact(poisson)
    if not -1 < nu < F(1, 2):
        raise ValueError("Poisson ratio must lie in (-1, 1/2)")
    return young / (2 * (1 + nu) * density)


def torsional_speed_squared(length_m, fundamental_hz):
    """Return squared shear speed (m²/s²) from rod length L (m) and frequency f (Hz).

    Use the first nonzero torsional mode of a uniform, isotropic circular rod
    with both ends free. Dividing Leon & Chen (2019), Eq. (10), by 2 rho (1 + nu)
    gives G/rho = (2 L f)². Apply this to a traction-free plate only if the
    material is the same and its bulk shear speed is nondispersive across
    both frequencies.

    >>> c2 = torsional_speed_squared("0.73660", "2083.02")
    >>> classify_sh_mode("383588.133", "0.004", 1, c2).regime
    'cutoff'
    """
    return (2 * _positive(length_m) * _positive(fundamental_hz)) ** 2


@dataclass(frozen=True)
class SHMode:
    k_over_2pi_squared_per_m2: F

    def __post_init__(self):
        # Validate direct construction as well as classify_sh_mode results.
        q = _exact(self.k_over_2pi_squared_per_m2)
        object.__setattr__(self, "k_over_2pi_squared_per_m2", q)

    @property
    def regime(self):
        q = self.k_over_2pi_squared_per_m2
        return "propagating" if q > 0 else "evanescent" if q < 0 else "cutoff"

    @property
    def wavelength_squared_m2(self):
        q = self.k_over_2pi_squared_per_m2
        return 1 / q if q > 0 else None


def classify_sh_mode(frequency_hz, total_thickness_m, mode, shear_speed_sq_m2_s2):
    """Return signed (k/(2π))²; negative values are not clipped."""
    frequency, d, c2 = map(_positive, (frequency_hz, total_thickness_m, shear_speed_sq_m2_s2))
    if type(mode) is not int or mode < 0:
        raise ValueError("SH mode index must be a nonnegative integer")
    return SHMode(frequency**2 / c2 - F(mode**2, 4) / d**2)


def possible_sh_regimes(frequency_hz, total_thickness_m, mode, shear_speed_sq_bounds):
    """Return all regimes over a closed interval of squared shear speeds.

    Hold frequency and total thickness fixed. For the Leon & Chen rod, vary
    only the torsional frequency by the printed ±0.45 Hz around 2083.02 Hz.
    This is a sensitivity calculation with no assigned confidence level.
    Assume a hypothetical plate of the same material and nondispersive
    bulk shear speed across the two frequencies.

    >>> bounds = [torsional_speed_squared("0.73660", f) for f in ("2082.57", "2083.47")]
    >>> sorted(possible_sh_regimes(383_594, "0.004", 1, bounds))
    ['cutoff', 'evanescent', 'propagating']
    """
    if not isinstance(shear_speed_sq_bounds, (tuple, list)):
        raise TypeError("expected a tuple or list of two squared shear speeds")
    low, high = map(_positive, shear_speed_sq_bounds)
    if low > high:
        raise ValueError("squared shear speed bounds must be nondecreasing")

    regimes = {classify_sh_mode(frequency_hz, total_thickness_m, mode, c2).regime
               for c2 in (low, high)}
    # q decreases continuously with c², so opposite signs bracket a cutoff.
    if regimes == {"propagating", "evanescent"}:
        regimes.add("cutoff")
    return frozenset(regimes)


def main():
    c2 = shear_speed_squared(7_400_000_000, ".33", 1230)
    for f in (15_000, 30_000, 65_000):
        lowest, next_mode = (classify_sh_mode(f, ".004", n, c2) for n in (0, 1))
        print(f"{f} Hz: n=0 {lowest.regime}, λ={1000*sqrt(lowest.wavelength_squared_m2):.3f} mm; n=1 {next_mode.regime}")
    for f in (199_999, 200_000, 200_001):
        print(f"{f} Hz: synthetic n=1 {classify_sh_mode(f, '.004', 1, 1600**2).regime}")


if __name__ == "__main__":
    main()
