"""Check extension contents offline without running any bundled JavaScript."""
from io import BytesIO
import json
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import package_gemini as kit


class GeminiPackageTests(TestCase):
    def test_portable_extension(self):
        files = {name: (kit.ROOT / name).read_bytes() for name in kit.FILES}
        payload = kit.archive(files)
        self.assertEqual(payload, kit.archive(dict(reversed(list(files.items())))))
        with TemporaryDirectory() as tmp, patch.object(kit, "committed_files", return_value=files):
            out = Path(tmp) / "dist"
            kit.build(out)
            self.assertEqual({p.name for p in out.iterdir()},
                             {os + ".openscilang.tar.gz" for os in ("darwin", "linux", "win32")})
            for item in out.iterdir():
                self.assertEqual(item.read_bytes(), payload)
        with tarfile.open(fileobj=BytesIO(payload), mode="r:gz") as package:
            self.assertEqual(package.getnames(), sorted(kit.FILES))
            self.assertEqual(len(package.getnames()), 14)
            for member in package:
                self.assertTrue(member.isfile())
                self.assertEqual(member.mode, 0o644)
                self.assertEqual(member.mtime, 0)
                self.assertEqual(package.extractfile(member).read(), files[member.name])
            manifest = json.loads(package.extractfile("gemini-extension.json").read())
            self.assertEqual(set(manifest), {"name", "version", "description", "mcpServers"})
            self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
            entry = manifest["mcpServers"]["openscilang"]["args"][0]
            self.assertIn(entry.removeprefix("${extensionPath}/"), files)
            for lang in ("en", "zh"):
                path = f"casebook/sources-{lang}.jsonl"
                self.assertEqual(files[f"{kit.PLUGIN}/{path}"], (kit.ROOT / path).read_bytes())
        with self.assertRaises(ValueError):
            kit.archive(dict(files, private=b"unrelated"))
        del files["skills/openscilang/scripts/lab.py"]
        with self.assertRaises(ValueError):
            kit.archive(files)
