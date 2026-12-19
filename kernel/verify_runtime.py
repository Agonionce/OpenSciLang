"""Build and check the one-frame Rattle circuit in an isolated, trusted Linux checkout."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import negative_control as control, replay_runtime as replay, verify, verify_machine as vm
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import negative_control as control
    import replay_runtime as replay
    import verify
    import verify_machine as vm


PROGRAM = {
    "runtime/BUILD.bazel": "9590bf74d27125930c94adcb06b9c121c8ccc174c04f670377e632100ee62393",
    "runtime/proofs/Guarantee.antt": "c1451cc56220fb3fe2747687cec0888ecc9710793ab1a4aff739c2644a50c055",
    "runtime/proofs/Lib.antt": "0cccd0146645a0a747bc356d8661ef1be1f6dfc20d37ef5fc805e4d23d28b9b5",
    "runtime/specs/Lib.antt": "9596bf950116f96a3763a023e2972ada07d7178725e8556436639b8e2886a06b",
    "runtime/src/main.rt": "e4b396da86358a3c85f142fa4e0da88f93c5cd221fa5bfe38512b6f3daedca35"
}
CONTROLS = {
    "call": ("runtime/src/main.rt", "frame[1], frame[2]", "frame[1], frame[1]"),
    "endian": ("runtime/src/main.rt", "volts.to_le_bytes()", "volts.to_be_bytes()"),
    "status": ("runtime/src/main.rt", "return 1,", "return 0,"),
}
FAILED = {
    "call": ("error: `response` has goals", "goal returns, line 11", "result ≡ specs.reply",
             "r1 = element-frame-2.value, r2 = element-frame-2.value"),
    "endian": ("error: `response` has goals", "goal returns, line 11", "result ≡ specs.reply",
               "specs.bits.big_endian", "result = to_be_bytes.result"),
    "status": ("runtime/proofs/Lib.antt:48:", "expected type `◌≡◌ {A = ℕ} 0 1`",
               "this has type `◌≡◌ {A = ℕ} 0 0`"),
}
TARGET = "runtime:circuit_io"


def sources():
    files = control.snapshot()
    del files["verify.py"]
    for name, expected in PROGRAM.items():
        path = verify.KERNEL / name
        vm.require(path.resolve(strict=True) == path, f"Linked source {name}")
        files[name] = path.read_bytes()
        vm.require(vm.digest(files[name]) == expected, f"Changed source {name}")
    return files


def stage(files, package, case):
    result = vm.replace_one(files, "runtime/BUILD.bazel", "//openscilang_kernel:", f"//{package}:")
    return result if case == "positive" else vm.replace_one(result, *CONTROLS[case])


def check_failure(pkg, case, code, log):
    vm.require(code == 1 and f"Checking the theorem of //{pkg}/{TARGET} failed" in log
               and all(marker in log for marker in FAILED[case]), f"Wrong rejection for {case}")


def selected(rows, pkg, compiler, theorem, elf):
    """Follow digests between the five project actions. Other dependencies can be cached."""
    lib, app = f"//{pkg}:openscilang", f"//{pkg}/{TARGET}"
    prefix = "bazel-out/k8-fastbuild/bin/"
    core = "library/core/core.theorem"
    library, program = pkg + "/openscilang", pkg + "/runtime/circuit_io"
    chain = [
        (lib, "RattleTheorem", ["rattle"], library + ".theorem"),
        (lib, "RattleTyping", ["rattle", library + ".theorem"], library + ".typing"),
        (app, "RattleTheorem", ["rattle"], program + ".theorem"),
        (app, "RattleVerdict", ["rattle", core, library + ".typing", program + ".theorem"],
         program + ".verdict"),
        (app, "RattlePublish", [program + ".verdict"], program),
    ]
    seen = {"rattle": compiler, program + ".theorem": theorem, program + ".verdict": elf,
            program: elf}
    kept = []
    for label, action, inputs, out in chain:
        candidates = [r for r in rows if r.get("targetLabel") == label and r.get("mnemonic") == action]
        vm.require(len(candidates) == 1, f"Expected one {label} {action}")
        row = candidates[0]
        vm.require(row["exitCode"] == 0 and row["cacheHit"] is False, f"Missing fresh {action}")
        item = {k: row[k] for k in ("targetLabel", "mnemonic", "exitCode", "cacheHit", "runner")}
        for key, names in (("inputs", inputs), ("actualOutputs", [out])):
            item[key] = []
            for name in names:
                matches = [x for x in row[key] if x["path"] == prefix + name]
                vm.require(len(matches) == 1, f"Missing {action} {name}")
                d = matches[0]["digest"]
                vm.require(d["hashFunctionName"] == "SHA-256" and len(d["hash"]) == 64
                           and seen.setdefault(name, d["hash"]) == d["hash"], f"Broken link {name}")
                item[key].append({"path": prefix + name, "digest": d})
        if action == "RattleVerdict":
            args = row["commandArgs"]
            vm.require(args[:6] == [prefix + "rattle", "verdict", "--crate-name", "circuit_io",
                                   "--output", prefix + out]
                       and [x for x in args if "fallback" in x] == ["--no-fallback"]
                       and "--checked-logic" in args and "--" not in args
                       and all(prefix + x in args for x in inputs), "Unexpected verdict command")
            item["commandArgs"] = args
        kept.append(item)
    return kept


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8", newline="\n")


def build(workspace, files, out, case, compiler):
    with TemporaryDirectory(dir=workspace, prefix="osc_io_") as temp:
        root = Path(temp)
        staged = stage(files, root.name, case)
        for key, data in staged.items():
            path = root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        log, trace = out / f"{case}.log", out / "actions.json"
        cmd = [*vm.BAZEL, "build", *vm.FLAGS]
        if case == "positive":
            cmd.append(f"--execution_log_json_file={trace}")
        cmd.append(f"//{root.name}/{TARGET}")
        with log.open("xb") as sink:
            rc = subprocess.run(cmd, cwd=workspace, stdout=sink, stderr=subprocess.STDOUT).returncode
        result = {"package": root.name, "bazel_exit": rc, "log_sha256": verify.sha256(log),
                  "staged_sha256": {k: vm.digest(v) for k, v in staged.items()}}
        vm.require(all((root / k).read_bytes() == v for k, v in staged.items()), "Inputs changed")
        if case != "positive":
            check_failure(root.name, case, rc, log.read_text("utf-8"))
            return result
        vm.require(rc == 0, f"Failed build, see {log}")
        exe = workspace / "bazel-bin" / root.name / "runtime/circuit_io"
        data = exe.read_bytes()
        vm.require(exe.with_suffix(".verdict").read_bytes() == data, "Verdict mismatch")
        theorem = verify.sha256(exe.with_suffix(".theorem"))
        rows = list(vm.actions(trace.read_text("utf-8")))
        chain = selected(rows, root.name, compiler, theorem, vm.digest(data))
        save(out / "actions.selected.json", chain)
        result.update(elf_sha256=vm.digest(data), elf_bytes=len(data), entry=vm.elf_entry(data),
                      theorem_sha256=theorem, execution_log_sha256=verify.sha256(trace),
                      examples=replay.check(exe, vm.digest(data)))
        (out / "circuit_io.elf").write_bytes(data)
        return result


def collect(checkout, out):
    vm.require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    checkout = checkout.resolve(strict=True)
    workspace = checkout / "rattle"
    vm.require(verify.git(checkout, "rev-parse", "HEAD") == verify.PIN, "Wrong Rattle commit")
    vm.require(not verify.git(checkout, "status", "--porcelain", "--untracked-files=no"),
               "Tracked Rattle edits")
    files = sources()
    compiler = workspace / "build/rattle"
    tool = verify.sha256(compiler)
    out = out.resolve()
    out.mkdir(mode=0o700)
    version = subprocess.check_output([*vm.BAZEL, "version", "--gnu_format"], cwd=workspace,
                                      text=True).strip()
    vm.require(version == "bazel 9.3.1", "Unexpected Bazel version")
    report = {"event": "local_circuit_io_program_check", "rattle": verify.PIN, "bazel": version,
              "compiler_sha256": tool, "flags": vm.FLAGS, "platform": platform.release(),
              "machine": platform.machine(), "inputs_sha256": {k: vm.digest(v) for k, v in files.items()},
              "drivers_sha256": {name: verify.sha256(verify.KERNEL / name) for name in
                                 ("verify_runtime.py", "replay_runtime.py", "verify_machine.py",
                                  "verify.py", "negative_control.py")}}
    for case in ("positive", *CONTROLS):
        report[case] = build(workspace, files, out, case, tool)
    vm.require(verify.sha256(compiler) == tool and files == sources(), "Compiler or inputs changed")
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    save(out / "receipt.json", report)
    print("Runtime circuit verdict, executable examples and three controls passed.", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    collect(args.checkout, args.output)
