"""Regression checks for the paper audit. Treat submissions as inert text."""
from base64 import b64decode
import copy
from dataclasses import asdict, astuple, dataclass
from hashlib import sha256
import importlib
import itertools
import json
from math import cos, log, pi, sin
from pathlib import Path
import pickle
import unittest

import audits.layer.bar as bar_module
from audits.layer.bar import BarAmplitudes, closed_form, integrate, power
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

    def test_power_impedance_semantics(self):
        w = 200*pi
        control = integrate(w, constant_impedance=True)
        self.assertIsInstance(control, BarAmplitudes)
        self.assertTrue(control.constant_impedance)
        self.assertEqual(control.ratio, 2.0)
        self.assertEqual(control.right_impedance_ratio, 1.0)
        control_r_p, control_t_p = power(control)
        self.assertLess(control_r_p, 1e-20)
        self.assertAlmostEqual(control_t_p, 1.0, delta=1e-8)
        self.assertAlmostEqual(control_r_p + control_t_p, 1.0, delta=1e-8)
        self.assertEqual(power(control, ratio=1), (control_r_p, control_t_p))
        with self.assertRaises(ValueError):
            power(control, ratio=2.0)

        graded_num = integrate(w, ratio=3.0, steps=131072)
        graded_exact = closed_form(w, ratio=3.0)
        for sample, tol in ((graded_num, 1e-8), (graded_exact, 1e-12)):
            self.assertIsInstance(sample, BarAmplitudes)
            self.assertFalse(sample.constant_impedance)
            self.assertEqual(sample.ratio, 3.0)
            self.assertEqual(sample.right_impedance_ratio, 9.0)
            r_p, t_p = power(sample)
            self.assertAlmostEqual(r_p + t_p, 1.0, delta=tol)
            self.assertEqual(power(sample, ratio=3.0), (r_p, t_p))
            with self.assertRaises(ValueError):
                power(sample, ratio=2.0)
            with self.assertRaises(ValueError):
                power(sample, ratio=1.0)
        self.assertAlmostEqual(power(graded_num)[0], power(graded_exact)[0], delta=1e-12)

        uniform = closed_form(w, 1)
        self.assertEqual(uniform.right_impedance_ratio, 1.0)
        self.assertEqual(power(uniform), (0.0, 1.0))
        with self.assertRaises(ValueError):
            power(uniform, ratio=2.0)

        # Backward compatibility: tuple unpacking, indexing, equality, and plain tuples.
        r, t = graded_num
        self.assertEqual((r, t), (graded_num[0], graded_num[1]))
        self.assertEqual(r, graded_num.reflection)
        self.assertEqual(t, graded_num.transmission)
        self.assertEqual(graded_num, (r, t))
        self.assertEqual(power((r, t), ratio=3.0), power(graded_num))
        default_exact = closed_form(w)
        r0, t0 = default_exact
        self.assertEqual(power((r0, t0)), power(default_exact))
        self.assertEqual(power((r0, t0), ratio=2.0), power(default_exact))

        # Attribute assignment/deletion is blocked via __setattr__/__delattr__.
        for attr, value in (
            ("ratio", 1.0),
            ("_ratio", 1.0),
            ("constant_impedance", False),
            ("_constant_impedance", False),
            ("right_impedance_ratio", 4.0),
        ):
            with self.assertRaises(AttributeError):
                setattr(control, attr, value)
            with self.assertRaises(AttributeError):
                delattr(control, attr)
        self.assertEqual(control.right_impedance_ratio, 1.0)
        self.assertEqual(power(control), (control_r_p, control_t_p))
        for bad_ratio in (0, -2.0, float("inf"), float("-inf"), float("nan"), True, False, 1e-200, 1e-180, 1e200, 10**400):
            with self.assertRaises(ValueError):
                BarAmplitudes(r0, t0, ratio=bad_ratio)
            with self.assertRaises(ValueError):
                BarAmplitudes(r0, t0, ratio=bad_ratio, constant_impedance=True)
            with self.assertRaises(ValueError):
                power((r0, t0), ratio=bad_ratio)
            with self.assertRaises(ValueError):
                power(default_exact, ratio=bad_ratio)
        for bad_flag in ("False", "", float("nan"), -1, 0, 1, None):
            with self.assertRaises(TypeError):
                BarAmplitudes(r0, t0, constant_impedance=bad_flag)
            with self.assertRaises(TypeError):
                integrate(4, steps=1024, constant_impedance=bad_flag)

        # Plain tuple conversion drops metadata and falls back to ratio=2.0;
        # tuple equality/hash ignore metadata by design.
        control_low = integrate(4, steps=1024, constant_impedance=True)
        self.assertAlmostEqual(power(control_low)[1], 1.0, delta=1e-6)
        self.assertAlmostEqual(power(tuple(control_low))[1], 4.0, delta=1e-5)
        alt_meta = BarAmplitudes(control_low[0], control_low[1], ratio=3.0, constant_impedance=False)
        self.assertEqual(control_low, alt_meta)
        self.assertEqual(hash(control_low), hash(alt_meta))
        self.assertNotAlmostEqual(power(control_low)[1], power(alt_meta)[1])

    def test_bar_amplitudes_dataclasses_and_single_iterable(self):
        @dataclass
        class Result:
            amplitudes: tuple

        samples = (
            closed_form(4.0, ratio=3.0),
            integrate(4.0, ratio=2.0, steps=1024, constant_impedance=True),
            closed_form(4.0, ratio=1.0),
        )
        for sample in samples:
            plain = (sample[0], sample[1])
            as_dict = asdict(Result(sample))
            self.assertEqual(as_dict, {"amplitudes": plain})
            self.assertIs(type(as_dict["amplitudes"]), tuple)
            self.assertNotIsInstance(as_dict["amplitudes"], BarAmplitudes)

            as_tuple = astuple(Result(sample))
            self.assertEqual(as_tuple, (plain,))
            self.assertIs(type(as_tuple[0]), tuple)
            self.assertNotIsInstance(as_tuple[0], BarAmplitudes)

            converted = BarAmplitudes(item for item in sample)
            self.assertEqual(converted, plain)
            self.assertIs(type(converted), tuple)
            self.assertNotIsInstance(converted, BarAmplitudes)

        # Single-iterable form rejects wrong lengths, non-iterables, strings/bytes, and kwargs.
        for bad_iterable in ((), (1,), (1, 2, 3), itertools.count()):
            with self.assertRaises(ValueError):
                BarAmplitudes(bad_iterable)
        for bad_arg in (1.0, 1 + 2j, None, "ab", b"ab", bytearray(b"ab")):
            with self.assertRaises(TypeError):
                BarAmplitudes(bad_arg)
        with self.assertRaises(TypeError):
            BarAmplitudes((0j, 1 + 0j), ratio=3.0)
        with self.assertRaises(TypeError):
            BarAmplitudes((0j, 1 + 0j), constant_impedance=True)

    def test_bar_amplitudes_copy_and_pickle(self):
        samples = (
            closed_form(4.0, ratio=3.0),
            integrate(4.0, ratio=2.0, steps=1024, constant_impedance=True),
            closed_form(4.0, ratio=1.0),
        )
        for sample in samples:
            expected_power = power(sample)
            clones = [
                copy.copy(sample),
                copy.deepcopy(sample),
                pickle.loads(pickle.dumps(sample)),
                *(pickle.loads(pickle.dumps(sample, protocol=p))
                  for p in range(pickle.HIGHEST_PROTOCOL + 1)),
            ]
            for clone in clones:
                self.assertIsInstance(clone, BarAmplitudes)
                self.assertEqual(clone, sample)
                self.assertEqual(clone.reflection, sample.reflection)
                self.assertEqual(clone.transmission, sample.transmission)
                self.assertEqual(clone.ratio, sample.ratio)
                self.assertIs(clone.constant_impedance, sample.constant_impedance)
                self.assertEqual(clone.right_impedance_ratio, sample.right_impedance_ratio)
                self.assertEqual(power(clone), expected_power)
                with self.assertRaises(AttributeError):
                    clone.ratio = 1.0

    def test_power_metadata_survives_reload_and_redefinition(self):
        @dataclass
        class Result:
            amplitudes: tuple

        # 1. importlib.reload(audits.layer.bar)
        saved_dict = dict(bar_module.__dict__)
        try:
            graded = bar_module.closed_form(4, 3)
            control = bar_module.integrate(4, steps=1024, constant_impedance=True)
            graded_power = bar_module.power(graded)
            control_power = bar_module.power(control)

            reloaded = importlib.reload(bar_module)
            self.assertNotIsInstance(graded, reloaded.BarAmplitudes)
            self.assertNotIsInstance(control, reloaded.BarAmplitudes)
            self.assertEqual(reloaded.power(graded), graded_power)
            self.assertAlmostEqual(sum(reloaded.power(graded)), 1.0, delta=1e-14)
            self.assertEqual(reloaded.power(graded, ratio=3.0), graded_power)
            with self.assertRaises(ValueError):
                reloaded.power(graded, ratio=2.0)

            self.assertEqual(reloaded.power(control), control_power)
            self.assertAlmostEqual(reloaded.power(control)[1], 1.0, delta=1e-6)
            self.assertEqual(reloaded.power(control, ratio=1.0), control_power)
            with self.assertRaises(ValueError):
                reloaded.power(control, ratio=2.0)

            # Pickling and copying pre-reload instances AFTER importlib.reload(bar)
            # across all pickle protocols preserves amplitudes, metadata, and power().
            for sample, expected_power in ((graded, graded_power), (control, control_power)):
                clones = [
                    copy.copy(sample),
                    copy.deepcopy(sample),
                    *(pickle.loads(pickle.dumps(sample, protocol=p))
                      for p in range(pickle.HIGHEST_PROTOCOL + 1)),
                ]
                for clone in clones:
                    self.assertIsInstance(clone, reloaded.BarAmplitudes)
                    self.assertEqual(clone, sample)
                    self.assertEqual(clone.reflection, sample.reflection)
                    self.assertEqual(clone.transmission, sample.transmission)
                    self.assertEqual(clone.ratio, sample.ratio)
                    self.assertIs(clone.constant_impedance, sample.constant_impedance)
                    self.assertEqual(clone.right_impedance_ratio, sample.right_impedance_ratio)
                    self.assertEqual(reloaded.power(clone), expected_power)

                plain = (sample[0], sample[1])
                as_dict = asdict(Result(sample))
                self.assertEqual(as_dict, {"amplitudes": plain})
                self.assertIs(type(as_dict["amplitudes"]), tuple)
                as_tuple = astuple(Result(sample))
                self.assertEqual(as_tuple, (plain,))
                self.assertIs(type(as_tuple[0]), tuple)
        finally:
            bar_module.__dict__.clear()
            bar_module.__dict__.update(saved_dict)

        # 2. Simulated notebook solver cell re-execution (separate and same-namespace)
        source = (AUDIT / "bar.py").read_text("utf-8")
        compiled = compile(source, str(AUDIT / "bar.py"), "exec")
        ns1 = {"__name__": "notebook_cell_1"}
        ns2 = {"__name__": "notebook_cell_2"}
        exec(compiled, ns1)
        exec(compiled, ns2)

        nb_graded = ns1["closed_form"](4, 3)
        nb_control = ns1["integrate"](4, steps=1024, constant_impedance=True)
        self.assertNotIsInstance(nb_graded, ns2["BarAmplitudes"])
        self.assertNotIsInstance(nb_control, ns2["BarAmplitudes"])
        self.assertEqual(ns2["power"](nb_graded), ns1["power"](nb_graded))
        self.assertAlmostEqual(sum(ns2["power"](nb_graded)), 1.0, delta=1e-14)
        self.assertEqual(ns2["power"](nb_control), ns1["power"](nb_control))
        self.assertAlmostEqual(ns2["power"](nb_control)[1], 1.0, delta=1e-6)
        with self.assertRaises(ValueError):
            ns2["power"](nb_graded, ratio=2.0)
        with self.assertRaises(ValueError):
            ns2["power"](nb_control, ratio=2.0)

        nb_ns = {"__name__": "notebook_same_ns"}
        exec(compiled, nb_ns)
        same_graded = nb_ns["closed_form"](4, 3)
        same_control = nb_ns["integrate"](4, steps=1024, constant_impedance=True)
        same_graded_power = nb_ns["power"](same_graded)
        same_control_power = nb_ns["power"](same_control)
        exec(compiled, nb_ns)

        self.assertNotIsInstance(same_graded, nb_ns["BarAmplitudes"])
        self.assertNotIsInstance(same_control, nb_ns["BarAmplitudes"])
        self.assertEqual(nb_ns["power"](same_graded), same_graded_power)
        self.assertEqual(nb_ns["power"](same_control), same_control_power)
        with self.assertRaises(ValueError):
            nb_ns["power"](same_graded, ratio=2.0)
        with self.assertRaises(ValueError):
            nb_ns["power"](same_control, ratio=2.0)
        for sample in (same_graded, same_control):
            plain = (sample[0], sample[1])
            as_dict = asdict(Result(sample))
            self.assertEqual(as_dict, {"amplitudes": plain})
            self.assertIs(type(as_dict["amplitudes"]), tuple)
            as_tuple = astuple(Result(sample))
            self.assertEqual(as_tuple, (plain,))
            self.assertIs(type(as_tuple[0]), tuple)

        # 3. Corrupt or inconsistent protocol metadata is rejected
        protocol = bar_module._AMPLITUDE_PROTOCOL
        corrupt_specs = [
            {"ratio": 3.0, "constant_impedance": False, "right_impedance_ratio": 4.0},
            {"ratio": 3.0, "constant_impedance": True, "right_impedance_ratio": 9.0},
            {"ratio": 2.0, "constant_impedance": "False", "right_impedance_ratio": 4.0},
            {"ratio": 1e-200, "constant_impedance": False, "right_impedance_ratio": 1.0},
            {"ratio": 1e200, "constant_impedance": False, "right_impedance_ratio": 1.0},
            {"ratio": "3.0", "constant_impedance": False, "right_impedance_ratio": 9.0},
            {"ratio": 2.0, "constant_impedance": False, "right_impedance_ratio": float("nan")},
            {"ratio": 2.0, "constant_impedance": False, "right_impedance_ratio": True},
            {"ratio": 2.0, "constant_impedance": False},
        ]
        for attrs in corrupt_specs:
            cls = type("CorruptAmplitudes", (tuple,), {"_bar_amplitudes_protocol": protocol, **attrs})
            with self.assertRaises(ValueError):
                power(cls((0j, 1 + 0j)))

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
