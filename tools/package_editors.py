"""Build a local editor kit from the pinned, public MCPB. Never publish or install."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = "0.2.0"
MCPB_SHA256 = "b0eb76b6e246dcaa3b7d2128ae308893558dc77af8f34e85ac0115fca5f5532d"


def build(bundle, destination):
    data = bundle.read_bytes()
    if sha256(data).hexdigest() != MCPB_SHA256:
        raise ValueError(f"Use the published openscilang-{VERSION}.mcpb with the expected SHA-256")
    with ZipFile(BytesIO(data)) as src:
        files = {name: src.read(name) for name in src.namelist()}
    for name in ["setup.cjs", "OFFLINE.md"]:
        files[name] = (ROOT / "mcp/clients" / name).read_text(encoding="utf-8").encode()
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / f"openscilang-editors-{VERSION}.zip"
    with ZipFile(output, "x") as archive:
        for name, contents in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = ZIP_DEFLATED
            archive.writestr(entry, contents)
    checksum = sha256(output.read_bytes()).hexdigest() + "  " + output.name + "\n"
    output.with_suffix(".zip.sha256").write_bytes(checksum.encode())
    print(checksum, end="")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mcpb", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.mcpb, args.destination)
