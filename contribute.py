"""Package, read and check local contributions without executing their contents."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import swarm

ROOT = Path(__file__).resolve().parent
FIELDS = {"task", "source", "kind", "draft"}
STEM = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def check(record, task_id, tasks):
    if not isinstance(record, dict) or set(record) != FIELDS:
        raise ValueError("expected only task, source, kind and draft")
    if not isinstance(task_id, str) or task_id not in tasks or record["task"] != task_id:
        raise ValueError("unknown task or incorrect folder")
    if record["source"] != tasks[task_id]["source"]:
        raise ValueError("wrong source ID")
    if record["kind"] not in ("proposal", "counterexample", "negative-result", "replication"):
        raise ValueError("unsupported kind, proposed evidence cannot self-certify")
    content = swarm.validate(record["draft"])
    if not content["evidence"] or content["summary"].startswith("[DEMO"):
        raise ValueError("cite evidence and remove demo output")


def _load(path):
    if swarm.is_link(path) or not path.is_file() or path.stat().st_size > 131072:
        raise ValueError(f"need a regular file of at most 128 KiB: {path}")

    try:
        raw = path.read_bytes()
        return json.loads(raw.decode("utf-8"), object_pairs_hook=swarm.unique_fields), raw
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def read(path):
    return _load(path)[0]


def fenced_blocks(lines):
    """Index simple standalone fences. The labels are supplied by the author."""
    marker = None
    for number, line in enumerate(lines, 1):
        match = re.fullmatch(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if not match:
            continue
        run, info = match.groups()
        if marker is None:
            if run[0] == "`" and "`" in info:
                continue
            marker, start = run, number
            label = info.split(maxsplit=1)[0] if info.strip() else "(unlabelled)"
        elif run.startswith(marker) and not info.strip(" \t"):
            yield start, number, label
            marker = None
    if marker is not None:
        yield start, None, label


def _display(text):
    # Keep terminal controls from rewriting the line numbers or field headings.
    return "".join(ch if ch.isprintable() or ch == "\t" else ascii(ch)[1:-1] for ch in text)


def view(path, tasks, sources, blocks=False):
    """Read one local note selected from the paths used by swarm brief."""
    path = path.absolute()
    task = path.parent.name
    if path not in (ROOT / p for p in swarm.local_contributions(task)):
        raise ValueError("choose a local contributions/TASK/NAME.json file")
    record, raw = _load(path)
    check(record, task, tasks)
    draft = record["draft"]
    text = draft["artifact"].replace("\r\n", "\n").replace("\r", "\n")
    lines = text.removesuffix("\n").split("\n")
    print(f"Task {task}  |  {record['kind']}  |  {path.name}")
    print("Local SHA-256", hashlib.sha256(raw).hexdigest())
    for name, key in (("Source", record["source"]), ("Compare", tasks[task].get("compare"))):
        if key:
            print(name, key, _display(sources[key]["url"]))
    print("Untrusted text for review. No code executed or claims verified.")
    if blocks:
        print("Block  Artifact lines (including fences)  Label")
        found = list(fenced_blocks(lines))
        if not found:
            print("No fenced blocks")
        for n, (start, end, label) in enumerate(found, 1):
            print(f"{n}  {start}-{end or '?'}  {_display(label)}" + ("" if end else " (unclosed)"))
        return
    for name in ("summary", "evidence", "limitations"):
        print("\n" + name.title())
        items = draft[name] if isinstance(draft[name], list) else [draft[name]]
        for i, item in enumerate(items, 1):
            parts = item.replace("\r\n", "\n").replace("\r", "\n").split("\n")
            print(f"{i:5} | " + "\n      | ".join(map(_display, parts)))
    print("\nArtifact")
    for number, line in enumerate(lines, 1):
        print(f"{number:5} | {_display(line)}")


def export(path, name, kind, tasks):
    if not STEM.fullmatch(name):
        raise ValueError("use lowercase letters, digits and hyphens for the file stem")
    raw = read(path)
    if not isinstance(raw, dict) or raw.get("mode") != "external" or raw.get("status") != "draft":
        raise ValueError("only external drafts may be packaged")
    if not all(key in raw for key in ("task", "source", "draft")):
        raise ValueError("expected task, source and draft in external draft")
    record = {key:raw[key] for key in ("task", "source", "draft")}
    record["kind"] = kind
    check(record, record["task"], tasks)
    directory = ROOT / "contributions" / record["task"]
    if swarm.is_link(directory) or swarm.is_link(directory.parent):
        raise ValueError("unexpected symlink")
    directory.mkdir(exist_ok=True, parents=True)
    target = directory / (name + ".json")
    data = (json.dumps(record, indent=2, ensure_ascii=False) + "\n").encode()
    if len(data) > 131072:
        raise ValueError("reduce submission to 128 KiB")
    with target.open("xb") as f:
        f.write(data)
    print("Review locally before sharing:", target)


def audit(tasks, sources):
    coordinated = [t for t in tasks.values() if "collection" not in t]
    if any(type(t.get("issue")) is not int or t["issue"] < 1 for t in coordinated):
        raise ValueError("need positive GitHub issue numbers")
    featured = [t["issue"] for t in coordinated if "track" not in t]
    shared = {t["issue"] for t in coordinated if "track" in t}
    if len(set(featured)) != len(featured) or shared.intersection(featured):
        raise ValueError("featured issues must be unique and separate from atlas issues")
    for s in sources.values():
        if not (s["url"].startswith("https://") and s["locator"].strip() and s["title"].strip()):
            raise ValueError("need a source and a locator")
    # web/desk/site.js fetches each named note from the exact public task directory.
    examples = set()
    for key, task in tasks.items():
        if "example" in task:
            stem = task["example"]
            if not isinstance(stem, str) or not STEM.fullmatch(stem):
                raise ValueError(f"{key}: invalid example name")
            examples.add(f"{key}/{stem}.json")
    count = 0
    base = ROOT / "contributions"
    if swarm.is_link(base):
        raise ValueError("unexpected symlink")
    for file in base.rglob("*"):
        if swarm.is_link(file):
            raise ValueError("unexpected symlink")
        if file.is_dir():
            continue
        if file.parent.parent != base or file.suffix != ".json" or not STEM.fullmatch(file.stem):
            raise ValueError(f"unexpected contribution path: {file}")
        check(read(file), file.parent.name, tasks)
        examples.discard(file.relative_to(base).as_posix())
        count += 1
    if examples:
        raise ValueError("missing catalog example(s) under contributions/: " + ", ".join(sorted(examples)))
    print(f"Format only: {len(tasks)} tasks ({len(featured)} featured, {len(coordinated)-len(featured)} atlas, "
          f"{len(tasks)-len(coordinated)} conjectures), "
          f"{len(sources)} sources, {count} submissions.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="action", required=True)
    subs.add_parser("check")
    show = subs.add_parser("view", help="read a local submission with numbered artifact lines")
    show.add_argument("path", type=Path)
    show.add_argument("--blocks", action="store_true", help="list fence locations instead of the full text")
    pack = subs.add_parser("pack")
    pack.add_argument("path", type=Path)
    pack.add_argument("name")
    pack.add_argument("--kind", default="proposal")
    args = p.parse_args()
    try:
        catalog, refs = swarm.load_catalog(ROOT / "catalog.json")
        if args.action == "check":
            audit(catalog, refs)
        elif args.action == "view":
            sys.stdout.reconfigure(encoding="utf-8")
            view(args.path, catalog, refs, args.blocks)
        else:
            export(args.path, args.name, args.kind, catalog)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(str(exc))
