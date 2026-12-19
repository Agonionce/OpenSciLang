"""Build Croissant 1.0 metadata for the two downloadable study record sets."""
import argparse
import json
from pathlib import Path

if __package__:
    from .croissant_jsonl import CONTEXT, field, record_set, resource
else:
    from croissant_jsonl import CONTEXT, field, record_set, resource

DATA = Path(__file__).resolve().parents[1] / "rounding"
SITE = "https://ephemeral6.github.io/OpenSciLang/"
REPO = "https://github.com/Ephemeral6/OpenSciLang"
PAGE = SITE + "rounding.html"
TITLE = "Rounded classification reports and compatible confusion matrices"


def metadata():
    reports = [
        field("reports", "id", "Text", "Unique report ID shared with the answer key."),
        field("reports", "classes", "Integer", "Two classes of eight or three classes of four."),
        field("reports", "digits", "Integer", "Decimal places printed for each score."),
        field("reports", "report", "Text", "Complete report with precision, recall, F1, support, "
              "accuracy, macro averages and weighted averages. Preserve trailing zeros."),
    ]
    answers = [field("answers", "id", "Text", "ID of the corresponding report.", references="reports/id")]
    for rule, condition in (("half_even", "rounding midpoint ties to even"),
                            ("both_ties", "allowing either direction at each midpoint")):
        for part, label in (("count", "Number of compatible matrices"),
                            ("min_errors", "Smallest total number of mistakes"),
                            ("max_errors", "Largest total number of mistakes")):
            answers.append(field("answers", rule, "Integer", f"{label} when {condition}.", part))
    return {
        "@context": CONTEXT, "@type": "sc:Dataset", "@id": PAGE + "#dataset",
        "name": TITLE, "url": PAGE, "version": "1.0.0", "datePublished": "2026-12-19",
        "conformsTo": "http://mlcommons.org/croissant/1.0",
        "creator": {"@type": "sc:Organization", "name": "OpenSciLang contributors", "url": REPO},
        "license": "https://spdx.org/licenses/Apache-2.0.html",
        "citeAs": f"OpenSciLang contributors (2026). {TITLE}. Version 1.0.0. {PAGE}",
        "inLanguage": "en",
        "keywords": ["classification report", "confusion matrix", "rounding", "model evaluation"],
        "description": (
            "5,978 distinct synthetic classification reports and exact answer keys from all "
            "81 binary and 3,375 three-class confusion matrices with eight and four examples "
            "per class respectively. Each table contributes one report at each of 0, 1, 2 "
            "and 4 decimal places. Exact scores use zero precision for an empty predicted class. "
            "Reports round ties to even. The keys also count tables allowing either midpoint "
            "choice independently. Frequencies describe this finite design only."
        ),
        "distribution": [resource(DATA / (name + ".jsonl"), SITE + "rounding/")
                         for name in ("reports", "answers")],
        "recordSet": [
            record_set("reports", "One row per distinct printed report at each precision.", reports),
            record_set("answers", "Exact counts and attainable error bounds by report ID.", answers),
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify metadata without writing")
    args = parser.parse_args()
    content = json.dumps(metadata(), indent=2) + "\n"
    path = DATA / "croissant.json"
    if args.check:
        if not path.is_file() or path.read_text(encoding="utf-8") != content:
            raise SystemExit("Run python tools/rounding_metadata.py to update rounding/croissant.json")
    else:
        path.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
