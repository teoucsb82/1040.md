"""Maine. The expected numbers come from the 2025 booklet's tables and example, or were worked out by hand from the forms."""
import copy
import json
import re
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
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/maine.json").read_text())

# The booklet's sales tax fairness credit tables: the top of each row, then the credit for each number of children.
SINGLE = """25450 155 25950 145 26450 135 26950 125 27450 115 27950 105 28450 95 28950 85 29450 75 29950 65 30450 55 30950 45 31450 35 31950 25 32450 15 32950 5 33450 0"""
JOINT = """50950 215 250 280 51950 195 230 260 52950 175 210 240 53950 155 190 220 54950 135 170 200 55950 115 150 180 56950 95 130 160 57950 75 110 140 58950 55 90 120 59950 35 70 100
           60950 15 50 80 61950 0 30 60 62950 0 10 40 63950 0 0 20 64950 0 0 0"""
HEAD = """38200 215 250 280 38950 200 235 265 39700 185 220 250 40450 170 205 235 41200 155 190 220 41950 140 175 205 42700 125 160 190 43450 110 145 175 44200 95 130 160 44950 80 115 145
          45700 65 100 130 46450 50 85 115 47200 35 70 100 47950 20 55 85 48700 5 40 70 49450 0 25 55 50200 0 10 40 50950 0 0 25 51700 0 0 10 52450 0 0 0"""


