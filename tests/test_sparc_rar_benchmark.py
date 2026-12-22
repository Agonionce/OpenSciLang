import subprocess
import sys
import unittest
from math import inf
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import sparc_rar_benchmark as rar

# (y, slope) at x = 0.00832, 0.0215, 1 and 65.4, from a 60-digit mpmath
# numerical derivative of the Table 1 formulas, independent of the tool.
REFERENCE = {
    1: ((0.16183750094, -0.215811599938), (0.0890494750205, 4.54484439336), (1.67357598605, 0.695052600675), (59.0489019312, 0.956823564607)),
    2: ((0.169610233525, -0.152166887558), (0.0839315914625, -5.39016549416), (1.68527438093, 0.712835223134), (66.3963884166, 0.98499333412)),
    3: ((0.17418275565, -0.264315014349), (0.0898540460869, 3.99024286266), (1.69829291005, 0.703955047444), (87.7230643259, 1.24249449343)),
    4: ((0.162459413308, -0.178575672614), (0.09821038513, 4.02539177851), (1.69502431889, 0.73222010582), (68.2989078254, 0.971991094471)),
    5: ((0.184792539403, -0.217440464269), (0.115799146525, 2.29873788774), (1.72893460065, 0.704109915935), (47.7189614836, 0.854766950088)),
    6: ((0.10088283373, 0.47416357547), (0.153857712933, 0.748320491527), (1.64275827607, 0.682342462959), (76.8659497711, 1.31089665145)),
    7: ((0.0909785978762, 0.561435630392), (0.156343125379, 0.579973017111), (1.72217485783, 0.662227579435), (65.400000005, 0.999999998335)),
    8: ((0.0867369169527, 0.663035442124), (0.155836688476, 0.590814522801), (1.71909959464, 0.709935952647), (55.1749153575, 0.926717669403)),
    9: ((0.0893645420801, 0.573077353795), (0.154754948982, 0.584215929327), (1.70183538839, 0.685897435897), (76.6422541695, 1.42906503766)),
    10: ((0.0872952025423, 0.574249720701), (0.151957151246, 0.594354121314), (1.69255473406, 0.64503881635), (65.7299416204, 0.993657667636)),
}


