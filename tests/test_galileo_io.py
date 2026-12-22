"""Check Stage 3D galileo_io sources, published verdict evidence, controls, and replay records.

Pure-data and offline checks run portably on Windows and Linux. Live ELF replay
is reserved for x86-64 Linux with AVX2 when explicitly enabled or on GitHub's hosted runner.
"""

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
from kernel.galileo_io import replay_galileo_io as rgio
from kernel.galileo_io import verify_galileo_io as vgio


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "galileo_io"
RUN = TOP / "evidence" / "rattle" / "galileo-io"
IMAGE = RUN / "galileo_io.elf"

ELF = "b1a7f20957752e7de6906faa1709767296af34cf45a04602b7ec00c64ef767bc"
CORPUS_IN = "14e757914a4f850ae5a954d485f5d61d1215fa516d1d84855cf246da57d1c6b4"
CORPUS_OUT = "21a0ef8c9c727629cc947358393aef3e91fbb913dde40abc7d0c3ac4a33054f4"
SWEEP_TRACE = "3f0278d53dcbaf89d1efb6621968d0c9da2cb461bea25a4553b9e7abc24d2e89"
TRANSCRIPT = "5df9425d7e49b2a89e34ce4c3e57a97e41834b25f5829bd685ee7c3c9269d73d"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vgio.unique_pairs)


class GalileoIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vgio.sources()
        self.assertEqual(set(sources.keys()), set(vgio.SOURCES.keys()))
        # Confirm the five pinned DC-circuit files in kernel/ are untouched.
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vgio.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        self.assertEqual(audit["corpus_rest_odd_law"], 3758)
        self.assertEqual(audit["corpus_moving_nonzero_v0"], 57693)
        self.assertEqual(audit["corpus_degenerate"], 4341)
        self.assertEqual(audit["corpus_exceeds_u32_frames"], 196)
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
        self.assertIn("step_disp_rat", app_spec_code)
        self.assertNotIn("2 * k + 1", app_spec_code)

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
        for rel in ("verify_galileo_io.py", "replay_galileo_io.py"):
            src = (PKG / rel).read_text("utf-8")
            self.assertNotRegex(src, r"(?m)^\s*assert\b")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_galileo_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_galileo_io.py"), "--python-only"],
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
                    vgio.main(argv)
            self.assertEqual(ctx.exception.code, vgio.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vgio.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        self.assertFalse(IMAGE.is_symlink())
        self.assertEqual(vgio.sha256_file(IMAGE), ELF)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_galileo_io_program_check")
        self.assertEqual(data["rattle"], vgio.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vgio.FLAGS)

        sources = vgio.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vgio.sha256_file(PKG / name) for name in ("verify_galileo_io.py", "replay_galileo_io.py")},
        )

        packages = set()
        for case in ("positive", *vgio.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vgio.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )

    def test_verdict_action_chain_and_tamper_rejection(self):
        receipt = read_json("receipt.json")
        info = receipt["positive"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF))
        self.assertEqual(info["elf_bytes"], IMAGE.stat().st_size)
        self.assertEqual(info["entry"], vgio.elf_entry(IMAGE.read_bytes()))
        self.assertEqual(info["entry"], "0x3340")
        self.assertEqual(info["replay"]["corpus_frames"], 65792)
        self.assertEqual(info["replay"]["corpus_rest_odd_law"], 3758)
        self.assertEqual(info["replay"]["corpus_moving_nonzero_v0"], 57693)
        self.assertEqual(info["replay"]["corpus_degenerate"], 4341)
        self.assertEqual(info["replay"]["corpus_exceeds_u32_frames"], 196)
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["kinematics_sweep"]["trace_sha256"], SWEEP_TRACE)
        self.assertEqual(info["replay"]["kinematics_sweep"]["rest_cumulative_doubled_256"], 655360)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)

        bare = read_json("baremetal_replay.json")
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(vgio.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        rows = read_json("actions.selected.json")
        args = (info["package"], receipt["compiler_sha256"], info["theorem_sha256"], ELF)
        self.assertEqual(vgio.selected(rows, *args), rows)
        for field, value in (
            ("cacheHit", True),
            ("exitCode", 1),
            ("commandArgs", [a for a in rows[3]["commandArgs"] if a != "--no-fallback"]),
        ):
            bad = [*rows[:3], rows[3] | {field: value}, rows[4]]
            with self.assertRaises(ValueError):
                vgio.selected(bad, *args)
        with self.assertRaises(ValueError):
            vgio.selected(rows, *args[:-1], "0" * 64)

    def test_specific_control_rejections(self):
        receipt = read_json("receipt.json")
        self.assertIn(
            "goal returns, line 45 : ⟦result ≡ specs.step_doubled_disp 0 a dt k⟧",
            vgio.FAILED["wrong_odd_factor"],
        )
        self.assertIn(
            "goal returns, line 72 : ⟦result ≡ specs.step_doubled_disp v0 a dt k⟧",
            vgio.FAILED["left_euler_drift"],
        )
        for token in (
            "(known.out_pos.result + 1) known.b1.result",
            "(known.out_pos.result + 2) known.b0.result",
            "(6 * k + 1) 0",
            "(6 * k + 2) 0",
        ):
            self.assertIn(token, vgio.FAILED["swap_endian"])
        for case in vgio.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vgio.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vgio.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vgio.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vgio.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Verify altered line numbers fail check_failure explicitly.
        with self.assertRaises(ValueError):
            log_odd = (RUN / "wrong_odd_factor.txt").read_text("utf-8").replace("line 45", "line 99")
            vgio.check_failure(receipt["wrong_odd_factor"]["package"], "wrong_odd_factor", 1, log_odd)
        with self.assertRaises(ValueError):
            log_end = (RUN / "swap_endian.txt").read_text("utf-8").replace(":100:", ":199:")
            vgio.check_failure(receipt["swap_endian"]["package"], "swap_endian", 1, log_end)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rgio.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_GALILEO_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live ELF replay runs on x86-64 Linux with AVX2 (GitHub hosted runner or OPENSCILANG_REPLAY_GALILEO_IO=1)",
    )
    def test_live_elf_replay(self):
        # Do not accept a receipt-selected executable, path, command line or expected hash.
        self.assertFalse(IMAGE.is_symlink())
        raw = IMAGE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ELF)
        self.assertEqual(vgio.elf_entry(raw), "0x3340")
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "galileo_io"
            exe.write_bytes(raw)
            exe.chmod(0o500)
            result = rgio.check(exe, ELF)
        self.assertEqual(result["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(result["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(result["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(result["kinematics_sweep"]["trace_sha256"], SWEEP_TRACE)
        self.assertEqual(result, read_json("receipt.json")["positive"]["replay"])


if __name__ == "__main__":
    unittest.main()
