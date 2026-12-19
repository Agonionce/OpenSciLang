"""Check an isolated installation without repository imports or a network."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from openscilang.cli import ask, questions
from tools.sync_skill import ROOT, SKILL, archive, hosted_files, outputs


class SkillTests(unittest.TestCase):
    def test_directory_lists_the_portable_skill(self):
        config = json.loads((ROOT / "skills.sh.json").read_bytes())
        public = {p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")}
        self.assertEqual([name for group in config["groupings"] for name in group["skills"]],
                         sorted(public))
        self.assertIn(SKILL.name, public)

    def test_skill_is_current(self):
        for path, content in outputs():
            self.assertTrue(path.read_text(encoding="utf-8") == content,
                            "Run python tools/sync_skill.py")
        self.assertTrue((SKILL / "SKILL.md").read_text(encoding="utf-8").startswith(
            "---\nname: openscilang\ndescription: "))

    def test_site_install_matches_manual_install(self):
        folder = ROOT / ".well-known/agent-skills"
        for path, data in hosted_files():
            self.assertTrue(path.read_bytes() == data, "Run python tools/sync_skill.py")
        index = json.loads((folder / "index.json").read_bytes())
        self.assertEqual(index["$schema"], "https://schemas.agentskills.io/discovery/0.2.0/schema.json")
        entry, = index["skills"]
        self.assertEqual((entry["name"], entry["type"], entry["url"]),
                         ("openscilang", "archive", "openscilang.zip"))
        self.assertIn("description: " + entry["description"] + "\n",
                      (SKILL / "SKILL.md").read_text(encoding="utf-8"))
        payload = (folder / entry["url"]).read_bytes()
        self.assertEqual(entry["digest"], "sha256:" + sha256(payload).hexdigest())
        names = ["SKILL.md", "agents/openai.yaml", "references/audit.md", "scripts/lab.py", "LICENSE"]
        with ZipFile(BytesIO(payload)) as site, ZipFile(BytesIO(archive("openscilang/"))) as manual:
            self.assertCountEqual(site.namelist(), names)
            self.assertCountEqual(manual.namelist(), ["openscilang/" + name for name in names])
            for name in names:
                data = (SKILL / name).read_text(encoding="utf-8").encode()
                self.assertEqual(site.read(name), data)
                self.assertEqual(manual.read("openscilang/" + name), data)

    def test_site_install_links(self):
        site = "https://ephemeral6.github.io/OpenSciLang"
        command = f"npx skills add {site} --skill openscilang --agent "
        docs = (ROOT / "docs/lab.md").read_text(encoding="utf-8")
        for client in ("codex", "claude-code"):
            self.assertIn(command + client, docs)
        for readme, page in (("README.md", "research.html?lang=en"), ("README.zh-CN.md", "zh/research.html")):
            content = (ROOT / readme).read_text(encoding="utf-8")
            html = (ROOT / page.split("?")[0]).read_text(encoding="utf-8")
            self.assertIn(f"{site}/{page}#skill", content)
            anchor = "agent-skill" if readme == "README.md" else "agent-技能"
            self.assertIn(f"](#{anchor})", content.split("<details>", 1)[0])
            heading = "Agent skill" if readme == "README.md" else "Agent 技能"
            start = content.split("## " + heading + "\n", 1)[1].split("\n## ", 1)[0]
            for client in ("codex", "claude-code"):
                block = f"```sh\n{command}{client}\n```"
                self.assertIn(block, start)
                self.assertIn(block, docs)
            separator = "&" if "?" in page else "?"
            self.assertIn(f"{site}/{page}{separator}task=figure9#skill", start)
            self.assertIn("audit --demo --json", start)
            self.assertIn('<option value="figure9"', html)
            self.assertIn('./metrics.html#m1/nearest/2938/2475/150227', html)
            self.assertIn('<option value="site" selected', html)
            self.assertIn('<details id="skill">', html)
            self.assertIn(command + "codex", html)
            self.assertIn(f"{site}/.well-known/agent-skills/index.json", html)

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
            partial = json.loads(run("accuracy", "--n", "899", "--precision", "0.94",
                                     "--recall", "0.92", "--actual", "88", "--json").stdout)
            self.assertEqual(partial["best"], {"tp":81, "fp":5, "fn":7, "tn":806})
            self.assertEqual(partial["count"], 1)
            run("accuracy", "--demo", "--correct", "69", "--check", status=1)
            tri = json.loads(run("reconstruct", "--classes", "3", "--demo", "--cell", "0", "1", "--json").stdout)
            self.assertEqual((tri["count"], tri["cell"]["min"], tri["cell"]["max"]), (11, 0, 10))
            conflict = "night 1.00 1.00 1.00 20\nday 1.00 1.00 1.00 20\naccuracy 0.50 40"
            bad = run("reconstruct","-","--check","--json",answer=conflict,status=1)
            self.assertEqual(json.loads(bad.stdout)["status"],"incompatible")
            invalid = run("reconstruct","-",answer=conflict.replace("1.00","9.00"),status=2)
            self.assertNotIn("night",invalid.stderr)
            self.assertIn("R. Boyle", run("source", "boyle", "--lang", "zh").stdout)
            self.assertIn("不符", run("audit", "--demo", "--lang", "zh").stdout)
            demo = json.loads(run("audit", "--demo", "--json").stdout)
            self.assertEqual(demo["input"], {"tn": 149310, "fp": 463, "fn": 2475, "tp": 147752,
                                             "accuracy_pct": "99.02", "tss": "0.97"})
            self.assertTrue(demo["accuracy_pct"]["matches"])
            self.assertFalse(demo["tss"]["matches"])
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
