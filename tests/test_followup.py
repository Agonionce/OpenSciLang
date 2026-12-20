"""Replay public summary arithmetic and a real Swarm subprocess offline."""
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as F
from unittest.mock import patch

import swarm
from tools import followup

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "audits/claude-gg-233"
SPEC = importlib.util.spec_from_file_location("paired", PILOT / "worker.py")
paired = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(paired)
PUBLIC = json.loads((PILOT / "trail.json").read_bytes())
ID = PUBLIC["target"]["id"]


class ContrastTests(unittest.TestCase):
    def test_independent_integration(self):
        # Simpson integration of the Student density in t, independent of
        # the worker's polynomial integral in the transformed variable.
        def p(t):
            n = 1024
            scale = math.gamma(7.5) / (math.gamma(7) * math.sqrt(14*math.pi))
            def density(i):
                return scale * (1 + (i*t/n)**2/14)**(-7.5)
            middle = sum((2 + 2*(i % 2))*density(i) for i in range(1, n))
            return 1 - 2*t/(3*n)*(density(0) + middle + density(n))
        for t in [0, 1.68, 2.37398035956573, 3.351964914764]:
            self.assertAlmostEqual(paired.tail(t), p(t), places=10)
        self.assertAlmostEqual(p(paired.critical()), .05, places=10)
        self.assertEqual(round(paired.critical(), 3), 2.145)

    def test_printed_counterexample_and_rounding_bounds(self):
        d, a, b = F(".42"), F(".12"), F(".13")
        self.assertAlmostEqual(paired.boundary(d, a, b), -.22586249, places=7)
        fixed = paired.probability(d, a, b, 0)
        self.assertGreater(fixed, .0324)
        self.assertLess(fixed, .03245)
        alternative = [F(s) for s in ("1.016", ".124", ".604", ".134")]
        self.assertEqual(tuple(f"{float(x):.2f}" for x in alternative), paired.PRINTED)
        x, s, y, t = alternative
        self.assertLess(paired.probability(d, a, b, F("-.2")), .05)
        self.assertGreater(paired.probability(x-y, s, t, F("-.2")), .05)
        lo, hi = paired.envelope(d, a, b)
        self.assertAlmostEqual(lo, -.39459797, places=7)
        self.assertAlmostEqual(hi, -.07978089, places=7)
        self.assertLess(hi, 0)
        with self.assertRaises(ValueError):
            paired.envelope(d, F(".01"), F("1"))


class FollowTests(unittest.TestCase):
    def test_binding_and_prefix(self):
        base = dict(PUBLIC, steps=PUBLIC["steps"][:1])
        for bad in [base, dict(PUBLIC, steps=PUBLIC["steps"][1:]),
                    dict(PUBLIC, target=dict(base["target"], version="new"))]:
            with self.assertRaises(ValueError):
                followup.extend(base, bad, "zh")
        with self.assertRaises(ValueError):
            followup.origin("note/../file", {}, 1)
        with self.assertRaisesRegex(ValueError, "pinned"):
            with patch("contribute._load", return_value=({}, b"stale")):
                followup.origin(ID, {}, 3)

    def test_no_self_certification_or_recycled_evidence(self):
        reply = dict(summary="text", artifact="never import this", limitations=["next?"],
                     evidence=["table 2"])
        self.assertNotIn("artifact", followup.observation(reply))
        for bad in [dict(reply, summary="[DEMO]"), dict(reply, evidence=[]),
                    dict(reply, check={"actor":"person"}), dict(reply, verdict="supported")]:
            with self.assertRaises(ValueError):
                followup.observation(bad)
        base = followup.trail("new", "claude-gg-233")
        log, result = followup.advance(base, reply, "en")
        self.assertEqual(result["route"]["role"], "modeler")
        with self.assertRaisesRegex(ValueError, "repeated evidence"):
            followup.advance(log, dict(reply, limitations=["same source?"]), "en")

    def test_replay_and_pause(self):
        # Use the executable and browser shape without dispatching a model.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def run(*opts, success=True):
                cp = subprocess.run([sys.executable, str(ROOT / "swarm.py"), "follow", ID,
                                     "--limitation", "3", *opts], cwd=root, capture_output=True,
                                    encoding="utf-8", timeout=45)
                self.assertEqual(cp.returncode, 0 if success else 2, cp.stderr)
                folder = Path(cp.stdout.splitlines()[0])
                self.assertEqual(folder.parent, ROOT / ".runs")
                self.assertTrue(folder.name.startswith("follow-"))
                self.addCleanup(shutil.rmtree, folder)
                return folder
            agent = ["--agent", sys.executable, str(PILOT / "worker.py")]
            first = run(*agent)
            def read(f):
                return json.loads(f.read_bytes())
            self.assertEqual(read(first/"next.json")["status"], "budget")
            self.assertEqual(read(first/"trail.json")["steps"], PUBLIC["steps"][:1])
            handoff = root / "return.json"
            handoff.write_bytes(swarm.encode(dict(PUBLIC, steps=PUBLIC["steps"][:2])))
            last = run("--rounds", "6", "--trail", first/"trail.json", "--return-from", handoff, *agent)
            self.assertEqual(read(last/"trail.json"), PUBLIC)
            self.assertEqual(read(last/"next.json")["status"], "waiting")
            self.assertEqual(read(last/"next.json")["rounds"], 3)
            self.assertEqual(read(last/"request-1.json")["feedback"]["actor"], "person")
            self.assertNotIn("draft", read(last/"request-1.json")["feedback"]["origin"])
            self.assertIn("Monkeypox966", (last/"feedback.html").read_text("utf-8"))
            paused = run("--trail", last/"trail.json", "--agent", "must-never-run")
            self.assertFalse(list(paused.glob("request-*.json")))
            self.assertEqual(read(paused/"next.json")["rounds"], 0)
            failed = run("--trail", first/"trail.json", "--agent", sys.executable,
                         "-c", "print('{}')", success=False)
            self.assertEqual(read(failed/"next.json")["status"], "failed")
            self.assertEqual(read(failed/"trail.json"), read(first/"trail.json"))
