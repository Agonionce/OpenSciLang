"""Build a reproducible Codex and Claude Code marketplace ZIP. Never install or upload."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
import subprocess
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.3.0"
PLUGIN = "plugins/openscilang"
CATALOGS = (".agents/plugins/marketplace.json", ".claude-plugin/marketplace.json")
MANIFESTS = ("plugin.json", ".claude-plugin/plugin.json")
CONTENTS = (
    *MANIFESTS, "LICENSE", "assets/icon.svg", "mcp.json", "server/index.cjs",
    "casebook/sources-en.jsonl", "casebook/sources-zh.jsonl",
    "licenses/@modelcontextprotocol-core-2.6.0.txt",
    "licenses/@modelcontextprotocol-server-2.6.0.txt",
    "licenses/@opentelemetry-api-1.9.1.txt", "licenses/zod-4.6.7.txt",
    "skills/paper-referee/SKILL.md", "skills/science-challenge/SKILL.md",
    *(f"skills/paper-referee/references/{i:02}-{lang}.txt"
      for i in range(1, 10) for lang in ("en", "zh")),
)
FILES = frozenset((*CATALOGS, *(f"{PLUGIN}/{name}" for name in CONTENTS)))


def regular(path, *, directory=False):
    info = path.lstat()
    check = stat.S_ISDIR if directory else stat.S_ISREG
    if not check(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"Unsupported file or link: {path}")


def reviewed_files(root):
    """Check each parent before descending. Do not walk unknown directories."""
    paths = {Path(name) for name in FILES}
    directories = {parent for path in paths for parent in path.parents}
    for directory in sorted(directories, key=lambda d: len(d.parts)):
        folder = root / directory
        regular(folder, directory=True)
        if directory in (Path("."), Path("plugins"), Path(".agents")):
            continue  # Other projects and local skills are outside the package.
        expected = {path.name for path in paths | directories if path.parent == directory}
        if {child.name for child in folder.iterdir()} != expected:
            raise ValueError(f"Unexpected or missing plugin contents in {folder}")
    files = {}
    for name in sorted(FILES):
        path = root / name
        regular(path)
        files[name] = path.read_bytes().replace(b"\r\n", b"\n")
    for name in MANIFESTS:
        manifest = json.loads(files[f"{PLUGIN}/{name}"])
        if not isinstance(manifest, dict) or (manifest.get("name"), manifest.get("version")) != ("openscilang", VERSION):
            raise ValueError(f"Expected openscilang {VERSION} in {name}")
    return files


def check_head(root, files):
    """Use the committed blob IDs, independent of Git filters and unrelated edits."""
    tree = subprocess.check_output(
        ["git", "ls-tree", "-rz", "HEAD", "--", *CATALOGS, PLUGIN], cwd=root)
    blobs = {}
    for row in tree.split(b"\0"):
        if not row:
            continue
        meta, name = row.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        if mode != "100644" or kind != "blob" or name not in FILES:
            raise ValueError(f"Unexpected committed plugin entry: {name}")
        blobs[name] = oid
    if blobs.keys() != FILES:
        raise ValueError("HEAD does not contain the complete plugin")
    for name, oid in blobs.items():
        if subprocess.check_output(["git", "cat-file", "blob", oid], cwd=root) != files[name]:
            raise ValueError(f"Local file differs from HEAD: {name}")


def build(destination, *, root=ROOT, worktree=False):
    files = reviewed_files(root)
    if not worktree:
        check_head(root, files)
    prefix = f"openscilang-plugin-{VERSION}"
    buffer = BytesIO()
    # Fixed metadata and stored bytes make the checksum independent of zlib versions.
    with ZipFile(buffer, "w") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"{prefix}/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    payload = buffer.getvalue()
    destination.mkdir(parents=True, exist_ok=True)
    regular(destination, directory=True)
    output = destination / f"{prefix}.zip"
    checksum = output.with_suffix(".zip.sha256")
    for path in (output, checksum):
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)
    with output.open("xb") as package, checksum.open("xb") as digest:
        package.write(payload)
        digest.write(f"{sha256(payload).hexdigest()}  {output.name}\n".encode("ascii"))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--worktree", action="store_true", help="preview local files before committing")
    args = parser.parse_args()
    try:
        print(build(args.destination, worktree=args.worktree))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))
