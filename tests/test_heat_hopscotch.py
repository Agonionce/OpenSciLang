import unittest
from fractions import Fraction as F
from math import exp
from tools.heat_hopscotch import (theta_step, stage_trace, thermal_budget,
                                  shared_edge_exchange)


class HeatHopscotchTests(unittest.TestCase):
    def test_published_stage_order_exact_counterexample(self):
        expected=((300,340),(F(5860,19),340),(F(5860,19),F(6220,19)),
                  (316,F(6220,19)),(316,F(30668,95)),(F(512932,1615),F(30668,95)))
        self.assertEqual(stage_trace((300,340),(2,2),(1,),1),expected)
        self.assertEqual(thermal_budget(expected[-1],(2,2))-1280,F(1376,1615))
        # Exact semi-discrete symmetric ODE at t=2: 320±20 exp(-2).
        self.assertAlmostEqual(2*(320-20*exp(-2))+2*(320+20*exp(-2)),1280)

    def test_exact_equal_capacity_drift_formula(self):
        def drift(a,b,c,g,h):
            end=stage_trace((a,b),(c,c),(g,),h)[-1]
            return thermal_budget(end,(c,c))-c*(a+b)
        for h in (F(1,8),F(1,4),F(1,2),F(1)):
            c,g,a,b=2,1,300,340
            x=h*g/c
            expect=c*(b-a)*2*x**3*(7*x*x+52)/((x+2)**3*(x+8)*(3*x+8))
            self.assertGreater(expect,0)
            self.assertEqual(drift(a,b,c,g,h),expect)
            self.assertEqual(drift(b,a,c,g,h),-expect)
            self.assertEqual(drift(a,b,c,g,h/2) != 0,True)
        coarse, fine=drift(300,340,2,1,F(1,8)),drift(300,340,2,1,F(1,16))
        self.assertLess(abs(fine/coarse-F(1,8)),F(1,100))
        self.assertEqual(drift(300,300,2,1,1),0)

    def test_shared_flux_comparison_is_conservative(self):
        out=shared_edge_exchange((300,340),(2,2),1,1)
        self.assertEqual(out,(320,320))
        self.assertEqual(thermal_budget(out,(2,2)),1280)
        out=shared_edge_exchange((300,340),(2,4),1,1)
        self.assertEqual(thermal_budget(out,(2,4)),1960)

    def test_insulated_uniform_chain_and_isolated_cell(self):
        self.assertEqual(stage_trace([310]*4,[2,3,4,5],[1,2,1],F(1,2)),
                         ((310,310,310,310),)*6)
        self.assertEqual(stage_trace([305],[2],[],1),((305,),)*6)

    def test_convex_boundary_guard(self):
        self.assertEqual(theta_step(300,2,((1,340),),4,F(1,2)),340)
        with self.assertRaises(ValueError):
            theta_step(300,2,((1,340),),5,F(1,2))
        self.assertEqual(theta_step(300,2,((1,340),(2,330)),1,F(1,4)),F(5500,17))

    def test_guard_can_fail_later_in_block(self):
        odd=theta_step(300,F(1,4),((1,340),),F(1,2),F(1,4))
        even=theta_step(340,2,((1,odd),),1,F(1,2))
        with self.assertRaisesRegex(ValueError,"convex"):
            theta_step(odd,F(1,4),((1,even),),1,F(1,2))
        with self.assertRaisesRegex(ValueError,"convex"):
            stage_trace((300,340),(F(1,4),2),(1,),1)

    def test_budget_domain_and_stale_neighbor(self):
        for temps,caps in (((),()),((300,),()),((-1,),(2,)),((300,),(0,))):
            with self.assertRaises(ValueError):
                thermal_budget(temps,caps)
        stale=theta_step(340,2,((1,300),),1,F(1,2))
        self.assertEqual(stale,324)
        updated=stage_trace((300,340),(2,2),(1,),1)[2][1]
        self.assertNotEqual(stale,updated)
        self.assertEqual(updated,F(6220,19))

    def test_invalid_chain(self):
        for args in (([300],[],[],1),([300,340],[2,2],[],1),
                     ([300,340],[2,2],[1],0),([300,340],[2,2],[0],1),
                     ([-1],[2],[],1),([300],[0],[],1)):
            with self.subTest(args=args),self.assertRaises(ValueError):
                stage_trace(*args)
        with self.assertRaises(TypeError):
            stage_trace([300.0],[2],[],1)


if __name__ == "__main__":
    unittest.main()
