"""Virginia. The expected numbers come from the 2025 Form 760 booklet's own examples and tables, or were worked out by hand from the forms."""
import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/do-my-taxes/scripts"))
from pypdf import PdfReader  # noqa: E402

import engine  # noqa: E402
import packet  # noqa: E402
import pdfkit  # noqa: E402
import prepare  # noqa: E402
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/virginia.json").read_text())


class Worksheets(unittest.TestCase):
    def test_tax(self):
        """The rate schedule, its $90,000 example, and the $47,000 couple in the Spouse Tax Adjustment example."""
        from states.va import tax
        for income, expected in ((-50, 0), (0, 0), (3000, 60), (5000, 120), (17000, 720), (47000, 2445), (90000, 4918)):
            self.assertEqual(tax(income, DATA), expected, income)

    def test_printed_table_rows(self):
        """Rows from all over the tax table, at the middle of each. The table is worked out there."""
        from states.va import tax
        for low, high, expected in ((25, 75, 1), (1975, 2025, 40), (3383, 3417, 72), (5017, 5040, 121), (5920, 5960, 167), (6560, 6600, 199), (91609, 91643, 5011), (95783, 95817, 5251), (98321, 98356, 5397)):
            self.assertEqual(tax((low + high) / 2, DATA), expected, low)

    def test_age_deduction(self):
        """Income without Social Security of $85,000 is $10,000 over: 24,000 - 10,000 = 14,000 for two, or 2,000 for one."""
        from states.va import age_deduction
        old, older = date(1961, 1, 1), date(1939, 1, 1)
        both = {"taxpayer": old, "spouse": old}
        self.assertEqual(age_deduction(both, 85000, True, DATA), {"taxpayer": 7000, "spouse": 7000})
        self.assertEqual(age_deduction({"spouse": old}, 85000, True, DATA), {"spouse": 2000})
        self.assertEqual(age_deduction(both, 75000, True, DATA), {"taxpayer": 12000, "spouse": 12000})
        self.assertEqual(age_deduction(both, 99000, True, DATA), {})
        self.assertEqual(age_deduction({"taxpayer": old}, 55500, False, DATA), {"taxpayer": 6500})
        self.assertEqual(age_deduction({"taxpayer": date(1961, 1, 2)}, 0, False, DATA), {})
        self.assertEqual(age_deduction({"taxpayer": older, "spouse": old}, 85000, True, DATA), {"taxpayer": 12000, "spouse": 2000})
        self.assertEqual(age_deduction({"taxpayer": older}, 400000, False, DATA), {"taxpayer": 12000})
        self.assertEqual(sum(age_deduction(both, 75001, True, DATA).values()), 23999)

    def test_spouse_adjustment(self):
        """The Smiths: $47,000 together, 35,000 and 12,000 apart, is $220."""
        from states.va import spouse_adjustment
        for taxable, own, expected in ((47000, (35000, 12000), 220), (47000, (12000, 35000), 220), (60000, (30000, 30000), 259), (34001, (17001, 17001), 259), (47000, (47000, 0), 0), (47000, (50000, -400), 0),
                                       (3000, (1500, 1500), 0), (10000, (8000, 20000), 130)):
            self.assertEqual(spouse_adjustment(taxable, dict(zip(("taxpayer", "spouse"), own)), DATA), expected, (taxable, own))

    def test_itemized(self):
        """Medical counts above 10% of income, not 7.5%. Property tax isn't capped, and state income tax comes back out."""
        from states.va import itemized
        sa = {"1": 12000, "2": 100000, "3": 7500, "4": 4500, "5a": 9000, "5a_sales": False, "5b": 45000, "5c": 700, "8a": 10000, "8c": 300, "8e": 10300, "11": 2000, "12": 100, "14": 2100}
        A = itemized(sa, 100000, "single", DATA)
        self.assertEqual([A[k] for k in ("1", "2", "3", "4", "5a", "5b", "5c", "7", "10", "14", "17", "18", "19")], [12000, 100000, 10000, 2000, 9000, 45000, 700, 54700, 10300, 2100, 69100, 9000, 60100])
        self.assertNotIn("w1", A)

    def test_itemized_sales_tax(self):
        from states.va import itemized
        A = itemized({"1": 0, "5a": 1800, "5a_sales": True, "5b": 0, "5c": 0, "8a": 0, "8c": 0, "8e": 0, "11": 20000, "12": 0, "14": 20000}, 100000, "single", DATA)
        self.assertEqual([A[k] for k in ("5a", "17", "18", "19")], [1800, 21800, 0, 21800])

    def test_itemized_over_the_income_limit(self):
        """$400,000 single: 3% of 67,300 is 2,019, and 2,019 / 65,000 is 0.031. Line 17 is 62,981 and line 18 is 30,000 less 930."""
        from states.va import itemized
        sa = {"1": 0, "5a": 30000, "5a_sales": False, "5b": 10000, "5c": 0, "8a": 20000, "8c": 0, "8e": 20000, "11": 5000, "12": 0, "14": 5000}
        A = itemized(sa, 400000, "single", DATA)
        self.assertEqual([A[k] for k in ("w1", "w2", "w3", "w4", "w7", "w8", "w9", "w12a", "w13", "w14", "w15")], [65000, 0, 65000, 52000, 67300, 2019, 2019, 62981, 30000, 930, 29070])
        self.assertEqual((A["w11"], A["17"], A["18"], A["19"]), ("0.031", 62981, 29070, 33911))
        A = itemized(dict(sa, **{"5a": 45000}), 400000, "single", DATA)
        self.assertEqual((A["5a"], A["w1"], A["w13"]), (40000, 75000, 40000))
        self.assertNotIn("w1", itemized(sa, 332700, "single", DATA))


