"""Freeze summaries by primary DOI for the opt-in second reading. No network."""
import argparse
import io
import json
import subprocess
import tarfile

from record_index import RECORD, ROOT
import community


def main():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", default="HEAD", help="commit containing the submissions")
    args = parser.parse_args()
    revision = git("rev-parse", "--verify", "--end-of-options", args.revision+"^{commit}").decode().strip()
    notes = community.read()["records"]
    atlas = json.loads(git("show", f"{revision}:atlas.json"))
    tasks = {t["id"]: t["source"] for t in atlas["tasks"]}
    sources = {s["id"]: s["url"] for s in atlas["sources"]}
    by_doi = {}
    # Read committed regular files only. Never import or unpack a submission.
    # Preserve committed bytes on Windows as well as on Linux for SHA-256 matching.
    archive = git("-c", "core.autocrlf=false", "archive", "--format=tar", revision, "--", "contributions/")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as files:
        for item in files:
            if not item.isfile() or not RECORD.fullmatch(item.name):
                continue
            task = item.name.split("/")[1]
            if task not in tasks:
                continue
            content = files.extractfile(item).read()
            record = json.loads(content)
            if record["task"] != task or record["source"] != tasks[task]:
                raise ValueError(f"Inconsistent primary source in {item.name}")
            doi = sources[record["source"]].removeprefix("https://doi.org/")
            row = {"path": item.name, "kind": record["kind"], "summary": record["draft"]["summary"]}
            guide = community.guide(notes, item.name, content)
            if guide is not None:
                row["guide"] = guide
            by_doi.setdefault(doi, []).append(row)
    data = {"revision": revision, "papers": by_doi}
    (ROOT / "paper-readings.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(by_doi)} primary DOIs, {sum(map(len, by_doi.values()))} submissions at {revision}")


if __name__ == "__main__":
    main()