class Worksheets(unittest.TestCase):
    def test_tax_rows(self):
        """Rows from all over the printed table: single, joint, head of household."""
        from states.me import tax
        for low, *expected in ((100, 9, 9, 9), (24200, 1407, 1407, 1407), (26700, 1552, 1552, 1552), (26800, 1557, 1557, 1557), (29800, 1760, 1731, 1731), (40100, 2455, 2329, 2329), (40200, 2462, 2335, 2335), (51800, 3245, 3007, 3118),
                               (53500, 3360, 3106, 3233), (53600, 3366, 3112, 3240), (63400, 4028, 3774, 3901), (63500, 4035, 3781, 3908), (70000, 4500, 4219, 4347), (95100, 6295, 5914, 6041), (95200, 6302, 5920, 6048), (99900, 6638, 6238, 6384)):
            for status, x in zip(("single", "mfj", "hoh"), expected):
                self.assertEqual((tax(low, status, DATA), tax(low + 99, status, DATA)), (x, x), (low, status))
            self.assertEqual(tax(low, "qss", DATA), expected[1])

    def test_tax_whole_table(self):
        """Each column of the 1,000 printed rows from 0 to 100,000 adds up to this. The first row there is 3 for everything under 100."""
        from states.me import tax
        for status, printed in (("single", 3181023), ("mfj", 3002412), ("hoh", 3070606)):
            self.assertEqual(sum(tax(low + 50, status, DATA) for low in range(0, 100000, 100)), printed)

    def test_tax_ends(self):
        """The booklet has no tax under 50. From 100,000 it's the table's formula for single (6,638) and head of household (6,384), and the rate schedule for joint."""
        from states.me import tax
        for status, income, expected in (("single", -5, 0), ("single", 0, 0), ("single", 49, 0), ("single", 50, 3), ("mfj", 99, 3), ("single", 100000, 6638), ("hoh", 100000, 6384), ("mfj", 100000, 3109 + 3132),
                                         ("single", 120000, 6638 + 1430), ("hoh", 120000, 6384 + 1430), ("mfj", 126899, 8057), ("mfj", 126900, 8057), ("qss", 226900, 8057 + 7150)):
            self.assertEqual(tax(income, status, DATA), expected, (status, income))

    def test_phaseout(self):
        """130,000 for a single person is 30,000 over, and 30,000 / 75,000 = .4000. 40% of 15,000 is 6,000."""
        from states.me import phaseout
        r = DATA["deduction_phaseout"]
        self.assertEqual(phaseout(15000, 100000, "single", r), {})
        self.assertEqual({k: phaseout(15000, 130000, "single", r)[k] for k in ("3", "7", "8")}, {"3": 30000, "7": 6000, "8": 9000})
        self.assertEqual(str(phaseout(15000, 130000, "single", r)["5"]), "0.4000")
        self.assertEqual((phaseout(15000, 175000, "single", r)["8"], phaseout(15000, 900000, "single", r)["8"]), (0, 0))
        self.assertEqual(phaseout(22500, 160000, "hoh", r)["7"], 2000)                  # 10,000 / 112,500 = .0889, and .0889 x 22,500 = 2,000.25
        self.assertEqual(phaseout(30000, 200051, "mfj", r)["7"], 0)                     # 1 / 150,000 = .0000
        self.assertEqual(phaseout(30000, 210050, "qss", r)["7"], 2001)                  # .0667
        r = DATA["exemption_phaseout"]
        self.assertEqual((phaseout(5150, 395950, "single", r)["8"], phaseout(5150, 366750, "hoh", r), phaseout(10300, 525100, "mfj", r)["8"]), (2575, {}, 0))

    def test_sales_tax_credit_tables(self):
        """Every row, at both ends."""
        from states.me import sales_tax_credit
        for status, table, columns in (("single", SINGLE, 1), ("mfj", JOINT, 3), ("qss", JOINT, 3), ("hoh", HEAD, 3)):
            cells, low = [int(x) for x in table.split()], 0
            for at in range(0, len(cells), columns + 1):
                top, credits = cells[at], cells[at + 1:at + 1 + columns]
                for income in (low, top):
                    for n, x in enumerate(credits):
                        kids = n + 1 if status == "hoh" else n
                        self.assertEqual(sales_tax_credit(income, kids, status, DATA), x, (status, income, kids))
                low = top + 1
        self.assertEqual(sales_tax_credit(59900, 3, "mfj", DATA), 100)          # the booklet's example
        self.assertEqual((sales_tax_credit(1000, 0, "hoh", DATA), sales_tax_credit(1000, 5, "single", DATA)), (215, 155))

    def test_dependent_credit(self):
        """305 for each at 6 or older, 610 for each younger one, less 20 for each 500 or part of it over the limit."""
        from states.me import dependent_credit
        for older, young, agi, status, expected in ((2, 0, 50000, "mfj", 610), (1, 1, 150000, "mfj", 915), (1, 1, 150001, "mfj", 895), (1, 1, 150500, "qss", 895), (1, 1, 150501, "mfj", 875), (1, 0, 107500, "single", 5), (1, 0, 107501, "single", 0),
                                                    (0, 2, 125000, "hoh", 1220), (0, 2, 126000, "hoh", 1180)):
            self.assertEqual(dependent_credit(older, young, agi, status, DATA)["11"], expected, (older, young, agi, status))

    def test_property_tax_credit(self):
        """Income 40,000 for a joint return with one child: 4% is 1,600."""
        from states.me import property_tax_credit

        def credit(income, tax=0, rent=0, utilities=0, status="mfj", kids=1, old=False, veteran=False):
            return property_tax_credit(income, {"tax": tax, "rent": rent, "utilities": utilities, "veteran": veteran}, kids, old, status, DATA)
        x = credit(40000, tax=2000)
        self.assertEqual([x[k] for k in ("4", "6", "8", "9", "10", "11", "12", "13", "14a", "15", "16")], [2000, 2000, 4050, 2000, 1600, 400, 1000, 400, 0, 400, 400])
        x = credit(40000, rent=12000, utilities=None)               # 1,800 of utilities, 15% of 10,200 is 1,530
        self.assertEqual([x.get(k, 0) for k in ("5a", "5c", "5d", "5e", "6", "10", "16")], [12000, 1800, 10200, 1530, 1530, 1600, 0])
        self.assertEqual(credit(30000, rent=12000)["16"], 600)       # 1,800 - 1,200
        self.assertEqual(credit(30000, rent=12000, utilities=2000)["16"], 300)      # 15% of 10,000
        self.assertEqual((credit(0, tax=9000)["16"], credit(0, tax=9000, old=True)["16"]), (1000, 2000))
        self.assertEqual(credit(80000, tax=9000, old=True)["16"], 900)              # 4,100 - 3,200
        self.assertEqual((credit(0, tax=9000, veteran=True)["16"], credit(0, tax=1500, veteran=True)["16"]), (2000, 1500))
        self.assertEqual([credit(60000, tax=9000, status=s, kids=n)["16"] for s, n in (("single", 0), ("single", 2), ("hoh", 0), ("hoh", 1), ("hoh", 2), ("mfj", 0), ("mfj", 1), ("qss", 1), ("qss", 0))], [150, 150, 900, 900, 1000, 900, 1000, 1000, 900])

    def test_pension(self):
        """The booklet's lines P1 to P10."""
        from states.me import pension
        self.assertEqual([pension(20000, 0, 0, 60000, "single", DATA)[k] for k in ("P4", "P5", "P8", "P10")], [48216, 20000, 20000, 20000])
        self.assertEqual([pension(60000, 30000, 7000, 60000, "single", DATA)[k] for k in ("P4", "P5", "P8", "P9", "P10")], [18216, 18216, 18216, 7000, 25216])
        self.assertEqual(pension(20000, 50000, 0, 60000, "single", DATA)["P10"], 0)
        x = pension(60000, 0, 5000, 150000, "single", DATA)         # 25,000 / 100,000 = .2500, and a quarter of 48,216 is 12,054
        self.assertEqual((str(x["P6"]), x["P7"], x["P8"], x["P10"]), ("0.2500", 12054, 36162, 41162))
        self.assertEqual([pension(10000, 0, 0, agi, s, DATA)["P8"] for agi, s in ((125000, "single"), (225000, "single"), (187500, "hoh"), (237500, "hoh"), (250000, "mfj"), (260000, "qss"))], [10000, 0, 10000, 5000, 10000, 9000])

    def test_adult_care_rate(self):
        from states.me import adult_care_credit
        for cost, people, agi, expected in ((3000, 1, 15000, 263), (3000, 1, 15001, 255), (9000, 1, 43000, 158), (9000, 2, 43001, 300), (6000, 2, 10000, 525)):
            self.assertEqual(adult_care_credit(cost, people, agi, DATA)["6"], expected, (cost, people, agi))


def family(**maine):
    r = json.loads((ROOT / "examples/states/me.json").read_text())
    r["maine"].update(maine)
    return r


