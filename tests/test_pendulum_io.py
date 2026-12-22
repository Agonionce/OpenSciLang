"""Check Stage 3 dual-profile pendulum_io sources, verdict evidence, 8 controls,
benchmarks (Throughput + Peak RSS), and replay records (multi-paper Pendulum
adapter, rational AGM elliptic-integral brackets, & finite-sphere inertia).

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
from kernel.pendulum_io import replay_pendulum_io as rpend
from kernel.pendulum_io import verify_pendulum_io as vpend


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "pendulum_io"
RUN = TOP / "evidence" / "rattle" / "pendulum-io"
IMAGE_SCALAR = RUN / "pendulum_io.elf"
IMAGE_O3 = RUN / "pendulum_io_o3.elf"

ELF_SCALAR = "402dd54afe090e711eb7743cca4c545b95aa60df206a6c3263cc4e45ce6eea16"
ELF_O3 = "edfa55b4cf8f399ea7cfa925db74e591978d1878ef376f227d781a68cc8da727"
THEOREM_SHA = "ad83d4854ce94bf1a58547bc4ce050918b7d55b6ce2b629fc726c4cb4fdd17d5"
CORPUS_IN = "c61e5bfa114e4390ed244e1dd510aebda4471c88503a1ef5a88f6439408f9a60"
CORPUS_OUT = "2e31ae38e8a0075225e4cd9ed234a54c2f306becb60abdd4d1323b9eca6f6980"
WITNESS_OUT = "3862498b1daceba7d0de42724890cd7e069583a316d1085534131f39f898a91c"
TRANSCRIPT = "465548d8708798aa0627b61eadb9b594fc15776bef44a04c1bafbf2386d43e90"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vpend.unique_pairs)


class PendulumIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vpend.sources()
        self.assertEqual(set(sources.keys()), set(vpend.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vpend.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        c = audit["corpus_counts"]
        self.assertEqual(c["valid"], 57230)
        self.assertEqual(c["invalid"], 8562)
        self.assertEqual(c["valid"] + c["invalid"], 65792)
        self.assertEqual(c["agm_bracket_violations"], 0)
        self.assertEqual(c["adapter_optional"], 11645)
        self.assertEqual(c["adapter_required"], 45585)
        self.assertEqual(c["adapter_optional"] + c["adapter_required"], c["valid"])
        self.assertEqual(c["small_angle_certified"], 27965)
        self.assertEqual(c["small_angle_refuted"], 26073)
        self.assertEqual(c["small_angle_bracket_band"], 3192)
        self.assertEqual(
            c["small_angle_certified"] + c["small_angle_refuted"] + c["small_angle_bracket_band"],
            c["valid"],
        )
        self.assertEqual(c["point_mass_valid"], 38558)
        self.assertEqual(c["finite_sphere_required"], 18672)
        self.assertEqual(c["point_mass_valid"] + c["finite_sphere_required"], c["valid"])
        self.assertEqual(c["combined_certified"], 11315)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "pendulum_io"', app_build)
        self.assertIn('name = "pendulum_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        for token in (
            "l_center",
            "ValidPendulumInput",
            "AdapterOptionalRat",
            "AdapterRequiredRat",
            "SmallAngleCertifiedRat",
            "SmallAngleRefutedRat",
            "PointMassValidRat",
            "FiniteSphereRequiredRat",
            "CombinedSmallPointCertifiedRat",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("pendulum_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_pendulum_io.py", "replay_pendulum_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_pendulum_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_pendulum_io.py"), "--python-only"],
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
                    vpend.main(argv)
            self.assertEqual(ctx.exception.code, vpend.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        pend_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(pend_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vpend.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vpend.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_pendulum_io_dual_program_check")
        self.assertEqual(data["rattle"], vpend.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vpend.FLAGS)

        sources = vpend.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vpend.sha256_file(PKG / name) for name in ("verify_pendulum_io.py", "replay_pendulum_io.py")},
        )

        packages = set()
        for case in ("positive", *vpend.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vpend.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vpend.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vpend.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vpend.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["small_angle_small_bob_pass"]["flags_hex"], "0xab")
        self.assertEqual(w["adapter_trap_500_25_5deg"]["flags_hex"], "0xad")
        self.assertEqual(w["large_angle_60deg_point_ok"]["flags_hex"], "0x33")
        self.assertEqual(w["finite_sphere_short_bob_5deg"]["flags_hex"], "0x4d")
        self.assertEqual(w["finite_sphere_short_bob_5deg"]["l_eff_num"], 205000)
        self.assertEqual(w["finite_sphere_short_bob_5deg"]["l_eff_den"], 200000)
        self.assertEqual(w["both_violated_45deg_short_bob"]["flags_hex"], "0x55")
        self.assertEqual(w["compounding_boundary_18deg_r35"]["flags_hex"], "0x2d")
        self.assertEqual(w["bracket_boundary_band_22p86deg"]["flags_hex"], "0x23")
        self.assertEqual(w["max_valid_angle_1p57_rad"]["flags_hex"], "0x33")
        self.assertEqual(w["u32_wrap_l_eff_and_agm_hi"]["flags_hex"], "0x4d")
        self.assertEqual(w["u32_wrap_l_eff_and_agm_hi"]["l_eff_num"], 8200000000)
        self.assertEqual(w["u32_wrap_l_eff_and_agm_hi"]["agm_hi_num"], 6400000000)
        self.assertEqual(w["f64_exact_sa_tie_4_6_tol35"]["flags_hex"], "0x2b")
        self.assertEqual(w["f64_exact_adapter_tie_121_23_tol11"]["flags_hex"], "0xab")
        self.assertEqual(w["zero_l_top_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["over_half_pi_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["zero_theta_den_and_tol_rejected"]["flags_hex"], "0x00")

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vpend.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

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
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 43165)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 35536)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 1723)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 691)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vpend.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vpend.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vpend.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vpend.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_8_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vpend.CONTROLS), 8)
        for case in vpend.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vpend.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vpend.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vpend.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vpend.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Pairwise mutual distinction: swapping ANY two of the 8 control logs must raise ValueError.
        for case_a in vpend.CONTROLS:
            for case_b in vpend.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vpend.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        # Explicit altered-line and altered-goal rejections.
        for case, before, after in (
            ("allow_large_theta_beyond_half_pi", "line 16", "line 99"),
            ("drop_small_angle_bound", "line 58", "line 99"),
            ("ignore_finite_sphere_inertia", "line 88", "line 199"),
            ("relax_combined_half_tol", "line 124", "line 199"),
            ("omit_bob_radius_adapter", "line 137", "line 199"),
            ("swap_endian", "line 204", "line 299"),
            ("status_truncated", ":371:37", ":399:37"),
            ("claim", ":24:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vpend.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rpend.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_PENDULUM_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_PENDULUM_IO=1)",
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
            exe_s = Path(tmp) / "pendulum_io"
            exe_o = Path(tmp) / "pendulum_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rpend.check(exe_s, ELF_SCALAR)
            res_o = rpend.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
