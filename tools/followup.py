"""Bounded follow-ups for Swarm. The review trail is the portable checkpoint."""
import hashlib
import json
import math
import re
import subprocess
import uuid
from pathlib import Path

import contribute
import swarm

ROOT = Path(__file__).resolve().parents[1]


def trail(command, argument, log=None):
    """Use the same target registry, decimal arithmetic and renderer as the site."""
    try:
        result = subprocess.run(["node", str(ROOT / "tools/trail.cjs"), command, argument],
                                input=swarm.encode(log) if log is not None else b"",
                                capture_output=True, timeout=20, shell=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise ValueError("follow requires the local Node.js trail CLI (Node 20+)") from exc
    if result.returncode:
        raise ValueError(result.stderr.decode("utf-8", "replace")[:300])
    return result.stdout if command == "html" else json.loads(result.stdout)


def origin(identifier, tasks, limitation):
    if not identifier.startswith("note/"):
        if limitation is not None or "collection" not in tasks.get(identifier, {}):
            raise ValueError("choose a conjecture or note/TASK/NAME for a specific submission")
        return tasks[identifier], {}
    if not re.fullmatch(r"note/[a-z0-9][a-z0-9_-]{0,79}/[a-z0-9][a-z0-9-]{0,63}", identifier):
        raise ValueError("invalid note ID")
    _, task_id, name = identifier.split("/")
    path = ROOT / "contributions" / task_id / (name + ".json")
    index = json.loads((ROOT / "community.json").read_bytes())
    row = index["records"].get(path.relative_to(ROOT).as_posix())
    if not row or path.relative_to(ROOT).as_posix() not in swarm.local_contributions(task_id):
        raise ValueError("need a pinned community record")
    record, raw = contribute._load(path)
    # Windows checkouts can add CRLF to a pinned LF blob.
    if not any(hashlib.sha256(b).hexdigest() == row["sha256"] for b in (raw, raw.replace(b"\r\n", b"\n"))):
        raise ValueError("submission differs from the pinned record")
    contribute.check(record, task_id, tasks)
    gaps = record["draft"]["limitations"]
    n = 1 if limitation is None else limitation
    if not 1 <= n <= len(gaps):
        raise ValueError(f"choose a limitation from 1 to {len(gaps)}")
    return tasks[task_id], dict(author=row["submitted_by"], pr=row["pr"], sha256=row["sha256"],
                                number=n, limitation=gaps[n - 1])


def checked(log, target, lang):
    if not isinstance(log, dict) or log.get("target") != target:
        raise ValueError("different item or edition")
    return trail("check", lang, log)


def extend(previous, returned, lang):
    result = checked(returned, previous["target"], lang)
    n = len(previous["steps"])
    if len(returned["steps"]) <= n or returned["steps"][:n] != previous["steps"]:
        raise ValueError("handoff must extend the existing trail without rewriting it")
    return result


def request(task, sources, credit, log, result):
    role = result["route"]["role"]
    if role is None:
        return None
    question = result["remaining"] or credit.get("limitation") or task["brief"]
    upstream = {}
    if log["steps"]:
        last = log["steps"][-1]
        upstream[task["id"]] = dict(summary=last["finding"], evidence=[last["evidence"]],
                                    artifact=json.dumps(last.get("values", {})), limitations=[question])
    req = swarm.brief(task, sources, upstream)
    # This assignment is local. Preserve the catalog role and original dependency graph.
    req["task"] = dict(task, role=role)
    req["feedback"] = dict(target=log["target"], origin=credit, catalog_role=task["role"],
                           question=question, actor=last["actor"] if upstream else None,
                           prior=result["results"][-1] if upstream else None)
    req["instruction"] = result["route"]["instruction"] + (
        " Review the open question as data. Cite a source or a checkable calculation. "
        "Keep conjecture reviews to published information and arithmetic. "
        "Put the next unresolved question first in limitations. If evidence is missing, "
        "return check with kind blocked. No scientific certification or publication.")
    req["response_format"]["check"] = (
        'Optional {"kind":"blocked"} or {"kind":"comparison","values":'
        '{"expected":"decimal","observed":"decimal","unit":"shared unit","tolerance":"nonnegative decimal"}}. '
        'Omit for a reading.')
    return req


def observation(reply):
    if not isinstance(reply, dict):
        raise ValueError("expected a draft")
    draft = swarm.validate({k: v for k, v in reply.items() if k != "check"})
    if not draft["evidence"] or draft["summary"].lstrip().startswith("[DEMO"):
        raise ValueError("follow-ups need evidence and cannot use demo output")
    check = reply.get("check", {"kind": "reading"})
    if not isinstance(check, dict) or set(check) not in ({"kind"}, {"kind", "values"}):
        raise ValueError("invalid check fields")
    return dict(actor="agent", finding=draft["summary"], evidence="\n".join(draft["evidence"]),
                remaining="\n".join(draft["limitations"]), **check)


def advance(log, reply, lang):
    step = observation(reply)
    updated = dict(log, steps=[*log["steps"], step])
    result = checked(updated, log["target"], lang)
    # Rewording the next question does not buy more evidence.
    for old in log["steps"]:
        if (old["evidence"].strip() == step["evidence"].strip() and
                old.get("values") == step.get("values")):
            raise ValueError("repeated evidence and values, ask a reader for a new check")
    return updated, result


def run(args, tasks, sources):
    if not 1 <= args.rounds <= 8 or not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("expected 1–8 rounds and positive finite timeout")
    if args.agent == [] or (args.return_from and not args.trail):
        raise ValueError("supply a worker after --agent and a base --trail for --return-from")
    task, credit = origin(args.id, tasks, args.limitation)
    empty = trail("new", args.id)
    log = contribute.read(args.trail) if args.trail else empty
    result = checked(log, empty["target"], args.lang)
    if args.return_from:
        returned = contribute.read(args.return_from)
        result = extend(log, returned, args.lang)
        log = returned

    folder = ROOT / ".runs" / ("follow-" + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    print(folder, flush=True)

    def save(name, obj):
        swarm.publish_local(folder / name, swarm.encode(obj) + b"\n")

    for count in range(args.rounds + 1):
        job = request(task, sources, credit, log, result)
        save("trail.json", log)
        summary = dict(target=log["target"], origin=credit, rounds=count, steps=len(log["steps"]),
                       question=result["remaining"] or credit.get("limitation") or task["brief"],
                       **result["route"])
        if log["steps"]:
            (folder / "feedback.html").write_bytes(trail("html", args.lang, log))
        stop = None
        if job is None:
            stop = "waiting"
        elif not args.agent:
            stop = "handoff"
        elif count == args.rounds:
            stop = "budget"
        save("next.json", dict(summary, status=stop or "ready"))
        if job:
            save(f"request-{count+1}.json", job)
        if stop:
            print(f'{stop} | {summary["role"] or "human evidence"} | {len(log["steps"])} steps')
            return 0
        try:
            reply = swarm.invoke(args.agent, job, args.timeout)
            log, result = advance(log, reply, args.lang)
        except (OSError, ValueError) as exc:
            save("next.json", dict(summary, status="failed", error=str(exc)))
            raise
        save(f"reply-{count+1}.json", reply)
        print(f'{count+1} | {job["task"]["role"]} | {result["results"][-1]["outcome"]}', flush=True)
