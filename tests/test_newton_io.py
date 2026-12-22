"""Check Stage 3 dual-profile newton_io sources, verdict evidence, 9 controls,
benchmarks (Throughput + Peak RSS), and replay records (Featured Task #8, `newton-source`).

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
from kernel.newton_io import replay_newton_io as rn
from kernel.newton_io import verify_newton_io as vn


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "newton_io"
RUN = TOP / "evidence" / "rattle" / "newton-io"
IMAGE_SCALAR = RUN / "newton_io.elf"
IMAGE_O3 = RUN / "newton_io_o3.elf"

ELF_SCALAR = "9ee786d0ca3a3c21fcdcd1755fd07132bf06d463ceb04011a67d048845e026b5"
ELF_O3 = "33f5bbae04c9b4e964977313d89cfced7b76b44a8892f0e3231e4306d111a9cd"
THEOREM_SHA = "83f896493f02669ea643d996f5e91382960ca5d9dd7606b00670730516222586"
CORPUS_IN = "2a033f59bd9d3f181add58df949ff04e5571e15ce8826df44d1f790b0bfb36ac"
CORPUS_OUT = "cc3efadfd99d1740390d67d44036c456bb7a6159d1fa69f59238b3efbf54f703"
WITNESS_OUT = "d284ab62a43a4da0a6a843907b49ee0de4d57d9c98c10eaab8bf6d4c78e1faee"
TRANSCRIPT = "7b4c377e0e88d08adbde1789dfda2ba3786f32548da5125b2bbc767624f8e3a5"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vn.unique_pairs)


class NewtonIoEvidenceTests(unittest.TestCase):
    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vn.sources()
        self.assertEqual(set(sources.keys()), set(vn.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vn.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 11)
        self.assertEqual(audit["corpus_frames"], 65792)
        self.assertEqual(audit["initial_rest_grid_cases"], 31250)
        self.assertEqual(audit["initial_rest_grid_rest_cases"], 1250)
        c = audit["corpus_counts"]
        self.assertEqual(c["valid"], 57678)
        self.assertEqual(c["invalid"], 8114)
        self.assertEqual(c["valid"] + c["invalid"], 65792)
        self.assertEqual(c["orthogonal"], 2174)
        self.assertEqual(c["acute"], 31028)
        self.assertEqual(c["obtuse"], 24476)
        self.assertEqual(c["orthogonal"] + c["acute"] + c["obtuse"], c["valid"])
        self.assertEqual(c["collinear"], 2176)
        self.assertEqual(c["ccw_oriented"], 26657)
        self.assertEqual(c["initial_rest"], 16565)
        self.assertEqual(c["strict_scalar_add_gap"], 56582)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "newton_io"', app_build)
        self.assertIn('name = "newton_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        core_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "core" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertNotIn("pos 2 *ℤ dot", core_spec_code)
        for token in (
            "ValidDuration",
            "Orthogonal",
            "Acute",
            "Obtuse",
            "Collinear",
            "CcwOriented",
            "InitialRest",
            "StrictScalarAddGap",
            "resultant_norm_sq",
            "diff_norm_sq",
            "drift_gap_norm_sq",
        ):
            self.assertIn(token, core_spec_code)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("newton_flags_spec", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\b(axiom|postulate)\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_newton_io.py", "replay_newton_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_newton_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_newton_io.py"), "--python-only"],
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
                    vn.main(argv)
            self.assertEqual(ctx.exception.code, vn.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        heat_notice_tail = (TOP / "evidence" / "rattle" / "heat-io" / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        newt_notice_tail = (RUN / "NOTICE.txt").read_bytes().split(b"\n", 1)[1]
        self.assertEqual(newt_notice_tail, heat_notice_tail)

        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vn.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vn.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_newton_io_dual_program_check")
        self.assertEqual(data["rattle"], vn.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vn.FLAGS)

        sources = vn.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vn.sha256_file(PKG / name) for name in ("verify_newton_io.py", "replay_newton_io.py")},
        )

        packages = set()
        for case in ("positive", *vn.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vn.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vn.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vn.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vn.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["witness_summary"]["witness_output_sha256"], WITNESS_OUT)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)

        w = info["replay"]["witness_summary"]["witnesses"]
        self.assertEqual(w["principia_3_4_5_orthogonal"]["flags_hex"], "0xe3")
        self.assertEqual(w["principia_3_4_5_orthogonal"]["res_norm_sq"], 25)
        self.assertEqual(w["latin_editions_oblique_29_ne_17"]["flags_hex"], "0xe5")
        self.assertEqual(w["latin_editions_oblique_29_ne_17"]["res_norm_sq"], 29)
        self.assertEqual(w["opposing_cancellation_3_neg3"]["flags_hex"], "0xd9")
        self.assertEqual(w["opposing_cancellation_3_neg3"]["res_norm_sq"], 0)
        self.assertEqual(w["codirectional_sharp_triangle"]["flags_hex"], "0x55")
        self.assertEqual(w["initial_rest_counterexample_u10"]["flags_hex"], "0xa3")
        self.assertEqual(w["initial_rest_counterexample_u10"]["drift_gap_sq"], 1)
        self.assertEqual(w["clockwise_obtuse_abdc"]["flags_hex"], "0xc9")
        self.assertEqual(w["i32_overflow_boundary_neg32768"]["res_norm_sq"], 2147483648)
        self.assertEqual(w["u32_wrap_zero_double_min"]["res_norm_sq"], 8589934592)
        self.assertEqual(w["max_cross_sq_and_drift_u64"]["cross_sq"], 4611545282012774400)
        self.assertEqual(w["max_cross_sq_and_drift_u64"]["drift_gap_sq"], 2305702273872822272)
        self.assertEqual(w["f64_near_collinear_cancellation"]["flags_hex"], "0xe5")
        self.assertEqual(w["f64_near_collinear_large_diag"]["flags_hex"], "0xc5")
        self.assertEqual(w["f32_dot_false_orthogonality"]["flags_hex"], "0xc5")
        self.assertEqual(w["zero_duration_rejected"]["flags_hex"], "0x00")
        self.assertEqual(w["negative_duration_rejected"]["flags_hex"], "0x00")

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vn.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        for bench_obj in (read_json("benchmark.json"), bare["benchmark"]):
            for key in (
                "verified_rattle_elf_scalar",
                "verified_rattle_elf_o3_whole_program",
                "c_o2_i64_exact_stream",
                "c_o3_i64_exact_stream",
                "c_o2_u32_wrapping_stream",
                "c_o2_f32_stream",
                "c_o2_f64_stream",
            ):
                self.assertGreater(bench_obj[key]["peak_rss_kib_median"], 0)
                self.assertGreater(bench_obj[key]["median_million_frames_per_sec"], 0)
            self.assertGreater(bench_obj["python_f64_in_process"]["peak_rss_kib"], 0)
            self.assertGreater(bench_obj["python_exact_int_in_process"]["peak_rss_kib"], 0)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["mismatched_frames_in_single_corpus"], 50507)
            self.assertEqual(bench_obj["c_o2_u32_wrapping_stream"]["flag_mismatches_in_single_corpus"], 1)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 5161)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 3847)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vn.selected(rows, *args), rows)
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vn.selected(bad, *args)
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vn.selected(bad_o3, *args)
        with self.assertRaises(ValueError):
            vn.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_9_control_rejections_cross_swap_and_altered_logs(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vn.CONTROLS), 9)
        for case in vn.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vn.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vn.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vn.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vn.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        for case_a in vn.CONTROLS:
            for case_b in vn.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vn.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        for case, before, after in (
            ("allow_nonpos_duration", "line 96", "line 199"),
            ("drop_cross_term_cosines", "line 75", "line 199"),
            ("swap_sum_diff_sign", "line 85", "line 199"),
            ("i32_overflow_narrow", "line 41", "line 199"),
            ("wrong_initial_rest_drop_uy", "line 167", "line 199"),
            ("wrong_scalar_gap_drop_obtuse", "line 180", "line 199"),
            ("swap_endian", "line 270", "line 299"),
            ("status_truncated", ":353:37", ":399:37"),
            ("claim", ":25:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vn.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rn.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_NEWTON_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64-v3 Linux (GitHub hosted runner or OPENSCILANG_REPLAY_NEWTON_IO=1)",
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
            exe_s = Path(tmp) / "newton_io"
            exe_o = Path(tmp) / "newton_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rn.check(exe_s, ELF_SCALAR)
            res_o = rn.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
