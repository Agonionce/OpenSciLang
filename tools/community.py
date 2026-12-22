"""Render credited, versioned reading notes. The Casebook release stays frozen."""
import argparse
from collections import Counter
from html import escape
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
from urllib.parse import quote, urlsplit

if __package__:
    from .record_index import RECORD
else:
    from record_index import RECORD

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/Ephemeral6/OpenSciLang"
KINDS = {
    "replication": ("Replication", "复现"),
    "counterexample": ("Counterexample", "反例"),
    "negative-result": ("Negative result", "负结果"),
    "proposal": ("Proposal", "提案"),
}
GUIDE = ("submitted_by", "pr", "via", "en", "zh")

# A shared paper or PR number is not enough to credit a particular result.
# Pin each experiment to the exact record that inspired it. The labels describe
# what the site implements, including synthetic controls and narrower checks.
LABS = {
    "contributions/aerosol-4e244aca83a1/paired-aod.json": (
        "33d8bdcc3ccfc766ce516dc1d769b4aec797154cbf1566abb6717e3be04806f1",
        "./research.html#pairs/overlap",
        "Extension · Compare synthetic overlap and filtering", "延伸实验 · 用合成数据比较重叠与筛选"),
    "contributions/bns-disk-eq-3/pyoperon-periodicity-negativity-and-leakage-audit.json": (
        "58ea7f660a94eb8b1472704b60af838046c8e09f555d02fddb4a851d1e2639b9",
        "./bns-disk.html#lab/3/raw/all",
        "Count negative disk masses from equation (3)", "统计式（3）预测出负盘质量的次数"),
    "contributions/bns-disk-eq-11/bns-six-equation-benchmark.json": (
        "64e1ecdaf14b32a665bdb65973855545c3a0d97af37290b15bd5630b6d0aebbe",
        "./bns-disk.html#lab/11/raw/all",
        "Check the two scores for equation (11) in Table 1", "复算表 1 中式（11）的两项指标"),
    "contributions/crystal-d6e6b2ac8d87/crossed-settings.json": (
        "7513a2d2092284bb5c04c9572acb318d7dc4bf7094c2b52c2513e1414038fb40",
        "./research.html#sensor/254/4/3",
        "Compare two predictions for the missing corner", "对比未测角点的两种预测"),
    "contributions/crystal-fd821b106aaf/valley-tracking.json": (
        "84540641bfbc00b9952ac95b3a5dda37b9dfedb0096af13175758eb3047fea86",
        "./six-checks.html#frames",
        "Skip a frame in a synthetic spectrum", "在合成光谱中跳过一帧"),
    "contributions/elastic-88988747ee18/density-identifiability.json": (
        "d8f2aff4cb822730287d6ef4d7a8caab128cc37196bd43c9c26ca526daa36f12",
        "./rods.html",
        "Predict which rod is stiffer, then vary density", "先判断哪根杆更硬，再改变密度"),
    "contributions/exoplanet-c4f1b6670ac4/independent-metric-and-formula-audit.json": (
        "1b796389f6cd12d9f5fec4c60401e0b956b75b2fb6fd14659dbc7858910d94d9",
        "./metrics.html#one-sample",
        "Check the 146,999 cutoff under truncation", "复算直接截断时的 146,999 条上限"),
    "contributions/exoplanet-c7fec5f5751c/eccentric-amplitude.json": (
        "d53a786858aaa50331c205e11b64b3e0f58348605165d1c3a970accb4a87ca8f",
        "./orbit.html",
        "Extension · Fit a circular orbit to velocity data", "延伸实验 · 用速度观测拟合圆轨道"),
    "contributions/gravity-cc6d6bbef33f/livingston-transient.json": (
        "0870fa3578afda467e3fe980f08eb116d5a66c1fa70a94ffcc7c1616490f6d21",
        "./gw170817.html#L1/4/0",
        "Recalculate the Livingston ratio with a sin⁴ window", "用 sin⁴ 窗复算利文斯顿的比值"),
    "contributions/moisture-5081c4410865/dielectric-loss.json": (
        "6c865ae3ef9f83b19b5f1cff60d92cb7822059326a1229d91cedf56753426e78",
        "./six-checks.html#soil",
        "Compare reflectivity with and without loss", "比较有损和无损时的反射率"),
    "contributions/moisture-e6a32f623305/rain-temperature.json": (
        "4e2d34b78c8ee04d3b342632db1c89d571226c8a3f00d17bcf226e7759551a68",
        "./research.html#discovery-5",
        "Open the community check and vary soil depth", "展开社区复核，改变土层厚度"),
    "contributions/ocean-fffa0725e8b6/tidal-alias.json": (
        "8f96e66a3b844595c0e14f5d312dcc7f9f291c97fc79461317b6a3998c2b65ff",
        "./tides.html?h1=12&h2=2&twice=1#plan",
        "Compare sampling at noon and 02:00", "比较正午与凌晨两点的采样"),
    "contributions/porous-664d11b70093/moving-front.json": (
        "061aa1a173eb000c6668899ca87eebb3753b48ad13c0643a9ed02eaa4399ca13",
        "./research.html#discovery-6",
        "Open the community check and switch frames", "展开社区复核，切换参考系"),
    "contributions/quake-908bbf75e17e/polarization-axes.json": (
        "42840eb0a63398d936c8259992d80f7ee13206496f7d32f43568796e2152890a",
        "./six-checks.html#axes",
        "Check the two angle rules against 30°", "用两种夹角判据检验 30° 阈值"),
    "contributions/rain-3199a85b0a98/seasonal-contrast.json": (
        "dc3a1c2d52843a06f89334bb4201688cae614392c1e400cc1c86abda2bde5f8f",
        "./six-checks.html#season",
        "Change the season for the same 14 years", "固定 14 个年份，改变季节窗口"),
    "contributions/sea-516dfcf328d6/datum-shift.json": (
        "4044061407a01d6d50848ddc934d24467410b9452129018411b3bda2d71895d8",
        "./dublin.html",
        "Put both Dublin readings on the same datum", "把都柏林两年的潮位换到同一零点"),
    "contributions/storage-cb502398f253/latent-energy.json": (
        "2502f4c41c3d4bf52c6c36072b8228d4db50dfc0b84c33a90c76309ed7a66e12",
        "./one-degree.html#try=4500,0",
        "Check heating from 45 to 46 °C", "复算从 45 升到 46 °C 的吸热量"),
    "contributions/turbine-093d577e09a2/transverse-variance.json": (
        "231298d739f30040a7756552e76afb3d08417d7b789a67debd9f4fff1575e1a5",
        "./six-checks.html#energy",
        "Test the energy estimate under a reconstruction", "检验重建假设下的湍动能估计"),
    "contributions/turbine-87e8903aab2a/drag-slope.json": (
        "99751f68e6a5a38fbf3b79085be2600fa30671717fb7476d88e2c83622bca52d",
        "./six-checks.html#drag",
        "Change the shape of a synthetic drag curve", "改变合成阻力曲线的弯曲程度"),
}


