"""Build the Stage 1 velocity library inside an isolated, bootstrapped Rattle checkout."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory

PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
PACKAGE = Path(__file__).resolve().parent
TARGET = "openscilang_velocity"
FILES = ("BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt")


def sha256(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def verify(root):
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise SystemExit("Rattle needs x86-64 Linux with AVX2. No build attempted.")
    root = root.resolve(strict=True)
    workspace = root / "rattle"
    compiler = workspace / "build" / "rattle"
    if git(root, "rev-parse", "HEAD") != PIN:
        raise SystemExit(f"Expected anthropics/rattle at {PIN}.")
    if git(root, "status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("Use a clean upstream checkout with no tracked edits.")
    if not compiler.is_file() or not os.access(compiler, os.X_OK):
        raise SystemExit("Missing compiler. Follow kernel/README.md to bootstrap first.")

    # Stage the Stage 1 velocity package inside a temporary Bazel package in
    # upstream's workspace so upstream's toolchain and logic check it cleanly
    # without leaving tracked edits.
    with TemporaryDirectory(dir=workspace, prefix="openscilang_velocity_") as directory:
        stage = Path(directory)
        for name in FILES:
            path = PACKAGE / name
            if path.is_symlink() or path.resolve(strict=True) != path:
                raise SystemExit(f"Refusing symlink in {name}.")
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_bytes(path.read_bytes())
        inputs = {name: sha256(stage / name) for name in FILES}
        tool = sha256(compiler)
        bazel = ["bazel", "--ignore_all_rc_files"]
        version = subprocess.check_output(
            [*bazel, "version", "--gnu_format"], cwd=workspace, text=True
        ).strip()
        subprocess.run(
            [*bazel, "build", "--@rules_rust//rust/toolchain/channel=nightly",
             "--incompatible_strict_action_env", "--sandbox_default_allow_network=false",
             f"//{stage.name}:{TARGET}"],
            cwd=workspace, check=True,
        )
        print(json.dumps({"event": "local_velocity_library_build_passed", "rattle": PIN,
                          "target": TARGET, "compiler_sha256": tool, "bazel": version,
                          "inputs_sha256": inputs}, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="Root of the anthropics/rattle repository")
    try:
        verify(parser.parse_args(argv).checkout)
    except subprocess.CalledProcessError as error:
        print(f"Velocity kernel build failed: {error}", file=sys.stderr)
        sys.exit(error.returncode if error.returncode else 1)
    except OSError as error:
        sys.exit(f"Velocity kernel build failed: {error}")


if __name__ == "__main__":
    main()
