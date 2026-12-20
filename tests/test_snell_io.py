"""Check Stage 3C snell_io sources, published verdict evidence, controls, and replay records.

Pure-data and offline checks run portably on Windows and Linux. Live ELF replay
is reserved for x86-64 Linux when explicitly enabled or on GitHub's hosted runner.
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
from kernel.snell_io import replay_snell_io as rsio
from kernel.snell_io import verify_snell_io as vsio


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "snell_io"
RUN = TOP / "evidence" / "rattle" / "snell-io"
IMAGE = RUN / "snell_io.elf"

ELF = "88f1dd50af0c85bd8d3b11f93d6e0e2e47a2009db78dee7e364b842cb4289919"
CORPUS_IN = "493d39239b3a8dd11098300daf995db749bd6661b02c7ecb13b91cee750e0ca5"
CORPUS_OUT = "ec26cf3861135abc7489526e15bd24ca849fc5fbf59d4e34b2a210a7a91c54aa"
SWEEP_TRACE = "dbb30f317fd433f56b4ad5f7e41a6d253d3d181b700b74ab3b4317f57b2e0ea2"
TRANSCRIPT = "39b601e78bf019d2948d19cd71c321f89e5725f09b9b9769370f0de76dfce7cc"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vsio.unique_pairs)


class SnellIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vsio.sources()
        self.assertEqual(set(sources.keys()), set(vsio.SOURCES.keys()))
        # Confirm the five pinned DC-circuit files in kernel/ are untouched.
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vsio.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        self.assertEqual(audit["corpus_transmitted"], 23652)
        self.assertEqual(audit["corpus_tir"], 6974)
        self.assertEqual(audit["corpus_invalid"], 35166)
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
        self.assertIn("sin_refracted", app_spec_code)
        self.assertNotIn("SnellTransmitsNat", app_spec_code)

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
        for rel in ("verify_snell_io.py", "replay_snell_io.py"):
            src = (PKG / rel).read_text("utf-8")
            self.assertNotRegex(src, r"(?m)^\s*assert\b")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_snell_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_snell_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(res_plain.stdout, res_opt.stdout)
        parsed = json.loads(res_opt.stdout)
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
                    vsio.main(argv)
            self.assertEqual(ctx.exception.code, vsio.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vsio.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        self.assertFalse(IMAGE.is_symlink())
        self.assertEqual(vsio.sha256_file(IMAGE), ELF)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_snell_io_program_check")
        self.assertEqual(data["rattle"], vsio.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vsio.FLAGS)

        sources = vsio.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vsio.sha256_file(PKG / name) for name in ("verify_snell_io.py", "replay_snell_io.py")},
        )

        packages = set()
        for case in ("positive", *vsio.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vsio.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )

    def test_verdict_action_chain_and_tamper_rejection(self):
        receipt = read_json("receipt.json")
        info = receipt["positive"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF))
        self.assertEqual(info["elf_bytes"], IMAGE.stat().st_size)
        self.assertEqual(info["entry"], vsio.elf_entry(IMAGE.read_bytes()))
        self.assertEqual(info["entry"], "0x3320")
        self.assertEqual(info["replay"]["corpus_frames"], 65792)
        self.assertEqual(info["replay"]["corpus_transmitted"], 23652)
        self.assertEqual(info["replay"]["corpus_tir"], 6974)
        self.assertEqual(info["replay"]["corpus_invalid"], 35166)
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["optical_sweep"]["trace_sha256"], SWEEP_TRACE)
        self.assertTrue(info["replay"]["optical_sweep"]["ieee754_25_7_critical_transmits"])
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)

        bare = read_json("baremetal_replay.json")
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(vsio.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        rows = read_json("actions.selected.json")
        args = (info["package"], receipt["compiler_sha256"], info["theorem_sha256"], ELF)
        self.assertEqual(vsio.selected(rows, *args), rows)
        for field, value in (
            ("cacheHit", True),
            ("exitCode", 1),
            ("commandArgs", [a for a in rows[3]["commandArgs"] if a != "--no-fallback"]),
        ):
            bad = [*rows[:3], rows[3] | {field: value}, rows[4]]
            with self.assertRaises(ValueError):
                vsio.selected(bad, *args)
        with self.assertRaises(ValueError):
            vsio.selected(rows, *args[:-1], "0" * 64)

    def test_specific_control_rejections(self):
        receipt = read_json("receipt.json")
        for case in vsio.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vsio.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vsio.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vsio.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vsio.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rsio.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_SNELL_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live ELF replay runs on x86-64 Linux with AVX2 (GitHub hosted runner or OPENSCILANG_REPLAY_SNELL_IO=1)",
    )
    def test_live_elf_replay(self):
        # Do not accept a receipt-selected executable, path, command line or expected hash.
        self.assertFalse(IMAGE.is_symlink())
        raw = IMAGE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ELF)
        self.assertEqual(vsio.elf_entry(raw), "0x3320")
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "snell_io"
            exe.write_bytes(raw)
            exe.chmod(0o500)
            result = rsio.check(exe, ELF)
        self.assertEqual(result["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(result["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(result["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(result["optical_sweep"]["trace_sha256"], SWEEP_TRACE)
        self.assertEqual(result, read_json("receipt.json")["positive"]["replay"])


if __name__ == "__main__":
    unittest.main()
