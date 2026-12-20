"""Check the recorded Actions job against the science inputs without running Rattle or any ELF."""
from hashlib import sha256
import json
import tempfile
import unittest
from pathlib import Path

from kernel.science import audit, build

FOLDER = audit.EVIDENCE / "kernel-review" / "source"
JOB = 156061293183
RUN = 50576926014
COMMIT = "b9e4906c26591282876edae8a6ae7b3e76a6d0b5"
IDENTITY = {"run": str(RUN), "commit": COMMIT, "attempt": "1"}
FILES = ("job.json", "compiler.json", "offline.json", "source.json", "theorems.json", "rejections.json")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field in the science receipt")
    return obj


def load(name):
    return json.loads((FOLDER / name).read_bytes(), object_pairs_hook=unique)


class HostedScienceSource(unittest.TestCase):
    def test_source_job_and_compiler(self):
        job = load("job.json")
        self.assertEqual((job["run_id"], job["id"], job["run_attempt"], job["head_sha"]),
                         (RUN, JOB, 1, COMMIT))
        self.assertEqual(job["html_url"], f"https://github.com/Ephemeral6/OpenSciLang/actions/runs/{RUN}/job/{JOB}")
        self.assertEqual((job["status"], job["conclusion"], job["labels"]),
                         ("completed", "success", ["ubuntu-24.04"]))
        steps = {row["name"]: row["conclusion"] for row in job["steps"]}
        self.assertEqual(len(steps), len(job["steps"]))
        self.assertEqual(steps["Replay the two reviewed executables"], "skipped")
        for step in ("Verify source inventory and reference streams", "Check out pinned Rattle",
                     "Check host, inputs and tools", "Bootstrap and compare the native stages",
                     "Check new theorem outputs, verdicts and negative controls"):
            self.assertEqual(steps[step], "success")
        reference = audit.reference()
        outputs = ("build/stage4/rattle", "build/stage5/rattle", "build/rattle")
        self.assertEqual(load("compiler.json"), {
            "rattle": reference["rattle"],
            "sha256": {name: reference["compiler_sha256"] for name in outputs},
        })
        sums = (FOLDER / "SHA256SUMS").read_text("ascii").splitlines()
        self.assertEqual(sums, [sha256((FOLDER / name).read_bytes()).hexdigest() + "  " + name
                               for name in FILES])

    def test_all_source_targets_and_rejections(self):
        with tempfile.TemporaryDirectory() as tmp:
            baseline, controls, counts = audit.inputs(Path(tmp))
        self.assertEqual((len(counts), sum(counts.values()), len(controls)), (14, 70, 68))
        self.assertEqual(load("offline.json"), {**IDENTITY, **audit.audit()})
        self.assertEqual(load("source.json"), {
            **IDENTITY, "mode": "source", "flags": build.FLAGS,
            "rattle": baseline["rattle"], "compiler_sha256": baseline["compiler_sha256"],
            "baseline_sha256": audit.REFERENCE_SHA, "source_files": counts,
            "targets": 14, "rejections": 68,
        })
        theorems = load("theorems.json")
        rejections = load("rejections.json")
        self.assertEqual(len(theorems), 14)
        self.assertEqual(len(rejections), 68)
        expected = {}
        for item in baseline["kernels"]:
            name, theorem = item["kernel"], item["theorem_sha256"]
            app = "execution" in item
            actions = {"theorem": 2 if app else 1, "tests": 2 if app else 1,
                       "verdict": int(app), "failure": None, "theorem_sha256": theorem,
                       "verdict_sha256": item["execution"]["elf"] if app else None}
            row = {"kernel": name, "theorem_sha256": theorem, "actions": actions}
            if app:
                row["execution"] = {k: v for k, v in item["execution"].items() if k != "theorem_sha256"}
            expected[name] = row
        self.assertEqual({row["kernel"]: row for row in theorems}, expected)
        self.assertEqual({row["id"] for row in rejections}, set(controls))
        for row in rejections:
            key = row["id"]
            name = controls[key]["name"]
            app = name.endswith("_io")
            component = "app" if app else "library"
            target = name if app else "openscilang_" + name
            if key in {"301_0", "326_0", "326_1"}:
                component, target = "core", "openscilang_" + name[:-3] + "_core"
            with self.subTest(control=key):
                self.assertEqual(row, {
                    **controls[key], "id": key, "theorem": 2 if app else 1, "tests": 2 if app else 1,
                    "verdict": 0, "verdict_sha256": None,
                    "theorem_sha256": expected[name]["theorem_sha256"] if component == "core" else None,
                    "failure": {"component": component, "target": target,
                                "mnemonic": "RattleTheorem", "exitCode": 1},
                })
