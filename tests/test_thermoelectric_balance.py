import unittest
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction as F
from tools.thermoelectric_balance import IdealContactState, exact_balance, maximum_power_gap_mW

TAGS=dict(temperature_tag='K',scale_tag='milli-SI',ideal_contact=True)
BASE=IdealContactState(400,300,10,1000,1000,10,**TAGS)

def direct(s):
    th,tc=s.Th_K,s.Tc_K
    alpha,r,rl,k=map(lambda n:F(n,1000),(s.alpha_mV_per_K,s.R_mOhm,s.RL_mOhm,s.K_mW_per_K))
    v=alpha*(th-tc)
    i=v/(r+rl)
    h=alpha*i*th+k*(th-tc)-r*i*i/2
    c=alpha*i*tc+k*(th-tc)+r*i*i/2
    return (i,1000*h,1000*c,1000*(h-c)),1000*(v*v/(4*r)-i*i*rl)

class IndependentThermoelectric(unittest.TestCase):
    def test_direct_heat_and_power(self):
        for s in (BASE, replace(BASE,RL_mOhm=500),replace(BASE,K_mW_per_K=0),
                  IdealContactState(1000,1,1000,1,1000,0,**TAGS)):
            with self.subTest(s=s):
                r=exact_balance(s); a,g=direct(s)
                self.assertEqual((r.current_A,r.hot_mW,r.cold_mW,r.power_mW),a)
                self.assertEqual(maximum_power_gap_mW(s),g)
                self.assertEqual(r.hot_mW-r.cold_mW,r.power_mW)
                self.assertEqual(r.efficiency,r.power_mW/r.hot_mW)
                self.assertLess(r.efficiency,1-F(s.Tc_K,s.Th_K))
                self.assertGreater(r.efficiency,0)
    def test_golden_raw_fractions_and_optimum(self):
        for load,p,g in [(1000,F(250),F(0)),(500,F(2000,9),F(250,9))]:
            s=replace(BASE,RL_mOhm=load);r=exact_balance(s)
            self.assertEqual((r.I_den,r.W_den),(1000+load,2*(1000+load)**2))
            self.assertEqual(r.power_mW,p)
            self.assertEqual(maximum_power_gap_mW(s),g)
        with self.assertRaises(FrozenInstanceError):
            exact_balance(BASE).I_num=0
    def test_tags_are_declarations_not_measurement(self):
        numeric=(400,300,10,1000,1000,10)
        with self.assertRaises(TypeError): IdealContactState(*numeric)
        with self.assertRaises(TypeError): IdealContactState(*numeric,'K','milli-SI',True)
        for tags in ({'ideal_contact':False},{'ideal_contact':1},{'temperature_tag':'C'},
                     {'scale_tag':'SI'},{'scale_tag':'W/m/K'}):
            s=replace(BASE,**tags)
            for fn in (exact_balance,maximum_power_gap_mW):
                with self.subTest(tags=tags),self.assertRaises(ValueError): fn(s)
        # Incorrectly relabelling plausible numbers still passes: a flag cannot establish physics.
        self.assertGreater(exact_balance(replace(BASE,Th_K=127,Tc_K=27)).power_mW,0)
    def test_reject_numeric_domain(self):
        for fields in ({'Th_K':1001},{'Tc_K':0},{'Th_K':300},{'K_mW_per_K':-1},
                       {'K_mW_per_K':True},{'alpha_mV_per_K':False},{'alpha_mV_per_K':0},
                       {'R_mOhm':0},{'RL_mOhm':0},{'RL_mOhm':500.0}):
            s=replace(BASE,**fields)
            for fn in (exact_balance,maximum_power_gap_mW):
                with self.subTest(fields=fields),self.assertRaises(ValueError): fn(s)
        with self.assertRaises(TypeError): exact_balance({})
