"""Checks every state in the index the same way. A state's own numbers are in test_state_xx.py."""
import copy
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills/do-my-taxes"
sys.path.insert(0, str(SKILL / "scripts"))
from pypdf import PdfReader  # noqa: E402
from pypdf.errors import DependencyError  # noqa: E402

import engine  # noqa: E402
import export  # noqa: E402
import packet  # noqa: E402
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402
from states import SCHEDULE_A_COPY, STATES  # noqa: E402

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
                self.assertTrue(any(f.get("searchable") for f in data["forms"].values()) or not s.PRINTS)      # some locked booklets don't allow copying their text
                self.assertEqual("blank_forms" in data, not s.PRINTS)
                self.assertTrue(all(url.startswith("https://") for url in data.get("blank_forms", {}).values()))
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
                if not s.PRINTS:        # the number people came for has to be on the list they copy from
                    self.assertIn(st["refund"] or st["owed"], [n for rows in st["sheets"].values() for _, n in rows.values()])
                r["states"] = []
                self.assertEqual(engine.compute(r)["federal"]["f1040"], x["federal"]["f1040"])

    def test_it_stops_politely(self):
        for code, s in STATES.items():
            with self.subTest(code):
                r = example(code)
                r["states"][0]["residency"] = "part_year"
                self.assertIn(code, engine.compute(r)["state_stops"])
                r = example(code)
                other = "ID" if code == "HI" else "HI"
                r["w2s"][0]["state"].append({"state": other, "wages": 5000, "tax": 100})
                self.assertIn(other, engine.compute(r)["state_stops"][code])
                r = example(code)
                del r[s.KEY]
                with self.assertRaises(engine.InputError):
                    engine.compute(r)

    def test_railroad_unemployment(self):
        """45 USC 352(e): no state can tax it. The states that tax other unemployment stop, because there's no line for it here."""
        for code, s in STATES.items():
            for extra in ({"railroad": True}, {"payer": "U.S. Railroad Retirement Board"}):
                with self.subTest(code):
                    r = example(code)
                    r["unemployment"] = [{"owner": "taxpayer", "amount": 3000, **extra}]
                    self.assertEqual("45 USC 352(e)" in engine.compute(r)["state_stops"].get(code, ""), s.TAXES_UNEMPLOYMENT)
        self.assertEqual({code for code, s in STATES.items() if not s.TAXES_UNEMPLOYMENT}, {"AL", "CA", "DC", "NJ", "PA", "VA"})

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

    def downloaded(self):
        """The states whose forms are here. The others show up as skipped, without skipping the states after them."""
        for code, s in STATES.items():
            if setup_state.ready(2025, code):
                with self.subTest(code):
                    self.skipTest(f"{code} forms not downloaded")
            else:
                yield code, s

    def test_every_box_is_on_the_form(self):
        for code, s in self.downloaded():
            data = json.loads((SKILL / f"data/2025/{s.KEY}.json").read_text())
            for form, fields in s.MAPS.items():
                path = setup_state.folder(2025, s.KEY) / setup_state.file_name(data["forms"][form])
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
        for code, s in self.downloaded():
            with self.subTest(code):
                r = example(code)
                x = engine.compute(r)
                private = prepare.clean_private(PRIVATE, x["federal"]["deps"])
                pages = [p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages]
                at = next(i for i, t in enumerate(pages) if f"How to file your {s.NAME} return" in t)
                self.assertIn(s.AGENCY, pages[at])
                self.assertEqual("to copy" in pages[at + 1], not s.PRINTS)
                st = x["states"][code]
                text = " ".join(pages[at + 1:])
                amount = st["refund"] or st["owed"]
                boxes = r"(?<!\S)" + (r"\s*" if s.PRINTS else "").join(str(amount)) + r"(?:\.00)?(?!\S)"      # some states have a box for each digit, no commas, or .00 already printed
                self.assertTrue(f"{amount:,}" in text or re.search(boxes, text), amount)
                self.assertNotIn("000-12-3456", pages[at])


