"""Regression checks for the paper audit. Treat submissions as inert text."""
from base64 import b64decode
from hashlib import sha256
import json
from math import cos, log, pi, sin
from pathlib import Path
import unittest

from audits.layer.bar import closed_form, integrate, power
from audits.layer.followups import curved, straight

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "audits" / "layer"


class LayerTest(unittest.TestCase):
    def test_protocol(self):
        names = []
        for line in (AUDIT / "SHA256SUMS").read_text("utf-8").splitlines():
            digest, name = line.split("  ")
            names.append(name)
            self.assertEqual(sha256((AUDIT / name).read_bytes()).hexdigest(), digest, name)
        self.assertCountEqual(names, ["open.txt", "guided.txt", "protocol.md"])
        self.assertTrue((AUDIT / "guided.txt").read_bytes().startswith((AUDIT / "open.txt").read_bytes()))
        article = (AUDIT / "README.md").read_text("utf-8")
        for name in ("lime", "elm", "oak", "beech", "review-east", "review-west"):
            self.assertIn(f"]({name}.md)", article)
            self.assertTrue((AUDIT / f"{name}.md").is_file())

    def test_direct_integration(self):
        w = 200*pi
        exact = closed_form(w)
        reference = power(exact)[0]
        self.assertAlmostEqual(reference, 6.754906640350205e-7, delta=1e-18)
        previous = 1e-10
        for n in (32768, 65536, 131072):
            approx = integrate(w, steps=n)
            error = abs(power(approx)[0] - reference)
            self.assertLess(error, previous / 8)
            previous = error
            if n == 65536:
                self.assertLess(error, 1e-12)
                self.assertLess(abs(approx[0]-exact[0]), 3e-10)
                self.assertLess(abs(approx[1]-exact[1]), 3e-7)
        control = integrate(w, constant_impedance=True)
        self.assertLess(abs(control[0]), 1e-10)
        self.assertAlmostEqual(power(control, ratio=1)[1], 1, delta=1e-8)

    def test_energy_and_special_cases(self):
        for w in (1e-6, 0.001, 0.1, 4.0, 200*pi, 1e4):
            for ratio in (0.25, 0.9, 1, 1+1e-12, 2, 4):
                self.assertAlmostEqual(sum(power(closed_form(w, ratio), ratio)), 1, delta=2e-14)
            self.assertEqual(closed_form(w, 1), (0j, complex(cos(w), -sin(w))))
        for m in (1, 10, 101):
            reflection = power(closed_form(m*pi*log(2)))[0]
            self.assertAlmostEqual(reflection, 1/(1+16*m*m*pi*pi), delta=1e-15)
        for w in (0, -2, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                closed_form(w)
        with self.assertRaises(ValueError):
            integrate(200*pi, steps=128)

    def test_exploratory_controls(self):
        travel, local, product = straight()
        self.assertAlmostEqual(travel, 0.070710678119, delta=1e-12)
        self.assertAlmostEqual(local, 0.031582734, delta=1e-9)
        self.assertAlmostEqual(product, 0.007895684, delta=1e-9)
        approx, reference = curved(1)
        self.assertAlmostEqual(approx, reference, delta=2e-16)
        self.assertAlmostEqual(reference, 3.4657359e-8, delta=1e-15)
        self.assertEqual(curved(1, oblique=False), (0., 0.))

    def test_archived_notebook(self):
        data = (ROOT / "notebooks" / "layer.ipynb").read_text("utf-8")
        self.assertNotIn("Users" + "\\\\", data)
        cells = {cell["id"]: cell for cell in json.loads(data)["cells"]}
        self.assertEqual("".join(cells["solver"]["source"]).strip(),
                         (AUDIT / "bar.py").read_text("utf-8").strip())
        for cell in cells.values():
            if cell["cell_type"] == "code":
                self.assertTrue(cell["execution_count"])
                for output in cell["outputs"]:
                    self.assertNotEqual(output["output_type"], "error")
                    self.assertNotEqual(output.get("name"), "stderr")
        image = cells["plot"]["outputs"][0]["data"]["image/png"]
        self.assertEqual(b64decode(image), (AUDIT / "spectrum.png").read_bytes())
