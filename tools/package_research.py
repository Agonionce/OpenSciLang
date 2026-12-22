"""Build separate bilingual prompt and reviewer archives with Python and Node."""
import argparse
from pathlib import Path
import re
import subprocess
from urllib.parse import urljoin
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://ephemeral6.github.io/OpenSciLang/"
KIT = [
    "LICENSE", "research.html", "zh/research.html", "art/mark.svg",
    "research.cjs", "docs/research.md", "web/shared/site.css", "web/shared/lang.js",
    "web/research/research.css", "web/research/agent-check.js", "web/research/rules.js",
    "web/research/agent-data.js", "web/research/research-core.js",
    "web/research/research-replication.js", "web/research/research-layer.js",
    "web/research/research-field.js", "web/research/research-pairs.js",
    "web/shared/skill-setup.js", "web/research/mcp-setup.js", "web/research/research.js",
]
for group in ("l23", "l4", "l5"):
    KIT.extend([f"web/research/research-{group}.js", f"tests/research-{group}.test.js",
                f"docs/research-{group}.md"])
for task in ("tides", "sensor", "pairs"):
    KIT.extend([f"prompts/{task}-en.txt", f"prompts/{task}-zh.txt"])


def cli(*args):
    return subprocess.check_output(["node", "research.cjs", *args], cwd=ROOT).decode("utf-8")


def content(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    if name.endswith(".html"):
        # The review kit includes only the challenge desk. Keep everything else
        # reachable online without changing bundled files or the toggle.
        def link(match):
            path, sep, anchor = match[1].partition("#")
            target = urljoin(ORIGIN + name, path)
            if target.removeprefix(ORIGIN) in KIT:
                return match[0]
            if not name.startswith("zh/") and target.endswith(("/", ".html")):
                target += "?lang=en"
            return f' href="{target}{sep}{anchor}"'

        text = re.sub(r'\shref="(\.\.?/[^"]*)"', link, text)
    return text


def write(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in sorted(files.items()):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, text.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
    print(path)


def main(output):
    output.mkdir(exist_ok=True, parents=True)
    problems = {"LICENSE": content("LICENSE")}
    for row in cli("list").splitlines():
        key, level, *_ = row.split("\t")
        if not re.fullmatch(r"[a-z0-9-]+", key) or level not in {"L1", "L2", "L3", "L4", "L5"}:
            raise ValueError(row)
        for lang in ("en", "zh"):
            prompt = cli("prompt", key, lang)
            if not prompt.startswith("OpenSciLang / research-1.0 / "):
                raise ValueError("Update version and links before release")
            problems[f"{lang}/{level}-{key}.txt"] = prompt
    if len(problems) != 21:
        raise ValueError("Check expected number of prompts")
    write(output / "openscilang-prompts-1.0.zip", problems)
    write(output / "openscilang-review-1.0.zip", {name: content(name) for name in KIT})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
