"""Reconstruct local reference streams as data. No ELF or compiler is executed."""
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import struct
import unittest


ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "evidence/rattle/kernel-review/recheck.json").read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def velocity():
    for p, q in product(range(256), repeat=2):
        classical = Fraction(p + q, 256)
        exact = classical / (1 + Fraction(p * q, 65536))
        accept = (classical - exact) * 1000 <= exact
        yield bytes([p, q]), bytes([1, p + q]) if accept else b"\0\0"


def temperatures():
    for a, t in product(range(256), repeat=2):
        yield a, t, (a + 3 * t) % 256, (a ^ t) if a % 5 == 0 else 0, 257 * a, 256 * t + a, 65535 - 257 * t
    edges = [(1, 2, 2), (1, 3, 2), (2, 1, 2), (0, 255, 0), (255, 0, 1),
             (255, 255, 255), (0, 0, 0), (254, 127, 254)]
    for a, t, x in edges:
        for boundary in (0, 1, 255):
            for values in product((0, 1, 65534, 65535), repeat=3):
                yield a, t, x, boundary, *values


def heat():
    for a, t, x, boundary, left, center, right in temperatures():
        frame = struct.pack("<4B3H", a, t, x, boundary, left, center, right)
        if not x or 2 * a * t > x * x:
            yield frame, bytes(3)
            continue
        value = 0 if boundary else center + Fraction(a * t, x * x) * (left - 2 * center + right)
        yield frame, struct.pack("<BH", 1, int(value + Fraction(1, 2)))


class KernelReview(unittest.TestCase):
    def test_input_digests_and_counts(self):
        kernels = DATA["kernels"]
        self.assertEqual(len({r["kernel"] for r in kernels}), 14)
        self.assertEqual(sum(len(r["rejected_by_theorem"]) for r in kernels), 68)
        self.assertEqual(len(DATA["vacuity"]), 12)
        self.assertEqual(sum(r["passed"] for r in DATA["vacuity"]), 6)
        for row in kernels:
            package = ROOT / "kernel" / row["kernel"]
            receipt = json.loads((ROOT / row["receipt"]).read_bytes())
            for key in ("rattle", "compiler_sha256", "bazel"):
                self.assertEqual(receipt[key], DATA[key])
            for name, expected in receipt["inputs_sha256"].items():
                self.assertEqual(digest((package / name).read_bytes()), expected, name)
            self.assertRegex(row["theorem_sha256"], r"^[a-f0-9]{64}$")
            if "execution" in row:
                self.assertEqual(row["theorem_sha256"], receipt["positive"]["theorem_sha256"])
                self.assertEqual(row["execution"]["elf"], receipt["positive"]["elf_sha256"])
                self.assertEqual(row["execution"]["theorem_sha256"], row["theorem_sha256"])

    def test_reference_streams(self):
        records = {r["kernel"]: r["execution"] for r in DATA["kernels"] if "execution" in r}
        self.assertEqual(set(records), {"velocity_io", "heat_io"})
        for name, stream in (("velocity_io", velocity()), ("heat_io", heat())):
            row = records[name]
            requests, replies = hashlib.sha256(), hashlib.sha256()
            count = accepted = 0
            for request, reply in stream:
                requests.update(request)
                replies.update(reply)
                count += 1
                accepted += reply[0]
            self.assertEqual((count, accepted), (row["frames"], row["accepted"]))
            self.assertEqual(requests.hexdigest(), row["request_sha256"])
            self.assertEqual(replies.hexdigest(), row["reply_sha256"])
