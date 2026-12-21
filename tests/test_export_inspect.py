"""Unit tests for evals.export_inspect and evals.inspect_task without Inspect AI."""
from contextlib import contextmanager
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

import evals
from evals import export_inspect as ei


@contextmanager
def _isolated_inspect_task(get_model_fn):
    ns = types.SimpleNamespace
    stubs = {
        "anyio": ns(fail_after=lambda s: None),
        "httpx": ns(TimeoutException=type("TimeoutException", (Exception,), {})),
        "inspect_ai": ns(Task=lambda **kw: kw, eval=lambda *a, **kw: [], task=lambda f: f),
        "inspect_ai.dataset": ns(Sample=lambda **kw: kw),
        "inspect_ai.model": ns(ModelOutput=object, ModelUsage=object, get_model=get_model_fn),
        "inspect_ai.solver": ns(Generate=object, Solver=object, TaskState=object, solver=lambda f: f),
    }
    with patch.dict(sys.modules, stubs), patch.dict(evals.__dict__):
        sys.modules.pop("evals.inspect_task", None)
        evals.__dict__.pop("inspect_task", None)
        yield importlib.import_module("evals.inspect_task")


class ExportInspectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_line_and_export_guards(self):
        reply = "中文 😀 " + chr(0xD800) + r" \ud800 " + chr(0xDFFF)
        encoded = ei.line({"id": "pulse-lock", "reply": reply})
        self.assertTrue(b"\\ud800" in encoded and b"\\udfff" in encoded)
        self.assertEqual(json.loads(encoded.decode("utf-8"))["reply"], reply)
        self.assertRaises(ValueError, ei.line, {"bad": float("nan")})
        self.assertRaises(ValueError, ei.line, {"bad": float("inf")})
        with patch.object(ei.subprocess, "check_output") as run:
            self.assertRaises(ValueError, ei.questions, "fr")
            run.assert_not_called()
        out, big = self.folder / "out.jsonl", self.folder / "big.jsonl"
        big.write_bytes(b" " * (ei.SOURCE_LIMIT + 1))
        with patch.object(ei, "questions") as q:
            self.assertRaises(ValueError, ei.export, "en", big, out)
            q.assert_not_called()
        self.assertFalse(out.exists())

    @unittest.skipUnless(shutil.which("node"), "Node is required")
    def test_export_lossless_surrogate_roundtrip(self):
        tasks = ei.questions("en")[:2]
        expected = {tasks[0]["id"]: "中文 😀 " + chr(0xD800) + r" \ud800 " + chr(0xDFFF),
                    tasks[1]["id"]: r"Literal \\ud800 and " + chr(0xDC00)}
        receipt, output = self.folder / "receipts.jsonl", self.folder / "exported.jsonl"
        receipt.write_text("".join(json.dumps(dict(t, epoch=1, reply=expected[t["id"]])) + "\n" for t in tasks), "utf-8")
        # Use the same valid input on both paths so size cannot mask a missing link check.
        with patch.object(Path, "is_symlink", lambda p: p == receipt), patch.object(
            Path, "open", side_effect=AssertionError("linked receipt was opened")
        ):
            self.assertRaises(ValueError, ei.export, "en", receipt, output)
        self.assertFalse(output.exists())
        self.assertEqual(ei.export("en", receipt, output), len(expected))
        self.assertEqual({r["id"]: r["reply"] for r in map(json.loads, output.read_text("utf-8").splitlines())}, expected)
        node = ('const fs=require("node:fs"),A=require("./web/research/attempts.js");'
                'const run=A.replay(new TextDecoder("utf-8",{fatal:true}).decode(fs.readFileSync(process.argv[1])),"en");'
                'process.stdout.write(JSON.stringify(Object.fromEntries(JSON.parse(process.argv[2]).map(i=>[i,run.reply(i)]))));')
        res = subprocess.run(["node", "-e", node, str(output), json.dumps(list(expected))],
                             cwd=ei.ROOT, capture_output=True, encoding="utf-8", check=True)
        self.assertEqual(json.loads(res.stdout), expected)

    def test_inspect_task_validation_before_mkdir(self):
        existing, dangling = self.folder / "existing", self.folder / "dangling"
        existing.mkdir()
        fail_model = Mock(side_effect=ValueError("unknown provider"))
        before = ("evals.inspect_task" in sys.modules, hasattr(evals, "inspect_task"))
        with _isolated_inspect_task(fail_model) as mod, patch.object(mod, "version", return_value=mod.INSPECT_VERSION):
            for lang, model in (("fr", "mockllm/model"), ("en", "a,b"), ("en", " ")):
                self.assertRaises(ValueError, mod.run, lang, self.folder / f"bad-{lang}", model)
            self.assertRaises(FileExistsError, mod.run, "en", existing, "openai/gpt-test")
            with patch.object(Path, "is_symlink", lambda p: p == dangling):
                self.assertRaises(FileExistsError, mod.run, "en", dangling, "openai/gpt-test")
            fail_model.assert_not_called()
            self.assertRaises(ValueError, mod.run, "en", self.folder / "provider-err", "badprovider/model")
            with patch.object(mod, "openscilang", side_effect=ValueError("bad")):
                self.assertRaises(ValueError, mod.run, "en", self.folder / "task-err", object())
            self.assertEqual([p.name for p in self.folder.iterdir()], ["existing"])
            fail_model.assert_called_once_with("badprovider/model")
        self.assertEqual(("evals.inspect_task" in sys.modules, hasattr(evals, "inspect_task")), before)
