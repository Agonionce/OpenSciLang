"""Independent integer-table checks for the positive-class score API and CLI."""
from collections import Counter, defaultdict
from base64 import b64decode
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

from openscilang import from_precision_recall, __version__


def interval(text, exact):
    """Parse the displayed unit without going through a binary float."""
    if text is None:
        return (0, 1)
    unit = 100 if text.endswith("%") else 1
    number = text.removesuffix("%")
    score = Fraction(number) / unit
    places = len(number.partition(".")[2])
    radius = 0 if exact else Fraction(1, 2 * unit * 10**places)
    return (score - radius, score + radius)


def enumerate_tables(n, precision, recall, actual=None, accuracy=None, mode="rounded"):
    p, r, a = [interval(x, mode == "exact") for x in (precision, recall, accuracy)]
    tables = {}
    for positives in range(1, n):
        if actual is not None and positives != actual:
            continue
        for tp in range(positives + 1):
            if not r[0] <= Fraction(tp, positives) <= r[1]:
                continue
            for fp in range(n - positives + 1):
                if not p[0] <= Fraction(tp, tp + fp or 1) <= p[1]:
                    continue
                fn, tn = positives - tp, n - positives - fp
                if a[0] <= Fraction(tp + tn, n) <= a[1]:
                    tables.setdefault(tp + tn, set()).add((tp, fp, fn, tn))
    return tables


