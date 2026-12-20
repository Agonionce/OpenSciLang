"""One lossless graded bar. Dimensionless length, left E and left density are one.
Time dependence exp(+i omega t). Transmission is measured at the right join.
"""
from math import cos, exp, expm1, isclose, isfinite, log, pi, sin


_AMPLITUDE_PROTOCOL = "openscilang.layer.bar.amplitudes.v1"
if "_UNSET" not in globals():
    _UNSET = object()


def _require_bool(flag):
    if not isinstance(flag, bool):
        raise TypeError("Require a bool for constant_impedance")
    return flag


def _impedance_from_ratio(ratio):
    """Validate ratio and return (float(ratio), float(ratio)**2) as finite positive floats."""
    if isinstance(ratio, bool):
        raise ValueError("Require a finite positive ratio")
    try:
        if not (isfinite(ratio) and ratio > 0):
            raise ValueError("Require a finite positive ratio")
        ratio_value = float(ratio)
        impedance = ratio_value**2
    except OverflowError as exc:
        raise ValueError("Require a ratio whose squared impedance is finite and positive") from exc
    if not (isfinite(impedance) and impedance > 0):
        raise ValueError("Require a ratio whose squared impedance is finite and positive")
    return ratio_value, impedance


class BarAmplitudes(tuple):
    """2-tuple of ``(R, T)`` displacement amplitudes with right-lead impedance metadata.

    Behaves as a 2-tuple ``(reflection, transmission)`` for unpacking, indexing,
    equality, and hashing. Attribute assignment and deletion (e.g. ``a.ratio = ...``)
    are blocked via ``__setattr__`` and ``__delattr__``; as a Python ``tuple``
    subclass, metadata is stored in the instance dict, so direct ``vars(a)`` mutation
    is not prevented. Because ``tuple`` equality and hashing ignore impedance
    metadata, two instances with identical ``(R, T)`` but different impedance ratios
    compare equal and share a hash; do not rely on bare instances as cache keys when
    impedance metadata matters. Converting to a plain ``tuple(amplitudes)``—or
    calling ``BarAmplitudes(iterable)`` with a single 2-element iterable, as used by
    ``dataclasses.asdict()`` and ``dataclasses.astuple()``—returns a plain 2-tuple
    without metadata, so ``power(tuple(amplitudes))`` falls back to ``ratio=2.0``.
    """

    def __new__(cls, reflection, transmission=_UNSET, *, ratio=_UNSET, constant_impedance=_UNSET):
        if transmission is _UNSET:
            if ratio is not _UNSET or constant_impedance is not _UNSET:
                raise TypeError(
                    "BarAmplitudes() missing required positional argument: 'transmission'"
                )
            if isinstance(reflection, (str, bytes, bytearray)):
                raise TypeError(
                    "BarAmplitudes single-iterable conversion requires a 2-item non-string iterable"
                )
            it = iter(reflection)
            items = []
            for item in it:
                items.append(item)
                if len(items) > 2:
                    raise ValueError(
                        "BarAmplitudes single-iterable conversion requires exactly 2 items"
                    )
            if len(items) != 2:
                raise ValueError(
                    f"BarAmplitudes single-iterable conversion requires exactly 2 items, got {len(items)}"
                )
            return tuple(items)
        ratio_value, _ = _impedance_from_ratio(2.0 if ratio is _UNSET else ratio)
        const_impedance = _require_bool(False if constant_impedance is _UNSET else constant_impedance)
        obj = super().__new__(cls, (reflection, transmission))
        object.__setattr__(obj, "_ratio", ratio_value)
        object.__setattr__(obj, "_constant_impedance", const_impedance)
        return obj

    @property
    def _bar_amplitudes_protocol(self):
        return _AMPLITUDE_PROTOCOL

    @property
    def reflection(self):
        return self[0]

    @property
    def transmission(self):
        return self[1]

    @property
    def ratio(self):
        return self._ratio

    @property
    def constant_impedance(self):
        return self._constant_impedance

    @property
    def right_impedance_ratio(self):
        _, squared = _impedance_from_ratio(self._ratio)
        const_impedance = _require_bool(self._constant_impedance)
        return 1.0 if const_impedance else squared

    def __reduce_ex__(self, protocol):
        return (
            _rebuild_bar_amplitudes,
            (self[0], self[1], self._ratio, self._constant_impedance),
        )

    def __setattr__(self, name, value):
        raise AttributeError(f"{type(self).__name__} is immutable")

    def __delattr__(self, name):
        raise AttributeError(f"{type(self).__name__} is immutable")


