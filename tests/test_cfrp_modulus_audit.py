import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction as F

from tools.cfrp_modulus_audit import audit_pair, chord_pair


class IndependentCfrpTests(unittest.TestCase):
    def test_paired_table6_and_signed_rounding(self):
        rows=(("111.6","108.3"),("97.6","96.6"),("127.3","121.2"),
              ("72.5","94.1"),("117.1","116.3"))
        a=[audit_pair(*r) for r in rows]
        expected=list(map(F,("3.3","1.0","6.1","-21.6","0.8")))
        self.assertEqual([r.difference_GPa for r in a],expected)
        self.assertEqual(sum(expected)/5,F("-2.08"))
        self.assertEqual((sum(r.lower_GPa for r in a)/5,sum(r.upper_GPa for r in a)/5),
                         (F("-2.18"),F("-1.98")))
        self.assertEqual([r.sign for r in a],["positive"]*3+["negative","positive"])
        self.assertEqual([r.status for r in a],["within","within","outside","outside","within"])
        mixed=audit_pair("46.11","83.0")
        self.assertEqual((mixed.difference_GPa,mixed.lower_GPa,mixed.upper_GPa),
                         (F("-36.89"),F("-36.945"),F("-36.835")))
        with self.assertRaises(FrozenInstanceError):
            mixed.difference_GPa=F(0)

    def test_thresholds_and_lexemes(self):
        for text,expected in (("104.9","within"),("105.0","indeterminate"),
                              ("105.1","indeterminate"),("105.2","outside"),
                              ("94.8","outside"),("94.9","indeterminate")):
            with self.subTest(text=text):
                self.assertEqual(audit_pair(text,"100.0").status,expected)
        self.assertEqual(audit_pair("100.0","100.0").sign,"indeterminate")
        for bad in (0,"0.0","-1.0","1e2","1/2","NaN"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit_pair(bad,"5.0")
        for tolerance in (True,0.5,-1):
            with self.subTest(tolerance=tolerance), self.assertRaises(ValueError):
                audit_pair("100.1","100.0",tolerance_GPa=tolerance)

    def test_same_curve_linear_control_and_bilinear_witness(self):
        # Constant area; synthetic monotone engineering stress MPa, fractional strain.
        linear=chord_pair([(0,0),(F(".020"),2000)])
        self.assertEqual((linear.csa_GPa,linear.astm_GPa),(100,100))
        self.assertEqual(linear.csa_window,(F(".005"),F(".010")))
        bend=chord_pair([(0,0),(F(".004"),400),(F(".020"),1200)])
        self.assertEqual((bend.csa_GPa,bend.astm_GPa),(60,80))
        self.assertEqual(bend.csa_window,(F(".003"),F(".008")))
        self.assertEqual(bend.astm_window,(F(".001"),F(".006")))

    def test_ultimate_strain_boundary_and_invalid_curve(self):
        for end,hi in ((".0118",".0059"),(".012",".006"),(".0122",".006")):
            with self.subTest(end=end):
                r=chord_pair([(0,0),(F(end),100000*F(end))])
                self.assertEqual(r.astm_window,(F(".001"),F(hi)))
                self.assertEqual((r.csa_GPa,r.astm_GPa),(100,100))
        for curve in ([(0,0),(F(".002"),200)],[(0,0),(F(".005"),200),(F(".02"),200)],
                      [(0,0),(F(".005"),300),(F(".02"),200)],[(0,0),(.02,200)]):
            with self.subTest(curve=curve),self.assertRaises(ValueError):
                chord_pair(curve)
