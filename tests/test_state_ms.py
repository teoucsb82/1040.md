"""Mississippi. The expected numbers were worked out by hand from the 2025 booklet (Form 80-100), the forms and the statutes.

One spouse or a single person: income - exemption - deduction - 10,000, then 4.4%. A couple who both have income get the 10,000 twice.
"""
import copy
import json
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

MAIN, SLIPS, A108, CREDITS = "Form 80-105", "Form 80-107", "Form 80-108", "Form 80-401"
PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"],
           "employer_ids": ["00-1234567", "00-7654321"]}


def family(**more):
    r = json.loads((ROOT / "examples/states/ms.json").read_text())
    r["mississippi"].update(more)
    return r


def w2(owner, employer, wages, tax=0, state="MS", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, births=(), **more):
    """A couple with wages of a and b."""
    r = family(mpact={})
    r["mississippi"].update(more)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max", "Eva", "Sam"), births)], interest=[], qbi_loss_carryforward=0, itemized_deductions={},
             w2s=[w2("taxpayer", "Example Books", a)] * bool(a) + [w2("spouse", "Sample Diner", b)] * bool(b))
    return r


def parent(births=(), wages=0, status="hoh", **more):
    r = pair(wages, births=births, **{**({"head_of_family": True, "still_married": False} if births else {}), **more})
    del r["spouse"]
    r["filing_status"] = status
    return r


def single(wages=0, tax=0, **more):
    r = parent([], wages, "single", **more)
    if wages:
        r["w2s"][0]["state"][0]["tax"] = tax
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def mississippi(r):
    return everything(r)["states"]["MS"]


def sheet(r, form, *keys):
    S = mississippi(r)["V"].get(form) or {}
    return [S.get(k, 0) for k in keys]


def lines(r, *keys):
    return sheet(r, MAIN, *keys)


def tax(r):
    return lines(r, "17")[0]


def notes(r):
    return " ".join(everything(r)["notes"])


def older(r, *people, day="1950-04-12"):
    for who in people:
        r[who]["birth_date"] = day
    return r


def plan(r, amount, code="7", kind="pension", owner="taxpayer", **more):
    r["retirement_income"].append({"payer": "Example Plan", "owner": owner, "kind": kind, "code": code, "box1": amount, "box2a": amount, "federal_withheld": 0,
                                   **({"nondeductible_contributions": False, "converted_to_roth": False} if kind == "ira" else {}), **({"early_exception": False} if code == "1" else {}), **more})
    return r


def business(owner, gross, expenses):
    """A plain Schedule C, with no car, stock or home office."""
    x = json.loads((ROOT / "examples/reseller.json").read_text())["businesses"][0]
    x.update(owner=owner, what="Bookkeeping", gross_receipts=gross, returns=0, expenses={"supplies": expenses} if expenses else {}, other_expenses=[], inventory=None, vehicle=None, home_office=None)
    return {k: v for k, v in x.items() if v is not None}


