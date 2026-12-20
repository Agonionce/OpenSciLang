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
                "__main__.py", "sources-en.jsonl", "sources-zh.jsonl", "review-template.html", "LICENSE",
                "tasks-en.jsonl", "tasks-zh.jsonl"})
        for name, data in release.replay(self.app).items():
            self.assertTrue((release.PILOT / name).read_text("utf-8") == data, name)
        raw = rows(release.PILOT / "first-answers.jsonl")
        self.assertEqual([r["id"] for r in raw], release.IDS)
        report = json.loads((release.PILOT / "summary.json").read_text("utf-8"))
        self.assertEqual(report["counts"], {"access": 0, "error": 0, "reply": 3, "missing": 0})
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(release.PILOT / "replay.py")],
                       cwd=self.work, stdout=subprocess.PIPE, check=True)

    def test_pilot_checks_error_order_under_optimization(self):
        # Exercise the real decision at 0.01 rad/s without repeating the integration.
        # Test both a tie and a reversal to distinguish > from >= and !=.
        probe = """
import sys
import unittest
sys.path.insert(0, sys.argv[1])
import replay

errors = {0.0: (0, 0), 0.10: (0.00095286, 0.00210528), 0.01: (2**-19, 2**-20)}
replay.pendulum = lambda speed, step: errors[speed]
replay.main()
for trig in (2**-20, 2**-21):
    errors[0.01] = (trig, 2**-20)
    with unittest.TestCase().assertRaisesRegex(ValueError, "^Pendulum expected smaller linear error"):
        replay.main()
"""
        for flag in ("-O", "-OO"):
            with self.subTest(flag=flag):
                result = subprocess.run([sys.executable, "-IB", flag, "-c", probe, str(release.PILOT)],
                                        cwd=self.work, capture_output=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.count("Heat, S1 sum"), 1)

    def test_arxiv_replay(self):
        report = release.replay(self.app, release.ARXIV)
        for name, data in report.items():
            self.assertTrue((release.ARXIV / name).read_text("utf-8") == data, name)
        self.assertEqual(json.loads(report["summary.json"])["outcomes"],
                         {f"discovery-{i}": "reply" for i in (2, 3, 4)})
        subprocess.run([sys.executable, "-I", "-X", "utf8", str(release.ARXIV / "replay.py")],
                       cwd=self.work, stdout=subprocess.PIPE, check=True)

    def test_handout_matches_both_public_editions(self):
        directory = release.ROOT / "prompts" / "discovery"
        for lang in ("en", "zh"):
            run = self.draw(lang, "--lang", lang, "--papers", "all")
            prompts = rows(run / "prompts.jsonl")
            self.assertEqual(len(prompts), 9)
            public = rows(directory / f"tasks-{lang}.jsonl")
            self.assertEqual([dict(id=r["id"], input=r["input"]) for r in prompts], public)
            for n, row in enumerate(prompts, 1):
                handout = (directory / f"{n:02}-{lang}.txt").read_text("utf-8")
                self.assertEqual((run / "prompts" / (row["id"] + ".txt")).read_bytes(), handout.encode())
                self.assertEqual(row["input"], handout)
        self.assertEqual(self.cli("--version").strip(), "paper-run-2")

    def test_handout_order_failures_and_translation_guard(self):
        run = self.draw("study", "--papers", "09", "1", "04")
        prompts = rows(run / "prompts.jsonl")
        ids = ["discovery-9", "discovery", "discovery-4"]
        self.assertEqual([r["id"] for r in prompts], ids)
        (run / "reply" / "discovery.txt").write_text("evidence", "utf-8")
        (run / "access" / "discovery-9.txt").write_text("private failure", "utf-8")
        self.cli("review", "study", "report", code=1)
        html = (self.work / "report" / "review.html").read_text("utf-8")
        data = json.loads(html.split('id="run-data" type="application/json">')[1].split("</script>")[0])
        self.assertNotIn("private failure", html)
        self.assertEqual([row["id"] for row in data["rows"]], ids)
        self.assertEqual([row["status"] for row in data["rows"]], ["access", "reply", "missing"])
        self.draw("other", "--papers", "09", "--lang", "zh")
        wrong = dict(id=ids[0], key=prompts[0]["key"], reply="different language")
        (self.work / "batch").write_text(json.dumps(wrong), "utf-8")
        self.cli("review", "other", "out", "--jsonl", "batch", code=2)

    def test_handout_selection_and_legacy_study(self):
        for args in (["all", "2"], ["1", "01"], ["10"], ["00"], ["1", "--seed", "0"],
                     ["1", "--count", "2"], ["1", "--ids", "boyle"]):
            self.draw("bad", "--papers", *args, code=2)
            self.assertFalse((self.work / "bad").exists())
        run = self.draw("legacy", "--ids", *release.IDS)
        path = run / "run.json"
        info = json.loads(path.read_text("utf-8"))
        info["version"] = "paper-run-1"
        path.write_text(json.dumps(info), "utf-8")
        self.cli("review", "legacy", "out", "--jsonl", str(release.PILOT / "first-answers.jsonl"))
        self.assertEqual((self.work / "out" / "summary.json").read_text("utf-8"),
                         (release.PILOT / "summary.json").read_text("utf-8"))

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
