"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/snell.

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
from kernel.snell import negative_control_snell as snc
from kernel.snell import verify_snell as sv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "snell"


class SnellKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_mutants(self):
        audit = snc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["u8_moment_pairs"], 65536)
        self.assertEqual(audit["max_u8_moment"], 65025)
        self.assertEqual(audit["u8_mul_overflow_pairs"], 63568)

        self.assertEqual(audit["cube_bound"], 16)
        self.assertEqual(audit["cube_quadruples"], 17 ** 4)
        self.assertEqual(audit["cube_valid"], 38912)
        self.assertEqual(audit["cube_transmits"], 29936)
        self.assertEqual(audit["cube_tir"], 8976)
        self.assertEqual(audit["cube_transmits"] + audit["cube_tir"], audit["cube_valid"])
        self.assertEqual(audit["cube_critical_grazing"], 544)
        self.assertEqual(audit["cube_noninteger_h2"], 19796)
        self.assertEqual(audit["cube_integer_reversible"], 10140)
        self.assertEqual(audit["cube_noninteger_h2"] + audit["cube_integer_reversible"],
                         audit["cube_transmits"])

        self.assertEqual(audit["air_water_3_4_R100_transmits"], 101)
        self.assertEqual(audit["glass_air_3_2_R100_transmits"], 67)
        self.assertEqual(audit["glass_air_3_2_R100_tir"], 34)
        self.assertTrue(audit["ieee754_critical_25_7_domain_error"])
        self.assertGreater(audit["ieee754_critical_25_7_value"], 1.0)

        mc = audit["mutants_on_cube"]
        self.assertEqual(mc["relax_tir_bound"]["mismatches"], 143)
        self.assertEqual(mc["relax_tir_bound"]["first_mismatch"], [2, 1, 1, 1])
        self.assertEqual(mc["allow_zero_n2"]["mismatches"], 256)
        self.assertEqual(mc["allow_zero_n2"]["first_mismatch"], [1, 0, 0, 1])
        self.assertEqual(mc["swap_indices"]["mismatches"], 17952)
        self.assertEqual(mc["swap_indices"]["first_mismatch"], [1, 2, 1, 1])
        self.assertEqual(mc["truncate_int_div"]["mismatches"], 19796)
        self.assertEqual(mc["truncate_int_div"]["first_mismatch"], [1, 2, 1, 1])
        self.assertEqual(mc["narrow_u8_mul"]["mismatches"], 271)
        self.assertEqual(mc["narrow_u8_mul"]["first_mismatch"], [1, 16, 1, 16])

    def test_descartes_primary_witnesses(self):
        # Air -> water (3:4, R=100, h1=87): exact 261/4 = 65.25, never truncated 65.
        self.assertTrue(snc.impl_snell_transmits(3, 4, 87, 100))
        self.assertFalse(snc.impl_snell_is_tir(3, 4, 87, 100))
        self.assertEqual(snc.impl_snell_refract_exact(3, 4, 87, 100), (261, 4))
        self.assertEqual(Fraction(261, 4), Fraction(261, 4))

        # Glass -> air (3:2, R=100): h1=66 transmits, h1=67 and h1=71 are TIR.
        self.assertTrue(snc.impl_snell_transmits(3, 2, 66, 100))
        self.assertFalse(snc.impl_snell_is_tir(3, 2, 66, 100))
        self.assertFalse(snc.impl_snell_transmits(3, 2, 67, 100))
        self.assertTrue(snc.impl_snell_is_tir(3, 2, 67, 100))
        self.assertIsNone(snc.impl_snell_refract_exact(3, 2, 71, 100))

        # Exact critical grazing rays: valid transmission with h2 = R; +1 is TIR.
        for n1, n2, h1, r in ((13, 11, 11, 13), (25, 7, 7, 25), (3, 2, 40, 60)):
            self.assertTrue(snc.impl_snell_transmits(n1, n2, h1, r))
            out = snc.impl_snell_refract_exact(n1, n2, h1, r)
            self.assertIsNotNone(out)
            self.assertEqual(Fraction(*out), r)
            self.assertTrue(snc.impl_snell_is_tir(n1, n2, h1 + 1, r))

        # Invalid inputs return False for both transmits and TIR, and None for exact output.
        for bad in ((0, 4, 0, 100), (1, 0, 0, 1), (3, 4, 0, 0), (3, 4, 101, 100)):
            self.assertFalse(snc.impl_snell_transmits(*bad))
            self.assertFalse(snc.impl_snell_is_tir(*bad))
            self.assertIsNone(snc.impl_snell_refract_exact(*bad))


