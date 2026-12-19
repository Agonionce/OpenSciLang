"""Check the published cross-host Rattle reproduction bundle as data (no compiler/shell)."""
import hashlib
import json
from pathlib import Path
import re
import unittest

from kernel import audit, negative_control as control, replay_runtime, verify
from kernel import verify_machine as machine, verify_runtime as runtime


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "rattle" / "20261219T150019Z-cross-host"
COLD = ROOT / "evidence" / "rattle" / "circuit14" / "cold"
CIRCUIT_IO_REF = ROOT / "evidence" / "rattle" / "circuit-io"

PRIVACY_RE = re.compile(r"(/home/|/Users/|C:\\\\Users)", re.IGNORECASE)


def read_json(path: Path):
    return json.loads(path.read_bytes(), object_pairs_hook=audit.unique)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class CrossHostRattleBundle(unittest.TestCase):
    def test_manifest_and_privacy(self):
        listed = (BUNDLE / "SHA256SUMS").read_text("ascii").splitlines()
        actual = [
            f"{verify.sha256(p)}  {p.relative_to(BUNDLE).as_posix()}"
            for p in BUNDLE.rglob("*")
            if p.is_file() and p not in (BUNDLE / "README.md", BUNDLE / "SHA256SUMS")
        ]
        # Keep multiplicities strict while avoiding OS-dependent path ordering.
        self.assertCountEqual(listed, actual)
        self.assertEqual(len(listed), 26)
        for p in BUNDLE.rglob("*"):
            if p.is_file():
                self.assertFalse(p.is_symlink(), f"Symlink not allowed: {p}")
                text = p.read_text("utf-8")
                self.assertIsNone(PRIVACY_RE.search(text), f"Sensitive token in {p}")
        for redacted in (
            "bootstrap.public.txt",
            "environment.public.txt",
            "environment.verify.public.txt",
            "library/negative.stderr.public.txt",
            "circuit14/call.txt",
            "circuit14/claim.txt",
            "circuit_io/call.txt",
            "circuit_io/endian.txt",
            "circuit_io/status.txt",
        ):
            self.assertIn("$BUILD_ROOT", (BUNDLE / redacted).read_text("utf-8"))

    def test_bootstrap_stages_and_dependencies_match_author(self):
        summary = read_json(BUNDLE / "summary.json")
        cold_summary = read_json(COLD / "summary.json")
        self.assertEqual(summary["upstream"], verify.PIN)
        self.assertEqual(summary["library_baseline"], control.BASELINE)
        self.assertTrue(summary["bootstrap"]["stages_4_and_5_equal"])
        self.assertTrue(summary["all_seven_stage_artifacts_match_author"])
        self.assertEqual(
            (BUNDLE / "dependency-keys.txt").read_bytes(),
            (COLD / "dependency-keys.txt").read_bytes(),
        )
        self.assertEqual(len((BUNDLE / "dependency-keys.txt").read_text("ascii").splitlines()), 240)
        bootstrap_text = (BUNDLE / "bootstrap.public.txt").read_text("utf-8")
        self.assertIn("Stages 4 and 5 are equal.", bootstrap_text)
        self.assertIn("11 functions aren't compiled", bootstrap_text)

        ref_by_file = {row["file"]: row for row in cold_summary["compiler_comparison"]}
        self.assertEqual(len(summary["compiler_comparison"]), 7)
        compiler = read_json(BUNDLE / "library/receipt.json")["compiler_sha256"]
        for row in summary["compiler_comparison"]:
            ref = ref_by_file[row["file"]]
            self.assertTrue(row["equal_bytes"])
            self.assertEqual(row["author_sha256"], ref["rebuild_sha256"])
            self.assertEqual(row["reproduced_sha256"], ref["rebuild_sha256"])
            self.assertEqual(row["size"], ref["size"])
        self.assertEqual(
            (BUNDLE / "stages.sha256").read_text("ascii").splitlines(),
            [f"{compiler}  {name}" for name in audit.BINARIES],
        )

    def test_library_and_negative_control(self):
        lib_receipt = read_json(BUNDLE / "library/receipt.json")
        self.assertEqual(lib_receipt["event"], "local_library_build_passed")
        self.assertEqual(lib_receipt["rattle"], verify.PIN)
        self.assertEqual(lib_receipt["bazel"], audit.BAZEL)
        self.assertEqual(lib_receipt["inputs_sha256"], audit.inputs())
        self.assertEqual(lib_receipt, read_json(COLD / "library/receipt.json"))

        report = read_json(BUNDLE / "library/report.json")
        self.assertEqual(report["status"], "review_required")
        self.assertEqual(report["baseline"], control.BASELINE)
        self.assertEqual(report["rattle"], verify.PIN)
        self.assertEqual(report["verifier_sha256"], control.PINNED["verify.py"])
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["negative"]["exit_code"], 1)
        for side in ("positive", "negative"):
            self.assertTrue(report[side]["unchanged"])
            self.assertEqual(report[side]["compiler_sha256"], lib_receipt["compiler_sha256"])
        for key in ("positive.stdout", "positive.stderr"):
            self.assertEqual(
                verify.sha256(BUNDLE / "library" / (key + ".txt")),
                report["positive"]["logs_sha256"][key],
            )
        self.assertEqual(
            verify.sha256(BUNDLE / "library/negative.stdout.txt"),
            report["negative"]["logs_sha256"]["negative.stdout"],
        )
        code = control.snapshot()["src/lib.rt"]
        mutant = (BUNDLE / "library/mutant.rt").read_bytes()
        self.assertEqual(mutant, code.replace(control.BEFORE, control.AFTER))
        self.assertEqual(
            report["negative"]["inputs_sha256"],
            {**lib_receipt["inputs_sha256"], "src/lib.rt": sha256_bytes(mutant)},
        )
        neg_log = (BUNDLE / "library/negative.stderr.public.txt").read_text("utf-8")
        for marker in ("RattleTheorem", "goal returns, line 25", "specs.circuit i r1 r2", "r2 = args.r1"):
            self.assertIn(marker, neg_log)

    def test_circuit14_machine_verification(self):
        receipt = read_json(BUNDLE / "circuit14/receipt.json")
        ref = read_json(COLD / "program/receipt.json")
        sources = machine.sources()
        self.assertEqual(receipt["event"], "local_circuit14_program_check")
        self.assertEqual(receipt["rattle"], verify.PIN)
        self.assertEqual(receipt["bazel"], audit.BAZEL)
        self.assertEqual(receipt["machine"], "x86_64")
        self.assertEqual(receipt["flags"], machine.FLAGS)
        self.assertEqual(receipt["driver_sha256"], ref["driver_sha256"])
        self.assertEqual(receipt["compiler_sha256"], ref["compiler_sha256"])
        self.assertEqual(receipt["inputs_sha256"], {k: sha256_bytes(v) for k, v in sources.items()})

        pos = receipt["positive"]
        self.assertEqual(pos["bazel_exit"], 0)
        self.assertEqual(pos["log_sha256"], verify.sha256(BUNDLE / "circuit14/positive.txt"))
        self.assertEqual((pos["exit_status"], pos["stdout_bytes"], pos["stderr_bytes"]), (14, 0, 0))
        for key in ("elf_sha256", "elf_bytes", "entry", "theorem_sha256"):
            self.assertEqual(pos[key], ref["positive"][key])
        rows = read_json(BUNDLE / "circuit14/actions.selected.json")
        self.assertEqual(len(rows), 5)
        self.assertEqual(machine.action_chain(rows, pos["package"], pos["elf_sha256"]), pos["actions"])

        packages = {pos["package"]}
        for case in ("call", "claim"):
            rec = receipt[case]
            pkg = rec["package"]
            self.assertNotIn(pkg, packages)
            packages.add(pkg)
            staged = machine.replace_one(sources, "machine/BUILD.bazel", "//openscilang_kernel:", f"//{pkg}:")
            staged = machine.replace_one(staged, *machine.CONTROLS[case])
            self.assertEqual(
                rec["staged_sha256"],
                {k: sha256_bytes(staged[k]) for k in machine.PROGRAM},
            )
            self.assertEqual(rec["matched"], list(machine.EXPECTED[case]))
            machine.check_rejection(case, rec["bazel_exit"], (BUNDLE / f"circuit14/{case}.txt").read_text("utf-8"), pkg)

    def test_circuit_io_runtime_and_baremetal_replay(self):
        receipt = read_json(BUNDLE / "circuit_io/receipt.json")
        ref = read_json(CIRCUIT_IO_REF / "receipt.json")
        sources = runtime.sources()
        self.assertEqual(receipt["event"], "local_circuit_io_program_check")
        self.assertEqual(receipt["rattle"], verify.PIN)
        self.assertEqual(receipt["bazel"], audit.BAZEL)
        self.assertEqual(receipt["flags"], machine.FLAGS)
        self.assertEqual(receipt["compiler_sha256"], ref["compiler_sha256"])
        self.assertEqual(receipt["drivers_sha256"], ref["drivers_sha256"])
        self.assertEqual(receipt["inputs_sha256"], {k: sha256_bytes(v) for k, v in sources.items()})

        pos = receipt["positive"]
        self.assertEqual(pos["bazel_exit"], 0)
        self.assertEqual(pos["log_sha256"], verify.sha256(BUNDLE / "circuit_io/positive.txt"))
        for key in ("elf_sha256", "elf_bytes", "entry", "theorem_sha256", "examples"):
            self.assertEqual(pos[key], ref["positive"][key])
        self.assertEqual(pos["examples"]["full_frames"], len(replay_runtime.vectors()))
        rows = read_json(BUNDLE / "circuit_io/actions.selected.json")
        self.assertEqual(
            runtime.selected(rows, pos["package"], receipt["compiler_sha256"], pos["theorem_sha256"], pos["elf_sha256"]),
            rows,
        )

        packages = {pos["package"]}
        for case in runtime.CONTROLS:
            rec = receipt[case]
            pkg = rec["package"]
            self.assertNotIn(pkg, packages)
            packages.add(pkg)
            staged = runtime.stage(sources, pkg, case)
            self.assertEqual(rec["staged_sha256"], {k: sha256_bytes(v) for k, v in staged.items()})
            runtime.check_failure(pkg, case, rec["bazel_exit"], (BUNDLE / f"circuit_io/{case}.txt").read_text("utf-8"))

        bm = read_json(BUNDLE / "baremetal_replay.json")
        c14_pos = read_json(BUNDLE / "circuit14/receipt.json")["positive"]
        self.assertEqual(bm["arch"], "x86_64")
        self.assertEqual(bm["circuit14"]["elf_sha256"], c14_pos["elf_sha256"])
        self.assertEqual(bm["circuit14"]["elf_bytes"], c14_pos["elf_bytes"])
        self.assertEqual(bm["circuit14"]["entry"], c14_pos["entry"])
        self.assertEqual(bm["circuit14"]["exit_status"], 14)
        self.assertEqual(bm["circuit_io"], pos["examples"])


if __name__ == "__main__":
    unittest.main()
