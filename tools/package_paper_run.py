"""Build the offline L5 runner and verify both public three-paper reviews."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "casebook"
PILOT = BOOK / "pilot"
ARXIV = BOOK / "arxiv"
IDS = ["ref-06b1e978e6c8", "ref-bcfed489d60c", "ref-c79db889c7b4"]


def build(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    files = {"__main__.py": BOOK / "run.py", "LICENSE": ROOT / "LICENSE"}
    for name in ("sources-en.jsonl", "sources-zh.jsonl", "review-template.html"):
        files[name] = BOOK / name
    for name in ("tasks-en.jsonl", "tasks-zh.jsonl"):
        files[name] = ROOT / "prompts" / "discovery" / name
    for name in ("paper-en.txt", "paper-zh.txt"):
        files[name] = ROOT / "prompts" / name
    with ZipFile(path, "w") as archive:
        for name, source in files.items():
            archive.writestr(ZipInfo(name), source.read_text(encoding="utf-8"), compress_type=ZIP_DEFLATED)


def replay(runner, example=PILOT):
    """Run the public first answers through the same commands as a new user."""
    with TemporaryDirectory() as temp:
        work = Path(temp)
        run, output = work / "study", work / "out"
        cmd = [sys.executable, "-I", str(runner.resolve())]
        selection = ["--papers", "02", "03", "04"] if example == ARXIV else ["--ids", *IDS]
        subprocess.run([*cmd, "prepare", run, *selection, "--model", "replay of archived answers",
                        "--tools", "no model call", "--budget", "one saved response per source"],
                       cwd=work, stdout=subprocess.PIPE, check=True)
        subprocess.run([*cmd, "review", run, output, "--jsonl", example / "first-answers.jsonl"],
                       cwd=work, stdout=subprocess.PIPE, check=True)
        return {name: (output / name).read_text(encoding="utf-8") for name in ("review.html", "summary.json")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pyz", type=Path, default=ROOT / "dist" / "openscilang-papers.pyz")
    parser.add_argument("--refresh", action="store_true", help="update the published examples")
    args = parser.parse_args()
    build(args.pyz)
    for example in (PILOT, ARXIV):
        for name, text in replay(args.pyz, example).items():
            path = example / name
            if args.refresh:
                path.write_text(text, encoding="utf-8", newline="\n")
            elif path.read_text(encoding="utf-8") != text:
                raise SystemExit(f"{path} changed. Inspect before running with --refresh")
    print(args.pyz)
