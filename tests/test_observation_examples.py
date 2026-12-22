"""Check individual stages, nodes, beam identities and time labels."""
import json
import subprocess
import unittest
from fractions import Fraction
from pathlib import Path

from tools.check_observations import Mismatch, check
from tools.heat_hopscotch import shared_edge_exchange, stage_trace, thermal_budget


class ObservationExamples(unittest.TestCase):
    def assert_detected(self, reference, actual, control, changed, *, rtol=0):
        count = check(reference, reversed(actual), control=control, changed=changed, rtol=rtol)
        self.assertEqual(count, len(reference))
        with self.assertRaises(Mismatch):
            check(reference, control, rtol=rtol)

    def test_first_batch_uses_the_adjacent_cell(self):
        # Only the right end sees a gradient. At h/2, theta=1/4 the change
        # is -40 * (1/2) / (2 + (3/4)*(1/2)) = -160/19 K.
        batch = stage_trace((300, 300, 340), (2, 2, 2), (1, 1), 1)[1]
        keys = [("1", name) for name in ("left", "middle", "right")]
        reference = list(zip(keys, [300, 300, 340 - Fraction(160, 19)], strict=True))
        actual = list(zip(keys, batch, strict=True))
        # Reading t[-1] at the insulated left end couples it to the hot right end.
        control = [(keys[0], 300 + Fraction(160, 19)), *actual[1:]]
        self.assert_detected(reference, actual, control, [keys[0]])

    def test_shared_edge(self):
        # 40 W for half a second transfers 20 J. Treating it as 40 J
        # conserves the same total, even with unequal heat capacities.
        caps = (2, 4)
        temps = shared_edge_exchange((300, 340), caps, 1, Fraction(1, 2))
        wrong = (320, 330)
        keys = [("left",), ("right",)]
        self.assertEqual(thermal_budget(temps, caps), 1960)
        self.assertEqual(thermal_budget(wrong, caps), 1960)
        actual = list(zip(keys, temps, strict=True))
        control = list(zip(keys, wrong, strict=True))
        self.assert_detected([(("left",), 310), (("right",), 335)], actual, control, keys)

    def test_synthetic_beam_yaw_transpose(self):
        # Synthetic #483 case. At 45 degrees zenith and yaw the horizontal
        # factors are sin(45)*cos(45) = 1/2. Transposing yaw negates its sine.
        keys = [(f"B{i}",) for i in range(1, 5)]
        reference = list(zip(keys, [Fraction(5, 4), Fraction(9, 4)] * 2, strict=True))

        def project(sine_sign):
            # b^T R b with diagonal (4,1,1), Rxy=1, Rxz=Ryz=0 and bz^2=1/2.
            rows = []
            for key, (u, v) in zip(keys, [(1, 0), (0, 1), (-1, 0), (0, -1)], strict=True):
                x = Fraction(u + sine_sign * v, 2)
                y = Fraction(v - sine_sign * u, 2)
                rows.append((key, 4 * x**2 + 2 * x * y + y**2 + Fraction(1, 2)))
            return rows

        actual, control = project(1), project(-1)
        self.assertEqual([value for _, value in control], [Fraction(9, 4), Fraction(5, 4)] * 2)
        for rows in (actual, control):
            self.assertEqual(sum(value for _, value in rows), 7)
        # After cycling by one, a positional comparison would miss every change.
        self.assert_detected(reference, actual, control[1:] + control[:1], keys)

        def along_wind(rows, wy):
            # Opposite pairs isolate Rxy. Hold the known diagonal fixed.
            beams = dict(rows)
            b1, b2, b3, b4 = (beams[key] for key in keys)
            xy = (b2 + b4 - b1 - b3) / 2
            wx = Fraction(4, 5)
            return 4 * wx**2 + 2 * wx * wy * xy + wy**2

        wy = Fraction(3, 5)
        self.assertEqual(along_wind(actual, wy), Fraction(97, 25))
        self.assertEqual(along_wind(control, wy), Fraction(49, 25))
        # A second sign error in the wind direction hides the first one.
        self.assertEqual(along_wind(control, -wy), Fraction(97, 25))

    def test_gw170817_window_labels(self):
        # A 100 Hz sinusoid completes 25 cycles per rectangular window. Power = A^2/2.
        inputs = [(-16, 1), (-8, 2), (-4, 3), (0, 4), (4, 7), (8, 6), (16, 5)]
        reference = [(("H1", str(t)), a * a * 5e-45) for t, a in inputs]
        js = """
          const {examine} = require("./web/experiments/gw170817-model.js");
          const rows = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
          const wave = Array.from({length:1024}, (_,i) => Math.sin(2*Math.PI*100*i/4096));
          // A nonzero second stream at +4 s distinguishes 8 - 1 from 8 + 1 or 8.
          const v1 = {samples: rows.map(([t,a]) => wave.map(x => (t===4 ? 8 : a)*1e-22*x))};
          const v2 = {samples: rows.map(([t]) => wave.map(x => t===4 ? 1e-22*x : 0))};
          const data = {H1:{v1,v2}, rate:4096, gpsSecond:1187008881, firstSample:1081,
                        offsets:rows.map(([t]) => t)};
          console.log(JSON.stringify(examine(data, "H1", 0)));
        """
        output = subprocess.check_output(["node", "-e", js], input=json.dumps(inputs),
                                         cwd=Path(__file__).resolve().parents[1],
                                         encoding="utf-8", timeout=20)
        result = json.loads(output)
        pairs = zip(result["offsets"], result["values"], strict=True)
        actual = [(("H1", str(t)), power) for t, power in pairs]
        bad = dict(actual)
        a, b = ("H1", "4"), ("H1", "8")
        bad[a], bad[b] = bad[b], bad[a]
        center = ("H1", "0")
        strongest = max(p for key, p in bad.items() if key != center)
        self.assertEqual(result["ratio"], bad[center] / strongest)
        self.assert_detected(reference, actual, list(bad.items()), [a, b], rtol="1e-12")
