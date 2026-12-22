"""Local fixtures exercise evidence consistency only. They never execute a compiler."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from kernel import audit, negative_control as control


class AuditTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.compiler = self.root/"test.bin"
        self.compiler.write_bytes(b"test fixture")
        self.digest = control.digest(self.compiler)
        self.run_id = "20000101T000000Z"
        self.prefix = self.run_id+"-"
        self.receipt = self.root/(self.prefix+"receipt.json")
        self.data = dict(event="local_library_build_passed", rattle=control.UPSTREAM,
                         inputs_sha256=audit.inputs(), bazel=audit.BAZEL, compiler_sha256=self.digest)

    def add_bundle(self):
        paths = {n:self.root/(self.prefix+n) for n in audit.EVIDENCE}
        for path in paths.values():
            path.write_text("test fixture", encoding="utf-8")
        env = ["Rattle "+control.UPSTREAM, "OpenSciLang "+control.BASELINE, audit.BAZEL,
               control.PINNED["verify.py"]+"  /kernel/verify.py"]
        paths["environment.txt"].write_text("\n".join(env), encoding="utf-8")
        paths["bootstrap.sha256"].write_text(
            "\n".join(self.digest+"  "+name for name in audit.BINARIES), encoding="utf-8")
        self.data.update(openscilang=control.BASELINE, run=self.run_id,
                         evidence={n:control.digest(p) for n,p in paths.items()})
        return paths

    def check(self):
        self.receipt.write_text(json.dumps(self.data), encoding="utf-8")
        return audit.audit(self.receipt, self.compiler)

    def test_plain_receipt_never_implies_bootstrap(self):
        self.assertIn("No bootstrap", self.check())
        self.compiler.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Compiler"):
            self.check()

    def test_wrong_inputs_and_malformed_receipt(self):
        self.data["inputs_sha256"].pop("proofs/Lib.antt")
        with self.assertRaisesRegex(ValueError, "kernel inputs"):
            self.check()
        self.receipt.write_text('{"event":"one","event":"two"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Repeated"):
            audit.audit(self.receipt, self.compiler)

    def test_full_and_damaged_bundle(self):
        paths = self.add_bundle()
        self.assertIn("reproduce independently", self.check())
        paths["verify.log"].write_text("different", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.check()

    def test_run_folder_bundle_from_inside_the_folder(self):
        folder = self.root/self.run_id
        folder.mkdir()
        for name, path in self.add_bundle().items():
            path.rename(folder/name)
        (folder/"receipt.json").write_text(json.dumps(self.data), encoding="utf-8")
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder)
        self.assertIn("reproduce independently", audit.audit(Path("receipt.json"), self.compiler))

    def test_inconsistent_stage_even_if_evidence_rehashed(self):
        stages = self.add_bundle()["bootstrap.sha256"]
        stages.write_text("0"*64+"  build/stage4/rattle", encoding="utf-8")
        self.data["evidence"]["bootstrap.sha256"] = control.digest(stages)
        with self.assertRaisesRegex(ValueError, "Stage hashes"):
            self.check()

    def test_partial_bundle_cannot_pass_as_plain_receipt(self):
        self.data.update(openscilang=control.BASELINE, run=self.run_id)
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.check()

    def test_bazelisk_banner_version_accepted_and_malformed_rejected(self):
        for ok in ("bazel 9.3.1", "Bazelisk v1.28.1\nbazel 9.3.1",
                   "Bazelisk v1.28\nbazel 9.3.1", "Bazelisk v1.28.1-rc.1\nbazel 9.3.1",
                   "Bazelisk v1.28.1-rc-1\nbazel 9.3.1"):
            with self.subTest(ok=ok):
                self.assertTrue(audit.valid_bazel(ok))
                self.data["bazel"] = ok
                self.assertIn("No bootstrap", self.check())

        paths = self.add_bundle()
        self.data["bazel"] = "Bazelisk v1.28.1\nbazel 9.3.1"
        env_lines = paths["environment.txt"].read_text("utf-8").splitlines()
        env_lines.insert(2, "Bazelisk v1.28.1")
        paths["environment.txt"].write_text("\n".join(env_lines), encoding="utf-8")
        self.data["evidence"]["environment.txt"] = control.digest(paths["environment.txt"])
        self.assertIn("reproduce independently", self.check())

        bad_values = (
            None,
            931,
            ["bazel 9.3.1"],
            "",
            "bazel 9.3.2",
            "bazel 9.3.1\n",
            " bazel 9.3.1",
            "Bazelisk v1.28.1\nbazel 9.3.2",
            "Bazelisk v1.28.1\nbazel 9.3.1\n",
            "Bazelisk v1.28.1\r\nbazel 9.3.1",
            "Bazelisk v1.28.1\u2028bazel 9.3.1",
            "Bazelisk v1.28.1\nextra\nbazel 9.3.1",
            "bazel 9.3.1\nBazelisk v1.28.1",
            "fake Bazelisk v1.28.1\nbazel 9.3.1",
            "Bazelisk v1.28.1 evil\nbazel 9.3.1",
            "Bazelisk v1.28.1-\nbazel 9.3.1",
            "Bazelisk v1.28.1-rc.1-\nbazel 9.3.1",
            "Bazelisk v1.28.1-rc.--\nbazel 9.3.1",
            "Bazelisk v1.28.1-rc..1\nbazel 9.3.1",
            "Bazelisk v\nbazel 9.3.1",
            "Bazelisk v\u0661.28.1\nbazel 9.3.1",
        )
        for bad in bad_values:
            with self.subTest(bad=bad):
                self.assertFalse(audit.valid_bazel(bad))
                self.data["bazel"] = bad
                with self.assertRaisesRegex(ValueError, "Unexpected Bazel version"):
                    self.check()
