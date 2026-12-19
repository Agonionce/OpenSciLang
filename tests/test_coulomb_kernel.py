"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/coulomb.

These unit tests verify exact rational arithmetic, anti-cheating invariants,
zero-axiom static audits, runner orchestration, and published evidence manifest
integrity. They do not invoke the Rattle compiler themselves.
"""

import ast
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
from kernel.coulomb import negative_control_coulomb as cnc
from kernel.coulomb import verify_coulomb as cv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "coulomb"


class CoulombKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_coulomb_1785_readings(self):
        audit = cnc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["tau_u32_max"], 4000)
        self.assertEqual(audit["d_u32_max"], 1000)
        self.assertEqual(audit["tol_den"], 20)
        self.assertEqual(audit["max_safe_u32_prod"], 4000000000)
        self.assertLessEqual(audit["max_safe_u32_prod"], (1 << 32) - 1)
        self.assertEqual(audit["outside_u32_prod_5000_1000"], 5000000000)
        self.assertGreater(audit["outside_u32_prod_5000_1000"], (1 << 32) - 1)
        self.assertEqual(audit["max_safe_u64_prod"], 65535 ** 3)
        self.assertEqual(audit["max_safe_u64_scaled_21"], 21 * (65535 ** 3))
        self.assertLessEqual(audit["max_safe_u64_scaled_21"], (1 << 64) - 1)

        c1785 = audit["coulomb_1785"]
        self.assertEqual(c1785["trial1_2_deg_prod"], 46656)
        self.assertEqual(c1785["trial1_2_halfdeg_prod"], 373248)
        self.assertEqual(c1785["trial3_raw_halfdeg_prod"], 332639)
        self.assertEqual(c1785["trial3_576_halfdeg_prod"], 332928)
        self.assertEqual(c1785["trial3_pred_tau_deg_exact"], "186624/289")
        self.assertEqual(c1785["trial3_raw_ratio"], "332639/373248")
        self.assertFalse(c1785["trial3_raw_passes_5pct"])
        self.assertFalse(c1785["trial3_576_passes_5pct"])

        self.assertEqual(audit["cube_quadruples"], 11 ** 4)
        self.assertEqual(audit["cube_valid"], 10 ** 4)
        self.assertEqual(audit["cube_exact"], 132)
        self.assertEqual(audit["cube_within_tol"], 258)
        self.assertEqual(audit["cube_closer_higher"], 16)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["allow_zero_distance_on_cube"], 100)
        self.assertEqual(mm["linear_instead_of_square_on_cube"], 210)
        self.assertEqual(mm["relax_tolerance_on_cube"], 44)
        self.assertEqual(mm["invert_monotonicity_on_cube"], 32)
        self.assertEqual(mm["narrow_overflow_witness_5000_1000"], 5000000000)

    def test_coulomb_primary_and_boundary_witnesses(self):
        # Coulomb (1785) Trials 1-2: exact inverse-square balance (46,656 in deg, 373,248 in half-deg).
        self.assertTrue(cnc.impl_coulomb_exact_match(36, 36, 144, 18))
        self.assertTrue(cnc.impl_coulomb_exact_match(72, 72, 288, 36))
        self.assertTrue(cnc.impl_coulomb_closer_higher_torsion(36, 36, 144, 18))
        self.assertFalse(cnc.impl_coulomb_closer_higher_torsion(144, 18, 36, 36))
        # Ideal Trial 3 at 9 deg / 576 deg -> exact match (373,248).
        self.assertTrue(cnc.impl_coulomb_exact_match(288, 36, 1152, 18))
        # Raw Trial 3 (575.5 at 8.5 deg) and rounded (576 at 8.5 deg) rejected at 5% tolerance.
        self.assertFalse(cnc.impl_coulomb_within_tolerance(72, 72, 1151, 17))
        self.assertFalse(cnc.impl_coulomb_within_tolerance(288, 36, 1152, 17))
        # Zero-distance & zero-torsion vacuity rejected.
        self.assertFalse(cnc.impl_coulomb_exact_match(36, 0, 144, 0))
        self.assertFalse(cnc.impl_coulomb_within_tolerance(36, 0, 144, 0))
        self.assertFalse(cnc.impl_coulomb_exact_match(0, 36, 0, 18))
        # Sharp 1/20 tolerance witness: (20, 1, 22, 1) is +10% > +5%.
        self.assertFalse(cnc.impl_coulomb_within_tolerance(20, 1, 22, 1))
        self.assertTrue(cnc.impl_coulomb_within_tolerance(20, 1, 21, 1))
        self.assertEqual(cnc.exact_pred_tau(36, 36, Fraction(17, 2)), Fraction(186624, 289))
        # Runtime u32 gate checks.
        self.assertEqual(cnc.impl_coulomb_checked_product_u32(4000, 1000), 4000000000)
        self.assertIsNone(cnc.impl_coulomb_checked_product_u32(4001, 1000))
        self.assertIsNone(cnc.impl_coulomb_checked_product_u32(5000, 1000))
        self.assertIsNone(cnc.impl_coulomb_checked_product_u32(0, 100))
        self.assertIsNone(cnc.impl_coulomb_checked_product_u32(100, 0))


class CoulombKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)

        m_exact = re.search(
            r"unfoldable pub CoulombExactRat.*?unfoldable pub CoulombWithinTolRat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_exact)
        exact_body = m_exact.group(0)
        self.assertIn("nat tau2 ≡ coulomb_pred_tau tau1 d1 d2", exact_body)
        self.assertNotIn("tau1 * (d1 * d1)", exact_body)

        m_tol = re.search(
            r"unfoldable pub CoulombWithinTolRat.*?unfoldable pub CoulombWithinTolNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_tol)
        tol_body = m_tol.group(0)
        self.assertIsNone(re.search(r"\b19\b", tol_body))
        self.assertIsNone(re.search(r"\b21\b", tol_body))
        self.assertIn("abs", tol_body)
        self.assertIn("coulomb_pred_tau", tol_body)

    def test_build_rule_and_antt_files_have_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_coulomb"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(cv.PIN, cnc.UPSTREAM)
        self.assertEqual(cv.TARGET, cnc.TARGET)
        for antt_rel in ("specs/Lib.antt", "proofs/Lib.antt"):
            code_lines = [
                line.split("--", 1)[0]
                for line in (PACKAGE / antt_rel).read_text("utf-8").splitlines()
            ]
            code_text = "\n".join(code_lines)
            self.assertIsNone(re.search(r"\b(axiom|postulate|admit|sorry)\b", code_text))

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(cnc.snapshot()), 5)


class CoulombNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(cnc, "PINNED", {"verify_coulomb.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Coulomb kernel input changed"):
                cnc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = cnc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in cnc.MUTANTS:
            mutated = cnc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_coulomb.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(cnc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(cnc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(cnc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(cnc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(cnc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = cnc.snapshot()
        stages = []
        mutant_order = list(cnc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_coulomb.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = cnc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return cnc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(cnc.subprocess, "run", side_effect=inspect):
            status = cnc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_coulomb.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(cnc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, cnc.digest(self.out / log_name))

    @patch.object(cnc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return cnc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(cnc.subprocess, "run", side_effect=inspect):
                rc = cnc.main([str(self.root), "--output", str(out_dir), "--mutants", "allow_zero_distance"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["allow_zero_distance"])
            self.assertEqual(len(report["all_mutants"]), 5)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "allow_zero_distance"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "allow_zero_distance"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    cnc.main(argv)
            self.assertEqual(ctx.exception.code, cnc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotIn(ctx.exception.code, (2, 3))
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in cnc.PINNED.items() if k != "verify_coulomb.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_coulomb_library_build_passed","event":"local_coulomb_library_build_passed",'
            f'"rattle":"{cnc.UPSTREAM}","target":"{cnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(cnc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_coulomb.py").read_text("utf-8")
        tree = ast.parse(src)
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
        res_norm = subprocess.run(
            [sys.executable, "-B", "-I", str(PACKAGE / "negative_control_coulomb.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PACKAGE / "negative_control_coulomb.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_norm.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["coulomb_1785"]["trial1_2_deg_prod"], 46656)
        self.assertEqual(parsed["cube_exact"], 132)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "coulomb-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        listed = set()
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertNotIn(rel, listed, f"Duplicate SHA256SUMS entry: {rel}")
            listed.add(rel)
            self.assertEqual(cnc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        actual = {p.relative_to(ev).as_posix() for p in ev.rglob("*") if p.is_file() and p != manifest}
        self.assertEqual(listed, actual, "Orphan or missing files vs SHA256SUMS")

        receipt = json.loads((ev / "receipt.json").read_text("utf-8"),
                             object_pairs_hook=cnc._unique_json_pairs)
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"),
                            object_pairs_hook=cnc._unique_json_pairs)
        expected_inputs = {k: v for k, v in cnc.PINNED.items() if k != "verify_coulomb.py"}
        self.assertEqual(receipt["event"], "local_coulomb_library_build_passed")
        self.assertEqual(receipt["rattle"], cnc.UPSTREAM)
        self.assertEqual(receipt["target"], cnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], cnc.PINNED["verify_coulomb.py"])
        self.assertEqual(report["runner_sha256"], cnc.digest(PACKAGE / "negative_control_coulomb.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        self.assertEqual((ev / "receipt.json").read_bytes(),
                         (ev / "control" / "positive.stdout.txt").read_bytes())
        for name in cnc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)
            self.assertIn("$BUILD_ROOT", pub_err)
            self.assertNotRegex(pub_err, r"/(?:home|Users)/")

    def test_verify_coulomb_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(cv, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                cv.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Coulomb kernel build failed", buf.getvalue())

    @patch.object(cnc, "matches_receipt", return_value=True)
    @patch.object(cnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = cnc.experiment(self.root, self.out, {}, mutant_names=["allow_zero_distance"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
