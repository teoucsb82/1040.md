"""tracing.py: where every number came from. Every person and document here is made up."""
import copy
import csv
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import export  # noqa: E402
import prepare  # noqa: E402
import sort_documents  # noqa: E402
import tracing  # noqa: E402
from export import Row  # noqa: E402


def example(name="family"):
    return json.loads((ROOT / f"examples/{name}.json").read_text(encoding="utf-8"))


class PrintedLines(unittest.TestCase):
    def test_same_lines_as_the_csv(self):
        for name in ("family", "reseller", "states/ut"):
            with self.subTest(name):
                result = engine.compute(example(name))
                sheet = list(csv.reader(io.StringIO(export.line_sheet(result))))[1:]
                rows = export.rows(result)
                self.assertEqual([(r.form + (f" #{r.copy}" if r.copy else ""), str(r.line), r.label, str(r.value)) for r in rows], [tuple(x) for x in sheet])

    def test_section_says_whose_line_it_is(self):
        rows = export.rows(engine.compute(example("states/ut")))
        self.assertEqual({r.section for r in rows}, {"federal", "UT"})
        self.assertEqual({r.section for r in rows if r.form == "Form TC-40"}, {"UT"})

    def test_two_businesses_are_told_apart(self):
        ret = example("reseller")
        ret["businesses"].append(dict(ret["businesses"][0], what="Repairs", code="811490"))
        rows = export.rows(engine.compute(ret))
        self.assertEqual({r.copy for r in rows if r.form == "Schedule C"}, {1, 2})
        self.assertEqual({r.copy for r in rows if r.form == "Form 1040"}, {0})


def bare():
    """The Utah example, before anybody wrote down a document."""
    ret = example("states/ut")
    for x in ret["w2s"] + ret["interest"]:
        x.pop("document", None)
    return ret


class Documents(unittest.TestCase):
    def ret(self, **changes):
        return dict(bare(), **changes)

    def test_a_document_covers_everything_in_its_entry(self):
        ret = self.ret()
        ret["w2s"][0]["document"] = "w2.pdf"
        self.assertEqual(tracing.document(ret, "w2s[1].box1"), "w2.pdf")
        self.assertEqual(tracing.document(ret, "w2s[1].state[1].tax"), "w2.pdf")
        self.assertIsNone(tracing.document(ret, "w2s[2].box1"))

    def test_the_closest_place_wins(self):
        ret = self.ret(documents={"utah": "a.pdf", "utah.use_tax": "none"})
        self.assertEqual(tracing.document(ret, "utah.use_tax"), "none")
        self.assertEqual(tracing.document(ret, "utah.my529_credit"), "a.pdf")
        self.assertIsNone(tracing.document(ret, "filing_status"))

    def test_a_mistyped_place_stops(self):
        for place in ("utah.usetax", "w2s[9]", "utah.use"):
            with self.subTest(place), self.assertRaises(engine.InputError) as stop:
                engine.compute(self.ret(documents={place: "b.pdf"}))
            self.assertIn(place, str(stop.exception))

    def test_a_document_has_to_be_a_name(self):
        for bad in ("", 5, None, ["a.pdf"]):
            with self.subTest(bad), self.assertRaises(engine.InputError):
                engine.compute(self.ret(documents={"utah": bad}))
        ret = self.ret()
        ret["w2s"][0]["document"] = 5
        with self.assertRaises(engine.InputError):
            engine.compute(ret)

    def test_the_numbers_stay_the_same(self):
        ret = self.ret(documents={"utah": "a.pdf"})
        ret["w2s"][0]["document"] = "none"
        self.assertEqual(export.line_sheet(engine.compute(ret)), export.line_sheet(engine.compute(self.ret())))

    def test_inputs(self):
        ret = self.ret(documents={"utah": "a.pdf"})
        ret["w2s"][0]["document"] = "w2.pdf"
        engine.compute(ret)
        places = tracing.inputs(ret)
        self.assertEqual(places["w2s[1].box1"], 36000)
        self.assertEqual(places["w2s[2].state[1].tax"], 400.4)
        self.assertFalse([p for p in places if "document" in p or "._" in p])
        self.assertEqual(tracing.pattern("w2s[12].state[1].tax"), "w2s[].state[].tax")

    def test_tax_withheld_for_any_state(self):
        self.assertTrue(tracing.fits("interest[].new_york_withheld", "interest[].{state}_withheld"))
        self.assertFalse(tracing.fits("interest[].federal_withheld", "interest[].{state}_withheld"))
        self.assertTrue(tracing.fits("adjustments.ira.spouse.roth", "adjustments.ira"))
        self.assertFalse(tracing.fits("adjustments.iraq", "adjustments.ira"))

    def test_private_numbers_in_a_file_name(self):
        ret = self.ret()
        ret["w2s"][0]["document"] = "w2 000-12-3456.pdf"
        for bad in (ret, self.ret(documents={"utah": "scan 000-12-3456.pdf"})):
            with self.assertRaises(engine.InputError) as stop:
                prepare.stop_if_private(bad)
            self.assertNotIn("3456", str(stop.exception))


