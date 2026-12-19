"""Check the three-class API against full enumeration of tiny integer tables."""
from fractions import Fraction
from itertools import product
import json
import re
import unittest

from openscilang import ThreeReconstruction, reconstruct_three
from openscilang.three import THREE_DEMO


FULL = """night sky 0.40 0.67 0.50 3.0
第二类 0.50 0.50 0.50 4
third label 1.00 0.60 0.75 5
accuracy 0.58 12
macro avg 0.63 0.59 0.58 12
weighted avg 0.68 0.58 0.60 12"""
CLASSES = "\n".join(FULL.splitlines()[:3])


def rows(n):
    return [(a, b, n-a-b) for a in range(n+1) for b in range(n-a+1)]


def errors(table):
    return sum(sum(row) - row[i] for i, row in enumerate(table))


def scores(table):
    """Compute all 16 scores from a complete matrix, before rounding."""
    actual = tuple(map(sum, table))
    predicted = tuple(map(sum, zip(*table)))
    total = sum(actual)
    per_class = []
    for i, row in enumerate(table):
        hit = row[i]
        per_class.append((Fraction(hit, predicted[i] or 1), Fraction(hit, actual[i]),
                          Fraction(2*hit, actual[i]+predicted[i])))
    columns = tuple(zip(*per_class))
    return (*per_class, (Fraction(total-errors(table), total),),
            tuple(sum(col)/3 for col in columns),
            tuple(sum(x*n for x, n in zip(col, actual))/total for col in columns))


def report(values, supports, sample):
    """Cycle through all summary subsets with coarse and mixed precisions."""
    labels = ("A", "B", "C", "accuracy", "macro avg", "weighted avg")
    lines, checks = [], []
    for i, row in enumerate(values):
        if i >= 3 and not (sample & (1 << (i-3))):
            continue
        fields = []
        for j, value in enumerate(row):
            digits = (sample+i+j) % 3 if sample & 8 else 0
            scale = 10**digits
            units = round(value*scale)
            fields.append(f"{units/scale:.{digits}f}")
            checks.append((i, j, units, scale))
        size = supports[i] if i < 3 else sum(supports)
        lines.append(" ".join([labels[i], *fields, str(size)]))

    def matches(candidate):
        for i, j, units, scale in checks:
            q = candidate[i][j]
            if 2*abs(q.numerator*scale - units*q.denominator) > q.denominator:
                return False
        return True

    return "\n".join(lines), matches


def uniform(value, n):
    triple = " ".join([value]*3)
    return "\n".join([*(f"{label} {triple} {n}" for label in "ABC"),
                      f"accuracy {value} {3*n}", f"macro avg {triple} {3*n}",
                      f"weighted avg {triple} {3*n}"])


