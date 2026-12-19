"""Build the standalone, source-readable OpenSciLang zipapp with Python 3.11+."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILES = ["LICENSE", "openscilang/__init__.py", "openscilang/__main__.py",
         "openscilang/cli.py", "openscilang/problems.py",
         "openscilang/audit.py", "openscilang/sources.py", "openscilang/reconstruction.py",
         "openscilang/three.py", "openscilang/precision_recall.py"]


def build(target):
    """Normalize line endings and ZIP metadata across Windows and Linux."""
    with ZipFile(target, "x") as out:
        for name in [*FILES, "__main__.py"]:
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            text = ("from openscilang.cli import main\nraise SystemExit(main())\n"
                    if name == "__main__.py" else (ROOT / name).read_text(encoding="utf-8"))
            out.writestr(info, text.encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", type=Path, default=Path("openscilang.pyz"))
    args = parser.parse_args()
    if args.target.suffix != ".pyz":
        parser.error("Choose a new .pyz file")
    try:
        build(args.target)
    except FileExistsError:
        parser.error("Output already exists. Choose a new filename")
    print(args.target)
