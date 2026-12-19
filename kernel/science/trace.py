"""Validate the action records from a local Bazel Rattle replay.

This checks recorded commands, exits and outputs. It cannot authenticate the
trace or distinguish every possible reason why a theorem action exited 1.
Use the diagnostic log to investigate a rejection.
"""
import json
from pathlib import Path
import re


# Per-package target and number of controls in the reviewed set.
_PACKAGES = {
    "286": ("velocity", 4), "288": ("heat", 4), "301": ("velocity_io", 4),
    "302": ("snell", 5), "304": ("parallel", 4), "308": ("galileo", 5),
    "310": ("boyle", 5), "312": ("newton", 5), "316": ("kepler", 5),
    "326": ("heat_io", 5), "334": ("coulomb", 5), "340": ("kirchhoff", 5),
    "341": ("cooling", 6), "346": ("hooke", 6),
}
_CORE_FAILURES = {"301_0", "326_0", "326_1"}
_LABEL = re.compile(
    r"//(?P<package>(?:[\w.-]+/)*pr(?P<key>\d+(?:_[A-Z]?\d+)?)"
    r"(?:/(?P<part>app|core))?):(?P<target>[\w.]+)"
)
# The original largest record is under 1.6 MiB. Read concatenated JSON
# objects, even if adjacent without whitespace or split across blocks.
_LIMIT = 8 * 1024 * 1024


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key in execution trace")
    return obj


def _invalid(value):
    raise ValueError(f"Invalid JSON constant {value}")


def _actions(path):
    decoder = json.JSONDecoder(object_pairs_hook=_unique, parse_constant=_invalid)
    buf, offset = "", 0
    with Path(path).open(encoding="utf-8") as stream:
        while True:
            chunk = stream.read(2 * 1024 * 1024)
            buf = buf[offset:] + chunk
            offset = 0
            while offset < len(buf):
                if buf[offset] in " \t\r\n":
                    offset += 1
                    continue
                try:
                    item, end = decoder.raw_decode(buf, offset)
                except json.JSONDecodeError:
                    if chunk and len(buf) - offset < _LIMIT:
                        break
                    raise
                if not isinstance(item, dict) or end - offset > _LIMIT:
                    raise ValueError("Invalid or oversized action in trace")
                yield item
                offset = end
                del item
            if not chunk:
                return


def _option(argv, key):
    if argv.count(key) != 1 or argv[-1] == key:
        raise ValueError(f"Missing or ambiguous Rattle option {key}")
    return argv[argv.index(key) + 1]


def _hash(action, field, path):
    items = [item for item in action[field] if item["path"] == path]
    if len(items) != 1:
        raise ValueError(f"Expected a unique {field} entry for {path}")
    digest = items[0]["digest"]
    value = digest["hash"]
    if digest["hashFunctionName"] != "SHA-256" or not re.fullmatch("[a-f0-9]{64}", value):
        raise ValueError(f"Invalid SHA-256 for {path}")
    return value


def _component(key):
    """Which main theorem is expected to fail for this mutation?"""
    if key in _CORE_FAILURES:
        return "core"
    if key.partition("_")[0] in {"301", "326"}:
        return "app"
    return "library"