def row(line, value, form="F", copy=0, section="XX", label=""):
    return Row(section, form, copy, line, label, value)


class Formulas(unittest.TestCase):
    def redo(self, how, *rows, **where):
        return tracing.redo(tracing.table(rows), row("9", 0, **where), {"how": how})

    def test_arithmetic(self):
        self.assertEqual(self.redo("6 - 7 - 8", row("6", 100), row("7", 30), row("8", 20)), 50)
        self.assertEqual(self.redo("6 - (7 - 8)", row("6", 100), row("7", 30), row("8", 20)), 90)
        self.assertEqual(self.redo("max(0, 6 - 7)", row("6", 10), row("7", 30)), 0)
        self.assertEqual(self.redo("min(6, 7, 8a) + 6", row("6", 10), row("7", 30), row("8a", 4)), 14)

    def test_a_line_that_is_not_printed_is_zero(self):
        self.assertEqual(self.redo("6 - 7", row("6", 10)), 10)

    def test_other_forms(self):
        self.assertEqual(self.redo("[G:31]", row("31", 500, "G", 1), row("31", -200, "G", 2)), 300)
        self.assertEqual(self.redo("[Form 1040:11a]", row("11a", 7, "Form 1040", section="federal")), 7)

    def test_a_federal_form_with_the_same_name(self):
        both = row("1", 5, "Schedule A"), row("1", 9, "Schedule A", section="federal")
        self.assertEqual(self.redo("[Schedule A:1]", *both), 5)
        self.assertEqual(self.redo("[federal Schedule A:1]", *both), 9)

    def test_each_copy_reads_its_own_lines(self):
        both = row("6", 100, copy=1), row("6", 40, copy=2), row("7", 1, copy=1)
        self.assertEqual(self.redo("6 - 7", *both, copy=2), 40)

    def test_the_first_page_adds_up_the_pages_for_each_student(self):
        rows = row("30", 100, "Form 8863, Ana", section="federal"), row("30", 50, "Form 8863, Leo", section="federal"), row("7", 3, "Form 8863", section="federal")
        self.assertEqual(self.redo("30", *rows, form="Form 8863", section="federal"), 150)
        self.assertEqual(self.redo("30 + 7", *rows, form="Form 8863, Leo", section="federal"), 53)

    def test_payers_on_one_line_add_up(self):
        self.assertEqual(self.redo("1", row("1", 5, label="A"), row("1", 6, label="B")), 11)

    def test_a_line_that_is_text(self):
        """Some lines are a rate, such as .0202."""
        rows = [export.Row("IN", "CT-40", 0, "2A", "Rate", ".0202"), export.Row("IN", "CT-40", 0, "3", "Tax", 5)]
        self.assertEqual(next(iter(tracing.table(rows)["IN", "CT-40"].values())), {"2A": ".0202", "3": 5})
        self.assertEqual(tracing.redo(tracing.table(rows), rows[1], {"how": "[CT-40:2A]"}), ".0202")

    def test_names_with_spaces(self):
        self.assertEqual(self.redo("[:6a (number of children)]", row("6a (number of children)", 2)), 2)

    def test_a_sentence_is_not_redone(self):
        self.assertIsNone(tracing.redo({}, row("9", 0), {"say": "From the tax table"}))

    def test_nothing_else_is_a_formula(self):
        for bad in ('__import__("os")', "6 * 7", "6 -", "", "6 7", "max(6)", "(6", "6)", "-6", "max 6", "6; 7"):
            with self.subTest(bad), self.assertRaises(ValueError):
                tracing.parse(bad)


