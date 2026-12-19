"""Exercise the L5 distribution in clean directories, without network access."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from tools import package_paper_run as release


def rows(file):
    return [json.loads(line) for line in file.read_text("utf-8").splitlines()]


class PaperRunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.app = self.work / "papers.pyz"
        release.build(self.app)

    def cli(self, *args, code=0):
        proc = subprocess.run([sys.executable, "-I", "-X", "utf8", str(self.app), *args], cwd=self.work,
                              capture_output=True, encoding="utf-8")
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return proc.stdout

    def draw(self, name, *args, code=0):
        self.cli("prepare", name, "--model", "private-model", "--budget", "quiet-budget",
                 "--tools", "private-tools", *args, code=code)
        return self.work / name

    def test_public_replay_and_distribution(self):
        with ZipFile(self.app) as archive:
            self.assertEqual(set(archive.namelist()), {
                "__main__.py", "sources-en.jsonl", "sources-zh.jsonl", "review-template.html", "LICENSE"})
        for name, data in release.replay(self.app).items():
            self.assertTrue((release.PILOT / name).read_text("utf-8") == data, name)
        raw = rows(release.PILOT / "first-answers.jsonl")
        self.assertEqual([r["id"] for r in raw], release.IDS)
        report = json.loads((release.PILOT / "summary.json").read_text("utf-8"))
        self.assertEqual(report["counts"], {"access": 0, "error": 0, "reply": 3, "missing": 0})
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(release.PILOT / "replay.py")],
                       cwd=self.work, stdout=subprocess.PIPE, check=True)

    def test_reproducible_identical_sources_and_exact_prompts(self):
        draws = []
        for lang in ("en", "zh"):
            run = self.draw(lang, "--lang", lang, "--count", "79", "--seed", "19")
            prompts = rows(run / "prompts.jsonl")
            draws.append([r["id"] for r in prompts])
            pool = {r["id"]: r["input"] for r in rows(release.BOOK / f"sources-{lang}.jsonl")}
            self.assertCountEqual(draws[-1], pool)
            for item in prompts:
                self.assertEqual(set(item), {"id", "input", "key"})
                self.assertEqual(item["input"], pool[item["id"]])
                self.assertEqual((run / "prompts" / (item["id"] + ".txt")).read_text("utf-8"), item["input"])
        self.assertEqual(*draws)
        again = self.draw("again", "--seed", "19")
        self.assertEqual([r["id"] for r in rows(again / "prompts.jsonl")], draws[0][:3])

    def test_all_outcomes_and_no_model_or_failure_details(self):
        run = self.draw("study", "--count", "4")
        tasks = rows(run / "prompts.jsonl")
        raw = '</script><img src="https://example.org" onerror=alert(1)>\n中文 & control'
        for row, kind, note in zip(tasks, ("reply", "access", "error"), (raw, "private-source", "private-log")):
            (run / kind / (row["id"] + ".txt")).write_bytes(note.encode())
        self.cli("review", "study", "out", code=1)
        output = self.work / "out"
        text = (output / "review.html").read_text("utf-8")
        summary = (output / "summary.json").read_text("utf-8")
        for label in ("private-model", "quiet-budget", "private-tools", "private-source", "private-log"):
            self.assertNotIn(label, text + summary)
        self.assertNotIn("<img src=", text)
        self.assertNotIn("onerror", summary)
        data = json.loads(text.split('id="run-data" type="application/json">')[1].split("</script>")[0])
        self.assertEqual([row["reply"] for row in data["rows"]], [raw, "", "", ""])
        report = json.loads(summary)
        self.assertEqual(data["batch"], report["batch"])
        self.assertEqual(report["total"], 4)
        self.assertEqual(report["counts"], {"reply": 1, "access": 1, "error": 1, "missing": 1})
        self.cli("review", "study", "out", code=2)
        self.assertEqual((output / "summary.json").read_text("utf-8"), summary)
        (run / "error" / (tasks[0]["id"] + ".txt")).write_text("duplicate", encoding="utf-8")
        self.cli("review", "study", "again", code=2)

    def test_batch_rejects_cross_language_and_invalid_outcomes(self):
        self.draw("study", "--ids", release.IDS[0], "--lang", "zh")
        row = rows(self.work / "study" / "prompts.jsonl")[0]
        item = {"id": row["id"], "key": row["key"], "reply": "evidence"}
        line = json.dumps(item)
        for bad in [line + "\n" + line, '{"reply":"again",' + line[1:], '{"x":12}', '[]', 'null',
                    json.dumps(dict(item, id="unknown")), json.dumps(dict(item, access="none")),
                    json.dumps(dict(item, reply=" ")), json.dumps(dict(item, reply=12)),
                    json.dumps(dict(item, reply="x" * (128 * 1024 + 1))),
                    json.dumps(rows(release.PILOT / "first-answers.jsonl")[0])]:
            (self.work / "batch").write_text(bad, "utf-8")
            self.cli("review", "study", "out", "--jsonl", "batch", code=2)
            self.assertFalse((self.work / "out").exists())
        (self.work / "batch").write_text(line, "utf-8")
        self.cli("review", "study", "out", "--jsonl", "batch")
        first = (self.work / "out" / "summary.json").read_bytes()
        (self.work / "batch").write_text(json.dumps(dict(item, reply="new")), "utf-8")
        self.cli("review", "study", "new", "--jsonl", "batch")
        self.assertNotEqual(first, (self.work / "new" / "summary.json").read_bytes())

    def test_selection_integrity(self):
        for args in (["--ids", "missing"], ["--ids", "boyle", "boyle"], ["--count", "80"],
                     ["--count", "0"], ["--seed", "3", "--ids", "boyle"]):
            self.draw("bad", *args, code=2)
        run = self.draw("study", "--ids", "boyle")
        self.draw("study", "--ids", "boyle", code=2)
        self.cli("review", "study", "empty", code=1)
        prompt = run / "prompts" / "boyle.txt"
        prompt.write_text("changed", encoding="utf-8")
        self.cli("review", "study", "out", code=2)
        (run / "prompts.jsonl").write_text("[]", encoding="utf-8")
        self.cli("review", "study", "out", code=2)