def day_care(cost, who="dependent 1"):
    return {"providers": [{"name": "Sample Day Care", "address": "5 Sample Road, Jackson, MS 39201", "paid": cost, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
            "people": [{"who": who, "expenses": cost, "cannot_care_for_self": False}]}


def stock(owner, gain, term="short", **more):
    return {"broker": "Example Brokerage", "owner": owner, "term": term, "what": "100 shares", "acquired": "2025-01-10" if term == "short" else "2020-01-10", "sold": "2025-06-10", "proceeds": 20000 + gain, "cost": 20000,
            "on_1099b": True, "basis_reported_to_irs": True, "digital": False, "collectible": False, **more}


class Base(unittest.TestCase):
    def stops(self, r, *words):
        said = engine.compute(copy.deepcopy(r))["state_stops"].get("MS", "")
        self.assertTrue(said)
        for word in words:
            self.assertIn(word, said)

    def asks(self, r, *words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        for word in words:
            self.assertIn(word, str(e.exception))


class Tax(Base):
    def test_example(self):
        """Interest 62.33 + 40.10 = 102, less 40 from Treasury bills: 62, or 31 each. 36,031 - 600 for MPACT = 35,431, and 24,031.
        Exemptions 12,000 + 2 x 1,500 = 15,000, deduction 4,600, half to each. 59,462 - 19,600 - 20,000 = 19,862, x 4.4% = 873.93. Withheld 1,060."""
        r = family()
        self.assertEqual(lines(r, "38A", "38B", "43A", "43B", "49A", "56A", "66A", "66B"), [36000, 24000, 31, 31, 36031, 600, 35431, 24031])
        self.assertEqual(lines(r, "7", "9", "10", "11", "12", "14A", "14B", "15A", "15B", "16A", "16B"), [2, 2, 3000, 12000, 15000, 2300, 2300, 7500, 7500, 25631, 14231])
        self.assertEqual(lines(r, "17", "20", "23", "24", "28", "29", "31", "34"), [874, 874, 874, 1060, 1060, 186, 186, 186])
        self.assertEqual(sheet(r, A108, "B1", "B2", "B3"), [102, 40, 62])
        st = mississippi(r)
        self.assertEqual((st["refund"], st["owed"]), (186, 0))

    def test_edges(self):
        """A single person has 6,000 + 2,300 + 10,000 = 18,300 without tax. 11 over is 0.48, and 12 over is 0.53."""
        for wages, expected in ((8000, 0), (18299, 0), (18300, 0), (18301, 0), (18311, 0), (18312, 1), (18400, 4), (58300, 1760)):
            self.assertEqual(tax(single(wages)), expected, wages)

    def test_rounds_once(self):
        """36,612 - 16,600 - 20,000 = 12, or 6 in each column. 12 x 4.4% = 0.53, so 1. Rounded apart, it would be 0 + 0."""
        self.assertEqual(tax(pair(18306, 18306)), 1)

    def test_one_income_is_one_column(self):
        """60,000 - 16,600 - 10,000 = 33,400, x 4.4% = 1,469.60."""
        r = pair(60000)
        self.assertEqual(lines(r, "38A", "38B", "14A", "15A", "16A", "17"), [60000, 0, 4600, 12000, 43400, 1470])
        r = pair(0, 60000)
        self.assertEqual(lines(r, "38A", "38B", "14A", "15A", "16A", "17"), [60000, 0, 4600, 12000, 43400, 1470])

    def test_two_incomes(self):
        """The same 60,000 earned by two: 43,400 - 20,000 = 23,400, x 4.4% = 1,029.60."""
        self.assertEqual(lines(pair(30000, 30000), "16A", "16B", "17"), [21700, 21700, 1030])

    def test_best_split(self):
        """50,000 and 10,000: everything goes to A, so B keeps a full 10,000. 40,000 and 15,000: 55,000 - 16,600 - 20,000 = 18,400, x 4.4% = 809.60. Halves would tax 21,700."""
        self.assertEqual(lines(pair(50000, 10000), "14A", "15A", "14B", "15B", "16A", "16B", "17"), [4600, 12000, 0, 0, 33400, 10000, 1030])
        self.assertEqual(lines(pair(40000, 15000), "16A", "16B", "17"), [23400, 15000, 810])
        a, b, owed = lines(pair(15000, 40000), "16A", "16B", "17")          # the other way around, any split that leaves 10,000 in each works
        self.assertEqual((a + b, min(a, b) >= 10000, owed), (38400, True, 810))
        """55,000 and 5,000: 55,000 - 16,600 - 10,000 = 28,400, x 4.4% = 1,249.60."""
        self.assertEqual(lines(pair(55000, 5000), "16A", "16B", "17"), [38400, 5000, 1250])
        """20,000 and 15,000: 35,000 - 16,600 = 18,400 fits in two times 10,000."""
        L = lines(pair(20000, 15000), "14A", "14B", "15A", "15B", "16A", "16B", "17")
        self.assertEqual((L[0] + L[1], L[2] + L[3], L[4] + L[5], L[6]), (4600, 12000, 18400, 0))
        self.assertTrue(max(L[4:6]) <= 10000)

    def test_a_loss_in_one_column(self):
        """Page 7: a minus and a plus are combined, with one 10,000. 50,000 - 8,000 - 16,600 - 10,000 = 15,400, x 4.4% = 677.60."""
        r = pair(50000)
        r["businesses"] = [business("spouse", 2000, 10000)]
        L = lines(r, "39A", "39B", "66A", "66B", "16A", "16B", "17")
        self.assertEqual(L[:4] + L[6:], [0, -8000, 50000, -8000, 678])
        self.assertEqual(L[4] + L[5], 25400)
        self.assertEqual(sheet(r, "Tax computation", "net", "1A", "2A", "4"), [25400, 10000, 15400, 678])

    def test_below_zero(self):
        self.assertEqual(lines(single(5000), "16A", "17"), [-3300, 0])
        self.assertEqual(lines(pair(5000, 4000), "17"), [0])

    def test_no_owner_needed_without_tax(self):
        r = pair(15000, 5000)
        r["interest"] = [{"payer": "Example Bank", "amount": 100}]
        self.assertEqual(tax(r), 0)
        r = pair(35000, 25000)
        r["interest"] = [{"payer": "Example Bank", "amount": 100}]
        self.asks(r, "owner", "interest #1")


class Status(Base):
    def test_head_of_family(self):
        """8,000 + 1,500 + 3,400 = 12,900. 40,000 - 12,900 - 10,000 = 17,100, x 4.4% = 752.40. As single: 6,000 + 1,500 + 2,300 = 9,800, so 20,200 and 888.80."""
        for status in ("hoh", "qss", "single"):
            r = parent(["2015-02-01"], 40000, status)
            self.assertEqual(lines(r, "10", "11", "12", "14A", "17"), [1500, 8000, 9500, 3400, 752], status)
            self.assertEqual(mississippi(r)["filing"], 4)
            r["mississippi"]["head_of_family"] = False
            self.assertEqual(lines(r, "11", "14A", "17"), [6000, 2300, 889], status)
            self.assertEqual(mississippi(r)["filing"], 5)
            del r["mississippi"]["head_of_family"]
            self.asks(r, "head_of_family")

    def test_still_married(self):
        """The IRS counts some married people as unmarried. Mississippi wants the whole year apart."""
        r = parent(["2015-02-01"], 40000, still_married=True)
        self.asks(r, "lived_apart_all_year")
        r["mississippi"]["lived_apart_all_year"] = True
        self.assertEqual(tax(r), 752)
        r["mississippi"]["head_of_family"] = False
        self.stops(r, "separate return")
        r["mississippi"].update(head_of_family=True, lived_apart_all_year=False)
        self.stops(r, "separate return")
        r = parent(["2015-02-01"], 40000)
        del r["mississippi"]["still_married"]
        self.asks(r, "still_married")

    def test_surviving_spouse_and_single_arent_asked_about_marriage(self):
        for status in ("qss", "single"):
            r = parent(["2015-02-01"], 40000, status)
            del r["mississippi"]["still_married"]
            self.assertEqual(tax(r), 752)

    def test_joint_isnt_asked(self):
        self.assertEqual(mississippi(pair(40000, 0, ["2015-02-01"]))["filing"], 1)

    def test_age_and_blindness(self):
        """1,500 for each. Page 6: someone is 65 the day before their birthday, so January 1, 1961 counts."""
        for day, count in (("1960-12-31", 1), ("1961-01-01", 1), ("1961-01-02", 0)):
            self.assertEqual(lines(older(single(30000), "taxpayer", day=day), "8", "9", "10", "12"), [count, count, 1500 * count, 6000 + 1500 * count])
        r = older(pair(30000, 30000, ["2015-02-01"]), "taxpayer", "spouse")
        r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "7", "8", "9", "10", "11", "12"), [1, 3, 4, 6000, 12000, 18000])

    def test_can_be_claimed(self):
        """Mississippi has no smaller exemption or deduction for them, single or joint. 20,000 - 8,300 - 10,000 = 1,700, x 4.4% = 74.80."""
        r = single(20000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "11", "14A", "17"), [6000, 2300, 75])
        r = pair(30000, 30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "11", "17"), [12000, 1030])

    def test_county(self):
        self.asks(single(20000, county="Orleans"), "county")
        self.assertEqual(mississippi(single(20000, county="de soto"))["county"], "17")
        self.assertEqual(mississippi(single(20000, county="Jefferson Davis"))["county"], "33")
        self.assertEqual(mississippi(single(20000, county="Hinds County"))["county"], "25")


