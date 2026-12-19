"""Check the published build record as data, without invoking Rattle or a shell."""
import hashlib
import json
from pathlib import Path
import unittest

from kernel import audit, negative_control as control

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "evidence" / "rattle" / "20261219T083506Z"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class PublishedRun(unittest.TestCase):
    def test_public_files_and_original_receipt(self):
        listed = (RUN / "SHA256SUMS").read_text("ascii").splitlines()
        actual = sorted(f"{control.digest(p)}  {p.relative_to(RUN).as_posix()}"
                        for p in RUN.rglob("*") if p.is_file()
                        and p.name not in ("README.md", "SHA256SUMS"))
        self.assertEqual(sorted(listed), actual)
        r = json.loads((RUN / "receipt.json").read_bytes(), object_pairs_hook=audit.unique)
        self.assertEqual(r["run"], RUN.name)
        self.assertEqual(r["event"], "local_library_build_passed")
        self.assertEqual(r["openscilang"], control.BASELINE)
        self.assertEqual(r["rattle"], control.UPSTREAM)
        self.assertEqual(r["bazel"], audit.BAZEL)
        self.assertEqual(r["inputs_sha256"], audit.inputs())
        hashes = (RUN / "bootstrap.sha256").read_text("ascii").splitlines()
        self.assertEqual(hashes, [r["compiler_sha256"] + "  " + f for f in audit.BINARIES])
        for key, file in (("bootstrap.sha256", "bootstrap.sha256"), ("verify.log", "verify.log.txt")):
            self.assertEqual(control.digest(RUN / file), r["evidence"][key])
        for name in ("bootstrap.public.txt", "environment.public.txt", "control/negative.stderr.public.txt"):
            data = (RUN / name).read_bytes()
            self.assertIn(b"$BUILD_ROOT", data)
            self.assertNotIn(b"/home/", data)

    def test_control_changes_one_argument(self):
        folder = RUN / "control"
        pair = json.loads((folder / "report.json").read_bytes())
        r = json.loads((RUN / "receipt.json").read_bytes())
        self.assertEqual(pair["status"], "review_required")
        self.assertEqual(pair["verifier_sha256"], control.PINNED["verify.py"])
        self.assertEqual(pair["positive"]["exit_code"], 0)
        self.assertEqual(pair["negative"]["exit_code"], 1)
        for side in ("positive", "negative"):
            self.assertTrue(pair[side]["unchanged"])
            self.assertEqual(pair[side]["compiler_sha256"], r["compiler_sha256"])
        for key, digest in pair["positive"]["logs_sha256"].items():
            self.assertIn(key, ("positive.stderr", "positive.stdout"))
            self.assertEqual(control.digest(folder / (key + ".txt")), digest)
        code = control.snapshot()["src/lib.rt"]
        mutant = (folder / "mutant.rt").read_bytes()
        self.assertEqual(mutant, code.replace(control.BEFORE, control.AFTER))
        self.assertEqual(pair["positive"]["inputs_sha256"], r["inputs_sha256"])
        self.assertEqual(pair["negative"]["inputs_sha256"], {**r["inputs_sha256"], "src/lib.rt": sha(mutant)})
        log = (folder / "negative.stderr.public.txt").read_text("utf-8")
        for marker in ("RattleTheorem", "goal returns, line 25", "specs.circuit i r1 r2", "r2 = args.r1"):
            self.assertIn(marker, log)

    def test_both_languages_link_to_evidence(self):
        for prefix, relative in (("", "./"), ("zh/", "../")):
            html = (ROOT / prefix / "index.html").read_text("utf-8")
            self.assertIn('id="rattle"', html)
            for name in ("receipt.json", "control/negative.stderr.public.txt"):
                self.assertIn('href="' + relative + (RUN / name).relative_to(ROOT).as_posix() + '"', html)
