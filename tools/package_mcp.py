"""Package the local MCP server for desktop clients and npx. No publishing."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import tarfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
MCP = ROOT / "mcp"
ENTRY = "server/index.cjs"
REPO = "https://github.com/Ephemeral6/OpenSciLang"


def encode(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def files():
    # The allow list is intentional. No local config, answers, models or PRs.
    package = json.loads((MCP / "package.json").read_text(encoding="utf-8"))
    manifest = json.loads((MCP / "manifest.json").read_text(encoding="utf-8"))
    if package["version"] != manifest["version"] or manifest["server"]["entry_point"] != ENTRY:
        raise ValueError("Check the MCPB version and entry point")
    info = {key: package[key] for key in ("name", "version", "license", "homepage",
                                          "description", "engines", "repository")}
    info["bin"] = {"openscilang-mcp": ENTRY}
    script = subprocess.check_output(["node", "bundle.cjs"], cwd=MCP)
    if not script.startswith(b"#!/usr/bin/env node\n") or str(ROOT).encode() in script:
        raise ValueError("Unexpected bundle header or local path")
    result = {ENTRY: script, "manifest.json": encode(manifest), "package.json": encode(info)}
    for name in ("LICENSE", "casebook/sources-en.jsonl", "casebook/sources-zh.jsonl"):
        result[name] = (ROOT / name).read_text(encoding="utf-8").encode()
    # The bundled JS combines these projects. Preserve their license texts.
    lock = json.loads((MCP / "package-lock.json").read_text(encoding="utf-8"))
    libraries = {key for key, entry in lock["packages"].items() if key and not entry.get("dev")}
    for name in ("@modelcontextprotocol/core", "@modelcontextprotocol/server", "zod", "@opentelemetry/api"):
        key = "node_modules/" + name
        libraries.remove(key)
        version = lock["packages"][key]["version"]
        result[f"licenses/{name.replace('/', '-')}-{version}.txt"] = (MCP / key / "LICENSE").read_bytes()
    if libraries:
        raise ValueError("Review additional runtime licenses")
    return info, result


def build(dest):
    info, contents = files()
    version = info["version"]
    dest.mkdir(parents=True, exist_ok=True)
    bundle = dest / f"openscilang-{version}.mcpb"
    with ZipFile(bundle, "w") as archive:
        for name, data in sorted(contents.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = (0o100755 if name == ENTRY else 0o100644) << 16
            archive.writestr(entry, data)
    tarball = dest / f"openscilang-mcp-{version}.tgz"
    with tarball.open("wb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w", format=tarfile.USTAR_FORMAT) as tar:
            for name, data in sorted(contents.items()):
                entry = tarfile.TarInfo("package/" + name)
                entry.size = len(data)
                entry.mode = 0o755 if name == ENTRY else 0o644
                tar.addfile(entry, io.BytesIO(data))
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    descriptor = {
        "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
        "name": "io.github.Ephemeral6/openscilang", "title": "OpenSciLang",
        "description": info["description"], "version": version, "websiteUrl": info["homepage"],
        "repository": {"url": REPO, "source": "github"},
        "packages": [{"registryType": "mcpb", "identifier": f"{REPO}/releases/download/mcp-{version}/{bundle.name}",
                      "fileSha256": digest(bundle), "transport": {"type": "stdio"}}]
    }
    meta = dest / "server.json"
    meta.write_bytes(encode(descriptor))
    (dest / "SHA256SUMS").write_text("".join(
        f"{digest(path)}  {path.name}\n" for path in (bundle, tarball, meta)), encoding="utf-8", newline="\n")
    print(bundle.name, tarball.name, meta.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
