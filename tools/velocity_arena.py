"""Search for velocity cutoffs in adversarial pairs of local processes."""

import argparse
import json
import multiprocessing as mp
import os
from queue import Empty
import time


def census(d):
    """Compare the original rational velocities on a common denominator."""
    accepted, rejected = {}, {}
    for p in range(256):
        for q in range(256):
            # G=(p+q)/256, E=(p+q)*256/(65536+pq). Never divide by E.
            g = (p + q) * (65536 + p*q)
            e = (p + q) * 65536
            bucket = accepted if abs(g-e)*d <= e else rejected
            bucket.setdefault(p*q, []).append((p, q))
    return accepted, rejected


def propose(channel):
    lo, hi = 0, 255**2
    while lo <= hi:
        threshold = (lo + hi) // 2
        channel.send(threshold)
        counterexample = channel.recv()
        if counterexample is None:
            return threshold
        p, q, should_accept = counterexample
        if should_accept:
            lo = p*q
        else:
            hi = p*q - 1
    raise ValueError("No single cutoff separates the observations")


def challenge(d, channel):
    accepted, rejected = census(d)
    lower, upper = max(accepted), min(rejected)-1
    if lower > upper:
        raise ValueError("No separating threshold")
    trace = []
    while True:
        t = channel.recv()
        if t < lower:
            witness = (*accepted[lower][0], True)
        elif t > upper:
            witness = (*rejected[upper+1][0], False)
        else:
            channel.send(None)
            break
        trace.append([t, *witness])
        channel.send(witness)
    canonical = 65536 // d
    if not lower <= canonical <= upper:
        raise AssertionError("Algebraic rule disagrees with the reference")
    return dict(denominator=d, learned=t, equivalent_thresholds=[lower, upper],
                canonical=canonical, accepted=sum(map(len, accepted.values())),
                plus_one_false_accepts=rejected.get(canonical+1, []), trace=trace)


def worker(role, d, pipe, barrier, results):
    with pipe:
        ready = time.monotonic_ns()
        barrier.wait(timeout=90)
        answer = propose(pipe) if role == "proposer" else challenge(d, pipe)
        results.put((os.getpid(), ready, time.monotonic_ns(), role, d, answer))


def run(teams):
    if type(teams) is not int or not 1 <= teams <= 50:
        raise ValueError("Expected 1 to 50 pairs")
    ctx = mp.get_context("spawn")
    barrier, results = ctx.Barrier(2*teams), ctx.Queue()
    procs, rows, proposals, ids = [], {}, {}, set()
    latest_ready, first_finish = 0, float("inf")
    try:
        for i in range(teams):
            # A power of two exercises gaps between reachable products.
            d = 256 if i == 49 else 100*(i+1)
            for role, pipe in zip(("proposer", "critic"), ctx.Pipe()):
                proc = ctx.Process(target=worker, args=(role, d, pipe, barrier, results))
                proc.start()
                pipe.close()
                procs.append(proc)
        deadline = time.monotonic() + 120
        while len(ids) < 2*teams:
            try:
                pid, ready, end, role, d, result = results.get(timeout=0.5)
            except Empty:
                if any(p.exitcode not in (0, None) for p in procs):
                    raise RuntimeError("A worker failed")
                if time.monotonic() > deadline:
                    raise TimeoutError("Workers did not complete")
                continue
            ids.add(pid)
            latest_ready = max(latest_ready, ready)
            first_finish = min(first_finish, end)
            (rows if role == "critic" else proposals)[d] = result
        for proc in procs:
            proc.join(timeout=5)
            if proc.exitcode != 0:
                raise RuntimeError("Worker failed to shut down cleanly")
    finally:
        for proc in procs:
            if proc.is_alive():
                proc.terminate()
                proc.join()
        results.close()
    if latest_ready > first_finish or set(rows) != set(proposals) or len(rows) != teams:
        raise RuntimeError("Incomplete concurrency evidence")
    if any(proposals[d] != rows[d]["learned"] for d in rows):
        raise RuntimeError("Disagreement between proposer and critic")
    return dict(scope="Local Python processes, finite exact arithmetic. No language models or formal proof.",
                concurrent_processes=len(ids), pairs=teams, grid_size=65536,
                criterion="|G-E| * denominator <= E", total_comparisons=teams*65536,
                detected_plus_one=sum(bool(row["plus_one_false_accepts"]) for row in rows.values()),
                budgets=[rows[d] for d in sorted(rows)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=int, default=1, choices=range(1, 51), metavar="1..50")
    args = parser.parse_args()
    print(json.dumps(run(args.pairs), indent=2))
