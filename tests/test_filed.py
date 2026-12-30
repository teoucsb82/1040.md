"""Checking and amending a filed return. Everyone here is made up."""
import contextlib
import copy
import io
import json
import sys
import unittest
from datetime import date
from pathlib import Path

import pypdf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import engine  # noqa: E402
import filed  # noqa: E402
import packet  # noqa: E402
from common import InputError, Unsupported  # noqa: E402
from formmap import MAPS  # noqa: E402
from test_engine import example  # noqa: E402

TODAY = date(2026, 12, 29)
NEED = ("11a", "12e", "13a", "13b", "15", "18", "21", "23", "24", "25d", "26", "27a", "28", "32", "33", "34")


def as_filed(ret, **amend):
    F = engine.compute(copy.deepcopy(ret))["federal"]["f1040"]
    return {"tax_year": 2025, "lines": {n: F.get(n) or 0 for n in NEED},
            "amend": {"filed_on": "2026-03-10", "changed_since_filing": False, "applied_to_next_year": False, "paid": 0,
                      "dependents": {"children": 0, "others": 0}, "explanation": "I left out interest from a savings account.", **amend}}


def with_interest(ret, amount=640):
    ret = copy.deepcopy(ret)
    ret["interest"] = ret.get("interest", []) + [{"payer": "Second Bank", "amount": amount}]
    return ret


def amended(ret, f, today=TODAY):
    ret = copy.deepcopy(ret)
    return filed.amend(ret, engine.compute(ret)["federal"], f, today)


class TestAmend(unittest.TestCase):
    def setUp(self):
        self.old = example("single")
        self.new, self.f = with_interest(self.old), as_filed(self.old)

    def test_columns_and_balance(self):
        L = amended(self.new, self.f)["lines"]
        for line, row in L.items():
            if isinstance(row, tuple):
                self.assertEqual(row[0] + row[1], row[2], line)
        self.assertEqual(L["1"][1], 640)
        self.assertGreater(L["11"][1], 0)
        # nothing else changed, so what's owed is exactly the extra tax
        self.assertEqual((L["20"], L["21"]), (L["11"][1], 0))
        self.assertEqual(L["18"], self.f["lines"]["34"])

    def test_tax_already_paid_counts(self):
        owed = amended(self.new, self.f)["lines"]["20"]
        self.f["amend"]["paid"] = owed + 50
        L = amended(self.new, self.f)["lines"]
        self.assertEqual((L["20"], L["21"]), (0, 50))

    def test_refund_deadline(self):
        self.assertEqual(amended(self.new, self.f)["refund_deadline"], date(2029, 4, 15))     # filed early
        self.f["amend"]["filed_on"] = "2026-10-01"
        self.assertEqual(amended(self.new, self.f)["refund_deadline"], date(2029, 10, 1))

    def test_stops(self):
        for change in ({"applied_to_next_year": True},):
            with self.assertRaises(Unsupported):
                amended(self.new, as_filed(self.old, **change))
        with self.assertRaises(Unsupported):
            amended(self.new, self.f, date(2026, 4, 1))
        self.f["lines"].update({"31": 100, "32": 100, "33": 5300, "34": 465})
        self.f["amend"]["schedule_3"] = {"9": 0, "11": 0}
        with self.assertRaisesRegex(Unsupported, "besides lines 9 and 11"):
            amended(self.new, self.f)

    def test_other_refundable_credits_have_to_add_up(self):
        self.f["lines"].update({"32": 100, "33": 5300, "34": 465})
        with self.assertRaisesRegex(InputError, "lines 29 and 31"):
            amended(self.new, self.f)
        self.f["lines"]["31"] = 100
        with self.assertRaisesRegex(InputError, "schedule_3 is missing"):
            amended(self.new, self.f)

    def test_adding_a_missed_education_credit(self):
        new = example("parents")
        old = dict(copy.deepcopy(new), education=[])
        f = as_filed(old)
        x = amended(new, f)
        L = x["lines"]
        self.assertEqual(L["15"][1], 904)                       # the refundable part
        self.assertEqual(x["credits_from"], {"8863"})
        self.assertEqual(L["21"], 904 + L["7"][1])              # all of it comes back
        self.assertEqual(L["20"], 0)

    def test_needs_fixing(self):
        for change in ({"explanation": "oops"}, {"filed_on": "2027-01-05"}, {"dependents": {}}, {"changed_since_filing": None}):
            with self.assertRaises(InputError, msg=change):
                amended(self.new, as_filed(self.old, **change))
        with self.assertRaisesRegex(InputError, "Nothing changed"):
            amended(self.old, self.f)
        missing = copy.deepcopy(self.f)
        del missing["lines"]["25d"]
        with self.assertRaisesRegex(InputError, "25d"):
            amended(self.new, missing)
        self.f["lines"]["24"] += 100
        with self.assertRaisesRegex(InputError, "add up"):
            amended(self.new, self.f)

    def test_packet(self):
        ret = copy.deepcopy(self.new)
        result = engine.compute(ret)
        pdf = packet.build_amended(ret, result, filed.amend(ret, result["federal"], self.f, TODAY), {}, TODAY)
        pages = [p.extract_text() for p in pypdf.PdfReader(io.BytesIO(pdf)).pages]
        text = "\n".join(pages)
        self.assertIn("1040-X", pages[2])
        self.assertIn("I left out interest from a savings account.", text)
        self.assertIn("58,640", pages[2])

    def test_map_fields_exist(self):
        fields = set(pypdf.PdfReader(ROOT / "skills/do-my-taxes/forms/2025/f1040x.pdf").get_fields())
        for line, spot in MAPS["f1040x"].items():
            for name in (spot if isinstance(spot, tuple) else (spot,)):
                self.assertTrue(any(str(name).split("/")[0] in f for f in fields), f"{line}: {name}")

    def test_mail_addresses_cover_every_state(self):
        data = json.loads((ROOT / "skills/do-my-taxes/data/2025/federal.json").read_text())
        states = [s for place in data["amended_mail"] for s in place["states"]]
        self.assertEqual((len(states), len(set(states))), (51, 51))


class TestReport(unittest.TestCase):
    def run_report(self, ret, f):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            filed.report(copy.deepcopy(ret), f, TODAY)
        return out.getvalue()

    def test_match(self):
        ret = example("single")
        text = self.run_report(ret, as_filed(ret))
        self.assertIn("Every line entered matches", text)
        self.assertIn("can't find income nobody mentioned", text)

    def test_missing_income(self):
        ret = example("single")
        text = self.run_report(with_interest(ret), as_filed(ret))
        self.assertIn("Lines that differ: 11a", text)
        self.assertRegex(text, r"\$\d+ less total tax than the documents")

    def test_arithmetic(self):
        ret = example("single")
        f = as_filed(ret)
        f["lines"]["15"] -= 1000
        self.assertIn("DOESN'T ADD UP: Line 15", self.run_report(ret, f))

    def test_other_years_and_unknown_lines(self):
        ret = example("single")
        for change in ({"tax_year": 2024}, {"lines": {"99": 1}}, {"lines": {"24": -5}}):
            with self.assertRaises(InputError):
                filed.report(copy.deepcopy(ret), {**as_filed(ret), **change}, TODAY)


if __name__ == "__main__":
    unittest.main()
