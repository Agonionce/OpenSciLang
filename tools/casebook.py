"""Build the fixed casebook edition and two source-only inputs. Standard library only."""
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "casebook"
REPO = "https://github.com/Ephemeral6/OpenSciLang"
SITE = "https://ephemeral6.github.io/OpenSciLang/"
REV = "4fa1d15483de1f87835064f65a3fb8f47d6ee095"


def read():
    rows = [json.loads(s) for s in (BOOK / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    sources, paths = {}, set()
    for row in rows:
        key = row["record"]
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}/[a-z0-9][a-z0-9-]{0,63}", key) or key in paths:
            raise ValueError(key)
        paths.add(key)
        if not re.fullmatch("[a-z0-9_-]+", row["source"]):
            raise ValueError(row["source"])
        url = urlsplit(row["url"])
        if url.scheme != "https" or not url.hostname or url.username:
            raise ValueError(row["url"])
        source = {k: row[k] for k in ("title", "year", "url")}
        if sources.setdefault(row["source"], source) != source:
            raise ValueError("Conflicting source metadata for " + key)
    return rows, sources


def prompts(sources, lang):
    instructions = json.loads((BOOK / "instructions.json").read_text(encoding="utf-8"))[lang]
    # Use only the source fields. Do not include the curators' questions,
    # the task family, record paths, findings or even a count of submissions.
    for ref, item in sorted(sources.items()):
        citation = "{title} ({year})\n{url}".format(**item)
        yield {"id": ref, "input": citation + "\n\n" + instructions}


def index(rows):
    yield "# Casebook 01 · 投稿索引"
    yield ""
    yield (f"[Browse in English]({SITE}casebook.html?lang=en) · "
           f"[中文版]({SITE}zh/casebook.html) · [Method and files](METHOD.md)")
    yield ""
    yield ("Each question is an editorial guide to a submission. Select a source to begin an independent audit. "
           "The linked records are public reports, subject to correction.")
    yield ""
    yield "问题由编辑整理，点击来源可独立复核。投稿反映提交者的判断，尚可修正。"
    yield ""
    yield "| Question · 复核问题 | Source · 来源 | Submission · 投稿 |"
    yield "| --- | --- | --- |"
    for r in rows:
        permalink = SITE + "casebook.html?lang=en#record=" + r["record"]
        zh = SITE + "zh/casebook.html#record=" + r["record"]
        submission = REPO + "/blob/" + REV + "/contributions/" + r["record"] + ".json"
        who = f'[{r["submitted_by"]} #{r["pr"]}]({REPO}/pull/{r["pr"]})' if r["pr"] else "Initial example"
        if r["via"]:
            who += f' via [#{r["via"]}]({REPO}/pull/{r["via"]})'
        yield (f'| [{r["en"]}]({permalink})<br>[{r["zh"]}]({zh}) '
               f'| [{r["title"]} ({r["year"]})]({r["url"]}) '
               f'| {who}<br>[{r["kind"]}]({submission}) |')


def generated():
    rows, sources = read()
    yield "README.md", "\n".join(index(rows)) + "\n"
    for lang in ("en", "zh"):
        lines = (json.dumps(p, ensure_ascii=False) for p in prompts(sources, lang))
        yield "sources-" + lang + ".jsonl", "\n".join(lines) + "\n"


def build(package):
    files = dict(generated())
    for name in ("records.jsonl", "instructions.json", "METHOD.md"):
        files[name] = (BOOK / name).read_text(encoding="utf-8")
    files["LICENSE"] = (ROOT / "LICENSE").read_text(encoding="utf-8")
    with ZipFile(package, "w") as output:
        for name, text in sorted(files.items()):
            entry = ZipInfo(name)
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, text.encode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--zip", type=Path)
    args = parser.parse_args()
    if args.zip:
        build(args.zip)
        return
    for name, contents in generated():
        file = BOOK / name
        if args.check:
            if file.read_text(encoding="utf-8") != contents:
                raise SystemExit("Refresh with python tools/casebook.py")
        else:
            file.write_text(contents, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
