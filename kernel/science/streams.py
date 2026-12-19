"""Reconstruct two public streams. Only compare() can launch a pinned ELF."""

import hashlib
from itertools import product
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


# Immutable pins for the two reviewed builds. No executable path or digest is
# taken from a PR, a build log or a caller-supplied receipt.
ELF_SHA256 = {
    "velocity_io": "c87549c52fff7773fc163a2ded3330a6f605434a6269ada7998524909c379c38",
    "heat_io": "90499293158c07c4287f922cb3747f802c0941ba5f69ee29ae57ac10b3b083b0",
}


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _velocity():
    for p, q in product(range(256), repeat=2):
        # G = (p+q)/256, E = 256(p+q)/(256^2+pq). Compare 1000|G-E| <= E
        # at the common positive denominator, including the zero pair.
        numerator = 256 * (p + q)
        denominator = 256**2 + p * q
        error = abs((p + q) * denominator - 256 * numerator)
        ok = 1000 * error <= 256 * numerator
        yield bytes((p, q)), bytes((1, p + q)) if ok else bytes(2)


def _temperatures():
    for a, t in product(range(256), repeat=2):
        yield (a, t, (a + 3*t) % 256, (a ^ t) if a % 5 == 0 else 0,
               257*a, 256*t + a, 65535 - 257*t)
    mesh = [(1, 2, 2), (1, 3, 2), (2, 1, 2), (0, 255, 0),
            (255, 0, 1), (255, 255, 255), (0, 0, 0), (254, 127, 254)]
    for params, boundary in product(mesh, (0, 1, 255)):
        for nodes in product((0, 1, 65534, 65535), repeat=3):
            yield (*params, boundary, *nodes)


def _heat():
    for data in _temperatures():
        frame = struct.pack("<4B3H", *data)
        a, t, dx, boundary, left, center, right = data
        mass, side = dx**2, a * t
        middle = mass - 2*side
        if mass == 0 or middle < 0:
            yield frame, bytes(3)
            continue
        # Positive rational stencil weights. CFL is checked even at a boundary.
        weighted = 0 if boundary else side * (left + right) + middle * center
        whole, remainder = divmod(weighted, mass)
        yield frame, struct.pack("<BH", 1, whole + (2*remainder >= mass))


def reference(name: str) -> tuple[bytes, bytes, dict]:
    """Return request bytes, expected reply bytes and data-only corpus fields."""
    if name == "velocity_io":
        pr, width, stream = 301, 2, _velocity()
    elif name == "heat_io":
        pr, width, stream = 326, 10, _heat()
    else:
        raise ValueError("unknown streaming kernel")
    requests, replies = bytearray(), bytearray()
    accepted = frames = 0
    for request, reply in stream:
        requests.extend(request)
        replies.extend(reply)
        accepted += reply[0]
        frames += 1
    return bytes(requests), bytes(replies), {
        "pr": pr, "frame_bytes": width, "frames": frames, "accepted": accepted,
        "request_sha256": _sha(requests), "reply_sha256": _sha(replies),
    }


def _runner_temp() -> Path:
    # Guard against unintended execution. Workflow permissions and the reviewed
    # checkout remain the trust boundary. Environment variables are not attestations.
    required = {
        "GITHUB_ACTIONS": "true", "GITHUB_SERVER_URL": "https://github.com",
        "GITHUB_REPOSITORY": "Ephemeral6/OpenSciLang",
        "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch",
        "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_OS": "Linux", "RUNNER_ARCH": "X64",
    }
    if any(os.environ.get(k) != v for k, v in required.items()):
        raise PermissionError("requires manual hosted execution on reviewed main")
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise PermissionError("requires x86-64 Linux")
    release = Path("/etc/os-release").read_text(encoding="utf-8").splitlines()
    if not {"ID=ubuntu", 'ID="ubuntu"'}.intersection(release):
        raise PermissionError("requires Ubuntu")
    scratch = Path(os.environ.get("RUNNER_TEMP", ""))
    if not scratch.is_absolute() or not scratch.is_dir():
        raise PermissionError("missing absolute runner temporary directory")
    return scratch.resolve(strict=True)


def compare(name: str, image: Path) -> dict:
    """Compare the full stream and all incomplete zero suffix lengths.

    The caller must separately check the fresh theorem and verdict. Neither
    digest can be established by exercising the program.
    """
    if name not in ELF_SHA256:
        raise ValueError("unknown streaming kernel")
    scratch = _runner_temp()
    raw = image.read_bytes()
    digest = _sha(raw)
    if digest != ELF_SHA256[name]:
        raise ValueError(f"{name} ELF digest mismatch")
    request, reply, record = reference(name)
    truncated = []
    # Execute a private copy of exactly the bytes hashed above. Never invoke
    # the supplied path, which may be a mutable Bazel output symlink.
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        executable = Path(directory) / "program"
        with executable.open("xb") as handle:
            handle.write(raw)
        executable.chmod(0o500)
        for length in range(record["frame_bytes"]):
            proc = subprocess.run(
                [str(executable)], cwd=directory, env={}, timeout=30,
                input=request + bytes(length), capture_output=True, check=False,
            )
            if proc.returncode != int(length != 0) or proc.stderr or proc.stdout != reply:
                raise RuntimeError(
                    f"{name} suffix={length} exit={proc.returncode} "
                    f"stderr_bytes={len(proc.stderr)} stdout_sha256={_sha(proc.stdout)}"
                )
            if length:
                truncated.append(length)
    return {**record, "elf": digest, "truncated_suffix_lengths": truncated}


if __name__ == "__main__":
    # Offline only. Never label generated reference data as execution evidence.
    print(json.dumps({name: reference(name)[2] for name in ELF_SHA256}, indent=2))