class Downloads(unittest.TestCase):
    def test_a_site_that_only_takes_plain_curl(self):
        """Massachusetts, Colorado and Iowa refuse curl when it calls itself a browser, and accept it under its own name."""
        calls = []

        def run(command, **_):
            calls.append(command)
            return mock.Mock(returncode=22 if "-A" in command else 0, stdout=b"%PDF-1.7")
        with mock.patch.object(setup_state.shutil, "which", return_value="/usr/bin/curl"), mock.patch.object(setup_state.subprocess, "run", side_effect=run):
            self.assertEqual(setup_state.fetch("https://example.gov/form.pdf"), b"%PDF-1.7")
        self.assertEqual(["-A" in c for c in calls], [True, False])


class SavedByHand(unittest.TestCase):
    """Some states' websites refuse programs, so people save the files from a browser."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "illinois" / "book.pdf"
        self.form = {"url": "https://example.gov/book.pdf", "sha256": hashlib.sha256(b"right").hexdigest(), "searchable": "Book"}
        data = Path(tmp.name) / "skill" / "data" / "2025"
        data.mkdir(parents=True)
        (data / "illinois.json").write_text(json.dumps({"forms": {"book": self.form}}))
        for patch in (mock.patch.object(setup_state, "SKILL", data.parent.parent), mock.patch.object(setup_state, "folder", lambda *a: self.path.parent),
                      mock.patch.object(setup_state, "fetch", side_effect=OSError("403")), mock.patch.object(setup_state, "make_searchable")):
            self.addCleanup(patch.stop)
            last = patch.start()
        self.searchable = last

    def run_it(self):
        with mock.patch("builtins.print") as said:
            code = setup_state.download("IL")
        return code, " ".join(str(c.args[0]) for c in said.call_args_list)

    def test_it_says_what_to_save_and_where(self):
        code, said = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("https://example.gov/book.pdf", said)
        self.assertIn(str(self.path), said)

    def test_a_different_file_is_explained(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"wrong")
        code, said = self.run_it()
        self.assertEqual(code, 1)
        self.assertIn("isn't the file this skill was tested with", said)

    def test_the_right_file_becomes_searchable_once(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b"right")
        self.assertEqual(self.run_it()[0], 0)
        self.searchable.assert_called_once_with(self.path, "Book", self.form["url"])
        self.path.with_suffix(".md").write_text("done")
        self.run_it()
        self.searchable.assert_called_once()


class Setup(unittest.TestCase):
    def test_encrypted_instructions(self):
        """Not being able to make the instructions searchable isn't a reason to fail. The PDF is still there to read."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch("pypdf.PdfReader", side_effect=DependencyError("cryptography is required")):
            pdf = Path(tmp) / "book.pdf"
            for tool, saved in ((None, False), ("/usr/bin/pdftotext", True)):
                out = subprocess.CompletedProcess([], 0, stdout=b"first page\fsecond page\f")
                with self.subTest(tool), mock.patch("shutil.which", return_value=tool), mock.patch("subprocess.run", return_value=out), mock.patch("builtins.print") as said:
                    setup_state.make_searchable(pdf, "Title", "https://example.gov/book")
                    self.assertEqual(pdf.with_suffix(".md").exists(), saved)
                    self.assertEqual(said.called, not saved)
            self.assertIn("[[page 2]]\nsecond page", pdf.with_suffix(".md").read_text())


class ScheduleACopy(unittest.TestCase):
    def test_a_state_gets_it_whether_or_not_the_federal_return_itemizes(self):
        """It used to be made only when the federal return took the standard deduction, and crashed when it didn't."""
        class Wants(type(STATES["IL"])):
            def compute(self, *a):
                return dict(super().compute(*a), itemized=True)

            def forms(self, *a):
                return [(SCHEDULE_A_COPY, None)]
        for paid in (900, 90000):
            r = example("IL")
            r["itemized_deductions"] = {"mortgage_interest": paid, "mortgage_within_limits": True}
            with self.subTest(paid), mock.patch.dict(STATES, {"IL": Wants()}):
                x = engine.compute(r)
                self.assertEqual(bool(x["federal"]["itemized"]), paid == 90000)
                pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: Path("/nowhere"), date(2026, 3, 1))
                self.assertIn("SCHEDULE A", PdfReader(BytesIO(pdf)).pages[-1].extract_text())


