"""Prepare a paper audit or turn its first answers into a local review sheet."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote, unquote
from zipfile import ZipFile

VERSION = "paper-run-3.1"
RUN_FORMAT = "paper-run-3"  # Template fixes do not change the studies readers can exchange.
REVIEW_FORMAT = "paper-run-1"  # Preserve batch IDs and drafts for unchanged inputs.
PAPERS = {f"{n:02}": "discovery" if n == 1 else f"discovery-{n}" for n in range(1, 10)}
LIMIT = 128 * 1024
KINDS = ("reply", "access", "error")
DOI = "https://doi.org/"
ARXIV = "https://arxiv.org/abs/"


def resource(name):
    if getattr(__loader__, "archive", None):
        with ZipFile(__loader__.archive) as archive:
            return archive.read(name).decode("utf-8")
    base = Path(__file__).resolve().parent
    if name.startswith("tasks-"):
        base = base.parent / "prompts" / "discovery"
    elif name.startswith("paper-"):
        base = base.parent / "prompts"
    return (base / name).read_text(encoding="utf-8")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def unique(pairs):
    record = {}
    for name, value in pairs:
        if name in record:
            raise ValueError("Duplicate JSON field")
        record[name] = value
    return record


def read(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file at {path}")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"File exceeds {limit} bytes")
    return data.decode("utf-8-sig")


def write(path, text):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def sources(lang, discovery=False):
    if lang not in ("en", "zh"):
        raise ValueError("Unknown language")
    collection = "tasks" if discovery else "sources"
    rows = resource(f"{collection}-{lang}.jsonl").splitlines()
    result = {}
    for row in rows:
        item = json.loads(row, object_pairs_hook=unique)
        key = item["id"]
        if key in result or not re.fullmatch("[a-z0-9-]+", key):
            raise ValueError("Invalid source ID in edition")
        result[key] = item["input"]
    if discovery and set(result) != set(PAPERS.values()):
        raise ValueError("Unexpected paper IDs in the nine-paper edition")
    return result


def select(pool, selection):
    if not isinstance(selection, dict):
        raise ValueError("Invalid selection")
    if set(selection) == {"ids"}:
        ids = selection["ids"]
        if (not isinstance(ids, list) or not ids or
                not all(isinstance(k, str) and k in pool for k in ids) or len(set(ids)) != len(ids)):
            raise ValueError("Expected distinct source IDs from the casebook")
        return ids
    if set(selection) != {"count", "seed"}:
        raise ValueError("Specify IDs or a count and seed")
    count, seed = selection["count"], selection["seed"]
    if type(count) is not int or not 1 <= count <= len(pool) or type(seed) is not int:
        raise ValueError(f"Use an integer seed and a count between 1 and {len(pool)}")
    return sorted(pool, key=lambda k: digest(f"{seed}/{k}"))[:count]


def valid_reference(url):
    """Accept only canonical URLs produced by web/papers/paper-reference.js."""
    if not isinstance(url, str) or len(url) > 1024 or not url.isascii():
        return False
    if url.startswith(DOI):
        identifier = unquote(url[len(DOI):])
        return (len(identifier) <= 320 and
                bool(re.fullmatch(r"10\.[0-9]{4,9}/[-._;()/:A-Za-z0-9]+", identifier)) and
                not {".", ".."}.intersection(identifier.split("/")) and
                url == DOI + quote(identifier))
    if not url.startswith(ARXIV) or len(url[len(ARXIV):]) > 320:
        return False
    match = re.fullmatch(r"(?:([a-z]+(?:-[a-z]+)*(?:\.[A-Z]{2})?)/)?"
                         r"(\d\d(?:0[1-9]|1[012]))(\.?)(\d{3,5})(?:v[1-9]\d*)?", url[len(ARXIV):])
    if not match:
        return False
    archive, date, dot, number = match.groups()
    if int(number) == 0:
        return False
    if archive:
        return not dot and len(number) == 3 and (date <= "0703" or date >= "9108")
    return dot == "." and date >= "0704" and len(number) == (4 if date < "1501" else 5)


def custom_tasks(lang, urls):
    if not isinstance(urls, list) or not 1 <= len(urls) <= 20:
        raise ValueError("Expected 1 to 20 papers")
    template = resource(f"paper-{lang}.txt").rstrip("\n")
    citation, instructions = template.split("\n\n", 1)
    example = citation.splitlines()[-1]
    rows, seen = [], set()
    for n, url in enumerate(urls, 1):
        if not valid_reference(url) or url.lower() in seen:
            raise ValueError(f"Invalid or duplicate paper {n}. Export distinct identifiers from the paper page.")
        seen.add(url.lower())
        text = template if url == example else url + "\n\n" + instructions
        rows.append({"id": f"paper-{n:02}", "input": text, "key": digest(text)})
    return rows


def import_prompts(path, lang):
    # Never accept arbitrary instructions, titles or file paths from the export.
    records = []
    urls = []
    for n, line in enumerate(read(path, LIMIT).splitlines(), 1):
        record = json.loads(line, object_pairs_hook=unique)
        if not isinstance(record, dict) or not isinstance(record.get("input"), str):
            raise ValueError(f"Expected an exported paper prompt on line {n}")
        urls.append(record["input"].partition("\n\n")[0].split("\n")[-1])
        records.append(record)
    for n, task in enumerate(custom_tasks(lang, urls), 1):
        if records[n-1] != {"id": task["id"], "input": task["input"]}:
            raise ValueError(f"Changed prompt or ID on line {n}. Check --lang and the website export.")
        url = urls[n-1]
        if ((url.startswith(ARXIV) and not re.search(r"v\d+$", url)) or
                url.lower().startswith(DOI + "10.48550/arxiv.")):
            print(f"Warning: {task['id']} may change. Record the exact arXiv version.", file=sys.stderr)
    return {"references": urls}


def tasks(lang, selection):
    if lang not in ("en", "zh"):
        raise ValueError("Unknown language")
    if isinstance(selection, dict) and set(selection) == {"references"}:
        return custom_tasks(lang, selection["references"])
    if isinstance(selection, dict) and set(selection) == {"papers"}:
        numbers = selection["papers"]
        if (not isinstance(numbers, list) or not numbers or
                not all(isinstance(n, str) and n in PAPERS for n in numbers) or
                len(set(numbers)) != len(numbers)):
            raise ValueError("Use distinct paper numbers from 01 to 09 or 'all'")
        pool = sources(lang, discovery=True)
        ids = [PAPERS[n] for n in numbers]
    else:
        pool = sources(lang)
        ids = select(pool, selection)
    return [{"id": key, "input": pool[key], "key": digest(pool[key])} for key in ids]


def prepare(args):
    if (args.ids or args.papers or args.prompts) and args.seed is not None:
        raise ValueError("Use --seed only for casebook sampling")
    if args.prompts:
        selection = import_prompts(args.prompts, args.lang)
    elif args.papers:
        selection = {"papers": list(PAPERS) if args.papers == ["all"] else
                     [n.zfill(2) for n in args.papers]}
    elif args.ids:
        selection = {"ids": args.ids}
    else:
        selection = {"count": args.count, "seed": args.seed if args.seed is not None else 0}
    rows = tasks(args.lang, selection)
    run = args.run
    settings = {field: getattr(args, field) for field in ("model", "tools", "budget")}
    if any(not v.strip() or len(v.encode("utf-8")) > 2048 for v in settings.values()):
        raise ValueError("Use a short nonempty description of the model, tools and budget")
    manifest = dict(version=RUN_FORMAT, lang=args.lang, selection=selection, **settings,
                    prepared=datetime.now(timezone.utc).isoformat(),
                    prompts={row["id"]: row["key"] for row in rows})
    run.mkdir()
    write(run / "run.json", encode(manifest) + "\n")
    write(run / "prompts.jsonl", "".join(encode(row) + "\n" for row in rows))
    for folder in ("prompts", *KINDS):
        (run / folder).mkdir()
    for row in rows:
        write(run / "prompts" / (row["id"] + ".txt"), row["input"])
    print(f"{len(rows)} sources. Send only one prompts/*.txt or input string per fresh session.")
    print("Store visible first responses in reply/, access failures in access/, run errors in error/.")
    print("Keep the same .txt filename. Leave absent responses missing.")


def load_tasks(run):
    manifest = json.loads(read(run / "run.json", LIMIT), object_pairs_hook=unique)
    if not isinstance(manifest, dict) or manifest.get("version") not in ("paper-run-1", "paper-run-2", RUN_FORMAT):
        raise ValueError("Unknown run version")
    if (manifest["version"] != RUN_FORMAT and isinstance(manifest.get("selection"), dict)
            and "references" in manifest["selection"]):
        raise ValueError("Custom prompts require paper-run-3")
    for field in ("model", "tools", "budget", "prepared"):
        if not isinstance(manifest.get(field), str) or not manifest[field].strip():
            raise ValueError("Missing run notes")
    rows = tasks(manifest["lang"], manifest["selection"])
    expected = {row["id"]: row["key"] for row in rows}
    if manifest["prompts"] != expected:
        raise ValueError("Changed prompt selection or edition")
    batch = read(run / "prompts.jsonl", 2 * 1024 * 1024)
    if [json.loads(line, object_pairs_hook=unique) for line in batch.split("\n") if line.strip()] != rows:
        raise ValueError("Changed prompt export")
    for row in rows:
        if read(run / "prompts" / (row["id"] + ".txt"), LIMIT) != row["input"]:
            raise ValueError("Changed prompt file")
    return manifest["lang"], rows


def responses(run, rows, external):
    expected = {row["id"]: row["key"] for row in rows}
    received = {}

    def put(key, kind, text):
        if key not in expected or key in received:
            raise ValueError("Unknown or duplicate response ID")
        if not isinstance(text, str) or not text.strip() or len(text.encode("utf-8")) > LIMIT:
            raise ValueError("Expected nonempty text up to 128 KiB")
        received[key] = (kind, text)

    for kind in KINDS:
        folder = run / kind
        if folder.is_symlink():
            raise ValueError("Expected a local response directory")
        for file in folder.iterdir():
            if file.name in (".DS_Store", "Thumbs.db"):
                continue
            if external or file.suffix != ".txt":
                raise ValueError("Use only one input method and exact .txt filenames")
            put(file.stem, kind, read(file, LIMIT))

    if external:
        for number, line in enumerate(read(external, 16 * 1024 * 1024).split("\n"), 1):
            if not line.strip():
                continue
            row = json.loads(line, object_pairs_hook=unique)
            kinds = [k for k in KINDS if isinstance(row, dict) and k in row]
            if len(kinds) != 1 or set(row) != {"id", "key", kinds[0]}:
                raise ValueError(f"Expected id, key and one outcome on line {number}")
            key = row["id"]
            if not isinstance(key, str) or key not in expected or row["key"] != expected[key]:
                raise ValueError(f"Unknown source or mismatched prompt on line {number}")
            put(key, kinds[0], row[kinds[0]])
    return received


def review(args):
    lang, rows = load_tasks(args.run)
    result = responses(args.run, rows, args.jsonl)
    public = []
    for task in rows:
        status, text = result.get(task["id"], ("missing", ""))
        public.append({"id": task["id"], "input": task["input"], "status": status,
                       "reply": text if status == "reply" else ""})
    data = {"version": REVIEW_FORMAT, "lang": lang, "rows": public}
    data["batch"] = digest(encode(data))
    counts = Counter(row["status"] for row in public)
    totals = {key: counts[key] for key in (*KINDS, "missing")}
    summary = {"version": REVIEW_FORMAT, "lang": lang, "batch": data["batch"],
               "total": len(rows), "counts": totals,
               "outcomes": {row["id"]: row["status"] for row in public}}
    template = resource("review-template.html")
    marker = "<!--RUN_DATA-->"
    if template.count(marker) != 1:
        raise ValueError("Missing review template marker")
    payload = encode(data).replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e")
    args.out.mkdir()
    write(args.out / "review.html", template.replace(marker, payload))
    write(args.out / "summary.json", encode(summary) + "\n")
    print(encode({"total": len(rows), **totals}))
    print("Review visible replies for identifying details before sharing review.html.")
    return 0 if counts["reply"] == len(rows) else 1


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=VERSION)
    modes = cli.add_subparsers(dest="mode", required=True)
    draw = modes.add_parser("prepare", help="create a fresh run directory")
    draw.add_argument("run", type=Path)
    draw.add_argument("--lang", choices=("en", "zh"), default="en")
    group = draw.add_mutually_exclusive_group()
    group.add_argument("--prompts", type=Path, help="OpenSciLang paper page JSONL export in the selected language")
    group.add_argument("--papers", nargs="+", help="L5 handout numbers in order (01 to 09), or all")
    group.add_argument("--ids", nargs="+", help="fixed casebook IDs in the requested order")
    group.add_argument("--count", type=int, default=3, help="number of distinct sources (default 3)")
    draw.add_argument("--seed", type=int, help="reproducible draw across languages (default 0)")
    for field in ("model", "tools", "budget"):
        draw.add_argument("--" + field, required=True, help="local run notes, excluded from the review")
    collect = modes.add_parser("review", help="create a review sheet and outcome counts")
    collect.add_argument("run", type=Path)
    collect.add_argument("out", type=Path, help="new directory for review.html and summary.json")
    collect.add_argument("--jsonl", type=Path, help="batch responses instead of individual .txt files")
    args = cli.parse_args(argv)
    try:
        if args.mode == "prepare":
            prepare(args)
            return 0
        return review(args)
    except (ValueError, KeyError, OSError, RecursionError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
