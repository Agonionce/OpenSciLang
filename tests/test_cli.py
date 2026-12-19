"""End-to-end checks for a clean checkout and the distributed standalone artifact."""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tools.build_app import build, ROOT

STARTER = {"x024": [64], "velocity": [6, 11], "threshold": None}


def run(*args, stdin="", expected=0, app=None):
    command = [sys.executable, "-I", str(app)] if app else [sys.executable, "-m", "openscilang"]
    p = subprocess.run(command + list(args), cwd=app.parent if app else ROOT,
                       encoding="utf-8", input=stdin, capture_output=True, timeout=20)
    if p.returncode != expected:
        raise AssertionError((args, p.returncode, p.stdout, p.stderr))
    return p.stdout


class CliTests(unittest.TestCase):
    def test_replay(self):
        self.assertIn("256 / 257", run())
        rows = json.loads(run("replay", "--json"))["cases"]
        self.assertEqual([r["mismatches"] for r in rows], [256, 8, 0])
        self.assertEqual(sum(r["tested"] for r in rows), 131329)
        self.assertTrue(all(r["source"].startswith("https://") for r in rows))

    def test_grade(self):
        data = json.loads(run("grade", "-", "--json", stdin=json.dumps(STARTER)))
        self.assertEqual(data["correct"], 3)
        bad = {"x024": [128], "velocity": None, "threshold": [16, 16]}
        data = json.loads(run("grade", "-", "--json", stdin=json.dumps(bad), expected=1))
        self.assertEqual([r["verdict"] for r in data["cases"]],
                         ["not_a_witness", "miss", "false_alarm"])
        self.assertEqual(data["cases"][0]["observed"]["mismatch"], False)

    def test_bad_input(self):
        for raw in ["{}", "[]", json.dumps({**STARTER, "extra": 0}),
                    json.dumps({**STARTER, "velocity": [False, 0]}),
                    json.dumps({**STARTER, "x024": [257]}),
                    '{"x024":null,"x024":[64],"velocity":[6,11],"threshold":null}',
                    " " * 16384 + json.dumps(STARTER), "not json"]:
            run("grade", "-", stdin=raw, expected=2)
        run("grade", expected=2)
        run("prompt", "--seed", "-1", expected=2)
        run("prompt", "--seed", "2147483648", expected=2)

    def test_generated(self):
        prompt = run("prompt", "--lang", "zh", "--seed", "0")
        self.assertIn("整数", prompt)
        self.assertNotIn("mismatches", prompt)
        rows = json.loads(run("--seed", "0", "--json"))["cases"]
        self.assertEqual([r["id"] for r in rows], ["variant-0", "variant-1", "variant-2"])
        answers = {r["id"]: r["witness"] for r in rows}
        self.assertIsNone(answers["variant-1"])
        grade = run("grade", "-", "--seed", "0", "--json", stdin=json.dumps(answers))
        self.assertEqual(json.loads(grade)["correct"], 3)
        run("grade", "-", "--seed", "1", stdin=json.dumps(answers), expected=2)

    def test_paper_commands(self):
        self.assertIn("TSS", run("audit", "--demo"))
        self.assertIn("不符", run("audit", "--demo", "--lang", "zh"))
        self.assertEqual(json.loads(run("audit", "--demo", "--round", "truncate", "--json"))["error_range"],
                         [2911, 2940])
        self.assertIn("Choose one", run("source"))
        for argv in [("audit",), ("audit", "--demo", "-"), ("source", "../example"),
                     ("source", "--seed", "0"), ("replay", "--demo"), ("source", "--round", "half-up")]:
            run(*argv, expected=2)
        for raw in ['{"tn":1,"tn":1,"tp":1,"fp":0,"fn":0,"accuracy_pct":"100","tss":"1"}',
                    " " * 16385, "[]", "null"]:
            run("audit", "-", stdin=raw, expected=2)

    def test_reconstruct(self):
        text = "private class 1.00 1.00 1.00 9999\nsecond 1.00 1.00 1.00 9999"
        raw = run("reconstruct","-","--json","--check",stdin=text)
        self.assertNotIn("private",raw)
        self.assertNotIn("http",raw)
        self.assertEqual(json.loads(raw)["count"],2500)
        self.assertIn("zh/classification-report.html#r1/",
                      run("reconstruct","--demo","--lang","zh","--link"))
        conflict = text + "\naccuracy 0.95 19998"
        for options, status in [((),0),(("--check",),1)]:
            data = run("reconstruct","-","--json",*options,stdin=conflict,expected=status)
            self.assertEqual(json.loads(data)["status"],"incompatible")
        big = text.replace("9999","1000000000") + "\naccuracy 0.999 2000000000"
        data = run("reconstruct","-","--json","--check",stdin=big,expected=3)
        self.assertIsNone(json.loads(data)["count"])
        for args in [("reconstruct",),("reconstruct","--demo","-"),("reconstruct","--round","truncate","-"),
                     ("reconstruct","--seed","3","-"),("replay","--link"),("source","--check")]:
            run(*args, expected=2)
        for message in ["", "x"*16385, "hello", "private 1.01 0 1 5\nnext 1 1 1 5"]:
            run("reconstruct","-",stdin=message,expected=2)

    def test_three_class_reconstruction(self):
        example = ("reconstruct", "--classes", "3", "--demo", "--cell", "0", "1")
        result = json.loads(run(*example, "--json"))
        self.assertEqual((result["count"], result["min_errors"], result["max_errors"]), (11, 30, 30))
        self.assertNotIn("replay_url", result)
        self.assertEqual(result["cell"]["min_witness"][0], [90, 0, 10])
        self.assertEqual(result["cell"]["max_witness"][0], [90, 10, 0])
        zh = run(*example, "--lang", "zh", "--link")
        self.assertIn("最小值实例", zh)
        self.assertIn("zh/three-classes.html#t1/", zh)
        text = "private label 1.00 1.00 1.00 20\nB 1.00 1.00 1.00 20\nC 1.00 1.00 1.00 20"
        raw = run("reconstruct", "--classes", "3", "-", "--json", "--link", stdin=text)
        self.assertNotIn("private", raw)
        self.assertEqual(json.loads(raw)["count"], 1)
        for message, status in [(text + "\naccuracy 0.50 60", 1), (text.replace("20", "1000000000"), 3)]:
            result = json.loads(run("reconstruct", "-", "--classes", "3", "--cell", "0", "1",
                                    "--json", "--check", stdin=message, expected=status))
            self.assertNotIn("cell", result)
            self.assertIsNone(result["min"])
        for args in [("source", "--classes", "3"), ("reconstruct", "--demo", "--cell", "0", "1"),
                     (*example[:-1], "3"), (*example[:-1], "-1")]:
            run(*args, expected=2)

    def test_standalone(self):
        with tempfile.TemporaryDirectory() as tmp:
            app, second = (Path(tmp) / f"{n}.pyz" for n in ["OpenSciLang", "second"])
            build(app)
            build(second)
            self.assertEqual(app.read_bytes(), second.read_bytes())
            with self.assertRaises(FileExistsError):
                build(app)
            with zipfile.ZipFile(app) as archive:
                self.assertIn("LICENSE", archive.namelist())
                self.assertTrue(all(p.endswith(".py") or p == "LICENSE" for p in archive.namelist()))
            self.assertEqual(run("--json", app=app), run("--json"))
            for args in (("reconstruct","--demo","--json"), ("audit", "--demo", "--json"),
                         ("accuracy", "--demo", "--correct", "67", "--link", "--json"),
                         ("reconstruct", "--demo", "--classes", "3", "--cell", "1", "2", "--json"),
                         ("source", "boyle", "--lang", "zh")):
                self.assertEqual(run(*args, app=app), run(*args))
            text = Path(tmp) / "a report.txt"
            text.write_text("sky 1.00 1.00 1.00 9999\nnight 1.00 1.00 1.00 9999", encoding="utf-8-sig")
            self.assertIn("2500",run("reconstruct",str(text),app=app))
            answers = Path(tmp) / "answers.json"
            answers.write_text(json.dumps(STARTER), encoding="utf-8-sig")
            self.assertIn("答对 3/3", run("grade", str(answers), "--lang", "zh", app=app))
