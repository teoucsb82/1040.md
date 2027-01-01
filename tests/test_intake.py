"""intake.py: the return against the documents it came from. Every document here is made up."""
import contextlib
import copy
import io
import json
import shutil
import sys
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from reportlab.pdfgen import canvas  # noqa: E402

import intake  # noqa: E402

W2 = ("Form W-2 Wage and Tax Statement 2025", "1 Wages 58,000.00", "2 Federal tax 5,200.00", "3 SS wages 58,000.00", "4 SS tax 3,596.00", "5 Medicare wages 58,000.00", "6 Medicare tax 841.00")


def pdf(path, *lines):
    path.parent.mkdir(exist_ok=True)
    c = canvas.Canvas(str(path))
    for i, line in enumerate(lines):
        c.drawString(40, 780 - 14 * i, line)
    c.save()


def single(document=None, **boxes):
    r = json.loads((ROOT / "examples/single.json").read_text(encoding="utf-8"))
    r["w2s"][0].update(boxes)
    if document:
        r["w2s"][0]["document"] = document
    return r


class InAFolder(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)


class Numbers(unittest.TestCase):
    def test_amounts(self):
        self.assertLessEqual({D("58123.45"), D(5200), D(841)}, intake.amounts("58,123.45 5200 841 00"))

    def test_split_cents(self):
        self.assertLessEqual({D("58123.45"), D(58123)}, intake.amounts("58,123 45"))

    def test_a_two_digit_amount_after_another_is_kept(self):
        self.assertLessEqual({D(5200), D(84), D(10)}, intake.amounts("5200 84 10"))

    def test_whole_dollars_match_cents(self):
        self.assertTrue(intake.seen(D(58123), {D("58123.45")}))
        self.assertFalse(intake.seen(D(58124), {D("58123.45")}))

    def test_cents_must_match_cents(self):
        self.assertFalse(intake.seen(D("58123.99"), {D("58123.45")}))


