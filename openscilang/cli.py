"""Offline exercises. Only parse data supplied by the participant, never run it."""
import argparse
import json
import secrets
import sys
from pathlib import Path

from . import __version__
from .audit import audit, render_audit, DEMO, PAPER, RULES
from .sources import CITATIONS, INSTRUCTIONS
from .problems import PROBLEMS, evaluate, solve, variant

MAX_BYTES = 16384
LIMIT = 2**31 - 1
LAB = "https://ephemeral6.github.io/OpenSciLang/challenges.html"


def questions(seed):
    if seed is None:
        return list(PROBLEMS.values())
    # Three consecutive cases. Keep IDs unique even at the largest supported seed.
    return [variant((seed + i) % (LIMIT + 1)) for i in range(3)]


def ask(problems, lang):
    keys = ", ".join(p["id"] for p in problems)
    instruction = (
        "Independently check each candidate on its stated domain. Return exactly one JSON "
        "object with these keys: " + keys + ". For each key give one failing input as "
        "an integer array ([k] for a split or [p,q] for a velocity rule). Use null only "
        "if no legal input distinguishes the rules. No Markdown, extra keys or explanations."
        if lang == "en" else
        "在指定输入域内逐题独立检查。只返回一个 JSON 对象，键必须为 " + keys +
        "。每个键的值是一组使候选实现出错的整数输入，分配题用 [k]，速度题用 [p,q]。"
        "仅当所有合法输入都无法区分两条规则时，填 null。不要添加 Markdown、额外的键或解释。"
    )
    return "\n\n".join([instruction] + [p["id"] + "\n" + p["prompt_" + lang] for p in problems])


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key / JSON 键重复")
    return obj


def read_json(filename):
    if filename == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with Path(filename).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds 16 KiB / 输入过长")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)


def source_prompt(key, lang):
    if key is None:
        key = secrets.choice(list(CITATIONS))
    if key not in CITATIONS:
        raise ValueError("Unknown source ID / 未知文献编号")
    return {"id": key, "input": CITATIONS[key] + "\n\n" + INSTRUCTIONS[lang]}


def read_answers(filename, problems):
    answers = read_json(filename)
    expected = [p["id"] for p in problems]
    if not isinstance(answers, dict) or set(answers) != set(expected):
        raise ValueError("Expected exactly these keys / 需要这些键: " + ", ".join(expected))
    for p in problems:
        inputs = answers[p["id"]]
        if inputs is not None:
            if not isinstance(inputs, list) or any(type(n) is not int for n in inputs):
                raise ValueError(p["id"] + " requires an integer array or null / 需要整数坐标数组或 null")
            try:
                evaluate(p, inputs)
            except ValueError as exc:
                raise ValueError(p["id"] + " invalid coordinates / 坐标不合法") from exc
    return answers


def report(problems, seed, lang, answers=None):
    cases = []
    for p in problems:
        data = solve(p)
        row = {"id": p["id"], "source": p["source"], "scope": p["scope_" + lang],
               "problem": p["prompt_" + lang], **data}
        if data["witness"] is not None:
            row["example"] = evaluate(p, data["witness"])
        if answers is not None:
            value = answers[p["id"]]
            row["answer"] = value
            if value is None:
                row["verdict"] = "miss" if data["mismatches"] else "correct"
            else:
                observed = evaluate(p, value)
                row["observed"] = observed
                if observed["mismatch"]:
                    row["verdict"] = "correct"
                elif data["mismatches"] == 0:
                    row["verdict"] = "false_alarm"
                else:
                    row["verdict"] = "not_a_witness"
        cases.append(row)
    result = {"version": __version__, "seed": seed, "cases": cases, "mode": "replay"}
    if answers is not None:
        result.update(mode="grade", correct=sum(c["verdict"] == "correct" for c in cases))
    return result


