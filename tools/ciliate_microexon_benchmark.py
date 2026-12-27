"""Offline primary-source, splicing-denominator, and frame-depletion benchmark for claude-gg-1.

Audits Anthropic Claude Conjectures · Genome Gazing #1 (v7, 2026-12-17):
"Some stalked ciliates may assemble codons by splicing arrays of tens to hundreds
of 1- and 2-nucleotide exons" (https://conjectures.claude.com/genome-gazing/1).

Covers:
1. OpenSciLang registry entry claude-gg-1 (among OpenSciLang's 10 editorial guides and
   4 captured publisher source reports in claude-gg), optional primary v7 bundle
   SHA-256 / HTML / JSON / PNG / SVG bar-pixel geometry verification (--raw-dir), and
   pinned public ENA / Figshare / NCBI metadata excerpts.
2. Three-denominator splicing audit (822, 436, 1,057; sum 2,315 matching DNA control
   0 / 2,315), exact integer-feasible pooling bounds, equal-species vs sequence-weighted
   estimand differences (both across all 400 feasible count triples and against printed
   percentages), external center validation asymmetry, and an exact Fraction
   Simpson-reversal witness.
3. Frame-specific TGA depletion ledger (8 vs ~199 across 1,010 arrays and 19,653 codons
   under NCBI Genetic Code 30), exact within-array independent shuffle expectation
   identities, and two constructive non-translational counterexamples:
   - CE-A: local splice-context (T, GA) exclusion + independent E1/E2 shuffle-null
     artifact, separating the analytical 4x16 stationary law (raw plug-in retained-13
     MI ≈ 0.031032 bits) from the deterministic M=64 template / 191+8 feasibility
     cohort (raw plug-in retained-13 MI ≈ 1.729603 bits), and distinguishing both raw
     MIs from Section 4's within-array shuffle-subtracted excess MI.
   - CE-B: unspliced intron-read-through coding ORF modular arithmetic (3 + L1 + L2 ≡ 0
     mod 3), exhaustive 576-state local canonical GT...AG boundary stop-immunity check
     (0/576 boundary TGA), directional Code 30 synonymous-fraction models against a
     neutral baseline, and a 2,880-nt (960-codon) TGA-free unspliced genomic DNA witness.
4. Exploratory two-species allelic variation pooling vs Vorticella replication failure.
"""
from __future__ import annotations

import argparse
from fractions import Fraction as F
import hashlib
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import stat
import struct
import sys
from typing import NamedTuple
import xml.etree.ElementTree as ET

REGISTRY = Path(__file__).resolve().parents[1] / "conjectures.json"
TASK_ID = "claude-gg-1"
SOURCE_ID = "src-claude-gg-1"
CONJECTURE_KEY = "1"
CONJECTURE_URL = "https://conjectures.claude.com/genome-gazing/1"
COLLECTION_URL = "https://conjectures.claude.com/genome-gazing"
PAGE_VERSION = 7
PAGE_RELEASED_AT = "2026-12-17T16:18:39Z"
PAGE_CONTENT_SHA256 = "b26aaad71f2aef7bdc683f30aaa0e940f6dfdeff281bae2eea6c8257be7f072b"
PAGE_TITLE = (
    "Some stalked ciliates may assemble codons by splicing arrays of tens "
    "to hundreds of 1- and 2-nucleotide exons"
)
REGISTRY_TITLE_EN = "Codon assembly from tiny exons in stalked ciliates"
REGISTRY_TITLE_ZH = "有柄纤毛虫用微小外显子拼接密码子的可能性"
REGISTRY_GUIDE_LOCATOR = "Fig. 1b"
REGISTRY_GUIDE_EN = (
    "Compare the three denominators before pooling splice evidence. "
    "A read spanning a join does not establish that the resulting message is translated."
)
REGISTRY_GUIDE_ZH = (
    "先核对三个物种各自的分母。读段跨过拼接处，可以为剪接提供证据，还无法确认拼接后的 RNA 会被翻译。"
)

HALF_PCT_POINT = F(1, 200)  # ±0.5 percentage point = ±0.005 on proportion scale
BASES = ("A", "C", "G", "T")
DINUCS = tuple(a + b for a in BASES for b in BASES)
MI_EXCLUDED_E2 = frozenset({"GA", "GT", "CA"})

# Primary v7 bundle pinned SHA-256 digests and exact byte sizes.
RAW_NESTED_PATHS = {
    "index.html": "index.html",
    "page.json": "page.json",
    "figure.svg": "figure.svg",
    "ev-splicing-chart.svg": "figures/ev-splicing-chart.svg",
    "ev-frame-chart.svg": "figures/ev-frame-chart.svg",
    "share.png": "share.png",
}
RAW_SHA256 = {
    "index.html": "9581a6c23f11e57a350a09ee44dcd2be7362ebe33e9f7e383bc9abe6308227e0",
    "page.json": "8746c5e8f15eee5b08a75cf874afb1442f8543e5ee73410d1bda73a85f369ffa",
    "figure.svg": "241c2c063ae2b7cb64562ccc51bf5e92e0606994b85cc16b18e62ea0e52690bd",
    "ev-splicing-chart.svg": "0b9d996fe56e0589f533831efc4c3c21a10147259f153cce307a6047fa6bb9a4",
    "ev-frame-chart.svg": "83def50a29b7eb81ff289ca0408d567441b26d736e25c95efe00a93b9cd05cb5",
    "share.png": "850f19a3b6a44c432f40fa99b74444a8378ac8ddd5af6f0acfd6180082d7c794",
}
RAW_SIZES = {
    "index.html": 24896,
    "page.json": 27009,
    "figure.svg": 57353,
    "ev-splicing-chart.svg": 54141,
    "ev-frame-chart.svg": 51497,
    "share.png": 31559,
}
PAGE_BLOCK_IDS = (
    "sig", "sum", "fig", "ev-splicing", "ev-outside", "ev-frame", "ev-alleles",
    "questions", "refs", "dat1", "dat2", "dat3", "dat4", "dat5", "dat6",
)

# NCBI Genetic Code 30 (Peritrich Nuclear): TAA -> Glu (E), TAG -> Glu (E), TGA -> Stop (*).
GENETIC_CODE_30 = {
    "TTT": "F", "TTC": "F", "TTA": "L", "TTG": "L",
    "CTT": "L", "CTC": "L", "CTA": "L", "CTG": "L",
    "ATT": "I", "ATC": "I", "ATA": "I", "ATG": "M",
    "GTT": "V", "GTC": "V", "GTA": "V", "GTG": "V",
    "TCT": "S", "TCC": "S", "TCA": "S", "TCG": "S",
    "CCT": "P", "CCC": "P", "CCA": "P", "CCG": "P",
    "ACT": "T", "ACC": "T", "ACA": "T", "ACG": "T",
    "GCT": "A", "GCC": "A", "GCA": "A", "GCG": "A",
    "TAT": "Y", "TAC": "Y", "TAA": "E", "TAG": "E",
    "CAT": "H", "CAC": "H", "CAA": "Q", "CAG": "Q",
    "AAT": "N", "AAC": "N", "AAA": "K", "AAG": "K",
    "GAT": "D", "GAC": "D", "GAA": "E", "GAG": "E",
    "TGT": "C", "TGC": "C", "TGA": "*", "TGG": "W",
    "CGT": "R", "CGC": "R", "CGA": "R", "CGG": "R",
    "AGT": "S", "AGC": "S", "AGA": "R", "AGG": "R",
    "GGT": "G", "GGC": "G", "GGA": "G", "GGG": "G",
}


class SpeciesSplicing(NamedTuple):
    species: str
    genus: str
    n_joined: int
    printed_pct: int


class SpeciesFrame(NamedTuple):
    species: str
    genus: str
    arrays: int
    codons: int
    tga_observed: int
    tga_expected: int
    mi_arrays: int


SPECIES_SPLICING = (
    SpeciesSplicing("Epistylis hentscheli", "Epistylis", 822, 75),
    SpeciesSplicing("Vorticella campanula", "Vorticella", 436, 67),
    SpeciesSplicing("Campanella sinica", "Campanella", 1057, 55),
)

SPECIES_FRAME = (
    SpeciesFrame("Epistylis hentscheli", "Epistylis", 376, 7505, 5, 111, 407),
    SpeciesFrame("Vorticella campanula", "Vorticella", 225, 3567, 0, 20, 355),
    SpeciesFrame("Campanella sinica", "Campanella", 409, 8581, 3, 68, 561),
)

