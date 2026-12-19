"""Exhaustive Fraction oracle, static spec audit, and orchestration tests for kernel/velocity.

These unit tests verify exact arithmetic, anti-cheating invariants, and runner
orchestration only. No Rattle compiler build is represented by these tests.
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
from kernel.velocity import negative_control_velocity as vnc
from kernel.velocity import verify_velocity as vv
from tools import velocity as ref_velocity


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "velocity"


class VelocityKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_matches_tools_velocity(self):
        audit = vnc.reference_audit()
        ref = ref_velocity.check()

        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["ordered_pairs"], 65536)
        self.assertEqual(audit["accepted_total"], 795)
        self.assertEqual(audit["accepted_axes"], 511)
        self.assertEqual(audit["accepted_interior"], 284)
        self.assertEqual(audit["rejected_total"], 65536 - 795)
        self.assertEqual(audit["accepted_total"], ref["hits_including_origin"])
        self.assertEqual(audit["max_u8_product"], 255 * 255)
        self.assertEqual(audit["max_checked_u8_sum"], 255)
        self.assertEqual(audit["max_interior_u8_sum"], 66)
        self.assertEqual(audit["u8_mul_overflow_pairs"], 63568)

        # Threshold 66 mutant: 8 exact false positives (divisors of 66 in 1..255).
        m66 = audit["mutants"]["threshold_66"]
        self.assertEqual(m66["false_positives"], 8)
        self.assertEqual(m66["false_negatives"], 0)
        self.assertEqual(m66["first_false_positive"], [1, 66])
        self.assertIn([6, 11], m66["all_mismatches_sample"])
        self.assertIn([11, 6], m66["all_mismatches_sample"])

        # Origin rejection mutant: isolated 1-point failure at (0, 0).
        m0 = audit["mutants"]["reject_origin"]
        self.assertEqual(m0["false_positives"], 0)
        self.assertEqual(m0["false_negatives"], 1)
        self.assertEqual(m0["first_false_negative"], [0, 0])

        # Symmetry breaking mutant: fails both directions on asymmetric pairs.
        msym = audit["mutants"]["break_symmetry"]
        self.assertEqual(msym["false_positives"], 1866)
        self.assertEqual(msym["false_negatives"], 110)
        self.assertEqual(msym["first_false_positive"], [1, 66])
        self.assertEqual(msym["first_false_negative"], [9, 1])

        # Narrow u8 multiplication mutant: wrapping mod 256 produces 16,869 FP.
        mnarrow = audit["mutants"]["narrow_u8_mul"]
        self.assertEqual(mnarrow["false_positives"], 16869)
        self.assertEqual(mnarrow["false_negatives"], 0)
        self.assertEqual(mnarrow["first_false_positive"], [2, 128])

        # Vacuity controls: biconditional rejects both constant implementations.
        vac = audit["vacuity_controls"]
        self.assertEqual(vac["always_false_biconditional_violations"], 795)
        self.assertEqual(vac["always_true_biconditional_violations"], 64741)

    def test_flagship_table_cases(self):
        # (0, 0): origin, no 0/0 division, accepted with sum 0.
        g, e, ok = vnc.exact_einstein_spec(0, 0)
        self.assertEqual((g, e, ok), (Fraction(0), Fraction(0), True))
        self.assertTrue(vnc.impl_classical_within_budget(0, 0))
        self.assertEqual(vnc.impl_classical_add_checked(0, 0), 0)

        # (5, 13): product 65, accepted with sum 18.
        self.assertTrue(vnc.impl_classical_within_budget(5, 13))
        self.assertEqual(vnc.impl_classical_add_checked(5, 13), 18)

        # (6, 11): product 66, rejected (both G and E well below c).
        g, e, ok = vnc.exact_einstein_spec(6, 11)
        self.assertLess(g, 1)
        self.assertLess(e, 1)
        self.assertFalse(ok)
        self.assertFalse(vnc.impl_classical_within_budget(6, 11))
        self.assertIsNone(vnc.impl_classical_add_checked(6, 11))

        # (192, 192): G = 3/2 > 1, E = 24/25 = 0.96 < 1, rejected.
        g, e, ok = vnc.exact_einstein_spec(192, 192)
        self.assertEqual(g, Fraction(3, 2))
        self.assertEqual(e, Fraction(24, 25))
        self.assertFalse(ok)
        self.assertIsNone(vnc.impl_classical_add_checked(192, 192))


class VelocityKernelStaticAuditTests(unittest.TestCase):
    def test_specs_do_not_cheat_with_threshold_65(self):
        spec_lines = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        code_lines = [line.split("--", 1)[0] for line in spec_lines]
        code_text = "\n".join(code_lines)
        # Ensure neither 65 nor 66 appears as a standalone numeral in specs/Lib.antt.
        self.assertIsNone(re.search(r"\b65\b", code_text))
        self.assertIsNone(re.search(r"\b66\b", code_text))
        # Ensure primary modeling parameters appear explicitly.
        self.assertRegex(code_text, r"\b256\b")
        self.assertRegex(code_text, r"\b1000\b")
        self.assertIn("EinsteinRatWithinBudget", code_text)
        self.assertIn("WithinBudget", code_text)

    def test_build_rule_proved_without_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_velocity"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(vv.PIN, vnc.UPSTREAM)
        self.assertEqual(vv.TARGET, vnc.TARGET)

    def test_pinned_dc_circuit_untouched(self):
        # Stage 1 must live strictly under kernel/velocity/ without touching DC pins.
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(vnc.snapshot()), 5)


class VelocityNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(vnc, "PINNED", {"verify_velocity.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Stage 1 input changed"):
                vnc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = vnc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in vnc.MUTANTS:
            mutated = vnc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            # Non-implementation files stay bit-for-bit identical.
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_velocity.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(vnc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(vnc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(vnc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(vnc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(vnc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = vnc.snapshot()
        stages = []
        mutant_order = list(vnc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_velocity.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = vnc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return vnc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(vnc.subprocess, "run", side_effect=inspect):
            status = vnc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_velocity.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(vnc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, vnc.digest(self.out / log_name))

    @patch.object(vnc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return vnc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(vnc.subprocess, "run", side_effect=inspect):
                rc = vnc.main([str(self.root), "--output", str(out_dir), "--mutants", "threshold_66"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["threshold_66"])
            self.assertEqual(len(report["all_mutants"]), 4)

    def test_cli_usage_error_never_collides_with_review_required(self):
        # Missing checkout, --output inside checkout, and --python-only conflicts must all exit 64.
        for argv in (["--mutants", "threshold_66"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "threshold_66"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    vnc.main(argv)
            self.assertEqual(ctx.exception.code, vnc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotEqual(ctx.exception.code, 2)
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in vnc.PINNED.items() if k != "verify_velocity.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_velocity_library_build_passed","event":"local_velocity_library_build_passed",'
            f'"rattle":"{vnc.UPSTREAM}","target":"{vnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(vnc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_velocity.py").read_text("utf-8")
        self.assertNotRegex(src, r"(?m)^\s*assert\b")
        res = subprocess.run(
            [sys.executable, "-O", str(PACKAGE / "negative_control_velocity.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
        self.assertEqual(parsed["ordered_pairs"], 65536)
        self.assertEqual(parsed["accepted_total"], 795)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "velocity-stage1"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertEqual(vnc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        receipt = json.loads((ev / "receipt.json").read_text("utf-8"))
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"))
        expected_inputs = {k: v for k, v in vnc.PINNED.items() if k != "verify_velocity.py"}
        self.assertEqual(receipt["event"], "local_velocity_library_build_passed")
        self.assertEqual(receipt["rattle"], vnc.UPSTREAM)
        self.assertEqual(receipt["target"], vnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], vnc.PINNED["verify_velocity.py"])
        self.assertEqual(report["runner_sha256"], vnc.digest(PACKAGE / "negative_control_velocity.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        for name in vnc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)

    def test_verify_velocity_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(vv, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                vv.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Velocity kernel build failed", buf.getvalue())

    @patch.object(vnc, "matches_receipt", return_value=True)
    @patch.object(vnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = vnc.experiment(self.root, self.out, {}, mutant_names=["threshold_66"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
