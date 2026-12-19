import unittest
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from fractions import Fraction as F

from tools.capillary_imbibition import SlitState, front_bracket


FLAGS = dict(horizontal_constant_gap=True, steady_viscous=True, fixed_contact_angle=True)
BASE = SlitState(F(1,1000), F(1,50), F(3,100), F(1,2), F(1,1000), F(1,1000), F(2,25), **FLAGS)


def elapsed(s, x):
    """Integrate the dimensional Eq. (6) resistance from 0 to L*x."""
    l = s.L_m*x
    drag = s.mu_w_Pa_s*l*l/2 + s.mu_n_Pa_s*(s.L_m*l-l*l/2)
    return 6*drag/(s.sigma_N_per_m*s.H_m*s.cos_theta)


class IndependentSlitTests(unittest.TestCase):
    def check_interval(self, s, bits):
        out = front_bracket(s, bits=bits)
        self.assertLessEqual(0, out.x_lo)
        self.assertLessEqual(out.x_lo, out.x_hi)
        self.assertLessEqual(out.x_hi, 1)
        self.assertLessEqual(out.x_hi-out.x_lo, F(1,2**bits))
        self.assertLessEqual(elapsed(s,out.x_lo),s.t_s)
        self.assertLessEqual(s.t_s,elapsed(s,out.x_hi))
        self.assertEqual((out.length_lo_m,out.length_hi_m),
                         (s.L_m*out.x_lo,s.L_m*out.x_hi))
        self.assertEqual(out.lambda_,s.mu_w_Pa_s/s.mu_n_Pa_s)
        self.assertEqual(out.tau_fill,(1+out.lambda_)/2)
        self.assertEqual(out.tau/out.tau_fill,s.t_s/elapsed(s,F(1)))
        return out

    def test_dimensional_half_length_and_endpoints(self):
        for ratio,t in [(F(1,4),F(13,200)),(F(1),F(2,25)),(F(4),F(7,50))]:
            s=replace(BASE,mu_w_Pa_s=BASE.mu_n_Pa_s*ratio,t_s=t)
            out=self.check_interval(s,32)
            self.assertEqual((out.x_lo,out.x_hi,out.length_lo_m),(F(1,2),F(1,2),F(1,100)))
            for x in (F(0),F(1)):
                endpoint=self.check_interval(replace(s,t_s=elapsed(s,x)),32)
                self.assertEqual((endpoint.x_lo,endpoint.x_hi),(x,x))
            with self.assertRaises(ValueError):
                front_bracket(replace(s,t_s=elapsed(s,F(1))+F(1,10**90)))

    def test_decimal_inverse_and_near_equal_nondyadics(self):
        with localcontext() as ctx:
            ctx.prec=120
            D=lambda z: Decimal(z.numerator)/Decimal(z.denominator)
            for ratio in (F(1,4),F(999999,1000000),F(1),F(1000001,1000000),F(4)):
                s=replace(BASE,mu_w_Pa_s=BASE.mu_n_Pa_s*ratio)
                s=replace(s,t_s=elapsed(s,F(1,3)))
                # Stable alternative quadratic expression; not the bisection under test.
                a=(ratio-1)/2
                b=(ratio+1)/2*s.t_s/elapsed(s,F(1))
                x=2*D(b)/(1+(1+4*D(a)*D(b)).sqrt())
                for bits in (1,32,256):
                    out=self.check_interval(s,bits)
                    self.assertLessEqual(out.x_lo,F(1,3))
                    self.assertLessEqual(F(1,3),out.x_hi)
                    self.assertLess(abs(x-D(F(1,3))),Decimal('1e-112'))

    def test_common_time_across_viscosity_contrast(self):
        with localcontext() as ctx:
            ctx.prec=120
            D=lambda z: Decimal(z.numerator)/Decimal(z.denominator)
            previous=F(1)
            for ratio in (F(1,1000000),F(999999,1000000),F(1),F(1000001,1000000),F(1000000)):
                s=replace(BASE,mu_w_Pa_s=BASE.mu_n_Pa_s*ratio,t_s=F(1,25))
                b=F(1,4)
                x=2*D(b)/(1+(1+2*D(ratio-1)*D(b)).sqrt())
                low=self.check_interval(s,8)
                high=self.check_interval(s,256)
                self.assertEqual(high.tau,b)
                self.assertLessEqual(D(high.x_lo),x)
                self.assertLessEqual(x,D(high.x_hi))
                self.assertLessEqual(low.x_lo,high.x_lo)
                self.assertLessEqual(high.x_hi,low.x_hi)
                self.assertLessEqual(high.length_hi_m-high.length_lo_m,s.L_m*F(1,2**256))
                self.assertLess(high.x_hi,previous)
                previous=high.x_lo

    def test_rejected_inputs_and_immutability(self):
        for field,value in [('H_m',0),('L_m',-1),('sigma_N_per_m',0),
                            ('cos_theta',0),('cos_theta',F(3,2)),('cos_theta',True),
                            ('mu_n_Pa_s',0),('mu_w_Pa_s',0),('t_s',F(-1,100)),
                            ('t_s',.08),('horizontal_constant_gap',False),
                            ('fixed_contact_angle',1),('steady_viscous',False)]:
            with self.subTest(field=field,value=value), self.assertRaises(ValueError):
                front_bracket(replace(BASE,**{field:value}))
        for bits in (0,257,True,F(1)):
            with self.subTest(bits=bits), self.assertRaises(ValueError):
                front_bracket(BASE,bits=bits)
        with self.assertRaises(FrozenInstanceError):
            front_bracket(BASE).x_lo=F(0)
