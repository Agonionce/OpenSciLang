"""Render credited, versioned reading notes. The Casebook release stays frozen."""
import argparse
from html import escape
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
from urllib.parse import quote, urlsplit

if __package__:
    from .record_index import RECORD
else:
    from record_index import RECORD

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Ephemeral6/OpenSciLang"
KINDS = {
    "replication": ("Replication", "复现"),
    "counterexample": ("Counterexample", "反例"),
    "negative-result": ("Negative result", "负结果"),
    "proposal": ("Proposal", "提案"),
}
GUIDE = ("submitted_by", "pr", "via", "en", "zh")


def read():
    data = json.loads((ROOT / "community.json").read_bytes())
    if not re.fullmatch("[0-9a-f]{40}", data["revision"]):
        raise ValueError("Invalid community revision")
    for path, row in data["records"].items():
        if not RECORD.fullmatch(path):
            raise ValueError(path)
        if not re.fullmatch("[0-9a-f]{64}", row["sha256"]) or row["kind"] not in KINDS:
            raise ValueError(path)
        user = row["submitted_by"]
        if (user is None) != (row["pr"] is None) or (row["via"] and not user):
            raise ValueError(path)
        if user is not None and not re.fullmatch("[A-Za-z0-9-]+", user):
            raise ValueError(path)
        for n in (row["pr"], row["via"]):
            if n is not None and (type(n) is not int or n < 1):
                raise ValueError(path)
        url = urlsplit(row["url"])
        if url.scheme != "https" or not url.hostname or url.username or not row["title"].strip():
            raise ValueError(path)
        for lang in ("en", "zh"):
            if not row[lang].strip() or "\n" in row[lang]:
                raise ValueError(f"Missing or multiline {lang} guide in {path}")
    return data


def guide(records, path, content):
    """Never attach an older synopsis to a revised submission."""
    row = records.get(path)
    if row and row["sha256"] == hashlib.sha256(content).hexdigest():
        return {key: row[key] for key in GUIDE}
    return None


def check():
    """Check all pinned files locally without relying on checkout line endings."""
    data = read()
    records, revision = data["records"], data["revision"]
    archive = subprocess.check_output([
        "git", "-c", "core.autocrlf=false", "archive", "--format=tar", revision, "--", "contributions/"
    ], cwd=ROOT)
    found = set()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as files:
        for item in files:
            if not item.isfile() or not RECORD.fullmatch(item.name):
                continue
            content = files.extractfile(item).read()
            if not guide(records, item.name, content):
                raise ValueError(f"Missing or stale community note for {item.name}")
            record = json.loads(content)
            if record["kind"] != records[item.name]["kind"] or record["task"] != item.name.split("/")[1]:
                raise ValueError(f"Incorrect kind or task for {item.name}")
            found.add(item.name)
    if found != set(records):
        raise ValueError(f"Unmatched notes at {revision}")
    print(f"{len(found)} file digests and record identities match {revision}")


def dual(en, zh):
    return f'<span data-zh="{escape(zh)}">{escape(en, quote=False)}</span>'


def card(path, row, revision):
    name, pr, via = row["submitted_by"], row["pr"], row["via"]
    kind = row["kind"]
    source = row["url"]
    record = path.removeprefix("contributions/").removesuffix(".json")
    credit = dual("Initial example", "初始示例")
    if name:
        credit = f'<a class="by" href="#by/{name}">@{name}</a>'
    links = [f'<a href="{REPO}/blob/{revision}/{path}">{dual("Original record ↗", "投稿原文 ↗")}</a>']
    if pr:
        links.append(f'<a href="{REPO}/pull/{pr}">PR #{pr} ↗</a>')
    if via:
        links.append(f'<a href="{REPO}/pull/{via}">{dual("Merged via", "经此合并")} #{via} ↗</a>')
    if source.startswith("https://doi.org/"):
        doi = quote(source.removeprefix("https://doi.org/"), safe="")
        links.append(f'<a href="./paper.html#p/{doi}">{dual("Try this paper", "独立审读这篇论文")} →</a>')
    return (
        f'        <article id="note/{record}" data-kind="{kind}" data-user="{name or ""}" '
        f'data-pr="{pr or ""}" data-via="{via or ""}">\n'
        f'          <div class="credit">{credit}{dual(*KINDS[kind])}</div>\n'
        f'          <div class="finding"><h2><a href="{escape(source)}">{escape(row["title"])} ↗</a></h2>\n'
        f'            <p>{dual(row["en"], row["zh"])}</p>\n'
        f'            <div class="trail">{" ".join(links)} '
        f'<a class="permalink" href="#note/{record}">{dual("Permalink", "固定链接")}</a></div></div>\n'
        '        </article>'
    )


def render(html):
    data = read()
    rev, records = data["revision"], data["records"]
    names = sorted({row["submitted_by"] for row in records.values() if row["submitted_by"]}, key=str.casefold)
    authors = " ".join(f'<a href="#by/{name}">@{name}</a>' for name in names)
    rows = sorted(records.items(), key=lambda pair: (-(pair[1]["pr"] or 0), pair[0]))
    cards = "\n".join(card(path, row, rev) for path, row in rows)
    count = len(rows)
    pin = f'<a href="{REPO}/tree/{rev}/contributions">{rev[:7]} ↗</a>'
    sections = {
        "snapshot": dual(f"{count} submissions", f"{count} 份投稿") + " · " + pin,
        "authors": authors,
        "cards": "\n" + cards + "\n        ",
    }
    for key, text in sections.items():
        tag = f"<!-- {key}:start -->"
        i = html.index(tag) + len(tag)
        j = html.index(f"<!-- {key}:end -->", i)
        html = html[:i] + text + html[j:]
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", required=True, action="store_true", help="verify against the pinned Git tree")
    parser.parse_args()
    check()
