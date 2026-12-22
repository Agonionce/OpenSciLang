"""Check Stage 3 dual-profile cooling_io sources, verdict evidence, 8 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #27, `cooling-attack`).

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
from kernel.cooling_io import replay_cooling_io as rcool
from kernel.cooling_io import verify_cooling_io as vcool


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "cooling_io"
RUN = TOP / "evidence" / "rattle" / "cooling-io"
IMAGE_SCALAR = RUN / "cooling_io.elf"
IMAGE_O3 = RUN / "cooling_io_o3.elf"

ELF_SCALAR = "385089dbba39aabbeddd8b3b570a363954d0128f6f71b144ed40932df67451e0"
ELF_O3 = "4e94fd615162ecc1199f1ed8e218d8dca3519f412f13e2b32f1840df05d0a2a9"
THEOREM_SHA = "43abce58b5b7e6f4f340c1d95d1e1ab4ecda234c4a90487e07c65809240fd71d"
CORPUS_IN = "86f32c9f540531cf72fbbf204bb62069e7f9f69ada0c757e07f83a2ea329b4b6"
CORPUS_OUT = "e922bf10eb012ce88bd517a6be7f3f0b91703a34c68b8404e6181cf96407fb19"
WITNESS_OUT = "1802526cab1debd24dff7c6c09a30795af4d977fcd7ae5c3e87f7d308749b3ee"
TRANSCRIPT = "3f88b7428fba191e9ea8a16bd877b8f8190549d2632781fcb3da8d4b3627e049"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vcool.unique_pairs)


class CoolingIoEvidenceTests(unittest.TestCase):
    def test_euler_endpoint_and_radiative_doubling(self):
        # Bit 6 includes both a fixed amplitude at r = 2 and growth above it.
        for num, expected in ((3, 20), (4, 80), (5, 180)):
            flags = rcool.exact_cooling_fraction(90, 50, 30, 10, num, 2, 1000, 1000)[0]
            self.assertTrue(flags & 0x40)
            self.assertEqual(80 * (2 - num)**2, 4 * expected)

        for t, expected in ((1448, False), (1450, False), (1488, False), (1489, True)):
            flags = rcool.exact_cooling_fraction(90, 50, 30, 10, 1, 2, t, 1000)[0]
            self.assertEqual(bool(flags & 0x80), expected)
            self.assertEqual((t*t + 1000**2) * (t + 1000) >= 8 * 1000**3, expected)

    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vcool.sources()
        self.assertEqual(set(sources.keys()), set(vcool.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vcool.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        c = audit["corpus_counts"]
        self.assertEqual(c["valid_excess"], 55873)
        self.assertEqual(c["invalid_excess"], 9919)
        self.assertEqual(c["geometric"], 16450)
        self.assertEqual(c["radiative"], 12462)
        self.assertEqual(c["sub_geometric"], 26961)
        self.assertEqual(c["geometric"] + c["radiative"] + c["sub_geometric"], c["valid_excess"])
        self.assertEqual(c["linear"], 28804)
        self.assertEqual(c["euler_monotone"], 36640)
        self.assertEqual(c["euler_overshoot"], 24850)
        self.assertEqual(c["rad_dominated"], 43326)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "cooling_io"', app_build)
        self.assertIn('name = "cooling_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        for token in (
            "GeometricAboveAmbientRat",
            "RadiativeAboveAmbientRat",
            "SubGeometricAboveAmbientRat",
            "LinearAboveAmbientNat",
            "EulerMonotoneRat",
            "EulerOvershootOrDivergeRat",
            "RadiativeDominatedRat",
            "euler_iter_rat",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("cooling_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_cooling_io.py", "replay_cooling_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_cooling_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_cooling_io.py"), "--python-only"],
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
                    vcool.main(argv)
            self.assertEqual(ctx.exception.code, vcool.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        cool_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(cool_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vcool.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vcool.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_cooling_io_dual_program_check")
        self.assertEqual(data["rattle"], vcool.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vcool.FLAGS)

        sources = vcool.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vcool.sha256_file(PKG / name) for name in ("verify_cooling_io.py", "replay_cooling_io.py")},
        )

        packages = set()
        for case in ("positive", *vcool.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vcool.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vcool.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vcool.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vcool.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["minimal_geometric_4_2_1"]["flags_hex"], "0x23")
        self.assertEqual(w["newton_1701_table_192_96_48"]["flags_hex"], "0x23")
        self.assertEqual(w["linear_counterexample_4_2_0"]["flags_hex"], "0x30")
        self.assertEqual(w["am_gm_positive_linear_5_3_1"]["flags_hex"], "0x39")
        self.assertEqual(w["error_b_ambient_celsius_100_60_40"], w["error_b_ambient_kelvin_373_333_313"])
        self.assertEqual(w["error_b_unshifted_fails_100_60_40"]["flags_hex"], "0x25")
        self.assertEqual(w["iron_slab_1000c_radiative_29x"]["flags_hex"], "0xa5")
        self.assertEqual(w["error_c_euler_freeze_1_1_antimony"]["flags_hex"], "0xc5")
        self.assertEqual(w["error_c_euler_oscillate_3_2_lead"]["flags_hex"], "0xc5")
        self.assertEqual(w["error_c_euler_diverge_5_2_tin"]["flags_hex"], "0xc5")
        self.assertEqual(w["u32_wrap_65536_and_1024k"]["flags_hex"], "0xa3")
        self.assertEqual(w["cassini_f45_f44_f43_radiative_f64_trap"]["flags_hex"], "0xa5")
        self.assertEqual(w["cassini_f46_f45_f44_subgeo_f64_trap"]["flags_hex"], "0xa9")
        self.assertEqual(w["am_gm_2pow28_f64_violation"]["flags_hex"], "0x39")

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vcool.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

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
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 61525)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 25330)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 27485)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 9986)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vcool.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vcool.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vcool.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vcool.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_8_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vcool.CONTROLS), 8)
        for case in vcool.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vcool.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vcool.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vcool.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vcool.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Pairwise mutual distinction: swapping ANY two of the 8 control logs must raise ValueError.
        for case_a in vcool.CONTROLS:
            for case_b in vcool.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vcool.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        # Explicit altered-line and altered-goal rejections.
        for case, before, after in (
            ("allow_zero_d2_geometric", "line 36", "line 99"),
            ("drop_ambient_subtraction", "line 52", "line 99"),
            ("flip_radiative_inequality", "line 74", "line 99"),
            ("relax_euler_monotone_to_1", "line 125", "line 199"),
            ("wrong_rad_limit_coeff", "line 159", "line 199"),
            ("swap_endian", "line 236", "line 299"),
            ("status_truncated", ":398:37", ":399:37"),
            ("claim", ":25:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vcool.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rcool.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_COOLING_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_COOLING_IO=1)",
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
            exe_s = Path(tmp) / "cooling_io"
            exe_o = Path(tmp) / "cooling_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rcool.check(exe_s, ELF_SCALAR)
            res_o = rcool.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