def family(**virginia):
    r = json.loads((ROOT / "examples/states/va.json").read_text())
    r["virginia"].update(virginia)
    return r


def w2(owner, employer, wages, tax=0, state="VA", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


PLAIN = {"college_savings": [], "use_tax": 0}


def single(wages=0, **virginia):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages)] * bool(wages), estimated_payments={"federal": 0, "virginia": 0}, qbi_loss_carryforward=0)
    r["virginia"] = {**f["virginia"], **virginia}
    return r


def pair(a=0, b=0, children=0, **virginia):
    """A couple with wages of a and b."""
    r = family(**PLAIN)
    r["virginia"].update(virginia)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n) for n in ("Ana", "Leo", "Rosa", "Max")[:children]], interest=[], qbi_loss_carryforward=0, w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def virginia(r):
    return everything(r)["states"]["VA"]


def lines(r, *keys):
    L = virginia(r)["L"]
    return [L.get(k, 0) for k in keys]


def born(r, day, who="taxpayer"):
    r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "virginia_kind": kind, **more}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def sale(proceeds, cost, owner="taxpayer"):
    return {"broker": "Example Brokerage", "term": "long", "proceeds": proceeds, "cost": cost, "on_1099b": True, "basis_reported_to_irs": True, "owner": owner}


class Virginia(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("VA", "it didn't stop"))

    def missing(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Return(Virginia):
    def test_single(self):
        """$58,000: less 8,750 and 930 is 48,320. Tax 720 + 5.75% of 31,320 = 2,520.90."""
        self.assertEqual(lines(single(58000), "1", "3", "9", "11", "12", "15", "16", "18", "27", "35"), [58000, 58000, 58000, 8750, 930, 48320, 2521, 2521, 2521, 2521])

    def test_family(self):
        """The example. 65,602 less 40 of Treasury interest, 17,500, 4 x 930 and 1,200 is 43,142. Tax 2,223.17, less 259. Use tax is 6% of 200."""
        x = virginia(family())
        self.assertEqual([x["L"][k] for k in ("1", "7", "9", "11", "12", "13", "15", "16", "17", "18", "19a", "19b", "26", "28", "33", "36")], [65602, 40, 65562, 17500, 3720, 1200, 43142, 2223, 259, 1964, 1300, 780, 2080, 116, 12, 104])
        self.assertEqual((x["spouse_income"], x["refund"], x["owed"]), (27531, 104, 0))

    def test_no_tax_under_the_filing_threshold(self):
        r = born(single(11949), "1994-08-20")
        self.assertEqual(lines(r, "9", "15", "16", "18"), [11949, 2269, 0, 0])
        r = single(11950)
        self.assertEqual(lines(r, "15", "16"), [2270, 45])
        self.assertEqual(lines(pair(23899), "16"), [0])
        self.assertEqual(lines(pair(23900), "15", "16"), [4540, 106])

    def test_head_of_household_and_surviving_spouse_are_single(self):
        r = single(60000)
        r.update(filing_status="hoh", dependents=[dict(family()["dependents"][0])])
        self.assertEqual(lines(r, "11", "12", "15"), [8750, 1860, 49390])
        r.update(filing_status="qss", spouse_death_year=2024)
        self.assertEqual(lines(r, "11", "12"), [8750, 1860])

    def test_age_and_blind_exemptions(self):
        r = born(born(pair(200000, 1000), "1961-01-01"), "1961-01-02", "spouse")
        self.assertEqual(lines(r, "12", "4"), [2660, 0])
        r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "12"), [3460])

    def test_someone_elses_dependent(self):
        """The standard deduction stops at what they earned. The exemption stays, because the form prints a 1 there."""
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["interest"] = [{"payer": "Example Bank", "amount": 900}]
        self.assertEqual(lines(r, "9", "11", "12"), [5900, 5000, 930])

    def test_payments(self):
        r = pair(50000, 30000, credit_from_last_year=75, extension_payment=40)
        r["w2s"][0]["state"][0]["tax"], r["w2s"][1]["state"][0]["tax"] = 1500.5, 800.4
        r["estimated_payments"]["virginia"] = 200
        r["retirement_income"] = [pension(2000, owner="spouse", virginia_withheld=90)]
        self.assertEqual(lines(r, "19a", "19b", "20", "21", "22", "26"), [1501, 890, 200, 75, 40, 2706])


