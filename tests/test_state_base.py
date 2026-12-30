"""What states/base.py gives every state, tried on a made-up state."""
import sys
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "do-my-taxes" / "scripts"))
import pdfkit
from common import InputError, Unsupported
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from states import base


class Sample(base.State):
    CODE, NAME, KEY, SAME_TAX = "SA", "Sample", "sample", ("NX",)


S = Sample()
COUPLE = {"taxpayer": {}, "spouse": {}}


class Helpers(unittest.TestCase):
    def stops(self, kind, words, f, *args, **more):
        with self.assertRaises(kind) as e:
            f(*args, **more)
        self.assertIn(words, str(e.exception))


class Arithmetic(Helpers):
    def test_a_percent_from_the_data_file_is_exact(self):
        self.assertEqual(base.percent(1000, 4.25), 43)          # 42.50 rounds up
        self.assertEqual(base.percent(D("200"), 6.75), 14)      # 13.50
        self.assertEqual(base.percent(10_000, "3.07"), 307)

    def test_up_to_uses_the_first_row_the_amount_does_not_go_over(self):
        rows = [[100, 5], [200, 9]]
        self.assertEqual([base.up_to(rows, x, 0) for x in (100, 101, 200, 201)], [5, 9, 9, 0])

    def test_under_uses_the_first_row_the_amount_is_below(self):
        rows = [[100, 5], [200, 9]]
        self.assertEqual([base.under(rows, x, 0) for x in (99, 100, 199, 200)], [5, 9, 9, 0])

    def test_the_use_tax_table_takes_a_percent_with_decimals(self):
        table = {"rows": [[1000, 1], [2000, 3]], "percent_above": 0.0675}
        self.assertEqual([S.use_tax({"use_tax": "table"}, x, table) for x in (-50, 1000, 2000, 100_000)], [1, 1, 3, 68])
        self.assertEqual(S.use_tax({"use_tax": "table"}, 100_000, dict(table, most=40)), 40)


class Answers(Helpers):
    def test_part_of_has_to_be_answered_and_fit(self):
        self.assertEqual(base.part_of({"x": 40.5}, "x", "thing #1", 100, "Why."), D("40.5"))
        self.stops(InputError, "thing #1: x is missing. Why. Enter 0 if none.", base.part_of, {}, "x", "thing #1", 100, "Why.")
        self.stops(InputError, "more than the whole amount", base.part_of, {"x": 101}, "x", "thing #1", 100, "Why.")

    def test_other_bonds_keeps_the_cents_so_only_the_total_is_rounded(self):
        ret = {"tax_exempt_interest": [{"payer": "A", "amount": 100.6, "sample_exempt": 40.4}, {"payer": "B", "amount": 50, "sample_exempt": 0}]}
        self.assertEqual([(x["payer"], name, taxed) for x, name, taxed in S.other_bonds(ret, "Why.")], [("A", "tax_exempt_interest #1", D("60.2")), ("B", "tax_exempt_interest #2", 50)])
        ret["tax_exempt_interest"][1].pop("sample_exempt")
        self.stops(InputError, "tax_exempt_interest #2: sample_exempt is missing. Why. Sample taxes the rest. Enter 0 if none.", S.other_bonds, ret, "Why.")
        self.assertEqual(S.other_bonds({"tax_exempt_interest": []}, "Why."), [])

    def test_by_person(self):
        self.assertEqual(S.by_person({"pay": {"taxpayer": 400.5, "spouse": 0}}, "pay", COUPLE, "Why."), {"taxpayer": 401})
        self.assertEqual(S.by_person({"pay": {"taxpayer": 400, "spouse": 90}}, "pay", COUPLE, "Why.", 100), {"taxpayer": 100, "spouse": 90})
        self.assertEqual(S.by_person({"pay": {}}, "pay", COUPLE, "Why."), {})
        self.stops(InputError, "sample.pay is missing. Why.", S.by_person, {}, "pay", COUPLE, "Why.")
        self.stops(InputError, "taxpayer or spouse", S.by_person, {"pay": {"Ana": 5}}, "pay", COUPLE, "Why.")

    def test_people_can_be_answered_with_something_that_is_not_money(self):
        self.assertEqual(S.people_in({"area": {"spouse": "Lane"}}, "area", COUPLE, "Why."), {"spouse": "Lane"})

    def test_stop_on(self):
        S.stop_on({"a": False, "b": False}, a="No a.", b="No b.")
        self.stops(Unsupported, "No b.", S.stop_on, {"a": False, "b": True}, a="No a.", b="No b.")
        self.stops(InputError, "a", S.stop_on, {"b": True}, a="No a.", b="No b.")


