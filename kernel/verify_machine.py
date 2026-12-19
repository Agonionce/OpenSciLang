"""Collect checked-program evidence on x86-64 Linux from a trusted checkout."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

if __package__:
    from . import negative_control as control, verify
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import negative_control as control
    import verify


PROGRAM = {
    "machine/BUILD.bazel": "00bc40c808374beedba0cc96e9f8014ed184e97f361c36d470cc30151ca21aa7",
    "machine/proofs/Guarantee.antt": "39bd73b691753624dc60d686e34bbda6a2b1825debaf7d9d94719c3ba2a8c715",
    "machine/proofs/Lib.antt": "0ef31ea4829acb7035e2bb943404ab76da1a66b84647cd95f09038aaac286183",
    "machine/src/main.rt": "91d8a22a87616d36a29c04586de0ff034a9bcbdf8e14cd3f38d929a095f22823",
}
CONTROLS = {
    "call": ("machine/src/main.rt", "circuit(2, 3, 4)", "circuit(2, 3, 3)"),
    "claim": ("machine/proofs/Guarantee.antt", "status ≡ 14", "status ≡ 15"),
}
EXPECTED = {
    "call": ("error: `main` has goals", "goal returns, line 7", "result ≡ 14",
             "i = 2, r1 = 3, r2 = 3"),
    "claim": ("machine/proofs/Guarantee.antt:22:9", "claim = refl",
              "`15` (expected)", "`14` (found)"),
}
BAZEL = ["bazel", "--ignore_all_rc_files"]
FLAGS = ["--@rules_rust//rust/toolchain/channel=nightly", "--define=checked=off",
         "--incompatible_strict_action_env", "--sandbox_default_allow_network=false",
         "--jobs=6"]


def require(value, why):
    if not value:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    files = control.snapshot()
    del files["verify.py"]
    for name, expected in PROGRAM.items():
        path = verify.KERNEL / name
        require(path.resolve(strict=True) == path, f"Linked source {name}")
        files[name] = path.read_bytes()
        require(digest(files[name]) == expected, f"Changed source {name}")
    return files


def replace_one(files, path, before, after):
    a, b = before.encode(), after.encode()
    require(files[path].count(a) == 1, f"Unexpected anchor in {path}")
    return {**files, path: files[path].replace(a, b)}


def actions(raw):
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(raw):
        if raw[pos].isspace():
            pos += 1
            continue
        row, pos = decoder.raw_decode(raw, pos)
        yield row


def action_chain(rows, package, elf_hash):
    lib = f"//{package}:openscilang"
    app = f"//{package}/machine:circuit14"
    chain = []
    for label, kind in [(lib, "RattleTheorem"), (lib, "RattleTyping"),
                        (app, "RattleTheorem"), (app, "RattleVerdict"), (app, "RattlePublish")]:
        found = [r for r in rows if r.get("targetLabel") == label and r["mnemonic"] == kind]
        require(len(found) == 1, f"Expected one {label} {kind}")
        row = found[0]
        require(row["exitCode"] == 0 and row["cacheHit"] is False, f"Missing fresh {kind}")
        if kind == "RattleVerdict":
            args = row["commandArgs"]
            require(args[1] == "verdict" and "--no-fallback" in args, "Wrong verdict options")
            for item in ("/core.theorem", f"/{package}/openscilang.typing",
                         f"/{package}/machine/circuit14.theorem"):
                require(any(a.endswith(item) for a in args), f"Missing verdict input {item}")
        links = {"RattleVerdict": [("actualOutputs", ".verdict")],
                 "RattlePublish": [("inputs", ".verdict"), ("actualOutputs", "")]}
        for field, tail in links.get(kind, []):
            matches = [x["digest"] for x in row[field]
                       if x["path"].endswith(f"/{package}/machine/circuit14{tail}")]
            require(len(matches) == 1 and matches[0]["hashFunctionName"] == "SHA-256"
                    and matches[0]["hash"] == elf_hash, f"Wrong {kind} {field}")
        chain.append({"target": label, "action": kind, "exit": row["exitCode"],
                      "cache_hit": row["cacheHit"], "runner": row["runner"]})
    return chain


def elf_entry(data):
    require(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01", "Expected ELF64 LE")
    require(struct.unpack_from("<HH", data, 16) == (3, 62), "Expected x86-64 ET_DYN")
    entry, offset = struct.unpack_from("<QQ", data, 24)
    size, count = struct.unpack_from("<HH", data, 54)
    require(size == 56 and count > 0 and offset + count * size <= len(data), "Bad headers")
    executable = False
    for index in range(count):
        kind, flags, pos, addr, _, length = struct.unpack_from(
            "<IIQQQQ", data, offset + index * size)
        require(kind != 3, "Unexpected PT_INTERP")
        if kind == 1 and flags & 1 and addr <= entry < addr + length:
            executable = pos + length <= len(data)
    require(executable, "Entry outside executable load segment")
    return hex(entry)


def check_rejection(case, rc, text, package):
    require(rc == 1 and f"Checking the theorem of //{package}/machine:circuit14 failed" in text
            and all(part in text for part in EXPECTED[case]), f"Wrong rejection for {case}")


def build(workspace, out, files, case):
    with TemporaryDirectory(dir=workspace, prefix="osc_") as temp:
        root = Path(temp)
        staged = replace_one(files, "machine/BUILD.bazel", "//openscilang_kernel:",
                             f"//{root.name}:")
        if case in CONTROLS:
            staged = replace_one(staged, *CONTROLS[case])
        for name, data in staged.items():
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
        trace = out / "actions.json"
        log = out / f"{case}.log"
        cmd = [*BAZEL, "build", *FLAGS]
        if case == "positive":
            cmd.append(f"--execution_log_json_file={trace}")
        cmd.append(f"//{root.name}/machine:circuit14")
        with log.open("xb") as sink:
            run = subprocess.run(cmd, cwd=workspace, stdout=sink, stderr=subprocess.STDOUT)
        result = {"package": root.name, "bazel_exit": run.returncode,
                  "log_sha256": verify.sha256(log),
                  "staged_sha256": {k: digest(v) for k, v in staged.items() if k.startswith("machine/")}}
        if case in CONTROLS:
            check_rejection(case, run.returncode, log.read_text(), root.name)
            result["matched"] = EXPECTED[case]
            return result
        require(run.returncode == 0, f"Build failed, see {log}")
        exe = workspace / "bazel-bin" / root.name / "machine" / "circuit14"
        data = exe.read_bytes()
        require(exe.with_suffix(".verdict").read_bytes() == data, "Verdict mismatch")
        rows = list(actions(trace.read_text()))
        chain = action_chain(rows, root.name, digest(data))
        entry = elf_entry(data)
        # Retain an inert copy. Execute the checked output in the trusted workspace.
        (out / "circuit14.elf").write_bytes(data)
        proc = subprocess.run([exe], cwd=workspace, input=b"", capture_output=True,
                              timeout=10, env={})
        require(proc.returncode == 14 and not proc.stdout and not proc.stderr, "Unexpected run")
        require(exe.read_bytes() == data, "Executable changed")
        result.update(actions=chain, execution_log_sha256=verify.sha256(trace),
                      theorem_sha256=verify.sha256(exe.with_suffix(".theorem")),
                      elf_sha256=digest(data), elf_bytes=len(data), entry=entry,
                      exit_status=proc.returncode, stdout_bytes=0, stderr_bytes=0)
        return result


def collect(checkout, out):
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    checkout = checkout.resolve(strict=True)
    workspace = checkout / "rattle"
    require(verify.git(checkout, "rev-parse", "HEAD") == verify.PIN, "Wrong Rattle commit")
    require(not verify.git(checkout, "status", "--porcelain", "--untracked-files=no"),
            "Tracked Rattle edits")
    compiler = workspace / "build/rattle"
    tool = verify.sha256(compiler)
    files = sources()
    out = out.resolve()
    out.mkdir(mode=0o700)
    version = subprocess.check_output([*BAZEL, "version", "--gnu_format"], cwd=workspace,
                                      text=True).strip()
    require(version == "bazel 9.3.1", "Unexpected Bazel version")
    report = {"event": "local_circuit14_program_check", "rattle": verify.PIN, "bazel": version,
              "compiler_sha256": tool, "driver_sha256": verify.sha256(Path(__file__)),
              "inputs_sha256": {k: digest(v) for k, v in files.items()},
              "flags": FLAGS, "platform": platform.release(), "machine": platform.machine()}
    for case in ("positive", *CONTROLS):
        report[case] = build(workspace, out, files, case)
    require(verify.sha256(compiler) == tool, "Compiler changed during check")
    report["finished_utc"] = datetime.now(timezone.utc).isoformat()
    (out / "receipt.json").write_text(json.dumps(report, indent=2, sort_keys=True,
                                                 ensure_ascii=False) + "\n")
    print("Local fixed circuit example and two rejection checks passed.", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New evidence directory")
    args = parser.parse_args()
    collect(args.checkout, args.output)
