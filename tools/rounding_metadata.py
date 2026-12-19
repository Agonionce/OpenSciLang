"""Build Croissant 1.0 metadata for the two downloadable study record sets."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "rounding"
SITE = "https://ephemeral6.github.io/OpenSciLang/"
REPO = "https://github.com/Ephemeral6/OpenSciLang"
PAGE = SITE + "rounding.html"
TITLE = "Rounded classification reports and compatible confusion matrices"
# Standard context shared by Croissant 1.0 readers and embedded JSON-LD.
CONTEXT = {
    "@language": "en", "@vocab": "https://schema.org/",
    "sc": "https://schema.org/", "cr": "http://mlcommons.org/croissant/",
    "dct": "http://purl.org/dc/terms/", "conformsTo": "dct:conformsTo",
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "rai": "http://mlcommons.org/croissant/RAI/",
    "data": {"@id": "cr:data", "@type": "@json"},
    "examples": {"@id": "cr:examples", "@type": "@json"},
    **{name: "cr:" + name for name in (
        "citeAs", "column", "extract", "field", "fileObject", "jsonPath",
        "key", "recordSet", "references", "source", "transform", "repeated", "subField",
        "isLiveDataset", "path", "includes", "fileSet", "format", "parentField",
        "equivalentProperty", "md5", "fileProperty", "replace", "samplingRate", "separator", "regex",
    )},
}


def resource(name):
    path = DATA / (name + ".jsonl")
    # Use the exact bytes served by Pages, including the final newline.
    payload = path.read_bytes()
    return {
        "@type": "cr:FileObject", "@id": path.name, "name": path.name,
        "contentUrl": SITE + "rounding/" + path.name,
        "encodingFormat": "application/jsonlines",
        "contentSize": f"{len(payload)} B", "sha256": sha256(payload).hexdigest(),
    }


def field(group, column, dtype, description, part=None):
    # JSON Lines readers expose top-level keys as columns. Nested answer
    # objects need a JSONPath transform after their column is selected.
    source = {"fileObject": {"@id": group + ".jsonl"}, "extract": {"column": column}}
    name = column
    if part:
        name += "_" + part
        source["transform"] = {"jsonPath": "$." + part}
    item = {"@type": "cr:Field", "@id": group + "/" + name, "name": name,
            "description": description, "dataType": "sc:" + dtype, "source": source}
    if group == "answers" and column == "id":
        item["references"] = {"field": {"@id": "reports/id"}}
    return item


def record_set(name, description, fields):
    return {"@type": "cr:RecordSet", "@id": name, "name": name, "description": description,
            "key": {"@id": name + "/id"}, "field": fields}


def metadata():
    reports = [
        field("reports", "id", "Text", "Unique report ID shared with the answer key."),
        field("reports", "classes", "Integer", "Two classes of eight or three classes of four."),
        field("reports", "digits", "Integer", "Decimal places printed for each score."),
        field("reports", "report", "Text", "Complete report with precision, recall, F1, support, "
              "accuracy, macro averages and weighted averages. Preserve trailing zeros."),
    ]
    answers = [field("answers", "id", "Text", "ID of the corresponding report.")]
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
        "distribution": [resource(name) for name in ("reports", "answers")],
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
