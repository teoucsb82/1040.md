"""Idaho. The expected numbers were worked out by hand from the 2025 booklet (EIN00046, 03-02-2026) and its worksheets."""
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

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/idaho.json").read_text(), parse_float=D)
F40, R39 = "Form 40", "Form 39R"


def w2(owner, employer, wages, tax=0, state="ID", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def family(**idaho):
    r = json.loads((ROOT / "examples/states/id.json").read_text())
    r["idaho"].update(idaho)
    return r


PLAIN = {"health_insurance_premiums": 0, "college_savings": 0, "gifts_to_schools": 0, "untaxed_purchases": 0}


def single(wages=0, tax=0, **idaho):
    r = json.loads((ROOT / "examples/single.json").read_text())
    f = family(**PLAIN)
    r.update(address=f["address"], states=f["states"], w2s=[w2("taxpayer", "Example Books", wages, tax)] * bool(wages), estimated_payments={"federal": 0, "idaho": 0}, qbi_loss_carryforward=0)
    r["idaho"] = {**f["idaho"], **idaho}
    return r


def pair(a=0, b=0, births=(), **idaho):
    """A couple with wages of a and b."""
    r = family(**{**PLAIN, **idaho})
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa", "Max"), births)], interest=[], qbi_loss_carryforward=0, itemized_deductions={},
             w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def parent(births, wages=0, status="hoh", **idaho):
    r = pair(wages, births=births, **idaho)
    del r["spouse"]
    r["filing_status"] = status
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def idaho(r):
    return everything(r)["states"]["ID"]


def lines(r, *keys):
    L = idaho(r)["L"]
    return [L[k] for k in keys]


def adjust(r, *keys):
    R = idaho(r)["R"]
    return [R.get(k, 0) for k in keys]


def notes(r):
    return " ".join(everything(r)["notes"])


def born(r, day, *people):
    for who in people or ("taxpayer",):
        r[who]["birth_date"] = day
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "idaho_kind": kind, **more}


def benefits(box5, owner="taxpayer", railroad=False):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False, "idaho_railroad": railroad}


def interest(amount, **more):
    return {"payer": "Example Bank", "owner": "taxpayer", "amount": amount, **more}


def land(gain, qualifies=True, **more):
    return {"broker": "none", "description": "Lot, Example County, Idaho", "term": "long", "acquired": "2015-03-01", "sold": "2025-06-02", "proceeds": 50000 + gain, "cost": 50000, "on_1099b": False, "basis_reported_to_irs": False, "idaho_property": qualifies, **more}


def stock(gain, term="long"):
    return {"broker": "Example Broker", "description": "10 XYZ", "term": term, "proceeds": 50000 + gain, "cost": 50000, "on_1099b": True, "basis_reported_to_irs": True}


def business(receipts, owner="taxpayer", **more):
    return {"owner": owner, "what": "Repairs", "code": "811490", "started_this_year": False, "cash_method": True, "materially_participates": True, "all_at_risk": True,
            "employees_or_equipment": False, "paid_contractors_600": False, "gross_receipts": receipts, **more}


