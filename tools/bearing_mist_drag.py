"""Exact postprocessing of the published homogeneous oil-mist model.

This module cannot simulate bearing flow, compute a surface force, or certify
a bearing. All units are SI except explicitly named input or output scales.
"""
from fractions import Fraction as F


def exact(x):
    if type(x) not in (int,str,F):
        raise TypeError("use an integer, decimal string, or Fraction")
    return F(x)


def fraction01(x):
    x=exact(x)
    if not 0<=x<=1:
        raise ValueError("fraction outside [0,1]")
    return x


def positive(*args):
    values=tuple(map(exact,args))
    if any(v<=0 for v in values):
        raise ValueError("all physical scales must be positive")
    return values


def mixture_density_from_volume(oil_volume_fraction, oil_kg_m3, air_kg_m3):
    """Eq. (1); oil_volume_fraction is a fraction, not a percentage or mass fraction."""
    x=fraction01(oil_volume_fraction)
    ro,ra=positive(oil_kg_m3,air_kg_m3)
    return x*ro+(1-x)*ra


def oil_fraction_from_density(mixture_kg_m3, oil_kg_m3, air_kg_m3):
    """Invert Eq. (1); return (oil volume fraction, oil mass fraction)."""
    rm,ro,ra=positive(mixture_kg_m3,oil_kg_m3,air_kg_m3)
    if ro==ra:
        raise ValueError("equal constituent densities do not identify volume fraction")
    x=fraction01((rm-ra)/(ro-ra))
    return x,x*ro/rm


def dynamic_viscosity_from_cst(rho_kg_m3, nu_cst):
    """cSt (= mm²/s) to Pa·s with density in kg/m³."""
    rho,nu=positive(rho_kg_m3,nu_cst)
    return rho*nu/10**6


def mixture_viscosity_from_mass(oil_mass_fraction, oil_pa_s, air_pa_s):
    """Eq. (2); intentionally distinct from the density volume-fraction API."""
    m=fraction01(oil_mass_fraction)
    uo,ua=positive(oil_pa_s,air_pa_s)
    return 1/(m/uo+(1-m)/ua)


def viscosity_report_is_within_bounds(reported_pa_s, oil_pa_s, air_pa_s):
    """Necessary, not sufficient, for a positive two-component harmonic mixture."""
    u,uo,ua=positive(reported_pa_s,oil_pa_s,air_pa_s)
    return min(uo,ua)<=u<=max(uo,ua)


def mixed_density_ratio(volume_ppm, oil_mg_m3, air_mg_m3):
    """Exact bounded Eq. (1) numerator and denominator for kg/m³."""
    if (any(type(v) is not int for v in (volume_ppm,oil_mg_m3,air_mg_m3)) or
        not (0<=volume_ppm<=10**6 and 1<=oil_mg_m3<=10**9 and 1<=air_mg_m3<=10**9)):
        raise ValueError("outside integer ppm and mg/m³ interface")
    return volume_ppm*oil_mg_m3+(10**6-volume_ppm)*air_mg_m3,10**12


def reynolds_number(mixture_kg_m3, cage_speed_m_s, ball_diameter_m, viscosity_pa_s):
    """Dimensionless Reynolds number formed with cage speed and ball diameter."""
    rho,v,d,mu=positive(mixture_kg_m3,cage_speed_m_s,ball_diameter_m,viscosity_pa_s)
    return rho*v*d/mu


def drag_coefficient(signed_force_n, mixture_kg_m3, cage_speed_m_s, cage_adjusted_section_m2):
    """Signed Eq. (3) using the caller-certified cage-adjusted section in m².

    The caller supplies the physical reference area; this validates only
    positive numeric inputs, not instrument provenance or geometry.
    """
    rho,v,a=positive(mixture_kg_m3,cage_speed_m_s,cage_adjusted_section_m2)
    return 2*exact(signed_force_n)/(rho*v*v*a)


def drag_ratio_at_common_reference(force1_n, area1_m2, force2_n, area2_m2):
    """C_D2/C_D1; only use when both density and cage speed match and F1 != 0."""
    a1,a2=positive(area1_m2,area2_m2)
    f1,f2=map(exact,(force1_n,force2_n))
    if f1==0:
        raise ValueError("undefined ratio against zero drag coefficient")
    return f2*a1/(f1*a2)


def main():
    x,m=oil_fraction_from_density("60.934","843.6","1.092")
    oil=dynamic_viscosity_from_cst("843.6","26.192")
    eff=mixture_viscosity_from_mass(m,oil,".00194")
    print(f"printed densities imply X={float(x):.12f}, Xm={float(m):.12f}")
    print(f"as-printed Eq. (2) inputs give {float(eff):.12f} Pa s; printed result is outside bounds")
    pi=F("3.141592653589793")
    vc=pi*F(".089")*3438/60
    re_printed=reynolds_number("60.934",vc,".021",".00111")
    re_from_components=reynolds_number("60.934",vc,".021",eff)
    print(f"conditional Reynolds numbers: {float(re_printed):.1f} and {float(re_from_components):.1f}")
    rd=drag_ratio_at_common_reference(".235",".000273",".215",".000199")
    print(f"CFD drag coefficient ratio at common reference: {rd} = {float(rd):.9f}")


if __name__=="__main__":
    main()
