"""Verify the published replay as data, without running the compiler or an ELF."""
import hashlib
import json
from pathlib import Path
import unittest

from kernel.science import audit

HOST = audit.EVIDENCE / "kernel-review" / "hosted"


class HostedScienceReplay(unittest.TestCase):
    def test_immutable_replay(self):
        job = json.loads((HOST / "job.json").read_bytes())
        self.assertEqual((job["id"], job["run_id"], job["head_sha"]), (155950328317, 50541551890, "484caefec2fa79e6e8751b94589355a9e641f479"))
        self.assertEqual(job["labels"], ["ubuntu-24.04"])
        self.assertEqual((job["conclusion"], job["run_attempt"]), ("success", 1))
        self.assertEqual(job["html_url"], "https://github.com/Ephemeral6/OpenSciLang/actions/runs/50541551890/job/155950328317")
        steps = {row["name"]: row["conclusion"] for row in job["steps"]}
        for name in ("Verify source inventory and reference streams", "Replay the two reviewed executables"):
            self.assertEqual(steps[name], "success")
        for name in ("Check out pinned Rattle", "Check host, inputs and tools",
                     "Bootstrap and compare the native stages",
                     "Check new theorem outputs, verdicts and negative controls"):
            self.assertEqual(steps[name], "skipped")
        measured = json.loads((HOST / "replay.json").read_bytes())
        self.assertEqual(measured["commit"], job["head_sha"])
        self.assertEqual((measured["run"], measured["attempt"]), (str(job["run_id"]), "1"))
        self.assertEqual(measured["mode"], "replay")
        self.assertEqual((measured["theorems_rechecked"], measured["controls_compiled"]), (0, 0))
        reference = audit.audit()
        for key in ("baseline_sha256", "source_files", "control_inputs", "control_tree_sha256"):
            self.assertEqual(measured[key], reference[key])
        self.assertEqual(measured["streams"].keys(), reference["streams"].keys())
        for name, row in reference["streams"].items():
            self.assertEqual(measured["streams"][name],
                             {**row, "truncated_suffix_lengths": list(range(1, row["frame_bytes"]))})
        lines = (HOST / "SHA256SUMS").read_text("ascii").splitlines()
        self.assertEqual(lines, [hashlib.sha256((HOST / name).read_bytes()).hexdigest() + "  " + name
                                 for name in ("job.json", "replay.json")])
