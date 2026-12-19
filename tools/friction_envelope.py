"""Free spring oscillator: averaged envelope vs. first sliding velocity zero.

SI inputs: mass kg, stiffness N/m, viscous coefficient N s/m, kinetic
Coulomb force N, initial displacement m and time s. No drive, quadratic
term, static-friction model, or repeated exact sliding trajectory.
"""
from dataclasses import dataclass
from math import exp, expm1, isfinite, log1p, pi, sqrt


def number(name, value, *, zero=False):
    if type(value) not in (int,float):
        raise TypeError(f"{name} must be a real int/float in SI")
    if zero and value==0:
        return 0.0
    if not 1e-15<=value<=1e12 or not isfinite(value):
        raise ValueError(f"{name} outside supported SI magnitude [1e-15,1e12]")
    return float(value)


@dataclass(frozen=True)
class FreeOscillator:
    mass_kg: float
    stiffness_n_m: float
    viscous_n_s_m: float
    kinetic_coulomb_n: float
    initial_displacement_m: float

    def values(self):
        return (number("mass",self.mass_kg),number("stiffness",self.stiffness_n_m),
                number("viscous damping",self.viscous_n_s_m,zero=True),
                number("kinetic Coulomb force",self.kinetic_coulomb_n,zero=True),
                number("initial positive displacement",self.initial_displacement_m))

    def averaged_rates(self):
        m,k,c,f,x0=self.values()
        w0=sqrt(k/m)
        lam=c/(m*w0)
        mu=f/(k*x0)
        if lam>0.5 or mu>0.05:
            raise ValueError("outside selected gentle-friction envelope domain")
        return x0,c/(2*m),2*f/(pi*m*w0)


def envelope_zero_s(model):
    """Analytic zero of the averaged model, or None if no finite zero."""
    x0,a,b=model.averaged_rates()
    if b==0:
        return None
    if a==0:
        return x0/b
    r=a*x0/b
    return (x0/b)*(log1p(r)/r)


def envelope_m(model,time_s):
    """Nonnegative averaged envelope; reject times strictly after its zero."""
    x0,a,b=model.averaged_rates()
    if type(time_s) not in (int,float) or time_s<0 or time_s>1e100 or not isfinite(time_s):
        raise ValueError("expected finite nonnegative time in seconds, <=1e100")
    t=float(time_s)
    zero=envelope_zero_s(model)
    if zero is not None:
        if t>zero:
            raise ValueError("averaged model ends at its zero; no stick model")
        if t==zero:
            return 0.0
    if zero is not None and t>=zero/2:
        # Use time remaining even in the pure Coulomb limit. Near the
        # returned zero, b*t can round to x0 one float too early.
        remaining=zero-t
        z_remaining=a*remaining
        return b*remaining*(expm1(z_remaining)/z_remaining if z_remaining else 1.)
    if a==0:
        return max(0.,x0-b*t)
    z=a*t
    if z==0:
        return x0
    # Avoid subtracting two terms of order b/a when the viscous rate is small.
    return max(0., x0*exp(-z)-b*t*(-expm1(-z)/z))


def first_sliding_turn(model, *, initially_left_sliding):
    """Exact formula for the first velocity zero on a left-sliding branch.

    The caller supplies the initial-release/sliding assumption; at t=0 the
    mass is at positive displacement and at rest. Return (time s, signed x m).
    The result is not generally an extremum of |x| and says nothing about stick.
    """
    m,k,c,f,x0=model.values()
    if initially_left_sliding is not True or f>=k*x0:
        raise ValueError("initial left slide not established or restoring force too small")
    w0=sqrt(k/m)
    a=c/(2*m)
    if a>=w0:
        raise ValueError("finite underdamped first-turn oracle required")
    w=w0*sqrt((1-a/w0)*(1+a/w0))
    t=pi/w
    xc=f/k
    return t,xc-(x0-xc)*exp(-a*t)


def coulomb_envelope_zero_over_pi(p,q):
    """Pure-Coulomb normalized zero tau/pi, where 0 < mu=p/q <= 0.05."""
    if (type(p) is not int or type(q) is not int or
        not (0<p<=10**6 and 0<q<=10**6 and 20*p<=q)):
        raise ValueError("outside normalized fixed-rational pure-Coulomb interface")
    return q,2*p


def main():
    model=FreeOscillator(1,1,.1,.005,1)
    t,x=first_sliding_turn(model,initially_left_sliding=True)
    print(f"first left-sliding zero: t={t:.12f} s, signed x={x:.12f} m")
    print(f"averaged envelope at that time: {envelope_m(model,t):.12f} m")
    print(f"averaged zero (not physical stick time): {envelope_zero_s(model):.12f} s")


if __name__=="__main__":
    main()
