"""Collect paired circuit builds for review. Never certify a failed build."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp


KERNEL = Path(__file__).resolve().parent
UPSTREAM = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
BASELINE = "4a5de7821f07e80e93ef281d03ebe2722ab236f7"
# Refuse changes to the verifier, build rule, specifications or implementation.
PINNED = {
    "BUILD.bazel": "cacc0576dc42609d4d76a9a02c4e761f85eef669614897f3f90fac7b928a7855",
    "src/lib.rt": "846fc29b8534a4889ab7d8784dfd9b2135a921cc5dfcf7e20dbb2b03f808d4a8",
    "specs/Lib.antt": "805708ce5b9df086a9c15ea424ecbcecf0d92f73de6eb08c56776dfce9683c58",
    "proofs/Lib.antt": "74d5b277964d0a149ae8aaff3fe1f137af3eabb88125f25586f8f5fbaccb36e8",
    "verify.py": "220965deebb7707afccc963d96c448e83e51738f8ac9ed52b604000d01d6a640",
}
BEFORE = b"voltage(i, series(r1, r2))"
AFTER = b"voltage(i, series(r1, r1))"


def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def snapshot():
    files = {}
    for name, expected in PINNED.items():
        path = KERNEL / name
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Refusing symlink in {name}")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Input changed since {BASELINE}: {name}")
        files[name] = data
    if files["src/lib.rt"].count(BEFORE) != 1:
        raise ValueError("Expected one circuit call")
    return files


def build(root, out, label, files):
    compiler = root / "rattle/build/rattle"
    before = digest(compiler)
    stdout, stderr = out / f"{label}.stdout", out / f"{label}.stderr"
    with TemporaryDirectory(prefix="osc_control_") as directory:
        stage = Path(directory)
        for name, data in files.items():
            (stage / name).parent.mkdir(exist_ok=True)
            (stage / name).write_bytes(data)
        with stdout.open("xb") as receipt, stderr.open("xb") as log:
            result = subprocess.run(
                [sys.executable, "-I", "verify.py", str(root)],
                cwd=stage, stdout=receipt, stderr=log,
            )
        unchanged = all((stage / k).read_bytes() == v for k, v in files.items())
    return {
        "exit_code": result.returncode,
        "compiler_sha256": before,
        "unchanged": unchanged and compiler.is_file() and digest(compiler) == before,
        "inputs_sha256": {k: hashlib.sha256(v).hexdigest() for k, v in files.items()
                          if k != "verify.py"},
        "logs_sha256": {p.name: digest(p) for p in (stdout, stderr)},
    }


def matches_receipt(path, run):
    try:
        receipt = json.loads(path.read_bytes())
    except ValueError:
        return False
    return (isinstance(receipt, dict)
            and receipt.get("event") == "local_library_build_passed"
            and receipt.get("rattle") == UPSTREAM
            and isinstance(receipt.get("bazel"), str) and bool(receipt["bazel"].strip())
            and receipt.get("compiler_sha256") == run["compiler_sha256"]
            and receipt.get("inputs_sha256") == run["inputs_sha256"])


def experiment(root, out, report):
    files = snapshot()
    positive = report["positive"] = build(root, out, "positive", files)
    if (positive["exit_code"] != 0 or not positive["unchanged"]
            or not matches_receipt(out / "positive.stdout", positive)):
        return "baseline_inconclusive"

    files["src/lib.rt"] = files["src/lib.rt"].replace(BEFORE, AFTER)
    (out / "mutant.rt").write_bytes(files["src/lib.rt"])
    negative = report["negative"] = build(root, out, "negative", files)
    if (not negative["unchanged"]
            or negative["compiler_sha256"] != positive["compiler_sha256"]):
        return "inputs_or_compiler_changed"
    if negative["exit_code"] == 0:
        return "unexpected_mutant_success"
    # Even a genuine nonzero Bazel exit could be a download or syntax failure.
    return "review_required"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Bootstrapped Rattle repository root")
    parser.add_argument("--output", type=Path, help="New evidence directory outside Rattle")
    args = parser.parse_args()
    root = args.checkout.resolve(strict=True)
    out = (args.output or KERNEL.parent / ".runs").resolve()
    if out.is_relative_to(root):
        parser.error("Keep evidence outside the Rattle checkout")
    if args.output:
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
    else:
        out.mkdir(mode=0o700, exist_ok=True)
        out = Path(mkdtemp(prefix="negative-", dir=out))
    report = {
        "baseline": BASELINE, "rattle": UPSTREAM, "verifier_sha256": PINNED["verify.py"],
        "runner_sha256": digest(Path(__file__)),
        "reference_example": {"inputs": [2, 3, 4], "expected_V": 14, "mutant_V": 12},
    }
    try:
        report["status"] = experiment(root, out, report)
    except (OSError, ValueError) as error:
        report.update(status="setup_error", error=str(error))
    path = out / "report.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(report["status"], path)
    return 2 if report["status"] == "review_required" else 1


if __name__ == "__main__":
    sys.exit(main())