class Following(unittest.TestCase):
    LISTS = {"federal": {"Form 1040": {"1a": {"say": "All pay", "from": ["w2s[].box1"]}, "11a": {"how": "1a - 10"}, "10": {"say": "IRA", "from": ["adjustments.ira"]}}},
             "XX": {"F": {"1": {"how": "[Form 1040:11a]"}, "2": {"say": "Table", "lines": ["1"], "from": ["filing_status"]}, "3": {"how": "4"}, "4": {"how": "3"}, "5": {"how": "77"}}}}

    def test_from_a_state_back_to_the_w2(self):
        self.assertEqual(tracing.back_to(self.LISTS, "XX", "F", "2"), {"w2s[].box1", "adjustments.ira", "filing_status"})

    def test_a_circle(self):
        with self.assertRaisesRegex(ValueError, "circle"):
            tracing.back_to(self.LISTS, "XX", "F", "3")

    def test_a_line_nobody_wrote_up(self):
        with self.assertRaisesRegex(ValueError, "77"):
            tracing.back_to(self.LISTS, "XX", "F", "5")

    def test_every_return_is_listed_or_not_yet(self):
        from states import STATES
        for section in ("federal", *STATES):
            with self.subTest(section):
                self.assertIsNotNone(tracing.load_list(2025, section))


RULE = {"source": "instructions", "page": 7, "quote": "made up words here"}
FEDERAL = {"Form 1040": {"1a": {"say": "Box 1 of every W-2, added up", "from": ["w2s[].box1"], "rule": RULE},
                         "2b": {"say": "All the interest", "from": ["interest[].amount"], "rule": RULE},
                         "9": {"how": "1a + 2b", "rule": RULE},
                         "11a": {"how": "max(0, 9 - 10)", "rule": RULE},
                         "12e": {"say": "By filing status", "from": ["filing_status", "taxpayer.blind", "taxpayer.birth_date"], "rule": dict(RULE, section="3", page=None)}}}
UTAH = {"Form TC-40": {"4": {"how": "[Form 1040:11a]", "rule": RULE}}}


