"""Shared Croissant 1.0 fields and checksums for JSON Lines files."""
from hashlib import sha256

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


def resource(path, base):
    # Use the exact bytes served by Pages, including the final newline.
    payload = path.read_bytes()
    return {
        "@type": "cr:FileObject", "@id": path.name, "name": path.name,
        "contentUrl": base + path.name,
        "encodingFormat": "application/jsonlines",
        "contentSize": f"{len(payload)} B", "sha256": sha256(payload).hexdigest(),
    }


def field(group, column, dtype, description, part=None, *, references=None):
    # JSON Lines readers expose top-level keys as columns. Nested answer
    # objects need a JSONPath transform after their column is selected.
    source = {"fileObject": {"@id": group + ".jsonl"}, "extract": {"column": column}}
    name = column
    if part:
        name += "_" + part
        source["transform"] = {"jsonPath": "$." + part}
    item = {"@type": "cr:Field", "@id": group + "/" + name, "name": name,
            "description": description, "dataType": "sc:" + dtype, "source": source}
    if references:
        item["references"] = {"field": {"@id": references}}
    return item


def record_set(name, description, fields):
    return {"@type": "cr:RecordSet", "@id": name, "name": name, "description": description,
            "key": {"@id": name + "/id"}, "field": fields}
