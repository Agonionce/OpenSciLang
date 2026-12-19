import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as F
from tools.borehole_trt import (P_from_samples, log_time_slope, lambda_decimal,
                                four_pi_lambda_from_fluid_power, scaled_lambda_integer)


class BoreholeTRTTests(unittest.TestCase):
    rows=((50,999),(100,20),(200,22),(400,24),(800,-999))
    base=dict(t_ref_s=1,fit_start_s=100,fit_end_s=400,radius_m=".05",
              diffusivity_m2_s=".0005")

    def test_pairwise_products_not_product_of_averages(self):
        rows=((100,".001",4000,1000,1),(200,".002",4000,1000,3))
        self.assertEqual(P_from_samples(rows),14000)
        self.assertNotEqual(P_from_samples(rows),F(".0015")*4000*1000*2)

    def test_reject_irregular_cadence(self):
        rows=((10,".001",4000,1000,1),(20,".001",4000,1000,1),(35,".001",4000,1000,1))
        with self.assertRaises(ValueError):
            P_from_samples(rows)
        with self.assertRaises(ValueError):
            P_from_samples([row[:4]+(-1,) for row in rows[:2]])

    def test_natural_log_and_window(self):
        k=log_time_slope(self.rows,**self.base)
        with localcontext() as ctx:
            ctx.prec=45
            self.assertLess(abs(k-2/Decimal(2).ln()),Decimal("1e-42"))
            self.assertNotAlmostEqual(k,2/Decimal(2).log10(),places=6)
            shifted=tuple((t,F(y)+F("273.15")) for t,y in self.rows)
            self.assertLess(abs(k-log_time_slope(shifted,**self.base)),Decimal("1e-42"))
            new_ref=self.base|{"t_ref_s":60}
            self.assertLess(abs(k-log_time_slope(self.rows,**new_ref)),Decimal("1e-42"))
            self.assertEqual(k,log_time_slope(self.rows[1:4],**self.base))

    def test_reject_early_or_wrong_time_units(self):
        for w in (self.base|{"fit_start_s":50},self.base|{"radius_m":".1"},
                  self.base|{"fit_end_s":101},self.base|{"t_ref_s":0}):
            with self.subTest(w=w),self.assertRaises(ValueError):
                log_time_slope(self.rows,**w)
        minutes=tuple((F(t,60),y) for t,y in self.rows)
        with self.assertRaises(ValueError):
            log_time_slope(minutes,**self.base)
        with self.assertRaises(ValueError):
            log_time_slope(tuple((t,-y) for t,y in self.rows),**self.base)

    def test_elapsed_origin_and_radius_not_diameter(self):
        base=dict(t_ref_s=1,fit_start_s=2000,fit_end_s=14400,
                  radius_m=".01",diffusivity_m2_s=".000001")
        self.assertGreater(log_time_slope(((2000,20),(7200,22),(14400,24)),**base),0)
        with self.assertRaises(ValueError):
            log_time_slope(((2000,20),(7200,22),(14400,24)),**(base|{"fit_start_s":1999}))
        with self.assertRaises(ValueError):
            log_time_slope(((7200,20),(14400,22)),**(base|{"fit_start_s":7200,"radius_m":".02"}))
        original=log_time_slope(((7200,20),(14400,22)),**(base|{"fit_start_s":7200}))
        wrong=log_time_slope(((3600,20),(10800,22)),**(base|{"fit_start_s":3600,"fit_end_s":10800}))
        self.assertGreater(abs(original-wrong),Decimal(".5"))

    def test_comparator_cutoff_not_equivalent(self):
        t0,rb,alpha=1000,F(".01"),F(".000001")
        self.assertEqual(t0*alpha/rb**2,10)
        self.assertLessEqual(5*rb**2/alpha,t0)
        with self.assertRaises(ValueError):
            log_time_slope(((1000,20),(2000,22)),t_ref_s=1,
                           fit_start_s=t0,fit_end_s=2000,radius_m=rb,
                           diffusivity_m2_s=alpha)

    def test_scaled_contract(self):
        n,d=scaled_lambda_integer(4_000_000,100_000,1_216_000)
        self.assertEqual(F(n,d),four_pi_lambda_from_fluid_power(4000,100,"1.216"))
        self.assertEqual(scaled_lambda_integer(10**9,10**6,10**9),(10**15,10**15))
        with self.assertRaises(ValueError):
            scaled_lambda_integer(0,1,1)

    def test_printed_bhe6_is_conditional(self):
        c=four_pi_lambda_from_fluid_power(4000,100,"1.216")
        self.assertEqual(c,F(625,19))
        self.assertEqual(four_pi_lambda_from_fluid_power(4000,200,"1.216"),c/2)
        self.assertEqual(four_pi_lambda_from_fluid_power(4000,100,"2.432"),c/2)
        a=lambda_decimal(c)
        self.assertTrue(Decimal("2.61767998")<a<Decimal("2.61767999"))
        self.assertGreater(Decimal("2.701")-a,Decimal(".08"))
        with self.assertRaises(ValueError):
            four_pi_lambda_from_fluid_power(4000,100,0)

    def test_integrated_synthetic_case(self):
        powers=((100,".001",4000,1000,1),(200,".001",4000,1000,1),
                (400,".001",4000,1000,1))
        # Equal cadence is an input invariant, independent of the regression.
        with self.assertRaises(ValueError):
            P_from_samples(powers)
        p=P_from_samples(powers[:2])
        k=log_time_slope(self.rows,**self.base)
        approx=lambda_decimal(four_pi_lambda_from_fluid_power(p,100,k))
        self.assertTrue(Decimal("1.1031")<approx<Decimal("1.1033"))


if __name__=="__main__":
    unittest.main()
