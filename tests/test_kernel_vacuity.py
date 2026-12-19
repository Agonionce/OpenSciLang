"""Check the published real-Rattle kernel-vacuity evidence bundle as data (no compiler/shell)."""
import hashlib
import json
from pathlib import Path
import re
import unittest

from kernel import audit, verify


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "evidence" / "rattle" / "kernel-vacuity"

PRIVACY_RE = re.compile(r"(/home/|/Users/|C:\\Users)", re.IGNORECASE)
AXIOM_RE = re.compile(r"\b(postulate|axiom)\b")

EXPECTED_EXITS = {
    "A0_baseline_true": 0,
    "A1_ignore_i_unchanged_proof": 1,
    "A2_vacuous_ignore_i_refl": 0,
    "A3_vacuous_zero_refl": 0,
    "A4_vacuous_double_mul": 0,
    "B0_strengthened_true": 0,
    "B1_strengthened_reject_ignore_i": 1,
    "B2_strengthened_reject_zero": 1,
    "B3_strengthened_reject_double": 1,
    "B4_strengthened_reject_i_r2": 1,
    "B5_strengthened_reject_bad_series": 1,
    "B6_antt_refutations": 0,
}

NEGATIVE_MARKERS = {
    "A1_ignore_i_unchanged_proof": (
        "RattleTheorem",
        "proofs/Lib.antt:16:25",
        "Path ℕ (r1 + r2) (r1 + r2)",
        "Path ℕ (i * (r1 + r2)) (i * r1 + i * r2)",
        "found 1 error",
    ),
    "B1_strengthened_reject_ignore_i": (
        "RattleTheorem",
        "proofs/Lib.antt:24:29",
        "voltage_add_current i j r = omega",
        "found 1 error",
    ),
    "B2_strengthened_reject_zero": (
        "RattleTheorem",
        "proofs/Lib.antt:24:16",
        "Path ℕ 0 1",
        "voltage_unit = refl",
        "found 1 error",
    ),
    "B3_strengthened_reject_double": (
        "RattleTheorem",
        "proofs/Lib.antt:24:16",
        "Path ℕ 2 1",
        "voltage_unit = refl",
        "found 1 error",
    ),
    "B4_strengthened_reject_i_r2": (
        "RattleTheorem",
        "proofs/Lib.antt:24:34",
        "voltage_add_resistance i r1 r2 = omega",
        "found 1 error",
    ),
    "B5_strengthened_reject_bad_series": (
        "RattleTheorem",
        "proofs/Lib.antt:27:25",
        "split_voltage i r1 r2 = omega",
        "found 1 error",
    ),
}


def read_json(path: Path):
    return json.loads(path.read_bytes(), object_pairs_hook=audit.unique)


class KernelVacuityEvidence(unittest.TestCase):
    def test_manifest_and_privacy(self):
        listed = (BUNDLE / "SHA256SUMS").read_text("ascii").splitlines()
        actual = [
            f"{verify.sha256(p)}  {p.relative_to(BUNDLE).as_posix()}"
            for p in BUNDLE.rglob("*")
            if p.is_file() and p not in (BUNDLE / "README.md", BUNDLE / "SHA256SUMS")
        ]
        self.assertCountEqual(listed, actual)
        self.assertEqual(len(listed), 61)
        for p in BUNDLE.rglob("*"):
            if p.is_file():
                self.assertFalse(p.is_symlink(), f"Symlink not allowed: {p}")
                self.assertIsNone(PRIVACY_RE.search(p.read_text("utf-8")), f"Path leak in {p}")

    def test_report_pins_and_baseline_match(self):
        rep = read_json(BUNDLE / "report.json")
        self.assertEqual(rep["event"], "kernel_vacuity_empirical_matrix")
        self.assertEqual(rep["rattle"], verify.PIN)
        self.assertEqual(rep["bazel"], audit.BAZEL)
        self.assertIn("--define=checked=off", rep["flags"])
        self.assertNotIn("--define=checked=take", rep["flags"])
        self.assertEqual(set(rep["cases"]), set(EXPECTED_EXITS))
        for rel in ("BUILD.bazel", "specs/Lib.antt", "src/lib.rt", "proofs/Lib.antt"):
            self.assertEqual(
                (BUNDLE / "A0_baseline_true" / rel).read_bytes(),
                (ROOT / "kernel" / rel).read_bytes(),
            )
        self.assertEqual(
            rep["cases"]["A0_baseline_true"]["inputs_sha256"],
            audit.inputs(),
        )

    def test_all_twelve_cases_and_diagnostics(self):
        rep = read_json(BUNDLE / "report.json")
        for name, expected_exit in EXPECTED_EXITS.items():
            rec = rep["cases"][name]
            with self.subTest(case=name):
                self.assertEqual(rec["expected_exit"], expected_exit)
                self.assertEqual(rec["actual_exit"], expected_exit)
                self.assertIs(rec["matched_expectation"], True)
                for rel, digest in rec["inputs_sha256"].items():
                    path = BUNDLE / name / rel
                    self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)
                    if rel.endswith(".antt"):
                        code_only = "\n".join(l.split("--", 1)[0] for l in path.read_text("utf-8").splitlines())
                        self.assertIsNone(AXIOM_RE.search(code_only))
                log = (BUNDLE / name / "build.public.txt").read_text("utf-8")
                if expected_exit == 0:
                    self.assertIn("Build completed successfully", log)
                    self.assertIn("openscilang.typing", log)
                else:
                    self.assertIn("$BUILD_ROOT", log)
                    for marker in NEGATIVE_MARKERS[name]:
                        self.assertIn(marker, log)

    def test_strengthened_uniqueness_and_refutations(self):
        b0 = (BUNDLE / "B0_strengthened_true/proofs/Lib.antt").read_text("utf-8")
        for decl in (
            "pub voltage_unit : voltage 1 1 ≡ 1",
            "pub voltage_add_current",
            "pub voltage_add_resistance",
            "additive_linear",
            "pub bilinear_unique",
            "pub voltage_is_mul : (i r : ℕ) → voltage i r ≡ i * r",
            "pub series_is_add : (r1 r2 : ℕ) → series r1 r2 ≡ r1 + r2",
            "pub circuit_is_spec : (i r1 r2 : ℕ) → circuit i r1 r2 ≡ i * (r1 + r2)",
        ):
            self.assertIn(decl, b0)
        b6 = (BUNDLE / "B6_antt_refutations/proofs/Lib.antt").read_text("utf-8")
        for decl in (
            "pub refute_ignore_i",
            "pub refute_zero",
            "pub refute_double",
            "pub refute_i_r2",
            "pub refute_bad_series",
        ):
            self.assertIn(decl, b6)


if __name__ == "__main__":
    unittest.main()