class PrecisionRecallTests(unittest.TestCase):
    def compare(self, n, p, r, **kwargs):
        tables = enumerate_tables(n, p, r, **kwargs)
        result = from_precision_recall(n, p, r, **kwargs)
        self.assertEqual(result.status, "compatible" if tables else "incompatible")
        self.assertEqual(result.count, sum(map(len, tables.values())))
        self.assertEqual(result.distinct, len(tables))
        self.assertEqual(result.min_correct, min(tables, default=None))
        self.assertEqual(result.max_correct, max(tables, default=None))
        if tables:
            self.assertIn(result.best, tables[max(tables)])
            self.assertIn(result.worst, tables[min(tables)])
        else:
            self.assertIsNone(result.best)
            self.assertIsNone(result.worst)
        for k in range(n + 1):
            self.assertIs(result.is_possible(k), k in tables)
            if k in tables:
                witness = result.witness(k)
                self.assertIn((witness.tp, witness.fp, witness.fn, witness.tn), tables[k])
            else:
                with self.assertRaises(ValueError):
                    result.witness(k)
        return result

    def test_exhaustive_small_integer_tables(self):
        for n, p, r, mode in product(range(2, 10), ["0", ".5", "80%", "1.00"],
                                     ["0%", "0.50", ".7", "1"], ["exact", "rounded"]):
            with self.subTest(n=n, p=p, r=r, mode=mode):
                self.compare(n, p, r, mode=mode)
                self.compare(n, p, r, actual=n // 2, accuracy=".5", mode=mode)

    def test_noncontiguous_correct_counts(self):
        result = self.compare(100, "0.80", "0.80")
        self.assertEqual((result.count, result.distinct), (37, 18))
        self.assertEqual((result.min_correct, result.max_correct), (66, 98))
        self.assertTrue(result.is_possible(67))
        self.assertFalse(result.is_possible(69))
        self.assertEqual(self.compare(100, "0.80", "0.80", mode="exact").count, 16)
        self.assertEqual(self.compare(100, "80%", ".80", accuracy="80%").count, 3)
        self.assertEqual(self.compare(100, "0.80", ".80", actual=50).best, (40, 10, 10, 40))

    def test_one_real_support_resolves_the_ambiguity(self):
        result = from_precision_recall(899, "0.94", "0.92")
        self.assertEqual((result.count, result.distinct), (21357, 117))
        self.assertTrue(result.is_possible(887))
        supported = self.compare(899, "0.94", "0.92", actual=88)
        self.assertEqual(supported.count, 1)
        self.assertEqual(supported.witness(887), (81, 5, 7, 806))

    def test_independent_midpoints_percent_precision_and_zero_predictions(self):
        for p, r, acc in product(("12%", ".13"), (".12", "13%"), ("12%", "13%")):
            self.assertEqual(self.compare(16, p, r, actual=8, accuracy=acc).best, (1, 7, 7, 1))
        z = self.compare(8, "0%", "0", actual=3, accuracy="62.500000%", mode="exact")
        self.assertEqual(z.best, (0, 0, 3, 5))
        self.assertEqual(self.compare(100, "80.00%", "80.00%").count, 16)

    def test_large_count(self):
        # Scores printed as 0 allow up to 1/2. At TP=t, FP and FN must be at
        # least t each. Distribute n-3t among the two excesses and TN, then
        # remove n+2 tables missing one of the two actual classes (all t=0).
        n = 1_000_000
        expected = sum((k+1)*(k+2)//2 for k in range(n, -1, -3)) - (n+2)
        result = from_precision_recall(n, "0", "0")
        self.assertEqual(result.count, expected)
        self.assertGreater(result.count, 2**53)
        self.assertEqual((result.min_correct, result.max_correct, result.distinct), (0, n-1, n))

    def test_replay_preserves_significant_digits_and_optional_fields(self):
        root = "https://ephemeral6.github.io/OpenSciLang/"
        result = from_precision_recall(100, "0.80", "80%")
        self.assertEqual(result.replay_url("en"),
                         root+"precision-recall.html?lang=en#pr1/rounded/100/0.80/80%25/-/-")
        exact = from_precision_recall(100, "80.00%", ".80", actual=50, accuracy="80%", mode="exact")
        self.assertEqual(exact.replay_url("zh"),
                         root+"zh/precision-recall.html#pr1/exact/100/80.00%25/.80/50/80%25")

    def test_reject_inputs_that_lose_precision_or_change_the_population(self):
        for n in (True, 1, 1_000_001, "100", 100.0):
            with self.assertRaises(ValueError):
                from_precision_recall(n, ".80", ".80")
        for actual in (True, 0, 100, 101, "50", 50.0):
            with self.assertRaises(ValueError):
                from_precision_recall(100, ".80", ".80", actual=actual)
        for bad in (0.8, True, 1, "80", "1.01", "100.1%", ".1234567", "-.2", "NaN", "1e-1", "０.５"):
            for key in ("precision", "recall", "accuracy"):
                values = {"precision": ".80", "recall": ".80", key: bad}
                with self.subTest(key=key, score=bad), self.assertRaises(ValueError):
                    from_precision_recall(100, **values)
        with self.assertRaises(ValueError):
            from_precision_recall(100, ".80", ".80", mode="floor")

    def test_cli_gaps_witness_and_opt_in_sharing(self):
        def cli(*flags, code=0, scores=("100", "0.80", "0.80")):
            n, p, r = scores
            command = [sys.executable, "-B", "-m", "openscilang", "accuracy", "--n", n,
                       "--precision", p, "--recall", r, "--json", *flags]
            p = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=20,
                               cwd=Path(__file__).resolve().parents[1])
            self.assertEqual(p.returncode, code, p.stderr)
            return json.loads(p.stdout) if code != 2 else None

        data = cli("--correct", "67", "--check")
        self.assertNotIn("replay_url", data)
        self.assertEqual((data["count"], data["distinct"], data["min_correct"], data["max_correct"]),
                         (37, 18, 66, 98))
        self.assertEqual(data["best"], dict(tp=4, fp=1, fn=1, tn=94))
        self.assertEqual(data["worst"], dict(tp=66, fp=17, fn=17, tn=0))
        self.assertIn(data["witness"], [dict(tp=66, fp=16, fn=17, tn=1),
                                       dict(tp=66, fp=17, fn=16, tn=1)])
        gap = cli("--correct", "69", "--check", code=1)
        self.assertEqual(gap["count"], 37)
        self.assertIsNone(gap["witness"])
        impossible = cli("--accuracy", "69%", "--check", code=1)
        self.assertEqual(impossible["count"], 0)
        self.assertIsNone(impossible["best"])
        self.assertIsNone(impossible["worst"])
        exact = cli("--actual", "50", "--exact", "--link", "--lang", "zh")
        self.assertEqual(exact["count"], 1)
        self.assertTrue(exact["replay_url"].endswith("zh/precision-recall.html#pr1/exact/100/0.80/0.80/50/-"))
        formatted = cli("--python-format", "--accuracy", "0.99", "--link", scores=("899", "0.94", "0.92"))
        self.assertEqual(formatted["mode"], "python")
        self.assertEqual((formatted["count"], formatted["distinct"]), (28, 6))
        self.assertIn("#pr1/python/899/0.94/0.92/-/0.99", formatted["replay_url"])
        cli("--python-format", "--exact", code=2)
        cli("--actual", "100", code=2)


def printed_tables():
    """Group tables by the actual CPython output, without inverting any intervals."""
    groups = defaultdict(Counter)
    for n, spec in product((4, 8, 10), (".0f", ".1f", ".2f", ".0%", ".1%")):
        for actual in range(1, n):
            for tp in range(actual + 1):
                for fp in range(n - actual + 1):
                    k = tp + n - actual - fp
                    p = format(tp / (tp + fp or 1), spec)
                    r = format(tp / actual, spec)
                    a = format(k / n, spec)
                    groups[n, p, r, a, None][k] += 1

    # At TP = t, each denominator is a count of positives. Format every
    # possible denominator just once, then combine matching margins.
    for t in range(1, 899):
        labels = [(d, format(t / d, ".2f")) for d in range(t, 900)]
        predicted = [d for d, label in labels if label == "0.94"]
        positives = [d for d, label in labels if d < 899 and label == "0.92"]
        for pred, actual in product(predicted, positives):
            tn = 899 - pred - actual + t
            if tn < 0:
                continue
            k = t + tn
            groups[899, "0.94", "0.92", None, None][k] += 1
            groups[899, "0.94", "0.92", format(k / 899, ".2f"), None][k] += 1

    # Fix support and print all three scores at decimal and percentage ties.
    # Include adjacent strings that the more permissive rounding rule admits.
    def spec(value):
        places = len(value.removesuffix("%").partition(".")[2])
        return f".{places}" + ("%" if value.endswith("%") else "f")

    for actual, p, r, a in [(40, "0.93", "92%", "0.93"), (40, "0.92", "92%", "0.93"),
                            (8, "0.12", "12%", "0.12"), (8, "0.13", "13%", "0.13"),
                            (512, "0.195312%", "0.001953", "0.195312%"),
                            (2000, "12.4%", "12.4%", "12.4%"),
                            (2000, "12.5%", "12.5%", "12.5%")]:
        counts = groups[2 * actual, p, r, a, actual]
        ps, rs, acs = map(spec, (p, r, a))
        for tp in range(actual + 1):
            if format(tp / actual, rs) != r:
                continue
            for fp in range(actual + 1):
                k = tp + actual - fp
                if format(tp / (tp + fp or 1), ps) == p and format(k / (2 * actual), acs) == a:
                    counts[k] += 1
    return groups


class PythonFormattingTests(unittest.TestCase):
    def test_published_digits_example_matches_the_executed_notebook(self):
        root = Path(__file__).resolve().parents[1]
        notebook = json.loads((root / "notebooks/digits.ipynb").read_bytes())
        cells = {c["id"]: c for c in notebook["cells"] if c["cell_type"] == "code"}
        self.assertIn(f"openscilang-{__version__}-py3-none-any.whl", "".join(cells["setup"]["source"]))
        self.assertTrue(all(c["execution_count"] for c in cells.values()))
        self.assertIn("mistakes 12", str(cells["classify"]["outputs"]))
        self.assertIn("21259 printed matches", str(cells["roundtrip"]["outputs"]))
        self.assertIn("21357 tables", str(cells["gaps"]["outputs"]))
        image = cells["mistakes"]["outputs"][0]["data"]["image/png"]
        self.assertEqual(b64decode("".join(image)), (root / "art/digits-12.png").read_bytes())

    @classmethod
    def setUpClass(cls):
        cls.groups = printed_tables()

    def test_float_and_percent_formatting(self):
        self.assertEqual(format(37 / 40, ".2f"), "0.93")
        self.assertEqual(format(37 / 40, ".0%"), "92%")
        self.assertEqual(sum(self.groups[899, "0.94", "0.92", None, None].values()), 21259)
        self.assertEqual(sum(self.groups[899, "0.94", "0.92", "0.99", None].values()), 28)
        for (n, p, r, a, actual), counts in self.groups.items():
            with self.subTest(n=n, precision=p, recall=r, accuracy=a, actual=actual):
                result = from_precision_recall(n, p, r, accuracy=a, actual=actual, mode="python")
                self.assertEqual(result.count, sum(counts.values()))
                self.assertEqual(result.distinct, len(counts))
                self.assertEqual([k for k in range(n+1) if result.is_possible(k)], sorted(counts))

    @unittest.skipUnless(shutil.which("node"), "Node is required for the browser comparison")
    def test_browser_matches_cpython_printed_tables(self):
        queries = []
        for n, p, r, a, actual in self.groups:
            queries.append(dict(n=str(n), precision=p, recall=r, accuracy=a or "",
                                actual=str(actual or ""), mode="python"))
        # One process for the entire batch. Stdin avoids platform command-length limits.
        js = """
          const {solve} = require("./web/reports/precision-core.js");
          const cases = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
          process.stdout.write(JSON.stringify(cases.map(item => {
            const r = solve(item);
            return [String(r.count), Array.from(r.correct.keys()).filter(k => r.correct[k])];
          })));
        """
        result = subprocess.run(["node", "-e", js], input=json.dumps(queries), capture_output=True,
                                cwd=Path(__file__).resolve().parents[1], encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        for query, answer, counts in zip(queries, json.loads(result.stdout), self.groups.values(), strict=True):
            self.assertEqual(answer, [str(sum(counts.values())), sorted(counts)], query)
