"""Regression tests for audits/gw170817/replay.py."""
from contextlib import redirect_stdout
from importlib.util import find_spec
import io
import json
from pathlib import Path
import unittest

HAS_NUMPY = find_spec("numpy") is not None
if HAS_NUMPY:
    import numpy as np
    from audits.gw170817 import replay as gw

SLICES = Path(__file__).resolve().parents[1] / "audits" / "gw170817" / "slices.json"


@unittest.skipUnless(HAS_NUMPY, "optional numpy dependency")
class GW170817ReplayTests(unittest.TestCase):
    def test_one_boolean_cannot_change_the_strongest_control(self):
        data = json.loads(SLICES.read_bytes())
        a, b = (data["L1"][v]["samples"] for v in ("v1", "v2"))
        _, ratio = gw.measures(np.asarray(a) - np.asarray(b), 2, False)
        self.assertAlmostEqual(ratio, 103152.137495, places=4)
        # Promoting False to 0.0 here would reduce the ratio to about 0.054.
        b[0][512] = False
        with self.assertRaisesRegex(ValueError, "samples"):
            gw.replay(data)

    def test_replay_and_validation(self):
        data = json.loads(SLICES.read_bytes())
        buf = io.StringIO()
        with redirect_stdout(buf):
            gw.replay(data)
        lines = buf.getvalue().splitlines()
        self.assertEqual((len(lines), lines[0]), (13, "L1 v2 nonzero samples in gate core 819 / 819"))
        valid = np.tile(np.sin(2.0 * np.pi * 100.0 * np.arange(gw.N) / gw.RATE), (7, 1))
        for args in ((np.zeros((7, gw.N)), 0, False), (np.vstack([np.zeros((1, gw.N)), valid[1:]]), 0, False),
                     (np.tile(np.arange(gw.N, dtype=float), (7, 1)), 0, True),
                     (valid, 1, False), (valid, 2.5, False), (valid, float("nan"), False),
                     (valid, True, False), (valid, False, False), (valid, "2", False),
                     (np.where(np.arange(gw.N) == 10, float("nan"), valid), 0, False),
                     (np.ones((6, gw.N)), 0, False), (np.ones((7, gw.N), dtype=bool), 0, False)):
            with self.assertRaises(ValueError):
                gw.measures(*args)
        with self.assertRaises(TypeError):
            gw.measures(valid, 0, 1)
        with np.errstate(over="ignore"), self.assertRaises(ValueError):
            gw.measures(valid * 1e200, 0, False)
        for field, val in (("gpsSecond", gw.GPS + 1), ("rate", gw.RATE // 2),
                           ("firstSample", gw.NEAREST - 511), ("offsets", [*gw.OFFSETS[:3], False, *gw.OFFSETS[4:]])):
            with self.assertRaises(ValueError):
                gw.replay(dict(data, **{field: val}))
        data["L1"]["v2"]["samples"][3][512] = float("nan")
        with self.assertRaises(ValueError):
            gw.replay(data)
