"""Vermont. The expected numbers were worked out by hand from the 2025 instructions, tables and worksheets."""
import copy
import json
import re
import sys
import unittest
from datetime import date
from decimal import Decimal as D
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/vermont.json").read_text(), parse_float=D)


class Tables(unittest.TestCase):
    def check(self, status, *pairs):
        from states.vt import tax
        self.assertEqual([tax(x, status, DATA) for x, _ in pairs], [t for _, t in pairs], status)

    def test_table(self):
        """The tax at the middle of each $100 row, from the printed table on pages 14 to 18."""
        self.check("single", (0, 0), (99, 0), (100, 5), (199, 5), (5000, 169), (49399, 1653), (49400, 1658), (74999, 3341))
        self.check("hoh", (5099, 169), (66199, 2216), (66200, 2221), (74999, 2796))
        for status in ("mfj", "qss"):
            self.check(status, (5000, 169), (49400, 1657), (66200, 2219), (74999, 2511))

    def test_schedule(self):
        """Both sides of every edge. A row starts just over its first number, so 276,850 is still 9,135 + 7.6% of 105,850, or 17,179.60."""
        self.check("single", (75000, 3345), (119700, 6295), (119800, 6303), (249700, 16175), (249800, 16184), (250700, 16263))
        self.check("hoh", (75000, 2799), (171000, 9135), (171100, 9143), (276850, 17180), (276950, 17188))
        for status in ("mfj", "qss"):
            self.check(status, (75000, 2513), (82500, 2764), (82600, 2771), (85000, 2929), (199450, 10483), (199550, 10490), (304000, 18428), (304100, 18437))

    def test_child_credit(self):
        """$1,000, less $20 for each $1,000 or part of it over 125,000. The table is on page 5 of the IN-112 instructions."""
        from states.vt import child_credit
        self.assertEqual([child_credit(1, x, DATA) for x in (-500, 125000, 125001, 126000, 126001, 150000, 150001, 174000, 174001, 300000)], [1000, 1000, 980, 980, 960, 500, 480, 20, 0, 0])
        self.assertEqual(child_credit(3, 130500, DATA), 2640)

    def test_veteran_credit(self):
        """$250, less $5 for each full $100 over 25,000."""
        from states.vt import veteran_credit
        self.assertEqual([veteran_credit(x, DATA)["12"] for x in (-500, 25000, 25099, 25100, 27550, 29999)], [250, 250, 250, 245, 125, 5])
        self.assertEqual(veteran_credit(27550, DATA), {"8": 27550, "9": 2550, "10": 25, "11": 125, "12": 125})

    def test_school_districts(self):
        """Every code from 001 to 262 is on page 12."""
        self.assertEqual(sorted(DATA["school_districts"]), [f"{i:03}" for i in range(1, 263)])
        self.assertEqual([DATA["school_districts"][x] for x in ("035", "190", "255", "262")], ["Burlington", "Springfield", "Averill", "Warren's Gore"])


def family(**vermont):
    r = json.loads((ROOT / "examples/states/vt.json").read_text())
    r["vermont"].update(vermont)
    return r


def w2(owner, employer, wages, tax=0, state="VT", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"college_savings": [], "housing": "neither", "veteran": False}


def single(wages=0, tax=0, **vermont):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, "vermont": 0}, qbi_loss_carryforward=0, itemized_deductions={}, interest=[])
    r["vermont"] = {**f["vermont"], "full_year_health_coverage": {"taxpayer": True}, **vermont}
    return r


def pair(a=0, b=0, births=(), **vermont):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["vermont"].update(vermont)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, itemized_deductions={},
             w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def parent(births, wages=0, status="hoh", **vermont):
    r = pair(wages, births=births, **vermont)
    del r["spouse"]
    r["filing_status"] = status
    r["vermont"]["full_year_health_coverage"] = {"taxpayer": True}
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def vermont(r):
    return everything(r)["states"]["VT"]


