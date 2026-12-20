"""Build the CLI evaluation kit and two standalone prompts-only JSONL files."""
import argparse
import json
from pathlib import Path
import subprocess

from package_research import ROOT, write

FILES = (
    "LICENSE", "attempts.cjs", "research.cjs", "web/research/attempts.js",
    "web/research/research-core.js", "web/research/research-layer.js",
    "web/research/rules.js", "web/research/agent-data.js", "web/research/agent-check.js",
    "web/research/research-l23.js",
    "web/research/research-l4.js", "web/research/research-l5.js",
    "evals/first-answers.jsonl",
    "evals/inspect_task.py", "evals/export_inspect.py", "evals/test_inspect.py",
    "evals/inspect-guide.md", "docs/attempts.md", "docs/research.md",
    "docs/research-l23.md", "docs/research-l4.md", "docs/research-l5.md",
    "tests/research-l23.test.js", "tests/research-l4.test.js", "tests/research-l5.test.js",
)


def run(*args):
    return subprocess.check_output(["node", "attempts.cjs", *args], cwd=ROOT).decode("utf8")


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    checked = json.loads(run("check", "en", "evals/first-answers.jsonl"))
    if checked["total"] != 6 or checked["awaitingReview"] != 6:
        raise ValueError("Pilot findings changed")
    files = {name: (ROOT / name).read_text("utf-8") for name in FILES}
    files["docs/research-l23.md"] = files["docs/research-l23.md"].replace(
        "](../research.html)", "](https://ephemeral6.github.io/OpenSciLang/research.html)")
    for lang in ("en", "zh"):
        rows = run("tasks", lang)
        if len(rows.splitlines()) != 6:
            raise ValueError("Expected six tasks per language")
        name = f"openscilang-tasks-{lang}-1.0.jsonl"
        (out / name).write_bytes(rows.encode("utf8"))
        files[name] = rows
    files["README.md"] = """# OpenSciLang · First attempts / 六题首答

Run from this directory with Node 20+. The pilot contains answers and reviewer notes.
Only give the solver the input field from one task at a time.

在此目录用 Node 20 及以上版本运行。包内包含首答和评审资料。
每次只把一条题目的 input 字段交给作答者。

```sh
node attempts.cjs check en evals/first-answers.jsonl
node attempts.cjs tasks zh
```

[Protocol / 试验方法](docs/attempts.md) · [Inspect AI](evals/inspect-guide.md)
"""
    write(out / "openscilang-eval-1.0.zip", files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
