"""Build, verdict-verify, replay, and run 5 negative controls for Stage 3C snell_io.

Executes inside an isolated, clean, bootstrapped anthropics/rattle@3237c149 checkout
without touching the five pinned DC-circuit files in kernel/ or any existing
kernel/science/ target. All checks use explicit runtime validation immune to
`python3 -O`. CLI errors exit with code 64 (EX_USAGE).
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
    from . import replay_snell_io as replay
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import replay_snell_io as replay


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
    "core/BUILD.bazel": "6ca8bcae67d155d42c67a086302015ba154793769a9921d3fab2571d06a0d1ef",
    "core/src/lib.rt": "48936f1a3a46fa79a7ef2886d12c0c222841dbf9e1aad0d1739d0f374594c700",
    "core/specs/Lib.antt": "59b546d41b64ffe0f0aa3347016194a1fa1e693288a38a41d3d70b730f867614",
    "core/proofs/Lib.antt": "30e90d283af59b1555d158b345831597ac5d8e1e8cb8bc9b36843ae4b985e267",
    "app/BUILD.bazel": "38236777642c8383253b11782f119c7ffd3047bceae79e840241e763feee81e3",
    "app/src/main.rt": "2b7b4539048d3a7f43c0c29dc8ac09eb8ff65b1494ebeca7ff710e0a68f47065",
    "app/specs/Lib.antt": "47d2ed6428adf4c6d7083cf938685515d64dff53e326a3a8b88581d1b4befbc0",
    "app/proofs/Lib.antt": "0b9b15dd610b8f50ccb6fe98861abe696956710e2d6f5465e91e061dd065e835",
    "app/proofs/Invariants.antt": "ebcb59884116d5c44c3fae4cc47dbed30aa5617fdd4da61aef729e93f5969e70",
    "app/proofs/Events.antt": "6df57bd8c9e5b7582a223d4c2be63a2ede400c1324bec7919bebdaf7fc0db5a2",
    "app/proofs/Guarantee.antt": "3775f528e658ee6b9984f02282ed3af98c8b313b914e88bb26b51442bef3c5b5",
}

CONTROLS = {
    "allow_tir_as_transmit": (
        "core/src/lib.rt",
        "optical_moment(n1, h1) <= optical_moment(n2, radius)",
        "true",
    ),
    "swap_indices_refract": (
        "core/src/lib.rt",
        "Some((optical_moment(n1, h1), n2))",
        "Some((optical_moment(n2, h1), n2))",
    ),
    "swap_endian": (
        "app/src/main.rt",
        "                dst[pos + 1] = lo as u8;\n                dst[pos + 2] = hi as u8;",
        "                dst[pos + 1] = hi as u8;\n                dst[pos + 2] = lo as u8;",
    ),
    "status_truncated": (
        "app/src/main.rt",
        "            } else {\n                return Err(1);\n            }",
        "            } else {\n                return Ok(());\n            }",
    ),
    "claim": (
        "app/proofs/Guarantee.antt",
        "may_panic = false;",
        "may_panic = true;",
    ),
}

FAILED = {
    "allow_tir_as_transmit": (
        "Checking the theorem of //{pkg}/core:openscilang_snell_core failed",
        "error executing RattleTheorem command",
        "error: `snell_transmits` has goals",
        "goal returns, line 33",
        "goal returns-clause-rat_sine, line 33",
        "goal returns-clause-cleared, line 33",
    ),
    "swap_indices_refract": (
        "Checking the theorem of //{pkg}/core:openscilang_snell_core failed",
        "error executing RattleTheorem command",
        "error: `snell_refract_exact` has goals",
        "goal returns, line 71",
        "ExactRefractedPair",
    ),
    "swap_endian": (
        "Checking the theorem of //{pkg}/app:snell_io failed",
        "error executing RattleTheorem command",
        "{pkg}/app/proofs/Lib.antt:94:",
        "{pkg}/app/proofs/Lib.antt:95:",
        "grind",
    ),
    "status_truncated": (
        "Checking the theorem of //{pkg}/app:snell_io failed",
        "error executing RattleTheorem command",
        "{pkg}/app/proofs/Lib.antt:253:",
        "IsDone",
        "Truncated",
    ),
    "claim": (
        "Checking the theorem of //{pkg}/app:snell_io failed",
        "error executing RattleTheorem command",
        "{pkg}/app/proofs/Guarantee.antt:25:",
        "claim = refl",
        "may_panic = true",
    ),
}

LIB_TARGET = "core:openscilang_snell_core"
APP_TARGET = "app:snell_io"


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
        require(digest(data) == expected, f"Stage 3C source changed from pinned digest: {name}")
        files[name] = data
    return files


def replace_one(files: dict[str, bytes], path: str, before: str, after: str) -> dict[str, bytes]:
    a, b = before.encode("utf-8"), after.encode("utf-8")
    require(files[path].count(a) == 1, f"Expected unique anchor in {path}")
    return {**files, path: files[path].replace(a, b, 1)}


def stage(files: dict[str, bytes], package: str, case: str) -> dict[str, bytes]:
    result = replace_one(
        files, "app/BUILD.bazel", "//openscilang_snell_core:", f"//{package}/core:"
    )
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


def selected(rows, pkg: str, compiler: str, theorem: str, elf: str):
    """Verify and extract the five fresh project actions from Bazel's execution log."""
    lib, app = f"//{pkg}/{LIB_TARGET}", f"//{pkg}/{APP_TARGET}"
    prefix = "bazel-out/k8-fastbuild/bin/"
    core = "library/core/core.theorem"
    library = pkg + "/core/openscilang_snell_core"
    program = pkg + "/app/snell_io"
    chain = [
        (lib, "RattleTheorem", ["rattle"], library + ".theorem"),
        (lib, "RattleTyping", ["rattle", library + ".theorem"], library + ".typing"),
        (app, "RattleTheorem", ["rattle"], program + ".theorem"),
        (app, "RattleVerdict", ["rattle", core, library + ".typing", program + ".theorem"],
         program + ".verdict"),
        (app, "RattlePublish", [program + ".verdict"], program),
    ]
    seen = {
        "rattle": compiler,
        program + ".theorem": theorem,
        program + ".verdict": elf,
        program: elf,
    }
    kept = []
    for label, action, inputs, out in chain:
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
                args[:6] == [prefix + "rattle", "verdict", "--crate-name", "snell_io",
                             "--output", prefix + out]
                and [x for x in args if "fallback" in x] == ["--no-fallback"]
                and "--checked-logic" in args and "--" not in args
                and all(prefix + x in args for x in inputs),
                "Unexpected RattleVerdict command arguments",
            )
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
    # Anti-cheating static audit: app/specs/Lib.antt tests refraction directly in native.Rat
    # without mentioning SnellTransmitsNat or cleared-denominator n1 * h1 <= n2 * r.
    app_spec_code = "\n".join(
        line.split("--", 1)[0] for line in files["app/specs/Lib.antt"].decode("utf-8").splitlines()
    )
    require("SnellTransmitsNat" not in app_spec_code, "Cleared-denominator SnellTransmitsNat leaked into app specs")
    require("rat_leb (sin_incident" in app_spec_code and "rat_leb (sin_refracted" in app_spec_code,
            "app/specs/Lib.antt missing native.Rat sine checks")
    core_spec_code = "\n".join(
        line.split("--", 1)[0] for line in files["core/specs/Lib.antt"].decode("utf-8").splitlines()
    )
    require("sin_refracted n1 n2 h1 radius ≤ℚ 𝟙" in core_spec_code,
            "core/specs/Lib.antt missing native.Rat refraction specification")
    for rel in (
        "core/specs/Lib.antt", "core/proofs/Lib.antt",
        "app/specs/Lib.antt", "app/proofs/Lib.antt",
        "app/proofs/Invariants.antt", "app/proofs/Events.antt",
        "app/proofs/Guarantee.antt",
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
        "corpus_transmitted": corpus["transmitted"],
        "corpus_tir": corpus["tir"],
        "corpus_invalid": corpus["invalid"],
        "corpus_input_sha256": corpus["inp_sha256"],
        "corpus_output_sha256": corpus["out_sha256"],
    }