def sheet(r, form, *keys):
    S = vermont(r)["V"][form]
    return [S.get(k, 0) for k in keys]


def lines(r, *keys):
    return sheet(r, "Form IN-111", *keys)


def adjustments(r, *keys):
    return sheet(r, "Schedule IN-112", *keys)


def notes(r):
    return " ".join(everything(r)["notes"])


def older(r, *people, day="1950-04-12"):
    for who in people:
        r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "vermont_kind": kind, **more}


def benefits(box5, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False, "vermont_railroad": railroad}


def interest(amount, **more):
    return {"payer": "Example Bank", "owner": "taxpayer", "amount": amount, **more}


def sale(gain, term="long"):
    return {"broker": "Example Broker", "description": "10 XYZ", "term": term, "proceeds": 50000 + gain, "cost": 50000, "on_1099b": True, "basis_reported_to_irs": True}


def business(receipts, owner="taxpayer"):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts}


def day_care(cost, *who):
    return {"providers": [{"name": "Example Day Care", "address": "5 Sample Road, Barre, VT 05641", "paid": cost, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
            "people": [{"who": w, "expenses": cost // len(who), "cannot_care_for_self": False} for w in who]}


class Stops(unittest.TestCase):
    def stops(self, r, *words):
        x = engine.compute(copy.deepcopy(r))
        self.assertIn("VT", x["state_stops"])
        for w in words:
            self.assertIn(w, x["state_stops"]["VT"])

    def asks(self, r, *words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        for w in words:
            self.assertIn(w, str(e.exception))


class Income(Stops):
    def test_example(self):
        """Wages 60,000 and interest 102 make 60,102. US interest of 40 comes off, then 15,300 and four exemptions of 5,300, which leaves 23,562. The table's row at 23,500 is 789.
        Gifts of 400 take off 20 and college savings of 600 take off 60. Leo's credit is 1,000. The federal earned income credit is 907, and 38% of it is 345."""
        r = family()
        self.assertEqual(lines(r, "1", "2", "3", "4", "5d", "5e", "6", "7", "8", "10", "11", "12", "13", "14", "16"), [60102, -40, 60062, 15300, 4, 21200, 36500, 23562, 789, 789, 400, 20, 20, 769, 769])
        self.assertEqual(lines(r, "18", "19", "20", "22", "23", "25", "26a", "26b", "26c", "26f", "27", "29", "30", "32"), [60, 60, 709, 0, 709, 709, 320, 0, 1345, 1665, 956, 956, 0, 0])
        self.assertEqual(sheet(r, "Schedule IN-112 Part II", "3", "4", "5", "6", "7", "13"), [1, 1000, 2, 907, 345, 1345])
        self.assertEqual((vermont(r)["refund"], vermont(r)["owed"]), (956, 0))

    def test_single(self):
        """40,000 - 7,650 - 5,300 = 27,050, in the row at 27,000: 906."""
        self.assertEqual(lines(single(40000), "4", "5a", "5d", "6", "7", "8", "20", "32"), [7650, 1, 1, 12950, 27050, 906, 906, 906])

    def test_someone_else_can_claim_them(self):
        """No exemption, and the whole standard deduction: 40,000 - 7,650 = 32,350, in the row at 32,300: 1,084."""
        r = single(40000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "4", "5a", "5d", "7", "8"), [7650, 0, 0, 32350, 1084])

    def test_each_status(self):
        """One child of 10 and wages of 50,000. Head of household: 50,000 - 11,450 - 10,600 = 27,950, at 27,900: 936. A surviving spouse: 50,000 - 15,300 - 10,600 = 24,100: 809."""
        self.assertEqual(lines(parent(["2015-02-01"], 50000), "4", "5b", "5d", "7", "8"), [11450, 0, 2, 27950, 936])
        r = parent(["2015-02-01"], 50000, "qss")
        self.assertEqual(lines(r, "4", "5b", "5d", "7", "8"), [15300, 0, 2, 24100, 809])
        self.assertIn("exemption", notes(r))
        self.assertEqual(lines(pair(30000, 20000, ["2015-02-01"]), "4", "5a", "5b", "5c", "5d", "7", "8"), [15300, 1, 1, 1, 3, 18800, 631])

    def test_one_of_a_couple_can_be_claimed(self):
        r = pair(30000, 20000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "4", "5a", "5b", "5d"), [15300, 1, 0, 1])

    def test_age_and_blindness(self):
        """$1,250 for each box on the 1040. Born by January 1, 1961."""
        for day, expected in (("1961-01-01", 8900), ("1961-01-02", 7650)):
            self.assertEqual(lines(older(single(40000), "taxpayer", day=day), "4"), [expected])
        r = older(pair(30000), "taxpayer", "spouse")
        r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "4"), [19050])

    def test_age_when_they_itemize(self):
        """The form adds it either way. The law may not, so there's a note."""
        r = older(single(60000), "taxpayer")
        self.assertNotIn("itemize on the federal return", notes(r))
        r["itemized_deductions"] = {"mortgage_interest": 30000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "4"), [8900])
        self.assertIn("itemize on the federal return", notes(r))

    def test_minimum_tax(self):
        """Four children and wages of 151,000: 151,000 - 15,300 - 31,800 = 103,900, and 2,764 + 6.6% of 21,400 is 4,176. 3% of 151,000 is 4,530.
        With 10,000 of it from US bonds: tax on 93,900 is 3,516, and 3% of 141,000 is 4,230. At 150,000 there's no minimum: 102,900 is 4,110."""
        four = ["2015-02-01"] * 4
        self.assertEqual(lines(pair(151000, births=four), "7", "8"), [103900, 4530])
        r = pair(141000, births=four)
        r["interest"] = [interest(10000, us_treasury=10000)]
        self.assertEqual(lines(r, "2", "7", "8"), [-10000, 93900, 4230])
        self.assertEqual(lines(pair(150000, births=four), "7", "8"), [102900, 4110])
        self.assertEqual(lines(single(160000), "7", "8"), [147050, 8374])         # 6,295 + 7.6% of 27,350, more than 4,800

    def test_minimum_tax_and_railroad_retirement(self):
        """Federal law exempts railroad retirement, and the minimum tax would tax it."""
        r = older(pair(100000), "taxpayer", "spouse")
        r["retirement_income"] = [pension(60000, "railroad")]
        self.stops(r, "45 USC 231m")
        r["w2s"] = [w2("taxpayer", "A", 80000)]           # 140,000 of income has no minimum
        self.assertEqual(lines(r, "2"), [-60000])
        r["w2s"] = [w2("taxpayer", "A", 150000)]          # 150,000 - 17,800 - 10,600 = 121,600, and 2,764 + 6.6% of 39,100 is 5,345, under 3% of 210,000
        self.stops(r, "45 USC 231m")
        r["retirement_income"] = [pension(5000, "railroad")]          # 3% of 155,000 is 4,650
        self.assertEqual(lines(r, "7", "8"), [121600, 5345])

    def test_nothing_taxable(self):
        self.assertEqual(lines(single(9000), "7", "8", "20", "23", "32"), [0, 0, 0, 0, 0])


class Adjustments(Stops):
    def test_other_states_bonds(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Fund", "amount": 900.4, "private_activity": 0, "vermont_exempt": 300.2}]
        self.assertEqual(adjustments(r, "1", "2", "3", "6", "19"), [900, 300, 600, 600, 600])
        self.assertEqual(lines(r, "2", "3"), [600, 40600])
        del r["tax_exempt_interest"][0]["vermont_exempt"]
        self.asks(r, "vermont_exempt", "Vermont")

    def test_state_refund(self):
        """Whatever the federal return taxes comes off."""
        r = single(40000)
        refund = json.loads((ROOT / "examples/investor.json").read_text())["state_refund"] if (ROOT / "examples/investor.json").exists() else {}
        r["state_refund"] = refund
        self.assertEqual(adjustments(r, "10"), [everything(r)["federal"]["s1"]["1"] if refund else 0])

    def test_capital_gain(self):
        """Wages 60,000 and a gain of 20,000. Federal taxable income is 80,000 - 31,500 = 48,500, and 40% of it is 19,400. The flat exclusion is 5,000.
        If 2,000 was held three years or less and 1,000 was public stock, 40% of 17,000 is 6,800."""
        r = pair(60000, eligible_gains={})
        r["sales"] = [sale(20000)]
        self.assertEqual(sheet(r, "Schedule IN-153", "1", "4", "8", "9", "15", "18", "19", "20", "21"), [20000, 20000, 20000, 5000, 0, 0, 5000, 19400, 5000])
        r["vermont"]["eligible_gains"] = {"held_three_years_or_less": 2000, "publicly_traded": 1000}
        self.assertEqual(sheet(r, "Schedule IN-153", "10", "11", "12", "13c", "14", "15", "17", "18", "19", "21"), [20000, 2000, 18000, 1000, 1000, 17000, 17000, 6800, 6800, 6800])
        self.assertEqual(adjustments(r, "8", "19"), [6800, -6800])
        del r["vermont"]["eligible_gains"]
        self.asks(r, "eligible_gains")
        r["sales"] = [sale(12500)]
        self.assertEqual(adjustments(r, "8"), [5000])

    def test_capital_gain_limits(self):
        """Wages 8,000 and a gain of 10,000 leave 2,250 of federal taxable income, and 40% is 900. Short-term gains and losses get nothing."""
        r = single(8000)
        r["sales"] = [sale(10000)]
        self.assertEqual(sheet(r, "Schedule IN-153", "9", "20", "21"), [5000, 900, 900])
        r = single(40000)
        r["sales"] = [sale(3000)]
        self.assertEqual(adjustments(r, "8"), [3000])
        for s in ([sale(3000, "short")], [sale(-3000)], [sale(4000), sale(-9000, "short")]):
            r["sales"] = s
            self.assertNotIn("Schedule IN-153", vermont(r)["sheets"])

    def test_social_security(self):
        """A pension of 40,000 and benefits of 24,000 make 12,800 of the benefits taxable, and 52,800 of income, so all 12,800 comes off.
        With a pension of 58,000 it's 20,400 and 78,400. That's 1,600 under the limit, so 16% comes off: 3,264."""
        r = older(pair(), "taxpayer", "spouse")
        r["ssa_1099"] = [benefits(24000)]
        r["retirement_income"] = [pension(40000)]
        self.assertEqual(adjustments(r, "12", "18"), [12800, 12800])
        self.assertEqual(lines(r, "1", "4", "6", "7", "8"), [52800, 17800, 28400, 11600, 390])
        r["retirement_income"] = [pension(58000)]
        self.assertEqual(adjustments(r, "12"), [3264])
        r["retirement_income"] = [pension(59600)]
        self.assertEqual(adjustments(r, "12"), [0])           # 80,000 of income

    def test_government_pension(self):
        """Pay that Social Security didn't cover: up to 10,000, and only one of the two. Single, 57,000 of income is 8,000 under the limit, so 80%."""
        r = older(single(), "taxpayer")
        r["retirement_income"] = [pension(57000, "government_no_social_security")]
        self.assertEqual(adjustments(r, "12"), [8000])
        r["retirement_income"] = [pension(9000, "government_no_social_security"), pension(20000)]
        self.assertEqual(adjustments(r, "12"), [9000])
        r = older(pair(), "taxpayer", "spouse")
        r["ssa_1099"] = [benefits(24000)]
        r["retirement_income"] = [pension(40000, "government_no_social_security")]
        self.assertEqual(adjustments(r, "12"), [12800])
        self.assertIn("not both", notes(r))
        r["ssa_1099"] = [benefits(3000)]          # 2,550 is taxable
        self.assertEqual(adjustments(r, "12"), [10000])

    def test_military_retirement(self):
        """All of it up to 125,000. At 130,000 it's 45,000 out of 50,000, or 90%. Nothing at 175,000. It goes with line 12."""
        def r(wages, retired):
            x = older(pair(wages), "taxpayer", "spouse")
            x["retirement_income"] = [pension(retired, "military")]
            return x
        self.assertEqual(adjustments(r(95000, 30000), "13"), [30000])
        self.assertEqual(adjustments(r(100000, 30000), "13"), [27000])
        self.assertEqual(adjustments(r(145000, 30000), "13"), [0])
        x = r(0, 30000)
        x["ssa_1099"] = [benefits(24000)]          # 30,000 + 12,000 is 10,000 over 32,000, so 5,000 is taxable
        self.assertEqual(adjustments(x, "12", "13"), [5000, 30000])
        del x["retirement_income"][0]["vermont_kind"]
        self.asks(x, "vermont_kind")

    def test_railroad(self):
        """Half of the taxed benefits are Tier 1, so they go on line 14 and not on line 12."""
        r = older(pair(), "taxpayer", "spouse")
        r["ssa_1099"] = [benefits(12000), benefits(12000, "spouse", True)]
        r["retirement_income"] = [pension(30000), pension(10000, "railroad", "spouse")]
        self.assertEqual(adjustments(r, "12", "14"), [6400, 16400])
        del r["ssa_1099"][0]["vermont_railroad"]
        self.asks(r, "vermont_railroad")

    def test_medical(self):
        """Bills of 30,000 less 7.5% of 40,000 are 27,000. Less 2,000 of retirement community fees and line 6 of 12,950, that's 12,050."""
        r = single(40000, retirement_community_fees=2000)
        r["itemized_deductions"] = {"medical_expenses": 30000}
        self.assertEqual(adjustments(r, "11"), [12050])
        self.assertIn("retirement community fees", notes(r))
        del r["vermont"]["retirement_community_fees"]
        self.asks(r, "retirement_community_fees")
        r["itemized_deductions"] = {"medical_expenses": 15000, "real_estate_tax": 9000}        # 12,000 isn't more than line 6
        self.assertEqual(adjustments(r, "11"), [0])

    def test_student_loans(self):
        """Vermont lets them deduct all of it. The federal return stops at 2,500."""
        r = single(40000, student_loan_interest=4100)
        r["adjustments"] = {"student_loan_interest": 4100}
        self.assertEqual(adjustments(r, "16a", "16b", "16c"), [4100, 2500, 1600])
        for made, expected in ((120000, 4100), (120001, 0)):
            r = single(made, student_loan_interest=4100)
            self.assertEqual(adjustments(r, "16c"), [expected], made)
        self.assertEqual(adjustments(pair(200000, student_loan_interest=4100), "16c"), [4100])
        r = single(40000, student_loan_interest=100)
        r["adjustments"] = {"student_loan_interest": 900}
        self.asks(r, "student_loan_interest")

    def test_exempt_bonds(self):
        r = single(40000, exempt_bond_interest={"vsac": 120, "public_power": 30})
        r["interest"] = [interest(500)]
        self.assertEqual(adjustments(r, "15"), [150])
        r["vermont"]["exempt_bond_interest"] = {"vsac": 501}
        self.asks(r, "exempt_bond_interest")
        r["vermont"]["exempt_bond_interest"] = {"other": 1}
        self.asks(r, "exempt_bond_interest")
        r["interest"] = [interest(100, us_treasury=40.5)]          # cents don't stop it: 41 and 60 round to more than 100
        r["vermont"]["exempt_bond_interest"] = {"vsac": 59.5}
        self.assertEqual(adjustments(r, "7", "15"), [41, 60])

    def test_military_pay(self):
        """10,000 of 40,000 was for active duty outside Vermont, so 75% of the tax stays: 906 x 75% is 679.50."""
        r = single(40000, military_pay={"active_duty_outside_vermont": 10000, "months_on_active_duty": 3})
        self.assertEqual(sheet(r, "Schedule IN-113", "30", "32", "33", "34"), [40000, 10000, 10000, 30000])
        self.assertEqual(vermont(r)["percent"], D("75.0000"))
        self.assertEqual(lines(r, "14", "16"), [906, 680])
        r = single(40000, military_pay={"guard_training": {"taxpayer": 3100}})
        self.assertEqual(sheet(r, "Schedule IN-113", "32"), [2000])
        r = single(50000, military_pay={"guard_training": {"taxpayer": 3100}})
        self.assertEqual(vermont(r)["percent"], 100)
        self.asks(single(40000, military_pay={"active_duty_outside_vermont": 10000}), "months_on_active_duty")
        self.asks(single(40000, military_pay={"active_duty_outside_vermont": 40001, "months_on_active_duty": 3}), "military_pay")
        self.asks(single(40000, military_pay={"bonus": 3}), "military_pay")
        r = single(40000, military_pay={"loan_repayment": 1000})
        r["tax_exempt_interest"] = [{"payer": "Fund", "amount": 900, "private_activity": 0, "vermont_exempt": 0}]
        self.stops(r, "5822(e)")

    def test_percent_has_four_decimals(self):
        """35,000 of 45,000 is 77.7778%."""
        r = single(45000, military_pay={"active_duty_outside_vermont": 10000, "months_on_active_duty": 3})
        self.assertEqual(str(vermont(r)["percent"]), "77.7778")


class Credits(Stops):
    def test_children(self):
        """Born from 2019 to 2025. Two of the four count."""
        r = pair(60000, births=["2018-12-31", "2019-01-01", "2025-12-31", "2010-01-01"])
        self.assertEqual(sheet(r, "Schedule IN-112 Part II", "3", "4"), [2, 2000])
        self.assertEqual(sheet(pair(125001, births=["2020-01-01"]), "Schedule IN-112 Part II", "3", "4"), [1, 980])
        self.assertEqual(sheet(pair(180000, births=["2020-01-01"]), "Schedule IN-112 Part II", "3", "4"), [0, 0])

    def test_earned_income_without_children(self):
        """All of the federal credit when no child is on Schedule EIC."""
        r = single(9000)
        federal = everything(r)["federal"]["f1040"]["27a"]
        self.assertGreater(federal, 0)
        self.assertEqual(sheet(r, "Schedule IN-112 Part II", "5", "6", "7"), [0, federal, federal])

    def test_care(self):
        """72% of the federal credit. 20% of 3,000 is 600, and 72% of that is 432."""
        r = pair(50000, 40000, ["2020-01-01"])
        r["care"] = day_care(5000, "dependent 1")
        self.assertEqual(sheet(r, "Schedule IN-112 Part II", "1", "2"), [600, 432])

    def test_veteran(self):
        r = single(27550)
        del r["vermont"]["veteran"]
        self.asks(r, "veteran")
        r["vermont"]["veteran"] = True
        self.assertEqual(sheet(r, "Schedule IN-112 Part II", "12", "13"), [125, 125])
        r["vermont"]["veteran"] = False
        self.assertNotIn("Schedule IN-112 Part II", vermont(r)["sheets"])
        self.assertEqual(sheet(single(30000), "Schedule IN-112 Part II", "12"), [0])

    def test_gifts(self):
        """5%, and at most $1,000, whether or not they itemize."""
        r = single(130000)
        for given, credit in ((410, 21), (20000, 1000), (25000, 1000)):
            r["itemized_deductions"] = {"charity_cash": given}
            self.assertEqual(lines(r, "11", "13"), [given, credit])
        r["vermont"]["all_gifts_listed"] = False
        self.asks(r, "all_gifts_listed")

    def test_college_savings(self):
        """10% of up to 2,500 a child, or 5,000 on a joint return. The same child twice has one limit. It can't be more than the tax."""
        rows = [{"beneficiary": "Ana Sample", "amount": 2000}, {"beneficiary": "ana  sample", "amount": 4000}, {"beneficiary": "Leo Sample", "amount": 300}]
        self.assertEqual(sheet(single(40000, college_savings=rows), "Schedule IN-119", "Part II 1a", "Part II 1c", "Part II 9"), [2800, 280, 280])
        self.assertEqual(sheet(pair(40000, college_savings=rows), "Schedule IN-119", "Part II 1a", "Part II 1c"), [5300, 530])
        self.assertEqual(lines(pair(30000, college_savings=rows), "16", "18", "20"), [139, 530, 0])        # 4,100 is in the row at 4,100, 139
        self.asks(single(40000, college_savings=[{"amount": 5}]), "college_savings")

    def test_early_withdrawal(self):
        """The federal tax on 5,000 is 500, and 24% of it is 120."""
        r = single(40000)
        r["retirement_income"] = [dict(pension(5000), code="1", early_exception=False)]
        got = everything(r)
        self.assertEqual(got["federal"]["s2"]["8"], 500)
        self.assertEqual(sheet(r, "Schedule IN-119", "1", "4", "5", "7", "15"), [500, 500, 120, 120, 120])
        self.assertEqual(lines(r, "8", "9", "10"), [1074, 120, 1194])        # 32,050 is in the row at 32,000


class TaxesAndPayments(Stops):
    def test_child_care_contribution(self):
        """50,000 of profit is 46,175 on Schedule SE, line 6, and 0.11% of it is 50.79. With 6,175 earned outside Vermont it's 44."""
        r = single(0, self_employment_outside_vermont={})
        r["businesses"] = [business(50000)]
        self.assertEqual(lines(r, "21"), [51])
        r["vermont"]["self_employment_outside_vermont"] = {"taxpayer": 6175}
        self.assertEqual(lines(r, "21"), [44])
        del r["vermont"]["self_employment_outside_vermont"]
        self.asks(r, "self_employment_outside_vermont")

    def test_use_tax(self):
        for made, expected in ((20000, 0), (20001, 10), (40000, 15), (100000, 45), (100001, 50), (300000, 150), (300500, 150)):
            self.assertEqual(lines(single(made, use_tax="table", use_tax_large_items=0), "22"), [expected], made)
        self.assertEqual(lines(single(50000, use_tax="table", use_tax_large_items=1500), "22"), [110])        # 20 + 6% of 1,500
        self.assertEqual(lines(single(50000, use_tax=33), "22"), [33])
        self.asks(single(50000, use_tax="table"), "use_tax_large_items")

    def test_payments(self):
        r = single(40000, 500.6, credit_from_last_year=100, extension_payment=50)
        r["estimated_payments"]["vermont"] = 200
        self.assertEqual(lines(r, "26a", "26b", "26f", "30", "32"), [501, 350, 851, 55, 55])

    def test_underpayment_note(self):
        self.assertIn("IN-152", notes(single(40000, 406)))
        self.assertNotIn("IN-152", notes(single(40000, 407)))

    def test_housing_notes(self):
        self.assertIn("HS-122", notes(single(40000, housing="own")))
        self.assertIn("RCC-146", notes(single(40000, housing="rent")))
        self.assertIn("The last day to claim Vermont's renter credit for 2025 was October 15, 2026.", notes(single(40000, housing="rent")))
        x = notes(single(40000))
        self.assertTrue("HS-122" not in x and "RCC-146" not in x)
        r = single(40000, housing="rent")
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertNotIn("RCC-146", notes(r))
        self.asks(single(40000, housing="yes"), "housing")

    def test_stops(self):
        for key in ("taxed_by_another_state", "other_adjustments", "other_credits"):
            self.stops(single(40000, **{key: True}))

    def test_answers(self):
        self.asks(single(40000, school_district="263"), "school_district")
        self.asks(single(40000, school_district=35), "school_district")
        self.asks(single(40000, full_year_health_coverage={}), "full_year_health_coverage")
        self.asks(single(40000, home_on_december_31=""), "home_on_december_31")
        self.asks(single(40000, home_on_december_31="P.O. Box 12"), "PO box")
        r = single(40000)
        r["address"]["street"] = "PO Box 12"
        self.asks(r, "PO box")
        r["vermont"]["home_on_december_31"] = "12 Sample Road"
        self.assertEqual(lines(r, "1"), [40000])

    def test_health_code(self):
        """1 both, 2 neither, 3 only the first person, 4 only the spouse. Everyone else is 1 or 2."""
        for you, spouse, code in ((True, True, 1), (False, False, 2), (True, False, 3), (False, True, 4)):
            self.assertEqual(vermont(pair(40000, full_year_health_coverage={"taxpayer": you, "spouse": spouse}))["health"], code)
        self.assertEqual([vermont(single(40000, full_year_health_coverage={"taxpayer": x}))["health"] for x in (True, False)], [1, 2])


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"]}


@unittest.skipIf(setup_state.ready(2025, "VT") if "VT" in setup_state.KEYS else True, "Vermont forms not downloaded")
class Packet(unittest.TestCase):
    def packet(self, r):
        """The pages from the Vermont mailing page on."""
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private(PRIVATE, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = PdfReader(BytesIO(pdf)).pages
        return pages[next(i for i, p in enumerate(pages) if "How to file your Vermont return" in p.extract_text()):]

    def pages(self, r):
        return [" ".join(p.extract_text().split()) for p in self.packet(r)]

    def test_refund(self):
        t = self.pages(family())
        self.assertIn("PO Box 1881", t[0])
        for words in ("actual size", "photocop", "035 is Burlington", "federal return"):
            self.assertIn(words, t[0])
        self.assertIn("100 EXAMPLE STREET", t[1])
        self.assertNotIn("IN-116", t[0])

    def test_payment(self):
        t = self.pages(single(40000))
        self.assertIn("PO Box 1779", t[0])
        self.assertIn("IN-116", t[0])

    def test_right_filing_box(self):
        """The joint box's name in the PDF has a slash in it. The boxes are 131, 196, 383 and 477 points from the left, and each is 18 wide. The box for residents is at 290."""
        for r, left in ((single(40000), 131), (pair(40000), 196), (parent(["2015-02-01"], 40000), 383), (parent(["2015-02-01"], 40000, "qss"), 477)):
            at, page = [], next(p for p in self.packet(r) if "Vermont Residency Status" in p.extract_text())
            page.extract_text(visitor_text=lambda text, cm, tm, *_: at.append(tm[4]) if text.strip() == "X" else None)
            self.assertEqual(len(at), 2)
            for x, box in zip(sorted(at), sorted((left, 290))):
                self.assertTrue(box < x < box + 18, (r["filing_status"], at))

    def test_fourth_child(self):
        """The schedule has room for three."""
        t = self.pages(pair(60000, births=["2019-02-01", "2020-02-01", "2021-02-01", "2022-02-01"]))
        self.assertIn("fourth child", t[0])


class LateFee(unittest.TestCase):
    def test_from_the_61st_day(self):
        """IN-111 instructions page 3: $50 for filing more than 60 days late, even with a refund. April 15 and 61 days is June 15."""
        r = single(40000)
        x = everything(r)
        for today, late in ((date(2026, 6, 14), False), (date(2026, 6, 15), True)):
            page = packet.mailing(r, x["federal"], "VT", x["states"]["VT"], "1", [], prepare.clean_private({"taxpayer_ssn": "000-12-3456"}, []), today)[0].extract_text()
            self.assertEqual("$50" in page, late)


if __name__ == "__main__":
    unittest.main()
