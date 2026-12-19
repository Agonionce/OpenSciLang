import unittest
from fractions import Fraction as F

from tools.shallow_rest import DIRECTIONS, equilibrium_rest, flat_rest_step


class ShallowRestTests(unittest.TestCase):
    flags = dict(flat=True, unforced=True, prior_at_rest=True)

    def test_six_local_moments(self):
        f = equilibrium_rest(1, 4, 10)
        self.assertEqual(f, (F(184,384), *(F(40,384),)*4, *(F(10,384),)*4))
        moment = lambda i,j: sum((x*4)**i * (y*4)**j * p
                                 for (x,y),p in zip(DIRECTIONS,f))
        self.assertEqual([moment(*ij) for ij in ((0,0),(1,0),(0,1),(2,0),(0,2),(1,1))],
                         [1,0,0,5,5,0])
        self.assertEqual(sum(p.__floor__() for p in f), 0)

    def test_uniform_wet_interior(self):
        self.assertEqual(flat_rest_step([1]*9,4,10,**self.flags), (1,(0,0),(0,0)))

    def test_geometry_not_sequence_guess(self):
        for i, q, u in ((1,(F(5,6),0),(F(30,41),0)),
                        (3,(F(-5,6),0),(F(-30,41),0)),
                        (2,(0,F(5,6)),(0,F(30,41)))):
            d=[1]*9
            d[i]=2
            with self.subTest(direction=DIRECTIONS[i]):
                self.assertEqual(flat_rest_step(d,6,10,**self.flags),(F(41,36),q,u))

    def test_diagonal_comes_from_opposite_corner(self):
        for i, sign in ((5,1),(7,-1)):
            d=[1]*9
            d[i]=2
            self.assertEqual(flat_rest_step(d,6,10,**self.flags),
                             (F(149,144),(F(sign*5,24),)*2,(F(sign*30,149),)*2))

    def test_zero_and_negative_rest_boundary(self):
        self.assertEqual(equilibrium_rest(3,5,10)[0],0)
        # The invalid tuple still conserves the sum, so mass alone cannot screen it.
        den,b=24*25,10*4**2
        rest=den*4-20*b
        self.assertLess(rest,0)
        self.assertEqual(rest+4*4*b+4*b,den*4)
        with self.assertRaises(ValueError):
            equilibrium_rest(4,5,10)

    def test_reject_invalid_inputs(self):
        for args in ((0,4,10),(1,0,10),(1,4,0),(1001,4,10),(1,1001,10),
                     (1,4,1001),(True,4,10),(1,4.0,10),("1 cm",4,10)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                equilibrium_rest(*args)
        for d in ([1]*8,[1]*10,[1]*8+[0],[0]*9):
            with self.subTest(d=d), self.assertRaises(ValueError):
                flat_rest_step(d,6,10,**self.flags)
        for name in self.flags:
            with self.subTest(flag=name), self.assertRaises(ValueError):
                flat_rest_step([1]*9,6,10,**(self.flags|{name:False}))
        wrong=DIRECTIONS[:1]+(DIRECTIONS[3],)+DIRECTIONS[2:3]+(DIRECTIONS[1],)+DIRECTIONS[4:]
        with self.assertRaises(ValueError):
            flat_rest_step([1]*9,6,10,direction_order=wrong,**self.flags)


if __name__ == "__main__":
    unittest.main()
