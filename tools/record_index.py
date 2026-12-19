"""Refresh the public, path-only fallback for GitHub API outages."""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RECORD = re.compile(r"contributions/[a-z0-9][a-z0-9_-]{0,79}/[a-z0-9][a-z0-9-]{0,63}\.json")


def main():
    listing = subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", "HEAD", "--", "contributions/"], cwd=ROOT
    )
    paths = []
    for item in listing.decode("utf-8").split("\0"):
        if not item.startswith(("100644 blob ", "100755 blob ")):
            continue
        path = item.split("\t", 1)[1]
        if RECORD.fullmatch(path):
            paths.append(path)
    if not paths:
        raise SystemExit("No tracked records found")
    (ROOT / "record-index.json").write_text(
        json.dumps(sorted(paths), indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Indexed {len(paths)} records from HEAD")


if __name__ == "__main__":
    main()