def read():
    data = json.loads((ROOT / "community.json").read_bytes())
    if not re.fullmatch("[0-9a-f]{40}", data["revision"]):
        raise ValueError("Invalid community revision")
    for path, row in data["records"].items():
        if not RECORD.fullmatch(path):
            raise ValueError(path)
        if not re.fullmatch("[0-9a-f]{64}", row["sha256"]) or row["kind"] not in KINDS:
            raise ValueError(path)
        user = row["submitted_by"]
        if (user is None) != (row["pr"] is None) or (row["via"] and not user):
            raise ValueError(path)
        if user is not None and not re.fullmatch("[A-Za-z0-9-]+", user):
            raise ValueError(path)
        for n in (row["pr"], row["via"]):
            if n is not None and (type(n) is not int or n < 1):
                raise ValueError(path)
        url = urlsplit(row["url"])
        if url.scheme != "https" or not url.hostname or url.username or not row["title"].strip():
            raise ValueError(path)
        for lang in ("en", "zh"):
            if not row[lang].strip() or "\n" in row[lang]:
                raise ValueError(f"Missing or multiline {lang} guide in {path}")
    return data


def guide(records, path, content):
    """Never attach an older synopsis to a revised submission."""
    row = records.get(path)
    if row and row["sha256"] == hashlib.sha256(content).hexdigest():
        return {key: row[key] for key in GUIDE}
    return None


def check():
    """Check all pinned files locally without relying on checkout line endings."""
    data = read()
    records, revision = data["records"], data["revision"]
    archive = subprocess.check_output([
        "git", "-c", "core.autocrlf=false", "archive", "--format=tar", revision, "--", "contributions/"
    ], cwd=ROOT)
    found = set()
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as files:
        for item in files:
            if not item.isfile() or not RECORD.fullmatch(item.name):
                continue
            content = files.extractfile(item).read()
            if not guide(records, item.name, content):
                raise ValueError(f"Missing or stale community note for {item.name}")
            record = json.loads(content)
            if record["kind"] != records[item.name]["kind"] or record["task"] != item.name.split("/")[1]:
                raise ValueError(f"Incorrect kind or task for {item.name}")
            found.add(item.name)
    if found != set(records):
        raise ValueError(f"Unmatched notes at {revision}")
    print(f"{len(found)} file digests and record identities match {revision}")


