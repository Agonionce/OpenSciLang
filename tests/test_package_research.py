"""The extracted review kit must not contain links to files it lacks."""
from html.parser import HTMLParser
import unittest
from urllib.parse import urldefrag, urljoin

from tools.package_research import KIT, ORIGIN, content


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        self.found += [value for key, value in attrs if key in ("href", "src") and value]


class ResearchKitTests(unittest.TestCase):
    def test_relative_links_stay_inside_the_kit(self):
        for page, base in (("research.html", ORIGIN), ("zh/research.html", ORIGIN + "zh/")):
            links = Links()
            links.feed(content(page))
            for link in links.found:
                if not link.startswith(("https:", "http:", "#")):
                    path = urldefrag(urljoin(ORIGIN + page, link)).url.removeprefix(ORIGIN)
                    self.assertIn(path, KIT, (page, link))
            query = "" if page.startswith("zh/") else "?lang=en"
            self.assertIn(f"{base}metrics.html{query}#m1/nearest/2938/2475/150227", links.found)
            self.assertIn(ORIGIN + "mcp/clients/openscilang-check-0.2.0.zip", links.found)


if __name__ == "__main__":
    unittest.main()
