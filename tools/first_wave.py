"""Choose independent reading leads from the local atlas without launching agents."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import swarm


def choose(tasks, sources):
    """Prefer underrepresented roles, then specific questions and earlier papers."""
    tracks = defaultdict(list)
    for task in tasks.values():
        if "track" in task and not task["depends"]:
            tracks[task["track"]].append(task)

    selected, used, roles = [], set(), Counter()

    def rank(task):
        return (roles[task["role"]], "question" not in task,
                sources[task["source"]]["year"], task["id"])

    # swarm.load_catalog validates the uniqueness of DOI references in the atlas.
    for track, candidates in sorted(tracks.items()):
        comparisons = sorted((t for t in candidates if "compare" in t), key=rank)
        singles = sorted((t for t in candidates if "compare" not in t
                          and t["role"] in {"critic", "modeler", "reader"}), key=rank)
        for pair in comparisons:
            refs = {pair["source"], pair["compare"]}
            if refs & used:
                continue
            single = next((t for t in singles if t["role"] != pair["role"]
                           and t["source"] not in used and t["source"] not in refs), None)
            if single:
                selected.extend((pair, single))
                used.update(refs, [single["source"]])
                roles.update((pair["role"], single["role"]))
                break
        else:
            raise ValueError(f"{track}: cannot select two independent tasks")
    if len(selected) != 100 or len(selected) > swarm.MAX_BATCH:
        raise ValueError("Expected a single schedulable batch covering 50 tracks")
    return selected


def plan():
    tasks, sources = swarm.load_catalog(swarm.ROOT / "catalog.json")
    rows = []
    for task in choose(tasks, sources):
        row = {key: task[key] for key in ("id", "track", "role")}
        row["source_url"] = sources[task["source"]]["url"]
        if "compare" in task:
            row["comparison_url"] = sources[task["compare"]]["url"]
        rows.append(row)
    return {
        "scope": "Metadata-only selection. No full texts read, tasks claimed, agents run or proofs checked.",
        "atlas_sha256": hashlib.sha256((swarm.ROOT / "atlas.json").read_bytes()).hexdigest(),
        "task_ids": [row["id"] for row in rows],
        "tasks": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", action="store_true", help="Print one task ID per line")
    sys.stdout.reconfigure(encoding="utf-8")
    args = parser.parse_args()
    result = plan()
    print("\n".join(result["task_ids"]) if args.ids else json.dumps(result, indent=2))
