"""Exact arithmetic for the published P235TR1 PRNT numerical specimen only.

The calibrated diameter is internal (bore diameter), not the outer diameter.
The caller identifies the material as P235TR1; the module checks geometry
and crack ratio but does not identify material or validate a specimen.
The sampled area rule is piecewise-linear integration of force against
*plastic* crack-mouth opening. It does not extract plastic opening from
total displacement or reproduce unreleased finite-element data.
"""
from dataclasses import dataclass
from fractions import Fraction as F

TABLE4 = tuple((F(x), F(y)) for x,y in
               ((".40",".971"),(".45",".873"),(".50",".812"),
                (".55",".756"),(".60",".689")))


def exact(x):
    if type(x) not in (int,str,F):
        raise TypeError("expected exact integer, string or Fraction in the specified unit")
    return F(x)


@dataclass(frozen=True)
class Geometry:
    inner_diameter_mm: object
    width_mm: object
    thickness_mm: object
    net_thickness_mm: object
    crack_mm: object

    def dimensions(self):
        d,w,b,bn,a=map(exact,(self.inner_diameter_mm,self.width_mm,self.thickness_mm,
                             self.net_thickness_mm,self.crack_mm))
        if (d,w,b,bn)!=(F("82.6"),F("10.8"),F("2.7"),F("2.7")):
            raise ValueError("only the calibrated PRNT FE geometry is supported")
        if not F(2,5)<=a/w<=F(3,5):
            raise ValueError("a0/W outside the published fitting interval")
        return a,w,bn


def eta_fit(geometry):
    a,w,_=geometry.dimensions()
    x=a/w
    return F("1.97")-F("3.28")*x+F("1.91")*x*x


def eta_ratio_um(inner_diameter_um, width_um, thickness_um, net_thickness_um, crack_um):
    """Integer counterpart of the bounded eta-only interface, exact (N,D)."""
    values=(inner_diameter_um,width_um,thickness_um,net_thickness_um,crack_um)
    if any(type(v) is not int or v<0 or v>=2**32 for v in values):
        raise ValueError("expected unsigned 32-bit integer micrometres")
    if values[:4]!=(82600,10800,2700,2700):
        raise ValueError("only the calibrated PRNT FE geometry is supported")
    a,w=crack_um,width_um
    if not 2*w<=5*a<=3*w:
        raise ValueError("a0/W outside the published fitting interval")
    return 197*w*w+191*a*a-328*a*w,100*w*w


def plastic_curve_area_n_mm(points, *, opening_kind):
    """Integral from zero opening of a piecewise-linear (plastic CMOD mm, force N) curve."""
    if opening_kind!="plastic_cmod_mm":
        raise ValueError("must supply plastic crack-mouth opening in mm")
    rows=tuple(tuple(map(exact,p)) for p in points)
    if len(rows)<2 or any(len(p)!=2 for p in rows) or rows[0][0]!=0:
        raise ValueError("need at least two complete samples starting at zero opening")
    if any(force<0 for _,force in rows):
        raise ValueError("negative force outside the tensile path")
    if any(x1<=x0 for (x0,_),(x1,_) in zip(rows,rows[1:])):
        raise ValueError("opening must be strictly increasing in the supplied branch")
    return sum((x1-x0)*(f1+f0)/2 for (x0,f0),(x1,f1) in zip(rows,rows[1:]))


def j_from_area(geometry, a_pl_n_mm):
    """Plastic J in N/mm from established plastic area in N·mm."""
    a,w,bn=geometry.dimensions()
    area=exact(a_pl_n_mm)
    if area<0:
        raise ValueError("plastic area cannot be negative")
    return eta_fit(geometry)*area/(bn*(w-a))


def area_from_j(geometry, j_pl_n_per_mm):
    """Area in N·mm implied by Eq. (1) and the fitted eta, not a reconstructed curve."""
    a,w,bn=geometry.dimensions()
    j=exact(j_pl_n_per_mm)
    if j<0:
        raise ValueError("plastic J cannot be negative")
    return j*bn*(w-a)/eta_fit(geometry)


def eta_from_j_and_area(geometry, j_pl_n_per_mm, a_pl_n_mm):
    """Eq. (2) inference requires nonzero plastic area; not a refit."""
    a,w,bn=geometry.dimensions()
    j,area=map(exact,(j_pl_n_per_mm,a_pl_n_mm))
    if j<0 or area<=0:
        raise ValueError("need nonnegative plastic J and positive plastic area")
    return j*bn*(w-a)/area


def to_j_per_m2(j_pl_n_per_mm):
    return 1000*exact(j_pl_n_per_mm)


def main():
    geo=Geometry("82.6","10.8","2.7","2.7","5.94")
    area=plastic_curve_area_n_mm([(0,0),(1,10),(3,30),(4,25)],
                                opening_kind="plastic_cmod_mm")
    j=j_from_area(geo,area)
    print(f"Eq. 3 eta={float(eta_fit(geo)):.6f}; Table 4 eta=0.756 at a0/W=0.55")
    print(f"Synthetic area={area} N mm; J_pl={j} N/mm = {to_j_per_m2(j)} J/m^2")


if __name__=="__main__":
    main()
