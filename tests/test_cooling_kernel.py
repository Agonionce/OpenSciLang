"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/cooling.

These unit tests verify exact rational regime discrimination, AM-GM separation,
ambient-shift invariance, zero-axiom static audits, runner orchestration, and
published evidence manifest integrity. They do not invoke the Rattle compiler.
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
from kernel.cooling import negative_control_cooling as cnc
from kernel.cooling import verify_cooling as cv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "cooling"


class CoolingKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_newton_1701_witnesses(self):
        audit = cnc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])

        b = audit["bounds"]
        self.assertEqual(b["u16_sq_max"], 65535 * 65535)
        self.assertLessEqual(b["u16_sq_max"], (1 << 32) - 1)
        self.assertEqual(b["rad_factor_u16_max"], 4 * (65535 ** 3))
        self.assertLessEqual(b["rad_factor_u16_max"], (1 << 64) - 1)
        self.assertEqual(b["u16_overflow_witness_300_300"], 90000)
        self.assertGreater(b["u16_overflow_witness_300_300"], (1 << 16) - 1)

        n1701 = audit["newton_1701"]
        self.assertTrue(n1701["geometric_witness_4_2_1"])
        self.assertFalse(n1701["linear_counterexample_4_2_0_geometric"])
        self.assertTrue(n1701["linear_pos_5_3_1_sub_geometric"])
        self.assertTrue(n1701["ambient_100_60_40_ta20_geometric"])
        self.assertFalse(n1701["ambient_raw_100_60_40_geometric"])
        self.assertEqual(n1701["radiative_iron_1000c_q01"], "236/495")
        self.assertEqual(n1701["radiative_iron_1000c_q12"], "81/118")
        self.assertEqual(n1701["radiative_iron_1000c_back_extrap_d0_exact"], "55696/81")
        self.assertEqual(n1701["rad_factor_1273_283"], 2646161608)
        self.assertEqual(n1701["rad_factor_small_283"], 90660748)
        self.assertEqual(n1701["rad_factor_ratio_1000c_approx"], 29.19)

        self.assertEqual(audit["cube_triples"], 21 ** 3)
        self.assertEqual(audit["cube_strict_pos"], 1140)
        self.assertEqual(
            audit["cube_geometric"] + audit["cube_radiative"] + audit["cube_sub_geometric"],
            audit["cube_strict_pos"],
        )
        self.assertEqual(audit["cube_geometric"], 11)
        self.assertEqual(audit["cube_radiative"], 358)
        self.assertEqual(audit["cube_sub_geometric"], 771)
        self.assertEqual(audit["cube_linear_all"], 100)
        self.assertEqual(audit["cube_linear_pos"], 90)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["conflate_linear_with_geometric_on_cube"], 101)
        self.assertEqual(mm["allow_zero_temp_on_cube"], 190)
        self.assertEqual(mm["flip_radiative_ineq_on_cube"], 1129)
        self.assertEqual(mm["drop_strict_decreasing_on_cube"], 31)
        self.assertEqual(mm["narrow_u16_mul_witness_300_300"], 90000)
        self.assertEqual(mm["forget_ambient_subtraction_on_grid"], 33)

    def test_cooling_primary_and_boundary_witnesses(self):
        # Newton (1701) minimal geometric vs linear counterexample
        self.assertTrue(cnc.exact_geometric(4, 2, 1))
        self.assertFalse(cnc.exact_linear(4, 2, 1))
        self.assertTrue(cnc.exact_linear(4, 2, 0))
        self.assertFalse(cnc.exact_geometric(4, 2, 0))
        self.assertFalse(cnc.exact_sub_geometric(4, 2, 0))
        # Positive linear => sub-geometric, never geometric or radiative
        self.assertTrue(cnc.exact_linear(5, 3, 1))
        self.assertTrue(cnc.exact_sub_geometric(5, 3, 1))
        self.assertFalse(cnc.exact_geometric(5, 3, 1))
        self.assertFalse(cnc.exact_radiative(5, 3, 1))
        # Radiative 1000 C iron slab: d1/d0 < d2/d1
        self.assertTrue(cnc.exact_radiative(990, 472, 324))
        self.assertFalse(cnc.exact_geometric(990, 472, 324))
        self.assertFalse(cnc.exact_sub_geometric(990, 472, 324))
        # Constant and heating triples rejected
        self.assertFalse(cnc.exact_geometric(2, 2, 2))
        self.assertFalse(cnc.exact_geometric(1, 2, 4))
        # Ambient-shift invariance (Error B)
        self.assertTrue(cnc.exact_above_ambient(100, 60, 40, 20))
        self.assertTrue(cnc.exact_above_ambient(373, 333, 313, 293))
        self.assertFalse(cnc.exact_geometric(100, 60, 40))
        self.assertEqual(Fraction(472 * 472, 324), Fraction(55696, 81))


class CoolingKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)

        for name, next_name, needle in (
            ("GeometricDecayRat", "GeometricDecayNat", "(d1 // d0) ≡ (d2 // d1)"),
            ("RadiativeSuperLinearRat", "RadiativeSuperLinearNat", "(d1 // d0) <ℚ (d2 // d1)"),
            ("SubGeometricRat", "SubGeometricNat", "(d2 // d1) <ℚ (d1 // d0)"),
        ):
            m = re.search(rf"unfoldable pub {name}.*?abbrev pub {next_name}", code_text, re.DOTALL)
            self.assertIsNotNone(m, f"Missing {name} block")
            body = m.group(0)
            self.assertIn(needle, body)
            self.assertNotIn("d1 * d1", body)
            self.assertNotIn("d0 * d2", body)

    def test_build_rule_and_antt_files_have_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_cooling"', build_text)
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


class CoolingNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(cnc, "PINNED", {"verify_cooling.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Pinned digest mismatch"):
                cnc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = cnc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in cnc.MUTANTS:
            mutated = cnc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_cooling.py"):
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
            self.assertEqual(command[1:3], ["-I", "verify_cooling.py"])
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
                         ["python3", "-I", "verify_cooling.py", "<rattle_root>"])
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
                rc = cnc.main([str(self.root), "--output", str(out_dir), "--mutants", "flip_radiative_ineq"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["flip_radiative_ineq"])
            self.assertEqual(len(report["all_mutants"]), 6)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "flip_radiative_ineq"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "flip_radiative_ineq"],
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
        inputs = {k: v for k, v in cnc.PINNED.items() if k != "verify_cooling.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_cooling_library_build_passed","event":"local_cooling_library_build_passed",'
            f'"rattle":"{cnc.UPSTREAM}","target":"{cnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(cnc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_cooling.py").read_text("utf-8")
        tree = ast.parse(src)
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
        res_norm = subprocess.run(
            [sys.executable, "-B", "-I", str(PACKAGE / "negative_control_cooling.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PACKAGE / "negative_control_cooling.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_norm.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["cube_geometric"], 11)
        self.assertEqual(parsed["cube_radiative"], 358)
        self.assertEqual(parsed["cube_sub_geometric"], 771)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "cooling-classics"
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
        expected_inputs = {k: v for k, v in cnc.PINNED.items() if k != "verify_cooling.py"}
        self.assertEqual(receipt["event"], "local_cooling_library_build_passed")
        self.assertEqual(receipt["rattle"], cnc.UPSTREAM)
        self.assertEqual(receipt["target"], cnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], cnc.PINNED["verify_cooling.py"])
        self.assertEqual(report["runner_sha256"], cnc.digest(PACKAGE / "negative_control_cooling.py"))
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

    def test_verify_cooling_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        with patch.object(cv, "verify", side_effect=err):
            with self.assertRaises(SystemExit) as ctx:
                cv.main(["."])
        self.assertEqual(ctx.exception.code, 42)

    @patch.object(cnc, "matches_receipt", return_value=True)
    @patch.object(cnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = cnc.experiment(self.root, self.out, {}, mutant_names=["flip_radiative_ineq"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
