"""Offline release checks. No Git checkout, network or installed client required."""
from hashlib import sha256
import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import package_plugin as plugin


class PackageTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        self.out = base / "build"
        self.root = base / "source"
        self.plugin = self.root / plugin.PLUGIN
        for name in plugin.FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((plugin.ROOT / name).read_bytes())

    def preview(self):
        return plugin.build(self.out, root=self.root, worktree=True)

    def test_exact_contents_reproducible_across_line_endings(self):
        (self.root / ".env").write_bytes(b"local")
        path = self.plugin / "skills/paper-referee/SKILL.md"
        path.write_bytes(path.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
        output = self.preview()
        expected = plugin.build(self.out / "second", worktree=True)
        self.assertEqual(output.read_bytes(), expected.read_bytes())
        prefix = f"openscilang-plugin-{plugin.VERSION}"
        self.assertEqual(output.name, prefix + ".zip")
        self.assertEqual(output.with_suffix(".zip.sha256").read_bytes(),
                         f"{sha256(output.read_bytes()).hexdigest()}  {output.name}\n".encode())
        with ZipFile(output) as archive:
            self.assertEqual(len(archive.namelist()), 34)
            self.assertEqual(archive.namelist(), sorted(f"{prefix}/{p}" for p in plugin.FILES))
            for name in plugin.FILES:
                actual = archive.read(f"{prefix}/{name}")
                self.assertEqual(actual, (plugin.ROOT / name).read_bytes().replace(b"\r\n", b"\n"))
                if "/references/" in name:
                    original = plugin.ROOT / "prompts/discovery" / Path(name).name
                    self.assertEqual(actual, original.read_bytes())

    def test_neither_archive_nor_checksum_can_be_replaced(self):
        output = self.preview()
        output.write_bytes(b"original")
        with self.assertRaises(FileExistsError):
            self.preview()
        self.assertEqual(output.read_bytes(), b"original")
        output.unlink()
        with self.assertRaises(FileExistsError):
            self.preview()
        self.assertFalse(output.exists())

    def test_unreviewed_contents_and_bad_versions_fail_before_output(self):
        extra = self.plugin / "skills/paper-referee/references/private.txt"
        extra.write_bytes(b"unpublished")
        with self.assertRaises(ValueError):
            self.preview()
        extra.unlink()
        for name in plugin.MANIFESTS:
            path = self.plugin / name
            original = path.read_bytes()
            for version in ("../secret", "0.1.0", None):
                path.write_bytes(json.dumps(dict(json.loads(original), version=version)).encode())
                with self.assertRaises(ValueError):
                    self.preview()
            path.write_bytes(original)
        (self.plugin / "mcp.json").unlink()
        with self.assertRaises(ValueError):
            self.preview()
        self.assertFalse(self.out.exists())

    def test_reject_links_and_windows_junctions_before_reading(self):
        # Simulate lstat so no Windows symlink privilege is required.
        original = Path.lstat
        for path, mode, attributes in (
            (self.plugin / "LICENSE", stat.S_IFLNK, 0),
            (self.root / ".agents", stat.S_IFLNK, 0),
            (self.plugin / "skills", stat.S_IFDIR, stat.FILE_ATTRIBUTE_REPARSE_POINT),
        ):
            info = SimpleNamespace(st_mode=mode, st_file_attributes=attributes)
            with patch.object(Path, "lstat", lambda p: info if p == path else original(p)):
                with self.assertRaises(ValueError):
                    self.preview()
        self.assertFalse(self.out.exists())

    def test_release_checks_tracked_regular_blobs_against_head(self):
        files = plugin.reviewed_files(self.root)
        tree = b"".join(f"100644 blob {i:040x}\t{name}\0".encode() for i, name in enumerate(files))
        with patch.object(plugin.subprocess, "check_output", side_effect=[tree, *files.values()]):
            released = plugin.build(self.out, root=self.root)
        self.assertEqual(released.read_bytes(), plugin.build(self.out / "preview", worktree=True).read_bytes())
        for replies in ([b""], [tree.replace(b"100644", b"120000", 1)], [tree, b"changed"]):
            with patch.object(plugin.subprocess, "check_output", side_effect=replies):
                with self.assertRaises(ValueError):
                    plugin.check_head(self.root, files)