def w2(owner, employer, wages, tax=0, state="ME", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, kids=(), **maine):
    """A couple with wages of a and b, and a child born in each of the years in kids."""
    r = family(college_savings=[], student_loans={}, home={}, use_tax=0)
    r["maine"].update(maine)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=f"{y}-03-10", months_lived_with_you=12) for n, y in zip(("Ana", "Leo", "Rosa", "Max"), kids)], interest=[], itemized_deductions={}, qbi_loss_carryforward=0,
             w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def single(wages=0, kids=(), status="single", born="1985-04-12", **maine):
    r = pair(wages, kids=kids, **maine)
    del r["spouse"]
    r["filing_status"], r["taxpayer"]["birth_date"] = status, born
    if status == "qss":
        r["spouse_death_year"] = 2024
    return r


def maine(r):
    x = engine.compute(copy.deepcopy(r))
    if "ME" in x["state_stops"]:
        raise AssertionError(x["state_stops"]["ME"])
    return x["states"]["ME"]


def lines(r, *keys, form="L"):
    x = maine(r)[form]
    return [x.get(k, 0) for k in keys]


def notes(r):
    return " ".join(engine.compute(copy.deepcopy(r))["notes"])


def plan(box1, kind="pension", owner="taxpayer", code="7", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": code, "box1": box1, "box2a": box1, "maine_kind": kind, **more}


def ira(box1, owner="taxpayer", code="7", **more):
    return {"owner": owner, "payer": "Example IRA", "kind": "ira", "code": code, "box1": box1, "nondeductible_contributions": False, "converted_to_roth": False, **more}


def benefits(box5, owner="taxpayer"):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def day_care(cost, *who):
    return {"providers": [{"name": "Example Day Care", "address": "5 Sample Road, Portland, ME 04101", "paid": cost, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
            "people": [{"who": w, "expenses": cost // len(who), "cannot_care_for_self": False} for w in who]}


LOAN = {"degree": "bachelor", "graduated": "2015-05-10", "school_state": "ME", "paid": 3000, "carried_in": 0, "credit_before": 0, "first_claim": False}


class Maine(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(copy.deepcopy(r))["state_stops"].get("ME", "it didn't stop"))

    def asks(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        self.assertIn(words, str(e.exception))

    def test_example(self):
        """AGI 65,602 less 40 of Treasury interest and 1,000 of college savings is 64,562. Less 30,000 and 10,300 it's 24,262, and the table says 1,407.
        Credits: 2 x 305 = 610 for the children, 1,100 of student loan payments, and 3,400 of property tax less 4% of 65,602 (2,624) = 776. Withholding is 700 + 500.40.
        Use tax is .04% of 64,562 = 26. 1,200 + 1,710 + 776 = 3,686, less 1,407 is 2,279, less 26 is 2,253."""
        st = maine(family())
        self.assertEqual([st["L"][k] for k in ("13", "13a", "14", "15a", "15b", "16", "17", "18", "19", "20", "22", "23", "24")], [2, 2, 65602, 0, 1040, 64562, 30000, 10300, 24262, 1407, 1407, 0, 1407])
        self.assertEqual([st["L"][k] for k in ("25a", "25b", "25c", "25d", "25e", "25f", "27", "28", "29", "30", "33", "34b", "35")], [1200, 0, 1710, 776, 0, 3686, 3686, 2279, 0, 26, 2253, 2253, 0])
        self.assertEqual((st["refund"], st["owed"]), (2253, 0))

    def test_owes(self):
        """Single, 60,000: 60,000 - 15,000 - 5,150 = 39,850. The 39,800 row: 1,554 + 6.75% of 13,050 = 2,434.88, so 2,435."""
        st = maine(single(60000))
        self.assertEqual((st["L"]["19"], st["L"]["20"], st["owed"], st["refund"]), (39850, 2435, 2435, 0))

    def test_each_status(self):
        """90,000 of wages. Single 69,850: 4,028 + 7.15% of 6,400 = 4,485.60. Head of household 90,000 - 22,500 - 5,150 = 62,350: 2,332 + 6.75% of 22,150 = 3,827.13.
        Surviving spouse 90,000 - 30,000 - 5,150 = 54,850: 3,109 + 6.75% of 1,250 = 3,193.38. Joint 49,700: 5.8% of 49,750 = 2,885.50."""
        for r, expected in ((single(90000), [1, 15000, 5150, 69850, 4486]), (single(90000, (2012,), "hoh"), [1, 22500, 5150, 62350, 3827]), (single(90000, (2012,), "qss"), [1, 30000, 5150, 54850, 3193]), (pair(90000), [2, 30000, 10300, 49700, 2886])):
            self.assertEqual(lines(r, "13", "17", "18", "19", "20"), expected, r["filing_status"])

    def test_surviving_spouse_needs_a_year(self):
        r = single(50000, (2012,), "qss")
        del r["spouse_death_year"]
        self.asks(r, "spouse_death_year")

    def test_use_tax_and_balance(self):
        """The refund first pays the use tax: 2,500 - 2,435 = 65, less 40 is 25. With 100 of use tax they owe 35."""
        r = single(60000, use_tax=40)
        r["w2s"][0]["state"][0]["tax"] = 2500
        self.assertEqual(lines(r, "28", "29", "30", "33", "34b", "35"), [65, 0, 40, 25, 25, 0])
        r["maine"]["use_tax"] = 100
        self.assertEqual(lines(r, "28", "33", "35"), [65, 0, 35])
        self.assertEqual(lines(single(60000, use_tax=100), "28", "29", "35"), [0, 2435, 2535])

    def test_big_purchases(self):
        """.04% of 60,000 is 24. 5.5% of 2,000 is 110."""
        r = single(60000, use_tax="table", big_purchases=2000)
        self.assertEqual(lines(r, "30"), [134])
        del r["maine"]["big_purchases"]
        self.asks(r, "big_purchases")

    def test_payments(self):
        r = single(60000, credit_from_last_year=50, extension_payment=200)
        r["estimated_payments"] = {"federal": 0, "maine": 400}
        self.assertEqual(lines(r, "25b", "25f", "29"), [650, 650, 1785])

    def test_underpayment_note(self):
        self.assertIn("2210ME", notes(single(60000)))
        r = single(60000)
        r["w2s"][0]["state"][0]["tax"] = 1436
        self.assertNotIn("2210ME", notes(r))            # 2,435 - 1,436 = 999

    # ------------------------------------------------ deductions and exemptions

    def test_older_and_blind(self):
        """Born January 1, 1961 counts as 65. Two boxes for a single person, and four on a joint return."""
        self.assertEqual(lines(single(40000, born="1961-01-01"), "17"), [17000])
        self.assertEqual(lines(single(40000, born="1961-01-02"), "17"), [15000])
        r = single(40000, born="1950-01-01")
        r["taxpayer"]["blind"] = True
        self.assertEqual(lines(r, "17"), [19000])
        r = pair(90000)
        for who in ("taxpayer", "spouse"):
            r[who].update(birth_date="1950-05-05", blind=True)
        self.assertEqual(lines(r, "17"), [36400])
        self.assertEqual(lines(single(90000, (2012,), "qss", born="1950-05-05"), "17"), [31600])
        self.assertEqual(lines(single(90000, (2012,), "hoh", born="1950-05-05"), "17"), [24500])

    def test_federal_extras_stay_out(self):
        """The deductions for seniors, tips, overtime and car loans come after AGI, so Maine never sees them."""
        r = single(60000)
        r["extra_deductions"] = {"qualified_tips": [{"employer": "A", "amount": 5000}]}
        self.assertEqual(lines(r, "14", "19"), [60000, 39850])

    def test_can_be_claimed(self):
        """No exemption, no sales tax fairness credit, no earned income credit. The standard deduction chart has no smaller amount for them. 20,000 - 15,000 = 5,000: 5.8% of 5,050 is 293."""
        r = single(20000, born="2004-04-12")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["eitc"]["qualifying_child_of_another"] = True
        self.assertEqual(lines(r, "13", "17", "18", "19", "20", "25c", "25e"), [0, 15000, 0, 5000, 293, 0, 0])

    def test_one_spouse_can_be_claimed(self):
        r = pair(20000, 20000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "13", "18", "25e"), [1, 5150, 0])
        self.assertIn("sales tax fairness credit", notes(r))
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "13", "18"), [0, 0])

    def itemizer(self, **more):
        """Single, 90,000. 5,000 of state tax, 6,000 real estate, 400 car tax, 20,000 mortgage interest: 31,400 on federal Schedule A."""
        r = single(90000)
        r["w2s"][0]["state"][0]["tax"] = 5000
        r["itemized_deductions"] = {"real_estate_tax": 6000, "personal_property_tax": 400, "mortgage_interest": 20000, "mortgage_within_limits": True, **more}
        return r

    def test_itemized(self):
        """Income tax comes off: 31,400 - 11,400 + 6,400 = 26,400."""
        self.assertEqual(lines(self.itemizer(), "1", "2a", "2d", "2f", "3b", "3c", "3e", "4", "5", "6", "7", form="S2"), [31400, 11400, 0, 11400, 6000, 400, 6400, 26400, 36300, 26400, 26400])
        self.assertEqual(lines(self.itemizer(), "17", "19"), [26400, 58450])

    def test_itemized_most(self):
        """36,300 is the most, and medical costs go on top. Medical: 16,750 less 7.5% of 90,000 (6,750) is 10,000. 40,000 of interest + 6,400 = 46,400."""
        r = self.itemizer(mortgage_interest=40000, medical_expenses=16750)
        self.assertEqual(lines(r, "1", "2d", "2f", "4", "6", "7", form="S2"), [61400, 10000, 21400, 46400, 36300, 46300])

    def test_standard_beats_itemized(self):
        """Federal Schedule A is 5,000 + 12,000 = 17,000 and beats 15,750. Without the state tax it's 12,000, so Maine's 15,000 is better. The box for itemizing on the federal return is still checked."""
        r = single(90000)
        r["w2s"][0]["state"][0]["tax"] = 5000
        r["itemized_deductions"] = {"mortgage_interest": 12000, "mortgage_within_limits": True}
        st = maine(r)
        self.assertEqual((st["L"]["17"], st["S2"], st["itemized"], st["federal_itemized"]), (15000, {}, False, True))

    def test_deduction_phaseout(self):
        """Single, 130,000: 40% of the deduction goes. 130,000 - 9,000 - 5,150 = 115,850, and 6,638 + 7.15% of 15,850 = 7,771.28."""
        self.assertEqual(lines(single(130000), "17", "18", "19", "20"), [9000, 5150, 115850, 7771])
        r = self.itemizer()
        r["w2s"] = [w2("taxpayer", "A", 130000, 5000)]
        self.assertEqual(lines(r, "17"), [15840])               # 60% of 26,400

    def test_exemption_phaseout(self):
        """Joint, 425,100: 25,000 / 125,000 = .2000 of 10,300 is 2,060. The deduction is gone. 416,860: 8,057 + 7.15% of 289,960 = 28,789.14."""
        self.assertEqual(lines(pair(425100), "17", "18", "19", "20"), [0, 8240, 416860, 28789])

    # ------------------------------------------------ income Maine adds or takes off

    def test_additions(self):
        """100 of other states' interest in 300 of bonds that are part Maine's, and 3,000 of MainePERS contributions."""
        r = single(50000, mainepers_contributions=3000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "owner": "taxpayer", "amount": 300, "private_activity": 0, "maine_exempt": 200}]
        self.assertEqual(lines(r, "1", "3", "11", form="S1A"), [100, 3000, 3100])
        self.assertEqual(lines(r, "16"), [53100])
        del r["tax_exempt_interest"][0]["maine_exempt"]
        self.asks(r, "maine_exempt")

    def test_subtractions(self):
        """Fund dividends from Treasuries, a taxed state refund, and pay from a base outside Maine."""
        r = single(50000, us_government_dividends=70, military_pay_outside_maine=20000)
        r["interest"] = [{"payer": "US Treasury bills", "owner": "taxpayer", "amount": 40, "us_treasury": 40}]
        r["dividends"] = [{"payer": "Example Fund", "owner": "taxpayer", "ordinary": 200, "qualified": 0, "capital_gain_distributions": 0}]
        r["state_refund"] = {"amount": 300, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 3000, "line_5e": 3000, "line_17": 30000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "1", "2", "5", "27", form="S1S"), [110, 300, 20000, 20410])
        r["maine"]["military_pay_outside_maine"] = 50001
        self.asks(r, "military_pay_outside_maine")

    def test_college_savings(self):
        """1,000 for each beneficiary, even with two entries. Nothing above 100,000 for a single person, or 200,000 for the rest."""
        saved = [{"beneficiary": "Ana Sample", "amount": 700}, {"beneficiary": "ana  sample", "amount": 700}, {"beneficiary": "Leo Sample", "amount": 400}]
        for r, expected in ((single(100000, college_savings=saved), 1400), (single(100001, college_savings=saved), 0), (single(200000, (2012,), "hoh", college_savings=saved), 1400), (single(200001, (2012,), "hoh", college_savings=saved), 0),
                            (pair(200000, college_savings=saved), 1400), (single(200000, (2012,), "qss", college_savings=saved), 1400)):
            self.assertEqual(lines(r, "8", form="S1S"), [expected])

    def test_social_security_and_pension(self):
        """Born 1950. 30,000 of Social Security, and 40,000 from a pension. Half of 30,000 + 40,000 = 55,000. The taxed part is 4,500 + 85% of 21,000 = 22,350. AGI 62,350.
        P4 is 48,216 - 30,000 = 18,216. 62,350 - 22,350 - 18,216 = 21,784."""
        r = single(born="1950-04-12")
        r["ssa_1099"], r["retirement_income"] = [benefits(30000)], [plan(40000)]
        self.assertEqual(lines(r, "3", "4", "27", form="S1S"), [22350, 18216, 40566])
        self.assertEqual(lines(r, "14", "16", "17", "19"), [62350, 21784, 17000, 0])
        p = maine(r)["P"]["taxpayer"]
        self.assertEqual([p[k] for k in ("P1", "P3", "P4", "P5", "P8", "P9", "P10")], [40000, 30000, 18216, 18216, 18216, 0, 18216])

    def test_each_spouse_alone(self):
        """One spouse's Social Security doesn't lower the other's limit."""
        r = pair()
        for who in ("taxpayer", "spouse"):
            r[who]["birth_date"] = "1950-05-05"
        r["ssa_1099"] = [benefits(40000)]
        r["retirement_income"] = [plan(30000), plan(60000, owner="spouse")]
        p = maine(r)["P"]
        self.assertEqual((p["taxpayer"]["P10"], p["spouse"]["P10"]), (8216, 48216))

    def test_military_and_railroad(self):
        """Military retirement comes off in full. So does railroad retirement, on line 3, and it uses up the limit for other pensions: 48,216 - 30,000 = 18,216."""
        r = single(born="1950-04-12")
        r["retirement_income"] = [plan(25000, "military"), plan(30000, "railroad"), plan(20000), plan(4000, "military_survivor")]
        self.assertEqual(lines(r, "3", "4", "6", "27", form="S1S"), [30000, 25000 + 18216, 4000, 77216])

    def test_mainepers(self):
        """12,000 in box 2a and 11,000 in box 16: 1,000 on line 7, and 11,000 is pension."""
        r = single(born="1950-04-12")
        r["retirement_income"] = [plan(12000, "mainepers", maine_already_taxed=1000)]
        self.assertEqual(lines(r, "4", "7", form="S1S"), [11000, 1000])
        del r["retirement_income"][0]["maine_already_taxed"]
        self.asks(r, "maine_already_taxed")

    def test_pensions_that_do_not_count(self):
        """Code 1 pays the extra 10% federal tax, so Maine gives nothing. Nor for money from someone else's work, or money before 55 that isn't equal payments for life."""
        r = single(born="1980-04-12")
        r["retirement_income"] = [ira(9000, code="1", early_exception=False)]
        self.assertEqual(lines(r, "14", "15b"), [9000, 0])
        self.assertIn("extra 10% federal tax", notes(r))
        r["retirement_income"] = [ira(9000, code="2")]
        self.asks(r, "maine_early")
        r["retirement_income"][0]["maine_early"] = 2000
        self.assertEqual(lines(r, "4", form="S1S"), [7000])
        r["retirement_income"] = [plan(9000, "not_qualified")]
        self.assertEqual(lines(r, "4", form="S1S"), [0])

    def test_turning_55(self):
        """Already 55 on January 1, 2025: born January 1, 1970 or earlier."""
        r = single(born="1970-01-01")
        r["retirement_income"] = [ira(9000, code="2")]
        self.assertEqual(lines(r, "4", form="S1S"), [9000])
        r["taxpayer"]["birth_date"] = "1970-01-02"
        self.asks(r, "maine_early")

    def test_inherited_ira(self):
        """Code 4 is money from someone who died, and it only counts from a husband or wife."""
        r = single(born="1950-04-12")
        r["retirement_income"] = [ira(9000, code="4")]
        self.asks(r, "maine_kind")
        for kind, expected in (("pension", 9000), ("not_qualified", 0)):
            r["retirement_income"][0]["maine_kind"] = kind
            self.assertEqual(lines(r, "4", form="S1S"), [expected])

    def test_pension_kind_is_asked(self):
        r = single(born="1950-04-12")
        r["retirement_income"] = [plan(9000)]
        del r["retirement_income"][0]["maine_kind"]
        self.asks(r, "maine_kind")

    # ------------------------------------------------ Schedule A

    def test_children(self):
        """Joint, 30,000, children of 4 and 10: 610 + 305. The federal earned income credit for two is the 7,152 maximum, and a quarter is 1,788. Sales tax fairness credit 280."""
        st = maine(pair(30000, kids=(2021, 2015)))
        self.assertEqual([st["A"][k] for k in ("1", "4", "9")], [915, 1788, 2703])
        self.assertEqual((st["L"]["20"], st["L"]["25c"], st["L"]["25e"], st["refund"]), (0, 2703, 280, 2983))

    def test_sixth_birthday(self):
        """Under 6 at the end of the year: born in 2020 or later."""
        r = pair(60000, kids=(2019, 2020))
        r["dependents"][0]["birth_date"], r["dependents"][1]["birth_date"] = "2019-12-31", "2020-01-02"
        self.assertEqual(lines(r, "1", "3", form="DC"), [1, 1])

    def test_no_children(self):
        """Single, 40 years old, 10,000 of wages. The federal credit is the 649 maximum, and Maine pays 50%: 324.50, so 325."""
        self.assertEqual(lines(single(10000), "1", "2", "3", form="E"), [649, 0, 325])

    def test_young_worker(self):
        """At 20 there's no federal credit, and Maine still pays half of what it would have been. The copy of the federal worksheet goes with the return."""
        st = maine(single(10000, born="2005-04-12"))
        self.assertEqual((st["A"]["4"], st["pro_forma"]["1"], st["pro_forma"]["6"]), (325, 10000, 649))
        self.assertEqual(lines(single(10000, born="2008-01-02"), "4", form="A"), [0])           # 17
        self.assertEqual(lines(single(10000, born="2008-01-01"), "4", form="A"), [325])         # 18, because January 1 counts as the day before

    def test_young_couple_someone_can_claim(self):
        """The federal steps skip the question about being claimed on a joint return, so it only stops someone who files alone."""
        r = pair(10000)
        for who in ("taxpayer", "spouse"):
            r[who]["birth_date"] = "2005-04-12"
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "4", form="A"), [325])
        r = single(10000, born="2005-04-12")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "4", form="A"), [0])

    def test_young_worker_with_a_business(self):
        """9,000 of profit: 92.35% is 8,312, and the self-employment tax on it is 1,272. Half is 636, so earnings and AGI are both 8,364. The federal row from 8,350: 7.65% of 8,375 = 640.69. Half of 641 is 320.50."""
        r = single(born="2005-04-12")
        r["businesses"] = [business(9000)]
        st = maine(r)
        self.assertEqual([st["pro_forma"][k] for k in ("1a", "1d", "1e", "4b", "7", "8", "11")], [9000, 636, 8364, 8364, 641, 8364, 641])
        self.assertEqual(st["A"]["4"], 321)

    def test_over_64(self):
        """The booklet says "at least 18", and the law stops at 25. The smaller amount is on the return, with a note."""
        r = single(10000, born="1955-04-12")
        self.assertEqual(lines(r, "4", form="A"), [0])
        self.assertIn("5219-S", notes(r))

    def test_child_care(self):
        """Joint, 60,000: the federal credit is 20% of 3,000 = 600. Maine pays a quarter, 150. Half of it at a Star 5 program: 300 x 25% + 300 x 50% = 225."""
        r = pair(30000, 30000, (2020,), star_5_child_care={})
        r["care"] = day_care(4000, "dependent 1")
        self.assertEqual(lines(r, "1", "1a", "2", "2a", "3", "4", "5", "6", form="CC"), [4000, 4000, 600, 600, 150, 150, 150, 0])
        r["maine"]["star_5_child_care"] = {"program": "Example Day Care", "certificate": "123", "expenses": 2000}
        self.assertEqual(lines(r, "1a", "1a star", "2a", "2a star", "3", "3 star", "4", form="CC"), [2000, 2000, 300, 300, 75, 150, 225])
        del r["maine"]["star_5_child_care"]
        self.asks(r, "star_5_child_care")

    def test_child_care_over_500(self):
        """Two children, 6,000 at a Star 5 program: the federal credit is 1,200, and half is 600. 500 is refundable, and 100 only lowers the tax."""
        r = pair(50000, 50000, (2020, 2021), star_5_child_care={"program": "Example Day Care", "certificate": "123", "expenses": 6000})
        r["care"] = day_care(6000, "dependent 1", "dependent 2")
        self.assertEqual(lines(r, "2", "11", "21", "23", form="A"), [500, 100, 100, 100])
        self.assertEqual(lines(r, "23"), [100])

    def test_adult_care(self):
        """Joint, 60,000: 20% of 6,000 is 1,200, and a quarter of that is 300. All of it is refundable."""
        who = [{"first": "Rosa", "last": "Sample", "expenses": 5000}, {"first": "Max", "last": "Sample", "expenses": 2500}]
        r = pair(60000, adult_care=who)
        self.assertEqual(lines(r, "2", "3", "5", "6", "7", "8", form="AC"), [6000, 60000, 1200, 300, 300, 0])
        r = pair(14000, adult_care=who)                         # 35% of 6,000 is 2,100, and a quarter is 525. There's no tax, so the last 25 is lost.
        self.assertEqual(lines(r, "3", "12", "23", form="A"), [500, 25, 0])

    def test_student_loans(self):
        """Up to 2,500 for each spouse, and 25,000 in a lifetime. Someone who earned 13,711 gets nothing."""
        r = pair(50000, 13712, student_loans={"taxpayer": LOAN, "spouse": dict(LOAN, paid=1000, carried_in=700)})
        self.assertEqual(lines(r, "5", form="A"), [4200])
        r["w2s"][1] = w2("spouse", "B", 13711)
        self.assertEqual(lines(r, "5", form="A"), [2500])
        r["maine"]["student_loans"]["taxpayer"] = dict(LOAN, credit_before=24000)
        self.assertEqual(lines(r, "5", form="A"), [1000])
        r["maine"]["student_loans"]["taxpayer"] = dict(LOAN, graduated="2007-12-31")
        self.asks(r, "2007")

    # ------------------------------------------------ Schedule PTFC/STFC

    def test_renter(self):
        """Single, 20,000, 12,000 of rent with heat, and they don't know how much was heat: 15% of 10,200 is 1,530, less 800 is 730. The sales tax credit is 155."""
        r = single(20000, home={"property_tax": 0, "rent": 12000, "rent_includes_utilities": True, "utilities": None, "landlord": "Example Rentals, 555-555-0144", "veteran_100_percent": False})
        self.assertEqual(lines(r, "25d", "25e"), [730, 155])
        for key in ("rent", "property_tax", "rent_includes_utilities", "landlord", "veteran_100_percent"):
            x = copy.deepcopy(r)
            del x["maine"]["home"][key]
            self.asks(x, key)
        del r["maine"]["home"]["utilities"]
        self.asks(r, "utilities")

    def test_total_income(self):
        """Wages 20,000, a business loss of 3,000 and a capital loss of 1,500 are added back. 9,000 of Social Security that isn't taxed, 200 of SSI and 100 of tax-exempt interest count too. 15,500 + 4,500 + 9,300 = 29,300."""
        r = single(20000, born="1950-04-12", ssi=200, home={"property_tax": 3000, "rent": 0, "veteran_100_percent": False})
        r["businesses"] = [business(1000, expenses={"supplies": 4000})]
        r["capital_loss_carryover"] = {"short": 1500, "long": 0}
        r["ssa_1099"] = [benefits(9000)]
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "owner": "taxpayer", "amount": 100, "private_activity": 0, "maine_exempt": 100}]
        self.assertEqual(lines(r, "2a", "2b", "2c", "2d", "3", "10", "16", form="T"), [15500, 9200, 100, 4500, 29300, 1172, 1828])

    def test_not_asked_when_it_cannot_matter(self):
        """Joint with no children, 82,500: 4% is 3,300, the whole benefit base."""
        r = pair(82500)
        for key in ("home", "ssi"):
            del r["maine"][key]
        self.assertEqual(maine(r)["T"], {})
        self.asks(dict(r, w2s=[w2("taxpayer", "A", 82000)]), "ssi")

    def test_january_1_birthday(self):
        """Born January 1, 1961: 65 for the deduction. The property tax credit asks about the year itself, so the smaller amount is used, with a note."""
        home = {"property_tax": 5000, "rent": 0, "veteran_100_percent": False}
        self.assertEqual(lines(single(30000, born="1960-12-31", home=home), "8", "12", "16", form="T"), [4100, 2000, 2000])
        r = single(30000, born="1961-01-01", home=home)
        self.assertEqual(lines(r, "8", "12", "16", form="T"), [2550, 1000, 1000])
        self.assertIn("January 1, 1961", notes(r))

    # ------------------------------------------------ what it can't do, and the paper

    def test_stops(self):
        self.stops(single(50000, other_adjustments=True), "takes")
        self.stops(single(50000, other_credits=True), "credit")
        r = single(50000)
        r["w2s"].append(w2("taxpayer", "B", 5000, state="NH"))
        self.stops(r, "NH")

    def test_cents_never_stop_it(self):
        r = family()
        r["w2s"][0].update(box1=38000.49, box3=38000.49, box5=38000.49)
        r["maine"].update(ssi=10.5, use_tax=3.49, mainepers_contributions=0.5, credit_from_last_year=1.5)
        r["maine"]["home"]["property_tax"] = 3400.51
        self.assertGreater(maine(r)["refund"], 0)

    def test_cents_when_a_part_is_the_whole(self):
        """9,000.40 is all of a payment that the return shows as 9,000."""
        r = single(born="1980-04-12")
        r["retirement_income"] = [plan(9000.4, "mainepers", maine_already_taxed=9000.4, code="2", maine_early=0)]
        self.assertEqual(lines(r, "4", "7", form="S1S"), [0, 9000])
        r["retirement_income"] = [plan(9000.4, code="2", maine_early=9000.4)]
        self.assertEqual(lines(r, "4", form="S1S"), [0])
        r["retirement_income"][0]["maine_early"] = 9002
        self.asks(r, "more than the whole amount")
        r = pair(30000, 30000, (2020,))
        r["care"] = day_care(4000, "dependent 1")
        r["maine"]["star_5_child_care"] = {"program": "Example Day Care", "certificate": "123", "expenses": 4000.3}
        self.assertEqual(lines(r, "1a", "1a star", form="CC"), [0, 4000])

    def packet(self, r, private=None):
        if setup_state.ready(2025, "ME"):
            self.skipTest("Maine's forms aren't downloaded")
        x = engine.compute(copy.deepcopy(r))
        private = prepare.clean_private(private or {}, x["federal"]["deps"])
        pages = PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages
        text = [p.extract_text() for p in pages]
        at = next(i for i, t in enumerate(text) if "How to file your Maine return" in t)
        return x["states"]["ME"], text[at:]

    def test_paper(self):
        """Maine wants capital letters, and no $ signs, commas or decimals."""
        st, text = self.packet(family())
        form = " ".join(text[1:])
        for words in ("MARIA T", "SAMPLE", "PORTLAND", "64562", "2253"):
            self.assertIn(words, form)
        self.assertNotIn("64,562", form)
        self.assertIn("1066", text[0])
        self.assertIn("Schedule PTFC/STFC", text[0])

    def test_payment_goes_to_another_box(self):
        _, text = self.packet(single(60000))
        self.assertIn("1067", text[0])
        self.assertIn("Treasurer, State of Maine", text[0])

    def test_large_refund_is_a_check(self):
        """Direct deposit is for 20,000 or less."""
        r = single(60000)
        r["w2s"][0]["state"][0]["tax"] = 22436
        bank = {"routing": "021000021", "account": "000123456789", "account_type": "checking"}
        st, text = self.packet(r, bank)
        self.assertEqual(st["refund"], 20001)
        self.assertNotIn("000123456789", " ".join(text))
        r["w2s"][0]["state"][0]["tax"] = 22435
        self.assertIn("000123456789", " ".join(self.packet(r, bank)[1]))

    def test_every_form(self):
        """A return that uses all of them, so that a box that isn't there would fail here."""
        r = pair(40000, 20000, (2020, 2021), student_loans={"taxpayer": dict(LOAN, first_claim=True), "spouse": dict(LOAN, degree="graduate")}, adult_care=[{"first": "Rosa", "last": "Sample", "expenses": 1000}],
                 star_5_child_care={"program": "Example Day Care", "certificate": "123", "expenses": 1500}, mainepers_contributions=500, home={"property_tax": 9000, "rent": 0, "veteran_100_percent": True})
        r["care"] = day_care(6000, "dependent 1", "dependent 2")
        r["retirement_income"] = [plan(5000, "military"), plan(3000, owner="spouse", maine_early=0)]
        r["itemized_deductions"] = {"real_estate_tax": 9000, "mortgage_interest": 25000, "mortgage_within_limits": True}
        st, text = self.packet(r)
        form = re.sub(r"\s+", " ", " ".join(text[1:]))
        for words in ("SCHEDULE 1A", "SCHEDULE 1S", "SCHEDULE 2", "SCHEDULE A", "SCHEDULE PTFC/STFC", "Child Care Credit Worksheet", "Adult Dependent Care Credit", "Dependent Exemption Tax Credit Worksheet"):
            self.assertIn(words, form)
        self.assertEqual(form.count("Name of Taxpayer (Graduate)"), 2)
        self.assertIn("transcript", " ".join(text[0].split()))


if __name__ == "__main__":
    unittest.main()
