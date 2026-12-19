"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/boyle.

These unit tests verify exact rational arithmetic, anti-cheating invariants,
runner orchestration, and published evidence manifest integrity. They do not
invoke the Rattle compiler themselves.
"""

from fractions import Fraction
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from kernel import audit as circuit_audit
from kernel.boyle import negative_control_boyle as bnc
from kernel.boyle import verify_boyle as bv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "boyle"


class BoyleKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_boyle_1662_table(self):
        audit = bnc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["boyle_1662_rows"], 25)
        self.assertEqual(audit["boyle_1662_k0_16th"], 22368)
        self.assertEqual(audit["boyle_1662_within_1_80"], 25)
        self.assertEqual(audit["boyle_1662_within_1_100"], 19)
        self.assertEqual(audit["boyle_1662_gauge_within_1_80"], 0)
        self.assertEqual(audit["boyle_1662_consistent_bc_rows"], 20)
        self.assertEqual(audit["boyle_1662_inconsistent_a"], [28, 17, 16, 15, 13])
        self.assertEqual(audit["boyle_1662_noninteger_e_star_rows"], 20)
        self.assertEqual(audit["boyle_1662_min_dev_a"], 15)
        self.assertEqual(audit["boyle_1662_min_dev_frac"], "-3/3728")
        self.assertEqual(audit["boyle_1662_max_dev_a"], 34)
        self.assertEqual(audit["boyle_1662_max_dev_frac"], "23/1864")

        self.assertEqual(audit["cube_quadruples"], 13 ** 4)
        self.assertEqual(audit["cube_valid"], 12 ** 4)
        self.assertEqual(audit["cube_exact"], 432)
        self.assertEqual(audit["cube_within_tol"], 444)
        self.assertEqual(audit["max_u16_pv_u32"], 65535 * 65535)
        self.assertEqual(audit["max_scaled_81_pv_u64"], 81 * 65535 * 65535)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["allow_zero_volume_on_cube"], 144)
        self.assertEqual(mm["relax_tolerance_bound_on_cube"], 28)
        self.assertEqual(mm["invert_monotonicity_on_17_cube"], 3840)
        self.assertEqual(mm["truncate_int_div_on_17_cube"], 2692)
        self.assertEqual(mm["narrow_u32_tol_mul_witness_81pv"], 4860000000)

    def test_boyle_primary_witnesses(self):
        # Exact theoretical compression halving & quartering from row 1 (466, 48).
        self.assertTrue(bnc.impl_boyle_within_tolerance(466, 48, 932, 24))
        self.assertTrue(bnc.impl_boyle_within_tolerance(466, 48, 1864, 12))
        self.assertTrue(bnc.impl_boyle_compression_raises_pressure(466, 48, 24))
        self.assertFalse(bnc.impl_boyle_compression_raises_pressure(466, 48, 48))
        self.assertFalse(bnc.impl_boyle_compression_raises_pressure(466, 48, 60))

        # Observed negative-branch row A=15 and max positive-branch row A=34 pass 1/80.
        self.assertTrue(bnc.impl_boyle_within_tolerance(466, 48, 1490, 15))
        self.assertTrue(bnc.impl_boyle_within_tolerance(466, 48, 666, 34))
        # Sharp upper rejection just outside 1/80: A=34, D=667/16 (+1.386%).
        self.assertFalse(bnc.impl_boyle_within_tolerance(466, 48, 667, 34))

        # Gauge pressure misuse and zero-input rejections.
        self.assertFalse(bnc.impl_boyle_within_tolerance(0, 48, 23, 46))
        self.assertFalse(bnc.impl_boyle_within_tolerance(466, 48, 23, 46))
        self.assertFalse(bnc.impl_boyle_within_tolerance(466, 0, 100, 0))
        self.assertIsNone(bnc.impl_boyle_predict_pressure(466, 48, 0))
        self.assertEqual(bnc.impl_boyle_predict_pressure(466, 48, 42), (22368, 42))
        self.assertEqual(Fraction(*bnc.impl_boyle_predict_pressure(466, 48, 42)), Fraction(3728, 7))


class BoyleKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)
        m_tol = re.search(
            r"unfoldable pub BoyleWithinTolRat.*?unfoldable pub BoyleWithinTolNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_tol)
        tol_body = m_tol.group(0)
        self.assertIsNone(re.search(r"\b79\b", tol_body))
        self.assertIsNone(re.search(r"\b81\b", tol_body))
        self.assertIn("abs", tol_body)
        self.assertIn("boyle_predicted_p2", tol_body)

        m_mono = re.search(
            r"unfoldable pub PredictedExceedsInitial.*?unfoldable pub ExactBoylePrediction",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_mono)
        mono_body = m_mono.group(0)
        self.assertNotIn("v2 < v1", mono_body)
        self.assertIn("boyle_predicted_p2", mono_body)

    def test_build_rule_proved_without_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_boyle"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(bv.PIN, bnc.UPSTREAM)
        self.assertEqual(bv.TARGET, bnc.TARGET)

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(bnc.snapshot()), 5)


class BoyleNegativeControlOrchestrationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / "logs"
        self.out.mkdir()
        compiler = self.root / "rattle/build/rattle"
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"test fixture")

    def test_snapshot_rejects_pin_mismatch(self):
        with patch.object(bnc, "PINNED", {"verify_boyle.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Boyle kernel input changed"):
                bnc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = bnc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in bnc.MUTANTS:
            mutated = bnc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_boyle.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(bnc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(bnc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(bnc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(bnc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(bnc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = bnc.snapshot()
        stages = []
        mutant_order = list(bnc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_boyle.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = bnc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return bnc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(bnc.subprocess, "run", side_effect=inspect):
            status = bnc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_boyle.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(bnc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, bnc.digest(self.out / log_name))

    @patch.object(bnc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return bnc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(bnc.subprocess, "run", side_effect=inspect):
                rc = bnc.main([str(self.root), "--output", str(out_dir), "--mutants", "allow_zero_volume"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["allow_zero_volume"])
            self.assertEqual(len(report["all_mutants"]), 5)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "allow_zero_volume"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "allow_zero_volume"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    bnc.main(argv)
            self.assertEqual(ctx.exception.code, bnc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotIn(ctx.exception.code, (2, 3))
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in bnc.PINNED.items() if k != "verify_boyle.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_boyle_library_build_passed","event":"local_boyle_library_build_passed",'
            f'"rattle":"{bnc.UPSTREAM}","target":"{bnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(bnc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_boyle.py").read_text("utf-8")
        self.assertNotRegex(src, r"(?m)^\s*assert\b")
        res = subprocess.run(
            [sys.executable, "-O", str(PACKAGE / "negative_control_boyle.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
        self.assertEqual(parsed["boyle_1662_within_1_80"], 25)
        self.assertEqual(parsed["boyle_1662_gauge_within_1_80"], 0)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "boyle-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertEqual(bnc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        receipt = json.loads((ev / "receipt.json").read_text("utf-8"))
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"))
        expected_inputs = {k: v for k, v in bnc.PINNED.items() if k != "verify_boyle.py"}
        self.assertEqual(receipt["event"], "local_boyle_library_build_passed")
        self.assertEqual(receipt["rattle"], bnc.UPSTREAM)
        self.assertEqual(receipt["target"], bnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], bnc.PINNED["verify_boyle.py"])
        self.assertEqual(report["runner_sha256"], bnc.digest(PACKAGE / "negative_control_boyle.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        for name in bnc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)

    def test_verify_boyle_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(bv, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                bv.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Boyle kernel build failed", buf.getvalue())

    @patch.object(bnc, "matches_receipt", return_value=True)
    @patch.object(bnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = bnc.experiment(self.root, self.out, {}, mutant_names=["allow_zero_volume"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