def build(workspace: Path, files: dict[str, bytes], out: Path, case: str, compiler: str,
          run_bench: bool = False):
    with TemporaryDirectory(dir=workspace, prefix="osc_snell_io_") as temp:
        root = Path(temp)
        staged = stage(files, root.name, case)
        for key, data in staged.items():
            path = root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        log = out / f"{case}.log"
        trace = out / "actions.json"
        cmd = [*BAZEL, "build", *FLAGS]
        if case == "positive":
            cmd.append(f"--execution_log_json_file={trace}")
        cmd.append(f"//{root.name}/{APP_TARGET}")
        with log.open("xb") as sink:
            rc = subprocess.run(cmd, cwd=workspace, stdout=sink, stderr=subprocess.STDOUT).returncode
        result = {
            "package": root.name,
            "bazel_exit": rc,
            "log_sha256": sha256_file(log),
            "staged_sha256": {k: digest(v) for k, v in staged.items()},
        }
        require(all((root / k).read_bytes() == v for k, v in staged.items()),
                "Staged inputs modified during build")
        if case != "positive":
            check_failure(root.name, case, rc, log.read_text("utf-8"))
            return result
        require(rc == 0, f"Positive build failed (rc={rc}), see {log}")
        exe = workspace / "bazel-bin" / root.name / "app/snell_io"
        data = exe.read_bytes()
        require(exe.with_suffix(".verdict").read_bytes() == data, "Verdict/published ELF mismatch")
        theorem = sha256_file(exe.with_suffix(".theorem"))
        rows = list(actions(trace.read_text("utf-8")))
        chain = selected(rows, root.name, compiler, theorem, digest(data))
        save_json(out / "actions.selected.json", chain)
        elf_hash = digest(data)
        result.update(
            elf_sha256=elf_hash,
            elf_bytes=len(data),
            entry=elf_entry(data),
            theorem_sha256=theorem,
            execution_log_sha256=sha256_file(trace),
            replay=replay.check(exe, elf_hash),
        )
        if run_bench:
            bench = replay.benchmark(exe, elf_hash)
            save_json(out / "benchmark.json", bench)
            result["benchmark_sha256"] = sha256_file(out / "benchmark.json")
        # Retain an inert non-executable copy.
        (out / "snell_io.elf").write_bytes(data)
        return result


