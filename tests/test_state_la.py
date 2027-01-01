"""Louisiana. The expected numbers were worked out by hand from the 2025 Form IT-540, its instructions (revised 7-26) and the state's own examples."""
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
import setup_state  # noqa: E402

DATA = json.loads((ROOT / "skills/do-my-taxes/data/2025/louisiana.json").read_text())
PLAIN = {"start_savings": [], "school_costs": []}
PRIVATE = {"taxpayer_ssn": "000-12-3456", "spouse_ssn": "000-98-7654", "dependent_ssns": ["000-11-2222", "000-11-3333"], "care_provider_ids": ["00-7654321"], "routing": "021000021", "account": "000123456789", "account_type": "checking"}


def example():
    return json.loads((ROOT / "examples/states/la.json").read_text())


def w2(owner, employer, wages, tax=0, state="LA", **more):
    base = min(wages, 176100)
    return {"owner": owner, "employer": employer, "box1": wages, "box2": 0, "box3": base, "box4": round(base * .062, 2), "box5": wages,
            "box6": round(wages * .0145 + max(0, wages - 200000) * .009, 2), "state": [{"state": state, "wages": wages, "tax": tax}], **more}


def pair(a=0, b=0, births=(), **louisiana):
    """A couple with wages of a and b and nothing else."""
    r = example()
    r["louisiana"].update(PLAIN, **louisiana)
    kid = r["dependents"][0]
    r.update(dependents=[dict(kid, first=n, birth_date=d) for n, d in zip(("Ana", "Leo", "Rosa"), births)], interest=[], w2s=[w2("taxpayer", "A", a)] * bool(a) + [w2("spouse", "B", b)] * bool(b))
    return r


def alone(wages=0, births=(), status="single", **louisiana):
    r = pair(wages, 0, births, **louisiana)
    del r["spouse"]
    r["filing_status"] = status
    return r


def pension(box1, kind="other", owner="taxpayer", **more):
    return {"owner": owner, "payer": "Example Pension Fund", "kind": "pension", "code": "7", "box1": box1, "box2a": box1, "louisiana_kind": kind, **more}


def benefits(box5, owner="taxpayer"):
    return {"owner": owner, "box5": box5, "includes_earlier_years": False}


def born(r, you, spouse=None):
    r["taxpayer"]["birth_date"] = you
    if spouse:
        r["spouse"]["birth_date"] = spouse
    return r


def care(r, expenses, who=("dependent 1",), **more):
    r["care"] = {"providers": [{"name": "Little Sample Preschool", "address": "88 Example Road, Baton Rouge, LA 70801", "household_employee": False, "relative_who_cannot_count": False, "paid": expenses * len(who)}],
                 "people": [{"who": w, "expenses": expenses, "cannot_care_for_self": False} for w in who], **more}
    return r


def everything(r):
    x = engine.compute(copy.deepcopy(r))
    if x["state_stops"]:
        raise AssertionError(x["state_stops"])
    return x


def louisiana(r):
    return everything(r)["states"]["LA"]


def lines(r, *keys):
    L = louisiana(r)["L"]
    return [L.get(k, 0) for k in keys]


def codes(r):
    return {c: n for c, _, n in louisiana(r)["exempt"]}


def notes(r):
    return " ".join(everything(r)["notes"])


class Base(unittest.TestCase):
    def stops(self, r, words):
        self.assertIn(words, engine.compute(r)["state_stops"].get("LA", "it didn't stop"))

    def asks(self, r, words):
        with self.assertRaises(engine.InputError) as e:
            engine.compute(r)
        self.assertIn(words, str(e.exception))


