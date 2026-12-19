"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/hooke.

These unit tests verify exact rational Hooke proportionality, elastic yield-limit
gating, U = (1/2)kx^2 energy, baseline-shift invariance, zero-axiom static audits,
runner orchestration, and published evidence manifest integrity. They do not
invoke the Rattle compiler themselves.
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
from kernel.hooke import negative_control_hooke as hnc
from kernel.hooke import verify_hooke as hv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "hooke"


class HookeKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_hooke_1678_witnesses(self):
        audit = hnc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])

        b = audit["bounds"]
        self.assertEqual(b["u16_sq_max"], 65535 * 65535)
        self.assertLessEqual(b["u16_sq_max"], (1 << 32) - 1)
        self.assertEqual(b["u16_cube_max"], 65535 ** 3)
        self.assertLessEqual(b["u16_cube_max"], (1 << 64) - 1)
        self.assertEqual(b["energy_u_max"], 140731046002688)
        self.assertEqual(b["u16_energy_overflow_10_100"], 100000)
        self.assertGreater(b["u16_energy_overflow_10_100"], (1 << 16) - 1)

        h1678 = audit["hooke_1678"]
        self.assertTrue(h1678["helical_spaces_1_2_8_valid"])
        self.assertTrue(h1678["watch_wheel_10_50_deg_valid"])
        self.assertEqual(h1678["steel_wire_x_yield_scaled"], 762)
        self.assertTrue(h1678["steel_wire_4kg_x608_elastic"])
        self.assertTrue(h1678["steel_wire_past_yield_x1143_rejected"])
        self.assertTrue(h1678["baseline_l0_100_subtracted_valid"])
        self.assertTrue(h1678["baseline_raw_110_120_rejected"])
        self.assertTrue(h1678["baseline_pan_15_25_rejected"])
        self.assertTrue(h1678["energy_k10_x4_u80_valid"])
        self.assertTrue(h1678["energy_k10_x4_u160_rejected"])

        self.assertEqual(audit["cube_quadruples"], 9 ** 4)
        self.assertEqual(audit["cube_x_yield"], 6)
        self.assertEqual(audit["cube_valid"], 2304)
        self.assertEqual(audit["cube_proportional"], 108)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["ignore_yield_limit_on_cube"], 52)
        self.assertEqual(mm["drop_half_in_energy_on_grid"], 140)
        self.assertEqual(mm["allow_zero_extension_on_cube"], 64)
        self.assertEqual(mm["wrong_cross_ratio_on_cube"], 120)
        self.assertEqual(mm["narrow_u16_energy_witness_10_100"], 100000)
        self.assertEqual(mm["forget_baseline_subtraction_on_grid"], 144)

    def test_hooke_primary_and_boundary_witnesses(self):
        # Hooke 1678 spaces & watch wheel
        self.assertTrue(hnc.exact_hooke_proportional(1, 1, 2, 2, 8))
        self.assertTrue(hnc.exact_hooke_proportional(2, 2, 8, 8, 8))
        self.assertTrue(hnc.exact_hooke_proportional(1, 10, 5, 50, 50))
        # Steel wire yield boundary (x_yield = 762)
        self.assertTrue(hnc.exact_hooke_proportional(1, 152, 4, 608, 762))
        self.assertFalse(hnc.exact_hooke_proportional(1, 152, 15, 1143, 762))
        self.assertEqual(hnc.impl_checked_force(10, 608, 762), 6080)
        self.assertIsNone(hnc.impl_checked_force(10, 763, 762))
        self.assertIsNone(hnc.impl_checked_force(10, 0, 762))
        self.assertEqual(hnc.impl_superposition_force(10, 3, 4, 10), 70)
        self.assertIsNone(hnc.impl_superposition_force(10, 6, 5, 10))
        # Baseline tare Failure Mode A
        self.assertTrue(hnc.exact_above_baseline(1, 110, 2, 120, 100, 50))
        self.assertTrue(hnc.exact_above_baseline(1, 210, 2, 220, 200, 50))
        self.assertFalse(hnc.exact_hooke_proportional(1, 110, 2, 120, 200))
        self.assertFalse(hnc.exact_hooke_proportional(1, 15, 2, 25, 50))
        # Elastic potential energy U = (1/2)kx^2 & quadratic scaling
        self.assertTrue(hnc.exact_elastic_energy(10, 4, 10, 80))
        self.assertTrue(hnc.exact_elastic_energy(10, 8, 10, 320))
        self.assertFalse(hnc.exact_elastic_energy(10, 4, 10, 160))
        self.assertFalse(hnc.exact_elastic_energy(10, 11, 10, 605))
        # Zero extension rejected
        self.assertFalse(hnc.exact_hooke_proportional(10, 0, 20, 0, 100))
        self.assertEqual(Fraction(1, 2) * 10 * 4 * 4, Fraction(80))


class HookeKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)

        m_prop = re.search(
            r"unfoldable pub HookeProportionalRat.*?abbrev pub HookeProportionalNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_prop)
        prop_body = m_prop.group(0)
        self.assertIn("(f1 // x1) ≡ (f2 // x2)", prop_body)
        self.assertNotIn("f1 * x2", prop_body)
        self.assertNotIn("f2 * x1", prop_body)

        m_eng = re.search(
            r"unfoldable pub ElasticEnergyRat.*?abbrev pub ElasticEnergyNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_eng)
        eng_body = m_eng.group(0)
        self.assertIn("(1 // 2)", eng_body)
        self.assertNotIn("2 * u", eng_body)

    def test_build_rule_and_antt_files_have_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_hooke"', build_text)
        self.assertIn("proved = True", build_text)
        self.assertNotIn("proved = False", build_text)
        self.assertNotIn("axioms", build_text)
        self.assertEqual(hv.PIN, hnc.UPSTREAM)
        self.assertEqual(hv.TARGET, hnc.TARGET)
        for antt_rel in ("specs/Lib.antt", "proofs/Lib.antt"):
            code_lines = [
                line.split("--", 1)[0]
                for line in (PACKAGE / antt_rel).read_text("utf-8").splitlines()
            ]
            code_text = "\n".join(code_lines)
            self.assertIsNone(re.search(r"\b(axiom|postulate|admit|sorry)\b", code_text))

    def test_pinned_dc_circuit_untouched(self):
        self.assertEqual(len(circuit_audit.inputs()), 4)
        self.assertEqual(len(hnc.snapshot()), 5)


class HookeNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(hnc, "PINNED", {"verify_hooke.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Pinned digest mismatch"):
                hnc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = hnc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in hnc.MUTANTS:
            mutated = hnc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_hooke.py"):
                self.assertEqual(mutated[key], base[key])

    @patch.object(hnc.subprocess, "run")
    def test_failed_baseline_stops(self, run):
        run.return_value.returncode = 1
        report = {}
        self.assertEqual(hnc.experiment(self.root, self.out, report), "baseline_inconclusive")
        run.assert_called_once()
        self.assertNotIn("mutants", report)

    @patch.object(hnc.subprocess, "run")
    def test_zero_exit_without_receipt_stops(self, run):
        run.return_value.returncode = 0
        self.assertEqual(hnc.experiment(self.root, self.out, {}), "baseline_inconclusive")
        run.assert_called_once()

    @patch.object(hnc, "matches_receipt", return_value=True)
    def test_nonzero_mutants_require_human_review(self, _):
        original = hnc.snapshot()
        stages = []
        mutant_order = list(hnc.MUTANTS.keys())

        def inspect(command, *, cwd, stdout, stderr):
            call_idx = len(stages)
            stages.append(cwd)
            self.assertEqual(command[1:3], ["-I", "verify_hooke.py"])
            if call_idx == 0:
                expected = original
                rc = 0
            else:
                expected = hnc.mutate(original, mutant_order[call_idx - 1])
                stderr.write(b"goal open (simulated)")
                rc = 1
            self.assertEqual(expected, {k: (cwd / k).read_bytes() for k in original})
            return hnc.subprocess.CompletedProcess(command, rc)

        report = {}
        with patch.object(hnc.subprocess, "run", side_effect=inspect):
            status = hnc.experiment(self.root, self.out, report)
        self.assertEqual(status, "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["mutants_requested"], mutant_order)
        self.assertEqual(report["all_mutants"], mutant_order)
        self.assertEqual(report["positive"]["command"],
                         ["python3", "-I", "verify_hooke.py", "<rattle_root>"])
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

        def inspect(command, *, cwd, stdout, stderr):
            nonlocal calls
            calls += 1
            return hnc.subprocess.CompletedProcess(command, 0 if calls == 1 else 1)

        with TemporaryDirectory() as external:
            out_dir = Path(external) / "subset-out"
            with patch.object(hnc.subprocess, "run", side_effect=inspect):
                rc = hnc.main([str(self.root), "--output", str(out_dir), "--mutants", "ignore_yield_limit"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["ignore_yield_limit"])
            self.assertEqual(len(report["all_mutants"]), 6)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "ignore_yield_limit"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "ignore_yield_limit"],
                     ["--python-only", "--output", str(self.out / "ignored")],
                     ["--python-only", str(self.root)]):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    hnc.main(argv)
            self.assertEqual(ctx.exception.code, hnc.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)
            self.assertNotIn(ctx.exception.code, (2, 3))
        self.assertFalse((self.out / "report.json").exists())

    def test_matches_receipt_rejects_duplicate_json_keys(self):
        inputs = {k: v for k, v in hnc.PINNED.items() if k != "verify_hooke.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_hooke_library_build_passed","event":"local_hooke_library_build_passed",'
            f'"rattle":"{hnc.UPSTREAM}","target":"{hnc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(hnc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_hooke.py").read_text("utf-8")
        tree = ast.parse(src)
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
        res_norm = subprocess.run(
            [sys.executable, "-B", "-I", str(PACKAGE / "negative_control_hooke.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PACKAGE / "negative_control_hooke.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_norm.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["cube_proportional"], 108)
        self.assertEqual(parsed["cube_valid"], 2304)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "hooke-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        listed = set()
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertNotIn(rel, listed, f"Duplicate SHA256SUMS entry: {rel}")
            listed.add(rel)
            self.assertEqual(hnc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        actual = {p.relative_to(ev).as_posix() for p in ev.rglob("*") if p.is_file() and p != manifest}
        self.assertEqual(listed, actual, "Orphan or missing files vs SHA256SUMS")

        receipt = json.loads((ev / "receipt.json").read_text("utf-8"),
                             object_pairs_hook=hnc._unique_json_pairs)
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"),
                            object_pairs_hook=hnc._unique_json_pairs)
        expected_inputs = {k: v for k, v in hnc.PINNED.items() if k != "verify_hooke.py"}
        self.assertEqual(receipt["event"], "local_hooke_library_build_passed")
        self.assertEqual(receipt["rattle"], hnc.UPSTREAM)
        self.assertEqual(receipt["target"], hnc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], hnc.PINNED["verify_hooke.py"])
        self.assertEqual(report["runner_sha256"], hnc.digest(PACKAGE / "negative_control_hooke.py"))
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertEqual(report["positive"]["compiler_sha256"], receipt["compiler_sha256"])
        self.assertEqual((ev / "receipt.json").read_bytes(),
                         (ev / "control" / "positive.stdout.txt").read_bytes())
        for name in hnc.MUTANTS:
            self.assertEqual(report["mutants"][name]["exit_code"], 1)
            pub_err = (ev / "control" / f"mutant_{name}.stderr.public.txt").read_text("utf-8")
            self.assertIn("Checking the theorem", pub_err)
            self.assertIn("RattleTheorem", pub_err)
            self.assertIn("$BUILD_ROOT", pub_err)
            self.assertNotRegex(pub_err, r"/(?:home|Users)/")

    def test_verify_hooke_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        with patch.object(hv, "verify", side_effect=err):
            with self.assertRaises(SystemExit) as ctx:
                hv.main(["."])
        self.assertEqual(ctx.exception.code, 42)

    @patch.object(hnc, "matches_receipt", return_value=True)
    @patch.object(hnc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = hnc.experiment(self.root, self.out, {}, mutant_names=["ignore_yield_limit"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