def collect(checkout: Path, out: Path, run_bench: bool = False):
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(replay.has_avx2(), "Rattle-compiled x86-64 ELF requires a CPU with AVX2 support")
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
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    version = subprocess.check_output(
        [*BAZEL, "version", "--gnu_format"], cwd=workspace, text=True
    ).strip()
    require(version == "bazel 9.3.1", f"Unexpected Bazel version: {version!r}")
    report = {
        "event": "local_snell_io_program_check",
        "rattle": PIN,
        "bazel": version,
        "compiler_sha256": tool,
        "flags": FLAGS,
        "platform": platform.release(),
        "machine": platform.machine(),
        "inputs_sha256": {k: digest(v) for k, v in files.items()},
        "drivers_sha256": {
            name: sha256_file(PACKAGE / name)
            for name in ("verify_snell_io.py", "replay_snell_io.py")
        },
    }
    for case in ("positive", *CONTROLS):
        report[case] = build(workspace, files, out, case, tool, run_bench=(run_bench and case == "positive"))
    require(sha256_file(compiler) == tool and files == sources(),
            "Compiler or source files changed during verification")
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    save_json(out / "receipt.json", report)
    print("Stage 3C snell_io verdict, exhaustive 4D/reversibility replay, and five controls passed.", out)


class _ControlArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def main(argv=None):
    parser = _ControlArgumentParser(description=__doc__)
    parser.add_argument("checkout", nargs="?", type=Path, help="Bootstrapped Rattle repository root")
    parser.add_argument("--output", type=Path, help="New evidence directory outside Rattle")
    parser.add_argument("--benchmark", action="store_true", help="Also run throughput benchmark")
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
        print(f"snell_io build failed: {error}", file=sys.stderr)
        return error.returncode if error.returncode else 1
    except (OSError, ValueError) as error:
        print(f"snell_io verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
