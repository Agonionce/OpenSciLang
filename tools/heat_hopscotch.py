"""Auditable Eq. (16) and S3 on an insulated, source-free 1-D thermal chain.

Temperatures K, capacities J/K, edge conductances W/K, base step seconds.
These are exact rational algebraic stages, not a general heat solver.
"""
from fractions import Fraction as F

S3 = ((0, F(1,2), F(1,4)), (1,F(1),F(1,2)), (0,F(1),F(1,2)),
      (1,F(1),F(1,2)), (0,F(1,2),F(3,4)))


def rational(x):
    if type(x) not in (int, F):
        raise TypeError("use integers or exact Fraction values in SI")
    return F(x)


def theta_step(temp_k, capacity_j_k, neighbors, step_s, theta):
    """One local explicit update using neighbors' latest available values."""
    ti, cap, dt, a = map(rational, (temp_k,capacity_j_k,step_s,theta))
    pairs = tuple((rational(g),rational(tj)) for g,tj in neighbors)
    if ti < 0 or cap <= 0 or dt <= 0 or not 0 <= a <= 1:
        raise ValueError("invalid local thermal state")
    if any(g <= 0 or tj < 0 for g,tj in pairs):
        raise ValueError("invalid edge or neighbor temperature")
    weight = dt/cap
    r = weight*sum(g for g,_ in pairs)
    w0 = 1-a*r
    if w0 < 0:
        raise ValueError("outside the convex-update subdomain")
    aj = weight*sum(g*tj for g,tj in pairs)
    return (w0*ti+aj)/(1+(1-a)*r)


def stage_trace(temperatures_k, capacities_j_k, edges_w_k, base_step_s):
    """Initial state and snapshots after each of five parity batches.

    Only initial and final states are synchronized, at t and t+2h.
    Omit exterior edge conductances for insulation; there are no heat sources.
    """
    t = tuple(map(rational,temperatures_k))
    c = tuple(map(rational,capacities_j_k))
    g = tuple(map(rational,edges_w_k))
    h = rational(base_step_s)
    if not t or len(c)!=len(t) or len(g)!=len(t)-1:
        raise ValueError("expected n temperatures and capacities, n-1 edges")
    if min(t)<0 or min(c)<=0 or h<=0 or any(x<=0 for x in g):
        raise ValueError("invalid thermal chain")
    trace = [t]
    for parity, dt_scale, theta in S3:
        after = list(t)
        for i in range(parity,len(t),2):
            neighbors = []
            if i:
                neighbors.append((g[i-1],t[i-1]))
            if i+1<len(t):
                neighbors.append((g[i],t[i+1]))
            after[i]=theta_step(t[i],c[i],neighbors,h*dt_scale,theta)
        t=tuple(after)
        trace.append(t)
    return tuple(trace)


def thermal_budget(temperatures_k, capacities_j_k):
    """Reference energy sum C*T in joules; the additive reference is arbitrary."""
    t=tuple(map(rational,temperatures_k))
    c=tuple(map(rational,capacities_j_k))
    if not t or len(t)!=len(c):
        raise ValueError("expected paired non-empty temperatures and capacities")
    if min(t)<0 or min(c)<=0:
        raise ValueError("invalid temperature or heat capacity")
    return sum(ti*ci for ti,ci in zip(t,c))


def shared_edge_exchange(temps_k, caps_j_k, conductance_w_k, step_s):
    """Two-cell reference exchange, not S3; one flux debited and credited."""
    left,right=map(rational,temps_k)
    c1,c2=map(rational,caps_j_k)
    g,dt=map(rational,(conductance_w_k,step_s))
    if min(left,right)<0 or min(c1,c2,g,dt)<=0 or dt*g>min(c1,c2):
        raise ValueError("outside convex shared-edge step")
    dq=dt*g*(right-left)
    return left+dq/c1,right-dq/c2


def main():
    caps=(2,2)
    trace=stage_trace((300,340),caps,(1,),1)
    for i,t in enumerate(trace):
        print(f"{i}: T=({t[0]}, {t[1]}) K")
    print("S3 budget drift:",thermal_budget(trace[-1],caps)-thermal_budget(trace[0],caps),"J")
    print("shared-edge budget:",thermal_budget(shared_edge_exchange(trace[0],caps,1,1),caps),"J")


if __name__ == "__main__":
    main()
