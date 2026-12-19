"""Check an isolated installation without repository imports or a network."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from openscilang.cli import ask, questions
from tools.sync_skill import SKILL, outputs


class SkillTests(unittest.TestCase):
    def test_skill_is_current(self):
        for path, content in outputs():
            self.assertTrue(path.read_text(encoding="utf-8") == content,
                            "Run python tools/sync_skill.py")
        self.assertTrue((SKILL / "SKILL.md").read_text(encoding="utf-8").startswith(
            "---\nname: openscilang\ndescription: "))

    def test_isolated_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a project" / "openscilang"
            shutil.copytree(SKILL, path)
            script = path / "scripts" / "lab.py"

            def run(*args, answer="", status=0):
                p = subprocess.run([sys.executable, "-I", str(script), *args],
                                   input=answer, cwd=tmp, encoding="utf-8",
                                   capture_output=True, timeout=20)
                self.assertEqual(p.returncode, status, p.stderr)
                return p

            for lang in ("en", "zh"):
                self.assertEqual(run("prompt", "--lang", lang, "--seed", "42").stdout.strip(),
                                 ask(questions(42), lang))
            self.assertIn("2500", run("reconstruct","--demo","--lang","zh").stdout)
            conflict = "night 1.00 1.00 1.00 20\nday 1.00 1.00 1.00 20\naccuracy 0.50 40"
            bad = run("reconstruct","-","--check","--json",answer=conflict,status=1)
            self.assertEqual(json.loads(bad.stdout)["status"],"incompatible")
            invalid = run("reconstruct","-",answer=conflict.replace("1.00","9.00"),status=2)
            self.assertNotIn("night",invalid.stderr)
            self.assertIn("R. Boyle", run("source", "boyle", "--lang", "zh").stdout)
            self.assertIn("不符", run("audit", "--demo", "--lang", "zh").stdout)
            table = '{"tn":8,"fp":2,"fn":1,"tp":9,"accuracy_pct":"85.0","tss":"0.70"}'
            data = json.loads(run("audit", "-", "--json", answer=table).stdout)
            self.assertEqual(data["tss"]["exact"], "7/10")
            self.assertTrue(data["tss"]["matches"])
            raw = '{"x024":[128],"velocity":null,"threshold":[16,16]}'
            data = json.loads(run("grade", "-", "--json", answer=raw, status=1).stdout)
            self.assertEqual([case["verdict"] for case in data["cases"]],
                             ["not_a_witness", "miss", "false_alarm"])
            self.assertIn("需要这些键", run("grade", "-", answer="{}", status=2).stderr)
            reply = '{"variant-42":[3,133],"variant-43":null,"variant-44":[5,125]}'
            self.assertIn("3/3", run("grade", "-", "--seed", "42", answer=reply).stdout)
