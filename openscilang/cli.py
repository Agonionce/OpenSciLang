"""Offline exercises. Only parse data supplied by the participant, never run it."""
import argparse
import json
import secrets
import sys
from pathlib import Path

from . import __version__
from .reconstruction import REPORT_DEMO, reconstruct
from .three import THREE_DEMO, reconstruct_three
from .precision_recall import from_precision_recall
from .audit import audit, render_audit, DEMO, PAPER, RULES
from .sources import CITATIONS, INSTRUCTIONS
from .problems import PROBLEMS, evaluate, solve, variant

MAX_BYTES = 16384
LIMIT = 2**31 - 1
# package-only: browser
LAB = "https://ephemeral6.github.io/OpenSciLang/challenges.html"
# end package-only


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


def read_text(filename):
    if filename == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with Path(filename).open("rb") as stream:
            raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds 16 KiB / 输入过长")
    return raw.decode("utf-8-sig")


def read_json(filename):
    return json.loads(read_text(filename), object_pairs_hook=unique_object)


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
    # package-only: browser
    lines.append(LAB + "?lang=" + lang)
    # end package-only
    return "\n".join(lines)


def render_reconstruction(result, lang, cell=None):
    zh = lang == "zh"
    three = len(result.supports) == 3
    if three:
        heading = ("同一次无权重三分类测试。行是真实类别，列是预测类别，A、B、C 按输入顺序排列。"
                   if zh else "One unweighted three-class test. Actual rows, predicted columns, A/B/C in input order.")
    else:
        heading = ("同一次无权重二分类测试。行是真实类别，列是预测类别，A、B 按输入顺序排列。"
                   if zh else "One unweighted binary test. Actual rows, predicted columns, A/B in input order.")
    lines = [heading,
        "无预测时精确率按零处理。各分数独立允许两个最近舍入中点。"
        if zh else "Undefined precision is zero. Both nearest rounding ties are allowed independently.",
    ]
    if result.status == "unresolved":
        lines.append("暂未判定。候选范围过宽，请从原始数据导出更多小数位。" if zh else
                     "Unresolved. Search limit exceeded. Export more digits from the original data.")
    elif result.status == "incompatible":
        lines.append(("没有相容矩阵。请核查 " if zh else "No compatible table. Check ") + result.reason)
    else:
        lines.append(("相容矩阵数 " if zh else "Compatible matrices ") + str(result.count))
        lines.append(("错误总数范围 " if zh else "Total error range ") +
                     f"{result.min_errors} … {result.max_errors}")
        if three:
            lines.append("各格可达范围，不保证能同时取到所有极值。" if zh else
                         "Each cell's endpoints are attainable separately. They may require different tables.")
            for i, name in enumerate("ABC"):
                lines.append(name + "  " + "  ".join(
                    f"{result.min[i][j]}…{result.max[i][j]}" for j in range(3)))
        if cell:
            i, j = cell
            lines.append(f"{'ABC'[i]} → {'ABC'[j]}")
            lines.append(("最小值实例  " if zh else "Minimum example  ") + json.dumps(result.witness(i, j, "min")))
            lines.append(("最大值实例  " if zh else "Maximum example  ") + json.dumps(result.witness(i, j, "max")))
        elif not three:
            for name, table in [(("最少错误" if zh else "Fewest errors"), result.best),
                                (("最多错误" if zh else "Most errors"), result.worst)]:
                lines.append(name + "  " + json.dumps(table))
                if result.count == 1:
                    break
    lines.append("只检验算术相容性。无法确认原始计数或判断差异成因。" if zh else
                 "Arithmetic compatibility alone cannot establish the original counts or cause.")
    return "\n".join(lines)


def _accuracy_command(parser, args):
    if (args.answers is not None or args.seed is not None or args.round
            or args.classes is not None or args.cell):
        parser.error("accuracy uses named score and count options only")
    if args.demo:
        if any(v is not None for v in (args.n, args.precision, args.recall)):
            parser.error("--demo supplies --n, --precision and --recall")
        args.n, args.precision, args.recall = 100, "0.80", "0.80"
    if any(v is None for v in (args.n, args.precision, args.recall)):
        parser.error("accuracy needs --n, --precision and --recall, or --demo")
    try:
        result = from_precision_recall(args.n, args.precision, args.recall,
                                       actual=args.actual, accuracy=args.accuracy,
                                       mode="exact" if args.exact else "python" if args.python_format else "rounded")
        data = result.as_dict()
        found = bool(result.count)
        if args.correct is not None:
            found = result.is_possible(args.correct)
            data["correct"] = args.correct
            data["witness"] = result.witness(args.correct)._asdict() if found else None
    except ValueError as exc:
        parser.error(str(exc))
    # package-only: browser
    if args.link:
        data["replay_url"] = result.replay_url(args.lang)
    # end package-only
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        zh = args.lang == "zh"
        if result.count:
            if zh:
                print(f"{result.count} 张相容矩阵，{result.distinct} 种正确数。"
                      f"共 {result.n} 例，最少正确 {result.min_correct}，最多 {result.max_correct}。")
            else:
                print(f"Matching tables: {result.count}. Distinct correct totals: {result.distinct}. "
                      f"Out of {result.n}, min {result.min_correct}, max {result.max_correct}.")
            for key, label in [("worst", "最低"), ("best", "最高"), ("witness", "指定正确数")]:
                if data.get(key):
                    print(label if zh else key, json.dumps(data[key]))
            if not found:
                print(f"正确 {args.correct} 例不可达。" if zh else f"No table with {args.correct} correct.")
        else:
            print("这些假设下没有相容矩阵。" if zh else "No table fits these assumptions.")
        if args.exact:
            print("分数按精确值处理。" if zh else "Scores treated as exact.")
        elif args.python_format:
            print("按 Python 浮点格式化处理。" if zh else "Python float formatting at the printed precision.")
        else:
            print("最近舍入，包含两端中点。" if zh else "Nearest rounding includes both midpoint ties.")
        # package-only: browser
        if args.link:
            print(data["replay_url"])
        # end package-only
    return int(args.check and not found)


