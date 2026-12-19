"""Compare the dated Genome Gazing index with a locally saved public catalog page."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CATALOG = "https://conjectures.claude.com/genome-gazing"
# Sorted, deduplicated canonical URLs, UTF-8, each terminated with LF.
SNAPSHOT = "93c02bb6bc768253522453015d2878faed2aa2a6cdf11f97ba832938f012be52"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        url = urlsplit(urljoin(CATALOG, dict(attrs).get("href") or ""))
        if (url.scheme == "https" and url.netloc == "conjectures.claude.com"
                and re.fullmatch(r"/genome-gazing/[1-9][0-9]*/?", url.path)):
            self.urls.add(f"https://{url.netloc}{url.path.rstrip('/')}")


def snapshot(data):
    groups = [c for c in data["collections"] if c["id"] == "claude-gg"]
    if len(groups) != 1 or groups[0]["url"] != CATALOG:
        raise ValueError("expected one Genome Gazing collection")
    entries = groups[0]["entries"]
    urls = {row["url"] for row in entries}
    if any(row["url"] != CATALOG + "/" + row["key"] for row in entries):
        raise ValueError("entry key and URL disagree")
    digest = hashlib.sha256("".join(s + "\n" for s in sorted(urls)).encode()).hexdigest()
    if len(entries) != len(urls) or digest != SNAPSHOT:
        raise ValueError("URL set differs from the 2026-12-19 snapshot")
    return urls


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html", nargs="?", type=Path, help="saved HTML with links, not a JavaScript shell")
    args = cli.parse_args()
    urls = snapshot(json.loads((ROOT / "conjectures.json").read_text(encoding="utf-8")))
    print(f"{len(urls)} distinct URLs match the dated index. No scientific claims checked.")
    if args.html:
        page = Links()
        page.feed(args.html.read_text(encoding="utf-8"))
        page.close()
        if not page.urls:
            cli.error("no catalog links found in saved HTML")
        for url in sorted(page.urls - urls):
            print("Only in saved page:", url)
        for url in sorted(urls - page.urls):
            print("Only in local index:", url)
        if page.urls != urls:
            return 1
        print("Saved page has the same canonical URL set.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
