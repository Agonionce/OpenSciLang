"""Check Stage 3 dual-profile kirchhoff_io sources, verdict evidence, 7 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #21;
closes PR #476 Finding #5 in compiled machine code).

Pure-data and offline checks run portably on Windows and Linux. Live dual-ELF replay
is reserved for x86-64-v3 Linux when explicitly enabled or on GitHub's hosted runner.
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
from kernel.kirchhoff_io import replay_kirchhoff_io as rkio
from kernel.kirchhoff_io import verify_kirchhoff_io as vkio


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "kirchhoff_io"
RUN = TOP / "evidence" / "rattle" / "kirchhoff-io"
IMAGE_SCALAR = RUN / "kirchhoff_io.elf"
IMAGE_O3 = RUN / "kirchhoff_io_o3.elf"

ELF_SCALAR = "6431543d88e12eac7c82979e004cb555a7df2cc403a8af256864438dcdcea514"
ELF_O3 = "215ad606bc44b997817849b5fd5928d74740fdbf00dec301a017bb7f7c53459d"
THEOREM_SHA = "c2f961736471f0ff14f13c6ec827049a56f35e8a284e595a58d17a999a5c9bce"
CORPUS_IN = "b90f0864ab8c792bbbf6f3327838b58641d859346f404064efbc312d804f0d3f"
CORPUS_OUT = "4d9218934961d20bb7071fe7c8842ce9cea33b7270276f9a71c524af90d353cc"
WITNESS_OUT = "d0d1c28e18ac690c18f25bad584505bcf31ea8c7318f661def818f510421cc33"
TRANSCRIPT = "3506899d404854f90b66a00e9d287cf30f4445bcceea4491e69186bca9a438c9"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vkio.unique_pairs)


class KirchhoffIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vkio.sources()
        self.assertEqual(set(sources.keys()), set(vkio.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vkio.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        self.assertEqual(audit["corpus_counts"]["valid_params"], 57658)
        self.assertEqual(audit["corpus_counts"]["rejected_zero_or_unexcited"], 8134)
        self.assertEqual(audit["corpus_counts"]["strict_null_balanced"], 9354)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "kirchhoff_io"', app_build)
        self.assertIn('name = "kirchhoff_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("bridge_flags_spec", app_spec_code)
        self.assertNotIn("BridgeBalancedNat", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_kirchhoff_io.py", "replay_kirchhoff_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_kirchhoff_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_kirchhoff_io.py"), "--python-only"],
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
                    vkio.main(argv)
            self.assertEqual(ctx.exception.code, vkio.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vkio.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vkio.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_kirchhoff_io_dual_program_check")
        self.assertEqual(data["rattle"], vkio.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vkio.FLAGS)

        sources = vkio.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vkio.sha256_file(PKG / name) for name in ("verify_kirchhoff_io.py", "replay_kirchhoff_io.py")},
        )

        packages = set()
        for case in ("positive", *vkio.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vkio.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vkio.sha256_file(RUN / f"{case}.txt"))

    def test_dual_verdict_action_chain_benchmarks_and_tamper_rejection(self):
        receipt = read_json("receipt.json")
        info = receipt["positive"]
        o3_info = info["o3"]
        self.assertEqual((info["bazel_exit"], info["elf_sha256"]), (0, ELF_SCALAR))
        self.assertEqual(o3_info["elf_sha256"], ELF_O3)
        self.assertNotEqual(ELF_SCALAR, ELF_O3)
        self.assertEqual(info["theorem_sha256"], THEOREM_SHA)
        self.assertEqual(o3_info["theorem_sha256"], THEOREM_SHA)
        self.assertTrue(info["dual_profile_byte_identical_replay"])
        self.assertEqual(info["elf_bytes"], IMAGE_SCALAR.stat().st_size)
        self.assertEqual(o3_info["elf_bytes"], IMAGE_O3.stat().st_size)
        self.assertEqual(info["entry"], vkio.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vkio.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["kirchhoff_1845_balanced_95"]["flags_hex"], "0x3f")
        self.assertEqual(w["kirchhoff_1845_unbalanced_w2_21_3203"]["flags_hex"], "0x4f")
        self.assertEqual(w["kirchhoff_1845_unbalanced_w2_21_3203"]["loop2_wrong_res"], -30)
        self.assertEqual(w["pr476_vacuous_zero_resistors"]["flags_hex"], "0x00")
        self.assertEqual(w["pr476_shorted_galvanometer_w5_0"]["flags_hex"], "0x00")
        self.assertEqual(w["pr476_zero_current_unbalanced"]["flags_hex"], "0x00")
        self.assertEqual(w["i32_wrap_to_zero_neg_2_pow_32"]["loop1_res"], -4294967296)

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vkio.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        for bench_obj in (read_json("benchmark.json"), bare["benchmark"]):
            for key in (
                "verified_rattle_elf_scalar",
                "verified_rattle_elf_o3_whole_program",
                "c_o2_i64_exact_stream",
                "c_o3_i64_exact_stream",
                "c_o2_i32_wrapping_stream",
                "c_o2_f32_stream",
                "c_o2_f64_stream",
            ):
                self.assertGreater(bench_obj[key]["peak_rss_kib_median"], 0)
                self.assertGreater(bench_obj[key]["median_million_frames_per_sec"], 0)
            self.assertGreater(bench_obj["python_f64_in_process"]["peak_rss_kib"], 0)
            self.assertGreater(bench_obj["python_fraction_in_process"]["peak_rss_kib"], 0)
            self.assertEqual(bench_obj["c_o2_i32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 22342)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 26500)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 21689)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vkio.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vkio.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vkio.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vkio.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_7_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vkio.CONTROLS), 7)
        for case in vkio.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vkio.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vkio.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vkio.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vkio.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Pairwise mutual distinction: swapping ANY two control logs must raise ValueError.
        for case_a in vkio.CONTROLS:
            for case_b in vkio.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vkio.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        # Explicit altered-line and altered-goal rejections.
        for case, before, after in (
            ("drop_valid_bridge_resistors", "line 23", "line 99"),
            ("allow_zero_excitation", "line 34", "line 99"),
            ("flip_loop2_galv_sign", "line 79", "line 99"),
            ("drop_kcl_node_check", ":1363:76", ":1399:76"),
            ("swap_endian", "line 242", "line 299"),
            ("status_truncated", ":443:37", ":499:37"),
            ("claim", ":25:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vkio.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rkio.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_KIRCHHOFF_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_KIRCHHOFF_IO=1)",
    )
    def test_live_dual_elf_replay(self):
        receipt = read_json("receipt.json")
        self.assertFalse(IMAGE_SCALAR.is_symlink())
        self.assertFalse(IMAGE_O3.is_symlink())
        raw_s = IMAGE_SCALAR.read_bytes()
        raw_o = IMAGE_O3.read_bytes()
        self.assertEqual(sha256(raw_s).hexdigest(), ELF_SCALAR)
        self.assertEqual(sha256(raw_o).hexdigest(), ELF_O3)
        self.assertNotEqual(ELF_SCALAR, ELF_O3)
        with TemporaryDirectory() as tmp:
            exe_s = Path(tmp) / "kirchhoff_io"
            exe_o = Path(tmp) / "kirchhoff_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rkio.check(exe_s, ELF_SCALAR)
            res_o = rkio.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
