"""Check Stage 3 dual-profile coulomb_io sources, verdict evidence, 8 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #25, `coulomb-source`).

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
from kernel.coulomb_io import replay_coulomb_io as rcoul
from kernel.coulomb_io import verify_coulomb_io as vcoul


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "coulomb_io"
RUN = TOP / "evidence" / "rattle" / "coulomb-io"
IMAGE_SCALAR = RUN / "coulomb_io.elf"
IMAGE_O3 = RUN / "coulomb_io_o3.elf"

ELF_SCALAR = "59f17623298be7b69308e002cc2911dfe8b29795b3650ae715e2051a85e46c95"
ELF_O3 = "b2d4b9821a5b67f51fdac399bf556288dcf4f946bfd9b5230e1234d695b5c4fd"
THEOREM_SHA = "5b35af871e96c74afecfe159b330ddec51d367cfacd4c59835d700df769cdd0d"
CORPUS_IN = "9ee1ecd790cd2d5357b7b7151e479d8f54178d8263e6c327845ab7f3a59dee21"
CORPUS_OUT = "9ec6ca2e339b61a6d6fe7ecbeafceb77fbe973fdeda4ad2547b9f21a8bdade0a"
WITNESS_OUT = "766a4f7bb84c03e66daeea88de9468c944c50f6ce1dd34fb05f9717d9bfbb85e"
TRANSCRIPT = "73b89ec7e8f808b44df404cb4a5860b3e2a41a680548e8a85d71de80d1fc72ea"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vcoul.unique_pairs)


class CoulombIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vcoul.sources()
        self.assertEqual(set(sources.keys()), set(vcoul.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vcoul.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        c = audit["corpus_counts"]
        self.assertEqual(c["valid_torsion"], 59635)
        self.assertEqual(c["invalid_torsion"], 6157)
        self.assertEqual(c["valid_torsion"] + c["invalid_torsion"], 65792)
        self.assertEqual(c["coulomb_exact"], 20594)
        self.assertEqual(c["coulomb_tol5"], 33783)
        self.assertEqual(c["steeper_inv_r"], 50035)
        self.assertEqual(c["shallower_inv_r3"], 53963)
        self.assertEqual(c["power_law_bracket_1_to_3"], 45349)
        self.assertEqual(c["spheres_non_overlap"], 53802)
        self.assertEqual(c["image_residual_1pct"], 29372)
        self.assertEqual(c["zero_point_5pct"], 27699)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "coulomb_io"', app_build)
        self.assertIn('name = "coulomb_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        for token in (
            "total_torsion",
            "ValidTorsionPair",
            "CoulombExactRat",
            "CoulombWithinTol5Rat",
            "SteeperThanInvRRat",
            "ShallowerThanInvR3Rat",
            "SpheresNonOverlap",
            "ImageResidual1PctRat",
            "ZeroPoint5PctRat",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("coulomb_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_coulomb_io.py", "replay_coulomb_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_coulomb_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_coulomb_io.py"), "--python-only"],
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
                    vcoul.main(argv)
            self.assertEqual(ctx.exception.code, vcoul.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        coul_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(coul_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vcoul.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vcoul.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_coulomb_io_dual_program_check")
        self.assertEqual(data["rattle"], vcoul.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vcoul.FLAGS)

        sources = vcoul.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vcoul.sha256_file(PKG / name) for name in ("verify_coulomb_io.py", "replay_coulomb_io.py")},
        )

        packages = set()
        for case in ("positive", *vcoul.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vcoul.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vcoul.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vcoul.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vcoul.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["coulomb_1785_trials_1_2_no_pretwist"]["flags_hex"], "0x7f")
        self.assertEqual(w["coulomb_1785_trials_1_2_no_pretwist"]["prod1"], 373248)
        self.assertEqual(w["coulomb_1785_trials_1_2_pretwisted"]["flags_hex"], "0xff")
        self.assertEqual(w["coulomb_1785_trials_1_2_pretwisted"]["prod1"], 746496)
        self.assertEqual(w["coulomb_1785_trial3_raw_a10"]["flags_hex"], "0x39")
        self.assertEqual(w["coulomb_1785_trial3_raw_a10"]["prod2"], 332639)
        self.assertEqual(w["coulomb_1785_trial3_raw_a15"]["flags_hex"], "0x39")
        self.assertEqual(w["coulomb_1785_micrometer_only_trap_2_3"]["flags_hex"], "0xb9")
        self.assertEqual(w["coulomb_1785_ideal_9deg_576deg"]["flags_hex"], "0xff")
        self.assertEqual(w["coulomb_1785_trials_1_2_degrees"]["flags_hex"], "0xff")
        self.assertEqual(w["coulomb_1785_trials_1_2_degrees"]["prod1"], 46656)
        self.assertEqual(w["exact_inv_r_boundary"]["flags_hex"], "0xf1")
        self.assertEqual(w["exact_inv_r_boundary"]["prod1"], 1000000)
        self.assertEqual(w["exact_inv_r_boundary"]["prod2"], 500000)
        self.assertEqual(w["exact_inv_r3_boundary"]["flags_hex"], "0xa9")
        self.assertEqual(w["u32_wrap_5000_1000_and_a1000"]["flags_hex"], "0xff")
        self.assertEqual(w["u32_wrap_5000_1000_and_a1000"]["prod1"], 5000000000)
        self.assertEqual(w["f64_exact_r2_trap_391_340"]["flags_hex"], "0xff")
        self.assertEqual(w["f64_exact_r2_trap_378_280"]["flags_hex"], "0xff")
        self.assertEqual(w["f64_exact_r3_tie_trap_7980_7600"]["flags_hex"], "0xed")
        self.assertEqual(w["zero_d_and_touching_spheres_rejected"]["flags_hex"], "0x00")

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vcoul.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        for bench_obj in (read_json("benchmark.json"), bare["benchmark"]):
            for key in (
                "verified_rattle_elf_scalar",
                "verified_rattle_elf_o3_whole_program",
                "c_o2_u64_exact_stream",
                "c_o3_u64_exact_stream",
                "c_o2_u32_wrapping_stream",
                "c_o2_f32_stream",
                "c_o2_f64_stream",
            ):
                self.assertGreater(bench_obj[key]["peak_rss_kib_median"], 0)
                self.assertGreater(bench_obj[key]["median_million_frames_per_sec"], 0)
            self.assertGreater(bench_obj["python_f64_in_process"]["peak_rss_kib"], 0)
            self.assertGreater(bench_obj["python_fraction_in_process"]["peak_rss_kib"], 0)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 62259)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 40015)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 4757)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 4529)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vcoul.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vcoul.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vcoul.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vcoul.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_8_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vcoul.CONTROLS), 8)
        for case in vcoul.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vcoul.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vcoul.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vcoul.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vcoul.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Pairwise mutual distinction: swapping ANY two of the 8 control logs must raise ValueError.
        for case_a in vcoul.CONTROLS:
            for case_b in vcoul.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vcoul.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        # Explicit altered-line and altered-goal rejections.
        for case, before, after in (
            ("allow_zero_d", "line 54", "line 99"),
            ("use_mic_only", "line 71", "line 99"),
            ("relax_tol_5pct", "line 90", "line 199"),
            ("flip_inv_r3_ineq", "line 124", "line 199"),
            ("wrong_image_coeff", "line 144", "line 199"),
            ("swap_endian", "line 243", "line 299"),
            ("status_truncated", ":391:37", ":399:37"),
            ("claim", ":25:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vcoul.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rcoul.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_COULOMB_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_COULOMB_IO=1)",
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
            exe_s = Path(tmp) / "coulomb_io"
            exe_o = Path(tmp) / "coulomb_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rcoul.check(exe_s, ELF_SCALAR)
            res_o = rcoul.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