class Income(Base):
    def test_state_wages(self):
        """Box 16 is what counts. When it's less than box 1, ask."""
        r = single(40000)
        r["w2s"][0]["state"][0]["wages"] = 38000
        self.asks(r, "mississippi_box16_correct")
        r["w2s"][0]["mississippi_box16_correct"] = True
        self.assertEqual(lines(r, "38A"), [38000])
        r["w2s"][0]["mississippi_box16_correct"] = False
        self.assertEqual(lines(r, "38A"), [40000])
        r["w2s"][0]["state"] = []
        self.assertEqual(lines(r, "38A"), [40000])
        r = single(40000)
        r["w2s"][0]["state"][0]["wages"] = 41000
        self.assertEqual(lines(r, "38A"), [41000])

    def test_retirement(self):
        """Exempt after the plan's own age or service. Taxed before it, and when the federal return charges the extra tax."""
        self.assertEqual(lines(plan(single(30000), 20000, mississippi_plan_rules_met=True), "46A", "66A"), [0, 30000])
        self.assertEqual(lines(plan(single(30000), 20000, mississippi_plan_rules_met=False), "46A", "66A"), [20000, 50000])
        self.asks(plan(single(30000), 20000), "mississippi_plan_rules_met")
        self.assertEqual(lines(plan(single(30000), 20000, "1"), "46A"), [20000])
        self.assertEqual(lines(plan(single(30000), 20000, "4"), "46A"), [0])
        self.assertEqual(lines(plan(single(30000), 5000, "1", "ira"), "46A"), [5000])
        self.assertEqual(lines(plan(older(single(30000), "taxpayer"), 5000, "7", "ira"), "46A"), [0])
        self.assertEqual(lines(plan(single(30000), 5000, "4", "ira"), "46A"), [0])
        self.stops(plan(single(30000), 5000, "2", "ira"), "code 2")
        self.assertEqual(lines(plan(single(30000), 5000, "G", box2a=0), "46A"), [0])

    def test_only_the_taxed_part(self):
        self.assertEqual(lines(plan(single(30000), 20000, "1", box2a=15000), "46A"), [15000])

    def test_social_security(self):
        r = older(plan(single(), 50000, mississippi_plan_rules_met=True), "taxpayer")
        r["ssa_1099"] = [{"owner": "taxpayer", "box5": 20000, "federal_withheld": 0, "includes_earlier_years": False}]
        self.assertGreater(everything(r)["federal"]["f1040"]["6b"], 0)
        self.assertEqual(lines(r, "49A", "17"), [0, 0])

    def test_unemployment(self):
        r = pair(30000, 20000)
        r["unemployment"] = [{"owner": "spouse", "payer": "Example Agency", "amount": 5000, "repaid": 500, "federal_withheld": 0}]
        self.assertEqual(lines(r, "47A", "47B"), [0, 4500])

    def test_interest(self):
        """1,000 from a bank, 200 from Treasury bills, 300 of another state's bonds and 100 of Mississippi's: 1,600 less 300."""
        r = pair(30000, 30000)
        r["interest"] = [{"payer": "Example Bank", "owner": "joint", "amount": 1000}, {"payer": "US Treasury bills", "owner": "spouse", "amount": 200, "us_treasury": 200}]
        r["tax_exempt_interest"] = [{"payer": "Example Fund", "owner": "taxpayer", "amount": 400, "private_activity": 0, "mississippi_exempt": 100}]
        self.assertEqual(sheet(r, A108, "B1", "B2", "B3"), [1600, 300, 1300])
        self.assertEqual(lines(r, "43A", "43B"), [800, 500])
        del r["tax_exempt_interest"][0]["mississippi_exempt"]
        self.asks(r, "mississippi_exempt")

    def test_dividends(self):
        r = pair(30000, 30000, us_government_dividends=300)
        r["dividends"] = [{"payer": "Example Fund", "owner": "spouse", "ordinary": 1000, "qualified": 0}]
        self.assertEqual(sheet(r, A108, "B4", "B5", "B6"), [1000, 300, 700])
        self.assertEqual(lines(r, "44A", "44B"), [0, 700])
        r["dividends"].append({"payer": "Sample Fund", "owner": "joint", "ordinary": 400, "qualified": 0})
        self.asks(r, "us_government_dividends_spouse")
        r["mississippi"]["us_government_dividends_spouse"] = 250
        self.assertEqual(lines(r, "44A", "44B"), [150, 950])       # 200 - 50, and 1,200 - 250

    def test_stock(self):
        r = pair(30000, 30000)
        r["sales"] = [stock("spouse", 700), stock("joint", 100)]
        self.assertEqual(lines(r, "40A", "40B"), [50, 750])

    def test_loss_limit(self):
        """9,000 and 3,000 of losses share the 3,000 limit three to one."""
        r = pair(40000, 40000)
        r["sales"] = [stock("taxpayer", -9000), stock("spouse", -3000)]
        self.assertEqual(lines(r, "40A", "40B"), [-2250, -750])
        r["sales"], r["capital_loss_carryover"] = [], {"short": 0, "long": 2000}
        self.asks(r, "loss_carryover_owner")
        r["mississippi"]["loss_carryover_owner"] = "spouse"
        self.assertEqual(lines(r, "40A", "40B"), [0, -2000])

    def test_mississippi_companies(self):
        """Section 27-7-9(f)(10): only a gain on something held over a year can be exempt."""
        r = single(40000)
        r["sales"] = [stock("taxpayer", 700, "long")]
        self.asks(r, "sold_mississippi_company")
        r["mississippi"]["sold_mississippi_company"] = False
        self.assertEqual(lines(r, "40A"), [700])
        r["mississippi"]["sold_mississippi_company"] = True
        self.stops(r, "Mississippi")

    def test_schedule_n(self):
        """Crypto rewards of 500, and 1,000 of day care money from work that wasn't spent on care."""
        r = parent(["2018-02-01"], 40000)
        r.update(digital_assets=True, digital_income=[{"source": "Staking", "owner": "taxpayer", "amount": 500}])
        r["w2s"][0]["box10"] = 3000
        r["care"] = {**day_care(2000), "benefits": {"carried_in": 0, "forfeited": 0, "expenses_incurred": 2000}}
        self.assertEqual(lines(r, "48A", "49A"), [1500, 41500])
        self.assertEqual(sheet(r, A108, "N4", "N5", "N10"), [1000, 500, 1500])

    def test_state_refund_isnt_income(self):
        """A 1099-G for a state refund isn't taxable to Mississippi: the department's 1099 guidance."""
        r = single(50000)
        r["state_refund"] = {"amount": 600, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0, "line_5a": 3000, "line_5d": 8000, "line_5e": 8000, "line_17": 20000}
        self.assertEqual(everything(r)["federal"]["s1"]["1"], 600)
        self.assertEqual(lines(r, "49A"), [50000])


