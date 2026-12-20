"""Publish the same curated experiments on the homepage and in feed readers."""
from html import escape
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree as ET
import json


def experiments():
    path = Path(__file__).with_name("experiments.json")
    entries = json.loads(path.read_text(encoding="utf-8"))
    return sorted(entries, key=lambda row: row["updated"], reverse=True)


def feed_title(zh):
    return "OpenSciLang 科学实验" if zh else "OpenSciLang experiments"


def serialize(root):
    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def experiment_path(item):
    """A new replay setting can change the link without changing the Atom ID."""
    path = item["path"]
    return urlunsplit(urlsplit(path)._replace(fragment=item["replay"])) if "replay" in item else path


def feed_files(home, zh, entries):
    prefix = "zh/" if zh else ""
    lang = "zh" if zh else "en"
    title = feed_title(zh)
    url = home + "feed.xml"
    landing = home + ("#experiments" if zh else "?lang=en#experiments")
    feed = ET.Element("feed", {"xmlns": "http://www.w3.org/2005/Atom",
                               "xml:lang": "zh-CN" if zh else "en"})
    ET.SubElement(feed, "title").text = title
    ET.SubElement(feed, "id").text = url
    ET.SubElement(feed, "link", rel="self", href=url, type="application/atom+xml")
    ET.SubElement(feed, "link", rel="alternate", href=landing, type="text/html")
    ET.SubElement(feed, "updated").text = entries[0]["updated"]
    ET.SubElement(ET.SubElement(feed, "author"), "name").text = "OpenSciLang contributors"
    action = "动手复算" if zh else "Run the experiment"
    for item in entries:
        text = item[lang]
        # IDs stay independent of language preference parameters and revisions.
        canonical = home + item["path"]
        target = home + experiment_path(item)
        if not zh:
            target = urlunsplit(urlsplit(target)._replace(query="lang=en"))
        entry = ET.SubElement(feed, "entry")
        ET.SubElement(entry, "id").text = canonical
        ET.SubElement(entry, "title").text = text["title"]
        ET.SubElement(entry, "updated").text = item["updated"]
        ET.SubElement(entry, "link", rel="alternate", href=target, type="text/html")
        ET.SubElement(entry, "category", term=text["topic"])
        ET.SubElement(entry, "summary").text = text["question"]
        ET.SubElement(entry, "content", type="html").text = (
            f'<p>{escape(text["question"])}</p>'
            f'<p><a href="{escape(target)}">{action}</a></p>'
            f'<p>{escape(text["check"])}</p>'
            f'<p><a href="{escape(item["source"])}">{escape(text["credit"])}</a></p>')
    yield prefix + "feed.xml", serialize(feed)

    opml = ET.Element("opml", version="2.0")
    ET.SubElement(ET.SubElement(opml, "head"), "title").text = title
    ET.SubElement(ET.SubElement(opml, "body"), "outline", type="rss", text=title,
                  title=title, xmlUrl=url, htmlUrl=landing)
    yield prefix + "experiments.opml", serialize(opml)


def experiment_list(html, entries):
    """Keep the first view spoiler-free, including without scripts."""
    rows = []
    for item in entries:
        en, zh = item["en"], item["zh"]
        path = escape(experiment_path(item))
        rows.append(
            '        <li>\n'
            f'          <span data-zh="{escape(zh["topic"])}">{escape(en["topic"])}</span>\n'
            f'          <a href="./{path}" data-zh="{escape(zh["title"])}">{escape(en["title"])}</a>\n'
            f'          <a href="{escape(item["source"])}" data-zh="{escape(zh["credit"])}">'
            f'{escape(en["credit"])}</a>\n'
            '        </li>')
    marker = "<!-- experiments:start -->"
    start = html.index(marker) + len(marker)
    end = html.index("        <!-- experiments:end -->", start)
    return html[:start] + "\n" + "\n".join(rows) + "\n" + html[end:]
