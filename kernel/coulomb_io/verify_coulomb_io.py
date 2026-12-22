"""Build, dual-profile verdict-verify, replay, benchmark (Throughput + Peak RSS), and run 8
RattleTheorem negative controls for Stage 3 `coulomb_io` (`o3=False`) and
`coulomb_io.o3` (`o3=True, whole_program=True`; Featured Task `#25`, `coulomb-source`).

Executes inside an isolated, clean, bootstrapped anthropics/rattle@3237c149 checkout
without touching the five pinned DC-circuit files in kernel/ or any existing
kernel/science/ target. All checks use explicit runtime validation (zero bare `assert`)
so behavior is byte-identical under `python3 -B -I` and `python3 -B -I -O`.
CLI errors exit with code 64 (EX_USAGE).
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import replay_coulomb_io as replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import replay_coulomb_io as replay


PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
PACKAGE = Path(__file__).resolve().parent
BAZEL = ["bazel", "--ignore_all_rc_files"]
FLAGS = [
    "--@rules_rust//rust/toolchain/channel=nightly",
    "--define=checked=off",
    "--incompatible_strict_action_env",
    "--sandbox_default_allow_network=false",
    "--jobs=6",
]
EXIT_USAGE = 64

SOURCES = {
    "core/BUILD.bazel": "5888bcb857a6ba198478460c45d9cb694757e36eb954a6ba3be2c9d43137a714",
    "core/src/lib.rt": "43f32090632d6010144021fe9b2189eb2f00c80b89cc6a90179b5a768f75898a",
    "core/specs/Lib.antt": "6885c9430b7ec0886b57d5914233c680a698abcce2ee221b8410a367a29e2d1c",
    "core/proofs/Lib.antt": "5e3a63a5e33e6aa2a0d71f5a9f1dc0cfe5a63c8aeea64c5876a1b6fc02e6091c",
    "app/BUILD.bazel": "ee36d9919cefbc355d2cd3c2c7591e8302fbbda149c10a0a9ff54f1d8a0256c2",
    "app/src/main.rt": "b362a8ec1648fb4a39b650f0b944864557bfb24128461ad7f35a52e47018d3c5",
    "app/specs/Lib.antt": "80a0f8a282c4ee4c75303d84a1adc441af8e94c51dfef44c1589a46b3a45e390",
    "app/proofs/Lib.antt": "c44384da08a9acb0593028967035ae2f07621a92175adf53f34c989182934031",
    "app/proofs/Invariants.antt": "80b46797e7f2484eb824362bd3939b671e75f547d0ac64472786024daf208f64",
    "app/proofs/Events.antt": "202af05f56ea60f6d943aca37345ea6de34f29663c6c6c81f649495a9edcfffb",
    "app/proofs/Guarantee.antt": "a47fbc7692a73ab4e1a7e95709f5932d5637d765c4acebd5df54c27fa5b442fc",
}

CONTROLS = {
    "allow_zero_d": (
        "core/src/lib.rt",
        "    d1 > 0 && d2 > 0 && t1 <= 65535u32 && t2 <= 65535u32",
        "    d2 > 0 && t1 <= 65535u32 && t2 <= 65535u32",
    ),
    "use_mic_only": (
        "core/src/lib.rt",
        "        let t1: u64 = (mic1 as u64) + (d1 as u64);\n"
        "        let t2: u64 = (mic2 as u64) + (d2 as u64);\n"
        "        coulomb_prod_u64(t1, d1) == coulomb_prod_u64(t2, d2)",
        "        let t1: u64 = mic1 as u64;\n"
        "        let t2: u64 = mic2 as u64;\n"
        "        coulomb_prod_u64(t1, d1) == coulomb_prod_u64(t2, d2)",
    ),
    "relax_tol_5pct": (
        "core/src/lib.rt",
        "        19u64 * p1 <= 20u64 * p2 && 20u64 * p2 <= 21u64 * p1",
        "        18u64 * p1 <= 20u64 * p2 && 20u64 * p2 <= 22u64 * p1",
    ),
    "flip_inv_r3_ineq": (
        "core/src/lib.rt",
        "        coulomb_cube_prod_u64(t2, d2) < coulomb_cube_prod_u64(t1, d1)",
        "        coulomb_cube_prod_u64(t2, d2) <= coulomb_cube_prod_u64(t1, d1)",
    ),
    "wrong_image_coeff": (
        "core/src/lib.rt",
        "    400u64 * (a * (a * a))",
        "    200u64 * (a * (a * a))",
    ),
    "swap_endian": (
        "core/src/lib.rt",
        "    (b0 as u16) + 256u16 * (b1 as u16)",
        "    (b1 as u16) + 256u16 * (b0 as u16)",
    ),
    "status_truncated": (
        "app/src/main.rt",
        "            } else {\n                return Err(1);\n            }",
        "            } else {\n                return Ok(());\n            }",
    ),
    "claim": (
        "app/proofs/Guarantee.antt",
        "  may_panic = false;",
        "  may_panic = true;",
    ),
}

FAILED = {
    "allow_zero_d": (
        "Checking the theorem of //{pkg}/core:openscilang_coulomb_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:46:1",
        "goal returns, line 54",
        "valid_torsion_pair",
    ),
    "use_mic_only": (
        "Checking the theorem of //{pkg}/core:openscilang_coulomb_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:59:1",
        "goal returns, line 71",
        "is_coulomb_exact",
    ),
    "relax_tol_5pct": (
        "Checking the theorem of //{pkg}/core:openscilang_coulomb_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:76:1",
        "goal returns, line 90",
        "is_coulomb_within_tol5",
    ),
    "flip_inv_r3_ineq": (
        "Checking the theorem of //{pkg}/core:openscilang_coulomb_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:112:1",
        "goal returns, line 124",
        "is_shallower_than_inv_r3",
    ),
    "wrong_image_coeff": (
        "Checking the theorem of //{pkg}/core:openscilang_coulomb_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:140:1",
        "goal returns, line 144",
        "img_num_u64",
    ),
    "swap_endian": (
        "Checking the theorem of //{pkg}/core:openscilang_coulomb_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:240:1",
        "goal returns, line 243",
        "decode_u16_le",
        "at `known.args.b0` = `1`, `known.args.b1` = `0`",
    ),
    "status_truncated": (
        "Checking the theorem of //{pkg}/app:coulomb_io failed",
        "error executing RattleTheorem command",
        "app/proofs/Lib.antt:391:37",
        "result-Result-make-Ok",
        "IsDone",
    ),
    "claim": (
        "Checking the theorem of //{pkg}/app:coulomb_io failed",
        "error executing RattleTheorem command",
        "app/proofs/Guarantee.antt:25:9",
        "claim = refl",
        "one has `true` (expected) and the other has `false` (found)",
    ),
}

LIB_TARGET = "core:openscilang_coulomb_core"
APP_TARGET = "app:coulomb_io"
APP_O3_TARGET = "app:coulomb_io.o3"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def unique_pairs(pairs):
    obj = {}
    for k, v in pairs:
        require(k not in obj, f"Repeated JSON key: {k}")
        obj[k] = v
    return obj


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def sources() -> dict[str, bytes]:
    files = {}
    for name, expected in SOURCES.items():
        path = PACKAGE / name
        require(not path.is_symlink() and path.resolve(strict=True) == path,
                f"Refusing symlink in {name}")
        data = path.read_bytes()
        require(digest(data) == expected, f"coulomb_io source changed from pinned digest: {name}")
        files[name] = data
    return files


def replace_one(files: dict[str, bytes], path: str, before: str, after: str) -> dict[str, bytes]:
    a, b = before.encode("utf-8"), after.encode("utf-8")
    require(files[path].count(a) == 1, f"Expected unique anchor in {path}")
    return {**files, path: files[path].replace(a, b, 1)}


def stage(files: dict[str, bytes], package: str, case: str) -> dict[str, bytes]:
    old = b"//openscilang_coulomb_core:"
    new = f"//{package}/core:".encode("utf-8")
    require(files["app/BUILD.bazel"].count(old) == 2,
            "Expected exactly 2 core dep references in app/BUILD.bazel (scalar + o3)")
    result = {**files, "app/BUILD.bazel": files["app/BUILD.bazel"].replace(old, new)}
    return result if case == "positive" else replace_one(result, *CONTROLS[case])


def check_failure(pkg: str, case: str, code: int, log: str):
    expected_markers = [m.format(pkg=pkg) for m in FAILED[case]]
    require(
        code == 1 and all(marker in log for marker in expected_markers),
        f"Unexpected rejection for {case} (exit={code}): missing one of {expected_markers}",
    )


def actions(raw: str):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(raw):
        if raw[pos].isspace():
            pos += 1
            continue
        row, pos = decoder.raw_decode(raw, pos)
        yield row


def elf_entry(data: bytes) -> str:
    require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01", "Expected ELF64 LE")
    require(struct.unpack_from("<HH", data, 16) == (3, 62), "Expected x86-64 ET_DYN")
    entry, offset = struct.unpack_from("<QQ", data, 24)
    size, count = struct.unpack_from("<HH", data, 54)
    require(size == 56 and count > 0 and offset + count * size <= len(data), "Bad ELF headers")
    executable = False
    for index in range(count):
        kind, flags, pos, addr, _, length = struct.unpack_from(
            "<IIQQQQ", data, offset + index * size
        )
        require(kind != 3, "Unexpected PT_INTERP")
        if kind == 1 and (flags & 1) and addr <= entry < addr + length:
            executable = pos + length <= len(data)
    require(executable, "Entry point outside executable PT_LOAD segment")
    return hex(entry)


def selected(
    rows,
    pkg: str,
    compiler: str,
    theorem_scalar: str,
    elf_scalar: str,
    theorem_o3: str,
    elf_o3: str,
):
    """Verify and extract all 8 fresh project actions (core + dual scalar & O3 whole-program verdicts)."""
    require(elf_scalar != elf_o3, "Scalar and O3 ELFs must be distinct binaries")
    require(theorem_scalar == theorem_o3, "Dual profiles must share identical theorem artifact hash")
    lib = f"//{pkg}/{LIB_TARGET}"
    app = f"//{pkg}/{APP_TARGET}"
    app_o3 = f"//{pkg}/{APP_O3_TARGET}"
    prefix = "bazel-out/k8-fastbuild/bin/"
    core = "library/core/core.theorem"
    library = pkg + "/core/openscilang_coulomb_core"
    prog = pkg + "/app/coulomb_io"
    prog_o3 = pkg + "/app/coulomb_io.o3"
    chain = [
        (lib, "RattleTheorem", ["rattle"], library + ".theorem", None),
        (lib, "RattleTyping", ["rattle", library + ".theorem"], library + ".typing", None),
        (app, "RattleTheorem", ["rattle"], prog + ".theorem", None),
        (app, "RattleVerdict", ["rattle", core, library + ".typing", prog + ".theorem"],
         prog + ".verdict", "scalar"),
        (app, "RattlePublish", [prog + ".verdict"], prog, None),
        (app_o3, "RattleTheorem", ["rattle"], prog_o3 + ".theorem", None),
        (app_o3, "RattleVerdict", ["rattle", core, library + ".typing", prog_o3 + ".theorem"],
         prog_o3 + ".verdict", "o3"),
        (app_o3, "RattlePublish", [prog_o3 + ".verdict"], prog_o3, None),
    ]
    seen = {
        "rattle": compiler,
        prog + ".theorem": theorem_scalar,
        prog + ".verdict": elf_scalar,
        prog: elf_scalar,
        prog_o3 + ".theorem": theorem_o3,
        prog_o3 + ".verdict": elf_o3,
        prog_o3: elf_o3,
    }
    kept = []
    for label, action, inputs, out, profile in chain:
        candidates = [
            r for r in rows if r.get("targetLabel") == label and r.get("mnemonic") == action
        ]
        require(len(candidates) == 1, f"Expected exactly one {label} {action}")
        row = candidates[0]
        require(row["exitCode"] == 0 and row["cacheHit"] is False,
                f"Expected fresh passing action for {label} {action}")
        item = {k: row[k] for k in ("targetLabel", "mnemonic", "exitCode", "cacheHit", "runner")}
        for key, names in (("inputs", inputs), ("actualOutputs", [out])):
            item[key] = []
            for name in names:
                matches = [x for x in row[key] if x["path"] == prefix + name]
                require(len(matches) == 1, f"Missing {action} {key} {name}")
                d = matches[0]["digest"]
                require(
                    d["hashFunctionName"] == "SHA-256" and len(d["hash"]) == 64
                    and seen.setdefault(name, d["hash"]) == d["hash"],
                    f"Broken digest link in {action} for {name}",
                )
                item[key].append({"path": prefix + name, "digest": d})
        if action == "RattleVerdict":
            args = row["commandArgs"]
            require(
                args[:6] == [prefix + "rattle", "verdict", "--crate-name", "coulomb_io",
                             "--output", prefix + out]
                and [x for x in args if "fallback" in x] == ["--no-fallback"]
                and "--checked-logic" in args and "--" not in args
                and all(prefix + x in args for x in inputs),
                f"Unexpected RattleVerdict command arguments for {label}",
            )
            if profile == "scalar":
                require("-O3" not in args and "--whole-program" not in args,
                        "Scalar profile unexpectedly passed -O3 or --whole-program")
            elif profile == "o3":
                require("-O3" in args and "--whole-program" in args,
                        "O3 whole-program profile missing -O3 or --whole-program")
            item["commandArgs"] = args
        kept.append(item)
    return kept


def save_json(path: Path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def python_only_audit():
    files = sources()
    app_spec_code = "\n".join(
        line.split("--", 1)[0] for line in files["app/specs/Lib.antt"].decode("utf-8").splitlines()
    )
    core_spec_code = "\n".join(
        line.split("--", 1)[0] for line in files["core/specs/Lib.antt"].decode("utf-8").splitlines()
    )
    require("coulomb_flags_spec" in app_spec_code,
            "app/specs/Lib.antt must delegate flags to native.Rat coulomb_flags_spec")
    for token in (
        "ValidTorsionPair", "CoulombExactRat", "CoulombWithinTol5Rat",
        "SteeperThanInvRRat", "ShallowerThanInvR3Rat",
        "SpheresNonOverlap", "ImageResidual1PctRat", "ZeroPoint5PctRat",
    ):
        require(token in core_spec_code, f"core/specs/Lib.antt missing {token}")
    for rel in (
        "core/specs/Lib.antt", "core/proofs/Lib.antt",
        "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
        "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
    ):
        code = "\n".join(line.split("--", 1)[0] for line in files[rel].decode("utf-8").splitlines())
        require(not re.search(r"\baxiom\b", code) and "Prim.Axiom" not in code,
                f"Unexpected axiom in {rel}")
    for name, (rel, before, _) in CONTROLS.items():
        require(files[rel].count(before.encode("utf-8")) == 1,
                f"Control {name} anchor not unique in {rel}")
    corpus = replay.build_corpus()
    return {
        "rattle_build_executed": False,
        "pinned_sources": len(files),
        "controls_checked": list(CONTROLS.keys()),
        "corpus_frames": corpus["frames"],
        "corpus_counts": corpus["counts"],
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
    }


def sanitize_log(text: str, checkout: Path) -> str:
    return text.replace(str(checkout), "$BUILD_ROOT")


def build(checkout: Path, workspace: Path, files: dict[str, bytes], out: Path, case: str,
          compiler: str, run_bench: bool = False):
    with TemporaryDirectory(dir=workspace, prefix="osc_coulomb_io_") as temp:
        root = Path(temp)
        staged = stage(files, root.name, case)
        for key, data in staged.items():
            path = root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        raw_log = out / f"{case}.raw.log"
        pub_log = out / f"{case}.txt"
        trace = out / "actions.json"
        cmd = [*BAZEL, "build", *FLAGS]
        if case == "positive":
            cmd.append(f"--execution_log_json_file={trace}")
            cmd.extend([f"//{root.name}/{APP_TARGET}", f"//{root.name}/{APP_O3_TARGET}"])
        else:
            cmd.append(f"//{root.name}/{APP_TARGET}")
        with raw_log.open("xb") as sink:
            rc = subprocess.run(cmd, cwd=workspace, stdout=sink, stderr=subprocess.STDOUT).returncode
        clean_text = sanitize_log(raw_log.read_text("utf-8", errors="replace"), checkout)
        pub_log.write_text(clean_text, encoding="utf-8", newline="\n")
        raw_log.unlink()
        result = {
            "package": root.name,
            "bazel_exit": rc,
            "log_sha256": sha256_file(pub_log),
            "staged_sha256": {k: digest(v) for k, v in staged.items()},
        }
        require(all((root / k).read_bytes() == v for k, v in staged.items()),
                "Staged inputs modified during build")
        if case != "positive":
            check_failure(root.name, case, rc, clean_text)
            return result
        require(rc == 0, f"Positive build failed (rc={rc}), see {pub_log}")
        exe_scalar = workspace / "bazel-bin" / root.name / "app/coulomb_io"
        exe_o3 = workspace / "bazel-bin" / root.name / "app/coulomb_io.o3"
        data_scalar = exe_scalar.read_bytes()
        data_o3 = exe_o3.read_bytes()
        require(exe_scalar.with_suffix(".verdict").read_bytes() == data_scalar,
                "Scalar verdict/published ELF mismatch")
        require(Path(str(exe_o3) + ".verdict").read_bytes() == data_o3,
                "O3 verdict/published ELF mismatch")
        theorem_scalar = sha256_file(exe_scalar.with_suffix(".theorem"))
        theorem_o3 = sha256_file(Path(str(exe_o3) + ".theorem"))
        elf_scalar_hash = digest(data_scalar)
        elf_o3_hash = digest(data_o3)
        rows = list(actions(trace.read_text("utf-8")))
        chain = selected(
            rows, root.name, compiler, theorem_scalar, elf_scalar_hash, theorem_o3, elf_o3_hash
        )
        save_json(out / "actions.selected.json", chain)
        trace_sha = sha256_file(trace)
        trace.unlink()
        rep_scalar = replay.check(exe_scalar, elf_scalar_hash)
        rep_o3 = replay.check(exe_o3, elf_o3_hash)
        require(rep_scalar["transcript_sha256"] == rep_o3["transcript_sha256"],
                "Dual-profile O3 ELF transcript diverged from scalar ELF")
        require(rep_scalar["corpus_output_sha256"] == rep_o3["corpus_output_sha256"],
                "Dual-profile O3 ELF corpus output diverged from scalar ELF")
        result.update(
            elf_sha256=elf_scalar_hash,
            elf_bytes=len(data_scalar),
            entry=elf_entry(data_scalar),
            theorem_sha256=theorem_scalar,
            execution_log_sha256=trace_sha,
            replay=rep_scalar,
            dual_profile_byte_identical_replay=True,
            o3={
                "target": APP_O3_TARGET,
                "proved": True,
                "fallback": False,
                "o3": True,
                "whole_program": True,
                "elf_sha256": elf_o3_hash,
                "elf_bytes": len(data_o3),
                "entry": elf_entry(data_o3),
                "theorem_sha256": theorem_o3,
                "replay": rep_o3,
            },
        )
        if run_bench:
            bench = replay.benchmark(exe_scalar, executable_o3=exe_o3)
            save_json(out / "benchmark.json", bench)
            result["benchmark_sha256"] = sha256_file(out / "benchmark.json")
        out_scalar = out / "coulomb_io.elf"
        out_o3 = out / "coulomb_io_o3.elf"
        out_scalar.write_bytes(data_scalar)
        out_o3.write_bytes(data_o3)
        out_scalar.chmod(0o644)
        out_o3.chmod(0o644)
        return result


def collect(checkout: Path, out: Path, run_bench: bool = False):
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(replay.has_avx2(), "Rattle-compiled x86-64 ELF requires a CPU with AVX2/BMI1/BMI2 (x86-64-v3)")
    checkout = checkout.resolve(strict=True)
    workspace = checkout / "rattle"
    require(git(checkout, "rev-parse", "HEAD") == PIN, f"Expected anthropics/rattle at {PIN}")
    require(not git(checkout, "status", "--porcelain", "--untracked-files=no"),
            "Use a clean upstream Rattle checkout with no tracked edits")
    files = sources()
    compiler = workspace / "build/rattle"
    tool = sha256_file(compiler)
    out = out.resolve()
    require(not out.is_relative_to(checkout), "Keep evidence outside the Rattle checkout")
    out.mkdir(mode=0o755, parents=True, exist_ok=False)
    version = subprocess.check_output(
        [*BAZEL, "version", "--gnu_format"], cwd=workspace, text=True
    ).strip()
    require(version == "bazel 9.3.1", f"Unexpected Bazel version: {version!r}")
    report = {
        "event": "local_coulomb_io_dual_program_check",
        "rattle": PIN,
        "bazel": version,
        "compiler_sha256": tool,
        "flags": FLAGS,
        "platform": platform.release(),
        "machine": platform.machine(),
        "inputs_sha256": {k: digest(v) for k, v in files.items()},
        "drivers_sha256": {
            name: sha256_file(PACKAGE / name)
            for name in ("verify_coulomb_io.py", "replay_coulomb_io.py")
        },
    }
    for case in ("positive", *CONTROLS):
        report[case] = build(
            checkout, workspace, files, out, case, tool,
            run_bench=(run_bench and case == "positive"),
        )
    require(sha256_file(compiler) == tool and files == sources(),
            "Compiler or source files changed during verification")
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    save_json(out / "receipt.json", report)
    print("Stage 3 coulomb_io dual-profile verdicts, replay, and 8 controls passed.", out)


class _ControlArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def main(argv=None):
    parser = _ControlArgumentParser(description=__doc__)
    parser.add_argument("checkout", nargs="?", type=Path, help="Bootstrapped Rattle repository root")
    parser.add_argument("--output", type=Path, help="New evidence directory outside Rattle")
    parser.add_argument("--benchmark", action="store_true", help="Also run Throughput + Peak RSS benchmark")
    parser.add_argument("--python-only", action="store_true",
                        help="Run only pin checks, anti-cheating audit, and exact Fraction corpus oracle")
    args = parser.parse_args(argv)

    if args.python_only:
        if args.checkout is not None or args.output is not None or args.benchmark:
            parser.error("--python-only cannot be combined with checkout, --output, or --benchmark")
        print(json.dumps(python_only_audit(), indent=2, sort_keys=True))
        return 0

    if args.checkout is None or args.output is None:
        parser.error("Provide both checkout path and --output directory, or pass --python-only")

    try:
        collect(args.checkout, args.output, run_bench=args.benchmark)
    except subprocess.CalledProcessError as error:
        print(f"coulomb_io build failed: {error}", file=sys.stderr)
        return error.returncode if error.returncode else 1
    except (OSError, ValueError) as error:
        print(f"coulomb_io verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