class SparcRarBenchmarkTests(unittest.TestCase):
    def test_values_and_slopes_match_independent_reference(self):
        for rank, rows in REFERENCE.items():
            for x, expected in zip((0.00832, 0.0215, 1.0, 65.4), rows):
                for got, want in zip(rar.evaluate(rank, x), expected):
                    self.assertAlmostEqual(got / want, 1, delta=1e-10, msg=(rank, x))

    def test_rank2_slope_changes_sign_only_at_its_cusp(self):
        cusp = rar.MODELS[2].singular(*rar.MODELS[2].theta)
        self.assertAlmostEqual(cusp, 0.0225198886418848, places=14)
        for x in (rar.X_MIN, 0.02, cusp - 2e-9):
            self.assertLess(rar.evaluate(2, x)[1], 0)
        for x in (cusp + 2e-9, 0.1, 1.0, rar.X_MAX):
            self.assertGreater(rar.evaluate(2, x)[1], 0)
        # 75-digit decimal derivative 1.06e-9 above the cusp, next to the excluded gap.
        y, slope = rar.evaluate(2, 0.0225198897)
        self.assertAlmostEqual(y, 0.0229575344141181, places=10)
        self.assertAlmostEqual(slope / 146061.308002948, 1, delta=1e-7)

    def test_rank8_slope_keeps_the_square_root_term(self):
        # Without it the slope would be only 0.72 x / y.
        y, slope = rar.evaluate(8, 0.1)
        self.assertAlmostEqual(slope - 0.72 * 0.1 / y, 0.5 * 0.1 / (0.0982 ** 0.5 * y), places=12)

    def test_limits_match_the_curves_far_outside_the_data(self):
        for rank, model in rar.MODELS.items():
            s_low, s_high, floor, ratio = rar.limits(rank)
            y, slope = model.curve(1e-30, *model.theta)
            self.assertAlmostEqual(slope, s_low, delta=1e-6, msg=rank)
            self.assertAlmostEqual(y, floor, delta=1e-6, msg=rank)
            near, far = (model.curve(x, *model.theta) for x in (1e3, 1e4))
            if s_high == inf:
                self.assertGreater(far[1], 1.3 * near[1])
                self.assertGreater(far[0] / 1e4, near[0] / 1e3)
                self.assertEqual(ratio, inf)
            else:
                y, slope = model.curve(1e30, *model.theta)
                self.assertAlmostEqual(slope, s_high, delta=1e-6, msg=rank)
                self.assertAlmostEqual(y / 1e30, ratio, delta=2e-3, msg=rank)

    def test_limits_agree_with_table_b1_and_page_7(self):
        low = [rar.limits(rank)[0] for rank in rar.MODELS]
        high = [rar.limits(rank)[1] for rank in rar.MODELS]
        self.assertEqual(low, [0, 0, 0, 0, 0, 0.5, 0.52, 0, 2.14 / 4, 0.53])
        self.assertEqual(high, [1, 1, inf, 1, 0.42 * 2.14, inf, 1, 1, 0, 1])
        for rank in rar.MODELS:
            self.assertEqual(rar.evaluate(rank, rar.X_MIN)[1] < 0, rank <= 5)

    def test_rejects_x_outside_the_data_and_near_a_cusp(self):
        for x in (0.0083, 65.5, 0.0, -1.0, inf, float("nan")):
            with self.assertRaisesRegex(ValueError, "data range"):
                rar.evaluate(7, x)
        for rank in (1, 2, 3, 4, 5, 6):
            cusp = rar.MODELS[rank].singular(*rar.MODELS[rank].theta)
            for x in (cusp - 9e-10, cusp, cusp + 1e-16, cusp + 9e-10):
                with self.assertRaisesRegex(ValueError, "cusp"):
                    rar.evaluate(rank, x)

    def test_intervals_below_the_baryonic_line(self):
        expected = {1: (14.4937, 65.4), 5: (9.819, 65.4), 6: (9.302, 29.971), 8: (12.753, 65.4), 9: (9.339, 38.120)}
        for rank in rar.MODELS:
            band = rar.below_baryons(rank)
            if rank not in expected:
                self.assertIsNone(band, rank)
                continue
            for got, want in zip(band, expected[rank]):
                self.assertAlmostEqual(got, want, delta=1e-3, msg=rank)

    def test_at_most_one_band_for_every_supported_parameter_set(self):
        grid = [rar.BAND_MIN * (rar.X_MAX / rar.BAND_MIN) ** (i / 3000) for i in range(3001)]
        for rank, model in rar.MODELS.items():
            for theta in [model.theta, *rar.corners(rank)]:
                below = [False] + [model.curve(x, *theta)[0] < x for x in grid]
                self.assertLessEqual(sum(b and not a for a, b in zip(below, below[1:])), 1, (rank, theta))

    def test_rounding_flips_only_rank3(self):
        hits = {rank: sum(rar.below_baryons(rank, t) is not None for t in rar.corners(rank)) for rank in rar.MODELS}
        self.assertEqual(hits, {1: 8, 2: 0, 3: 2, 4: 0, 5: 16, 6: 4, 7: 0, 8: 4, 9: 4, 10: 0})

    def test_command_line(self):
        def run(*args):
            return subprocess.run([sys.executable, "-I", str(ROOT / "tools/sparc_rar_benchmark.py"), *args], capture_output=True, text=True)

        table = run()
        self.assertEqual(table.returncode, 0, table.stderr)
        self.assertEqual(len(table.stdout.splitlines()), 13)
        self.assertIn("rank  8  y = 1.7191 ", run("--at", "1").stdout)
        self.assertEqual(run("--at", "70").returncode, 2)


if __name__ == "__main__":
    unittest.main()
