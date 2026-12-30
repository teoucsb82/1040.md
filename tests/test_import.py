"""The transcript importer and redact.py, against made-up PDFs built here. No real transcript is used."""
import contextlib
import io
import json
import os
import re
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/do-my-taxes/scripts"
sys.path.insert(0, str(SCRIPTS))
from pypdf import errors  # noqa: E402
from reportlab.lib.pdfencrypt import StandardEncryption  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

import import_transcript as t  # noqa: E402
import prepare  # noqa: E402
import redact  # noqa: E402

SECRETS = ("SAMP", "EXAM", "1234 E", "999999999999", "XXX-XX", "0000")
SINGLE = {
    "wages": 58000, "taxable_interest": 120, "tax_exempt_interest": 0, "ordinary_dividends": 0, "qualified_dividends": 0,
    "state_refunds": 0, "business_income": 0, "capital_gain_or_loss": 0, "ira_distributions": 0, "pensions_and_annuities": 0,
    "rental_partnership_estate": 0, "unemployment": 0, "social_security_benefits": 0, "other_income": 0, "total_income": 58120,
    "hsa_deduction": 0, "student_loan_interest": 0, "qualified_tips": 0, "qualified_overtime": 0, "car_loan_interest": 0,
    "senior_deduction": 0, "total_adjustments": 0, "agi": 58120, "standard_deduction": 15750, "taxable_income": 42370,
    "tentative_tax": 4848, "dependent_care_credit": 0, "education_credit": 0, "child_credit": 0, "total_credits": 0,
    "self_employment_tax": 0, "additional_medicare_tax": 0, "net_investment_income_tax": 0, "total_tax": 4848,
    "federal_withheld": 5200, "estimated_payments": 0, "earned_income_credit": 0, "additional_child_tax_credit": 0,
    "total_payments": 5200, "refund_amount": -352, "applied_to_next_year": 0}
ITEMIZED = {"state_income_or_sales_tax": 9000, "real_estate_tax": 7000, "personal_property_tax": 250, "taxes_deducted": 16250,
            "mortgage_interest": 18000.5, "deductible_points": 0, "itemized_deductions": 38250.5}
STOCKS = {"net_short_term": -5000, "net_long_term": -4200}
WRAPPED = {"Rent/royalty/partnership/estate (Schedule E) per computer": ("Rent/royalty/partnership/estate (Schedule E) per", "computer"),
           "Excess Social Security & Railroad Retirement Tax Act (RRTA) tax withheld":
               ("Excess Social Security & Railroad Retirement Tax Act", "(RRTA) tax withheld")}
SECTIONS = (("Income", "wages", "total_income"), ("Adjustments to Income", "hsa_deduction", "agi"),
            ("Tax and Credits", "standard_deduction", "total_credits"), ("Other Taxes", "self_employment_tax", "total_tax"),
            ("Payments", "federal_withheld", "total_payments"), ("Refund or Amount Owed", "refund_amount", "applied_to_next_year"))


def cash(x):
    return ("-" if x < 0 else "") + f"${abs(x):,.2f}"


def item(label, amount):
    if label in WRAPPED:
        first, second = WRAPPED[label]
        return [" " + first, f" {second}: {cash(amount)}"]
    return [f" {label}: {cash(amount)}"]


def transcript(values, status="Single Taxpayer", year=2025, computer=None, title="Form 1040 Tax Return Transcript"):
    """The lines of a made-up transcript. `computer` overrides the "per computer" twin of a line."""
    v, computer = values, computer or {}
    out = ["This Product Contains Sensitive Taxpayer Data", title, " Request Date: 10-08-2026", " Response Date: 10-08-2026",
           " Tracking Number: 999999999999", " SSN provided: XXX-XX-0000", f" Report for Tax Period Ending: 12-31-{year}",
           "The following items reflect the amount as shown on the return, and the amount as adjusted, if applicable.",
           " SSN: XXX-XX-0000", " Spouse SSN:", " SAMP S EXAM", " 1234 E", " Main Home In US: Not checked", f" Filing status: {status}",
           " Exemption number: 01", " More Than 4 Dependents: No"]
    out += [" Relationship:", "No relationship indicated, or ", "determination cannot be made",
            " Lived With You More Than Half Of Year:", " Student/Disabled:"] * 4
    keys = list(t.TOTALS)
    for heading, first, last in SECTIONS:
        out.append(heading)
        for key in keys[keys.index(first):keys.index(last) + 1]:
            if key not in v:
                continue
            label = t.TOTALS[key][1]
            out += item(label, v[key])
            if not label.endswith("per computer"):
                out += item(label + " per computer", computer.get(key, v[key]))
        if heading == "Payments":
            out += item("Excess Social Security & Railroad Retirement Tax Act (RRTA) tax withheld", 0)
    out += ["Third Party Designee", " Third party designee ID:", " Third party designee name:"]
    if "itemized_deductions" in v:
        out.append("Schedule A -- Itemized Deductions")
        for sub, sub_keys in (("Medical/Dental", ()), ("Taxes Paid", ("state_income_or_sales_tax", "real_estate_tax", "personal_property_tax", "taxes_deducted")),
                              ("Interest Paid", ("mortgage_interest", "deductible_points")), ("Charitable Contributions", ()),
                              ("Total Itemized Deductions", ("itemized_deductions",))):
            out.append(sub)
            if sub == "Medical/Dental":
                out += item("Adjusted gross income", 1)              # a repeat of a label that means something else here
            for key in sub_keys:
                out += item(t.TOTALS[key][1], v[key])
    if "net_short_term" in v:
        out.append("Schedule D - Capital Gains and Losses")
        for key in ("net_short_term", "net_long_term"):
            out += item(t.TOTALS[key][1], v[key])
        out += ["Form 8960 - Net Investment Income Tax - Individuals, Estates, and Trusts"] + item("Total income", 2)
    return out


