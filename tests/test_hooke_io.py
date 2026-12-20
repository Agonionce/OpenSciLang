"""Check Stage 3 dual-profile hooke_io sources, verdict evidence, 9 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #18, `hooke-source`).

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
from kernel.hooke_io import replay_hooke_io as rh
from kernel.hooke_io import verify_hooke_io as vh


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "hooke_io"
RUN = TOP / "evidence" / "rattle" / "hooke-io"
IMAGE_SCALAR = RUN / "hooke_io.elf"
IMAGE_O3 = RUN / "hooke_io_o3.elf"

ELF_SCALAR = "04b7e6ebc544ddb3d15b51f24c0834bcde632b050e91c7f79702d504e0648e44"
ELF_O3 = "0f4531befe5c0b85f7857ac5b507a02e2d422620977a51684de12478af6abf17"
THEOREM_SHA = "ebc352338914842ff1801b96567b9e523bc1f201ef2415e8fd2f15b3c78a8ce2"
CORPUS_IN = "df3908a87fc53d5115f641e8f506fe989a691af46d5d7a622df8e4b94ed2d85a"
CORPUS_OUT = "452b3d0717407f67cc7f90045a82a2db10dafc63d421fdca9e50e8b418d75c21"
WITNESS_OUT = "145c9c83d3240c708056b8c8ac0a9179cba2431922156b507a455e4b194eff80"
TRANSCRIPT = "0ddc1792246ed6039910608d5223b20b9612551f01b055af84860f632f2aa0d0"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vh.unique_pairs)


class HookeIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vh.sources()
        self.assertEqual(set(sources.keys()), set(vh.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vh.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        c = audit["corpus_counts"]
        self.assertEqual(c["valid"], 57392)
        self.assertEqual(c["invalid"], 8400)
        self.assertEqual(c["valid"] + c["invalid"], 65792)
        self.assertEqual(c["exact_proportional"], 5834)
        self.assertEqual(c["stiffening"], 25035)
        self.assertEqual(c["softening"], 26523)
        self.assertEqual(c["exact_proportional"] + c["stiffening"] + c["softening"], c["valid"])
        self.assertEqual(c["within_tolerance"], 17137)
        self.assertEqual(c["superposition_safe"], 31477)
        self.assertEqual(c["raw_length_distorted"], 57062)
        self.assertEqual(c["energy_quadruple_scale"], 3108)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "hooke_io"', app_build)
        self.assertIn('name = "hooke_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        for token in (
            "native.Rat",
            "ValidHookeFrame",
            "ExactHookeProportionalRat",
            "WithinToleranceRat",
            "SuperpositionSafeRat",
            "RawLengthDistortedRat",
            "StiffeningDeviationRat",
            "SofteningDeviationRat",
            "EnergyQuadrupleScaleRat",
            "two_u1_spec",
            "two_u2_spec",
            "u_pred_num_spec",
            "u_pred_den_spec",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("hooke_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\b(axiom|postulate)\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_hooke_io.py", "replay_hooke_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_hooke_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_hooke_io.py"), "--python-only"],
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
                    vh.main(argv)
            self.assertEqual(ctx.exception.code, vh.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        hooke_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(hooke_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vh.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vh.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_hooke_io_dual_program_check")
        self.assertEqual(data["rattle"], vh.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vh.FLAGS)

        sources = vh.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vh.sha256_file(PKG / name) for name in ("verify_hooke_io.py", "replay_hooke_io.py")},
        )

        packages = set()
        for case in ("positive", *vh.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vh.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vh.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vh.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vh.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["hooke_1678_helical_1_2_spaces"]["flags_hex"], "0x8f")
        self.assertEqual(w["hooke_1678_helical_1_2_spaces"]["two_u2"], 4)
        self.assertEqual(w["hooke_1678_watch_wheel_10_50deg"]["flags_hex"], "0x07")
        self.assertEqual(w["steel_wire_elastic_4kg_inside_yield"]["flags_hex"], "0x0f")
        self.assertEqual(w["steel_wire_past_yield_1143_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["baseline_failure_a_tare_100mm"]["flags_hex"], "0x9f")
        self.assertEqual(w["baseline_failure_a_pan_untared_15_25"]["flags_hex"], "0x39")
        self.assertEqual(w["f64_exact_upper_5pct_tie_9_35"]["flags_hex"], "0x3d")
        self.assertEqual(w["f64_exact_lower_5pct_tie_3_17"]["flags_hex"], "0x5d")
        self.assertEqual(w["f32_false_proportionality_5000"]["flags_hex"], "0x5d")
        self.assertEqual(w["u32_energy_overflow_65535_cube"]["u_pred_num"], 281462092005375)
        self.assertEqual(w["u32_tol_wrap_flag_flip_60k"]["flags_hex"], "0x07")
        self.assertEqual(w["zero_force_f1_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["below_tare_l1_le_l0_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["tol_pct_over_50_rejected"]["flags_hex"], "0x00")

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vh.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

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
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 47135)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 11356)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 2048)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 285)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vh.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vh.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vh.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vh.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_9_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vh.CONTROLS), 9)
        for case in vh.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vh.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vh.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vh.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vh.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        for case_a in vh.CONTROLS:
            for case_b in vh.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vh.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        for case, before, after in (
            ("ignore_yield_limit", "line 20", "line 199"),
            ("wrong_inverse_ratio", "line 37", "line 199"),
            ("relax_tolerance_band", "line 58", "line 199"),
            ("forget_baseline_in_energy", "line 180", "line 199"),
            ("narrow_u32_energy_overflow", "line 207", "line 299"),
            ("drop_half_in_energy_den", "line 224", "line 299"),
            ("swap_endian", "line 232", "line 299"),
            ("status_truncated", ":351:37", ":399:37"),
            ("claim", ":25:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vh.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rh.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_HOOKE_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_HOOKE_IO=1)",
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
            exe_s = Path(tmp) / "hooke_io"
            exe_o = Path(tmp) / "hooke_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rh.check(exe_s, ELF_SCALAR)
            res_o = rh.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
