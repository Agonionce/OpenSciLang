"""Check Stage 3 Flagship dual-profile heat_pde_io sources, verdict evidence, 8 controls,
benchmarks (Throughput + Peak RSS), and replay records.

Pure-data and offline checks run portably on Windows and Linux. Live dual-ELF replay
is reserved for x86-64 Linux with AVX2 when explicitly enabled or on GitHub's hosted runner.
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
from kernel.heat_pde_io import replay_heat_pde_io as rhpe
from kernel.heat_pde_io import verify_heat_pde_io as vhpe


TOP = Path(__file__).resolve().parents[1]
PKG = TOP / "kernel" / "heat_pde_io"
RUN = TOP / "evidence" / "rattle" / "heat-pde-io"
IMAGE_SCALAR = RUN / "heat_pde_io.elf"
IMAGE_O3 = RUN / "heat_pde_io_o3.elf"

ELF_SCALAR = "6b25425a5b619e9ac40f75d2d8c279c9444fc4ad6cef7fc150d730fbd0210d0b"
ELF_O3 = "eeffa43c2fa3e9e5d28ba4cdac61d7c351cdbfc1eb051a75e95e89948a87b0e6"
THEOREM_SHA = "64df7b5fad16a3103de6dfb5d731d19876b9954856ee6c67caae310a1218cb7a"
CORPUS_IN = "7812efb0ecb9a4d3da9217d95f7cc8c5d45765ad07600406180cec257339c88c"
CORPUS_OUT = "34954c917f16e62b1630e0cc7fb57a8f5eae75bab7474181fa297eefdbad9877"
SWEEP_TRACE = "ec74b7ea83ee83e6a6699a631ce930ea7c1162bd75d398709e2c1e3c8b7f49bd"
TRANSCRIPT = "bdf50652565e490a6f95f15002db39d4ed1e44061f5011123b26d5ce14e193d5"
COMPILER = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def read_json(name: str):
    return json.loads((RUN / name).read_bytes(), object_pairs_hook=vhpe.unique_pairs)


class HeatPdeIoEvidenceTests(unittest.TestCase):
    def test_round_even_does_not_imply_global_decay(self):
        for n in (5, 63):
            rod = tuple(j * (n - j) for j in range(n + 1)) + (0,) * (64 - n)
            status, after = rhpe.exact_heat_pde_fraction(1, 1, 2, n, 2, rod)
            self.assertEqual(status, 1)
            self.assertEqual(after, rod)

        initial = (0, 1, 2, 1, 2, 1, 0) + (0,) * 58
        status, after = rhpe.exact_heat_pde_fraction(1, 1, 2, 6, 1, initial)
        self.assertEqual(status, 1)
        self.assertEqual(after, (0, 1, 2, 2, 2, 1, 0) + (0,) * 58)
        self.assertEqual((sum(initial), sum(after)), (7, 8))
        self.assertEqual(tuple(sum(v*v for v in x) for x in (initial, after)), (11, 14))

    def test_pinned_sources_and_dc_circuit_untouched(self):
        sources = vhpe.sources()
        self.assertEqual(set(sources.keys()), set(vhpe.SOURCES.keys()))
        self.assertEqual(len(circuit_audit.inputs()), 4)

    def test_anti_cheating_and_zero_axioms(self):
        audit = vhpe.python_only_audit()
        self.assertFalse(audit["rattle_build_executed"])
        self.assertEqual(audit["pinned_sources"], 12)
        self.assertEqual(audit["corpus_frames"], 256)
        self.assertEqual(audit["corpus_valid_frames"], 208)
        self.assertEqual(audit["corpus_invalid_frames"], 48)
        self.assertEqual(audit["corpus_total_interior_node_steps"], 249314)
        self.assertEqual(audit["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(audit["corpus_output_sha256"], CORPUS_OUT)

        core_build = (PKG / "core" / "BUILD.bazel").read_text("utf-8")
        app_build = (PKG / "app" / "BUILD.bazel").read_text("utf-8")
        self.assertIn("proved = True", core_build)
        self.assertNotIn("axioms", core_build)
        self.assertEqual(app_build.count("proved = True"), 2)
        self.assertEqual(app_build.count("fallback = False"), 2)
        self.assertIn('name = "heat_pde_io"', app_build)
        self.assertIn('name = "heat_pde_io.o3"', app_build)
        self.assertIn("o3 = True", app_build)
        self.assertIn("whole_program = True", app_build)
        self.assertNotIn("axioms", app_build)

        app_spec_code = "\n".join(
            line.split("--", 1)[0]
            for line in (PKG / "app" / "specs" / "Lib.antt").read_text("utf-8").splitlines()
        )
        self.assertIn("fourier_rat alpha dt dx", app_spec_code)
        self.assertIn("rat_leb", app_spec_code)
        self.assertNotIn("StrictCflStableNat", app_spec_code)

        for rel in (
            "core/specs/Lib.antt", "core/proofs/Invariants.antt", "core/proofs/Lib.antt",
            "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
            "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
        ):
            code = "\n".join(line.split("--", 1)[0] for line in (PKG / rel).read_text("utf-8").splitlines())
            self.assertNotRegex(code, r"\baxiom\b")
            self.assertNotIn("Prim.Axiom", code)

    def test_python_optimized_mode_and_cli_exit_64(self):
        for rel in ("verify_heat_pde_io.py", "replay_heat_pde_io.py"):
            src = (PKG / rel).read_text("utf-8")
            tree = ast.parse(src, filename=rel)
            asserts = [node for node in ast.walk(tree) if isinstance(node, ast.Assert)]
            self.assertEqual(asserts, [], f"Bare assert found in {rel}")

        res_plain = subprocess.run(
            [sys.executable, "-B", "-I", str(PKG / "verify_heat_pde_io.py"), "--python-only"],
            capture_output=True, text=True, check=True,
        )
        res_opt = subprocess.run(
            [sys.executable, "-B", "-O", "-I", str(PKG / "verify_heat_pde_io.py"), "--python-only"],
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
                    vhpe.main(argv)
            self.assertEqual(ctx.exception.code, vhpe.EXIT_USAGE)
            self.assertEqual(ctx.exception.code, 64)

    def test_manifest_and_receipt_integrity(self):
        self.assertTrue((RUN / "NOTICE.txt").is_file())
        files = [p for p in RUN.iterdir() if p.name not in ("SHA256SUMS", "README.md")]
        self.assertCountEqual(
            [f"{vhpe.sha256_file(p)}  {p.name}" for p in files],
            (RUN / "SHA256SUMS").read_text("ascii").splitlines(),
        )
        for img, expected_sha in ((IMAGE_SCALAR, ELF_SCALAR), (IMAGE_O3, ELF_O3)):
            self.assertFalse(img.is_symlink())
            self.assertEqual(vhpe.sha256_file(img), expected_sha)
            if os.name != "nt":
                self.assertEqual(img.stat().st_mode & 0o111, 0)

        data = read_json("receipt.json")
        self.assertEqual(data["event"], "local_heat_pde_io_dual_program_check")
        self.assertEqual(data["rattle"], vhpe.PIN)
        self.assertEqual(data["bazel"], "bazel 9.3.1")
        self.assertEqual(data["compiler_sha256"], COMPILER)
        self.assertEqual(data["flags"], vhpe.FLAGS)

        sources = vhpe.sources()
        self.assertEqual(data["inputs_sha256"], {k: sha256(v).hexdigest() for k, v in sources.items()})
        self.assertEqual(
            data["drivers_sha256"],
            {name: vhpe.sha256_file(PKG / name) for name in ("verify_heat_pde_io.py", "replay_heat_pde_io.py")},
        )

        packages = set()
        for case in ("positive", *vhpe.CONTROLS):
            info = data[case]
            self.assertNotIn(info["package"], packages)
            packages.add(info["package"])
            staged = vhpe.stage(sources, info["package"], case)
            self.assertEqual(
                info["staged_sha256"], {k: sha256(v).hexdigest() for k, v in staged.items()}
            )
            self.assertEqual(info["log_sha256"], vhpe.sha256_file(RUN / f"{case}.txt"))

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
        self.assertEqual(info["entry"], vhpe.elf_entry(IMAGE_SCALAR.read_bytes()))
        self.assertEqual(o3_info["entry"], vhpe.elf_entry(IMAGE_O3.read_bytes()))
        self.assertEqual(info["replay"]["corpus_input_sha256"], CORPUS_IN)
        self.assertEqual(info["replay"]["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(info["replay"]["convergence_and_witnesses"]["trace_sha256"], SWEEP_TRACE)
        self.assertEqual(info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(o3_info["replay"]["transcript_sha256"], TRANSCRIPT)
        self.assertTrue(info["replay"]["convergence_and_witnesses"]["checkerboard_0_1_0_1_0_to_zero"])
        self.assertTrue(info["replay"]["convergence_and_witnesses"]["all_6_adversarial_rejects_status_0"])
        for row in info["replay"]["convergence_and_witnesses"]["flagship_sine_sweep"]:
            self.assertTrue(row["rounding_below_discretization"])
            self.assertLessEqual(row["max_rounding_err_ulp"], row["proved_bound_ulp"])

        bare = read_json("baremetal_replay.json")
        self.assertTrue(bare["dual_profile_byte_identical"])
        self.assertEqual(bare["replay"], info["replay"])
        self.assertEqual(bare["replay_o3"], o3_info["replay"])
        self.assertEqual(vhpe.sha256_file(RUN / "benchmark.json"), info["benchmark_sha256"])

        for bench_obj in (read_json("benchmark.json"), bare["benchmark"]):
            for key in (
                "verified_rattle_elf_scalar",
                "verified_rattle_elf_o3_whole_program",
                "c_o2_u64_exact_stream",
                "c_o3_u64_exact_stream",
                "c_o2_u32_overflow_stream",
                "c_o2_f32_stream",
                "c_o2_f64_stream",
            ):
                self.assertGreater(bench_obj[key]["peak_rss_kib_median"], 0)
                self.assertGreater(bench_obj[key]["median_million_node_steps_per_sec"], 0)
            self.assertGreater(bench_obj["python_f64_in_process"]["peak_rss_kib"], 0)
            self.assertGreater(bench_obj["python_fraction_in_process"]["peak_rss_kib"], 0)
            self.assertEqual(bench_obj["c_o2_u32_overflow_stream"]["mismatched_frames_in_single_corpus"], 19)
            self.assertEqual(bench_obj["c_o2_f32_stream"]["mismatched_frames_in_single_corpus"], 74)
            self.assertEqual(bench_obj["c_o2_f64_stream"]["mismatched_frames_in_single_corpus"], 15)

        rows = read_json("actions.selected.json")
        self.assertEqual(len(rows), 8)
        args = (info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_O3)
        self.assertEqual(vhpe.selected(rows, *args), rows)
        # Tampering with scalar or o3 verdict must raise ValueError.
        for idx in (3, 6):
            for field, value in (
                ("cacheHit", True),
                ("exitCode", 1),
                ("commandArgs", [a for a in rows[idx]["commandArgs"] if a != "--no-fallback"]),
            ):
                bad = [*rows[:idx], rows[idx] | {field: value}, *rows[idx + 1 :]]
                with self.assertRaises(ValueError):
                    vhpe.selected(bad, *args)
        # Missing -O3 / --whole-program on o3 verdict must raise ValueError.
        for flag in ("-O3", "--whole-program"):
            bad_o3 = [*rows[:6], rows[6] | {"commandArgs": [a for a in rows[6]["commandArgs"] if a != flag]}, rows[7]]
            with self.assertRaises(ValueError):
                vhpe.selected(bad_o3, *args)
        # Duplicate scalar/o3 ELF hash must raise ValueError.
        with self.assertRaises(ValueError):
            vhpe.selected(rows, info["package"], receipt["compiler_sha256"], THEOREM_SHA, ELF_SCALAR, THEOREM_SHA, ELF_SCALAR)

    def test_specific_8_control_rejections_and_altered_log_rejection(self):
        receipt = read_json("receipt.json")
        self.assertEqual(len(vhpe.CONTROLS), 8)
        for case in vhpe.CONTROLS:
            self.assertIn("error executing RattleTheorem command", vhpe.FAILED[case])
            log = (RUN / f"{case}.txt").read_text("utf-8")
            pkg = receipt[case]["package"]
            vhpe.check_failure(pkg, case, receipt[case]["bazel_exit"], log)
            for marker in vhpe.FAILED[case]:
                rendered = marker.format(pkg=pkg)
                with self.assertRaises(ValueError):
                    vhpe.check_failure(pkg, case, receipt[case]["bazel_exit"], log.replace(rendered, ""))
        # Mutual distinction: swapping ANY pair of control logs must raise ValueError.
        for case_a in vhpe.CONTROLS:
            for case_b in vhpe.CONTROLS:
                if case_a == case_b:
                    continue
                log_b = (RUN / f"{case_b}.txt").read_text("utf-8")
                pkg_b = receipt[case_b]["package"]
                with self.assertRaises(ValueError):
                    vhpe.check_failure(pkg_b, case_a, receipt[case_b]["bazel_exit"], log_b)
        # Explicit altered-line and altered-goal rejections.
        for case, before, after in (
            ("allow_zero_alpha_or_dt", "line 35", "line 99"),
            ("relax_cfl", "StrictCflStableRat", "CflStableRat"),
            ("wrong_ties_up_rounding", ":1333:42", ":1399:42"),
            ("break_dirichlet_bc", ":1514:8", ":1599:8"),
            ("stencil_wrong_neighbor", ":1527:71", ":1599:71"),
            ("swap_endian", ":148:14", ":248:14"),
            ("status_truncated", ":481:37", ":581:37"),
            ("claim", ":25:9", ":99:9"),
        ):
            mutated = (RUN / f"{case}.txt").read_text("utf-8").replace(before, after)
            with self.assertRaises(ValueError):
                vhpe.check_failure(receipt[case]["package"], case, 1, mutated)

    @unittest.skipUnless(
        sys.platform == "linux"
        and platform.machine() == "x86_64"
        and rhpe.has_avx2()
        and (
            os.environ.get("OPENSCILANG_REPLAY_HEAT_PDE_IO") == "1"
            or (
                os.environ.get("GITHUB_ACTIONS") == "true"
                and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
                and os.environ.get("GITHUB_REPOSITORY") == "Ephemeral6/OpenSciLang"
            )
        ),
        "Live dual-ELF replay runs on x86-64 Linux with AVX2 (GitHub hosted runner or OPENSCILANG_REPLAY_HEAT_PDE_IO=1)",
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
            exe_s = Path(tmp) / "heat_pde_io"
            exe_o = Path(tmp) / "heat_pde_io.o3"
            exe_s.write_bytes(raw_s)
            exe_o.write_bytes(raw_o)
            exe_s.chmod(0o500)
            exe_o.chmod(0o500)
            res_s = rhpe.check(exe_s, ELF_SCALAR)
            res_o = rhpe.check(exe_o, ELF_O3)
        self.assertEqual(res_s["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_o["transcript_sha256"], TRANSCRIPT)
        self.assertEqual(res_s["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_o["corpus_output_sha256"], CORPUS_OUT)
        self.assertEqual(res_s, receipt["positive"]["replay"])
        self.assertEqual(res_o, receipt["positive"]["o3"]["replay"])


if __name__ == "__main__":
    unittest.main()
