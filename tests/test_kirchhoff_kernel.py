"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/kirchhoff.

These unit tests verify exact rational nodal arithmetic, anti-cheating invariants,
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
from kernel.kirchhoff import negative_control_kirchhoff as knc
from kernel.kirchhoff import verify_kirchhoff as kv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "kirchhoff"


class KirchhoffKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_kirchhoff_1845_bridges(self):
        audit = knc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])

        b = audit["bounds"]
        self.assertEqual(b["single_drop_i16_u16_min"], -32768 * 65535)
        self.assertEqual(b["single_drop_i16_u16_max"], 32767 * 65535)
        self.assertEqual(b["max_3term_kvl_magnitude"], 3 * 32768 * 65535)
        self.assertGreater(b["max_3term_kvl_magnitude"], (1 << 31) - 1)
        self.assertEqual(b["i32_overflow_witness_value"], 3000000000)
        self.assertGreater(b["i32_overflow_witness_value"], (1 << 31) - 1)
        self.assertEqual(b["u16_sq_max"], 65535 * 65535)
        self.assertLessEqual(b["u16_sq_max"], (1 << 32) - 1)

        k1845 = audit["kirchhoff_1845"]
        self.assertEqual(k1845["balanced_w2_20_denom"], 95)
        self.assertEqual(k1845["balanced_currents_scaled"], [6, -6, 4, -4, 0, 10])
        self.assertEqual(k1845["balanced_direction_flip_residual"], "12/95")
        self.assertEqual(k1845["unbalanced_w2_21_denom"], 3203)
        self.assertEqual(k1845["unbalanced_currents_scaled"], [198, -195, 133, -136, 3, 331])
        self.assertEqual(k1845["unbalanced_i5"], "3/3203")
        self.assertEqual(k1845["buggy_loop2_balanced_residual"], "0")
        self.assertEqual(k1845["buggy_loop2_unbalanced_residual"], "-30/3203")
        self.assertEqual(k1845["single_loop_ohm_current"], "2")

        self.assertEqual(audit["bridge_cube_quadruples"], 11 ** 4)
        self.assertEqual(audit["bridge_cube_valid"], 10 ** 4)
        self.assertEqual(audit["bridge_cube_balanced"], 278)
        self.assertEqual(audit["kcl_signed_grid"], 7 ** 3)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["drop_kcl_branch_on_grid"], 72)
        self.assertEqual(mm["wrong_kvl_galv_sign_on_grid"], 294)
        self.assertEqual(mm["allow_zero_resistor_on_cube"], 441)
        self.assertEqual(mm["wrong_bridge_cross_product_on_cube"], 356)
        self.assertEqual(mm["narrow_kvl_overflow_witness"], 3000000000)

    def test_kirchhoff_primary_and_boundary_witnesses(self):
        # Balanced bridge (10, 20, 15, 30, 5)
        pot_bal, cur_bal, ib_bal = knc.solve_kirchhoff_bridge(10, 20, 15, 30, 5)
        self.assertEqual(pot_bal["C"], pot_bal["D"])
        self.assertEqual(cur_bal[5], Fraction(0))
        self.assertEqual(ib_bal, Fraction(2, 19))
        self.assertTrue(knc.impl_wheatstone_balanced(10, 20, 15, 30))
        self.assertTrue(knc.impl_wheatstone_balanced(15, 30, 10, 20))
        self.assertTrue(knc.impl_wheatstone_balanced(10, 15, 20, 30))
        # Unbalanced bridge (10, 21, 15, 30, 5)
        pot_unb, cur_unb, ib_unb = knc.solve_kirchhoff_bridge(10, 21, 15, 30, 5)
        self.assertNotEqual(pot_unb["C"], pot_unb["D"])
        self.assertEqual(cur_unb[5], Fraction(3, 3203))
        self.assertEqual(ib_unb, Fraction(331, 3203))
        self.assertFalse(knc.impl_wheatstone_balanced(10, 21, 15, 30))
        # Zero-resistor rejection
        self.assertFalse(knc.impl_wheatstone_balanced(0, 20, 0, 30))
        self.assertFalse(knc.impl_wheatstone_balanced(10, 0, 15, 0))
        self.assertFalse(knc.impl_wheatstone_balanced(10, 20, 0, 0))
        # Cross-product swap counterexample
        self.assertFalse(knc.impl_wheatstone_balanced(10, 15, 30, 20))


class KirchhoffKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)

        m_rat = re.search(
            r"unfoldable pub BridgeBalancedRat.*?abbrev pub BridgeBalancedNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_rat)
        rat_body = m_rat.group(0)
        self.assertIn("(w1 // w2) ≡ (w3 // w4)", rat_body)
        self.assertNotIn("w1 * w4", rat_body)
        self.assertNotIn("w2 * w3", rat_body)

        m_tr = re.search(r"unfoldable pub BridgeTransposeRat.*", code_text, re.DOTALL)
        self.assertIsNotNone(m_tr)
        tr_body = m_tr.group(0)
        self.assertIn("(w1 // w3) ≡ (w2 // w4)", tr_body)
        self.assertNotIn("w1 * w4", tr_body)

    def test_build_rule_and_antt_files_have_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_kirchhoff"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(kv.PIN, knc.UPSTREAM)
        self.assertEqual(kv.TARGET, knc.TARGET)
        for antt_rel in ("specs/Lib.antt", "proofs/Lib.antt"):
            code_lines = [
                line.split("--", 1)[0]
                for line in (PACKAGE / antt_rel).read_text("utf-8").splitlines()
            ]
            code_text = "\n".join(code_lines)
            self.assertIsNone(re.search(r"\b(axiom|postulate|admit|sorry)\b", code_text))

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(knc.snapshot()), 5)


class KirchhoffNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(knc, "PINNED", {"verify_kirchhoff.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Pinned digest mismatch"):
                knc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = knc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in knc.MUTANTS:
            mutated = knc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_kirchhoff.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(knc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(knc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(knc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(knc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(knc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = knc.snapshot()
        stages = []
        mutant_order = list(knc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_kirchhoff.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = knc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return knc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(knc.subprocess, "run", side_effect=inspect):
            status = knc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_kirchhoff.py", "<rattle_root>"])
        self.assertEqual(len(set(stages)), 1 + len(mutant_order))
        self.assertFalse(any(stage.exists() for stage in stages))
        self.assertEqual(knc.snapshot(), original)
        self.assertEqual(set(report["mutants"].keys()), set(mutant_order))
        for name in mutant_order:
            self.assertTrue((self.out / f"mutant_{name}.rt").is_file())
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            for log_name, digest_val in report["mutants"][name]["logs_sha256"].items():
                self.assertEqual(digest_val, knc.digest(self.out / log_name))

    @patch.object(knc, "matches_receipt", return_value=True)
    def test_subset_run_returns_distinct_status_and_exit_code(self, _):
        calls = 0

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return knc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(knc.subprocess, "run", side_effect=inspect):
                rc = knc.main([str(self.root), "--output", str(out_dir), "--mutants", "wrong_kvl_galv_sign"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["wrong_kvl_galv_sign"])
            self.assertEqual(len(report["all_mutants"]), 5)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "wrong_kvl_galv_sign"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "wrong_kvl_galv_sign"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    knc.main(argv)
            self.assertEqual(ctx.exception.code, knc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotIn(ctx.exception.code, (2, 3))
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in knc.PINNED.items() if k != "verify_kirchhoff.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_kirchhoff_library_build_passed","event":"local_kirchhoff_library_build_passed",'
            f'"rattle":"{knc.UPSTREAM}","target":"{knc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(knc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_kirchhoff.py").read_text("utf-8")
        tree = ast.parse(src)
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
        res_norm = subprocess.run(
            [sys.executable, "-B", "-I", str(PACKAGE / "negative_control_kirchhoff.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PACKAGE / "negative_control_kirchhoff.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_norm.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["kirchhoff_1845"]["unbalanced_i5"], "3/3203")
        self.assertEqual(parsed["bridge_cube_balanced"], 278)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "kirchhoff-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        listed = set()
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertNotIn(rel, listed, f"Duplicate SHA256SUMS entry: {rel}")
            listed.add(rel)
            self.assertEqual(knc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        actual = {p.relative_to(ev).as_posix() for p in ev.rglob("*") if p.is_file() and p != manifest}
        self.assertEqual(listed, actual, "Orphan or missing files vs SHA256SUMS")

        receipt = json.loads((ev / "receipt.json").read_text("utf-8"),
                             object_pairs_hook=knc._unique_json_pairs)
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"),
                            object_pairs_hook=knc._unique_json_pairs)
        expected_inputs = {k: v for k, v in knc.PINNED.items() if k != "verify_kirchhoff.py"}
        self.assertEqual(receipt["event"], "local_kirchhoff_library_build_passed")
        self.assertEqual(receipt["rattle"], knc.UPSTREAM)
        self.assertEqual(receipt["target"], knc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], knc.PINNED["verify_kirchhoff.py"])
        self.assertEqual(report["runner_sha256"], knc.digest(PACKAGE / "negative_control_kirchhoff.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        self.assertEqual((ev / "receipt.json").read_bytes(),
                         (ev / "control" / "positive.stdout.txt").read_bytes())
        for name in knc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)
            self.assertIn("$BUILD_ROOT", pub_err)
            self.assertNotRegex(pub_err, r"/(?:home|Users)/")

    def test_verify_kirchhoff_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        with patch.object(kv, "verify", side_effect=err):
            with self.assertRaises(SystemExit) as ctx:
                kv.main(["."])
        self.assertEqual(ctx.exception.code, 42)

    @patch.object(knc, "matches_receipt", return_value=True)
    @patch.object(knc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = knc.experiment(self.root, self.out, {}, mutant_names=["wrong_kvl_galv_sign"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
