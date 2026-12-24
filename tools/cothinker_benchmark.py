"""Do the Fig. 5 Faradaic efficiencies identify ketene release or an acetate rate?

Choudhury et al., arXiv:2607.08003, pp. 4–6, 9–10 and 15. Python 3.11+,
offline. Fractions are exact for the constructed flows and digitized targets.
--raw-dir authenticates the PDF and its Fig. 5 raster. It does not infer bar
positions or experimental precision from the image.
"""
import argparse
from dataclasses import asdict, dataclass, replace
from fractions import Fraction as F
import hashlib
from itertools import combinations
import json
from math import exp
import os
from pathlib import Path
import stat
import sys
from typing import Iterator, NamedTuple
import zlib


REGISTRY = Path(__file__).resolve().parents[1] / "conjectures.json"
PDF_NAMES = ("2607.08003.pdf", "paper.pdf", "2607.08003v1.pdf")
PDF_BYTES = 5_328_882
PDF_SHA256 = "425706856c25d573f7323a88f8296045e21cb3dd617435d8a964ed2813e5cb3a"
FIG5_WIDTH, FIG5_HEIGHT = 1377, 1095
FIG5_LENGTH = 278_343
FIG5_SHA256 = "7308bd34c9a9e6d734d15dc80c504e900e1505628acc907f1d14d73251af50da"
LOCATOR = "Fig. 2 · Table 1 · CO* + CH₂*"
PAPER_URL = "https://arxiv.org/abs/2607.08003"


def verify_figure5(pdf: bytes) -> dict:
    """Read the fixed image XObject of the pinned edition, including its line breaks."""
    header = (
        f"\n80 0 obj\n<< /Type /XObject /Subtype /Image /Width {FIG5_WIDTH} /Height {FIG5_HEIGHT} "
        "/Interpolate true\n/ColorSpace 5 0 R /Intent /Perceptual /SMask 81 0 R "
        f"/BitsPerComponent 8 /Length\n{FIG5_LENGTH} /Filter /FlateDecode >>\nstream\n"
    ).encode("ascii")
    offset = pdf.find(header)
    if offset < 0:
        raise ValueError("Fig. 5 image object 80 0 missing or header mismatch")
    start = offset + len(header)
    end = start + FIG5_LENGTH
    if not pdf.startswith(b"\nendstream\nendobj\n", end):
        raise ValueError("Fig. 5 compressed stream length mismatch")
    rgb = zlib.decompress(pdf[start:end])
    if len(rgb) != FIG5_WIDTH * FIG5_HEIGHT * 3:
        raise ValueError(f"Fig. 5 RGB size mismatch: {len(rgb)} bytes")
    digest = hashlib.sha256(rgb).hexdigest()
    if digest != FIG5_SHA256:
        raise ValueError(f"Fig. 5 RGB SHA-256 mismatch: {digest}")
    return {"object": "80 0", "width": FIG5_WIDTH, "height": FIG5_HEIGHT,
            "compressed_bytes": FIG5_LENGTH, "rgb_bytes": len(rgb), "sha256": digest}