class ThreeReconstructionTests(unittest.TestCase):
    def test_all_tiny_matrices(self):
        for supports in ((1, 1, 1), (1, 2, 3), (2, 2, 2)):
            tables = {m: scores(m) for m in product(*map(rows, supports))}
            for k, (original, values) in enumerate(tables.items()):
                text, matches = report(values, supports, k)
                with self.subTest(report=text):
                    feasible = {m for m, candidate in tables.items() if matches(candidate)}
                    self.assertIn(original, feasible)
                    z = reconstruct_three(text)
                    self.assertEqual((z.status, z.count, z.reason), ("compatible", len(feasible), None))
                    self.assertEqual(z.supports, supports)
                    for side, extreme, bound, example in [
                        ("min", min, z.min_errors, z.best), ("max", max, z.max_errors, z.worst)
                    ]:
                        self.assertEqual(bound, extreme(map(errors, feasible)))
                        self.assertIn(example, feasible)
                        self.assertEqual(errors(example), bound)
                        for i, j in product(range(3), repeat=2):
                            target = extreme(m[i][j] for m in feasible)
                            self.assertEqual(getattr(z, side)[i][j], target)
                            table = z.witness(i, j, side)
                            self.assertIn(table, feasible)
                            self.assertEqual(table[i][j], target)

    def test_demo_and_billion_scale_cycles(self):
        for text, missed in [(THREE_DEMO, 10), (uniform("0.900000000", 10**9), 10**8)]:
            z = reconstruct_three(text)
            self.assertIsInstance(z, ThreeReconstruction)
            self.assertEqual(z.count, missed+1)
            self.assertEqual((z.min_errors, z.max_errors), (3*missed, 3*missed))
            d = 9*missed
            self.assertEqual(z.witness(0, 1, "min"), ((d, 0, missed), (missed, d, 0), (0, missed, d)))
            self.assertEqual(z.witness(0, 1, "max"), ((d, missed, 0), (0, d, missed), (missed, 0, d)))

    def test_midpoints_and_empty_prediction_column(self):
        # Every score is 1/8. The same report can round that tie in both
        # directions, even for accuracy and its equal, weighted recall.
        z = reconstruct_three("""A .12 .13 .12 8.0
B .13 .12 .13 8
C .12 .12 .13 8
accuracy .13 24
macro avg .12 .13 .12 24
weighted avg .13 .12 .13 24""")
        self.assertEqual(z.count, 8)
        self.assertEqual(z.witness(0, 1, "max"), ((1, 7, 0), (0, 1, 7), (7, 0, 1)))
        z = reconstruct_three("A 0.00 0.00 0.00 2\nB .50 1.00 .67 2\nC 1.00 1.00 1.00 1")
        self.assertEqual(z.count, 1)
        self.assertEqual(z.best, ((0, 2, 0), (0, 2, 0), (0, 0, 1)))

    def check_empty(self, text, status, count, reason):
        z = reconstruct_three(text)
        self.assertEqual((z.status, z.count, z.reason), (status, count, reason))
        data = z.as_dict()
        self.assertEqual(data["count"], count)
        for field in ("min", "max", "min_errors", "max_errors", "best", "worst"):
            self.assertIsNone(getattr(z, field))
            self.assertIsNone(data[field])
        for side in ("min", "max"):
            with self.assertRaises(ValueError):
                z.witness(0, 1, side)

    def test_contradictions(self):
        self.assertEqual(reconstruct_three(FULL).count, 1)
        for token in re.finditer(r"[01]\.\d{2}", FULL):
            changed = FULL[:token.start()] + "0.00" + FULL[token.end():]
            with self.subTest(report=changed):
                self.check_empty(changed, "incompatible", 0, "joint")
        # A makes three errors, but B and C can receive only one each.
        self.check_empty("A .25 .25 .25 4\nB .50 .50 .50 2\nC .50 .50 .50 2",
                         "incompatible", 0, "joint")
        # The nearest possible recalls lie just outside the two rounding ties.
        self.check_empty(uniform("0.500000000", 999_999_999), "incompatible", 0, "joint")

    def test_exhausted_search_discards_partial_results(self):
        # At 1,000, feasible tables appear before the search is exhausted.
        # At one billion even the first range exceeds the work limit.
        for n in (1_000, 10**9):
            self.check_empty(uniform("1", n), "unresolved", None, "budget")

    def test_numeric_replay_and_public_record(self):
        prefix = "https://ephemeral6.github.io/OpenSciLang/"
        classes = "#t1/3,0.40,0.67,0.50/4,0.50,0.50,0.50/5,1.00,0.60,0.75"
        summaries = "/12,0.58/12,0.63,0.59,0.58/12,0.68,0.58,0.60"
        for text, tail in [(CLASSES, "/-/-/-"), (FULL, summaries)]:
            z = reconstruct_three("\ufeff precision recall f1-score support\r\n" + text.replace("\n", "\r\n"))
            self.assertEqual(z.replay_url(), prefix + "three-classes.html?lang=en" + classes + tail)
            self.assertEqual(z.replay_url("zh"), prefix + "zh/three-classes.html" + classes + tail)
            data = z.as_dict()
            self.assertEqual(data["schema"], "openscilang.three.v1")
            self.assertTrue(data["assumptions"])
            for key in ("status", "count", "supports", "min", "max", "min_errors", "max_errors",
                        "best", "worst", "reason"):
                self.assertEqual(data[key], getattr(z, key))
            output = json.dumps(data, ensure_ascii=False) + repr(z)
            for private in ("night sky", "第二类", "third label", "http"):
                self.assertNotIn(private, output)

    def test_invalid_input_and_selectors(self):
        for text in (None, b"data", {}, 1):
            with self.assertRaises(TypeError):
                reconstruct_three(text)
        for text in [
            "", "x"*16385 + CLASSES, "\n".join(CLASSES.splitlines()[:2]), CLASSES+"\nD 1 1 1 2",
            CLASSES.replace("third label", "night sky"), CLASSES.replace("第二类", "accuracy"),
            FULL.replace("macro avg", "micro avg"), FULL.replace("12", "11"),
            CLASSES+"\naccuracy 0.58 12\naccuracy 0.58 12",
            *(CLASSES.replace("0.40", s) for s in ("-1", "NaN", "1.1", "99%", "1e-5", ".1234567890")),
            *(CLASSES.replace("3.0", n) for n in ("0", "-1", "3.5", "1000000001")),
        ]:
            with self.subTest(text=text[:80]):
                with self.assertRaises(ValueError) as err:
                    reconstruct_three(text)
                self.assertNotIn("night sky", str(err.exception))
        z = reconstruct_three(THREE_DEMO)
        for args in [(-1, 0, "min"), (0, 3, "max"), (1.5, 1, "min"), (0, 1, "other")]:
            with self.assertRaises(ValueError):
                z.witness(*args)
        with self.assertRaises(ValueError):
            z.replay_url("en&extra")
