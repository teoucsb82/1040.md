"""North Carolina. The expected numbers were worked out by hand from the 2025 D-401 booklet, G.S. 105-153.5, and the state's October 2026 notice about the July 2026 law."""
import copy
import json
import sys
import unittest
from datetime import date
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
from states import STATES  # noqa: E402

EXAMPLE = json.loads((ROOT / "examples/states/nc.json").read_text())


def data():
    return json.loads((ROOT / "skills/do-my-taxes/data/2025/north_carolina.json").read_text())


def one(**changes):
    """One person with a $60,000 job and nothing else."""
    r = copy.deepcopy(EXAMPLE)
    del r["spouse"]
    r.update(filing_status="single", dependents=[], interest=[], retirement_income=[])
    r["w2s"] = r["w2s"][:1]
    r["w2s"][0].update(box1=60000, box3=60000, box4=3720, box5=60000, box6=870, state=[{"state": "NC", "wages": 60000, "tax": 2100}])
    r["north_carolina"] = {"county": "Wake", "other_adjustments": False, "other_credits": False, "use_tax": 0}
    r.update(changes)
    return r


def run(r):
    x = engine.compute(copy.deepcopy(r))
    return x, x["states"].get("NC")


class Rules(unittest.TestCase):
    def test_child_deduction_table(self):
        """Every row of the table on page 13, at both of its ends."""
        from states.base import up_to
        for status, tops in (("mfj", (40000, 60000, 80000, 100000, 120000, 140000)), ("qss", (40000, 60000, 80000, 100000, 120000, 140000)), ("hoh", (30000, 45000, 60000, 75000, 90000, 105000)),
                             ("single", (20000, 30000, 40000, 50000, 60000, 70000))):
            for i, top in enumerate(tops):
                each = 3000 - 500 * i
                self.assertEqual(up_to(data()["child_deduction"][status], top, 0), each, (status, top))
                self.assertEqual(up_to(data()["child_deduction"][status], top + 1, 0), each - 500, (status, top + 1))
        self.assertEqual(up_to(data()["child_deduction"]["single"], -500, 0), 3000)

    def test_use_tax_table(self):
        """The printed rows run from "at least" to "less than", so 2,200 is the start of the second one. 45,200 x .000675 = 30.51."""
        for income, tax in ((-900, 1), (0, 1), (2199, 1), (2200, 2), (15599, 10), (15600, 11), (30399, 20), (30400, 21), (45199, 30), (45200, 31), (100000, 68)):
            self.assertEqual(STATES["NC"].use_tax({"use_tax": "table"}, income, data()["use_tax"]), tax, income)

    def test_use_tax_by_county(self):
        """$1,000 of purchases: 7.5% in Durham, 7.25% in Wake, 7% in Buncombe, 6.75% in Guilford. Tax paid elsewhere comes off, but not below zero."""
        for county, tax in (("Durham", 75), ("Wake", 73), ("Buncombe", 70), ("Guilford", 68)):
            r = one()
            r["north_carolina"].update(county=county, use_tax={"purchases": 1000, "sales_tax_paid": 0})
            self.assertEqual(run(r)[1]["L"]["18"], tax, county)
        r["north_carolina"]["use_tax"]["sales_tax_paid"] = 60
        self.assertEqual(run(r)[1]["L"]["18"], 8)
        r["north_carolina"]["use_tax"]["sales_tax_paid"] = 90
        self.assertEqual(run(r)[1]["L"]["18"], 0)
        r["north_carolina"]["county"] = "Wayke"
        with self.assertRaisesRegex(engine.InputError, "county"):
            run(r)

    def test_counties(self):
        d = data()
        self.assertEqual(len(set(d["counties"])), 100)
        listed = [c for row in d["use_tax_rates"] for c in row["counties"]]
        self.assertEqual(len(listed), len(set(listed)))
        self.assertLessEqual(set(listed), set(d["counties"]))