class Subtractions(Virginia):
    def test_age_social_security_and_us_interest(self):
        """Pension 50,000 and benefits of 20,000: 85% is taxed federally and none by Virginia. 500 of Treasury interest puts income 500 over."""
        r = born(single(0), "1955-01-01")
        r["retirement_income"], r["ssa_1099"] = [pension(50000)], [{"owner": "taxpayer", "box5": 20000, "includes_earlier_years": False}]
        r["interest"] = [{"payer": "Treasury", "amount": 500, "us_treasury": 500}]
        x = virginia(r)
        self.assertEqual([x["L"][k] for k in ("1", "4", "5", "7", "8", "9", "12")], [67500, 11500, 17000, 500, 29000, 38500, 1730])
        self.assertEqual(x["J"]["4"], 500)

    def test_state_refund(self):
        r = single(60000)
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 30000,
                             "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "1", "6", "9"), [60700, 700, 60000])

    def test_unemployment_and_pensions(self):
        r = single(40000)
        r["unemployment"] = [{"owner": "taxpayer", "amount": 3000}]
        r["retirement_income"] = [pension(30000, "military"), pension(20000, "military"), pension(5000, "railroad"), pension(1000)]
        x = virginia(r)
        self.assertEqual(x["J"]["6"], [("22", 5000), ("37", 3000), ("60", 40000)])
        self.assertEqual(x["L"]["9"], 51000)
        r["retirement_income"][0]["military_part"] = 8000
        self.assertEqual(virginia(r)["J"]["6"][2], ("60", 28000))
        del r["retirement_income"][3]["virginia_kind"]
        self.missing(r, "virginia_kind")

    def test_military_basic_pay(self):
        """Worth a dollar less for each dollar over 15,000, and nothing at 30,000."""
        for pay, off in ((9000, 9000), (15000, 15000), (18000, 12000), (29999, 1), (30000, 0)):
            self.assertEqual(sum(x for _, x in virginia(single(60000, military_basic_pay={"taxpayer": pay}))["J"]["6"]), off, pay)
        self.missing(single(9000, military_basic_pay={"taxpayer": 9001}), "military_basic_pay")

    def test_guard_and_government_pay(self):
        self.assertEqual(virginia(single(50000, national_guard_pay={"taxpayer": 7000}))["J"]["6"], [("28", 5500)])
        r = pair(60000, 9000, government_salary={"spouse": 9000})
        self.assertEqual(virginia(r)["J"]["6"], [("39", 9000)])
        r["w2s"].append(w2("spouse", "C", 6001))
        self.assertEqual(virginia(r)["J"]["6"], [])

    def test_disability_or_age(self):
        """A married person of 66 takes whichever is worth more. $80,000 is 5,000 over, so age is worth 7,000."""
        r = born(pair(60000, 20000, disability_pay={"spouse": 25000}), "1959-05-05", "spouse")
        self.missing(r, "disability_pay")
        r["virginia"]["disability_pay"] = {"spouse": 6000}
        x = virginia(r)
        self.assertEqual((x["L"]["4"], x["J"]["5b"]), (7000, 0))
        r["virginia"]["disability_pay"] = {"spouse": 20000}
        x = virginia(r)
        self.assertEqual((x["L"]["4"], x["J"]["5b"]), (0, 20000))

    def test_other_states_bonds(self):
        r = single(40000)
        r["tax_exempt_interest"] = [{"payer": "Example Bond Fund", "amount": 500, "virginia_exempt": 120}]
        x = virginia(r)
        self.assertEqual((x["J"]["1"], x["L"]["2"], x["L"]["3"]), (380, 380, 40380))
        del r["tax_exempt_interest"][0]["virginia_exempt"]
        self.missing(r, "virginia_exempt")

    def test_new_federal_deductions_change_nothing(self):
        """Tips, overtime, car loans and the senior deduction come after federal AGI, where Virginia starts."""
        r = single(60000)
        before = virginia(r)["L"]
        r["extra_deductions"] = {"qualified_overtime": 5000}
        x = everything(r)
        self.assertEqual((x["states"]["VA"]["L"], x["federal"]["f1040"]["13b"]), (before, 5000))


