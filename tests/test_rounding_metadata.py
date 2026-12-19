"""Check published resource integrity and, optionally, the official Croissant reader."""
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import unittest

DATA = Path(__file__).resolve().parents[1] / "rounding"
PAGE = "https://ephemeral6.github.io/OpenSciLang/rounding"


class RoundingMetadata(unittest.TestCase):
    def test_resources(self):
        meta = json.loads((DATA / "croissant.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["conformsTo"], "http://mlcommons.org/croissant/1.0")
        self.assertEqual(meta["url"], PAGE + ".html")
        self.assertEqual([x["@id"] for x in meta["recordSet"]], ["reports", "answers"])
        self.assertEqual([x["@id"] for x in meta["distribution"]], ["reports.jsonl", "answers.jsonl"])
        for resource in meta["distribution"]:
            name = resource["@id"]
            self.assertEqual(resource["contentUrl"], PAGE + "/" + name)
            self.assertEqual(resource["encodingFormat"], "application/jsonlines")
            data = (DATA / name).read_bytes()
            self.assertEqual(resource["contentSize"], f"{len(data)} B")
            self.assertEqual(resource["sha256"], sha256(data).hexdigest())

    @unittest.skipUnless(find_spec("mlcroissant"), "optional mlcroissant reader")
    def test_offline_reader(self):
        import mlcroissant as mlc

        paths = {name: DATA / name for name in ("reports.jsonl", "answers.jsonl")}
        dataset = mlc.Dataset(DATA / "croissant.json", mapping=paths)
        for group in ("reports", "answers"):
            with paths[group + ".jsonl"].open(encoding="utf-8") as stream:
                records = dataset.records(record_set=group)
                for line, row in zip(stream, records, strict=True):
                    expected = {}
                    for column, value in json.loads(line).items():
                        key = group + "/" + column
                        if isinstance(value, dict):
                            expected.update({key + "_" + k: v for k, v in value.items()})
                        else:
                            expected[key] = value
                    decoded = {key: v.decode() if isinstance(v, bytes) else v for key, v in row.items()}
                    self.assertEqual(decoded, expected)


if __name__ == "__main__":
    unittest.main()
