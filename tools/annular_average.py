"""Exact area mean for one axisymmetric, no-slip velocity profile.

Radii are integer µm and signed axial velocities are integer mm/s.
The integral is exact for the piecewise linear interpolant of finite
samples. The center sample fixes u(0) without imposing a zero slope.

>>> bulk_velocity([0, 1, 4], [5, -3, 0], wall_radius=4, phase_ids=[2, 2, 2])
Fraction(-55, 48)
"""

from fractions import Fraction
from typing import Iterable


_LIMIT = 10**6


def _integer(value: int) -> None:
    if type(value) is not int:
        raise TypeError("expected an integer, excluding bool")


def annulus_numerator(r0: int, r1: int, u0: int, u1: int) -> int:
    """Return six times the integral of r*u(r) over one linear segment."""
    for value in (r0, r1, u0, u1):
        _integer(value)
    if not 0 <= r0 < r1 <= _LIMIT:
        raise ValueError("require 0 <= r0 < r1 <= 1000000 µm")
    if max(abs(u0), abs(u1)) > _LIMIT:
        raise ValueError("velocity magnitude exceeds 1000000 mm/s")
    return (r1 - r0) * ((2 * r0 + r1) * u0 + (r0 + 2 * r1) * u1)


def bulk_velocity(
    radii: Iterable[int], velocities: Iterable[int], *, wall_radius: int,
    phase_ids: Iterable[int]
) -> Fraction:
    """Return the signed cross-sectional mean in mm/s at a single phase.

    Give the known pipe radius separately. An interior zero may be a flow
    reversal. The phase IDs must refer to the same cycle and clock.
    """
    _integer(wall_radius)
    r, u, phases = tuple(radii), tuple(velocities), tuple(phase_ids)
    if not (2 <= len(r) == len(u) == len(phases)):
        raise ValueError("provide at least two matching radii, velocities and phases")
    for phase in phases:
        _integer(phase)
        if phase != phases[0]:
            raise ValueError("all samples must share one phase")
    if r[0] != 0 or r[-1] != wall_radius or u[-1] != 0:
        raise ValueError("require the center and a no-slip sample at the specified wall")
    total = sum(
        annulus_numerator(r[i - 1], r[i], u[i - 1], u[i])
        for i in range(1, len(r))
    )
    return Fraction(total, 3 * wall_radius**2)
