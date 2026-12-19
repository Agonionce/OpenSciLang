"""Copy a reviewed MCP release into the installable plugin, or verify the copy."""
import argparse
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

from package_editors import MCPB_SHA256, ROOT, VERSION

PLUGIN = ROOT / "plugins" / "openscilang"
FILES = (
    "LICENSE",
    "casebook/sources-en.jsonl",
    "casebook/sources-zh.jsonl",
    "licenses/@modelcontextprotocol-core-2.6.0.txt",
    "licenses/@modelcontextprotocol-server-2.6.0.txt",
    "licenses/@opentelemetry-api-1.9.1.txt",
    "licenses/zod-4.6.7.txt",
    "server/index.cjs",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help=f"Path to openscilang-{VERSION}.mcpb")
    parser.add_argument("--check", action="store_true", help="Compare without writing files")
    args = parser.parse_args()
    data = args.bundle.read_bytes()
    if hashlib.sha256(data).hexdigest() != MCPB_SHA256:
        raise SystemExit("Bundle differs from the pinned public release")
    with ZipFile(io.BytesIO(data)) as archive:
        if sorted(archive.namelist()) != sorted((*FILES, "manifest.json", "package.json")):
            raise SystemExit("Review the bundle contents before changing the allowlist")
        for name in FILES:
            dest = PLUGIN / name
            expected = archive.read(name)
            if args.check:
                if not dest.is_file() or dest.read_bytes() != expected:
                    raise SystemExit(f"Plugin differs from the pinned release at {name}")
            else:
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(expected)
    print(f"Plugin server, prompt files and licenses match MCP {VERSION}")


if __name__ == "__main__":
    main()