def main(argv=None):
    # Keep redirected output portable on Windows as well as UTF-8 terminals.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="openscilang", description="Find accuracy from precision and recall, reconstruct a report, draw a paper, audit a matrix or try exercises. No network or model calls.")
    parser.add_argument("command", nargs="?", default="replay", choices=["replay", "prompt", "grade", "source", "audit", "reconstruct", "accuracy"])
    parser.add_argument("answers", nargs="?", metavar="input", help="source ID, grade/audit JSON or reconstruct report file (- for stdin)")
    parser.add_argument("--demo", action="store_true", help="use an audit, accuracy or reconstruction example")
    parser.add_argument("--check", action="store_true", help="exit 1 for incompatible scores or an impossible correct count")
    partial = parser.add_argument_group("accuracy from positive-class scores")
    partial.add_argument("--n", type=int, help="number of test cases")
    partial.add_argument("--precision", help="positive precision as printed, e.g. 0.94")
    partial.add_argument("--recall", help="positive recall as printed, e.g. 0.92")
    partial.add_argument("--actual", type=int, help="actual positive count, TP + FN")
    partial.add_argument("--accuracy", help="optional accuracy as printed")
    modes = partial.add_mutually_exclusive_group()
    modes.add_argument("--exact", action="store_true", help="treat scores as exact ratios")
    modes.add_argument("--python-format", action="store_true", help="match Python float formatting (f or %%)")
    partial.add_argument("--correct", type=int, help="request a witness with this many correct predictions")
    parser.add_argument("--classes", type=int, choices=(2, 3), help="reconstruct a two- or three-class report (default 2)")
    parser.add_argument("--cell", nargs=2, type=int, metavar=("ROW", "COLUMN"),
                        help="show two witnesses for a three-class cell, indexed from 0 in report order")
    # package-only: browser
    parser.add_argument("--link", action="store_true", help="include a replay URL with all scores and supports")
    # end package-only
    parser.add_argument("--round", choices=RULES, help="audit rounding (default nearest, includes either tie)")
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    parser.add_argument("--seed", type=int, help="replace the starter cases with three reproducible velocity exercises")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--version", action="version", version="OpenSciLang " + __version__)
    args = parser.parse_intermixed_args(argv)
    if args.command == "accuracy":
        return _accuracy_command(parser, args)
    if args.exact or args.python_format or any(v is not None for v in (args.n, args.precision, args.recall,
                                               args.actual, args.accuracy, args.correct)):
        parser.error("positive-class score options require the accuracy command")
    if args.command != "reconstruct" and (args.classes is not None or args.cell):
        parser.error("--classes and --cell are only available for reconstruct")
    if args.command == "reconstruct":
        three = args.classes == 3
        if args.cell and (not three or any(i not in range(3) for i in args.cell)):
            parser.error("--cell requires --classes 3 and two indices from 0 to 2")
        if args.round or args.seed is not None:
            parser.error("reconstruct uses displayed precision and accepts neither --round nor --seed")
        if args.demo == (args.answers is not None):
            parser.error("reconstruct needs one text file, - for stdin, or --demo")
        try:
            solve_report = reconstruct_three if three else reconstruct
            demo = THREE_DEMO if three else REPORT_DEMO
            result = solve_report(demo if args.demo else read_text(args.answers))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        output = result.as_dict()
        if args.cell and result.status == "compatible":
            i, j = args.cell
            output["cell"] = {
                "row": i, "column": j, "min": result.min[i][j], "max": result.max[i][j],
                "min_witness": result.witness(i, j, "min"), "max_witness": result.witness(i, j, "max"),
            }
        # package-only: browser
        if args.link:
            output["replay_url"] = result.replay_url(args.lang)
        # end package-only
        if args.json:
            print(json.dumps(output, indent=2))
        else:
            print(render_reconstruction(result, args.lang, args.cell))
            # package-only: browser
            if args.link:
                print(output["replay_url"])
            # end package-only
        if result.status == "unresolved":
            return 3
        return int(args.check and result.status == "incompatible")
    # package-only: browser
    if args.link:
        parser.error("--link requires accuracy or reconstruct")
    # end package-only
    if args.check:
        parser.error("--check requires accuracy or reconstruct")
    if args.command != "audit" and (args.demo or args.round):
        parser.error("--demo requires audit or reconstruct. --round requires audit")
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
