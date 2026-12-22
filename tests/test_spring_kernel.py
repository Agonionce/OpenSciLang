"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/spring.

These unit tests verify exact rational series and parallel Hookean spring
composition, compliance-unit conversion, AM-HM gap equality characterization,
elastic energy conservation, rigid-bar Cauchy-Schwarz no-tilt conditions,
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
from kernel.spring import negative_control_spring as snc
from kernel.spring import verify_spring as sv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "spring"


class SpringKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_compliance_sum_witnesses(self):
        audit = snc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])

        b = audit["bounds"]
        self.assertEqual(b["u8_sum_max"], 510)
        self.assertEqual(b["u8_stretch_max"], 130050)
        self.assertGreater(b["u8_stretch_max"], (1 << 16) - 1)
        self.assertEqual(b["u16_mul_max"], 65535 * 65535)
        self.assertLessEqual(b["u16_mul_max"], (1 << 32) - 1)
        self.assertEqual(b["u16_sum_max"], 131070)
        self.assertEqual(b["u16_stretch_num_max"], 65535 * 131070)
        self.assertGreater(b["u16_stretch_num_max"], (1 << 32) - 1)
        self.assertEqual(b["u16_compliance_overflow_200_200_200"], 80000)
        self.assertEqual(b["u32_series_stretch_overflow_40k_60k_60k"], 4800000000)

        cdiv = audit["compliance_1000_divisors"]
        self.assertEqual(cdiv["u8_divisors_1_to_255"], 14)
        self.assertEqual(cdiv["u8_admissible_1_to_255"], 12)
        self.assertEqual(cdiv["u8_excluded_gt_255"], [1, 2])
        self.assertEqual(cdiv["u16_admissible_total"], 14)

        grid = audit["u8_stiffness_grid_255x255"]
        self.assertEqual(grid["total_pairs"], 65025)
        self.assertEqual(grid["non_integer_series_pairs"], 64494)
        self.assertEqual(grid["min_am_hm_ratio"], 4)
        self.assertEqual(grid["am_hm_equality_diagonal_count"], 255)

        w = audit["witnesses"]
        self.assertEqual(w["flagship_200_500_ks"], "1000/7")
        self.assertEqual(w["flagship_200_500_xs_mm"], 70)
        self.assertEqual(w["flagship_200_500_xp_mm"], "100/7")
        self.assertEqual(w["flagship_200_500_energy_series_j"], "7/20")
        self.assertEqual(w["flagship_200_500_bar_mid_mm"], "35/2")
        self.assertTrue(w["flagship_200_500_bar_5_7_no_tilt"])
        self.assertFalse(w["flagship_200_500_bar_1_2_no_tilt"])
        self.assertEqual(w["u8_100_250_xs_mm"], 140)
        self.assertEqual(w["u8_100_250_xp_mm"], "200/7")
        self.assertEqual(w["stretch_ratio_xp_over_xs"], "10/49")

        self.assertEqual(audit["rigid_bar_grid"]["checked"], 1792)
        self.assertEqual(audit["rigid_bar_grid"]["no_tilt_hits"], 78)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["wrong_series_add_stiffness_on_grid"], 100)
        self.assertEqual(mm["wrong_parallel_equal_load_split_on_grid"], 90)
        self.assertEqual(mm["allow_zero_stiffness_on_grid"], 20)
        self.assertEqual(mm["wrong_bar_midpoint_assumption_on_grid"], 270)
        self.assertEqual(mm["narrow_u16_compliance_stretch_witness"], 80000)
        self.assertEqual(mm["narrow_u32_series_stretch_num_witness"], 4800000000)

    def test_primary_and_boundary_witnesses(self):
        # Flagship 200, 500 N/m, F = 10 N
        self.assertTrue(snc.exact_compliance_matches(200, 5))
        self.assertTrue(snc.exact_compliance_matches(500, 2))
        self.assertFalse(snc.exact_compliance_matches(1, 1000))
        self.assertFalse(snc.exact_compliance_matches(2, 500))
        self.assertFalse(snc.exact_compliance_matches(300, 3))
        self.assertEqual(snc.exact_series_stiffness(200, 500), Fraction(1000, 7))
        self.assertEqual(snc.exact_series_stretch(10, 200, 500), Fraction(7, 100))
        self.assertEqual(snc.exact_parallel_stiffness(200, 500), Fraction(700))
        self.assertEqual(snc.exact_parallel_stretch(10, 200, 500), Fraction(1, 70))
        self.assertEqual(snc.exact_parallel_load_share(10, 200, 500),
                         (Fraction(20, 7), Fraction(50, 7)))
        # Zero-force F = 0 boundary: 4 * x_p == x_s == 0 even when k1 != k2 (ratio >= 4 requires F > 0)
        self.assertEqual(snc.exact_series_stretch(0, 200, 500), Fraction(0))
        self.assertEqual(snc.exact_parallel_stretch(0, 200, 500), Fraction(0))
        self.assertEqual(4 * snc.exact_parallel_stretch(0, 200, 500),
                         snc.exact_series_stretch(0, 200, 500))
        self.assertEqual(snc.exact_parallel_load_share(0, 200, 500), (Fraction(0), Fraction(0)))
        # Zero stiffness rejected
        self.assertIsNone(snc.exact_series_stiffness(0, 500))
        self.assertIsNone(snc.exact_series_stiffness(200, 0))
        self.assertIsNone(snc.exact_series_stretch(10, 0, 500))
        self.assertIsNone(snc.exact_parallel_stiffness(0, 500))
        self.assertIsNone(snc.exact_parallel_stretch(10, 0, 500))
        self.assertIsNone(snc.exact_parallel_load_share(10, 0, 500))
        # Rigid bar no-tilt point
        self.assertTrue(snc.exact_bar_no_tilt(200, 500, 5, 7))
        self.assertFalse(snc.exact_bar_no_tilt(200, 500, 1, 2))
        self.assertFalse(snc.exact_bar_no_tilt(200, 500, 0, 7))
        self.assertFalse(snc.exact_bar_no_tilt(200, 500, 7, 7))
        self.assertEqual(snc.exact_bar_compliance(200, 500, 5, 7), Fraction(1, 700))
        self.assertEqual(snc.exact_bar_compliance(200, 500, 1, 2), Fraction(7, 4000))


class SpringKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)

        def section(start_pat, end_pat=None):
            pat = start_pat + (f".*?{end_pat}" if end_pat else ".*")
            m = re.search(pat, code_text, re.DOTALL)
            self.assertIsNotNone(m, f"Missing spec section {start_pat}")
            return m.group(0)

        comp = section(r"unfoldable pub ExactComplianceMmPerN", r"abbrev pub series_compliance_rat")
        self.assertIn("(c // 1000) ≡ inv (nat k)", comp)
        self.assertNotIn("k * c", comp)

        s_stiff = section(r"unfoldable pub SeriesStiffnessRat", r"unfoldable pub SeriesStretchRat")
        self.assertIn("(0 < num) × (0 < den)", s_stiff)
        self.assertIn("inv (num // den) ≡ inv (nat k1) +ℚ inv (nat k2)", s_stiff)
        self.assertNotIn("k1 * k2", s_stiff)
        self.assertNotIn("k1 + k2", s_stiff)

        s_str = section(r"unfoldable pub SeriesStretchRat", r"unfoldable pub ParallelStiffnessSpec")
        self.assertIn("(num // den) ≡ (f // k1) +ℚ (f // k2)", s_str)
        self.assertNotIn("k1 * k2", s_str)
        self.assertNotIn("k1 + k2", s_str)

        p_str = section(r"unfoldable pub ParallelStretchRat", r"unfoldable pub ParallelLoadShareRat")
        self.assertIn("nat k1 *ℚ (num // den) +ℚ nat k2 *ℚ (num // den) ≡ nat f", p_str)
        self.assertNotIn("k1 + k2", p_str)

        p_load = section(r"unfoldable pub ParallelLoadShareRat", r"unfoldable pub RigidBarPureTranslationRat")
        self.assertIn("(f1n // den) +ℚ (f2n // den) ≡ nat f", p_load)
        self.assertIn("(f1n // den) *ℚ inv (nat k1) ≡ (f2n // den) *ℚ inv (nat k2)", p_load)
        self.assertNotIn("f * k1", p_load)
        self.assertNotIn("k1 + k2", p_load)

        bar = section(r"unfoldable pub RigidBarPureTranslationRat")
        self.assertIn("((a_den - a_num) // a_den) *ℚ inv (nat k1) ≡ (a_num // a_den) *ℚ inv (nat k2)", bar)
        self.assertNotIn("* k2", bar)
        self.assertNotIn("* k1", bar)

    def test_build_rule_and_antt_files_have_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_spring"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(sv.PIN, snc.UPSTREAM)
        self.assertEqual(sv.TARGET, snc.TARGET)
        for antt_rel in ("specs/Lib.antt", "proofs/Lib.antt"):
            code_lines = [
                line.split("--", 1)[0]
                for line in (PACKAGE / antt_rel).read_text("utf-8").splitlines()
            ]
            code_text = "\n".join(code_lines)
            self.assertIsNone(re.search(r"\b(axiom|postulate|admit|sorry)\b", code_text))

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(snc.snapshot()), 5)


class SpringNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(snc, "PINNED", {"verify_spring.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Pinned digest mismatch"):
                snc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = snc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in snc.MUTANTS:
            mutated = snc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_spring.py"):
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
            self.assertEqual(command[1:3], ["-I", "verify_spring.py"])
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
                         ["python3", "-I", "verify_spring.py", "<rattle_root>"])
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
                rc = snc.main([str(self.root), "--output", str(out_dir), "--mutants", "wrong_series_add_stiffness"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["wrong_series_add_stiffness"])
            self.assertEqual(len(report["all_mutants"]), 6)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "wrong_series_add_stiffness"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "wrong_series_add_stiffness"],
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
        inputs = {k: v for k, v in snc.PINNED.items() if k != "verify_spring.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_spring_library_build_passed","event":"local_spring_library_build_passed",'
            f'"rattle":"{snc.UPSTREAM}","target":"{snc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(snc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_spring.py").read_text("utf-8")
        tree = ast.parse(src)
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
        res_norm = subprocess.run(
            [sys.executable, "-B", "-I", str(PACKAGE / "negative_control_spring.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PACKAGE / "negative_control_spring.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_norm.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["u8_stiffness_grid_255x255"]["non_integer_series_pairs"], 64494)
        self.assertEqual(parsed["rigid_bar_grid"]["no_tilt_hits"], 78)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "spring-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        listed = set()
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertNotIn(rel, listed, f"Duplicate SHA256SUMS entry: {rel}")
            listed.add(rel)
            self.assertEqual(snc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        actual = {p.relative_to(ev).as_posix() for p in ev.rglob("*") if p.is_file() and p != manifest}
        self.assertEqual(listed, actual, "Orphan or missing files vs SHA256SUMS")

        receipt = json.loads((ev / "receipt.json").read_text("utf-8"),
                             object_pairs_hook=snc._unique_json_pairs)
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"),
                            object_pairs_hook=snc._unique_json_pairs)
        expected_inputs = {k: v for k, v in snc.PINNED.items() if k != "verify_spring.py"}
        self.assertEqual(receipt["event"], "local_spring_library_build_passed")
        self.assertEqual(receipt["rattle"], snc.UPSTREAM)
        self.assertEqual(receipt["target"], snc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], snc.PINNED["verify_spring.py"])
        self.assertEqual(report["runner_sha256"], snc.digest(PACKAGE / "negative_control_spring.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        self.assertEqual((ev / "receipt.json").read_bytes(),
                         (ev / "control" / "positive.stdout.txt").read_bytes())
        base = snc.snapshot()
        expected_goals = {
            "wrong_series_add_stiffness": "SeriesStiffnessRat",
            "wrong_parallel_equal_load_split": "ParallelLoadShareRat",
            "allow_zero_stiffness": "SeriesStiffnessRat",
            "wrong_bar_midpoint_assumption": "RigidBarPureTranslationRat",
            "narrow_u16_compliance_stretch": "overflow_mul-result",
            "narrow_u32_series_stretch_num": "overflow_mul-num",
        }
        for name in snc.MUTANTS:
            m_entry = report["mutants"][name]
            self.assertEqual(m_entry["exit_code"], 1)
            self.assertEqual(m_entry["compiler_sha256"], receipt["compiler_sha256"])
            mutated = snc.mutate(base, name)
            self.assertEqual(
                (ev / "control" / f"mutant_{name}.rt").read_bytes(),
                mutated["src/lib.rt"],
                f"Published mutant_{name}.rt diverged from mutate()",
            )
            self.assertEqual(
                m_entry["inputs_sha256"],
                {k: snc.hashlib.sha256(v).hexdigest() for k, v in mutated.items() if k != "verify_spring.py"},
                f"Mutant {name} inputs_sha256 mismatch in report.json",
            )
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)
            self.assertIn(expected_goals[name], pub_err)
            self.assertIn("$BUILD_ROOT", pub_err)
            self.assertNotRegex(pub_err, r"/(?:home|Users)/")

    def test_verify_spring_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        with patch.object(sv, "verify", side_effect=err):
            with self.assertRaises(SystemExit) as ctx:
                sv.main(["."])
        self.assertEqual(ctx.exception.code, 42)

    @patch.object(snc, "matches_receipt", return_value=True)
    @patch.object(snc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = snc.experiment(self.root, self.out, {}, mutant_names=["wrong_series_add_stiffness"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
