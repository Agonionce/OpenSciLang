"""Small independent integer checks for the notebook and the public Python API."""
from fractions import Fraction
import json
from pathlib import Path
import tomllib
import unittest

from openscilang import Reconstruction, __version__, reconstruct
from openscilang.reconstruction import REPORT_DEMO

ROOT = Path(__file__).resolve().parents[1]
ONE = """night sky 0.86 0.90 0.88 20.0
第二组 0.89 0.85 0.87 20
accuracy 0.88 40
macro avg 0.88 0.88 0.87 40
weighted avg 0.88 0.88 0.87 40"""


def metrics(a, b, x, y):
    """Oracle with exact rational scores, independent of the sweep."""
    def row(n, errors, extra):
        hit = n-errors
        return (Fraction(hit, hit+extra or 1), Fraction(hit,n), Fraction(2*hit,2*hit+errors+extra))
    left, right = row(a,x,y), row(b,y,x)
    return (*left, *right, Fraction(a+b-x-y,a+b),
            *((u+v)/2 for u,v in zip(left,right)),
            *((a*u+b*v)/(a+b) for u,v in zip(left,right)))


class ReconstructionTests(unittest.TestCase):
    def test_two_displays(self):
        for zeros, n, high in (("",2500,98),("0",25,8),("00",1,0)):
            z = reconstruct(REPORT_DEMO.replace("1.00", "1.00"+zeros))
            self.assertIsInstance(z, Reconstruction)
            self.assertEqual((z.count,z.min_errors,z.max_errors), (n,0,high))
        self.assertEqual(reconstruct(REPORT_DEMO).worst, ((9950,49),(49,9950)))
        self.assertEqual(reconstruct("A 1 1 1 1000000000\nB 1 1 1 1000000000").count, 500000001**2)

    def test_precision_and_privacy(self):
        z = reconstruct("\ufeff"+ONE.replace("\n","\r\n"))
        self.assertEqual(z.status, "compatible")
        self.assertEqual(z.best, ((18,2),(3,17)))
        self.assertEqual(z.best,z.worst)
        self.assertEqual(z.count, 1)
        self.assertEqual(z.supports, (20,20))
        self.assertEqual(z, reconstruct(ONE))
        for output in [str(z), str(z.as_dict()), z.replay_url(), z.replay_url("zh")]:
            self.assertNotIn("night sky",output)
            self.assertNotIn("第二组",output)
        self.assertNotIn("http",str(z.as_dict()))
        self.assertIn("zh/classification-report.html#r1/20,0.86,0.90,0.88/",z.replay_url("zh"))
        with self.assertRaises(ValueError):
            z.replay_url("en&invalid")
        self.assertEqual(reconstruct(ONE.replace("accuracy 0.88", "accuracy 0.87")).count, 1)
        self.assertEqual(reconstruct("A 0 0 0 2\nB .50 1.00 .67 2").best, ((0,2),(0,2)))

    def test_disjoint_and_budget(self):
        for i in range(13):
            tokens = ONE.split()
            index = [j for j,v in enumerate(tokens) if v.startswith("0.")][i]
            tokens[index] = "0.99"
            rebuilt = iter(tokens)
            text = "\n".join(" ".join(next(rebuilt) for _ in line.split()) for line in ONE.splitlines())
            z = reconstruct(text)
            self.assertEqual((z.status,z.count,z.min_errors,z.max_errors), ("incompatible",0,None,None))
        self.assertEqual(reconstruct("A 0 .1 0 3\nB 1 1 1 2").reason,"A.recall")
        large = "A 1 1 1 1000000000\nB 1 1 1 1000000000\naccuracy 0.90 2000000000"
        z = reconstruct(large)
        self.assertEqual((z.status,z.count,z.best,z.worst,z.reason), ("unresolved",None,None,None,"budget"))

    def test_malformed(self):
        for text in [None, {}, 1, b"data"]:
            with self.assertRaises(TypeError):
                reconstruct(text)
        for text in ["", "x"*16385, "A 1 1 1 1", ONE+"\nC 1 1 1 2",
                     ONE.replace("第二组","night sky"), ONE.replace("40","41"),
                     ONE.replace("macro avg","micro avg"), ONE+"\naccuracy 0.88 40",
                     ONE.replace("20.0","0"),ONE.replace("20.0","1000000001"),
                     *(ONE.replace("0.86",v) for v in ("NaN","-1","0.1234567890","99%","1e-5"))]:
            with self.assertRaises(ValueError) as err:
                reconstruct(text)
            self.assertNotIn("night sky", str(err.exception))

    def test_exact_small_oracle(self):
        for a in range(1,7):
            for b in range(1,7):
                candidates = {(x,y): metrics(a,b,x,y) for x in range(a+1) for y in range(b+1)}
                for (x,y), values in candidates.items():
                    # Deliberately coarse reports produce many multiple-solution cases.
                    digits = (x+y)%2
                    scale = 10**digits
                    shown = [round(q*scale) for q in values]
                    def fields(i,j):
                        return " ".join(f"{v/scale:.{digits}f}" for v in shown[i:j])
                    text = (f"X {fields(0,3)} {a}\nY {fields(3,6)} {b}\n"
                            f"accuracy {fields(6,7)} {a+b}\nmacro avg {fields(7,10)} {a+b}\n"
                            f"weighted avg {fields(10,13)} {a+b}")
                    feasible = {p for p,scores in candidates.items()
                                if all(2*abs(q.numerator*scale-v*q.denominator) <= q.denominator
                                       for q,v in zip(scores,shown))}
                    z = reconstruct(text)
                    self.assertEqual(z.count,len(feasible))
                    self.assertEqual(z.min_errors,min(map(sum,feasible)))
                    self.assertEqual(z.max_errors,max(map(sum,feasible)))
                    for table in (z.best,z.worst):
                        self.assertIn((table[0][1],table[1][0]),feasible)

    def test_release_metadata_and_notebook(self):
        meta = tomllib.loads((ROOT/"pyproject.toml").read_text(encoding="utf-8"))["project"]
        self.assertEqual(meta["version"],__version__)
        self.assertEqual(meta["scripts"]["openscilang"],"openscilang.cli:main")
        self.assertFalse(meta.get("dependencies"))
        book = json.loads((ROOT/"notebooks/reconstruct.ipynb").read_bytes())
        code = {c["id"]:c for c in book["cells"] if c["cell_type"]=="code"}
        self.assertIn(f"openscilang-{__version__}-py3-none-any.whl","".join(code["setup"]["source"]))
        self.assertTrue(all(cell["execution_count"] for cell in code.values()))
        self.assertIn("2500",str(code["bounds"]["outputs"]))
        self.assertIn("11 tables", str(code["directions"]["outputs"]))
        self.assertIn("incompatible accuracy",str(code["changed"]["outputs"]))
        self.assertIn("image/png",code["intervals"]["outputs"][0]["data"])