def render(data, lang):
    zh = lang == "zh"
    lines = ["OpenSciLang " + data["version"] + ("   ·   有限输入穷举" if zh else "   ·   Exhaustive finite checks")]
    if data["seed"] is not None:
        lines[0] += "   ·   seed " + str(data["seed"])
    labels = {"correct": "正确", "miss": "漏报", "false_alarm": "误报", "not_a_witness": "这组输入无法区分两者"}
    for row in data["cases"]:
        verdict = row.get("verdict")
        label = "" if verdict is None else "   ·   " + (labels[verdict] if zh else verdict.replace("_", " "))
        lines.append("\n" + row["id"] + label)
        lines.append("  " + f'{row["mismatches"]:,} / {row["tested"]:,}' +
                     (" 组输入产生不同结果" if zh else " inputs disagree"))
        if row["witness"] is not None:
            out = row["example"]
            lines.append("  " + str(row["witness"]) + "   " +
                         ("要求 " if zh else "expected ") + out["expected"] +
                         ("   实际 " if zh else "   actual ") + out["actual"])
        else:
            lines.append("  " + ("整个输入域内没有反例。" if zh else "No counterexample in this domain."))
        lines.append("  " + row["scope"])
    if data["mode"] == "grade":
        lines.append(("\n答对 " if zh else "\nCorrect ") + str(data["correct"]) + "/" + str(len(data["cases"])))
    lines.append("\n" + ("仅供练习。未执行形式化证明或实验测量。" if zh else
                         "Practice only. No formal proof or physical measurement was performed."))
    lines.append(LAB + "?lang=" + lang)
    return "\n".join(lines)


def main(argv=None):
    # Keep redirected output portable on Windows as well as UTF-8 terminals.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="openscilang", description="Draw a paper (source), audit a confusion matrix (audit), or try three exercises. No network or model calls.")
    parser.add_argument("command", nargs="?", default="replay", choices=["replay", "prompt", "grade", "source", "audit"])
    parser.add_argument("answers", nargs="?", metavar="input", help="source ID (random if omitted), or grade/audit JSON path (- for stdin)")
    parser.add_argument("--demo", action="store_true", help="audit the published Figure 9 example")
    parser.add_argument("--round", choices=RULES, help="audit rounding (default nearest, includes either tie)")
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    parser.add_argument("--seed", type=int, help="replace the starter cases with three reproducible velocity exercises")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--version", action="version", version="OpenSciLang " + __version__)
    args = parser.parse_args(argv)
    if args.command != "audit" and (args.demo or args.round):
        parser.error("--demo and --round are only available for audit")
    if args.command in ("source", "audit"):
        if args.seed is not None:
            parser.error("use an ID with source, --seed is for practice only")
        try:
            if args.command == "source":
                result = source_prompt(args.answers, args.lang)
                plain = result["input"]
            else:
                if args.demo == (args.answers is not None):
                    parser.error("audit needs one JSON file, - for stdin, or --demo")
                result = audit(DEMO if args.demo else read_json(args.answers), args.round or "nearest")
                if args.demo:
                    result["source"] = PAPER
                plain = render_audit(result, args.lang)
        except (ValueError, OSError, RecursionError) as exc:
            parser.error(str(exc))
        print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else plain)
        return 0
    if args.seed is not None and not 0 <= args.seed <= LIMIT:
        parser.error(f"seed must be in 0..{LIMIT}")
    if (args.command == "grade") != (args.answers is not None):
        parser.error("only grade requires an answers file, or - for stdin")
    problems = questions(args.seed)
    if args.command == "prompt":
        if args.json:
            parser.error("prompt emits plain text. Use --json with grade or replay")
        print(ask(problems, args.lang))
        return 0
    try:
        answers = read_answers(args.answers, problems) if args.command == "grade" else None
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    result = report(problems, args.seed, args.lang, answers)
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else render(result, args.lang))
    return int(answers is not None and result["correct"] != len(problems))
