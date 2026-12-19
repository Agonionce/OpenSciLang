import unittest
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from fractions import Fraction as F
from math import isclose, pi, sqrt

from tools.parabolic_bowl import BowlState, depth_at_radius_squared, snapshot


BASE = BowlState(2500, 1, 2000, F("9.81"))


def dec(x):
    x = F(x)
    return Decimal(x.numerator)/Decimal(x.denominator)


def unreduced_depth(r2, phase_cos):
    # Compute Eq. (22) separately from Eq. (25), then add and clamp.
    a,d,r0 = map(dec,(2500,1,2000))
    amp=(a**4-r0**4)/(a**4+r0**4)
    q=(1-amp**2).sqrt()/(1-amp*dec(phase_cos))
    u=dec(r2)/a**2
    bottom_depth=d*(1-u)
    eta=d*(q-1-u*(q*q-1))
    return max(Decimal(0),bottom_depth+eta)


def volume_over_pi_numeric(radius, phase_cos, n=4096):
    dr=dec(radius)/n
    # V/pi = integral 2*r*depth(r) dr; integrate directly by midpoint rule.
    total=Decimal(0)
    for i in range(n):
        r=(Decimal(i)+Decimal(".5"))*dr
        total+=2*r*unreduced_depth(r*r,phase_cos)
    return total*dr


class IndependentBowlTests(unittest.TestCase):
    def test_source_clock_and_full_half_phases(self):
        whole=snapshot(BASE,phase_cos=1,domain_radius_squared_m2=4000**2)
        half=snapshot(BASE,phase_cos=-1,domain_radius_squared_m2=4000**2)
        self.assertEqual((whole.center_depth_m,whole.wet_radius_squared_m2),(F(25,16),2000**2))
        self.assertEqual((half.center_depth_m,half.wet_radius_squared_m2),(F(16,25),3125**2))
        self.assertEqual(whole.volume_over_pi_m3,half.volume_over_pi_m3)
        self.assertEqual(whole.volume_over_pi_m3,F(3125000))
        self.assertEqual(whole.omega_squared_rad2_s2,8*F("9.81")/2500**2)
        t_nominal=2*pi/sqrt(whole.omega_squared_rad2_s2)
        t_from_printed_omega=2*pi/.0035
        self.assertTrue(isclose(t_nominal,1773.129191803609,rel_tol=0,abs_tol=1e-8))
        self.assertTrue(isclose(t_from_printed_omega,1795.19580205131,rel_tol=0,abs_tol=1e-8))
        self.assertEqual(round(t_from_printed_omega,1),1795.2)
        self.assertNotEqual(round(t_nominal,1),1795.2)

    def test_unreduced_depth_and_dry_front(self):
        with localcontext() as ctx:
            ctx.prec=55
            for c in (F(-1),F(-1,2),F(0),F(1,2),F(1)):
                s=snapshot(BASE,phase_cos=c)
                r=s.wet_radius_squared_m2
                for rho in (F(0),r/2,r-F(1,10),r,r+F(1,10)):
                    h=depth_at_radius_squared(s,rho)
                    self.assertLess(abs(dec(h)-unreduced_depth(rho,c)),Decimal("1e-46"))
                self.assertGreater(depth_at_radius_squared(s,r-F(1,10)),0)
                self.assertEqual(depth_at_radius_squared(s,r),0)
                self.assertEqual(depth_at_radius_squared(s,r+F(1,10)),0)
            still=replace(BASE,r0_m=2500)
            self.assertEqual(snapshot(still,phase_cos=1),snapshot(still,phase_cos=-1))

    def test_initial_radius_exceeds_equilibrium(self):
        state = BowlState(2, F(3, 2), 4, 10)
        # c=1 now has the largest footprint. A cover valid at c=-1 can fail later.
        for c, area in ((1, 16), (0, F(17, 2)), (-1, 1)):
            frame = snapshot(state, phase_cos=c, domain_radius_squared_m2=area)
            self.assertEqual(frame.wet_radius_squared_m2, area)
            self.assertEqual(frame.center_depth_m, F(6) / area)
            self.assertEqual(frame.volume_over_pi_m3, 3)
            self.assertEqual(frame.omega_squared_rad2_s2, 30)
            self.assertEqual(depth_at_radius_squared(frame, F(area) / 2), F(3) / area)
        with self.assertRaises(ValueError):
            snapshot(state, phase_cos=1, domain_radius_squared_m2=1)

    def test_numeric_volume_and_frozen_radius_negative_control(self):
        with localcontext() as ctx:
            ctx.prec=55
            v=Decimal(3125000)
            for c,r in ((1,2000),(-1,3125)):
                count = 4096
                n=volume_over_pi_numeric(r,c,count)
                # Exact midpoint-rule bias for 2rh(r) integrated to the shore.
                bias = v / (2 * count**2)
                self.assertLess(abs(n-v-bias),Decimal("1e-40"))
                self.assertEqual(snapshot(BASE,phase_cos=c).volume_over_pi_m3,F(v))
            initial_clip=volume_over_pi_numeric(2000,1)/v
            half_clip=volume_over_pi_numeric(2000,-1)/v
            self.assertLess(abs(initial_clip-1),Decimal("1e-7"))
            self.assertLess(abs(half_clip-Decimal(".65142784")),Decimal("1e-7"))
            self.assertGreater(1-half_clip,Decimal(".3"))
            self.assertEqual(snapshot(BASE,phase_cos=1,domain_radius_squared_m2=2000**2)
                             .wet_radius_squared_m2,2000**2)
            with self.assertRaises(ValueError):
                snapshot(BASE,phase_cos=-1,domain_radius_squared_m2=2000**2)
            self.assertEqual(snapshot(BASE,phase_cos=-1,domain_radius_squared_m2=3125**2)
                             .wet_radius_squared_m2,3125**2)

    def test_invalid_parameters_and_immutable(self):
        for field,bad in (("a_m",0),("d0_m",-1),("r0_m",0),("g_m_s2",0),
                          ("a_m",2500.0),("d0_m",True)):
            with self.subTest(field=field,bad=bad),self.assertRaises(ValueError):
                snapshot(replace(BASE,**{field:bad}),phase_cos=1)
        for c in (F("1.0001"),F("-1.01"),False,0.0):
            with self.subTest(c=c),self.assertRaises(ValueError):
                snapshot(BASE,phase_cos=c)
        with self.assertRaises(ValueError):
            snapshot(BASE,phase_cos=1,domain_radius_squared_m2=0)
        frame=snapshot(BASE,phase_cos=1)
        with self.assertRaises(ValueError):
            depth_at_radius_squared(frame,-1)
        with self.assertRaises(FrozenInstanceError):
            frame.center_depth_m=F(0)

    def test_reject_inconsistent_or_inexact_snapshot(self):
        frame = snapshot(BASE, phase_cos=1)
        for field, bad in (("center_depth_m", 1.5625),
                           ("wet_radius_squared_m2", 0),
                           ("volume_over_pi_m3", 3125001),
                           ("omega_squared_rad2_s2", True),
                           ("omega_squared_rad2_s2", -1)):
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                replace(frame, **{field: bad})
        for bad in (False, 4000000.0):
            with self.subTest(radius=bad), self.assertRaises(ValueError):
                depth_at_radius_squared(frame, bad)
            with self.subTest(cover=bad), self.assertRaises(ValueError):
                snapshot(BASE, phase_cos=1, domain_radius_squared_m2=bad)
