"""Check extension contents offline without running any bundled JavaScript."""
from io import BytesIO
import json
from unittest import TestCase
from zipfile import ZipFile

from tools import package_gemini as kit


class GeminiPackageTests(TestCase):
    def test_portable_extension(self):
        files = {name: (kit.ROOT / name).read_bytes() for name in kit.FILES}
        payload = kit.archive(files)
        self.assertEqual(payload, kit.archive(dict(reversed(list(files.items())))))
        with ZipFile(BytesIO(payload)) as package:
            self.assertEqual(package.namelist(), sorted(kit.FILES))
            self.assertEqual(len(package.namelist()), 14)
            manifest = json.loads(package.read("gemini-extension.json"))
            self.assertEqual(set(manifest), {"name", "version", "description", "mcpServers"})
            self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
            entry = manifest["mcpServers"]["openscilang"]["args"][0]
            self.assertIn(entry.removeprefix("${extensionPath}/"), files)
            for lang in ("en", "zh"):
                path = f"casebook/sources-{lang}.jsonl"
                self.assertEqual(package.read(f"{kit.PLUGIN}/{path}"), (kit.ROOT / path).read_bytes())
            for name in kit.SKILL_FILES:
                path = f"skills/openscilang/{name}"
                self.assertEqual(package.read(path), files[path])
        with self.assertRaises(ValueError):
            kit.archive(dict(files, private=b"unrelated"))
        del files["skills/openscilang/scripts/lab.py"]
        with self.assertRaises(ValueError):
            kit.archive(files)