class Tax(Base):
    def test_example(self):
        """60,000 + 62.33 + 40.10 = 60,102. Less Treasury 40, START 600 and half of 330 = 805. 59,297 - 25,000 = 34,297, x 3% = 1,028.91.
        The federal earned income credit is 7,152 - 21.06% x (60,125 - 30,470) = 907, and 5% is 45. 1,029 - 45 = 984. Withheld 760 + 400.40."""
        st = louisiana(example())
        L = st["L"]
        self.assertEqual([L[k] for k in ("7", "8", "10", "11", "16", "22", "24", "27", "31", "32", "38")], [59297, 25000, 34297, 1029, 45, 984, 984, 1160, 1160, 176, 176])
        self.assertEqual((st["refund"], st["owed"]), (176, 0))
        self.assertEqual({c: n for c, _, n in st["exempt"]}, {"01": 40, "09": 600, "19": 165})

    def test_three_percent_to_the_nearest_dollar(self):
        """.03 x 16 = .48, x 17 = .51, x 50 = 1.50."""
        from states.la import tax
        self.assertEqual([tax(x, DATA) for x in (0, 16, 17, 50, 116, 117, 100000)], [0, 0, 1, 2, 3, 4, 3000])

    def test_standard_deduction_by_status(self):
        """100,000 less 12,500 is 87,500, x 3% = 2,625. Less 25,000 is 75,000, x 3% = 2,250. Heads of household and surviving spouses get the couple's amount."""
        kid = ("2015-02-01",)
        self.assertEqual(lines(alone(100000), "8", "11"), [12500, 2625])
        self.assertEqual(lines(pair(100000), "8", "11"), [25000, 2250])
        self.assertEqual(lines(alone(100000, kid, "hoh"), "8", "11"), [25000, 2250])
        self.assertEqual(lines(alone(100000, kid, "qss"), "8", "11"), [25000, 2250])

    def test_being_someones_dependent_changes_nothing(self):
        r = alone(30000)
        r["taxpayer"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "8", "11"), [12500, 525])
        r = pair(60000)
        r["spouse"]["can_be_claimed_as_dependent"] = True
        self.assertEqual(lines(r, "8", "11"), [25000, 1050])

    def test_medical_over_the_federal_standard_deduction(self):
        """Medical 40,000 - 7.5% of 100,000 = 32,500. Over 15,750 by 16,750 for one person and over 31,500 by 1,000 for a couple. Heads of household: over 23,625 by 8,875."""
        for r, expected in ((alone(100000), [32500, 15750, 16750, 70750, 2123]), (pair(100000), [32500, 31500, 1000, 74000, 2220]),
                            (alone(100000, ("2015-02-01",), "hoh"), [32500, 23625, 8875, 66125, 1984]), (alone(100000, ("2015-02-01",), "qss"), [32500, 31500, 1000, 74000, 2220])):
            r["itemized_deductions"] = {"mortgage_within_limits": True, "medical_expenses": 40000}
            self.assertEqual(lines(r, "9B", "9C", "9D", "10", "11"), expected)

    def test_other_itemized_deductions_dont_count(self):
        r = alone(100000)
        r["itemized_deductions"] = {"mortgage_within_limits": True, "mortgage_interest": 30000}
        L = louisiana(r)["L"]
        self.assertGreaterEqual(L["9A"], 30000)
        self.assertEqual([L[k] for k in ("9B", "9C", "9D", "11")], [0, 15750, 0, 2625])

    def test_medical_without_itemizing(self):
        r = alone(100000)
        r["itemized_deductions"] = {"mortgage_within_limits": True, "medical_expenses": 20000}
        self.assertNotIn("9A", louisiana(r)["L"])

    def test_not_required_to_file_a_federal_return(self):
        """15,500 is under the 15,750 where the IRS makes a single person under 65 file. Without that, 3,000 x 3% = 90."""
        r = alone(15500)
        self.assertEqual(lines(r, "11", "13"), [90, 90])
        self.assertIn("must_file_federal", notes(r))
        r["louisiana"]["must_file_federal"] = False
        st = louisiana(r)
        self.assertEqual((st["L"]["wages"], st["L"]["13"], st["L"]["22"]), (15500, 0, 0))
        self.assertFalse(set(st["L"]) & {"7", "8", "10", "11"})
        r = alone(15750, must_file_federal=False)
        self.asks(r, "must_file_federal")
        born(r, "1960-12-31")        # 17,750 for someone 65 or older
        self.assertEqual(lines(r, "wages", "13"), [15750, 0])

    def test_self_employed_people_have_to_file(self):
        r = alone(5000, must_file_federal=False)
        self.assertEqual(lines(r, "wages"), [5000])
        r["businesses"] = [json.loads((ROOT / "examples/reseller.json").read_text())["businesses"][0]]
        r["qbi_loss_carryforward"] = 0
        self.asks(r, "must_file_federal")

    def test_stops(self):
        self.stops(alone(50000, other_adjustments=True), "Schedule E")
        self.stops(alone(50000, other_credits=True), "credit")
        r = alone(50000)
        r["w2s"][0]["state"].append({"state": "TX", "wages": 100, "tax": 0})
        self.stops(r, "TX")


