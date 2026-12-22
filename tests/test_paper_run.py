"""Exercise the L5 distribution in clean directories, without network access."""
import json
from pathlib import Path
import shutil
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
                "tasks-en.jsonl", "tasks-zh.jsonl", "paper-en.txt", "paper-zh.txt"})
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
            self.assertEqual(json.loads((run / "run.json").read_text("utf-8"))["version"], "paper-run-3")
        self.assertEqual(self.cli("--version").strip(), "paper-run-3.1")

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

    @unittest.skipUnless(shutil.which("node"), "Node is required for the website comparison")
    def test_custom_papers_from_the_website(self):
        script = r"""
const P = require("./web/papers/paper-source.js");
const lang = process.argv[1];
const html = require("node:fs").readFileSync((lang==="zh"?"zh/":"")+"paper.html","utf8");
const template = html.split('<pre id="paper-'+lang+'" hidden>')[1].split("</pre>")[0].replace(/\r\n/g,"\n");
const ids = ["10.3847/1538-3881/ac8dee",P.example,"1109.4897v2","astro-ph/0206228v1",
             "10.1234/example(2):fig","math.AG/0301001v2"];
process.stdout.write(P.promptJSONL(P.listOf(ids),template));
"""
        for lang in ("en", "zh"):
            data = subprocess.check_output(["node", "-e", script, lang], cwd=release.ROOT)
            source = self.work / "private-bibliography.jsonl"
            source.write_bytes(data)
            prompts = rows(source)
            run = self.draw(lang, "--lang", lang, "--prompts", source)
            self.assertEqual([dict(id=r["id"], input=r["input"]) for r in rows(run / "prompts.jsonl")], prompts)
            for row in prompts:
                self.assertEqual((run / "prompts" / (row["id"] + ".txt")).read_bytes(), row["input"].encode())
            self.draw("wrong", "--lang", "zh" if lang == "en" else "en", "--prompts", source, code=2)
            source.unlink()  # A run is self-contained after preparation.
            for outcome, n in zip(("reply", "access", "error"), (1, 2, 3)):
                (run / outcome / f"paper-{n:02}.txt").write_bytes(("sample-" + outcome).encode())
            report = self.work / (lang + "-out")
            self.cli("review", run, report, code=1)
            summary = json.loads((report / "summary.json").read_bytes())
            self.assertEqual(summary["counts"], {"access": 1, "error": 1, "reply": 1, "missing": 3})
            html = (report / "review.html").read_text("utf-8")
            self.assertIn("sample-reply", html)
            for secret in ("private-model", "private-bibliography", "quiet-budget", "sample-access", "sample-error"):
                self.assertNotIn(secret, html)
            manifest = run / "run.json"
            info = json.loads(manifest.read_bytes())
            info["selection"]["references"].reverse()
            manifest.write_text(json.dumps(info), "utf-8")
            self.cli("review", run, "altered", code=2)

    @unittest.skipUnless(shutil.which("node"), "Node is required for the website comparison")
    def test_one_prompt_set_with_two_web_exports(self):
        script = r"""
const P = require("./web/papers/paper-source.js");
const lang = process.argv[1];
const template = require("node:fs").readFileSync("prompts/paper-"+lang+".txt","utf8").replace(/\r\n/g,"\n").trimEnd();
const items = P.listOf([P.example,"2612.27739v1","2612.27739v2"]);
const drafts = new Map([
  [items[0].url,[{kind:"reply",text:"A\n首答"},{kind:"error",text:"error-note"}]],
  [items[1].url,[{kind:"reply",text:"  "},{kind:"access",text:"access-note"}]],
  [items[2].url,[{kind:"reply",text:"A v2"},{kind:"reply",text:"B v2"}]]
]);
Promise.all([0,1].map(s=>P.agentJSONL(items,template,drafts,s))).then(files=>
  process.stdout.write(JSON.stringify([P.promptJSONL(items,template),...files])));
"""
        for lang in ("en", "zh"):
            files = json.loads(subprocess.check_output(["node", "-e", script, lang], cwd=release.ROOT))
            prompts, a, b = [self.work / (lang + suffix) for suffix in ("-prompts", "-a", "-b")]
            for file, data in zip((prompts, a, b), files):
                file.write_bytes(data.encode())
            self.assertEqual(rows(a)[0]["reply"], "A\n首答")
            self.assertEqual([r["id"] for r in rows(a)], ["paper-01", "paper-03"])
            for name, batch, outcomes in (("a", a, ["reply", "missing", "reply"]),
                                          ("b", b, ["error", "access", "reply"])):
                run = self.draw(lang + name, "--lang", lang, "--prompts", prompts)
                out = self.work / (lang + name + "-review")
                self.cli("review", run, out, "--jsonl", batch, code=1)
                report = json.loads((out / "summary.json").read_bytes())
                self.assertEqual(report["total"], 3)
                self.assertEqual(report["outcomes"], {f"paper-{n:02}": k for n, k in enumerate(outcomes, 1)})
                html = (out / "review.html").read_text("utf-8")
                self.assertIn(name.upper() + " v2", html)
                for private in ("error-note", "access-note", "A v2" if name == "b" else "B v2"):
                    self.assertNotIn(private, html)
            wrong = rows(b)
            wrong[1]["key"] = wrong[2]["key"]
            b.write_bytes(("\n".join(map(json.dumps, wrong)) + "\n").encode())
            self.cli("review", run, "wrong-edition", "--jsonl", b, code=2)

    @unittest.skipUnless(shutil.which("node"), "Node is required for the website comparison")
    def test_daily_papers_only_send_pinned_sources(self):
        script = r"""
const P = require("./web/papers/paper-source.js"), D = require("./web/papers/daily.js");
const ids = ["1109.4897v2","wrong","2612.23707","2612.23707","2612.22924","2612.27739","1109.4897"];
const {selected} = D.selection(D.parse(ids.map(id => ({paper:{id,title:"untrusted",summary:"https://example.com"}}))));
const template = require("node:fs").readFileSync("prompts/paper-"+process.argv[1]+".txt","utf8").replace(/\r\n/g,"\n").trimEnd();
process.stdout.write(P.promptJSONL(P.listOf(selected),template));
"""
        for lang in ("en", "zh"):
            path = self.work / f"daily-{lang}.jsonl"
            path.write_bytes(subprocess.check_output(["node", "-e", script, lang], cwd=release.ROOT))
            run = self.draw(lang, "--lang", lang, "--prompts", path)
            expected = ["2612.23707v1", "2612.22924v1", "2612.27739v1"]
            prepared = rows(run / "prompts.jsonl")
            self.assertEqual([r["input"].splitlines()[0] for r in prepared],
                             ["https://arxiv.org/abs/" + ident for ident in expected])
            for entry in prepared:
                self.assertNotRegex(entry["input"], r"untrusted|example\.com|1109\.4897|huggingface")

    def test_custom_export_limits_and_rejections(self):
        path = self.work / "export.jsonl"
        template = (release.ROOT / "prompts/paper-en.txt").read_text("utf-8").rstrip()

        def row(url, n=1):
            return dict(id=f"paper-{n:02}", input=url + "\n\n" + template.split("\n\n", 1)[1])

        def export(records):
            path.write_bytes(b"".join((json.dumps(r) + "\n").encode() for r in records))

        url = "https://doi.org/10.1234/A"
        records = [row(url + str(n), n) for n in range(1, 22)]
        for count in [1, 20]:
            export(records[:count])
            run = self.draw(str(count), "--prompts", path)
            self.assertEqual(len(rows(run / "prompts.jsonl")), count)
        self.draw("bad", "--prompts", path, "--seed", "1", code=2)
        self.draw("bad", "--prompts", path, "--papers", "1", code=2)
        for bad in [[], records, [row(url, 2)], [row(url), row(url.lower(), 2)], [dict(row(url), extra=True)],
                    [dict(row(url), input=row(url)["input"] + "\nExtra instructions")],
                    [row("https://example.org/10.1234/foo")], [row(url + "/../x")], [row(url + "%2F")],
                    [row("https://arxiv.org/abs/1109.4897v0")], [row("https://arxiv.org/abs/2013.01234")]]:
            export(bad)
            self.draw("bad", "--prompts", path, code=2)
            self.assertFalse((self.work / "bad").exists())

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
