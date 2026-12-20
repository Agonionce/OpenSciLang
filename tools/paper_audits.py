"""Build the nine-paper directory and both task files from the unhinted prompts."""
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://ephemeral6.github.io/OpenSciLang/"
DIRECTORY = "prompts/discovery"
# Subject labels belong to the reader's interface, never to an agent's input.
PAPERS = [
    ("Acoustic waves", "声波传播", "One-Way Wave Equation Derived from Impedance Theorem"),
    ("Planet transits", "行星凌星",
     "On the Unique Solution of Planet and Star Parameters from an Extrasolar Planet Transit Light Curve"),
    ("Neutrino timing", "中微子计时", "Measurement of the neutrino velocity with the OPERA detector in the CNGS beam"),
    ("Binary pulsars", "脉冲双星", "Relativistic Measurements from Timing the Binary Pulsar PSR B1913+16"),
    ("Rain and soil", "降雨与土壤",
     "Identification of soil-cooling rains in southern France from soil temperature and soil moisture observations"),
    ("Porous media", "多孔介质", "Exact Solutions for Gravity-Segregated Flows in Porous Media"),
    ("Tidal mixing", "潮汐混合",
     "Tidal Mixing Signatures in the Hong Kong Coastal Waters from Satellite-Derived Sea Surface Temperature"),
    ("Fibre optics", "光纤传感",
     "Helicity Enhanced Torsion Sensor Based on Liquid Filled Twisted Photonic Crystal Fibers"),
    ("Atmospheric aerosols", "大气气溶胶",
     "Nocturnal aerosol optical depth measurements with modified sky radiometer POM-02 using the moon as a light source"),
]


def papers():
    for i, (en, zh, title) in enumerate(PAPERS, 1):
        number = f"{i:02}"
        prompt = {lang: (ROOT / DIRECTORY / f"{number}-{lang}.txt").read_text(encoding="utf-8")
                  for lang in ("en", "zh")}
        citation, url = prompt["en"].splitlines()[2:4]
        if prompt["zh"].splitlines()[2:4] != [citation, url] or urlsplit(url).scheme != "https":
            raise ValueError(f"Check the source and edition for paper {number}")
        yield {"number":number, "id":"discovery" if i == 1 else f"discovery-{i}",
               "label":{"en":en, "zh":zh}, "title":title, "citation":citation,
               "source":url, "prompt":prompt}


def outputs():
    entries = list(papers())
    references = "plugins/openscilang/skills/paper-referee/references"
    for lang in ("en", "zh"):
        for p in entries:
            yield f'{references}/{p["number"]}-{lang}.txt', p["prompt"][lang]
        rows = ({"id":p["id"], "input":p["prompt"][lang]} for p in entries)
        yield f"{DIRECTORY}/tasks-{lang}.jsonl", "".join(
            json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)


def render(html):
    entries = []
    tasks = {}
    for p in papers():
        n, label = p["number"], p["label"]
        text = "./" + DIRECTORY + "/" + n
        tasks[n] = p["prompt"]
        entries.append(
            f'        <li id="paper-{n}" data-audit="{n}">\n'
            f'          <a class="pick-paper" href="#paper-{n}"><span class="number">{n}</span>'
            f'<span data-zh="{escape(label["zh"])}">{escape(label["en"])}</span></a>\n'
            f'          <div class="bibliography"><a class="paper-link" href="{escape(p["source"])}" '
            f'target="_blank" rel="noopener">{escape(p["title"])} ↗</a>'
            f'<span class="citation">{escape(p["citation"])}</span></div>\n'
            f'          <div class="audit-links"><a class="raw" data-paper-run href="{text}-en.txt" '
            f'data-zh-href="{text}-zh.txt" target="_blank" rel="noopener" '
            f'aria-label="Plain text prompt {n}" data-zh-aria-label="纯文本题面 {n}">TXT</a>'
            f'<a class="review-link" href="./research.html#{p["id"]}" data-zh="评审 →">Review →</a></div>\n'
            '        </li>')
    blocks = {
        "paper-list":"\n" + "\n".join(entries) + "\n        ",
        "plain-tasks":'<script id="plain-tasks" type="application/json">' +
                      json.dumps(tasks, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") +
                      "</script>"
    }
    for key, block in blocks.items():
        begin = f"<!-- {key}:start -->"
        start = html.index(begin) + len(begin)
        html = html[:start] + block + html[html.index(f"<!-- {key}:end -->", start):]
    return html
