"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/parallel.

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
from kernel.parallel import negative_control_parallel as pnc
from kernel.parallel import verify_parallel as pv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "parallel"


class ParallelKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_mutants(self):
        audit = pnc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["ordered_pairs"], 65536)
        self.assertEqual(audit["positive_pairs"], 65025)
        self.assertEqual(audit["single_short_pairs"], 510)
        self.assertEqual(audit["double_short_pairs"], 1)
        self.assertEqual(audit["exact_integer_positive_pairs"], 531)
        self.assertEqual(audit["non_integer_positive_pairs"], 64494)
        self.assertEqual(audit["floor_zero_positive_pairs"], 509)
        self.assertEqual(audit["max_unreduced_num"], 65025)
        self.assertEqual(audit["max_unreduced_den"], 510)
        self.assertEqual(audit["max_reduced_num"], 64770)
        self.assertEqual(audit["max_reduced_den"], 509)
        self.assertEqual(audit["max_u32_voltage_num"], 16581375)
        self.assertEqual(audit["u16_voltage_overflow_triples"], 15243854)
        self.assertEqual(audit["first_u16_voltage_overflow"], [2, 129, 255])
        self.assertEqual(audit["associativity_triples_checked"], 4096)
        self.assertEqual(audit["spring_divisors_1000_in_u8"], 14)
        self.assertEqual(audit["spring_admissible_u8_compliance_k"], 12)

        muts = audit["mutants"]
        self.assertEqual(muts["truncate_int_div"]["mismatches_on_u8_grid"], 64494)
        self.assertEqual(muts["truncate_int_div"]["first_mismatch"], [1, 1])
        self.assertEqual(muts["series_sum_confusion"]["mismatches_on_u8_grid"], 65535)
        self.assertEqual(muts["series_sum_confusion"]["first_mismatch"], [0, 1])
        self.assertEqual(muts["allow_zero_denominator"]["mismatches_on_u8_grid"], 1)
        self.assertEqual(muts["allow_zero_denominator"]["first_mismatch"], [0, 0])
        self.assertEqual(muts["narrow_u16_voltage"]["overflow_triples_positive_r"], 15243854)
        self.assertEqual(muts["narrow_u16_voltage"]["first_overflow"], [2, 129, 255])

    def test_primary_resistor_and_spring_benchmarks(self):
        # Double short (0, 0) excluded; single shorts yield exact 0.
        self.assertFalse(pnc.impl_parallel_defined(0, 0))
        self.assertIsNone(pnc.impl_parallel_exact(0, 0))
        self.assertIsNone(pnc.impl_parallel_voltage_exact(3, 0, 0))
        self.assertEqual(pnc.impl_parallel_exact(0, 5), (0, 5))
        self.assertEqual(Fraction(*pnc.impl_parallel_exact(0, 5)), 0)
        self.assertEqual(pnc.impl_parallel_exact(5, 0), (0, 5))

        # Integer non-closure witness: 1 || 1 = 1/2.
        self.assertEqual(pnc.impl_parallel_exact(1, 1), (1, 2))
        self.assertEqual(Fraction(*pnc.impl_parallel_exact(1, 1)), Fraction(1, 2))

        # Parallel resistors 3 || 6 = 2 Ohm, 3 A -> 6 V (not series 27 V).
        self.assertEqual(pnc.impl_parallel_exact(3, 6), (18, 9))
        self.assertEqual(Fraction(*pnc.impl_parallel_exact(3, 6)), 2)
        self.assertEqual(pnc.impl_parallel_voltage_exact(3, 3, 6), (54, 9))
        self.assertEqual(Fraction(*pnc.impl_parallel_voltage_exact(3, 3, 6)), 6)

        # Series Hookean springs k1 = 100, k2 = 250 N/m -> k_eq = 500/7 N/m.
        out_sp = pnc.impl_parallel_exact(100, 250)
        self.assertEqual(out_sp, (25000, 350))
        self.assertEqual(Fraction(*out_sp), Fraction(500, 7))

        # Truncation collapse witness: 1 || 255 = 255/256 > 0.
        out_255 = pnc.impl_parallel_exact(1, 255)
        self.assertEqual(out_255, (255, 256))
        self.assertEqual(Fraction(*out_255), Fraction(255, 256))