# Pinned public ENA / Figshare / NCBI accession metadata excerpts (static snapshot constants;
# not live-fetched or locally re-verified unless cross-checked externally).
EXTERNAL_METADATA = {
    "provenance_note": (
        "Static public metadata excerpts from ENA, Figshare API v1, and NCBI RefSeq pinned as "
        "code constants for bibliographic cross-checking; primary v7 bundle files are byte-verified "
        "locally only when --raw-dir is supplied."
    ),
    "PRJNA1288714": {
        "total_runs": 24,
        "main_runs": {
            "SRR38064067": {"strategy": "WGS", "instrument": "Illumina NovaSeq 6000", "spots": 107332631, "bases": 32199789300},
            "SRR38064068": {"strategy": "WGS", "instrument": "Illumina NovaSeq 6000", "spots": 105124253, "bases": 31537275900},
            "SRR38064069": {"strategy": "WGS", "instrument": "Illumina NovaSeq 6000", "spots": 100017687, "bases": 20003537400},
            "SRR38064070": {"strategy": "RNA-Seq", "instrument": "Illumina NovaSeq 6000", "spots": 23485132, "bases": 6979761553},
            "SRR38064071": {"strategy": "RNA-Seq", "instrument": "Illumina NovaSeq 6000", "spots": 34605023, "bases": 10381506900},
            "SRR38064072": {"strategy": "RNA-Seq", "instrument": "Illumina NovaSeq 6000", "spots": 94591189, "bases": 18918237800},
            "SRR38064073": {"strategy": "WGS", "instrument": "Sequel II", "spots": 1498338, "bases": 24099852403},
            "SRR38064074": {"strategy": "WGS", "instrument": "Sequel II", "spots": 619618, "bases": 6749541173},
            "SRR38064075": {"strategy": "WGS", "instrument": "Sequel II", "spots": 1825726, "bases": 25430304955},
        },
        "life_stage_rna_runs": {
            "range": "SRR38054590..SRR38054604",
            "count": 15,
            "min_spots": 34035108,
            "max_spots": 53538106,
            "total_spots": 641618986,
            "spot_length_bp": 200,
        },
        "spot_vs_mate_note": (
            "ENA read_count reports paired-end spots for Illumina NovaSeq runs: SRR38064070 has "
            "23,485,132 spots (6,979,761,553 bp ≈ 297.20 bp/spot, i.e. 46,970,264 paired-end mate reads), "
            "reconciling the page's '40 million RNA reads and 30 million DNA reads per species'."
        ),
    },
    "PRJNA428772": {
        "bioproject_total_runs": 12,
        "searched_runs": {
            "SRR6486645": {"scientific_name": "Epistylis sp. 1 MW-2017", "strategy": "RNA-Seq", "spots": 22165910, "splicing_detected": True},
            "SRR6486651": {"scientific_name": "Vorticella campanula", "strategy": "RNA-Seq", "spots": 21700856, "splicing_detected": False},
            "SRR6486652": {"scientific_name": "Vorticella microstoma", "strategy": "RNA-Seq", "spots": 20080392, "splicing_detected": False},
        },
        "unsearched_congeneric_run": {
            "SRR6486646": {"scientific_name": "Epistylis sp. 2 MW-2017", "strategy": "RNA-Seq", "spots": 20512397},
        },
    },
    "PRJNA573114": {
        "bioproject_total_runs": 43,
        "searched_run": {
            "SRR10512982": {
                "scientific_name": "Vorticella sp. Sr_ci_Vo01",
                "strategy": "OTHER",
                "sample_title": "Sr_ci_Vo01",
                "spots": 6703939,
                "paired_mate_reads_if_pe": 13407878,
                "splicing_detected": False,
            },
        },
    },
    "ERR11843474": {
        "scientific_name": "Paramecium nephridiatum",
        "strategy": "WGS",
        "instrument": "Sequel IIe",
        "total_hifi_reads": 2543073,
        "total_bases": 24834280184,
        "searched_control_reads": 106771,
        "searched_fraction": str(F(106771, 2543073)),
    },
    "figshare_32132794": {
        "doi": "10.6084/m9.figshare.32132794.v1",
        "published_date": "2026-08-05T09:55:07Z",
        "file_count": 13,
        "total_bytes": 416086773,
        "genome_fasta_file_bytes": {
            "Campanella_sinica_genome.fasta": 60382065,
            "Epistylis_hentscheli_genome.fasta": 45096845,
            "Vorticella_campanula_genome.fasta": 41326645,
        },
        "genome_fasta_file_mb_decimal": {
            "Campanella_sinica_genome.fasta": 60.38,
            "Epistylis_hentscheli_genome.fasta": 45.10,
            "Vorticella_campanula_genome.fasta": 41.33,
        },
        "fasta_size_unit_note": (
            "Byte counts (41.33, 45.10, 60.38 MB) are ASCII FASTA file sizes including headers "
            "and line breaks, not exact assembled base-pair counts (Li et al. report 41.30–60.37 Mb assemblies)."
        ),
        "deposit_filename_irregularities": [
            "Epistylis_hentschel_genome.gff3 (27,075,485 B; missing terminal 'i' in species epithet)",
            "Vorticella_campanula_CDS.pep (35,824,719 B; nucleotide CDS file carrying .pep extension alongside 12,120,132 B Vorticella_campanula_protein.pep)",
        ],
    },
    "XP_004208646.1": {
        "organism": "Hydra vulgaris",
        "taxid": 6087,
        "title": "uncharacterized protein LOC100201983 [Hydra vulgaris]",
        "length_aa": 260,
        "matched_residues": 33,
        "window_aa": 36,
        "window_fraction_of_protein": str(F(36, 260)),
        "residue_identity_fraction": str(F(33, 36)),
        "approximate_dna_identity": "0.70",
        "proteomes_searched": 2071,
        "pfam_a_models_searched": 30134,
    },
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _is_link(path: Path) -> bool:
    return path.is_symlink() or (
        os.name == "nt"
        and os.path.lexists(path)
        and path.lstat().st_reparse_tag == stat.IO_REPARSE_TAG_MOUNT_POINT
    )


def _reject_links_within(root: Path, candidate: Path) -> None:
    cur = root
    for part in candidate.relative_to(root).parts:
        cur = cur / part
        if _is_link(cur):
            raise ValueError(f"Symlink rejected in raw directory: {cur}")


def _beta_cf(a: float, b: float, x: float) -> float:
    """Lentz continued fraction for regularized incomplete beta I_x(a, b)."""
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delt = d * c
        h *= delt
        if abs(delt - 1.0) < 1e-15:
            return h
    raise ArithmeticError("incomplete beta continued fraction did not converge")


def regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    if not (a > 0.0 and b > 0.0 and math.isfinite(x)):
        raise ValueError("expected positive a, b and finite x")
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log1p(-x)
    )
    bt = 0.0 if log_bt < -745.0 else math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _beta_cf(a, b, x) / a
    return 1.0 - bt * _beta_cf(b, a, 1.0 - x) / b


def clopper_pearson_95(k: int, n: int) -> list[float]:
    """Exact i.i.d. binomial 95% Clopper-Pearson reference interval."""
    if not (0 <= k <= n and n > 0):
        raise ValueError(f"invalid binomial counts k={k}, n={n}")
    half = 0.025
    if k == 0:
        lo = 0.0
    else:
        lo_a, lo_b = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (lo_a + lo_b)
            if regularized_incomplete_beta(float(k), float(n - k + 1), mid) < half:
                lo_a = mid
            else:
                lo_b = mid
        lo = 0.5 * (lo_a + lo_b)
    if k == n:
        hi = 1.0
    else:
        hi_a, hi_b = 0.0, 1.0
        for _ in range(80):
            mid = 0.5 * (hi_a + hi_b)
            if regularized_incomplete_beta(float(k + 1), float(n - k), mid) > 1.0 - half:
                hi_b = mid
            else:
                hi_a = mid
        hi = 0.5 * (hi_a + hi_b)
    return [lo, hi]


def check_registry(path: Path) -> dict:
    """Verify claude-gg collection metadata and claude-gg-1 registry fields."""
    data = json.loads(path.read_text(encoding="utf-8"))
    matches = [c for c in data["collections"] if c["id"] == "claude-gg"]
    _require(len(matches) == 1, "expected exactly one claude-gg registry collection")
    collection = matches[0]
    entries = collection["entries"]
    _require(
        collection["url"] == COLLECTION_URL
        and collection["published"] == "2026-12-17"
        and collection["accessed"] == "2026-12-19"
        and collection["kind"] == "hypothesis"
        and len(entries) == 270,
        "claude-gg collection metadata or 270-entry count mismatch",
    )
    guided_keys = [e["key"] for e in entries if "guide" in e]
    report_keys = [e["key"] for e in entries if "sourceReport" in e]
    _require(
        len(guided_keys) == 10 and len(report_keys) == 4 and not (set(guided_keys) & set(report_keys)),
        "claude-gg OpenSciLang editorial guide (10) or captured publisher sourceReport (4) counts mismatch",
    )
    target_matches = [e for e in entries if e["key"] == CONJECTURE_KEY]
    _require(len(target_matches) == 1, "expected exactly one claude-gg-1 registry entry")
    entry = target_matches[0]
    status = entry["status"] if "status" in entry else (
        entry["sourceReport"] if "sourceReport" in entry else "unreported"
    )
    review = entry["review"]["status"] if "review" in entry else "unreviewed"
    _require(
        entry["url"] == CONJECTURE_URL
        and entry["topic"] == "rna"
        and entry["en"] == REGISTRY_TITLE_EN
        and entry["zh"] == REGISTRY_TITLE_ZH
        and "guide" in entry
        and entry["guide"]["locator"] == REGISTRY_GUIDE_LOCATOR
        and entry["guide"]["en"] == REGISTRY_GUIDE_EN
        and entry["guide"]["zh"] == REGISTRY_GUIDE_ZH
        and status == "unreported"
        and review == "unreviewed",
        "claude-gg-1 registry claim, guide, or status mismatch",
    )
    return {
        "collection_id": "claude-gg",
        "total_entries": len(entries),
        "openscilang_editorial_guides": len(guided_keys),
        "captured_publisher_source_reports": len(report_keys),
        "guides_plus_source_reports_total": len(guided_keys) + len(report_keys),
        "subset_provenance_note": (
            "OpenSciLang provides 10 editorial reading guides and records 4 publisher sourceReport "
            "flags captured on 2026-12-19 (disjoint sets totaling 14 entries, not an upstream curated list)."
        ),
        "task_id": TASK_ID,
        "source_id": SOURCE_ID,
        "url": entry["url"],
        "topic": entry["topic"],
        "status": status,
        "review": review,
        "guide_locator": entry["guide"]["locator"],
    }


