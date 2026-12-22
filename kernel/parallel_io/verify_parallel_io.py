#!/usr/bin/env python3
"""Verify Stage 3 dual-profile `parallel_io` & `parallel_io.o3` against a local Rattle checkout
(Featured Task #20, `parallel-model`) or run offline source-pin, zero-axiom, and exact
`fractions.Fraction` corpus checks with `--python-only`.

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
    from . import replay_parallel_io as replay
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import replay_parallel_io as replay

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
    "core/BUILD.bazel": "653e366c81c982baf8d348a737021107958a0510a0c09850d511f28636538ae7",
    "core/src/lib.rt": "f33af64ce10a8552d0ab6e7d52bb614da25f7ee6239336a27e521ce24cf081a6",
    "core/specs/Lib.antt": "cc3d3a0a37b8e93e34458f8beb352675b25b1234765bd470b9a90a767425d641",
    "core/proofs/Lib.antt": "35767f5c1b5b67f96f606544858d83f6808c1260c4f2e2445c3f5ef2aa757704",
    "app/BUILD.bazel": "48bc436f5d585beb0e8b287f3c621f90a94367706c0effcb70faa05191abadad",
    "app/src/main.rt": "fa776772f5751d8206a7d88746c628c8d9b5f01bba2aeb6bd2abe2a255fd41ad",
    "app/specs/Lib.antt": "e916c1eed51b9ffba8311f29b36b2fc0b4a28945c33f5005439d0f1a25fc7d0f",
    "app/proofs/Lib.antt": "4df74c98459b34845b9c68dcb05580284bff67f4903c74359e4a6bad9ddd6a55",
    "app/proofs/Invariants.antt": "eb3d17b262ab728e6ab272bfcee9e54f962774ef314f2ad62b31b7522e639e45",
    "app/proofs/Events.antt": "cac47c3f307d40c069da97a47550334e80a60ddcbbbc6851d87e63b4916b8dfb",
    "app/proofs/Guarantee.antt": "860333e500480519270503166c1da5dd5d6f9b91a7edc98f2ae04982f8d8e74a",
}

CONTROLS = {
    "allow_double_short_0_0": (
        "core/src/lib.rt",
        "    r1 > 0 || r2 > 0",
        "    r1 >= 0 || r2 > 0",
    ),
    "wrong_int_closed_floor_only": (
        "core/src/lib.rt",
        "        q * s == p",
        "        q * s <= p",
    ),
    "relax_floor_zero_le": (
        "core/src/lib.rt",
        "        p < s",
        "        p <= s",
    ),
    "wrong_sharp4_factor_2": (
        "core/src/lib.rt",
        "        4u64 * p == s * s",
        "        2u64 * p == s * s",
    ),
    "drop_lead_zero_check": (
        "core/src/lib.rt",
        "    is_parallel_defined(r1, r2) && lead_r == 0u16",
        "    is_parallel_defined(r1, r2)",
    ),
    "narrow_u32_power_overflow": (
        "core/src/lib.rt",
        "        let i_sq: u64 = (current as u64) * (current as u64);\n        i_sq * p",
        "        let i_sq: u32 = (current as u32) * (current as u32);\n        (i_sq * (p as u32)) as u64",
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
    "allow_double_short_0_0": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:11:1",
        "goal returns, line 14",
        "is_parallel_defined-returns",
        "at `known.args.r1` = `0`, `known.args.r2` = `0`",
    ),
    "wrong_int_closed_floor_only": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:38:1",
        "goal returns, line 48",
        "is_parallel_int_closed-returns",
    ),
    "relax_floor_zero_le": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:55:1",
        "goal returns, line 64",
        "is_floor_collapses_to_zero-returns",
    ),
    "wrong_sharp4_factor_2": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:71:1",
        "goal returns, line 80",
        "is_series_parallel_sharp4-returns",
    ),
    "drop_lead_zero_check": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:86:1",
        "goal returns, line 89",
        "is_equal_voltage_lead_valid-returns",
        "at `known.args.lead_r` = `1`",
    ),
    "narrow_u32_power_overflow": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:185:1",
        "goal overflow_mul-result, line 191",
        "p_num_u64-overflow_mul-result",
    ),
    "swap_endian": (
        "Checking the theorem of //{pkg}/core:openscilang_parallel_core failed",
        "error executing RattleTheorem command",
        "core/src/lib.rt:199:1",
        "goal returns, line 202",
        "decode_u16_le-returns",
        "at `known.args.b0` = `1`, `known.args.b1` = `0`",
    ),
    "status_truncated": (
        "Checking the theorem of //{pkg}/app:parallel_io failed",
        "error executing RattleTheorem command",
        "app/proofs/Lib.antt:361:37",
        "result-Result-make-Ok",
        "IsDone",
    ),
    "claim": (
        "Checking the theorem of //{pkg}/app:parallel_io failed",
        "error executing RattleTheorem command",
        "app/proofs/Guarantee.antt:24:9",
        "claim = refl",
        "one has `true` (expected) and the other has `false` (found)",
    ),
}

LIB_TARGET = "core:openscilang_parallel_core"
APP_TARGET = "app:parallel_io"
APP_O3_TARGET = "app:parallel_io.o3"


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
        require(digest(data) == expected, f"parallel_io source changed from pinned digest: {name}")
        files[name] = data
    return files


def replace_one(files: dict[str, bytes], path: str, before: str, after: str) -> dict[str, bytes]:
    a, b = before.encode("utf-8"), after.encode("utf-8")
    require(files[path].count(a) == 1, f"Expected unique anchor in {path}")
    return {**files, path: files[path].replace(a, b, 1)}


def stage(files: dict[str, bytes], package: str, case: str) -> dict[str, bytes]:
    old = b"//openscilang_parallel_core:"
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
    library = pkg + "/core/openscilang_parallel_core"
    prog = pkg + "/app/parallel_io"
    prog_o3 = pkg + "/app/parallel_io.o3"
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
                args[:6] == [prefix + "rattle", "verdict", "--crate-name", "parallel_io",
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
    require("parallel_flags_spec" in app_spec_code,
            "app/specs/Lib.antt must delegate flags to native.Rat parallel_flags_spec")
    require("4 * (r1 * r2)" not in core_spec_code,
            "Anti-cheating violation: core/specs/Lib.antt must state AM-HM directly on harmonic_eq_rat")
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
    ws = replay.check_witnesses(None)
    corpus = replay.build_corpus()
    return {
        "rattle_build_executed": False,
        "pinned_sources": len(files),
        "controls_checked": list(CONTROLS.keys()),
        "witness_output_sha256": ws["witness_output_sha256"],
        "corpus_frames": corpus["frames"],
        "corpus_counts": corpus["counts"],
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
    with TemporaryDirectory(prefix=f"osc_parallel_io_{tag}_", dir=workspace) as work:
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
        exe_scalar = workspace / "bazel-bin" / root.name / "app/parallel_io"
        exe_o3 = workspace / "bazel-bin" / root.name / "app/parallel_io.o3"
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
        out_scalar = out / "parallel_io.elf"
        out_o3 = out / "parallel_io_o3.elf"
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
        "event": "local_parallel_io_dual_program_check",
        "rattle": PIN,
        "bazel": version,
        "compiler_sha256": tool,
        "flags": FLAGS,
        "platform": platform.release(),
        "machine": platform.machine(),
        "inputs_sha256": {k: digest(v) for k, v in files.items()},
        "drivers_sha256": {
            name: sha256_file(PACKAGE / name)
            for name in ("verify_parallel_io.py", "replay_parallel_io.py")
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
                        help="Verify pinned sources, anti-cheating specs, and exact Fraction oracle offline")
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
        print(f"parallel_io verification failed: {exc}", file=sys.stderr)
        return 1
    print(f"Stage 3 parallel_io dual-profile verdicts, replay, and 9 controls passed. {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
