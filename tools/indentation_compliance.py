"""Exact Eq. (6) compliance mixture; no indentation-curve fitting.

Pass integers, exact text, or Fraction. Moduli are GPa, compliances GPa^-1.
A returned None means every admissible value is consistent; inconsistent
observations or inputs outside the contract raise ValueError.
"""
from fractions import Fraction as F


def _exact(x):
    if type(x) not in (int, str, F):
        raise TypeError("provide exact integer, text or Fraction")
    return F(x)


def _positive(x):
    x = _exact(x)
    if x <= 0:
        raise ValueError("expected a positive modulus or compliance")
    return x


def _weight(x):
    x = _exact(x)
    if not 0 <= x <= 1:
        raise ValueError("substrate weight must lie in [0, 1]")
    return x


def compliance_per_gpa(modulus_gpa, poisson):
    e, nu = _positive(modulus_gpa), _exact(poisson)
    if not -1 < nu < F(1, 2):
        raise ValueError("isotropic elastic Poisson ratio outside (-1, .5)")
    return (1 - nu * nu) / e


def mixed_compliance_per_gpa(film, substrate, weight):
    film, substrate, weight = _positive(film), _positive(substrate), _weight(weight)
    return (1 - weight) * film + weight * substrate


def material_compliance_per_gpa(reduced_modulus_gpa, tip_compliance):
    """Remove the indenter contribution; result is not film-only."""
    return _positive(1 / _positive(reduced_modulus_gpa) - _positive(tip_compliance))


def film_compliance_per_gpa(mixed, substrate, weight):
    mixed, substrate, weight = _positive(mixed), _positive(substrate), _weight(weight)
    if weight == 1:
        if mixed == substrate:
            return None
        raise ValueError("pure substrate is inconsistent with the observation")
    return _positive((mixed - weight * substrate) / (1 - weight))


def substrate_weight(mixed, film, substrate):
    mixed, film, substrate = _positive(mixed), _positive(film), _positive(substrate)
    if film == substrate:
        if mixed == film:
            return None
        raise ValueError("equal endpoint compliances cannot match the observation")
    return _weight((mixed - film) / (substrate - film))


def feasible_substrate_weight_interval(mixed, substrate):
    """Exact feasible (lower, upper, upper-inclusive), with a closed lower end."""
    mixed, substrate = _positive(mixed), _positive(substrate)
    if mixed < substrate:
        return F(0), mixed / substrate, False
    return F(0), F(1), mixed == substrate


def film_compliance_bounds_per_gpa(mixed_lo, mixed_hi, substrate, weight):
    """Conditional propagation with exactly known substrate and weight.

    Return None if weight=1 and the interval contains the substrate. If
    weight<1 require the whole input interval to imply strictly positive
    film compliance, rather than silently clipping inconsistent values.
    """
    lo, hi = _positive(mixed_lo), _positive(mixed_hi)
    substrate, weight = _positive(substrate), _weight(weight)
    if lo > hi:
        raise ValueError("inverted compliance interval")
    if weight == 1:
        if lo <= substrate <= hi:
            return None
        raise ValueError("pure substrate is outside the measurement interval")
    return (film_compliance_per_gpa(lo, substrate, weight),
            film_compliance_per_gpa(hi, substrate, weight))


def main():
    al, cu = (compliance_per_gpa(e, ".3") for e in ("70.4", 130))
    pi = compliance_per_gpa("3.61", ".3")
    tip = compliance_per_gpa(1140, ".07")
    x = F(1, 4)
    m = mixed_compliance_per_gpa(al, pi, x)
    er = 1 / (tip + m)
    x_cu = substrate_weight(m, cu, pi)
    recovered = F(91, 100) / film_compliance_per_gpa(material_compliance_per_gpa(er, tip), pi, x)
    print(f"Synthetic Al/PI: Er={float(er):.11f} GPa; known-X film E={recovered} GPa")
    print(f"Synthetic Cu/PI with same Er: X={float(x_cu):.14f}")


if __name__ == "__main__":
    main()
