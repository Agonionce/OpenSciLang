import unittest
from fractions import Fraction as F
from tools.bearing_mist_drag import (
    mixture_density_from_volume, oil_fraction_from_density, dynamic_viscosity_from_cst,
    mixture_viscosity_from_mass, viscosity_report_is_within_bounds, mixed_density_ratio,
    drag_coefficient, drag_ratio_at_common_reference, reynolds_number)


class BearingMistTests(unittest.TestCase):
    def test_printed_mixture_numbers_and_inconsistency(self):
        ro,ra,rm=map(F,("843.6","1.092","60.934"))
        x,m=oil_fraction_from_density(rm,ro,ra)
        self.assertEqual(mixture_density_from_volume(x,ro,ra),rm)
        self.assertTrue(F(".0710284")<x<F(".0710285"))
        self.assertTrue(F(".98335")<m<F(".98336"))
        oil=dynamic_viscosity_from_cst(ro,"26.192")
        self.assertEqual(oil,F(".0220955712"))
        air=F(".00194")
        reported=F(".00111")
        self.assertFalse(viscosity_report_is_within_bounds(reported,oil,air))
        calc=mixture_viscosity_from_mass(m,oil,air)
        self.assertTrue(F(".01883736")<calc<F(".01883737"))
        self.assertNotEqual(calc,mixture_viscosity_from_mass(x,oil,air))
        # Rounding the printed last digit cannot repair the harmonic-bound failure.
        oil_lower=F("843.55")*F("26.1915")/10**6
        air_lower,air_upper=air-F(".000005"),air+F(".000005")
        self.assertGreater(oil_lower,air_upper)
        self.assertLess(reported+F(".000005"),air_lower)

    def test_endpoints_exchange_and_harmonic_bound(self):
        for x in (F(0),F(2,7),F(1)):
            y=mixture_density_from_volume(x,9,2)
            self.assertEqual(y,mixture_density_from_volume(1-x,2,9))
            self.assertEqual(oil_fraction_from_density(y,9,2)[0],x)
            u=mixture_viscosity_from_mass(x,8,2)
            self.assertEqual(u,mixture_viscosity_from_mass(1-x,2,8))
            self.assertTrue(viscosity_report_is_within_bounds(u,8,2))
        self.assertEqual(mixture_viscosity_from_mass(0,8,2),2)
        self.assertEqual(mixture_viscosity_from_mass(1,8,2),8)

    def test_bounded_density_roundtrip(self):
        n,d=mixed_density_ratio(100_000,843_600_000,1_092_000)
        self.assertEqual(F(n,d),mixture_density_from_volume(".1","843.6","1.092"))
        self.assertEqual(mixed_density_ratio(10**6,10**9,1),(10**15,10**12))
        with self.assertRaises(ValueError):
            mixed_density_ratio(10**6+1,1,1)

    def test_signed_postprocessing_and_velocity(self):
        self.assertEqual(drag_coefficient("-0.087",2,1,1),F("-.087"))
        self.assertEqual(drag_coefficient(0,2,1,1),0)
        self.assertEqual(drag_coefficient(4,2,2,cage_adjusted_section_m2=1),1)
        self.assertEqual(drag_coefficient(4,2,4,1),F(1,4))

    def test_published_restricted_section_contrast(self):
        ratio=drag_ratio_at_common_reference(".235",".000273",".215",".000199")
        self.assertEqual(ratio,F(11739,9353))
        first=drag_coefficient(".235","60.934",16,".000273")
        second=drag_coefficient(".215","60.934",16,".000199")
        self.assertEqual(second/first,ratio)
        self.assertLess(F(".215"),F(".235"))
        self.assertGreater(second,first)
        lo=drag_ratio_at_common_reference(".2355",".0002725",".2145",".0001995")
        hi=drag_ratio_at_common_reference(".2345",".0002735",".2155",".0001985")
        self.assertTrue(F("1.2441")<lo<ratio<hi<F("1.2662"))

    def test_conditional_reynolds_values(self):
        vc=F("3.141592653589793")*F(".089")*3438/60
        self.assertTrue(F("16.02")<vc<F("16.03"))
        _,m=oil_fraction_from_density("60.934","843.6","1.092")
        oil=dynamic_viscosity_from_cst("843.6","26.192")
        mu=mixture_viscosity_from_mass(m,oil,".00194")
        self.assertTrue(18465<reynolds_number("60.934",vc,".021",".00111")<18480)
        self.assertTrue(1087<reynolds_number("60.934",vc,".021",mu)<1090)
        with self.assertRaises(ValueError):
            reynolds_number("60.934",vc,".021",0)

    def test_rejections(self):
        for args in ((1,2,0,1),(1,2,1,0),(1,0,1,1)):
            with self.subTest(args=args),self.assertRaises(ValueError):
                drag_coefficient(*args)
        with self.assertRaises(ValueError):
            mixture_viscosity_from_mass("98",2,1)
        with self.assertRaises(ValueError):
            oil_fraction_from_density(2,2,2)
        with self.assertRaises(ValueError):
            oil_fraction_from_density(10,9,2)
        with self.assertRaises(ValueError):
            drag_ratio_at_common_reference(0,1,2,1)
        with self.assertRaises(ValueError):
            dynamic_viscosity_from_cst(843,-26)


if __name__=="__main__":
    unittest.main()
