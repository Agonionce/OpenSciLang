#!/usr/bin/env python3
"""Verify Stage 3 dual-profile `newton_io` & `newton_io.o3` against a local Rattle checkout
(Featured Task #8, `newton-source`) or run offline source-pin, zero-axiom, and exact
arbitrary-precision integer corpus checks with `--python-only`.

Zero bare `assert` statements; identical output under `python3 -B -I` and `python3 -B -I -O`.
"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import secrets
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

try:
    from . import replay_newton_io as replay
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import replay_newton_io as replay

EXIT_USAGE = 64

PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
BAZEL = ["bazel"]
FLAGS = [
    "--define=checked=off",
    "--incompatible_strict_action_env",
    "--sandbox_default_allow_network=false",
]
PACKAGE = Path(__file__).resolve().parent

SOURCES = {
    "core/BUILD.bazel": "c5bd7d9b9a9d42e34131e6cb3e57e4dcd6cc107d45e57578edb961c72968cb9c",
    "core/src/lib.rt": "429f041f58a8a0654a3cb695eb99add959d4b7eaa790859a562067abedfedda1",
    "core/specs/Lib.antt": "c33aaeca58bd8e9a2cdb5c0ecffce754eee0d2cf9201febfcb9cfa96f2a673b8",
    "core/proofs/Lib.antt": "c8b6b44163e4b5a2bc2d53285c547278d4ab9491ba972d30f925fb14bbc6d2e5",
    "app/BUILD.bazel": "9cb50d2345b9a5f0e252b4b1ac2387ea0673426796b7a2400cab5dd00ebbf6b7",
    "app/src/main.rt": "220b3d4bc90ffa7802eadcf5f411bb70768d88b7ee9ec48122dd7f19c37e880e",
    "app/specs/Lib.antt": "d89e122e035dea2ce33b99657169de123cc1d97c58b7ad3938ec4390e2dac15d",
    "app/proofs/Lib.antt": "30af892febcb1da32566a0778d50f6b4854e4ac611de6dcf48e5d313837c4741",
    "app/proofs/Invariants.antt": "5b706ce854aaf2aec5390d923e4987b6292004ec4937244c69e536b16ebcf5c1",
    "app/proofs/Events.antt": "5f031708d554cdb9179f3f85813c93b45ce6c40199a391f4a8b70da0aa1e890e",
    "app/proofs/Guarantee.antt": "0b27a3b9c4f610c2949c38764fd389ef9cfd9b25a36979c4eebd409292cffc90",
}

CONTROLS = {
    "allow_nonpos_duration": (
        "core/src/lib.rt",
        "    t > 0",
        "    t >= 0",
    ),
    "drop_cross_term_cosines": (
        "core/src/lib.rt",
        "    norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)",
        "    norm_sq(vx, vy) + norm_sq(wx, wy)",
    ),
    "swap_sum_diff_sign": (
        "core/src/lib.rt",
        "    norm_sq(vx, vy) + norm_sq(wx, wy) - 2 * dot_product(vx, vy, wx, wy)",
        "    norm_sq(vx, vy) + norm_sq(wx, wy) + 2 * dot_product(vx, vy, wx, wy)",
    ),
    "i32_overflow_narrow": (
        "core/src/lib.rt",
        "    let x64 = x as i64;\n    let y64 = y as i64;\n    x64 * x64 + y64 * y64",
        "    let x32 = x as i32;\n    let y32 = y as i32;\n    (x32 * x32 + y32 * y32) as i64",
    ),
    "wrong_initial_rest_drop_uy": (
        "core/src/lib.rt",
        "    valid_duration(t) && ux == 0 && uy == 0",
        "    valid_duration(t) && ux == 0",
    ),
    "wrong_scalar_gap_drop_obtuse": (
        "core/src/lib.rt",
        "    valid_duration(t) && (cross_product(vx, vy, wx, wy) != 0 || dot_product(vx, vy, wx, wy) < 0)",
        "    valid_duration(t) && cross_product(vx, vy, wx, wy) != 0",
    ),
    "swap_endian": (
        "core/src/lib.rt",
        "    (b0 as u16) + 256 * (b1 as u16)",
        "    (b1 as u16) + 256 * (b0 as u16)",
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
    "allow_nonpos_duration": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:90:1",
        "goal returns, line 96",
        "valid_duration",
    ),
    "drop_cross_term_cosines": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:72:1",
        "goal returns, line 75",
        "resultant_norm_sq",
    ),
    "swap_sum_diff_sign": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:82:1",
        "goal returns, line 85",
        "diff_norm_sq",
    ),
    "i32_overflow_narrow": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:36:1",
        "goal overflow_add-result, line 41",
        "InRange (int_sort i32)",
        "norm_sq",
    ),
    "wrong_initial_rest_drop_uy": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:161:1",
        "goal returns, line 167",
        "is_initial_rest",
        "at `known.args.uy` = `RattleIntegers.Integer.pos 1`",
    ),
    "wrong_scalar_gap_drop_obtuse": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:174:1",
        "goal returns, line 180",
        "strict_scalar_add_gap",
    ),
    "swap_endian": (
        "Checking the theorem of //{pkg}/core:openscilang_newton_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:267:1",
        "goal returns, line 270",
        "decode_u16_le",
        "at `known.args.b0` = `1`, `known.args.b1` = `0`",
    ),
    "status_truncated": (
        "Checking the theorem of //{pkg}/app:newton_io failed",
        "error executing RattleTheorem command",
        "app/proofs/Lib.antt:353:37",
        "result-Result-make-Ok",
        "IsDone",
    ),
    "claim": (
        "Checking the theorem of //{pkg}/app:newton_io failed",
        "error executing RattleTheorem command",
        "app/proofs/Guarantee.antt:25:9",
        "claim = refl",
        "one has `true` (expected) and the other has `false` (found)",
    ),
}

LIB_TARGET = "core:openscilang_newton_core"
APP_TARGET = "app:newton_io"
APP_O3_TARGET = "app:newton_io.o3"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, f"Duplicate JSON key: {key!r}")
        out[key] = value
    return out


def sources() -> dict[str, bytes]:
    files = {}
    for name, expected in SOURCES.items():
        path = PACKAGE / name
        require(not path.is_symlink() and path.resolve(strict=True) == path,
                f"Refusing symlink in {name}")
        data = path.read_bytes()
        require(digest(data) == expected, f"newton_io source changed from pinned digest: {name}")
        files[name] = data
    return files


def replace_one(files: dict[str, bytes], path: str, before: str, after: str) -> dict[str, bytes]:
    a, b = before.encode("utf-8"), after.encode("utf-8")
    require(files[path].count(a) == 1, f"Expected unique anchor in {path}")
    return {**files, path: files[path].replace(a, b, 1)}


def stage(files: dict[str, bytes], package: str, case: str) -> dict[str, bytes]:
    old = b"//openscilang_newton_core:"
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
    require(size >= 56 and offset + size * count <= len(data), "Truncated program headers")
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
    library = pkg + "/core/openscilang_newton_core"
    prog = pkg + "/app/newton_io"
    prog_o3 = pkg + "/app/newton_io.o3"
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
                args[:6] == [prefix + "rattle", "verdict", "--crate-name", "newton_io",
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
    require("newton_flags_spec" in app_spec_code,
            "app/specs/Lib.antt must delegate flags to signed-Z newton_flags_spec")
    require("pos 2 *ℤ dot" not in core_spec_code,
            "Anti-cheating violation: core/specs/Lib.antt must not pre-expand 2 * dot")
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
        require(token in core_spec_code, f"core/specs/Lib.antt missing {token}")
    for rel in (
        "core/specs/Lib.antt", "core/proofs/Lib.antt",
        "app/specs/Lib.antt", "app/proofs/Lib.antt", "app/proofs/Invariants.antt",
        "app/proofs/Events.antt", "app/proofs/Guarantee.antt",
    ):
        code = "\n".join(
            line.split("--", 1)[0] for line in files[rel].decode("utf-8").splitlines()
        )
        require(re.search(r"\b(axiom|postulate)\b", code) is None and "Prim.Axiom" not in code,
                f"Axiom found in {rel}")
    for case in ("positive", *CONTROLS):
        stage(files, "dry_run_pkg", case)
    corpus = replay.build_corpus()
    return {
        "rattle_build_executed": False,
        "pinned_sources": len(files),
        "controls_checked": list(CONTROLS.keys()),
        "corpus_frames": corpus["frames"],
        "corpus_counts": corpus["counts"],
        "initial_rest_grid_cases": corpus["initial_rest_grid_cases"],
        "initial_rest_grid_rest_cases": corpus["initial_rest_grid_rest_cases"],
        "corpus_input_sha256": corpus["corpus_input_sha256"],
        "corpus_output_sha256": corpus["corpus_output_sha256"],
    }


def git(checkout: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(checkout), *args], text=True).strip()


def sanitize_log(text: str, checkout: Path) -> str:
    text = text.replace(str(checkout), "<RATTLE_CHECKOUT>")
    text = text.replace(str(checkout.parent), "<WORKSPACE_ROOT>")
    text = text.replace(str(Path.home()), "<HOME>")
    return text


def run_case(
    checkout: Path, workspace: Path, compiler: str, files: dict[str, bytes],
    out: Path, case: str, tag: str, run_bench: bool = False,
):
    with TemporaryDirectory(prefix=f"osc_newton_io_{tag}_", dir=workspace) as work:
        root = Path(work)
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
        exe_scalar = workspace / "bazel-bin" / root.name / "app/newton_io"
        exe_o3 = workspace / "bazel-bin" / root.name / "app/newton_io.o3"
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
        out_scalar = out / "newton_io.elf"
        out_o3 = out / "newton_io_o3.elf"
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
        "event": "local_newton_io_dual_program_check",
        "rattle": PIN,
        "bazel": version,
        "compiler_sha256": tool,
        "flags": FLAGS,
        "platform": platform.release(),
        "machine": platform.machine(),
        "inputs_sha256": {k: digest(v) for k, v in files.items()},
        "drivers_sha256": {
            name: sha256_file(PACKAGE / name)
            for name in ("verify_newton_io.py", "replay_newton_io.py")
        },
    }
    nonce = secrets.token_hex(3)
    for idx, case in enumerate(("positive", *CONTROLS)):
        report[case] = run_case(
            checkout, workspace, tool, files, out, case, f"{nonce}_{idx}",
            run_bench=(run_bench and case == "positive"),
        )
    save_json(out / "receipt.json", report)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rattle", nargs="?", type=Path, help="Local anthropics/rattle checkout")
    parser.add_argument("--output", type=Path, help="Directory to write fresh dual-profile evidence")
    parser.add_argument("--python-only", action="store_true",
                        help="Verify pinned sources, anti-cheating specs, and exact integer oracle offline")
    parser.add_argument("--benchmark", action="store_true",
                        help="Also run Throughput + Peak RSS benchmarks during full verification")
    args = parser.parse_args(argv)

    if args.python_only:
        if args.rattle is not None or args.output is not None or args.benchmark:
            print("Usage error: --python-only cannot be combined with rattle path, --output, or --benchmark",
                  file=sys.stderr)
            raise SystemExit(EXIT_USAGE)
        print(json.dumps(python_only_audit(), ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    if args.rattle is None or args.output is None:
        print("Usage error: pass either --python-only or `<rattle_checkout> --output <dir>`",
              file=sys.stderr)
        raise SystemExit(EXIT_USAGE)

    try:
        collect(args.rattle, args.output, run_bench=args.benchmark)
    except Exception as exc:
        print(f"newton_io verification failed: {exc}", file=sys.stderr)
        return 1
    print(f"Stage 3 newton_io dual-profile verdicts, replay, and 9 controls passed. {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
