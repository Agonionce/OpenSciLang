"""Validate our local, text-only Inspect receipts. No Inspect or provider imports."""

import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
VERSION = "research-1.0"
SOURCE_LIMIT = 4 * 1024**2
SURROGATES = re.compile(r"[\ud800-\udfff]")


def questions(lang):
    if lang not in ("en", "zh"):
        raise ValueError("Use en or zh / 请选择 en 或 zh")
    raw = subprocess.check_output(["node", "attempts.cjs", "tasks", lang], cwd=ROOT)
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows) != 6 or len({q["id"] for q in rows}) != 6 or any(
        q["metadata"]["version"] != VERSION or q["metadata"]["lang"] != lang
        or q["metadata"]["level"] not in (2, 3, 4) for q in rows
    ):
        raise ValueError("Expected six Research 1.0 tasks / 需要六道 Research 1.0 题目")
    return rows


def line(record):
    text = json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
    text = SURROGATES.sub(lambda match: f"\\u{ord(match.group(0)):04x}", text)
    return text.encode("utf-8")


def unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON key / 重复的 JSON 键")
    return data


def export(lang, source, output):
    source, output = Path(source), Path(output)
    if source.suffix != ".jsonl" or source.is_symlink() or not source.is_file():
        raise ValueError("Expected local receipts (.jsonl, ≤4 MiB) / 只接受本地回执")
    with source.open("rb") as stream:
        content = stream.read(SOURCE_LIMIT + 1)
    if len(content) > SOURCE_LIMIT:
        raise ValueError("Expected local receipts (.jsonl, ≤4 MiB) / 只接受本地回执")
    tasks = {q["id"]: q for q in questions(lang)}
    result = {}
    for number, raw in enumerate(content.splitlines(), 1):
        record = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise ValueError(f"Invalid receipt / 回执无效 (#{number})")
        key = record["id"]
        if key not in tasks or key in result:
            raise ValueError(f"Unknown or repeated task / 题目未知或重复 (#{number})")
        field = "reply" if "reply" in record else "error"
        if (set(record) != {"id", "input", "metadata", "epoch", field}
                or type(record["epoch"]) is not int or record["epoch"] != 1
                or record["input"] != tasks[key]["input"]
                or record["metadata"] != tasks[key]["metadata"]
                or type(record["metadata"]["level"]) is not int
                or not isinstance(record[field], str)
                or field == "error" and record[field] not in ("error", "timeout")):
            raise ValueError(f"Unexpected task, epoch or output / 题面、轮次或输出不符 (#{number})")
        # Keep the entire reply as a string, including whitespace and malformed JSON.
        row = line({"id": key, "lang": lang, "version": VERSION, field: record[field]})
        if len(row) - 1 > 524288:
            raise ValueError(f"Row exceeds 512 KiB / 单行超限 (#{number})")
        result[key] = row

    # Missing samples stay absent. The offline checker counts all six tasks.
    payload = b"".join(result[k] for k in tasks if k in result)
    if len(payload) > 3 * 1024**2:
        raise ValueError("Export exceeds 3 MiB / 导出超限")
    with output.open("xb") as file:
        file.write(payload)
    return len(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lang", choices=["en", "zh"])
    parser.add_argument("receipts", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        count = export(args.lang, args.receipts, args.output)
    except (OSError, ValueError, RecursionError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(f"{count}/6 → {args.output}")


if __name__ == "__main__":
    main()