def dual(en, zh):
    return f'<span data-zh="{escape(zh)}">{escape(en, quote=False)}</span>'


def task_counts(records):
    return Counter(path.split("/")[1] for path in records)


def conjecture_counts(counts):
    catalog = json.loads((ROOT / "conjectures.json").read_bytes())
    ids = {collection["id"] + "-" + entry["key"]
           for collection in catalog["collections"] for entry in collection["entries"]}
    # Keep a variant's submissions separate even when the catalog groups claims.
    return {task: count for task, count in counts.items() if task in ids}


def card(path, row, revision, count=1, conjecture=False):
    name, pr, via = row["submitted_by"], row["pr"], row["via"]
    kind = row["kind"]
    source = row["url"]
    record = path.removeprefix("contributions/").removesuffix(".json")
    credit = dual("Initial example", "初始示例")
    if name:
        credit = f'<a class="by" href="#by/{name}">@{name}</a>'
    links = [f'<a href="{REPO}/blob/{revision}/{path}">{dual("Original record ↗", "投稿原文 ↗")}</a>']
    if pr:
        links.append(f'<a href="{REPO}/pull/{pr}">PR #{pr} ↗</a>')
    if via:
        links.append(f'<a href="{REPO}/pull/{via}">{dual("Merged via", "经此合并")} #{via} ↗</a>')
    task = record.split("/")[0]
    if count > 1:
        label = dual(f"Compare {count} submissions", f"对照同题 {count} 份投稿")
        links.append(f'<a class="compare-link" href="#task/{task}" hidden>{label} →</a>')
    else:
        links.append(f'<a class="sheet-link" href="#task/{task}" hidden>{dual("Review worksheet", "复核单")} →</a>')
    if conjecture:
        links.append(f'<a href="./conjectures.html#{task}">{dual("View conjecture", "查看猜想")} →</a>')
    if source.startswith("https://doi.org/"):
        doi = quote(source.removeprefix("https://doi.org/"), safe="")
        links.append(f'<a href="./paper.html#p/{doi}">{dual("Try this paper", "独立审读这篇论文")} →</a>')
        # A paper-level cross-reference is separate from credit for a specific experiment below.
        if source.lower() == "https://doi.org/10.3390/axioms12040348":
            links.append(f'<a href="./metrics.html">{dual("Same paper · Recalculate Fig. 9", "同篇论文 · 复算图 9")} →</a>')
    action = ""
    lab = LABS.get(path)
    if lab and lab[0] == row["sha256"]:
        _, href, en, zh = lab
        action = f'            <a class="lab-link" href="{escape(href)}">{dual(en, zh)} →</a>\n'
    return (
        f'        <article id="note/{record}" data-kind="{kind}" data-user="{name or ""}" '
        f'data-pr="{pr or ""}" data-via="{via or ""}" data-sha256="{row["sha256"]}">\n'
        f'          <div class="credit">{credit}{dual(*KINDS[kind])}</div>\n'
        f'          <div class="finding"><h2><a href="{escape(source)}">{escape(row["title"])} ↗</a></h2>\n'
        f'            <p>{dual(row["en"], row["zh"])}</p>\n'
        f'{action}'
        f'            <div class="trail">{" ".join(links)} '
        f'<a class="permalink" href="#note/{record}">{dual("Permalink", "固定链接")}</a></div></div>\n'
        '        </article>'
    )


def render(html):
    data = read()
    rev, records = data["revision"], data["records"]
    names = sorted({row["submitted_by"] for row in records.values() if row["submitted_by"]}, key=str.casefold)
    authors = " ".join(f'<a href="#by/{name}">@{name}</a>' for name in names)
    rows = sorted(records.items(), key=lambda pair: (-(pair[1]["pr"] or 0), pair[0]))
    counts = task_counts(records)
    conjectures = conjecture_counts(counts)
    cards = "\n".join(card(path, row, rev, counts[path.split("/")[1]], path.split("/")[1] in conjectures)
                      for path, row in rows)
    count = len(rows)
    pin = f'<a href="{REPO}/tree/{rev}/contributions">{rev[:7]} ↗</a>'
    sections = {
        "snapshot": dual(f"{count} submissions", f"{count} 份投稿") + " · " + pin,
        "authors": authors,
        "cards": "\n" + cards + "\n        ",
    }
    for key, text in sections.items():
        tag = f"<!-- {key}:start -->"
        i = html.index(tag) + len(tag)
        j = html.index(f"<!-- {key}:end -->", i)
        html = html[:i] + text + html[j:]
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", required=True, action="store_true", help="verify against the pinned Git tree")
    parser.parse_args()
    check()
