"""Check Stage 3E boyle_io sources, published verdict evidence, controls, and replay records.

Pure-data and offline checks run portably on Windows and Linux. Live ELF replay
is reserved for x86-64 Linux with AVX2 when explicitly enabled or on GitHub's hosted runner.
"""

import ast
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from kernel import audit as circuit_audit
from kernel.boyle_io import replay_boyle_io as rbio
from kernel.boyle_io import verify_boyle_io as vbio


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "boyle_io"
RUN = TOP / "evidence" / "rattle" / "boyle-io"
IMAGE = RUN / "boyle_io.elf"

ELF = "fcc79f407483b8a98dc48580ba92e3f1d33db55ee742125b982236a7ac8a83ca"
CORPUS_IN = "bc0269a07e3f56729e685f2cd272d94967ea995e373dd0ed5708f3cb1b748119"
CORPUS_OUT = "677669b931914a81f9cabc24d19408115fa0dc5e3f6811d10e749f003a60508a"
SWEEP_TRACE = "37dba455a0485304d097bed18d24c5c1fe0c570f0b78bf4c6a962b467192f76f"
TRANSCRIPT = "b9e5cdb0dd3437da423fc71ab5bacd26d90735d1a0f57bf38b8073c0411372d9"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vbio.unique_pairs)


class BoyleIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vbio.sources()
        self.assertEqual(set(sources.keys()), set(vbio.SOURCES.keys()))
        # Confirm the five pinned DC-circuit files in kernel/ are untouched.
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vbio.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        self.assertEqual(audit["corpus_within_tol"], 950)
        self.assertEqual(audit["corpus_outside_tol"], 49922)
        self.assertEqual(audit["corpus_invalid"], 14920)
        self.assertEqual(audit["corpus_compression_raises"], 23680)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        for rel in ("core/BUILD.bazel", "app/BUILD.bazel"):
            txt = (PKG / rel).read_text("utf-8")
            self.assertIn("proved = True", txt)
            self.assertNotIn("axioms", txt)
        self.assertIn("fallback = False", (PKG / "app" / "BUILD.bazel").read_text("utf-8"))

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("boyle_predicted_p2", app_spec_code)
        self.assertNotIn("BoyleWithinTolNat", app_spec_code)
        self.assertNotRegex(app_spec_code, r"\b(79|81)\b")
        self.assertNotIn("v2 < v1", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt",
            "app/proofs/Invariants.antt", "app/proofs/Events.antt",
            "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_boyle_io.py", "replay_boyle_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_boyle_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_boyle_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_plain.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
        self.assertEqual(parsed["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(parsed["corpus_output_sha256"], CORPUS_OUT)
        self.assertFalse(parsed["rattle_build_executed"])

        for argv in (
            [],
            ["--python-only", "--benchmark"],
            ["--python-only", "--output", "/tmp/unused"],
            ["--python-only", "/tmp/unused"],
        ):
            buf = io.StringIO()
            with patch.object(sys, "stderr", buf):
                with self.assertRaises(SystemExit) as ctx:
                    vbio.main(argv)
            self.assertEqual(ctx.exception.code, vbio.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vbio.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        self.assertFalse(IMAGE.is_symlink())
        self.assertEqual(vbio.sha256_file(IMAGE), ELF)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_boyle_io_program_check")
        self.assertEqual(data["rattle"], vbio.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vbio.FLAGS)

        sources = vbio.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vbio.sha256_file(PKG / name) for name in ("verify_boyle_io.py", "replay_boyle_io.py")},
        )

        packages = set()
        for case in ("positive", *vbio.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vbio.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )

    def test_verdict_action_chain_and_tamper_rejection(self):
        receipt = read_json("receipt.json")
        info = receipt["positive"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF))
        self.assertEqual(info["elf_bytes"], IMAGE.stat().st_size)
        self.assertEqual(info["entry"], vbio.elf_entry(IMAGE.read_bytes()))
        self.assertEqual(info["entry"], "0x3430")
        self.assertEqual(info["replay"]["corpus_frames"], 65792)
        self.assertEqual(info["replay"]["corpus_within_tol"], 950)
        self.assertEqual(info["replay"]["corpus_outside_tol"], 49922)
        self.assertEqual(info["replay"]["corpus_invalid"], 14920)
        self.assertEqual(info["replay"]["corpus_compression_raises"], 23680)
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["boyle_1662_sweep"]["boyle_1662_abs_passed"], 25)
        self.assertEqual(info["replay"]["boyle_1662_sweep"]["boyle_1662_gauge_passed"], 0)
        self.assertEqual(info["replay"]["boyle_1662_sweep"]["trace_sha256"], SWEEP_TRACE)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)

        bare = read_json("baremetal_replay.json")
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(vbio.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        rows = read_json("actions.selected.json")
        args = (info["package"], receipt["compiler_sha256"], info["theorem_sha256"], ELF)
        self.assertEqual(vbio.selected(rows, *args), rows)
        for field, value in (
            ("cacheHit", True),
            ("exitCode", 1),
            ("commandArgs", [a for a in rows[3]["commandArgs"] if a != "--no-fallback"]),
        ):
            bad = [*rows[:3], rows[3] | {field: value}, rows[4]]
            with self.assertRaises(ValueError):
                vbio.selected(bad, *args)
        with self.assertRaises(ValueError):
            vbio.selected(rows, *args[:-1], "0" * 64)

    def test_specific_control_rejections(self):
        receipt = read_json("receipt.json")
        self.assertIn(
            "goal returns, line 43 : ⟦(result ≡ true) ↔ specs.BoyleWithinTolRat p1 v1 p2 v2⟧",
            vbio.FAILED["relax_tolerance_bound"],
        )
        self.assertIn(
            "goal returns-clause-cleared, line 43 : ⟦(result ≡ true) ↔ specs.BoyleWithinTolNat p1 v1 p2 v2⟧",
            vbio.FAILED["relax_tolerance_bound"],
        )
        self.assertIn(
            "goal returns, line 57 : ⟦(result ≡ true) ↔ specs.PredictedExceedsInitial p1 v1 v2⟧",
            vbio.FAILED["invert_monotonicity"],
        )
        for token in (
            "h_b0",
            "h_b1",
            "(known.pos.result + 2) known.b1.result",
            "(known.pos.result + 3) known.b0.result",
        ):
            self.assertIn(token, vbio.FAILED["swap_endian"])
        for case in vbio.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vbio.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vbio.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vbio.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vbio.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Verify altered line numbers fail check_failure explicitly.
        with self.assertRaises(ValueError):
            log_tol = (RUN / "relax_tolerance_bound.txt").read_text("utf-8").replace("line 43", "line 99")
            vbio.check_failure(receipt["relax_tolerance_bound"]["package"], "relax_tolerance_bound", 1, log_tol)
        with self.assertRaises(ValueError):
            log_end = (RUN / "swap_endian.txt").read_text("utf-8").replace(":156:", ":256:")
            vbio.check_failure(receipt["swap_endian"]["package"], "swap_endian", 1, log_end)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rbio.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_BOYLE_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live ELF replay runs on x86-64 Linux with AVX2 (GitHub hosted runner or OPENSCILANG_REPLAY_BOYLE_IO=1)",
    )
    def test_live_elf_replay(self):
        # Do not accept a receipt-selected executable, path, command line or expected hash.
        self.assertFalse(IMAGE.is_symlink())
        raw = IMAGE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ELF)
        self.assertEqual(vbio.elf_entry(raw), "0x3430")
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "boyle_io"
            exe.write_bytes(raw)
            exe.chmod(0o500)
            result = rbio.check(exe, ELF)
        self.assertEqual(result["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(result["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(result["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(result["boyle_1662_sweep"]["trace_sha256"], SWEEP_TRACE)
        self.assertEqual(result, read_json("receipt.json")["positive"]["replay"])


if __name__ == "__main__":
    unittest.main()
