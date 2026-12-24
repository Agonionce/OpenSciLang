"""Offline audit of the eight registered AstroAgents hypotheses (arXiv:2503.23170v1).

Python 3.11+ standard library. The default report uses transcriptions of the
paper, the public prompt and the pinned model outputs. If present, the local
conjectures.json is checked against both batches. --raw-dir requires prompt.txt
and accumulated_hypothesis_iteration_{0..9}.txt in results_claude_sonnet and
results_gemini_flash2. Flat names use __ for /, optionally prefixed by __
or the commit and __. Preserve the original bytes. Both paper.pdf and 2503.23170v1.pdf
are optional. A matching PDF digest identifies the edition only.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
from typing import NamedTuple


UPSTREAM_COMMIT = "aed4c7e8b9abc24759444e7d957d4a7d4a0b89c6"
BLOB = f"https://github.com/amirgroup-codes/AstroAgents/blob/{UPSTREAM_COMMIT}"
PAPER = "2503.23170v1"
PDF_SHA256 = "488672d699d5a56811e7e95b06bf3f5a6b8308b1fb5ff4080c9c0cb3d2e08943"
REGISTRY = Path(__file__).resolve().parents[1] / "conjectures.json"
MODELS = {"claude": "Claude 3.5 Sonnet", "gemini": "Gemini 2.0 Flash"}
DIRECTORIES = {"claude": "results_claude_sonnet", "gemini": "results_gemini_flash2"}
ORDINALS = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen".split()


def iteration_path(model: str, iteration: int) -> str:
    return f"{DIRECTORIES[model]}/accumulated_hypothesis_iteration_{iteration}.txt"


RAW_SHA256 = {
    "prompt.txt": "9fea0f1ab6a4a7a2f7f990d3581387896cf45924ec7ca55e4ef3a818cd9cdc4c",
    "results_claude_sonnet/accumulated_hypothesis_iteration_0.txt": "4df4f4e11e3ca27b9a395580a545b9be345d5631889658b2d06b23872a631bf1",
    "results_claude_sonnet/accumulated_hypothesis_iteration_1.txt": "cb5093ff796cbb68bec117e4fb016916f3453b63095075d581c1429c064f86d7",
    "results_claude_sonnet/accumulated_hypothesis_iteration_2.txt": "4efb672d8bc410ab9f238ea67213d3fe577a0ca57910bdfa2a439075fb993031",
    "results_claude_sonnet/accumulated_hypothesis_iteration_3.txt": "8cec84be4492b8b672d5a83b8a483eb7157da38940a5d7ab87cccb69b42e9e05",
    "results_claude_sonnet/accumulated_hypothesis_iteration_4.txt": "1f10ad6d1197dad7354f9c53307d7bcf88ade63fc2048396dd6e523f14c2c677",
    "results_claude_sonnet/accumulated_hypothesis_iteration_5.txt": "e77a2e2515ee528babd5b788910733a8398142913a56efc0fc8e895732abba67",
    "results_claude_sonnet/accumulated_hypothesis_iteration_6.txt": "bf7a0de04bd48be5650156f32c4eacdbe7e80faee0382f07827027af7afbce8b",
    "results_claude_sonnet/accumulated_hypothesis_iteration_7.txt": "d75ae43f63ec7c16f457cea4802726e638192970afe7d4696de0b7762169446f",
    "results_claude_sonnet/accumulated_hypothesis_iteration_8.txt": "d0fcbed62d0a630174f0690881511810faa563e3de5e3ee6eddec2077f401b3d",
    "results_claude_sonnet/accumulated_hypothesis_iteration_9.txt": "d7af5856e00b705f336e52414aa8c59828795da2c896ccea211fa0708e4da047",
    "results_gemini_flash2/accumulated_hypothesis_iteration_0.txt": "1eb471854560f699fac864d5ffd854803f1989cdf6992b4c2d1f8b63e4a3dac4",
    "results_gemini_flash2/accumulated_hypothesis_iteration_1.txt": "8a5cc7ad0e9bfb171348001930e0a86da54da31f2ba951af9395aba810adf440",
    "results_gemini_flash2/accumulated_hypothesis_iteration_2.txt": "fa0b6a85942f53fe66299d94a1754b6f1a637b8b4aae57becbeb550f0cf47834",
    "results_gemini_flash2/accumulated_hypothesis_iteration_3.txt": "f48b8db95ec702feeb4879f61d518f3231ba3e6c044d12a85dfc2e09b54ce936",
    "results_gemini_flash2/accumulated_hypothesis_iteration_4.txt": "4608c0b640bf58a7a839c34cd50ee45e48e6672ee5e4cc97a3856f54bdd0edcd",
    "results_gemini_flash2/accumulated_hypothesis_iteration_5.txt": "5e83f72a94ffcefa99dcf8fd8f9a9665da217956a4cda86d34fd61b563aec9e5",
    "results_gemini_flash2/accumulated_hypothesis_iteration_6.txt": "6ea3686fe84a1751faa094ea432a18f310d13ff17c770fd7c3e8931c91926618",
    "results_gemini_flash2/accumulated_hypothesis_iteration_7.txt": "5d4557ec1abed7dfa317e0b65af7b4f2c76b519ad2ef06cdcc9c9c859732c5fe",
    "results_gemini_flash2/accumulated_hypothesis_iteration_8.txt": "37b5c5be92443ff5819f5ec2f6f98343664b98146893189d412d9be2c5c79a4c",
    "results_gemini_flash2/accumulated_hypothesis_iteration_9.txt": "362d2f2571ab13028bfeb22eee0f9fe0ca1cfc633ebbd36bec49c1aebf3268bd",
}
REQUIRED_RAW_FILES = tuple(RAW_SHA256)
PDF_NAMES = ("paper.pdf", f"{PAPER}.pdf")

# Compare the ordered (statement, key_datapoints) pairs independently of
# typography. S1 is literature. S2-S11 are Claude iterations 1-10 only.
APPENDIX_LINES = (
    (461, 465), (480, 484), (499, 503), (518, 522), (537, 541),
    (556, 559), (574, 577), (592, 596), (611, 615), (630, 634),
)
APPENDIX_PAIRS_SHA256 = "d7fedf17c06999b9251fa4ef1a28c9aa37d71e6047c9e4ec11d0846541725791"
ITERATION_COUNTS = {
    "claude": (5, 5, 5, 5, 5, 4, 4, 5, 5, 5),
    "gemini": (11, 14, 12, 10, 7, 13, 10, 7, 8, 9),
}
# Repeated verbatim statement values. Supporting datapoints can differ.
REPEATS = [
    ["claude-3-one", "claude-4-one", "claude-6-one"],
    ["claude-6-two", "claude-7-two"],
    ["claude-6-four", "claude-9-five"],
]


class Hypothesis(NamedTuple):
    key: str
    id_line: int
    table2_row: int | None
    peak_ids: tuple[int, ...]
    statement: str
    key_datapoints: str

    @property
    def task_id(self) -> str:
        return f"astroagents-{self.key}"

    @property
    def model(self) -> str:
        return self.key.split("-")[0]

    @property
    def iteration(self) -> int:
        return int(self.key.split("-")[1])

    @property
    def label(self) -> str:
        return "H_final_" + self.key.split("-")[2]

    @property
    def path(self) -> str:
        return iteration_path(self.model, self.iteration)

    @property
    def status(self) -> str:
        return "rated" if self.table2_row else "input"


# In registry order. Peak references for #3 match compound names in the
# excerpt. The other rated rows explicitly cite IDs outside the excerpt.
HYPOTHESES = (
    Hypothesis(
        "claude-3-three", 15, 4, (36, 42),
        "The exclusive detection of 1,2,3,4-tetrahydro phenanthrene (ID 36) in Orgueil and Jbilet "
        "Winselwan, along with phenanthrene/anthracene (ID 42), suggests a specific hydrogenation "
        "pathway in certain meteorite parent bodies that resulted in partial reduction of aromatic "
        "systems. This indicates distinct redox conditions in different parent bodies during organic "
        "synthesis.",
        "ID 36 (1,2,3,4-tetrahydro phenanthrene) in Orgueil and Jbilet Winselwan; ID 42 "
        "(phenanthrene/anthracene) in Orgueil, LEW 85311",
    ),
    Hypothesis(
        "gemini-1-four", 20, 3, (2, 7, 8),
        "The detection of toluene, methylnaphthalenes, acenaphthene, dibenzothiophene, and "
        "trimethylnaphthalene in Orgueil and LEW 85311 suggests a common origin or similar formation "
        "pathways for these PAHs in both samples. The presence of these compounds suggests that "
        "these PAHs are relatively stable and can be preserved under different environmental "
        "conditions.",
        "Toluene, Methylnaphthalenes, Acenaphthene, Dibenzo thiophene, Trimethyl naphthalene, "
        "Orgueil, LEW 85311",
    ),
    Hypothesis(
        "gemini-3-ten", 50, 1, (43, 44),
        "The presence of 1H-Phenalen-1-one or 9H-Fluoren-9-one (ID 44, MW 180) exclusively in "
        "Orgueil and LEW 85311, and the presence of Biphenyl (ID 43, MW 154) also in the same "
        "meteorites, suggests a unique chemical environment or alteration history shared by these "
        "samples, potentially indicating a similar formation region within the early solar system. "
        "Given their related structures, this may indicate a similar source.",
        "1H-Phenalen-1-one or 9H-Fluoren-9-one (ID 44, MW 180): Orgueil, LEW 85311; Biphenyl (ID 43, "
        "MW 154): Orgueil, LEW 85311.",
    ),
    Hypothesis(
        "gemini-0-seven", 35, None, (7,),
        "The absence of toluene (C7H8) in Aguas Zarcas and Jbilet Winselwan, while present in the "
        "other carbonaceous chondrites (ALH 83100, LON 94101, Murchison, and LEW 85311) indicates "
        "that aqueous or thermal alteration processes might have altered or removed the compound, or "
        "that original source material for these meteorites was different. Furthermore, the presence "
        "of Toluene might suggest formation at lower temperatures, thus not requiring high energy "
        "input.",
        "Toluene (C7H8) is present in ALH 83100, LON 94101, Murchison, and LEW 85311 but absent in "
        "Aguas Zarcas and Jbilet Winselwan.",
    ),
    Hypothesis(
        "gemini-3-one", 5, None, (2, 8),
        "The presence of both 1-Methyl naphthalene and 2-Methyl naphthalene in Orgueil, ALH 83100, "
        "and Murchison suggests a common formation environment and/or similar parent body processes "
        "for these meteorites, evidenced by the co-existence of alkylated and non-alkylated PAHs; "
        "this contrasts with formation processes involving just one isomer.",
        "1-Methyl naphthalene (ID 8), 2-Methyl naphthalene (ID 2), Orgueil, ALH 83100, Murchison, "
        "LEW 85311.",
    ),
    Hypothesis(
        "gemini-6-six", 30, None, (1, 2, 8),
        "The detection of low-mass PAHs (e.g., Naphthalene) and alkylated derivatives in the Orgueil "
        "meteorite, despite its high degree of aqueous alteration, suggests that either these "
        "compounds were recently formed on the parent body (potentially through aqueous alteration "
        "of organic macromolecules) or that terrestrial contamination is more prevalent in this "
        "meteorite despite the cleaning process.",
        "Naphthalene, 2-Methyl naphthalene, 1-Methyl naphthalene, Orgueil",
    ),
    Hypothesis(
        "gemini-7-six", 30, None, (7,),
        "The presence of toluene (C7H8) in ALH 83100, LON 94101, Murchison, and LEW 85311 meteorites "
        "suggests a common formation or alteration process on the parent bodies of these meteorites, "
        "potentially related to the breakdown of more complex organic molecules into simpler "
        "aromatic hydrocarbons.",
        "Toluene (C7H8), ALH 83100, LON 94101, Murchison, LEW 85311",
    ),
    Hypothesis(
        "gemini-8-one", 5, None, (1, 2),
        "The co-occurrence of naphthalene (ID 1) and 2-methyl naphthalene (ID 2) in meteorites "
        "(Orgueil, ALH 83100, LON 94101, Murchison, Jbilet Winselwan, LEW 85311) and a terrestrial "
        "shale (Green River Shale soil) suggests a common formation or preservation mechanism across "
        "diverse environments. This could imply that relatively simple PAHs are either easily "
        "synthesized abiotically or are robust enough to persist despite geological processing on "
        "Earth and different parent body alteration on asteroids.",
        "Naphthalene (ID 1), 2-Methyl naphthalene (ID 2), Orgueil, ALH 83100, LON 94101, Murchison, "
        "Jbilet Winselwan, LEW 85311, Green River Shale soil",
    ),
)

# prompt.txt L11-23 and L56-64, with original spellings and numerical precision.
SAMPLE_ROWS = {
    11: "1) Murchison meteorite.",
    12: "2) Orgueil meteorite.",
    13: "3) ALH 83100, 4) LON 94101, 5) LEW 85331, and 6) EET 96029 meteorites.",
    14: "7) Aguas Zarcas (AZ) and 8) Jbilet Winselwan meteorites.",
    19: "9) Lignite Soil.",
    20: "10) Green River Shale soil.",
    21: "11) Antarctica Soil and 12) Atacama Desert.",
    22: "13) Rio Tinto Soil, 14) Jarosite Soil.",
    23: "15) Murchison Soil, 16) Utah soil, 17) GSFC soil, and 18) Iceland soil.",
}
PEAK_ROWS = (
    r"1 & 102.0 & [4074.640, 4088.656] & [1.448, 2.176] & Orgueil, ALH 83100, LON 94101, Aguas Zarcas, Murchison, Jbilet Winselwan, LEW 85311, Green River Shale soil, Lignite Soil &  Naphthalene (C10H8) \\ \hline",
    r"2 & 142.0 & [4743.904, 4771.936] & [1.296, 1.848] & Orgueil, ALH 83100, LON 94101, Murchison, Jbilet Winselwan, LEW 85311, Green River Shale soil & 2-Methyl naphthalene (C11H10) \\ \hline",
    r"3 & 355.0 & [3934.480, 3944.992] & [0.736, 0.752] & Iceland Soil, Jarosite Soil, Antarctica Soil, Green River Shale soil, Lignite Soil, Utah soil Soil, Murchison Soil, Orgueil, Murchison, LEW 85311 & \cellcolor[HTML]{F39B7F}\color{white} Internal contaminant from the GC column  \\ \hline",
    r"4 & 138.0 & [2687.056, 2687.056] & [0.816, 0.912] & Iceland Soil, Atacama, Utah soil Soil, GSFC soil Soil & \cellcolor[HTML]{9B7FF3}\color{white}  Possible terpene or sesquiterpene (Low confidence) \\ \hline",
    r"5 & 116.0 & [5490.256, 5493.760] & [1.008, 1.288] & Iceland Soil, Atacama, GSFC soil Soil, Murchison Soil & \cellcolor[HTML]{808080}\color{white} Polysubstituted alkylbenzene with formula C12H18 \\ \hline",
    r"6 & 416.0 & [5665.456, 5675.968] & [0.720, 0.728] & Iceland Soil, ALH 83100, LON 94101, Aguas Zarcas, Jbilet Winselwan, EET 96029 & \cellcolor[HTML]{F39B7F}\color{white} Internal contaminant from the GC column \\ \hline",
    r"7 & 92.0 & [4785.952, 4792.960] & [1.120, 1.200] & ALH 83100, LON 94101, Murchison, LEW 85311 & Toluene (C7H8) \\ \hline",
    r"8 & 142.0 & [4831.504, 4849.024] & [1.648, 1.880] & Orgueil, ALH 83100, Murchison, LEW 85311 & 1-Methyl naphthalene (C11H10) \\ \hline",
    r"9 & 149.0 & [6040.384, 6064.912] & [1.960, 2.136] & Rio Tinto Soil, GSFC soil Soil, Murchison Soil & \cellcolor[HTML]{8fce00}\color{white} Diethyl Phthalate or another phthalate (likely environmental contamination) \\ \hline",
)


def parse_samples(rows: dict[int, str]) -> dict[int, dict]:
    catalog = {}
    for line, row in rows.items():
        names = row.partition(".")[0].removesuffix(" meteorites").removesuffix(" meteorite")
        for number, name in re.findall(r"(\d+)\) (.*?)(?=,| and \d+\)|$)", names):
            sample_id = int(number)
            catalog[sample_id] = {
                "id": sample_id, "line": line, "name": name.removesuffix(" (AZ)"),
                "group": "carbonaceous chondrites" if sample_id <= 8 else "geologically processed samples and soils",
            }
    return catalog


def parse_peaks(rows: tuple[str, ...] | list[str]) -> dict[int, dict]:
    peaks = {}
    for line, row in enumerate(rows, 56):
        number, mz, rt1, rt2, samples, compound = row.removesuffix(r"\\ \hline").split(" & ")
        peaks[int(number)] = {
            "id": int(number), "line": line, "mz": mz,
            "rt1": rt1[1:-1].split(", "), "rt2": rt2[1:-1].split(", "),
            "samples": samples.split(", "), "compound": compound.split(r"\color{white}")[-1].strip(),
        }
    return peaks


SAMPLES = parse_samples(SAMPLE_ROWS)
PEAKS = parse_peaks(PEAK_ROWS)
# Explicit, provisional correspondence for counting. Keep the source tokens.
CROSSWALK = {"LEW 85311": 5, "Atacama": 12, "Utah soil Soil": 16, "GSFC soil Soil": 17, "Iceland Soil": 18}
SAMPLE_IDS = {row["name"]: i for i, row in SAMPLES.items()} | CROSSWALK

# Whole-record lexical index, including name-only mentions. Matching an ID
# or alias selects text for review, not an assignment to every named sample.
PEAK_TERMS = {
    36: r"ID 36|tetrahydro ?phenanthrene|C14H14",
    42: r"ID 42|phenanthrene/anthracene",
    43: r"ID 43|biphenyl",
    44: r"ID 44|1H-Phenalen-1-one|9H-Fluoren-9-one|C13H8O",
}
PEAK_MENTIONS = {
    "36": ["claude-1-four", "claude-3-three", "claude-4-four", "claude-4-five", "claude-6-three",
           "claude-7-four", "claude-8-five", "gemini-1-one", "gemini-5-six", "gemini-5-thirteen",
           "gemini-6-seven", "gemini-7-seven", "gemini-8-four"],
    "42": ["claude-3-three", "claude-4-five", "claude-5-three", "claude-6-four", "claude-9-five"],
    "43": ["gemini-0-four", "gemini-3-ten", "gemini-5-twelve"],
    "44": ["claude-0-five", "claude-4-four", "claude-5-three", "claude-6-four", "claude-9-five",
           "gemini-0-eight", "gemini-3-ten", "gemini-5-six", "gemini-5-thirteen", "gemini-7-seven"],
}

# Exact statement prefixes and complete datapoints. Gemini files 1 and 7
# use names and formulas without numeric IDs in the selected records.
CLAIM_TEXT = {
    h.key: (h.statement, h.key_datapoints) for h in HYPOTHESES if h.table2_row in (4, 1)
} | {
    "gemini-1-one": (
        "The presence of specific compounds like Dimethyl cyclohexane (C8H16), Methylindan (C10H12), and "
        "1,2,3,4-tetrahydro phenanthrene (C14H14) in Antarctic meteorites (ALH 83100, LON 94101, LEW 85311)",
        "Dimethyl cyclohexane (C8H16), Methylindan (C10H12), 1,2,3,4-tetrahydro phenanthrene (C14H14), "
        "ALH 83100, LON 94101, LEW 85311",
    ),
    "gemini-5-six": (
        "The presence of 1,2,3,4-tetrahydro phenanthrene (C14H14, ID 36) and the presence of oxygenated "
        "species 1H-Phenalen-1-one or 9H-Fluoren-9-one (C13H8O, ID 44) only in Orgueil and LEW 85311,",
        "ID 36, ID 44, Orgueil, LEW 85311",
    ),
    "gemini-5-thirteen": (
        "The detection of 1,2,3,4-tetrahydro phenanthrene (C14H14) and 1H-Phenalen-1-one or "
        "9H-Fluoren-9-one (C13H8O) in only Orgueil and Jbilet Winselwan",
        "1,2,3,4-tetrahydro phenanthrene (ID 36, C14H14), 1H-Phenalen-1-one or 9H-Fluoren-9-one "
        "(ID 44, C13H8O), Orgueil, Jbilet Winselwan.",
    ),
    "gemini-7-seven": (
        "The presence of  1,2,3,4-tetrahydro phenanthrene (C14H14)  and 1H-Phenalen-1-one or "
        "9H-Fluoren-9-one (C13H8O) in Orgueil and LEW 85311, but not in the other meteorites,",
        "1,2,3,4-tetrahydro phenanthrene (C14H14), 1H-Phenalen-1-one or 9H-Fluoren-9-one (C13H8O), "
        "Orgueil, LEW 85311",
    ),
}
CLAUDE_SOIL = "ID 7 (toluene) more common in soil samples"


class TolueneHit(NamedTuple):
    full_with_orgueil: bool
    in_statement: bool
    statement_with_orgueil: bool


# Full-record hits in source order. A co-mention is purely lexical.
WITH_ORGUEIL = TolueneHit(True, True, True)
WITHOUT_ORGUEIL = TolueneHit(False, True, False)
POINTS_ONLY_WITH_ORGUEIL = TolueneHit(True, False, False)
TOLUENE_HITS = {
    "claude-9-three": POINTS_ONLY_WITH_ORGUEIL,
    "gemini-0-seven": WITHOUT_ORGUEIL,
    "gemini-1-four": WITH_ORGUEIL,
    "gemini-1-seven": WITH_ORGUEIL,
    "gemini-1-thirteen": WITH_ORGUEIL,
    "gemini-2-nine": WITHOUT_ORGUEIL,
    "gemini-3-seven": WITHOUT_ORGUEIL,
    "gemini-4-one": WITH_ORGUEIL,
    "gemini-5-eight": WITHOUT_ORGUEIL,
    "gemini-6-eight": WITHOUT_ORGUEIL,
    "gemini-7-one": POINTS_ONLY_WITH_ORGUEIL,
    "gemini-7-six": WITHOUT_ORGUEIL,
    "gemini-8-two": WITH_ORGUEIL,
}


def toluene_census(hits: dict[str, TolueneHit]) -> dict:
    result = {}
    for model in MODELS:
        full = [key for key in hits if key.startswith(model + "-")]
        statements = [key for key in full if hits[key].in_statement]
        full_orgueil = [key for key in full if hits[key].full_with_orgueil]
        statement_orgueil = [key for key in statements if hits[key].statement_with_orgueil]
        result[model] = {
            "full_record": {"total": len(full), "with_orgueil": len(full_orgueil), "keys": full,
                            "orgueil_keys": full_orgueil},
            "statement": {"total": len(statements), "with_orgueil": len(statement_orgueil), "keys": statements,
                          "orgueil_keys": statement_orgueil},
            "datapoints_only": [key for key in full if not hits[key].in_statement],
        }
    return result


def exclusivity_audit(records: dict) -> dict:
    """Compare selected positive sample lists against explicit exclusions.

    Paired statements are read distributively. Even if 'only' restricts
    just joint occurrence, the two lists in Gemini file 5 still conflict.
    """
    claims = {}
    for key, (prefix, expected_points) in CLAIM_TEXT.items():
        statement, points = records[key]
        if not statement.startswith(prefix) or points != expected_points:
            raise ValueError(f"Exclusivity evidence mismatch for {key}")
        model, index, word = key.split("-")
        line = 5 * (ORDINALS.index(word) + 1)
        # In the two anchors only the first clause is exclusive. The second
        # clause assigns ID 42 or 43 without excluding other meteorites.
        primary, _, companion = points.partition(";")
        ids = [i for i in (36, 44) if re.search(PEAK_TERMS[i], primary)]
        claims[key] = {
            "path": iteration_path(model, int(index)), "label": f"H_final_{word}", "lines": [line, line + 2],
            "ids": ids, "explicit_ids": [i for i in ids if f"ID {i}" in prefix + points],
            "samples": [s for s in SAMPLE_IDS if s in primary],
            "exclusive": bool(re.search(r"\b(?:exclusive(?:ly)?|only|but not in the other meteorites)\b",
                                        statement)),
            "companion": companion.strip(), "statement_excerpt": prefix, "key_datapoints": points,
        }
    conflicts = []
    for key, claim in claims.items():
        if not claim["exclusive"]:
            continue
        for other_key, other in claims.items():
            shared = sorted(set(claim["ids"]) & set(other["ids"]))
            outside = sorted(set(other["samples"]) - set(claim["samples"]))
            if shared and outside:
                conflicts.append({"exclusive": key, "counterclaim": other_key, "ids": shared,
                                  "outside": outside, "same_file": claim["path"] == other["path"]})
    return {
        "claims": claims, "conflicts": conflicts,
        "unpublished_in_excerpt": [i for i in PEAK_TERMS if i not in PEAKS],
        "scope": "Read paired exclusions for each compound. Even joint-only readings conflict in Gemini 5. "
                 "Gemini 1 and 7 link by name and formula. These are internal conflicts in model outputs. "
                 "Peaks 1–9 cannot establish detector presence or absence for IDs 36, 42, 43 or 44.",
    }


def inventory() -> dict:
    totals = {model: sum(counts) for model, counts in ITERATION_COUNTS.items()}
    distinct = sum(totals.values()) - sum(len(group) - 1 for group in REPEATS)
    pilot = sum(h.status == "rated" for h in HYPOTHESES)
    return {
        "iterations_0_to_9": {m: list(seq) for m, seq in ITERATION_COUNTS.items()},
        "records": totals, "total": sum(totals.values()), "results_tex_L4": {"claude": 48, "gemini": 101},
        "appendix_claude": [
            {"table": f"S{i + 2}", "iteration": i + 1, "file_iteration": i, "lines": [lo, hi], "count": hi - lo + 1}
            for i, (lo, hi) in enumerate(APPENDIX_LINES)
        ],
        "appendix_note": "S1 lists literature. S2–S11 give Claude only. No Gemini iteration tables.",
        "repeated_statements": REPEATS, "distinct_statements": distinct,
        "batch2": {
            "document": "docs/physics-chemistry-batch2.md L7–17,45–56",
            "remaining": 142, "recommended": 5, "compare_together": 2, "controls": 0, "deferred": 135,
            "pilot": pilot, "distinct_minus_pilot": distinct - pilot,
            "interpretation": "Remaining across models. Exact statement deduplication reconciles the count. "
                              "The document does not specify a deduplication rule.",
        },
    }


def check_registry(path: Path) -> None:
    collections = json.loads(path.read_text(encoding="utf-8"))["collections"]
    matches = [c for c in collections if c["id"] == "astroagents"]
    if len(matches) != 1:
        raise ValueError("Expected one astroagents collection in conjectures.json")
    collection = matches[0]
    entries = collection["entries"]
    if [e["key"] for e in entries] != [h.key for h in HYPOTHESES]:
        raise ValueError("AstroAgents task IDs or order mismatch in conjectures.json")
    for e, h in zip(entries, HYPOTHESES, strict=True):
        status = e["status"] if "status" in e else collection["status"]
        location = f"{Path(h.path).name} · {h.label}"
        url = f"{BLOB}/{h.path}"
        if h.table2_row:
            location = f"p. 8 · Table 2 · #{h.table2_row} · {location}"
            evidence = [url]
            paper_url = f"https://arxiv.org/pdf/{PAPER}#page=8"
        else:
            evidence = [f"{url}#L{h.id_line}", f"{BLOB}/prompt.txt#L56-L64", f"{BLOB}/prompt.txt#L8-L28"]
            paper_url = f"https://arxiv.org/abs/{PAPER}"
        locator = f"{PAPER} · {location}"
        expected = (h.status, MODELS[h.model], locator, locator, paper_url, evidence)
        actual = (status, e["model"], e["locator"], e["guide"]["locator"], e["url"], [x["url"] for x in e["evidence"]])
        if actual != expected:
            raise ValueError(f"conjectures.json mismatch for {h.task_id}: {actual} != {expected}")


# results.tex L4,15-22,30-86. Keep the printed decimals, including trailing zeros.
CRITERIA = (
    "Novelty", "Consistency with the literature", "Clarity and precision",
    "Empirical Support", "Scope & Generalizability", "Predictive Power",
)
TABLE1 = {
    "claude": (("2.75", "0.75"), ("7.60", "1.91"), ("7.20", "2.30"),
               ("6.75", "2.63"), ("7.60", "1.91"), ("7.60", "1.91")),
    "gemini": (("4.26", "1.87"), ("6.19", "2.88"), ("5.92", "2.86"),
               ("5.79", "2.86"), ("6.01", "2.80"), ("5.86", "2.68")),
}
OVERALL = {"claude": ("6.58", "1.74"), "gemini": ("5.67", "0.64")}
TABLE2 = {
    1: (7, 9, 9, 9, 9, 8),
    2: (7, 10, 10, 8, 8, 8),
    3: (7, 10, 10, 8, 8, 8),
    4: (4, 8, 8, 7, 8, 8),
    5: (3, 10, 10, 10, 10, 10),
}
NOVELTY_MIN, PLAUSIBILITY_MIN = 5, 8
HALF_CENT = Fraction(1, 200)
REPORTED_COUNTS = {
    "claude": {"total": 48, "plausible": 24, "novel": 0},
    "gemini": {"total": 101, "plausible": 36, "novel_among_plausible": 24},
}


def moments(values: list[Fraction]) -> tuple[Fraction, Fraction]:
    """Exact arithmetic mean and population variance."""
    mu = sum(values) / len(values)
    return mu, sum((value - mu) ** 2 for value in values) / len(values)


def sd_matches(variance: Fraction, printed: str) -> bool:
    """Compare in variance space. All rounding checks here are away from ties."""
    target = Fraction(printed)
    return (target - HALF_CENT) ** 2 < variance < (target + HALF_CENT) ** 2


def criterion_summary(model: str) -> dict:
    pairs = TABLE1[model]
    means = [Fraction(m) for m, _ in pairs]
    mu, population = moments(means)
    sample = population * len(means) / (len(means) - 1)
    reported_mean, reported_sd = OVERALL[model]
    groups = defaultdict(list)
    for name, pair in zip(CRITERIA, pairs, strict=True):
        groups[pair].append(name)
    return {
        "criteria": {name: list(pair) for name, pair in zip(CRITERIA, pairs, strict=True)},
        "duplicates": [{"pair": list(pair), "criteria": names} for pair, names in groups.items() if len(names) > 1],
        "reported_overall": [reported_mean, reported_sd],
        "n": len(means), "sum": str(sum(means)), "mean": str(mu),
        "mean_matches": abs(mu - Fraction(reported_mean)) < HALF_CENT,
        "population_variance": str(population), "population_sd": math.sqrt(population),
        "sample_variance": str(sample), "sample_sd": math.sqrt(sample),
        "ddof_0_matches": sd_matches(population, reported_sd), "ddof_1_matches": sd_matches(sample, reported_sd),
    }


def claude_witness(swaps: int) -> dict:
    """Hypothetical 0–10 fractional scores with the same printed marginal moments.

    Pair 23 high and 23 low rows, retaining the two published Claude examples.
    Exchange only the novelty scores of the first 'swaps' pairs to change
    cross-criterion covariance without affecting any marginal or cutoff.
    """
    high = (346, 946, 943, 932, 946, 946)
    low = (198, 562, 481, 403, 562, 562)
    pairs = [high, low] * (23 - swaps) + [(low[0], *high[1:]), (high[0], *low[1:])] * swaps
    rows = [[Fraction(x, 100) for x in row] for row in pairs]
    rows.extend([Fraction(x) for x in TABLE2[i]] for i in (4, 5))
    marginals = [moments(list(col)) for col in zip(*rows, strict=True)]
    mu, variance = moments([sum(row) / len(row) for row in rows])
    return {
        "novelty_swaps": swaps, "n": len(rows),
        "matches_six_marginals": all(
            abs(m - Fraction(mean)) < HALF_CENT and sd_matches(v, sd)
            for (m, v), (mean, sd) in zip(marginals, TABLE1["claude"], strict=True)
        ),
        "plausible": sum(sum(row[1:]) / 5 >= PLAUSIBILITY_MIN for row in rows),
        "novel": sum(row[0] >= NOVELTY_MIN for row in rows),
        "mean": str(mu), "variance": str(variance), "sd": math.sqrt(variance),
        "matches_reported_sd": sd_matches(variance, OVERALL["claude"][1]),
    }


def integer_sums(printed: str, n: int) -> list[int]:
    """Admit both rounding endpoints to cover any tie convention."""
    center = Fraction(printed)
    return list(range(math.ceil(n * (center - HALF_CENT)), math.floor(n * (center + HALF_CENT)) + 1))


def rating_audit() -> dict:
    n = REPORTED_COUNTS["claude"]["total"]
    target, sd = TABLE1["claude"][2]
    center = Fraction(target)
    adjacent = [math.floor(n * center), math.ceil(n * center)]
    # Two integer ratings per item, grouped as (first, second, multiplicity).
    pairs = [[1, 1, 5], [6, 7, 13], [8, 8, 1], [8, 9, 28], [10, 10, 1]]
    scores = [Fraction(a + b, 2) for a, b, count in pairs for _ in range(count)]
    mu, variance = moments(scores)
    gemini_n = REPORTED_COUNTS["gemini"]["total"]
    gemini_sums = []
    for printed, _ in TABLE1["gemini"]:
        unique, = integer_sums(printed, gemini_n)
        gemini_sums.append(unique)
    return {
        "assumption": "One integer rating per criterion per hypothesis on 0–10, means rounded to hundredths.",
        "claude_clarity": {
            "n": n, "printed": [target, sd], "interval": [str(center - HALF_CENT), str(center + HALF_CENT)],
            "integer_sums": integer_sums(target, n), "adjacent_sums": adjacent,
            "adjacent_means": [str(Fraction(k, n)) for k in adjacent],
            "two_rater_witness": {
                "rater_pairs_with_counts": pairs, "n": len(scores), "mean": str(mu),
                "population_variance": str(variance), "population_sd": math.sqrt(variance),
                "matches": len(scores) == n and abs(mu - center) < HALF_CENT and sd_matches(variance, sd),
            },
        },
        "gemini_n": gemini_n,
        "gemini_integer_sums": gemini_sums,
    }


def abstract_audit() -> dict:
    """main.tex L228. The second denominator includes plausible hypotheses only."""
    claude, gemini = REPORTED_COUNTS["claude"], REPORTED_COUNTS["gemini"]
    # intro.tex L19 says no Claude hypothesis was novel.
    c = claude["total"], claude["plausible"], claude["novel"]
    g = gemini["total"], gemini["plausible"], gemini["novel_among_plausible"]
    pooled = tuple(a + b for a, b in zip(c, g, strict=True))
    rates = {}
    for model, (total, plausible, both) in (("gemini", g), ("claude", c), ("pooled", pooled)):
        first, second = Fraction(plausible, total), Fraction(both, plausible)
        rates[model] = {
            "counts": [total, plausible, both], "plausible": str(first), "novel_among_plausible": str(second),
            "nearest_percent": [round(first * 100), round(second * 100)],
            "truncated_percent": [math.floor(first * 100), math.floor(second * 100)],
        }
    return {"headline_percent": [36, 66], "rates": rates,
            "interpretation": "Gemini alone gives 36% rounded and 66% truncated (67% rounded). "
                              "Pooling both runs changes both denominators."}


def table1_audit() -> dict:
    counts = REPORTED_COUNTS["gemini"]
    n, both = counts["total"], counts["novel_among_plausible"]
    only, rest = counts["plausible"] - both, n - counts["plausible"]
    floor = Fraction(NOVELTY_MIN + 5 * PLAUSIBILITY_MIN, 6)
    plausible_floor = Fraction(5 * PLAUSIBILITY_MIN, 6)
    mean_ceiling = Fraction(OVERALL["gemini"][0]) + HALF_CENT
    sd_ceiling = Fraction(OVERALL["gemini"][1]) + HALF_CENT
    a, b = floor - mean_ceiling, plausible_floor - mean_ceiling
    bound = both * a**2 / n
    # At the true mean the 36 positive deviations sum to at least D.
    # The other 65 sum to at most -D, so their squares sum to at least D²/65.
    excess = both * a + only * b
    squares = both * a**2 + only * b**2
    jensen = (squares + excess**2 / rest) / n
    # Optional sharper check if the selected Gemini examples are exact
    # scored members of the 24. Their three means replace three 7.5 floors.
    selected = [Fraction(sum(TABLE2[i]), 6) - mean_ceiling for i in (1, 2, 3)]
    extra = sum(x - a for x in selected)
    with_examples = (squares + sum(x**2 - a**2 for x in selected) + (excess + extra)**2 / rest) / n
    return {
        "claude": criterion_summary("claude"), "gemini": criterion_summary("gemini"),
        "prose_L4_claude": "6.58 ± 1.7",
        "ratings": rating_audit(),
        "interpretation": "Population SD across six rounded criterion means reproduces both overall rows. "
                          "Individual six-score means require raw joint ratings. A numerical match alone "
                          "cannot establish how the authors computed the row.",
        "hypothesis_level": {
            "gemini_minimum_for_24": str(floor), "gemini_mean_ceiling": str(mean_ceiling),
            "gemini_variance_lower_bound": str(bound),
            "gemini_reported_sd_impossible": bound > sd_ceiling**2,
            "gemini_jensen": {
                "group_sizes": [both, only, rest], "plausible_only_minimum": str(plausible_floor),
                "positive_excess_minimum": str(excess), "remaining_mean_ceiling": str(mean_ceiling - excess / rest),
                "variance_36_terms": str(squares / n), "variance_lower_bound": str(jensen),
                "sd_lower_bound": math.sqrt(jensen), "sd_rounding_ceiling": str(sd_ceiling),
                "reported_sd_impossible": jensen > sd_ceiling**2,
                "variance_lower_bound_if_table2_rows_1_to_3_exact": str(with_examples),
            },
            "claude_synthetic_examples": [claude_witness(0), claude_witness(16)],
            "assumptions": "Equal weights, nonnegative novelty, published counts and cutoffs. "
                           "Test Gemini's printed 5.67 and 0.64 as a "
                           "joint mean and SD. Claude examples allow fractional ratings "
                           "and population marginal SDs. These are constructed possibilities only.",
        },
    }


def table2_audit() -> dict:
    rows = []
    for number, scores in TABLE2.items():
        non_novelty = Fraction(sum(scores[1:]), 5)
        rows.append({
            "row": number, "model": "gemini" if number <= 3 else "claude", "scores": list(scores),
            "novel": scores[0] >= NOVELTY_MIN, "non_novelty_mean": str(non_novelty),
            "plausible": non_novelty >= PLAUSIBILITY_MIN,
        })
    return {
        "caption": "four hypotheses", "printed_rows": len(rows), "criteria": list(CRITERIA), "rows": rows,
        "novelty_min": NOVELTY_MIN, "non_novelty_mean_min": PLAUSIBILITY_MIN,
        "reported_counts": REPORTED_COUNTS,
        "excluded": {
            "2": "Gemini 1 H_final_ten L50–52 calls IDs 4, 5, 10 in Iceland Soil, Atacama and GSFC soil "
                 "uncharacterized. The excerpt offers a tentative terpene for 4 and C12H18 for 5, omitting 10. "
                 "The printed m/z 154.0 datapoint instead concerns Green River Shale soil and Lignite Soil. "
                 "It resembles Gemini 0 H_final_ten L52 with ‘compound’ added. Copying is unproven.",
            "5": "Claude 5 H_final_four L20–22 concerns possible terrestrial soil terpenes, novelty 3/10.",
        },
        "selection_note": "The registry selects meteorite examples #4, #3 and #1. Reasons for setting aside "
                          "#2 and #5 are audit inferences. No documented novelty filter explains #4.",
        "anchor": "ID 36 lists Orgueil and Jbilet Winselwan. ID 42 lists Orgueil and LEW 85311. Only Orgueil "
                  "overlaps. Neither assignment can be checked in peaks 1–9. Redox history remains unresolved.",
    }


def _is_link(path: Path) -> bool:
    # Junctions are distinct from symlinks on Windows, including Python 3.11.
    return path.is_symlink() or (
        os.name == "nt" and os.path.lexists(path) and path.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def _reject_links_within(root: Path, candidate: Path) -> None:
    cur = root
    for part in candidate.relative_to(root).parts:
        cur = cur / part
        if _is_link(cur):
            raise ValueError(f"Symlink rejected in raw directory: {cur}")


def _verified_bytes(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected:
        raise ValueError(f"SHA-256 mismatch for {path}: {digest} != {expected}")
    return data


def _read_source(raw_dir: Path, name: str) -> str:
    flat = name.replace("/", "__")
    variants = dict.fromkeys((name, flat, f"__{flat}", f"{UPSTREAM_COMMIT}__{flat}"))
    paths = []
    for v in variants:
        candidate = raw_dir / v
        _reject_links_within(raw_dir, candidate)
        if candidate.exists():
            if not candidate.is_file():
                raise ValueError(f"Expected regular file in raw directory: {candidate}")
            paths.append(candidate)
    if not paths:
        raise FileNotFoundError(f"Missing required AstroAgents file {name} in {raw_dir}")
    # Verify all copies if the directory contains more than one layout.
    copies = [_verified_bytes(path, RAW_SHA256[name]) for path in paths]
    return copies[0].decode("utf-8")


def _check_prompt(text: str) -> None:
    lines = text.splitlines()
    sample_rows = {i: line for i, line in enumerate(lines, 1) if re.match(r"\d+\) ", line)}
    peak_rows = [line for line in lines if re.match(r"\d+ & ", line)]
    if {i: row.partition(".")[0] + "." for i, row in sample_rows.items()} != SAMPLE_ROWS:
        raise ValueError("prompt.txt sample catalog mismatch")
    if peak_rows != lines[55:64] or parse_peaks(peak_rows) != PEAKS:
        raise ValueError("prompt.txt peak table mismatch at L56–64")


def _iteration_rows(name: str, text: str, count: int) -> list[dict]:
    lines = text.splitlines()
    if len(lines) < 2 or lines[0] != "```json" or lines[-1] != "```":
        raise ValueError(f"Invalid JSON fences in {name}")
    rows = json.loads("\n".join(lines[1:-1]))["hypothesis"]
    expected_ids = [f"H_final_{word}" for word in ORDINALS[:count]]
    if [r["id"] for r in rows] != expected_ids:
        raise ValueError(f"Hypothesis count or ID sequence mismatch in {name}")
    for n, row in enumerate(rows, 1):
        line = n * 5
        located = lines[line - 1:line + 2]
        expected = [f'"{k}": {json.dumps(row[k], ensure_ascii=False)}' for k in ("id", "statement", "key_datapoints")]
        if [s.strip().removesuffix(",") for s in located] != expected:
            raise ValueError(f"Hypothesis locator or text mismatch in {name} L{line}–{line + 2}")
    for h in HYPOTHESES:
        if h.path == name:
            n = expected_ids.index(h.label)
            fields = {"id": h.label, "statement": h.statement, "key_datapoints": h.key_datapoints}
            if rows[n] != fields or h.id_line != (n + 1) * 5:
                raise ValueError(f"Hypothesis locator or text mismatch for {h.task_id} in {name}")
    return rows


def _verify_outputs(records: dict) -> dict:
    """Rebuild the two lexical censuses before comparing the selected clauses."""
    mentions = {str(i): [] for i in PEAK_TERMS}
    hits = {}
    for key, (statement, points) in records.items():
        full = f"{statement} {points}"
        for i, terms in PEAK_TERMS.items():
            if re.search(rf"\b(?:{terms})\b", full, re.IGNORECASE):
                mentions[str(i)].append(key)
        statement_words = set(re.findall(r"\w+", statement.casefold()))
        full_words = statement_words.union(re.findall(r"\w+", points.casefold()))
        if "toluene" in full_words:
            hits[key] = TolueneHit("orgueil" in full_words, "toluene" in statement_words,
                                   {"toluene", "orgueil"} <= statement_words)
    if mentions != PEAK_MENTIONS:
        raise ValueError(f"Peak mention index mismatch: {mentions}")
    if hits != TOLUENE_HITS or CLAUDE_SOIL not in records["claude-9-three"][1]:
        raise ValueError(f"Toluene census or soil claim mismatch: {hits}")
    return {"peak_mentions": mentions, "exclusivity": exclusivity_audit(records), "toluene": toluene_census(hits)}


def verify_raw_dir(raw_dir: Path) -> dict:
    """Verify bytes first, then reconcile all 149 decoded rows with the offline audit."""
    if _is_link(raw_dir):
        raise ValueError(f"Symlinked raw directory rejected: {raw_dir}")
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw directory does not exist: {raw_dir}")
    sources = {name: _read_source(raw_dir, name) for name in REQUIRED_RAW_FILES}
    files = dict(RAW_SHA256)
    for name in PDF_NAMES:
        pdf_path = raw_dir / name
        _reject_links_within(raw_dir, pdf_path)
        if pdf_path.exists():
            if not pdf_path.is_file():
                raise ValueError(f"Expected regular PDF file in raw directory: {pdf_path}")
            _verified_bytes(pdf_path, PDF_SHA256)
            files[name] = PDF_SHA256
    _check_prompt(sources["prompt.txt"])
    occurrences = defaultdict(list)
    claude_pairs = []
    records = {}
    for model, counts in ITERATION_COUNTS.items():
        for i, count in enumerate(counts):
            path = iteration_path(model, i)
            rows = _iteration_rows(path, sources[path], count)
            for row in rows:
                key = f"{model}-{i}-{row['id'].removeprefix('H_final_')}"
                records[key] = row["statement"], row["key_datapoints"]
                occurrences[row["statement"]].append(key)
                if model == "claude":
                    claude_pairs.append([row["statement"], row["key_datapoints"]])
    outputs = _verify_outputs(records)
    repeats = [keys for keys in occurrences.values() if len(keys) > 1]
    if sorted(repeats) != sorted(REPEATS):
        raise ValueError(f"Repeated statement groups mismatch: {repeats}")
    pairs = json.dumps(claude_pairs, ensure_ascii=False).encode("utf-8")
    if hashlib.sha256(pairs).hexdigest() != APPENDIX_PAIRS_SHA256:
        raise ValueError("Claude statements or key datapoints disagree with appendix.tex S2–S11")
    return {
        "files": files, "records_checked": len(records), "distinct_statements": len(occurrences),
        "outputs": outputs,
        "hypotheses_checked": len(HYPOTHESES), "claude_appendix_pairs_checked": len(claude_pairs),
        "samples_checked": len(SAMPLES), "peaks_checked": len(PEAKS),
    }


# NIST Atomic Weights and Isotopic Compositions, relative masses for 12C, 1H, 16O.
# Exact decimal arithmetic on the tabulated central values, not measurement precision.
ISOTOPE_MASS = {"C": Decimal("12"), "H": Decimal("1.00782503223"), "O": Decimal("15.99491461957")}
ION_NOTES = {
    1: "Figure 1a (p. 2) illustrates M/Z 128.17. Prompt L56 gives 102.0, compatible with "
       "[M − C2H2]+• at nominal 102. The excerpt does not identify the ion.",
    2: "Nominal molecular-ion match. Peak 8 has the same formula but a different RT1 interval.",
    5: "46 below nominal M. The ion assignment is unresolved.",
    7: "Nominal molecular-ion match for toluene, a monocyclic aromatic.",
    8: "Nominal molecular-ion match. Mass alone cannot distinguish the two isomers.",
    9: "Conditional on diethyl phthalate. Its reference EI base peak C8H5O3+ at 149 is shared by "
       "other phthalates. The excerpt supplies no intensities or unique assignment.",
}


def neutral_mass(formula: str) -> tuple[int, Decimal]:
    """Nominal and neutral monoisotopic masses for simple CHO formulas.

    A symbol without a subscript denotes one atom, as in C13H8O.
    """
    atoms = [(ISOTOPE_MASS[element], int(count) if count else 1)
             for element, count in re.findall(r"([A-Z][a-z]?)(\d*)", formula)]
    return sum(round(m) * n for m, n in atoms), sum(m * n for m, n in atoms)


def mass_audit() -> list[dict]:
    results = []
    for i, note in ION_NOTES.items():
        peak = PEAKS[i]
        if i == 9:
            formula = "C12H14O4"  # Conditional identity, supplied by the audit.
        else:
            formula, = re.findall(r"C\d+H\d+", peak["compound"])
        nominal, exact = neutral_mass(formula)
        results.append({
            "peak_id": i, "formula": formula, "conditional": i == 9,
            "mz": peak["mz"], "nominal": nominal, "neutral_monoisotopic_u": str(exact),
            "nominal_minus_mz": str(nominal - Decimal(peak["mz"])), "interpretation": note,
        })
    return results


def listed_ids(peak_id: int) -> set[int]:
    return {SAMPLE_IDS[name] for name in PEAKS[peak_id]["samples"]}


def prompt_audit() -> dict:
    peaks = []
    for i, peak in PEAKS.items():
        ids = listed_ids(i)
        peaks.append({
            **peak, "sample_ids": sorted(ids),
            "meteorites": sum(n <= 8 for n in ids), "terrestrial": sum(n > 8 for n in ids),
        })
    return {
        "samples": list(SAMPLES.values()), "peaks": peaks,
        "sample_discrepancies": [
            {"peak_token": token, "catalog": SAMPLES[n]["name"], "sample_id": n,
             "catalog_line": SAMPLES[n]["line"], "peak_lines": [p["line"] for p in peaks if token in p["samples"]]}
            for token, n in CROSSWALK.items()
        ],
        "scope": "experimental_setup.tex L7 reports 48 compounds. prompt.txt L56–64 lists nine peaks. "
                 "Counts provisionally link LEW 85311 (also Table 2 #1, #3, #4) to sample 5 LEW 85331. "
                 "An omission establishes neither non-detection nor the contents of the full dataset.",
        "toluene": {
            "table2_row": 3, "claimed_but_unlisted": sorted({"Orgueil", "LEW 85311"} - set(PEAKS[7]["samples"])),
            "appendix": f"S11 iteration 10 #3 (appendix.tex L632, Claude file 9 L17) says "
                        f"‘{CLAUDE_SOIL}’. No soil is listed for peak 7.",
        },
        "masses": mass_audit(),
        "figure1a": {"page": 2, "id": 1, "compound": "Naphthalene", "mz": "128.17"},
        "conditional_nominal_masses": [
            {"id": i, "formula": formula, "nominal": neutral_mass(formula)[0]}
            for i, formula in ((36, "C14H14"), (42, "C14H10"), (43, "C12H10"), (44, "C13H8O"))
        ],
        "gc_column_contaminants": [p["id"] for p in peaks if p["compound"] == "Internal contaminant from the GC column"],
        "likely_environmental": [p["id"] for p in peaks if "likely environmental contamination" in p["compound"]],
        "murchison_soil_control_peaks": [p["id"] for p in peaks if 15 in p["sample_ids"]],
        "murchison_meteorite_peaks": [p["id"] for p in peaks if 1 in p["sample_ids"]],
    }


def listing(peak_id: int) -> list[int]:
    """One bit per catalog ID. Zero denotes an omission in this public row."""
    ids = listed_ids(peak_id)
    return [int(sample in ids) for sample in SAMPLES]


def toluene_forward(initial: int, lost: set[int], released: set[int]) -> list[int]:
    """One free unit per meteorite or none, with loss or one-unit precursor release."""
    return [initial * (i not in lost) + (i in released) if i <= 8 else 0 for i in SAMPLES]


# Constructed stages in catalog order, independent of the parser. A single stage
# per sample suffices because the listing sets are nested P8 ⊂ P2 ⊂ P1.
STAGES = (3, 3, 3, 2, 3, 0, 1, 2, 1, 2, 0, 0, 0, 0, 0, 0, 0, 0)


def aromatic_forward(stages: tuple[int, ...], mode: str, recent: int, contamination: int) -> list[list[int]]:
    """Rows are peaks 1, 2, 8. Columns are samples. Units are arbitrary integers.

    Synthesis activates one more product per stage at unit yield. Preservation
    begins with (3,2,1) and consumes up to 3-stage units from each pool.
    Orgueil alone can receive recent and/or external material after processing.
    """
    amounts = []
    for rank, initial, late_yield, external_yield in ((1, 3, 1, 2), (2, 2, 1, 3), (3, 1, 2, 1)):
        if mode == "synthesis":
            values = [int(k >= rank) for k in stages]
        elif mode == "preservation":
            values = [initial - min(initial, 3 - k) for k in stages]
        else:
            raise ValueError(f"Unknown aromatic mechanism {mode}")
        values[1] += recent * late_yield + contamination * external_yield
        amounts.append(values)
    return amounts


def equivalence_audit() -> dict:
    loss_ids, release_ids = {2, 6, 7, 8}, {1, 3, 4, 5}
    toluene = {
        "loss": {"task_id": "astroagents-gemini-0-seven", "initial_free": 1, "lost": sorted(loss_ids),
                 "binary": toluene_forward(1, loss_ids, set())},
        "breakdown": {"task_id": "astroagents-gemini-7-six", "initial_free": 0, "released": sorted(release_ids),
                      "binary": toluene_forward(0, set(), release_ids)},
    }
    # Replace the old pool at Orgueil (sample 2) in both late-source histories.
    depleted = (STAGES[0], 0, *STAGES[2:])
    aromatics = {}
    for name, key, stages, mode, recent, external in (
        ("shared_synthesis", "gemini-3-one", STAGES, "synthesis", 0, 0),
        ("differential_preservation", "gemini-8-one", STAGES, "preservation", 0, 0),
        ("orgueil_in_situ", "gemini-6-six", depleted, "preservation", 1, 0),
        ("orgueil_terrestrial", "gemini-6-six", depleted, "preservation", 0, 1),
    ):
        amounts = aromatic_forward(stages, mode, recent, external)
        aromatics[name] = {
            "task_id": f"astroagents-{key}", "stages": list(stages), "mode": mode,
            "recent": recent, "contamination": external, "amounts": amounts,
            "orgueil_2MN_over_1MN": str(Fraction(amounts[1][1], amounts[2][1])),
            "binary": [[int(x > 0) for x in row] for row in amounts],
        }
    p7 = listing(7)
    pah = [listing(i) for i in (1, 2, 8)]
    return {
        "sample_order": list(SAMPLES),
        "assumptions": "Constructed finite states. A positive amount produces a listing. Zero reproduces an "
                       "omission, without asserting chemical absence. Terrestrial rows are comparison samples.",
        "toluene": {
            "peak_ids": [7], "observed": p7, "histories": toluene,
            "equivalent": all(h["binary"] == p7 for h in toluene.values()),
            "scope": "The loss witness extends the two named omissions (Aguas Zarcas and Jbilet Winselwan) "
                     "to Orgueil and EET 96029. Different initial inventories also remain possible.",
        },
        "aromatics": {
            "peak_ids": [1, 2, 8], "observed": pah, "histories": aromatics,
            "equivalent": all(h["binary"] == pah for h in aromatics.values()),
            "scope": "The shared synthesis statement names Orgueil, ALH 83100 and Murchison. Its datapoints "
                     "add LEW 85311. Green River Shale soil lists 1 and 2. All quantities are illustrative.",
        },
        "discriminants": [
            "Raw spectra, standards, detection limits and paired precursor abundances across alteration grades",
            "Procedural blanks, cleaning records, matrix controls and quantitative Murchison Soil comparisons",
            "Calibrated 2-MN / 1-MN abundance ratio as a candidate thermal maturity proxy",
            "Compound-specific δ13C and δD with source endmembers and uncertainties",
        ],
    }


def evaluate() -> dict:
    if _is_link(REGISTRY):
        raise ValueError(f"Symlinked registry rejected: {REGISTRY}")
    registry_present = REGISTRY.is_file()
    if registry_present:
        check_registry(REGISTRY)
    hypotheses = []
    for h in HYPOTHESES:
        record = {
            "task_id": h.task_id, "batch": 1 if h.table2_row else 2, "status": h.status,
            "model": h.model, "iteration": h.iteration, "label": h.label, "path": h.path,
            "id_line": h.id_line, "statement_line": h.id_line + 1, "key_datapoints_line": h.id_line + 2,
            "url": f"{BLOB}/{h.path}#L{h.id_line}-L{h.id_line + 2}",
            "statement": h.statement, "key_datapoints": h.key_datapoints,
            "table2_row": h.table2_row, "peak_ids": list(h.peak_ids),
            "public_peak_ids": [i for i in h.peak_ids if i in PEAKS],
        }
        if h.table2_row:
            record["scores"] = list(TABLE2[h.table2_row])
        hypotheses.append(record)
    return {
        "meta": {
            "paper": f"arXiv:{PAPER}", "pdf_sha256": PDF_SHA256, "repo_commit": UPSTREAM_COMMIT,
            "models": MODELS, "registry_checked": registry_present, "registered": len(hypotheses),
            "rated": sum(h.status == "rated" for h in HYPOTHESES), "input": sum(h.status == "input" for h in HYPOTHESES),
            "prompt_url": f"{BLOB}/prompt.txt#L8-L64",
        },
        "hypotheses": hypotheses, "inventory": inventory(), "table1": table1_audit(),
        "outputs": {"peak_mentions": PEAK_MENTIONS, "exclusivity": exclusivity_audit(CLAIM_TEXT),
                    "toluene": toluene_census(TOLUENE_HITS)},
        "table2": table2_audit(), "abstract": abstract_audit(), "prompt": prompt_audit(),
        "equivalence": equivalence_audit(),
    }


def format_outputs(outputs: dict) -> list[str]:
    audit = outputs["exclusivity"]
    lines = ["\nConflicting meteorite lists in the generated hypotheses"]
    for key, claim in audit["claims"].items():
        model, index, _ = key.split("-")
        lo, hi = claim["lines"]
        relation = "only" if claim["exclusive"] else "in"
        lines.append(f"  {model} {index} {claim['label']} L{lo}–{hi}  {claim['ids']} "
                     f"{relation} {', '.join(claim['samples'])}")
    lines.extend([
        "  Gemini 5 H_final_six conflicts with H_final_thirteen in the same file for IDs 36 and 44.",
        "  The LEW listing contradicts #4 for ID 36. The Jbilet listing contradicts #1 for ID 44.",
        f"  {audit['scope']}",
        "\nToluene mentions across files 0–9 (total / also naming Orgueil)",
    ])
    for model, row in outputs["toluene"].items():
        full, statement = row["full_record"], row["statement"]
        lines.append(f"  {model:7} full {full['total']}/{full['with_orgueil']}  "
                     f"statement {statement['total']}/{statement['with_orgueil']}  "
                     f"datapoints only {', '.join(row['datapoints_only'])}")
    lines.append("  Co-mentions need not assign a compound to a sample. Claude 9 H_final_three names Orgueil for IDs 12/13.")
    return lines


def format_text(report: dict) -> str:
    meta, inv = report["meta"], report["inventory"]
    table1, table2 = report["table1"], report["table2"]
    prompt, eq = report["prompt"], report["equivalence"]
    lines = [
        f"AstroAgents {meta['registered']}-Hypothesis Unified Benchmark ({meta['paper']} @ {meta['repo_commit'][:12]})",
        f"Registered {meta['rated']} rated and {meta['input']} input only. Registry checked: {meta['registry_checked']}",
    ]
    for h in report["hypotheses"]:
        source = f"Table 2 #{h['table2_row']}" if h["table2_row"] else f"prompt peaks {h['peak_ids']}"
        lines.append(f"  {h['task_id']:28} {h['label']:14} L{h['id_line']}–{h['key_datapoints_line']}  {source}")
    lines.append("\nInventory across files 0–9")
    for model, seq in inv["iterations_0_to_9"].items():
        lines.append(f"  {model:7} {seq} = {sum(seq)} (paper {inv['results_tex_L4'][model]})")
    lines.extend([
        f"  {inv['total']} records, {inv['distinct_statements']} distinct statements. "
        f"Removing the {inv['batch2']['pilot']} pilot statements gives {inv['batch2']['distinct_minus_pilot']}, "
        "consistent with the remaining batch 2 pool.",
        f"  {inv['appendix_note']}",
        *format_outputs(report["outputs"]),
        "\nTable 1 across six rounded criterion means",
    ])
    for model in meta["models"]:
        r = table1[model]
        lines.append(f"  {model:7} {float(Fraction(r['sum'])):.2f}/6 = {r['mean']}  "
                     f"SD(ddof=0) {r['population_sd']:.6f}  SD(ddof=1) {r['sample_sd']:.6f}  "
                     f"printed {' ± '.join(r['reported_overall'])}")
    group = table1["claude"]["duplicates"][0]
    ratings = table1["ratings"]
    clarity = ratings["claude_clarity"]
    witness = clarity["two_rater_witness"]
    level = table1["hypothesis_level"]
    jensen = level["gemini_jensen"]
    anchor = table2["rows"][3]
    p7 = prompt["peaks"][6]
    lines.extend([
        f"  Claude prose {table1['prose_L4_claude']}. Repeated {' ± '.join(group['pair'])} for {', '.join(group['criteria'])}.",
        "  Both overall rows match ddof=0. Claude's hypothesis-level SD is undetermined.",
        f"  Single-rater integer Claude clarity sums for 7.20 at n=48 in [7.195, 7.205] × 48: "
        f"{clarity['integer_sums']}. Adjacent means 345/48 = 7.1875 and 346/48 ≈ 7.2083.",
        f"  Two-rater example {float(Fraction(witness['mean'])):.4f} ± {witness['population_sd']:.4f} "
        f"rounds to 7.20 ± 2.30. Gemini integer control {ratings['gemini_integer_sums']} / 101.",
        "  With μ ≤ 5.675 and nonnegative novelty, 24 Gemini averages reach 7.5 and 12 more reach 20/3.",
        f"  24 terms give variance ≥ {level['gemini_variance_lower_bound']} (SD ≥ 0.8896). "
        f"Jensen on the remaining 65 gives variance ≥ {jensen['variance_lower_bound']}.",
        f"  SD ≥ √({jensen['variance_lower_bound']}) ≈ {jensen['sd_lower_bound']:.4f} > 0.645. "
        "The reported 0.64 cannot be the across-hypothesis SD under these assumptions.",
        "\nAbstract 36% plausible and 66% novel among plausible",
    ])
    for model, rates in report["abstract"]["rates"].items():
        total, plausible, both = rates["counts"]
        lines.append(f"  {model:7} {plausible}/{total} ({100 * float(Fraction(rates['plausible'])):.2f}%)  "
                     f"{both}/{plausible} ({100 * float(Fraction(rates['novel_among_plausible'])):.2f}%)")
    lines.extend([
        f"  {report['abstract']['interpretation']}",
        f"\nTable 2 caption says ‘{table2['caption']}’ but shows {table2['printed_rows']}.",
        f"  #4 fails both cutoffs. Novelty {anchor['scores'][0]} < 5 and other-criteria mean "
        f"{anchor['non_novelty_mean']} = {float(Fraction(anchor['non_novelty_mean'])):.1f} < 8.",
        f"  {table2['anchor']}",
        f"\nPublic prompt ({len(prompt['samples'])} samples, {len(prompt['peaks'])} peaks)",
        "  Sample 5 LEW 85331 provisionally linked to LEW 85311. Utah and GSFC have duplicated soil tokens.",
        f"  Peak 7 lists {p7['meteorites']}/8 meteorites and {p7['terrestrial']}/10 terrestrial samples. "
        "Table 2 #3 includes Orgueil, omitted here. S11 #3 claims more soil occurrences.",
        "  Omission does not establish non-detection. GC column contaminants 3 and 6. Possible phthalate 9 in Murchison Soil.",
        f"  {prompt['masses'][0]['interpretation']}",
        "  Peak    formula    m/z    nominal M    neutral monoisotopic mass (u)",
    ])
    for mass in prompt["masses"]:
        formula = mass["formula"] + ("*" if mass["conditional"] else "")
        lines.append(f"  {mass['peak_id']:>4}  {formula:>10}  {mass['mz']:>5}  {mass['nominal']:>11}    {mass['neutral_monoisotopic_u']}")
    lines.extend([
        "  * Conditional on diethyl phthalate. Peaks 1 and 9 admit fragment interpretations. Peak 5 remains unresolved.",
        f"\nEqual binary listings across 18 samples: toluene loss vs breakdown {eq['toluene']['equivalent']}, "
        f"aromatic synthesis vs preservation vs late sources {eq['aromatics']['equivalent']}.",
        "  Distinguishing histories calls for blanks, paired controls, calibrated 2-MN / 1-MN and compound-specific δ13C and δD.",
    ])
    if "raw_verification" in report:
        raw = report["raw_verification"]
        lines.append(f"Verified SHA-256 for {len(raw['files'])} files, {raw['records_checked']} records, "
                     f"{raw['hypotheses_checked']} registered locators, {raw['claude_appendix_pairs_checked']} appendix pairs, "
                     "the exclusivity evidence and both toluene censuses.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(description="Audit all eight registered AstroAgents hypotheses offline.")
    cli.add_argument("--json", action="store_true", help="emit structured JSON report")
    cli.add_argument("--raw-dir", type=Path, help="verify prompt.txt and all 20 iteration files (paper.pdf or 2503.23170v1.pdf optional)")
    args = cli.parse_args(argv)
    report = evaluate()
    if args.raw_dir is not None:
        report["raw_verification"] = verify_raw_dir(args.raw_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) if args.json else format_text(report))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    raise SystemExit(main())
