"""Replay the browser experiment, or extract the same windows from GWOSC HDF5."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE / "slices.json"
RATE = 4096
GPS = 1187008881
N = 1024
OFFSETS = [-16, -8, -4, 0, 4, 8, 16]
# Round the fractional second independently of the integer GPS epoch.
NEAREST = (389 * RATE + 500) // 1000
FILES = {
    "H-H1_LOSC_C00_4_V1-1187006834-4096.hdf5": "9e3f8a3adb966f6d70eeade0bc44bea2344f85b2af5233a3cba34a723984c9e2",
    "L-L1_LOSC_C00_4_V1-1187006834-4096.hdf5": "48eedcf12e5c6d5fea68c8c66facae657b72ad65c5d405d543dd87fcdaef5e0b",
    "H-H1_LOSC_CLN_4_V1-1187007040-2048.hdf5": "27c47e0620a4668d63d13b49e3a9291a9f73ba4ea56e745999d997f6ea0b2ff6",
    "L-L1_LOSC_CLN_4_V1-1187007040-2048.hdf5": "f6bad02d25ffd645048d56e34f941b0a219a34afac2170f658151c5b7e71fea2",
}


def extract(directory):
    import h5py

    out = {"attribution": "LIGO and Virgo via GWOSC, doi:10.7935/K5B8566F, CC BY 4.0. "
           "Selected strain samples and quality masks. See README.md for changes and credits.",
           "rate": RATE, "gpsSecond": GPS, "firstSample": NEAREST - N // 2,
           "offsets": OFFSETS, "H1": {}, "L1": {}}
    for filename, expected in FILES.items():
        path = directory / filename
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected bytes in {filename}")
        site = filename[2:4]
        version = "v1" if "_C00_" in filename else "v2"
        with h5py.File(path, "r") as f:
            strain = f["strain/Strain"]
            start = int(f["meta/GPSstart"][()])
            names = [k.decode() for k in f["quality/simple/DQShortnames"]]
            if (f["meta/Detector"][()].decode() != site or
                    start != int(filename.split("-")[2]) or strain.attrs["Xstart"] != start or
                    strain.attrs["Xspacing"] != 1 / RATE or
                    names[2] != "CBC_CAT2" or names[5] != "BURST_CAT2"):
                raise ValueError(f"Unexpected metadata in {filename}")
            rows, flags = [], []
            for t in OFFSETS:
                second = GPS + t - start
                i = second * RATE + out["firstSample"]
                x = strain[i:i + N]
                if x.shape != (N,) or not np.isfinite(x).all() or (i + N - 1) // RATE != second:
                    raise ValueError("Incomplete window or wrong one-second quality bin")
                rows.append(x.tolist())
                flags.append(int(f["quality/simple/DQmask"][second]))
            out[site][version] = {"start": start, "mask": flags, "samples": rows}
    return out


def _is_int(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))


def _samples(raw):
    # JSON booleans disappear into a float array if we promote the rows first.
    if not isinstance(raw, np.ndarray) and any(
        isinstance(v, (bool, np.bool_)) for v in np.asarray(raw, dtype=object).flat
    ):
        raise ValueError("Boolean values are invalid strain samples")
    arr = np.asarray(raw)
    if arr.shape != (len(OFFSETS), N) or arr.dtype.kind not in ("i", "u", "f"):
        raise ValueError(f"Expected ({len(OFFSETS)}, {N}) real samples")
    arr = arr.astype(float, copy=False)
    if not np.isfinite(arr).all():
        raise ValueError("Expected finite strain samples")
    return arr


def measures(x, power, bridge):
    if not isinstance(bridge, (bool, np.bool_)):
        raise TypeError("bridge must be a bool")
    if isinstance(power, (bool, np.bool_)) or not isinstance(power, (int, float, np.integer, np.floating)) or power not in (0, 2, 4):
        raise ValueError("Window power must be 0, 2, or 4")
    x = _samples(x)
    if bridge:
        x = x - np.linspace(x[:, 0], x[:, -1], N).T
    weights = np.sin(np.pi * np.arange(N) / N) ** power
    y = (x - x.mean(axis=1, keepdims=True)) * weights
    f = np.fft.rfftfreq(N, 1 / RATE)
    bins = np.fft.rfft(y)[:, (80 <= f) & (f < 160)]
    p = 2 * (abs(bins) ** 2).sum(axis=1) / (N * np.dot(weights, weights))
    # Match the browser experiment, which displays each of the seven powers.
    if not (np.isfinite(p).all() and (p > 0).all()):
        raise ValueError("All window band powers must be finite and positive")
    ratio = p[3] / np.delete(p, 3).max()
    if not np.isfinite(ratio):
        raise ValueError("Band power ratio must be finite")
    return p, ratio


def replay(data):
    if (not isinstance(data.get("offsets"), list)
            or not all(_is_int(v) for v in data["offsets"]) or data["offsets"] != OFFSETS
            or any(not _is_int(data.get(k)) or data[k] != v
                   for k, v in (("rate", RATE), ("gpsSecond", GPS), ("firstSample", NEAREST - 512)))):
        raise ValueError("Unexpected GPS grid")
    for site in ("L1", "H1"):
        a, b = (_samples(data[site][v]["samples"]) for v in ("v1", "v2"))
        if site == "L1":
            inside = abs(1000 * (np.arange(N) + data["firstSample"]) - 389 * RATE) <= 100 * RATE
            print("L1 v2 nonzero samples in gate core", np.count_nonzero(b[3, inside]), "/", inside.sum())
        for bridge in (False, True):
            for power in (0, 2, 4):
                p, ratio = measures(a - b, power, bridge)
                print(site, "bridge" if bridge else "original", power, f"ratio={ratio:.9g}",
                      *(f"{n:.8e}" for n in p))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="check four original files in this directory")
    parser.add_argument("--export", type=Path, help="write fresh JSON to a new file with --source")
    args = parser.parse_args()
    if args.export and not args.source:
        parser.error("--export requires --source")
    if args.source:
        actual = extract(args.source)
        if args.export:
            with args.export.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(actual, out, separators=(",", ":"), allow_nan=False)
                out.write("\n")
        elif actual != json.loads(DATA.read_bytes()):
            raise ValueError("Released slices differ from the GWOSC files")
        else:
            print("All four digests and all extracted values match.")
    replay(json.loads((args.export or DATA).read_bytes()))