class Deductions(Virginia):
    def codes(self, r):
        return dict(virginia(r)["J"]["8"])

    def test_child_care_is_the_cost_not_the_credit(self):
        r = json.loads((ROOT / "examples/parents.json").read_text())
        f = family(**PLAIN)
        r.update(address=f["address"], states=f["states"], virginia=f["virginia"], estimated_payments={"federal": 0, "virginia": 0})
        for x in r["interest"]:
            x["owner"] = "joint"
        for w in r["w2s"]:
            w["state"] = [{"state": "VA", "wages": w["box1"], "tax": 0}]
        x = everything(r)
        self.assertEqual(dict(x["states"]["VA"]["J"]["8"])["101"], x["federal"]["care"]["lines"]["6"])

    def test_savings_accounts(self):
        """$4,000 for each 529 account and $2,000 for each ABLE account. No limit from age 70."""
        saved = [{"plan": "A", "owner": "taxpayer", "amount": 5000}, {"plan": "B", "owner": "taxpayer", "amount": 1000.4}]
        r = single(60000, college_savings=saved, able_savings=[{"plan": "C", "owner": "taxpayer", "amount": 2500}])
        self.assertEqual(self.codes(r), {"104": 5000, "115": 2000})
        self.assertIn("$1,000 for A", " ".join(everything(r)["notes"]))
        self.assertEqual(self.codes(born(r, "1955-12-31")), {"104": 6000, "115": 2500})
        self.assertEqual(self.codes(born(r, "1956-01-02")), {"104": 5000, "115": 2000})

    def test_other_deductions(self):
        r = single(60000, other_deductions={"bone_marrow_fee": 60, "teacher_courses": 1001, "long_term_care_premiums": 900, "school_construction_gifts": 50, "energy_sales_tax": 3000, "organ_donor_costs": 6000})
        self.assertEqual(self.codes(r), {"103": 60, "105": 200, "106": 900, "107": 50, "109": 500, "110": 5000})
        r["virginia"]["other_deductions"] = {"solar": 5}
        self.missing(r, "solar")

    def test_older_workers_premiums(self):
        """Age 66, earned at least 20,000, and income up to 30,000."""
        r = born(single(24000, other_deductions={"older_worker_premiums": 1500}), "1959-12-31")
        self.assertEqual(self.codes(r), {"114": 1500})
        self.assertEqual(self.codes(born(r, "1960-01-02")), {})
        r = born(single(30001, other_deductions={"older_worker_premiums": 1500}), "1959-12-31")
        self.assertEqual(self.codes(r), {})

    def test_itemizing_follows_the_federal_return(self):
        """Federal 18,500 is itemized. Virginia gives 12,000 + 1,500 + 40 for 1,000 miles at 4 cents."""
        r = single(100000, charity_miles=1000)
        r["w2s"][0]["state"][0]["tax"] = 5000
        r["itemized_deductions"] = {"mortgage_interest": 12000, "mortgage_within_limits": True, "charity_cash": 1500}
        x = virginia(r)
        self.assertEqual((x["L"]["10"], x["L"]["11"], x["J"]["8"]), (13500, 0, [("111", 40)]))
        del r["virginia"]["charity_miles"]
        self.missing(r, "charity_miles")
        r["itemized_deductions"] = {}
        self.assertEqual(lines(r, "10", "11"), [0, 8750])

    def test_only_state_income_tax(self):
        """If that's all they itemized, line 10 is 0 and there's still no standard deduction."""
        r = single(300000, charity_miles=0)
        r["w2s"][0]["state"][0]["tax"] = 16000
        self.assertEqual(lines(r, "10", "11"), [0, 0])


class FollowingTheFederalChoice(Virginia):
    def note(self, r):
        return next((n for n in everything(r)["notes"] if "federal choice" in n), "")

    def test_itemizing_would_help(self):
        """Property tax of 15,000 is 750 under the federal standard deduction and 6,250 over Virginia's. 4,936 - 4,577 = 359, and 750 at 22% is 165."""
        r = single(100000, charity_miles=0)
        r["itemized_deductions"] = {"real_estate_tax": 15000}
        self.assertEqual(lines(r, "11", "16"), [8750, 4936])
        for part in ("itemizing", "$750", "$359"):
            self.assertIn(part, self.note(r))
        r["itemized_deductions"] = {"real_estate_tax": 9500}      # 6,250 more federal income at 22%, to save 43
        self.assertEqual(self.note(r), "")

    def test_the_standard_deduction_would_help(self):
        """State income tax of 16,000 is 250 over the federal standard deduction, and gives nothing here. 16,939 - 16,436 = 503."""
        r = single(300000, charity_miles=0)
        r["w2s"][0]["state"][0]["tax"] = 16000
        for part in ("the standard deduction on both", "$250", "$503"):
            self.assertIn(part, self.note(r))


