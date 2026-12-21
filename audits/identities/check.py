"""Recheck two algebraic models and reject a wrong identity in each.

Run in an isolated Linux checkout after reviewing the pinned toolchain.
No build, download or execution of contribution records is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


PIN = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
AUDITS = Path(__file__).resolve().parents[1]
# Module, expected declarations, target, one edit to the target statement.
CASES = (
    ("annular", 9, "refinement", "(x + y + z) * ((z - x) * v", "(x + z) * ((z - x) * v"),
    ("beam", 14, "four_edge_gap", "nat 12 * p ^ 2 * (L - p)", "nat 12 * p ^ 2 * L"),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(report, code, name, count, target, negative):
    """A parse failure, a timeout or a different failed proof is not a hit."""
    require(report["module"] == name and report["elaborated_this_run"]
            and report["reused_declarations"] == 0, "wrong or reused module")
    trust = report["trust"]
    require(not trust["assumed"] and not trust["on_trust"] and not trust["on_trust_elsewhere"]
            and trust["native_extensions"] == ["nat"], "unexpected trust boundary")
    require(not report["holes"]["goals"] and not report["holes"]["declarations"]
            and not report["caught"] and report["stopped"] is None, "incomplete check")
    modules = report["modules"]
    require(modules and all(m["verdict"] == "accepted" and m["kernel_checked"]
                            and m["elaborated_this_run"] and m["reused_declarations"] == 0
                            for m in modules), "unchecked or reused dependency")
    decls = report["declarations"]
    names = {d["name"] for d in decls}
    require(len(decls) == len(names) == count and target in names, "missing declaration")
    if not negative:
        require(code == 0 and report["verdict"] == "accepted", "positive check failed")
        require(all(d["kernel_checked"] and d["status"] == "admitted" and not d["assumed"]
                    for d in decls), "unchecked declaration")
        return
    require(code == 1 and report["verdict"] == "rejected:user", "expected a proof rejection")
    for d in decls:
        if d["name"] == target:
            require(d["status"] == "rejected", "expected target was not rejected")
        elif d["status"] == "skipped":
            # Only the two corollaries call the changed annular lemma.
            # No beam declaration uses four_edge_gap.
            require((name, target) == ("annular", "refinement")
                    and d["name"] in {"on_line", "only_on_line"}
                    and d["depends_on_unadmitted"] == [target], "unrelated declaration skipped")
        else:
            require(d["status"] == "admitted" and d["kernel_checked"] and not d["assumed"],
                    "other declaration failed")
    errors = next(d["errors"] for d in decls if d["name"] == target)
    require(len(errors) == 1 and errors[0]["kind"] == "TypeMismatch"
            and "SidesDiffer" in errors[0]["message"], "expected unequal ring normal forms")


def replay(lib, compiler, case, output):
    name, count, target, before, after = case
    source = (AUDITS / name / "Lib.antt").read_text(encoding="utf-8")
    require(source.count(before) == 1, "ambiguous control edit")
    project = {
        "name": name,
        "mounts": {"std": str(lib), "native": str(lib / "native"), "solver": str(lib / "solver")},
        "native-extensions": ["nat"],
    }
    for negative in (False, True):
        text = source.replace(before, after) if negative else source
        label = name + ("-control" if negative else "-original")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src/Lib.antt").write_bytes(text.encode())
            (root / "antt-project.json").write_text(json.dumps(project), encoding="utf-8")
            result = subprocess.run([compiler, "report", "--no-cache", "src/Lib.antt"],
                                    cwd=root, stdout=subprocess.PIPE, timeout=300)
        (output / (label + ".json")).write_bytes(result.stdout)
        validate(json.loads(result.stdout), result.returncode, name, count, target, negative)
        verdict = f"rejected {target} (SidesDiffer)" if negative else f"{count} checked"
        print(label, hashlib.sha256(text.encode()).hexdigest(), verdict)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rattle", type=Path, help="root of the pinned Rattle checkout")
    parser.add_argument("output", type=Path, help="new directory for the four raw reports")
    args = parser.parse_args()
    root = args.rattle.resolve(strict=True)
    git = ["git", "-C", str(root)]
    require(subprocess.check_output(git + ["rev-parse", "HEAD"]).decode().strip() == PIN,
            "unexpected Rattle revision")
    require(not subprocess.check_output(git + ["status", "--porcelain", "--", "antt/lib",
                                                "antt/third_party"]), "modified library inputs")
    compiler = root / "rattle/build/cargo/release/antt"
    print("antt", hashlib.sha256(compiler.read_bytes()).hexdigest())
    args.output.mkdir()
    for case in CASES:
        replay(root / "antt/lib", compiler, case, args.output)


if __name__ == "__main__":
    main()
