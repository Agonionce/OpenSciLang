"""Check public records as data. Replay only a pinned fixture on GitHub's Linux runner."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
import unittest

from kernel import audit, replay_runtime, verify, verify_machine, verify_runtime


TOP = Path(__file__).resolve().parents[1]
RUN = TOP / "evidence/rattle/circuit-io"
IMAGE = RUN / "circuit_io.elf"
ELF = "aa471c24047afca65a3753cd2d6354b27fc5801a517128165719fd80065ca068"
TRANSCRIPT = "f4725c46e53d450545c469b1d38986cdad3b0a5218ee6e7c235f706109407954"


def read(name):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=audit.unique)


class RuntimeCircuit(unittest.TestCase):
    def test_pinned_materials(self):
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        # Path sorting differs between Windows and POSIX. Keep multiplicities strict.
        self.assertCountEqual([f"{verify.sha256(p)}  {p.name}" for p in files],
                              (RUN / "SHA256SUMS").read_text("ascii").splitlines())
        self.assertFalse(IMAGE.is_symlink())
        self.assertEqual(verify.sha256(IMAGE), ELF)
        data = read("receipt.json")
        self.assertEqual(data["event"], "local_circuit_io_program_check")
        self.assertEqual(data["rattle"], verify.PIN)
        self.assertEqual(data["flags"], verify_machine.FLAGS)
        self.assertEqual(data["compiler_sha256"],
                         read("../circuit14/cold/program/receipt.json")["compiler_sha256"])
        sources = verify_runtime.sources()
        self.assertEqual(data["inputs_sha256"], {p: sha256(b).hexdigest() for p, b in sources.items()})
        drivers = ("verify_runtime.py", "replay_runtime.py", "verify_machine.py", "verify.py",
                   "negative_control.py")
        self.assertEqual(data["drivers_sha256"], {p: verify.sha256(TOP / "kernel" / p) for p in drivers})
        packages = set()
        for case in ("positive", *verify_runtime.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = verify_runtime.stage(sources, info["package"], case)
            self.assertEqual(info["staged_sha256"], {p: sha256(b).hexdigest() for p, b in staged.items()})

    def test_verdict_publication(self):
        receipt = read("receipt.json")
        info = receipt["positive"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF))
        self.assertEqual(info["elf_bytes"], IMAGE.stat().st_size)
        self.assertEqual(info["entry"], verify_machine.elf_entry(IMAGE.read_bytes()))
        self.assertEqual(info["examples"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(info["examples"]["elf_sha256"], ELF)
        self.assertEqual([info["examples"][key] for key in
                          ("short_frames", "trailing_byte", "write_error")], [3, 1, 1])
        self.assertEqual(info["examples"]["full_frames"], len(replay_runtime.vectors()))
        args = (info["package"], receipt["compiler_sha256"], info["theorem_sha256"], ELF)
        rows = read("actions.selected.json")
        self.assertEqual(verify_runtime.selected(rows, *args), rows)
        for field, value in (("cacheHit", True), ("exitCode", 1),
                             ("commandArgs", [a for a in rows[3]["commandArgs"] if a != "--no-fallback"])):
            bad = [*rows[:3], rows[3] | {field: value}, rows[4]]
            with self.assertRaises(ValueError):
                verify_runtime.selected(bad, *args)
        with self.assertRaises(ValueError):
            verify_runtime.selected(rows, *args[:-1], "0" * 64)

    def test_specific_rejections(self):
        data = read("receipt.json")
        for case in verify_runtime.CONTROLS:
            log = (RUN / f"{case}.txt").read_text("utf-8")
            args = data[case]["package"], case, data[case]["bazel_exit"]
            verify_runtime.check_failure(*args, log)
            for marker in verify_runtime.FAILED[case]:
                with self.assertRaises(ValueError):
                    verify_runtime.check_failure(*args, log.replace(marker, ""))

    @unittest.skipUnless(sys.platform == "linux" and platform.machine() == "x86_64"
                         and os.environ.get("GITHUB_ACTIONS") == "true"
                         and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                         and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang",
                         "Runtime replay is reserved for the project's hosted Linux runner")
    def test_hosted_runtime(self):
        # Do not accept a receipt-selected executable, path, command line or expected hash.
        self.assertFalse(IMAGE.is_symlink())
        raw = IMAGE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ELF)
        self.assertEqual(verify_machine.elf_entry(raw), "0x30b0")
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "circuit_io"
            exe.write_bytes(raw)
            exe.chmod(0o500)
            result = replay_runtime.check(exe, ELF)
        self.assertEqual(result["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(result, read("receipt.json")["positive"]["examples"])
        print("CIRCUIT_IO_REPLAY " + json.dumps({
            "run": os.environ["GITHUB_RUN_ID"], "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
            "commit": os.environ["GITHUB_SHA"], "kernel": platform.release(),
            "arch": platform.machine(), **result}, sort_keys=True), flush=True)
