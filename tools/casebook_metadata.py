"""Citable edition and a separate Croissant view containing only solver inputs."""
import json

if __package__:
    from . import casebook as cb
    from .croissant_jsonl import CONTEXT, field, record_set, resource
else:
    import casebook as cb
    from croissant_jsonl import CONTEXT, field, record_set, resource

# This commit publishes the curated JSONL files. cb.REV pins the earlier
# submission tree for the human reviewer. The two are not interchangeable.
EDITION = "a8588d6ace3670e6d8b74677a0f1fce1e3d57eb6"
RELEASE = cb.REPO + "/releases/tag/casebook-01"
FILES = "https://raw.githubusercontent.com/Ephemeral6/OpenSciLang/" + EDITION + "/casebook/"
TITLE = "OpenSciLang Research Casebook 01"
AUTHOR = "OpenSciLang contributors"
PUBLISHED = "2026-12-19"
CITATION = f"{AUTHOR} (2026). {TITLE}. {RELEASE}"
LANGS = {"en": "English", "zh": "Chinese"}


def edition(url, description, zh):
    """Search metadata for the full collection, including the review index."""
    return {
        "@context": "https://schema.org", "@type": "Dataset", "@id": RELEASE + "#dataset",
        "identifier": RELEASE, "sameAs": RELEASE, "url": url,
        "name": "OpenSciLang 科学复核案例库第一辑" if zh else TITLE,
        "description": description, "version": "01", "datePublished": PUBLISHED,
        "inLanguage": ["en", "zh-CN"],
        "creator": {"@type": "Organization", "name": AUTHOR, "url": cb.REPO},
        "isBasedOn": cb.REPO + "/tree/" + cb.REV + "/contributions",
        "keywords": ["scientific reproducibility", "research papers", "AI agents", "independent review"],
        "distribution": [
            {"@type": "DataDownload", "name": label, "encodingFormat": "application/jsonl",
             "contentUrl": FILES + file + ".jsonl"}
            for file, label in (("sources-en", "English prompts"), ("sources-zh", "中文题面"),
                                ("records", "Submission index · 投稿索引"))
        ],
    }


def inputs():
    """No report paths, questions, kinds, author handles or retrieval targets for answers."""
    files, groups = [], []
    for lang, language in LANGS.items():
        name = "sources-" + lang
        files.append(resource(cb.BOOK / (name + ".jsonl"), FILES))
        groups.append(record_set(name, f"79 independent audit prompts in {language}.", [
            field(name, "id", "Text", "Source identifier shared across both languages."),
            field(name, "input", "Text", "Citation, source URL and instructions to give the solver."),
        ]))
    return {
        "@context": CONTEXT, "@type": "sc:Dataset", "@id": RELEASE + "#prompts",
        "name": TITLE + " (prompts only)", "url": cb.SITE + "casebook.html",
        "version": "01", "datePublished": PUBLISHED, "inLanguage": ["en", "zh-CN"],
        "conformsTo": "http://mlcommons.org/croissant/1.0",
        "creator": {"@type": "sc:Organization", "name": AUTHOR, "url": cb.REPO},
        "citeAs": CITATION,
        "description": (
            "Two parallel collections of prompts for independent scientific audits, one in English "
            "and one in Chinese. Both refer to the same 79 sources. Give only the input text to a "
            "solver with access to the source. These public examples support replication and teaching. "
            "They cannot measure generalization to unseen problems. Original sources retain their own terms."
        ),
        "distribution": files, "recordSet": groups,
    }


def outputs():
    yield "casebook/croissant.json", json.dumps(inputs(), indent=2) + "\n"
    yield "casebook/casebook-01.bib", (
        "@misc{openscilang_casebook_01,\n"
        f"  author = {{{{{AUTHOR}}}}},\n"
        f"  title = {{{{{TITLE}}}}},\n"
        f"  year = {{{PUBLISHED[:4]}}},\n"
        f"  url = {{{RELEASE}}},\n"
        f"  note = {{Dataset, edition 01. Data revision {EDITION}}}\n"
        "}\n"
    )
