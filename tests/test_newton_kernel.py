"""Check the Newton parallelogram Rattle/AnTT kernel, offline oracle, and evidence bundle."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

from kernel import audit, verify
from kernel.newton import negative_control_newton as nnc

ROOT = Path(__file__).resolve().parents[1]
KDIR = ROOT / "kernel" / "newton"
BUNDLE = ROOT / "evidence" / "rattle" / "newton-classics"
CONTRIB = ROOT / "contributions" / "newton-source" / "rattle-parallelogram-kernel.json"

PRIVACY_RE = re.compile(r"(/home/|/Users/|C:\\Users)", re.IGNORECASE)
AXIOM_RE = re.compile(r"\b(postulate|axiom)\b")

EXPECTED_MUTANT_MARKERS = {
    "drop_y_component": (
        "RattleTheorem",
        "src/lib.rt:32:1",
        "goal returns, line 37",
        "specs.norm_sq x y",
        "found 1 error",
    ),
    "drop_cross_term": (
        "RattleTheorem",
        "src/lib.rt:58:1",
        "goal returns, line 61",
        "specs.resultant_norm_sq vx vy wx wy",
        "found 1 error",
    ),
    "wrong_dot_sign": (
        "RattleTheorem",
        "src/lib.rt:58:1",
        "goal returns, line 61",
        "specs.resultant_norm_sq vx vy wx wy",
        "-ℤ ((pos 2) *ℤ dot_product.result)",
        "found 1 error",
    ),
    "scalar_sum_conflation": (
        "RattleTheorem",
        "src/lib.rt:58:1",
        "goal returns, line 61",
        "specs.resultant_norm_sq vx vy wx wy",
        "(args.vx *ℤ args.wy) +ℤ (args.vy *ℤ args.wx)",
        "found 1 error",
    ),
    "i32_overflow_narrow": (
        "RattleTheorem",
        "src/lib.rt:32:1",
        "goal overflow_add-result, line 37",
        "InRange (int_sort i32) ((x32.result *ℤ x32.result) +ℤ (y32.result *ℤ y32.result))",
        "found 1 error",
    ),
}


def read_json(path: Path):
    return json.loads(path.read_bytes(), object_pairs_hook=audit.unique)


class NewtonKernelTests(unittest.TestCase):
    def test_pinned_kernel_inputs_and_anti_cheating(self):
        files = nnc.snapshot()
        self.assertEqual(set(files), set(nnc.PINNED))
        for rel in ("specs/Lib.antt", "proofs/Lib.antt"):
            code = "\n".join(
                line.split("--", 1)[0] for line in files[rel].decode("utf-8").splitlines()
            )
            self.assertIsNone(AXIOM_RE.search(code), f"Unexpected axiom token in {rel}")
        spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in files["specs/Lib.antt"].decode("utf-8").splitlines()
        )
        self.assertNotIn("pos 2 *ℤ dot", spec_code)
        build_text = files["BUILD.bazel"].decode("utf-8")
        self.assertIn("proved = True", build_text)
        self.assertNotIn("axioms", build_text)

    def test_manifest_receipt_report_and_mutants(self):
        listed = (BUNDLE / "SHA256SUMS").read_text("ascii").splitlines()
        actual = [
            f"{verify.sha256(p)}  {p.name}"
            for p in sorted(BUNDLE.iterdir())
            if p.is_file() and p.name != "SHA256SUMS"
        ]
        self.assertCountEqual(listed, actual)
        self.assertEqual(len(listed), 14)

        receipt = read_json(BUNDLE / "receipt.json")
        report = read_json(BUNDLE / "report.json")
        self.assertEqual(receipt["event"], "local_library_build_passed")
        self.assertEqual(receipt["target"], "openscilang_newton")
        self.assertEqual(receipt["rattle"], verify.PIN)
        self.assertEqual(receipt["bazel"], audit.BAZEL)
        self.assertEqual(report["status"], "review_required")
        self.assertTrue(report["full_suite"])
        self.assertEqual(report["rattle"], verify.PIN)
        self.assertEqual(report["verifier_sha256"], nnc.PINNED["verify_newton.py"])
        self.assertEqual(
            report["runner_sha256"],
            verify.sha256(KDIR / "negative_control_newton.py"),
        )
        self.assertEqual(report["positive"]["exit_code"], 0)
        self.assertTrue(report["positive"]["unchanged"])
        self.assertEqual(receipt["inputs_sha256"], report["positive"]["inputs_sha256"])
        self.assertEqual(
            receipt["inputs_sha256"],
            {k: v for k, v in nnc.PINNED.items() if k != "verify_newton.py"},
        )

        pos_log = (BUNDLE / "positive.stderr.public.txt").read_text("utf-8")
        self.assertIn("Build completed successfully", pos_log)
        self.assertIn("openscilang_newton.typing", pos_log)

        self.assertEqual(set(report["mutants"]), set(EXPECTED_MUTANT_MARKERS))
        for name, markers in EXPECTED_MUTANT_MARKERS.items():
            with self.subTest(mutant=name):
                rec = report["mutants"][name]
                self.assertEqual(rec["exit_code"], 1)
                self.assertTrue(rec["unchanged"])
                self.assertEqual(
                    rec["compiler_sha256"], report["positive"]["compiler_sha256"]
                )
                rt_path = BUNDLE / f"{name}.rt"
                self.assertEqual(
                    hashlib.sha256(rt_path.read_bytes()).hexdigest(),
                    rec["inputs_sha256"]["src/lib.rt"],
                )
                log_text = (BUNDLE / f"{name}.stderr.public.txt").read_text("utf-8")
                self.assertIn("$BUILD_ROOT", log_text)
                for marker in markers:
                    self.assertIn(marker, log_text)

    def test_python_oracle_and_cli_usage_codes(self):
        script = str(KDIR / "negative_control_newton.py")
        normal = subprocess.run(
            [sys.executable, "-I", script, "--python-only"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        opt = subprocess.run(
            [sys.executable, "-I", "-O", script, "--python-only"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(normal.returncode, 0, normal.stderr)
        self.assertEqual(opt.returncode, 0, opt.stderr)
        self.assertEqual(normal.stdout, opt.stdout)
        payload = json.loads(normal.stdout)
        self.assertEqual(payload["event"], "newton_python_oracle_passed")
        self.assertEqual(payload["max_bounds"]["norm_sq_i16"], 2147483648)

        bad_combo = subprocess.run(
            [sys.executable, "-I", script, "--python-only", str(ROOT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad_combo.returncode, nnc.EX_USAGE)
        missing = subprocess.run(
            [sys.executable, "-I", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(missing.returncode, nnc.EX_USAGE)

    def test_privacy_and_gitattributes_pins(self):
        gitattrs = (ROOT / ".gitattributes").read_text("utf-8")
        for line in (
            "kernel/newton/BUILD.bazel text eol=lf",
            "kernel/newton/verify_newton.py text eol=lf",
            "kernel/newton/negative_control_newton.py text eol=lf",
        ):
            self.assertIn(line, gitattrs)

        paths = list(KDIR.rglob("*")) + list(BUNDLE.rglob("*")) + [CONTRIB]
        for path in paths:
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            self.assertFalse(path.is_symlink(), f"Symlink not allowed: {path}")
            self.assertIsNone(
                PRIVACY_RE.search(path.read_text("utf-8")),
                f"Host path leak detected in {path}",
            )


if __name__ == "__main__":
    unittest.main()
