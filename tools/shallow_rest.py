"""Exact D2Q9 rest arithmetic for a wet, flat, unforced interior stencil.

DIRECTIONS is this module's geometry order, not the paper's numeric labels.
DIRECTIONS describe the streaming velocity (ex, ey)/e: a value for
(dx, dy) comes from the upstream cell (x-dx*delta_x, y-dy*delta_x).
This is not a boundary handler or a time-marching solver.
"""
from fractions import Fraction

DIRECTIONS = ((0, 0), (1, 0), (0, 1), (-1, 0), (0, -1),
              (1, 1), (-1, 1), (-1, -1), (1, -1))


def equilibrium_rest(h_m: int, e_m_s: int, g_m_s2: int) -> tuple[Fraction, ...]:
    """Nine equilibrium heights in metres in DIRECTIONS order; integer SI inputs."""
    if not all(type(x) is int and 1 <= x <= 1000 for x in (h_m, e_m_s, g_m_s2)):
        raise ValueError("depth, lattice speed and gravity must be SI integers in 1..1000")
    if 5 * g_m_s2 * h_m > 6 * e_m_s**2:
        raise ValueError("rest population would be negative")
    den = 24 * e_m_s**2
    b = g_m_s2 * h_m**2
    return tuple(Fraction(n, den) for n in (den * h_m - 20*b, *(4*b,)*4, *(b,)*4))


def flat_rest_step(incoming_depths, e_m_s, g_m_s2, *, flat, unforced,
                   prior_at_rest, direction_order=DIRECTIONS):
    """Return (depth_m, (qx,qy)_m2_s, (ux,uy)_m_s) after one interior step.

    All three conditions must explicitly be True. They are caller assertions,
    not measured by this module. Wet depths may differ; outputs need not be
    at rest, and this same rest-only API is not a second-step solver.
    """
    if any(x is not True for x in (flat, unforced, prior_at_rest)):
        raise ValueError("caller must attest flat, unforced, prior rest")
    if direction_order != DIRECTIONS:
        raise ValueError("direction order must be DIRECTIONS")
    if len(incoming_depths) != 9:
        raise ValueError("nine upstream depths required")
    arrived = tuple(equilibrium_rest(h, e_m_s, g_m_s2)[i]
                    for i, h in enumerate(incoming_depths))
    h = sum(arrived)
    if h <= 0:
        raise ValueError("non-positive recovered water depth")
    q = tuple(sum(e_m_s * v[k] * f for v, f in zip(DIRECTIONS, arrived))
              for k in (0, 1))
    return h, q, tuple(x/h for x in q)


def main():
    cases = ([1]*9, [1, 2, 1, 1, 1, 1, 1, 1, 1])
    for incoming in cases:
        h, (qx, qy), (ux, uy) = flat_rest_step(
            incoming, 6, 10, flat=True, unforced=True, prior_at_rest=True)
        print(f"h={h} m, q=({qx},{qy}) m^2/s, u=({ux},{uy}) m/s")


if __name__ == "__main__":
    main()