class Money(Helpers):
    W2S = [{"owner": "taxpayer", "employer": "Mill", "box1": 900, "state": [{"state": "SA", "wages": 900, "tax": 30.3}]},
           {"owner": "spouse", "employer": "Shop", "box1": 500.4, "state": [{"state": "NX", "wages": 500, "tax": 10}]},
           {"owner": "spouse", "employer": "Farm", "box1": 100.2, "state": [{"state": "SA", "wages": 100, "tax": 5}]}]

    def test_withheld_adds_w2s_and_1099s_for_each_person(self):
        ret = {"interest": [{"owner": "spouse", "amount": 80, "sample_withheld": 4.4}]}
        self.assertEqual(S.withheld(ret, {"w2s": self.W2S, "people": COUPLE}), {"taxpayer": D("30.3"), "spouse": D("9.4")})

    def test_someone_with_nothing_withheld_is_still_there(self):
        self.assertEqual(S.withheld({}, {"w2s": [], "people": COUPLE}), {"taxpayer": 0, "spouse": 0})

    def test_wages(self):
        self.assertEqual(S.wages({"w2s": self.W2S}, "spouse"), D("600.6"))

    def test_other_payments(self):
        self.assertEqual(S.extension({}), 0)
        self.assertEqual(S.extension({"extension_payment": 99.5}), 100)
        self.assertEqual(S.last_years_credit({"credit_from_last_year": 12}), 12)
        self.stops(InputError, "sample.credit_from_last_year is missing. It's the part of last year's Sample refund", S.last_years_credit, {})

    def test_tax_withheld_by_a_state_with_an_agreement(self):
        self.assertEqual(S.withheld_elsewhere({"w2s": self.W2S}), [("Shop", "NX")])

    def test_taxed_retirement_leaves_out_rollovers_and_checks_the_total(self):
        ret = {"retirement_income": [{"kind": "ira", "code": "7", "box1": 1000, "box2a": None, "rolled_over": 200, "charity_direct": 100}, {"kind": "pension", "code": "G", "box1": 9000, "box2a": 0}, {"kind": "pension", "code": "7", "box1": 800, "box2a": 600}]}
        F = {"4b": 700, "5b": 600}
        self.assertEqual([(name, taxed) for _, name, taxed in S.taxed_retirement(ret, F)], [("retirement_income #1", 700), ("retirement_income #3", 600)])
        self.stops(Unsupported, "Sample's part can't be worked out", S.taxed_retirement, ret, {"4b": 0, "5b": 600})


class Paper(Helpers):
    def test_sheets_keep_amounts_and_the_lines_that_always_print(self):
        labels = {"Form A": {"1": "Pay", "2": "Tax", "3": "Credit"}, "Form B": {"1": "Gifts"}}
        self.assertEqual(base.line_sheets(labels, {"Form A": {"1": 50, "2": 0, "3": 0}, "Form B": {}}, {"Form A": ("2",)}), {"Form A": {"1": ("Pay", 50), "2": ("Tax", 0)}})

    def test_file_name(self):
        self.assertEqual(base.file_name({"url": "https://x.gov/a/f1.pdf"}), "f1.pdf")
        self.assertEqual(base.file_name({"url": "https://x.gov/doc/17/download", "file": "f2.pdf"}), "f2.pdf")

    def test_ovals_are_filled_in(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "form.pdf"
            c = canvas.Canvas(str(path), pagesize=(200, 200))
            for name, x in (("yes", 20), ("no", 60)):
                c.acroForm.checkbox(name=name, x=x, y=100, size=12)
            c.showPage()
            c.save()
            self.assertEqual({n: states for n, _, states, *_ in pdfkit.widgets(PdfReader(str(path)).pages[0])}, {"yes": ["Yes"], "no": ["Yes"]})
            crossed, filled = (pdfkit.fill(path, {"a": "yes/Yes", "b": "no/Yes"}, {"a": True}, ovals=keys)[0] for keys in ((), ("a", "b")))
            self.assertIn("X", crossed.extract_text())
            self.assertNotIn("X", filled.extract_text())
            curves = [sum(op == b"c" for _, op in page.get_contents().operations) for page in (crossed, filled)]
            self.assertGreater(curves[1], curves[0])


if __name__ == "__main__":
    unittest.main()