class Income(Base):
    def test_other_states_bonds(self):
        """1,000.40 - 300 = 700.40, and 500.30 more: 1,200.70, rounded once."""
        r = alone(50000)
        r["tax_exempt_interest"] = [{"payer": "Fund A", "amount": 1000.40, "private_activity": 0, "louisiana_exempt": 300}, {"payer": "Fund B", "amount": 500.30, "private_activity": 0, "louisiana_exempt": 0}]
        self.assertEqual(louisiana(r)["E"]["2A"], 1201)
        self.assertEqual(lines(r, "7"), [51201])

    def test_start_refunds_are_added(self):
        E = louisiana(alone(50000, additions={"start_refund": 700, "start_k12_refund": 200}))["E"]
        self.assertEqual([E[k] for k in ("1", "2B", "2C", "3", "5")], [50000, 700, 200, 50900, 50900])
        self.asks(alone(50000, additions={"other": 1}), "additions")

    def test_retirement_by_kind(self):
        """65 or older. The state system, the federal pension and railroad pension are all exempt. Of the other 15,000, 12,000 is."""
        r = born(alone(), "1955-05-05")
        r["retirement_income"] = [pension(20000, "lasers"), pension(9000, "teachers"), pension(8000, "federal"), pension(7000, "railroad"), pension(6000, "exempt_system", louisiana_system="Municipal Police Employees' Retirement System"), pension(15000)]
        self.assertEqual(codes(r), {"02": 20000, "03": 9000, "04": 8000, "05": 13000, "06": 12000})
        self.assertEqual(lines(r, "7"), [3000])

    def test_kind_is_asked(self):
        r = alone()
        r["retirement_income"] = [pension(20000)]
        del r["retirement_income"][0]["louisiana_kind"]
        self.asks(r, "louisiana_kind")
        r["retirement_income"][0]["louisiana_kind"] = "exempt_system"
        self.asks(r, "louisiana_system")

    def test_65_is_for_each_person_who_got_the_money(self):
        """The state's rule, LAC 61:I.1311(C): Mary has 30,000 and John only Social Security, both over 65. They leave out 12,000. With John's own annuity of 4,000, it's 16,000."""
        r = born(pair(), "1955-05-05", "1955-06-06")
        r["retirement_income"] = [pension(30000)]
        self.assertEqual(codes(r), {"06": 12000})
        r["retirement_income"].append(pension(4000, owner="spouse"))
        self.assertEqual(codes(r), {"06": 16000})
        born(r, "1955-05-05", "1975-06-06")
        self.assertEqual(codes(r), {"06": 12000})
        born(r, "1975-05-05", "1955-06-06")
        self.assertEqual(codes(r), {"06": 4000})
        born(r, "1975-05-05", "1975-06-06")
        self.assertEqual(codes(r), {})

    def test_birthday_on_january_1(self):
        for day, expected in (("1960-12-31", 12000), ("1961-01-01", 0), ("1961-01-02", 0)):
            r = born(alone(), day)
            r["retirement_income"] = [pension(20000)]
            self.assertEqual(codes(r).get("06", 0), expected)
            self.assertEqual("January 1, 1961" in notes(r), day == "1961-01-01")

    def test_iras_count_and_rollovers_dont(self):
        r = born(alone(), "1955-05-05")
        r["retirement_income"] = [{"owner": "taxpayer", "payer": "Example IRA", "kind": "ira", "code": "7", "box1": 9000, "box2a": 9000, "louisiana_kind": "other", "nondeductible_contributions": False, "converted_to_roth": False}, dict(pension(5000), code="G", box2a=0)]
        self.assertEqual(codes(r), {"06": 9000})

    def test_social_security_is_exempt(self):
        r = born(alone(), "1955-05-05")
        r["retirement_income"], r["ssa_1099"] = [pension(60000)], [benefits(20000)]
        x = everything(r)
        taxed = x["federal"]["f1040"]["6b"]
        self.assertEqual(taxed, 17000)       # 85% of 20,000
        self.assertEqual({c: n for c, _, n in x["states"]["LA"]["exempt"]}, {"06": 12000, "07": 17000})
        self.assertEqual(x["states"]["LA"]["L"]["7"], 48000)

    def test_income_below_zero(self):
        """Stock losses of 3,000 and nothing else. Schedule E shows the loss, and the return 0. Bond interest of 500 can't be taxed on its own."""
        r = alone()
        r["capital_loss_carryover"] = {"short": 0, "long": 5000}
        self.assertEqual((louisiana(r)["E"], lines(r, "7", "11")), ({}, [0, 0]))
        r["tax_exempt_interest"] = [{"payer": "Fund", "amount": 500, "private_activity": 0, "louisiana_exempt": 0}]
        st = louisiana(r)
        self.assertEqual([st["E"][k] for k in ("1", "2A", "3", "5")] + [st["L"][k] for k in ("7", "11")], [-3000, 500, 0, 0, 0, 0])
        r["tax_exempt_interest"][0]["amount"] = 20000        # 17,000 - 12,500 = 4,500, x 3% = 135
        self.assertEqual(lines(r, "7", "11"), [17000, 135])

    def test_start(self):
        """2,400 a beneficiary and 4,800 on a joint return, plus room left from earlier years. Two accounts for the same child share one limit."""
        row = lambda n, left=0, who="Ana Sample": {"beneficiary": who, "contributed": n, "unused_from_earlier_years": left}
        self.assertEqual(codes(alone(50000, start_savings=[row(3000)])), {"09": 2400})
        self.assertEqual(codes(alone(50000, start_savings=[row(3000, 400)])), {"09": 2800})
        self.assertEqual(codes(alone(50000, start_savings=[row(3000), row(1000, who="Leo Sample")])), {"09": 3400})
        self.assertEqual(codes(alone(50000, start_savings=[row(2000), row(2000)])), {"09": 2400})
        self.assertEqual(codes(pair(50000, start_savings=[row(6000)])), {"09": 4800})
        self.assertEqual(codes(alone(50000, start_k12_savings=[row(3000)])), {"28": 1200})
        self.assertEqual(codes(pair(50000, start_k12_savings=[row(3000)])), {"28": 2400})

    def test_school(self):
        """The bulletin's examples, RIB 24-007: 4,000 and 16,000 private is 4,000 + 6,000. And 9,000 private with another child's 1,500 public is 6,000 + 750. The department's page: one child with 1,500 public, then 9,000 private, is 750 + 5,250."""
        row = lambda who, kind, n: {"who": f"dependent {who}", "kind": kind, "school": "Example School", "tuition_and_fees": n, "uniforms": 0, "books": 0, "supplies": 0}
        kids = ("2012-02-01", "2014-02-01")
        self.assertEqual(codes(pair(90000, 0, kids, school_costs=[row(1, "private", 4000), row(2, "private", 16000)])), {"17": 10000})
        self.assertEqual(codes(pair(90000, 0, kids, school_costs=[row(1, "private", 9000), row(2, "public", 1500)])), {"17": 6000, "19": 750})
        self.assertEqual(codes(pair(90000, 0, kids, school_costs=[row(1, "public", 1500), row(1, "private", 9000)])), {"19": 750, "17": 5250})
        self.assertEqual(codes(pair(90000, 0, kids, school_costs=[dict(row(1, "home", 0), books=13000), dict(row(2, "home", 0), books=1001)])), {"18": 6501})
        self.asks(pair(90000, 0, kids, school_costs=[row(3, "home", 1)]), "school_costs")
        for cost in ("tuition_and_fees", "uniforms", "supplies"):      # R.S. 47:297.11(A) names only textbooks and curricula for home school
            self.asks(pair(90000, 0, kids, school_costs=[dict(row(1, "home", 0), books=500, **{cost: 90}) if cost != "tuition_and_fees" else row(1, "home", 90)]), cost)

    def test_other_exemptions(self):
        """Military pay up to 50,000 each. 500 for each of two volunteers, though one is both kinds. Half of a 12,000 retrofit is 6,000, and the form stops at 5,000."""
        r = pair(70000, 60000, ("2024-02-01",), other_exemptions={"military_pay": {"taxpayer": 60000, "spouse": 20000}, "recreation_volunteers": ["taxpayer"], "volunteer_firefighters": ["taxpayer", "spouse"], "storm_retrofit_cost": 12000,
                                                      "tribal_income": 100, "foster_care_adoptions": ["dependent 1"]})
        self.assertEqual(codes(r), {"10": 70000, "14": 1000, "16": 5000, "08": 100, "30": 5000})
        r = pair(70000, 0, other_exemptions={"military_pay": {"spouse": 1}})
        self.asks(r, "military_pay")
        self.asks(pair(70000, other_exemptions={"nonsense": 1}), "nonsense")

    def test_one_child_one_adoption(self):
        """Booklet page 11: not both the credit and the deduction for the same child."""
        both = dict(other_exemptions={"foster_care_adoptions": ["dependent 1"]}, credits={"infant_adoptions": ["dependent 1"]})
        self.asks(pair(90000, 0, ("2024-02-01",), **both), "infant_adoptions")

    def test_one_benefit_for_a_roof(self):
        """R.S. 47:6044(G) and (H): no credit with a grant, and no deduction for the same costs."""
        roof = {"fortified_roof": 900}
        self.asks(alone(50000, credits=roof, other_exemptions={"fortify_homes_grant": 5000}), "grant")
        other = {"storm_retrofit_cost": 4000}
        self.asks(alone(50000, credits=roof, other_exemptions=other), "roof_costs_are_separate")
        self.asks(alone(50000, credits=dict(roof, roof_costs_are_separate=False), other_exemptions=other), "same costs")
        self.assertEqual(codes(alone(50000, credits=dict(roof, roof_costs_are_separate=True), other_exemptions=other)), {"16": 2000})

    def test_retrofit_limit_note(self):
        """RIB 25-020: 10,000 starts with 2026."""
        t = notes(alone(50000, other_exemptions={"storm_retrofit_cost": 24000}))
        self.assertIn("2026", t)
        self.assertNotIn("ask the Department of Revenue if more counts", t)

    def test_disability(self):
        r = pair(40000, other_exemptions={"total_disability_income": {"taxpayer": 9000}, "home_adaptations": 7000})
        self.assertEqual(codes(r), {"49": 11000})
        self.assertEqual(codes(pair(60000, other_exemptions={"home_adaptations": 7000})), {})
        self.assertIn("$50,000", notes(pair(60000, other_exemptions={"home_adaptations": 7000})))

    def test_seven_lines(self):
        r = born(pair(90000, 0, ("2012-02-01",)), "1955-05-05")
        r["retirement_income"], r["ssa_1099"] = [pension(5000, k, louisiana_system="X") for k in ("lasers", "teachers", "federal", "exempt_system", "other")], [benefits(20000)]
        r["louisiana"]["start_savings"] = [{"beneficiary": "Ana", "contributed": 100, "unused_from_earlier_years": 0}]
        self.assertEqual(len(codes(r)), 7)
        r["louisiana"]["other_exemptions"] = {"tribal_income": 50}
        self.stops(r, "seven")

    def test_treasury_interest_and_funds(self):
        r = alone(50000)
        r["interest"] = [{"payer": "US Treasury bills", "amount": 100.4, "us_treasury": 100.4}]
        r["dividends"] = [{"payer": "Example Fund", "ordinary": 300, "qualified": 0, "capital_gain_distributions": 0}]
        self.asks(r, "us_government_dividends")
        r["louisiana"]["us_government_dividends"] = 120
        self.assertEqual(codes(r), {"01": 220})


