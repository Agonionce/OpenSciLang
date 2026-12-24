"""Source parity, exact statistics and offline verification for AstroAgents."""
from __future__ import annotations

import csv
import errno
from fractions import Fraction
import hashlib
from io import StringIO
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import astroagents_benchmark as ab


def registry_collection() -> dict:
    data = json.loads((ROOT / "conjectures.json").read_text(encoding="utf-8"))
    return next(c for c in data["collections"] if c["id"] == "astroagents")


class AstroAgentsBenchmarkTests(unittest.TestCase):
    def test_registry_batches_sources_and_verbatim_statements(self) -> None:
        collection = registry_collection()
        self.assertEqual(collection["status"], "rated")
        records = ab.evaluate()["hypotheses"]
        catalog_ids = []
        for batch in ("pilot", "batch2"):
            path = ROOT / "docs" / f"physics-chemistry-{batch}.csv"
            with path.open(encoding="utf-8-sig", newline="") as stream:
                catalog_ids.extend(
                    r["候选编号"] for r in csv.DictReader(stream) if r["候选编号"].startswith("astroagents-")
                )
        self.assertEqual([r["task_id"] for r in records], catalog_ids)
        self.assertEqual([r["status"] for r in records], ["rated"] * 3 + ["input"] * 5)
        self.assertEqual([r["table2_row"] for r in records], [4, 3, 1, None, None, None, None, None])
        self.assertEqual([r["peak_ids"] for r in records], [
            [36, 42], [2, 7, 8], [43, 44], [7], [2, 8], [1, 2, 8], [7], [1, 2],
        ])
        for row, entry, line in zip(records, collection["entries"], [15, 20, 50, 35, 5, 30, 30, 5], strict=True):
            model, iteration, word = entry["key"].split("-")
            self.assertEqual(row["task_id"], f"astroagents-{entry['key']}")
            self.assertEqual((row["model"], row["iteration"], row["label"]),
                             (model, int(iteration), "H_final_" + word))
            self.assertEqual((row["id_line"], row["statement_line"]), (line, line + 1))
            self.assertIn(f"/{ab.UPSTREAM_COMMIT}/{row['path']}", entry["evidence"][0]["url"])
            if row["status"] == "input":
                self.assertEqual(entry["status"], "input")
                self.assertTrue(entry["evidence"][0]["url"].endswith(f"#L{line}"))
            else:
                self.assertIn(f"p. 8 · Table 2 · #{row['table2_row']}", entry["locator"])
        # LF-joined UTF-8 statement values in registry order from the pinned JSON files.
        digest = hashlib.sha256("\n".join(r["statement"] for r in records).encode()).hexdigest()
        self.assertEqual(digest, "9808c4dcc46eef81bbbf5441ca0d5b3b4906edc8fb2106b37b5c577f6f04e582")

    def test_live_registry_drift_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "conjectures.json"
            for change in ("order", "status", "source"):
                collection = registry_collection()
                entries = collection["entries"]
                if change == "order":
                    entries.reverse()
                elif change == "status":
                    entries[-1]["status"] = "rated"
                else:
                    entries[0]["evidence"][0]["url"] += "#L1"
                path.write_text(json.dumps({"collections": [collection]}), encoding="utf-8")
                with self.subTest(change=change), mock.patch.object(ab, "REGISTRY", path):
                    with self.assertRaises(ValueError):
                        ab.evaluate()

    def test_inventory_counts_and_appendix_offset(self) -> None:
        data = ab.inventory()
        self.assertEqual(ab.RAW_SHA256["prompt.txt"], "9fea0f1ab6a4a7a2f7f990d3581387896cf45924ec7ca55e4ef3a818cd9cdc4c")
        self.assertEqual(ab.PDF_SHA256, "488672d699d5a56811e7e95b06bf3f5a6b8308b1fb5ff4080c9c0cb3d2e08943")
        self.assertEqual(data["iterations_0_to_9"], {
            "claude": [5, 5, 5, 5, 5, 4, 4, 5, 5, 5], "gemini": [11, 14, 12, 10, 7, 13, 10, 7, 8, 9],
        })
        self.assertEqual(data["records"], {"claude": 48, "gemini": 101})
        self.assertEqual(data["records"], data["results_tex_L4"])
        self.assertEqual(len(data["appendix_claude"]), 10)
        for i, table in enumerate(data["appendix_claude"]):
            self.assertEqual((table["table"], table["iteration"], table["file_iteration"]), (f"S{i + 2}", i + 1, i))
            self.assertEqual(table["count"], data["iterations_0_to_9"]["claude"][i])
        self.assertEqual((data["total"], data["distinct_statements"]), (149, 145))
        batch = data["batch2"]
        self.assertEqual((batch["remaining"], batch["distinct_minus_pilot"]), (142, 142))
        self.assertEqual(sum(batch[k] for k in ("recommended", "compare_together", "controls", "deferred")), 142)

    def test_table1_variances_and_exact_rounding_intervals(self) -> None:
        table = ab.table1_audit()
        for model, mu, population, sample, printed, alternative in (
            ("claude", Fraction(79, 12), Fraction(5461, 1800), Fraction(5461, 1500), "1.74", "1.91"),
            ("gemini", Fraction(3403, 600), Fraction(5969, 14400), Fraction(5969, 12000), "0.64", "0.71"),
        ):
            row = table[model]
            self.assertEqual(row["n"], 6)
            self.assertEqual(Fraction(row["mean"]), mu)
            self.assertEqual(Fraction(row["sum"]), 6 * mu)
            self.assertTrue(row["mean_matches"] and row["ddof_0_matches"])
            self.assertFalse(row["ddof_1_matches"])
            self.assertEqual(row["reported_overall"][1], printed)
            for kind, variance, rounded in (("population", population, printed), ("sample", sample, alternative)):
                self.assertEqual(Fraction(row[f"{kind}_variance"]), variance)
                self.assertEqual(row[f"{kind}_sd"], math.sqrt(variance))
                self.assertLess((Fraction(rounded) - Fraction(1, 200)) ** 2, variance)
                self.assertLess(variance, (Fraction(rounded) + Fraction(1, 200)) ** 2)
        self.assertEqual(table["claude"]["duplicates"], [{
            "pair": ["7.60", "1.91"],
            "criteria": ["Consistency with the literature", "Scope & Generalizability", "Predictive Power"],
        }])

    def test_hypothesis_level_sd_constraints(self) -> None:
        level = ab.table1_audit()["hypothesis_level"]
        bound = Fraction(24, 101) * (Fraction("7.5") - Fraction("5.675")) ** 2
        self.assertEqual(bound, Fraction(15987, 20200))
        self.assertEqual(Fraction(level["gemini_variance_lower_bound"]), bound)
        self.assertGreater(bound, Fraction("0.645") ** 2)
        self.assertTrue(level["gemini_reported_sd_impossible"])
        a, b = level["claude_synthetic_examples"]
        for witness in (a, b):
            self.assertTrue(witness["matches_six_marginals"])
            self.assertEqual((witness["n"], witness["plausible"], witness["novel"]), (48, 24, 0))
        self.assertEqual(a["mean"], b["mean"])
        self.assertEqual([round(w["sd"], 2) for w in (a, b)], [1.90, 1.74])

    def test_jensen_floor_and_rounded_endpoint(self) -> None:
        jensen = ab.table1_audit()["hypothesis_level"]["gemini_jensen"]
        self.assertEqual(jensen["group_sizes"], [24, 12, 65])
        self.assertEqual(jensen["plausible_only_minimum"], "20/3")
        self.assertEqual(jensen["positive_excess_minimum"], "557/10")
        self.assertEqual(jensen["variance_36_terms"], "110083/121200")
        # At equality in the relaxed problem, all remaining scores are identical.
        floor = [Fraction(15, 2)] * 24 + [Fraction(20, 3)] * 12
        rest = (101 * Fraction("5.675") - sum(floor)) / 65
        self.assertEqual(rest, Fraction(jensen["remaining_mean_ceiling"]))
        mu, variance = ab.moments(floor + [rest] * 65)
        self.assertEqual(mu, Fraction("5.675"))
        self.assertEqual(variance, Fraction(10878383, 7878000))
        self.assertEqual(variance, Fraction(jensen["variance_lower_bound"]))
        self.assertEqual(jensen["sd_lower_bound"], math.sqrt(variance))
        self.assertLess(Fraction("0.645")**2, variance)
        self.assertLess(Fraction("1.17509")**2, variance)
        self.assertLess(variance, Fraction("1.1751")**2)
        self.assertTrue(jensen["reported_sd_impossible"])
        floor[:3] = [Fraction(sum(ab.TABLE2[i]), 6) for i in (1, 2, 3)]
        _, stronger = ab.moments(floor + [(101 * mu - sum(floor)) / 65] * 65)
        self.assertEqual(stronger, Fraction(12378323, 7878000))
        self.assertEqual(stronger, Fraction(jensen["variance_lower_bound_if_table2_rows_1_to_3_exact"]))

    def test_integer_sums_and_two_rater_clarity_witness(self) -> None:
        ratings = ab.rating_audit()
        c = ratings["claude_clarity"]
        self.assertEqual((c["n"], c["printed"], c["integer_sums"]), (48, ["7.20", "2.30"], []))
        lo, hi = map(Fraction, c["interval"])
        self.assertEqual((lo, hi), (Fraction("7.195"), Fraction("7.205")))
        self.assertEqual(c["adjacent_sums"], [345, 346])
        self.assertEqual(list(map(Fraction, c["adjacent_means"])), [Fraction(345, 48), Fraction(346, 48)])
        self.assertLess(Fraction(345, 48), lo)
        self.assertGreater(Fraction(346, 48), hi)
        witness = c["two_rater_witness"]
        scores = []
        for a, b, count in witness["rater_pairs_with_counts"]:
            self.assertIn(a, range(11))
            self.assertIn(b, range(11))
            scores.extend([Fraction(a + b, 2)] * count)
        self.assertEqual(len(scores), 48)
        mu = sum(scores) / 48
        variance = sum(x*x for x in scores) / 48 - mu**2
        self.assertEqual((mu, variance), (Fraction(691, 96), Fraction(48839, 9216)))
        self.assertEqual((witness["mean"], witness["population_variance"]), (str(mu), str(variance)))
        self.assertLess(lo, mu)
        self.assertLess(mu, hi)
        self.assertLess(Fraction("2.295")**2, variance)
        self.assertLess(variance, Fraction("2.305")**2)
        self.assertTrue(witness["matches"])
        self.assertEqual(ratings["gemini_n"], 101)
        self.assertEqual(ratings["gemini_integer_sums"], [430, 625, 598, 585, 607, 592])
        for (printed, _), total in zip(ab.TABLE1["gemini"], ratings["gemini_integer_sums"], strict=True):
            self.assertEqual([total], [k for k in range(1011)
                                       if abs(Fraction(k, 101) - Fraction(printed)) <= Fraction(1, 200)])

    def test_abstract_conditional_denominators(self) -> None:
        abstract = ab.abstract_audit()
        self.assertEqual(abstract["headline_percent"], [36, 66])
        for model, counts, rates in (
            ("gemini", [101, 36, 24], ["36/101", "2/3"]),
            ("claude", [48, 24, 0], ["1/2", "0"]),
            ("pooled", [149, 60, 24], ["60/149", "2/5"]),
        ):
            row = abstract["rates"][model]
            self.assertEqual(row["counts"], counts)
            self.assertEqual([row["plausible"], row["novel_among_plausible"]], rates)
        self.assertEqual(abstract["rates"]["gemini"]["nearest_percent"], [36, 67])
        self.assertEqual(abstract["rates"]["gemini"]["truncated_percent"], [35, 66])
        self.assertEqual(abstract["rates"]["pooled"]["nearest_percent"], [40, 40])

    def test_exclusivity_distinguishes_mentions_and_exclusions(self) -> None:
        outputs = ab.evaluate()["outputs"]
        self.assertEqual({k: len(v) for k, v in outputs["peak_mentions"].items()},
                         {"36": 13, "42": 5, "43": 3, "44": 10})
        audit = outputs["exclusivity"]
        self.assertEqual(audit["unpublished_in_excerpt"], [36, 42, 43, 44])
        claims = audit["claims"]
        for key, ids, samples, lines in (
            ("claude-3-three", [36], ["Orgueil", "Jbilet Winselwan"], [15, 17]),
            ("gemini-3-ten", [44], ["Orgueil", "LEW 85311"], [50, 52]),
            ("gemini-5-six", [36, 44], ["Orgueil", "LEW 85311"], [30, 32]),
            ("gemini-5-thirteen", [36, 44], ["Orgueil", "Jbilet Winselwan"], [65, 67]),
            ("gemini-7-seven", [36, 44], ["Orgueil", "LEW 85311"], [35, 37]),
            ("gemini-1-one", [36], ["ALH 83100", "LON 94101", "LEW 85311"], [5, 7]),
        ):
            row = claims[key]
            self.assertEqual((row["ids"], row["samples"], row["lines"]), (ids, samples, lines))
            self.assertEqual(row["exclusive"], key != "gemini-1-one")
            self.assertEqual(row["explicit_ids"], [] if key in ("gemini-1-one", "gemini-7-seven") else ids)
        self.assertIn("ID 42", claims["claude-3-three"]["companion"])
        self.assertIn("ID 43", claims["gemini-3-ten"]["companion"])
        edges = {(c["exclusive"], c["counterclaim"]): c for c in audit["conflicts"]}
        self.assertEqual(edges["claude-3-three", "gemini-5-six"]["outside"], ["LEW 85311"])
        self.assertEqual(edges["gemini-3-ten", "gemini-5-thirteen"]["outside"], ["Jbilet Winselwan"])
        self.assertIn(("gemini-7-seven", "gemini-5-thirteen"), edges)
        self.assertIn(("claude-3-three", "gemini-1-one"), edges)
        self.assertNotIn(("gemini-1-one", "claude-3-three"), edges)
        self.assertEqual([(k, c["ids"], c["outside"]) for k, c in edges.items() if c["same_file"]], [
            (("gemini-5-six", "gemini-5-thirteen"), [36, 44], ["Jbilet Winselwan"]),
            (("gemini-5-thirteen", "gemini-5-six"), [36, 44], ["LEW 85311"]),
        ])

    def test_toluene_census_by_field_and_model(self) -> None:
        census = ab.evaluate()["outputs"]["toluene"]
        for model, full, statement, difference in (
            ("gemini", (12, 6), (11, 5), "gemini-7-one"),
            ("claude", (1, 1), (0, 0), "claude-9-three"),
        ):
            row = census[model]
            for field, counts in (("full_record", full), ("statement", statement)):
                self.assertEqual((row[field]["total"], row[field]["with_orgueil"]), counts)
            self.assertEqual(row["datapoints_only"], [difference])
            self.assertEqual(set(row["full_record"]["orgueil_keys"]) - set(row["statement"]["orgueil_keys"]),
                             {difference})
        self.assertEqual(ab.prompt_audit()["peaks"][6]["terrestrial"], 0)

    def test_table2_all_rows_and_cutoffs(self) -> None:
        table = ab.table2_audit()
        self.assertEqual((table["caption"], table["printed_rows"]), ("four hypotheses", 5))
        self.assertEqual((table["novelty_min"], table["non_novelty_mean_min"]), (5, 8))
        rows = table["rows"]
        self.assertEqual([r["scores"] for r in rows], [
            [7, 9, 9, 9, 9, 8], [7, 10, 10, 8, 8, 8], [7, 10, 10, 8, 8, 8],
            [4, 8, 8, 7, 8, 8], [3, 10, 10, 10, 10, 10],
        ])
        self.assertEqual([r["non_novelty_mean"] for r in rows], ["44/5", "44/5", "44/5", "39/5", "10"])
        self.assertEqual([r["novel"] for r in rows], [True, True, True, False, False])
        self.assertEqual([r["plausible"] for r in rows], [True, True, True, False, True])
        self.assertEqual(set(table["excluded"]), {"2", "5"})
        self.assertEqual(table["reported_counts"]["claude"], {"total": 48, "plausible": 24, "novel": 0})

    def test_original_sample_labels_and_peak_lists(self) -> None:
        self.assertEqual([r["name"] for r in ab.SAMPLES.values()], [
            "Murchison", "Orgueil", "ALH 83100", "LON 94101", "LEW 85331", "EET 96029", "Aguas Zarcas",
            "Jbilet Winselwan", "Lignite Soil", "Green River Shale soil", "Antarctica Soil", "Atacama Desert",
            "Rio Tinto Soil", "Jarosite Soil", "Murchison Soil", "Utah soil", "GSFC soil", "Iceland soil",
        ])
        for label, lines in (
            ("LEW 85311", [56, 57, 58, 62, 63]), ("Utah soil Soil", [58, 59]), ("GSFC soil Soil", [59, 60, 64]),
        ):
            self.assertEqual([p["line"] for p in ab.PEAKS.values() if label in p["samples"]], lines)
        self.assertEqual([p["mz"] for p in ab.PEAKS.values()], [
            "102.0", "142.0", "355.0", "138.0", "116.0", "416.0", "92.0", "142.0", "149.0",
        ])
        self.assertEqual([[ab.SAMPLE_IDS[s] for s in p["samples"]] for p in ab.PEAKS.values()], [
            [2, 3, 4, 7, 1, 8, 5, 10, 9], [2, 3, 4, 1, 8, 5, 10], [18, 14, 11, 10, 9, 16, 15, 2, 1, 5],
            [18, 12, 16, 17], [18, 12, 17, 15], [18, 3, 4, 7, 8, 6], [3, 4, 1, 5], [2, 3, 1, 5], [13, 17, 15],
        ])
        self.assertNotIn("Orgueil", ab.PEAKS[7]["samples"])
        self.assertIn("Murchison Soil", ab.PEAKS[9]["samples"])
        audit = ab.prompt_audit()
        self.assertEqual(audit["toluene"]["claimed_but_unlisted"], ["Orgueil"])
        self.assertEqual(audit["gc_column_contaminants"], [3, 6])
        self.assertEqual(audit["likely_environmental"], [9])
        self.assertEqual(audit["murchison_soil_control_peaks"], [3, 5, 9])
        self.assertEqual(audit["murchison_meteorite_peaks"], [1, 2, 3, 7, 8])

    def test_neutral_masses_fragment_candidates_and_control_counts(self) -> None:
        masses = ab.mass_audit()
        prompt = ab.prompt_audit()
        self.assertEqual(prompt["figure1a"], {"page": 2, "id": 1, "compound": "Naphthalene", "mz": "128.17"})
        self.assertEqual([(m["id"], m["formula"], m["nominal"]) for m in prompt["conditional_nominal_masses"]],
                         [(36, "C14H14", 182), (42, "C14H10", 178), (43, "C12H10", 154), (44, "C13H8O", 180)])
        self.assertEqual(ab.neutral_mass("C13H8O"), ab.neutral_mass("C13H8O1"))
        self.assertEqual([
            (m["peak_id"], m["formula"], m["nominal"], m["neutral_monoisotopic_u"], m["nominal_minus_mz"])
            for m in masses
        ], [
            (1, "C10H8", 128, "128.06260025784", "26.0"),
            (2, "C11H10", 142, "142.07825032230", "0.0"),
            (5, "C12H18", 162, "162.14085058014", "46.0"),
            (7, "C7H8", 92, "92.06260025784", "0.0"),
            (8, "C11H10", 142, "142.07825032230", "0.0"),
            (9, "C12H14O4", 222, "222.08920892950", "73.0"),
        ])
        self.assertEqual([m["peak_id"] for m in masses if m["conditional"]], [9])
        self.assertIn("M/Z 128.17", masses[0]["interpretation"])
        self.assertEqual(masses[0]["nominal"] - ab.neutral_mass("C2H2")[0], Fraction(ab.PEAKS[1]["mz"]))
        self.assertEqual(ab.neutral_mass("C8H5O3")[0], Fraction(ab.PEAKS[9]["mz"]))
        self.assertLess(Fraction(ab.PEAKS[2]["rt1"][1]), Fraction(ab.PEAKS[8]["rt1"][0]))
        self.assertEqual([(p["meteorites"], p["terrestrial"]) for p in ab.prompt_audit()["peaks"]],
                         [(7, 2), (6, 1), (3, 7), (0, 4), (0, 4), (5, 1), (4, 0), (4, 0), (0, 3)])

    def test_toluene_equivalence_and_perturbed_loss_history(self) -> None:
        result = ab.equivalence_audit()["toluene"]
        self.assertTrue(result["equivalent"])
        self.assertEqual(result["observed"], [1, 0, 1, 1, 1, 0, 0, 0] + [0] * 10)
        loss, release = result["histories"]["loss"], result["histories"]["breakdown"]
        self.assertEqual((loss["initial_free"], release["initial_free"]), (1, 0))
        self.assertEqual(loss["lost"], [2, 6, 7, 8])
        self.assertEqual(release["released"], [1, 3, 4, 5])
        self.assertEqual(loss["binary"], result["observed"])
        self.assertEqual(release["binary"], result["observed"])
        # Keep Orgueil's initial pool. This must break equivalence in exactly one cell.
        altered = ab.toluene_forward(1, {6, 7, 8}, set())
        self.assertEqual([i for i, bit in enumerate(altered, 1) if bit != result["observed"][i-1]], [2])

    def test_distinct_aromatic_histories_reproduce_all_54_bits(self) -> None:
        result = ab.equivalence_audit()["aromatics"]
        self.assertTrue(result["equivalent"])
        self.assertEqual(result["peak_ids"], [1, 2, 8])
        listed = [{1, 2, 3, 4, 5, 7, 8, 9, 10}, {1, 2, 3, 4, 5, 8, 10}, {1, 2, 3, 5}]
        expected = [[int(i in group) for i in range(1, 19)] for group in listed]
        self.assertEqual(result["observed"], expected)
        histories = result["histories"]
        self.assertEqual({name: h["orgueil_2MN_over_1MN"] for name, h in histories.items()}, {
            "shared_synthesis": "1", "differential_preservation": "2",
            "orgueil_in_situ": "1/2", "orgueil_terrestrial": "3",
        })
        for h in histories.values():
            self.assertEqual(h["binary"], expected)
            self.assertEqual([[int(x > 0) for x in row] for row in h["amounts"]], expected)
            self.assertEqual(Fraction(h["amounts"][1][1], h["amounts"][2][1]), Fraction(h["orgueil_2MN_over_1MN"]))
        depleted = tuple(histories["orgueil_in_situ"]["stages"])
        neither = ab.aromatic_forward(depleted, "preservation", 0, 0)
        self.assertEqual([row[1] for row in neither], [0, 0, 0])
        for name in ("orgueil_in_situ", "orgueil_terrestrial"):
            self.assertTrue(all(row[1] > 0 for row in histories[name]["amounts"]))

    def test_published_artifact_matches_benchmark(self) -> None:
        task = "astroagents-claude-3-three"
        path = ROOT / "contributions" / task / "astroagents-8-hypotheses-unified-benchmark.json"
        self.assertLessEqual(path.stat().st_size, 128 * 1024)
        doc = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(set(doc), {"task", "source", "kind", "draft"})
        self.assertEqual((doc["task"], doc["source"], doc["kind"]), (task, f"src-{task}", "replication"))
        self.assertEqual(set(doc["draft"]), {"summary", "artifact", "evidence", "limitations"})
        artifact = doc["draft"]["artifact"]
        report = ab.evaluate()
        for h in report["hypotheses"]:
            self.assertIn(h["url"], artifact)
        for claim in report["outputs"]["exclusivity"]["claims"].values():
            lo, hi = claim["lines"]
            self.assertIn(f"{ab.BLOB}/{claim['path']}#L{lo}-L{hi}", artifact)
        level = report["table1"]["hypothesis_level"]
        clarity = report["table1"]["ratings"]["claude_clarity"]["two_rater_witness"]
        for value in (level["gemini_variance_lower_bound"], level["gemini_jensen"]["variance_lower_bound"],
                      clarity["mean"], clarity["population_variance"], "24/36 = 2/3", "60/149", "24/60",
                      report["prompt"]["figure1a"]["mz"], ab.CLAUDE_SOIL):
            self.assertIn(value, artifact)
        for model, row in report["outputs"]["toluene"].items():
            full, statement = row["full_record"], row["statement"]
            self.assertIn(f"| {model.title()} | {full['total']} | {full['with_orgueil']} | "
                          f"{statement['total']} | {statement['with_orgueil']} |", artifact)
        for name, digest in ab.RAW_SHA256.items():
            self.assertIn(f"{digest}  {name}", artifact)
        for digest in (ab.PDF_SHA256, ab.APPENDIX_PAIRS_SHA256):
            self.assertIn(digest, artifact)
        for m in ab.mass_audit():
            self.assertIn(m["neutral_monoisotopic_u"], artifact)
        for model in ab.MODELS:
            row = ab.criterion_summary(model)
            for kind in ("population", "sample"):
                self.assertIn(f"{row[kind + '_variance']} → {row[kind + '_sd']:.6f}", artifact)

    def test_isolated_optimized_cli(self) -> None:
        command = [sys.executable, "-I", "-O", str(ROOT / "tools" / "astroagents_benchmark.py")]
        report = ab.evaluate()
        structured = subprocess.check_output([*command, "--json"], encoding="utf-8")
        self.assertEqual(json.loads(structured), report)
        text = subprocess.check_output(command, encoding="utf-8")
        self.assertEqual(text.rstrip(), ab.format_text(report).rstrip())
        for phrase in ("H_final_thirteen", "gemini-7-one", "claude-9-three", "10878383/7878000",
                       "24/36 (66.67%)", "60/149 (40.27%)", "M/Z 128.17"):
            self.assertIn(phrase, text)

    def test_cp1252_legacy_stdout_and_stringio_main(self) -> None:
        script = str(ROOT / "tools" / "astroagents_benchmark.py")
        env = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"}
        for flags in ([], ["--json"]):
            normal = subprocess.check_output([sys.executable, "-I", script, *flags])
            legacy = subprocess.check_output([sys.executable, script, *flags], env=env)
            self.assertEqual(legacy, normal)
            self.assertTrue(legacy.decode("utf-8"))
        with mock.patch.object(sys, "stdout", StringIO()) as text_out:
            self.assertEqual(ab.main([]), 0)
        self.assertEqual(text_out.getvalue(), ab.format_text(ab.evaluate()) + "\n")


