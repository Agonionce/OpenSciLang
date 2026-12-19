"""Freeze summaries by primary DOI for the opt-in second reading. No network."""
import io
import json
import subprocess
import tarfile

from record_index import RECORD, ROOT


def main():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    revision = git("rev-parse", "HEAD").decode().strip()
    atlas = json.loads(git("show", f"{revision}:atlas.json"))
    tasks = {t["id"]: t["source"] for t in atlas["tasks"]}
    sources = {s["id"]: s["url"] for s in atlas["sources"]}
    by_doi = {}
    # Read committed regular files only. Never import or unpack a submission.
    archive = git("archive", "--format=tar", revision, "--", "contributions/")
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as files:
        for item in files:
            if not item.isfile() or not RECORD.fullmatch(item.name):
                continue
            task = item.name.split("/")[1]
            if task not in tasks:
                continue
            record = json.load(files.extractfile(item))
            if record["task"] != task or record["source"] != tasks[task]:
                raise ValueError(f"Inconsistent primary source in {item.name}")
            doi = sources[record["source"]].removeprefix("https://doi.org/")
            by_doi.setdefault(doi, []).append({
                "path": item.name, "kind": record["kind"], "summary": record["draft"]["summary"]
            })
    data = {"revision": revision, "papers": by_doi}
    (ROOT / "paper-readings.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(by_doi)} primary DOIs, {sum(map(len, by_doi.values()))} submissions at {revision}")


if __name__ == "__main__":
    main()
