"""Build the static Chinese pages and both sets of discovery metadata."""
import argparse
import json
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
import re

if __package__:
    from . import bns_lab
    from . import casebook, casebook_metadata, community, experiment_feed, paper_audits, rounding_plot, software_citation
else:
    import bns_lab
    import casebook, casebook_metadata, community, experiment_feed, paper_audits, rounding_plot, software_citation

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://ephemeral6.github.io/OpenSciLang/"
PAGES = {
    "cosmogen": ("Twenty dark-energy formulas fitted to the past. Which ones break later?", "二十个暗能量公式拟合了过去，哪些会在未来失效？"),
    "sparc-rar": ("Ten formulas fit the same galaxies. Their curves separate beyond the observed range.",
                  "十条公式拟合同一批星系，超出观测范围后曲线各奔东西。"),
    "bns-disk-cusp": ("Ten post-merger BNS disk-mass models across 119 simulations, 56/63 vs 48/71 calibration splits, and Eq. (11)’s C₁ compactness V-cusp",
                      "十个双中子星并合吸积盘质量模型在 119 组模拟、56/63 对比 48/71 校准拆分与式 (11) C₁ 致密度 V 形尖点上的对照"),
    "bns-disk": ("Can one set of neutron star disk mass predictions give both MSE 0.003340 and R² 0.520834?",
                 "同一组双中子星盘质量预测，能同时得到均方误差 0.003340 和 R² 0.520834 吗？"),
    "heat-dissipation": ("Within 1/2 ULP, does the rod still cool? Fixed-point heat diffusion freezes parabolic arches and raises spike energy by 50%.",
                         "误差不超 1/2 ULP，这根杆还会降温吗？定点热扩散令抛物拱永久冻结，并使双峰能量上升 50%。"),
    "cooling-identifiability": ("Three cooling readings beat exponential decay. Does that prove radiation or an unknown room temperature?",
                                "三次冷却读数偏离指数衰减，能证明存在辐射还是只是未知室温？"),
    "dublin": ("Four annual readings from Dublin Port. Did the tide rise by 199 mm?", "都柏林港的四个年度读数。潮位真的上涨了 199 毫米吗？"),
    "bsm": ("Two Higgs doublets and one change in symmetry. Does the coefficient count still double?",
            "两个希格斯双重态，增加一项对称性要求。系数个数还能翻倍吗？"),
    "six-checks": ("Three spectral frames with two different paths to the nearest valley", "三帧光谱中两条不同的波谷跟踪路径"),
    "orbit": ("HD 80606 b, seven radial velocities and the best circular fit", "HD 80606 b 的七次径向速度观测与最优圆轨道拟合"),
    "paper-audits": ("Nine scientific papers to audit. Scan the code for the acoustic waves prompt.",
                     "九篇真实论文独立审读，扫码获取第一篇声波传播题面。"),
    "community": ("Find research checks by contributor, paper or pull request", "按投稿人、论文或 PR 查找社区复核记录"),
    "gw170817": ("GW170817, a glitch and seven short slices of LIGO data", "GW170817 仪器瞬态与七段 LIGO 数据"),
    "precision-recall": ("Both scores read 0.80. Can accuracy be 67%? What about 69%?", "精确率和召回率都显示 0.80。准确率可以是 67% 吗？69% 呢？"),
    "tides": ("A 12.42-hour wave and a 14.79-day wave agree at midnight. When would you sample?", "周期 12.42 小时与 14.79 天的两条波在每日零点重合。你会何时测量？"),
    "paper": ("Turn a DOI or arXiv ID into a paper challenge", "输入 DOI 或 arXiv 编号，创建论文复核挑战"),
    "rounding": ("Two different error patterns share every score in a three-class report", "两种不同的错误流向，三分类报告中的每一项分数都相同"),
    "index": ("Can AI check a paper’s math? Five levels of science challenges and a schematic of an exoplanet transit and its light curve.",
              "AI 能复核论文里的计算吗？五级科学挑战，配图为系外行星凌星与光变曲线示意图。"),
    "featured": ("Featured research tasks and primary sources", "精选研究任务与原始文献"),
    "casebook": ("Research casebook, 108 submissions on 79 sources", "科学复核案例库，108 份投稿与 79 份来源"),
    "afterglow": ("Brightness readings 512, 192, 80, 36. Do they fix the fifth?", "亮度读数为 512、192、80、36，能确定第五次读数吗？"),
    "three-classes": ("Three classes and 30 mistakes. Can all the arrows reverse?", "三分类报告，30 次误判。能让错误的方向全部反过来吗？"),
    "classification-report": ("One binary classification report can hide up to 98 mistakes", "这一份满分二分类报告可能藏着 98 个错误"),
    "metrics": ("Two scores and 300,000 simulated light curves. Can the numbers agree?", "30 万条模拟光变曲线，两项指标能否同时成立？"),
    "one-degree": ("Two melting ranges and a one-degree heat test", "两种熔化区间与一度升温实验"),
    "challenges": ("Three browser challenges about scientific counterexamples", "三道交互式科学反例挑战"),
    "first": ("Three science checks you can do with pencil and paper", "三道用纸笔就能复核的科学题"),
    "replay": ("Two calculations and one certificate. Which step fails?", "两份推导共用一份证书，哪一步出错了？"),
    "research": ("Five levels of scientific challenges for agents", "从有限反例到原始论文审计，五级 Agent 科学挑战"),
    "agent": ("Give your AI three science challenges and check its answers locally", "给 AI 三道科学题，在浏览器中检查漏报与误报"),
    "explorer": ("Explore 10,000 candidate research tasks", "探索 10,000 项候选研究任务"),
    "conjectures": ("Scientific conjectures and three ways to check their evidence", "科学猜想库与三道证据复核题"),
    "x024": ("A variable lost in a parameter split in X024", "X024 参数分配中消失的积分变量"),
    "domains": ("Compare classical and relativistic velocity addition", "对比经典与相对论速度合成公式"),
    "rods": ("Two rods vibrate at 1,000 Hz. Which material has the higher Young’s modulus?", "两根圆杆的扭振频率都是 1,000 Hz，哪种材料的杨氏模量更大？"),
}