def _record(action, label, row, seen, negative):
    key, target = label["key"], label["target"]
    part = label["part"] or "library"
    name = _PACKAGES[key.partition("_")[0]][0]
    if name.endswith("_io"):
        crates = {"app": name, "core": "openscilang_" + name[:-3] + "_core"}
    else:
        crates = {"library": "openscilang_" + name}
    crate = crates.get(part)
    tests = target.endswith(".tests")
    if not crate or target != crate + (".tests" if tests else ""):
        raise ValueError(f"{key}: unexpected {part} target {target}")

    argv = action["commandArgs"]
    mnemonic, code = action["mnemonic"], action["exitCode"]
    status, cached = action["status"], action["cacheHit"]
    if type(code) is not int or type(cached) is not bool or not isinstance(argv, list):
        raise ValueError(f"{key}: invalid action metadata")
    is_verdict = mnemonic == "RattleVerdict"
    flags = [arg for arg in argv if arg.startswith("--") and "fallback" in arg]
    if flags != (["--no-fallback"] if is_verdict else []):
        raise ValueError(f"{key}: missing --no-fallback or conflicting fallback flag")
    if code or status != "":
        expected = (negative and mnemonic == "RattleTheorem" and not tests
                    and part == _component(key) and code == 1 and status == "NON_ZERO_EXIT")
        if not expected or row["failure"] is not None:
            raise ValueError(f"{key}: unexpected {part} {mnemonic} failure ({status}, {code})")
        row["failure"] = dict(mnemonic=mnemonic, component=part, exitCode=code, target=target)
    if mnemonic not in {"RattleTheorem", "RattleVerdict"}:
        return
    if cached or not action["runner"] or "cache" in action["runner"].lower():
        raise ValueError(f"{key}: no fresh execution of {target} {mnemonic}")
    if is_verdict and (negative or part != "app" or tests):
        raise ValueError(f"{key}: unexpected verdict")
    verb = "verdict" if is_verdict else "theorem"
    if (len(argv) < 2 or argv[0].split("/")[-1] != "rattle" or argv[1] != verb
            or _option(argv, "--crate-name") != crate or argv.count("--tests") != int(tests)):
        raise ValueError(f"{key}: action and Rattle command disagree")
    field = "tests" if tests else verb
    if (part, field) in seen:
        raise ValueError(f"{key}: repeated {part} {field} action")
    output = _option(argv, "--output")
    suffix = f'/bin/{label["package"]}/{target}.{verb}'
    if not output.endswith(suffix) or action["listedOutputs"].count(output) != 1:
        raise ValueError(f"{key}: wrong {field} output")
    if code:
        if any(item["path"] == output for item in action["actualOutputs"]):
            raise ValueError(f"{key}: failed theorem also produced an output")
        digest = None
    else:
        digest = _hash(action, "actualOutputs", output)
    seen[part, field] = (output, digest)
    row[field] += 1
    if not tests and part != "core":
        row[field + "_sha256"] = digest
    if is_verdict:
        theorem = output[:-len(".verdict")] + ".theorem"
        if argv.count(theorem) != 1:
            raise ValueError(f"{key}: verdict command missing its theorem")
        seen["app", "input"] = (theorem, _hash(action, "inputs", theorem))


def inspect_trace(path: Path, ids: set[str], negative: bool) -> dict:
    """Require every requested ID and report fresh main/test actions separately.

    Supply the positive PR numbers or all requested control IDs as strings.
    Counts include failed main theorem attempts. Tests never count as main
    theorems. A failure records only its stage and exit, not a diagnosis.
    """
    allowed = ({f"{pr}_{i}" for pr, (_, count) in _PACKAGES.items() for i in range(count)}
               if negative else set(_PACKAGES))
    if not ids or not ids <= allowed:
        raise ValueError("Unexpected or empty set of replay IDs")
    rows = {key: dict(theorem=0, tests=0, verdict=0, failure=None,
                      theorem_sha256=None, verdict_sha256=None) for key in sorted(ids)}
    seen = {key: {} for key in ids}
    for number, action in enumerate(_actions(path), 1):
        try:
            target = action["targetLabel"]
            label = _LABEL.fullmatch(target)
            if not label:
                if re.search(r"/pr\d", target) or action["exitCode"] != 0 or action["status"]:
                    raise ValueError(f"Unexpected target or failed dependency {target}")
                continue
            key = label["key"]
            if key not in rows:
                raise ValueError(f"Unexpected replay ID {key}")
            _record(action, label, rows[key], seen[key], negative)
        except (KeyError, TypeError, AttributeError, IndexError, ValueError) as error:
            raise ValueError(f"Invalid trace action {number}: {error}") from error

    for key, row in rows.items():
        app = key.partition("_")[0] in {"301", "326"}
        parts = ("app", "core") if app else ("library",)
        for part in parts:
            if (part, "theorem") not in seen[key]:
                raise ValueError(f"{key}: missing fresh {part} theorem")
        if negative and row["failure"] is None:
            raise ValueError(f"{key}: missing expected theorem failure")
        if app and not negative:
            if not row["verdict"] or seen[key]["app", "input"] != seen[key]["app", "theorem"]:
                raise ValueError(f"{key}: missing fresh verdict or mismatched app theorem")
    return rows