class NumbersOnly(unittest.TestCase):
    """A state whose blank forms can't be filled by a program: the packet lists what to type on each line instead."""

    def setUp(self):
        class Locked(type(STATES["IL"])):
            PRINTS = False
            MAPS = {}

            def forms(self, *a):
                return []

            def filing(self, *a):
                return dict(super().filing(*a), fill_in=["Fill the circle for Single."])
        r = example("IL")
        with mock.patch.dict(STATES, {"IL": Locked()}):
            x = engine.compute(r)
            self.st = x["states"]["IL"]
            self.st["data"] = dict(self.st["data"], blank_forms={f: f"https://example.gov/{i}" for i, f in enumerate(self.st["sheets"])})
            pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: Path("/nowhere"), date(2026, 3, 1))
        self.pages = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(pdf)).pages]
        self.at = next(i for i, t in enumerate(self.pages) if "How to file your Illinois return" in t)

    def test_every_line_is_listed(self):
        text = " ".join(self.pages[self.at + 1:])
        for form, rows in self.st["sheets"].items():
            self.assertIn(form, text)
            for line, (label, x) in rows.items():
                self.assertIn(f"{line} {label} {x}", text)
        for url in self.st["data"]["blank_forms"].values():
            self.assertIn(url, text)
        self.assertIn("Fill the circle for Single.", text)

    def test_no_stranded_heading(self):
        """Each form's name is on the same page as the start of its table, however long the form before it is."""
        st = self.st
        for n in range(1, 45):
            sheets = {"Form A": {str(i): ("Line", i) for i in range(1, n + 1)}, "Form B": {"900": ("Its first line", 901)}}
            pages = [p.extract_text() for p in packet.numbers(example("IL"), {"people": {}}, dict(st, sheets=sheets), mock.Mock(NAME="Illinois", BY_HAND=False, SHEETS_TO_MAIL=(), filing=lambda *a: {}), {})]
            self.assertTrue(all(("Form B" in t) == ("Its first line" in t) for t in pages), n)

    def test_forms_without_boxes(self):
        """Some blank forms aren't locked but have nothing to type in, so people print them first and write on them."""
        class ByHand(type(STATES["IL"])):
            PRINTS, BY_HAND, WHY_NO_FORMS = False, True, "they have no boxes to type in"

            def filing(self, *a):
                return {"sign": "Form A", "address": ["Springfield"], "pay": "", "mail_step": ("Mail it separately from your federal return.", "Certified mail is slower there.")}
        r, state = example("IL"), ByHand()
        with mock.patch.dict(STATES, {"IL": state}):
            page = lambda pdf: " ".join(" ".join(p.extract_text() for p in pdf).split())
            how = page(packet.mailing(r, {"people": {}}, "IL", self.st, "pages 8 to 9", [], {}, date(2026, 3, 1)))
            table = page(packet.numbers(r, {"people": {}}, self.st, state, {}))
        self.assertIn("because they have no boxes to type in", how)
        self.assertLess(how.index("Print the forms."), how.index("write in the numbers"))
        self.assertIn("Certified mail is slower there.", how)
        for text in ("Type in the numbers", "locks", "USPS Certified Mail"):
            self.assertNotIn(text, how)
        self.assertIn("Write this", table)
        self.assertNotIn("Type this", table)
        self.assertIn("Type in the numbers", self.pages[self.at])

    def test_nobody_mails_the_list(self):
        self.assertIn("no Illinois form", self.pages[self.at])
        self.assertNotIn("Illinois forms to mail", self.pages[0])
        self.assertIn("Illinois numbers to copy", self.pages[0])
        self.assertTrue(all("Do not mail this page" in t for t in self.pages[self.at:]))
        self.assertNotIn("000-12-3456", " ".join(self.pages[self.at:]))


if __name__ == "__main__":
    unittest.main()
