"""Offline tests. External-worker cases launch only a local Python fixture."""
import contextlib
import io
import json
import shutil
import stat
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
import uuid
from pathlib import Path
from unittest.mock import call, patch

import swarm


def task(key, role, *deps):
    return dict(id=key, role=role, title=key, brief="inspect model", source="src", depends=list(deps))


WORKER = """
import json, sys
request = json.load(sys.stdin.buffer)
print(json.dumps(dict(
    summary=request['task']['role'],
    artifact=','.join(sorted(d['summary'] for d in request['upstream'].values())) or 'source note',
    evidence=[], limitations=['fixture']
)))
"""


def denied(code=5):
    error = PermissionError("access denied")
    error.winerror = code
    return error


class SwarmTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.gettempdir()) / ("swarm-" + uuid.uuid4().hex[:12])
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        self.out = self.root / ".runs"
        self.source = dict(id="src", title="文献", locator="p.1", url="https://example.org")
        self.tasks = [task("a", "reader"), task("b", "critic"), task("c", "modeler", "a", "b"),
                      task("d", "prover", "c"), task("e", "composer", "d")]
        self.catalog = self.root / "catalog.json"
        self.save()

    def save(self):
        self.catalog.write_text(json.dumps(dict(tasks=self.tasks, sources=[self.source])), encoding="utf-8")

    def cli(self, *args, expected=0):
        with patch.object(swarm, "ROOT", self.root), contextlib.redirect_stdout(io.StringIO()) as console:
            self.assertEqual(swarm.main(args), expected, console.getvalue())
        return console.getvalue()

    def launch(self, *args, expected=0):
        before = set(self.out.glob("*/manifest.json"))
        self.cli("run", *args, expected=expected)
        manifest, = set(self.out.glob("*/manifest.json")) - before
        return json.loads(manifest.read_bytes())["tasks"], manifest.parent

    def test_list_brief_and_task_closure(self):
        self.assertIn("composer", self.cli("list"))
        self.assertEqual(json.loads(self.cli("brief", "c"))["task"]["depends"], ["a", "b"])
        states, folder = self.launch("--demo", "--task", "c")
        self.assertEqual(set(states), {"a", "b", "c"})
        record = json.loads((folder / "draft-c.json").read_bytes())
        self.assertEqual(record["mode"], "demo")
        self.assertEqual(record["status"], "draft")
        self.assertIn("no LLM", record["draft"]["summary"])

    def test_parallel_then_join(self):
        barrier = threading.Barrier(2, timeout=5)

        def worker(_, request, timeout):
            if request["task"]["id"] in ("a", "b"):
                barrier.wait()
            if request["task"]["id"] == "c":
                self.assertEqual(set(request["upstream"]), {"a", "b"})
            return swarm.demo(request)

        with patch.object(swarm, "invoke", worker):
            states, _ = self.launch("--demo", "--workers", "2")
        self.assertEqual(states["e"]["status"], "draft")

    def test_external_subprocess(self):
        _, folder = self.launch("--task", "c", "--agent", sys.executable, "-c", WORKER)
        result = json.loads((folder / "draft-c.json").read_bytes())
        self.assertEqual(result["mode"], "external")
        self.assertEqual(result["draft"]["artifact"], "critic,reader")

    def test_worker_cannot_silently_replace_evidence(self):
        script = """print('{"evidence":["source"],"evidence":[]}')"""
        with self.assertRaises(ValueError):
            swarm.invoke([sys.executable, "-c", script], {}, 5)

    @patch.object(swarm.time, "sleep")
    def test_publish_retries_only_replace(self, sleep):
        path = self.root / "manifest.json"
        pending = path.with_suffix(".json.part")
        attempts = [denied(), denied(), path]
        with patch.object(Path, "write_bytes", autospec=True) as write, \
                patch.object(Path, "replace", autospec=True, side_effect=attempts) as replace:
            swarm.publish_local(path, b"new")
        write.assert_called_once_with(pending, b"new")
        self.assertEqual(replace.call_args_list, [call(pending, path)] * 3)
        self.assertEqual(sleep.call_args_list, [call(.01), call(.02)])

    @patch.object(swarm.time, "sleep")
    def test_publish_exhaustion_preserves_both_files(self, sleep):
        path = self.root / "manifest.json"
        path.write_bytes(b"old")
        errors = [denied() for _ in range(5)]
        with patch.object(Path, "replace", side_effect=errors) as replace, \
                self.assertRaises(PermissionError) as caught:
            swarm.publish_local(path, b"new")
        self.assertEqual(replace.call_count, 5)
        self.assertIs(caught.exception, errors[-1])
        self.assertEqual(sleep.call_args_list, [call(.01), call(.02), call(.04), call(.08)])
        self.assertEqual(path.read_bytes(), b"old")
        self.assertEqual(path.with_suffix(".json.part").read_bytes(), b"new")

    @patch.object(swarm.time, "sleep")
    def test_publish_propagates_other_errors_immediately(self, sleep):
        path = self.root / "manifest.json"
        other = OSError("not a permission error")
        other.winerror = 5
        for error in (PermissionError(), denied(32), other, FileNotFoundError(), KeyboardInterrupt()):
            with self.subTest(error=error), patch.object(Path, "replace", side_effect=error) as replace:
                with self.assertRaises(type(error)) as caught:
                    swarm.publish_local(path, b"new")
                self.assertIs(caught.exception, error)
                replace.assert_called_once_with(path)
        with patch.object(Path, "write_bytes", side_effect=denied()) as write, \
                patch.object(Path, "replace") as replace, self.assertRaises(PermissionError):
            swarm.publish_local(path, b"new")
        write.assert_called_once_with(b"new")
        replace.assert_not_called()
        sleep.assert_not_called()

    def test_interrupt_preserves_completed_dependencies_for_reuse(self):
        def interrupt(agent, request, timeout):
            if request["task"]["id"] == "c":
                raise KeyboardInterrupt()
            return swarm.demo(request)

        with patch.object(swarm, "invoke", interrupt), self.assertRaises(KeyboardInterrupt):
            self.cli("run", "--demo", "--task", "c")
        manifest, = self.out.glob("*/manifest.json")
        partial = json.loads(manifest.read_bytes())
        self.assertEqual(set(partial["tasks"]), {"a", "b"})
        self.assertEqual(partial["unfinished"], ["c"])
        with patch.object(swarm, "invoke", wraps=swarm.invoke) as calls:
            _, folder = self.launch("--demo", "--reuse", "--task", "c")
        self.assertEqual([c.args[1]["task"]["id"] for c in calls.call_args_list], ["c"])
        self.assertEqual(json.loads((folder/"manifest.json").read_bytes())["unfinished"], [])
        self.assertFalse(list(folder.glob("*.part")))

    def test_failed_branch_does_not_stop_independent_work(self):
        worker = WORKER.replace("print(json", "if request['task']['id'] == 'a': sys.exit(2)\nprint(json")
        states, folder = self.launch("--agent", sys.executable, "-c", worker, expected=1)
        self.assertEqual(states["a"]["status"], "failed")
        self.assertEqual(states["b"]["status"], "draft")
        for key in "cde":
            self.assertEqual(states[key]["status"], "blocked")
            self.assertFalse((folder / f"draft-{key}.json").exists())

    def test_invalid_result_and_timeout(self):
        for script, delay in [("print('not JSON')", "5"), ("print('{\"status\":\"verified\"}')", "5"),
                              ("import time; time.sleep(5)", "0.1")]:
            with self.subTest(script=script):
                states, _ = self.launch("--task", "a", "--timeout", delay,
                                        "--agent", sys.executable, "-c", script, expected=1)
                self.assertEqual(states["a"]["status"], "failed")

    def test_oversize_rejected_before_exit_without_blocking_other_branches(self):
        worker = WORKER.replace("print(json", """
if request['task']['id'] == 'a':
    import time
    sys.stdout.buffer.write(b'x' * 1_048_577)
    sys.stdout.flush()
    time.sleep(10)
print(json""")
        states, folder = self.launch("--timeout", "3", "--workers", "2", "--agent",
                                     sys.executable, "-c", worker, expected=1)
        self.assertEqual(states["a"], {"status": "failed", "detail": "worker output exceeds 1 MiB"})
        self.assertFalse((folder / "draft-a.json").exists())
        self.assertEqual(states["b"]["status"], "draft")
        self.assertEqual([states[k]["status"] for k in "cde"], ["blocked"] * 3)

    def test_response_at_byte_limit_and_noisy_stderr(self):
        script = """
import sys
sys.stdin.buffer.read()
sys.stderr.buffer.write(b'noise' * 240_000)
sys.stdout.buffer.write(b'{}'.ljust(1_048_576))
"""
        self.assertEqual(swarm.invoke([sys.executable, "-c", script], {}, 5), {})

    def test_timeout_applies_while_worker_ignores_large_input(self):
        # A synchronous stdin write on Windows used to wait until the worker exited.
        marker = self.root / "finished"
        script = ("import time, pathlib; time.sleep(1.5); "
                  f"pathlib.Path({str(marker)!r}).touch()")
        with self.assertRaisesRegex(ValueError, "timed out"):
            swarm.invoke([sys.executable, "-c", script], {"note": "x" * 131_072}, .25)
        self.assertFalse(marker.exists())

    def test_worker_io_thread_exhaustion_is_a_task_failure(self):
        with patch.object(swarm.Thread, "start", side_effect=RuntimeError("thread unavailable")):
            with self.assertRaisesRegex(ValueError, "cannot start worker I/O thread"):
                swarm.invoke([sys.executable, "-c", WORKER], {}, 5)

    def test_reuse_checks_requests_and_upstream_content(self):
        self.launch("--demo")
        with patch.object(swarm, "invoke", side_effect=AssertionError("cache miss")):
            self.launch("--demo", "--reuse")
        self.tasks[0]["brief"] = "different question"
        self.save()
        with patch.object(swarm, "invoke", wraps=swarm.invoke) as call:
            self.launch("--demo", "--reuse", "--task", "c")
            self.assertEqual([c.args[1]["task"]["id"] for c in call.call_args_list], ["a", "c"])

    def test_catalog_rejects_cycles_unknown_dependencies_and_unsafe_ids(self):
        for bad in [task("z", "reader", "z"), task("z", "reader", "missing"),
                    task("../z", "reader"), task("a", "reader")]:
            with self.subTest(task=bad):
                self.tasks.append(bad)
                self.save()
                with self.assertRaises(ValueError):
                    swarm.load_catalog(self.catalog)
                self.tasks.pop()

    def test_is_link_distinguishes_surrogates_from_cloud_reparse_points(self):
        self.assertFalse(swarm.is_link(self.root))
        self.assertFalse(swarm.is_link(self.root / "missing"))
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        rp = lambda tag: SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=reparse, st_reparse_tag=tag)
        with patch.object(swarm.stat, "FILE_ATTRIBUTE_REPARSE_POINT", reparse, create=True):
            for info, expected in ((rp(0x9000001A), False), (rp(0xA0000003), True), (rp(0xA000000C), True),
                                   (SimpleNamespace(st_mode=stat.S_IFLNK), True)):
                with patch.object(Path, "lstat", return_value=info):
                    self.assertIs(swarm.is_link(self.root), expected)
            with patch.object(Path, "lstat", return_value=rp(0)), \
                    patch.object(swarm.os.path, "isjunction", return_value=True, create=True):
                self.assertTrue(swarm.is_link(self.root))

    def test_run_rejects_bool_and_invalid_workers_or_timeout(self):
        tasks, sources = swarm.load_catalog(self.catalog)
        for kwargs in (dict(workers=True), dict(workers=0), dict(workers=1.5),
                       dict(timeout=True), dict(timeout=0), dict(timeout=-1), dict(timeout=float("nan")), dict(timeout=float("inf"))):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                swarm.run({"a": tasks["a"]}, sources, self.out, **kwargs)

    def test_reuse_ignores_vanished_junction_and_oversized_caches(self):
        _, folder = self.launch("--demo", "--task", "a")
        cached = folder / "draft-a.json"
        orig_glob, orig_stat, orig_lstat = Path.glob, Path.stat, Path.lstat
        only_cached = lambda p, pat, *a, **k: [cached] if pat == "*/draft-a.json" else orig_glob(p, pat, *a, **k)
        def run_reuse(stat_fn=orig_stat, lstat_fn=orig_lstat, expect_calls=1):
            with patch.object(Path, "glob", only_cached), patch.object(Path, "stat", stat_fn), \
                    patch.object(Path, "lstat", lstat_fn), patch.object(swarm, "invoke", wraps=swarm.invoke) as calls:
                states, _ = self.launch("--demo", "--reuse", "--task", "a")
            self.assertEqual(states["a"]["status"], "draft")
            self.assertEqual(len(calls.call_args_list), expect_calls)
        def vanished(p, *a, **k):
            if p == cached:
                raise FileNotFoundError(2, "vanished", str(p))
            return orig_stat(p, *a, **k)
        run_reuse(stat_fn=vanished)
        for fake in (SimpleNamespace(st_mode=stat.S_IFREG, st_size=2 * swarm.MAX_RESPONSE + 1, st_mtime_ns=0),
                     SimpleNamespace(st_mode=stat.S_IFIFO, st_size=10, st_mtime_ns=0)):
            run_reuse(stat_fn=lambda p, *a, fs=fake, **k: fs if p == cached else orig_stat(p, *a, **k))
        reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        rp = lambda tag: SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=reparse, st_reparse_tag=tag)
        with patch.object(swarm.stat, "FILE_ATTRIBUTE_REPARSE_POINT", reparse, create=True):
            run_reuse(lstat_fn=lambda p: rp(0xA0000003) if p == folder else orig_lstat(p), expect_calls=1)
            run_reuse(lstat_fn=lambda p: rp(0x9000001A) if p == folder else orig_lstat(p), expect_calls=0)

    def test_reuse_rejects_linked_or_unreadable_root_before_starting_workers(self):
        tasks, sources = swarm.load_catalog(self.catalog)
        original = Path.lstat
        for entry in (SimpleNamespace(st_mode=stat.S_IFLNK), denied()):
            def root_info(path, *args, **kwargs):
                if path != self.out:
                    return original(path, *args, **kwargs)
                if isinstance(entry, OSError):
                    raise entry
                return entry

            with self.subTest(entry=entry), patch.object(Path, "lstat", root_info), patch.object(swarm, "invoke") as worker:
                with self.assertRaises((ValueError, PermissionError)):
                    swarm.run({"a": tasks["a"]}, sources, self.out, reuse=True)
                worker.assert_not_called()
            self.assertFalse(self.out.exists())

    def test_reuse_falls_back_on_cache_listing_error(self):
        self.launch("--demo", "--task", "a")
        original = Path.glob

        def fail(path, pattern, *args, **kwargs):
            if path == self.out and pattern == "*/draft-a.json":
                raise denied()
            return original(path, pattern, *args, **kwargs)

        with patch.object(Path, "glob", fail), patch.object(swarm, "invoke", wraps=swarm.invoke) as worker:
            states, _ = self.launch("--demo", "--reuse", "--task", "a")
        self.assertEqual((states["a"]["status"], worker.call_count), ("draft", 1))


if __name__ == "__main__":
    unittest.main()
