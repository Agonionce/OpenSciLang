"""Build a small Gemini extension from committed files. No network, install or upload."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

if __package__:
    from .package_plugin import CONTENTS, PLUGIN, ROOT
    from .sync_skill import SKILL_FILES
else:
    from package_plugin import CONTENTS, PLUGIN, ROOT
    from sync_skill import SKILL_FILES

MANIFEST = "gemini-extension.json"
FILES = frozenset((
    MANIFEST, "LICENSE",
    *(f"skills/openscilang/{name}" for name in SKILL_FILES),
    *(f"{PLUGIN}/{name}" for name in CONTENTS if name.startswith(("server/", "casebook/", "licenses/"))),
))


def committed_files():
    """Read only plain blobs from one tree, including on CRLF checkouts."""
    listing = subprocess.check_output(["git", "ls-tree", "-rz", "HEAD", "--", *sorted(FILES)], cwd=ROOT)
    files = {}
    for row in listing.split(b"\0"):
        if row:
            meta, name = row.decode().split("\t", 1)
            mode, kind, oid = meta.split()
            if (mode, kind) != ("100644", "blob") or name not in FILES:
                raise ValueError(f"Unexpected entry: {name}")
            files[name] = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT)
    return files


def archive(files):
    if files.keys() != FILES:
        raise ValueError("Missing or unexpected Gemini extension files")
    manifest = json.loads(files[MANIFEST])
    if manifest["name"] != "openscilang" or manifest["mcpServers"] != {
        "openscilang": {"command": "node", "args": ["${extensionPath}/plugins/openscilang/server/index.cjs"]}
    }:
        raise ValueError("Check the extension entry point")
    buffer = BytesIO()
    with ZipFile(buffer, "w") as package:
        for name in sorted(files):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, files[name], compress_type=ZIP_DEFLATED)
    return buffer.getvalue()


def build(destination):
    files = committed_files()
    payload = archive(files)
    digest = sha256(payload).hexdigest()
    destination.mkdir(parents=True, exist_ok=False)
    # With several release assets the CLI selects by OS prefix. All three
    # names carry the same portable Node and Python files.
    for platform in ("darwin", "linux", "win32"):
        name = f"{platform}.openscilang.zip"
        (destination / name).write_bytes(payload)
        print(f"{digest}  {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