class Amounts(InAFolder):
    def check(self, ret):
        return intake.check_amounts(ret, self.dir)

    def test_everything_matches(self):
        pdf(self.dir / "w2.pdf", *W2)
        got = self.check(single("w2.pdf"))
        self.assertEqual(len(got.pop("matched")), 6)
        self.assertEqual([k for k, v in got.items() if v], [])

    def test_misread_box(self):
        pdf(self.dir / "w2.pdf", *W2)
        got = self.check(single("w2.pdf", box1=40000))
        self.assertEqual(got["not_seen"], ["w2s[1].box1"])
        self.assertEqual(len(got["matched"]), 5)

    def test_box12_and_state_lines(self):
        pdf(self.dir / "w2.pdf", *W2, "12a D 2,000.00", "16 State wages 57,500.00")
        got = self.check(single("w2.pdf", box12={"D": 2001}, state=[{"state": "CA", "wages": 57500, "tax": 1900}]))
        self.assertEqual(got["not_seen"], ["w2s[1].box12.D", "w2s[1].state[1].tax"])

    def test_answers_that_arent_on_a_form_are_left_alone(self):
        pdf(self.dir / "r.pdf", "1099-R 9,000.00")
        r = single()
        r["retirement_income"] = [{"payer": "P", "box1": 9000, "rolled_over": 1234, "code": "7", "document": "r.pdf"}]
        self.assertEqual(self.check(r)["not_seen"], [])

    def test_marketplace_months_and_the_documents_list(self):
        pdf(self.dir / "a.pdf", "Form 1095-A 410.00 455.00 200.00")
        r = single()
        r["marketplace"] = {"policies": [{"months": [[410, 455, 201]]}]}
        r["documents"] = {"marketplace": "a.pdf"}
        self.assertEqual(self.check(r)["not_seen"], ["marketplace.policies[1].months[1][3]"])

    def test_missing_file(self):
        got = self.check(single("nope.pdf"))
        self.assertEqual((got["missing_file"], got["not_seen"]), (["nope.pdf"], []))

    def test_said_out_loud(self):
        for name in (None, "none", "None"):
            got = self.check(single(name))
            self.assertIn("w2s[1].box1", got["no_document"], name)
            self.assertEqual((got["not_seen"], got["missing_file"]), ([], []))

    def test_scan(self):
        pdf(self.dir / "w2.pdf", "")
        (self.dir / "w2.jpg").write_bytes(b"\xff\xd8\0\0")
        for name in ("w2.pdf", "w2.jpg"):
            got = self.check(single(name))
            self.assertEqual([name for name, _, _ in got["cant_check"]], [name])
            self.assertEqual(got["not_seen"], [])

    def test_fillable_form(self):
        pdf(self.dir / "w2.pdf", *W2)
        warning = ["This is a fillable form, and what's typed in its boxes isn't shown here. Type those amounts in yourself."]
        with mock.patch.object(intake, "read", return_value=("Form W-2 wages 58000", warning)):
            got = self.check(single("w2.pdf"))
        self.assertEqual([x[:2] for x in got["cant_check"]], [("w2.pdf", warning[0])])
        self.assertEqual(got["not_seen"], [])

    def test_scan_with_a_printed_footer(self):
        from PIL import Image
        from reportlab.lib.utils import ImageReader
        c = canvas.Canvas(str(self.dir / "w2.pdf"))
        c.drawImage(ImageReader(Image.new("RGB", (50, 50))), 40, 300, 400, 400)
        c.drawString(40, 40, "Scanned with CamScanner on a phone")
        c.save()
        got = self.check(single("w2.pdf"))
        self.assertEqual((got["not_seen"], len(got["cant_check"])), ([], 1))

    def test_cents_drawn_in_their_own_column(self):
        c = canvas.Canvas(str(self.dir / "w2.pdf"))
        for i, (whole, cents) in enumerate((("58,123", "45"), ("5,200", "10"), ("3,603", "65"), ("842", "79"))):
            c.drawString(40, 700 - 20 * i, whole)
            c.drawString(90, 700 - 20 * i, cents)
        c.save()
        got = self.check(single("w2.pdf", box1=58123.45, box2=5200.10, box3=58123.45, box4=3603.65, box5=58123.45, box6=842.79))
        self.assertEqual((got["not_seen"], len(got["matched"])), ([], 6))

    def test_a_blank_page_doesnt_hide_which_box(self):
        c = canvas.Canvas(str(self.dir / "w2.pdf"))
        for i, line in enumerate(W2):
            c.drawString(40, 780 - 14 * i, line)
        c.showPage()
        c.showPage()
        c.save()
        [(_, _, lost)] = self.check(single("w2.pdf", box1=40000))["cant_check"]
        self.assertEqual(lost, ["w2s[1].box1"])

    def test_more_forms_are_compared(self):
        pdf(self.dir / "a.pdf", "1099-NEC 19,000.00", "1099-INT 640.00", "1099-G 100.00")
        r = single()
        r["businesses"] = [{"gross_receipts": 91000, "document": "a.pdf"}]
        r["tax_exempt_interest"] = [{"payer": "Fund", "amount": 6400, "document": "a.pdf"}]
        r["state_refund"] = {"amount": 999, "document": "a.pdf"}
        self.assertEqual(sorted(self.check(r)["not_seen"]), ["businesses[1].gross_receipts", "state_refund.amount", "tax_exempt_interest[1].amount"])

    def test_what_isnt_compared_is_counted(self):
        pdf(self.dir / "a.pdf", "Supplies 75.00")
        r = single()
        r["businesses"] = [{"expenses": {"supplies": 750}, "employees_or_equipment": False, "document": "a.pdf"}]
        self.assertEqual(self.check(r)["not_compared"], ["businesses[1].expenses.supplies"])

    def test_total_of_two_papers(self):
        pdf(self.dir / "a.pdf", "Form 1098 4,000.00")
        pdf(self.dir / "b.pdf", "Form 1098 5,000.00")
        r = single()
        r["itemized_deductions"] = {"mortgage_interest": 9000}
        r["documents"] = {"itemized_deductions": "a.pdf, b.pdf"}
        got = self.check(r)
        self.assertEqual((got["not_seen"], got["missing_file"]), ([], []))
        [(name, why, lost)] = got["cant_check"]
        self.assertEqual((name, lost), ("a.pdf, b.pdf", ["itemized_deductions.mortgage_interest"]))
        self.assertIn("Add them up", why)
        self.assertEqual(intake.unused(r, self.dir, []), [])

    def test_a_comma_in_a_file_name(self):
        pdf(self.dir / "W2, hospital.pdf", *W2)
        self.assertEqual(len(self.check(single("W2, hospital.pdf"))["matched"]), 6)

    def test_hidden_spreadsheet_column(self):
        (self.dir / "pay.csv").write_text("Wages,Social Security tax\n58000,3596\n", encoding="utf-8")
        got = self.check(single("pay.csv"))
        self.assertEqual(got["not_seen"], [])
        self.assertIn("w2s[1].box4", got["cant_check"][0][2])

    def test_windows_folders(self):
        from pathlib import PureWindowsPath
        self.assertEqual(intake.plain(PureWindowsPath("bank/1099.pdf")), "bank/1099.pdf")
        self.assertEqual(intake.plain("./bank/1099.pdf"), "bank/1099.pdf")
        self.assertEqual(intake.plain("bank\\1099.pdf"), "bank/1099.pdf")

    def test_same_name_twice(self):
        pdf(self.dir / "a/w2.pdf", *W2)
        pdf(self.dir / "b/w2.pdf", "Something else")
        self.assertEqual(self.check(single("w2.pdf"))["ambiguous"], ["w2.pdf"])
        self.assertEqual(len(self.check(single("a/w2.pdf"))["matched"]), 6)

    def test_accents_and_capitals_in_a_file_name(self):
        pdf(self.dir / "Cafe\u0301 W2.PDF", *W2)
        self.assertEqual(len(self.check(single("caf\u00e9 w2.pdf"))["matched"]), 6)

    def test_the_return_isnt_changed(self):
        r = single("nope.pdf")
        before = copy.deepcopy(r)
        self.check(r)
        self.assertEqual(r, before)


