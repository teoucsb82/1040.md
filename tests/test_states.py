"""Checks every state in the index the same way. A state's own numbers are in test_state_xx.py."""
import copy
import json
import sys
import re
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/do-my-taxes"
sys.path.insert(0, str(SKILL / "scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import export  # noqa: E402
import packet  # noqa: E402
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402
from states import STATES  # noqa: E402

PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "employer_ids": ["00-1234567", "00-7654321"],
           "routing": "021000021", "account": "000123456789", "account_type": "checking"}


def example(code):
    """California's made-up people are the family in the README."""
    return json.loads((ROOT / ("examples/family.json" if code == "CA" else f"examples/states/{code.lower()}.json")).read_text())


class EveryState(unittest.TestCase):
    def test_files_are_there(self):
        for code, s in STATES.items():
            with self.subTest(code):
                data = json.loads((SKILL / f"data/2025/{s.KEY}.json").read_text())
                self.assertTrue(data["sources"] and data["due_date"] and data["mail"])
                self.assertEqual(set(s.MAPS), {k for k, f in data["forms"].items() if not f.get("searchable")})
                self.assertTrue(any(f.get("searchable") for f in data["forms"].values()))
                self.assertIn(s.NAME, (SKILL / f"references/states/{code.lower()}.md").read_text())
                self.assertTrue((ROOT / f"tests/test_state_{code.lower()}.py").exists())
                self.assertEqual(example(code)["states"], [{"state": code, "residency": "full_year"}])

    def test_example_matches_federal_alone(self):
        for code, s in STATES.items():
            with self.subTest(code):
                r = example(code)
                x = engine.compute(copy.deepcopy(r))
                self.assertEqual(x["state_stops"], {})
                st = x["states"][code]
                self.assertTrue(st["refund"] == 0 or st["owed"] == 0)
                self.assertIn(s.NAME, " ".join(export.turbotax_txf(r, x, date(2026, 3, 1))[1]))
                sheet = export.line_sheet(x)
                self.assertTrue(all(form in sheet for form in st["sheets"]))
                r["states"] = []
                self.assertEqual(engine.compute(r)["federal"]["f1040"], x["federal"]["f1040"])

    def test_it_stops_politely(self):
        for code, s in STATES.items():
            with self.subTest(code):
                r = example(code)
                r["states"][0]["residency"] = "part_year"
                self.assertIn(code, engine.compute(r)["state_stops"])
                r = example(code)
                r["w2s"][0]["state"].append({"state": "HI", "wages": 5000, "tax": 100})
                self.assertIn("HI", engine.compute(r)["state_stops"][code])
                r = example(code)
                del r[s.KEY]
                with self.assertRaises(engine.InputError):
                    engine.compute(r)

    def test_every_answer_is_required(self):
        """Leaving out any answer in the example has to stop with a message, unless it says it's optional."""
        for code, s in STATES.items():
            for key in example(code)[s.KEY]:
                with self.subTest(f"{code} {key}"):
                    r = example(code)
                    del r[s.KEY][key]
                    try:
                        engine.compute(r)
                    except engine.InputError as e:
                        self.assertIn(key, str(e))
                    else:
                        self.assertIn(key, s.OPTIONAL)

    def test_every_box_is_on_the_form(self):
        for code, s in STATES.items():
            if setup_state.ready(2025, code):
                self.skipTest(f"{code} forms not downloaded")
            data = json.loads((SKILL / f"data/2025/{s.KEY}.json").read_text())
            for form, fields in s.MAPS.items():
                path = setup_state.folder(2025, s.KEY) / data["forms"][form]["url"].rsplit("/", 1)[-1]
                boxes = {}
                for page in PdfReader(str(path)).pages:
                    for name, _, options, *_ in pdfkit.widgets(page, s.FULL_NAMES):
                        boxes.setdefault(name, []).extend(options)
                for key, spots in fields.items():
                    for spot in (spots,) if isinstance(spots, str) else spots:
                        with self.subTest(f"{code} {form} {key}"):
                            name, _, option = (spot, "", "") if spot in boxes else spot.rpartition("/")
                            self.assertIn(name, boxes)
                            if option:
                                self.assertTrue(any(o == option or o.startswith(option + " ") for o in boxes[name]), boxes[name])

    def test_packet(self):
        for code, s in STATES.items():
            if setup_state.ready(2025, code):
                self.skipTest(f"{code} forms not downloaded")
            with self.subTest(code):
                r = example(code)
                x = engine.compute(r)
                private = prepare.clean_private(PRIVATE, x["federal"]["deps"])
                pages = [p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages]
                at = next(i for i, t in enumerate(pages) if f"How to file your {s.NAME} return" in t)
                self.assertIn(s.AGENCY, pages[at])
                st = x["states"][code]
                text = " ".join(pages[at + 1:])
                amount = st["refund"] or st["owed"]
                boxes = r"(?<!\S)" + r"\s+".join(str(amount)) + r"(?!\S)"       # New Jersey and Virginia have a box for each digit
                self.assertTrue(f"{amount:,}" in text or re.search(boxes, text), amount)
                self.assertNotIn("000-12-3456", pages[at])


if __name__ == "__main__":
    unittest.main()