class Returns(unittest.TestCase):
    def test_example(self):
        """Income 65,500 + 102 + 24,000 = 89,602. Off: 40 Treasury interest, 24,000 military pension, 1,500 for Ana, 25,500 standard. 38,562 x 4.25% = 1,638.89."""
        L, S = run(EXAMPLE)[1]["L"], run(EXAMPLE)[1]["S"]
        self.assertEqual((S["18"], S["21"], S["41"]), (40, 24000, 24040))
        for line, x in {"6": 89602, "9": 24040, "10a": 1, "10b": 1500, "11": 25500, "12a": 51040, "12b": 38562, "14": 38562, "15": 1639, "18": 15, "19": 1654, "20a": 1250, "20b": 900, "25": 2150, "28": 496, "34": 496}.items():
            self.assertEqual(L[line], x, line)

    def test_owes(self):
        """60,000 - 12,750 = 47,250 x 4.25% = 2,008.13. With 1,500 withheld, 508 is due."""
        r = one()
        r["w2s"][0]["state"][0]["tax"] = 1500
        st = run(r)[1]
        self.assertEqual((st["L"]["15"], st["L"]["27"], st["owed"], st["refund"]), (2008, 508, 508, 0))

    def test_low_income(self):
        """Less income than the deduction leaves a negative line 14 and no tax."""
        r = one()
        r["w2s"][0].update(box1=9000, box3=9000, box4=558, box5=9000, box6=130.5, state=[{"state": "NC", "wages": 9000, "tax": 120}])
        st = run(r)[1]
        self.assertEqual((st["L"]["14"], st["L"]["15"], st["refund"]), (-3750, 0, 120))
        self.assertEqual(st["sheets"]["Form D-400"]["15"][1], 0)

    def test_itemized(self):
        """Mortgage 9,000 and property tax 14,000 stop at 20,000 together. The law of July 2026 lifted the booklet's 10,000 limit on property tax, so it isn't 19,000. With charity, 23,000. State income tax doesn't count."""
        r = one(itemized_deductions={"mortgage_interest": 9000, "mortgage_within_limits": True, "real_estate_tax": 14000, "charity_cash": 3000, "personal_property_tax": 800})
        x, st = run(r)
        A = st["A"]
        self.assertEqual([A[k] for k in ("1", "2", "3", "4", "5", "6", "10")], [9000, 14000, 23000, 20000, 20000, 3000, 23000])
        self.assertEqual(st["L"]["11"], 23000)
        self.assertEqual(st["L"]["15"], 1573)       # 37,000 x 4.25% = 1,572.50
        self.assertIn("booklet", " ".join(x["notes"]))

    def test_itemized_apart_from_federal(self):
        """14,000 of mortgage interest beats North Carolina's 12,750, even though the federal return takes the standard deduction."""
        r = one(itemized_deductions={"mortgage_interest": 14000, "mortgage_within_limits": True})
        r["w2s"][0]["state"][0]["tax"] = 1500       # 15,500 in all, under the federal 15,750
        x, st = run(r)
        self.assertFalse(x["federal"]["itemized"])
        self.assertEqual(st["L"]["11"], 14000)
        self.assertIn("Form D-400 Schedule A", st["sheets"])

    def test_medical(self):
        """20,000 less 7.5% of 60,000 is 15,500."""
        A = run(one(itemized_deductions={"medical_expenses": 20000}))[1]["A"]
        self.assertEqual([A[k] for k in ("7a", "7b", "7c", "7d", "10")], [20000, 60000, 4500, 15500, 15500])

    def test_no_federal_child_credit(self):
        """The deduction is only for children who got the federal credit. With interest income alone there's no tax to credit and nothing earned."""
        r = one(filing_status="hoh", w2s=[], interest=[{"payer": "Example Bank", "amount": 21000}], dependents=[copy.deepcopy(EXAMPLE["dependents"][0])])
        r["qualifying_person"] = "Ana"
        r["paid_over_half_cost_of_home"] = True
        r["unmarried_or_lived_apart"] = True
        x, st = run(r)
        self.assertEqual(st["L"]["10b"], 0)
        self.assertIn("child", " ".join(x["notes"]).lower())
        self.assertEqual(st["L"]["15"], 80)         # 21,000 - 19,125 = 1,875 x 4.25% = 79.69

    def test_social_security_and_refund(self):
        """Neither is taxed."""
        r = one(ssa_1099=[{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}])
        x, st = run(r)
        self.assertEqual(st["S"]["19"], x["federal"]["f1040"]["6b"])
        self.assertEqual(st["S"]["19"], 17000)

    def test_other_states_bonds(self):
        r = one(tax_exempt_interest=[{"payer": "Example Fund", "amount": 900, "private_activity": 0, "north_carolina_exempt": 250}])
        self.assertEqual(run(r)[1]["S"]["1"], 650)
        del r["tax_exempt_interest"][0]["north_carolina_exempt"]
        with self.assertRaisesRegex(engine.InputError, "north_carolina_exempt"):
            run(r)

    def test_pensions(self):
        """Both questions are needed when there's a 1099-R, and together can't be more than what was taxed."""
        for key in ("bailey_retirement", "uniformed_services_retirement", "railroad_pension"):
            r = copy.deepcopy(EXAMPLE)
            del r["north_carolina"][key]
            with self.assertRaisesRegex(engine.InputError, key):
                run(r)
        r = copy.deepcopy(EXAMPLE)
        r["north_carolina"]["bailey_retirement"] = 1
        with self.assertRaisesRegex(engine.InputError, "more than"):
            run(r)

    def test_a_railroad_pension_is_not_taxed(self):
        """D-401 booklet, PDF page 18: Schedule S line 19 takes out Tier 1 and Tier 2 railroad retirement."""
        r = one(retirement_income=[{"payer": "Railroad Retirement Board", "owner": "taxpayer", "kind": "pension", "code": "7", "box1": 10000, "box2a": 10000}])
        r["north_carolina"].update(bailey_retirement=0, uniformed_services_retirement=0, railroad_pension=0)
        taxed = run(r)[1]
        r["north_carolina"]["railroad_pension"] = 10000
        st = run(r)[1]
        self.assertEqual((st["S"]["19"], taxed["L"]["14"] - st["L"]["14"]), (10000, 10000))

    def test_use_tax_rounds_at_the_end(self):
        """The worksheet on PDF page 26: $100 in Wake County is $7.25. Less $2.60 is $4.65."""
        r = one()
        r["north_carolina"].update(county="Wake", use_tax={"purchases": 100, "sales_tax_paid": 2.6})
        self.assertEqual(run(r)[1]["L"]["18"], 5)

    def test_stops(self):
        for key in ("other_adjustments", "other_credits"):
            r = one()
            r["north_carolina"][key] = True
            x, st = run(r)
            self.assertIsNone(st)
            self.assertIn("NC", x["state_stops"])

    def test_underpayment_note(self):
        """Tax after withholding of 1,000 or more may bring interest."""
        r = one()
        for held, warns in ((1009, False), (1008, True)):       # tax is 2,008
            r["w2s"][0]["state"][0]["tax"] = held
            self.assertEqual("D-422" in " ".join(run(r)[0]["notes"]), warns, held)


