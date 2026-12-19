"""Approximate signed ∫ z df on drive-phase windows; no period classification.

Input samples (timestamp seconds, displacement metres) must cover the
requested interval. The known drive is f0*sin(2*pi*hz*(t-phase_zero)).
Samples at exact drive boundaries are linearly interpolated; the Stieltjes
integral uses trapezoids in z against analytic force increments in newtons.
For a closed loop, physical ∮ f dz is the negative of this signed convention.
The observable is not a cycle classifier or an instrument error estimate.
"""
from bisect import bisect_left, bisect_right
from math import fsum, isfinite, pi, sin


def cycle_integrals(samples, *, phase_zero, drive_hz, amplitude_n, windows):
    """Return one value in J per drive period starting at phase_zero."""
    if (not all(isfinite(x) for x in (phase_zero, drive_hz, amplitude_n))
            or drive_hz <= 0 or amplitude_n <= 0):
        raise ValueError("finite phase reference and positive drive Hz and N required")
    if type(windows) is not int or windows < 1:
        raise ValueError("windows must be a positive integer")
    data = list(samples)
    if len(data) < 2 or any(not isfinite(t) or not isfinite(z) for t, z in data):
        raise ValueError("at least two finite samples required")
    ts, zs = zip(*data)
    if any(a >= b for a, b in zip(ts, ts[1:])):
        raise ValueError("timestamps must increase strictly")
    # Offsets are represented separately when evaluating the analytic force;
    # use the declared drive phase, never a fixed count of raw samples.
    edges = [phase_zero + k / drive_hz for k in range(windows + 1)]
    if (not all(map(isfinite, edges)) or any(a >= b for a,b in zip(edges,edges[1:]))
            or edges[0] < ts[0] or edges[-1] > ts[-1]):
        raise ValueError("windows not resolved or not covered by samples")

    def interpolate(t):
        i = bisect_left(ts, t)
        if ts[i] == t:
            return zs[i]
        proportion = (t - ts[i-1]) / (ts[i] - ts[i-1])
        return (1 - proportion) * zs[i-1] + proportion * zs[i]

    values = []
    for a, b in zip(edges, edges[1:]):
        start, stop = bisect_right(ts, a), bisect_left(ts, b)
        if start == stop:
            raise ValueError("each drive cycle needs an interior sample")
        points = [(interpolate(a), 0.0)]
        points += [(zs[i], amplitude_n * sin(2*pi*drive_hz*(ts[i]-phase_zero)))
                   for i in range(start, stop)]
        points.append((interpolate(b), 0.0))
        values.append(fsum((z1/2 + z2/2)*(f2-f1)
                           for (z1,f1),(z2,f2) in zip(points,points[1:])))
    return values


def fundamental_integral(amplitude_n, cosine_m):
    """Exact continuous ∫ z df for a T-periodic response's cosine coefficient."""
    return pi * amplitude_n * cosine_m


def largest_adjacent_difference(values):
    """Joules; None with <2 windows. A diagnostic, not a period test."""
    values = list(values)
    return max((abs(a-b) for a,b in zip(values,values[1:])), default=None)


if __name__ == "__main__":
    # Synthetic T-periodic signal, SI units. The boundary is off the sample grid.
    fs, hz, f0, t0 = 512, 9, 1.3, .017
    ts = [i/fs for i in range(512)]
    samples = [(t, .002*sin(2*pi*hz*(t-t0)+pi/2)) for t in ts]
    values = cycle_integrals(samples, phase_zero=t0, drive_hz=hz, amplitude_n=f0, windows=2)
    print("signed phase-aligned J:", values)
    print("continuous Eq. 13 J per drive cycle:", fundamental_integral(f0,.002))
    for label, half in (("2T half-sine", sin), ("2T half-cosine", lambda x: sin(x+pi/2))):
        data = [(t,z+.001*half(pi*hz*(t-t0))) for t,z in samples]
        observed = cycle_integrals(data, phase_zero=t0, drive_hz=hz, amplitude_n=f0, windows=2)
        print(label+" synthetic signed J:", observed,
              "adjacent difference J:", largest_adjacent_difference(observed))
    print("Equal window integrals do not determine a response period.")
    start = bisect_left(ts,t0)
    for n in (56,57):
        sub = samples[start:start+n+1]
        wrong = fsum((z1/2+z2/2)*f0*(sin(2*pi*hz*(t2-t0))-sin(2*pi*hz*(t1-t0)))
                     for (t1,z1),(t2,z2) in zip(sub,sub[1:]))
        print(f"wrong fixed {n} intervals: duration={n/fs:.10f} s, approximate {wrong:.10f} J")
