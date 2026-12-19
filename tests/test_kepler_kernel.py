"""Exact Fraction oracle, static spec audit, and orchestration tests for kernel/kepler.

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
from kernel.kepler import negative_control_kepler as knc
from kernel.kepler import verify_kepler as kv


PACKAGE = Path(__file__).resolve().parents[1] / "kernel" / "kepler"


class KeplerKernelOracleTests(unittest.TestCase):
    def test_exhaustive_oracle_and_astronomical_systems(self):
        audit = knc.reference_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["t_max"], 3300)
        self.assertEqual(audit["a_max"], 1900)
        self.assertEqual(audit["tol_den"], 200)
        self.assertEqual(audit["max_safe_cross_u64"], (3300 ** 2) * (1900 ** 3))
        self.assertEqual(audit["max_safe_scaled_201_u64"], 201 * (3300 ** 2) * (1900 ** 3))
        self.assertLessEqual(audit["max_safe_scaled_201_u64"], (1 << 64) - 1)
        self.assertEqual(audit["outside_scaled_3700_1900"], 201 * (3700 ** 2) * (1900 ** 3))
        self.assertGreater(audit["outside_scaled_3700_1900"], (1 << 64) - 1)

        self.assertEqual(audit["uranus_neptune_lhs_75bit"], 25597981167156455710900)
        self.assertEqual(audit["uranus_neptune_rhs_75bit"], 25604078554299674367000)
        self.assertEqual(audit["uranus_neptune_u64_wrap_lhs"], 12347136921307619508)
        self.assertEqual(audit["uranus_neptune_u64_wrap_rhs"], 18444524064526275608)

        self.assertEqual(audit["inner_planet_pairs_pass"], 6)
        self.assertEqual(audit["outer_planet_pairs_pass"], 6)
        self.assertEqual(audit["galilean_moon_pairs_pass"], 6)

        self.assertEqual(audit["cube_quadruples"], 11 ** 4)
        self.assertEqual(audit["cube_valid"], 10 ** 4)
        self.assertEqual(audit["cube_exact"], 104)
        self.assertEqual(audit["cube_within_tol"], 108)

        mm = audit["mutant_mismatches"]
        self.assertEqual(mm["drop_positivity_guard_on_cube"], 441)
        self.assertEqual(mm["swap_exponents_on_cube"], 8)
        self.assertEqual(mm["relax_tolerance_bound_on_cube"], 1)
        self.assertEqual(mm["relax_tolerance_witness_2000_2007_ratio"], "4028049/4000000")
        self.assertEqual(mm["narrow_u32_cross_witness_100_100"], 10 ** 10)

    def test_kepler_primary_and_boundary_witnesses(self):
        # Kepler (1619) Item XI: (27, 9) and (8, 4) -> 27^2 * 4^3 = 8^2 * 9^3 = 46,656.
        self.assertTrue(knc.impl_kepler_exact_match(27, 9, 8, 4))
        self.assertEqual(knc.impl_kepler_checked_cross_u64(27, 9, 8, 4), (46656, 46656))
        # Swapped exponents T^3 * a^2 fail Item XI (314,928 != 41,472).
        self.assertNotEqual((27 ** 3) * (4 ** 2), (8 ** 3) * (9 ** 2))

        # Inner planets, outer giants, Galilean moons inside 1/200 tolerance.
        self.assertTrue(knc.impl_kepler_within_tolerance(1461, 1000, 2748, 1524))
        self.assertTrue(knc.impl_kepler_within_tolerance(237, 260, 3296, 1503))
        self.assertTrue(knc.impl_kepler_within_tolerance(177, 422, 1669, 1883))

        # Cross-central-body Moon rejection and zero-input vacuity rejection.
        self.assertFalse(knc.impl_kepler_within_tolerance(1461, 1000, 109, 3))
        self.assertFalse(knc.impl_kepler_exact_match(0, 0, 1461, 1000))
        self.assertFalse(knc.impl_kepler_within_tolerance(0, 0, 1461, 1000))

        # Sharp 1/200 tolerance witness (2000, 1, 2007, 1): 4,028,049/4,000,000 in (1.005, 1.01].
        self.assertFalse(knc.impl_kepler_within_tolerance(2000, 1, 2007, 1))
        self.assertGreater(Fraction(2007 ** 2, 2000 ** 2), Fraction(201, 200))
        self.assertLessEqual(Fraction(2007 ** 2, 2000 ** 2), Fraction(202, 200))

        # Runtime u64 gate rejects 75-bit Uranus-Neptune and T = 3301 outside safe box.
        self.assertIsNone(knc.impl_kepler_checked_cross_u64(60190, 30070, 30687, 19189))
        self.assertIsNone(knc.impl_kepler_checked_cross_u64(3301, 1, 1, 1))
        self.assertIsNone(knc.impl_kepler_checked_cross_u64(0, 1, 1, 1))


class KeplerKernelStaticAuditTests(unittest.TestCase):
    def test_rational_specs_do_not_cheat(self):
        spec_text = (PACKAGE / "specs" / "Lib.antt").read_text("utf-8")
        code_lines = [line.split("--", 1)[0] for line in spec_text.splitlines()]
        code_text = "\n".join(code_lines)

        m_exact = re.search(
            r"unfoldable pub KeplerExactRat.*?unfoldable pub KeplerWithinTolRat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_exact)
        exact_body = m_exact.group(0)
        self.assertIn("kepler_ratio t1 a1 ≡ kepler_ratio t2 a2", exact_body)
        self.assertNotIn("a2 * a2 * a2", exact_body)

        m_tol = re.search(
            r"unfoldable pub KeplerWithinTolRat.*?unfoldable pub KeplerWithinTolNat",
            code_text,
            re.DOTALL,
        )
        self.assertIsNotNone(m_tol)
        tol_body = m_tol.group(0)
        self.assertIsNone(re.search(r"\b199\b", tol_body))
        self.assertIsNone(re.search(r"\b201\b", tol_body))
        self.assertIn("abs", tol_body)
        self.assertIn("kepler_ratio", tol_body)

    def test_build_rule_and_antt_files_have_zero_axioms(self):
        build_text = (PACKAGE / "BUILD.bazel").read_text("utf-8")
        self.assertIn('name = "openscilang_kepler"', build_text)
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


class KeplerNegativeControlOrchestrationTests(unittest.TestCase):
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
        with patch.object(knc, "PINNED", {"verify_kepler.py": "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Kepler kernel input changed"):
                knc.snapshot()

    def test_mutate_produces_distinct_sources(self):
        base = knc.snapshot()
        seen = {base["src/lib.rt"]}
        for name in knc.MUTANTS:
            mutated = knc.mutate(base, name)
            self.assertNotIn(mutated["src/lib.rt"], seen)
            seen.add(mutated["src/lib.rt"])
            for key in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt", "verify_kepler.py"):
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
            self.assertEqual(command[1:3], ["-I", "verify_kepler.py"])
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
                         ["python3", "-I", "verify_kepler.py", "<rattle_root>"])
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
                rc = knc.main([str(self.root), "--output", str(out_dir), "--mutants", "drop_positivity_guard"])
            self.assertEqual(rc, 3)
            report = json.loads((out_dir / "report.json").read_text("utf-8"))
            self.assertEqual(report["status"], "review_required_subset")
            self.assertFalse(report["full_suite"])
            self.assertEqual(report["mutants_requested"], ["drop_positivity_guard"])
            self.assertEqual(len(report["all_mutants"]), 5)

    def test_cli_usage_error_never_collides_with_review_required(self):
        for argv in (["--mutants", "drop_positivity_guard"],
                     [str(self.root), "--output", str(self.root / "inside-checkout")],
                     ["--python-only", "--mutants", "drop_positivity_guard"],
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
        inputs = {k: v for k, v in knc.PINNED.items() if k != "verify_kepler.py"}
        run = {"compiler_sha256": "abc", "inputs_sha256": inputs}
        dup_path = self.out / "dup.json"
        dup_path.write_text(
            '{"event":"local_kepler_library_build_passed","event":"local_kepler_library_build_passed",'
            f'"rattle":"{knc.UPSTREAM}","target":"{knc.TARGET}","bazel":"bazel 9.3.1",'
            f'"compiler_sha256":"abc","inputs_sha256":{json.dumps(inputs)}}}',
            encoding="utf-8",
        )
        self.assertFalse(knc.matches_receipt(dup_path, run))

    def test_python_optimized_mode_does_not_strip_oracle_checks(self):
        src = (PACKAGE / "negative_control_kepler.py").read_text("utf-8")
        tree = ast.parse(src)
        self.assertFalse(any(isinstance(node, ast.Assert) for node in ast.walk(tree)))
        res_norm = subprocess.run(
            [sys.executable, "-I", str(PACKAGE / "negative_control_kepler.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-O", "-I", str(PACKAGE / "negative_control_kepler.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_norm.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["inner_planet_pairs_pass"], 6)
        self.assertEqual(parsed["outer_planet_pairs_pass"], 6)
        self.assertEqual(parsed["galilean_moon_pairs_pass"], 6)

    def test_published_rattle_evidence_matches_pinned_inputs_and_manifest(self):
        ev = Path(__file__).resolve().parents[1] / "evidence" / "rattle" / "kepler-classics"
        manifest = ev / "SHA256SUMS"
        self.assertTrue(manifest.is_file())
        listed = set()
        for line in manifest.read_text("utf-8").splitlines():
            digest_hex, rel = line.split("  ", 1)
            self.assertNotIn(rel, listed, f"Duplicate SHA256SUMS entry: {rel}")
            listed.add(rel)
            self.assertEqual(knc.digest(ev / rel), digest_hex, f"Digest mismatch for {rel}")
        # Verify zero unmanifested orphan files in the evidence directory.
        actual = {p.relative_to(ev).as_posix() for p in ev.rglob("*") if p.is_file() and p != manifest}
        self.assertEqual(listed, actual, "Orphan or missing files vs SHA256SUMS")

        receipt = json.loads((ev / "receipt.json").read_text("utf-8"),
                             object_pairs_hook=knc._unique_json_pairs)
        report = json.loads((ev / "control" / "report.json").read_text("utf-8"),
                            object_pairs_hook=knc._unique_json_pairs)
        expected_inputs = {k: v for k, v in knc.PINNED.items() if k != "verify_kepler.py"}
        self.assertEqual(receipt["event"], "local_kepler_library_build_passed")
        self.assertEqual(receipt["rattle"], knc.UPSTREAM)
        self.assertEqual(receipt["target"], knc.TARGET)
        self.assertEqual(receipt["inputs_sha256"], expected_inputs)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["verifier_sha256"], knc.PINNED["verify_kepler.py"])
        self.assertEqual(report["runner_sha256"], knc.digest(PACKAGE / "negative_control_kepler.py"))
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

    def test_verify_kepler_preserves_bazel_exit_code(self):
        err = subprocess.CalledProcessError(returncode=42, cmd=["bazel", "build"])
        buf = io.StringIO()
        with patch.object(kv, "verify", side_effect=err), patch.object(sys, "stderr", buf):
            with self.assertRaises(SystemExit) as ctx:
                kv.main(["."])
        self.assertEqual(ctx.exception.code, 42)
        self.assertIn("Kepler kernel build failed", buf.getvalue())

    @patch.object(knc, "matches_receipt", return_value=True)
    @patch.object(knc.subprocess, "run")
    def test_unexpected_mutant_success(self, run, _):
        run.return_value.returncode = 0
        status = knc.experiment(self.root, self.out, {}, mutant_names=["drop_positivity_guard"])
        self.assertEqual(status, "unexpected_mutant_success")


if __name__ == "__main__":
    unittest.main()
