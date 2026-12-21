"""The public comparison must replay without network, models or untrusted code."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from evals.paired import collect, reproduce

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "evals" / "paired"


class PairedTest(unittest.TestCase):
    def test_locked_protocol_and_rows(self):
        locked = (HERE / "SHA256SUMS").read_text("utf-8").splitlines()
        names = []
        for line in locked:
            digest, file = line.split("  ")
            names.append(file)
            self.assertEqual(sha256((HERE / file).read_bytes()).hexdigest(), digest)
        self.assertCountEqual(names, ("prompts.jsonl", "criteria.json", "protocol.md"))
        tasks = collect.questions(HERE / "prompts.jsonl")
        rubric = json.loads((HERE / "criteria.json").read_text("utf-8"))
        self.assertEqual([q["id"] for q in tasks], ["scan", "switch", "decay"])
        self.assertTrue(all(len(rubric[q["id"]]) == 4 for q in tasks))
        for line in (HERE / "FOLLOWUP").read_text("utf-8").splitlines():
            digest, file = line.split("  ")
            self.assertEqual(sha256((HERE / file).read_bytes()).hexdigest(), digest)
        for model in ("phi", "qwen", "phi-followup", "qwen-followup"):
            lines = (HERE / (model+".jsonl")).read_text("utf-8").splitlines()
            for task, raw in zip(tasks, lines, strict=True):
                result = json.loads(raw)
                self.assertEqual(result["id"], task["id"])
                self.assertEqual(result["input_sha256"], sha256(task["input"].encode()).hexdigest())
                self.assertIn(result["status"], ("complete", "timeout", "truncated", "error", "missing", "other"))
                if "reply" in result:
                    self.assertTrue(result["reply"].strip())
                    self.assertLessEqual(result["completion_tokens"], collect.SETTINGS["max_tokens"])
                else:
                    self.assertIn(result["status"], ("timeout", "error", "missing"))
                self.assertFalse(set(result)-{"id","input_sha256","status","reply","prompt_tokens","completion_tokens"})

    def test_reviewers_and_exploratory_checks(self):
        labels = []
        for name in ("rose", "sage"):
            report = json.loads((HERE / (name+".json")).read_text("utf-8"))
            values = []
            for key in ("scan", "switch", "decay"):
                for label in ("A", "B"):
                    cells = report[key][label]
                    self.assertEqual(len(cells), 4)
                    for verdict, reason in cells:
                        self.assertIn(verdict, ("supported","partial","missing"))
                        self.assertTrue(reason.strip())
                        values.append(verdict)
            self.assertEqual(values.count("partial"), 1)
            self.assertEqual(values[4], "partial")
            self.assertEqual(values.count("missing"), 23)
            labels.append(values)
        self.assertEqual(*labels)
        extra = json.loads((HERE / "followup-review.json").read_text("utf-8"))
        findings = [status for key in ("scan", "switch", "decay") for name in ("A","B")
                    for status, reason in extra[key][name] if reason.strip()]
        self.assertCountEqual(findings, ["partial"]*9+["missing"]*15)
        prompt, = collect.questions(HERE / "copy.jsonl")
        for model in ("qwen", "phi"):
            for mode in ("cpu","vulkan","2threads","alternate"):
                path = HERE / "checks" / (model+"-"+mode+".jsonl")
                row = json.loads(path.read_text("utf-8"))
                self.assertEqual(row["id"], "copy")
                self.assertEqual(row["input_sha256"], sha256(prompt["input"].encode()).hexdigest())
                target = prompt["input"].split("\n\n",1)[1].strip()
                self.assertEqual(row.get("reply","").strip() == target, mode in ("2threads","alternate"))
                if mode == "cpu":
                    self.assertEqual(row["status"], "timeout")

    def test_transport(self):
        choices = [{"finish_reason":"length", "message":{
            "role":"assistant", "content":"  Unedited answer.\n","reasoning_content":"omit"}}]
        with patch.object(collect.http.client, "HTTPConnection") as factory:
            server = factory.return_value
            r = server.getresponse.return_value
            r.status = 200
            r.read.return_value = json.dumps({"choices":choices, "usage":{"completion_tokens":3072}}).encode()
            result = collect.generate(8070, "one task")
            factory.assert_called_once_with("127.0.0.1", 8070, timeout=300)
            method, route, text, _ = server.request.call_args.args
            self.assertEqual((method, route), ("POST", "/v1/chat/completions"))
            self.assertEqual(json.loads(text), {"messages":[{"role":"user","content":"one task"}],
                             "temperature":0, "max_tokens":3072, "cache_prompt":False, "stream":False, "seed":42})
            self.assertEqual(result, {"status":"truncated", "reply":"  Unedited answer.\n", "completion_tokens":3072})
            r.read.return_value = b'invalid'
            self.assertEqual(collect.generate(8070, "x"), {"status":"error"})
            server.request.side_effect = TimeoutError("omit")
            self.assertEqual(collect.generate(8070, "x"), {"status":"timeout"})

    def test_keep_errors_and_refuse_replacement(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            output = Path(directory)/"results.jsonl"
            prompts = HERE / "prompts.jsonl"
            with patch.object(collect, "generate", return_value={"status":"missing"}) as generate:
                self.assertEqual(collect.collect(prompts, output, 8080), 1)
                self.assertEqual(len(output.read_text("utf-8").splitlines()), 3)
                with self.assertRaises(FileExistsError):
                    collect.collect(prompts, output, 8080)
                self.assertEqual(generate.call_count, 3)

    def test_witnesses(self):
        self.assertEqual(reproduce.scan(), {True:[36,64], False:[0,100]})
        self.assertEqual(reproduce.switches(), [1680,3780,1512,84])
        one, two = reproduce.decay()
        self.assertEqual(one[-1], "33/4")
        self.assertEqual(two[-1], "573/64")

    def test_witnesses_enforced_under_optimization(self):
        probe = "\n".join([
            "from fractions import Fraction; from unittest.mock import patch",
            "import sys, unittest; sys.path.insert(0, sys.argv[1])",
            "from evals.paired import reproduce as r; tc = unittest.TestCase()",
            "r.scan(); r.switches(); r.decay()",
            "negated = ((-3, -7, -2), (-2, -7, -3), (-6, -5, -1), (-1, -5, -6))",
            "tc.assertRaisesRegex(ValueError, 'positive', r.scan, negated)",
            "tc.assertRaisesRegex(ValueError, 'harmonics', r.scan, ((1, 1, 1),))",
            "with patch.object(r, 'comb', lambda n, k: 0): tc.assertRaises(ValueError, r.switches)",
            "with patch.object(r, 'F', lambda a, b=1: Fraction(a + 1, b)): tc.assertRaises(ValueError, r.decay)",
        ])
        for flag in ("-O", "-OO"):
            res = subprocess.run([sys.executable, "-IB", flag, "-c", probe, str(ROOT)],
                                 cwd=ROOT, capture_output=True, encoding="utf-8")
            self.assertEqual(res.returncode, 0, f"{flag}: {res.stderr}")