class Files(InAFolder):
    def setUp(self):
        super().setUp()
        pdf(self.dir / "w2.pdf", *W2)
        self.work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.work)

    def run_it(self, ret, *args):
        path = self.work / "return.json"
        path.write_text(json.dumps(ret), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(sys, "argv", ["intake.py", str(self.dir), str(path), *args]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = intake.main()
        return code, out.getvalue(), err.getvalue()

    def unused(self, ret, receipts=()):
        return [p.name for p, _ in intake.unused(ret, self.dir, receipts)]

    def test_unused_form(self):
        pdf(self.dir / "bank.pdf", "Form 1099-INT Interest Income 2025", "1 Interest 640.00")
        [(path, lines)] = intake.unused(single("w2.pdf"), self.dir, [])
        self.assertEqual(path.name, "bank.pdf")
        self.assertIn("1099-INT", lines[0])

    def test_receipt_source_counts_as_used(self):
        pdf(self.dir / "gift.pdf", "Food bank 300.00")
        self.assertEqual(self.unused(single("w2.pdf")), ["gift.pdf"])
        self.assertEqual(self.unused(single("w2.pdf"), [{"source": "gift.pdf"}, {"source": "bank export"}]), [])

    def test_copy_of_a_used_file_is_not_listed(self):
        shutil.copy(self.dir / "w2.pdf", self.dir / "w2 copy.pdf")
        self.assertEqual(self.unused(single("w2.pdf")), [])

    def test_old_returns_and_transcripts_are_not_listed(self):
        pdf(self.dir / "old.pdf", "Form 1040 U.S. Individual Income Tax Return 2024")
        pdf(self.dir / "irs.pdf", "Form 1040 Tax Return Transcript 2024")
        self.assertEqual(self.unused(single("w2.pdf")), [])

    def test_one_file_for_several_entries(self):
        pdf(self.dir / "w2.pdf", *W2, "Form 1099-INT Interest Income", "640.00")
        code, out, _ = self.run_it(dict(single("w2.pdf"), interest=[{"payer": "Bank", "amount": 640, "document": "w2.pdf"}]))
        self.assertEqual(code, 0, out)

    def test_clean_run(self):
        code, out, err = self.run_it(single("w2.pdf"))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("came from: 6\n", out)
        self.assertIn("Read each box back to the taxpayer too.", out)
        self.assertNotIn("Not on the return", out)

    def test_problem(self):
        code, out, _ = self.run_it(single("w2.pdf", box1=40000))
        self.assertEqual(code, 1)
        self.assertIn("w2s[1].box1", out)
        self.assertIn("40,000", out)
        self.assertIn("w2.pdf", out)

    def test_each_kind_of_problem_needs_a_look(self):
        for name in ("nope.pdf", "none", None):
            self.assertEqual(self.run_it(single(name))[0], 1, name)
        pdf(self.dir / "bank.pdf", "Form 1099-INT Interest Income 2025")
        self.assertEqual(self.run_it(single("w2.pdf"))[0], 1)

    def test_no_document_is_one_line_for_each_entry(self):
        _, out, _ = self.run_it(single())
        self.assertIn("  - w2s[1]: 6 amounts\n", out)
        self.assertNotIn("w2s[1].box1", out)

    def test_receipts_file(self):
        pdf(self.dir / "gift.pdf", "Food bank 300.00")
        path = self.work / "receipts.json"
        path.write_text(json.dumps([{"source": "gift.pdf"}]), encoding="utf-8")
        self.assertEqual(self.run_it(single("w2.pdf"), "--receipts", str(path))[0], 0)
        path.write_text('{"source": "gift.pdf"}', encoding="utf-8")
        self.assertEqual(self.run_it(single("w2.pdf"), "--receipts", str(path))[0], 2)

    def test_never_prints_what_is_in_a_file(self):
        pdf(self.dir / "w2.pdf", *W2[:1], "Employee SSN 000-12-3456", "12 Invented Street", "1 Wages 58,123.45")
        _, out, err = self.run_it(single("w2.pdf", box1=40000))
        for secret in ("000-12-3456", "Invented", "58,123", "58123"):
            self.assertNotIn(secret, out + err)

    def test_private_number_in_a_file_name_is_hidden(self):
        pdf(self.dir / "w2 000-12-3456.pdf", "Something else")
        _, out, err = self.run_it(single("w2.pdf"))
        self.assertNotIn("000-12-3456", out + err)
        self.assertIn("SSN hidden", out)

    def test_unreadable_files_dont_stop_the_check(self):
        pdf(self.dir / "bank 000-12-3456.pdf", "Form 1099-INT Interest Income")
        real = Path.read_bytes

        def locked(path):
            if "bank" in path.name:
                raise PermissionError(13, "Permission denied", str(path))
            return real(path)
        for ret in (single("w2.pdf"), dict(single("w2.pdf"), interest=[{"payer": "B", "amount": 5, "document": "bank 000-12-3456.pdf"}])):
            with mock.patch.object(Path, "read_bytes", locked):
                code, out, err = self.run_it(ret)
            self.assertNotIn("000-12-3456", out + err)
            if ret["interest"] == []:
                self.assertEqual(code, 1, err)
                self.assertIn("Can't be opened", out)

    def test_old_returns_are_named(self):
        """An income form can quote the same words, so nothing is left out silently."""
        pdf(self.dir / "int.pdf", "Form 1099-INT Interest Income", "Report this on your U.S. Individual Income Tax Return")
        _, out, _ = self.run_it(single("w2.pdf"))
        self.assertIn("int.pdf", out)

    def test_the_box_is_named_when_part_of_a_file_cant_be_read(self):
        with mock.patch.object(intake, "read", return_value=("58000", ["Page 2 is blank."])):
            _, out, _ = self.run_it(single("w2.pdf", box2=77))
        self.assertIn("w2s[1].box2", out)

    def test_bad_input(self):
        self.assertEqual(self.run_it(single(7))[0], 2)
        shutil.rmtree(self.dir)
        code, _, err = self.run_it(single("w2.pdf"))
        self.dir.mkdir()
        self.assertEqual(code, 2)
        self.assertIn("folder", err)


if __name__ == "__main__":
    unittest.main()