class Credits(Base):
    def test_refundable_care(self):
        """The worksheet: 3,000 x .35 = 1,050, half is 525. 6,000 x .30 at 24,000 = 1,800, half is 900. Limited to what they earned."""
        kids = ("2022-02-01", "2023-02-01")
        for wages, who, expected in ((14000, 1, 525), (15000, 1, 525), (15001, 1, 510), (24000, 2, 900), (25000, 2, 900)):
            r = care(alone(wages, kids, "hoh", child_care_stars={}), 5000, ("dependent 1", "dependent 2")[:who])
            self.assertEqual(lines(r, "14")[0], expected, wages)
            self.assertEqual(louisiana(r)["J"].get("2", 0), 0)
        r = care(alone(25001, kids, "hoh", child_care_stars={}), 5000, ("dependent 1", "dependent 2"))
        self.assertEqual(lines(r, "14"), [0])

    def test_rounding_the_half(self):
        """2,001 x .33 = 660.33, so 660, and half is 330. 2,005 x .33 = 661.65, so 662, and half is 331. 2,003 x .33 = 660.99, 661 and 330.50, so 331."""
        for cost, expected in ((2001, 330), (2005, 331), (2003, 331)):
            self.assertEqual(lines(care(alone(18000, ("2022-02-01",), "hoh", child_care_stars={}), cost), "14"), [expected])

    def test_benefits_from_work_come_off(self):
        """3,000 of limit less 1,000 of tax-free benefits is 2,000. x .34 = 680, half is 340."""
        r = care(alone(16000, ("2022-02-01",), "hoh", child_care_stars={}), 5000, benefits={"carried_in": 0, "forfeited": 0, "expenses_incurred": 5000})
        r["w2s"][0]["box10"] = 1000
        self.assertEqual(lines(r, "14"), [340])

    def test_care_for_an_older_dependent_is_left_out(self):
        r = care(alone(14000, ("2022-02-01", "2005-02-01"), "hoh", child_care_stars={}), 2000, ("dependent 1", "dependent 2"))
        r["care"]["people"][1]["cannot_care_for_self"] = True
        r["dependents"][1].update(disabled=True)
        self.assertEqual(lines(r, "14"), [350])         # 2,000 x .35 = 700
        self.assertIn("under 13", notes(r))

    def test_nonrefundable_care(self):
        """The federal credit, times 30% to 35,000 and 10% to 60,000. Over that it's 10% or $25."""
        for wages, pct in ((30000, 30), (35000, 30), (35001, 10), (60000, 10)):
            x = everything(care(alone(wages, ("2022-02-01",), "hoh", child_care_stars={}), 3000))
            federal = x["federal"]["s3"]["2"] if x["federal"]["s3"] else 0
            self.assertEqual(x["states"]["LA"]["N"].get("2", 0), int(federal * pct / 100 + .5), wages)
        x = everything(care(alone(60001, ("2022-02-01",), "hoh", child_care_stars={}), 3000))
        self.assertEqual((x["federal"]["s3"]["2"], x["states"]["LA"]["J"]["2"]), (600, 25))      # 20% of 3,000

    def test_star_ratings(self):
        """The state's examples: a $50 credit and one child at a 3-star center is $50. With a 4-star child and a 3-star child it's 75 + 50 = 125."""
        from states.la import readiness
        self.assertEqual(readiness(50, {"3": 1}, DATA), (50, "1.00"))
        self.assertEqual(readiness(50, {"4": 1, "3": 1}, DATA), (125, "2.50"))
        self.assertEqual(readiness(25, {"4": 1}, DATA), (38, "1.50"))
        self.assertEqual(readiness(25, {"5": 2, "2": 1}, DATA), (113, "4.50"))        # 112.50

    def test_refundable_readiness(self):
        """525 x (2.0 + 1.5) = 1,837.50. Two children share a 6,000 limit, so 5,000 each is 6,000 x .35 x .5 = 1,050, x 3.5 = 3,675."""
        r = care(alone(14000, ("2022-02-01", "2023-02-01"), "hoh", child_care_stars={"dependent 1": 5, "dependent 2": 4}), 5000, ("dependent 1", "dependent 2"))
        self.assertEqual(lines(r, "14", "15", "19", "20"), [1050, 3675, 0, 1050 + 3675 + lines(r, "16")[0]])

    def test_only_children_under_six(self):
        r = care(alone(14000, ("2018-12-31",), "hoh", child_care_stars={"dependent 1": 5}), 5000)
        self.asks(r, "under 6")
        r = care(alone(14000, ("2019-06-01",), "hoh", child_care_stars={"dependent 1": 5}), 5000)
        self.assertEqual(lines(r, "15"), [1050])
        self.assertIn("turned 6", notes(r))

    def test_stars_are_asked(self):
        r = care(alone(14000, ("2022-02-01",), "hoh"), 5000)
        self.asks(r, "child_care_stars")

    def test_nonrefundable_readiness_and_carryforwards(self):
        """100,000 of wages: care credit 25, two stars-of-5 children x 4.0 = 100. Tax 2,250. With carryforwards of 40 and 60: 25 + 40 + 100 + 60 = 225."""
        r = care(alone(100000, ("2022-02-01", "2023-02-01"), "hoh", child_care_stars={"dependent 1": 5, "dependent 2": 5}, credit_carryforwards={"child_care": 40, "school_readiness": 60}), 3000, ("dependent 1", "dependent 2"))
        st = louisiana(r)
        self.assertEqual([st["J"][k] for k in ("2", "3", "4", "5", "16")], [25, 40, 100, 60, 225])
        self.assertEqual((st["L"]["21"], st["L"]["22"]), (225, 2025))

    def test_credits_stop_at_the_tax(self):
        """26,000 for a head of household: 1,000 x 3% = 30. A 20 carryforward goes first, then 10 of this year's."""
        r = care(alone(26000, ("2022-02-01",), "hoh", child_care_stars={"dependent 1": 3}, credit_carryforwards={"child_care": 20}, credits={"firearm_safety_cost": 90}), 3000)
        r["eitc"]["qualifying_child_of_another"] = True
        x = everything(r)
        st = x["states"]["LA"]
        self.assertEqual(st["L"]["19"], max(0, 30 - st["L"].get("16", 0)))
        self.assertLessEqual(st["L"].get("21", 0), st["L"]["19"])
        self.assertEqual(st["L"]["22"], 0)
        self.assertIn("next year", " ".join(x["notes"]))

    def test_earned_income_credit(self):
        x = everything(alone(20000, ("2015-02-01",), "hoh"))
        self.assertEqual(x["states"]["LA"]["L"]["16"], int(x["federal"]["f1040"]["27a"] * 5 / 100 + .5))

    def test_refundable_credits(self):
        """2,192 for level I and 4,381 for level IV. 2,000 for the certificate. Funeral costs stop at 5,000. 5,000 for the adoption."""
        st = louisiana(pair(90000, 0, ("2024-02-01",), credits={"child_care_staff": {"taxpayer": 1, "spouse": 4}, "stillborn_certificates": 1, "pregnancy_funeral_costs": 8000, "infant_adoptions": ["dependent 1"]}))
        self.assertEqual({c: n for c, _, n in st["F"]}, {"66": 6573, "76": 2000, "77": 5000, "78": 5000})
        self.assertEqual([st["L"][k] for k in ("11", "17", "18", "19", "20", "25", "38")], [1950, 18573, 18573, 0, 16623, 16623, 16623])

    def test_donation_credits_on_schedule_c(self):
        """36% of 1,000 is 360, and it stops at 720. Half of a 3,000 gift is 1,500, but only up to half of the 1,125 tax."""
        c = lambda **x: {k: n for k, _, n in louisiana(alone(50000, credits=x))["C"]}
        self.assertEqual(c(playground_donation=1000), {"150": 360})
        self.assertEqual(c(playground_donation=5000), {"150": 720})
        self.assertEqual(c(maternal_wellness_donation=3000), {"190": 562})
        self.assertEqual(lines(alone(50000, credits={"playground_donation": 5000, "maternal_wellness_donation": 3000}), "11", "12", "13"), [1125, 1282, 0])

    def test_schedule_j_order(self):
        """Tax of 1,125. The roof credit lasts three years, so it goes before the safe, which lasts five. 900 of roof and 225 of a 600 safe, held to 500."""
        r = alone(50000, credits={"firearm_safety_cost": 600, "fortified_roof": 900})
        st = louisiana(r)
        self.assertEqual({c: n for c, _, n in st["other_j"]}, {"466": 900, "465": 225})
        self.assertIn("$275", notes(r))
        st = louisiana(alone(50000, credits={"fortified_roof": 20000}))
        self.assertEqual((st["L"]["21"], st["L"]["22"]), (1125, 0))
        self.assertEqual({c: n for c, _, n in louisiana(alone(50000, credits={"scholarship_donation": 100, "foster_care_donation": 200}, credit_carryforwards={"firearm_safety": 50}))["other_j"]}, {"424": 100, "464": 200, "465": 50})