class Credits(Virginia):
    def credit(self, r):
        x = virginia(r)
        return x["C"], x["L"]["23"]

    def test_earned_income_credit(self):
        """Three children and $30,000: the federal credit is 8,046, and 20% is 1,609. Tax is 263 on 7,850."""
        C, got = self.credit(pair(30000, children=3, dependents_income={}))
        self.assertEqual([C[k] for k in ("10", "11", "12", "13", "14", "16b", "17")], [30000, 5, 5, 1500, 8046, 1609, 1609])
        self.assertEqual(got, 1609)

    def test_low_income_credit(self):
        """One person with $15,000 is under $15,650. Tax on 5,320 is 136, and $300 can't be more than that."""
        C, got = self.credit(single(15000))
        self.assertEqual((C["13"], C["17"], got), (300, 136, 136))
        C, _ = self.credit(single(15651))
        self.assertEqual((C["13"], C["12"]), (0, 0))

    def test_dependents_income_counts(self):
        r = pair(37000, children=3, dependents_income={"Leo": 700}, dependents_took_other_breaks=False)
        self.assertEqual(self.credit(r)[0]["10"], 37000 + 700)
        self.assertEqual(self.credit(r)[0]["13"], 0)
        del r["virginia"]["dependents_income"]
        self.missing(r, "dependents_income")
        r["virginia"]["dependents_income"] = {"Zed": 5}
        self.missing(r, "Zed")

    def test_income_too_long_for_the_form(self):
        self.stops(pair(30000, children=3, dependents_income={"Leo": 80000}, dependents_took_other_breaks=False), "five digits")

    def test_giving_up_the_age_breaks(self):
        """66 with two grandchildren and $25,000. With the age breaks: 13,000 - 8,750 - 3,590 = 660, tax 13. Without: 13,460, tax 543, less 20% of the federal credit."""
        r = born(single(25000, dependents_income={}), "1959-05-05")
        kid = family()["dependents"][0]
        r.update(filing_status="hoh", dependents=[dict(kid, first="Ana"), dict(kid, first="Leo")])
        x = everything(r)
        L, eic = x["states"]["VA"]["L"], x["federal"]["f1040"]["27a"]
        self.assertGreater(eic, 6000)
        self.assertEqual([L[k] for k in ("4", "12", "15", "16")], [0, 2790, 13460, 543])
        self.assertEqual(L["23"], round(eic * .2))
        self.assertIn("gives up", " ".join(x["notes"]))
        r["w2s"][0].update(w2("taxpayer", "A", 12500))
        r["dependents"] = r["dependents"][:1]
        del r["virginia"]["dependents_income"]
        self.missing(r, "dependents_income")

    def test_keeping_the_age_breaks(self):
        """At $15,000 alone, a 66-year-old is under the filing threshold with the age deduction, so no credit is needed."""
        self.assertEqual(lines(born(single(15000), "1959-05-05"), "4", "12", "16", "23"), [12000, 1730, 0, 0])


class SpouseAdjustment(Virginia):
    def test_each_spouses_income(self):
        """Shares: wages 50,000. Spouse: business 10,000 less 707 of half the self-employment tax, half of 401 interest, all of a 1,000 gain."""
        r = pair(50000)
        r["businesses"] = [business(10000, "spouse")]
        r["interest"] = [{"payer": "Example Bank", "owner": "joint", "amount": 401}]
        r["sales"] = [sale(3000, 2000, "spouse")]
        x = virginia(r)
        self.assertEqual(x["spouse_income"], 10000 - 707 + 1000 + 201)
        own = {"spouse": 10494 - 930, "taxpayer": x["L"]["9"] - 10494 - 930}
        self.assertEqual(own["taxpayer"], 49270)
        # 60,694 - 17,500 - 1,860 = 41,334: tax 2,119. Apart: 9,564 is 348 and 31,770 is 1,569.
        self.assertEqual([x["L"][k] for k in ("15", "16", "17")], [41334, 2119, 202])
        for part in ("sales", "interest"):
            bad = copy.deepcopy(r)
            del bad[part][0]["owner"]
            self.missing(bad, "owner")

    def test_loss_limit(self):
        """A loss of 10,000 counts for 3,000. It belongs to the spouse who had it."""
        r = pair(50000, 30000)
        r["sales"] = [sale(1000, 11000, "spouse")]
        self.assertEqual(virginia(r)["spouse_income"], 27000)

    def test_age_and_other_items_go_to_their_owner(self):
        r = born(pair(30000, 40000), "1959-01-01", "spouse")
        r["retirement_income"] = [pension(9000, "military", "spouse")]
        x = virginia(r)
        self.assertEqual(x["spouse_income"], 40000 + 9000 - 9000 - 8000)

    def test_one_income(self):
        x = virginia(pair(90000))
        self.assertEqual((x["L"]["17"], x["spouse_income"]), (0, None))