class Paper(unittest.TestCase):
    def pages(self, r):
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private({"taxpayer_ssn": "000-12-3456"}, x["federal"]["deps"])
        text = [" ".join(p.extract_text().split()) for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: Path("/nowhere"), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(text) if "How to file your North Carolina return" in t)
        return text[at], " ".join(text[at + 1:])

    def test_where_it_goes(self):
        steps, _ = self.pages(EXAMPLE)
        self.assertIn("PO BOX R RALEIGH, NC 27634-0001", steps)
        r = one()
        r["w2s"][0]["state"][0]["tax"] = 1500
        steps, _ = self.pages(r)
        self.assertIn("PO BOX 25000 RALEIGH, NC 27640-0640", steps)
        self.assertIn("D-400V", steps)

    def test_nothing_by_hand(self):
        """The web-fill form only takes a signature in ink."""
        steps, table = self.pages(EXAMPLE)
        self.assertNotIn("by hand.", steps)
        self.assertIn("Type the Social Security numbers", table)
        self.assertNotIn("000-12-3456", table)

    def test_federal_copy(self):
        """It's only needed when the federal return shows an address outside North Carolina."""
        self.assertNotIn("a copy of your federal return", self.pages(EXAMPLE)[0])
        r = copy.deepcopy(EXAMPLE)
        r["address"].update(city="Danville", state="VA", zip="24541")
        self.assertIn("a copy of your federal return", self.pages(r)[0])

    def test_boxes(self):
        table = self.pages(EXAMPLE)[1]
        for words in ("Married Filing Jointly", "WAKE", "N.C. Standard Deduction"):
            self.assertIn(words, table)


if __name__ == "__main__":
    unittest.main()
