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
            for args in (("audit", "--demo", "--json"), ("source", "boyle", "--lang", "zh")):
                self.assertEqual(run(*args, app=app), run(*args))
            answers = Path(tmp) / "answers.json"
            answers.write_text(json.dumps(STARTER), encoding="utf-8-sig")
            self.assertIn("答对 3/3", run("grade", str(answers), "--lang", "zh", app=app))