class Paying(Base):
    def test_use_tax(self):
        self.assertEqual(lines(alone(50000, untaxed_purchases=1006), "23A", "24"), [91, 1216])       # 90.54

    def test_vehicle_fees(self):
        """A full year is 110 or 60. Bought March 31 is ten months: 92. Sold June 1 is six months: 30."""
        car = lambda kind, **more: {"kind": kind, "make": "Example", "model": "One", "model_year": 2022, **more}
        self.assertEqual(lines(alone(50000, vehicles=[car("electric"), car("hybrid")]), "23B"), [170])
        self.assertEqual(lines(alone(50000, vehicles=[car("electric", obtained="2025-03-31")]), "23B"), [92])
        self.assertEqual(lines(alone(50000, vehicles=[car("hybrid", sold="2025-06-01")]), "23B"), [30])
        self.assertEqual(lines(alone(50000, vehicles=[car("hybrid", obtained="2019-06-01")]), "23B"), [60])
        self.assertEqual(lines(alone(50000, vehicles=[car("electric", school_bus=True)]), "23B"), [0])
        self.asks(alone(50000, vehicles=[car("diesel")]), "vehicles")
        self.asks(alone(50000, vehicles=[car("hybrid", sold="2024-06-01")]), "vehicles")

    def test_payments(self):
        r = alone(50000, credit_from_last_year=11, extension_payment=22, apply_to_next_year=30, donations={"food_bank": 5, "start": 7})
        r["w2s"][0]["state"][0]["tax"] = 1200.49
        r["estimated_payments"]["louisiana"] = 33
        L = louisiana(r)["L"]
        self.assertEqual([L[k] for k in ("27", "28", "29", "30", "31", "32", "34", "35", "36", "37", "38")], [1200, 11, 33, 22, 1266, 141, 141, 12, 129, 30, 99])
        r["louisiana"]["apply_to_next_year"] = 130
        self.asks(r, "apply_to_next_year")

    def test_owing(self):
        r = alone(50000)
        self.assertEqual(lines(r, "39", "47"), [1125, 1125])
        self.assertIn("R-210R", notes(r))
        self.assertNotIn("R-210R", notes(alone(45000)))      # 975
        self.assertNotIn("R-210R", notes(pair(90000)))      # 1,950
        self.assertIn("R-210R", notes(pair(92000)))      # 2,010

    def test_nothing_due(self):
        st = louisiana(born(alone(10000), "2003-05-05"))
        self.assertEqual((st["refund"], st["owed"], st["L"]["38"], st["L"]["39"]), (0, 0, 0, 0))


