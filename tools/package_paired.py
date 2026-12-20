"""Build two portable viewers and a separate prompts-only JSONL for Paired 01."""
import argparse
import base64
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "evals" / "paired"


def read(path):
    return path.read_text(encoding="utf-8")


def viewer(zh):
    """Embed data, never interpreted as script, from the public run only."""
    page = read(ROOT / ("zh/replay.html" if zh else "replay.html"))
    section = page[page.index('<section id="pair"'):page.index('<section id="run"')]
    css = read(ROOT / "web/shared/site.css") + "\n" + read(ROOT / "web/research/replay.css")
    script = read(ROOT / "web/research/paired.js")
    if "</script" in script.lower() or "</style" in css.lower():
        raise ValueError("Unexpected HTML closing tag")
    files = {}
    for name in ["prompts.jsonl", "qwen.jsonl", "phi.jsonl", "phi-followup.jsonl", "qwen-followup.jsonl"]:
        data = base64.b64encode((STUDY / name).read_bytes()).decode("ascii")
        files[name] = "data:application/octet-stream;base64," + data
    language, link, label = ("zh-CN", "English.html", "English") if zh else ("en", "中文.html", "中文")
    return f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenSciLang · Paired 01</title><style>{css}</style></head>
<body><main class="wrap">
<header class="masthead"><strong>OpenSciLang</strong><a href="{link}">{label}</a></header>
{section}</main>
<script>
window.OSL = {{t:(en,zh)=>{"zh" if zh else "en"}}};
window.pairedArchive = {json.dumps(files)};
{script}
if (!location.hash) document.querySelector('[data-case="decay"]').click();
</script></body></html>"""


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    (out / "openscilang-paired-prompts.jsonl").write_bytes((STUDY / "prompts.jsonl").read_bytes())
    files = {"English.html": viewer(False), "中文.html": viewer(True)}
    for name in ["README.md", "collect.py", "reproduce.py", "prompts.jsonl",
                 "protocol.md", "criteria.json", "SHA256SUMS", "solutions.md",
                 "qwen.jsonl", "phi.jsonl", "rose.json", "sage.json", "copy.jsonl", "sensitivity.md",
                 "FOLLOWUP", "qwen-followup.jsonl", "phi-followup.jsonl", "followup-review.json"]:
        files["evals/paired/" + name] = read(STUDY / name)
    for model in ("qwen", "phi"):
        for mode in ("cpu", "vulkan", "2threads", "alternate"):
            name = f"checks/{model}-{mode}.jsonl"
            files["evals/paired/" + name] = read(STUDY / name)
    for name in ("LICENSE", "tests/test_paired.py"):
        files[name] = read(ROOT / name)
    with ZipFile(out / "OpenSciLang-paired-01.zip", "w") as archive:
        for name, content in sorted(files.items()):
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, content.encode("utf-8"), compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
