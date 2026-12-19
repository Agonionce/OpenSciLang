import math
import unittest
from tools.oscillator_observer import cycle_integrals, fundamental_integral, largest_adjacent_difference

T0, HZ, FS, AMPLITUDE, A, B = 0.017, 9, 512, 1.3, .002, .001


def run(z, fs=FS):
    samples = [(i/fs, z(2*math.pi*HZ*(i/fs-T0))) for i in range(fs)]
    return cycle_integrals(samples, phase_zero=T0, drive_hz=HZ,
                           amplitude_n=AMPLITUDE, windows=4)


class ObservationTests(unittest.TestCase):
    def test_fundamental_plus_second_harmonic(self):
        exact = fundamental_integral(AMPLITUDE, A)
        z = lambda x: A*math.cos(x)+B*math.sin(2*x)
        errors = [max(abs(y-exact) for y in run(z, fs)) for fs in (512,1024)]
        self.assertLess(errors[0], 3e-5)
        self.assertLess(errors[1], errors[0]/2)

    def test_sine_half_frequency_pair_mean_blind_spot(self):
        exact = fundamental_integral(AMPLITUDE,A)
        alternating = 4*AMPLITUDE*B/3
        obs = run(lambda x: A*math.cos(x)+B*math.sin(x/2))
        for i,y in enumerate(obs):
            self.assertAlmostEqual(y, exact+(-1 if i%2==0 else 1)*alternating,
                                   delta=3e-5)
        self.assertAlmostEqual(sum(obs)/4, exact, delta=3e-5)
        self.assertAlmostEqual(largest_adjacent_difference(obs), 2*alternating, delta=6e-5)

    def test_cosine_half_frequency_is_diagnostic_blind_spot(self):
        z = lambda x: A*math.cos(x)+B*math.cos(x/2)
        self.assertNotEqual(z(0), z(2*math.pi))
        self.assertLess(largest_adjacent_difference(run(z)), 3e-5)
        self.assertIsNone(largest_adjacent_difference([0]))

    def test_orientation_zero_and_units(self):
        # Convert raw millimetres exactly once at ingestion.
        y = run(lambda x: (-2*math.cos(x))/1000)
        self.assertLess(y[0],0)
        self.assertAlmostEqual(y[0], -fundamental_integral(AMPLITUDE,.002), delta=3e-5)
        self.assertTrue(all(abs(j)<1e-15 for j in run(lambda x: .002)))

    def test_integer_sample_count_is_not_a_drive_window(self):
        self.assertAlmostEqual(1/HZ - 56/FS, 1/576)
        self.assertAlmostEqual(57/FS - 1/HZ, 1/4608)
        self.assertFalse(any(i/FS==T0+k/HZ for i in range(FS) for k in range(5)))

    def test_input_rejection(self):
        def integrate(s, **kw):
            args = dict(phase_zero=0, drive_hz=9, amplitude_n=1, windows=1)
            return cycle_integrals(s, **(args | kw))
        for case in ([(0,0),(.1,0)], [(0,0),(0,1),(.2,0)],
                     [(0,0),(.15,0),(.14,0)], [(0,0),(.1,float("nan"))], [(0,0),(.2,0)]):
            with self.subTest(case=case), self.assertRaises(ValueError):
                integrate(case)
        with self.assertRaises(ValueError):
            integrate([(0,0),(.05,.2),(.2,0)], drive_hz=0)
        with self.assertRaises(ValueError):
            integrate([(0,0),(.05,.2),(.2,0)], amplitude_n=0)


if __name__ == "__main__":
    unittest.main()
