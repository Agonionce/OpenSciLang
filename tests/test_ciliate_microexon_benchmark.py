"""Offline unit tests for tools/ciliate_microexon_benchmark.py and claude-gg-1 audit."""
from __future__ import annotations

import ast
import errno
from fractions import Fraction as F
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import ciliate_microexon_benchmark as cmb

SCRIPT = ROOT / "tools/ciliate_microexon_benchmark.py"
TEST_FILE = Path(__file__).resolve()
NOTE = ROOT / "contributions/claude-gg-1/ciliate-microexon-splicing-and-frame-audit.json"
CACHED_RAW_DIR = ROOT.parents[1] / "raw-sources/claude-gg-1"

_POSIX_SYMLINK_SKIP_ERRNOS = frozenset({errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP, errno.EPERM})
_WINDOWS_SYMLINK_SKIP_WINERRORS = frozenset({1, 1314})


def _is_symlink_capability_error(exc: OSError) -> bool:
    if os.name == "nt" and exc.winerror in _WINDOWS_SYMLINK_SKIP_WINERRORS:
        return True
    return exc.errno in _POSIX_SYMLINK_SKIP_ERRNOS


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def _minimal_png(width: int = 1200, height: int = 630) -> bytes:
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IEND", b"")


def synthetic_raw_bundle() -> dict[str, bytes]:
    """Self-contained synthetic v7 primary bundle exercising every semantic & SVG parser."""
    share_png = _minimal_png(1200, 630)
    figure_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 640">
  <text x="190" y="464">n = 822</text>
  <text x="190" y="502">n = 436</text>
  <text x="190" y="540">n = 1,057</text>
  <text x="190" y="566">DNA reads (control)</text>
  <text x="190" y="582">n = 2,315</text>
  <rect x="198" y="439" width="129" height="24" fill="#E08057"/>
  <rect x="198" y="477" width="115.24" height="24" fill="#E08057"/>
  <rect x="198" y="515" width="94.6" height="24" fill="#E08057"/>
  <line x1="198" y1="589" x2="370" y2="589" stroke="#4D4C48"/>
  <rect x="532" y="452" width="6.43" height="24" fill="#E08057"/>
  <rect x="532" y="481" width="160" height="24" fill="#F0EEE6"/>
  <rect x="532" y="541.5" width="160" height="24" fill="#D1CFC5"/>
  <line x1="692" y1="553.5" x2="772" y2="553.5" stroke="#4D4C48"/>
  <line x1="532" y1="589" x2="772" y2="589" stroke="#4D4C48"/>
