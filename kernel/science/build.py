"""Recheck only the fourteen reviewed targets and their 68 theorem controls."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from kernel.science import audit, streams
from kernel.science.trace import inspect_trace

FLAGS = [
    "--@rules_rust//rust/toolchain/channel=nightly", "--define=checked=off",
    "--incompatible_strict_action_env", "--sandbox_default_allow_network=false",
    "--keep_going", "--jobs=3",
]


def check_tools(root, baseline):
    def run(*args):
        return subprocess.check_output(args, cwd=root, text=True).strip()

    compiler = root / "build/rattle"
    sha = audit.digest(compiler.read_bytes())
    if (sha != baseline["compiler_sha256"]
            or any(audit.digest((root / f"build/stage{i}/rattle").read_bytes()) != sha for i in (4, 5))
            or run("git", "rev-parse", "HEAD") != baseline["rattle"]
            or run("git", "status", "--porcelain", "--untracked-files=no")
            or run("bazel", "--version") != baseline["bazel"]):
        raise ValueError("upstream or compiler mismatch")
    return sha


def stage(root, scratch, files, names):
    outputs = {}
    for key, name in names.items():
        dest = scratch / ("pr" + key)
        (files / key).rename(dest)
        package = dest.relative_to(root).as_posix()
        if name.endswith("_io"):
            # Only the two application labels need to point at their staged cores.
            build = dest / "app/BUILD.bazel"
            label = "//openscilang_" + name[:-3] + "_core:"
            text = build.read_text("utf-8")
            if text.count(label) != 1:
                raise ValueError(f"{name}: invalid core dependency")
            build.write_bytes(text.replace(label, "//" + package + "/core:").encode())
            package += "/app"
            target = name
        else:
            target = "openscilang_" + name
        outputs[key] = (f"//{package}:{target}", root / "bazel-bin" / package / target)
    return outputs


def build(root, files, names, negative):
    with tempfile.TemporaryDirectory(dir=root, prefix="osc_science_") as folder:
        scratch = Path(folder)
        targets = stage(root, scratch, files, names)
        trace = scratch / "actions.json"
        cmd = ["bazel", "--ignore_all_rc_files", "build", *FLAGS,
               "--execution_log_json_file=" + str(trace),
               *(label for label, _ in targets.values())]
        env = {k: os.environ[k] for k in ("HOME", "PATH", "USER", "LANG") if k in os.environ}
        log = scratch / "bazel.log"
        with log.open("wb") as output:
            result = subprocess.run(cmd, cwd=root, env=env, stdout=output,
                                    stderr=subprocess.STDOUT, timeout=2400)
        if result.returncode != int(negative):
            print(log.read_text("utf-8", errors="replace")[-2000:])
            raise RuntimeError(f"unexpected Bazel exit {result.returncode}")
        actions = inspect_trace(trace, set(targets), negative)
        if negative:
            return actions
        records = {}
        for item in audit.reference()["kernels"]:
            name, key = item["kernel"], str(item["pr"])
            output = targets[key][1]
            theorem = audit.digest(output.with_suffix(".theorem").read_bytes())
            if theorem != item["theorem_sha256"] or theorem != actions[key]["theorem_sha256"]:
                raise ValueError(f"{name}: theorem digest changed to {theorem}")
            row = {"theorem_sha256": theorem, "actions": actions[key]}
            if "execution" in item:
                if audit.digest(output.read_bytes()) != actions[key]["verdict_sha256"]:
                    raise ValueError(f"{name}: verdict digest mismatch")
                if output.read_bytes() != output.with_suffix(".verdict").read_bytes():
                    raise ValueError(f"{name}: executable differs from checked verdict")
                row["execution"] = audit.execution(item, output, True)
            records[name] = row
        return records


def main(root):
    streams._runner_temp()
    compiler = check_tools(root, audit.reference())
    with tempfile.TemporaryDirectory(dir=root, prefix="osc_stage_") as folder:
        work = Path(folder)
        data, controls, counts = audit.inputs(work)
        names = {str(item["pr"]): item["kernel"] for item in data["kernels"]}
        checked = build(root, work / "packages", names, False)
        for name, record in checked.items():
            print("SCIENCE_THEOREM " + json.dumps({"kernel": name, **record}, sort_keys=True), flush=True)
        rejected = build(root, work / "controls", {k: v["name"] for k, v in controls.items()}, True)
        for key, spec in controls.items():
            print("SCIENCE_REJECTION " + json.dumps({**spec, "id": key, **rejected[key]}, sort_keys=True))
    audit.emit({"mode": "source", "rattle": data["rattle"], "compiler_sha256": compiler,
                "baseline_sha256": audit.REFERENCE_SHA, "flags": FLAGS, "source_files": counts,
                "targets": len(checked), "rejections": len(rejected)})


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
