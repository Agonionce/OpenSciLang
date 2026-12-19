"""Offline review by default. No executable is launched unless explicitly requested."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile

if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from kernel.science import mutations, streams

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "evidence/rattle"
REFERENCE = EVIDENCE / "kernel-review/recheck.json"
REFERENCE_SHA = "63fbced1a2934ddac48bfdd37ab150e9b3cd786586f31dd7b53629a12f91a822"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def reference():
    raw = REFERENCE.read_bytes()
    if digest(raw) != REFERENCE_SHA:
        raise ValueError("unreviewed baseline")
    return json.loads(raw)


def inputs(work):
    """Stage exactly the reviewed files. No driver or other executable is copied."""
    data = reference()
    expected, counts = {}, {}
    output = work / "packages"
    for item in data["kernels"]:
        name, key = item["kernel"], str(item["pr"])
        receipt = json.loads((ROOT / item["receipt"]).read_bytes())
        if any(receipt[field] != data[field] for field in ("compiler_sha256", "rattle", "bazel")):
            raise ValueError(f"{name}: toolchain mismatch")
        for path, checksum in receipt["inputs_sha256"].items():
            if path not in permitted(name):
                raise ValueError(f"{name}: unreviewed input")
            source = ROOT / "kernel" / name / path
            raw = source.read_bytes()
            if source.is_symlink() or digest(raw) != checksum:
                raise ValueError(f"{name}: {path} mismatch")
            target = output / key / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        counts[name] = len(receipt["inputs_sha256"])
        if "execution" in item:
            for keyname in ("elf_sha256", "theorem_sha256"):
                field = "elf" if keyname == "elf_sha256" else keyname
                if item["execution"][field] != receipt["positive"][keyname]:
                    raise ValueError(f"{name}: {field} mismatch")
        expected[name] = sorted(item["rejected_by_theorem"])
    index = mutations.materialize(output, work / "controls")
    actual = {name: sorted(v["case"] for v in index.values() if v["name"] == name)
              for name in expected}
    if actual != expected or len(actual) != 14 or len(index) != 68:
        raise ValueError("control list mismatch")
    return data, index, counts


def permitted(name):
    common = {"BUILD.bazel", "proofs/Lib.antt", "specs/Lib.antt"}
    library = common | {"src/lib.rt"}
    if not name.endswith("_io"):
        return library
    app = common | {"src/main.rt", "proofs/Events.antt", "proofs/Guarantee.antt",
                    "proofs/Invariants.antt"}
    return {"core/" + f for f in library} | {"app/" + f for f in app}


def execution(item, image, replay):
    expected = {k: v for k, v in item["execution"].items() if k != "theorem_sha256"}
    name = item["kernel"]
    if replay:
        result = streams.compare(name, image)
    else:
        _, _, result = streams.reference(name)
        result["elf"] = digest(image.read_bytes())
        expected.pop("truncated_suffix_lengths")
    if result != expected:
        raise ValueError(f"{name}: reference mismatch")
    return result


def audit(replay=False):
    with tempfile.TemporaryDirectory() as folder:
        data, controls, counts = inputs(Path(folder))
    observations = {}
    for item in data["kernels"]:
        if "execution" in item:
            name = item["kernel"]
            image = (ROOT / item["receipt"]).with_name(name + ".elf")
            observations[name] = execution(item, image, replay)
    return {"baseline_sha256": REFERENCE_SHA, "mode": "replay" if replay else "offline",
            "source_files": counts, "control_inputs": len(controls),
            "control_tree_sha256": mutations._EXPECTED, "streams": observations,
            "theorems_rechecked": 0, "controls_compiled": 0}


def emit(result):
    # No repository-provided action commands, paths or environment dump.
    print("SCIENCE_RESULT " + json.dumps({
        "commit": os.getenv("GITHUB_SHA"), "run": os.getenv("GITHUB_RUN_ID"),
        "attempt": os.getenv("GITHUB_RUN_ATTEMPT"), **result,
    }, sort_keys=True, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    emit(audit(args.replay))
