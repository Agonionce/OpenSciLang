"""Check individual stages, nodes and time labels in two existing models."""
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

    def test_gw170817_window_labels(self):
        # A 100 Hz sinusoid completes 25 cycles per rectangular window. Power = A^2/2.
        inputs = [(-16, 1), (-8, 2), (-4, 3), (0, 4), (4, 7), (8, 6), (16, 5)]
        reference = [(("H1", str(t)), a * a * 5e-45) for t, a in inputs]
        js = """
          const {examine} = require("./web/experiments/gw170817-model.js");
          const rows = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
          const wave = Array.from({length:1024}, (_,i) => Math.sin(2*Math.PI*100*i/4096));
          const v1 = {samples: rows.map(([,a]) => wave.map(x => a*1e-22*x))};
          const v2 = {samples: rows.map(() => Array(1024).fill(0))};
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
