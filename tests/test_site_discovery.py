"""Check the rendered files that are actually published from main."""
from datetime import datetime
from html.parser import HTMLParser
import re
import struct
import unittest
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from tools.localize_site import ROOT, ORIGIN, PAGES, address, outputs


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.resources = []
        self.ids = []
        self.alternates = {}
        self.feeds = []
        self.repo_links = []
        self.meta = {}
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, items):
        attrs = dict(items)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "html":
            self.language = attrs["lang"]
        if tag == "link":
            if attrs["rel"] == "canonical":
                self.canonical = attrs["href"]
            if attrs["rel"] == "alternate":
                if attrs.get("type") == "application/atom+xml":
                    self.feeds.append(attrs["href"])
                else:
                    self.alternates[attrs["hreflang"]] = attrs["href"]
        if attrs.get("id") == "language":
            self.switch = attrs["href"]
        if tag == "a" and "repo" in attrs.get("class", "").split():
            self.repo_links.append(attrs)
        if tag == "meta":
            self.meta[attrs.get("property") or attrs.get("name")] = attrs.get("content")
        for attr in ("src", "href"):
            if attrs.get(attr, "").startswith(("./", "../")):
                self.resources.append(attrs[attr])


class DiscoveryTests(unittest.TestCase):
    def test_generated_files_are_current(self):
        for filename, content in outputs():
            with self.subTest(file=filename):
                self.assertTrue((ROOT / filename).read_text(encoding="utf-8") == content,
                                "Refresh with python tools/localize_site.py")

    def test_static_languages_images_and_sitemap(self):
        site = ElementTree.parse(ROOT / "sitemap.xml")
        links = [item.text for item in site.findall(".//{*}loc")]
        self.assertCountEqual(links, [address(k, zh) for k in PAGES for zh in (False, True)])
        images = set()
        for url in links:
            with self.subTest(url=url):
                relative = url.removeprefix(ORIGIN)
                path = ROOT / (relative + "index.html" if url.endswith("/") else relative)
                html = path.read_text(encoding="utf-8")
                data = Page(html)
                self.assertEqual(len(set(data.ids)), len(data.ids), "Duplicate HTML id " + url)
                zh = relative.startswith("zh/")
                self.assertEqual(data.language, "zh-CN" if zh else "en")
                self.assertEqual(data.canonical, url)
                self.assertEqual(data.feeds, [address("index", zh) + "feed.xml"])
                self.assertEqual(data.meta["og:url"], url)
                self.assertEqual(data.meta["og:description"], data.meta["description"])
                self.assertEqual(data.meta["og:locale"], "zh_CN" if zh else "en_US")
                self.assertEqual(data.alternates, {
                    "zh-CN": address(path.stem, True), "en": address(path.stem, False),
                    "x-default": address(path.stem, False)})
                self.assertEqual(urljoin(url, data.switch), address(path.stem, not zh))
                if zh:
                    self.assertNotIn("data-zh", html)
                    for item in ("og:title", "og:description", "og:image:alt"):
                        self.assertRegex(data.meta[item], r"[\u4e00-\u9fff]")
                image = data.meta["og:image"]
                self.assertTrue(image.startswith(ORIGIN + "art/"))
                images.add(image)
                with (ROOT / image.removeprefix(ORIGIN)).open("rb") as f:
                    header = f.read(24)
                self.assertTrue(header.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertEqual(struct.unpack(">II", header[16:24]), (1280, 640))
                for ref in data.resources:
                    target = urljoin(url, ref)
                    self.assertTrue(target.startswith(ORIGIN), ref)
                    local = urlsplit(target.removeprefix(ORIGIN)).path
                    self.assertTrue((ROOT / (local or "index.html")).exists(), ref)
                    if local.endswith((".css", ".js", ".mjs")):
                        self.assertTrue(local.startswith(("web/", "vendor/")), ref)
        self.assertEqual(len(images), len(links))

    def test_repository_guides_link_to_local_files(self):
        for name in ("README.md", "README.zh-CN.md", "docs/README.md", "web/README.md",
                     "docs/guide.md", "docs/guide.zh-CN.md"):
            path = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path:
                    continue
                with self.subTest(page=name, link=link):
                    target = (path.parent / url.path).resolve()
                    self.assertTrue(target.is_relative_to(ROOT))
                    self.assertTrue(target.exists())

    def test_github_navigation_opens_localized_readme_or_star_control(self):
        repo = "https://github.com/Ephemeral6/OpenSciLang"
        self.assertRegex((ROOT / "README.md").read_text(encoding="utf-8"), r"(?im)^# OpenSciLang$")
        self.assertTrue((ROOT / "README.zh-CN.md").is_file())
        for page in PAGES:
            for zh in (False, True):
                path = (ROOT / "zh" if zh else ROOT) / (page + ".html")
                with self.subTest(file=path):
                    html = path.read_text(encoding="utf-8")
                    links = Page(html).repo_links
                    self.assertEqual(len(links), 1)
                    link = links[0]
                    if 'class="star-label"' in html:
                        self.assertEqual(link["href"], repo)
                        continue
                    self.assertEqual(link["href"], repo + ("/blob/main/README.zh-CN.md" if zh else "#openscilang"))
                    for attr in ("title", "aria-label"):
                        self.assertIn("GitHub", link[attr])
                        self.assertIn("中文 README" if zh else "README", link[attr])

    def test_experiments_are_readable_in_both_feeds(self):
        ns = {"a": "http://www.w3.org/2005/Atom"}
        editions = []
        for zh in (False, True):
            folder = ROOT / "zh" if zh else ROOT
            home = address("index", zh)
            html = (folder / "index.html").read_text(encoding="utf-8")
            listing = html.split("<!-- experiments:start -->")[1].split("<!-- experiments:end -->")[0]
            feed = ElementTree.parse(folder / "feed.xml").getroot()
            self.assertEqual(feed.get("{http://www.w3.org/XML/1998/namespace}lang"), "zh-CN" if zh else "en")
            self.assertEqual(feed.find('a:link[@rel="self"]', ns).get("href"), home + "feed.xml")
            outline = ElementTree.parse(folder / "experiments.opml").find("body/outline")
            self.assertEqual(outline.get("xmlUrl"), home + "feed.xml")
            self.assertEqual(outline.get("htmlUrl"), feed.find('a:link[@rel="alternate"]', ns).get("href"))
            paths, dates = [], []
            for entry in feed.findall("a:entry", ns):
                path = entry.findtext("a:id", namespaces=ns).removeprefix(home)
                destination = "six-checks.html#frames/900" if path == "six-checks.html" else path
                self.assertIn(f'href="./{destination}"', listing)
                paths.append(path)
                date = entry.findtext("a:updated", namespaces=ns)
                datetime.strptime(date, "%Y-%m-%dT%H:%M:%SZ")
                dates.append(date)
                target = entry.find("a:link", ns).get("href")
                self.assertEqual(target.replace("?lang=en", ""), home + destination)
                page, _, anchor = path.partition("#")
                self.assertIn(page.removesuffix(".html"), PAGES)
                if anchor:
                    self.assertIn(anchor, Page((folder / page).read_text(encoding="utf-8")).ids)
                body = entry.findtext("a:content", namespaces=ns)
                self.assertIn(f'href="{target}"', body)
                self.assertIn('href="https://github.com/Ephemeral6/OpenSciLang/', body)
                for tag in ("title", "summary", "content"):
                    value = entry.findtext("a:" + tag, namespaces=ns)
                    self.assertTrue(value.strip())
                    self.assertEqual(bool(re.search(r"[\u4e00-\u9fff]", value)), zh)
            self.assertEqual(len(set(paths)), len(paths))
            self.assertIn("six-checks.html", paths)
            self.assertGreaterEqual(len(paths), 5)
            self.assertEqual(dates, sorted(dates, reverse=True))
            self.assertEqual(feed.findtext("a:updated", namespaces=ns), dates[0])
            editions.append((paths, dates))
        self.assertEqual(*editions)

    def test_localization_preserves_inline_svg_and_script_order(self):
        for page in PAGES:
            raw, translated = [(folder / (page + ".html")).read_text(encoding="utf-8")
                               for folder in (ROOT, ROOT / "zh")]
            for pattern in (r'<script defer src="\.{1,2}/([^"]+)"', r'viewBox="([^"]+)"'):
                self.assertEqual(re.findall(pattern, raw), re.findall(pattern, translated), page)
