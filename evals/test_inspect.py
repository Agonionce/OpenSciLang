"""Optional integration tests. All model calls go to the in-process mockllm."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from inspect_ai.model import ContentReasoning, ContentText, ModelOutput, ModelUsage, get_model

if __package__:
    from .export_inspect import ROOT, VERSION, export, line, questions
    from .inspect_task import run
else:
    from export_inspect import ROOT, VERSION, export, line, questions
    from inspect_task import run


class FirstReply(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = self.folder / "answers.jsonl"

    def check(self, lang):
        checked = subprocess.run(
            ["node", "attempts.cjs", "check", lang, self.out],
            cwd=ROOT, capture_output=True,
        )
        self.assertEqual(checked.returncode, 1, checked.stderr)
        result = json.loads(checked.stdout)
        self.assertEqual(result["total"], 6)
        self.assertEqual(result["certificates"], 0)
        return [r["status"] for r in result["results"]]

    def test_default_mock(self):
        receipts = run("en", self.folder / "en")
        self.assertEqual(export("en", receipts, self.out), 6)
        self.assertEqual(self.check("en"), ["invalid"] * 6)
        with self.assertRaises(FileExistsError):
            run("en", receipts.parent)
        with self.assertRaises(FileExistsError):
            export("en", receipts, self.out)
        bad_dir = self.folder / "invalid-model"
        with self.assertRaises(ValueError):
            run("en", bad_dir, "mockllm/a,mockllm/b")
        self.assertFalse(bad_dir.exists())

    def test_one_call_errors_and_visible_text(self):
        calls = []
        reply = '  证明\r\n---CERTIFICATE---\r\n{"x":1.0,"x":2}  \n'

        def provide(messages, tools, tool_choice, config):
            calls.append(([m.text for m in messages], len(tools), config.max_retries,
                          config.num_choices))
            if len(calls) == 2:
                raise TimeoutError()
            if len(calls) == 3:
                raise RuntimeError("mock provider failure")
            output = ModelOutput.from_content(model="mockllm", content=[
                ContentReasoning(reasoning="TEST_PRIVATE_CHANNEL"),
                ContentText(text=reply),
            ])
            output.usage = ModelUsage()
            return output

        model = get_model("mockllm/fixture", custom_outputs=provide)
        receipts = run("zh", self.folder / "zh", model)
        expected = questions("zh")
        self.assertEqual(calls, [([q["input"]], 0, 0, 1) for q in expected])
        self.assertNotIn(b"TEST_PRIVATE_CHANNEL", receipts.read_bytes())
        # Only inspect the zip members of our own newly created local mock run.
        for path in (receipts.parent / "inspect").glob("*.eval"):
            with ZipFile(path) as archive:
                for name in archive.namelist():
                    self.assertNotIn(b"TEST_PRIVATE_CHANNEL", archive.read(name))
        self.assertEqual(export("zh", receipts, self.out), 6)
        rows = [json.loads(raw) for raw in self.out.read_bytes().splitlines()]
        for row, q, value in zip(rows, expected, [reply, "timeout", "error", reply, reply, reply]):
            field = "reply" if value == reply else "error"
            self.assertEqual(row, {"id": q["id"], "version": VERSION, "lang": "zh", field: value})
        self.assertEqual(self.check("zh"), ["invalid", "timeout", "error"] + ["invalid"] * 3)

    def test_partial_and_invalid_receipts(self):
        path = self.folder / "receipts.jsonl"
        first = dict(questions("en")[0], epoch=1, reply="broken")
        for bad in [
            line(first) * 2, line(dict(first, epoch=2)), line(dict(first, epoch=True)),
            line(dict(first, input="edited")), line(dict(first, id="other")),
            line(dict(first, error="timeout")), line(dict(first, reply=None)),
            line(dict(first, metadata=dict(first["metadata"], lang="zh"))),
            line(first).replace(b'"epoch":1', b'"epoch":2,"epoch":1'),
        ]:
            path.write_bytes(bad)
            with self.assertRaises(ValueError):
                export("en", path, self.out)
            self.assertFalse(self.out.exists())
        path.write_bytes(line(first))
        self.assertEqual(export("en", path, self.out), 1)
        self.assertEqual(self.check("en"), ["invalid"] + ["missing"] * 5)


if __name__ == "__main__":
    unittest.main()
