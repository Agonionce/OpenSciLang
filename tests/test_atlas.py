"""Offline catalog, dispatch and submission tests using synthetic fixtures."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import contribute
import swarm


def fixture(size):
    tracks = [
        dict(id="wave", field="测试力学", title="波动方程", question="检查传播速度"),
        dict(id="heat", field="测试热学", title="热传导", question="检查边界条件"),
    ]
    tasks, sources = [], []
    for i in range(size):
        track = tracks[i % 2]["id"]
        sources.append(dict(id=f"paper-{i}", title=f"Paper number {i}", year=1980+i%40,
                            url=f"https://example.org/10.test/DOI-{i}", locator=f"§{i}"))
        tasks.append(dict(id=f"{track}-{i}", source=f"paper-{i}", track=track,
                          role=("reader", "critic", "modeler")[i % 3], depends=[],
                          title=f"测试候选 {i}", brief=f"assumptions and limits {i}", issue=10))
    return dict(tracks=tracks, sources=sources, tasks=tasks)


class AtlasTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=swarm.ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.catalog = self.root / "catalog.json"
        self.atlas = self.root / "atlas.json"
        self.core = dict(
            sources=[dict(id="book", title="Textbook", url="https://example.org", locator="§1")],
            tasks=[dict(id="seed", role="reader", depends=[], source="book",
                        title="Seed", brief="Read the book", issue=1)],
            atlas="atlas.json",
        )
        self.save(fixture(65))

    def save(self, data):
        self.catalog.write_text(json.dumps(self.core), encoding="utf-8")
        self.atlas.write_text(json.dumps(data), encoding="utf-8")

    def cli(self, *args):
        out = io.StringIO()
        with patch.object(swarm, "ROOT", self.root), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(swarm.main(args), 0)
        return out.getvalue()

    def test_browse_10000_sources(self):
        self.save(fixture(10000))
        self.assertEqual(len(self.cli("list").splitlines()), 20)
        page = json.loads(self.cli("list", "--limit", "100", "--page", "101", "--json"))
        self.assertEqual((page["total"], page["pages"]), (10001, 101))
        self.assertEqual([row["id"] for row in page["tasks"]], ["heat-9999"])
        self.assertEqual([t["count"] for t in json.loads(self.cli("tracks", "--json"))],
                         [1, 5000, 5000])

    def test_combined_filters_and_brief(self):
        page = json.loads(self.cli("list", "--track", "wave", "--role", "reader", "--json",
                                   "-q", "paper 1986 10.test/doi-6 波动方程"))
        self.assertEqual([row["id"] for row in page["tasks"]], ["wave-6"])
        self.assertEqual(self.cli("list", "--track", "featured").splitlines()[0].split()[0], "seed")
        request = json.loads(self.cli("brief", "wave-6"))
        self.assertEqual(request["task"]["track_info"]["field"], "测试力学")
        self.assertEqual(request["source"]["locator"], "§6")
        self.assertEqual(request["coordination"]["claim"], "/claim wave-6")
        self.assertIn("machine-generated", request["instruction"])

    def test_brief_lists_local_records_without_parsing_or_forwarding_them(self):
        for task_id in ("seed", "wave-6"):
            folder = self.root / "contributions" / task_id
            folder.mkdir(parents=True)
            for name in ("second.json", "first.json", "invalid_name.json", "ignored.txt"):
                (folder / name).write_text("private draft content", encoding="utf-8")
            (folder / "folder.json").mkdir()
            output = self.cli("brief", task_id)
            self.assertNotIn("private draft content", output)
            self.assertEqual(json.loads(output)["local_contributions"], [
                f"contributions/{task_id}/first.json", f"contributions/{task_id}/second.json",
            ])
        self.assertEqual(json.loads(self.cli("brief", "heat-1"))["local_contributions"], [])
        tasks, sources = swarm.load_catalog(self.catalog)
        self.assertNotIn("local_contributions", swarm.brief(tasks["seed"], sources, {}))
        with self.assertRaises(ValueError):
            swarm.local_contributions("../other")

    def test_default_is_featured_and_explicit_selection_works(self):
        output = self.cli("run", "--demo")
        self.assertIn("3 workers", output)
        self.assertIn("seed: draft", output)
        self.assertNotIn("wave-", output)
        output = self.cli("run", "--demo", "--task", "wave-6", "heat-3")
        self.assertIn("wave-6: draft", output)
        self.assertIn("heat-3: draft", output)
        self.assertNotIn("seed: draft", output)

    def test_hundred_tasks_including_dependencies_at_worker_limit(self):
        atlas = fixture(100)
        atlas["tasks"][0]["depends"] = [t["id"] for t in atlas["tasks"][1:]]
        self.save(atlas)
        output = self.cli("run", "--demo", "--task", "wave-0", "--workers", "100")
        self.assertIn("100 workers", output)
        self.assertEqual(output.count(": draft"), 100)
        self.assertTrue(output.rstrip().endswith("wave-0: draft"))

    def test_excess_workers_rejected_before_launch(self):
        with patch.object(swarm, "invoke") as worker, self.assertRaises(SystemExit):
            self.cli("run", "--workers", "101", "--agent", "unused")
        worker.assert_not_called()
        self.assertFalse((self.root / ".runs").exists())

    def test_batch_limit_precedes_launch_and_counts_dependencies(self):
        atlas = fixture(101)
        atlas["tasks"][0]["depends"] = [t["id"] for t in atlas["tasks"][1:]]
        self.save(atlas)
        with patch.object(swarm, "invoke") as worker, self.assertRaises(SystemExit):
            self.cli("run", "--task", "wave-0", "--agent", "unused")
        worker.assert_not_called()
        self.assertFalse((self.root / ".runs").exists())

    def test_reject_unsafe_paths_unknown_tracks_and_duplicate_sources(self):
        for replacement in [dict(track="missing"), dict(id="seed"), dict(source="paper-1"), dict(issue=0),
                            dict(id="../path"), dict(brief=" ")]:
            with self.subTest(replacement=replacement):
                atlas = fixture(3)
                atlas["tasks"][0].update(replacement)
                self.save(atlas)
                with self.assertRaises(ValueError):
                    swarm.load_catalog(self.catalog)
        atlas = fixture(2)
        atlas["sources"][0]["url"] = "https://doi.org/10.1234/Record"
        atlas["sources"][1]["url"] = "https://doi.org/10.1234/%72ecord"
        self.save(atlas)
        with self.assertRaisesRegex(ValueError, "duplicate atlas DOI"):
            swarm.load_catalog(self.catalog)
        self.core["atlas"] = "../another.json"
        self.save(fixture(2))
        with self.assertRaises(ValueError):
            swarm.load_catalog(self.catalog)

    def test_shared_issue_and_submission_source(self):
        tasks, sources = swarm.load_catalog(self.catalog)
        raw = dict(task="wave-0", source="paper-0", status="draft", mode="external",
                   draft=dict(summary="summary", artifact="example", evidence=["§0"], limitations=["units"]))
        draft = self.root / "draft.json"
        draft.write_text(json.dumps(raw), encoding="utf-8")
        with patch.object(contribute, "ROOT", self.root), contextlib.redirect_stdout(io.StringIO()):
            contribute.export(draft, "test", "proposal", tasks)
            contribute.audit(tasks, sources)
            tasks["wave-0"]["issue"] = 1
            with self.assertRaises(ValueError):
                contribute.audit(tasks, sources)
            tasks["wave-0"]["issue"] = 10
            tasks["wave-0"]["source"] = "paper-1"
            with self.assertRaises(ValueError):
                contribute.audit(tasks, sources)