</svg>
""".encode("utf-8")

    joined_rects = []
    cur_x = 480
    for _ in range(10):
        joined_rects.append(f'<rect x="{cur_x}" y="80" width="10" height="24"/>')
        cur_x += 10
        joined_rects.append(f'<rect x="{cur_x}" y="80" width="20" height="24"/>')
        cur_x += 20
    splicing_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 460">\n'
        '  <text x="393" y="82">19 introns removed</text>\n'
        '  <text x="255" y="334.82">0 of 2,315</text>\n'
        '  <text x="436" y="447">n = 822</text>\n'
        '  <text x="527" y="447">n = 436</text>\n'
        '  <text x="618" y="447">n = 1,057</text>\n'
        '  <text x="731" y="334.82">upper bound</text>\n'
        + "\n".join("  " + r for r in joined_rects) + "\n"
        '  <path d="M72 141L72 348L305 348"/>\n'
        '  <path d="M392 141L392 348L780 348"/>\n'
        '  <rect x="106" y="165.84" width="60" height="12.42"/>\n'
        '  <rect x="106" y="178.26" width="60" height="169.74"/>\n'
        '  <rect x="406" y="192.75" width="60" height="155.25"/>\n'
        '  <rect x="497" y="209.31" width="60" height="138.69"/>\n'
        '  <rect x="588" y="234.15" width="60" height="113.85"/>\n'
        '  <rect x="701" y="342.82" width="60" height="5.18"/>\n'
        '</svg>\n'
    ).encode("utf-8")

    frame_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 430">
  <text x="101" y="193">8 TGA, ~199 expected</text>
  <text x="617" y="141">7,505 codons</text>
  <text x="617" y="231">3,567 codons</text>
  <text x="617" y="321">8,581 codons</text>
  <rect x="196" y="118" width="6.03" height="56"/>
  <rect x="196" y="272" width="150" height="56"/>
  <rect x="346" y="272" width="75" height="56"/>
  <path d="M196 104L196 352L421 352"/>
  <path d="M346 104L346 352"/>
  <path d="M626 86L626 352L769 352"/>
  <rect x="626" y="94" width="5.96" height="30"/>
  <rect x="626" y="274" width="3.58" height="30"/>
  <path d="M626 128L758.27 128L758.27 158L626 158"/>
  <path d="M626 218L649.83 218L649.83 248L626 248"/>
  <path d="M626 308L707.03 308L707.03 338L626 338"/>
</svg>
""".encode("utf-8")

    assets = {
        "figure.svg": figure_svg,
        "ev-splicing-chart.svg": splicing_svg,
        "ev-frame-chart.svg": frame_svg,
        "share.png": share_png,
    }
    asset_hashes = {k: hashlib.sha256(v).hexdigest() for k, v in assets.items()}
    asset_sizes = {k: len(v) for k, v in assets.items()}

    block_texts = {
        "sig": "Significance block.",
        "sum": "Summary block.",
        "fig": "Epistylis, 75% of 822; Vorticella, 67% of 436; Campanella, 55% of 1,057; of 2,315; 8 observed, about 199 expected.",
        "ev-splicing": "106,771 control reads; 82–88%; at most 2.5%; less than tenfold in three of four datasets.",
        "ev-outside": "302 of the 822; 117 of 283; 1,070 of 2,014; 35 of 11,103; Only one of four libraries.",
        "ev-frame": (
            "5 TGA compared with 111; 0 compared with 20; 3 compared with 68; "
            "about two-thirds of arrays match deposited proteins when unspliced; "
            "376 arrays (7,505 codons), 225 from V. campanula (3,567 codons), 409 from C. sinica (8,581 codons); "
            "XP_004208646.1; NCBI genetic code 30."
        ),
        "ev-alleles": (
            "ratio 0.50; 0.93; +0.40, 95% interval 0.10–0.69; did not replicate in *Vorticella*; "
            "407 *Epistylis*, 355 *Vorticella*, and 561 *Campanella*; with GA, GT, and CA exons left out."
        ),
        "questions": "Follow-up questions.",
        "refs": "14 references.",
        "dat1": "PRJNA1288714",
        "dat2": "10.6084/m9.figshare.32132794",
        "dat3": "PRJNA428772 PRJNA573114",
        "dat4": "ERR11843474",
        "dat5": "Pfam-A",
        "dat6": "Logan",
    }
    page_obj = {
        "format": 1,
        "id": "1",
        "version": 7,
        "status": "conjecture",
        "change_kind": "first",
        "schema": 2,
        "released_at": cmb.PAGE_RELEASED_AT,
        "content_sha256": cmb.PAGE_CONTENT_SHA256,
        "files": [
            {
                "name": "figures/ev-splicing-chart.svg",
                "path": f"c/1/v7/files/{asset_hashes['ev-splicing-chart.svg']}-{asset_sizes['ev-splicing-chart.svg']}/figures/ev-splicing-chart.svg",
            },
            {
                "name": "figure.svg",
                "path": f"c/1/v7/files/{asset_hashes['figure.svg']}-{asset_sizes['figure.svg']}/figure.svg",
            },
            {
                "name": "figures/ev-frame-chart.svg",
                "path": f"c/1/v7/files/{asset_hashes['ev-frame-chart.svg']}-{asset_sizes['ev-frame-chart.svg']}/figures/ev-frame-chart.svg",
            },
            {
                "name": "share.png",
                "path": f"c/1/v7/files/{asset_hashes['share.png']}-{asset_sizes['share.png']}/share.png",
            },
        ],
        "body": {
            "title": cmb.PAGE_TITLE,
            "blocks": [{"id": bid, "label": "block", "markdown": block_texts[bid]} for bid in cmb.PAGE_BLOCK_IDS],
        },
    }
    page_bytes = json.dumps(page_obj).encode("utf-8")

    og_url = (
        f"https://conjectures.claude.com/data/c/1/v7/files/"
        f"{asset_hashes['share.png']}-{asset_sizes['share.png']}/share.png"
    )
    html_bytes = (
        "<!doctype html><html><head>"
        f"<title>{cmb.PAGE_TITLE} · Claude Conjectures</title>"
        f'<link rel="canonical" href="{cmb.CONJECTURE_URL}" />'
        f'<meta property="og:image" content="{og_url}" />'
        '<meta name="citation_publication_date" content="2026/12/17" />'
        "</head><body>"
        "<p>75% of 822; 67% of 436; 55% of 1,057; 302 of the 822; XP_004208646.1</p>"
        "</body></html>"
    ).encode("utf-8")

    return {
        "index.html": html_bytes,
        "page.json": page_bytes,
        **assets,
    }


class CiliateMicroexonBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.report = cmb.evaluate()

    def test_zero_bare_asserts_and_no_runtime_docstring_dependency(self) -> None:
        for path in (SCRIPT, TEST_FILE):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            assert_nodes = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
            self.assertEqual(assert_nodes, [], f"bare assert found in {path}")
            if path == SCRIPT:
                doc_refs = [
                    n for n in ast.walk(tree)
                    if isinstance(n, ast.Name) and n.id == "__doc__"
                ]
                self.assertEqual(doc_refs, [], "benchmark script must not read __doc__ at runtime (-OO safe)")

    def test_registry_entry_and_drift_rejection(self) -> None:
        self.assertTrue(self.report["meta"]["registry_checked"])
        reg = self.report["registry"]
        self.assertEqual(reg["collection_id"], "claude-gg")
        self.assertEqual(reg["total_entries"], 270)
        self.assertEqual(
            (reg["openscilang_editorial_guides"],
             reg["captured_publisher_source_reports"],
             reg["guides_plus_source_reports_total"]),
            (10, 4, 14),
        )
        self.assertEqual(reg["task_id"], "claude-gg-1")
        self.assertEqual(reg["status"], "unreported")
        self.assertEqual(reg["review"], "unreviewed")
        self.assertEqual(reg["guide_locator"], "Fig. 1b")

        source = json.loads(cmb.REGISTRY.read_text(encoding="utf-8"))
        gg = next(c for c in source["collections"] if c["id"] == "claude-gg")
        entry1 = next(e for e in gg["entries"] if e["key"] == "1")
        with tempfile.TemporaryDirectory() as td, mock.patch.object(cmb, "REGISTRY", Path(td) / "conjectures.json"):
            absent_report = cmb.evaluate()
            self.assertFalse(absent_report["meta"]["registry_checked"])
            self.assertIsNone(absent_report["registry"])

            for target_dict, field, bad_value in (
                (gg, "published", "2026-12-18"),
                (entry1, "url", "https://conjectures.claude.com/genome-gazing/2"),
                (entry1, "topic", "evolution"),
                (entry1, "en", "Wrong English title"),
                (entry1["guide"], "locator", "Fig. 1c"),
                (entry1["guide"], "en", "Pool all three denominators directly."),
            ):
                with self.subTest(field=field), mock.patch.dict(target_dict, {field: bad_value}):
                    cmb.REGISTRY.write_text(json.dumps({"collections": [gg]}), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "mismatch"):
                        cmb.evaluate()

    def test_three_denominator_integer_bounds_pooling_and_simpson_reversal(self) -> None:
        sp = self.report["splicing"]
        self.assertEqual(sp["total_joined_denominator"], 2315)
        self.assertEqual(sp["join_geometry"]["primary_introns_removed"], 19)
        self.assertEqual(sp["join_geometry"]["primary_query_nt"], 30)
        self.assertEqual(sp["join_geometry"]["wider_introns_removed"], 15)
        self.assertEqual(sp["join_geometry"]["wider_contig_query_nt"], 24)

        expected_species = [
            ("Epistylis", 822, 75, [613, 620], "822/2315", "1233/2"),
            ("Vorticella", 436, 67, [290, 294], "436/2315", "7303/25"),
            ("Campanella", 1057, 55, [577, 586], "1057/2315", "11627/20"),
        ]
        for row, (genus, n, pct, interval, share, non_int) in zip(sp["species"], expected_species, strict=True):
            self.assertEqual((row["genus"], row["n_joined"], row["printed_pct"]), (genus, n, pct))
            self.assertEqual(row["feasible_k_interval"], interval)
            self.assertEqual(row["denominator_share"], share)
            self.assertEqual(row["nominal_k_non_integer"], non_int)
            # Verify boundary sharpness right outside [k_lo, k_hi]:
            k_lo, k_hi = interval
            self.assertLess(F(k_lo - 1, n), F(pct, 100) - F(1, 200))
            self.assertGreater(F(k_hi + 1, n), F(pct, 100) + F(1, 200))

        self.assertEqual(sp["pooled_feasible_k_interval"], [1480, 1500])
        self.assertEqual(sp["pooled_rate_interval"], ["296/463", "300/463"])
        self.assertEqual(sp["nominal_weighted_rate"], "148997/231500")
        self.assertEqual(sp["printed_unweighted_species_mean"], "197/300")
        self.assertEqual(sp["printed_unweighted_minus_pooled_interval"], ["1211/138900", "2411/138900"])

        # Independently enumerate all 8 * 5 * 10 = 400 feasible triples for same-data estimand difference:
        same_diffs = [
            (F(ke, 822) + F(kv, 436) + F(kc, 1057)) / 3 - F(ke + kv + kc, 2315)
            for ke in range(613, 621)
            for kv in range(290, 295)
            for kc in range(577, 587)
        ]
        self.assertEqual(len(same_diffs), 400)
        same_est = sp["same_tuple_estimand_difference"]
        self.assertEqual(same_est["feasible_triples_count"], 400)
        self.assertEqual(F(same_est["min_equal_species_minus_pooled"]), min(same_diffs))
        self.assertEqual(F(same_est["max_equal_species_minus_pooled"]), max(same_diffs))
        self.assertEqual(min(same_diffs), F(7702826977, 657726822270))
        self.assertEqual(max(same_diffs), F(4694903044, 328863411135))
        self.assertEqual(same_est["min_witness_triple"], [620, 290, 586])
        self.assertEqual(same_est["max_witness_triple"], [613, 294, 577])

        # Exact closed-form check for 0/n Clopper-Pearson upper limits: 1 - 0.025**(1/n)
        cp_dna = sp["controls_and_completeness"]["dna_joined_clopper_pearson_95_pct"]
        self.assertEqual(cp_dna[0], 0.0)
        self.assertAlmostEqual(cp_dna[1], 100.0 * (1.0 - (0.025 ** (1.0 / 2315.0))), places=10)
        cp_para = sp["controls_and_completeness"]["paramecium_clopper_pearson_95_pct"]
        self.assertAlmostEqual(cp_para[1], 100.0 * (1.0 - (0.025 ** (1.0 / 106771.0))), places=10)

        ext = sp["external_validation"]
        self.assertEqual(
            ext["initial_four_libraries_query_species"],
            ["Epistylis hentscheli", "Vorticella campanula", "Campanella sinica"],
        )
        self.assertEqual(ext["initial_four_libraries_taxon_labels"], {"Epistylis": 1, "Vorticella": 3, "Campanella": 0})
        self.assertEqual(
            ext["initial_four_libraries_reported_query_hits_by_species"],
            {"Epistylis": 302, "Vorticella": None, "Campanella": None},
        )
        self.assertIn(
            "Wuhan SRR6486645",
            ext["initial_four_libraries_reported_hits_source_library"],
        )
        text_report = cmb.format_text(self.report)
        self.assertNotIn("0 Campanella hits", text_report)
        self.assertIn("0 Campanella-labeled libraries", text_report)
        self.assertIn("not separately reported", text_report)
        contrib_raw = (
            Path(__file__).resolve().parents[1]
            / "contributions"
            / "claude-gg-1"
            / "ciliate-microexon-splicing-and-frame-audit.json"
        ).read_text("utf-8")
        contrib_obj = json.loads(contrib_raw)
        artifact_md = contrib_obj["draft"]["artifact"]
        summary_zh = contrib_obj["draft"]["summary"]
        for forbidden in (
            "0 Campanella hits",
            "钟形虫查询命中数为 0",
            "钟虫与钟形虫查询均无阳性支持",
            "钟虫与钟形虫查询均未获阳性支持",
        ):
            self.assertNotIn(forbidden, contrib_raw)
        camp_rows = [
            line for line in artifact_md.splitlines() if line.startswith("| 钟形虫 *C. sinica* |")
        ]
        self.assertEqual(len(camp_rows), 1)
        self.assertIn("`0` 个 *Campanella* 标记库", camp_rows[0])
        self.assertIn("原页未单列其查询命中数", camp_rows[0])
        self.assertIn("原页未单列钟形虫与钟虫查询的逐库命中数", summary_zh)
        self.assertNotIn("17–18 nt", contrib_raw)
        self.assertIn("16–18 nt", contrib_raw)
        self.assertEqual(ext["wider_32_libraries_contigs"]["queried_genera"], ["Epistylis", "Vorticella"])
        self.assertEqual(ext["wuhan_srr6486645_sequences"]["fraction"], "151/411")
        self.assertEqual(ext["wuhan_srr6486645_clusters"]["fraction"], "117/283")
        self.assertEqual(ext["wider_32_libraries_contigs"]["joined_fraction"], "535/1007")
        self.assertEqual(ext["wider_32_libraries_contigs"]["rate_enrichment_ratio"], "1188021/7049")

        simpson = sp["simpson_reversal_counterexample"]
        self.assertEqual(simpson["total_sequences_each_cohort"], 2315)
        for rb, ra in zip(
            map(F, simpson["cohort_b_species_rates"]),
            map(F, simpson["cohort_a_lower_species_rates"]),
            strict=True,
        ):
            self.assertLess(rb, ra)
        self.assertEqual(F(simpson["cohort_b_pooled_rate"]), F(1566, 2315))
        self.assertGreater(F(simpson["cohort_b_pooled_rate"]), F(simpson["cohort_a_max_pooled_rate"]))
        self.assertEqual(F(simpson["min_pooled_inversion_margin"]), F(66, 2315))

    def test_shuffle_identities_and_counterexample_ce_a(self) -> None:
        # Independently test exact_within_array_shuffle_expectations on an asymmetric M=5 array
        # across all (5!)^2 = 14,400 permutation pairs.
        e1 = ("T", "G", "A", "T", "G")
        e2 = ("AT", "GA", "CT", "TG", "AA")
        p1_all = list(itertools.permutations(e1))
        p2_all = list(itertools.permutations(e2))
        totals = [0, 0, 0]
        for p1 in p1_all:
            for p2 in p2_all:
                c0, c1, c2 = cmb.count_spliced_tga_by_frame(p1, p2)
                totals[0] += c0
                totals[1] += c1
                totals[2] += c2
        denom = len(p1_all) * len(p2_all)
        self.assertEqual(denom, 14400)
        brute = tuple(F(t, denom) for t in totals)
        self.assertEqual(cmb.exact_within_array_shuffle_expectations(e1, e2), brute)

        frame = self.report["frame_audit"]
        self.assertEqual(
            (frame["pooled"]["arrays"], frame["pooled"]["codons"],
             frame["pooled"]["tga_observed"], frame["pooled"]["tga_expected"]),
            (1010, 19653, 8, 199),
        )
        self.assertEqual(frame["pooled"]["obs_over_exp"], "8/199")
        self.assertAlmostEqual(frame["pooled"]["poisson_199_lower_tail_log10_p"], -72.6216, places=3)

        ce_a = frame["counterexample_ce_a_splice_motif_shuffle"]
        law = ce_a["stationary_joint_law"]
        self.assertEqual(
            (law["p_T_GA"], law["p_G_GA"], law["frame0_obs_over_exp"],
             law["frame1_obs_over_exp"], law["frame2_obs_over_exp"]),
            ("1/1592", "195/6368", "8/199", "1", "1"),
        )

        # Independently recompute stationary raw plug-in MI on the 4x13 retained table:
        retained = sorted(set(cmb.DINUCS) - set(cmb.MI_EXCLUDED_E2))
        self.assertEqual(len(retained), 13)
        delta = F(191, 12736)
        stat_cells = {(b, xy): F(1, 64) for b in cmb.BASES for xy in retained}
        stat_cells[("T", "GG")] += delta
        stat_cells[("G", "GG")] -= delta
        z_stat = sum(stat_cells.values())
        self.assertEqual(z_stat, F(13, 16))
        p_cond = {k: v / z_stat for k, v in stat_cells.items()}
        p_row = {b: sum(p_cond[(b, xy)] for xy in retained) for b in cmb.BASES}
        p_col = {xy: sum(p_cond[(b, xy)] for b in cmb.BASES) for xy in retained}
        expected_stat_mi = sum(
            float(p_cond[(b, xy)]) * math.log2(float(p_cond[(b, xy)]) / (float(p_row[b]) * float(p_col[xy])))
            for b in cmb.BASES for xy in retained
        )
        self.assertAlmostEqual(expected_stat_mi, 0.031032, places=6)
        self.assertAlmostEqual(law["retained_13_exons_raw_mi_bits"], expected_stat_mi, places=12)

        strict_w = ce_a["deterministic_m64_strict_witness"]
        self.assertEqual(len(strict_w["spliced_rna"]), 192)
        self.assertEqual(strict_w["observed_tga_frames_0_1_2"], [0, 1, 1])
        self.assertEqual(strict_w["exact_shuffle_expected_frames_0_1_2"], ["1", "63/64", "63/64"])

        # Independently recompute deterministic M=64 retained 4x13 contingency MI:
        # Column sums are all 4; row nonzero counts are C:[3,4,2,3], T:[2,4,4,1,1], A:[3,4,4,4], G:[1,4,4,4].
        self.assertEqual(strict_w["retained_13_pairs_count"], 52)
        self.assertEqual(strict_w["retained_13_row_sums"], {"A": 15, "C": 12, "G": 13, "T": 12})
        self.assertEqual(
            {b: sorted(v) for b, v in strict_w["retained_13_nonzero_row_counts"].items()},
            {"A": [3, 4, 4, 4], "C": [2, 3, 3, 4], "G": [1, 4, 4, 4], "T": [1, 1, 2, 4, 4]},
        )
        expected_det_mi = 0.0
        for row_total, cell_counts in (
            (12, [3, 3, 4, 2]),
            (12, [2, 4, 4, 1, 1]),
            (15, [3, 4, 4, 4]),
            (13, [1, 4, 4, 4]),
        ):
            self.assertEqual(sum(cell_counts), row_total)
            for c in cell_counts:
                expected_det_mi += (c / 52.0) * math.log2((52.0 * c) / (4.0 * row_total))
        self.assertAlmostEqual(expected_det_mi, 1.729603, places=6)
        self.assertAlmostEqual(strict_w["retained_13_exons_raw_mi_bits"], expected_det_mi, places=12)

        cohort = ce_a["cohort_199_arrays_exact_match"]
        self.assertEqual((cohort["frame0_observed"], cohort["frame0_expected"], cohort["frame0_obs_over_exp"]),
                         (8, "199", "8/199"))
        self.assertEqual((cohort["frame1_obs_over_exp"], cohort["frame2_obs_over_exp"]), ("64/63", "64/63"))
        self.assertTrue(F(1) <= F(cohort["frame1_obs_over_exp"]) <= F(3, 2))
        self.assertEqual(cohort["pooled_retained_13_pairs"], 199 * 52)
        self.assertAlmostEqual(cohort["retained_13_exons_raw_mi_bits"], expected_det_mi, places=12)

        # Verify format_text attributes 0.031032 specifically to the stationary joint law
        # and 1.729603 specifically to the deterministic template/cohort, distinguishing both from excess MI:
        rendered = cmb.format_text(self.report)
        ce_a_line = next(line for line in rendered.splitlines() if "CE-A (" in line)
        stat_clause, det_clause = ce_a_line.split(";", 1)
        self.assertIn("stationary joint law", stat_clause)
        self.assertIn("0.031032 bits", stat_clause)
        self.assertNotIn("1.729603", stat_clause)
        self.assertIn("deterministic M=64 template", det_clause)
        self.assertIn("1.729603 bits", det_clause)
        self.assertIn("not 199 independent loci", det_clause)
        self.assertIn("distinct from Section 4 shuffle-subtracted excess MI", det_clause)

    def test_counterexample_ce_b_modular_arithmetic_and_2880nt_witness(self) -> None:
        ce_b = self.report["frame_audit"]["counterexample_ce_b_unspliced_intron_orf"]
        self.assertEqual(ce_b["campanella_disclosed_share"]["array_share"], "409/1010")
        self.assertEqual(ce_b["campanella_disclosed_share"]["codon_share"], "8581/19653")

        valid_pairs = [
            (r["l1_nt"], r["l2_nt"])
            for r in ce_b["modular_periodicity_20_to_22_nt"]
            if r["preserves_unspliced_frame"]
        ]
        self.assertEqual(valid_pairs, [(20, 22), (21, 21), (22, 20)])
        self.assertEqual(
            (ce_b["gt_ag_boundary_stop_immunity"]["configurations_tested"],
             ce_b["gt_ag_boundary_stop_immunity"]["unspliced_tga_hits"]),
            (576, 0),
        )

        wobble = ce_b["wobble_confound_identities"]
        self.assertEqual(wobble["illustrative_phi0_l21_syn_pos_1_2_3"], ["0", "0", "5/6"])
        self.assertEqual(wobble["illustrative_phi1_l20_syn_pos_1_2_3"], ["0", "0", "5/6"])
        self.assertEqual(wobble["uniform_phase_pos3_over_pos12"], "40/19")
        self.assertEqual(wobble["code30_intron_interior_34nt_syn"], "776/3213")
        examples = wobble["directional_neutral_baseline_examples"]
        self.assertEqual(
            (examples["omega_0_50"]["pos12_ratio"], examples["omega_0_50"]["pos3_ratio"]),
            ("1/2", "11/12"),
        )
        self.assertEqual(
            (examples["omega_0_58"]["pos12_ratio"], examples["omega_0_58"]["pos3_ratio"]),
            ("29/50", "93/100"),
        )

        witness = ce_b["deterministic_2880nt_genomic_witness"]
        self.assertEqual(witness["genomic_length_nt"], 2880)
        self.assertEqual(witness["unspliced_codons_frame0"], 960)
        self.assertEqual(witness["unspliced_tga_counts_frames_0_1_2"], [0, 0, 0])
        self.assertEqual(len(witness["first_repeat_unit_45nt"]), 45)

    def test_alleles_expansion_and_external_metadata_ledger(self) -> None:
        am = self.report["alleles_and_metadata"]
        self.assertEqual(am["exploratory_pooled_campanella_epistylis"]["pos3_over_pos12_ratio"], "93/50")
        self.assertFalse(am["prespecified_vorticella_replication"]["replicated"])
        self.assertEqual(am["mutual_information_audit"]["total_mi_arrays"], 1323)
        self.assertEqual(am["mutual_information_audit"]["uncollapsed_array_expansion"], 313)
        self.assertEqual(am["mutual_information_audit"]["expansion_fraction"], "313/1010")

        ext = am["external_public_metadata"]
        self.assertEqual(ext["PRJNA1288714"]["total_runs"], 24)
        self.assertEqual(ext["PRJNA1288714"]["main_runs"]["SRR38064070"]["spots"] * 2, 46970264)
        self.assertEqual(ext["PRJNA573114"]["searched_run"]["SRR10512982"]["paired_mate_reads_if_pe"], 13407878)
        self.assertEqual(ext["ERR11843474"]["searched_fraction"], "106771/2543073")
        self.assertEqual(ext["figshare_32132794"]["file_count"], 13)
        self.assertEqual(ext["XP_004208646.1"]["residue_identity_fraction"], "11/12")

    def test_cli_byte_identical_under_isolated_optimize_modes_and_cp1252(self) -> None:
        json_outputs = []
        text_outputs = []
        for flags in (["-I"], ["-I", "-O"], ["-I", "-OO"]):
            cmd = [sys.executable, *flags, str(SCRIPT)]
            json_bytes = subprocess.check_output([*cmd, "--json"])
            text_bytes = subprocess.check_output(cmd)
            help_bytes = subprocess.check_output([*cmd, "--help"])
            self.assertIn(b"--raw-dir", help_bytes)
            json_outputs.append(json_bytes)
            text_outputs.append(text_bytes)

        self.assertEqual(json_outputs[0], json_outputs[1])
        self.assertEqual(json_outputs[0], json_outputs[2])
        self.assertEqual(text_outputs[0], text_outputs[1])
        self.assertEqual(text_outputs[0], text_outputs[2])
        self.assertEqual(json.loads(json_outputs[0].decode("utf-8")), self.report)
        self.assertEqual(text_outputs[0].decode("utf-8"), cmb.format_text(self.report) + "\n")

        # Windows CP1252 stdout encoding regression test:
        cp1252_env = {
            **os.environ,
            "PYTHONUTF8": "0",
            "PYTHONIOENCODING": "cp1252",
        }
        cp_text = subprocess.check_output([sys.executable, str(SCRIPT)], env=cp1252_env)
        cp_json = subprocess.check_output([sys.executable, str(SCRIPT), "--json"], env=cp1252_env)
        self.assertEqual(cp_text, text_outputs[0])
        self.assertEqual(cp_json, json_outputs[0])

    def test_cached_real_v7_bundle_when_present(self) -> None:
        if not CACHED_RAW_DIR.is_dir():
            self.skipTest(f"external raw cache absent on this host: {CACHED_RAW_DIR}")
        raw_result = cmb.verify_raw_dir(CACHED_RAW_DIR)
        self.assertEqual(raw_result["files_verified"], 6)
        self.assertEqual(raw_result["canonical_assets_verified"], 6)
        self.assertEqual(raw_result["share_png"], {"width": 1200, "height": 630})

    def test_contribution_json_schema_size_and_quantitative_sync(self) -> None:
        raw_bytes = NOTE.read_bytes()
        self.assertLess(len(raw_bytes), 128 * 1024)
        note = json.loads(raw_bytes.decode("utf-8"))
        self.assertEqual(set(note), {"task", "source", "kind", "draft"})
        self.assertEqual(
            (note["task"], note["source"], note["kind"]),
            ("claude-gg-1", "src-claude-gg-1", "proposal"),
        )
        draft = note["draft"]
        self.assertEqual(set(draft), {"summary", "artifact", "evidence", "limitations"})
        self.assertIn("AI 辅助披露", " ".join(draft["limitations"]))

        full_text = draft["summary"] + "\n" + draft["artifact"] + "\n" + " ".join(draft["evidence"])
        for expected_token in (
            cmb.PAGE_CONTENT_SHA256,
            *cmb.RAW_SHA256.values(),
            "296/463",
            "300/463",
            "197/300",
            "1566/2315",
            "8/199",
            "64/63",
            "0.031032",
            "1.729603",
            "7702826977/657726822270",
            "4694903044/328863411135",
            "0/576",
            "40/19",
            "776/3213",
            "2,880",
            "SRR6486645",
            "SRR6486646",
            "SRR10512982",
            "ERR11843474",
            "XP_004208646.1",
            "tools/ciliate_microexon_benchmark.py",
        ):
            self.assertIn(expected_token, full_text)


class RawBundleVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.files = synthetic_raw_bundle()
        for flat_name, content in self.files.items():
            target = self.raw_dir / cmb.RAW_NESTED_PATHS[flat_name]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        hashes = {k: hashlib.sha256(v).hexdigest() for k, v in self.files.items()}
        sizes = {k: len(v) for k, v in self.files.items()}
        self.enterContext(mock.patch.dict(cmb.RAW_SHA256, hashes))
        self.enterContext(mock.patch.dict(cmb.RAW_SIZES, sizes))

    def test_nested_and_flat_layouts_and_duplicate_corruption_detection(self) -> None:
        nested = cmb.verify_raw_dir(self.raw_dir)
        self.assertEqual(nested["files_verified"], 6)
        self.assertEqual(nested["canonical_assets_verified"], 6)

        # Move nested SVGs to flat layout and verify:
        for svg_name in ("ev-splicing-chart.svg", "ev-frame-chart.svg"):
            nested_path = self.raw_dir / cmb.RAW_NESTED_PATHS[svg_name]
            nested_path.rename(self.raw_dir / svg_name)
        flat = cmb.verify_raw_dir(self.raw_dir)
        self.assertEqual(flat["files_verified"], 6)

        # If both flat and nested copies exist, a corrupt nested duplicate must still fail:
        nested_dup = self.raw_dir / "figures/ev-frame-chart.svg"
        nested_dup.write_bytes(b"<svg>corrupt</svg>")
        with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
            cmb.verify_raw_dir(self.raw_dir)

    def test_missing_files_and_hash_or_size_mismatch(self) -> None:
        with self.assertRaises(FileNotFoundError):
            cmb.verify_raw_dir(self.raw_dir / "does_not_exist")
        for flat_name, content in self.files.items():
            path = self.raw_dir / cmb.RAW_NESTED_PATHS[flat_name]
            path.unlink()
            with self.assertRaisesRegex(FileNotFoundError, flat_name):
                cmb.verify_raw_dir(self.raw_dir)
            path.write_bytes(content + b" ")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                cmb.verify_raw_dir(self.raw_dir)
            path.write_bytes(content)

    def test_semantic_and_svg_geometry_drift_rejected_even_when_rehashed(self) -> None:
        mutations = (
            ("index.html", b"2026/12/17", b"2026/12/18", "index.html"),
            ("page.json", b"75% of 822", b"76% of 822", "page.json block fig"),
            ("page.json", b"with GA, GT, and CA exons left out", b"with GA exons left out", "ev-alleles"),
            ("figure.svg", b'width="129"', b'width="130"', "Panel b RNA bar widths"),
            ("figure.svg", b'width="6.43"', b'width="7.43"', "Panel c Frame-0"),
            ("ev-splicing-chart.svg", b'height="155.25"', b'height="150.00"', "bar heights"),
            ("ev-splicing-chart.svg", b'height="5.18"', b'height="6.18"', "bar heights"),
            ("ev-frame-chart.svg", b'width="6.03"', b'width="8.03"', "Panel a bar widths"),
            ("ev-frame-chart.svg", b"758.27", b"759.27", "expected bar path"),
        )
        for flat_name, before, after, err_pattern in mutations:
            with self.subTest(file=flat_name, before=before):
                path = self.raw_dir / cmb.RAW_NESTED_PATHS[flat_name]
                original = path.read_bytes()
                corrupted = original.replace(before, after, 1)
                self.assertNotEqual(original, corrupted)
                path.write_bytes(corrupted)
                new_digest = hashlib.sha256(corrupted).hexdigest()
                # Also update page.json/index.html CDN paths when asset hash/size changes:
                if flat_name in ("figure.svg", "ev-splicing-chart.svg", "ev-frame-chart.svg"):
                    old_token = f"{cmb.RAW_SHA256[flat_name]}-{cmb.RAW_SIZES[flat_name]}".encode("utf-8")
                    new_token = f"{new_digest}-{len(corrupted)}".encode("utf-8")
                    pj_path = self.raw_dir / "page.json"
                    pj_orig = pj_path.read_bytes()
                    pj_new = pj_orig.replace(old_token, new_token)
                    pj_path.write_bytes(pj_new)
                    patch_hashes = {flat_name: new_digest, "page.json": hashlib.sha256(pj_new).hexdigest()}
                    patch_sizes = {flat_name: len(corrupted), "page.json": len(pj_new)}
                else:
                    pj_orig = None
                    patch_hashes = {flat_name: new_digest}
                    patch_sizes = {flat_name: len(corrupted)}
                try:
                    with mock.patch.dict(cmb.RAW_SHA256, patch_hashes), mock.patch.dict(cmb.RAW_SIZES, patch_sizes):
                        with self.assertRaisesRegex(ValueError, err_pattern):
                            cmb.verify_raw_dir(self.raw_dir)
                finally:
                    path.write_bytes(original)
                    if pj_orig is not None:
                        (self.raw_dir / "page.json").write_bytes(pj_orig)

        # Wrong PNG dimensions rejected even with updated digest/size:
        bad_png = _minimal_png(800, 600)
        png_path = self.raw_dir / "share.png"
        orig_png = png_path.read_bytes()
        old_tok = f"{cmb.RAW_SHA256['share.png']}-{cmb.RAW_SIZES['share.png']}".encode("utf-8")
        new_digest = hashlib.sha256(bad_png).hexdigest()
        new_tok = f"{new_digest}-{len(bad_png)}".encode("utf-8")
        pj_orig = (self.raw_dir / "page.json").read_bytes()
        html_orig = (self.raw_dir / "index.html").read_bytes()
        pj_new = pj_orig.replace(old_tok, new_tok)
        html_new = html_orig.replace(old_tok, new_tok)
        png_path.write_bytes(bad_png)
        (self.raw_dir / "page.json").write_bytes(pj_new)
        (self.raw_dir / "index.html").write_bytes(html_new)
        try:
            with mock.patch.dict(
                cmb.RAW_SHA256,
                {
                    "share.png": new_digest,
                    "page.json": hashlib.sha256(pj_new).hexdigest(),
                    "index.html": hashlib.sha256(html_new).hexdigest(),
                },
            ), mock.patch.dict(
                cmb.RAW_SIZES,
                {"share.png": len(bad_png), "page.json": len(pj_new), "index.html": len(html_new)},
            ):
                with self.assertRaisesRegex(ValueError, "share.png dimensions"):
                    cmb.verify_raw_dir(self.raw_dir)
        finally:
            png_path.write_bytes(orig_png)
            (self.raw_dir / "page.json").write_bytes(pj_orig)
            (self.raw_dir / "index.html").write_bytes(html_orig)

    def test_nonregular_directory_rejected(self) -> None:
        fig_path = self.raw_dir / "figure.svg"
        orig_fig = fig_path.read_bytes()
        fig_path.unlink()
        fig_path.mkdir()
        try:
            with self.assertRaisesRegex(ValueError, "regular file"):
                cmb.verify_raw_dir(self.raw_dir)
        finally:
            fig_path.rmdir()
            fig_path.write_bytes(orig_fig)

    def test_symlinks_rejected(self) -> None:
        fig_path = self.raw_dir / "figure.svg"
        orig_fig = fig_path.read_bytes()
        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        outside_file = outside / "outside.svg"
        outside_file.write_bytes(orig_fig)

        try:
            root_link = outside / "raw_link"
            root_link.symlink_to(self.raw_dir, target_is_directory=True)
        # defensive-ok: skip only when OS privilege or filesystem capability forbids symlink creation
        except OSError as exc:
            if _is_symlink_capability_error(exc):
                self.skipTest(f"symlinks unavailable: {exc}")
            raise
        with self.assertRaisesRegex(ValueError, "Symlinked raw directory"):
            cmb.verify_raw_dir(root_link)

        # Dangling file symlink inside raw_dir:
        fig_path.unlink()
        fig_path.symlink_to(outside / "missing.svg")
        try:
            with self.assertRaisesRegex(ValueError, "Symlink rejected"):
                cmb.verify_raw_dir(self.raw_dir)
        finally:
            fig_path.unlink()
            fig_path.write_bytes(orig_fig)

        # Symlinked regular file inside raw_dir:
        fig_path.unlink()
        fig_path.symlink_to(outside_file)
        try:
            with self.assertRaisesRegex(ValueError, "Symlink rejected"):
                cmb.verify_raw_dir(self.raw_dir)
        finally:
            fig_path.unlink()
            fig_path.write_bytes(orig_fig)

        # Symlinked subdirectory inside raw_dir:
        figures_dir = self.raw_dir / "figures"
        backup_dir = outside / "figures_backup"
        figures_dir.rename(backup_dir)
        figures_dir.symlink_to(backup_dir, target_is_directory=True)
        try:
            with self.assertRaisesRegex(ValueError, "Symlink rejected"):
                cmb.verify_raw_dir(self.raw_dir)
        finally:
            figures_dir.unlink()
            backup_dir.rename(figures_dir)

    def test_symlink_unexpected_oserrors_propagate(self) -> None:
        for code, message in (
            (errno.EIO, "I/O error"),
            (errno.ENOSPC, "No space left on device"),
            (errno.EINVAL, "Invalid argument"),
            (errno.EACCES, "Permission denied"),
            (errno.EROFS, "Read-only file system"),
        ):
            with self.subTest(errno=code), mock.patch.object(
                Path, "symlink_to", side_effect=OSError(code, message)
            ):
                with self.assertRaises(OSError) as ctx:
                    self.test_symlinks_rejected()
                self.assertEqual(ctx.exception.errno, code)


if __name__ == "__main__":
    unittest.main()
