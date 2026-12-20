"""Package local drafts for human review and check the public evidence index."""
import argparse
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
    if task_id not in tasks or record["task"] != task_id:
        raise ValueError("unknown task or incorrect folder")
    if record["source"] != tasks[task_id]["source"]:
        raise ValueError("wrong source ID")
    if record["kind"] not in ("proposal", "counterexample", "negative-result", "replication"):
        raise ValueError("unsupported kind, proposed evidence cannot self-certify")
    content = swarm.validate(record["draft"])
    if not content["evidence"] or content["summary"].startswith("[DEMO"):
        raise ValueError("cite evidence and remove demo output")


def read(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 131072:
        raise ValueError(f"need a regular file of at most 128 KiB: {path}")

    try:
        return json.loads(path.read_text("utf-8"), object_pairs_hook=swarm.unique_fields)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def export(path, name, kind, tasks):
    if not STEM.fullmatch(name):
        raise ValueError("use lowercase letters, digits and hyphens for the file stem")
    raw = read(path)
    if raw.get("mode") != "external" or raw.get("status") != "draft":
        raise ValueError("only external drafts may be packaged")
    record = {key:raw[key] for key in ("task", "source", "draft")}
    record["kind"] = kind
    check(record, record["task"], tasks)
    directory = ROOT / "contributions" / record["task"]
    if directory.is_symlink() or directory.parent.is_symlink():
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
    if base.is_symlink():
        raise ValueError("unexpected symlink")
    for file in base.rglob("*"):
        if file.is_symlink():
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
    pack = subs.add_parser("pack")
    pack.add_argument("path", type=Path)
    pack.add_argument("name")
    pack.add_argument("--kind", default="proposal")
    args = p.parse_args()
    try:
        catalog, refs = swarm.load_catalog(ROOT / "catalog.json")
        if args.action == "check":
            audit(catalog, refs)
        else:
            export(args.path, args.name, args.kind, catalog)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(str(exc))
