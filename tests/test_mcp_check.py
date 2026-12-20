"""Inspect the offline MCP trial without executing any of the packaged JavaScript."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tools import package_mcp_check as kit


class MCPCheckTests(unittest.TestCase):
    def test_download_matches_the_reviewed_files(self):
        output = kit.package(check=True)
        self.assertEqual(output.name, "openscilang-check-0.2.0.zip")
        plugin = kit.ROOT / "plugins/openscilang"
        runtime = ["server/index.cjs", "LICENSE", "casebook/sources-en.jsonl", "casebook/sources-zh.jsonl",
                   *(p.relative_to(plugin).as_posix() for p in (plugin / "licenses").glob("*.txt"))]
        self.assertEqual(len(runtime), 8)
        with ZipFile(output) as archive:
            self.assertEqual(archive.namelist(), sorted([*runtime, "check.cjs", "setup.cjs", "README.md"]))
            for name in runtime:
                self.assertEqual(archive.read(name), (plugin / name).read_bytes())
            for name in ("README.md", "check.cjs", "setup.cjs"):
                source = output.parent / ("CHECK.md" if name == "README.md" else name)
                self.assertEqual(archive.read(name), source.read_text(encoding="utf-8").encode())

    def fixture(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name in kit.RUNTIME:
            path = Path("plugins/openscilang") / name
            (root / path).parent.mkdir(exist_ok=True, parents=True)
            (root / path).write_bytes((kit.ROOT / path).read_bytes())
        (root / kit.CLIENTS).mkdir(parents=True)
        for name in kit.CLIENT_FILES.values():
            (root / kit.CLIENTS / name).write_bytes("试用\r\n".encode())
        (root / kit.CLIENTS / ".env").write_bytes(b"excluded")
        return root

    def test_verify_uncompressed_members_and_the_actual_checksum(self):
        root = self.fixture()
        output = kit.package(root)
        digest = output.with_suffix(".zip.sha256")
        original = output.read_bytes()
        self.assertEqual(digest.read_bytes(), f"{sha256(original).hexdigest()}  {output.name}\n".encode())
        with ZipFile(output) as archive:
            self.assertEqual(archive.read("README.md"), "试用\n".encode())
            self.assertNotIn(".env", archive.namelist())
        files = kit.contents(root)

        def repack():
            with ZipFile(output, "w") as archive:
                for name, data in sorted(files.items()):
                    entry = ZipInfo(name)
                    entry.create_system = 3
                    entry.external_attr = 0o100644 << 16
                    archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=1)
            digest.write_bytes(kit.checksum(output.read_bytes()))

        repack()
        repacked = output.read_bytes()
        kit.package(root, check=True)
        self.assertEqual(output.read_bytes(), repacked)
        digest.write_bytes(b"bad\n")
        with self.assertRaisesRegex(ValueError, "checksum"):
            kit.package(root, check=True)
        self.assertEqual(digest.read_bytes(), b"bad\n")
        files["LICENSE"] = b"!" + files["LICENSE"][1:]
        repack()
        with self.assertRaisesRegex(ValueError, "LICENSE"):
            kit.package(root, check=True)
        del files["LICENSE"]
        repack()
        with self.assertRaisesRegex(ValueError, "missing"):
            kit.package(root, check=True)

    def test_release_and_license_drift_stop_the_build(self):
        root = self.fixture()
        plugin = root / "plugins/openscilang"
        (plugin / "server/index.cjs").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "server/index.cjs"):
            kit.package(root)
        (plugin / "licenses/new.txt").write_bytes(b"unreviewed")
        with self.assertRaisesRegex(ValueError, "licenses"):
            kit.package(root)
        self.assertFalse((root / kit.PACKAGE).exists())