class UseTax(Virginia):
    def test_rates_by_place(self):
        for code, tax in (("760", 60), ("830", 70), ("590", 63), ("001", 53)):
            self.assertEqual(lines(single(50000, locality=code, use_tax={"purchases": 1000, "food": 40}), "33"), [round(tax + .4)], code)
        self.assertEqual(lines(single(50000, use_tax=17), "33"), [17])
        self.missing(single(50000, use_tax="table"), "use_tax")

    def test_localities(self):
        self.assertEqual(len(DATA["localities"]), 133)
        self.assertEqual(DATA["localities"]["059"][:1] + DATA["localities"]["600"][:1], ["Fairfax County", "Fairfax City"])
        self.missing(single(50000, locality="999"), "locality")
        self.missing(single(50000, locality=760), "locality")


class Stops(Virginia):
    def test_what_isnt_done(self):
        self.stops(single(50000, other_adjustments=True), "Schedule ADJ")
        self.stops(single(50000, other_credits=True), "credit")
        r = single(50000)
        r["w2s"][0]["state"] = [{"state": "NC", "wages": 50000, "tax": 900}]
        self.stops(r, "NC")

    def test_neighbors_that_dont_tax_virginians(self):
        r = single(50000)
        r["w2s"][0]["state"] = [{"state": "MD", "wages": 50000, "tax": 900}]
        x = everything(r)
        self.assertEqual(x["states"]["VA"]["L"]["26"], 0)
        self.assertIn("MD", " ".join(x["notes"]))


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}


def blank(form):
    path = setup_state.folder(2025, "virginia") / DATA["forms"][form]["url"].rsplit("/", 1)[-1]
    if not path.exists():
        raise unittest.SkipTest("VA forms not downloaded")
    return path


def parts(r, private=PRIVATE):
    x = everything(r)
    fd = x["federal"]
    return fd, x["states"]["VA"], prepare.clean_private(private, fd["deps"])


def pages(r, private=PRIVATE):
    from states import STATES
    blank("760")
    fd, st, private = parts(r, private)
    return STATES["VA"].forms(r, fd, st, private, setup_state.folder(2025, "virginia"))


def mail(r, private=PRIVATE):
    from states import STATES
    fd, st, private = parts(r, private)
    return STATES["VA"].filing(r, fd, st, private)


def written(page):
    out = []
    page.extract_text(visitor_text=lambda text, cm, tm, *_: out.append((round(tm[4] * cm[0] + cm[4], 1), round(tm[5] * cm[3] + cm[5], 1), text.strip())) if text.strip() else None)
    return out


FORMS = {"Form 760": "760", "Schedule ADJ": "schedule-adj", "Schedule ADJS": "schedule-adjs", "Virginia Schedule A": "schedule-a"}


def shown(form, out):
    """{our name for a box: what was printed inside it}, read back from the filled pages."""
    from states.va import Virginia as state
    found = {}
    for page, empty in zip(out, PdfReader(str(blank(form))).pages):
        old = set(written(empty))
        new = [x for x in written(page) if x not in old]
        for name, box, options, *_ in pdfkit.widgets(empty):
            text = "".join(t for x, y, t in sorted(new) if box[0] - 1 <= x <= box[2] and box[1] - 1 <= y <= box[3])
            for key in [k for k, v in state.MAPS[form].items() if v == name and not options and text]:
                found[key] = text
    return found


def filled(r, private=PRIVATE):
    return {name: shown(FORMS[name], out) for name, out in pages(r, private) if name in FORMS}


def ovals(r):
    """The names of the ovals and LOSS boxes that get filled in, by form."""
    seen, real = {}, pdfkit.fill
    names = {f["url"].rsplit("/", 1)[-1]: form for form, f in DATA["forms"].items()}

    def watch(path, fields, values, *rest, ovals=(), **more):
        if path.name in names:
            seen[names[path.name]] = {k for k, x in values.items() if x is True and k in ovals}
        return real(path, fields, values, *rest, ovals=ovals, **more)

    with mock.patch.object(pdfkit, "fill", watch):
        pages(r)
    return seen


def most():
    """A couple with more subtractions and deductions than Schedule ADJ has room for."""
    r = pair(60000, 14000, 1, national_guard_pay={"taxpayer": 2000}, military_basic_pay={"taxpayer": 9000}, government_salary={"spouse": 14000}, able_savings=[{"plan": "A", "owner": "taxpayer", "amount": 100}],
             college_savings=[{"plan": "B", "owner": "spouse", "amount": 200}], other_deductions={"bone_marrow_fee": 60, "teacher_courses": 500, "energy_sales_tax": 100})
    r["unemployment"] = [{"owner": "taxpayer", "amount": 3000}]
    r["retirement_income"] = [pension(4000, "military"), pension(5000, "railroad", "spouse")]
    return r