def _rebuild_bar_amplitudes(reflection, transmission, ratio, constant_impedance):
    return BarAmplitudes(
        reflection,
        transmission,
        ratio=ratio,
        constant_impedance=constant_impedance,
    )


def _extract_impedance_ratio(amplitudes):
    """Return validated right-lead impedance ratio for metadata-carrying amplitudes, or None."""
    is_tagged = (
        isinstance(amplitudes, BarAmplitudes)
        or (
            isinstance(amplitudes, tuple)
            and len(amplitudes) == 2
            and getattr(amplitudes, "_bar_amplitudes_protocol", None) == _AMPLITUDE_PROTOCOL
        )
    )
    if not is_tagged:
        return None
    try:
        ratio = amplitudes.ratio
        const_impedance = amplitudes.constant_impedance
    except AttributeError as exc:
        raise ValueError("Incomplete amplitude impedance metadata") from exc
    if not isinstance(const_impedance, bool):
        raise ValueError("Corrupt amplitude metadata: constant_impedance must be a bool")
    try:
        _, squared = _impedance_from_ratio(ratio)
    except TypeError as exc:
        raise ValueError("Corrupt amplitude metadata: ratio must be a finite positive real") from exc
    expected = 1.0 if const_impedance else squared
    try:
        reported = amplitudes.right_impedance_ratio
    except (AttributeError, TypeError) as exc:
        raise ValueError("Incomplete or corrupt amplitude impedance metadata") from exc
    if isinstance(reported, bool):
        raise ValueError("Corrupt amplitude metadata: right_impedance_ratio must be finite and positive")
    try:
        if not (isfinite(reported) and reported > 0):
            raise ValueError("Corrupt amplitude metadata: right_impedance_ratio must be finite and positive")
        reported_value = float(reported)
    except (TypeError, OverflowError) as exc:
        raise ValueError("Corrupt amplitude metadata: right_impedance_ratio must be finite and positive") from exc
    if not isclose(reported_value, expected, rel_tol=1e-15, abs_tol=0.0):
        raise ValueError(
            f"Inconsistent amplitude metadata: right_impedance_ratio {reported_value} "
            f"does not match expected {expected}"
        )
    return expected


def parameters(omega, ratio):
    """Bounds for this numerical demo only, independent of the analytic result."""
    if (
        isinstance(omega, bool)
        or isinstance(ratio, bool)
        or not (1e-6 <= omega <= 10000 and 0.25 <= ratio <= 4 and isfinite(omega) and isfinite(ratio))
    ):
        raise ValueError("Require 1e-6 <= omega <= 10000 and 0.25 <= ratio <= 4")
    return log(ratio)


def closed_form(omega, ratio=2.0):
    """Return complex displacement amplitudes R and T for E=ratio**x, rho=E**3."""
    a = parameters(omega, ratio)
    if a == 0:
        return BarAmplitudes(0j, complex(cos(omega), -sin(omega)), ratio=ratio)
    b = a / ratio
    theta = omega * (expm1(a) / a)
    c, s = cos(theta), sin(theta)
    # cos(theta) - sinc(theta) suffers cancellation near zero.
    delta = c - s / theta if abs(theta) > 1e-3 else theta**2 * (-1/3 + theta**2 / 30)
    f = complex((a-b)*delta, (a+b)*s)
    d = complex(f.real - 2*omega*s, 2*omega*c + (a-b)*s)
    return BarAmplitudes(-f/d, (2j*omega/d)/ratio, ratio=ratio)


