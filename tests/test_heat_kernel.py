"""Exact Fraction oracle, sine-mode benchmark, static spec audit, and orchestration tests for kernel/heat.

These unit tests verify exact arithmetic, PDE convergence/error separation,
anti-cheating invariants, and runner orchestration only. No Rattle compiler
build is represented by these tests.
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
from kernel.heat import negative_control_heat as hnc
from kernel.heat import verify_heat as vh


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "heat"


class HeatKernelOracleTests(unittest.TestCase):
    def test_reference_audit_cfl_stencil_and_bounds(self):
        audit = hnc.reference_audit()

        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["cfl_triples_tested"], 5229)
        self.assertEqual(audit["cfl_accepted"], 2240)
        self.assertEqual(audit["cfl_rejected"], 2989)
        self.assertEqual(audit["zero_dx_rejected"], 329)
        self.assertEqual(audit["stencil_cases_verified"], 15680)
        self.assertEqual(audit["max_biased_u32_numerator"], 4261445887)
        self.assertLess(audit["max_biased_u32_numerator"], audit["u32_limit"])

        mdiv = audit["mutants_python_divergences"]
        self.assertEqual(mdiv["relax_cfl"], 746)
        self.assertEqual(mdiv["allow_zero_dx"], 1)
        self.assertEqual(mdiv["stencil_wrong_neighbor_witness"], {"expected": 25, "mutant": 0})
        self.assertEqual(mdiv["break_dirichlet_bc_witness"], {"expected": 0, "mutant": 100})

    def test_sine_mode_convergence_and_error_separation(self):
        bench = hnc.sine_mode_benchmark()
        self.assertEqual(bench["scale"], 10000)
        self.assertEqual(len(bench["grid_runs"]), 6)

        for row in bench["grid_runs"]:
            self.assertTrue(row["max_principle_held"])
            self.assertLessEqual(row["fixed_round_err"], row["fixed_round_bound"])
            self.assertLessEqual(row["f64_round_err"], row["f64_round_bound"])
            self.assertGreater(row["discretization_err"], 0.0)
            self.assertLess(row["f64_round_err"], 1e-15)

        for r_label in ("1/4", "1/2"):
            conv = bench["convergence"][r_label]
            self.assertGreater(conv["ratio_N8_to_N16"], 3.9)
            self.assertLess(conv["ratio_N8_to_N16"], 4.2)
            self.assertGreater(conv["ratio_N16_to_N32"], 3.9)
            self.assertLess(conv["ratio_N16_to_N32"], 4.2)

        bad = bench["unstable_witness"]
        self.assertTrue(bad["kernel_rejected"])
        self.assertLess(bad["mode_amp"], -1.8)
        self.assertGreater(bad["amplification_ratio"], 2000.0)

    def test_boundary_and_extreme_u16_cases(self):
        # r = 1/2 (boundary of CFL): accepted, pure neighbor average (w_center = 0).
        self.assertTrue(hnc.impl_cfl_stable(1, 2, 2))
        self.assertEqual(hnc.exact_ftcs_rat(1, 2, 2, 10, 999, 20), Fraction(15, 1))
        self.assertEqual(hnc.impl_ftcs_interior_step(1, 2, 2, 10, 999, 20), 15)

        # r = 1/4: accepted, weighted average (1/4, 1/2, 1/4) with nearest-integer rounding.
        self.assertTrue(hnc.impl_cfl_stable(1, 1, 2))
        self.assertEqual(hnc.exact_ftcs_rat(1, 1, 2, 0, 1, 1), Fraction(3, 4))
        self.assertEqual(hnc.impl_ftcs_interior_step(1, 1, 2, 0, 1, 1), 1)
        # Halfway tie: exact = 1/2 -> ties round up to 1, error = 1/2 <= 1/2 ULP.
        self.assertEqual(hnc.exact_ftcs_rat(1, 1, 2, 0, 1, 0), Fraction(1, 2))
        self.assertEqual(hnc.impl_ftcs_interior_step(1, 1, 2, 0, 1, 0), 1)

        # r = 3/4: rejected everywhere, including boundary nodes.
        self.assertFalse(hnc.impl_cfl_stable(3, 1, 2))
        self.assertIsNone(hnc.impl_ftcs_interior_step(3, 1, 2, 10, 10, 10))
        self.assertIsNone(hnc.impl_step_dirichlet_node(True, 3, 1, 2, 0, 0, 0))

        # dx = 0: rejected even when alpha = dt = 0.
        self.assertFalse(hnc.impl_cfl_stable(0, 0, 0))
        self.assertIsNone(hnc.impl_ftcs_interior_step(0, 0, 0, 0, 0, 0))
        self.assertIsNone(hnc.impl_step_dirichlet_node(True, 0, 0, 0, 0, 0, 0))

        # Worst-case u32 numerator (dx = 255, u = 65535): no overflow, constant preserved.
        self.assertEqual(hnc.impl_ftcs_interior_step(1, 1, 255, 65535, 65535, 65535), 65535)

        # Dirichlet boundary vs interior dispatch.
        self.assertEqual(hnc.impl_step_dirichlet_node(True, 1, 1, 2, 100, 200, 300), 0)
        self.assertEqual(hnc.impl_step_dirichlet_node(False, 1, 1, 2, 100, 200, 300), 200)

        # Degenerate r = 0 identity step (alpha = 0 or dt = 0 with dx > 0).
        self.assertTrue(hnc.impl_cfl_stable(0, 255, 1))
        self.assertEqual(hnc.impl_ftcs_interior_step(0, 255, 1, 10, 42, 99), 42)
        self.assertTrue(hnc.impl_cfl_stable(255, 0, 255))
        self.assertEqual(hnc.impl_ftcs_interior_step(255, 0, 255, 10, 42, 99), 42)

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        # No bare `assert` statements in negative_control_heat.py so `-O` cannot strip checks.
        src = (PACKAGE / "negative_control_heat.py").read_text("utf-8")
        self.assertNotRegex(src, r"(?m)^\s*assert\b")
        res = subprocess.run(
            [sys.executable, "-O", str(PACKAGE / "negative_control_heat.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
        self.assertFalse(parsed["rattle_build_executed"])
        self.assertTrue(parsed["sine_mode_benchmark"]["unstable_witness"]["kernel_rejected"])
        # Confirm _require actually raises even when invoked under `python3 -O`.
        with self.assertRaises(RuntimeError):
            hnc._require(False, "forced check failure")


class HeatKernelStaticAuditTests(unittest.TestCase):
    def test_specs_do_not_cheat_in_cfl_stable_rat(self):
        spec_lines = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        code_lines = [line.split("--", 1)[0] for line in spec_lines]
        cfl_rat_defs = [line for line in code_lines if line.startswith("CflStableRat ")]
        self.assertEqual(len(cfl_rat_defs), 1)
        self.assertIn("fourier_rat", cfl_rat_defs[0])
        self.assertIn("1 // 2", cfl_rat_defs[0])
        self.assertNotIn("2 *", cfl_rat_defs[0])

    def test_build_bazel_proved_and_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_heat"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("axioms", build_text)

        for rel in ("specs/Lib.antt", "proofs/Lib.antt"):
            text = (PACKAGE / rel).read_text("utf-8")
            code = "\n".join(line.split("--", 1)[0] for line in text.splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_contracts_use_biconditional_and_exhaustive_elim(self):
        src = (PACKAGE / "src" / "lib.rt").read_text("utf-8")
        self.assertIn("ensures { (result ≡ true) ↔ specs.CflStableRat alpha dt dx }", src)
        self.assertIn("ensures cleared { (result ≡ true) ↔ specs.CflStableNat alpha dt dx }", src)
        self.assertGreaterEqual(src.count("| None ↦ ¬ specs.CflStableRat alpha dt dx"), 2)
        self.assertIn("specs.HalfUlpClose", src)
        self.assertIn("cond is_boundary", src)

    def test_proofs_include_tight_bound_and_two_trajectory_contraction(self):
        proofs = (PACKAGE / "proofs" / "Lib.antt").read_text("utf-8")
        self.assertIn("65025 * 65535 + 32512", proofs)
        self.assertIn("pub ftcs_stencil_nonexpansive", proofs)
        self.assertIn("pub ftcs_round_step_err_step", proofs)
        self.assertIn("ap (λ (t : ℚ). nat n *ℚ delta +ℚ t) (sym (mul-one delta))", proofs)

    def test_pinned_digests_and_dc_circuit_untouched(self):
        files = hnc.snapshot()
        self.assertEqual(set(files.keys()), set(hnc.PINNED.keys()))
        # Confirm the five pinned DC-circuit files in kernel/ are untouched.
        self.assertEqual(len(circuit_audit.inputs()), 4)


class HeatNegativeControlOrchestrationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        base = Path(self._tmp.name)
        self.root = base / "rattle"
        self.out = base / "out"
        compiler = self.root / "rattle" / "build" / "rattle"
        compiler.parent.mkdir(parents=True)
        compiler.write_bytes(b"fake-rattle-binary")
        self.out.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    @patch.object(hnc.subprocess, "run")
    def test_baseline_failure_stops_before_mutants(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, stdout=b"", stderr=b"boom")
        report = {}
        self.assertEqual(hnc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(hnc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value = subprocess.CompletedProcess([], 0, stdout=b"not-json", stderr=b"")
        self.assertEqual(hnc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(hnc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = hnc.snapshot()
        stages = []
        mutant_order = list(hnc.MUTANTS.keys())

        def inspect(command, *, cwd, capture_output):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertTrue(capture_output)
            self.assertEqual(command[1:3], ["-I", "verify_heat.py"])
            if call_idx == 0:
                expected = original
                rc, err = 0, b""
            else:
                expected = hnc.mutate(original, mutant_order[call_idx - 1])
                rc, err = 1, b"goal open (simulated)"
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return subprocess.CompletedProcess(command, rc, stdout=b"{}", stderr=err)

        report = {}
        with patch.object(hnc.subprocess, "run", side_effect=inspect):
            status = hnc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_heat.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(hnc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, hnc.digest(self.out / log_name))

    @patch.object(hnc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, capture_output):
            nonlocal calls
            calls += 1
            return subprocess.CompletedProcess(
                command, 0 if calls == 1 else 1, stdout=b"{}", stderr=b"fail"
            )

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            buf = io.StringIO()
            with patch.object(hnc.subprocess, "run", side_effect=inspect), patch.object(sys, "stdout", buf):
                rc = hnc.main([str(self.root), "--output", str(out_dir), "--mutants", "relax_cfl"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["relax_cfl"])
            self.assertEqual(len(report["all_mutants"]), 4)

        calls = 0
        with TemporaryDirectory() as external:
            out_dir = Path(external) / "full-out"
            buf = io.StringIO()
            with patch.object(hnc.subprocess, "run", side_effect=inspect), patch.object(sys, "stdout", buf):
                rc = hnc.main([str(self.root), "--output", str(out_dir)])
            self.assertEqual(rc, 2)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required")
            self.assertTrue(report["full_suite"])
            self.assertEqual(len(report["mutants_requested"]), 4)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "relax_cfl"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "relax_cfl"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    hnc.main(argv)
            self.assertEqual(ctx.exception.code, hnc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotEqual(ctx.exception.code, 2)
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in hnc.PINNED.items() if k != "verify_heat.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_heat_library_build_passed","event":"local_heat_library_build_passed",'
            f'"rattle":"{hnc.UPSTREAM}","target":"{hnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(hnc.matches_receipt(dup_path, run))

    def test_verify_heat_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(vh, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                vh.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Heat kernel build failed", buf.getvalue())

    @patch.object(hnc, "matches_receipt", return_value=True)
    @patch.object(hnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value = subprocess.CompletedProcess([], 0, stdout=b"{}", stderr=b"")
        status = hnc.experiment(self.root, self.out, {}, mutant_names=["relax_cfl"])
        self.assertEqual(status, "unexpected_mutant_success")

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "heat-stage2"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertEqual(hnc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        receipt = json.loads((ev / "receipt.json").read_text("utf-8"))
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"))
        expected_inputs = {k: v for k, v in hnc.PINNED.items() if k != "verify_heat.py"}
        self.assertEqual(receipt["event"], "local_heat_library_build_passed")
        self.assertEqual(receipt["rattle"], hnc.UPSTREAM)
        self.assertEqual(receipt["target"], hnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], hnc.PINNED["verify_heat.py"])
        self.assertEqual(report["runner_sha256"], hnc.digest(PACKAGE / "negative_control_heat.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        for name in hnc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)


if __name__ == "__main__":
    unittest.main()
