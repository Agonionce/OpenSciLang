"""Guard against a stale browser bundle or changes to the CLI's prompt templates."""
import unittest

from openscilang.cli import ask, questions
from tools.agent_data import MAX_SEED, OUTPUT, build, render


class AgentDataTests(unittest.TestCase):
    def test_generated_file_is_current(self):
        self.assertEqual(OUTPUT.read_text(encoding="utf-8"), render(),
                         "Refresh web/research/agent-data.js with python tools/agent_data.py")

    def test_all_browser_seeds_follow_cli(self):
        data = build()
        self.assertEqual(len(data["variants"]), MAX_SEED + 3)
        for seed in [None, *range(MAX_SEED + 1)]:
            problems = questions(seed)
            ids = ", ".join(p["id"] for p in problems)
            if seed is not None:
                self.assertEqual(data["variants"][seed:seed + 3], [
                    [p["denominator"], p["threshold"]] for p in problems
                ])
            for lang in ("en", "zh"):
                copy = data[lang]
                parts = [copy["instruction"].format(ids=ids)]
                for problem in problems:
                    body = copy["split"] if problem["id"] == "x024" else copy["velocity"].format(**problem)
                    parts.append(problem["id"] + "\n" + body)
                self.assertEqual("\n\n".join(parts), ask(problems, lang), (lang, seed))