def pdf(lines, encrypt=None, per_page=30, total=None, keep=None, header=True):
    """PDF bytes, one drawn line per item. `keep` drops the pages after that many, like an incomplete download."""
    pages = [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, encrypt=encrypt)
    for n, page in enumerate(pages[:keep], 1):
        y = 800
        for line in ([f"Page {n}/{total or len(pages)}"] if header else []) + page:
            c.drawString(40, y, line)
            y -= 14
        c.showPage()
    c.save()
    return buf.getvalue()


class Files(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def save(self, data, name="file.pdf"):
        path = self.folder / name
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def run_main(self, module, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["x", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = module.main()
        return code or 0, out.getvalue(), err.getvalue()


class Transcript(Files):
    def parse(self, lines, **kw):
        return t.parse(t.page_texts(t.open_pdf(self.save(pdf(lines, **kw)))))

    def stops(self, lines, words, **kw):
        with self.assertRaises(t.CantRead) as e:
            self.parse(lines, **kw)
        self.assertIn(words, str(e.exception))

    def test_single_with_refund(self):
        p = self.parse(transcript(SINGLE))
        self.assertEqual((p["tax_year"], p["filing_status"]), (2025, "single"))
        self.assertEqual(p["totals"], SINGLE)
        self.assertEqual((p["irs_changed"], p["not_found"], p["repeated"]), ([], [], []))
        self.assertEqual(t.result_line(p["totals"]), "Refund: $352.00")
        self.assertEqual([h["topic"] for h in p["carry_over"]], ["underpayment penalty", "e-file identity check"])
        again = [q["question"] for q in p["ask"] if q["topic"] == "again?"]
        self.assertEqual(len(again), 2)
        self.assertIn("taxable interest", again[1])

    def test_joint_itemizer_with_stock_sales(self):
        v = {**SINGLE, **ITEMIZED, **STOCKS, "capital_gain_or_loss": -3000, "applied_to_next_year": 500, "rental_partnership_estate": -75}
        p = self.parse(transcript(v, status="Married Taxpayer filing joint return"))
        self.assertEqual(p["filing_status"], "mfj")
        self.assertEqual(p["totals"], v)
        hints = {h["topic"]: h for h in p["carry_over"]}
        self.assertIn("$9,000.00", hints["state refund"]["hint"])
        self.assertIn("26 USC 111", hints["state refund"]["source"])
        self.assertIn("-$5,000.00", hints["capital loss"]["hint"])
        self.assertIn("deducted $3,000.00", hints["capital loss"]["hint"])
        self.assertIn("1212(b)", hints["capital loss"]["source"])
        self.assertIn("$500.00", hints["refund applied"]["hint"])
        for x in p["carry_over"] + p["ask"]:
            self.assertTrue(x["source"])

    def test_capital_loss_hint_only_when_something_is_left(self):
        used = {**SINGLE, "net_short_term": -1000, "net_long_term": 200, "capital_gain_or_loss": -800}
        topics = lambda v: [h["topic"] for h in t.hints(2025, v)[0]]
        self.assertNotIn("capital loss", topics(used))
        self.assertIn("capital loss", topics({**used, "taxable_income": 0}))         # 26 USC 1212(b)(2)
        self.assertNotIn("capital loss", topics({**used, "net_long_term": 9000, "capital_gain_or_loss": 8000}))

    def test_balance_due(self):
        v = {**SINGLE, "federal_withheld": 4000, "total_payments": 4000, "refund_amount": 848}
        self.assertEqual(t.result_line(self.parse(transcript(v))["totals"]), "Amount owed: $848.00")
        self.assertIn("$848.00 more than payments", t.result_line({**v, "refund_amount": 0}))
        self.assertIn("sign doesn't fit", t.result_line({**SINGLE, "refund_amount": 352}))

    def test_irs_change_is_named(self):
        p = self.parse(transcript(SINGLE, computer={"taxable_interest": 320, "rental_partnership_estate": 10}))
        self.assertEqual(p["totals"]["taxable_interest"], 120)
        self.assertEqual(p["irs_changed"], [
            {"line": "Taxable interest income (Schedule B)", "on_the_return": 120, "per_irs_computer": 320},
            {"line": "Rent/royalty/partnership/estate (Schedule E)", "on_the_return": 0, "per_irs_computer": 10}])

    def test_any_page_break_reads_the_same(self):
        for per_page in range(20, 50, 3):       # labels wrap across a page break at some of these
            with self.subTest(per_page):
                self.assertEqual(self.parse(transcript({**SINGLE, **ITEMIZED}), per_page=per_page)["totals"], {**SINGLE, **ITEMIZED})

    def test_filing_statuses(self):
        for words, code in (("Married Taxpayer filing separate return", "mfs"), ("Head of Household", "hoh"),
                            ("Qualifying surviving spouse", "qss")):
            self.assertEqual(self.parse(transcript(SINGLE, status=words))["filing_status"], code)
        self.stops(transcript(SINGLE, status="Something new"), "filing status")

    def test_encrypted_with_empty_password(self):
        path = self.save(pdf(transcript(SINGLE), encrypt=StandardEncryption("", ownerPassword="owner", strength=128)))
        reader = redact.open_pdf(path)
        self.assertEqual((reader.trailer["/Encrypt"]["/V"], reader.trailer["/Encrypt"]["/R"]), (2, 3))
        self.assertEqual(t.parse(t.page_texts(reader))["totals"], SINGLE)

    def test_password_and_aes(self):
        path = self.save(pdf(transcript(SINGLE), encrypt=StandardEncryption("letmein", ownerPassword="owner", strength=128)))
        code, out, err = self.run_main(t, path)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("needs a password", err)
        with mock.patch("pypdf.PdfReader", side_effect=errors.DependencyError("cryptography")):
            code, _, err = self.run_main(t, path)
        self.assertEqual(code, 2)
        self.assertIn("AES", err)

    def test_wrong_kinds(self):
        for title, name in (("Form 1040 Account Transcript", "an Account Transcript"), ("Record of Account", "a Record of Account"),
                            ("Wage & Income Transcript", "a Wage & Income"), ("Wage and Income Transcript", "a Wage & Income"),
                            ("Form 1120 Tax Return Transcript", "isn't a Form 1040")):
            self.stops(transcript(SINGLE, title=title), name)
            self.stops(transcript(SINGLE, title=title), "Tax Return Transcript")

    def test_incomplete_files(self):
        lines = transcript(SINGLE)
        self.stops(lines, "Pages are missing", keep=2)
        self.stops(lines[:60], "Total payments", header=False)
        self.stops([x for x in lines if "Adjusted gross" not in x], "Adjusted gross income")
        self.stops(lines + transcript(SINGLE, year=2024), "one tax year", header=False)
        whole = pdf(lines)
        for data, words in ((whole[:len(whole) // 3], "STOP"), (b"hello", "isn't a PDF"), (pdf([""] * 3, header=False), "no text")):
            code, out, err = self.run_main(t, self.save(data))
            self.assertEqual((code, out), (2, ""))
            self.assertIn(words, err)

    def test_missing_line_is_reported(self):
        v = {k: x for k, x in SINGLE.items() if k != "unemployment"}
        self.assertEqual(self.parse(transcript(v))["not_found"], ["Unemployment compensation"])
        old = {k: x for k, x in SINGLE.items() if k not in t.NEW_IN_2025}
        self.assertEqual(self.parse(transcript(old, year=2024))["not_found"], [])

    def test_output_is_private(self):
        path = self.save(pdf(transcript({**SINGLE, **ITEMIZED, **STOCKS})))
        out_dir = self.folder / "taxes"
        out_dir.mkdir()
        saved = out_dir / "prior-year.json"
        saved.write_text("old")
        os.chmod(saved, 0o644)
        code, out, err = self.run_main(t, path, "--out", out_dir)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([p.name for p in out_dir.iterdir()], ["prior-year.json"])      # no return.json
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(saved.stat().st_mode), 0o600)
        shown = out.split("\nWrote ")[0]
        for secret in SECRETS:
            self.assertNotIn(secret, shown + saved.read_text())
        data = json.loads(saved.read_text())
        self.assertIn("not answers", data["about"])
        self.assertEqual(data["totals"]["mortgage_interest"], 18000.5)
        self.assertIn("LAST YEAR'S FACTS", shown)


class Compare(Files):
    def compare(self, year):
        p = t.parse(t.page_texts(t.open_pdf(self.save(pdf(transcript(SINGLE, year=year))))))
        prior = self.save(json.dumps(p), "prior-year.json")
        return self.run_main(prepare, ROOT / "examples/single.json", "--check", "--compare", prior)

    def test_compare(self):
        for year in (2025, 2024):
            code, out, _ = self.compare(year)
            self.assertEqual(code, 0)
            rows = {line.split()[0]: line.split()[-3:] for line in out.splitlines() if line.strip()}
            self.assertEqual(rows["1z"], ["58,000", "58,000", "same"])
            self.assertEqual(rows["2b"], ["0", "120", "-120"])
            self.assertEqual(rows["35a"], ["365", "352", "+13"])
            self.assertEqual("same year" in out, year == 2025)
        code, out, _ = self.compare(2022)
        self.assertEqual(code, 0)
        self.assertIn("Not compared", out)

    def test_bad_compare_file(self):
        code, _, err = self.run_main(prepare, ROOT / "examples/single.json", "--check", "--compare", ROOT / "examples/single.json")
        self.assertEqual(code, 2)
        self.assertIn("isn't a prior-year.json", err)


class Redact(Files):
    def test_hides(self):
        for text in ("000-12-3456", "000 12 3456", "000123456", "000.12.3456", "000\u201312\u20133456", "000 - 12 - 3456", "000-12-\n3456",
                     "000-123456", "000 12-3456", "000\n12\n3456", "0 0 0 1 2 3 4 5 6", "0 0 0 - 1 2 - 3 4 5 6", "9000-12-3456",
                     "SSN:000123456.", "SSN000123456", "000-12-3456,52000", "000 12 3456,52000", "900-70-1234", "XXX-XX-3456", "***-**-3456",
                     "12-3456789", "12 3456789", "00012-3456", "123456789012", "Routing number 021000021", "Account no. 12345678",
                     "acct: 0012-3456-78", "Account number 1234 5678 9012", "Account X12-34567", "98765432 is my account",
                     "account 12-34-5678", "account ID 12345", "Account 0001234 52,000.00", "Account number\n0098765"):
            with self.subTest(text):
                got = redact.redact(text)
                self.assertIn("hidden]", got)
                self.assertIsNone(re.search(r"\d{4}", got.replace("52000", "").replace("52,000", "")), got)

    def test_keeps(self):
        for text in ("Box 1 123,456.78", "1 Wages 58000.00 2 Federal income tax withheld 5200.00", "2025", "12/31/2025", "12-31-2025",
                     "2025-12-31", "Austin, TX 78701", "Austin, TX 78701-1234", "12a D 2000.00", "$1,234,567.00", "$123456789", "123456789.00",
                     "555-555-0100", "Form 1099-INT", "Account number (see instructions) 1 Interest income $1,234.56 2025",
                     "Account opened 01/31/2025 in Austin, TX 78701 Form 1099-DIV"):
            with self.subTest(text):
                self.assertEqual(redact.redact(text), text)

    def test_w2_pdf(self):
        path = self.save(pdf(["a Employee's social security number 000-12-3456", "b Employer identification number 00-1234567",
                              "1 Wages, tips, other compensation 58,000.00", "2 Federal income tax withheld 5,200.00"], header=False))
        code, out, err = self.run_main(redact, path)
        self.assertEqual(code, 0)
        self.assertIn("58,000.00", out)
        self.assertNotIn("3456", out)
        self.assertNotIn("1234567", out)
        self.assertIn("can miss", err)

    def test_text_files(self):
        for data in (b"SSN 000-12-3456", "SSN 000-12-3456".encode("utf-16")):
            code, out, _ = self.run_main(redact, self.save(data, "notes.txt"))
            self.assertEqual((code, out), (0, "SSN [SSN hidden]\n"))
        for data in ("SSN 000-12-3456".encode("utf-16-le"), b"\x89PNG\0\0"):
            self.assertEqual(self.run_main(redact, self.save(data, "notes.txt"))[0], 2)

    def test_scan_is_refused(self):
        code, out, err = self.run_main(redact, self.save(pdf([""], header=False)))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("scan or photo", err)
        mixed = pdf(["1 Wages, tips, other compensation 58,000.00", ""], header=False, per_page=1)
        self.assertIn("Page 2 has little or no text", self.run_main(redact, self.save(mixed))[2])

    def test_fillable_form_warns(self):
        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        c.drawString(40, 800, "a Employee's social security number")
        c.acroForm.textfield(name="ssn", value="000-12-3456", x=40, y=700)
        c.save()
        code, out, err = self.run_main(redact, self.save(buf.getvalue()))
        self.assertEqual(code, 0)
        self.assertNotIn("3456", out)
        self.assertIn("fillable form", err)


if __name__ == "__main__":
    unittest.main()
