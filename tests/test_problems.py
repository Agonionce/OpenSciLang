import json
import unittest
from fractions import Fraction
from itertools import product

from openscilang.problems import PROBLEMS, evaluate, solve, variant


class ProblemTests(unittest.TestCase):
    def test_bilingual_prompts_are_portable(self):
        self.assertEqual(set(PROBLEMS), {"x024", "velocity", "threshold"})
        for problem in [*PROBLEMS.values(), variant(42)]:
            self.assertEqual(json.loads(json.dumps(problem)), problem)
            self.assertTrue(problem["source"].startswith("https://"))
            self.assertTrue(problem.keys().isdisjoint({"witness", "mismatches", "answer"}))
            for language in ("en", "zh"):
                self.assertTrue(problem["scope_" + language])
                prompt = problem["prompt_" + language]
                if problem["id"] == "x024":
                    for term in ("k/256", "1/2", "1/4"):
                        self.assertIn(term, prompt)
                else:
                    for term in ("p/256", "q/256", "(a + b)/(1 + a*b)", "255",
                                 str(problem["denominator"]), str(problem["threshold"])):
                        self.assertIn(term, prompt)

    def test_exact_splits(self):
        problem = PROBLEMS["x024"]
        for k in range(257):
            q = Fraction(k, 256)
            self.assertEqual(evaluate(problem, [k]), {
                "expected": f"({q / 2}, {(1 - q) / 2})",
                "actual": "(1/4, 1/4)",
                "mismatch": q != Fraction(1, 2),
            })
        self.assertEqual(solve(problem), {"tested": 257, "mismatches": 256, "witness": [0]})

    def test_velocity_examples_against_rational_formulas(self):
        for problem in [PROBLEMS["velocity"], PROBLEMS["threshold"], variant(4)]:
            for p, q in [(0, 0), (0, 255), (5, 13), (6, 11), (16, 16), (6, 179), (255, 255)]:
                a, b = Fraction(p, 256), Fraction(q, 256)
                g, e = a + b, (a + b) / (1 + a * b)
                required = abs(g - e) <= e / problem["denominator"]
                proposed = p * q <= problem["threshold"]
                self.assertEqual(evaluate(problem, [p, q]), {
                    "expected": "accept" if required else "reject",
                    "actual": "accept" if proposed else "reject",
                    "mismatch": required != proposed,
                })

    def test_exhaustion_matches_independent_single_input_grading(self):
        for problem, count, witness in [
            (PROBLEMS["velocity"], 8, [1, 66]),
            (PROBLEMS["threshold"], 0, None),
            (variant(0), 8, [2, 152]),  # false acceptance
            (variant(1), 0, None),     # equivalent on this grid
            (variant(4), 2, [6, 179]),  # false rejection
        ]:
            with self.subTest(problem=problem["id"]):
                failures = [[p, q] for p, q in product(range(256), repeat=2)
                            if evaluate(problem, [p, q])["mismatch"]]
                self.assertEqual(len(failures), count)
                self.assertEqual(failures[0] if failures else None, witness)
                self.assertEqual(solve(problem), {
                    "tested": 65536, "mismatches": count, "witness": witness,
                })

    def test_reproducible_variants(self):
        for seed in (0, 1, 4, 42, 2_147_483_647):
            self.assertEqual(variant(seed), variant(seed))
        problem = variant(42)
        self.assertEqual(problem["id"], "variant-42")
        self.assertEqual((problem["denominator"], problem["threshold"]), (164, 398))
        self.assertEqual(solve(problem)["witness"], [3, 133])
        for seed in (-1, 2_147_483_648, True, None, "42", 42.0):
            with self.assertRaises(ValueError):
                variant(seed)

    def test_input_validation(self):
        for inputs in (None, "1", (0,), [], [1, 1], [-1], [257], [False], [1.0], ["5"]):
            with self.assertRaises(ValueError):
                evaluate(PROBLEMS["x024"], inputs)
        for inputs in ((1, 2), [0], [1, 2, 3], [0, -1], [256, 0], [0, True], [1.0, 3]):
            with self.assertRaises(ValueError):
                evaluate(PROBLEMS["velocity"], inputs)
        for problem in (None, {}, {"id": "unknown"}, {"id": "velocity"},
                        dict(PROBLEMS["velocity"], denominator=0),
                        dict(PROBLEMS["threshold"], threshold=False)):
            with self.assertRaises(ValueError):
                evaluate(problem, [0, 0])
            with self.assertRaises(ValueError):
                solve(problem)