def _is_link(path: Path) -> bool:
    # Include directory junctions on Windows with Python 3.11.
    return path.is_symlink() or (
        os.name == "nt"
        and os.path.lexists(path)
        and path.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def verify_raw_dir(raw_dir: Path) -> dict:
    """Use the first listed filename present. A bad match fails immediately."""
    if _is_link(raw_dir):
        raise ValueError(f"Symlinked raw directory rejected: {raw_dir}")
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Missing raw directory: {raw_dir}")
    files = {p.name: p for p in raw_dir.iterdir()}
    for name in PDF_NAMES:
        if name in files:
            path = files[name]
            if _is_link(path):
                raise ValueError(f"Symlinked PDF rejected: {path}")
            if not path.is_file():
                raise ValueError(f"Expected regular PDF file: {path}")
            break
    else:
        raise FileNotFoundError(f"Missing PDF in {raw_dir}, expected one of {PDF_NAMES}")
    with path.open("rb") as handle:
        data = handle.read(PDF_BYTES + 1)
    if len(data) != PDF_BYTES:
        raise ValueError(f"PDF size mismatch for {name}: {len(data)} != {PDF_BYTES} bytes")
    digest = hashlib.sha256(data).hexdigest()
    if digest != PDF_SHA256:
        raise ValueError(f"SHA-256 mismatch for {name}: {digest} != {PDF_SHA256}")
    return {"file": name, "bytes": len(data), "sha256": digest, "figure5": verify_figure5(data)}


def audit_registry() -> dict:
    """Use the entry status, overriding the collection's 'unreported'."""
    catalog = json.loads(REGISTRY.read_text(encoding="utf-8"))
    collection, = (c for c in catalog["collections"] if c["id"] == "cothinker")
    entry, = (e for e in collection["entries"] if e["key"] == "ketene")
    task = f"{collection['id']}-{entry['key']}"
    fields = {
        "task": task, "source": f"src-{task}", "status": entry["status"],
        "locator": entry["locator"], "guide_locator": entry["guide"]["locator"],
        "url": entry["url"], "published": collection["published"],
        "model": collection["model"],
    }
    expected = {
        "task": "cothinker-ketene", "source": "src-cothinker-ketene", "status": "indirect",
        "locator": LOCATOR, "guide_locator": LOCATOR, "url": PAPER_URL,
        "published": "2026-07-09", "model": "CoThinker · GPT-5.4",
    }
    for key, value in expected.items():
        if fields[key] != value:
            raise ValueError(f"conjectures.json {key}: {fields[key]!r} != {value!r}")
    return fields


class Step(NamedTuple):
    inputs: tuple[str, ...]
    product: str
    process: str


# Fig. 2a/b, p. 4. Follow the first precursor, retaining the second CO* in
# each coupling. Merge HCCO* labels, omit site suffixes and lump multi-step
# arrows. This projection cannot recover all 32 nodes or 41 elementary steps.
FIG2 = (
    Step(("CO2(g)",), "CO2(aq)", "dissolution"),
    Step(("CO2(aq)",), "CO2*", "adsorption at Fe-modified site"),
    Step(("CO2*",), "COOH*", "PCET"),
    Step(("COOH*",), "CO*", "PCET with water release, CO* coverage at Table 1 #5"),
    Step(("CO*",), "CO", "CO(g) desorption"),
    Step(("CO*", "CO*"), "OCCO*", "Cu ensemble coupling"),
    Step(("OCCO*",), "OCCOH*", "protonation"),
    Step(("OCCOH*",), "HCCO*", "reduction"),
    Step(("CO*",), "CHO*", "Fe-stabilized PCET"),
    Step(("CHO*",), "CH4", "C1 path"),
    Step(("CHO*", "CO*"), "COCHO*", "coupling, Table 1 #3"),
    Step(("COCHO*",), "HCCO*", "reduction"),
    Step(("HCCO*",), "HCCOH*", "Buffer-H protonation, Table 1 #2"),
    Step(("HCCOH*",), "CCH*", "ethylene branch"),
    Step(("CCH*",), "CH2CH*", "ethylene branch"),
    Step(("CH2CH*",), "C2H4", "ethylene branch"),
    Step(("HCCO*",), "H2CCO*", "PCET to adsorbed ketene, Table 1 #4"),
    Step(("H2CCO*",), "CH3CHO", "further PCET"),
    Step(("CH3CHO",), "C2H5OH", "oxygenate branch"),
    Step(("H2CCO*",), "H2CCO(aq)", "ketene desorption"),
    Step(("H2CCO(aq)",), "CH3COO-", "OH- capture and hydrolysis, Table 1 #1"),
)
BOX_PRODUCTS = {"CH3COO-", "C2H4", "CO", "CH4"}
PAGE5_PRODUCTS = {"CH3COO-", "C2H4", "C2H5OH", "CH4", "HCOO-"}
PLOTTED = ("HCOO-", "CH3OH", "CH3COO-")


def paths_to(steps: tuple[Step, ...], target: str) -> list[tuple[Step, ...]]:
    """Enumerate precursor paths in the acyclic Figure 2 projection."""
    if target == "CO2(g)":
        return [()]
    return [
        (*prefix, edge)
        for edge in steps if edge.product == target
        for prefix in paths_to(steps, edge.inputs[0])
    ]


def graph_audit(steps: tuple[Step, ...]) -> dict:
    paths = paths_to(steps, "H2CCO*")
    precursors = {s for edge in steps for s in edge.inputs}
    products = {edge.product for edge in steps}
    terminals = products - precursors
    union = terminals | PAGE5_PRODUCTS
    couplings = {edge for path in paths for edge in path if len(edge.inputs) == 2}
    ch2_nodes = sorted(s for s in products | precursors if "CH2" in s)
    return {
        "reported_fig2_and_p13": {"nodes": 32, "edges": 41, "paths": 9, "products": 4},
        "scope": "Visible branches only. Formate comes from Fig. 1 and p. 5. CO is a gas outlet.",
        "claim": "Abstract and p. 12 propose CO* + CH2*. Table 1 #3 and Table 2 name CO–CHO.",
        "projected_steps": [edge._asdict() for edge in steps],
        "ketene_paths": [["CO2(g)", *(e.product for e in path)] for path in paths],
        "couplings_to_ketene": sorted(" + ".join(e.inputs) + " -> " + e.product for e in couplings),
        "ch2_star_node": "CH2*" in ch2_nodes,
        "co_ch2_to_ketene": any(set(e.inputs) == {"CO*", "CH2*"} for e in couplings),
        "ch2_labels": ch2_nodes,
        "ch2_terminal_products": sorted(
            t for t in terminals if any(e.product in ch2_nodes for p in paths_to(steps, t) for e in p)
        ),
        "fig2b_box": sorted(BOX_PRODUCTS), "fig2a_outlets": sorted(terminals),
        "page5": sorted(PAGE5_PRODUCTS), "combined": sorted(union),
        "beyond_box": sorted(union - BOX_PRODUCTS),
        "fig5b_plotted": PLOTTED, "outside_combined": sorted(set(PLOTTED) - union),
        "unplotted_including_her": sorted((union | {"H2"}) - set(PLOTTED)),
    }


# Native 220 ppi coordinates from ghost-co-ch2-route-untested-design-and-fig5-audit.json §6.
# All bar values are in FE percentage points. A zero denotes no visible segment.
PH = ("6.8", "7.5")
FIG5A = {
    "4:1": (F("6.04"), F("16.09")),
    "3:1": (F("10.00"), F("30.08")),
    "2:1": (F("15.01"), F("28.06")),
    "1:1": (F("30.02"), F("32.06")),
}
Y0_5B = F("473.870")
S_5B = F("3.39974")
FIG5B_BOUNDS = {  # y at formate, formate + methanol, and stack top, in px
    ("4:1", "6.8"): (F("208.57"), F("198.42"), F("177.89")),
    ("4:1", "7.5"): (F("439.58"), F("415.56"), F("361.72")),
    ("3:1", "6.8"): (F("269.60"), F("256.41"), F("222.50")),
    ("3:1", "7.5"): (Y0_5B,       F("456.53"), F("354.75")),
    ("2:1", "6.8"): (F("405.62"), F("371.55"), F("320.73")),
    ("2:1", "7.5"): (Y0_5B,       F("439.53"), F("344.64")),
    ("1:1", "6.8"): (F("412.55"), F("385.41"), F("283.57")),
    ("1:1", "7.5"): (Y0_5B,       F("453.41"), F("344.64")),
}
FIG5C = {  # Cu:Fe 4:1 and 1:1, respectively
    "HCO3-": (F("6.02"), F("32.03")),
    "PO4^3-": (F("5.03"), F("20.04")),
    "Cl-": (F("9.02"), F("12.02")),
}


class Bar(NamedTuple):
    acetate: F
    formate: F
    methanol: F

    def products(self) -> dict[str, F]:
        return {"HCOO-": self.formate, "CH3OH": self.methanol, "CH3COO-": self.acetate}


def stack(bounds: tuple[F, F, F]) -> tuple[Bar, Bar]:
    """Return raw and displayed segments. Round shared boundaries only once."""
    f, fm, total = ((Y0_5B - y) / S_5B for y in bounds)
    raw = Bar(total - fm, f, fm - f)
    df, dfm, dt = (round(v, 1) for v in (f, fm, total))
    shown = Bar(dt - dfm, df, dfm - df)
    if min(raw) < 0 or sum(raw) != total or sum(shown) != dt:
        raise ArithmeticError(f"Invalid 5b stack at {bounds}")
    return raw, shown


FIG5B = {key: stack(bounds) for key, bounds in FIG5B_BOUNDS.items()}


def figure5_audit() -> dict:
    response, stacks = {}, {}
    deviations, gaps = [], []
    for ratio, (low, high) in FIG5A.items():
        response[ratio] = {
            "6.8": low, "7.5": high, "delta_pp": high - low, "fold": high / low,
            "fold_bounds_1pp": [(high - 1) / (low + 1), (high + 1) / (low - 1)],
        }
        stacks[ratio] = {}
        for ph, acetate in zip(PH, (low, high), strict=True):
            raw, shown = FIG5B[ratio, ph]
            deviations.extend(abs(v - round(v)) for v in (*raw, sum(raw)))
            gaps.append(abs(acetate - raw.acetate))
            stacks[ratio][ph] = {
                **shown._asdict(), "total": sum(shown), "unplotted": 100 - sum(shown),
                "before_rounding": raw._asdict(),
            }
    if max(deviations) > F("0.17") or max(gaps) > F("0.30"):
        raise ArithmeticError("Native Fig. 5b integer or cross-panel control failed")
    buffers = {r: {ion: pair[i] for ion, pair in FIG5C.items()} for i, r in enumerate(("4:1", "1:1"))}
    gap = {r: bars["HCO3-"] - response[r]["6.8"] for r, bars in buffers.items()}
    if gap["1:1"] != F("2.01"):
        raise ArithmeticError("Fig. 5c minus 5a bicarbonate discrepancy changed")
    return {
        "precision": "Digitized FE (%) at 220 ppi. 5a/c to 0.01 pp, 5b cumulative boundaries "
                     "to 0.1 pp. Approximate readings, no experimental error bars.",
        "fig5a": response, "fig5b": stacks, "fig5c_at_6.8": buffers,
        "highest": {key: max(response, key=lambda r: response[r][key])
                    for key in ("7.5", "delta_pp", "fold")},
        "max_raw_5b_integer_distance_pp": max(deviations),
        "max_raw_ab_acetate_gap_pp": max(gaps),
        "bicarbonate_c_minus_a_pp": gap,
        "min_common_halfwidth_1to1_pp": abs(gap["1:1"]) / 2,
    }


M1 = "ketene_desorption_oh_capture"
M2 = "direct_surface_acyl_hydroxide"
M3 = "upstream_her_formate_gating"
M4 = "constant_acetate_rate"
MODELS = {"M1": M1, "M2": M2, "M3": M3, "M4": M4}
ACETATE, ETHANOL = "CH3COO-", "C2H5OH"
ELECTRONS = {"H2": 2, "CO": 2, "HCOO-": 2, "CH3OH": 6, "CH4": 8,
             "CH3COO-": 8, "C2H4": 12, "C2H5OH": 12}
CARBONS = {"H2": 0, "CO": 1, "HCOO-": 1, "CH3OH": 1, "CH4": 1,
           "CH3COO-": 2, "C2H4": 2, "C2H5OH": 2}


class Case(NamedTuple):
    panel: str
    cu_fe: str
    ph: str
    buffer: str
    bar: Bar


def sweep() -> list[Case]:
    """Separate 8 + 8 + 6 readings. Only 5b constrains the co-products."""
    cases = []
    for ratio, pair in FIG5A.items():
        for ph, acetate in zip(PH, pair, strict=True):
            _, bar = FIG5B[ratio, ph]
            cases.append(Case("5a", ratio, ph, "HCO3-", bar._replace(acetate=acetate)))
            cases.append(Case("5b", ratio, ph, "HCO3-", bar))
    for ion, pair in FIG5C.items():
        for ratio, acetate in zip(("4:1", "1:1"), pair, strict=True):
            cases.append(Case("5c", ratio, "6.8", ion, Bar(acetate, F(20), F(5))))
    return cases


@dataclass(frozen=True)
class Branches:
    """Two independent molar inputs, four molecular probabilities and three rate ratios."""
    r_co2_consumed: F
    r_her: F
    formate_given_co2: F
    methanol_given_co: F
    coupled_given_remaining_co: F
    bound_given_hcco: F
    k_desorp: F
    k_capture: F
    k_surface: F

    def scaled(self, factor: F) -> "Branches":
        return replace(self, r_co2_consumed=self.r_co2_consumed * factor, r_her=self.r_her * factor)


@dataclass(frozen=True)
class Flux:
    r: dict[str, F]
    j: dict[str, F]
    j_total: F
    fe: dict[str, F]
    r_co2_consumed: F
    co: F
    hcco: F
    bound: F
    reduced: F
    surface: F
    aqueous: F
    captured: F
    readsorbed: F


def flux(p: Branches) -> Flux:
    """Forward model in mol/time. Only terminal products receive current weights.

    Each C2 event takes two CO* units. Unpaired CO* yields equal moles
    of CO and methane. Reduction on the surface and readsorption in solution
    have unit competing rates. Readsorbed ketene proceeds to ethanol.
    """
    formate = p.r_co2_consumed * p.formate_given_co2
    co = p.r_co2_consumed - formate
    methanol = co * p.methanol_given_co
    remaining = co - methanol
    coupled = remaining * p.coupled_given_remaining_co
    hcco = coupled / 2
    bound = hcco * p.bound_given_hcco
    reduced = bound / (1 + p.k_desorp + p.k_surface)
    surface = reduced * p.k_surface
    aqueous = reduced * p.k_desorp
    readsorbed = aqueous / (1 + p.k_capture)
    captured = readsorbed * p.k_capture
    r = {
        "H2": p.r_her, "HCOO-": formate, "CH3OH": methanol,
        "CO": (remaining - coupled) / 2, "CH4": (remaining - coupled) / 2,
        "C2H4": hcco - bound, ETHANOL: reduced + readsorbed, ACETATE: surface + captured,
    }
    j = {k: ELECTRONS[k] * rate for k, rate in r.items()}
    j_total = sum(j.values())
    fe = {k: current / j_total for k, current in j.items()}

    # Conservation tests are part of the benchmark, including under python -O.
    balances = {
        "CO2": (p.r_co2_consumed, r["HCOO-"] + co),
        "CO*": (co, r["CH3OH"] + r["CO"] + r["CH4"] + 2 * hcco),
        "HCCO*": (hcco, r["C2H4"] + bound),
        "H2CCO*": (bound, reduced + surface + aqueous),
        "H2CCO(aq)": (aqueous, captured + readsorbed),
        "C2 commitment": (bound, r[ACETATE] + r[ETHANOL]),
        "total carbon": (p.r_co2_consumed, sum(CARBONS[k] * r[k] for k in r)),
    }
    for node, (inflow, outflow) in balances.items():
        if inflow != outflow:
            raise ArithmeticError(f"Carbon imbalance at {node}: {inflow} != {outflow}")
    # Independent electron inventory: 2 e per CO*, then 4 more per bound C2,
    # zero for hydrolysis and 4 for ethanol. Ethylene needs 8 beyond two CO*.
    electrons = (2 * (r["H2"] + formate + co) + 4 * methanol + 6 * r["CH4"]
                 + 8 * r["C2H4"] + 4 * bound + 4 * r[ETHANOL])
    if j_total != electrons or sum(fe.values()) != 1 or min(fe.values()) < 0:
        raise ArithmeticError("Faradaic charge balance failed")
    # Cross-multiply so the balance also holds with the entire bound branch off.
    if fe[ACETATE] * r[ETHANOL] != F(2, 3) * fe[ETHANOL] * r[ACETATE]:
        raise ArithmeticError("Acetate/ethanol electron weighting failed")
    return Flux(r, j, j_total, fe, p.r_co2_consumed, co, hcco, bound, reduced, surface,
                aqueous, captured, readsorbed)


def parameterizations(bar: Bar) -> dict[str, Branches]:
    """Inverse construction at unit total current, then set M4's acetate current to 1.

    a, f, m are molar rates. The equimolar CO/CH4 mixture costs 5 e per
    carbon on average. M1/M2 fix coupling and solve for HER. M3/M4 fix HER
    and solve for the unpaired carbon. No FE targets enter flux().
    """
    x, y, z = (F(v, 100) for v in bar)
    a, f, m = x / 8, y / 2, z / 6

    def residual(hcco: F) -> F:
        # Each non-acetate HCCO* ends in a 12-electron product.
        return 1 - x - y - z - 12 * (hcco - a)

    def inputs(h2: F, unpaired: F, hcco: F, q: F) -> tuple[F, ...]:
        remaining = 2 * hcco + unpaired
        co = m + remaining
        co2 = f + co
        return co2, h2, f / co2, m / co, 2 * hcco / remaining, q

    e, s = F(1, 800), F(4, 5)
    bound = a + 2 * e
    hcco = bound / s
    unpaired = 2 * hcco * (1 - s) / s
    h2 = (residual(hcco) - 5 * unpaired) / 2
    common = inputs(h2, unpaired, hcco, s)

    def gated(her_fe: F, q: F, odds: F) -> Branches:
        hcco = (a + a / odds) / q
        spare = residual(hcco) - her_fe
        return Branches(*inputs(her_fe / 2, spare / 5, hcco, q), F(0), F(0), odds)

    return {
        M1: Branches(*common, (a + e) / e, a / e, F(0)),
        M2: Branches(*common, F(0), F(0), a / (2 * e)),
        M3: gated((1 - x) / 20, F(3, 4) + x / 2, F(4)),
        M4: gated(F(1, 20), F(5, 6), F(6)).scaled(1 / x),
    }


def witness(case: Case) -> dict:
    targets = case.bar.products()
    models = {}
    for model, p in parameterizations(case.bar).items():
        flow = flux(p)
        if any(100 * flow.fe[k] != target for k, target in targets.items()):
            raise ArithmeticError(f"Projection mismatch for {model} at {case}")
        models[model] = {
            **asdict(flow), "parameters": asdict(p),
            "j_acetate_over_j_ethylene": flow.j[ACETATE] / flow.j["C2H4"],
            # Unit trap rate competes with solution capture and unit readsorption.
            "amide_with_trap": flow.aqueous / (2 + p.k_capture),
        }
    if any(models[m]["j_total"] != 1 for m in (M1, M2, M3)):
        raise ArithmeticError(f"Unit current construction failed at {case}")
    if models[M4]["r"][ACETATE] != F(1, 8) or models[M4]["j"][ACETATE] != 1:
        raise ArithmeticError(f"M4 acetate scale changed at {case}")
    for key in ("r", "j", "fe"):
        if models[M1][key] != models[M2][key]:
            raise ArithmeticError(f"M1 and M2 disagree on {key} at {case}")
    if models[M1]["aqueous"] <= 0 or any(models[m]["aqueous"] != 0 for m in (M2, M3, M4)):
        raise ArithmeticError(f"Dissolved ketene contrast lost at {case}")
    if models[M3]["r"][ACETATE] != 4 * models[M3]["r"][ETHANOL]:
        raise ArithmeticError(f"M3 molar odds changed at {case}")
    return {
        "panel": case.panel, "cu_fe": case.cu_fe, "ph": case.ph, "buffer": case.buffer,
        "target_acetate_pct": case.bar.acetate,
        "observed_pct": targets if case.panel == "5b" else {ACETATE: case.bar.acetate},
        "models": models,
    }


def ph_pairs(rows: list[dict], model: str) -> Iterator[tuple[str, str, dict, dict]]:
    by_key = {(r["panel"], r["cu_fe"], r["ph"]): r["models"][model]
              for r in rows if r["panel"] in ("5a", "5b")}
    for panel in ("5a", "5b"):
        for ratio in FIG5A:
            yield panel, ratio, by_key[panel, ratio, "6.8"], by_key[panel, ratio, "7.5"]


def denominator_shifts(rows: list[dict]) -> list[dict]:
    """Test both fixed and falling absolute production for each panel's pH pairs."""
    shifts = []
    for panel, ratio, low, high in ph_pairs(rows, M4):
        threshold = low["fe"][ACETATE] / high["fe"][ACETATE]
        if not (all(low["r"][k] == high["r"][k] for k in (ACETATE, ETHANOL, "C2H4"))
                and low["j"][ACETATE] == high["j"][ACETATE]
                and high["j_total"] / low["j_total"] == threshold < 1
                and all(high["j"][k] < low["j"][k] for k in ("H2", "HCOO-"))):
            raise ArithmeticError(f"Constant-rate witness failed for {panel} {ratio}")
        falling = flux(Branches(**high["parameters"]).scaled(F(9, 10)))
        if (falling.fe != high["fe"] or falling.r[ACETATE] != F(9, 10) * low["r"][ACETATE]
                or falling.j[ACETATE] != F(9, 10) * low["j"][ACETATE]):
            raise ArithmeticError(f"Falling-rate witness failed for {panel} {ratio}")
        shifts.append({
            "panel": panel, "cu_fe": ratio, "j_total_ratio": threshold,
            "r_acetate": high["r"][ACETATE], "j_acetate": high["j"][ACETATE],
            "falling_j_total_ratio": falling.j_total / low["j_total"],
            "falling_r_acetate": falling.r[ACETATE], "falling_j_acetate": falling.j[ACETATE],
        })
    return shifts


def replicate_pairing_demo() -> dict:
    """Synthetic equal-area, equal-duration 3-run pairing counterexample (not paper data)."""
    j_low = (F(1), F(1), F(1))
    x_low = (F("0.3002"), F("0.3002"), F("0.3002"))
    x_high = (F("0.2206"), F("0.3206"), F("0.4206"))
    j_fall = (F("1.5"), F(1), F("0.5"))
    j_rise = tuple(reversed(j_fall))

    def summarize(j_runs: tuple[F, ...], x_runs: tuple[F, ...]) -> dict:
        n = len(j_runs)
        paired = tuple(j * x for j, x in zip(j_runs, x_runs, strict=True))
        mean_j = sum(j_runs) / n
        mean_x = sum(x_runs) / n
        mean_j_ac = sum(paired) / n
        return {
            "j_runs": list(j_runs),
            "x_runs": list(x_runs),
            "j_acetate_runs": list(paired),
            "mean_j": mean_j,
            "mean_x": mean_x,
            "mean_j_acetate": mean_j_ac,
            "mean_j_acetate_over_15000": f"{int(mean_j_ac * 15000)}/15000",
        }

    low = summarize(j_low, x_low)
    fall = summarize(j_fall, x_high)
    rise = summarize(j_rise, x_high)
    threshold = low["mean_x"] / fall["mean_x"]
    mean_j_ratio = fall["mean_j"] / low["mean_j"]
    if (threshold != F(1501, 1603)
            or mean_j_ratio != F(1)
            or not (mean_j_ratio > threshold)
            or low["mean_j_acetate"] != F(4503, 15000)
            or fall["mean_j_acetate"] != F(4309, 15000)
            or rise["mean_j_acetate"] != F(5309, 15000)
            or (fall["mean_j"], fall["mean_x"]) != (rise["mean_j"], rise["mean_x"])
            or not (fall["mean_j_acetate"] < low["mean_j_acetate"] < rise["mean_j_acetate"])):
        raise ArithmeticError("Synthetic replicate pairing counterexample failed")
    return {
        "synthetic_demo": True,
        "scope": "Synthetic demonstration only (equal electrode area and duration across three runs); "
                 "values are not from Choudhury et al. (p. 15 reports means of >= 3 independent runs).",
        "single_run_rule": "For one measurement or steady-state model, j_acetate = J * x and the eight "
                           "pH-pair thresholds hold. Across replicates, pair J and x per run before "
                           "averaging (or weight consistently by total charge, duration and area); "
                           "arithmetic means of J and x alone do not fix the direction of mean production.",
        "threshold_mean_x_ratio": threshold,
        "mean_j_ratio": mean_j_ratio,
        "ph_6.8": low,
        "ph_7.5_falling_pairing": fall,
        "ph_7.5_rising_pairing": rise,
    }


def kinetics() -> dict:
    """Conditional Fig. 3 estimates. Only the exponential needs floating point."""
    temperature = F("298.15")
    kt = temperature * F("1.380649e-23") / F("1.602176634e-19")  # eV
    before, after, escape = F("0.62"), F("0.56"), F("0.55")
    # For each branch k_i = A_i exp(-G_i/kT). Common exponent cancels
    # exactly even for unequal fixed prefactors (illustrative weights 2,3,1).
    weights = {"CH3COO-": F(2), "C2H4": F(3), "C2H5OH": F(1)}
    initial = {i: (a, before) for i, a in weights.items()}
    lowered = {i: (a, g + (after - before)) for i, (a, g) in initial.items()}

    def odds(terms: dict) -> dict:
        a, ga = terms["CH3COO-"]
        b, gb = terms["C2H4"]
        return {"prefactor_ratio": str(a / b), "barrier_gap_eV": str(ga - gb)}

    # Two outlets for a tagged CO*, with a second CO* supplied separately.
    # The acetate probability per tagged CO* is J = P(CHO) * c with
    # c = k_down / (k_down + k_loss). X_i = d ln J / d ln k_i.
    gap = before - escape
    ratio = exp(float(-gap / kt))
    prob = ratio / (1 + ratio)
    control = []
    for speed in (1, 10, 100):
        c = F(speed, speed + 1)
        control.append({"downstream_over_loss": speed, "commitment": str(c),
                        "acetate_per_feed": prob * float(c), "X_downstream": str(1 - c)})
    base, fe = F("-0.61"), F("-0.48")
    return {
        "provenance": "pp. 4, 12 describe GPT-5.4 literature deduction with no ab initio or NNP "
                      "inside CoThinker. Fig. 3 flags unsupported ΔE precision. Treat barriers as scenarios.",
        "temperature_K": float(temperature), "kBT_eV": float(kt),
        "attempt1": {
            "design": "Cu skin with subsurface Fe (~Cu9Fe1)", "verification": "FAIL",
            "common_eV": [float(before), float(after)], "shift_eV": float(after - before),
            "rate_factor": exp(float((before - after) / kt)),
            "illustrative_prefactors": {i: int(a) for i, a in weights.items()},
            "acetate_ethylene_before": odds(initial), "acetate_ethylene_after": odds(lowered),
            "invariant": odds(initial) == odds(lowered),
        },
        "attempt2": {
            "design": "Cu-rich terraces with dilute Fe boundary/island sites", "verification": "FAIL",
            "scope": "Equal prefactors. Fig. 3 labels CO* -> CHO* while p. 6 names CO–CHO coupling. "
                     "Per tagged CO* with its coupling partner supplied separately. "
                     "The ceiling applies only to the CHO channel, excluding the OCCO bypass.",
            "cho_eV": float(before), "co_desorption_eV": float(escape), "gap_eV": float(gap),
            "cho_over_desorption": ratio, "cho_ceiling_per_feed": prob,
            "X_cho": 1 - prob, "X_desorption": -(1 - prob), "downstream_sweep": control,
        },
        "attempt3": {
            "design": "Cu–Fe with sparse hydrophobic anion-exchange domains", "verification": "PASS",
            "scope": "Internal consistency only. Binder identity and controlled domain test absent on p. 14.",
        },
        "uma": {
            "binding_eV": [float(base), float(fe)], "shift_eV": float(fe - base),
            "scope": "p. 11 post-hoc static UMA adsorption on CuO with isolated Fe substitution. "
                     "Weaker binding. No transition state, explicit solvent or potential-dependent "
                     "barrier reported. Fe2O3-like clusters instead bind strongly.",
        },
    }


def experiment_matrix(rows: list[dict]) -> dict:
    """Compare entire predicted sweeps. Coupling is a separate hypothesis axis."""
    points = [r["models"] for r in rows]
    stacks = [r["models"] for r in rows if r["panel"] == "5b"]
    probes = {
        "acetate_fe": (
            lambda k: [p[k]["fe"][ACETATE] for p in points],
            "Repeat the pH, composition and buffer sweeps."),
        "fig5b_products": (
            lambda k: [tuple(p[k]["fe"][s] for s in PLOTTED) for p in stacks],
            "Compare only the formate, methanol and acetate projections."),
        "rrde": (
            lambda k: [p[k]["aqueous"] for p in points],
            "Vary convection at fixed local pH and potential. Calibrate RRDE collection and "
            "ketene survival during transit. A null alone cannot exclude rapid hydrolysis."),
        "amine_trap": (
            lambda k: [p[k]["amide_with_trap"] for p in points],
            "Collect downstream in a separate amine trap (R2NH + H2CCO -> CH3CONR2). "
            "Use isotope recovery and blanks for other acyl donors and direct electrode reactions."),
        "resolved_currents": (
            lambda k: [p[k]["j"] for p in points],
            "Match total current or measure it. Close gas GC and liquid NMR electron and carbon "
            "balances against charge and feed, including crossover. Compare j_H2 and "
            "j_acetate / j_C2H4."),
        "total_current_ratio": (
            lambda k: [hi["j_total"] / lo["j_total"] for _, _, lo, hi in ph_pairs(rows, k)],
            "For one measurement or steady-state model, j_acetate = J * x tests the eight M4 thresholds. "
            "Across replicates (p. 15 reports >= 3 independent runs), pair J and x per run before averaging "
            "(or weight consistently by total charge, time and area); arithmetic means of J and x alone do "
            "not fix the direction of mean acetate production."),
        "ketene_ir": (
            lambda k: [p[k]["aqueous"] > 0 for p in points],
            "Test a solution-assigned operando ATR-SEIRAS C=C=O band "
            "with isotope shifts and CO controls. The frequency alone is ambiguous."),
    }
    matrix = {}
    for name, (signal, protocol) in probes.items():
        signatures = {tag: signal(key) for tag, key in MODELS.items()}
        matrix[name] = {
            "separates": [f"{a}/{b}" for a, b in combinations(MODELS, 2)
                          if signatures[a] != signatures[b]],
            "protocol": protocol,
        }
    # Ideal precursor assignments assume a time- and isotope-resolved experiment.
    entries = {
        "ketene_or_bulk_13C_alone": ("shared product", "shared product"),
        "time_resolved_precursors": ("CHO* + 13CO* -> 13COCHO*", "CD2* + 13CO* -> CD2=13C=O"),
    }
    return {
        "scope": "Prospective signatures for these fixed witnesses. Collection and trapping are "
                 "normalized proxies. No experimental detection implied.",
        "models": MODELS, "mechanism": matrix,
        "coupling": {
            name: {"CO*–CHO*": left, "CO*–CH2*": right, "separates": left != right}
            for name, (left, right) in entries.items()
        },
        "coupling_protocol": "Pair 13CO pulses with independently assigned CD2* and CHO* signals. "
                             "Require time ordering, positional label transfer and precursor perturbation. "
                             "Control H/D exchange, scrambling and CO dimerization.",
    }


def evaluate() -> dict:
    registry = audit_registry()
    bars = figure5_audit()
    rows = [witness(case) for case in sweep()]
    return {
        "registry": registry,
        "paper": "Sutanay Choudhury et al., arXiv:2607.08003, 9 Jul 2026, 18 pp.",
        "figure5": bars,
        "equivalence": {
            "scope": "Separate panel targets. Only 5b constrains formate and methanol. For 5a "
                     "borrow them from 5b and for 5c assume 20% and 5%.",
            "units": "r in mol/time, j = n_e r in mol electrons/time (Faraday constant omitted), "
                     "fe = j/j_total. Absolute scales are illustrative. Fractions serialize as strings.",
            "electrons": ELECTRONS, "carbons": CARBONS,
            "assumptions": "Split unpaired CO* equally between CO and methane by mole. Buffer-H "
                           "diverts HCCO* to ethylene. Further reduction and readsorption feed ethanol.",
            "routes": {
                M1: "Bound ketene desorbs. Solution OH- capture competes with readsorption.",
                M2: "OH- attacks a surface acyl directly. All terminal r, j and FE match M1.",
                M3: "Upstream gating varies. Fixed 4:1 acetate/ethanol molar odds give 8:3 current odds.",
                M4: "Fixed C2 rates. HER and formate currents fall with total current in each pH pair.",
            },
            "conclusion": "The plotted FEs identify neither ketene release nor the sign of the rate change.",
            "denominator_shifts": denominator_shifts(rows),
            "replicate_pairing_demo": replicate_pairing_demo(),
            "rows": rows,
        },
        "experiments": experiment_matrix(rows),
        "graph": graph_audit(FIG2), "kinetics": kinetics(),
    }


def format_text(report: dict) -> str:
    reg, bars = report["registry"], report["figure5"]
    eq, probes = report["equivalence"], report["experiments"]
    lines = [
        report["paper"],
        f"{reg['task']} | {reg['source']} | {reg['status']} | {reg['locator']}",
        f"Four mechanisms match {len(eq['rows'])} panel readings. {eq['conclusion']}",
        "", bars["precision"],
        "Cu:Fe    5a acetate     5b acetate    5b unplotted    M4 total current ratio (7.5/6.8)",
        "         6.8 -> 7.5     6.8 -> 7.5     6.8 -> 7.5         5a           5b",
    ]
    ratios = {(v["panel"], v["cu_fe"]): str(v["j_total_ratio"]) for v in eq["denominator_shifts"]}
    for ratio, a in bars["fig5a"].items():
        low, high = (bars["fig5b"][ratio][ph] for ph in PH)
        lines.append(
            f"{ratio:5}   {float(a['6.8']):5.2f} -> {float(a['7.5']):5.2f}   "
            f"{float(low['acetate']):4.1f} -> {float(high['acetate']):4.1f}    "
            f"{float(low['unplotted']):4.1f} -> {float(high['unplotted']):4.1f}    "
            f"{ratios['5a', ratio]:>10}   {ratios['5b', ratio]:>10}"
        )
    lines.append("5b segments and totals before rounding lie within 0.17 pp of integers. "
                 f"Max 5a/5b acetate gap {float(bars['max_raw_ab_acetate_gap_pp']):.3f} pp.")
    for ratio, values in bars["fig5c_at_6.8"].items():
        lines.append(f"5c {ratio} at pH 6.8    " + "    ".join(
            f"{ion} {float(value):.2f}%" for ion, value in values.items()))
    lines.extend([
        f"1:1 bicarbonate, 5c minus 5a at pH 6.8 = {float(bars['bicarbonate_c_minus_a_pp']['1:1']):+.2f} pp. "
        f"Overlap requires ±{float(bars['min_common_halfwidth_1to1_pp']):.3f} pp or more.",
        "", eq["scope"],
        "Exact carbon and charge balances passed. Acetate/ethanol FE ratio = 2/3 × molar ratio.",
    ])
    lines.extend(f"{tag}  {eq['routes'][model]}" for tag, model in MODELS.items())
    demo = eq["replicate_pairing_demo"]
    lines.extend([
        "M4 holds r_acetate = 1/8 and j_acetate = 1 in arbitrary units.",
        "Scaling high-pH inputs by 9/10 gives 10% less acetate with every FE unchanged.",
        "Synthetic 3-run pairing demo (not paper data): mean J ratio 1 > 1501/1603, yet mean j_acetate "
        f"moves {demo['ph_6.8']['mean_j_acetate_over_15000']} -> "
        f"{demo['ph_7.5_falling_pairing']['mean_j_acetate_over_15000']} (J=1.5,1,0.5) or "
        f"{demo['ph_7.5_rising_pairing']['mean_j_acetate_over_15000']} (J=0.5,1,1.5) at identical means.",
        "", "Prospective tests for these witnesses",
    ])
    for name, probe in probes["mechanism"].items():
        pairs = probe["separates"]
        lines.append(f"{name:22} separates {', '.join(pairs) if pairs else 'no pairs'}")
    if "raw_verification" in report:
        raw = report["raw_verification"]
        fig = raw["figure5"]
        lines.append(f"Verified {raw['file']} ({raw['bytes']} bytes) SHA-256 {raw['sha256']}")
        lines.append(f"Fig. 5 object {fig['object']} ({fig['width']} × {fig['height']}, "
                     f"{fig['rgb_bytes']} RGB bytes) SHA-256 {fig['sha256']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="include exact witnesses and protocols")
    parser.add_argument("--raw-dir", type=Path, help="verify one of " + ", ".join(PDF_NAMES))
    args = parser.parse_args(argv)
    report = evaluate()
    if args.raw_dir is not None:
        report["raw_verification"] = verify_raw_dir(args.raw_dir)
    if args.json:
        print(json.dumps(report, default=str, indent=2, ensure_ascii=False, allow_nan=False))
    else:
        print(format_text(report))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    raise SystemExit(main())