class RawVerificationTests(unittest.TestCase):
    def setUp(self) -> None:
        """Build a portable, byte-pinned synthetic bundle without bypassing digest checks."""
        self.raw = Path(self.enterContext(tempfile.TemporaryDirectory()))
        prompt = [""] * 55
        for n, row in ab.SAMPLE_ROWS.items():
            prompt[n - 1] = row
        (self.raw / "prompt.txt").write_bytes("\n".join([*prompt, *ab.PEAK_ROWS]).encode())
        registered = {h.key: h for h in ab.HYPOTHESES}
        repeats = {key: group[0] for group in ab.REPEATS for key in group}
        # Keep the evidence clauses, use minimal independent examples for
        # other records that contribute to the lexical indices.
        mentions = {
            "claude-0-five": "ID 44", "claude-1-four": "ID 36", "claude-4-four": "ID 36, ID 44",
            "claude-4-five": "ID 36, ID 42", "claude-5-three": "ID 42, ID 44", "claude-6-three": "ID 36",
            "claude-6-four": "ID 42, ID 44", "claude-7-four": "ID 36", "claude-8-five": "ID 36",
            "claude-9-five": "ID 42, ID 44", "gemini-0-four": "Biphenyl", "gemini-0-eight": "C13H8O",
            "gemini-5-twelve": "ID 43", "gemini-6-seven": "ID 36", "gemini-8-four": "ID 36",
            "claude-9-three": "Orgueil. ID 7 (toluene) more common in soil samples",
            "gemini-7-one": "toluene in a list including Orgueil",
        }
        statements = {
            "gemini-1-seven": "Toluene Orgueil", "gemini-1-thirteen": "toluene Orgueil",
            "gemini-2-nine": "toluene", "gemini-3-seven": "Toluene", "gemini-4-one": "Toluene Orgueil",
            "gemini-5-eight": "toluene", "gemini-6-eight": "Toluene", "gemini-8-two": "TOLUENE Orgueil",
        }
        claude_pairs = []
        for model, counts in ab.ITERATION_COUNTS.items():
            (self.raw / ab.DIRECTORIES[model]).mkdir()
            for i, count in enumerate(counts):
                rows = []
                for word in ab.ORDINALS[:count]:
                    key = f"{model}-{i}-{word}"
                    if key in registered:
                        statement, points = registered[key].statement, registered[key].key_datapoints
                    elif key in ab.CLAIM_TEXT:
                        statement, points = ab.CLAIM_TEXT[key]
                    else:
                        statement = repeats[key] if key in repeats else key
                        if key in statements:
                            statement += " " + statements[key]
                        points = mentions[key] if key in mentions else f"points {key}"
                    rows.append({"id": f"H_final_{word}", "statement": statement, "key_datapoints": points})
                    if model == "claude":
                        claude_pairs.append([statement, points])
                body = json.dumps({"hypothesis": rows}, indent=4, ensure_ascii=False)
                (self.raw / ab.iteration_path(model, i)).write_bytes(f"```json\n{body}\n```\n".encode())
        checksums = {
            name: hashlib.sha256((self.raw / name).read_bytes()).hexdigest() for name in ab.REQUIRED_RAW_FILES
        }
        self.enterContext(mock.patch.dict(ab.RAW_SHA256, checksums))
        pairs = json.dumps(claude_pairs, ensure_ascii=False).encode()
        self.enterContext(mock.patch.object(ab, "APPENDIX_PAIRS_SHA256", hashlib.sha256(pairs).hexdigest()))

    def test_repo_paths_and_both_flat_layouts(self) -> None:
        result = ab.verify_raw_dir(self.raw)
        self.assertEqual(len(result["files"]), 21)
        self.assertEqual((result["records_checked"], result["distinct_statements"]), (149, 145))
        self.assertEqual((result["hypotheses_checked"], result["claude_appendix_pairs_checked"]), (8, 48))
        self.assertEqual((result["samples_checked"], result["peaks_checked"]), (18, 9))
        self.assertEqual(result["outputs"], ab.evaluate()["outputs"])
        with mock.patch.object(sys, "stdout", StringIO()) as output:
            self.assertEqual(ab.main(["--json", "--raw-dir", str(self.raw)]), 0)
        self.assertEqual(json.loads(output.getvalue())["raw_verification"], result)
        for name in ab.REQUIRED_RAW_FILES:
            if "/" in name:
                (self.raw / name).rename(self.raw / name.replace("/", "__"))
        self.assertEqual(ab.verify_raw_dir(self.raw), result)
        for name in ab.REQUIRED_RAW_FILES:
            flat = name.replace("/", "__")
            (self.raw / flat).rename(self.raw / f"__{flat}")
        self.assertEqual(ab.verify_raw_dir(self.raw), result)
        for name in ab.REQUIRED_RAW_FILES:
            flat = name.replace("/", "__")
            (self.raw / f"__{flat}").rename(self.raw / f"{ab.UPSTREAM_COMMIT}__{flat}")
        self.assertEqual(ab.verify_raw_dir(self.raw), result)

    def test_missing_crlf_and_tampered_inputs(self) -> None:
        with self.assertRaisesRegex(FileNotFoundError, "Raw directory does not exist"):
            ab.verify_raw_dir(self.raw / "missing_dir")
        for name in ("prompt.txt", ab.iteration_path("gemini", 9)):
            path = self.raw / name
            data = path.read_bytes()
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                ab.verify_raw_dir(self.raw)
            for bad in (data.replace(b"\n", b"\r\n"), data + b" "):
                path.write_bytes(bad)
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    ab.verify_raw_dir(self.raw)
            path.write_bytes(data)

    def test_optional_pdf_names_checked_even_when_both_present(self) -> None:
        pdf = b"synthetic PDF"
        digest = hashlib.sha256(pdf).hexdigest()
        with mock.patch.object(ab, "PDF_SHA256", digest):
            for name in ("paper.pdf", "2503.23170v1.pdf"):
                path = self.raw / name
                path.write_bytes(pdf + b"!")
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    ab.verify_raw_dir(self.raw)
                path.write_bytes(pdf)
                self.assertEqual(ab.verify_raw_dir(self.raw)["files"][name], digest)

    def test_rehashed_invalid_content_fails_semantic_checks(self) -> None:
        gemini = ab.iteration_path("gemini", 1)
        for name, before, after, error in (
            ("prompt.txt", "85331", "85311", "sample catalog"),
            ("prompt.txt", " (AZ)", "", "sample catalog"),
            ("prompt.txt", "4785.952", "4785.953", "peak table"),
            (gemini, "detection of toluene", "detection of benzene", "locator or text"),
            (gemini, '"id": "H_final_four"', '\n            "id": "H_final_four"', "locator or text"),
            (gemini, "H_final_fourteen", "H_final_one", "ID sequence"),
            (ab.iteration_path("gemini", 1), "ALH 83100, LON 94101", "ALH 83100, Orgueil", "Exclusivity"),
            (ab.iteration_path("gemini", 5), "only in Orgueil", "also in Orgueil", "Exclusivity"),
            (ab.iteration_path("gemini", 5), "ID 44, C13H8O", "ID 45, C13H8O", "Exclusivity"),
            (ab.iteration_path("gemini", 5), "in only Orgueil", "in Orgueil", "Exclusivity"),
            (ab.iteration_path("gemini", 7), "but not in the other", "also in the other", "Exclusivity"),
            (ab.iteration_path("gemini", 7), "gemini-7-one", "Toluene gemini-7-one", "Toluene census"),
            (ab.iteration_path("gemini", 7), "including Orgueil", "including Murchison", "Toluene census"),
            (ab.iteration_path("gemini", 9), "points gemini-9-nine", "toluene", "Toluene census"),
            (ab.iteration_path("gemini", 9), "points gemini-9-nine", "ID 42", "Peak mention"),
            (ab.iteration_path("claude", 9), "more common", "less common", "soil claim"),
            (ab.iteration_path("claude", 0), "points claude-0-one", "other points", "appendix.tex"),
        ):
            path = self.raw / name
            original = path.read_bytes()
            altered = original.replace(before.encode(), after.encode(), 1)
            self.assertNotEqual(original, altered)
            path.write_bytes(altered)
            changed_digest = {name: hashlib.sha256(altered).hexdigest()}
            with self.subTest(name=name, before=before), mock.patch.dict(ab.RAW_SHA256, changed_digest):
                with self.assertRaisesRegex(ValueError, error):
                    ab.verify_raw_dir(self.raw)
            path.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "Invalid JSON fences"):
            ab._iteration_rows("empty.txt", "", 1)

    def test_symlinks_and_nonregular_files_rejected(self) -> None:
        pdf_dir = self.raw / "paper.pdf"
        pdf_dir.mkdir()
        with self.assertRaisesRegex(ValueError, "regular PDF"):
            ab.verify_raw_dir(self.raw)
        pdf_dir.rmdir()

        outside = Path(self.enterContext(tempfile.TemporaryDirectory()))
        outside_prompt = outside / "outside_prompt.txt"
        outside_prompt.write_bytes((self.raw / "prompt.txt").read_bytes())
        raw_link = outside / "raw_link"
        raw_link.symlink_to(self.raw, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "Symlinked raw directory"):
            ab.verify_raw_dir(raw_link)

        dangling_pdf = self.raw / "paper.pdf"
        dangling_pdf.symlink_to(outside / "missing.pdf")
        with self.assertRaisesRegex(ValueError, "Symlink rejected"):
            ab.verify_raw_dir(self.raw)
        dangling_pdf.unlink()

        prompt_path = self.raw / "prompt.txt"
        original_prompt = prompt_path.read_bytes()
        prompt_path.unlink()
        prompt_path.symlink_to(outside_prompt)
        with self.assertRaisesRegex(ValueError, "Symlink rejected"):
            ab.verify_raw_dir(self.raw)
        prompt_path.unlink()
        prompt_path.write_bytes(original_prompt)

    def test_symlink_unexpected_oserrors_propagate(self) -> None:
        for code, message in ((errno.EIO, "I/O error"), (errno.ENOSPC, "No space left on device")):
            with self.subTest(errno=code), mock.patch.object(
                Path, "symlink_to", side_effect=OSError(code, message)
            ):
                with self.assertRaises(OSError) as ctx:
                    self.test_symlinks_and_nonregular_files_rejected()
                self.assertEqual(ctx.exception.errno, code)


if __name__ == "__main__":
    unittest.main()
