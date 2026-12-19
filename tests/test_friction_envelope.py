import unittest
from fractions import Fraction as F
from math import cos, exp, nextafter, pi, sin, sqrt
from tools.friction_envelope import (FreeOscillator, envelope_m, envelope_zero_s,
                                      first_sliding_turn, coulomb_envelope_zero_over_pi)


class FrictionEnvelopeTests(unittest.TestCase):
    def test_pure_viscous_at_turns(self):
        model=FreeOscillator(1,1,.4,0,1)
        t,x=first_sliding_turn(model,initially_left_sliding=True)
        self.assertAlmostEqual(t,pi/sqrt(.96),places=13)
        self.assertAlmostEqual(-x,exp(-.2*t),places=13)
        self.assertAlmostEqual(-x,envelope_m(model,t),places=13)
        self.assertIsNone(envelope_zero_s(model))
        exact=exp(-.2*t)*(cos(sqrt(.96)*t)+.2/sqrt(.96)*sin(sqrt(.96)*t))
        self.assertAlmostEqual(exact,x,places=13)

    def test_small_viscosity_is_pure_coulomb_limit(self):
        pure=FreeOscillator(1,1,0,.02,1)
        tiny=FreeOscillator(1,1,1e-14,.02,1)
        self.assertAlmostEqual(envelope_zero_s(pure),25*pi,places=12)
        self.assertLess(abs(envelope_zero_s(tiny)-25*pi),2e-11)
        self.assertLess(abs(envelope_m(tiny,12)-envelope_m(pure,12)),1e-12)
        p,q=coulomb_envelope_zero_over_pi(1,50)
        self.assertEqual(F(p,q),25)
        self.assertAlmostEqual(envelope_m(pure,pi),.96,places=14)
        self.assertEqual(envelope_m(pure,envelope_zero_s(pure)),0)
        with self.assertRaises(ValueError):
            envelope_m(pure,envelope_zero_s(pure)+1)

    def test_pure_coulomb_one_float_before_zero(self):
        model=FreeOscillator(1,1,0,.0037,.3)
        zero=envelope_zero_s(model)
        before=nextafter(zero,0.)
        self.assertGreater(envelope_m(model,before),0.)
        self.assertEqual(envelope_m(model,zero),0.)
        with self.assertRaises(ValueError):
            envelope_m(model,nextafter(zero,float("inf")))

    def test_tiny_coulomb_approaches_viscous_without_finite_zero_at_limit(self):
        model=FreeOscillator(1,1,.1,1e-14,1)
        self.assertAlmostEqual(envelope_m(model,10),exp(-.5),places=12)
        self.assertGreater(envelope_zero_s(model),100)
        self.assertIsNone(envelope_zero_s(FreeOscillator(1,1,.1,0,1)))
        self.assertEqual(envelope_m(FreeOscillator(1,1,0,0,1),0),1)

    def test_mixed_envelope_is_not_an_exact_displacement_peak(self):
        model=FreeOscillator(1,1,.1,.005,1)
        t,x=first_sliding_turn(model,initially_left_sliding=True)
        self.assertAlmostEqual(t,3.1455270228880017,places=13)
        self.assertAlmostEqual(x,-.8451955535417227,places=13)
        approx=envelope_m(model,t)
        self.assertAlmostEqual(approx,.8452030313241352,places=13)
        self.assertGreater(approx-abs(x),7e-6)
        self.assertLess(approx-abs(x),8e-6)
        self.assertAlmostEqual(envelope_zero_s(model),56.31770896323315,places=11)

    def test_near_zero_and_fixed_viscosity_one_factor(self):
        pure=FreeOscillator(1,1,.4,0,1)
        mixed=FreeOscillator(1,1,.4,.03,1)
        tp,xp=first_sliding_turn(pure,initially_left_sliding=True)
        tm,xm=first_sliding_turn(mixed,initially_left_sliding=True)
        self.assertEqual(tp,tm)
        self.assertAlmostEqual(envelope_m(pure,tp),abs(xp),places=14)
        self.assertGreater(envelope_m(mixed,tm)-abs(xm),1e-4)
        zero=envelope_zero_s(mixed)
        self.assertGreater(envelope_m(mixed,nextafter(zero,0.)),0)
        self.assertEqual(envelope_m(mixed,zero),0)

    def test_independent_rk4_branch(self):
        # m=k=x0=1 case, v<0 => force +0.005, do not integrate through stick.
        m=FreeOscillator(1,1,.1,.005,1)
        expected_t,expected_x=first_sliding_turn(m,initially_left_sliding=True)
        h=1/4096
        x,v=1.,0.
        def slope(xx,vv): return vv,.005-xx-.1*vv
        for i in range(30000):
            a,b=slope(x,v)
            c,d=slope(x+h*a/2,v+h*b/2)
            e,f=slope(x+h*c/2,v+h*d/2)
            g,j=slope(x+h*e,v+h*f)
            nx=x+h*(a+2*c+2*e+g)/6
            nv=v+h*(b+2*d+2*f+j)/6
            if v<0 and nv>=0:
                u=-v/(nv-v)
                self.assertLess(abs((i+u)*h-expected_t),1e-8)
                self.assertLess(abs(x+u*(nx-x)-expected_x),1e-7)
                break
            x,v=nx,nv
        else:
            self.fail("no first velocity zero")

    def test_domain_separation_and_rejections(self):
        high=FreeOscillator(1,1,.1,.8,1)
        self.assertGreater(first_sliding_turn(high,initially_left_sliding=True)[1],0)
        with self.assertRaises(ValueError):
            envelope_m(high,1)
        for model,assumption in ((FreeOscillator(1,1,.1,.005,1),False),
                                 (FreeOscillator(1,1,.1,1,1),True),
                                 (FreeOscillator(1,1,2,.005,1),True)):
            with self.assertRaises(ValueError):
                first_sliding_turn(model,initially_left_sliding=assumption)
        for model,t in ((FreeOscillator(0,1,.1,.005,1),1),
                        (FreeOscillator(1,1,-1,.005,1),1),
                        (FreeOscillator(1,1,.1,.005,1),-1),
                        (FreeOscillator(1,1,.1,.005,1),float("inf"))):
            with self.assertRaises(ValueError):
                envelope_m(model,t)
        with self.assertRaises(ValueError):
            coulomb_envelope_zero_over_pi(1,19)


if __name__=="__main__":
    unittest.main()
