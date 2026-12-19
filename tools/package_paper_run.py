"""Build the offline L5 runner or regenerate the public three-paper review."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "casebook"
PILOT = BOOK / "pilot"
IDS = ["ref-06b1e978e6c8", "ref-bcfed489d60c", "ref-c79db889c7b4"]


def build(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    files = {"__main__.py": BOOK / "run.py", "LICENSE": ROOT / "LICENSE"}
    for name in ("sources-en.jsonl", "sources-zh.jsonl", "review-template.html"):
        files[name] = BOOK / name
    with ZipFile(path, "w") as archive:
        for name, source in files.items():
            archive.writestr(ZipInfo(name), source.read_text(encoding="utf-8"), compress_type=ZIP_DEFLATED)


def replay(runner):
    """Run the public first answers through the same commands as a new user."""
    with TemporaryDirectory() as temp:
        work = Path(temp)
        run, output = work / "study", work / "out"
        cmd = [sys.executable, "-I", str(runner.resolve())]
        subprocess.run([*cmd, "prepare", run, "--ids", *IDS, "--model", "fresh Codex sessions",
                        "--tools", "primary source and optional Python", "--budget", "one response, target 550 words"],
                       cwd=work, stdout=subprocess.PIPE, check=True)
        subprocess.run([*cmd, "review", run, output, "--jsonl", PILOT / "first-answers.jsonl"],
                       cwd=work, stdout=subprocess.PIPE, check=True)
        return {name: (output / name).read_text(encoding="utf-8") for name in ("review.html", "summary.json")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pyz", type=Path, default=ROOT / "dist" / "openscilang-papers.pyz")
    parser.add_argument("--refresh", action="store_true", help="update the published example")
    args = parser.parse_args()
    build(args.pyz)
    for name, text in replay(args.pyz).items():
        if args.refresh:
            (PILOT / name).write_text(text, encoding="utf-8", newline="\n")
        elif (PILOT / name).read_text(encoding="utf-8") != text:
            raise SystemExit("Review example changed. Inspect before running with --refresh")
    print(args.pyz)
