"""intake.py: the return against the documents it came from. Every document here is made up."""
import copy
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
            self.assertEqual([p.name for p, _ in got["cant_check"]], [name])
            self.assertEqual(got["not_seen"], [])

    def test_fillable_form(self):
        pdf(self.dir / "w2.pdf", *W2)
        warning = ["This is a fillable form, and what's typed in its boxes isn't shown here. Type those amounts in yourself."]
        with mock.patch.object(intake, "read", return_value=("Form W-2 wages 58000", warning)):
            got = self.check(single("w2.pdf"))
        self.assertEqual([(p.name, why) for p, why in got["cant_check"]], [("w2.pdf", warning[0])])
        self.assertEqual(got["not_seen"], [])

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


if __name__ == "__main__":
    unittest.main()