class Adjustments(Base):
    def test_guard(self):
        """The first 15,000 for each person."""
        r = pair(40000, 30000, national_guard_pay={"taxpayer": 18000, "spouse": 4000})
        self.assertEqual(lines(r, "55A", "55B", "66A", "66B"), [15000, 4000, 25000, 26000])
        self.asks(single(10000, national_guard_pay={"taxpayer": 12000}), "national_guard_pay", "wages")

    def test_college_savings(self):
        """No limit for MPACT. MACS stops at 10,000, or 20,000 on a joint return."""
        self.assertEqual(lines(single(90000, mpact={"taxpayer": 14000}, macs={"taxpayer": 12000}), "56A", "57A"), [14000, 10000])
        self.assertEqual(lines(pair(90000, 40000, macs={"taxpayer": 12000, "spouse": 11000}), "57A", "57B"), [12000, 8000])

    def test_able_and_first_home(self):
        """19,000 a year for an ABLE account. A first home account is 2,500, or 5,000 for a couple who own it together, and its interest."""
        r = pair(60000, 60000, able_savings={"taxpayer": 25000}, first_time_home_savings={"taxpayer": 3000, "spouse": 2500}, first_time_home_interest={"taxpayer": 40})
        self.assertEqual(lines(r, "64A", "62A", "62B"), [19000, 2540, 2500])
        self.assertIn("ABLE", notes(r))

    def test_federal_adjustments(self):
        """An IRA, an HSA and half of self-employment tax carry over. Student loan interest and teacher costs don't."""
        r = single(50000)
        r["businesses"] = [business("taxpayer", 10000, 0)]
        r["adjustments"] = {"ira": {"taxpayer": {"traditional": 3000, "roth": 0, "covered_by_work_plan": False}}, "student_loan_interest": 900, "educator_expenses": {"taxpayer": 300}}
        r["hsa"] = [{"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 2000, "distributions": 0, "failed_testing_period": False, "funded_from_ira": False}]
        s1 = everything(r)["federal"]["s1"]
        self.assertEqual((s1["15"], s1["20"], s1["13"]), (707, 3000, 2000))      # 10,000 x .9235 = 9,235, x 15.3% = 1,413
        self.assertEqual(lines(r, "39A", "50A", "59A", "61A", "65A", "66A"), [10000, 3000, 2000, 707, 5707, 54293])
        self.assertIn("student loan", notes(r))
        self.assertIn("teacher", notes(r))
        self.assertNotIn("student loan", notes(single(50000)))

    def test_taxed_hsa_money(self):
        r = single(50000)
        r["hsa"] = [{"owner": "taxpayer", "coverage_by_month": ["self"] * 12, "contributions": 0, "distributions": 500, "rolled_over": 0, "medical_expenses": 100, "disabled": False, "failed_testing_period": False, "funded_from_ira": False}]
        self.stops(r, "health savings")


class Itemized(Base):
    def itemizer(self, wages=60000, withheld=2000, **more):
        r = single(wages, withheld)
        r["itemized_deductions"] = {"mortgage_within_limits": True, **more}
        return r

    def test_every_line(self):
        """Medical 6,000 - 7.5% of 60,000 = 1,500. Taxes 4,000 - 2,000 of income tax = 2,000. With 9,000 and 1,000 that's 13,500. 60,000 - 13,500 - 6,000 - 10,000 = 30,500, x 4.4% = 1,342."""
        r = self.itemizer(medical_expenses=6000, real_estate_tax=2000, mortgage_interest=9000, charity_cash=1000)
        self.assertEqual(sheet(r, A108, "A1", "A2a", "A2b", "A2c", "A3a", "A3b", "A3c", "A4", "A5", "A8"), [60000, 6000, 4500, 1500, 4000, 2000, 2000, 9000, 1000, 13500])
        self.assertEqual(lines(r, "14A", "17"), [13500, 1342])
        self.assertFalse(everything(r)["federal"]["itemized"])      # 15,500 is under the federal standard deduction

    def test_sales_tax_comes_off_too(self):
        """Any tax deducted in place of state income tax."""
        r = self.itemizer(sales_tax=2500, real_estate_tax=2000, mortgage_interest=9000)
        self.assertEqual(sheet(r, A108, "A3a", "A3b", "A3c", "A8"), [4500, 2500, 2000, 11000])

    def test_medical_under_the_floor(self):
        r = self.itemizer(medical_expenses=4000, mortgage_interest=9000)
        self.assertEqual(sheet(r, A108, "A2a", "A2b", "A2c", "A8"), [4000, 4500, 0, 9000])

    def test_limit_on_taxes(self):
        """45,000 of property tax and 3,000 of income tax: the federal return stops at 40,000, and Mississippi takes 3,000 off that."""
        r = self.itemizer(90000, 3000, real_estate_tax=45000)
        self.assertEqual(sheet(r, A108, "A3a", "A3b", "A3c"), [40000, 3000, 37000])
        self.assertIn("40,000", notes(r))

    def test_standard_when_its_more(self):
        r = self.itemizer(charity_cash=2300)
        self.assertEqual(lines(r, "14A"), [2300])
        self.assertEqual(sheet(r, A108, "A8"), [0])
        self.assertEqual(lines(self.itemizer(charity_cash=2301), "14A"), [2301])

    def test_split(self):
        """Itemized deductions can go in either column: 40,000 + 15,000 - 12,000 - 10,000 = 33,000, less 20,000 = 13,000, x 4.4% = 572."""
        r = pair(40000, 15000)
        r["itemized_deductions"] = {"mortgage_within_limits": True, "mortgage_interest": 10000}
        self.assertEqual(lines(r, "14A", "14B", "15A", "15B", "17"), [10000, 0, 12000, 0, 572])

    def test_everything_listed(self):
        self.asks(single(40000, all_deductions_listed=False), "all_deductions_listed")


class Credits(Base):
    def test_dependent_care(self):
        """Federal: 40,000 is 25,000 over 15,000, so 35 - 13 = 22% of 3,000 = 660. A quarter is 165."""
        r = parent(["2018-02-01"], 40000)
        r["care"] = day_care(3000)
        self.assertEqual(sheet(r, CREDITS, "44B", "44E", "44F", "1", "2"), [165, 165, 0, 165, 0])
        self.assertEqual(lines(r, "17", "19", "20"), [752, 165, 587])

    def test_dependent_care_income_limit(self):
        """20% of 3,000 = 600, and a quarter is 150. Over 50,000 of federal income there's none."""
        for wages, expected in ((50000, 150), (50001, 0)):
            r = parent(["2018-02-01"], wages)
            r["care"] = day_care(3000)
            self.assertEqual(lines(r, "19"), [expected])

    def test_long_term_care(self):
        """A quarter of each policy, 500 at most for each: 250 + 500."""
        r = single(50000, long_term_care_premiums=[{"insurer": "Example Life", "paid": 1000}, {"insurer": "Sample Life", "paid": 3000, "document": "none"}])
        self.assertEqual(sheet(r, CREDITS, "27B", "27E", "27F"), [750, 750, 0])
        self.asks(single(50000, long_term_care_premiums=[{"paid": 1000}]), "insurer")
        self.asks(single(50000, long_term_care_premiums=None), "long_term_care_premiums")

    def test_no_more_than_the_tax(self):
        """23,300 leaves 5,000 to tax: 220. The rest of the credit is lost."""
        r = single(23300, long_term_care_premiums=[{"insurer": "Example Life", "paid": 1000}])
        self.assertEqual(sheet(r, CREDITS, "27B", "27E", "27F", "1"), [250, 220, 30, 220])
        self.assertEqual(lines(r, "20"), [0])

    def adopts(self, wages, costs, here, **more):
        return parent(["2018-02-01"], wages, adoptions=[{"who": "dependent 1", "costs": costs, "lived_in_mississippi": here}], **more)

    def test_adoption(self):
        """60,000 - 12,900 - 10,000 = 37,100, x 4.4% = 1,632.40. Costs count up to 10,000 for a child from Mississippi, or 5,000."""
        self.assertEqual(sheet(self.adopts(60000, 12000, True), CREDITS, "25B", "25D", "25E", "25F", "25G", "1", "2"), [10000, 0, 1632, 0, 8368, 1632, 8368])
        self.assertEqual(sheet(self.adopts(60000, 12000, False), CREDITS, "25B", "25G"), [5000, 3368])
        self.assertEqual(sheet(self.adopts(60000, 800, False), CREDITS, "25B", "25E", "25G"), [800, 800, 0])
        self.assertIn("$8,368 from 2025", notes(self.adopts(60000, 12000, True)))
        self.assertIn("27-7-22.32", notes(self.adopts(60000, 800, True)))
        self.assertNotIn("27-7-22.32", notes(self.adopts(60000, 12000, True)))
        self.asks(parent(["2018-02-01"], 40000, adoptions=[{"who": "dependent 2", "costs": 1, "lived_in_mississippi": True}]), "adoptions")

    def test_adoption_from_earlier_years(self):
        """1,632: 500 from 2020, 700 from 2023, then 432 of this year's 10,000. With 8,000 to tax it's 352, and 148 of 2020's runs out."""
        old = {"2020": 500, "2023": 700}
        self.assertEqual(sheet(self.adopts(60000, 12000, True, adoption_credit_left_over=old), CREDITS, "25B", "25D", "25E", "25F", "25G"), [10000, 1200, 1632, 0, 9568])
        self.assertEqual(sheet(self.adopts(30900, 12000, True, adoption_credit_left_over=old), CREDITS, "25B", "25D", "25E", "25F", "25G"), [10000, 1200, 352, 148, 10700])
        self.asks(single(40000, adoption_credit_left_over={"2019": 5}), "adoption_credit_left_over", "2020")

    def test_credits_that_cant_wait_go_first(self):
        """352 of tax: 165 or less for day care and 250 for insurance come before adoption. Wages of 30,900: 35 - 8 = 27% of 3,000 = 810, and a quarter is 203 (202.50). 352 - 203 = 149 for insurance."""
        r = self.adopts(30900, 12000, True, long_term_care_premiums=[{"insurer": "Example Life", "paid": 1000}])
        r["care"] = day_care(3000)
        federal = everything(r)["federal"]["s3"]["2"]
        self.assertEqual(federal, 728)       # the federal tax was all it could lower: 30,900 - 23,625 = 7,275, x 10%
        self.assertEqual(sheet(r, CREDITS, "44E", "27E", "27F", "25E", "25G", "1"), [182, 170, 80, 0, 10000, 352])


class PaymentsAndStops(Base):
    def test_use_tax(self):
        self.assertEqual(lines(single(50000, use_tax=35.4), "20", "21", "23"), [1395, 35, 1430])      # 31,700 x 4.4% = 1,394.80
        self.asks(single(50000, use_tax="table"), "use_tax", "7%")
        self.asks(single(50000, use_tax=None), "use_tax")

    def test_payments(self):
        r = single(50000, 1000, credit_from_last_year=50, extension_payment=25)
        r["estimated_payments"]["mississippi"] = 100
        self.assertEqual(lines(r, "24", "25", "28", "29", "35", "37"), [1000, 175, 1175, 0, 220, 220])
        st = mississippi(r)
        self.assertEqual((st["refund"], st["owed"]), (0, 220))

    def test_withholding(self):
        """Every W-2 and taxed 1099 goes on Form 80-107, and so does an exempt pension with Mississippi tax taken out."""
        r = plan(single(50000, 1000.4), 20000, mississippi_plan_rules_met=True, mississippi_withheld=300.4)
        plan(r, 4000, "1")
        plan(r, 6000, mississippi_plan_rules_met=True)
        st = mississippi(r)
        self.assertEqual([(x["kind"], x["income"], x["tax"], x["code"]) for x in st["slips"]], [("W-2", 50000, 1000, ""), ("1099", 0, 300, "7"), ("1099", 4000, 0, "1")])
        self.assertEqual(lines(r, "24"), [1300])

    def test_withholding_on_a_joint_account(self):
        """Mississippi adds a couple's withholding together. The first name on the 1099 goes on Form 80-107."""
        r = pair(40000, 30000)
        r["interest"] = [{"payer": "Example Bank", "owner": "joint", "amount": 900, "mississippi_withheld": 10}]
        self.assertEqual([(x["who"], x["income"], x["tax"]) for x in mississippi(r)["slips"]][-1], ("taxpayer", 900, 10))
        r["interest"], r["ssa_1099"] = [], [{"owner": "taxpayer", "box5": 9000, "includes_earlier_years": False, "mississippi_withheld": 10}]
        self.asks(r, "Social Security")

    def test_underpayment_note(self):
        """Over 200 of tax with less than 80% taken out of pay. 80% of 1,395 is 1,116."""
        self.assertIn("80-320", notes(single(50000, 1115)))
        self.assertNotIn("80-320", notes(single(50000, 1116)))
        self.assertNotIn("80-320", notes(single(22800)))      # 4,500 x 4.4% = 198

    def test_donations(self):
        r = single(50000, 1500, donations={"burn_care": 5, "wildlife_heritage": 10})
        self.assertEqual(lines(r, "31", "33", "34"), [105, 15, 90])
        self.assertEqual(sheet(r, A108, "burn_care", "wildlife_heritage", "gifts"), [5, 10, 15])
        self.asks(single(50000, 1500, donations={"burn_care": 106}), "donations", "refund")
        self.asks(single(50000, 1500, donations={"other": 1}), "donations")
        self.asks(single(50000, 1500, donations={"burn_care": 0.5}), "$1")

    def test_stops(self):
        self.stops(single(40000, taxed_by_another_state=True), "another state")
        self.stops(single(40000, other_adjustments=True), "ms.md")
        self.stops(single(40000, other_credits=True), "credit")
        r = single(40000)
        r["w2s"][0]["state"].append({"state": "TN", "wages": 100, "tax": 0})
        self.stops(r, "TN")


class Packet(Base):
    def setUp(self):
        if setup_state.ready(2025, "MS"):
            self.skipTest("MS forms not downloaded")

    def packet(self, r, **more):
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private({**PRIVATE, **more}, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = PdfReader(BytesIO(pdf)).pages
        return pages[next(i for i, p in enumerate(pages) if "How to file your Mississippi return" in p.extract_text()):]

    def pages(self, r, **more):
        return [" ".join(p.extract_text().split()) for p in self.packet(r, **more)]

    def marks(self, page):
        at = []
        page.extract_text(visitor_text=lambda text, cm, tm, *_: at.append((round(tm[4]), round(tm[5]))) if text.strip() == "X" else None)
        return at

    def test_refund(self):
        t = self.pages(family())
        self.assertIn("39225-3058", t[0])
        for words in ("page 3", "photocop", "black ink", "barcode"):
            self.assertIn(words, t[0])
        self.assertEqual(sum("Form 80-105-25-8" in x for x in t), 3)
        self.assertEqual(sum("Form 80-107-25-8" in x for x in t), 1)
        self.assertEqual(sum("Form 80-108-25-8-1" in x for x in t), 1)
        self.assertFalse(any("Form 80-401-25" in x or "80-106-25" in x for x in t))
        self.assertTrue(any("Form 1040" in x for x in t[1:]))

    def test_payment(self):
        t = self.pages(single(50000))
        self.assertIn("39225-3050", t[0])
        self.assertIn("Department of Revenue", t[0])
        self.assertEqual(sum("80-106-25-8" in x for x in t), 1)

    def test_right_filing_box(self):
        """Boxes 1, 4 and 5 are 647, 611 and 599 points up."""
        for r, up in ((single(40000), 599), (parent(["2015-02-01"], 40000), 611), (pair(30000, 20000), 647)):
            at = [y for x, y in self.marks(self.packet(r)[1]) if 380 < x < 405 and y > 590]
            self.assertEqual(len(at), 1)
            self.assertTrue(up < at[0] < up + 13, (up, at))

    def test_direct_deposit(self):
        t = self.pages(family(), routing="021000021", account="000123456789", account_type="checking")
        self.assertIn("021000021", t[3])
        self.assertIn("186", t[3])

    def test_every_form(self):
        r = pair(60000, 50000, ["2015-02-01"] * 4, adoptions=[{"who": "dependent 4", "costs": 3000, "lived_in_mississippi": False}], donations={"burn_care": 5})
        r["w2s"] += [w2("spouse", f"Example Shop {i}", 1000, 1000) for i in range(4)]
        r["itemized_deductions"] = {"mortgage_within_limits": True, "mortgage_interest": 9000}
        t = self.pages(r)
        self.assertEqual(sum("Form 80-107-25-8" in x for x in t), 2)
        for form in ("Form 80-108-25-8-1", "Form 80-401-25-8", "SCHEDULE A (Form 1040)"):
            self.assertEqual(sum(form in x for x in t), 1, form)

    def test_schedule_a_only_once(self):
        """When the federal return itemizes too, its copy already has Schedule A."""
        r = single(90000)
        r["itemized_deductions"] = {"mortgage_within_limits": True, "mortgage_interest": 30000}
        self.assertEqual(sum("SCHEDULE A (Form 1040)" in x for x in self.pages(r)), 1)


if __name__ == "__main__":
    unittest.main()
