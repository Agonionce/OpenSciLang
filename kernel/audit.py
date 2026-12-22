"""Check local, pinned build evidence without running a supplied compiler."""
import argparse
import json
from pathlib import Path
import re

if __package__:
    from . import negative_control as control
    from . import verify
else:
    import negative_control as control
    import verify


EVIDENCE = ("environment.txt", "bootstrap.log", "bootstrap.sha256", "verify.log")
BINARIES = ("build/stage4/rattle", "build/stage5/rattle", "build/rattle")
BAZEL = "bazel 9.3.1"
BAZELISK = re.compile(
    r"Bazelisk v[0-9]+\.[0-9]+(?:\.[0-9]+)?(?:-[0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*)?"
)


def valid_bazel(value):
    if not isinstance(value, str):
        return False
    if value == BAZEL:
        return True
    lines = value.split("\n")
    return len(lines) == 2 and bool(BAZELISK.fullmatch(lines[0])) and lines[1] == BAZEL


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(fields):
    obj = {}
    for key, value in fields:
        require(key not in obj, f"Repeated field: {key}")
        obj[key] = value
    return obj


def inputs():
    files = control.snapshot()
    require(verify.PIN == control.UPSTREAM, "Upstream pins disagree")
    require(set(verify.FILES) == set(files) - {"verify.py"}, "Input lists disagree")
    return {name: control.PINNED[name] for name in verify.FILES}


def regular(path):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size,
            f"Missing, empty or linked file: {path.name}")
    return path


def audit(receipt, compiler):
    require(regular(receipt).stat().st_size <= 65536, "Oversized receipt")
    data = json.loads(receipt.read_text("utf-8"), object_pairs_hook=unique)
    require(isinstance(data, dict), "Expected JSON object")
    require(data.get("event") == "local_library_build_passed", "Unexpected event")
    require(data.get("rattle") == control.UPSTREAM, "Unexpected Rattle revision")
    require(valid_bazel(data.get("bazel")), "Unexpected Bazel version")
    require(data.get("inputs_sha256") == inputs(), "Wrong kernel inputs")
    digest = control.digest(regular(compiler))
    require(data.get("compiler_sha256") == digest, "Compiler hash mismatch")
    basic = {"event", "rattle", "bazel", "inputs_sha256", "compiler_sha256"}
    if set(data) == basic:
        return "Input and compiler digests match. No bootstrap evidence checked."

    require(data.get("openscilang") == control.BASELINE, "Unexpected OpenSciLang revision")
    run = data.get("run")
    require(isinstance(run, str) and re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run), "Invalid run ID")
    if receipt.name == "receipt.json" and receipt.absolute().parent.name == run:
        prefix = ""
    else:
        require(receipt.name == run+"-receipt.json", "Receipt name does not match run")
        prefix = run+"-"
    paths = {name: regular(receipt.parent/(prefix+name)) for name in EVIDENCE}
    expected = {name: control.digest(path) for name, path in paths.items()}
    require(data.get("evidence") == expected, "Incomplete evidence or hash mismatch")
    require(paths["bootstrap.sha256"].stat().st_size <= 4096, "Oversized stage summary")
    stages = paths["bootstrap.sha256"].read_text("utf-8").splitlines()
    require(stages == [digest+"  "+name for name in BINARIES], "Stage hashes disagree")
    require(paths["environment.txt"].stat().st_size <= 65536, "Oversized environment")
    env = paths["environment.txt"].read_text("utf-8").splitlines()
    require(env[:2] == ["Rattle "+control.UPSTREAM, "OpenSciLang "+control.BASELINE]
            and BAZEL in env and any(line.startswith(control.PINNED["verify.py"]+"  ")
                                      and line.endswith("/kernel/verify.py") for line in env),
            "Environment does not match pinned inputs")
    return "Pinned inputs, compiler, stage summary and logs match. Inspect warnings and reproduce independently."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--inputs-only", action="store_true")
    mode.add_argument("--receipt", type=Path)
    parser.add_argument("--compiler", type=Path)
    args = parser.parse_args()
    if bool(args.compiler) != bool(args.receipt):
        parser.error("Supply --receipt and --compiler together")
    try:
        if args.inputs_only:
            inputs()
            print("Five pinned files match. No Rattle build or proof executed.")
        else:
            print(audit(args.receipt, args.compiler))
    except (ValueError, OSError, RecursionError) as exc:
        parser.exit(1, f"Inconclusive evidence: {exc}\n")


if __name__ == "__main__":
    main()
