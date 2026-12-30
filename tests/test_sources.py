"""sort_documents.py, spreadsheet masking and the TurboTax file. Every document here is made up."""
import contextlib
import copy
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/do-my-taxes/scripts"
sys.path.insert(0, str(SCRIPTS))
from reportlab.pdfgen import canvas  # noqa: E402

import engine  # noqa: E402
import export  # noqa: E402
import income  # noqa: E402
import redact  # noqa: E402
import sort_documents as s  # noqa: E402

FAKE_SSN = "000-12-3456"


def pdf(path, *lines):
    c = canvas.Canvas(str(path))
    for i, line in enumerate(lines):
        c.drawString(40, 780 - 14 * i, line)
    c.save()


class Folder(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def run_it(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["sort_documents.py", str(self.dir), *args]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = s.main()
        return code, out.getvalue(), err.getvalue()

    def test_sorts_and_never_prints_contents(self):
        pdf(self.dir / "a.pdf", "Form W-2 Wage and Tax Statement 2025", f"Employee SSN {FAKE_SSN}", "Wages 58123.45")
        shutil.copy(self.dir / "a.pdf", self.dir / "b.pdf")
        pdf(self.dir / "broker.pdf", "2025 Consolidated 1099 CORRECTED", "Form 1099-DIV Dividends and Distributions",
            "Form 1099-B Proceeds from Broker and Barter Exchange Transactions")
        pdf(self.dir / "old.pdf", "Form 1099-INT Interest Income 2023", "Some Bank and Trust")
        pdf(self.dir / "gig.pdf", "Form 1099-NEC Nonemployee Compensation 2025")
        (self.dir / "photo.jpg").write_bytes(b"x")
        code, out, _ = self.run_it()
        self.assertEqual(code, 0)
        self.assertNotIn("58123", out)
        self.assertNotIn(FAKE_SSN, out)
        self.assertIn("Same file as a.pdf", out)
        self.assertIn("W-2 (1), 1099-DIV (1), 1099-B (1), 1099-NEC (1), 1099-INT (1)", out)
        self.assertIn("never mentions 2025", out)
        self.assertIn("use only the corrected one", out)
        self.assertIn("Covered. Goes in businesses", out)
        self.assertIn("A picture", out)

    def test_private_number_in_a_file_name(self):
        (self.dir / f"w2 {FAKE_SSN}.txt").write_text("Form W-2 Wage and Tax Statement 2025")
        self.assertNotIn(FAKE_SSN, self.run_it()[1])

    def test_missing_forms_come_from_last_year(self):
        pdf(self.dir / "a.pdf", "Form W-2 Wage and Tax Statement 2025")
        with tempfile.TemporaryDirectory() as other:
            prior = Path(other) / "prior-year.json"
            prior.write_text(json.dumps({"totals": {"wages": 1, "ordinary_dividends": 5, "mortgage_interest": 9, "taxable_interest": 0}}))
            out = self.run_it("--prior", str(prior))[1]
            self.assertIn("none are here: 1099-DIV, 1098.", out)
            prior.write_text("[]")
            self.assertEqual(self.run_it("--prior", str(prior))[0], 2)

    def test_our_own_files_and_damaged_files(self):
        (self.dir / "2025-tax-packet.pdf").write_bytes(b"secret")
        (self.dir / "broken.pdf").write_bytes(b"%PDF-1.4 nope")
        code, out, _ = self.run_it()
        self.assertEqual(code, 0)
        self.assertNotIn("tax-packet", out)
        self.assertIn("damaged", out)

    def test_a_transcript_is_not_an_income_form(self):
        self.assertEqual(s.identify("Form 1040 Tax Return Transcript W-2 wage and tax statement")[0][0], "IRS Tax Return Transcript")

    def test_every_key_it_names_is_real(self):
        text = " ".join(advice for _, _, advice in s.FORMS.values())
        for key in re.findall(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b", text):
            self.assertTrue(key in engine.SCREENING or key in income.REQUIRED or key == "itemized_deductions", key)
        guide = (ROOT / "skills/do-my-taxes/references/sources.md").read_text(encoding="utf-8")
        self.assertIn("never change", guide)


class Spreadsheets(unittest.TestCase):
    def test_numbers_under_a_private_heading_are_hidden_on_every_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bank.csv"
            path.write_text("Date,Account Number,Payee,Amount\n" + "2025-01-02,1234567,Shop,1250.75\n" * 40)
            text = redact.redact(redact.read(path)[0])
        self.assertNotIn("1234567", text)
        self.assertEqual(text.count("1250.75"), 40)

    def test_account_names_stay(self):
        self.assertIn("Checking", redact.mask_columns("Account,Amount\nChecking,5\n", ","))


class TurboTax(unittest.TestCase):
    def setUp(self):
        self.ret = json.loads((ROOT / "examples/family.json").read_text(encoding="utf-8"))

    def build(self):
        ret = copy.deepcopy(self.ret)
        text, by_hand = export.turbotax_txf(ret, engine.compute(ret), date(2026, 3, 1))
        head, *records = text.replace("\r\n", "\n").split("^\n")
        self.assertEqual(head.splitlines(), ["V042", "A1040.md", "D03/01/2026"])
        self.assertEqual(records.pop(), "")
        out = []
        for r in records:
            lines = r.splitlines()
            self.assertRegex(" ".join(x[0] for x in lines), r"^T N C L ")
            out.append((lines[0], lines[1][1:], lines[2], lines[3], lines[4:]))
        return out, by_hand

    def test_amounts_and_signs(self):
        records, _ = self.build()
        by = {(n, c, l): f for _, n, c, l, f in records}
        self.assertEqual(by["460", "C1", "L1"], ["$78250.40"])
        self.assertEqual(by["461", "C1", "L1"], ["$-6120.00"])
        self.assertEqual(by["506", "C2", "L1"], ["$41200.00"])
        self.assertEqual(by["513", "C2", "L1"], ["PSample Diner"])
        self.assertEqual(by["287", "C1", "L1"], ["$812.33", "PExample Credit Union"])
        self.assertEqual(by["288", "C1", "L1"], ["$940.10", "PUS Treasury bills"])
        self.assertEqual(by["488", "C1", "L1"], ["$120.00", "PExample Brokerage"])

    def test_sales_follow_the_specification(self):
        base = {"broker": "B", "on_1099b": True, "basis_reported_to_irs": True, "acquired": "2025-01-05", "sold": "2025-10-01"}
        self.ret["sales"] = [
            dict(base, term="short", proceeds=1300, cost=1500, wash_sale_loss=200, description="50 QCOM"),
            dict(base, term="short", proceeds=2000, cost=1000, basis_reported_to_irs=False, description="20 X"),
            dict(base, term="short", proceeds=2000, cost=0, correct_cost=1900, description="RSU"),
            dict(base, term="long", proceeds=10, cost=5)]
        records, by_hand = self.build()
        sales = [(t, n, f) for t, n, _, _, f in records if f[0].startswith("P") and len(f) == 6]
        self.assertEqual(sales, [
            ("TD", "321", ["P50 QCOM", "D01/05/2025", "D10/01/2025", "$1500.00", "$1300.00", "$200.00"]),
            ("TD", "711", ["P20 X", "D01/05/2025", "D10/01/2025", "$1000.00", "$2000.00", "$"])])
        self.assertTrue(any("1 Form 8949 row" in x for x in by_hand))
        self.assertTrue(any("broker totals" in x for x in by_hand))

    def test_a_payer_name_cannot_break_the_file(self):
        self.ret["interest"][0]["payer"] = "Bad^\nN460\n$9 Ünion"
        records, _ = self.build()
        self.assertEqual(sum(n == "460" for _, n, *_ in records), 1)

    def test_deductions_are_negative(self):
        self.ret["itemized_deductions"] = {"charity_cash": 300, "mortgage_interest": 9000.5, "mortgage_within_limits": True, "sales_tax": 5}
        records, by_hand = self.build()
        by = {n: f for _, n, _, _, f in records}
        self.assertEqual((by["280"], by["283"]), (["$-300.00"], ["$-9000.50"]))
        self.assertIn("sales tax", by_hand)


if __name__ == "__main__":
    unittest.main()
