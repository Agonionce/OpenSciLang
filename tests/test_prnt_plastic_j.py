import unittest
from fractions import Fraction as F
from tools.prnt_plastic_j import (Geometry,TABLE4,eta_fit,eta_ratio_um,plastic_curve_area_n_mm,
                                  j_from_area,area_from_j,eta_from_j_and_area,to_j_per_m2)


def nominal(a):
    return Geometry("82.6","10.8","2.7","2.7",a)


class PRNTTests(unittest.TestCase):
    def test_published_fit_and_table_are_distinct(self):
        fits=tuple(eta_fit(nominal(x*F("10.8"))) for x,_ in TABLE4)
        self.assertEqual(fits,(F(2409,2500),F(35231,40000),F(323,400),
                               F(29751,40000),F(431,625)))
        self.assertEqual(TABLE4[3],(F(".55"),F(".756")))
        self.assertEqual(TABLE4[3][1]-fits[3],F(".012225"))
        self.assertGreater((TABLE4[3][1]-fits[3])/TABLE4[3][1],F(".01"))

    def test_required_range_and_fixed_geometry(self):
        self.assertEqual(eta_fit(nominal("4.320")),F(".9636"))
        self.assertEqual(eta_fit(nominal("6.480")),F(".6896"))
        for invalid in (nominal("4.319"),nominal("6.481"),
                        Geometry("165.2","21.6","5.4","5.4","11.88"),
                        Geometry("82.6","12","2.7","2.7","6.6"),
                        Geometry("82.6","10.8","2.7","2.6","5.94")):
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):
                eta_fit(invalid)

    def test_nonuniform_area_and_inverse(self):
        g=nominal("5.94")
        area=plastic_curve_area_n_mm([(0,0),(1,10),(3,30),(4,25)],
                                    opening_kind="plastic_cmod_mm")
        # Integrate F=10x up to x=3, then F=45-5x from 3 through 4.
        independent=F(5)*3**2 + (45*4-F(5,2)*4**2) - (45*3-F(5,2)*3**2)
        self.assertEqual(area,independent)
        self.assertEqual(area,F(145,2))
        self.assertEqual(j_from_area(g,area),F(287593,69984))
        self.assertEqual(area_from_j(g,j_from_area(g,area)),area)
        self.assertEqual(eta_from_j_and_area(g,j_from_area(g,area),area),eta_fit(g))
        self.assertEqual(to_j_per_m2(j_from_area(g,area)),F(35949125,8748))

    def test_integer_micrometre_contract(self):
        g=(82600,10800,2700,2700)
        for a in (4320,5940,6480):
            n,d=eta_ratio_um(*g,a)
            self.assertEqual(F(n,d),eta_fit(nominal(F(a,1000))))
            self.assertTrue(431*d<=625*n and 2500*n<=2409*d)
        for a in (4319,6481,-1,2**32):
            with self.assertRaises(ValueError):
                eta_ratio_um(*g,a)
        with self.assertRaises(ValueError):
            eta_ratio_um(82600,12000,2700,2700,6600)

    def test_independent_larger_two_segment_integral(self):
        area=plastic_curve_area_n_mm([(0,0),(2,600),(5,1200)],
                                    opening_kind="plastic_cmod_mm")
        self.assertEqual(area,F(3300))
        endpoints=plastic_curve_area_n_mm([(0,0),(5,1200)],opening_kind="plastic_cmod_mm")
        self.assertEqual(endpoints,F(3000))
        self.assertNotEqual(area,endpoints)
        self.assertEqual(j_from_area(nominal("5.4"),area),F(88825,486))

    def test_keyword_api_uses_inner_diameter(self):
        g=Geometry(inner_diameter_mm="82.6",width_mm="10.8",
                   thickness_mm="2.7",net_thickness_mm="2.7",crack_mm="5.94")
        self.assertEqual(eta_fit(g),F(".743775"))
        n,d=eta_ratio_um(inner_diameter_um=82600,width_um=10800,
                         thickness_um=2700,net_thickness_um=2700,crack_um=5940)
        self.assertEqual(F(n,d),eta_fit(g))

    def test_zero_forward_but_not_eta_inference(self):
        g=nominal("5.94")
        self.assertEqual(j_from_area(g,0),0)
        self.assertEqual(area_from_j(g,0),0)
        with self.assertRaises(ValueError):
            eta_from_j_and_area(g,0,0)
        with self.assertRaises(ValueError):
            j_from_area(g,-1)

    def test_displacement_and_curve_rejections(self):
        for kind in ("total_cmod_mm","load_line_mm","node_displacement_mm","plastic_cmod_m"):
            with self.subTest(kind=kind),self.assertRaises(ValueError):
                plastic_curve_area_n_mm([(0,0),(1,10)],opening_kind=kind)
        for points in ([(1,0),(2,10)],[(0,0),(1,10),(1,5)],
                       [(0,0),(2,10),(1,3)],[(0,0),(1,-10)]):
            with self.subTest(points=points),self.assertRaises(ValueError):
                plastic_curve_area_n_mm(points,opening_kind="plastic_cmod_mm")


if __name__=="__main__":
    unittest.main()