class ParallelKernelStaticAuditTests(unittest.TestCase):
    def test_reciprocal_spec_does_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)
        m_rec = re.search(
            r"abbrev pub inv_sum_rat.*?unfoldable pub ParallelDefined",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_rec)
        rec_body = m_rec.group(0)
        # Neither r1 * r2 nor r1 + r2 appears in the harmonic-sum / reciprocal law definitions.
        self.assertNotIn("r1 * r2", rec_body)
        self.assertNotIn("r1 + r2", rec_body)
        self.assertIn("inv (nat r1) +ℚ inv (nat r2)", rec_body)
        self.assertIn("ReciprocalLawRat", rec_body)

    def test_build_rule_proved_without_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_parallel"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(pv.PIN, pnc.UPSTREAM)
        self.assertEqual(pv.TARGET, pnc.TARGET)

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(pnc.snapshot()), 5)


class ParallelNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(pnc, "PINNED", {"verify_parallel.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Parallel kernel input changed"):
                pnc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = pnc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in pnc.MUTANTS:
            mutated = pnc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_parallel.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(pnc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(pnc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(pnc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(pnc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(pnc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = pnc.snapshot()
        stages = []
        mutant_order = list(pnc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_parallel.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = pnc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return pnc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(pnc.subprocess, "run", side_effect=inspect):
            status = pnc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_parallel.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(pnc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, pnc.digest(self.out / log_name))

    @patch.object(pnc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return pnc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(pnc.subprocess, "run", side_effect=inspect):
                rc = pnc.main([str(self.root), "--output", str(out_dir), "--mutants", "truncate_int_div"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["truncate_int_div"])
            self.assertEqual(len(report["all_mutants"]), 4)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "truncate_int_div"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "truncate_int_div"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    pnc.main(argv)
            self.assertEqual(ctx.exception.code, pnc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotIn(ctx.exception.code, (2, 3))
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in pnc.PINNED.items() if k != "verify_parallel.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_parallel_library_build_passed","event":"local_parallel_library_build_passed",'
            f'"rattle":"{pnc.UPSTREAM}","target":"{pnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(pnc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_parallel.py").read_text("utf-8")
        self.assertNotRegex(src, r"(?m)^\s*assert\b")
        res = subprocess.run(
            [sys.executable, "-O", str(PACKAGE / "negative_control_parallel.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
        self.assertEqual(parsed["ordered_pairs"], 65536)
        self.assertEqual(parsed["exact_integer_positive_pairs"], 531)
        self.assertEqual(parsed["non_integer_positive_pairs"], 64494)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "parallel-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertEqual(pnc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        receipt = json.loads((ev / "receipt.json").read_text("utf-8"))
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"))
        expected_inputs = {k: v for k, v in pnc.PINNED.items() if k != "verify_parallel.py"}
        self.assertEqual(receipt["event"], "local_parallel_library_build_passed")
        self.assertEqual(receipt["rattle"], pnc.UPSTREAM)
        self.assertEqual(receipt["target"], pnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], pnc.PINNED["verify_parallel.py"])
        self.assertEqual(report["runner_sha256"], pnc.digest(PACKAGE / "negative_control_parallel.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        for name in pnc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)

    def test_verify_parallel_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(pv, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                pv.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Parallel kernel build failed", buf.getvalue())

    @patch.object(pnc, "matches_receipt", return_value=True)
    @patch.object(pnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = pnc.experiment(self.root, self.out, {}, mutant_names=["truncate_int_div"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
