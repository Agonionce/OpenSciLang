"""Scoped thermal response test (TRT) arithmetic, not a borehole design tool.

All input fields are SI. Power samples are equally spaced, synchronized
measurements; fit samples may be irregular and are unweighted observations.
"""
from decimal import Decimal, localcontext
from fractions import Fraction as F

PI = Decimal("3.1415926535897932384626433832795028841971693993751")


def exact(value):
    if type(value) not in (int, str, Decimal, F):
        raise TypeError("expected exact integer, decimal string, Decimal, or Fraction")
    return F(value)


def P_from_samples(samples):
    """Mean W from (elapsed s, Vdot m³/s, cp J/(kg K), rho kg/m³, deltaT K).

    Use samples from a selected power-record window, independent of the fit window. This is not an integral,
    and missing or irregular time stamps are not silently reweighted.
    """
    rows = tuple(tuple(map(exact,row)) for row in samples)
    if len(rows)<2 or any(len(r)!=5 for r in rows):
        raise ValueError("need at least two complete power samples")
    times = [r[0] for r in rows]
    step=times[1]-times[0]
    if times[0]<=0 or step<=0 or any(b-a!=step for a,b in zip(times,times[1:])):
        raise ValueError("positive elapsed time, increasing equal cadence required")
    if any(min(v,c,r)<=0 or d<0 for _,v,c,r,d in rows):
        raise ValueError("invalid heating-run sample")
    result=sum(v*c*r*d for _,v,c,r,d in rows)/len(rows)
    if result<=0:
        raise ValueError("selected window supplied no positive heating")
    return result


def select_log_window(samples, *, t_ref_s, fit_start_s, fit_end_s,
                      radius_m, diffusivity_m2_s):
    """Validate times and the stringent (20 r²/alpha) source cutoff."""
    rows=tuple(tuple(map(exact,row)) for row in samples)
    if any(len(row)!=2 for row in rows):
        raise ValueError("expected time/mean-temperature pairs")
    ref,start,end,r,a=map(exact,(t_ref_s,fit_start_s,fit_end_s,radius_m,diffusivity_m2_s))
    if min(ref,r,a)<=0 or not 0<start<end or start<20*r*r/a:
        raise ValueError("invalid natural-log fit window or too early for the selected cutoff")
    if not rows or rows[0][0]<=0 or any(q[0]<=p[0] for p,q in zip(rows,rows[1:])):
        raise ValueError("strictly increasing positive elapsed seconds required")
    selected=tuple((t/ref,y) for t,y in rows if start<=t<=end)
    if len(selected)<2:
        raise ValueError("at least two observations in fit window required")
    return selected


def dec(f):
    return Decimal(f.numerator)/Decimal(f.denominator)


def log_time_slope(samples, **window):
    """Slope in K per natural-log unit, 50-digit Decimal computation.

    Temperatures must all use the same origin (°C or K); a uniform shift cancels.
    """
    rows=select_log_window(samples,**window)
    with localcontext() as ctx:
        ctx.prec=50
        x=[dec(t).ln() for t,_ in rows]
        y=[dec(v) for _,v in rows]
        n=len(x)
        xm,ym=sum(x)/n,sum(y)/n
        d=sum((a-xm)**2 for a in x)
        if d<=0:
            raise ValueError("no resolvable log-time span")
        k=sum((a-xm)*(b-ym) for a,b in zip(x,y))/d
        if k<=0:
            raise ValueError("non-positive heating slope")
        return k


def four_pi_lambda_from_fluid_power(P_W, H_m, k_K_per_ln):
    """Return exact P/(H k), whose numerical value divided by 4*pi is lambda_eff."""
    p,h,k=map(exact,(P_W,H_m,k_K_per_ln))
    if min(p,h,k)<=0:
        raise ValueError("P, H and the natural-log slope must be positive")
    return p/(h*k)


def scaled_lambda_integer(P_mW, H_mm, k_microK_per_ln):
    """Bounded exact 4*pi*lambda numerator/denominator as in the contract."""
    values=(P_mW,H_mm,k_microK_per_ln)
    if any(type(v) is not int or not 1<=v<=cap
           for v,cap in zip(values,(10**9,10**6,10**9))):
        raise ValueError("outside bounded positive scaled SI interface")
    return 10**6*P_mW,H_mm*k_microK_per_ln


def lambda_decimal(coefficient):
    """Convert a P/(H k) coefficient to an approximation in W/(m K)."""
    with localcontext() as ctx:
        ctx.prec=40
        return dec(exact(coefficient))/(4*PI)


def main():
    coef=four_pi_lambda_from_fluid_power(4000,100,"1.216")
    print(f"BHE6 assuming the nominal 4000 W: {lambda_decimal(coef):.9f} W/(m K)")
    with localcontext() as ctx:
        ctx.prec=40
        q_needed=Decimal(4)*PI*Decimal("1.216")*Decimal("2.701")
    print(f"To obtain the printed 2.701 with the printed slope: {q_needed:.8f} W/m")


if __name__=="__main__":
    main()
