"""Exact geometric compliance of a simply supported Euler-Bernoulli beam.

For small deflections, constant EI and symmetric transverse loading, the
deflection magnitude is F*C/(E*I), with F the total force. Use one length
unit throughout. Each coefficient C has units of length cubed.

Example from doi:10.3390/ma17184636, Eqs. (3), (8)-(10). For symmetric
rim contact, convert a synthetic baseline-corrected edge displacement to
midspan using the four-point shape in the linear initial unloading regime.

>>> c = coefficients("8.8", "3.4")  # mm
>>> edge_reading = Fraction(1404, 10**6)  # mm
>>> center = edge_reading * c.four / c.edge
>>> center
Fraction(1693, 1000000)
>>> c.three / c.four, c.distributed / c.four
(Fraction(170368, 137133), Fraction(635521, 548532))

At fixed force and section, comparing models with a common deflection
cannot detect a mistaken use of the edge reading in place of midspan.
Every inferred modulus would be scaled by the same factor.

>>> center / edge_reading
Fraction(1693, 1404)
>>> all((k / edge_reading) / (c.four / edge_reading) ==
...     (k / center) / (c.four / center) for k in (c.three, c.distributed))
True
"""

import re
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Coefficients:
    """Midspan coefficients for three loads and the four-point rim coefficient."""

    three: Fraction
    four: Fraction
    distributed: Fraction
    edge: Fraction


def _length(value: int | Fraction | str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, Fraction, str)):
        raise TypeError("expected an integer, Fraction or exact length text")
    if isinstance(value, str):
        value = value.strip()
        if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+|[0-9]+/[0-9]+)", value):
            raise ValueError("expected fixed-point or rational length text")
    try:
        return Fraction(value)
    except ZeroDivisionError as exc:
        raise ValueError("length denominator must be nonzero") from exc


def coefficients(
    span: int | Fraction | str, contact_width: int | Fraction | str
) -> Coefficients:
    """Return geometry factors for support span L and centered width p.

    Three-point loading acts at midspan. Four-point loading splits the
    force equally between the two ends of the contact interval. Distributed
    loading spreads it uniformly over that interval. Edge is measured at
    the nearer loading point under four-point loading only.

    Require 0 <= p < L. At zero width all cases reduce to a center load.
    Accept integers, Fractions and fixed-point or rational strings only.
    """
    length = _length(span)
    width = _length(contact_width)
    if not 0 <= width < length:
        raise ValueError("require 0 <= contact_width < span")

    a = (length - width) / 2  # support to nearest loading point
    three = length**3 / 48
    # Average the four-point response over separations from 0 to width.
    distributed = three - width**2 * (4 * length - width) / 384
    return Coefficients(
        three=three,
        four=a * (3 * length**2 - 4 * a**2) / 48,
        distributed=distributed,
        edge=a**2 * (3 * length - 4 * a) / 12,
    )
