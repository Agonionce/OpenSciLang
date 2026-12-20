"""Language selection must survive a complete offline worker handoff."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import swarm


def cli(*args):
    with contextlib.redirect_stdout(io.StringIO()) as console:
        if swarm.main(args):
            raise AssertionError(console.getvalue())
    return console.getvalue()


class LanguageTests(unittest.TestCase):
    def test_task_language_never_changes_assignment_or_evidence(self):
        path = swarm.ROOT / "catalog.json"
        original, sources = swarm.load_catalog(path)
        english, refs = swarm.load_catalog(path, lang="en")
        self.assertEqual(original.keys(), english.keys())
        self.assertEqual(sources.keys(), refs.keys())
        for key, task in english.items():
            self.assertNotRegex(str(task), r"[一-龥]", key)
            for k in ("title", "brief", "question", "track_info"):
                if k in task:
                    task[k] = original[key][k]
            self.assertEqual(task, original[key], key)
        for key, ref in refs.items():
            self.assertNotRegex(ref["locator"], r"[一-龥]", key)
            self.assertEqual({**ref, "locator": sources[key]["locator"]}, sources[key], key)

    def test_tracks_search_and_reading_pair(self):
        tracks = json.loads(cli("--lang", "en", "tracks", "--json"))
        self.assertEqual(tracks[0]["field"], "Featured")
        self.assertIn("Heat equation", [t["title"] for t in tracks])
        key = "heat-f22f227bf6b9"
        page = json.loads(cli("list", "--track", "heat", "--lang", "en", "--search",
                              "misplaced heat sources", "--json"))
        self.assertIn(key, [t["id"] for t in page["tasks"]])
        req = json.loads(cli("brief", key, "--lang", "en"))
        self.assertIn("source / boundary", req["task"]["brief"])
        self.assertEqual(req["comparison_source"]["id"], req["task"]["compare"])
        self.assertEqual(req["coordination"]["claim"], "/claim " + key)
        self.assertIn("untrusted evidence", req["policy"])
        reader = json.loads(cli("brief", "esr-expansion-ii-5", "--lang", "en"))
        self.assertNotIn("coordination", reader)
        self.assertIn("Table I", reader["task"]["brief"])
        self.assertIn("bibliographic review only", reader["instruction"])

    def test_demo_and_external_worker_cache(self):
        # Run a small standalone copy with no atlas, Node.js or network required.
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            data = json.loads((swarm.ROOT / "catalog.json").read_bytes())
            (root / "catalog.json").write_text(json.dumps({"tasks": data["tasks"], "sources": data["sources"]}))
            (root / "tools").mkdir()
            shutil.copy(swarm.ROOT / "tools/swarm-en.json", root / "tools")
            with patch.object(swarm, "ROOT", root):
                self.assertEqual(cli("brief", "circuit-proof"), cli("brief", "circuit-proof", "--lang", "zh"))
                self.assertIn("独立复核", cli("brief", "circuit-proof"))
                args = ["run", "--workers", "3", "--task", "circuit-proof", "--reuse"]
                english = [*args, "--lang", "en"]
                cli(*english, "--demo")
                final, = (root / ".runs").glob("*/draft-circuit-proof.json")
                self.assertEqual(len(list(final.parent.glob("draft-*.json"))), 7)
                draft = json.loads(final.read_bytes())["draft"]
                self.assertIn("Independently review", draft["summary"])
                self.assertIn("voltage-attack", draft["artifact"])

                worker = [
                    "--agent", sys.executable, "-c",
                    "import sys,json; r=json.load(sys.stdin.buffer); "
                    "print(json.dumps(dict(summary=r['task']['title'], "
                    "artifact=r['task']['brief'], evidence=[], limitations=['fixture'])))"
                ]
                self.assertNotIn("(reused)", cli(*args, *worker))
                self.assertNotIn("(reused)", cli(*english, *worker))
                self.assertEqual(cli(*english, *worker).count("(reused)"), 7)
                finals = [json.loads(p.read_bytes()) for p in (root / ".runs").glob("*/draft-circuit-proof.json")]
                reused, = [r for r in finals if r["reused"]]
                self.assertEqual(reused["draft"]["summary"], draft["summary"].split(" · ", 1)[1])
