"""Checks that every value lands on the PDF, next to the right line. California runs only if its forms are downloaded."""
import json
import re
import sys
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/do-my-taxes/scripts"
sys.path.insert(0, str(SCRIPTS))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import export  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

PRIVATE = prepare.clean_private({"taxpayer_ssn": "000-12-3456", "routing": "021000021", "account": "000123456789", "account_type": "checking"}, [])


def load(name):
    return json.loads((ROOT / "examples" / f"{name}.json").read_text())


def build(ret, private=None, today=date(2026, 3, 1)):
    result = engine.compute(ret)
    pdf = packet.build(ret, result, private or prepare.clean_private({}, []), lambda key: setup_state.folder(2025, key), today)
    return result, [p.extract_text() for p in PdfReader(BytesIO(pdf)).pages]


class Packet(unittest.TestCase):
    def test_single_federal(self):
        result, pages = build(load("single"), PRIVATE)
        self.assertEqual(len(pages), 4)                                  # cover, steps, two pages of Form 1040
        self.assertIn("at a glance", pages[0])
        self.assertIn("$365", pages[0])
        self.assertIn("Austin, TX 73301-0002", pages[1])
        self.assertIn("pages 3 to 4", pages[1])
        for v in ("58,000", "42,250", "4,835", "5,200", "365"):
            self.assertIn(v, pages[2] + pages[3])

    def test_blank_numbers_are_explained(self):
        _, pages = build(load("single"))
        self.assertIn("Social Security numbers by hand", pages[1])
        self.assertNotIn("deadline has passed", pages[1])
        _, pages = build(load("single"), today=date(2026, 12, 29))
        self.assertIn("deadline has passed", pages[1])

    def test_owing_shows_both_addresses(self):
        r = load("single")
        r["w2s"][0]["box2"] = 1000
        _, pages = build(r)
        self.assertIn("Pay $3,835", pages[1])
        self.assertIn("Charlotte, NC 28201-1214", pages[1])

    @unittest.skipIf(setup_state.ready(2025, "CA"), "California forms not downloaded")
    def test_family_with_california(self):
        _, pages = build(load("family"), PRIVATE)
        self.assertEqual(sum("at a glance" in p for p in pages), 1)
        self.assertIn("Keep this sheet", pages[0])                       # the cover is one page
        text = " ".join(pages)
        self.assertIn("Sacramento, CA 94240-0001", text)
        self.assertIn("109,610", text)

    def test_schedule_eic(self):
        r = load("single")
        r["filing_status"] = "hoh"
        r["w2s"][0].update(box1=25000, box2=300, box3=25000, box4=1550, box5=25000, box6=362.5)
        kid = dict(load("family")["dependents"][1], birth_date="2004-06-15", months_lived_with_you=11)
        r["dependents"] = [kid]
        private = prepare.clean_private({"dependent_ssns": ["000-98-7654"]}, [])
        result, pages = build(r, private)
        schedule = next(p for p in pages if "Schedule EIC (Form 1040) 2025" in p and "Leo Sample" in p)
        self.assertIn("000-98-7654", schedule)
        self.assertIn("4,060", " ".join(pages[2:4]))
        self.assertIn("Earned income credit (line 27a)", pages[0])
        self.assertIn("Form 1040, Schedule EIC, Schedule 8812", pages[1])
        self.assertIn("Form 1040,27a,Earned income credit,4060", export.line_sheet(result))
        self.assertIn("L27\t4060", export.opentaxsolver_1040(r, result["federal"]))
        _, pages = build(r)
        self.assertIn("Schedule EIC, line 2", " ".join(pages[1].split()))

    def test_itemized_and_sales_forms(self):
        from test_engine import investor, sale
        r = investor()
        del r["california"]
        r["address"]["state"], r["states"] = "NV", []
        # 12 trades need a second sheet, and box B can't share a side with box A.
        r["sales"] += [sale(description=f"Lot {i}", acquired="2025-01-10", sold="2025-03-01", proceeds=100 + i, cost=90,
                            basis_reported_to_irs=False) for i in range(12)]
        result, pages = build(r, PRIVATE)
        order = "Form 1040, Schedule 2, Schedule A, Schedule B, Schedule D, Form 8949, Form 8959, Form 8960"
        self.assertIn(order, " ".join(pages[1].split()))
        self.assertIn("broker's list of trades", " ".join(pages[1].split()))
        sheets = [p for p in pages if "Sales and Other Dispositions" in p]
        self.assertEqual(len(sheets), 3)
        self.assertIn("see attached statement", sheets[0])
        self.assertIn("(600)", sheets[0])
        self.assertIn("Lot 11", sheets[2])
        sheet = export.line_sheet(result)
        self.assertIn("Schedule A,17,,51500", sheet)
        self.assertIn("Form 8960,17", sheet)

    @unittest.skipIf(setup_state.ready(2025, "CA"), "California forms not downloaded")
    def test_california_itemizing_pages(self):
        from test_engine import investor
        _, pages = build(investor(), PRIVATE)
        self.assertTrue(any("31,700" in p and "Part II" in p for p in pages))
        r = load("family")
        r["itemized_deductions"] = {"real_estate_tax": 13000}
        _, pages = build(r, PRIVATE)
        self.assertIn("a copy of federal Schedule A", " ".join(" ".join(pages).split()))

    def test_exports(self):
        r = load("family")
        result = engine.compute(r)
        self.assertIn("Form 1040,24,Total tax,5748", export.line_sheet(result))
        text = export.opentaxsolver_1040(r, result["federal"])
        labels = json.loads((SCRIPTS.parent / "data/2025/opentaxsolver_labels.json").read_text())
        found = [l.split("\t")[0] for l in text.split("\n")[2:] if l and not l.startswith("\t")]
        self.assertEqual(found, [l[0] for l in labels])

    def test_private_checks(self):
        with self.assertRaises(engine.InputError):
            prepare.clean_private({"taxpayer_ssn": "123"}, [])
        with self.assertRaises(engine.InputError):
            prepare.clean_private({"routing": "021000022"}, [])


class Repo(unittest.TestCase):
    def test_versions_match(self):
        skill = (SCRIPTS.parent / "SKILL.md").read_text()
        version = re.search(r'version: "([\d.]+)"', skill).group(1)
        self.assertEqual(json.loads((ROOT / ".claude-plugin/plugin.json").read_text())["version"], version)
        self.assertIn(f'"softwareVersion": "{version}"', (ROOT / "docs/index.html").read_text())
        self.assertIn(f"## {version}", (ROOT / "CHANGELOG.md").read_text())
        self.assertLessEqual(len(re.search(r"description: (.*)", skill).group(1)), 1024)

    def test_interview_covers_every_screening_question(self):
        guide = (SCRIPTS.parent / "references/interview.md").read_text()
        for key in engine.SCREENING:
            self.assertIn(f"`{key}`", guide)


if __name__ == "__main__":
    unittest.main()