def integrate(omega, ratio=2.0, steps=65536, *, constant_impedance=False):
    """Independent classical RK4 on displacement u and h = stress / (-i omega).

    Initialize the outgoing wave on the right, march left through the original
    variable-coefficient bar, then normalize by the incident amplitude.
    """
    a = parameters(omega, ratio)
    const_impedance = _require_bool(constant_impedance)
    if type(steps) is not int or not (1 <= steps <= 2**22):
        raise ValueError("Use a positive integer step count up to 2**22")
    if omega * max(1, ratio if not const_impedance else 1/ratio) / steps > 0.25:
        raise ValueError("Refine the integration grid for this frequency")

    # Control: rho=1/E preserves E and its kinks but sets impedance to one.
    exponent = -1 if const_impedance else 3
    u, h = 1+0j, complex(1 if const_impedance else ratio**2)
    scale = 1j * omega / steps  # negative dx
    for i in range(steps, 0, -1):
        left = exp(a*(i-1)/steps)
        mid = exp(a*(i-0.5)/steps)
        right = exp(a*i/steps)
        k1, l1 = scale*h/right, scale*right**exponent*u
        k2, l2 = scale*(h+l1/2)/mid, scale*mid**exponent*(u+k1/2)
        k3, l3 = scale*(h+l2/2)/mid, scale*mid**exponent*(u+k2/2)
        k4, l4 = scale*(h+l3)/left, scale*left**exponent*(u+k3)
        u += (k1 + 2*k2 + 2*k3 + k4)/6
        h += (l1 + 2*l2 + 2*l3 + l4)/6
    incident, returning = (u+h)/2, (u-h)/2
    return BarAmplitudes(
        returning/incident,
        1/incident,
        ratio=ratio,
        constant_impedance=const_impedance,
    )


def power(amplitudes, ratio=None):
    """Reflected and transmitted fractions of incident mean power.

    For metadata-carrying ``BarAmplitudes`` (including instances produced before a
    module reload or cell re-execution), uses the carried right-lead impedance ratio
    (``1.0`` for constant-impedance controls, ``ratio**2`` for graded bars). An
    explicit ``ratio`` specifies the right-lead impedance via ``ratio**2``: for
    plain tuples it overrides the legacy default ``ratio=2.0`` (impedance ratio 4),
    while for ``BarAmplitudes`` it is validated against the carried impedance ratio
    and raises ``ValueError`` on conflict. Converting to ``tuple(amplitudes)`` drops
    metadata and therefore falls back to ``ratio=2.0`` unless ``ratio`` is passed.
    """
    r, t = amplitudes
    requested = None if ratio is None else _impedance_from_ratio(ratio)[1]
    carried = _extract_impedance_ratio(amplitudes)
    if carried is not None:
        impedance_ratio = carried
        if requested is not None and not isclose(requested, impedance_ratio, rel_tol=1e-15, abs_tol=0.0):
            raise ValueError(
                f"Conflicting ratio {ratio}: amplitudes carry right impedance ratio {impedance_ratio}"
            )
    else:
        impedance_ratio = 4.0 if requested is None else requested
    return abs(r)**2, impedance_ratio*abs(t)**2


if __name__ == "__main__":
    frequency = 200*pi
    exact = closed_form(frequency)
    print("R, T", exact)
    print("power fractions", power(exact))
    print("steps        abs(err R)     abs(err T)    abs(err power)")
    for n in (16384, 32768, 65536, 131072):
        approx = integrate(frequency, steps=n)
        errors = [abs(x-y) for x, y in zip(exact, approx)]
        print(f"{n:6d}    {errors[0]:.6e}   {errors[1]:.6e}   "
              f"{abs(power(approx)[0] - power(exact)[0]):.6e}")