class Boxes(Virginia):
    def test_lines_run_down_the_page(self):
        """The names of the boxes are often wrong, so this goes by where each one is."""
        from states.va import Virginia as state
        orders = {"760": ["1 2 3 4 5 6 7 8 9 10 11 12 13 14 15", "16 17 18 19a 19b 20 21 22 23 26 27 28 33 34 35 36"], "schedule-adj": ["1 3 4 5a 5b s1 s2 s3 7 d1 d2 d3 9", "10 11 12 13 14 16b 17"],
                  "schedule-adjs": ["s4 s5 s6 s7 s8", "s9 s10 22", "d4 d5 d6 d7 d8", "d9 d10 33"], "schedule-a": ["1 2 3 4 5a 5b 5c 7 8a 8c 8e 10 11 12 14 17 18 19", "c1 c3 c5 w1 w2 w3 w4 w5 w6 w7 w8 w9 w10 w11 w12a w13 w14 w15"]}
        for form, runs in orders.items():
            sheets = [{name: box for name, box, *_ in pdfkit.widgets(p)} for p in PdfReader(str(blank(form))).pages]
            for keys in runs:
                spots = [state.MAPS[form][k] for k in keys.split()]
                at = next(s for s in sheets if spots[-1] in s)
                heights = [at[s][1] for s in spots]
                self.assertTrue(all(a > b for a, b in zip(heights, heights[1:])), (form, keys, heights))

    def test_family(self):
        got = filled(family())
        self.assertEqual(set(got), {"Form 760", "Schedule ADJ"})
        a = got["Form 760"]
        expected = {"first": "Maria", "mi": "T", "last": "Sample", "four": "SAMP", "sp_first": "James", "sp_last": "Sample", "sp_four": "SAMP", "ssn": "000123456", "sp_ssn": "000987654", "ssn2": "000123456", "dob": "04121985", "sp_dob": "09301983",
                    "street": "100 Example Street, Apt 4B", "city": "Richmond", "state": "VA", "zip": "23219", "locality": "760", "status": "2", "n_spouse": "1", "n_deps": "2", "n_a": "4", "dollars_a": "3,720",
                    "1": "65602", "3": "65602", "7": "40", "8": "40", "9": "65562", "11": "17500", "12": "3720", "13": "1200", "14": "22420", "15": "43142", "16": "2223", "17_income": "27531", "17": "259", "18": "1964",
                    "19a": "1300", "19b": "780", "26": "2080", "28": "116", "33": "12", "34": "12", "36": "104", "routing": "021000021", "account": "000123456789", "phone": "5555550100"}
        self.assertEqual(a, expected)
        self.assertEqual(got["Schedule ADJ"], {"name": "Maria T Sample & James Sample", "ssn": "000123456", "4": "40", "7": "40", "d1_code": "104", "d1": "1200", "9": "1200"})

    def test_numbers_end_at_the_right(self):
        """Virginia's boxes have the commas printed between them, so 104 belongs in the last three."""
        box = next(b for p in PdfReader(str(blank("760"))).pages for n, b, *_ in pdfkit.widgets(p) if n == " Your Refund")
        page = pages(family())[0][1][1]
        spots = [x for x, y, text in written(page) if box[0] <= x <= box[2] and box[1] <= y <= box[3]]
        self.assertGreater(min(spots), box[0] + (box[2] - box[0]) * 6 / 9 - 1)

    def test_a_number_too_big_for_its_boxes_stops(self):
        from states import STATES
        with self.assertRaises(RuntimeError):
            STATES["VA"].fill(blank("760").parent, {"data": DATA}, "760", {"17": 1000})

    def test_ovals(self):
        self.assertEqual(ovals(family())["760"], {"checking"})
        r = pair(30000, children=3, dependents_income={}, filed_last_year=False, name_or_status_changed=True, address_changed=True)
        self.assertEqual(ovals(r)["760"], {"new", "changed", "moved", "eic_claimed", "no_use_tax", "checking"})
        r = single(60000)
        r.update(filing_status="hoh", dependents=[dict(family()["dependents"][0])], businesses=[business(1000)])
        self.assertEqual(ovals(r)["760"], {"hoh", "schedule_c", "no_use_tax"})
        r = single(5000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(ovals(r)["760"], {"claimed", "15_loss", "no_use_tax"})

    def test_losses(self):
        """A loss goes in without a minus sign, and the LOSS box next to it is filled in."""
        r = single(0)
        r["sales"] = [sale(1000, 11000)]
        a = filled(r)["Form 760"]
        self.assertEqual([a[k] for k in ("1", "3", "9", "15", "16")], ["3000", "3000", "3000", "12680", "0"])
        self.assertEqual(ovals(r)["760"], {"1_loss", "3_loss", "9_loss", "15_loss", "no_use_tax"})

    def test_head_of_household_counts(self):
        r = born(single(60000), "1955-05-05")
        r["taxpayer"]["blind"] = True
        r.update(filing_status="hoh", dependents=[dict(family()["dependents"][0])])
        a = filled(r)["Form 760"]
        self.assertEqual([a.get(k) for k in ("status", "n_spouse", "n_deps", "n_a", "dollars_a", "old", "blind", "n_b", "dollars_b", "4", "4_you", "4_spouse")], ["1", None, "1", "2", "1,860", "1", "1", "2", "1,600", "2000", "2000", None])

    def test_credit_page(self):
        r = pair(30000, 2000, children=3, dependents_income={"Leo": 700}, dependents_took_other_breaks=False)
        out = dict(pages(r))
        a, form = shown("schedule-adj", out["Schedule ADJ"]), filled(r)["Form 760"]
        self.assertEqual([a.get(k) for k in ("you", "you_ssn", "you_income", "spouse", "spouse_ssn", "spouse_income", "dep1", "dep1_ssn", "dep2", "dep2_ssn", "dep2_income", "10", "11")],
                         ["Maria T Sample", "000-12-3456", "32,000", "James Sample", "000-98-7654", None, "Ana Sample", "000-11-2222", "Leo Sample", "000-11-3333", "700", "32700", "5"])
        self.assertEqual((a["12"], a["13"], a["17"]), ("5", "1500", form["23"]))
        text = " ".join(p.extract_text() for p in out["Statement for Virginia"])
        for part in ("Rosa Sample", "Maria T Sample", "$700", "$32,700"):
            self.assertIn(part, text)

    def test_more_lines_than_the_schedule_has(self):
        """Six subtractions and five deductions. The first three stay on Schedule ADJ, and the rest move."""
        r = most()
        got = filled(r)
        self.assertEqual(list(got), ["Form 760", "Schedule ADJ", "Schedule ADJS"])
        a, b = got["Schedule ADJ"], got["Schedule ADJS"]
        self.assertEqual([(a[f"s{i}_code"], a[f"s{i}"]) for i in (1, 2, 3)] + [(b[f"s{i}_code"], b[f"s{i}"]) for i in (4, 5, 6)],
                         [("22", "5000"), ("28", "2000"), ("37", "3000"), ("38", "9000"), ("39", "14000"), ("60", "4000")])
        self.assertEqual([(a[f"d{i}_code"], a[f"d{i}"]) for i in (1, 2, 3)] + [(b[f"d{i}_code"], b[f"d{i}"]) for i in (4, 5)], [("103", "60"), ("104", "200"), ("105", "100"), ("109", "20"), ("115", "100")])
        self.assertEqual((b["22"], b["33"], a["7"], a["9"]), ("27000", "120", "37000", "480"))
        self.assertEqual(ovals(r)["schedule-adj"], {"more"})

    def test_schedule_a(self):
        r = single(400000, charity_miles=0)
        r["w2s"][0]["state"][0]["tax"] = 30000
        r["itemized_deductions"] = {"real_estate_tax": 10000, "mortgage_interest": 20000, "mortgage_within_limits": True, "charity_cash": 5000}
        a = filled(r)["Virginia Schedule A"]
        self.assertEqual([a[k] for k in ("status", "2", "3", "5a", "5b", "7", "8a", "8e", "10", "11", "14", "17", "18", "19")], ["1", "400000", "40000", "30000", "10000", "40000", "20000", "20000", "20000", "5000", "5000", "62981", "29070", "33911"])
        self.assertEqual([a[k] for k in ("c1", "c3", "c5", "w1", "w9", "w11", "w12a", "w15")], ["400,000", "400,000", "400,000", "65,000", "2,019", "0.031", "62,981", "29,070"])


class Mailing(Virginia):
    def test_refund(self):
        x = mail(family())
        self.assertEqual(x["address"][1], "P.O. Box 1498")
        self.assertIn("May 1, 2026", x["warning"])
        self.assertIn("page 2", x["sign"])
        self.assertIn("W-2", " ".join(map(str, x["attach"])))
        self.assertNotIn("Schedule A", " ".join(map(str, x["attach"])))

    def test_owing(self):
        """Over $1,500, or tax over $6,000, has to be paid electronically."""
        small = single(58000)
        small["w2s"][0]["state"][0]["tax"] = 1500
        x = mail(small)
        self.assertEqual(x["address"][1], "P.O. Box 760")
        self.assertIn("Department of Taxation", x["pay"])
        self.assertIn("2025 Virginia income tax payment", x["pay"])
        self.assertNotIn("check", mail(single(58000))["pay"].lower())
        self.assertIn("tax.virginia.gov/payments", mail(single(58000))["pay"])


if __name__ == "__main__":
    unittest.main()