class Pdf(unittest.TestCase):
    def text(self, ret, **lists):
        lists = {"federal": FEDERAL, "UT": UTAH, **lists}
        with mock.patch.object(tracing, "load_list", lambda year, section: lists.get(section)):
            pdf = tracing.build(ret, engine.compute(ret))
        self.links = {a.get_object().get("/A", {}).get("/URI") for p in PdfReader(io.BytesIO(pdf)).pages for a in p.get("/Annots") or []}
        return re.sub(r"\s+", " ", " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages))

    def ret(self):
        ret = bare()
        ret["w2s"][0]["document"] = "w2-hospital.pdf"
        ret["w2s"][1]["document"] = "none"
        return ret

    def test_a_line_from_top_to_bottom(self):
        text = self.text(self.ret())
        self.assertIn("Don't mail it", text)
        self.assertIn("Box 1 of every W-2, added up", text)
        self.assertIn("W-2 #1 Example Hospital, box 1: $36,000 (w2-hospital.pdf)", text)
        self.assertIn("W-2 #2 Sample Diner, box 1: $24,000 (NO DOCUMENT)", text)
        self.assertIn("1099-INT #1 Example Credit Union, amount: $62.33 (NOT RECORDED)", text)
        self.assertIn("line 1a + line 2b", text)
        self.assertIn("the larger of 0 and (line 9 - line 10)", text)
        self.assertIn("Form 1040 line 11a", text)
        self.assertIn('"made up words here"', text)
        self.assertIn("PDF page 7", text)
        self.assertIn("section 3", text)
        self.assertIn("https://files.tax.utah.gov/tax/forms/2025/tc-40inst.pdf#page=7", self.links)

    def test_facts_are_shown_but_need_no_document(self):
        text = self.text(self.ret())
        self.assertIn("filing status: mfj", text)
        self.assertIn("taxpayer, blind: no", text)
        self.assertNotIn("blind: no (", text)

    def test_a_total_shows_amounts_and_not_facts(self):
        federal = {"Form 1040": dict(FEDERAL["Form 1040"], **{"1a": {"say": "Pay", "from": ["w2s[].box1", "w2s[].owner", "tax_year"], "rule": RULE}, "9": {"how": "1a + 2b + 3a", "rule": RULE},
                                                              "3a": {"say": "Not on this return", "from": ["w2s[].box3"], "rule": RULE}})}
        text = self.text(self.ret(), federal=federal)
        self.assertIn("tax year: 2025", text)
        self.assertNotIn("2025 (NOT", text)
        self.assertEqual(text.count("owner: spouse"), 1)                             # on line 1a, and not again on line 9
        self.assertGreater(text.count("Sample Diner, box 1"), 2)
        self.assertEqual(tracing.back_to({"federal": federal}, "federal", "Form 1040", "9", only={("federal", "Form 1040", "1a")}), {"w2s[].box1", "w2s[].owner", "tax_year"})

    def test_counts_and_names(self):
        kids = {"say": "Children", "from": ["dependents[].first", "dependents[].months_lived_with_you"], "count": True, "rule": dict(RULE, source="form_tc_40")}
        text = self.text(self.ret(), UT={"Form TC-40": {"2a": kids}})
        self.assertRegex(text, r"Dependents 16 or younger 2 How")
        self.assertIn("From: Dependent #1 Ana Dependent #1 Ana, months lived with you: 12 Dependent #2 Leo", text)
        self.assertIn("Form TC 40, PDF page", text)
        self.assertEqual(tracing.source_name("schedule_d_form"), "Schedule D form")

    def test_the_list_of_numbers_without_a_document(self):
        first = self.text(self.ret()).split("Form 1040 ")[0]
        self.assertIn("Sample Diner, box 1", first)
        self.assertIn("Example Credit Union", first)
        self.assertNotIn("Example Hospital", first)
        self.assertNotIn("box 2", first)            # it isn't behind any line that's written up here
        ret = bare()
        self.assertIn("Nobody wrote down where any of these numbers came from", self.text(ret))
        ret["documents"] = {k: "all.pdf" for k in ("w2s", "interest")}
        self.assertIn("Every number behind these lines has a document", self.text(ret))

    def test_two_w2s_from_one_employer(self):
        ret = self.ret()
        ret["w2s"][1]["employer"] = "Example Hospital"
        text = self.text(ret)
        self.assertIn("W-2 #1 Example Hospital, box 1: $36,000", text)
        self.assertIn("W-2 #2 Example Hospital, box 1: $24,000", text)

    def test_only_one_of_a_kind_has_no_number(self):
        ret = self.ret()
        ret["interest"] = ret["interest"][:1]
        self.assertIn("1099-INT Example Credit Union, amount", self.text(ret))

    def test_lines_that_came_to_nothing_share_a_row(self):
        text = self.text(self.ret())
        self.assertRegex(text, r"Lines that came to \$0 Form 1040: [^:]*3a, 3b")
        self.assertNotIn("Line 3a", text)

    def test_a_row_for_one_payer_shows_only_that_payer(self):
        ret = self.ret()
        ret["interest"][0]["amount"] = 2000
        text = self.text(ret, federal=dict(FEDERAL, **{"Schedule B": {"1": {"say": "From this payer", "from": ["interest[].amount"], "rule": RULE}}}))
        part = text[text.index("Schedule B"):text.index("Form 1040 Line")]
        rows = part.split("Line 1: ")[1:]
        self.assertEqual(len(rows), 2)
        self.assertIn("$2,000", rows[0])
        self.assertNotIn("Treasury", rows[0])
        self.assertNotIn("Credit Union", rows[1])

    def test_each_business_shows_only_its_own(self):
        ret = example("reseller")
        ret["businesses"].append(dict(ret["businesses"][0], what="Repairs", code="811490"))
        text = self.text(ret, federal={"Schedule C": {"1": {"say": "Sales", "from": ["businesses[].gross_receipts"], "rule": RULE}}})
        first, second = text[text.index("Schedule C #1"):].split("Schedule C #2")[:2]
        self.assertIn("Business #1", first)
        self.assertNotIn("Business #2", first)
        self.assertIn("Business #2 Repairs", second)
        self.assertNotIn("Business #1", second.split("Schedule SE")[0])

    def test_columns_read_like_the_form(self):
        self.assertEqual(tracing.in_words(tracing.parse("1a_d - 1a_e")), "line 1a, column (d) - line 1a, column (e)")
        self.assertEqual(tracing.in_words(tracing.parse("[:11 column b]")), "line 11, column (b)")

    def test_strange_names(self):
        ret = self.ret()
        ret["w2s"][0].update(document="a & b <1>.pdf", employer="X <b> & Sons")
        text = self.text(ret)
        self.assertIn("(a & b <1>.pdf)", text)
        self.assertIn("X <b> & Sons", text)

    def test_long_lists_are_cut_short(self):
        ret = self.ret()
        ret["interest"] = [{"payer": f"Bank {i}", "owner": "joint", "amount": 10} for i in range(1, 14)]
        self.assertIn("and 7 more, shown on the lines it uses", self.text(ret))      # 2 W-2s and 13 banks behind line 9
        self.assertIn("Bank 13", self.text(ret))                                     # all of them on their own line

    def test_a_state_that_stopped(self):
        ret = self.ret()
        ret["states"][0]["residency"] = "part_year"
        text = self.text(ret)
        self.assertIn("UT", text)
        self.assertIn("Part-year residents", text)

    def test_more_answers_than_fit_on_a_page(self):
        r = example("retiree")
        one = dict(r["retirement_income"][0], charity_direct=0, box1=1000, box2a=1000)
        r["retirement_income"] = [dict(one, payer=f"Example Fund With a Fairly Long Name, Number {i}", document=f"a-long-file-name-for-fund-{i}.pdf") for i in range(40)]
        tracing.build(r, engine.compute(copy.deepcopy(r)))

    def test_an_answer_that_is_also_in_the_label(self):
        """"rentals #1, months: 1" has to keep its label."""
        r = json.loads((ROOT / "examples/states/mi.json").read_text())
        r["michigan"]["property_tax_credit"].update(homes=[dict(r["michigan"]["property_tax_credit"]["homes"][0], days=335)], rentals=[{"kind": "regular", "months": 1, "monthly_rent": 900, "address": "1 Example Street, Lansing, MI 48933", "landlord": "Example Homes"}])
        result = engine.compute(copy.deepcopy(r))
        self.assertEqual(result["state_stops"], {})
        pages = PdfReader(io.BytesIO(tracing.build(r, result))).pages
        self.assertIn("months: 1", " ".join(p.extract_text() for p in pages))

    def test_a_long_sum_is_quick(self):
        """Each step used to work out the one before it twice, so Maryland's 26 terms took a minute."""
        how = " + ".join(str(n) for n in range(1, 61))
        self.assertEqual(tracing.in_words(tracing.parse(how)), " + ".join(f"line {n}" for n in range(1, 61)))
        self.assertEqual(tracing.in_words(tracing.parse("1 - (2 - 3)")), "line 1 - (line 2 - line 3)")

    def test_every_example_makes_a_pdf(self):
        for path in sorted((ROOT / "examples/states").glob("*.json")):
            ret = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(path.stem):
                self.assertTrue(tracing.build(ret, engine.compute(copy.deepcopy(ret))).startswith(b"%PDF"))

    def test_a_line_without_an_entry_never_blocks_the_return(self):
        text = self.text(self.ret(), federal={"Form 1040": {"1a": FEDERAL["Form 1040"]["1a"], "9": {"how": "1a + 2b", "rule": RULE}}})
        self.assertIn("Not written up yet", text)

    def test_a_formula_that_does_not_fit_says_so(self):
        text = self.text(self.ret(), federal={"Form 1040": dict(FEDERAL["Form 1040"], **{"9": {"how": "1a", "rule": RULE}})})
        self.assertIn("These lines give $60,000, not $60,102. Check this one", text)

    def test_prepare_writes_it_only_for_a_return_to_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            ret = example("single")
            ret["states"] = []
            path = Path(tmp) / "return.json"
            path.write_text(json.dumps(ret), encoding="utf-8")
            with mock.patch.object(sys, "argv", ["prepare.py", str(path), "--out", tmp]), redirect_stdout(io.StringIO()):
                self.assertEqual(prepare.main(), 0)
            made = Path(tmp) / "2025-where-numbers-came-from.pdf"
            self.assertTrue(made.exists())
            self.assertTrue(sort_documents.SKIP.search(made.name))

    def test_no_tracing_pdf_for_a_draft(self):
        ret = example("single")
        ret.update(states=[], tax_year=2026)
        ret["taxpayer"]["citizen_or_authorized_to_work"] = True
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "return.json"
            path.write_text(json.dumps(ret), encoding="utf-8")
            with mock.patch.object(sys, "argv", ["prepare.py", str(path), "--out", tmp]), redirect_stdout(io.StringIO()):
                self.assertEqual(prepare.main(), 0)
            self.assertEqual([p.name for p in Path(tmp).glob("*.pdf")], ["2026-DRAFT-do-not-file.pdf"])

    def test_an_error_here_never_costs_them_the_packet(self):
        ret = example("single")
        ret["states"] = []
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "return.json"
            path.write_text(json.dumps(ret), encoding="utf-8")
            with mock.patch.object(sys, "argv", ["prepare.py", str(path), "--out", tmp]), mock.patch.object(tracing, "build", side_effect=ValueError("x")), redirect_stdout(io.StringIO()) as said:
                self.assertEqual(prepare.main(), 0)
            self.assertTrue((Path(tmp) / "2025-tax-packet.pdf").exists())
            self.assertIn("Couldn't write 2025-where-numbers-came-from.pdf", said.getvalue())


class RightSource(unittest.TestCase):
    """A line lists its own person's, payer's or item's answers, and nobody else's."""
    def of(self, ret, start, n=0):
        """What's under From on the nth line that starts this way."""
        pdf = tracing.build(ret, engine.compute(ret))
        text = re.sub(r"\s+", " ", " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages))
        return text.split(start)[n + 1].split("Rule:")[0]

    def test_only_the_spouse_is_self_employed(self):
        ret = example()
        ret.update(businesses=[dict(example("reseller")["businesses"][0], owner="spouse")], qbi_loss_carryforward=0)
        text = self.of(ret, "Line 8a: Wages already taxed")
        self.assertIn("W-2 #2", text)
        self.assertNotIn("W-2 #1", text)

    def test_payers_with_similar_or_the_same_names(self):
        ret = example("single")
        ret["interest"] = [{"payer": "Ally", "amount": 1000}, {"payer": "Ally Invest", "amount": 900}, {"payer": "Ally", "amount": 300}]
        for n in (1, 2, 3):
            text = self.of(ret, "Line 1: Ally", n - 1)
            self.assertEqual([k for k in (1, 2, 3) if f"1099-INT #{k}" in text], [n])

    def test_part_v_and_miles(self):
        text = self.of(example("reseller"), "Line Part V: Shipping and postage")
        self.assertIn("other expenses #1", text)
        self.assertNotIn("other expenses #2", text)
        self.assertRegex(self.of(example("reseller"), "Line 44a: Business miles"), "^ 640 ")

    def test_long_term_sales_leave_out_short_term_ones(self):
        ret = example("single")
        ret["sales"] = [{"broker": "B", "description": f"s{i}", "term": term, "proceeds": 1000 + i, "cost": 500, "on_1099b": True, "basis_reported_to_irs": True} for i, term in enumerate(("short", "long"), 1)]
        text = self.of(ret, "Line 8a, column (d)")
        self.assertIn("Sale #2", text)
        self.assertNotIn("Sale #1", text)

    def test_a_limit_does_not_hide_a_second_w2(self):
        """Massachusetts line 11a stops at 2,000. Both of the taxpayer's W-2s count toward it, and the spouse's doesn't."""
        ret = json.loads((ROOT / "examples/states/ma.json").read_text(encoding="utf-8"))
        mine = next(w for w in ret["w2s"] if w["owner"] == "taxpayer")
        hers = next(w for w in ret["w2s"] if w["owner"] == "spouse")
        ret["w2s"] = [mine, dict(mine, employer="Second Job", box1=3000, box3=3000, box4=186, box5=3000, box6=43.5), hers]
        text = self.of(ret, "Line 11a: Your Social Security")
        self.assertIn("W-2 #1", text)
        self.assertIn("W-2 #2", text)
        self.assertNotIn("W-2 #3", text)

    def test_a_number_of_people_is_not_dollars(self):
        self.assertEqual(tracing.shown("rhode_island.property_tax_relief.people", 3), "3")
        for place in ("louisiana.vehicles[0].model_year", "louisiana.child_care_stars.dependent 1", "louisiana.credits.child_care_staff.taxpayer",
                      "missouri.property_tax_credit.rentals[0].others_sharing", "oklahoma.homeschool[0].expenses[0].type"):
            self.assertNotIn("$", tracing.shown(place, 4))
        self.assertEqual(tracing.shown("delaware.itemized_split", 40), "40%")
        self.assertEqual(tracing.shown("retirement_income[0].exempt_percent", 33.33), "33.33%")
        self.assertEqual(tracing.shown("rhode_island.property_tax_relief.rent", 900), "$900")

    def test_miles_and_square_feet_need_a_record(self):
        ret = example("reseller")
        ret["documents"] = {**{k: "all.pdf" for k, v in ret.items() if isinstance(v, (dict, list)) and v}, "businesses[1].vehicle": "none"}
        pdf = tracing.build(ret, engine.compute(ret))
        text = re.sub(r"\s+", " ", " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages))
        self.assertNotIn("Every number behind these lines has a document", text)
        self.assertIn("business miles #1: 640 (NO DOCUMENT)", text)

    def test_account_numbers_in_file_names(self):
        for name, want in (("scan 000_12_3456 acct-000123456789.pdf", "scan #######3456 acct-########6789.pdf"), ("w2-20250131.pdf", "w2-20250131.pdf"), ("1099-2025.pdf", "1099-2025.pdf")):
            self.assertEqual(tracing.paper({"w2s": [{"box1": 1, "document": name}]}, "w2s[1].box1"), want)

    def test_what_the_form_calls_a_line(self):
        for line, want in (("s2a-1", "1, column (A)"), ("s2-8", "8"), ("23a_income", "23a"), ("1a_d", "1a, column (d)"), ("16b", "16b")):
            self.assertEqual(tracing.line_name(line), want)

    def test_an_empty_section_can_have_a_document(self):
        tracing.check_documents({"adjustments": {}, "documents": {"adjustments": "x.pdf"}})
        with self.assertRaises(engine.InputError):
            tracing.check_documents({"adjustments": {}, "documents": {"adjustment": "x.pdf"}})


class FormNames(unittest.TestCase):
    def test_a_page_for_each_person_or_business(self):
        for form, want in (("Form 8863, Ana", ("Form 8863", "Ana")), ("Schedule C, Repairs (2)", ("Schedule C", "Repairs (2)")), ("Schedule CS, Ana Sample", ("Schedule CS", "Ana Sample")),
                           ("Form 1, Schedule 1", ("Form 1, Schedule 1", 0)), ("Form 140, page 3", ("Form 140, page 3", 0)), ("Form 1", ("Form 1", 0))):
            self.assertEqual(tracing.form_and_copy(export.Row("XX", form, 0, "1", "", 5)), want)


if __name__ == "__main__":
    unittest.main()
