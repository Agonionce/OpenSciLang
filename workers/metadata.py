"""Compare a draft request against a local Crossref snapshot. No network calls."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import sys


def normalize(text):
    return " ".join(html.unescape(re.sub(r"<[^>]{1,200}>", "", text)).split())


def check(ref, records):
    doi = ref["url"].removeprefix("https://doi.org/")
    matches = [r for r in records if r["DOI"].casefold() == doi.casefold()]
    if len(matches) != 1:
        return f"{doi}: {len(matches)} matches", ["DOI count"]
    row = matches[0]
    values = {
        "title": normalize(row["title"][0]) == ref["title"],
        "year": row["issued"]["date-parts"][0][0] == ref["year"],
        "journal": ref["locator"].startswith(normalize(row["container-title"][0])+" · "),
        "version": ref["version"] in {"am", "vor"} and any(
            li.get("URL") == "https://creativecommons.org/licenses/by/4.0/"
            and li.get("delay-in-days") == 0 and li.get("content-version") == ref["version"]
            and li.get("start", {}).get("date-time", "9999")[:10] <= "2026-12-19"
            for li in row.get("license", [])),
        "update": not row.get("update-to"),
    }
    errors = [name for name, ok in values.items() if not ok]
    return f"{doi} [{ref['version']}] " + (", ".join(errors) if errors else "matched"), errors


def review(request, cache):
    if request["protocol"] != "openscilang.draft.v1":
        raise ValueError("Unsupported protocol")
    task = request["task"]
    topic = task["track"]
    if not re.fullmatch("[a-z0-9_-]{1,80}", topic):
        raise ValueError("Invalid track")
    path = cache / (topic+".json")
    if path.is_symlink() or path.resolve().parent != cache.resolve():
        raise ValueError("Expected a local topic snapshot")
    raw = path.read_bytes()
    records = json.loads(raw)["items"]
    refs = [request["source"]]
    expected = [task["source"]]
    if "compare" in task:
        refs.append(request["comparison_source"])
        expected.append(task["compare"])
    if [ref["id"] for ref in refs] != expected:
        raise ValueError("Reference ID mismatch")
    results = [check(ref, records) for ref in refs]
    notes = [note for note, _ in results]
    clean = not any(errors for _, errors in results)
    return {
        "summary": "Crossref snapshot matched" if clean else "Crossref snapshot needs review",
        "artifact": "\n".join(notes),
        "evidence": [topic + ".json SHA-256 " + hashlib.sha256(raw).hexdigest(),
                     *[ref["url"] for ref in refs]],
        "limitations": ["Only local metadata compared. No paper read, model run or proof checked.",
                        "Check the paper version, source passage and license directly before reuse."],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    result = review(json.loads(sys.stdin.buffer.read()), args.cache)
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
