"""Check Stage 3 dual-profile parallel_io sources, verdict evidence, 9 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #20, `parallel-model`).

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
from kernel.parallel_io import replay_parallel_io as rp
from kernel.parallel_io import verify_parallel_io as vp


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "parallel_io"
RUN = TOP / "evidence" / "rattle" / "parallel-io"
IMAGE_SCALAR = RUN / "parallel_io.elf"
IMAGE_O3 = RUN / "parallel_io_o3.elf"

ELF_SCALAR = "fc563c23ef25d259653a736493b481069637c45d9a2b34a9f42951474ff60fb0"
ELF_O3 = "e9bc33300af429a4ca395c046c2e292046715c48f46765414a2400ed1d5023b8"
THEOREM_SHA = "439ebca22763a2ce21179571d61d9cb2cf5ee0f77ded4a484e9871ea1ee66759"
CORPUS_IN = "c2560859082934dc8a961d09b2fb7818f15f938c88a65d1f6e26b0e61b79e037"
CORPUS_OUT = "3c976cefc8c0fd76fc6715d48268f94316844299ad0a7a4580941e794f348127"
WITNESS_OUT = "0bd985429cfef917bae4ae581ecec222f7d590a3a35cb640f6f4a6436487f55d"
TRANSCRIPT = "261b3cc31162995ecaa959bf17c4d5f681a8d7f6534db0f1f80641173f6a8cf1"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vp.unique_pairs)


class ParallelIoEvidenceTests(unittest.TestCase):
    def test_lead_premise_is_independent_of_drive(self):
        for drive in (0, 3):
            ideal = rp.exact_parallel_fraction(3, 6, 0, drive, 0)
            lead = rp.exact_parallel_fraction(3, 6, 0, drive, 1)
            self.assertTrue(ideal[0] & 0x40)
            self.assertFalse(lead[0] & 0x40)
            self.assertEqual(lead[1:], ideal[1:])
            self.assertEqual(lead[3], 2 * drive * lead[2])
            # Complete branch resistance is 4 ohms with the lead, giving
            # terminal voltage 12*drive/5. Both models agree at zero drive.
            self.assertEqual(5 * lead[3] == 12 * drive * lead[2], drive == 0)

    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vp.sources()
        self.assertEqual(set(sources.keys()), set(vp.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vp.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        c = audit["corpus_counts"]
        self.assertEqual(c["defined"], 64399)
        self.assertEqual(c["double_short_rejected"], 1393)
        self.assertEqual(c["defined"] + c["double_short_rejected"], 65792)
        self.assertEqual(c["both_positive"], 61687)
        self.assertEqual(c["single_short"], 2712)
        self.assertEqual(c["both_positive"] + c["single_short"], c["defined"])
        self.assertEqual(c["int_closed"], 14015)
        self.assertEqual(c["floor_collapses_zero"], 5877)
        self.assertEqual(c["sharp4_am_hm"], 9003)
        self.assertEqual(c["lead_valid"], 41207)
        self.assertEqual(c["three_branch_sub_unit"], 10539)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(audit["witness_output_sha256"], WITNESS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "parallel_io"', app_build)
        self.assertIn('name = "parallel_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertNotIn("4 * (r1 * r2)", core_spec_code)
        for token in (
            "native.Rat",
            "harmonic_eq_rat",
            "harmonic_three_rat",
            "ReciprocalLawRat",
            "ParallelDefined",
            "BothPositive",
            "SingleShort",
            "ParallelIntClosedRat",
            "FloorCollapsesToZeroRat",
            "SeriesParallelSharp4Rat",
            "EqualVoltageLeadValid",
            "ThreeBranchSubUnitRat",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("parallel_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\b(axiom|postulate)\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_parallel_io.py", "replay_parallel_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_parallel_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_parallel_io.py"), "--python-only"],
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
                    vp.main(argv)
            self.assertEqual(ctx.exception.code, vp.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        par_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(par_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vp.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vp.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_parallel_io_dual_program_check")
        self.assertEqual(data["rattle"], vp.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vp.FLAGS)

        sources = vp.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vp.sha256_file(PKG / name) for name in ("verify_parallel_io.py", "replay_parallel_io.py")},
        )

        packages = set()
        for case in ("positive", *vp.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vp.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vp.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vp.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vp.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["canonical_resistors_3_6_3a"]["flags_hex"], "0x4b")
        self.assertEqual(w["canonical_resistors_3_6_3a"]["p_num"], 162)
        self.assertEqual(w["nonclosure_1_1_half_ohm"]["flags_hex"], "0x73")
        self.assertEqual(w["floor_zero_1_255_short_illusion"]["flags_hex"], "0x53")
        self.assertEqual(w["openstax_example_10_3_1_2_2"]["flags_hex"], "0xd3")
        self.assertEqual(w["lead_resistance_premise_fail_3_6_1"]["flags_hex"], "0x0b")
        self.assertEqual(w["single_short_left_0_6_3a"]["flags_hex"], "0x45")
        self.assertEqual(w["single_short_right_6_0_3a"]["flags_hex"], "0x45")
        self.assertEqual(w["double_short_0_0_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["f64_int_closed_fail_10_15"]["flags_hex"], "0x4b")
        self.assertEqual(w["f64_am_hm_sharp4_fail_49_49"]["flags_hex"], "0x63")
        self.assertEqual(w["f64_three_branch_unit_fail_2_3_6"]["flags_hex"], "0xc3")
        self.assertEqual(w["f32_am_hm_sharp4_fail_7_7"]["flags_hex"], "0x63")
        self.assertEqual(w["u16_voltage_wrap_first_2_129_255"]["v_num"], 65790)
        self.assertEqual(w["u32_quartic_power_max_65535"]["p_num"], 18445618199572250625)

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vp.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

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
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 53299)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 8339)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 3817)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 4632)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vp.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vp.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vp.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vp.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_9_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vp.CONTROLS), 9)
        for case in vp.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vp.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vp.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vp.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vp.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        for case_a in vp.CONTROLS:
            for case_b in vp.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vp.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        for case, before, after in (
            ("allow_double_short_0_0", "line 14", "line 199"),
            ("wrong_int_closed_floor_only", "line 48", "line 199"),
            ("relax_floor_zero_le", "line 64", "line 199"),
            ("wrong_sharp4_factor_2", "line 80", "line 199"),
            ("drop_lead_zero_check", "line 89", "line 199"),
            ("narrow_u32_power_overflow", "line 191", "line 299"),
            ("swap_endian", "line 202", "line 299"),
            ("status_truncated", ":361:37", ":399:37"),
            ("claim", ":24:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vp.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rp.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_PARALLEL_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_PARALLEL_IO=1)",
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
            exe_s = Path(tmp) / "parallel_io"
            exe_o = Path(tmp) / "parallel_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rp.check(exe_s, ELF_SCALAR)
            res_o = rp.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
