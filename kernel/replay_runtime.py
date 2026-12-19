"""Known-answer tests for the single-frame circuit, on a trusted x86-64 Linux host."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import platform
import subprocess
import sys


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def vectors():
    # Include each possible value of each wire, overflow boundaries and swapped loads.
    cases = set(product((0, 1, 2, 3, 4, 127, 128, 254, 255), repeat=3))
    for i in range(256):
        cases.update(((i, 3, 4), (7, i, 11), (5, 13, i)))
    return sorted(cases)


def check(exe: Path, expected: str):
    require(sys.platform == "linux" and platform.machine() == "x86_64", "Needs x86-64 Linux")
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Unexpected executable")
    trace = sha256()

    def test(frame, code, output):
        proc = subprocess.run([exe], input=frame, capture_output=True, env={}, timeout=5)
        require((proc.returncode, proc.stdout, proc.stderr) == (code, output, b""),
                f"Unexpected result for {frame.hex()}")
        trace.update(bytes([len(frame)]) + frame + bytes([code]) + proc.stdout)

    cases = vectors()
    for i, a, b in cases:
        test(bytes((i, a, b)), 0, (i * a + i * b).to_bytes(4, "little"))
    for frame in (b"", b"\x01", b"\x01\x02"):
        test(frame, 1, b"")
    # Single read, extra bytes are outside the frame.
    test(bytes((2, 3, 4, 99)), 0, (14).to_bytes(4, "little"))
    with open("/dev/full", "wb", buffering=0) as sink:
        proc = subprocess.run([exe], input=bytes((2, 3, 4)), stdout=sink,
                              stderr=subprocess.PIPE, env={}, timeout=5)
    require(proc.returncode == 2 and not proc.stderr, "Expected write error")
    trace.update(b"full\x02")
    require(sha256(exe.read_bytes()).hexdigest() == expected, "Executable changed")
    return {"full_frames": len(cases), "short_frames": 3, "trailing_byte": 1,
            "write_error": 1, "transcript_sha256": trace.hexdigest(),
            "elf_sha256": expected}