@unittest.skipIf(setup_state.ready(2025, "LA"), "Louisiana's forms aren't downloaded")
class Paper(unittest.TestCase):
    def pages(self, r):
        x = engine.compute(copy.deepcopy(r))
        self.assertEqual(x["state_stops"], {})
        private = prepare.clean_private(PRIVATE, x["federal"]["deps"])
        text = [p.extract_text() for p in PdfReader(BytesIO(packet.build(r, x, private, lambda key: setup_state.folder(2025, key), date(2026, 3, 1)))).pages]
        at = next(i for i, t in enumerate(text) if "How to file your Louisiana return" in t)
        return [" ".join(t.split()) for t in text[at:]]

    def test_covid_relief_needs_the_federal_return_too(self):
        plain, relief = self.pages(alone(50000))[0], self.pages(alone(50000, other_exemptions={"covid_relief": 900}))[0]
        self.assertIn("It doesn't need the federal return", plain)
        self.assertNotIn("It doesn't need the federal return", relief)
        self.assertIn("a copy of the federal Form 1040", relief)

    def test_only_the_forms_they_need(self):
        text = " ".join(self.pages(example()))
        for words in ("Page 1 of 4", "Page 4 of 4", "ADJUSTMENTS TO INCOME", "School Expense Deduction Worksheet"):
            self.assertIn(words, text)
        for words in ("DONATION SCHEDULE", "NONREFUNDABLE PRIORITY 1 CREDITS – A", "REFUNDABLE PRIORITY 4 CREDITS Enter", "Schedule A for Electric", "Refundable Child Care Credit Worksheet (For"):
            self.assertNotIn(words, text)

    def test_numbers_end_at_the_right_edge(self):
        """The boxes hold a digit each, and the last digit goes next to the printed cents."""
        from states.la import padded
        self.assertEqual(padded(1029, 8), "    1029")
        self.assertEqual(padded(0, 8), "       0")
        with self.assertRaises(engine.Unsupported):
            padded(12345, 4)

    def test_barcode_and_address(self):
        text = self.pages(example())[0]
        self.assertIn("P.O. Box 3440", text)
        self.assertIn("barcode", text)
        r = example()
        r["w2s"][0]["state"][0]["tax"] = 0
        self.assertIn("P.O. Box 3550", self.pages(r)[0])

    def test_first_return_gets_a_check(self):
        r = example()
        self.assertIn("021000021"[:3], " ".join(self.pages(r)))
        r["louisiana"]["filed_before"] = False
        self.assertIn("paper check", self.pages(r)[0])


if __name__ == "__main__":
    unittest.main()
