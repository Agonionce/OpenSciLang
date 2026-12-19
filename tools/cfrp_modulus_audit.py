"""Exact audit of reported CFRP pairs and narrow synthetic chord windows.

Not a standards-conformance tool. Pair by identical specimen/run upstream.
Digit envelopes are publication rounding assumptions, not measurement CIs.
"""
from bisect import bisect_left
from dataclasses import dataclass
from fractions import Fraction
import re


@dataclass(frozen=True)
class PairAudit:
    difference_GPa: Fraction
    lower_GPa: Fraction
    upper_GPa: Fraction
    sign: str
    status: str


@dataclass(frozen=True)
class ChordPair:
    csa_GPa: Fraction
    astm_GPa: Fraction
    csa_window: tuple[Fraction, Fraction]
    astm_window: tuple[Fraction, Fraction]


def _exact(x):
    if type(x) not in (int, Fraction):
        raise ValueError("expected exact int or Fraction")
    return Fraction(x)


def _printed(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", text):
        raise ValueError("expected unsigned fixed decimal text")
    v = Fraction(text)
    if v <= 0:
        raise ValueError("published modulus must be positive")
    return v, Fraction(1, 2*10**len(text.partition(".")[2]))


def audit_pair(csa_text, astm_text, *, tolerance_GPa=5):
    """Return CSA minus ASTM in GPa with a closed last-digit interval."""
    tol = _exact(tolerance_GPa)
    if tol < 0:
        raise ValueError("tolerance cannot be negative")
    c, hc = _printed(csa_text)
    a, ha = _printed(astm_text)
    delta = c-a
    lo, hi = delta-hc-ha, delta+hc+ha
    sign = "positive" if lo > 0 else "negative" if hi < 0 else "indeterminate"
    if lo > tol or hi < -tol:
        status = "outside"
    elif lo >= -tol and hi <= tol:
        status = "within"
    else:
        status = "indeterminate"
    return PairAudit(delta,lo,hi,sign,status)


def _interpolate(xs, ys, target):
    if not xs[0] <= target <= xs[-1]:
        raise ValueError("requested window not covered")
    i = bisect_left(xs, target)
    if xs[i] == target:
        return ys[i]
    return ys[i-1]+(ys[i]-ys[i-1])*(target-xs[i-1])/(xs[i]-xs[i-1])


def chord_pair(samples):
    """Paper-style windows on fixed-area, complete monotone tensile data.

    Supply ordered exact pairs (unitless engineering strain, MPa stress).
    The last sample must represent the rupture/peak stress and strain.
    Plateaus, loops, missing window coverage and extrapolation are excluded.
    """
    data = [(_exact(e), _exact(s)) for e,s in samples]
    if len(data) < 2:
        raise ValueError("at least two points required")
    e, s = zip(*data)
    if min(e[0],s[0]) < 0 or any(x>=y for values in (e,s) for x,y in zip(values,values[1:])):
        raise ValueError("expect nonnegative strictly increasing strain and stress")
    peak, ultimate = s[-1], e[-1]
    csa = (_interpolate(s,e,peak/4), _interpolate(s,e,peak/2))
    astm = (Fraction(1,1000), min(Fraction(6,1000),ultimate/2))
    if astm[1] <= astm[0]:
        raise ValueError("empty ASTM-style window")
    astm_s = [_interpolate(e,s,x) for x in astm]
    GPa = 1000
    return ChordPair((peak/4)/(csa[1]-csa[0])/GPa,
                     (astm_s[1]-astm_s[0])/(astm[1]-astm[0])/GPa,csa,astm)


if __name__ == "__main__":
    print("Published same-specimen pairs, D13 at 25 C (CSA–ASTM, GPa):")
    for c,a in (("111.6","108.3"),("97.6","96.6"),("127.3","121.2"),("72.5","94.1"),("117.1","116.3")):
        print(audit_pair(c,a))
    F=Fraction
    print("Synthetic one-curve semantic counterexample:",chord_pair(
        [(0,0),(F(1,1000),50),(F(1,250),200),(F(3,500),400),(F(7,500),800)]))
