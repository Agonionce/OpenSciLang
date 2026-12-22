"""Check Stage 3 dual-profile spring_io sources, verdict evidence, 8 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #19, `spring-compose`).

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
from kernel.spring_io import replay_spring_io as rspr
from kernel.spring_io import verify_spring_io as vspr


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "spring_io"
RUN = TOP / "evidence" / "rattle" / "spring-io"
IMAGE_SCALAR = RUN / "spring_io.elf"
IMAGE_O3 = RUN / "spring_io_o3.elf"

ELF_SCALAR = "f7526bda669fec5485406320d948ca2d6237574d385ee3bceb03119cc533ede6"
ELF_O3 = "4c88024ecd64985ed8daba621554f14132a4182f388ebd111e67e039459c0770"
THEOREM_SHA = "b132c7fe5c2c50f36a34402fc8b04002bdd681debac873c9e31c8905bf2ba648"
CORPUS_IN = "a2f12255f8a9091f7c02a1fdc5094870be5148de5a0bd761f6931ea5eab16b19"
CORPUS_OUT = "0b937be1d2b5b3ea975f1f1f75b50194d06fdd5b40511118dffafa560b3bc24e"
WITNESS_OUT = "266334329578ca3c294949075702192a192d9702a59d8a1d96f6fb35fe6ded04"
TRANSCRIPT = "b776d277d9e5d760dd46c0282361344ea3b94c014d2ace1dbdcc99f42cc36f44"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vspr.unique_pairs)


class SpringIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vspr.sources()
        self.assertEqual(set(sources.keys()), set(vspr.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vspr.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        self.assertEqual(audit["u8_non_integer_series_pairs"], 64494)
        self.assertEqual(audit["u8_admissible_stiffness_count"], 12)
        c = audit["corpus_counts"]
        self.assertEqual(c["valid"], 57773)
        self.assertEqual(c["invalid"], 8019)
        self.assertEqual(c["valid"] + c["invalid"], 65792)
        self.assertEqual(c["series_stiffness_int"], 4852)
        self.assertEqual(c["admissible_u8_compliance"], 2169)
        self.assertEqual(c["ratio_eq4"], 2371)
        self.assertEqual(c["level_bar"], 3326)
        self.assertEqual(c["tilts_spring1"], 29526)
        self.assertEqual(c["tilts_spring2"], 24921)
        self.assertEqual(c["level_bar"] + c["tilts_spring1"] + c["tilts_spring2"], c["valid"])
        self.assertEqual(c["within_10pct_parallel"], 21512)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "spring_io"', app_build)
        self.assertIn('name = "spring_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        for token in (
            "ValidSpringSystem",
            "SeriesStiffnessIntRat",
            "AdmissibleU8ComplianceRat",
            "SeriesParallelRatioEq4Rat",
            "LevelBarLoadRat",
            "BarTiltsSpring1Rat",
            "BarTiltsSpring2Rat",
            "LoadWithin10PctOfParallelRat",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("spring_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_spring_io.py", "replay_spring_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_spring_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_spring_io.py"), "--python-only"],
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
                    vspr.main(argv)
            self.assertEqual(ctx.exception.code, vspr.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        spr_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(spr_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vspr.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vspr.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_spring_io_dual_program_check")
        self.assertEqual(data["rattle"], vspr.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vspr.FLAGS)

        sources = vspr.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vspr.sha256_file(PKG / name) for name in ("verify_spring_io.py", "replay_spring_io.py")},
        )

        packages = set()
        for case in ("positive", *vspr.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vspr.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vspr.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vspr.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vspr.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["compliance_200_500_level_5_7"]["flags_hex"], "0x95")
        self.assertEqual(w["compliance_200_500_level_5_7"]["k_ser_num"], 100000)
        self.assertEqual(w["compliance_200_500_level_5_7"]["k_ser_den"], 700)
        self.assertEqual(w["compliance_200_500_midpoint_tilt1"]["flags_hex"], "0x25")
        self.assertEqual(w["compliance_200_500_midpoint_tilt1"]["x_load_num"], 7000)
        self.assertEqual(w["compliance_200_500_midpoint_tilt1"]["x_load_den"], 400000)
        self.assertEqual(w["compliance_100_250_u8_trap_level"]["flags_hex"], "0x95")
        self.assertEqual(w["equal_100_100_ratio4_all_pass"]["flags_hex"], "0x9f")
        self.assertEqual(w["exact_10pct_boundary_tilt2"]["flags_hex"], "0xc5")
        self.assertEqual(w["exact_10pct_boundary_tilt1"]["flags_hex"], "0xa5")
        self.assertEqual(w["f64_exact_10pct_tie_15_6_1_7"]["flags_hex"], "0xa1")
        self.assertEqual(w["f64_exact_10pct_tie_15_6_1_7"]["k_ser_num"], 90)
        self.assertEqual(w["f64_exact_10pct_tie_15_6_1_7"]["k_ser_den"], 21)
        self.assertEqual(w["f64_exact_10pct_tie_15_6_1_7"]["x_load_num"], 2310)
        self.assertEqual(w["f64_exact_10pct_tie_15_6_1_7"]["x_load_den"], 4410)
        self.assertEqual(w["f64_exact_int_stiffness_10_15"]["flags_hex"], "0x93")
        self.assertEqual(w["non_u8_admissible_k1_2_c500"]["flags_hex"], "0x21")
        self.assertEqual(w["u32_wrap_50k_60k_beam10k"]["flags_hex"], "0xc1")
        self.assertEqual(w["u32_wrap_50k_60k_beam10k"]["x_load_den"], 300000000000000000)
        self.assertEqual(w["max_domain_corner_65535_16383"]["flags_hex"], "0x29")
        self.assertEqual(w["zero_k1_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["load_past_beam_end_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["beam_l_over_16383_rejected"]["flags_hex"], "0x00")

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vspr.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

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
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 53280)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 24248)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 3554)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 3590)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vspr.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vspr.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vspr.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vspr.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_8_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vspr.CONTROLS), 8)
        for case in vspr.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vspr.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vspr.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vspr.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vspr.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        for case_a in vspr.CONTROLS:
            for case_b in vspr.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vspr.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        for case, before, after in (
            ("allow_zero_stiffness", "line 15", "line 99"),
            ("wrong_series_add_stiffness", "line 31", "line 99"),
            ("allow_u16_compliance_500", "line 48", "line 199"),
            ("assume_midpoint_level", "line 74", "line 199"),
            ("relax_10pct_to_20pct", "line 125", "line 199"),
            ("swap_endian", "line 207", "line 299"),
            ("status_truncated", ":371:37", ":399:37"),
            ("claim", ":24:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vspr.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rspr.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_SPRING_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_SPRING_IO=1)",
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
            exe_s = Path(tmp) / "spring_io"
            exe_o = Path(tmp) / "spring_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rspr.check(exe_s, ELF_SCALAR)
            res_o = rspr.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