def three_denominator_audit() -> dict:
    """Audit the three unequal joined-sequence denominators and pooling bounds."""
    # Removing 19 consecutive introns joins 20 alternating (1-nt, 2-nt) exons = 10 pairs = 30 nt.
    # For the 24-nt wider contig search, 8 pairs = 16 alternating exons = 15 introns removed.
    exons_30nt = 20
    introns_removed_30nt = exons_30nt - 1
    length_30nt = (exons_30nt // 2) * (1 + 2)
    exons_24nt = 16
    introns_removed_24nt = exons_24nt - 1
    length_24nt = (exons_24nt // 2) * (1 + 2)
    _require(
        introns_removed_30nt == 19 and length_30nt == 30
        and introns_removed_24nt == 15 and length_24nt == 24,
        "alternating microexon join-length arithmetic mismatch",
    )

    total_n = sum(s.n_joined for s in SPECIES_SPLICING)
    _require(total_n == 2315, "sum of three species denominators must equal DNA control 2,315")

    species_rows = []
    k_min_total = 0
    k_max_total = 0
    for s in SPECIES_SPLICING:
        p = F(s.printed_pct, 100)
        lo_p, hi_p = p - HALF_PCT_POINT, p + HALF_PCT_POINT
        closed = [k for k in range(s.n_joined + 1) if lo_p <= F(k, s.n_joined) <= hi_p]
        half_even = [k for k in range(s.n_joined + 1) if round(100 * k / s.n_joined) == s.printed_pct]
        half_up = [
            k for k in range(s.n_joined + 1)
            if int(F(100 * k, s.n_joined) + F(1, 2)) == s.printed_pct
        ]
        _require(
            bool(closed) and closed == half_even == half_up,
            f"rounding conventions disagree for {s.genus}",
        )
        exact_prod = p * s.n_joined
        _require(exact_prod.denominator != 1, f"expected non-integer nominal p*n for {s.genus}")
        k_lo, k_hi = closed[0], closed[-1]
        k_min_total += k_lo
        k_max_total += k_hi
        share = F(s.n_joined, total_n)
        species_rows.append({
            "species": s.species,
            "genus": s.genus,
            "n_joined": s.n_joined,
            "denominator_share": str(share),
            "denominator_share_pct": 100.0 * float(share),
            "printed_pct": s.printed_pct,
            "nominal_k_non_integer": str(exact_prod),
            "feasible_k_interval": [k_lo, k_hi],
            "feasible_k_count": len(closed),
            "exact_rate_interval": [str(F(k_lo, s.n_joined)), str(F(k_hi, s.n_joined))],
            "exact_rate_pct_interval": [100.0 * k_lo / s.n_joined, 100.0 * k_hi / s.n_joined],
        })

    pooled_lo = F(k_min_total, total_n)
    pooled_hi = F(k_max_total, total_n)
    nominal_weighted = sum(F(s.printed_pct, 100) * s.n_joined for s in SPECIES_SPLICING) / total_n
    unweighted_mean = sum(F(s.printed_pct, 100) for s in SPECIES_SPLICING) / len(SPECIES_SPLICING)
    printed_diff_lo = unweighted_mean - pooled_hi
    printed_diff_hi = unweighted_mean - pooled_lo

    # Exact same-data estimand difference across all 8 * 5 * 10 = 400 feasible integer triples:
    # Delta(k_E, k_V, k_C) = (k_E/822 + k_V/436 + k_C/1057)/3 - (k_E + k_V + k_C)/2315.
    e_lo, e_hi = species_rows[0]["feasible_k_interval"]
    v_lo, v_hi = species_rows[1]["feasible_k_interval"]
    c_lo, c_hi = species_rows[2]["feasible_k_interval"]
    same_data_diffs: list[tuple[F, tuple[int, int, int]]] = []
    for k_e in range(e_lo, e_hi + 1):
        for k_v in range(v_lo, v_hi + 1):
            for k_c in range(c_lo, c_hi + 1):
                eq_species = (F(k_e, 822) + F(k_v, 436) + F(k_c, 1057)) / 3
                seq_pooled = F(k_e + k_v + k_c, total_n)
                same_data_diffs.append((eq_species - seq_pooled, (k_e, k_v, k_c)))
    same_min_diff, same_min_triple = min(same_data_diffs, key=lambda item: item[0])
    same_max_diff, same_max_triple = max(same_data_diffs, key=lambda item: item[0])

    _require(
        (k_min_total, k_max_total) == (1480, 1500)
        and pooled_lo == F(296, 463)
        and pooled_hi == F(300, 463)
        and unweighted_mean == F(197, 300)
        and printed_diff_lo > 0
        and len(same_data_diffs) == 400
        and same_min_diff == F(7702826977, 657726822270)
        and same_max_diff == F(4694903044, 328863411135),
        "pooled integer envelope or equal-species vs sequence-weighted estimand difference mismatch",
    )

    # Exact Fraction Simpson-reversal counterexample with identical total N = 2,315:
    # Cohort A uses the actual page denominators (822, 436, 1057) and ANY feasible counts in [1480, 1500].
    # Cohort B uses reweighted denominators (1500, 515, 300) summing to 2,315, with strictly lower
    # splice detection in EVERY species than Cohort A's lower rounding bound, yet higher pooled rate!
    b_counts = ((1080, 1500), (330, 515), (156, 300))
    b_n_total = sum(n for _, n in b_counts)
    b_k_total = sum(k for k, _ in b_counts)
    b_pooled = F(b_k_total, b_n_total)
    a_lower_rates = [F(row["feasible_k_interval"][0], row["n_joined"]) for row in species_rows]
    b_rates = [F(k, n) for k, n in b_counts]
    _require(
        b_n_total == total_n
        and all(rb < ra for rb, ra in zip(b_rates, a_lower_rates, strict=True))
        and b_pooled > pooled_hi,
        "Simpson-reversal counterexample failed strict dominance checks",
    )

    wuhan_seq = F(302, 822)
    wuhan_clusters = F(117, 283)
    wider_joined = F(1070, 2014)
    wider_ctrl = F(35, 11103)
    wider_enrichment = wider_joined / wider_ctrl

    return {
        "join_geometry": {
            "primary_query_nt": length_30nt,
            "primary_exons_joined": exons_30nt,
            "primary_introns_removed": introns_removed_30nt,
            "wider_contig_query_nt": length_24nt,
            "wider_exons_joined": exons_24nt,
            "wider_introns_removed": introns_removed_24nt,
            "wider_selection_query_nt": 31,
        },
        "species": species_rows,
        "total_joined_denominator": total_n,
        "pooled_feasible_k_interval": [k_min_total, k_max_total],
        "pooled_rate_interval": [str(pooled_lo), str(pooled_hi)],
        "pooled_rate_pct_interval": [100.0 * float(pooled_lo), 100.0 * float(pooled_hi)],
        "pooled_clopper_pearson_95_outer_pct": [
            100.0 * clopper_pearson_95(k_min_total, total_n)[0],
            100.0 * clopper_pearson_95(k_max_total, total_n)[1],
        ],
        "nominal_weighted_rate": str(nominal_weighted),
        "nominal_weighted_pct": 100.0 * float(nominal_weighted),
        "printed_unweighted_species_mean": str(unweighted_mean),
        "printed_unweighted_species_mean_pct": 100.0 * float(unweighted_mean),
        "printed_unweighted_minus_pooled_interval": [str(printed_diff_lo), str(printed_diff_hi)],
        "printed_unweighted_minus_pooled_pp_interval": [100.0 * float(printed_diff_lo), 100.0 * float(printed_diff_hi)],
        "same_tuple_estimand_difference": {
            "feasible_triples_count": len(same_data_diffs),
            "min_equal_species_minus_pooled": str(same_min_diff),
            "max_equal_species_minus_pooled": str(same_max_diff),
            "min_pp": 100.0 * float(same_min_diff),
            "max_pp": 100.0 * float(same_max_diff),
            "min_witness_triple": list(same_min_triple),
            "max_witness_triple": list(same_max_triple),
            "interpretation": (
                "Difference between two distinct estimands on the same integer triple "
                "(equal-species mean vs sequence-weighted pooled proportion); the wider "
                "+0.87 to +1.74 pp interval compares the fixed printed mean 197/300 to "
                "feasible pooled counts and includes display-rounding slack."
            ),
        },
        "controls_and_completeness": {
            "dna_joined_detected": "0/2315",
            "dna_joined_clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(0, 2315)],
            "dna_unspliced_pct_range": [82, 88],
            "paramecium_control_arrays": "0/106771",
            "paramecium_clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(0, 106771)],
            "rna_exon_skipped_upper_bound_pct": 2.5,
            "spliced_to_unspliced_below_10x_datasets": "3/4",
            "full_coverage_selected_arrays": 94,
            "max_consecutive_introns_single_read": 99,
            "max_introns_overlapping_rna": 210,
            "median_introns_per_array": 30,
            "max_introns_per_array_by_species_range": [222, 297],
        },
        "external_validation": {
            "initial_raw_libraries_positive": "1/4",
            "initial_positive_clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(1, 4)],
            "initial_four_libraries_query_species": [s.species for s in SPECIES_SPLICING],
            "initial_four_libraries_taxon_labels": {"Epistylis": 1, "Vorticella": 3, "Campanella": 0},
            "initial_four_libraries_reported_query_hits_by_species": {
                "Epistylis": 302,
                "Vorticella": None,
                "Campanella": None,
            },
            "initial_four_libraries_reported_hits_source_library": (
                "Wuhan SRR6486645 (only initial library reporting support: 302/822 Epistylis "
                "sequences across 117/283 clusters; per-library x per-species hit table not published)"
            ),
            "campanella_initial_four_libraries_note": (
                "The initial four-library screen matched all three species' 30-nt joined queries "
                "(including Campanella) against 13–16M reads per library; 0 of the four libraries "
                "were labeled Campanella, only the Wuhan Epistylis library reported support "
                "(302/822 Epistylis sequences across 117/283 clusters), and v7 Section 2 does not "
                "separately tabulate query hit counts for Campanella (or Vorticella)."
            ),
            "wuhan_srr6486645_sequences": {
                "matched": 302,
                "denominator": 822,
                "fraction": str(wuhan_seq),
                "pct": 100.0 * float(wuhan_seq),
                "clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(302, 822)],
            },
            "wuhan_srr6486645_clusters": {
                "matched": 117,
                "denominator": 283,
                "fraction": str(wuhan_clusters),
                "pct": 100.0 * float(wuhan_clusters),
                "clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(117, 283)],
            },
            "wuhan_controls": {"exon_skipped": 1, "shuffled": 0, "shifted_acceptor": 0},
            "vorticella_labeled_libraries_positive": "0/3",
            "wider_32_libraries_contigs": {
                "selected_libraries": 32,
                "queried_genera": ["Epistylis", "Vorticella"],
                "top_expressed_arrays_per_genus": 15,
                "joined_24nt": "1070/2014",
                "joined_fraction": str(wider_joined),
                "joined_pct": 100.0 * float(wider_joined),
                "joined_clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(1070, 2014)],
                "controls_24nt": "35/11103",
                "control_fraction": str(wider_ctrl),
                "control_pct": 100.0 * float(wider_ctrl),
                "control_clopper_pearson_95_pct": [100.0 * x for x in clopper_pearson_95(35, 11103)],
                "rate_enrichment_ratio": str(wider_enrichment),
                "rate_enrichment_float": float(wider_enrichment),
            },
        },
        "simpson_reversal_counterexample": {
            "total_sequences_each_cohort": total_n,
            "cohort_a_actual_denominators": [s.n_joined for s in SPECIES_SPLICING],
            "cohort_a_lower_species_rates": [str(r) for r in a_lower_rates],
            "cohort_a_max_pooled_rate": str(pooled_hi),
            "cohort_a_max_pooled_pct": 100.0 * float(pooled_hi),
            "cohort_b_denominators": [n for _, n in b_counts],
            "cohort_b_counts": [k for k, _ in b_counts],
            "cohort_b_species_rates": [str(r) for r in b_rates],
            "cohort_b_species_pcts": [100.0 * float(r) for r in b_rates],
            "cohort_b_pooled_rate": str(b_pooled),
            "cohort_b_pooled_pct": 100.0 * float(b_pooled),
            "min_pooled_inversion_margin": str(b_pooled - pooled_hi),
            "min_pooled_inversion_pp": 100.0 * float(b_pooled - pooled_hi),
            "species_wise_b_strictly_below_a": True,
            "pooled_b_strictly_above_a": True,
        },
    }


def count_spliced_tga_by_frame(e1_seq: list[str] | tuple[str, ...],
                               e2_seq: list[str] | tuple[str, ...]) -> tuple[int, int, int]:
    """Count TGA triplets in Frame 0 (M triplets) and Frames +1, +2 (M-1 internal triplets)."""
    _require(len(e1_seq) == len(e2_seq) and len(e1_seq) >= 2, "expected matching E1/E2 arrays of length >= 2")
    _require(
        all(b in BASES for b in e1_seq) and all(xy in DINUCS for xy in e2_seq),
        "invalid base or dinucleotide in E1/E2 sequence",
    )
    spliced = "".join(a + b for a, b in zip(e1_seq, e2_seq, strict=True))
    n_nt = len(spliced)
    f0 = sum(1 for i in range(0, n_nt - 2, 3) if spliced[i:i + 3] == "TGA")
    f1 = sum(1 for i in range(1, n_nt - 2, 3) if spliced[i:i + 3] == "TGA")
    f2 = sum(1 for i in range(2, n_nt - 2, 3) if spliced[i:i + 3] == "TGA")
    return f0, f1, f2


def exact_within_array_shuffle_expectations(e1_seq: list[str] | tuple[str, ...],
                                            e2_seq: list[str] | tuple[str, ...]) -> tuple[F, F, F]:
    """Exact analytical E[TGA] over all (M!)^2 independent permutations of E1 and E2.

    - Frame 0: (E1_k, E2_k[0], E2_k[1]) = TGA iff E1_k = 'T' and E2_k = 'GA'
      -> M * (c1(T)/M) * (c2(GA)/M) = c1(T)*c2(GA)/M.
    - Frame +1: (E2_k[0], E2_k[1], E1_{k+1}) = TGA iff E2_k = 'TG' and E1_{k+1} = 'A'
      -> (M - 1) * c2(TG) * c1(A) / M^2.
    - Frame +2: (E2_k[1], E1_{k+1}, E2_{k+1}[0]) = TGA iff E2_k[1] = 'T', E1_{k+1} = 'G',
      and E2_{k+1}[0] = 'A'. Because E2_k and E2_{k+1} are sampled without replacement from
      the same E2 permutation, ordered pairs (i != j) with E2_i[1]='T' and E2_j[0]='A' number
      c2_1('T')*c2_0('A') - c2('AT'), yielding:
      (M - 1) * (c1(G)/M) * (c2_1(T)*c2_0(A) - c2(AT)) / (M*(M - 1))
      = c1(G) * (c2_1(T)*c2_0(A) - c2(AT)) / M^2.
    """
    m = len(e1_seq)
    _require(m == len(e2_seq) and m >= 2, "expected matching E1/E2 length >= 2")
    c1_t = sum(1 for b in e1_seq if b == "T")
    c1_a = sum(1 for b in e1_seq if b == "A")
    c1_g = sum(1 for b in e1_seq if b == "G")
    c2_ga = sum(1 for xy in e2_seq if xy == "GA")
    c2_tg = sum(1 for xy in e2_seq if xy == "TG")
    c2_at = sum(1 for xy in e2_seq if xy == "AT")
    c2_end_t = sum(1 for xy in e2_seq if xy[1] == "T")
    c2_start_a = sum(1 for xy in e2_seq if xy[0] == "A")
    exp_f0 = F(c1_t * c2_ga, m)
    exp_f1 = F((m - 1) * c2_tg * c1_a, m * m)
    exp_f2 = F(c1_g * (c2_end_t * c2_start_a - c2_at), m * m)
    return exp_f0, exp_f1, exp_f2


def _retained_13_raw_mi_from_pairs(e1_seq: list[str] | tuple[str, ...],
                                   e2_seq: list[str] | tuple[str, ...]) -> dict:
    """Exact raw plug-in MI I(E1_k; E2_k | E2_k not in {GA, GT, CA}) from a concrete pair list."""
    retained_dinucs = sorted(xy for xy in DINUCS if xy not in MI_EXCLUDED_E2)
    counts = {(b, xy): 0 for b in BASES for xy in retained_dinucs}
    total_retained = 0
    for b, xy in zip(e1_seq, e2_seq, strict=True):
        if xy not in MI_EXCLUDED_E2:
            counts[(b, xy)] += 1
            total_retained += 1
    _require(total_retained > 0, "expected at least one retained (E1, E2) pair")
    row_sums = {b: sum(counts[(b, xy)] for xy in retained_dinucs) for b in BASES}
    col_sums = {xy: sum(counts[(b, xy)] for b in BASES) for xy in retained_dinucs}
    nonzero_by_row = {
        b: [counts[(b, xy)] for xy in retained_dinucs if counts[(b, xy)] > 0]
        for b in BASES
    }
    raw_mi_bits = 0.0
    for b in BASES:
        for xy in retained_dinucs:
            c = counts[(b, xy)]
            if c > 0:
                raw_mi_bits += (c / total_retained) * math.log2(
                    (total_retained * c) / (row_sums[b] * col_sums[xy])
                )
    return {
        "retained_pairs": total_retained,
        "row_sums": row_sums,
        "col_sums": col_sums,
        "nonzero_row_counts": nonzero_by_row,
        "raw_mi_bits": raw_mi_bits,
    }


def build_ce_a_witnesses() -> dict:
    """Construct CE-A: non-coding splice-context (T, GA) exclusion + shuffle-null artifact."""
    # 1. Exact 4x16 stationary pair distribution P(E1, E2) with uniform marginals 1/4 and 1/16.
    delta = F(191, 12736)  # (1 - 8/199) / 64
    joint = {(b, xy): F(1, 64) for b in BASES for xy in DINUCS}
    joint[("T", "GA")] -= delta
    joint[("G", "GA")] += delta
    joint[("T", "GG")] += delta
    joint[("G", "GG")] -= delta

    _require(
        all(v > 0 for v in joint.values())
        and sum(joint.values()) == F(1)
        and all(sum(joint[(b, xy)] for xy in DINUCS) == F(1, 4) for b in BASES)
        and all(sum(joint[(b, xy)] for b in BASES) == F(1, 16) for xy in DINUCS),
        "CE-A joint probability distribution failed positivity or uniform marginal constraints",
    )
    iid_f0 = joint[("T", "GA")]
    iid_f1 = sum(joint[(b, "TG")] for b in BASES) * sum(joint[("A", xy)] for xy in DINUCS)
    iid_f2 = (
        sum(joint[(b, xy)] for b in BASES for xy in DINUCS if xy[1] == "T")
        * sum(joint[("G", xy)] for xy in DINUCS if xy[0] == "A")
    )
    _require(
        iid_f0 / F(1, 64) == F(8, 199)
        and iid_f1 == F(1, 64)
        and iid_f2 == F(1, 64),
        "CE-A stationary frame TGA ratios mismatch",
    )

    # Analytical stationary raw plug-in MI I(E1_k; E2_k | E2_k not in {GA, GT, CA}).
    retained = [xy for xy in DINUCS if xy not in MI_EXCLUDED_E2]
    norm = sum(joint[(b, xy)] for b in BASES for xy in retained)
    cond = {(b, xy): joint[(b, xy)] / norm for b in BASES for xy in retained}
    px = {b: sum(cond[(b, xy)] for xy in retained) for b in BASES}
    py = {xy: sum(cond[(b, xy)] for b in BASES) for xy in retained}
    stationary_raw_mi_bits = sum(
        float(cond[(b, xy)]) * math.log2(float(cond[(b, xy)]) / (float(px[b]) * float(py[xy])))
        for b in BASES for xy in retained
    )
    _require(stationary_raw_mi_bits > 0.03, "expected strictly positive stationary retained-13 raw MI in CE-A")

    # 2. Explicit deterministic M=64 single-array sequence witness (uniform 16 each E1, 4 each E2).
    e1_strict = ["C"] * 16 + ["T"] * 16 + ["A"] * 16 + ["G"] * 16
    rem = {xy: 4 for xy in DINUCS}
    e2_strict = [""] * 64
    for idx in range(4):
        e2_strict[idx] = "GA"
        rem["GA"] -= 1
    for idx in (4, 5, 6, 31):
        e2_strict[idx] = "TG"
        rem["TG"] -= 1
    e2_strict[47] = "CT"
    rem["CT"] -= 1
    e2_strict[48] = "AA"
    rem["AA"] -= 1

    a_star_pool: list[str] = []
    for xy in ("AA", "AC", "AG", "AT"):
        a_star_pool.extend([xy] * rem[xy])
        rem[xy] = 0
    free_before_47 = [i for i in range(47) if not e2_strict[i]]
    for idx, xy in zip(free_before_47, a_star_pool):
        e2_strict[idx] = xy

    rest_pool: list[str] = []
    for xy in DINUCS:
        rest_pool.extend([xy] * rem[xy])
        rem[xy] = 0
    free_remaining = [i for i in range(64) if not e2_strict[i]]
    for idx, xy in zip(free_remaining, rest_pool, strict=True):
        e2_strict[idx] = xy

    _require(
        all(e1_strict.count(b) == 16 for b in BASES)
        and all(e2_strict.count(xy) == 4 for xy in DINUCS),
        "CE-A M=64 strict witness marginals are not exact uniform",
    )
    obs_strict = count_spliced_tga_by_frame(e1_strict, e2_strict)
    exp_strict = exact_within_array_shuffle_expectations(e1_strict, e2_strict)
    _require(
        obs_strict == (0, 1, 1) and exp_strict == (F(1), F(63, 64), F(63, 64)),
        "CE-A M=64 strict witness TGA counts or shuffle expectations mismatch",
    )

    # Single-swap leakage witness (swap E2[0]='GA' with E2[22]='CA' where E1[22]='T'):
    # Note both 'GA' and 'CA' are in MI_EXCLUDED_E2, so the 52 retained pairs are identical!
    e2_leak = list(e2_strict)
    _require(e1_strict[22] == "T" and e2_leak[22] == "CA", "unexpected slot 22 in CE-A witness")
    e2_leak[0], e2_leak[22] = e2_leak[22], e2_leak[0]
    obs_leak = count_spliced_tga_by_frame(e1_strict, e2_leak)
    exp_leak = exact_within_array_shuffle_expectations(e1_strict, e2_leak)
    _require(
        obs_leak == (1, 1, 1) and exp_leak == (F(1), F(63, 64), F(63, 64)),
        "CE-A M=64 leakage witness TGA counts mismatch",
    )

    strict_mi_info = _retained_13_raw_mi_from_pairs(e1_strict, e2_strict)
    leak_mi_info = _retained_13_raw_mi_from_pairs(e1_strict, e2_leak)

    # 199-array cohort (191 strict + 8 leakage = 12,736 codons): exact 8 observed vs 199 expected!
    n_strict, n_leak = 191, 8
    n_cohort = n_strict + n_leak
    cohort_e1 = e1_strict * n_cohort
    cohort_e2 = e2_strict * n_strict + e2_leak * n_leak
    cohort_mi_info = _retained_13_raw_mi_from_pairs(cohort_e1, cohort_e2)
    _require(
        strict_mi_info["retained_pairs"] == 52
        and set(strict_mi_info["col_sums"].values()) == {4}
        and strict_mi_info["nonzero_row_counts"] == leak_mi_info["nonzero_row_counts"]
        and cohort_mi_info["retained_pairs"] == 52 * n_cohort
        and abs(strict_mi_info["raw_mi_bits"] - leak_mi_info["raw_mi_bits"]) < 1e-15
        and abs(strict_mi_info["raw_mi_bits"] - cohort_mi_info["raw_mi_bits"]) < 1e-15
        and strict_mi_info["raw_mi_bits"] > 1.72,
        "CE-A deterministic M=64 retained-13 contingency MI check failed",
    )

    cohort_obs_f0 = n_strict * obs_strict[0] + n_leak * obs_leak[0]
    cohort_exp_f0 = n_cohort * exp_strict[0]
    cohort_obs_f1 = n_strict * obs_strict[1] + n_leak * obs_leak[1]
    cohort_exp_f1 = n_cohort * exp_strict[1]
    cohort_obs_f2 = n_strict * obs_strict[2] + n_leak * obs_leak[2]
    cohort_exp_f2 = n_cohort * exp_strict[2]
    ratio_f0 = F(cohort_obs_f0, 1) / cohort_exp_f0
    ratio_f1 = F(cohort_obs_f1, 1) / cohort_exp_f1
    ratio_f2 = F(cohort_obs_f2, 1) / cohort_exp_f2
    _require(
        cohort_obs_f0 == 8 and cohort_exp_f0 == F(199)
        and ratio_f0 == F(8, 199)
        and ratio_f1 == F(64, 63) and F(1) <= ratio_f1 <= F(3, 2)
        and ratio_f2 == F(64, 63) and F(1) <= ratio_f2 <= F(3, 2),
        "CE-A 199-array cohort failed to match 8/199 Frame-0 or [1.0, 1.5] control frame bounds",
    )

    return {
        "mechanism": (
            "Non-coding splice-junction dinucleotide exclusion: every 2-nt exon E2_k sits in "
            "AG|E2_k|GT between two closely spaced GT-AG introns; local spliceosome avoidance of "
            "(E1_k='T', E2_k='GA') suppresses Frame-0 TGA while independent within-array E1/E2 "
            "shuffling destroys the cross-intron (E1_k, E2_k) pairing and inflates expected Frame-0 TGA."
        ),
        "mi_comparison_scope_note": (
            "Two distinct raw plug-in MIs are reported on the 13 retained 2-nt exons (dropping GA, GT, CA): "
            "0.031032 bits for the analytical 4x16 stationary joint law vs 1.729603 bits for the block-ordered "
            "deterministic M=64 template (and its 191+8 repetition). Page.json Section 4 Method instead "
            "measures excess MI over within-array shuffles, so neither raw plug-in figure is a direct "
            "reproduction of Section 4's excess-MI statistic."
        ),
        "stationary_joint_law": {
            "perturbation_delta": str(delta),
            "p_T_GA": str(joint[("T", "GA")]),
            "p_G_GA": str(joint[("G", "GA")]),
            "p_T_GG": str(joint[("T", "GG")]),
            "p_G_GG": str(joint[("G", "GG")]),
            "other_60_cells": "1/64",
            "e1_marginals_all_equal": "1/4",
            "e2_marginals_all_equal": "1/16",
            "frame0_obs_over_exp": str(iid_f0 / F(1, 64)),
            "frame1_obs_over_exp": "1",
            "frame2_obs_over_exp": "1",
            "retained_13_exons_raw_mi_bits": stationary_raw_mi_bits,
            "neighboring_codon_exons_raw_mi_bits": 0.0,
        },
        "deterministic_m64_strict_witness": {
            "codons_m": 64,
            "spliced_length_nt": 192,
            "e1_sequence": "".join(e1_strict),
            "e2_sequence": e2_strict,
            "spliced_rna": "".join(a + b for a, b in zip(e1_strict, e2_strict, strict=True)),
            "observed_tga_frames_0_1_2": list(obs_strict),
            "exact_shuffle_expected_frames_0_1_2": [str(x) for x in exp_strict],
            "obs_over_exp_frames_0_1_2": [
                str(F(obs_strict[0], 1) / exp_strict[0]),
                str(F(obs_strict[1], 1) / exp_strict[1]),
                str(F(obs_strict[2], 1) / exp_strict[2]),
            ],
            "retained_13_pairs_count": strict_mi_info["retained_pairs"],
            "retained_13_row_sums": strict_mi_info["row_sums"],
            "retained_13_col_sum_each": 4,
            "retained_13_nonzero_row_counts": strict_mi_info["nonzero_row_counts"],
            "retained_13_exons_raw_mi_bits": strict_mi_info["raw_mi_bits"],
            "strict_and_leak_retained_tables_identical": True,
        },
        "cohort_199_arrays_exact_match": {
            "arrays": n_cohort,
            "strict_arrays": n_strict,
            "single_leak_arrays": n_leak,
            "total_codons": n_cohort * 64,
            "frame0_observed": cohort_obs_f0,
            "frame0_expected": str(cohort_exp_f0),
            "frame0_obs_over_exp": str(ratio_f0),
            "page_expected_199_rounding_note": (
                "Page.json reports 'about 199' (111 + 20 + 68 = 199, sum of rounded 200-shuffle "
                "species expectations), whereas 8/199 here is the exact rational ratio of this "
                "synthetic 199-array cohort."
            ),
            "frame1_observed": cohort_obs_f1,
            "frame1_expected": str(cohort_exp_f1),
            "frame1_obs_over_exp": str(ratio_f1),
            "frame1_obs_over_exp_float": float(ratio_f1),
            "frame2_observed": cohort_obs_f2,
            "frame2_expected": str(cohort_exp_f2),
            "frame2_obs_over_exp": str(ratio_f2),
            "frame2_obs_over_exp_float": float(ratio_f2),
            "pooled_retained_13_pairs": cohort_mi_info["retained_pairs"],
            "retained_13_exons_raw_mi_bits": cohort_mi_info["raw_mi_bits"],
            "template_repetition_note": (
                "Repeating 191 strict + 8 single-swap M=64 templates proves algebraic/combinatorial "
                "feasibility under exact uniform marginals, not 199 independent biological loci."
            ),
        },
    }


def build_ce_b_unspliced_orf_audit(ce_a_strict: dict) -> dict:
    """Audit CE-B: unspliced intron-read-through ORF modular arithmetic & GT...AG boundary codons."""
    # 1. Modular frame-preservation across typical 20-22 nt introns: U = 3 + L1 + L2.
    length_pairs = []
    for l1 in (20, 21, 22):
        for l2 in (20, 21, 22):
            unit_nt = 3 + l1 + l2
            length_pairs.append({
                "l1_nt": l1,
                "l2_nt": l2,
                "repeat_unit_nt": unit_nt,
                "unit_mod_3": unit_nt % 3,
                "preserves_unspliced_frame": (l1 + l2) % 3 == 0,
            })

    # 2. Exhaustive 4 * 16 * 3 * 3 = 576 canonical GT...AG boundary codon check under Code 30.
    boundary_configs = 0
    boundary_tga_hits = 0
    phase_synonymous_rows = []

    for phi in (0, 1, 2):
        syn_e1 = 0
        tot_e1 = 0
        for e1 in BASES:
            orig_e1 = {0: e1 + "GT", 1: "G" + e1 + "G", 2: "AG" + e1}[phi]
            for alt in BASES:
                if alt != e1:
                    tot_e1 += 1
                    mut_e1 = {0: alt + "GT", 1: "G" + alt + "G", 2: "AG" + alt}[phi]
                    if GENETIC_CODE_30[orig_e1] == GENETIC_CODE_30[mut_e1]:
                        syn_e1 += 1

        for l1 in (20, 21, 22):
            psi = (phi + l1 + 1) % 3
            for e1 in BASES:
                c_e1 = {0: e1 + "GT", 1: "G" + e1 + "G", 2: "AG" + e1}[phi]
                for e2 in DINUCS:
                    boundary_configs += 1
                    c_e2s = {
                        0: (e2 + "G",),
                        1: ("G" + e2,),
                        2: ("AG" + e2[0], e2[1] + "GT"),
                    }[psi]
                    if c_e1 == "TGA" or "TGA" in c_e2s:
                        boundary_tga_hits += 1

            syn_20 = tot_20 = 0
            syn_21 = tot_21 = 0
            for e2 in DINUCS:
                for alt in BASES:
                    if alt != e2[0]:
                        tot_20 += 1
                        if psi == 0:
                            o0, m0 = e2 + "G", alt + e2[1] + "G"
                        elif psi == 1:
                            o0, m0 = "G" + e2, "G" + alt + e2[1]
                        else:
                            o0, m0 = "AG" + e2[0], "AG" + alt
                        if GENETIC_CODE_30[o0] == GENETIC_CODE_30[m0]:
                            syn_20 += 1
                    if alt != e2[1]:
                        tot_21 += 1
                        if psi == 0:
                            o1, m1 = e2 + "G", e2[0] + alt + "G"
                        elif psi == 1:
                            o1, m1 = "G" + e2, "G" + e2[0] + alt
                        else:
                            o1, m1 = e2[1] + "GT", alt + "GT"
                        if GENETIC_CODE_30[o1] == GENETIC_CODE_30[m1]:
                            syn_21 += 1

            f_e1 = F(syn_e1, tot_e1)
            f_20 = F(syn_20, tot_20)
            f_21 = F(syn_21, tot_21)
            phase_synonymous_rows.append({
                "phi_e1": phi,
                "l1_nt": l1,
                "l1_mod_3": l1 % 3,
                "psi_e2_start": psi,
                "e1_boundary_codon_template": {0: "E1-G-T", 1: "G-E1-G", 2: "A-G-E1"}[phi],
                "e2_boundary_codon_template": {
                    0: "E2[0]-E2[1]-G",
                    1: "G-E2[0]-E2[1]",
                    2: "A-G-E2[0] & E2[1]-G-T",
                }[psi],
                "syn_pos1_e1": str(f_e1),
                "syn_pos2_e2_0": str(f_20),
                "syn_pos3_e2_1": str(f_21),
                "syn_pcts_pos_1_2_3": [100.0 * float(f_e1), 100.0 * float(f_20), 100.0 * float(f_21)],
            })

    _require(
        boundary_configs == 576 and boundary_tga_hits == 0,
        "expected 576 GT...AG boundary states and 0 unspliced TGA stop hits",
    )

    # Uniform-phase synonymous fractions across phi in {0, 1, 2} at representative L1 = 21:
    l21_rows = [r for r in phase_synonymous_rows if r["l1_nt"] == 21]
    unif_pos1 = sum(F(r["syn_pos1_e1"]) for r in l21_rows) / 3
    unif_pos2 = sum(F(r["syn_pos2_e2_0"]) for r in l21_rows) / 3
    unif_pos12 = (unif_pos1 + unif_pos2) / 2
    unif_pos3 = sum(F(r["syn_pos3_e2_1"]) for r in l21_rows) / 3
    pos3_over_pos12_unif = unif_pos3 / unif_pos12

    # Code 30 sense-codon synonymous fraction across the 34 interior bases of two 21-nt introns (phi=0):
    sense_codons = [c for c, aa in GENETIC_CODE_30.items() if aa != "*"]
    code30_pos_syn = []
    for pos in (0, 1, 2):
        syn = all_mut = 0
        for c in sense_codons:
            for b in BASES:
                if b != c[pos]:
                    all_mut += 1
                    m = c[:pos] + b + c[pos + 1:]
                    if GENETIC_CODE_30[m] == GENETIC_CODE_30[c]:
                        syn += 1
        code30_pos_syn.append(F(syn, all_mut))
    intron_interior_syn = (12 * code30_pos_syn[0] + 11 * code30_pos_syn[1] + 11 * code30_pos_syn[2]) / 34

    _require(
        unif_pos1 == F(1, 9)
        and unif_pos2 == F(11, 72)
        and unif_pos12 == F(19, 144)
        and unif_pos3 == F(5, 18)
        and pos3_over_pos12_unif == F(40, 19)
        and intron_interior_syn == F(776, 3213),
        "CE-B uniform-phase or interior-intron synonymous identities mismatch",
    )

    # Directional synthetic neutral-baseline substitution illustration at (phi=0, L1=21):
    # Note page.json Section 4 normalizes against base-composition-matched intron-body sites;
    # in this single-parameter neutral-baseline illustration, omega=1/2 gives (0.50, 11/12≈0.9167)
    # while omega=29/50 gives (0.58, 0.93) — neither single omega simultaneously yields (0.50, 0.93).
    omega_half = F(1, 2)
    rate_pos12_omega_half = omega_half
    rate_pos3_omega_half = F(5, 6) + F(1, 6) * omega_half
    omega_58 = F(29, 50)
    rate_pos12_omega_58 = omega_58
    rate_pos3_omega_58 = F(5, 6) + F(1, 6) * omega_58
    _require(
        rate_pos3_omega_half == F(11, 12) and rate_pos3_omega_58 == F(93, 100),
        "directional neutral-baseline omega illustration arithmetic mismatch",
    )

    # 3. Deterministic 2,880-nt (960-codon, 64-repeat) unspliced-coding genomic DNA witness:
    intron_21 = "GTCAACTCCAGCTCCACAAAG"
    _require(
        len(intron_21) == 21 and intron_21.startswith("GT") and intron_21.endswith("AG"),
        "invalid 21-nt canonical GT...AG intron template",
    )
    e1_seq = list(ce_a_strict["e1_sequence"])
    e2_seq = list(ce_a_strict["e2_sequence"])
    genomic_units = [e1 + intron_21 + e2 + intron_21 for e1, e2 in zip(e1_seq, e2_seq, strict=True)]
    genomic_dna = "".join(genomic_units)
    unspliced_tga_all_frames = [
        sum(1 for i in range(offset, len(genomic_dna) - 2, 3) if genomic_dna[i:i + 3] == "TGA")
        for offset in (0, 1, 2)
    ]
    respliced_rna = "".join(unit[0] + unit[22:24] for unit in genomic_units)
    _require(
        len(genomic_dna) == 2880
        and unspliced_tga_all_frames == [0, 0, 0]
        and "TGA" not in genomic_dna
        and respliced_rna == ce_a_strict["spliced_rna"],
        "CE-B 2,880-nt genomic witness failed unspliced TGA-free or splicing round-trip check",
    )

    return {
        "campanella_disclosed_share": {
            "campanella_arrays": 409,
            "total_arrays": 1010,
            "array_share": str(F(409, 1010)),
            "array_share_pct": 100.0 * 409 / 1010,
            "campanella_codons": 8581,
            "total_codons": 19653,
            "codon_share": str(F(8581, 19653)),
            "codon_share_pct": 100.0 * 8581 / 19653,
            "unspliced_protein_match_disclosed": "about two-thirds of Campanella arrays",
        },
        "modular_periodicity_20_to_22_nt": length_pairs,
        "gt_ag_boundary_stop_immunity": {
            "configurations_tested": boundary_configs,
            "unspliced_tga_hits": boundary_tga_hits,
            "local_scope_note": (
                "Local splice-junction theorem only: canonical 3' acceptor AG places G (never T) "
                "before E2='GA' at psi=1 (forming GGA=Gly), and 5' donor GT places G (never A) "
                "after E2='TG' at psi=0 (forming TGG=Trp). This removes a local boundary stop "
                "obstacle across all 576 (E1, E2, phi, L1 mod 3) junction states, but does not "
                "constrain interior intron codons or by itself predict Campanella's empirical "
                "~2/3 full-length deposited-protein match rate."
            ),
        },
        "phase_synonymous_table": phase_synonymous_rows,
        "wobble_confound_identities": {
            "illustrative_phi0_l21_syn_pos_1_2_3": ["0", "0", "5/6"],
            "illustrative_phi1_l20_syn_pos_1_2_3": ["0", "0", "5/6"],
            "empirical_joint_phase_length_note": (
                "Page.json reports introns are 'mostly 20–22 nt' without publishing empirical "
                "joint (phi, L1) frequencies; (phi=0, L1=21) and (phi=1, L1=20) are analyzed as "
                "phase-aligned configurations within 20–22 nt, alongside the uniform-phase mean."
            ),
            "uniform_phase_l21_syn_pos1": str(unif_pos1),
            "uniform_phase_l21_syn_pos2": str(unif_pos2),
            "uniform_phase_l21_syn_pos12_mean": str(unif_pos12),
            "uniform_phase_l21_syn_pos3": str(unif_pos3),
            "uniform_phase_pos3_over_pos12": str(pos3_over_pos12_unif),
            "uniform_phase_pos3_over_pos12_float": float(pos3_over_pos12_unif),
            "code30_intron_interior_34nt_syn": str(intron_interior_syn),
            "directional_neutral_baseline_examples": {
                "omega_0_50": {
                    "omega": str(omega_half),
                    "pos12_ratio": str(rate_pos12_omega_half),
                    "pos3_ratio": str(rate_pos3_omega_half),
                    "pos3_float": float(rate_pos3_omega_half),
                },
                "omega_0_58": {
                    "omega": str(omega_58),
                    "pos12_ratio": str(rate_pos12_omega_58),
                    "pos3_ratio": str(rate_pos3_omega_58),
                    "pos3_float": float(rate_pos3_omega_58),
                },
                "baseline_scope_note": (
                    "Directional synthetic illustration against a neutral baseline (whereas "
                    "page.json Section 4 normalizes against base-composition-matched intron-body "
                    "sites); neither single omega simultaneously yields (0.50, 0.93)."
                ),
            },
        },
        "deterministic_2880nt_genomic_witness": {
            "repeat_units": 64,
            "intron_template_21nt": intron_21,
            "genomic_length_nt": len(genomic_dna),
            "unspliced_codons_frame0": len(genomic_dna) // 3,
            "unspliced_tga_counts_frames_0_1_2": unspliced_tga_all_frames,
            "spliced_length_nt": len(respliced_rna),
            "first_repeat_unit_45nt": genomic_units[0],
        },
    }


def frame_and_counterexamples_audit() -> dict:
    """Audit Section 3 TGA depletion ledger, shuffle formulas, CE-A, and CE-B."""
    # Self-check exact shuffle expectation closed forms against all (4!)^2 = 576 permutations.
    sample_e1 = ("T", "A", "G", "T")
    sample_e2 = ("GA", "TG", "AT", "CA")
    perms_1 = [
        (sample_e1[i], sample_e1[j], sample_e1[k], sample_e1[l])
        for i in range(4) for j in range(4) for k in range(4) for l in range(4)
        if len({i, j, k, l}) == 4
    ]
    perms_2 = [
        (sample_e2[i], sample_e2[j], sample_e2[k], sample_e2[l])
        for i in range(4) for j in range(4) for k in range(4) for l in range(4)
        if len({i, j, k, l}) == 4
    ]
    sum_0 = sum_1 = sum_2 = 0
    for p1 in perms_1:
        for p2 in perms_2:
            c0, c1, c2 = count_spliced_tga_by_frame(p1, p2)
            sum_0 += c0
            sum_1 += c1
            sum_2 += c2
    n_pairs = len(perms_1) * len(perms_2)
    closed_0, closed_1, closed_2 = exact_within_array_shuffle_expectations(sample_e1, sample_e2)
    _require(
        n_pairs == 576
        and (F(sum_0, n_pairs), F(sum_1, n_pairs), F(sum_2, n_pairs)) == (closed_0, closed_1, closed_2),
        "exact within-array shuffle expectation closed forms failed brute-force permutation test",
    )

    total_arrays = sum(s.arrays for s in SPECIES_FRAME)
    total_codons = sum(s.codons for s in SPECIES_FRAME)
    total_obs = sum(s.tga_observed for s in SPECIES_FRAME)
    total_exp = sum(s.tga_expected for s in SPECIES_FRAME)
    _require(
        (total_arrays, total_codons, total_obs, total_exp) == (1010, 19653, 8, 199),
        "Section 3 pooled array, codon, or TGA totals mismatch",
    )

    # Exact Poisson(199) lower-tail log10 P(X <= 8) reference benchmark:
    pois_poly = sum((199.0 ** j) / math.factorial(j) for j in range(total_obs + 1))
    pois_log10_p = (-199.0 + math.log(pois_poly)) / math.log(10.0)

    species_rows = []
    for s in SPECIES_FRAME:
        obs_over_exp = F(s.tga_observed, s.tga_expected)
        exp_per_codon = F(s.tga_expected, s.codons)
        species_rows.append({
            "species": s.species,
            "genus": s.genus,
            "arrays": s.arrays,
            "codons": s.codons,
            "mean_codons_per_array": str(F(s.codons, s.arrays)),
            "mean_codons_per_array_float": s.codons / s.arrays,
            "tga_observed": s.tga_observed,
            "tga_expected": s.tga_expected,
            "obs_over_exp": str(obs_over_exp),
            "obs_over_exp_pct": 100.0 * float(obs_over_exp),
            "expected_tga_per_codon": str(exp_per_codon),
            "expected_tga_per_codon_pct": 100.0 * float(exp_per_codon),
        })

    ce_a = build_ce_a_witnesses()
    ce_b = build_ce_b_unspliced_orf_audit(ce_a["deterministic_m64_strict_witness"])

    return {
        "genetic_code": 30,
        "sole_stop_codon": "TGA",
        "reassigned_glutamate_codons": ["TAA", "TAG"],
        "species": species_rows,
        "pooled": {
            "arrays": total_arrays,
            "codons": total_codons,
            "mean_codons_per_array": str(F(total_codons, total_arrays)),
            "tga_observed": total_obs,
            "tga_expected": total_exp,
            "obs_over_exp": str(F(total_obs, total_exp)),
            "obs_over_exp_pct": 100.0 * total_obs / total_exp,
            "prespecified_quarter_threshold": "1/4",
            "other_frames_obs_over_exp_range": ["1", "3/2"],
            "poisson_199_lower_tail_log10_p": pois_log10_p,
        },
        "flanking_rna_and_homology": {
            "flank_codons_approx": 2460,
            "flank_tga_proposed_frame": 10,
            "flank_tga_other_frames": [67, 74],
            "flank_dn_ds_range": ["0.5", "0.7"],
            "utr3_dn_ds_range": ["1.0", "1.1"],
            "hydra_match": EXTERNAL_METADATA["XP_004208646.1"],
        },
        "shuffle_expectation_identities_verified_576_perms": True,
        "counterexample_ce_a_splice_motif_shuffle": ce_a,
        "counterexample_ce_b_unspliced_intron_orf": ce_b,
    }


def alleles_and_metadata_audit() -> dict:
    """Audit Section 4 exploratory two-species pooling, Vorticella failure, and MI array jump."""
    pos12 = F("0.50")
    pos3 = F("0.93")
    pos3_over_pos12 = pos3 / pos12
    mi_total = sum(s.mi_arrays for s in SPECIES_FRAME)
    frame_total = sum(s.arrays for s in SPECIES_FRAME)
    extra_mi_arrays = mi_total - frame_total
    _require(
        mi_total == 1323 and frame_total == 1010 and extra_mi_arrays == 313,
        "MI array count expansion mismatch",
    )
    return {
        "exploratory_pooled_campanella_epistylis": {
            "species_pooled": ["Campanella sinica", "Epistylis hentscheli"],
            "epistylis_logan_dna_metagenomes": 22,
            "pos12_over_intron_ratio": str(pos12),
            "pos3_over_intron_ratio": str(pos3),
            "pos3_over_pos12_ratio": str(pos3_over_pos12),
            "pos3_over_pos12_float": float(pos3_over_pos12),
            "blosum62_delta": "+0.40",
            "blosum62_95_ci": ["0.10", "0.69"],
            "pooling_and_aa_tests_prespecified": False,
            "exploratory_analysis_choices_count": 8,
        },
        "prespecified_vorticella_replication": {
            "species": "Vorticella campanula",
            "prespecified": True,
            "replicated": False,
            "outcome": "All three proposed codon positions varied more than intron sites (> 1.0x).",
        },
        "mutual_information_audit": {
            "excluded_2nt_exons": sorted(MI_EXCLUDED_E2),
            "within_over_neighbor_codon_mi_ratio_range": [3, 9],
            "arrays_by_genus": {s.genus: s.mi_arrays for s in SPECIES_FRAME},
            "total_mi_arrays": mi_total,
            "section3_cluster_deduplicated_arrays": frame_total,
            "uncollapsed_array_expansion": extra_mi_arrays,
            "expansion_fraction": str(F(extra_mi_arrays, frame_total)),
            "expansion_pct": 100.0 * extra_mi_arrays / frame_total,
        },
        "external_public_metadata": EXTERNAL_METADATA,
    }


class _PageHTMLInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.canonical = ""
        self.og_image = ""
        self.pub_date = ""
        self.in_title = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "title":
            self.in_title = True
        elif tag == "link" and attr_map.get("rel") == "canonical":
            href = attr_map.get("href")
            self.canonical = href if isinstance(href, str) else ""
        elif tag == "meta":
            if attr_map.get("property") == "og:image":
                content = attr_map.get("content")
                self.og_image = content if isinstance(content, str) else ""
            elif attr_map.get("name") == "citation_publication_date":
                pub = attr_map.get("content")
                self.pub_date = pub if isinstance(pub, str) else ""

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_parts.append(data)
        self.text_parts.append(data)


def _verify_page_json(text: str) -> dict:
    data = json.loads(text)
    _require(
        data["format"] == 1
        and data["id"] == CONJECTURE_KEY
        and data["version"] == PAGE_VERSION
        and data["status"] == "conjecture"
        and data["released_at"] == PAGE_RELEASED_AT
        and data["content_sha256"] == PAGE_CONTENT_SHA256,
        "page.json top-level version, timestamp, or content_sha256 mismatch",
    )
    file_entries = {row["name"]: row["path"] for row in data["files"]}
    expected_assets = {
        "figure.svg": ("figure.svg", RAW_SHA256["figure.svg"], RAW_SIZES["figure.svg"]),
        "figures/ev-splicing-chart.svg": (
            "ev-splicing-chart.svg", RAW_SHA256["ev-splicing-chart.svg"], RAW_SIZES["ev-splicing-chart.svg"]
        ),
        "figures/ev-frame-chart.svg": (
            "ev-frame-chart.svg", RAW_SHA256["ev-frame-chart.svg"], RAW_SIZES["ev-frame-chart.svg"]
        ),
        "share.png": ("share.png", RAW_SHA256["share.png"], RAW_SIZES["share.png"]),
    }
    _require(set(file_entries) == set(expected_assets), "page.json files manifest mismatch")
    for asset_name, (_, digest, size) in expected_assets.items():
        expected_path = f"c/1/v7/files/{digest}-{size}/{asset_name}"
        _require(file_entries[asset_name] == expected_path, f"page.json CDN path mismatch for {asset_name}")

    body = data["body"]
    _require(body["title"] == PAGE_TITLE, "page.json title mismatch")
    blocks = body["blocks"]
    _require(tuple(b["id"] for b in blocks) == PAGE_BLOCK_IDS, "page.json block ID sequence mismatch")
    by_id = {b["id"]: b["markdown"] for b in blocks}
    required_phrases = {
        "fig": ("75% of 822", "67% of 436", "55% of 1,057", "of 2,315", "8 observed, about 199 expected"),
        "ev-splicing": ("106,771 control reads", "82–88%", "at most 2.5%", "less than tenfold in three of four datasets"),
        "ev-outside": ("302 of the 822", "117 of 283", "1,070 of 2,014", "35 of 11,103", "Only one of four libraries"),
        "ev-frame": (
            "5 TGA compared with 111", "0 compared with 20", "3 compared with 68",
            "about two-thirds of arrays match deposited proteins when unspliced",
            "376 arrays", "7,505 codons", "225 from", "3,567 codons", "409 from", "8,581 codons",
            "XP_004208646.1", "NCBI genetic code 30",
        ),
        "ev-alleles": (
            "ratio 0.50", "0.93", "+0.40, 95% interval 0.10–0.69",
            "did not replicate in *Vorticella*", "407 *Epistylis*, 355 *Vorticella*, and 561 *Campanella*",
            "with GA, GT, and CA exons left out",
        ),
    }
    for block_id, phrases in required_phrases.items():
        for phrase in phrases:
            _require(phrase in by_id[block_id], f"page.json block {block_id} missing {phrase!r}")
    return {"version": data["version"], "released_at": data["released_at"], "blocks": len(blocks)}


def _verify_index_html(text: str) -> dict:
    parser = _PageHTMLInspector()
    parser.feed(text)
    parser.close()
    title = "".join(parser.title_parts).strip()
    full_text = " ".join(parser.text_parts)
    expected_og = (
        f"https://conjectures.claude.com/data/c/1/v7/files/"
        f"{RAW_SHA256['share.png']}-{RAW_SIZES['share.png']}/share.png"
    )
    _require(
        parser.canonical == CONJECTURE_URL
        and parser.og_image == expected_og
        and parser.pub_date == "2026/12/17"
        and title == f"{PAGE_TITLE} · Claude Conjectures",
        "index.html canonical URL, og:image, date, or title mismatch",
    )
    for phrase in ("75% of 822", "67% of 436", "55% of 1,057", "302 of the 822", "XP_004208646.1"):
        _require(phrase in full_text, f"index.html missing body claim {phrase!r}")
    return {"canonical": parser.canonical, "publication_date": parser.pub_date}


def _verify_share_png(data: bytes) -> dict:
    _require(
        len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR",
        "share.png missing valid PNG signature or IHDR chunk",
    )
    width, height = struct.unpack(">II", data[16:24])
    _require((width, height) == (1200, 630), f"unexpected share.png dimensions: {width}x{height}")
    return {"width": width, "height": height}


def _svg_elements(svg_text: str) -> tuple[dict[str, str], list[tuple[str, dict[str, str], str]]]:
    root = ET.fromstring(svg_text)
    items = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        items.append((tag, dict(elem.attrib), (elem.text or "").strip()))
    return dict(root.attrib), items


def _verify_figure_svg(svg_text: str) -> dict:
    root_attr, items = _svg_elements(svg_text)
    _require(root_attr.get("viewBox") == "0 0 800 640", "figure.svg viewBox mismatch")
    rects = [a for tag, a, _ in items if tag == "rect"]
    lines = [a for tag, a, _ in items if tag == "line"]
    texts = {txt for _, _, txt in items if txt}
    for label in ("n = 822", "n = 436", "n = 1,057", "n = 2,315", "DNA reads (control)"):
        _require(label in texts, f"figure.svg missing text {label!r}")

    # Panel b axis: x1=198 (0%) to x2=370 (100%) -> 1.72 px/%.
    _require(
        any(l.get("x1") == "198" and l.get("x2") == "370" and l.get("y1") == "589" and l.get("y2") == "589"
            for l in lines),
        "figure.svg Panel b 0..100% axis line mismatch",
    )
    scale_1b = F(370 - 198, 100)
    bars_1b = {r.get("y"): F(r["width"]) for r in rects if r.get("x") == "198" and r.get("height") == "24"}
    _require(
        set(bars_1b) == {"439", "477", "515"}
        and bars_1b["439"] / scale_1b == F(75)
        and bars_1b["477"] / scale_1b == F(67)
        and bars_1b["515"] / scale_1b == F(55),
        "figure.svg Panel b RNA bar widths disagree with 75%, 67%, 55%",
    )

    # Panel c axis: x1=532 (0) to x=692 (1.0) to x2=772 (1.5) -> 160 px per 1.0x.
    _require(
        any(l.get("x1") == "532" and l.get("x2") == "772" and l.get("y1") == "589" and l.get("y2") == "589"
            for l in lines)
        and any(l.get("x1") == "692" and l.get("x2") == "772" and l.get("y1") == "553.5" and l.get("y2") == "553.5"
                for l in lines),
        "figure.svg Panel c axis or 1.0..1.5x whisker mismatch",
    )
    bars_1c = {r.get("y"): F(r["width"]) for r in rects if r.get("x") == "532" and r.get("height") == "24"}
    _require(
        bars_1c.get("452") == F("6.43")
        and round(160.0 * 8.0 / 199.0, 2) == float(bars_1c["452"])
        and bars_1c.get("481") == F(160)
        and bars_1c.get("541.5") == F(160),
        "figure.svg Panel c Frame-0 or control bar widths mismatch",
    )
    return {
        "panel_b_px_per_pct": str(scale_1b),
        "panel_b_implied_pcts": [75, 67, 55],
        "panel_c_px_per_unit": 160,
        "panel_c_frame0_width_px": 6.43,
    }


def _verify_splicing_svg(svg_text: str) -> dict:
    root_attr, items = _svg_elements(svg_text)
    _require(root_attr.get("viewBox") == "0 0 800 460", "ev-splicing-chart.svg viewBox mismatch")
    rects = [a for tag, a, _ in items if tag == "rect"]
    paths = {a.get("d", "") for tag, a, _ in items if tag == "path"}
    texts = {txt for _, _, txt in items if txt}
    for label in ("0 of 2,315", "n = 822", "n = 436", "n = 1,057", "upper bound", "19 introns removed"):
        _require(label in texts, f"ev-splicing-chart.svg missing text {label!r}")
    _require(
        "M72 141L72 348L305 348" in paths and "M392 141L392 348L780 348" in paths,
        "ev-splicing-chart.svg vertical 0..100% axis paths mismatch",
    )
    scale_y = F(348 - 141, 100)  # 2.07 px/%

    # Top joined schematic: 10 x 1-nt (width 10) + 10 x 2-nt (width 20) at y=80, height=24.
    joined_1nt = [r for r in rects if r.get("y") == "80" and r.get("height") == "24"
                  and float(r["x"]) >= 480.0 and r.get("width") == "10"]
    joined_2nt = [r for r in rects if r.get("y") == "80" and r.get("height") == "24"
                  and float(r["x"]) >= 480.0 and r.get("width") == "20"]
    _require(len(joined_1nt) == 10 and len(joined_2nt) == 10, "ev-splicing-chart.svg 30-nt schematic exon count mismatch")

    cols = {(r.get("x"), r.get("y")): F(r["height"]) for r in rects if r.get("width") == "60"}
    _require(
        cols.get(("106", "178.26")) == F("169.74")
        and cols.get(("106", "165.84")) == F("12.42")
        and cols["106", "178.26"] / scale_y == F(82)
        and (cols["106", "178.26"] + cols["106", "165.84"]) / scale_y == F(88)
        and cols.get(("406", "192.75")) == F("155.25")
        and cols["406", "192.75"] / scale_y == F(75)
        and cols.get(("497", "209.31")) == F("138.69")
        and cols["497", "209.31"] / scale_y == F(67)
        and cols.get(("588", "234.15")) == F("113.85")
        and cols["588", "234.15"] / scale_y == F(55)
        and cols.get(("701", "342.82")) == F("5.18")
        and F(int(F("2.5") * scale_y * 100 + F(1, 2)), 100) == cols["701", "342.82"],
        "ev-splicing-chart.svg bar heights disagree with 82-88%, 75%, 67%, 55%, <=2.5%",
    )
    return {
        "px_per_pct": str(scale_y),
        "dna_unspliced_pct_range": [82, 88],
        "rna_joined_pcts": [75, 67, 55],
        "exon_skipped_height_px": 5.18,
    }


def _verify_frame_svg(svg_text: str) -> dict:
    root_attr, items = _svg_elements(svg_text)
    _require(root_attr.get("viewBox") == "0 0 800 430", "ev-frame-chart.svg viewBox mismatch")
    rects = [a for tag, a, _ in items if tag == "rect"]
    paths = {a.get("d", "") for tag, a, _ in items if tag == "path"}
    texts = {txt for _, _, txt in items if txt}
    for label in ("8 TGA, ~199 expected", "7,505 codons", "3,567 codons", "8,581 codons"):
        _require(label in texts, f"ev-frame-chart.svg missing text {label!r}")
    _require(
        "M196 104L196 352L421 352" in paths
        and "M346 104L346 352" in paths
        and "M626 86L626 352L769 352" in paths,
        "ev-frame-chart.svg Panel a or Panel b axis paths mismatch",
    )

    # Panel a: 150 px per 1.0x expected.
    panel_a = {(r.get("x"), r.get("y")): F(r["width"]) for r in rects if r.get("height") == "56"}
    _require(
        panel_a.get(("196", "118")) == F("6.03")
        and round(150.0 * 8.0 / 199.0, 2) == float(panel_a["196", "118"])
        and panel_a.get(("196", "272")) == F(150)
        and panel_a.get(("346", "272")) == F(75),
        "ev-frame-chart.svg Panel a bar widths mismatch",
    )

    # Panel b: x=626..769 for 0..120 counts -> 143/120 px/count.
    seen_b = {r.get("y"): F(r["width"]) for r in rects if r.get("x") == "626" and r.get("height") == "30"}
    _require(
        seen_b.get("94") == F("5.96")
        and round(5.0 * 143.0 / 120.0, 2) == float(seen_b["94"])
        and seen_b.get("274") == F("3.58")
        and round(3.0 * 143.0 / 120.0, 2) == float(seen_b["274"]),
        "ev-frame-chart.svg Panel b observed TGA bar widths mismatch",
    )
    for count, y_top, y_bot, x_end in (
        (111, 128, 158, 758.27),
        (20, 218, 248, 649.83),
        (68, 308, 338, 707.03),
    ):
        expected_d = f"M626 {y_top}L{x_end:.2f} {y_top}L{x_end:.2f} {y_bot}L626 {y_bot}"
        _require(
            expected_d in paths and round(626.0 + count * (143.0 / 120.0), 2) == x_end,
            f"ev-frame-chart.svg Panel b expected bar path mismatch for count={count}",
        )
    return {
        "panel_a_px_per_unit": 150,
        "panel_a_frame0_width_px": 6.03,
        "panel_b_px_per_count": str(F(143, 120)),
        "panel_b_expected_x2_px": [758.27, 649.83, 707.03],
    }


def verify_raw_dir(raw_dir: Path) -> dict:
    """Verify primary v7 bundle SHA-256 digests, byte lengths, and semantic/SVG consistency."""
    if _is_link(raw_dir):
        raise ValueError(f"Symlinked raw directory rejected: {raw_dir}")
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Raw directory does not exist: {raw_dir}")

    verified_hashes: dict[str, str] = {}
    payloads: dict[str, bytes] = {}
    for flat_name, expected_hash in RAW_SHA256.items():
        nested_rel = RAW_NESTED_PATHS[flat_name]
        candidates = [raw_dir / flat_name]
        if nested_rel != flat_name:
            candidates.append(raw_dir / nested_rel)
        found: list[Path] = []
        for candidate in candidates:
            _reject_links_within(raw_dir, candidate)
            if candidate.exists():
                if not candidate.is_file():
                    raise ValueError(f"Expected regular file in raw directory: {candidate}")
                found.append(candidate)
        if not found:
            raise FileNotFoundError(f"Missing {flat_name} (or {nested_rel}) in {raw_dir}")
        for path in found:
            raw_bytes = path.read_bytes()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest != expected_hash:
                raise ValueError(f"SHA-256 mismatch for {path}: {digest} != {expected_hash}")
            if len(raw_bytes) != RAW_SIZES[flat_name]:
                raise ValueError(f"Byte-length mismatch for {path}: {len(raw_bytes)} != {RAW_SIZES[flat_name]}")
            verified_hashes[path.relative_to(raw_dir).as_posix()] = digest
            payloads[flat_name] = raw_bytes

    page_meta = _verify_page_json(payloads["page.json"].decode("utf-8"))
    html_meta = _verify_index_html(payloads["index.html"].decode("utf-8"))
    png_meta = _verify_share_png(payloads["share.png"])
    svg_meta = {
        "figure.svg": _verify_figure_svg(payloads["figure.svg"].decode("utf-8")),
        "ev-splicing-chart.svg": _verify_splicing_svg(payloads["ev-splicing-chart.svg"].decode("utf-8")),
        "ev-frame-chart.svg": _verify_frame_svg(payloads["ev-frame-chart.svg"].decode("utf-8")),
    }
    return {
        "sha256": verified_hashes,
        "files_verified": len(verified_hashes),
        "canonical_assets_verified": len(payloads),
        "page_json": page_meta,
        "index_html": html_meta,
        "share_png": png_meta,
        "svg_geometry": svg_meta,
        "svg_rounding_finding": (
            "Both figure.svg Panel b (1.72 px/%) and ev-splicing-chart.svg Panel b (2.07 px/%) "
            "plot exact integer percentages 75%, 67%, 55% rather than unrounded k_i/n_i ratios, "
            "so vector coordinates do not narrow k_E, k_V, k_C beyond the ±0.5 pp integer intervals."
        ),
    }


def evaluate() -> dict:
    if _is_link(REGISTRY):
        raise ValueError(f"Symlinked registry rejected: {REGISTRY}")
    registry_present = REGISTRY.is_file()
    registry_info = check_registry(REGISTRY) if registry_present else None
    return {
        "meta": {
            "task_id": TASK_ID,
            "source_id": SOURCE_ID,
            "url": CONJECTURE_URL,
            "page_version": PAGE_VERSION,
            "released_at": PAGE_RELEASED_AT,
            "content_sha256": PAGE_CONTENT_SHA256,
            "registry_checked": registry_present,
            "scope_boundary": (
                "Checks OpenSciLang registry metadata, exact three-denominator integer bounds, and "
                "constructive non-translational counterexamples; byte-verifies the 6 primary v7 bundle "
                "files only when --raw-dir is supplied; cites pinned ENA/Figshare/NCBI metadata constants "
                "without live fetching or re-aligning raw SRA FASTQ / Logan contigs."
            ),
        },
        "registry": registry_info,
        "splicing": three_denominator_audit(),
        "frame_audit": frame_and_counterexamples_audit(),
        "alleles_and_metadata": alleles_and_metadata_audit(),
    }


def format_text(report: dict) -> str:
    meta = report["meta"]
    splicing = report["splicing"]
    frame = report["frame_audit"]
    ce_a = frame["counterexample_ce_a_splice_motif_shuffle"]
    ce_b = frame["counterexample_ce_b_unspliced_intron_orf"]
    alleles = report["alleles_and_metadata"]
    reg_state = "checked" if meta["registry_checked"] else "absent"

    lines = [
        f"Stalked Ciliate Microexon Benchmark | {meta['task_id']} v{meta['page_version']} | registry {reg_state}",
        f"Source: {meta['url']} (released {meta['released_at']})",
        meta["scope_boundary"],
        "1. Three-Denominator Splicing Ledger (30-nt joined = 20 microexons, 19 introns removed):",
    ]
    for row in splicing["species"]:
        k_lo, k_hi = row["feasible_k_interval"]
        p_lo, p_hi = row["exact_rate_pct_interval"]
        lines.append(
            f"   {row['species']:22} n={row['n_joined']:4d} ({row['denominator_share_pct']:5.2f}%) | "
            f"printed {row['printed_pct']}% | feasible k in [{k_lo}, {k_hi}] ({p_lo:.2f}%–{p_hi:.2f}%)"
        )
    p_lo, p_hi = splicing["pooled_rate_pct_interval"]
    k_lo, k_hi = splicing["pooled_feasible_k_interval"]
    b_lo, b_hi = splicing["printed_unweighted_minus_pooled_pp_interval"]
    same_est = splicing["same_tuple_estimand_difference"]
    simpson = splicing["simpson_reversal_counterexample"]
    ext = splicing["external_validation"]
    lines.extend([
        f"   Pooled total n = {splicing['total_joined_denominator']} (= DNA control 0/2,315): "
        f"k in [{k_lo}, {k_hi}] -> {splicing['pooled_rate_interval'][0]}..{splicing['pooled_rate_interval'][1]} "
        f"({p_lo:.2f}%–{p_hi:.2f}%); equal-species minus sequence-weighted estimand difference is "
        f"+{same_est['min_pp']:.5f} to +{same_est['max_pp']:.5f} pp across all {same_est['feasible_triples_count']} "
        f"feasible triples (+{b_lo:.2f} to +{b_hi:.2f} pp vs printed mean {splicing['printed_unweighted_species_mean']} = "
        f"{splicing['printed_unweighted_species_mean_pct']:.2f}%, which includes display rounding).",
        f"   External validation: all 3 species' queries searched across 4 initial libraries (1 Epistylis, "
        f"3 Vorticella, 0 Campanella labels) -> 1/4 positive (Wuhan SRR6486645: "
        f"{ext['wuhan_srr6486645_sequences']['matched']}/{ext['wuhan_srr6486645_sequences']['denominator']} = "
        f"{ext['wuhan_srr6486645_sequences']['pct']:.2f}% across "
        f"{ext['wuhan_srr6486645_clusters']['matched']}/{ext['wuhan_srr6486645_clusters']['denominator']} = "
        f"{ext['wuhan_srr6486645_clusters']['pct']:.2f}% clusters; 0/3 Vorticella-labeled libraries reported support; "
        f"0 Campanella-labeled libraries, Campanella query hit count not separately reported); "
        f"wider 32-library Epistylis/Vorticella 24-nt contigs 1,070/2,014 ({ext['wider_32_libraries_contigs']['joined_pct']:.2f}%) "
        f"vs 35/11,103 ({ext['wider_32_libraries_contigs']['control_pct']:.4f}%) controls.",
        f"   Simpson reversal (N=2,315): Cohort B rates {simpson['cohort_b_species_rates']} are strictly below "
        f"Cohort A lower bounds {simpson['cohort_a_lower_species_rates']} in all 3 species, yet pooled "
        f"{simpson['cohort_b_pooled_rate']} ({simpson['cohort_b_pooled_pct']:.2f}%) > "
        f"{simpson['cohort_a_max_pooled_rate']} ({simpson['cohort_a_max_pooled_pct']:.2f}%).",
        "2. Frame-Specific TGA Depletion (NCBI Genetic Code 30) & Non-Translational Counterexamples:",
        f"   Pooled: {frame['pooled']['arrays']} arrays, {frame['pooled']['codons']} codons, "
        f"{frame['pooled']['tga_observed']} observed vs ~{frame['pooled']['tga_expected']} expected TGA "
        f"(page rounded species sum 111+20+68=199; ratio 8/199 ≈ {frame['pooled']['obs_over_exp_pct']:.2f}%; "
        f"other frames 1.0–1.5×).",
        f"   CE-A (splice-context AG|GA|GT avoidance + independent E1/E2 shuffle artifact): "
        f"analytical 4x16 stationary joint law has Frame-0 obs/exp = 8/199, Frames +1/+2 = 1×, and "
        f"stationary raw plug-in retained-13 MI = {ce_a['stationary_joint_law']['retained_13_exons_raw_mi_bits']:.6f} bits; "
        f"deterministic M=64 template / 191+8 algebraic-feasibility cohort (not 199 independent loci) gives exact "
        f"{ce_a['cohort_199_arrays_exact_match']['frame0_observed']}/{ce_a['cohort_199_arrays_exact_match']['frame0_expected']} "
        f"Frame-0 TGA, {ce_a['cohort_199_arrays_exact_match']['frame1_obs_over_exp']} "
        f"({ce_a['cohort_199_arrays_exact_match']['frame1_obs_over_exp_float']:.4f}×) in Frames +1/+2, and "
        f"template raw plug-in retained-13 MI = {ce_a['deterministic_m64_strict_witness']['retained_13_exons_raw_mi_bits']:.6f} bits "
        "(both raw MIs, distinct from Section 4 shuffle-subtracted excess MI).",
        f"   CE-B (unspliced intron-coding ORF in Campanella, 409/1,010 arrays = "
        f"{ce_b['campanella_disclosed_share']['array_share_pct']:.2f}% where ~2/3 match deposited proteins unspliced): "
        f"3+L1+L2 ≡ 0 (mod 3) iff L1+L2 ≡ 0 (mod 3); 0/{ce_b['gt_ag_boundary_stop_immunity']['configurations_tested']} "
        f"local canonical GT...AG junction states form a boundary TGA (local check only); phase-aligned (phi=0, L1=21) "
        f"has syn=(0, 0, 5/6) (directional neutral-baseline examples: omega=0.50 -> 0.50 vs 0.9167; "
        f"omega=0.58 -> 0.58 vs 0.93), and 2,880-nt genomic witness has 0 TGA in all 3 unspliced frames.",
        "3. Section 4 Allelic Variation & Replication Boundary:",
        f"   Exploratory pooled Campanella+Epistylis pos 1–2 = 0.50 vs pos 3 = 0.93 "
        f"({alleles['exploratory_pooled_campanella_epistylis']['pos3_over_pos12_float']:.2f}×), "
        f"BLOSUM62 +0.40 [0.10, 0.69], MI across {alleles['mutual_information_audit']['total_mi_arrays']} arrays "
        f"(+{alleles['mutual_information_audit']['uncollapsed_array_expansion']} over 1,010 deduplicated clusters); "
        "pre-specified Vorticella replication FAILED (all 3 positions > 1.0× intron sites).",
    ])
    if "raw_verification" in report:
        raw = report["raw_verification"]
        lines.append(
            f"Raw v7 verification PASS: {raw['files_verified']} SHA-256 checks across "
            f"{raw['canonical_assets_verified']} primary assets (page.json v{raw['page_json']['version']}, "
            f"share.png {raw['share_png']['width']}×{raw['share_png']['height']}, 3 SVGs verified)."
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    cli = argparse.ArgumentParser(
        description=(
            "Offline primary-source, three-denominator splicing, and frame-depletion "
            "benchmark for Genome Gazing #1 (claude-gg-1)."
        )
    )
    cli.add_argument("--json", action="store_true", help="emit structured JSON report")
    cli.add_argument(
        "--raw-dir",
        type=Path,
        help="verify primary v7 bundle (index.html, page.json, share.png, and 3 SVGs in nested or flat layout)",
    )
    args = cli.parse_args(argv)
    report = evaluate()
    if args.raw_dir is not None:
        report["raw_verification"] = verify_raw_dir(args.raw_dir)
    output = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) if args.json else format_text(report)
    print(output)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    raise SystemExit(main())
