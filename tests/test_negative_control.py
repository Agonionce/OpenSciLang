"""Exercise orchestration only. No Linux build is represented by these tests."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from kernel import negative_control as nc
from tools.check_circuit import circuit


class NegativeControlTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / "logs"
        self.out.mkdir()
        compiler = self.root / "rattle/build/rattle"
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"test fixture")

    def test_example_and_pin(self):
        self.assertEqual(circuit(2, 3, 4), 14)
        self.assertEqual(circuit(2, 3, 3), 12)
        with patch.object(nc, "PINNED", {"verify.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Input changed"):
                nc.snapshot()

    @patch.object(nc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        self.assertEqual(nc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()
        self.assertFalse((self.out / "mutant.rt").exists())

    @patch.object(nc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(nc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(nc, "matches_receipt", return_value=True)
    def test_failure_is_never_automatically_credited(self, _):
        original = nc.snapshot()
        stages = []

        def inspect(command, *, cwd, stdout, stderr):
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify.py"])
            expected = original.copy()
            if len(stages) == 2:
                expected["src/lib.rt"] = expected["src/lib.rt"].replace(nc.BEFORE, nc.AFTER)
                stderr.write(b"syntax error, network unavailable")
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return nc.subprocess.CompletedProcess(command, len(stages) - 1)

        report = {}
        with patch.object(nc.subprocess, "run", side_effect=inspect):
            self.assertEqual(nc.experiment(self.root, self.out, report), "review_required")
        self.assertEqual(len(set(stages)), 2)
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(nc.snapshot(), original)
        for label in ("positive", "negative"):
            for name, value in report[label]["logs_sha256"].items():
                self.assertEqual(value, nc.digest(self.out / name))

    @patch.object(nc, "matches_receipt", return_value=True)
    @patch.object(nc.subprocess, "run")
    def test_unexpected_success(self, run, _):
        run.return_value.returncode = 0
        result = nc.experiment(self.root, self.out, {})
        self.assertEqual(result, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
