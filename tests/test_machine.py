"""Check the published circuit14 evidence as data. No compiler or ELF is run."""
import json
from pathlib import Path
import struct
import unittest

from kernel import audit, verify, verify_machine as machine


ROOT = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "circuit14"
RUNS = (ROOT / "first", ROOT / "replay")


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=audit.unique)


def hashes(files):
    return {name: machine.digest(data) for name, data in files.items()}


class MachineEvidence(unittest.TestCase):
    def test_manifest_and_inputs(self):
        listed = (ROOT / "SHA256SUMS").read_text("ascii").splitlines()
        actual = [f"{verify.sha256(p)}  {p.relative_to(ROOT).as_posix()}"
                  for p in ROOT.rglob("*") if p.is_file() and p.name not in ("README.md", "SHA256SUMS")]
        self.assertEqual(sorted(listed), sorted(actual))
        library = read(ROOT / "library/receipt.json")
        self.assertEqual(library["inputs_sha256"], audit.inputs())
        inputs = audit.inputs() | machine.PROGRAM
        sources = {name: (verify.KERNEL / name).read_bytes() for name in inputs}
        self.assertEqual(hashes(sources), inputs)
        packages = set()
        for run in RUNS:
            receipt = read(run / "receipt.json")
            self.assertEqual(receipt["event"], "local_circuit14_program_check")
            self.assertEqual(receipt["rattle"], verify.PIN)
            self.assertEqual(receipt["bazel"], audit.BAZEL)
            self.assertEqual(receipt["machine"], "x86_64")
            self.assertEqual(receipt["compiler_sha256"], library["compiler_sha256"])
            self.assertEqual(receipt["driver_sha256"], verify.sha256(Path(machine.__file__)))
            self.assertEqual(receipt["flags"], machine.FLAGS)
            self.assertIn("--define=checked=off", receipt["flags"])
            self.assertEqual(receipt["inputs_sha256"], hashes(sources))
            for case in ("positive", "call", "claim"):
                record = receipt[case]
                package = record["package"]
                self.assertNotIn(package, packages)
                packages.add(package)
                stage = machine.replace_one(sources, "machine/BUILD.bazel",
                                            "//openscilang_kernel:", f"//{package}:")
                if case != "positive":
                    stage = machine.replace_one(stage, *machine.CONTROLS[case])
                self.assertEqual(record["staged_sha256"],
                                 hashes({k: stage[k] for k in machine.PROGRAM}))

    def test_fresh_actions_and_matching_outputs(self):
        first = read(RUNS[0] / "receipt.json")["positive"]
        for run in RUNS:
            receipt = read(run / "receipt.json")
            pos = receipt["positive"]
            pkg = pos["package"]
            rows = read(run / "actions.selected.json")
            self.assertEqual(machine.action_chain(rows, pkg, pos["elf_sha256"]), pos["actions"])
            self.assertEqual(len(rows), 5)
            self.assertEqual(pos["bazel_exit"], 0)
            self.assertEqual(pos["log_sha256"], verify.sha256(run / "positive.txt"))
            self.assertIn(f"Target //{pkg}/machine:circuit14 up-to-date:",
                          (run / "positive.txt").read_text("utf-8"))
            self.assertEqual((pos["exit_status"], pos["stdout_bytes"], pos["stderr_bytes"]), (14, 0, 0))
            for key in ("elf_sha256", "elf_bytes", "entry", "theorem_sha256"):
                self.assertEqual(pos[key], first[key])
            self.assertGreater(int(pos["entry"], 16), 0)
            self.assertRegex(pos["execution_log_sha256"], r"^[0-9a-f]{64}$")

            # Match paths and digests across actions, regardless of scheduling order.
            by_key = {(r["targetLabel"], r["mnemonic"]): r for r in rows}
            lib, app = f"//{pkg}:openscilang", f"//{pkg}/machine:circuit14"
            verdict = by_key[app, "RattleVerdict"]
            args = verdict["commandArgs"]
            self.assertTrue(args[0].endswith("/rattle"))
            for row in rows:
                if row["mnemonic"] != "RattlePublish":
                    tool, = [i["digest"] for i in row["inputs"] if i["path"] == args[0]]
                    self.assertEqual(tool["hash"], receipt["compiler_sha256"])
                    self.assertEqual(tool["hashFunctionName"], "SHA-256")
            typing = by_key[lib, "RattleTyping"]
            theorem, = by_key[lib, "RattleTheorem"]["actualOutputs"]
            self.assertIn(theorem, typing["inputs"])
            program, = by_key[app, "RattleTheorem"]["actualOutputs"]
            self.assertEqual(program["digest"]["hash"], pos["theorem_sha256"])
            typed, = typing["actualOutputs"]
            for item in (program, typed):
                self.assertIn(item, verdict["inputs"])
                self.assertIn(item["path"], args)
            image, = verdict["actualOutputs"]
            publish = by_key[app, "RattlePublish"]
            self.assertIn(image, publish["inputs"])
            binary, = publish["actualOutputs"]
            self.assertEqual(binary["digest"], image["digest"])
            self.assertEqual(int(binary["digest"]["sizeBytes"]), pos["elf_bytes"])

    def test_malformed_action_chain_is_rejected(self):
        run = RUNS[0]
        pos = read(run / "receipt.json")["positive"]
        rows = read(run / "actions.selected.json")
        verdict = next(r for r in rows if r["mnemonic"] == "RattleVerdict")
        for changes in ({"cacheHit": True}, {"exitCode": 1}, {"actualOutputs": []},
                        {"commandArgs": [a for a in verdict["commandArgs"] if a != "--no-fallback"]}):
            changed = [r if r is not verdict else r | changes for r in rows]
            with self.subTest(changes=list(changes)), self.assertRaises(ValueError):
                machine.action_chain(changed, pos["package"], pos["elf_sha256"])

    def test_controls_reject_unrelated_errors(self):
        for run in RUNS:
            receipt = read(run / "receipt.json")
            for case in ("call", "claim"):
                control = receipt[case]
                pkg = control["package"]
                # These logs are redacted. SHA256SUMS covers the public copies.
                text = (run / f"{case}.txt").read_text("utf-8")
                self.assertEqual(control["matched"], list(machine.EXPECTED[case]))
                machine.check_rejection(case, control["bazel_exit"], text, pkg)
                unrelated = f"Checking the theorem of //{pkg}/machine:circuit14 failed: syntax error"
                for rc, log in [(0, text), (1, unrelated), (1, text.replace(pkg, "other"))] + [
                        (1, text.replace(marker, "")) for marker in control["matched"]]:
                    with self.assertRaises(ValueError):
                        machine.check_rejection(case, rc, log, pkg)

    def test_elf_entry_requires_file_backed_executable_segment(self):
        # Synthetic header and one PT_LOAD. No executable instructions.
        data = bytearray(128)
        data[:7] = b"\x7fELF\x02\x01\x01"
        struct.pack_into("<HHIQQ", data, 16, 3, 62, 1, 0x1000, 64)
        struct.pack_into("<HHH", data, 52, 64, 56, 1)
        struct.pack_into("<IIQQQQQQ", data, 64, 1, 5, 120, 0x1000, 0, 8, 8, 1)
        self.assertEqual(machine.elf_entry(data), "0x1000")
        dynamic = data + bytearray(56)
        struct.pack_into("<H", dynamic, 56, 2)
        struct.pack_into("<Q", dynamic, 72, 176)
        struct.pack_into("<I", dynamic, 120, 3)
        with self.assertRaisesRegex(ValueError, "PT_INTERP"):
            machine.elf_entry(dynamic)
        for offset, fmt, value in [(4, "B", 1), (5, "B", 2), (16, "H", 2), (18, "H", 183),
                                   (24, "Q", 0x1008), (54, "H", 32), (56, "H", 2),
                                   (64, "I", 3), (68, "I", 4), (72, "Q", 121)]:
            bad = data.copy()
            struct.pack_into("<" + fmt, bad, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                machine.elf_entry(bad)