def address(page, zh):
    return ORIGIN + ("zh/" if zh else "") + ("" if page == "index" else page + ".html")


def atlas_metadata(html, url, zh):
    """Expose the same distribution in both locales without fetching data."""
    snapshot = "2026-12-19"
    repo = "https://github.com/Ephemeral6/OpenSciLang"
    release = f"{repo}/releases/tag/atlas-{snapshot}"
    base = f"{repo}/releases/download/atlas-{snapshot}/"
    description = re.search(r'<p id="atlas-description"[^>]*>([^<]+)</p>', html)[1]
    info = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "@id": release + "#dataset",
        "identifier": release,
        "url": url,
        "name": "OpenSciLang 研究任务库" if zh else "OpenSciLang Research Atlas",
        "description": unescape(description),
        "version": snapshot,
        "datePublished": snapshot,
        "inLanguage": ["en", "zh-CN"],
        "creator": {"@type": "Organization", "name": "OpenSciLang contributors", "url": repo},
        "isBasedOn": "https://www.crossref.org/documentation/retrieve-metadata/",
        "keywords": ["reproducible research", "scientific computing", "Crossref", "research tasks"],
        "distribution": [
            {"@type": "DataDownload", "contentUrl": base + f"openscilang-atlas-{snapshot}.csv",
             "encodingFormat": "text/csv"},
            {"@type": "DataDownload", "contentUrl": base + "atlas.json",
             "encodingFormat": "application/json"},
        ],
    }
    flags = json.loads((ROOT / "atlas-flags.json").read_text(encoding="utf-8"))

    def encode(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    return [f'<script type="application/ld+json">{encode(info)}</script>',
            f'<script id="atlas-review" type="application/json">{encode(flags)}</script>']


def paper_pool(page):
    """Only bibliographic details go into the page. Keep summaries and paths out."""
    index = json.loads((ROOT / "paper-readings.json").read_bytes())
    atlas = json.loads((ROOT / "atlas.json").read_bytes())
    flags = json.loads((ROOT / "atlas-flags.json").read_bytes())
    excluded = {t["source"] for t in atlas["tasks"] if t["id"] in flags}
    titles, eligible = {}, []
    for ref in atlas["sources"]:
        doi = ref["url"].removeprefix("https://doi.org/")
        if doi not in index["papers"]:
            continue
        titles[doi] = ref["title"]
        if ref["id"] not in excluded:
            eligible.append(doi)
    if set(titles) != set(index["papers"]):
        raise ValueError("Unmatched DOI in paper-readings.json")
    data = {"revision": index["revision"], "eligible": eligible}
    if page == "paper":
        data["titles"] = titles
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script id="paper-pool" type="application/json">{payload}</script>'


def metadata(page, html, zh):
    title = re.search(r"<title[^>]*>([^<]+)</title>", html)[1]
    description = re.search(r'<meta name="description" content="([^"]+)"', html)[1]
    url = address(page, zh)
    locale, other = ("zh_CN", "en_US") if zh else ("en_US", "zh_CN")
    artwork = "home" if page == "index" else page
    image = f"social/{artwork}-{'zh' if zh else 'en'}.png"
    if page == "rods" and not zh:
        image = "rods.png"
    tags = [
        f'<link rel="canonical" href="{url}">',
        f'<link rel="alternate" hreflang="en" href="{address(page, False)}">',
        f'<link rel="alternate" hreflang="zh-CN" href="{address(page, True)}">',
        f'<link rel="alternate" hreflang="x-default" href="{address(page, False)}">',
        f'<link rel="alternate" type="application/atom+xml" title="{experiment_feed.feed_title(zh)}" '
        f'href="{address("index", zh)}feed.xml">',
    ]
    fields = {"type": "website", "site_name": "OpenSciLang", "title": unescape(title),
              "description": unescape(description), "url": url, "locale": locale,
              "locale:alternate": other, "image": ORIGIN + "art/" + image,
              "image:width": "1280", "image:height": "640", "image:alt": PAGES[page][zh]}
    tags.extend(f'<meta property="og:{k}" content="{escape(v)}">' for k, v in fields.items())
    tags.append('<meta name="twitter:card" content="summary_large_image">')
    if page == "index":
        tags.append(f'<link rel="describedby" href="{ORIGIN}codemeta.json" type="application/ld+json">')
    if page in {"paper", "explorer"}:
        tags.append(paper_pool(page))
    if page == "bns-disk":
        tags.append(bns_lab.payload())
    if page == "conjectures":
        counts = community.conjecture_counts(community.task_counts(community.read()["records"]))
        tags.append('<script type="application/json" id="submission-counts">' +
                    json.dumps(counts, separators=(",", ":"), sort_keys=True) + '</script>')
    if page == "explorer":
        tags.extend(atlas_metadata(html, url, zh))
    if page == "rounding":
        data = json.loads((ROOT / "rounding/croissant.json").read_text(encoding="utf-8"))
        for attrs, content in (('type="application/ld+json"', data),
                               ('id="plot-data" type="application/json"', rounding_plot.plot())):
            payload = json.dumps(content, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
            tags.append(f'<script {attrs}>{payload}</script>')
    if page == "casebook":
        data = casebook_metadata.edition(url, unescape(description), zh)
        tags.append('<script type="application/ld+json">' +
                    json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") +
                    '</script>')
    start = html.index('<link rel="canonical"')
    end = html.index('<link rel="icon"', start)
    return html[:start] + "\n  ".join(tags) + "\n  " + html[end:]


class ChinesePage(HTMLParser):
    """Replace marked leaf text and attributes without reserializing inline SVG."""

    def __init__(self, html):
        super().__init__(convert_charrefs=False)
        self.source = html
        self.offsets = [0] + [m.end() for m in re.finditer("\n", html)]
        self.edits = []
        self.leaf = None
        self.feed(html)
        self.close()
        if self.leaf:
            raise ValueError(f"Unclosed translated element {self.leaf[0]}")
        for start, end, value in reversed(self.edits):
            html = html[:start] + value + html[end:]
        self.output = html

    def position(self):
        line, col = self.getpos()
        return self.offsets[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if self.leaf:
            raise ValueError(f"Use data-zh on leaf text only, found <{tag}> inside {self.leaf[0]}")
        attrs = dict(attrs)
        raw = self.get_starttag_text()
        start = self.position()
        before = start + len(raw)
        if "data-zh" in attrs:
            self.leaf = (tag, before, escape(attrs["data-zh"], quote=False))
        if tag == "html":
            raw = raw.replace('lang="en"', 'lang="zh-CN"')
        if attrs.get("id") == "language":
            raw = raw.replace('href="./zh/', 'href="../').replace('lang="zh-CN"', 'lang="en"')
            self.leaf = (tag, before, "English")
        for name, value in attrs.items():
            if name.startswith("data-zh-"):
                key = name[8:]
                if key not in attrs:
                    raise ValueError(f"Missing {key} for {name}")
                raw = re.sub(fr' {key}="[^"]*"', lambda _: f' {key}="{escape(value)}"', raw)
        raw = re.sub(r' data-zh(?:-[a-z-]+)?="[^"]*"', "", raw)
        # All HTML documents are paired. Both locales share assets and data.
        href = attrs.get("href", "")
        if (tag in ("img", "script", "link") or
                href in ("./atlas.json", "./conjectures.json", "./codemeta.json", "./CITATION.cff") or
                href.startswith(("./evidence/", "./casebook/", "./rounding/", "./audits/", "./citation/",
                                 "./lesson/nine-", "./prompts/discovery/", "./mcp/clients/"))):
            raw = raw.replace('src="./', 'src="../').replace('href="./', 'href="../')
        if raw != self.get_starttag_text():
            self.edits.append((start, before, raw))

    def handle_endtag(self, tag):
        if self.leaf:
            name, before, text = self.leaf
            if tag != name:
                raise ValueError(f"Expected </{name}> at {self.getpos()}")
            self.edits.append((before, self.position(), text))
            self.leaf = None


def source_list(html):
    """Link every editorial question and pinned submission without requiring JS."""
    rows, sources = casebook.read()
    items = []
    for ref, info in sorted(sources.items(), key=lambda pair: pair[1]["title"].casefold()):
        links = [f'<a href="{escape(info["url"])}">{escape(info["title"])} ({info["year"]}) ↗</a>']
        for row in rows:
            if row["source"] != ref:
                continue
            key = row["record"]
            url = f'{casebook.REPO}/blob/{casebook.REV}/contributions/{key}.json'
            links.append(f'<a data-record="{key}" href="{url}" data-zh="{escape(row["zh"])}">'
                         f'{escape(row["en"])}</a>')
        items.append("        <li>" + "".join(links) + "</li>")
    start = html.index("<!-- sources:start -->") + len("<!-- sources:start -->")
    stop = html.index("        <!-- sources:end -->", start)
    return html[:start] + "\n" + "\n".join(items) + "\n" + html[stop:]


def outputs():
    yield from paper_audits.outputs()
    yield from software_citation.outputs()
    yield from casebook_metadata.outputs()
    entries = experiment_feed.experiments()
    for zh in (False, True):
        yield from experiment_feed.feed_files(address("index", zh), zh, entries)
    urls = []
    for page in PAGES:
        name = page + ".html"
        source = (ROOT / name).read_text(encoding="utf-8")
        if page == "casebook":
            source = source_list(source)
        if page == "community":
            source = community.render(source)
        if page == "paper-audits":
            source = paper_audits.render(source)
        if page == "index":
            source = experiment_feed.experiment_list(source, entries)
            start = source.index('<p id="software-release">') + len('<p id="software-release">')
            source = source[:start] + software_citation.citation_line() + source[source.index("</p>", start):]
        if page in {"index", "paper"}:
            # Keep the task identical to the casebook, including on the first
            # click offline or with JavaScript disabled (plain text links).
            prompts = []
            for lang in ("en", "zh"):
                corpus = ROOT / "casebook" / f"sources-{lang}.jsonl"
                records = map(json.loads, corpus.read_text(encoding="utf-8").splitlines())
                prompt, = (e["input"] for e in records if e["id"] == "ref-c4f1b6670ac4")
                if page == "index":
                    yield f"prompts/paper-{lang}.txt", prompt + "\n"
                prompts.append(f'        <pre id="paper-{lang}" hidden>{escape(prompt, quote=False)}</pre>')
            start = source.index("<!-- paper:start -->") + len("<!-- paper:start -->")
            end = source.index("        <!-- paper:end -->", start)
            source = source[:start] + "\n" + "\n".join(prompts) + "\n" + source[end:]

        if page == "index":
            # Keep the question playable on the homepage without a second request.
            lab = (ROOT / "afterglow.html").read_text(encoding="utf-8")
            start, end = "<!-- afterglow:start -->", "<!-- afterglow:end -->"
            shared = lab[lab.index(start):lab.index(end)]
            source = source[:source.index(start)] + shared + source[source.index(end):]
        yield name, metadata(page, source, False)
        translated = ChinesePage(source).output
        note = f"<!-- Generated by tools/localize_site.py from /{name}. Edit the source page. -->"
        translated = translated.replace("<!doctype html>", "<!doctype html>\n" + note, 1)
        yield "zh/" + name, metadata(page, translated, True)
        urls.extend(address(page, zh) for zh in (False, True))
    yield "sitemap.xml", "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        *(f'  <url><loc>{url}</loc></url>' for url in urls), "</urlset>", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report stale files without writing")
    args = parser.parse_args()
    stale = []
    for name, result in outputs():
        path = ROOT / name
        if path.exists() and path.read_text(encoding="utf-8") == result:
            continue
        if args.check:
            stale.append(name)
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(result, encoding="utf-8", newline="\n")
            print(name)
    if stale:
        raise SystemExit("Run python tools/localize_site.py to refresh " + ", ".join(stale))


if __name__ == "__main__":
    main()