def day_care(cost, *who):
    return {"providers": [{"name": "Example Day Care", "address": "5 Sample Road, Boise, ID 83702", "paid": cost, "tax_exempt": False, "household_employee": False, "relative_who_cannot_count": False}],
            "people": [{"who": w, "expenses": cost // len(who), "cannot_care_for_self": False} for w in who]}


class Case(unittest.TestCase):
    def stops(self, r, *words):
        x = engine.compute(copy.deepcopy(r))
        self.assertIn("ID", x["state_stops"])
        for w in words:
            self.assertIn(w, x["state_stops"]["ID"])

    def asks(self, r, *words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(copy.deepcopy(r))
        for w in words:
            self.assertIn(w, str(e.exception))


class Tax(Case):
    def test_rate(self):
        """5.3% of what's over 4,811 or 9,622, rounded once. 5.3% of 9 is 0.477, of 10 is 0.53, and of 500 is 26.50, which rounds up."""
        from states.id import income_tax
        for status, free in (("single", 4811), ("mfj", 9622), ("hoh", 9622), ("qss", 9622)):
            self.assertEqual([income_tax(free + x, status, DATA) for x in (-free, -1, 0, 1, 9, 10, 500, 100000)], [0, 0, 0, 0, 0, 1, 27, 5300], status)

    def test_example(self):
        """Wages of 90,400 and interest of 102 make 90,502. Off come US interest 40, insurance 1,251 and college savings 1,200: 88,011. Less 31,500 is 56,511.
        5.3% of 46,889 is 2,485.12. Half of a 100 gift is 50 and two children are 410, so 2,025. Use tax on 200 is 12, and 10 more makes 2,047. Food is 4 x 155 = 620, and 2,400.40 was withheld."""
        r = family()
        self.assertEqual(lines(r, "6a", "6b", "6c", "6d", "7", "8", "9", "10", "11", "16", "17", "18", "19", "20"), [1, 1, 2, 4, 90502, 0, 90502, 2491, 88011, 31500, 56511, 0, 56511, 2485])
        self.assertEqual(lines(r, "22", "24", "25", "26", "28", "31", "32", "41", "43", "46", "50", "54", "55", "56"), [50, 410, 460, 2025, 12, 10, 2047, 2047, 620, 2400, 3020, 0, 973, 973])
        self.assertEqual(adjust(r, "B3", "B14", "B18", "B24", "D1", "D4"), [40, 1200, 1251, 2491, 50, 50])

    def test_each_status(self):
        """Single, 50,000: 34,250 - 4,811 = 29,439, tax 1,560.27. Head of household, 40,000: 16,375 - 9,622 = 6,753, tax 357.91, less 205, plus 10, less 310 for food.
        Surviving spouse, 60,000: 28,500 - 9,622 = 18,878, tax 1,000.53. A couple, 50,000: 18,500 - 9,622 = 8,878, tax 470.53."""
        self.assertEqual(lines(single(50000), "16", "19", "20", "32", "43", "54"), [15750, 34250, 1560, 1570, 155, 1415])
        self.assertEqual(lines(parent(["2015-02-01"], 40000), "16", "19", "20", "24", "32", "43", "56"), [23625, 16375, 358, 205, 163, 310, 147])
        self.assertEqual(lines(parent(["2015-02-01"], 60000, "qss"), "16", "19", "20", "24", "32", "43", "54"), [31500, 28500, 1001, 205, 806, 310, 496])
        self.assertEqual(lines(pair(30000, 20000), "16", "19", "20", "32", "43", "54"), [31500, 18500, 471, 481, 310, 171])

    def test_age_and_blindness(self):
        """2,000 more for each box when single, 1,600 when joint. January 1, 1961 counts as 65. A blind person doesn't pay the 10."""
        self.assertEqual(lines(born(single(50000), "1961-01-01"), "16"), [17750])
        self.assertEqual(lines(born(single(50000), "1961-01-02"), "16"), [15750])
        r = born(pair(60000), "1950-04-12", "taxpayer", "spouse")
        self.assertEqual(lines(r, "16", "31"), [34700, 10])
        r["spouse"]["blind"] = True
        self.assertEqual(lines(r, "16", "31"), [36300, 0])

    def test_new_federal_deductions(self):
        """Line 18 is 13a plus 13b. A 70-year-old with 50,000 gets 6,000 for being a senior: 50,000 - 17,750 - 6,000 = 26,250, and 5.3% of 21,439 is 1,136.27."""
        self.assertEqual(lines(born(single(50000), "1955-05-01"), "17", "18", "19", "20"), [32250, 6000, 26250, 1136])

    def test_someone_can_claim_them(self):
        """Pay of 16,000 plus 450 is over the most, so 15,750 is the deduction. Pay of 6,000 and interest of 3,000: the deduction is 6,450, and 2,550 is left. No food credit, and line 6a is blank."""
        r = single(16000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "6a", "6d", "16", "19", "31", "43"), [0, 0, 15750, 250, 10, 0])
        r = single(6000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        r["interest"] = [interest(3000)]
        self.assertEqual(lines(r, "16", "19", "20", "31", "43"), [6450, 2550, 0, 10, 0])

    def test_someone_can_claim_one_of_a_couple(self):
        r = pair(30000, 20000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "6a", "6b", "6d", "16", "43"), [1, 0, 1, 31500, 0])
        self.assertIn("leaves out the food tax credit for both", notes(r))
        r = pair(20000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.stops(r, "building fund")
        r["w2s"] = [w2("taxpayer", "A", 900)]             # under even a dependent's limits
        self.assertEqual(lines(r, "31"), [0])
        r["w2s"] = []                                     # over 2,950 for a married dependent who is 65
        born(r, "1950-01-05", "spouse")["interest"] = [interest(2950)]
        self.assertEqual(lines(r, "31"), [0])
        r["interest"] = [interest(2951)]
        self.stops(r, "building fund")

    def test_below_zero(self):
        """A business that lost 30,000 and pay of 20,000. Gross income is still 20,000 plus the receipts of 1,000, so they have to file."""
        r = single(20000)
        r["businesses"] = [business(1000, expenses={"supplies": 31000})]
        self.assertEqual(lines(r, "7", "11", "17", "19", "20", "31", "56"), [-10000, -10000, 0, 0, 0, 10, 145])
        self.assertIn("Form 56", notes(r))


class WhoFiles(Case):
    def test_limits(self):
        """Page 4 of the booklet. At the limit they have to file."""
        for r, limit in ((single, 15750), (lambda x: born(single(x), "1950-01-05"), 17750), (pair, 31500), (lambda x: born(pair(x), "1950-01-05"), 33100), (lambda x: born(pair(x), "1950-01-05", "taxpayer", "spouse"), 34700),
                         (lambda x: parent(["2015-02-01"], x), 23625), (lambda x: born(parent(["2015-02-01"], x), "1950-01-05"), 25625), (lambda x: parent(["2015-02-01"], x, "qss"), 31500), (lambda x: born(parent(["2015-02-01"], x, "qss"), "1950-01-05"), 33100)):
            self.assertEqual([lines(r(limit), "31"), lines(r(limit - 1), "31")], [[10], [0]], limit)

    def test_dependents(self):
        """Page 5. Over 1,350 that isn't from work, over 15,750 from work, or more in all than the larger of 1,350 or their pay plus 450."""
        def r(pay, other):
            x = single(pay)
            x["taxpayer"]["can_be_claimed_as_dependent"] = True
            x["interest"] = [interest(other)] if other else []
            return x
        for pay, other, due in ((0, 1350, 0), (0, 1351, 10), (15750, 0, 0), (15751, 0, 10), (5000, 450, 0), (5000, 451, 10), (500, 850, 0), (500, 851, 10)):
            self.assertEqual(lines(r(pay, other), "31"), [due], (pay, other))
        self.assertEqual(lines(born(r(0, 3350), "1950-01-05"), "31"), [0])
        self.assertEqual(lines(born(r(0, 3351), "1950-01-05"), "31"), [10])

    def test_gross_income_counts_receipts(self):
        """A business that took in 16,000 and kept 1,000 is over 15,750."""
        r = single()
        r["businesses"] = [business(16000, expenses={"supplies": 15000})]
        self.assertEqual(lines(r, "31", "56"), [10, 145])

    def test_only_the_food_credit(self):
        st = idaho(single(9000))
        self.assertTrue(st["food_only"])
        self.assertEqual((st["refund"], st["L"]["31"]), (155, 0))
        self.assertNotIn("7", st["sheets"][F40])
        st = idaho(single(9000, 120))
        self.assertFalse(st["food_only"])
        self.assertEqual((st["refund"], st["L"]["46"]), (275, 120))
        self.assertFalse(idaho(single(9000, parental_choice={"approved": 5000, "expenses": 4000}))["food_only"])

    def test_low_income_with_idaho_additions(self):
        """9,000 of pay and 20,000 of other states' bonds leave tax: 29,000 - 15,750 - 4,811 = 8,439."""
        r = single(9000)
        r["tax_exempt_interest"] = [{"payer": "Fund", "amount": 20000, "private_activity": 0, "idaho_exempt": 0}]
        self.stops(r, "too low to have to file")

    def test_public_assistance(self):
        self.assertEqual(lines(single(50000, public_assistance=True), "31", "32"), [0, 1560])


class Deductions(Case):
    def itemizer(self, mortgage, **idaho):
        r = single(80000, 3000, health_insurance_premiums=10000, long_term_care_premiums=2000, premiums_in_medical_expenses={"health": 10000, "long_term_care": 2000}, **idaho)
        r["itemized_deductions"] = {"medical_expenses": 16000, "real_estate_tax": 5000, "mortgage_interest": mortgage, "mortgage_within_limits": True}
        return r

    def test_premiums_and_itemizing(self):
        """Medical: 16,000 - 6,000 = 10,000, all of it health insurance. Itemized with a 12,000 mortgage: 10,000 + 8,000 + 12,000 = 30,000, less 3,000 of state tax is 27,000, and the 2,000 for long-term care: 29,000 off.
        Standard: 15,750 + 12,000 = 27,750. So itemizing wins: 80,000 - 29,000 - 4,811 = 46,189, tax 2,448.02."""
        r = self.itemizer(12000)
        self.assertEqual(lines(r, "13", "14", "15", "16", "17", "20"), [30000, 3000, 27000, 15750, 51000, 2448])
        self.assertEqual(adjust(r, "B18", "B19"), [0, 2000])

    def test_standard_is_better(self):
        """With a 9,000 mortgage, itemizing takes off 26,000. The standard deduction still takes off 27,750: 80,000 - 27,750 - 4,811 = 47,439, tax 2,514.27."""
        r = self.itemizer(9000)
        self.assertEqual(lines(r, "13", "14", "15", "16", "17", "20"), [0, 0, 0, 15750, 52250, 2514])
        self.assertEqual(adjust(r, "B18", "B19"), [10000, 2000])
        self.assertIn("standard deduction even though", notes(r))

    def test_part_of_the_premiums(self):
        """Medical 14,000 - 6,000 = 8,000. Health insurance of 5,000 is all in it, 3,000 is left for long-term care of 4,000, so 1,000 comes off here. The mortgage makes itemizing better."""
        r = single(80000, health_insurance_premiums=5000, long_term_care_premiums=4000, premiums_in_medical_expenses={"health": 5000, "long_term_care": 4000})
        r["itemized_deductions"] = {"medical_expenses": 14000, "mortgage_interest": 30000, "mortgage_within_limits": True}
        self.assertEqual(adjust(r, "B18", "B19"), [0, 1000])
        self.assertEqual(lines(r, "13", "15"), [38000, 38000])
        del r["idaho"]["premiums_in_medical_expenses"]
        self.asks(r, "premiums_in_medical_expenses")
        r["idaho"]["premiums_in_medical_expenses"] = {"health": 12000, "long_term_care": 4000}
        self.asks(r, "more than all")

    def test_premiums_over_the_medical_deduction(self):
        """10,000 - 6,000 = 4,000 of medical costs count, all of it insurance. The other 5,000 of the 9,000 comes off here."""
        r = single(80000, health_insurance_premiums=9000, premiums_in_medical_expenses={"health": 9000, "long_term_care": 0})
        r["itemized_deductions"] = {"medical_expenses": 10000, "mortgage_interest": 30000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "13"), [34000])
        self.assertEqual(adjust(r, "B18"), [5000])

    def test_no_medical_costs(self):
        r = single(80000, health_insurance_premiums=5000)
        r["itemized_deductions"] = {"mortgage_interest": 30000, "mortgage_within_limits": True}
        self.assertEqual(adjust(r, "B18"), [5000])

    def test_the_limit_on_state_taxes(self):
        """30,000 of income tax and 15,000 on a home is 45,000, held to 40,000. Idaho takes back 40,000 - 15,000 = 25,000. At exactly 40,000 it's line 5a, 25,000."""
        r = single(400000, 30000)
        r["itemized_deductions"] = {"real_estate_tax": 15000}
        self.assertEqual(lines(r, "13", "14", "15", "16"), [0, 0, 0, 15750])           # only 15,000 is left
        r["itemized_deductions"].update(mortgage_interest=20000, mortgage_within_limits=True)
        self.assertEqual(lines(r, "13", "14", "15"), [60000, 25000, 35000])
        r["w2s"] = [w2("taxpayer", "A", 400000, 25000)]
        self.assertEqual(lines(r, "13", "14", "15"), [60000, 25000, 35000])

    def test_itemizing_that_only_helps_the_federal_return(self):
        """20,000 with 6,000 of state tax is 14,000 here, under 15,750."""
        r = single(90000, 6000)
        r["itemized_deductions"] = {"mortgage_interest": 14000, "mortgage_within_limits": True}
        self.assertEqual(lines(r, "13", "15", "16", "17"), [0, 0, 15750, 74250])


class Supplemental(Case):
    def test_other_states_bonds(self):
        r = single(50000)
        r["tax_exempt_interest"] = [{"payer": "Fund", "amount": 900.4, "private_activity": 0, "idaho_exempt": 300.2}]
        self.assertEqual(lines(r, "7", "8", "9"), [50000, 600, 50600])
        del r["tax_exempt_interest"][0]["idaho_exempt"]
        self.asks(r, "idaho_exempt")

    def test_state_refund(self):
        r = single(50000)
        r["state_refund"] = {"amount": 700, "itemized_last_year": True, "deducted_income_tax_last_year": True, "unusual": False, "line_5a": 3000, "line_5d": 5000, "line_5e": 5000, "line_17": 32000, "filing_status_last_year": "single", "age_or_blind_boxes_last_year": 0}
        self.assertEqual(lines(r, "7", "10", "11"), [50700, 700, 50000])

    def test_retirement_benefits(self):
        """Benefits of 20,000 and a pension of 40,000: 17,000 of the benefits is taxed. 48,216 - 20,000 = 28,216 of the pension comes off. A couple's most is 72,324, so all 40,000 does."""
        r = born(single(), "1955-05-01")
        r["ssa_1099"], r["retirement_income"] = [benefits(20000)], [pension(40000, "civil_service")]
        self.assertEqual(lines(r, "7", "10", "11"), [57000, 45216, 11784])
        self.assertEqual(adjust(r, "B7", "B8a", "B8b", "B8c", "B8d", "B8e", "B8f"), [17000, 48216, 0, 20000, 28216, 40000, 28216])
        r = born(pair(), "1955-05-01", "taxpayer", "spouse")
        r["ssa_1099"], r["retirement_income"] = [benefits(20000)], [pension(40000, "civil_service")]
        self.assertEqual(adjust(r, "B8a", "B8d", "B8f"), [72324, 52324, 40000])
        r = born(parent(["2015-02-01"], status="qss"), "1955-05-01")
        r["retirement_income"] = [pension(60000, "civil_service")]
        self.assertEqual(adjust(r, "B8a", "B8f"), [48216, 48216])

    def test_other_pensions_get_nothing(self):
        r = born(single(), "1955-05-01")
        r["retirement_income"] = [pension(40000)]
        self.assertEqual(adjust(r, "B8a", "B8f", "B24"), [0, 0, 0])
        del r["retirement_income"][0]["idaho_kind"]
        self.asks(r, "idaho_kind")

    def test_line_8d_is_blank_without_a_pension(self):
        """With one, a 0 there means something: benefits of 50,000 use up the 48,216."""
        self.assertNotIn("B8d", idaho(single(50000, health_insurance_premiums=100))["sheets"][R39])
        r = born(single(), "1955-05-01")
        r["ssa_1099"], r["retirement_income"] = [benefits(50000)], [pension(40000, "civil_service")]
        self.assertEqual(idaho(r)["sheets"][R39]["B8d"][1], 0)

    def test_railroad_retirement(self):
        """10,000 from the railroad board is taxed federally and never here. It also lowers the most: 48,216 - 10,000 - 6,000 = 32,216."""
        r = born(single(), "1955-05-01")
        r["ssa_1099"], r["retirement_income"] = [benefits(6000, railroad=True)], [pension(10000, "railroad"), pension(40000, "firefighter")]
        self.assertEqual(adjust(r, "B7", "B8b", "B8c", "B8d", "B8f"), [15100, 16000, 0, 32216, 32216])

    def test_ages(self):
        """65, or 62 and disabled. December 31, 1960 and 1963 are the last birthdays that surely count."""
        def got(day, kind, wages=0, **idaho):
            r = born(single(wages, **idaho), day)
            r["retirement_income"] = [pension(30000, kind)]
            return adjust(r, "B8f")[0]
        yes, no = {"disabled_retirees": {"taxpayer": True}}, {"disabled_retirees": {"taxpayer": False}}
        self.assertEqual([got("1960-12-31", k) for k in ("civil_service", "firefighter", "city_police")], [30000] * 3)
        self.assertEqual([got("1961-01-01", "civil_service", **x) for x in (yes, no)], [30000, 0])
        self.assertEqual([got("1963-12-31", "civil_service", **x) for x in (yes, no)], [30000, 0])
        self.assertEqual(got("1964-01-01", "civil_service"), 0)
        self.assertEqual(got("1963-12-31", "military"), 30000)
        self.assertEqual([got("1980-05-01", "military", **x) for x in (yes, no)], [30000, 0])
        self.assertEqual([got("1980-05-01", "military", w, **no) for w in (15750, 15749)], [30000, 0])

    def test_married_but_living_apart(self):
        r = born(parent(["2015-02-01"], 20000), "1955-05-01")
        r["retirement_income"], r["married_but_lived_apart"] = [pension(30000, "military")], True
        self.assertEqual(adjust(r, "B8f"), [0])
        self.assertIn("still married", notes(r))
        r["married_but_lived_apart"] = False
        self.assertEqual(adjust(r, "B8a", "B8f"), [48216, 30000])

    def test_child_care(self):
        """The smallest of the cost, 12,000 less tax-free benefits, and each one's pay."""
        two = ("dependent 1", "dependent 2")
        def r(cost, a=50000, b=40000, box10=0):
            x = pair(a, b, ["2018-02-01", "2020-02-01"])
            x["care"] = day_care(cost, *two)
            if box10:
                x["w2s"][0]["box10"] = box10
                x["care"]["benefits"] = {"carried_in": 0, "forfeited": 0, "expenses_incurred": cost, "from_own_business": False}
            return x
        self.assertEqual(adjust(r(9000), "B6"), [9000])
        self.assertEqual(adjust(r(20000), "B6"), [12000])
        self.assertEqual(adjust(r(9000, b=3000), "B6"), [3000])
        self.assertEqual(adjust(r(9000, box10=5000), "B6"), [4000])           # 9,000 - 5,000
        self.assertEqual(adjust(r(20000, box10=5000), "B6"), [7000])          # 12,000 - 5,000

    def test_child_care_without_the_federal_credit(self):
        """No federal tax means no federal credit, so the booklet gives no deduction."""
        x = pair(20000, 8000, ["2018-02-01"])
        x["care"] = day_care(4000, "dependent 1")
        self.assertEqual(adjust(x, "B6"), [0])
        self.assertIn("$4,000", notes(x))

    def test_energy(self):
        """40% of 10,000 and 20% of 8,000 is 5,600, held to 5,000."""
        r = single(50000, energy_upgrades=[{"what": "Insulation", "cost": 1200.6}], energy_devices=[{"what": "Solar panels", "year": "2025", "cost": 10000, "document": "solar.pdf"}, {"what": "Pellet stove", "year": "2023", "cost": 8000}])
        self.assertEqual(adjust(r, "B4", "B5a", "B5b", "B5c", "B5e", "B24"), [1201, 4000, 0, 1600, 5000, 6201])
        self.assertEqual(adjust(single(50000, energy_devices=[{"what": "Solar panels", "year": y, "cost": 1000} for y in ("2025", "2024", "2023", "2022")]), "B5a", "B5b", "B5c", "B5d", "B5e"), [400, 200, 200, 200, 1000])
        r["idaho"]["energy_devices"][1]["year"] = "2021"
        self.asks(r, "year")
        r["idaho"]["energy_devices"][1]["year"] = 2023            # a number would print as $2,023
        self.asks(r, "in quotes")

    def test_property_sale(self):
        """60% of 40,000 is 24,000. With 25,000 of stock losses, the federal gain is 15,000, so 15,000. Losses on the same kind of property come off first."""
        r = single(50000)
        r["sales"] = [land(40000)]
        self.assertEqual(adjust(r, "B10"), [24000])
        r["sales"] = [land(40000), stock(-25000)]
        self.assertEqual(adjust(r, "B10"), [15000])
        r["sales"] = [land(40000), land(-10000, description="Barn, Sample County, Idaho")]
        self.assertEqual(adjust(r, "B10"), [18000])
        r["sales"] = [land(40000, qualifies=False)]
        self.assertEqual(adjust(r, "B10"), [0])
        r["sales"] = [stock(40000)]
        self.assertEqual(adjust(r, "B10"), [0])
        r["sales"] = [land(40000)]
        r["capital_loss_carryover"] = {"short": 0, "long": 5000}
        self.asks(r, "losses_from_outside_idaho")
        r["idaho"].update(losses_from_outside_idaho=False, property_loss_carryover=5000)
        self.assertEqual(adjust(r, "B10"), [21000])
        r["idaho"]["losses_from_outside_idaho"] = True
        self.stops(r, "before they lived in Idaho")

    def test_the_rest(self):
        r = single(60000, active_duty_pay_outside_idaho={"taxpayer": 20000}, adoption_expenses=[{"paid": 8000, "deducted_before": 5000}, {"paid": 700.5, "deducted_before": 0}], college_savings=7000,
                   medical_savings={"taxpayer": {"bank": "Example Bank", "contributions": 12000, "interest": 50, "other_withdrawals": False}},
                   homebuyer_savings={"bank": "Example Bank", "contributions": 14000, "interest": 90, "other_withdrawals": False, "first_time_buyer": True})
        self.assertEqual(adjust(r, "B11", "B12", "B13", "B14", "B22"), [20000, 5701, 10050, 6000, 14090])
        self.assertEqual(adjust(pair(60000, college_savings=13000), "B14"), [12000])
        r["idaho"]["homebuyer_savings"]["contributions"] = 14950
        self.assertEqual(adjust(r, "B22"), [15000])
        self.assertIn("home buyer", notes(r))
        r["idaho"]["homebuyer_savings"]["first_time_buyer"] = False
        self.assertEqual(adjust(r, "B22"), [0])
        r["idaho"]["homebuyer_savings"]["other_withdrawals"] = True
        self.stops(r, "home buyer")

    def test_medical_savings_for_two(self):
        x = {"bank": "Example Bank", "contributions": 12000, "interest": 0, "other_withdrawals": False}
        self.assertEqual(adjust(pair(90000, medical_savings={"taxpayer": x, "spouse": dict(x, contributions=3000)}), "B13"), [13000])


class Credits(Case):
    def test_gifts(self):
        """Tax is 1,560. Half of 3,000 is 1,500 and half the tax is 780, but 500 is the most. Then half of 300, a fifth of the tax (312), or 100. Joint limits are double."""
        self.assertEqual(adjust(single(50000, gifts_to_schools=3000, gifts_to_youth_facilities=300), "D1", "D2", "D4"), [500, 100, 600])
        # 29,000 - 15,750 - 4,811 = 8,439, tax 447. Half is 223.50, and a fifth is 89.40.
        self.assertEqual(adjust(single(29000, gifts_to_schools=3000, gifts_to_youth_facilities=300), "D1", "D2"), [224, 89])
        self.assertEqual(adjust(pair(90000, gifts_to_schools=3000, gifts_to_youth_facilities=900), "D1", "D2"), [1000, 200])

    def test_organ_donation(self):
        """Most is the tax, 1,560. 2,000 this year and 500 left from before leaves 940."""
        r = single(50000, organ_donation={"expenses": 2000, "carried_over": 500})
        self.assertEqual(lines(r, "22", "26"), [1560, 0])
        self.assertIn("$940", notes(r))

    def test_limits_for_a_parent(self):
        """Only a joint return doubles a limit. 60,000 - 6,000 - 23,625 - 9,622 = 20,753, tax 1,100. As a surviving spouse, 100,000 - 6,000 - 31,500 - 9,622 = 52,878, tax 2,803."""
        for status, wages in (("hoh", 60000), ("qss", 100000)):
            r = parent(["2015-02-01"], wages, status, gifts_to_schools=3000, gifts_to_youth_facilities=900, college_savings=20000)
            self.assertEqual(adjust(r, "B14", "D1", "D2"), [6000, 500, 100], status)
        for r, most in ((parent(["2015-02-01"], 90000), 15000), (parent(["2015-02-01"], 90000, "qss"), 15000), (pair(90000), 30000)):
            r["idaho"]["homebuyer_savings"] = {"bank": "Example Bank", "contributions": 40000, "interest": 0, "other_withdrawals": False, "first_time_buyer": True}
            self.assertEqual(adjust(r, "B22"), [most])

    def test_small_gift_and_large_donation(self):
        """Half of 100 is 50. And 7,000 of organ donation costs is held to 5,000, with 6,860 of tax."""
        self.assertEqual(adjust(single(50000, gifts_to_youth_facilities=100), "D2"), [50])
        self.assertEqual(adjust(single(150000, organ_donation={"expenses": 7000, "carried_over": 0}), "D3"), [5000])

    def test_child_credit(self):
        """205 each for children under 17, and never more than the tax."""
        self.assertEqual(lines(pair(60000, births=["2008-12-31", "2009-01-01", "2020-05-05"]), "24"), [410])
        self.assertEqual(lines(pair(45000, births=["2015-02-01", "2020-05-05"]), "20", "24", "26"), [206, 206, 0])      # 13,500 - 9,622 = 3,878

    def test_food_credit(self):
        """155 for a whole year, or 12.92 a month: 9 months are 116.28. With 155 that's 271.28."""
        lost = [{"who": "taxpayer", "months": 3}]
        self.assertEqual(lines(single(50000, food_credit_lost=lost), "43"), [116])
        self.assertEqual(lines(pair(50000, food_credit_lost=lost), "43"), [271])
        self.assertEqual(lines(pair(50000, births=["2015-02-01"], food_credit_lost=[{"who": "dependent 1", "months": 12}]), "43"), [310])
        self.asks(single(50000, food_credit_lost=[{"who": "dependent 1", "months": 1}]), "who must be")
        self.asks(single(50000, food_credit_lost=lost * 2), "once each")

    def test_food_receipts(self):
        """Up to 250 a person. The law doesn't allow it with food stamps."""
        self.assertEqual(lines(single(50000, food_tax_receipts=240.4), "43"), [240])
        self.assertEqual(lines(single(50000, food_tax_receipts=400), "43"), [250])
        self.assertEqual(lines(pair(50000, food_tax_receipts=310), "43"), [310])
        r = single(50000, food_tax_receipts=240, food_credit_lost=[{"who": "taxpayer", "months": 3}])
        self.assertEqual(lines(r, "43"), [116])
        self.assertIn("receipts", notes(r))

    def test_home_for_a_relative(self):
        """100 a year, or 8.33 a month: 6 months are 49.98."""
        def kin(first, months=12, day="1950-04-12", disabled=False):
            return {"first": first, "last": "Sample", "relationship": "Mother", "birth_date": day, "months": months, "developmentally_disabled": disabled}
        self.assertEqual(lines(single(50000, home_for_family=[kin("Rosa")]), "44"), [100])
        self.assertEqual(lines(single(50000, home_for_family=[kin("Rosa", 6)]), "44"), [50])
        self.assertEqual(lines(single(50000, home_for_family=[kin("Rosa", 6), kin("Ana"), kin("Leo"), kin("Max")]), "44"), [300])
        self.assertEqual(lines(single(50000, home_for_family=[{"who": "taxpayer", "months": 12, "developmentally_disabled": True}]), "44"), [100])
        self.asks(single(50000, home_for_family=[kin("Rosa", day="1961-05-01")]), "under 65")
        self.asks(born(single(50000, home_for_family=[{"who": "taxpayer", "months": 12, "developmentally_disabled": False}]), "1950-01-05"), "only a disability")
        self.asks(single(50000, home_for_family=[kin("Rosa"), kin("Rosa")]), "twice")

    def test_payments(self):
        r = single(50000, 1000, credit_from_last_year=50, extension_payment=25, untaxed_purchases=99.99, donations={"food_bank": 20}, parental_choice={"approved": 5000, "expenses": 4200})
        r["estimated_payments"]["idaho"] = 200
        self.assertEqual(lines(r, "28", "32", "39", "41", "42", "46", "47", "50", "56"), [6, 1576, 20, 1596, 4200, 1000, 275, 5630, 4034])      # 4,200 + 155 + 1,000 + 275


class Stops(Case):
    def test_stops(self):
        for key, words in (("taxed_by_another_state", "Another state"), ("other_adjustments", "39R"), ("other_credits", "credit")):
            self.stops(single(50000, **{key: True}), words)
        r = single(50000)
        r["states"][0]["residency"] = "part_year"
        self.stops(r, "Part-year")
        r = single(50000)
        r["w2s"] = [w2("taxpayer", "A", 50000, state="OR")]
        self.stops(r, "OR")

    def test_missing_answers(self):
        """Every answer in the section has to be there, apart from the optional ones."""
        for key in json.loads((ROOT / "examples/states/id.json").read_text())["idaho"]:
            r = single(50000)
            del r["idaho"][key]
            self.asks(r, key)

    def test_cents_never_stop_it(self):
        r = single(50000.49, 1200.51, active_duty_pay_outside_idaho={"taxpayer": 50000.49})
        self.assertEqual(lines(r, "7", "10", "46"), [50000, 50000, 1201])


PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333", "000-11-4444", "000-11-5555"]}
BANK = {"routing": "121000358", "account": "00123456789", "account_type": "savings"}


@unittest.skipIf(setup_state.ready(2025, "ID") if "ID" in setup_state.KEYS else True, "Idaho forms not downloaded")
class Paper(unittest.TestCase):
    def packet(self, r, **private):
        """The pages from the Idaho mailing page on."""
        x = everything(r)
        pdf = packet.build(r, x, prepare.clean_private({**PRIVATE, **private}, x["federal"]["deps"]), lambda key: setup_state.folder(2025, key), date(2026, 3, 1))
        pages = PdfReader(BytesIO(pdf)).pages
        return pages[next(i for i, p in enumerate(pages) if "How to file your Idaho return" in p.extract_text()):]

    def pages(self, r, **private):
        return [" ".join(p.extract_text().split()) for p in self.packet(r, **private)]

    def test_refund(self):
        t = self.pages(family())
        for words in ("PO Box 56", "83756-0056", "Don't staple", "page 3", "on top of Form 40", "federal return"):
            self.assertIn(words, t[0])
        self.assertNotIn("line 31", t[0])
        self.assertIn("Page 1 of 3", t[1])
        self.assertIn("Page 3 of 3", t[3])
        self.assertIn("Page 1 of 2", t[4])
        self.assertIn("Page 2 of 2", t[5])
        for words in ("02/01/2015", "06/15/2021", "90,502", "Boise", "000-11-3333"):
            self.assertIn(words, t[1])

    def test_payment(self):
        t = self.pages(single(50000))
        self.assertNotIn("direct deposit", t[0])
        self.assertIn("PO Box 83784", t[0])
        self.assertIn("tax.idaho.gov/epay", t[0])
        self.assertNotIn("Form 39R, Part", t[0])

    def test_checkboxes(self):
        """Filing status boxes on page 1, and the savings box on page 3. Each X sits in its own box."""
        def marks(page):
            at = []
            page.extract_text(visitor_text=lambda text, cm, tm, *_: at.append(round(tm[4])) if text.strip() == "X" else None)
            return at
        found = [marks(self.packet(r)[1]) for r in (single(50000), pair(50000), parent(["2015-02-01"], 50000), parent(["2015-02-01"], 50000, "qss"))]
        self.assertEqual([len(x) for x in found], [1] * 4)
        self.assertEqual(sorted(x[0] for x in found), [x[0] for x in found])          # they run left to right in this order
        self.assertEqual(len({x[0] for x in found}), 4)

    def test_direct_deposit(self):
        t = self.pages(family(), **BANK)
        self.assertIn(" ".join("121000358"), t[3])
        self.assertIn(" ".join("00123456789"), t[3])

    def test_not_required_to_file(self):
        """The food credit alone: NRF on line 7, no federal copy. With withholding: NRF on line 20, and the federal copy."""
        t = self.pages(single(9000))
        self.assertIn("NRF", t[1])
        self.assertIn("Draw a line through the printed $10", t[0])
        self.assertNotIn("whole copy of your federal return", t[0])
        self.assertNotIn("9,000", t[1])
        self.assertEqual(len(t), 4)
        t = self.pages(single(9000, 120))
        self.assertIn("9,000", t[1])
        self.assertIn("NRF", t[2])
        self.assertIn("whole copy of your federal return", t[0])

    def test_handwritten_steps(self):
        t = self.pages(single(50000, public_assistance=True, medical_savings={"taxpayer": {"bank": "Example Bank", "contributions": 100, "interest": 0, "other_withdrawals": False}},
                              home_for_family=[{"first": "Rosa", "last": "Sample", "relationship": "Mother", "birth_date": "1950-04-12", "months": 12, "developmentally_disabled": False}], food_tax_receipts=200))
        for words in ("public assistance", "medical savings account", "Social Security number of each family member", "grocery receipts"):
            self.assertIn(words, t[0])


if __name__ == "__main__":
    unittest.main()
