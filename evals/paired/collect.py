"""Collect visible one-shot replies from a local llama.cpp server. Python 3.11+."""
import argparse
from hashlib import sha256
import http.client
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SETTINGS = dict(temperature=0, seed=42, max_tokens=3072, stream=False, cache_prompt=False)
TIMEOUT = 300


def questions(path):
    rows = [json.loads(line) for line in path.read_text("utf-8").splitlines()]
    seen = set()
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {"id", "input"} or
                not isinstance(row["id"], str) or not re.fullmatch("[a-z][a-z0-9-]{0,63}", row["id"]) or
                row["id"] in seen or not isinstance(row["input"], str) or not row["input"].strip()):
            raise ValueError("Expected unique task ids with one input string each")
        seen.add(row["id"])
    if not rows:
        raise ValueError("Empty task set")
    return rows


def generate(port, prompt):
    payload = dict(messages=[{"role": "user", "content": prompt}], **SETTINGS)
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=TIMEOUT)
    try:
        connection.request("POST", "/v1/chat/completions", json.dumps(payload).encode(),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            return {"status": "error"}
        data = json.loads(response.read(2**20))
        choice, = data["choices"]
        message = choice["message"]
        reply = message.get("content")
        if message.get("tool_calls") or message["role"] != "assistant":
            return {"status": "error"}
        if not isinstance(reply, str) or not reply.strip():
            return {"status": "missing"}
        # Only the visible message. Do not serialize reasoning fields or raw responses.
        stop = choice.get("finish_reason")
        status = {"stop": "complete", "length": "truncated"}.get(stop, "other")
        record = {"status": status, "reply": reply}
        for k in ("prompt_tokens", "completion_tokens"):
            n = data.get("usage", {}).get(k)
            if type(n) is int and n >= 0:
                record[k] = n
        return record
    except TimeoutError:
        return {"status": "timeout"}
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
        return {"status": "error"}
    finally:
        connection.close()


def collect(prompts, output, port):
    rows = questions(prompts)
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    failed = False
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            digest = sha256(row["input"].encode()).hexdigest()
            record = {"id": row["id"], "input_sha256": digest, **generate(port, row["input"])}
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")
            stream.flush()
            print(row["id"], record["status"], record.get("completion_tokens", "-"), flush=True)
            failed |= record["status"] != "complete"
    return int(failed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New file, e.g. local.jsonl")
    parser.add_argument("--prompts", type=Path, default=HERE / "prompts.jsonl")
    parser.add_argument("--port", default=8080, type=int)
    args = parser.parse_args()
    try:
        sys.exit(collect(args.prompts, args.output, args.port))
    except (ValueError, OSError) as error:
        parser.error(str(error))
