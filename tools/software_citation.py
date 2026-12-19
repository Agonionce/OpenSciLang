"""Publish consistent software citations for the most recent tagged Python release."""
import json
from datetime import date

# Record the public release, never the moving HEAD or an unreleased package version.
VERSION = "0.5.0"
PUBLISHED = date(2026, 12, 19)  # GitHub published_at, UTC
COMMIT = "17f483142c5c88b2f1117991376bae5c96a39cbc"
NAME = "OpenSciLang"
AUTHOR = "OpenSciLang contributors"
REPO = "https://github.com/Ephemeral6/OpenSciLang"
SITE = "https://ephemeral6.github.io/OpenSciLang/"
RELEASE = f"{REPO}/releases/tag/v{VERSION}"
SOURCE = f"{REPO}/tree/{COMMIT}"
DESCRIPTION = ("Reconstruct possible confusion matrices from rounded classification reports, "
               "test mathematical counterexamples and audit claims in research papers. "
               "Includes a Python library, an offline command line tool and bilingual browser experiments.")
KEYWORDS = ["open science", "reproducible research", "scientific computing",
            "classification metrics", "counterexamples", "AI agents"]


def codemeta():
    return {
        "@context": "https://w3id.org/codemeta/4.0",
        "@type": "SoftwareSourceCode",
        "@id": RELEASE,
        "name": NAME,
        "author": [{"@type": "Organization", "name": AUTHOR, "url": REPO}],
        "version": VERSION,
        "datePublished": PUBLISHED.isoformat(),
        "description": DESCRIPTION,
        "keywords": KEYWORDS,
        "license": "https://spdx.org/licenses/Apache-2.0",
        "identifier": SOURCE,
        "codeRepository": REPO,
        "url": SITE,
        "downloadUrl": f"{REPO}/archive/{COMMIT}.zip",
        "releaseNotes": RELEASE,
        "readme": f"{REPO}/blob/{COMMIT}/README.md",
        "documentation": f"{REPO}/blob/{COMMIT}/docs/python.md",
        "issueTracker": REPO + "/issues",
        "programmingLanguage": ["Python", "JavaScript"],
        "runtimePlatform": ["Python 3.11+ for the library and CLI", "Web browser for the experiments"],
    }


def outputs():
    yield "codemeta.json", json.dumps(codemeta(), indent=2) + "\n"
    yield "CITATION.cff", f"""cff-version: 1.2.0
message: "Cite this software release if you used it. For other versions or web experiments, cite the exact tag or commit you ran. Credit source papers and datasets separately."
type: software
title: "{NAME}"
authors:
  - name: "{AUTHOR}"
version: "{VERSION}"
date-released: "{PUBLISHED}"
commit: "{COMMIT}"
license: Apache-2.0
repository-code: "{REPO}"
repository-artifact: "{RELEASE}"
url: "{SITE}"
abstract: "{DESCRIPTION}"
keywords:
""" + "".join(f"  - {keyword}\n" for keyword in KEYWORDS)
    yield "citation/openscilang.bib", (
        "@software{openscilang_" + VERSION.replace(".", "_") + ",\n"
        f"  author = {{{{{AUTHOR}}}}},\n"
        f"  title = {{{{{NAME}}}}},\n"
        f"  version = {{{VERSION}}},\n"
        f"  year = {{{PUBLISHED.year}}},\n"
        f"  date = {{{PUBLISHED}}},\n"
        f"  url = {{{RELEASE}}},\n"
        f"  note = {{Source revision {COMMIT}}}\n"
        "}\n"
    )
    yield "citation/openscilang.ris", f"""TY  - COMP
TI  - {NAME}
AU  - {AUTHOR}
PY  - {PUBLISHED.year}
DA  - {PUBLISHED:%Y/%m/%d}
ET  - {VERSION}
UR  - {RELEASE}
N1  - Source revision {COMMIT}
ER  -
"""


def citation_line():
    return (f'{AUTHOR} ({PUBLISHED.year}). <i>{NAME}</i> ({VERSION}). '
            f'<a href="{RELEASE}">{RELEASE}</a>')
