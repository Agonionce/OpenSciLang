"""Exact plane-stress von Mises scalar in MPa squared, not a failure criterion."""
from fractions import Fraction


def _stress(value):
    if type(value) not in (int, Fraction):
        raise ValueError("stress components must be exact signed int or Fraction MPa")
    return Fraction(value)


def equivalent_squared_mpa2(kind, first_mpa, second_mpa, shear_mpa=None):
    """Return sigma_vm**2 for one plane-stress tensor, in MPa squared.

    'cartesian' attests signed (sigma_x, sigma_y, tau_xy) in one frame at
    one point and instant. 'principal' attests ordered signed in-plane
    eigenvalues (sigma_1 >= sigma_2), without shear. The tag cannot verify
    physical provenance, units, plane stress, or falsely tagged quantities.
    An in-plane maximum shear magnitude alone does not identify the signed
    Cartesian shear component or either principal stress.
    This computes a scalar invariant, not a material-specific failure check.
    """
    if type(kind) is not str or kind not in ("cartesian", "principal"):
        raise ValueError("kind must be cartesian or principal")
    x, y = _stress(first_mpa), _stress(second_mpa)
    if kind == "principal":
        if shear_mpa is not None or x < y:
            raise ValueError("expected ordered in-plane principal pair and no shear")
        t = Fraction(0)
    else:
        t = _stress(shear_mpa)
    return x*x - x*y + y*y + 3*t*t
