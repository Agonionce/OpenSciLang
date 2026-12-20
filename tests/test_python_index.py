"""Validate the project index offline without executing a published wheel."""
from email.parser import BytesParser
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import unittest
from zipfile import ZipFile

from tools.software_citation import SITE, VERSION


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "simple"
PROJECT = INDEX / "openscilang"
URL = SITE + "simple"


class Links(HTMLParser):
    def __init__(self, folder):
        super().__init__()
        self.links = []
        self.anchor = None
        self.feed((folder / "index.html").read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.anchor = dict(attrs)
            self.label = ""

    def handle_data(self, data):
        if self.anchor is not None:
            self.label += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.links.append((self.label, self.anchor))
            self.anchor = None


class PythonIndexTests(unittest.TestCase):
    def test_public_wheels(self):
        self.assertEqual(Links(INDEX).links, [("openscilang", {"href": "openscilang/"})])
        links = Links(PROJECT).links
        self.assertCountEqual([name for name, _ in links], [f.name for f in PROJECT.glob("*.whl")])
        versions = set()
        for name, attrs in links:
            with self.subTest(name=name):
                self.assertRegex(name, r"^openscilang-\d+\.\d+\.\d+-py3-none-any\.whl$")
                version = name.split("-")[1]
                versions.add(version)
                wheel = PROJECT / name
                self.assertEqual(attrs["href"], name + "#sha256=" + sha256(wheel.read_bytes()).hexdigest())
                with ZipFile(wheel) as archive:
                    raw = archive.read(f"openscilang-{version}.dist-info/METADATA")
                metadata = BytesParser().parsebytes(raw, headersonly=True)
                self.assertEqual(metadata["Name"], "openscilang")
                self.assertEqual(metadata["Version"], version)
                self.assertEqual(attrs["data-requires-python"], metadata["Requires-Python"])
                self.assertIsNone(metadata["Requires-Dist"])
        self.assertTrue({"0.3.0", "0.4.0", VERSION} <= versions)

    def test_figure_nine_quick_start(self):
        install = f"python -m pip install -i {URL} openscilang=={VERSION}"
        for doc, page, suffix in (("README.md", "metrics.html", ""),
                                  ("README.zh-CN.md", "zh/metrics.html", " --lang zh")):
            intro = (ROOT / doc).read_text(encoding="utf-8").split("<details>", 1)[0]
            self.assertIn(f"{install}\npython -m openscilang audit --demo{suffix}\n", intro)
            self.assertIn(f'<code id="pip-install">{install}</code>', (ROOT / page).read_text(encoding="utf-8"))

    def test_replication_and_quick_start(self):
        for path in PROJECT.glob("*.txt"):
            wheel = PROJECT / f"openscilang-{path.stem}-py3-none-any.whl"
            digest = sha256(wheel.read_bytes()).hexdigest()
            self.assertEqual(path.read_text().strip(),
                             f"openscilang @ {URL}/openscilang/{wheel.name} --hash=sha256:{digest}")
        self.assertTrue((PROJECT / f"{VERSION}.txt").is_file())
        demo = "reconstruct --demo"
        pip = f"python -m pip install -i {URL} openscilang=={VERSION}\npython -m openscilang {demo}"
        uvx = f"uvx --default-index {URL} openscilang@{VERSION} {demo}"
        for file in ("docs/python.md", "classification-report.html", "zh/classification-report.html"):
            text = (ROOT / file).read_text(encoding="utf-8")
            self.assertIn(pip, text)
            self.assertIn(f"{URL}/openscilang/{VERSION}.txt", text)
        for file in ("docs/python.md", "README.md", "README.zh-CN.md"):
            self.assertIn(uvx, (ROOT / file).read_text(encoding="utf-8"))
