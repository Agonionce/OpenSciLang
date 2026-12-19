"""Build the Python, zipapp and skill downloads in a new directory, without publishing."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile, ZipInfo

from build_app import ROOT, build
from sync_skill import SKILL, outputs

SKILL_FILES = ("SKILL.md", "agents/openai.yaml", "references/audit.md", "scripts/lab.py", "LICENSE")


def release(destination):
    for path, text in outputs():
        if path.read_text(encoding="utf-8") != text:
            raise SystemExit("Refresh the source catalog and skill with python tools/sync_skill.py")
    destination = destination.resolve()
    destination.mkdir()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    uv = [sys.executable, "-m", "uv"] if not shutil.which("uv") else ["uv"]
    with TemporaryDirectory() as tmp:
        subprocess.run([*uv, "build", "--offline", "--out-dir", tmp], check=True, cwd=ROOT,
                       env={**os.environ, "SOURCE_DATE_EPOCH": "1735689600"})
        for suffix in ("-py3-none-any.whl", ".tar.gz"):
            shutil.copyfile(Path(tmp) / ("openscilang-" + version + suffix),
                            destination / ("openscilang-" + version + suffix))
    build(destination / "openscilang.pyz")
    with ZipFile(destination / "openscilang-skill.zip", "x") as archive:
        for name in SKILL_FILES:
            info = ZipInfo("openscilang/" + name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (SKILL / name).read_text(encoding="utf-8").encode("utf-8"))
    for name in ("figure9.json", "control.json"):
        text = (ROOT / "audits/transit-metrics" / name).read_text(encoding="utf-8")
        (destination / name).write_text(text, encoding="utf-8", newline="\n")
    lines = [hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n"
             for p in sorted(destination.iterdir())]
    (destination / "SHA256SUMS.txt").write_text("".join(lines), encoding="ascii", newline="\n")
    print("".join(lines), end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    release(parser.parse_args().destination)
