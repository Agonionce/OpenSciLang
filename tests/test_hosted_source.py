"""Check stable output fields of the GitHub source rebuild against the local receipts."""
import hashlib
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "rattle"
HOST = EVIDENCE / "github-source"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"
COMMIT = "e5b8290a1aa32615fd2a38c71087e7b07abca2d9"


def read(name):
    return json.loads((EVIDENCE / name).read_bytes())


class HostedSource(unittest.TestCase):
    def test_job_and_stages(self):
        job = read("github-source/job.json")
        self.assertEqual((job["run_id"], job["id"], job["run_attempt"]), (50507746237, 155844964569, 1))
        self.assertEqual((job["head_sha"], job["conclusion"]), (COMMIT, "success"))
        self.assertEqual(job["labels"], ["ubuntu-24.04"])
        self.assertEqual([step["conclusion"] for step in job["steps"][:6]], ["success"] * 6)
        lines = (HOST / "stages.txt").read_text("utf-8").splitlines()
        events = [line.split("Z ", 1)[1] for line in lines]
        self.assertEqual([s for s in events if s.startswith("Stage ")], [f"Stage {i}" for i in range(6)])
        for target in ("stage4/rattle", "stage5/rattle", "rattle"):
            self.assertIn(f"{COMPILER}  build/{target}", events)
        names = ("job.json", "stages.txt", "library.json", "fixed.json", "runtime.json")
        expected = [hashlib.sha256((HOST / name).read_bytes()).hexdigest() + "  " + name for name in names]
        self.assertEqual((HOST / "SHA256SUMS").read_text("ascii").splitlines(), expected)

    def test_stable_fields(self):
        comparisons = [
            ("library", "circuit14/cold/library", []),
            ("fixed", "circuit14/cold/program", ["call", "claim"]),
            ("runtime", "circuit-io", ["call", "endian", "status"]),
        ]
        for name, reference, controls in comparisons:
            remote = read(f"github-source/{name}.json")
            local = read(reference + "/receipt.json")
            self.assertEqual(remote["compiler_sha256"], COMPILER)
            for key in ("event", "rattle", "compiler_sha256", "inputs_sha256", "bazel"):
                self.assertEqual(remote[key], local[key], (name, key))
            if not controls:
                continue
            runtime = name == "runtime"
            for key in ("flags", "machine", "drivers_sha256" if runtime else "driver_sha256"):
                self.assertEqual(remote[key], local[key], (name, key))
            self.assertNotEqual(remote["platform"], local["platform"])
            self.assertEqual(remote["positive"]["bazel_exit"], 0)
            keys = ["elf_sha256", "elf_bytes", "entry", "theorem_sha256",
                    "examples" if runtime else "exit_status"]
            for key in keys:
                self.assertEqual(remote["positive"][key], local["positive"][key], (name, key))
            for case in controls:
                self.assertEqual(remote[case]["bazel_exit"], 1, (name, case))
            if runtime:
                fixture = (EVIDENCE / "circuit-io" / "circuit_io.elf").read_bytes()
                self.assertEqual(hashlib.sha256(fixture).hexdigest(), remote["positive"]["elf_sha256"])
                self.assertEqual(remote["positive"]["examples"]["full_frames"], 1488)
            else:
                self.assertEqual(remote["positive"]["exit_status"], 14)
