"""Offline regression tests. Never execute a kernel, a build tool or an ELF."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from kernel.science import audit, build, mutations, streams, trace


class ScienceAudit(unittest.TestCase):
    def test_stage_changes_only_core_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            work = root / "staged"
            pkg = root / "example"
            pkg.mkdir()
            data, _, _ = audit.inputs(work)
            names = {str(r["pr"]): r["kernel"] for r in data["kernels"]}
            targets = build.stage(root, pkg, work / "packages", names)
            self.assertEqual(len(targets), 14)
            for key, name in names.items():
                if not name.endswith("_io"):
                    continue
                self.assertEqual(targets[key][0], f"//example/pr{key}/app:{name}")
                path = pkg / ("pr" + key) / "app/BUILD.bazel"
                self.assertIn(f"//example/pr{key}/core:openscilang_{name[:-3]}_core", path.read_text())

    def test_incomplete_and_malformed_action_logs_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace"
            for data in ("", "{", "{}", '{"cacheHit":true,"cacheHit":false}',
                         '{"targetLabel":"//tmp/pr286:openscilang_velocity"}'):
                path.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    trace.inspect_trace(path, {"286"}, False)

    def test_data_only(self):
        with patch("subprocess.run", side_effect=AssertionError("execution during audit")):
            result = audit.audit()
        self.assertEqual(result["mode"], "offline")
        self.assertEqual(result["theorems_rechecked"], 0)
        self.assertEqual(result["controls_compiled"], 0)
        self.assertEqual(result["control_inputs"], 68)
        self.assertEqual(len(result["source_files"]), 14)
        self.assertEqual(sum(result["source_files"].values()), 70)
        for name, frames, accepted in (("velocity_io", 65536, 795), ("heat_io", 67072, 26431)):
            row = result["streams"][name]
            self.assertEqual((row["frames"], row["accepted"]), (frames, accepted))
            self.assertNotIn("truncated_suffix_lengths", row)

    def test_every_control_changes_one_input_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            _, index, _ = audit.inputs(p)
            total = 0
            for variant in index:
                source = p / "packages" / variant.split("_")[0]
                control = p / "controls" / variant
                paths = {f.relative_to(source) for f in source.rglob("*") if f.is_file()}
                self.assertEqual({f.relative_to(control) for f in control.rglob("*") if f.is_file()}, paths)
                self.assertEqual(sum((source/f).read_bytes() != (control/f).read_bytes() for f in paths), 1)
                total += len(paths)
            self.assertEqual(total, 335)
            (p / "packages/286/src/lib.rt").write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                mutations.materialize(p / "packages", p / "again")
            self.assertFalse((p / "again").exists())

    def test_untrusted_input_cannot_select_a_program(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(PermissionError):
                streams.compare("heat_io", Path("does-not-exist"))
            with self.assertRaises(ValueError):
                streams.compare("../../invalid", Path("does-not-exist"))
        with tempfile.TemporaryDirectory() as folder, patch("subprocess.run") as run:
            path = Path(folder) / "fixture"
            path.write_bytes(b"wrong")
            with patch.object(streams, "_runner_temp", return_value=Path(folder)):
                with self.assertRaisesRegex(ValueError, "digest mismatch"):
                    streams.compare("velocity_io", path)
            run.assert_not_called()

    def test_reject_unsupported_execution(self):
        with self.assertRaises(ValueError):
            streams.reference("circuit_io")
        with self.assertRaises(ValueError):
            with patch.object(audit, "REFERENCE_SHA", "0" * 64):
                audit.reference()
