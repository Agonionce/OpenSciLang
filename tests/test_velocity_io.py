"""Check Stage 3 velocity_io sources, published verdict evidence, controls, and replay records.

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
from kernel.velocity_io import replay_velocity_io as rvio
from kernel.velocity_io import verify_velocity_io as vvio


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "velocity_io"
RUN = TOP / "evidence" / "rattle" / "velocity-io"
IMAGE = RUN / "velocity_io.elf"

ELF = "c87549c52fff7773fc163a2ded3330a6f605434a6269ada7998524909c379c38"
ALL_PAIRS_OUT = "488a1a721d2697ce493a728f0a797f460adf43e877b62b0ff4d02bf106da9e5c"
TRANSCRIPT = "6c47a2f78bf05494edf3736111cbc60ee27fccb9240aa0309045e0bc8f85e661"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vvio.unique_pairs)


class VelocityIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vvio.sources()
        self.assertEqual(set(sources.keys()), set(vvio.SOURCES.keys()))
        # Confirm the five pinned DC-circuit files in kernel/ are untouched.
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vvio.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["all_pairs_count"], 65536)
        self.assertEqual(audit["all_pairs_accepted"], 795)
        self.assertEqual(audit["all_pairs_output_sha256"], ALL_PAIRS_OUT)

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
        for rel in ("verify_velocity_io.py", "replay_velocity_io.py"):
            src = (PKG / rel).read_text("utf-8")
            self.assertNotRegex(src, r"(?m)^\s*assert\b")

        res = subprocess.run(
            [sys.executable, "-O", str(PKG / "verify_velocity_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        parsed = json.loads(res.stdout)
        self.assertEqual(parsed["all_pairs_output_sha256"], ALL_PAIRS_OUT)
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
                    vvio.main(argv)
            self.assertEqual(ctx.exception.code, vvio.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vvio.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        self.assertFalse(IMAGE.is_symlink())
        self.assertEqual(vvio.sha256_file(IMAGE), ELF)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_velocity_io_program_check")
        self.assertEqual(data["rattle"], vvio.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vvio.FLAGS)

        sources = vvio.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vvio.sha256_file(PKG / name) for name in ("verify_velocity_io.py", "replay_velocity_io.py")},
        )

        packages = set()
        for case in ("positive", *vvio.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vvio.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )

    def test_verdict_action_chain_and_tamper_rejection(self):
        receipt = read_json("receipt.json")
        info = receipt["positive"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF))
        self.assertEqual(info["elf_bytes"], IMAGE.stat().st_size)
        self.assertEqual(info["entry"], vvio.elf_entry(IMAGE.read_bytes()))
        self.assertEqual(info["replay"]["all_pairs_count"], 65536)
        self.assertEqual(info["replay"]["all_pairs_accepted"], 795)
        self.assertEqual(info["replay"]["all_pairs_output_sha256"], ALL_PAIRS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)

        bare = read_json("baremetal_replay.json")
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(vvio.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        rows = read_json("actions.selected.json")
        args = (info["package"], receipt["compiler_sha256"], info["theorem_sha256"], ELF)
        self.assertEqual(vvio.selected(rows, *args), rows)
        for field, value in (
            ("cacheHit", True),
            ("exitCode", 1),
            ("commandArgs", [a for a in rows[3]["commandArgs"] if a != "--no-fallback"]),
        ):
            bad = [*rows[:3], rows[3] | {field: value}, rows[4]]
            with self.assertRaises(ValueError):
                vvio.selected(bad, *args)
        with self.assertRaises(ValueError):
            vvio.selected(rows, *args[:-1], "0" * 64)

    def test_specific_control_rejections(self):
        receipt = read_json("receipt.json")
        for case in vvio.CONTROLS:
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vvio.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vvio.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vvio.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and (
            os.environ.get("OPENSCILANG_REPLAY_VELOCITY_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live ELF replay runs on GitHub's hosted x86-64 Linux runner or with OPENSCILANG_REPLAY_VELOCITY_IO=1",
    )
    def test_live_elf_replay(self):
        # Do not accept a receipt-selected executable, path, command line or expected hash.
        self.assertFalse(IMAGE.is_symlink())
        raw = IMAGE.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), ELF)
        self.assertEqual(vvio.elf_entry(raw), "0x3260")
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "velocity_io"
            exe.write_bytes(raw)
            exe.chmod(0o500)
            result = rvio.check(exe, ELF)
        self.assertEqual(result["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(result["all_pairs_output_sha256"], ALL_PAIRS_OUT)
        self.assertEqual(result, read_json("receipt.json")["positive"]["replay"])


if __name__ == "__main__":
    unittest.main()
