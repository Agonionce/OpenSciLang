import unittest
from fractions import Fraction as F

from tools.plane_stress_invariant import equivalent_squared_mpa2 as j2


def invariant(xx, yy, xy):
    """Independent plane-stress oracle from trace and determinant."""
    trace=xx+yy
    determinant=xx*yy-xy*xy
    return trace*trace-3*determinant


class IndependentPlaneStressTests(unittest.TestCase):
    def test_signed_three_four_five_rotation(self):
        for p,q in ((80,0),(0,-80),(80,-40),(0,0)):
            expected=invariant(p,q,0)
            for c,s in ((F(3,5),F(4,5)),(F(3,5),F(-4,5)),(F(4,5),F(3,5))):
                x=p*c*c+q*s*s
                y=p*s*s+q*c*c
                xy=(p-q)*s*c
                with self.subTest(p=p,q=q,c=c,s=s):
                    self.assertEqual(invariant(x,y,xy),expected)
                    self.assertEqual(j2("cartesian",x,y,xy),expected)
                    self.assertEqual(j2("principal",p,q),expected)
        self.assertEqual(j2("cartesian",F(144,5),F(256,5),F(192,5)),F(6400))
        self.assertEqual(j2("cartesian",-F(144,5),-F(256,5),-F(192,5)),F(6400))

    def test_pure_shear_and_observation_semantics(self):
        self.assertEqual(j2("cartesian",0,0,-60),F(10800))
        self.assertEqual(j2("principal",60,-60),F(10800))
        self.assertEqual(j2("cartesian",80,0,0),F(6400))
        # Conditional interpretations of the printed 80 and 60, not a T4 reconstruction.
        self.assertEqual(j2("cartesian",80,0,60),F(17200))
        self.assertEqual(j2("principal",80,-40),F(11200))
        for args in (("principal",80,0,40),("maximum shear",80,0,40),
                     ("mixed-frame",80,0,40),("cartesian",80,0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                j2(*args)
        # Setting a same-frame label cannot authenticate mislabelled component measurements.
        self.assertNotEqual(j2("cartesian",80,0,40),j2("principal",80,0))

    def test_reject_invalid_shapes_types_and_labels(self):
        for args in (("principal",-80,0),("cartesian",1,0,None),
                     ("cartesian",True,0,0),("cartesian",1,0,0.0),
                     ("principal","80",0),("3d",80,0,0),("MPa",80,0,0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                j2(*args)

    def test_principal_maxima_and_same_frame_components_are_distinct(self):
        # From Eqs. (1)–(3), for a single in-plane strain rosette observation.
        high, in_plane_max = 80, 60
        low = high - 2 * in_plane_max
        # Axes at 45 degrees to the two principal directions.
        mean = F(high + low, 2)
        self.assertEqual(j2("principal", high, low), 11200)
        for t in (in_plane_max, -in_plane_max):
            self.assertEqual(j2("cartesian", mean, mean, t), 11200)
        self.assertNotEqual(j2("cartesian", high, 0, in_plane_max), 11200)
        with self.assertRaises(ValueError):
            j2("principal", high, 0, in_plane_max)

    def test_candidate_integer_range_and_equal_normals(self):
        bound = 10**6
        for x, y, t in ((bound, -bound, bound), (-bound, bound, -bound),
                        (bound, bound, 0), (80, 80, 60)):
            four_j = (x + y)**2 + 3 * (x - y)**2 + 12 * t**2
            self.assertEqual(four_j, 4 * j2("cartesian", x, y, t))
            self.assertLessEqual(four_j, 24 * bound**2)
        self.assertEqual(j2("cartesian", 80, 80, 60), 80**2 + 3 * 60**2)
        self.assertEqual(4 * j2("cartesian", bound, -bound, bound), 24 * bound**2)