class SnellKernelStaticAuditTests(unittest.TestCase):
    def test_existential_and_rat_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        # Extract the SnellExistsRat and SnellTransmitsRat definitions without comments.
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)
        m_exists = re.search(
            r"unfoldable pub SnellExistsRat.*?unfoldable pub SnellTransmitsRat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_exists)
        exists_body = m_exists.group(0)
        self.assertNotIn("n1 * h1", exists_body)
        self.assertNotIn("n2 * radius", exists_body)
        self.assertIn("SnellRelationRat", exists_body)

        m_rat = re.search(
            r"unfoldable pub SnellTransmitsRat.*?unfoldable pub SnellTransmitsNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_rat)
        rat_body = m_rat.group(0)
        self.assertNotIn("n1 * h1", rat_body)
        self.assertNotIn("n2 * radius", rat_body)
        self.assertIn("sin_incident", rat_body)
        self.assertIn("sin_refracted", rat_body)

    def test_build_rule_proved_without_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_snell"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(sv.PIN, snc.UPSTREAM)
        self.assertEqual(sv.TARGET, snc.TARGET)

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(snc.snapshot()), 5)


class SnellNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(snc, "PINNED", {"verify_snell.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Snell kernel input changed"):
                snc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = snc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in snc.MUTANTS:
            mutated = snc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_snell.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(snc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(snc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(snc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(snc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(snc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = snc.snapshot()
        stages = []
        mutant_order = list(snc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_snell.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = snc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return snc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(snc.subprocess, "run", side_effect=inspect):
            status = snc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_snell.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(snc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, snc.digest(self.out / log_name))

    @patch.object(snc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return snc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(snc.subprocess, "run", side_effect=inspect):
                rc = snc.main([str(self.root), "--output", str(out_dir), "--mutants", "relax_tir_bound"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["relax_tir_bound"])
            self.assertEqual(len(report["all_mutants"]), 5)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "relax_tir_bound"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "relax_tir_bound"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    snc.main(argv)
            self.assertEqual(ctx.exception.code, snc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotIn(ctx.exception.code, (2, 3))
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in snc.PINNED.items() if k != "verify_snell.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_snell_library_build_passed","event":"local_snell_library_build_passed",'
            f'"rattle":"{snc.UPSTREAM}","target":"{snc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(snc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_snell.py").read_text("utf-8")
        self.assertNotRegex(src, r"(?m)^\s*assert\b")
        res = subprocess.run(
            [sys.executable, "-O", str(PACKAGE / "negative_control_snell.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
        self.assertEqual(parsed["cube_quadruples"], 17 ** 4)
        self.assertEqual(parsed["cube_valid"], 38912)
        self.assertEqual(parsed["cube_transmits"], 29936)
        self.assertEqual(parsed["cube_tir"], 8976)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "snell-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertEqual(snc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        receipt = json.loads((ev / "receipt.json").read_text("utf-8"))
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"))
        expected_inputs = {k: v for k, v in snc.PINNED.items() if k != "verify_snell.py"}
        self.assertEqual(receipt["event"], "local_snell_library_build_passed")
        self.assertEqual(receipt["rattle"], snc.UPSTREAM)
        self.assertEqual(receipt["target"], snc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], snc.PINNED["verify_snell.py"])
        self.assertEqual(report["runner_sha256"], snc.digest(PACKAGE / "negative_control_snell.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        for name in snc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)

    def test_verify_snell_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(sv, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                sv.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Snell kernel build failed", buf.getvalue())

    @patch.object(snc, "matches_receipt", return_value=True)
    @patch.object(snc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = snc.experiment(self.root, self.out, {}, mutant_names=["relax_tir_bound"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
