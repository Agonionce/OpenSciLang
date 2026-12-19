"""Check Stage 3B heat_io sources, published verdict evidence, controls, and replay records.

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
from kernel.heat_io import replay_heat_io as rhio
from kernel.heat_io import verify_heat_io as vhio


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "heat_io"
RUN = TOP / "evidence" / "rattle" / "heat-io"
IMAGE = RUN / "heat_io.elf"

ELF = "90499293158c07c4287f922cb3747f802c0941ba5f69ee29ae57ac10b3b083b0"
CORPUS_OUT = "be20cbfa108f167e64a1feacd9d7331d7fd6f5690a5ca651cf9999f28fb77482"
SINE_TRACE = "ff6eea88854857a5412831c088d95438209ead4c070322382aa4630f8620af6f"
TRANSCRIPT = "caadf265c8379f15eac7ccfbac2abd456e31734f0b0b1851c0b2fec8bec7434e"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vhio.unique_pairs)


class HeatIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vhio.sources()
        self.assertEqual(set(sources.keys()), set(vhio.SOURCES.keys()))
        # Confirm the five pinned DC-circuit files in kernel/ are untouched.
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vhio.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 33038)
        self.assertEqual(audit["corpus_accepted"], 13661)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        for rel in ("core/BUILD.bazel", "app/BUILD.bazel"):
            txt = (PKG / rel).read_text("utf-8")
            self.assertIn("proved = True", txt)
            self.assertNotIn("axioms", txt)
        self.assertIn("fallback = False", (PKG / "app" / "BUILD.bazel").read_text("utf-8"))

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
        for rel in ("verify_heat_io.py", "replay_heat_io.py"):
            src = (PKG / rel).read_text("utf-8")
            self.assertNotRegex(src, r"(?m)^\s*assert\b")

        res = subprocess.run(
            [sys.executable, "-B", "-O", str(PKG / "verify_heat_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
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
                    vhio.main(argv)
            self.assertEqual(ctx.exception.code, vhio.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vhio.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        self.assertFalse(IMAGE.is_symlink())
        self.assertEqual(vhio.sha256_file(IMAGE), ELF)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_heat_io_program_check")
        self.assertEqual(data["rattle"], vhio.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vhio.FLAGS)

        sources = vhio.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vhio.sha256_file(PKG / name) for name in ("verify_heat_io.py", "replay_heat_io.py")},
        )

        packages = set()
        for case in ("positive", *vhio.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vhio.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )

    def test_verdict_action_chain_and_tamper_rejection(self):
        receipt = read_json("receipt.json")
        info = receipt["positive"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF))
        self.assertEqual(info["elf_bytes"], IMAGE.stat().st_size)
        self.assertEqual(info["entry"], vhio.elf_entry(IMAGE.read_bytes()))
        self.assertEqual(info["entry"], "0x3380")
        self.assertEqual(info["replay"]["corpus_frames"], 33038)
        self.assertEqual(info["replay"]["corpus_accepted"], 13661)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["sine_mode_pde"]["trace_sha256"], SINE_TRACE)
        self.assertTrue(info["replay"]["sine_mode_pde"]["nyquist_r_3_4_rejected"])
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)

        bare = read_json("baremetal_replay.json")
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(vhio.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        rows = read_json("actions.selected.json")
        args = (info["package"], receipt["compiler_sha256"], info["theorem_sha256"], ELF)
        self.assertEqual(vhio.selected(rows, *args), rows)
        for field, value in (
            ("cacheHit", True),
            ("exitCode", 1),
            ("commandArgs", [a for a in rows[3]["commandArgs"] if a != "--no-fallback"]),
        ):
            bad = [*rows[:3], rows[3] | {field: value}, rows[4]]
            with self.assertRaises(ValueError):
                vhio.selected(bad, *args)
        with self.assertRaises(ValueError):
            vhio.selected(rows, *args[:-1], "0" * 64)

    def test_specific_control_rejections(self):
        receipt = read_json("receipt.json")
        for case in vhio.CONTROLS:
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vhio.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vhio.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vhio.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and (
            os.environ.get("OPENSCILANG_REPLAY_HEAT_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live ELF replay runs on GitHub's hosted x86-64 Linux runner or with OPENSCILANG_REPLAY_HEAT_IO=1",
    )
    def test_live_elf_replay(self):
        # Do not accept a receipt-selected executable, path, command line or expected hash.
        self.assertFalse(IMAGE.is_symlink())
        raw = IMAGE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ELF)
        self.assertEqual(vhio.elf_entry(raw), "0x3380")
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "heat_io"
            exe.write_bytes(raw)
            exe.chmod(0o500)
            result = rhio.check(exe, ELF)
        self.assertEqual(result["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(result["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(result["sine_mode_pde"]["trace_sha256"], SINE_TRACE)
        self.assertEqual(result, read_json("receipt.json")["positive"]["replay"])


if __name__ == "__main__":
    unittest.main()
