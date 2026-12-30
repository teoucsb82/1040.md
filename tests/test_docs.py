"""The README, the website and the skill have to agree with the code. Nothing here is a hand-kept list of states."""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SCRIPTS = ROOT / "skills/do-my-taxes/scripts"
SITE = "https://teoucsb82.github.io/1040.md/"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tools"))
import build_readme  # noqa: E402
import check_setup  # noqa: E402
import engine  # noqa: E402
from pypdf import PdfReader  # noqa: E402
from states import STATES  # noqa: E402
from test_filed import NEED, with_interest  # noqa: E402

PAGES = [p for p in sorted(DOCS.glob("*.html")) if not p.name.startswith("google")]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def example():
    return json.loads(read("examples/single.json"))


class States(unittest.TestCase):
    def test_every_state_is_named(self):
        for path in ("README.md", "docs/index.html", "docs/faq.html", "docs/turbotax-alternative.html", "docs/llms.txt",
                     ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
            for s in STATES.values():
                with self.subTest(path=path, state=s.NAME):
                    self.assertIn(s.NAME, read(path))

    def test_the_skill_and_the_test_workflow_name_every_code(self):
        described = re.search(r"^description: (.*)$", read("skills/do-my-taxes/SKILL.md"), re.M).group(1)
        downloaded = re.search(r"setup_state\.py ([A-Z ]+)", read(".github/workflows/test.yml")).group(1).split()
        for code in STATES:
            self.assertRegex(described, rf"\b{code}\b")
            self.assertIn(code, downloaded)


class StopList(unittest.TestCase):
    def test_readme_has_the_current_list(self):
        block = read("README.md").split("<!-- auto:stops -->\n")[1].split("\n<!-- /auto:stops -->")[0]
        self.assertEqual(block, build_readme.stops(), "Run python3 tools/build_readme.py")

    def test_every_extra_stop_is_real(self):
        def separately(r):
            r["filing_status"] = "mfs"

        def high(r):
            r["w2s"][0].update(box1=600000, box3=176100, box4=10918.20, box5=600000, box6=12300)

        def dependents(r):
            r["dependents"] = [{"first": f"Child{n}", "last": "Example", "relationship": "Son", "birth_date": "2015-02-01", "qualifying_child": True,
                                "lived_with_you_over_half_year": True, "in_us": True, "full_time_student": False, "disabled": False} for n in range(5)]

        def goods(r):
            r["itemized_deductions"] = {"charity_noncash": 501}

        changes = {"separately": (separately, "separately"), "income": (high, "500,000"), "dependents": (dependents, "four dependents"), "goods": (goods, "8283")}
        for name, (change, text) in changes.items():
            with self.subTest(name):
                r = example()
                change(r)
                with self.assertRaises(engine.Unsupported) as c:
                    engine.compute(r)
                self.assertIn(text, str(c.exception))
        # test_engine.py sets off the alternative minimum tax, and test_income.py Form 8606
        self.assertEqual(set(build_readme.more_stops()), {*changes, "amt", "form_8606"})


class Website(unittest.TestCase):
    def test_links_and_images_exist(self):
        for page in PAGES:
            text = page.read_text(encoding="utf-8")
            for link in re.findall(r'(?:href|src)="([^"]+)"', text) + re.findall(r'og:image" content="([^"]+)"', text):
                link = link[len(SITE):] or "./" if link.startswith(SITE) else link
                if not re.match(r"[a-z]+:|#", link):
                    with self.subTest(page=page.name, link=link):
                        self.assertTrue((DOCS / ("index.html" if link == "./" else link.split("#")[0])).exists())

    def test_links_into_the_repository_exist(self):
        for path in [*PAGES, ROOT / "README.md", DOCS / "llms.txt"]:
            for link in re.findall(r"1040\.md/(?:blob/|raw/)?main/([^\s\"')#]+)", path.read_text(encoding="utf-8")):
                with self.subTest(page=path.name, link=link):
                    self.assertTrue((ROOT / link).exists())

    def test_sitemap_has_every_page(self):
        want = {SITE + ("" if p.name == "index.html" else p.name) for p in PAGES}
        self.assertEqual(set(re.findall(r"<loc>(.*?)</loc>", read("docs/sitemap.xml"))), want)

    def test_the_example_conversation_is_what_the_code_says(self):
        old, new = (engine.compute(r)["federal"]["f1040"] for r in (example(), with_interest(example())))
        text = read("docs/index.html")
        for line in ("11a", "24", "34"):
            self.assertRegex(text, rf"<tr><td>{line} [^<]+</td><td>\${old[line]:,}</td><td>\${new[line]:,}</td></tr>")
        self.assertIn(f"${old['34'] - new['34']} too high", text)
        self.assertEqual([n for n in NEED if (old.get(n) or 0) != (new.get(n) or 0)], ["11a", "15", "18", "24", "34"])

    def test_the_sample_packet_is_current(self):
        F = engine.compute(example())["federal"]["f1040"]
        cover = PdfReader(str(DOCS / "sample-packet.pdf")).pages[0].extract_text()
        for line in ("11a", "15", "24", "34"):
            self.assertIn(f"${F[line]:,}", cover)


class Setup(unittest.TestCase):
    def test_old_python(self):
        self.assertIn("too old", check_setup.python_problem((3, 8, 1)))
        self.assertIsNone(check_setup.python_problem((3, 9, 0)))

    def test_ready_here(self):
        self.assertIsNone(check_setup.package_problem() or check_setup.pdf_problem())

    def test_missing_package(self):
        with mock.patch.dict(sys.modules, {"reportlab": None}):
            self.assertIn("pip install pypdf 'reportlab<5'", check_setup.package_problem())

    def test_unfinished_install(self):
        with mock.patch.object(check_setup, "SKILL", ROOT / "nowhere"):
            self.assertIn("Install the skill again", check_setup.pdf_problem())


if __name__ == "__main__":
    unittest.main()
