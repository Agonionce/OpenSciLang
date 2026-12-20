"""Build or check the offline MCP trial. No Node, network or installation needed."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = Path("mcp/clients")
PACKAGE = CLIENTS / "openscilang-check-0.2.0.zip"
CLIENT_FILES = {"check.cjs": "check.cjs", "setup.cjs": "setup.cjs", "README.md": "CHECK.md"}

# Digests of the uncompressed entries from the public openscilang-0.2.0.mcpb.
# tools/sync_plugin.py --check verifies the plugin copy against that release.
RUNTIME = {
    "server/index.cjs": "3da4c573be98311001646379473795cfcd1cf9759600489e0ebbc4861588f0d7",
    "casebook/sources-en.jsonl": "0120d6f7cd52f6571182804e55231e7b3cf49d88479716693ded2d51ee6de5ff",
    "casebook/sources-zh.jsonl": "ab1777fb50a944981ecc0e7b912423b1fe6d81d3b7e26528c5c34e11edfb0be9",
    "LICENSE": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "licenses/@modelcontextprotocol-core-2.6.0.txt": "0382b0057770ca05e9c350a50aa3b1c1fea84da0bc81d723bf00b9aa841be58a",
    "licenses/@modelcontextprotocol-server-2.6.0.txt": "0382b0057770ca05e9c350a50aa3b1c1fea84da0bc81d723bf00b9aa841be58a",
    "licenses/@opentelemetry-api-1.9.1.txt": "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4",
    "licenses/zod-4.6.7.txt": "3f1189b28e3866e0d979968d466b78f813f76827cfdca1fbb124cc0a5c8841f8",
}


def contents(root):
    root = root.resolve()
    plugin = root / "plugins/openscilang"
    licenses = {"licenses/" + p.name for p in (plugin / "licenses").iterdir()}
    if licenses != {name for name in RUNTIME if name.startswith("licenses/")}:
        raise ValueError("Review the MCP runtime licenses")
    files = {}
    for name, digest in RUNTIME.items():
        data = (plugin / name).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"Differs from the published MCP release: {name}")
        files[name] = data
    for name, source in CLIENT_FILES.items():
        path = root / CLIENTS / source
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Expected a regular client file: {path}")
        files[name] = path.read_text(encoding="utf-8").encode("utf-8")
    return files


def checksum(data):
    return f"{sha256(data).hexdigest()}  {PACKAGE.name}\n".encode("ascii")


def package(root=ROOT, *, check=False):
    root = root.resolve()
    files = contents(root)
    output = root / PACKAGE
    digest = output.with_suffix(".zip.sha256")
    for path in (output, digest):
        if path.resolve() != path:
            raise ValueError(f"Unexpected link: {path}")
    if check:
        data = output.read_bytes()
        if digest.read_bytes().replace(b"\r\n", b"\n") != checksum(data):
            raise ValueError(f"Wrong checksum: {digest}")
        # Validate the actual download, independent of the local zlib version.
        with ZipFile(BytesIO(data)) as archive:
            if archive.namelist() != sorted(files):
                raise ValueError("Unexpected, missing or out-of-order MCP trial files")
            for entry in archive.infolist():
                expected = files[entry.filename]
                if (entry.date_time != (1980, 1, 1, 0, 0, 0) or entry.create_system != 3
                        or entry.external_attr != 0o100644 << 16 or entry.compress_type != ZIP_DEFLATED
                        or entry.file_size != len(expected) or archive.read(entry) != expected):
                    raise ValueError(f"Stale MCP trial entry: {entry.filename}")
    else:
        buffer = BytesIO()
        with ZipFile(buffer, "w") as archive:
            for name, data in sorted(files.items()):
                entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
        payload = buffer.getvalue()
        output.write_bytes(payload)
        digest.write_bytes(checksum(payload))
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify the committed ZIP and checksum without writing")
    try:
        print(package(check=parser.parse_args().check))
    except (ValueError, OSError, BadZipFile) as error:
        parser.error(str(error))
